// Vercel Serverless Co-op signaling & relay API for VYRO Private Drive.
// Uses atomic Upstash Redis / Vercel KV Hashes via REST /pipeline when configured
// (preventing concurrent seat overwrites and cutting round trips in half),
// and falls back to process-local memory for vercel dev or warm containers.
// Vercel runs several containers at once, and without the store each knows only the
// rooms it has seen. So every driver's request carries what they know of the room
// ("keep"), and a container that has not met the room yet puts it back together.

const ROOM_RE = /^[0-9a-f]{64}$/;
const KEY_RE = /^[A-Za-z0-9_-]{43}$/;
const PIN_RE = /^\d{4}$/;

const LOBBY_TTL_SEC = 15 * 60;
const ACTIVE_TTL_SEC = 30 * 60;
const COUNTDOWN_MS = 4200;
const MAX_SIGNAL_LEN = 9800;
const MAX_FRAME_LEN = 1800;
const KV_TIMEOUT_MS = 7000;

const memRooms = (globalThis.__vyroRooms ??= new Map());

function kvConfig() {
  const url = process.env.KV_REST_API_URL || process.env.UPSTASH_REDIS_REST_URL;
  const token = process.env.KV_REST_API_TOKEN || process.env.UPSTASH_REDIS_REST_TOKEN;
  return url && token ? { url: url.replace(/\/$/, ""), token } : null;
}

async function kvPipeline(cfg, cmds) {
  let lastErr;
  for (let attempt = 0; attempt < 2; attempt++) {
    const ac = new AbortController();
    const timer = setTimeout(() => ac.abort(), KV_TIMEOUT_MS);
    try {
      const res = await fetch(`${cfg.url}/pipeline`, {
        method: "POST",
        signal: ac.signal,
        headers: {
          Authorization: `Bearer ${cfg.token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(cmds),
      });
      if (!res.ok) throw new Error("kv_http_" + res.status);
      const data = await res.json();
      if (!Array.isArray(data)) throw new Error("kv_bad_pipeline");
      for (const item of data) {
        if (item?.error) throw new Error(item.error);
      }
      return data.map((item) => item?.result ?? null);
    } catch (err) {
      lastErr = err;
      if (attempt === 0) await new Promise((r) => setTimeout(r, 120));
    } finally {
      clearTimeout(timer);
    }
  }
  throw lastErr;
}

function parseHashRoom(rid, raw) {
  if (!raw || (Array.isArray(raw) && raw.length === 0)) return null;
  const h = {};
  if (Array.isArray(raw)) {
    for (let i = 0; i + 1 < raw.length; i += 2) h[raw[i]] = raw[i + 1];
  } else if (typeof raw === "object") {
    Object.assign(h, raw);
  }
  if (!h.key0 || !h.setup) return null;
  let setup;
  try {
    setup = JSON.parse(h.setup);
  } catch {
    return null;
  }
  return {
    room: rid,
    keys: Array.from({length:setup.size || 2}, (_,i)=>h["key"+i] || null),
    pin: h.pin || null,
    setup,
    start: Number(h.start) || 0,
    expires: Number(h.expires) || 0,
    lastSeen: Array.from({length:setup.size || 2}, (_,i)=>Number(h["seen"+i]) || 0),
    signals: Array.from({length:setup.size || 2}, (_,i)=>h["sig"+i] || null),
    frames: Array.from({length:setup.size || 2}, (_,i)=>h["frame"+i] || null),
  };
}

function roomKey(rid) {
  return `vyro:room:${rid}`;
}

function pruneMemRooms(rooms, now) {
  for (const [k, v] of rooms) {
    if (v.expires <= now) rooms.delete(k);
  }
}

function sanitizeSetup(raw) {
  const s = raw && typeof raw === "object" ? raw : {};
  return {
    size: Number.isInteger(s.size) && s.size >= 2 && s.size <= 5 ? s.size : 2,
    mode: 0, // Always the road. Kept for older clients.
    road: ["expressway", "sakura", "aurora", "furka"].includes(s.road) ? s.road : "valley",
    sector: Math.max(0, Math.min(5, Number(s.sector) | 0)),
    cityCycle: Number.isInteger(s.cityCycle) && s.cityCycle >= 0 && s.cityCycle <= 3 ? s.cityCycle : 1,
    hour: Number.isInteger(s.hour) && s.hour >= 0 && s.hour < 24 ? s.hour : 16,
    weather: Math.max(0, Math.min(3, Number(s.weather) | 0)),
    sky: Math.max(0, Math.min(2, Number(s.sky) | 0)),
    car: Math.max(0, Math.min(89, Number(s.car) | 0)),
    motion: 2,
  };
}

function formatRoom(room, seat, now) {
  const other = seat ? 0 : 1;
  const count = room.keys.filter(Boolean).length;
  return {
    ok: true,
    now,
    start: room.start,
    expires: room.expires,
    seen: room.lastSeen[other],
    setup: room.setup,
    seat, count,
    peers: room.keys.length > 2 ? room.keys.flatMap((key,i)=>key && i !== seat ? [{seat:i,frame:room.frames[i]}] : []) : null,
    pin: seat || count === room.keys.length ? room.pin : null,
    signal: room.signals[other],
    signalAt: room.signalTimes?.[other],
    frame: room.frames[other],
  };
}

function newRoom(rid, setup, now) {
  return {
    room: rid,
    keys: Array(setup.size).fill(null),
    pins: Array(setup.size).fill(null),
    pin: null,
    setup,
    start: 0,
    expires: now + LOBBY_TTL_SEC * 1000,
    lastSeen: Array(setup.size).fill(0),
    signals: Array(setup.size).fill(null),
    signalTimes: Array(setup.size).fill(0),
    frames: Array(setup.size).fill(null),
  };
}

function place(room, seat, key, pin) {
  room.keys[seat] = key;
  room.pins[seat] = pin;
  room.frames[seat] = room.signals[seat] = null;
  room.lastSeen[seat] = room.signalTimes[seat] = 0;
}

// Bring this container's copy of the room up to date with what one driver knows.
function recall(rooms, rid, key, seat, keep, now) {
  let room = rooms.get(rid) || null;
  if (room?.closed || !keep || typeof keep !== "object") return room;
  if (!room) {
    const setup = sanitizeSetup(keep.setup);
    if (seat >= setup.size) return null;
    room = newRoom(rid, setup, now);
    rooms.set(rid, room);
  }
  if (seat < room.keys.length && room.keys[seat] !== key) {
    const pin = PIN_RE.test(String(keep.pin || "")) ? String(keep.pin) : null;
    const at = room.keys.indexOf(key), holder = room.keys[seat];
    // Two containers may have given two drivers the same seat. All of them settle it alike: the lower key stays.
    const wins = !holder || (seat > 0 && !room.start && key < holder);
    if (wins && at !== 0) {
      const holderPin = room.pins[seat];
      if (at > 0) place(room, at, null, null);
      place(room, seat, key, pin);
      const free = holder ? room.keys.indexOf(null, 1) : -1;
      if (free > 0) place(room, free, holder, holderPin);
    } else if (at < 0 && seat > 0) {
      const free = room.keys.indexOf(null, 1);
      if (free > 0) place(room, free, key, pin);
    }
  }
  if (room.keys.includes(key)) {
    const start = Number(keep.start) || 0;
    if (!room.start && start > now - 12 * 3600e3 && start < now + 2 * COUNTDOWN_MS) room.start = start;
  }
  room.pin = room.pins[1] || room.pin;
  return room;
}

export async function handleDriveRequest(body, rooms = memRooms) {
  if (!body || typeof body !== "object") return { status: 400, payload: { error: "request" } };
  const { op, room: rid, key } = body;
  let { seat } = body;

  if (!ROOM_RE.test(String(rid || "")) || !KEY_RE.test(String(key || "")) || (!Number.isInteger(seat) || seat < 0 || seat >= 5)) {
    return { status: 400, payload: { error: "request" } };
  }

  const now = Date.now();
  const cfg = kvConfig();
  const rk = roomKey(rid);

  if (op === "create") {
    if (seat !== 0) return { status: 400, payload: { error: "request" } };
    const setup = sanitizeSetup(body.setup);
    const expires = now + LOBBY_TTL_SEC * 1000;
    const room = newRoom(rid, setup, now);
    room.keys[0] = key;
    room.lastSeen[0] = now;
    if (cfg) {
      await kvPipeline(cfg, [
        ["DEL", rk],
        [
          "HSET",
          rk,
          "key0", key,
          "key1", "",
          "pin", "",
          "setup", JSON.stringify(setup),
          "start", "0",
          "expires", String(expires),
          "seen0", String(now),
          "seen1", "0",
          "sig0", "",
          "sig1", "",
          "frame0", "",
          "frame1", "",
        ],
        ["EXPIRE", rk, String(LOBBY_TTL_SEC)],
      ]);
    } else {
      pruneMemRooms(rooms, now);
      rooms.set(rid, room);
    }
    return { status: 200, payload: formatRoom(room, 0, now) };
  }

  let room = null;
  if (cfg) {
    try {
      const [raw] = await kvPipeline(cfg, [["HGETALL", rk]]);
      room = parseHashRoom(rid, raw);
    } catch (err) {
      if (String(err?.message || "").includes("WRONGTYPE")) {
        await kvPipeline(cfg, [["DEL", rk]]).catch(() => {});
        room = null;
      } else {
        throw err;
      }
    }
  } else {
    pruneMemRooms(rooms, now);
    room = recall(rooms, rid, key, seat, op === "join" ? null : body.keep, now);
    if (room && !room.closed && op !== "join" && room.keys.includes(key)) seat = room.keys.indexOf(key);
  }

  if (op === "close") {
    if (room && !room.closed && room.keys.includes(key)) {
      if (cfg) await kvPipeline(cfg, [["DEL", rk]]);
      else rooms.set(rid, { closed: true, expires: now + ACTIVE_TTL_SEC * 1000 }); // so nobody puts it back
    }
    return { status: 200, payload: { ok: true } };
  }

  if (room?.closed) return { status: 410, payload: { error: "closed" } };
  if (!room || room.expires <= now) {
    // Without the store another container may still know the room, so the game asks again.
    return { status: 404, payload: { error: "closed", lost: !cfg } };
  }

  if (op === "join") {
    if (seat !== 1) return { status: 400, payload: { error: "request" } };
    const pin = String(body.pin || "");
    if (!PIN_RE.test(pin)) return { status: 400, payload: { error: "request" } };
    let slot = room.keys.indexOf(key);
    if (slot < 0) slot = room.keys.indexOf(null);
    if (room.start || slot <= 0) return {status:409,payload:{error:"closed"}};
    if (cfg) {
      // Claim the first free seat and set the shared confirmation PIN atomically.
      const claim = `
        local k = KEYS[1]
        if redis.call("HGET",k,"start") ~= "0" then return 0 end
        if redis.call("HGET",k,"key0") == ARGV[2] then return 0 end
        local free = 0
        for i=1,tonumber(ARGV[1])-1 do
          local v=redis.call("HGET",k,"key"..i)
          if v==ARGV[2] then return i end
          if free==0 and (not v or v=="") then free=i end
        end
        if free==0 then return 0 end
        if free==1 then redis.call("HSET",k,"pin",ARGV[3]) end
        redis.call("HSET",k,"key"..free,ARGV[2],"seen"..free,ARGV[4],"expires",ARGV[5])
        redis.call("EXPIRE",k,ARGV[6])
        return free`;
      const [assigned,fresh] = await kvPipeline(cfg, [
        ["EVAL",claim,"1",rk,String(room.keys.length),key,pin,String(now),String(now+LOBBY_TTL_SEC*1000),String(LOBBY_TTL_SEC)],
        ["HGETALL",rk]
      ]);
      slot = Number(assigned);
      room = parseHashRoom(rid,fresh);
      if (!slot || room?.keys[slot] !== key) return {status:409,payload:{error:"closed"}};
    } else {
      room.keys[slot] = key;
      room.pins[slot] ||= pin;
      room.pin = room.pins[1] || room.pin || pin;
      room.lastSeen[slot] = now;
      room.expires = now + LOBBY_TTL_SEC*1000;
    }
    return {status:200,payload:formatRoom(room,slot,now)};
  }

  if (room.keys[seat] !== key) {
    return { status: 403, payload: { error: "closed" } };
  }

  if (op === "resume") {
    const expires = Math.max(room.expires, now + ACTIVE_TTL_SEC * 1000);
    if (cfg) {
      const [, , fresh] = await kvPipeline(cfg, [
        ["HSET", rk, `seen${seat}`, String(now), "expires", String(expires)],
        ["EXPIRE", rk, String(ACTIVE_TTL_SEC)],
        ["HGETALL", rk],
      ]);
      room = parseHashRoom(rid, fresh) || room;
    } else {
      room.lastSeen[seat] = now;
      room.expires = expires;
    }
    return { status: 200, payload: formatRoom(room, seat, now) };
  }

  if (op === "admit") {
    if (seat !== 0 || room.keys.includes(null) || String(body.pin || "") !== room.pin) {
      return { status: 400, payload: { error: "request" } };
    }
    const start = room.start || now + COUNTDOWN_MS;
    const expires = now + ACTIVE_TTL_SEC * 1000;
    if (cfg) {
      const [, , fresh] = await kvPipeline(cfg, [
        ["HSET", rk, "start", String(start), "seen0", String(now), "expires", String(expires)],
        ["EXPIRE", rk, String(ACTIVE_TTL_SEC)],
        ["HGETALL", rk],
      ]);
      room = parseHashRoom(rid, fresh) || room;
    } else {
      room.start = start;
      room.lastSeen[0] = now;
      room.expires = expires;
    }
    return { status: 200, payload: formatRoom(room, 0, now) };
  }

  if (op === "sync") {
    const expires = Math.max(room.expires, now + ACTIVE_TTL_SEC * 1000);
    if (cfg) {
      const fields = [`seen${seat}`, String(now), "expires", String(expires)];
      if (typeof body.signal === "string" && body.signal.length <= MAX_SIGNAL_LEN) {
        fields.push(`sig${seat}`, body.signal);
      }
      if (typeof body.frame === "string" && body.frame.length <= MAX_FRAME_LEN) {
        fields.push(`frame${seat}`, body.frame);
      }
      const [, , fresh] = await kvPipeline(cfg, [
        ["HSET", rk, ...fields],
        ["EXPIRE", rk, String(ACTIVE_TTL_SEC)],
        ["HGETALL", rk],
      ]);
      room = parseHashRoom(rid, fresh) || room;
    } else {
      room.lastSeen[seat] = now;
      room.expires = expires;
      if (typeof body.signal === "string" && body.signal.length <= MAX_SIGNAL_LEN) {
        room.signals[seat] = body.signal;
        room.signalTimes[seat] = now;
      }
      if (typeof body.frame === "string" && body.frame.length <= MAX_FRAME_LEN) {
        room.frames[seat] = body.frame;
      }
    }
    return { status: 200, payload: formatRoom(room, seat, now) };
  }

  return { status: 400, payload: { error: "request" } };
}

export default async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") {
    res.status(405).json({ error: "method" });
    return;
  }
  try {
    let body = req.body;
    if (typeof body === "string") body = JSON.parse(body);
    const { status, payload } = await handleDriveRequest(body);
    res.status(status).json(payload);
  } catch {
    res.status(500).json({ error: "network" });
  }
}

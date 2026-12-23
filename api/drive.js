// Vercel Serverless Co-op signaling & relay API for VYRO Private Drive.
// Uses atomic Upstash Redis / Vercel KV Hashes via REST /pipeline when configured
// (preventing concurrent seat overwrites and cutting round trips in half),
// and falls back to process-local memory for vercel dev or warm containers.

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
    keys: [h.key0 || null, h.key1 || null],
    pin: h.pin || null,
    setup,
    start: Number(h.start) || 0,
    expires: Number(h.expires) || 0,
    lastSeen: [Number(h.seen0) || 0, Number(h.seen1) || 0],
    signals: [h.sig0 || null, h.sig1 || null],
    frames: [h.frame0 || null, h.frame1 || null],
  };
}

function roomKey(rid) {
  return `vyro:room:${rid}`;
}

function pruneMemRooms(now) {
  for (const [k, v] of memRooms) {
    if (v.expires <= now) memRooms.delete(k);
  }
}

function sanitizeSetup(raw) {
  const s = raw && typeof raw === "object" ? raw : {};
  return {
    mode: 0, // Always the road. Kept for older clients.
    road: s.road === "expressway" ? "expressway" : "valley",
    sector: Math.max(0, Math.min(5, Number(s.sector) | 0)),
    cityCycle: Number.isInteger(s.cityCycle) && s.cityCycle >= 0 && s.cityCycle <= 3 ? s.cityCycle : 1,
    hour: Number.isInteger(s.hour) && s.hour >= 0 && s.hour < 24 ? s.hour : 16,
    weather: Math.max(0, Math.min(3, Number(s.weather) | 0)),
    sky: Math.max(0, Math.min(2, Number(s.sky) | 0)),
    car: Math.max(0, Math.min(54, Number(s.car) | 0)),
    motion: 2,
  };
}

function formatRoom(room, seat, now) {
  const other = 1 - seat;
  return {
    ok: true,
    now,
    start: room.start,
    expires: room.expires,
    seen: room.lastSeen[other],
    setup: room.setup,
    pin: room.pin,
    signal: room.signals[other],
    frame: room.frames[other],
  };
}

export async function handleDriveRequest(body) {
  if (!body || typeof body !== "object") return { status: 400, payload: { error: "request" } };
  const { op, room: rid, key, seat } = body;

  if (!ROOM_RE.test(String(rid || "")) || !KEY_RE.test(String(key || "")) || (seat !== 0 && seat !== 1)) {
    return { status: 400, payload: { error: "request" } };
  }

  const now = Date.now();
  const cfg = kvConfig();
  const rk = roomKey(rid);

  if (op === "create") {
    if (seat !== 0) return { status: 400, payload: { error: "request" } };
    const setup = sanitizeSetup(body.setup);
    const expires = now + LOBBY_TTL_SEC * 1000;
    const room = {
      room: rid,
      keys: [key, null],
      pin: null,
      setup,
      start: 0,
      expires,
      lastSeen: [now, 0],
      signals: [null, null],
      frames: [null, null],
    };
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
      pruneMemRooms(now);
      memRooms.set(rid, room);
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
    pruneMemRooms(now);
    room = memRooms.get(rid) || null;
  }

  if (op === "close") {
    if (room && room.keys.includes(key)) {
      if (cfg) await kvPipeline(cfg, [["DEL", rk]]);
      else memRooms.delete(rid);
    }
    return { status: 200, payload: { ok: true } };
  }

  if (!room || room.expires <= now) {
    return { status: 404, payload: { error: "closed" } };
  }

  if (op === "join") {
    if (seat !== 1) return { status: 400, payload: { error: "request" } };
    const pin = String(body.pin || "");
    if (!PIN_RE.test(pin)) return { status: 400, payload: { error: "request" } };
    if (room.keys[1] && room.keys[1] !== key && now - room.lastSeen[1] < 30000) {
      return { status: 409, payload: { error: "closed" } };
    }
    const expires = Math.max(room.expires, now + LOBBY_TTL_SEC * 1000);
    if (cfg) {
      const [, , fresh] = await kvPipeline(cfg, [
        ["HSET", rk, "key1", key, "pin", pin, "seen1", String(now), "expires", String(expires)],
        ["EXPIRE", rk, String(LOBBY_TTL_SEC)],
        ["HGETALL", rk],
      ]);
      room = parseHashRoom(rid, fresh) || room;
    } else {
      room.keys[1] = key;
      room.pin = pin;
      room.lastSeen[1] = now;
      room.expires = expires;
    }
    return { status: 200, payload: formatRoom(room, 1, now) };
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
    if (seat !== 0 || !room.keys[1] || String(body.pin || "") !== room.pin) {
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

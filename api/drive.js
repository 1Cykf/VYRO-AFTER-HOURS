// Vercel Serverless Co-op signaling & relay API for VYRO Private Drive.
// Automatically uses Upstash Redis / Vercel KV REST env vars when configured,
// and falls back to process-local memory for vercel dev or warm containers.

const ROOM_RE = /^[0-9a-f]{64}$/;
const KEY_RE = /^[A-Za-z0-9_-]{43}$/;
const PIN_RE = /^\d{4}$/;

const LOBBY_TTL_SEC = 15 * 60;
const ACTIVE_TTL_SEC = 30 * 60;
const COUNTDOWN_MS = 4200;
const MAX_SIGNAL_LEN = 9800;
const MAX_FRAME_LEN = 1800;

const memRooms = (globalThis.__vyroRooms ??= new Map());

function kvConfig() {
  const url = process.env.KV_REST_API_URL || process.env.UPSTASH_REDIS_REST_URL;
  const token = process.env.KV_REST_API_TOKEN || process.env.UPSTASH_REDIS_REST_TOKEN;
  return url && token ? { url: url.replace(/\/$/, ""), token } : null;
}

async function kvCommand(cfg, cmd) {
  const res = await fetch(cfg.url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${cfg.token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(cmd),
  });
  if (!res.ok) throw new Error("kv_http_" + res.status);
  const data = await res.json();
  if (data.error) throw new Error(data.error);
  return data.result;
}

async function getRoom(rid) {
  const cfg = kvConfig();
  if (cfg) {
    const raw = await kvCommand(cfg, ["GET", `vyro:room:${rid}`]);
    return raw ? JSON.parse(raw) : null;
  }
  const now = Date.now();
  for (const [k, v] of memRooms) {
    if (v.expires <= now) memRooms.delete(k);
  }
  return memRooms.get(rid) || null;
}

async function setRoom(rid, room, ttlSec) {
  const cfg = kvConfig();
  if (cfg) {
    await kvCommand(cfg, ["SET", `vyro:room:${rid}`, JSON.stringify(room), "EX", String(ttlSec)]);
    return;
  }
  memRooms.set(rid, room);
}

async function delRoom(rid) {
  const cfg = kvConfig();
  if (cfg) {
    await kvCommand(cfg, ["DEL", `vyro:room:${rid}`]);
    return;
  }
  memRooms.delete(rid);
}

function sanitizeSetup(raw) {
  const s = raw && typeof raw === "object" ? raw : {};
  return {
    sector: Math.max(0, Math.min(10, Number(s.sector) | 0)),
    weather: Math.max(0, Math.min(3, Number(s.weather) | 0)),
    sky: Math.max(0, Math.min(2, Number(s.sky) | 0)),
    car: Math.max(0, Math.min(3, Number(s.car) | 0)),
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
  let room = await getRoom(rid);

  if (op === "close") {
    if (room && room.keys.includes(key)) await delRoom(rid);
    return { status: 200, payload: { ok: true } };
  }

  if (op === "create") {
    if (seat !== 0) return { status: 400, payload: { error: "request" } };
    room = {
      room: rid,
      keys: [key, null],
      pin: null,
      setup: sanitizeSetup(body.setup),
      start: 0,
      expires: now + LOBBY_TTL_SEC * 1000,
      lastSeen: [now, 0],
      signals: [null, null],
      frames: [null, null],
    };
    await setRoom(rid, room, LOBBY_TTL_SEC);
    return { status: 200, payload: formatRoom(room, 0, now) };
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
    room.keys[1] = key;
    room.pin = pin;
    room.lastSeen[1] = now;
    room.expires = Math.max(room.expires, now + LOBBY_TTL_SEC * 1000);
    await setRoom(rid, room, LOBBY_TTL_SEC);
    return { status: 200, payload: formatRoom(room, 1, now) };
  }

  if (room.keys[seat] !== key) {
    return { status: 403, payload: { error: "closed" } };
  }

  if (op === "resume") {
    room.lastSeen[seat] = now;
    room.expires = Math.max(room.expires, now + ACTIVE_TTL_SEC * 1000);
    await setRoom(rid, room, ACTIVE_TTL_SEC);
    return { status: 200, payload: formatRoom(room, seat, now) };
  }

  if (op === "admit") {
    if (seat !== 0 || !room.keys[1] || String(body.pin || "") !== room.pin) {
      return { status: 400, payload: { error: "request" } };
    }
    if (!room.start) room.start = now + COUNTDOWN_MS;
    room.lastSeen[0] = now;
    room.expires = now + ACTIVE_TTL_SEC * 1000;
    await setRoom(rid, room, ACTIVE_TTL_SEC);
    return { status: 200, payload: formatRoom(room, 0, now) };
  }

  if (op === "sync") {
    room.lastSeen[seat] = now;
    room.expires = Math.max(room.expires, now + ACTIVE_TTL_SEC * 1000);
    if (typeof body.signal === "string" && body.signal.length <= MAX_SIGNAL_LEN) {
      room.signals[seat] = body.signal;
    }
    if (typeof body.frame === "string" && body.frame.length <= MAX_FRAME_LEN) {
      room.frames[seat] = body.frame;
    }
    await setRoom(rid, room, ACTIVE_TTL_SEC);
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

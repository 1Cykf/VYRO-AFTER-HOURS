#!/usr/bin/env python3
"""VYRO local / LAN / persistent-host game server with /api/drive Co-op signaling & relay."""

import argparse
import functools
import json
import mimetypes
import os
import re
import socket
import threading
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))

# Extra MIME types so Three.js modules, audio & textures serve properly everywhere
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("video/mp4", ".mp4")
mimetypes.add_type("audio/mpeg", ".mp3")
mimetypes.add_type("application/octet-stream", ".car")
mimetypes.add_type("application/octet-stream", ".bin")

ROOM_RE = re.compile(r"^[0-9a-f]{64}$")
KEY_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
PIN_RE = re.compile(r"^\d{4}$")

LOBBY_TTL_MS = 15 * 60 * 1000
ACTIVE_TTL_MS = 30 * 60 * 1000
COUNTDOWN_MS = 4200
MAX_SIGNAL_LEN = 9800
MAX_FRAME_LEN = 1800

_lock = threading.Lock()
_rooms = {}


def now_ms():
    return int(time.time() * 1000)


def prune_rooms(t_ms):
    expired = [rid for rid, r in _rooms.items() if r["expires"] <= t_ms]
    for rid in expired:
        _rooms.pop(rid, None)


def room_response(room, seat, t_ms):
    other = 0 if seat else 1
    members = [i for i, key in enumerate(room["keys"]) if key]
    full = len(members) == len(room["keys"])
    return {
        "ok": True,
        "now": t_ms,
        "start": room["start"],
        "expires": room["expires"],
        "seen": room["lastSeen"][other],
        "setup": room["setup"],
        "seat": seat, "count": len(members),
        "peers": [{"seat": i, "frame": room["frames"][i]} for i in members if i != seat] if len(room["keys"]) > 2 else None,
        "pin": room["pin"] if seat or full else None,
        "signal": room["signals"][other],
        "frame": room["frames"][other],
    }


def sanitize_setup(raw):
    raw = raw if isinstance(raw, dict) else {}
    return {
        "size": raw.get("size") if type(raw.get("size")) is int and 2 <= raw["size"] <= 5 else 2,
        "mode": 0,  # Always the road. Kept for older clients.
        "road": raw.get("road") if raw.get("road") in ("expressway", "sakura", "aurora", "furka") else "valley",
        "sector": max(0, min(5, int(raw.get("sector", 0) or 0))),
        "cityCycle": raw["cityCycle"] if type(raw.get("cityCycle")) is int and 0 <= raw["cityCycle"] <= 3 else 1,
        "hour": raw["hour"] if type(raw.get("hour")) is int and 0 <= raw["hour"] < 24 else 16,
        "weather": max(0, min(3, int(raw.get("weather", 0) or 0))),
        "sky": max(0, min(2, int(raw.get("sky", 0) or 0))),
        "car": max(0, min(89, int(raw.get("car", 0) or 0))),
        "motion": 2,
    }


def handle_drive_op(body):
    if not isinstance(body, dict):
        return 400, {"error": "request"}

    op = body.get("op")
    rid = body.get("room", "")
    key = body.get("key", "")
    seat = body.get("seat")

    if not ROOM_RE.match(str(rid)) or not KEY_RE.match(str(key)) or type(seat) is not int or not 0 <= seat < 5:
        return 400, {"error": "request"}

    t_ms = now_ms()
    with _lock:
        prune_rooms(t_ms)
        room = _rooms.get(rid)

        if op == "close":
            if room and key in room["keys"]:
                room["closed"] = True
                _rooms.pop(rid, None)
            return 200, {"ok": True}

        if op == "create":
            if seat != 0:
                return 400, {"error": "request"}
            setup = sanitize_setup(body.get("setup"))
            room = {
                "room": rid,
                "keys": [key] + [None] * (setup["size"] - 1),
                "pin": None,
                "setup": setup,
                "start": 0,
                "expires": t_ms + LOBBY_TTL_MS,
                "lastSeen": [t_ms] + [0] * (setup["size"] - 1),
                "signals": [None] * setup["size"],
                "frames": [None] * setup["size"],
                "closed": False,
            }
            _rooms[rid] = room
            return 200, room_response(room, 0, t_ms)

        if not room or room.get("closed"):
            return 404, {"error": "closed"}

        if op == "join":
            if seat != 1:
                return 400, {"error": "request"}
            pin = str(body.get("pin", ""))
            if not PIN_RE.match(pin):
                return 400, {"error": "request"}
            if room["start"] or key == room["keys"][0]:
                return 409, {"error": "closed"}
            if key in room["keys"]:
                seat = room["keys"].index(key)
            elif None in room["keys"]:
                seat = room["keys"].index(None)
            else:
                return 409, {"error": "closed"}
            room["keys"][seat] = key
            room["pin"] = room["pin"] or pin
            room["lastSeen"][seat] = t_ms
            room["expires"] = max(room["expires"], t_ms + LOBBY_TTL_MS)
            return 200, room_response(room, seat, t_ms)

        if seat >= len(room["keys"]) or room["keys"][seat] != key:
            return 403, {"error": "closed"}

        if op == "resume":
            room["lastSeen"][seat] = t_ms
            room["expires"] = max(room["expires"], t_ms + ACTIVE_TTL_MS)
            return 200, room_response(room, seat, t_ms)

        if op == "admit":
            if seat != 0 or None in room["keys"] or str(body.get("pin", "")) != room["pin"]:
                return 400, {"error": "request"}
            if not room["start"]:
                room["start"] = t_ms + COUNTDOWN_MS
            room["lastSeen"][0] = t_ms
            room["expires"] = t_ms + ACTIVE_TTL_MS
            return 200, room_response(room, 0, t_ms)

        if op == "sync":
            room["lastSeen"][seat] = t_ms
            room["expires"] = max(room["expires"], t_ms + ACTIVE_TTL_MS)
            sig = body.get("signal")
            if isinstance(sig, str) and len(sig) <= MAX_SIGNAL_LEN:
                room["signals"][seat] = sig
            frm = body.get("frame")
            if isinstance(frm, str) and len(frm) <= MAX_FRAME_LEN:
                room["frames"][seat] = frm
            return 200, room_response(room, seat, t_ms)

        return 400, {"error": "request"}


class VyroHandler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def end_headers(self):
        # Keep app shell/scripts fresh while allowing immutable packs & textures to cache
        path = self.path.split("?", 1)[0]
        if path.startswith("/api/"):
            self.send_header("Cache-Control", "no-store")
        elif path == "/" or path.endswith((".html", ".js", ".css")):
            self.send_header("Cache-Control", "no-cache, must-revalidate")
        elif path.endswith((".bin", ".car", ".webp", ".png", ".woff2", ".json", ".mp4")):
            self.send_header("Cache-Control", "public, max-age=3600")
        super().end_headers()

    def log_message(self, fmt, *args):
        # Keep stdout clean (omit spammy /api/drive 200 sync logs)
        if args and "/api/drive" in str(args[0]):
            return
        super().log_message(fmt, *args)

    def send_json(self, code, payload):
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        range_hdr = self.headers.get("Range")
        if range_hdr and range_hdr.startswith("bytes="):
            fs_path = self.translate_path(self.path)
            if os.path.isfile(fs_path):
                size = os.path.getsize(fs_path)
                m = re.match(r"bytes=(\d*)-(\d*)", range_hdr.strip())
                if m:
                    s_str, e_str = m.groups()
                    start = int(s_str) if s_str else max(0, size - int(e_str))
                    end = min(size - 1, int(e_str)) if (s_str and e_str) else size - 1
                    if 0 <= start <= end < size:
                        length = end - start + 1
                        self.send_response(206)
                        self.send_header("Content-Type", self.guess_type(fs_path))
                        self.send_header("Accept-Ranges", "bytes")
                        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                        self.send_header("Content-Length", str(length))
                        self.end_headers()
                        with open(fs_path, "rb") as f:
                            f.seek(start)
                            self.wfile.write(f.read(length))
                        return
        super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/drive":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "request"})
            return
        if length <= 0 or length > 65536:
            self.send_json(400, {"error": "request"})
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self.send_json(400, {"error": "request"})
            return
        code, payload = handle_drive_op(body)
        self.send_json(code, payload)


def get_lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def main():
    parser = argparse.ArgumentParser(description="VYRO static + Co-op server")
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    args = parser.parse_args()

    handler = functools.partial(VyroHandler, directory=ROOT)
    server = ThreadingHTTPServer((args.bind, args.port), handler)
    lan_ip = get_lan_ip()
    print(f"VYRO Co-op server ready:")
    print(f"  Local : http://127.0.0.1:{args.port}/")
    if lan_ip != "127.0.0.1":
        print(f"  Wi-Fi : http://{lan_ip}:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Rebuild the Dodge Viper ACR's cabin: models/viper-acr-cockpit.bin and .webp.

The source cabin is a coarse shell with blurred pictures for its vents, keys and stitching.
The shell stays, retrimmed in black hide and suede; the wheel, vents, dial and screen
surrounds, climate controls, shifter, handbrake, start button, door furniture and pedals are
modelled here after photographs of the car. The badge is the one on the car's own tail."""
import gzip
import importlib.util
import io
import os
import struct
import subprocess

import numpy as np
from scipy.spatial import ConvexHull
from PIL import Image, ImageDraw, ImageFont

import sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from cabin_parts import FONT, box, lathe, plate, stitches, surface, tube, turn  # noqa: E402


def load(name, path):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


args, sys.argv = sys.argv, sys.argv[:1]
bc = load("batur", "build-batur-cabin.py"); apollo = load("apollo", "finish-apollo.py"); lookup, along = apollo.lookup, apollo.along
NAME, SOURCE, VERTEX = "viper-acr", "d43be5a", bc.VERTEX
HIDE, PLASTIC, GLOSS, METAL, CLOTH, DIALS, MAP, MIRROR, WING = 90, 91, 92, 93, 94, 20, 21, 24, 25
COLOUR = {"hide": (38, 38, 40), "suede": (32, 32, 34), "roof": (30, 30, 32), "carpet": (22, 22, 24), "gloss": (13, 13, 15), "plastic": (27, 27, 29), "soft": (44, 44, 47), "gun": (96, 98, 103), "satin": (150, 152, 156),
          "chrome": (222, 224, 227), "void": (5, 5, 6), "thread": (150, 151, 154), "mark": (176, 178, 180), "red": (172, 20, 18), "steel": (120, 121, 125)}
FINISH = {"hide": HIDE, "suede": CLOTH, "roof": CLOTH, "carpet": CLOTH, "gloss": GLOSS, "plastic": PLASTIC, "soft": HIDE, "gun": METAL, "satin": METAL, "chrome": METAL, "void": PLASTIC, "thread": PLASTIC, "mark": CLOTH, "red": GLOSS, "steel": METAL}


def font(size):
    for f in FONT:
        try: return ImageFont.truetype(f, int(size))
        except OSError: pass


def picture(w, h, bg, draw, up=3):
    im = Image.new("RGB", (w * up, h * up), bg); draw(ImageDraw.Draw(im), up); return np.asarray(im.resize((w, h), Image.LANCZOS))


def rounded(w, h, r, k=8):
    """Closed rounded rectangle in the xy plane."""
    p = np.array([(sx * (w / 2 - r) + r * np.cos(a), sy * (h / 2 - r) + r * np.sin(a), 0) for sx, sy, a0 in ((1, 1, 0), (-1, 1, .5), (-1, -1, 1), (1, -1, 1.5)) for a in np.pi * (a0 + np.linspace(0, .5, k))]); return np.vstack([p, p[:1]])


def loft(mid, wide, thick, k=26, power=3.2):
    """A bar whose width (a vector per station) and thickness (along z) change along it."""
    m, w, t = (np.asarray(x, float) for x in (mid, wide, thick)); a = np.linspace(0, 2 * np.pi, k + 1); c, s = np.cos(a), np.sin(a); f = (np.abs(c) ** power + np.abs(s) ** power) ** (-1 / power)
    p = m[:, None] + w[:, None] * (c * f)[None, :, None] + np.array([0, 0, 1.]) * (t[:, None] * (s * f))[..., None]
    du = np.gradient(p, axis=0); dv = np.gradient(p, axis=1); dv[:, 0] = dv[:, -1] = p[:, 1] - p[:, -2]; n = np.cross(du, dv); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    n *= np.where(((p - m[:, None]) * n).sum(-1, keepdims=True) < 0, -1, 1); return surface(p, n)


def badge():
    """The snake shield from the car's tail, flat, facing +z, about 1 across: field and snake."""
    b = subprocess.check_output(["git", "-C", ROOT, "show", "b56c5a4:models/viper-acr.car"]); k = 1e4 if struct.unpack_from("<I", b)[0] == 827479124 else 12e3
    nv, ni = struct.unpack_from("<2I", b, 28); V = np.frombuffer(b, "<i2", nv * 8, 36).reshape(nv, 8); T = np.frombuffer(b, "<u4", ni, 36 + nv * 16).reshape(-1, 3).astype(int); q = V[T, :3] / k; c = q.mean(1); tag = V[T[:, 0], 6]
    s = (np.abs(c[:, 0]) < .05) & (c[:, 1] > .86) & (c[:, 1] < .96) & (c[:, 2] > 2.1); field, snake = q[s & (tag == 9)], q[s & (tag == 11)]; lo, hi = field.reshape(-1, 3).min(0), field.reshape(-1, 3).max(0); m, w = (lo + hi) / 2, hi[0] - lo[0]
    out = []
    for g, z in ((field, .016), (snake, 0.)): p = (g - m) / w; p[..., 2] = z; n = np.zeros_like(p); n[..., 2] = 1; flat = np.abs(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])[:, 2]) > 1e-7; out.append((p[flat], n[flat]))
    return out


def stitched(w, h, paint):
    """Dark hide with fine grain; paint(draw) adds seams."""
    im = Image.fromarray(np.clip(np.array(COLOUR["hide"]) * (1 + .22 * bc.grain(h, w, 3, 1.0))[..., None], 0, 255).astype(np.uint8)); paint(ImageDraw.Draw(im)); return np.asarray(im)


def seam(d, pts, dash=7, gap=4, fill=(150, 151, 154), groove=(14, 14, 15)):
    d.line(pts, fill=groove, width=3); p = along(pts, 600); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    for off in (-5, 5):
        t = np.gradient(p, axis=0); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9); q = p + np.c_[-t[:, 1], t[:, 0]] * off
        for a in np.arange(0, s[-1], dash + gap): d.line([tuple(np.interp(x, s, q[:, j]) for j in (0, 1)) for x in (a, min(a + dash, s[-1]))], fill=fill, width=2)


def seat(w=420, h=720):
    """Hide bolsters, suede centre in stitched panels. Down the picture runs the seat from headrest to knee."""
    def paint(d):
        l, r = w * .27, w * .73; d.polygon([(l, h * .14), (r, h * .14), (r, h), (l, h)], fill=COLOUR["suede"])
        for y in np.arange(h * .20, h, h * .062): d.line([(l, y), (w / 2, y + 9), (r, y)], fill=(18, 18, 19), width=3); d.line([(l, y + 3), (w / 2, y + 12), (r, y + 3)], fill=(50, 50, 53), width=1)
        for x in (l, r): seam(d, [(x, h * .14), (x, h)])
        seam(d, [(l, h * .14), (r, h * .14)])
    return stitched(w, h, paint)


def door(w=760, h=300):
    """Door trim: suede armrest band, hide above and below, seams between."""
    def paint(d):
        d.polygon([(0, h * .40), (w * .55, h * .44), (w, h * .52), (w, h * .74), (w * .5, h * .70), (0, h * .66)], fill=COLOUR["suede"])
        seam(d, [(0, h * .40), (w * .55, h * .44), (w, h * .52)]); seam(d, [(0, h * .66), (w * .5, h * .70), (w, h * .74)]); seam(d, [(0, h * .13), (w, h * .16)])
    return stitched(w, h, paint)


def main():
    git = lambda f: subprocess.check_output(["git", "-C", ROOT, "show", f"{SOURCE}:models/{f}"]); raw = gzip.decompress(git(NAME + "-cockpit.bin")); old = np.array(Image.open(io.BytesIO(git(NAME + "-cockpit.webp"))).convert("RGB")); H0 = old.shape[0]; o, P = 20, []
    for _ in range(3):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8; v = np.frombuffer(raw[o:o + 16 * nv], VERTEX); o += 16 * nv; P.append(bc.Part(v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(int), old)); o += 4 * ni
    im = np.zeros((2048, 2048, 3), np.uint8); im[:1024] = np.asarray(Image.fromarray(old).resize((2048, 1024), Image.BOX)); sheet = bc.Sheet(im); sheet.y = 1034                    # the old picture moves up to make room
    for p in P: live = np.isin(p.m, (DIALS, MAP, MIRROR, WING)); p.v["uv"][~live, :, 1] = np.round(p.v["uv"][~live, :, 1] * .5)
    c, w, panes = P; tile = {n: sheet.put(np.full((14, 14, 3), t, np.uint8)) for n, t in COLOUR.items()}

    def give(p, s, name): s = s & p.keep; p.v["uv"][s] = np.round(sheet.uv(tile[name], .5, .5) * 8192); p.v["m"][s] = FINISH[name]
    def lay(p, s, u, t, at, kind):
        a, b = p.q[s] @ np.array(u, float), p.q[s] @ np.array(t, float); p.v["uv"][s] = np.round(sheet.uv(at, (a - a.min()) / np.ptp(a), (b.max() - b) / np.ptp(b)) * 8192); p.v["m"][s] = kind
    def add(p, mesh, name, kind=None):
        q, n = mesh[:2]; g = np.zeros(q.shape[:2], VERTEX); g["p"] = np.round(q * 12000); g["n"] = np.round(np.clip(n, -1, 1) * 127); g["m"] = kind or FINISH[name]; g["uv"] = np.round(sheet.uv(tile[name], .5, .5) * 8192); g["o"] = 235; p.extra.append(g)
    def panel(p, mesh, at, kind):
        q, n, uv = mesh; g = np.zeros(q.shape[:2], VERTEX); g["p"] = np.round(q * 12000); g["n"] = np.round(np.clip(n, -1, 1) * 127); g["m"] = kind; g["uv"] = np.round((sheet.uv(at, uv[..., 0], uv[..., 1]) if at else uv) * 8192); g["o"] = 240; p.extra.append(g)
    def show(p, size, at, pic, kind=GLOSS, **k): m = plate(*size); panel(p, turn(m[:2], at, **k) + (m[2],), sheet.put(pic), kind)
    def crest(p, size, at, **k):
        for (q, n), name in zip(shield, ("red", "chrome")): add(p, turn((q * [size, size, .0012 / .016], n), at, **k), name)
        pts = shield[1][0].reshape(-1, 3)[:, :2]; edge = pts[ConvexHull(pts).vertices]; edge = np.vstack([edge, edge[:1]])
        add(p, turn(tube(np.c_[edge * size * 1.02, np.full(len(edge), .0006)], size * .035, 8), at, **k), "chrome")
    shield = badge(); own = c.m >= HIDE; inside = own & (np.abs(c.c[:, 0]) < .95) & (c.c[:, 2] > -.45) & (c.c[:, 2] < 1.2) & (c.c[:, 1] < 1.25)

    # ------------------------------------------------ the shell
    give(c, inside & (c.m == HIDE), "hide"); give(c, c.of(49, 95), "suede"); give(c, c.of(48, 135, 74), "roof"); give(c, c.of(88, 97, 100, 75, 76, 141), "plastic"); give(c, c.of(91), "void"); give(c, c.of(146), "gloss"); give(c, c.of(149), "gloss")
    c.keep &= ~c.of(148, 152, 171, 70, 224, 155, 156, 159, 160, 157)
    for ids in ((68, 69, 81, 82), (150, 151), (168, 170), (222, 223), (84, 85, 89, 92, 94, 128, 129, 138, 139, 140)): give(c, c.of(*ids), "gloss")
    pic = sheet.put(seat()); [lay(c, c.of(i), (1, 0, 0), (0, .707, .707), pic, HIDE) for i in (63, 181)]; [lay(c, c.of(i), (1, 0, 0), (0, 0, -1), pic, HIDE) for i in (66, 184)]
    pic = sheet.put(door()); [lay(c, c.of(i), (0, 0, 1), (0, 1, 0), pic, HIDE) for i in (9, 236)]; give(c, c.of(9, 236) & (c.c[:, 1] > .82) & (np.abs(c.n[:, 1]) > .55), "suede")
    add(c, box(1.32, .006, 1.5, .002, 2), "carpet"); c.extra[-1]["p"] += np.round(np.array([0, .272, .30]) * 12000).astype(np.int16); add(c, turn(box(1.30, .56, .006, .002, 2), (0, .54, -.40)), "carpet"); add(c, turn(box(.44, .004, .22, .001, 2), (-.03, .834, -.33)), "suede")
    dash = lookup(c.q[c.of(49)], 1); top = lookup(c.q[c.of(49)][:, :, [0, 2, 1]], 1)

    # ------------------------------------------------ round vents: satin ring, black vanes, a turning tab
    def vent(x, y, z, tilt, yaw, r):
        k = dict(at=np.array([x, y, z]), x=-tilt, y=yaw); f = np.array([np.cos(tilt) * np.sin(yaw), np.sin(tilt), np.cos(tilt) * np.cos(yaw)]); k["at"] = k["at"] + f * .004
        add(c, turn(lathe([(r * 1.24, -.012), (r * 1.24, .002), (r * 1.17, .008), (r * 1.07, .0085), (r, .003), (r, -.004)], 64), **k), "satin"); add(c, turn(lathe([(r, .003), (r * .97, -.024), (r * .97, -.024), (0, -.024)], 48), **k), "void")
        add(c, turn(lathe([(r * .99, -.003), (r * .93, .0015), (r * .87, -.002), (r * .85, -.012)], 48), **k), "gloss")
        for h in np.linspace(-.62, .62, 5): add(c, turn(turn(box(2 * r * np.sqrt(.80 - h * h), .0022, .014, .0010, 3), (0, h * r, -.010), .32), **k), "plastic")
        add(c, turn(box(.0030, r * 1.66, .010, .0014, 3), **{**k, "at": k["at"] - f * .013}), "plastic"); add(c, turn(box(.011, .008, .011, .003, 4), **{**k, "at": k["at"] - f * .0015}), "satin")
    vent(-.0650, .8355, -.1510, .55, -.09, .0345); vent(.0595, .8355, -.1435, .55, -.07, .0345); vent(-.5980, .7640, -.0700, .39, .18, .0335); vent(.6000, .7690, -.0680, .40, -.12, .0335)

    # ------------------------------------------------ instruments: the live dials fill a hooded opening
    s = c.of(99); q = c.v["p"][s].astype(float); m = (q.reshape(-1, 3).min(0) + q.reshape(-1, 3).max(0)) / 2; c.v["p"][s] = np.round(m + (q - m) * [1.30, 1.24, 1.24] + [0, -60, 24]); at = m / 12000 + np.array([0, -.005, .004]); W, Hh = .198 * 1.30, .0762 * 1.24
    for grow, r, name in ((.010, .0030, "gun"), (.020, .0042, "gloss")): add(c, turn(tube(rounded(W + grow, Hh + grow, .030, 10), r, 10), at, .079), name)
    # ------------------------------------------------ centre stack
    A, B = -.348, -.1132; nose = np.array([-.106, .341, .934]); R = lambda x, y, out=0.: np.array([x, y, .113 * x - .364 * y + .164]) + nose * (out + (.0045 if y < .63 else 0)); k = dict(x=A, y=B)
    q, n, uv = plate(.1640, .1230); panel(c, turn((q, n), R(-.0065, .6985, .0098), **k) + (np.stack([uv[..., 0], 1 - uv[..., 1]], -1),), None, MAP); add(c, turn(box(.1880, .1430, .0100, .0040), R(-.0065, .6985, .0040), **k), "gloss"); add(c, turn(tube(rounded(.1860, .1410, .010), .0024, 10), R(-.0065, .6985, .0086), **k), "gun")
    keys = ("MODE", "A/C", "AUTO", "REAR", "OFF")
    for i, t in enumerate(keys):
        x = -.0800 + i * .0368; add(c, turn(box(.0330, .0130, .0070, .0026), R(x, .6165, .0015), **k), "soft"); show(c, (.0290, .0095), R(x, .6165, .0051), picture(116, 38, COLOUR["soft"], lambda d, u: d.text((58 * u, 19 * u), t, fill=(224, 225, 226), font=font(23 * u), anchor="mm")), PLASTIC, **k)
    for x in (-.0720, .0590):                                                                                                                        # two knurled knobs
        add(c, turn(lathe([(.0215, 0), (.0215, .003), (.0190, .0045), (.0172, .0045)], 48), R(x, .5830), **k), "gun"); add(c, turn(lathe([(.0165, .001), (.0158, .0170), (.0145, .0185), (.0125, .0185), (.0118, .0178), (0, .0178)], 48), R(x, .5830), **k), "gloss")
        for a in np.arange(0, 2 * np.pi, np.pi / 15): add(c, turn(turn(box(.0011, .0011, .0140, .0004, 2), (.0163 * np.cos(a), .0163 * np.sin(a), .0095)), R(x, .5830), **k), "satin")
        add(c, turn(turn(box(.0016, .0070, .0010, .0004, 2), (0, .0100, .0188)), R(x, .5830), **k), "mark")
    for i, (t, col) in enumerate((("ESC", (224, 225, 226)), ("!", (214, 40, 30)), ("P", (224, 225, 226)))):
        x = -.0330 + i * .0265; add(c, turn(box(.0235, .0170, .0070, .0028), R(x, .5830, .0015), **k), "soft"); show(c, (.0200, .0130), R(x, .5830, .0051), picture(80, 52, COLOUR["soft"], lambda d, u: d.text((40 * u, 26 * u), t, fill=col, font=font(30 * u), anchor="mm")), PLASTIC, **k)
    # ------------------------------------------------ start button, right of the wheel
    x, y = -.1720, .7300; z = dash(np.array([[x, y]]))[0]; g = [dash(np.array([[x + a, y + b]]))[0] for a, b in ((.01, 0), (-.01, 0), (0, .01), (0, -.01))]; n = np.array([-(g[0] - g[1]) / .02, -(g[2] - g[3]) / .02, 1]); n /= np.linalg.norm(n); k2 = dict(at=np.array([x, y, z]), x=-np.arcsin(n[1]), y=np.arctan2(n[0], n[2])); print("   start", z, n)
    add(c, turn(lathe([(.0185, -.004), (.0185, .0035), (.0165, .0050), (.0150, .0040)], 48), **k2), "gun"); add(c, turn(lathe([(.0148, .001), (.0146, .0050), (.0130, .0062), (0, .0062)], 48), **k2), "red"); q, nn = lathe([(.0125, .0065), (0, .0065)], 40)
    panel(c, turn((q, np.broadcast_to([0., 0, 1], q.shape)), **k2) + (np.stack([.5 + q[..., 0] / .025, .5 - q[..., 1] / .025], -1),), sheet.put(picture(96, 96, COLOUR["red"], lambda d, u: [d.text((48 * u, yy * u), t, fill=(240, 240, 238), font=font(s * u), anchor="mm") for t, yy, s in (("ENGINE", 30, 15), ("START", 49, 20), ("STOP", 68, 15))])), GLOSS)
    # ------------------------------------------------ console: gate, boot, ball, handbrake
    x, z = -.0660, .0900; con = lookup(c.q[c.of(149, 142, 146)][:, :, [0, 2, 1]], 1); y = con(np.array([[x, .20]]))[0]; print("   console", y); base = np.array([x, y, .205]); up = -np.pi / 2
    add(c, turn(lathe([(.0560, -.004), (.0560, .0030), (.0530, .0050), (.0455, .0050), (.0440, .0020)], 64), base, up), "satin")
    a = np.linspace(0, 2 * np.pi, 97); hh = np.linspace(0, 1, 22)[:, None]; rad = (.0440 * (1 - hh) ** .75 + .0095) * (1 + .055 * np.sin(hh * 21) * (1 - hh)) * (1 + .035 * np.cos(4 * a) * np.sin(hh * np.pi)); q = np.stack(np.broadcast_arrays(rad * np.cos(a), .003 + .062 * hh, rad * np.sin(a)), -1)
    du, dv = np.gradient(q, axis=0), np.gradient(q, axis=1); n = np.cross(du, dv); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9); n *= np.where((n * (q - [0, .03, 0])).sum(-1, keepdims=True) < 0, -1, 1); add(c, turn(surface(q, n), base), "hide")
    for i in range(4): t = np.pi / 2 * i + .785; line = np.stack([rad[:, int(round((t / (2 * np.pi)) * 96)) % 96] * np.cos(t), .003 + .062 * hh[:, 0], rad[:, int(round((t / (2 * np.pi)) * 96)) % 96] * np.sin(t)], -1); add(c, stitches(base + line, [np.cos(t), .4, np.sin(t)], .0030, .0062), "thread")
    add(c, turn(lathe([(.0060, .055), (.0060, .092)], 24), base, up), "chrome"); add(c, turn(lathe([(.0085, .064), (.0110, .068), (.0085, .073)], 32), base, up), "gun")
    t = np.linspace(-1.25, 1.22, 18); ball = [(.0235 * np.cos(v), .1120 + .0235 * np.sin(v)) for v in t]; add(c, turn(lathe(ball, 48), base, up), "gloss"); add(c, turn(lathe([(.0125, .1322), (.0120, .1345), (.0108, .1350), (0, .1350)], 40), base, up), "satin")
    q, nn = lathe([(.0105, 0), (0, 0)], 36); gate = lambda d, u: ([d.line(l, fill=(236, 236, 234), width=3 * u) for l in ([(24 * u, 30 * u), (24 * u, 66 * u)], [(48 * u, 30 * u), (48 * u, 66 * u)], [(72 * u, 30 * u), (72 * u, 66 * u)], [(24 * u, 48 * u), (72 * u, 48 * u)])], [d.text((xx * u, yy * u), t, fill=(236, 236, 234), font=font(17 * u), anchor="mm") for t, xx, yy in (("1", 24, 19), ("3", 48, 19), ("5", 72, 19), ("2", 24, 78), ("4", 48, 78), ("6", 72, 78))])
    panel(c, turn((q, np.broadcast_to([0., 0, 1], q.shape)), base + [0, .1354, 0], up) + (np.stack([.5 + q[..., 0] / .021, .5 - q[..., 1] / .021], -1),), sheet.put(picture(96, 96, (16, 16, 18), gate)), GLOSS)
    c.keep &= ~c.of(169); lever = along([(.0480, .545, .480), (.0440, .563, .400), (.0390, .585, .270), (.0370, .592, .200)], 30); add(c, tube(lever, np.interp(np.linspace(0, 1, 30), [0, .3, .5, 1], [.0130, .0120, .0155, .0145]), 20), "hide"); add(c, stitches(lever[8:] + [0, .0150, 0], [0, 1, 0]), "thread")
    e = lever[-1]; f = (lever[-1] - lever[-2]) / np.linalg.norm(lever[-1] - lever[-2]); add(c, tube([e - f * .002, e + f * .010], .0150, 24), "gun"); add(c, tube([e + f * .008, e + f * .020], .0070, 20), "chrome")
    # ------------------------------------------------ stitched seams on the dash, the ACR badge
    face = lambda pts, n=120: (lambda p: np.c_[p, dash(p)])(along(pts, n))
    def sew(pts, n=120):
        p = face(pts, n); ok = np.abs(p[:, 2]) < 5; jump = np.r_[False, np.abs(np.diff(p[:, 2])) > .012]; run = np.cumsum(jump | ~ok)
        for r in np.unique(run[ok]):
            l = p[(run == r) & ok]
            if len(l) < 5: continue
            for y in (-.0028, .0028): add(c, stitches(l + [0, y, .0012], [0, .35, .93]), "thread")
            add(c, tube(l + [0, 0, .0002], .0011, 6), "void")
    arc = lambda x0, x1, y0, y1, k=30: [(x0 + (x1 - x0) * np.sin(t), y0 + (y1 - y0) * (1 - np.cos(t))) for t in np.linspace(0, np.pi / 2, k)]
    sew([(.155, .690), (.168, .740), (.180, .790), (.176, .830), (.160, .855)]); sew([(.230, .7050), (.420, .7030), (.640, .7060)], 160)
    p = face([(.392, .765), (.488, .765)], 3); print("   acr", p[:, 2]); yaw = -np.arctan2(p[2, 2] - p[0, 2], .096); g = face([(.44, .755), (.44, .775)], 2); tilt = np.arctan2(-(g[1, 2] - g[0, 2]), .020); kk = dict(at=p[1] + [0, .0010, .0022], x=-tilt, y=yaw)
    glyph = {"A": [[(0, 0), (.5, 1), (1, 0)], [(.24, .36), (.78, .36)]], "C": [[(1, .8), (.75, 1), (.25, 1), (0, .75), (0, .25), (.25, 0), (.75, 0), (1, .2)]], "R": [[(0, 0), (0, 1), (.75, 1), (1, .82), (1, .62), (.75, .46), (0, .46)], [(.5, .46), (1, 0)]]}
    for i, ch in enumerate("ACR"):
        for l in glyph[ch]: l = np.array(l, float); q = np.c_[(i - 1.5) * .031 + .003 + l[:, 0] * .023 + (l[:, 1] - .5) * .008, (l[:, 1] - .5) * .026, np.zeros(len(l))]; add(c, turn(tube(along(q, 24), .0026, 10, .6), **kk), "red")
    # ------------------------------------------------ inside mirror: a slim shell round the live glass
    c.keep &= ~c.of(147); q, n, uv = plate(.2640, .0820); panel(c, turn((q, n), (.0005, 1.038, .0715), .035) + (np.stack([uv[..., 0], 1 - uv[..., 1]], -1),), None, MIRROR)
    add(c, turn(box(.2760, .0920, .0240, .0110), (.0005, 1.038, .0560), .02), "plastic"); add(c, turn(tube(rounded(.2680, .0850, .016), .0032, 10), (.0005, 1.038, .0705), .035), "gloss"); add(c, tube(along([(0, 1.066, .050), (0, 1.110, .030), (0, 1.160, .020)], 12), .0090, 16), "plastic")
    # ------------------------------------------------ doors: pulls, lever in a bezel, window switches, speaker
    for side, ch in ((-1, 9), (1, 236)):
        skin = lookup(c.q[c.of(ch, 43, 13, 234) & (c.c[:, 0] * side > 0)][:, :, [2, 1, 0]], -side); on = lambda zz, yy, out=0.: np.array([skin(np.array([[zz, yy]]))[0] - side * out, yy, zz]); face_in = -side * np.pi / 2
        a = on(.045, .755, .004); b = on(-.09, .755, .004); lean = np.arctan2(a[0] - b[0], .135); y0 = face_in + lean; m = (a + b) / 2; print("   door", side, a.round(3), b.round(3))
        add(c, turn(tube(rounded(.1500, .0460, .022, 10), .0042, 12), m, 0, y0), "gun"); add(c, turn(box(.1460, .0420, .0050, .0024), m, 0, y0), "void"); add(c, turn(turn(box(.0900, .0170, .0120, .0055), (side * .018, 0, .0060), 0, .06), m, 0, y0), "satin")
        z0 = [on(zz, .640, .0) for zz in (.02, .34)]; path = np.stack([np.linspace(.02, .34, 40), np.full(40, .650)], -1); xs = np.array([on(*p)[0] for p in path]); xs = np.interp(np.arange(40), np.arange(40), xs); out = .030 * np.sin(np.linspace(0, np.pi, 40)) ** .5
        add(c, tube(np.c_[xs - side * out, path[:, 1], path[:, 0]], .0100, 16), "hide")
        for q in (0, -1): add(c, turn(lathe([(.0150, -.004), (.0150, .003), (.0120, .006), (0, .006)], 32), (xs[q], .650, path[q, 0]), 0, face_in), "gun")
        s = on(.10, .500, .003); add(c, turn(lathe([(.0640, -.006), (.0640, .003), (.0600, .0060), (.0560, .0040)], 64), s, 0, face_in), "gun"); q, nn = lathe([(.0565, .0035), (0, .0035)], 48)
        panel(c, turn((q, np.broadcast_to([0., 0, 1], q.shape)), s, 0, face_in) + (np.stack([.5 + q[..., 0] / .113, .5 - q[..., 1] / .113], -1),), grille, PLASTIC) if side > 0 else None
        if side < 0: grille = sheet.put(picture(150, 150, (34, 34, 36), lambda d, u: [d.ellipse([(i * 6 + 1.6 + 3 * (j % 2)) * u, (j * 5.2 + 1.4) * u, (i * 6 + 4.6 + 3 * (j % 2)) * u, (j * 5.2 + 4.4) * u], fill=(7, 7, 8)) for i in range(25) for j in range(29)])); panel(c, turn((q, np.broadcast_to([0., 0, 1], q.shape)), s, 0, face_in) + (np.stack([.5 + q[..., 0] / .113, .5 - q[..., 1] / .113], -1),), grille, PLASTIC)
    # ------------------------------------------------ pedals
    for x, ww, hh in ((-.470, .052, .062), (-.375, .058, .062), (-.280, .046, .120)):
        add(c, turn(box(ww, hh, .009, .003), (x, .430, -.200), -.55), "steel"); add(c, tube([(x, .450, -.215), (x, .600, -.300)], .0060, 10), "plastic")
        for i in np.linspace(-.36, .36, 4): add(c, turn(turn(box(ww * .8, .0045, .004, .0018, 3), (0, i * hh, .0060)), (x, .430, -.200), -.55), "void")

    # ------------------------------------------------ the wheel, all new
    w.keep[:] = False; RIM, r = .1640, .0168; a = np.linspace(0, 2 * np.pi, 161); ring = lambda rad, z=0., t=a: np.c_[rad * np.sin(t), rad * np.cos(t), np.full(len(t), z)]
    Z = .0080; add(w, tube(ring(RIM, Z), r, 26), "suede"); grip = np.r_[np.linspace(1.12, 2.02, 24), np.linspace(4.26, 5.16, 24)]
    for t in (grip[:24], grip[24:]): add(w, tube(ring(RIM, Z, t), r + .0022 * np.sin(np.linspace(0, np.pi, 24)) ** .5, 24), "suede")                                    # thumb rests
    t = np.linspace(-.075, .075, 12); add(w, tube(ring(RIM, Z, t), r + .0007, 26), "mark")
    for e in (-.082, .082): t = np.linspace(e - .004, e + .004, 3); add(w, tube(ring(RIM, Z, t), r + .0011, 24), "void")
    add(w, tube(ring(RIM - r * .985, Z), .0009, 6), "void")
    for off in (-.0030, .0030):                                                                                                                      # baseball stitching round the inside
        p = ring(RIM - r * .975, Z + off)
        for i in range(0, 160, 8): t = a[i:i + 9]; add(w, stitches(p[i:i + 9], [-np.sin(t.mean()), -np.cos(t.mean()), 0], .0030, .0058), "thread")
    for s in (-1, 1):
        f = np.linspace(0, 1, 16); x = .045 + .108 * f; y = .004 + .006 * f; half = .0300 - .0065 * np.sin(f * np.pi) + .004 * f ** 3; add(w, loft(np.c_[s * x, y, .004 + .006 * f], np.c_[0 * f, half, 0 * f], .0105 - .003 * f), "plastic")               # side spokes
        add(w, loft(np.c_[s * x[2:], y[2:] - half[2:] + .004, .009 + .006 * f[2:]], np.c_[0 * f[2:], np.full(14, .0045), 0 * f[2:]], np.full(14, .0070)), "gun")
        x = .034 - .010 * f; y = -.045 - .108 * f; add(w, loft(np.c_[s * x, y, .002 + .006 * f], np.c_[.0135 - .002 * f, 0 * f, 0 * f], .0095 - .002 * f), "gun")                                                                                           # split lower spoke
        at = np.array([s * .1010, .0120, .0165]); add(w, turn(box(.0460, .0420, .0080, .0036), at, 0, -s * .05), "gloss")
        marks = (("+", "VOL", "-"), ("<", "OK", ">"))[s > 0]
        for i, t in enumerate(marks): show(w, (.0360, .0105), at + [0, .0125 - i * .0125, .0046], picture(144, 42, (40, 40, 43), lambda d, u: d.text((72 * u, 21 * u), t, fill=(232, 233, 234), font=font(27 * u), anchor="mm")), PLASTIC, y=-s * .05)
    a2 = np.linspace(0, 2 * np.pi, 97); shape = lambda k: np.c_[k * .0600 * np.sin(a2) * (1 + .06 * np.cos(a2)), k * (.0560 * np.cos(a2) - .004)]; prof = [(1.06, -.028), (1.08, .004), (1.05, .0125), (.98, .0170), (.90, .0195), (.60, .0225), (.30, .0238), (.001, .0242)]
    q = np.stack([np.c_[shape(k), np.full(97, z)] for k, z in prof]); du, dv = np.gradient(q, axis=0), np.gradient(q, axis=1); dv[:, 0] = dv[:, -1] = q[:, 1] - q[:, -2]; n = np.cross(du, dv); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9); n *= np.where((n * [0, 0, 1] + n * (q - [0, 0, -.05])).sum(-1, keepdims=True) < 0, -1, 1); n[-1] = [0, 0, 1]; add(w, surface(q, n), "hide")
    add(w, tube(np.c_[shape(1.055), np.full(97, .0128)], .0016, 8), "gun"); crest(w, .0400, (0, .002, .0246)); add(w, turn(lathe([(.0480, -.070), (.0480, -.020)], 40), (0, 0, 0)), "plastic")
    for s in (-1, 1): add(w, stitches(np.c_[shape(.80)[(8 if s > 0 else 56):(41 if s > 0 else 89)], np.full(33, .0212)], [0, 0, 1], .0030, .0060), "thread")
    # stalks behind the wheel
    for s in (-1, 1): add(c, tube(along([(-.388 + s * .045, .765, .010), (-.388 + s * .110, .775, .020), (-.388 + s * .150, .782, .036)], 14), np.interp(np.linspace(0, 1, 14), [0, .7, 1], [.0060, .0075, .0095]), 14, .7), "plastic")

    out = [raw[:20]]
    for p in P:
        v = np.concatenate([p.v[p.keep]] + list(p.extra)).reshape(-1); v, i = np.unique(v.view(np.dtype((np.void, 16))), return_inverse=True); v = v.view(VERTEX); t = i.reshape(-1, 3).astype("<u4"); out += [struct.pack("<2I", len(v), t.size), v.tobytes(), t.tobytes()]; print("  ", len(v), "corners", len(t), "triangles")
    with open(os.path.join(ROOT, "models", NAME + "-cockpit.bin"), "wb") as f: f.write(gzip.compress(b"".join(out), 9, mtime=0))
    Image.fromarray(sheet.im).save(os.path.join(ROOT, "models", NAME + "-cockpit.webp"), quality=93, method=6); print("   sheet used to", sheet.y + sheet.row)


if __name__ == "__main__":
    main()

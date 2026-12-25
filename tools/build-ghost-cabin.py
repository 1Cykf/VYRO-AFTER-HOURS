#!/usr/bin/env python3
"""Trim the Rolls-Royce Ghost's cabin: models/rolls-royce-ghost-cockpit.bin and .webp.

Every part of the car's cabin was there but printed in one purple, and the centre screen
sat askew in its slot. The pieces come from this repository's history; each is given its
material after the Series II: black dash roll, cream hide, dark open-pored walnut, satin
vent panel with bright blades and organ stops, preset keys, clock, starlight roof lining."""
import gzip
import importlib.util
import io
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from cabin_parts import FONT, box, join, lathe, plate, spline, stitches, surface, tube, turn  # noqa: E402


def load(name, path):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


bc = load("batur", "build-batur-cabin.py"); walnut = load("cruiser", "build-land-cruiser-cabin.py").walnut
NAME, SOURCE, VERTEX = "rolls-royce-ghost", "d43be5a", bc.VERTEX
HIDE, PLASTIC, GLOSS, METAL, CLOTH, CHROME, DIALS, MAP = 90, 91, 92, 93, 94, 7, 20, 21
COLOUR = {"noir": (33, 32, 33), "cream": (205, 190, 162), "tan": (150, 131, 103), "piping": (46, 36, 30), "carpet": (128, 114, 92), "gloss": (17, 17, 18), "plastic": (30, 30, 31), "silver": (190, 191, 193), "satin": (126, 127, 130), "panel": (112, 113, 117),
          "chrome": (226, 227, 229), "lining": (20, 21, 27), "void": (6, 6, 7), "thread": (222, 208, 180), "red": (176, 30, 24), "blue": (40, 84, 176), "white": (236, 236, 230)}
FINISH = {"noir": HIDE, "cream": HIDE, "tan": HIDE, "piping": HIDE, "carpet": CLOTH, "gloss": GLOSS, "plastic": PLASTIC, "silver": METAL, "satin": METAL, "panel": PLASTIC, "chrome": METAL, "lining": CLOTH, "void": PLASTIC, "thread": PLASTIC, "red": GLOSS, "blue": GLOSS, "white": GLOSS}


def font(size):
    for f in FONT:
        try: return ImageFont.truetype(f, int(size))
        except OSError: pass


def picture_of(w, h, bg, draw, up=4):
    im = Image.new("RGB", (w * up, h * up), bg); draw(ImageDraw.Draw(im), up); return np.asarray(im.resize((w, h), Image.LANCZOS))


def monogram(d, x, y, h, fill):
    f = font(h * .8)
    for dx, dy in ((-.12, -.12), (.12, .12)): d.text((x + dx * h, y + dy * h), "R", fill=fill, font=f, anchor="mm")


def clock(d, u):
    c = 64 * u; at = lambda a, r: (c + np.sin(a) * r * c, c - np.cos(a) * r * c); d.ellipse([2 * u, 2 * u, 126 * u, 126 * u], fill=(240, 240, 234))
    for i in range(60): d.line([at(i * np.pi / 30, .80 if i % 5 == 0 else .87), at(i * np.pi / 30, .93)], fill=(20, 20, 22), width=(4 if i % 5 == 0 else 1) * u)
    for a, r, w in ((10.17 / 6 * np.pi, .48, 5), (10 / 30 * np.pi, .74, 3)): d.line([at(a + np.pi, .12), at(a, r)], fill=(14, 14, 16), width=w * u)
    d.ellipse([c - 6 * u, c - 6 * u, c + 6 * u, c + 6 * u], fill=(14, 14, 16)); monogram(d, c, 92 * u, 15 * u, (60, 60, 62))


def perforated(w, h):
    """Cream hide with fine punched rows and shallow pleats."""
    y, x = np.mgrid[0:h, 0:w].astype(float); base = np.array(COLOUR["cream"], float) * (1 + .10 * bc.grain(h, w, 11, 1.4))[..., None]; px = x % 7 - 3.5; py = (y + 3.5 * (np.floor(x / 7) % 2)) % 7 - 3.5
    base *= (1 - .50 * np.clip(1.5 - np.hypot(px, py), 0, 1))[..., None]; g = np.abs((y / h * 7) % 1 - .5) * 2; base *= (1 - .34 * np.clip((g - .93) / .07, 0, 1) ** 2)[..., None]; return np.clip(base, 0, 255).astype(np.uint8)


def main():
    git = lambda f: subprocess.check_output(["git", "-C", ROOT, "show", f"{SOURCE}:models/{f}"]); raw = gzip.decompress(git(NAME + "-cockpit.bin")); old = np.array(Image.open(io.BytesIO(git(NAME + "-cockpit.webp"))).convert("RGB")); H0 = old.shape[0]
    im = np.zeros((1024, 1024, 3), np.uint8); im[:H0] = old; sheet = bc.Sheet(im); sheet.y = H0 + 8; o, P = 20, []
    for _ in range(3):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8; v = np.frombuffer(raw[o:o + 16 * nv], VERTEX); o += 16 * nv; P.append(bc.Part(v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(int), old)); o += 4 * ni
    for p in P: live = np.isin(p.m, (DIALS, MAP, 24, 25)); p.v["uv"][~live, :, 1] = np.round(p.v["uv"][~live, :, 1] * (H0 / 1024.))                       # the sheet grew downwards
    c, w, panes = P; tile = {n: sheet.put(np.full((14, 14, 3), t, np.uint8)) for n, t in COLOUR.items()}; wood = sheet.put(np.clip(walnut(900, 170).astype(float) * 1.06, 0, 255).astype(np.uint8)); perf = sheet.put(perforated(336, 300))
    X, x, y, z = np.abs(c.c[:, 0]), c.c[:, 0], c.c[:, 1], c.c[:, 2]; up, back = c.n[:, 1], c.n[:, 2]; own = c.m >= HIDE

    def give(p, s, name): s = s & p.keep; p.v["uv"][s] = np.round(sheet.uv(tile[name], .5, .5) * 8192); p.v["m"][s] = FINISH[name]; p.done |= s
    def picture(p, s, u, t, at, kind, fit=None):
        a, b = p.q[s] @ np.array(u, float), p.q[s] @ np.array(t, float); f = (a - a.min()) / np.ptp(a), (b.max() - b) / np.ptp(b)
        if fit: f = .01 + (a - a.min()) * fit, .03 + (b.max() - b) * fit * at[2] / at[3]
        p.v["uv"][s] = np.round(sheet.uv(at, *f) * 8192); p.v["m"][s] = kind; p.done |= s
    def add(p, mesh, name, kind=None):
        q, n = mesh; g = np.zeros(q.shape[:2], VERTEX); g["p"] = np.round(q * 12000); g["n"] = np.round(np.clip(n, -1, 1) * 127); g["m"] = kind or FINISH[name]; g["uv"] = np.round(sheet.uv(tile[name], .5, .5) * 8192); g["o"] = 235; p.extra.append(g)
    def panel(p, mesh, at, kind):
        q, n, uv = mesh; g = np.zeros(q.shape[:2], VERTEX); g["p"] = np.round(q * 12000); g["n"] = np.round(n * 127); g["m"] = kind; g["uv"] = np.round((sheet.uv(at, uv[..., 0], uv[..., 1]) if at else uv) * 8192); g["o"] = 240; p.extra.append(g)

    # ---------------------------------------------------------------- hides and cloths
    give(c, own & (c.base.max(1) < 60) & (np.ptp(c.base, 1) < 14), "plastic"); print("   purple", int((own & (np.ptp(c.base, 1) >= 14)).sum()))
    give(c, own & (np.ptp(c.base, 1) >= 14) & (c.base[:, 2] > c.base[:, 1] + 6), "cream")                                                                  # whatever had been purple
    give(c, c.of(210), "noir"); dash = c.of(213); roll = dash & (y > 1.035); give(c, dash, "cream"); give(c, roll, "noir"); give(c, c.of(1592, 1653, 1400, 1647), "plastic")
    give(c, c.of(538, 649), "lining"); give(c, c.both(1719) | c.both(1790), "tan"); give(c, c.of(325), "carpet"); give(c, c.of(425, 1403), "carpet"); give(c, c.of(412, 1461), "piping")
    for ids in ((1465, 541), (1489, 558), (1421, 518), (1344, 413), (1362, 795), (1482, 555), (1744, 441), (1355, 817), (1513, 577)): give(c, c.of(*ids), "cream")
    for i in (1489, 558, 1482, 555, 1465, 541):                                                                                                             # punched centres
        s = c.of(i); n = np.abs(c.n[s]).mean(0); picture(c, s, (1, 0, 0), (0, .8, -.6) if n[1] > n[2] else (0, 1, .2), perf, HIDE)
    give(c, c.of(1459, 1354, 869, 1490, 1741, 748), "piping")
    # doors
    give(c, c.both(1872), "cream"); give(c, c.both(1998) | c.both(1879), "chrome"); give(c, c.both(2010), "satin"); give(c, c.both(2002), "chrome"); give(c, c.both(1972) | c.both(2026), "chrome"); give(c, c.both(1880), "gloss"); give(c, c.both(1869), "cream"); give(c, c.both(1975), "tan"); give(c, c.of(1941), "silver")
    give(c, c.of(1998), "chrome"); give(c, c.of(1869), "cream"); give(c, c.of(1719, 228, 1790, 52), "tan"); give(c, c.of(1872, 132), "cream")
    give(c, c.of(1358, 1544, 523) | c.both(1733, 1398, 1430, 1639, 1454, 1699, 1743, 1395, 1749, 1423), "cream")
    dots = picture_of(150, 150, (120, 121, 124), lambda d, u: [d.ellipse([(i * 6 + 1.6 + 3 * (j % 2)) * u, (j * 5.2 + 1.4) * u, (i * 6 + 4.6 + 3 * (j % 2)) * u, (j * 5.2 + 4.4) * u], fill=(26, 26, 28)) for i in range(25) for j in range(29)]); dots = sheet.put(dots)
    for i in (2010, 268): picture(c, c.of(i), (0, 0, 1), (0, 1, 0), dots, METAL)
    # ---------------------------------------------------------------- wood, one long flitch
    for ids, u, t in (((1718, 341, 1343), (1, 0, 0), (0, .8, -.6)), ((1027, 1032), (0, 0, -1), (1, 0, 0)), ((1109,), (0, 0, -1), (1, 0, 0))): picture(c, c.of(*ids), u, t, wood, GLOSS)
    s = c.of(1999); picture(c, s, (0, 0, -1), (0, 1, 0), wood, GLOSS, .95)
    for i in (1999, 1998):                                                                                                                                # the left door never had its wooden cap
        g = c.v[c.of(i)].copy(); g["p"][..., 0] = -g["p"][..., 0] + 132; g["n"][..., 0] = -g["n"][..., 0]; c.extra.append(g[:, ::-1])
    s = None; give(c, c.of(342, 1413), "noir")
    give(c, c.of(1453, 1714), "chrome"); give(c, c.of(1501, 1503, 1521), "gloss"); give(c, c.of(1502), "gloss")
    # ---------------------------------------------------------------- satin centre panel
    s = c.of(349); mid = s & (x > -.17) & (y < .972); give(c, s, "chrome"); give(c, mid, "panel"); give(c, c.of(968), "void"); give(c, c.of(1117, 365), "chrome"); give(c, c.of(970, 1052), "gloss")
    give(c, c.of(829, 1385), "chrome"); give(c, c.of(1123), "gloss"); give(c, c.of(1029, 1263), "satin"); give(c, c.of(1013, 1255), "chrome"); give(c, c.of(919), "gloss"); give(c, c.of(1031), "gloss"); give(c, c.of(986), "cream"); give(c, c.of(1037), "satin"); give(c, c.of(1057, 982), "gloss"); give(c, c.of(1367), "chrome"); give(c, c.of(644, 1460, 1775, 1638), "satin")
    # ---------------------------------------------------------------- the centre screen, flat and square in its slot
    c.keep &= ~c.of(1084, 1087); give(c, c.of(944), "gloss"); W, Hh, TILT = .2700, .1050, -np.arctan(.8731); at = np.array([.0055, 1.0190, .1081 - .8731 * 1.0190]) + .0045 * np.array([0, .658, .753])
    q, n, uv = turn(plate(W, Hh)[:2], at, TILT) + (plate(W, Hh)[2],); panel(c, (q, n, np.stack([uv[..., 0], 1 - uv[..., 1]], -1)), None, MAP); add(c, turn(box(W + .014, Hh + .010, .010, .003), at - .0062 * np.array([0, .658, .753]), TILT), "gloss")
    e = lambda w, h, r: np.array([(sx * (w / 2 - r) + r * np.cos(a), sy * (h / 2 - r) + r * np.sin(a), 0) for sx, sy, a0 in ((1, 1, 0), (-1, 1, .5), (-1, -1, 1), (1, -1, 1.5)) for a in np.pi * (a0 + np.linspace(0, .5, 7))]); ring = e(W + .009, Hh + .006, .006); ring = np.vstack([ring, ring[:1]])
    add(c, turn(tube(ring, .0024, 10), at, TILT), "chrome")
    # ---------------------------------------------------------------- vents: blades, organ stops
    T = -np.arctan(.639); face = lambda px, py, out=0.: np.array([px, py, -.1276 - .639 * py]) + out * np.array([0, .5385, .8427])
    for a, b in ((-.1225, -.0565), (-.0400, .0510), (.0680, .1340)):
        m = (a + b) / 2; wide = b - a
        for k in np.linspace(-.021, .021, 7): add(c, turn(box(wide - .004, .0014, .012, .0006, 2), face(m, .9145 + k * .84, -.0085), T - .15), "chrome")
        add(c, turn(box(.0022, .050, .010, .0008, 2), face(m, .9145, -.0125), T), "satin"); add(c, turn(box(.013, .0085, .012, .003), face(m, .9145, .0015), T), "chrome")
    for px in (-.0480, .0595):                                                                                                                              # stops: a bright stalk and a round knob
        add(c, turn(lathe([(.0021, 0), (.0021, .010), (.0042, .0115), (.0056, .015), (.0048, .0185), (.0020, .0198), (0, .02)], 24), face(px, .958, 0), T), "chrome"); add(c, turn(lathe([(.0072, 0), (.0072, .0016), (.0050, .0024), (.0021, .0024)], 28), face(px, .958, 0), T), "chrome")
    # ---------------------------------------------------------------- eight preset keys
    T2 = -np.arctan(.4034); low = lambda px, py, out=0.: np.array([px, py, -.3302 - .4034 * py - .0163 * px]) + out * np.array([0, .374, .927])
    for i in range(8):
        px = -.0980 + i * .0355 * .82 * 1.0; add(c, turn(box(.0262, .0150, .0070, .0022), low(px, .8510, .0015), T2), "chrome"); pic = sheet.put(picture_of(64, 36, (24, 25, 28), lambda d, u: d.text((32 * u, 18 * u), str(i + 1), fill=(236, 236, 232), font=font(21 * u), anchor="mm")))
        m = plate(.0222, .0112); panel(c, turn(m[:2], low(px, .8510, .0052), T2) + (m[2],), pic, GLOSS)
    # ---------------------------------------------------------------- clock and parking brake in their bright housings
    for ids, pic, w0, h0, kind in ((829, picture_of(128, 128, COLOUR["silver"], clock), .044, .044, GLOSS), (1385, picture_of(96, 112, (22, 22, 24), lambda d, u: [d.rounded_rectangle([8 * u, 8 * u, 88 * u, 60 * u], 8 * u, outline=(150, 150, 150), width=2 * u), d.text((48 * u, 34 * u), "(P)", fill=(228, 70, 54), font=font(28 * u), anchor="mm"), d.rounded_rectangle([8 * u, 68 * u, 88 * u, 104 * u], 8 * u, outline=(150, 150, 150), width=2 * u), d.text((48 * u, 86 * u), "HOLD", fill=(226, 226, 222), font=font(20 * u), anchor="mm")]), .036, .046, GLOSS)):
        s = c.k == ids; a, b = c.lo[ids], c.hi[ids]; n = np.array([0, .667, .745]); m = (a + b) / 2; pts = c.q[s].reshape(-1, 3); depth = ((pts - m) @ n).max(); print("   housing", ids, a.round(3), b.round(3), "front", depth.round(4)); g = plate(w0, h0); t = -np.arctan2(.667, .745); m = m + n * (depth + .0008)
        if ids == 829:
            q, nn = lathe([(.0215, 0), (0, 0)], 48); q = np.abs(q) * np.sign(q); uv = np.stack([.5 + q[..., 0] / .043, .5 - q[..., 1] / .043], -1); nn = np.broadcast_to([0., 0, 1], q.shape); g = (q, nn, uv); add(c, turn(lathe([(.0215, 0), (.0218, .0030), (.0236, .0036), (.0252, .0020), (.0254, -.004)], 48), m, t), "chrome")
        else: ring = e(w0 + .004, h0 + .004, .004); add(c, turn(tube(np.vstack([ring, ring[:1]]), .0016, 8), m, t), "chrome")
        panel(c, turn(g[:2], m, t) + (g[2],), sheet.put(pic), kind)
    # START button lettering, climate rollers in red and blue
    s = c.of(1367); m = (c.lo[1367] + c.hi[1367]) / 2; pic = sheet.put(picture_of(72, 72, (16, 16, 18), lambda d, u: [d.text((36 * u, yy * u), s_, fill=(232, 232, 228), font=font(k * u), anchor="mm") for s_, yy, k in (("START", 22, 15), ("STOP", 38, 13), ("ENGINE", 54, 12))])); q, nn = lathe([(.0118, 0), (0, 0)], 36); panel(c, turn((q, np.broadcast_to([0., 0, 1], q.shape)), m + [0, .0040, .0090], T) + (np.stack([.5 + q[..., 0] / .0236, .5 - q[..., 1] / .0236], -1),), pic, GLOSS)
    for px in (-.026, .037):
        for sgn, name in ((1, "red"), (-1, "blue")): add(c, turn(box(.010, .017, .012, .0045), (px, .7655 + sgn * .0100, -.6610)), name)
    # ---------------------------------------------------------------- rows of thread along the dash roll
    a = c.q[roll].reshape(-1, 3)
    # ---------------------------------------------------------------- starlight
    s = np.flatnonzero(c.of(538, 649) & (up < -.55)); area = np.linalg.norm(np.cross(c.q[s, 1] - c.q[s, 0], c.q[s, 2] - c.q[s, 0]), axis=1); r = np.random.default_rng(36); i = r.choice(s, 520, p=area / area.sum()); f = r.random((520, 2)); f = np.where(f.sum(1, keepdims=True) > 1, 1 - f, f)
    at = c.q[i, 0] + (c.q[i, 1] - c.q[i, 0]) * f[:, :1] + (c.q[i, 2] - c.q[i, 0]) * f[:, 1:] + c.n[i] * .0022; size = r.choice([.0011, .0015, .0021], 520, p=[.55, .33, .12])[:, None]; nn = c.n[i]; u = np.cross(nn, [0, 0, 1.]); u /= np.linalg.norm(u, axis=1, keepdims=True); t = np.cross(nn, u); A, B, C, D = (at + size * (a * u + b * t) for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1)))
    q = np.concatenate([np.stack([A, B, C], 1), np.stack([A, C, D], 1)]); g = np.zeros(q.shape[:2], VERTEX); g["p"] = np.round(q * 12000); g["n"] = np.round(np.repeat(np.concatenate([nn, nn])[:, None], 3, 1) * 127); g["m"] = DIALS; g["uv"] = np.round(np.array([4 / 1024, 380 / 384]) * 8192); g["o"] = 255; c.extra.append(g); print("   stars", len(at))
    # ---------------------------------------------------------------- wheel
    R = np.hypot(w.c[:, 0], w.c[:, 1]); big = np.bincount(w.k).argmax(); give(w, np.ones(len(w.k), bool) & (np.ptp(w.base, 1) >= 14), "noir"); give(w, w.k == big, "noir"); give(w, w.of(1), "gloss"); give(w, w.of(3), "gloss"); give(w, w.of(8, 17), "chrome"); give(w, w.of(7, 10), "gloss"); give(w, (w.base.min(1) > 90) & (w.k != big), "chrome")

    out = [raw[:20]]
    for p in P:
        v = np.concatenate([p.v[p.keep]] + list(p.extra)).reshape(-1); v, i = np.unique(v.view(np.dtype((np.void, 16))), return_inverse=True); v = v.view(VERTEX); t = i.reshape(-1, 3).astype("<u4"); out += [struct.pack("<2I", len(v), t.size), v.tobytes(), t.tobytes()]; print("  ", len(v), "corners", len(t), "triangles")
    with open(os.path.join(ROOT, "models", NAME + "-cockpit.bin"), "wb") as f: f.write(gzip.compress(b"".join(out), 9, mtime=0))
    Image.fromarray(sheet.im).save(os.path.join(ROOT, "models", NAME + "-cockpit.webp"), quality=93, method=6)


if __name__ == "__main__":
    main()

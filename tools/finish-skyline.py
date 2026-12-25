#!/usr/bin/env python3
"""Finish the ends of the Skyline GT-R LM.

Two reflectors in each headlamp under a clear cover, amber and clear front
indicators, recessed round tail lamps (amber outside, red inside), reversing
lamps, wire mesh, an intercooler, and the NISMO plates and GT-R LM badges.
The light model for other cars is made from the full one.

  python3 tools/finish-skyline.py models/skyline-r33-lm-lite.car models/skyline-r33-lm.car

Give the light model first, and trim the driver compartment afterwards
(tools/trim-cockpit-nose.py models/skyline-r33-lm-cockpit.bin -1.20 .92).
"""
import importlib.util
import os
import struct
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
spec = importlib.util.spec_from_file_location("supra", os.path.join(os.path.dirname(os.path.abspath(__file__)), "finish-supra.py"))
su = importlib.util.module_from_spec(spec); spec.loader.exec_module(su)
gto, coarse = su.gto, su.coarse
PAINT, GLASS, GLOSS_BLACK, MATTE_BLACK, METAL, CHROME, RED_LENS, TAIL, HEADLAMP, CREAM, AMBER, CLEAR, ORANGE = 0, 1, 2, 3, 4, 5, 7, 8, 10, 11, 13, 23, 24
LETTERS = {**su.LETTERS, 'S': [[(1, .82), (.8, 1), (.2, 1), (0, .82), (0, .66), (.2, .52), (.8, .48), (1, .34), (1, .18), (.8, 0), (.2, 0), (0, .18)]],
           'L': [[(0, 1), (0, 0), (1, 0)]], '-': [[(.2, .45), (.8, .45)]], ' ': [],
           'R': [[(0, 0), (0, 1), (.7, 1), (1, .82), (1, .64), (.7, .48), (0, .48)], [(.5, .48), (1, 0)]]}


def build(V, T, k, lite):
    P, tag = V[:, :3] / k, V[T[:, 0], 6]; Q = P[T]; c = Q.mean(1); X = np.abs(c[:, 0]); y, z = c[:, 1], c[:, 2]
    of = lambda *t: np.isin(tag, t)
    box = lambda x0, x1, y0, y1, z0, z1: (X > x0) & (X < x1) & (y > y0) & (y < y1) & (z > z0) & (z < z1)
    out, back = np.array([0, 0, -1.]), np.array([0, 0, 1.])
    new = gto.Parts(k); bowl, mesh = su.lamp_tools(new, lite, out, back)
    shade = lambda s: setattr(new, "shade", s)

    def recolour(sel, t, s):
        V[T[sel].ravel(), 6] = t; V[T[sel].ravel(), 7] = s

    drop = box(.28, .80, .53, .672, -2.27, -1.98) & of(GLOSS_BLACK, CHROME, HEADLAMP, CLEAR, GLASS)                   # headlamps
    drop |= box(.575, .755, .415, .485, -2.27, -2.08) & ~of(PAINT)                                                     # front indicators
    drop |= box(.36, .70, .720, .875, 2.10, 2.31) & ~of(PAINT)                                  # round lamps
    drop |= box(.295, .400, .530, .585, 2.28, 2.36) & ~of(PAINT)                                                       # reversing lamps
    drop |= (X < .30) & (y > .27) & (y < .42) & (z < -2.30) & of(CHROME)                                               # blank plates and badge
    drop |= (X < .28) & (y > .24) & (y < .41) & (z > 2.25) & of(CHROME)
    drop |= (c[:, 0] > .15) & (c[:, 0] < .30) & (y > .73) & (y < .82) & (z > 2.25) & of(CHROME)
    drop |= (X < .29) & (y > .55) & (y < .66) & (z < -2.12) & (z > -2.30) & of(CHROME, METAL)
    drop |= (box(.44, .755, .125, .345, -2.24, -2.05) | box(.62, .862, .245, .432, 2.10, 2.32)) & ~of(PAINT)           # old sheets in the intakes and outlets

    def openings(near):
        """Says where there is no paint among the panels chosen."""
        a, b, d = (np.c_[np.abs(Q[near & of(PAINT) & ~drop][:, j, 0]), Q[near & of(PAINT) & ~drop][:, j, 1]] for j in range(3))
        det = (b[:, 1] - d[:, 1]) * (a[:, 0] - d[:, 0]) + (d[:, 0] - b[:, 0]) * (a[:, 1] - d[:, 1]); ok = np.abs(det) > 1e-9; a, b, d, det = a[ok], b[ok], d[ok], det[ok]
        def inside(x, y):
            x, y = np.asarray(x)[:, None], np.asarray(y)[:, None]
            u = ((b[:, 1] - d[:, 1]) * (x - d[:, 0]) + (d[:, 0] - b[:, 0]) * (y - d[:, 1])) / det
            v = ((d[:, 1] - a[:, 1]) * (x - d[:, 0]) + (a[:, 0] - d[:, 0]) * (y - d[:, 1])) / det
            return ~((u > -.01) & (v > -.01) & (u + v < 1.01)).any(1)
        return inside
    recolour((X > .92) & (y > .45) & (y < .51) & (z > -.84) & (z < -.74) & of(RED_LENS), AMBER, 255)                   # side repeaters
    recolour((X > .95) & (y > .32) & (y < .38) & (z > -.92) & (z < -.83) & of(CHROME), GLOSS_BLACK, 150)

    # -------------------------------------------------------- headlamps
    def unit(cx, w, h, z0, slope, deep, ribs):
        """A squared-off reflector with a bulb in the middle."""
        cy = .5975; put = lambda u, v, up: np.stack(np.broadcast_arrays(cx + u, cy + v, z0 + slope * np.asarray(u) - np.asarray(up)), -1)
        def edge(a):
            f = (np.abs(np.cos(a)) ** 4 + np.abs(np.sin(a)) ** 4) ** -.25
            return w * f * np.cos(a), h * f * np.sin(a)
        a = np.linspace(0, 2 * np.pi, 25 if lite else 121); u, v = edge(a); q = np.linspace(1, .03, 3 if lite else 10)[:, None]
        new.grid(put(u * q, v * q, -deep * (1 - q ** 2)), CHROME, out)
        for i in range(0, ribs, 3 if lite else 1):
            m = 2 * np.pi * i / ribs; u, v = edge(m + np.array([-1, 0, 1]) * (.34 if lite else .15) * 2 * np.pi / ribs); g = np.linspace(.95, .42, 2 if lite else 6)[:, None]
            new.grid(put(u * g, v * g, -deep * (1 - g ** 2) + .0013), HEADLAMP, out)
        r = .021; a = np.linspace(0, 2 * np.pi, 13 if lite else 33)                                                    # the bulb's shield
        new.grid(np.stack([put(r * s * np.cos(a), r * s * np.sin(a), -deep + e) for s, e in ((1.15, .001), (1.15, .013), (.98, .014), (.90, .010))]), CHROME, out)
        new.grid(np.stack([put(r * np.sin(s) * .92 * np.cos(a), r * np.sin(s) * .92 * np.sin(a), -deep + .010 + .010 * np.cos(s)) for s in np.linspace(np.pi / 2, .02, 3 if lite else 6)]), HEADLAMP, out)
        a = np.linspace(0, 2 * np.pi, 21 if lite else 81)[:-1]; u, v = edge(a)
        new.rod(put(u, v, .0010), .0026, METAL, out, 5 if lite else 8, closed=True)
    unit(.4470, .0900, .0500, -2.1640, .02, .034, 34)
    unit(.6330, .0790, .0480, -2.1000, .21, .030, 30)
    shade(110); e = np.array((.300, .530, .552, .712, .765))[:, None]
    new.grid(np.stack(np.broadcast_arrays(e, np.array([[.532, .656]]), np.array((-2.110, -2.105, -2.060, -2.030, -1.995))[:, None]), -1), MATTE_BLACK, out); shade(255)
    if not lite:                                                                                                       # the cover, flush with the bodywork
        gx = np.linspace(.316, .776, 24)[:, None]; low = np.interp(gx, (.33, .45, .54, .63, .69, .72, .78), (-2.290, -2.256, -2.221, -2.177, -2.139, -2.116, -2.068))
        top = np.interp(gx, (.33, .45, .54, .63, .69, .72, .78), (-2.235, -2.183, -2.140, -2.095, -2.063, -2.047, -2.010)); g = np.linspace(0, 1, 6)[None]
        new.grid(np.stack(np.broadcast_arrays(gx, .541 + .113 * g, low + (top - low) * g + .006 - .006 * np.sin(np.pi * g)), -1), CLEAR, out)

    # ------------------------------------------------- front indicators
    face = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, -2.2590 + (np.asarray(x) - .582) * .527 - .0035 - up), -1)
    ends = lambda a, b: np.array([[a], [b]])
    new.grid(face(ends(.578, .751), np.array([[.423, .481]]), .0), MATTE_BLACK, out)
    def lens(a, b, t, line, ribs, face, y0, y1, way):
        d = np.array([[y0, y0 + .003, y1 - .003, y1]]); x = np.array([[a], [a + .003], [b - .003], [b]]); up = np.array([[0, 0, 0, 0], [0, .004, .004, 0], [0, .004, .004, 0], [0, 0, 0, 0]])
        new.grid(face(x, d, up), t, way)
        for s in np.linspace(a + .008, b - .008, max(3, ribs // 3) if lite else ribs):
            new.grid(face(ends(s - .0007, s + .0007), np.array([[y0 + .004, y1 - .004]]), .0047), line, way)
    lens(.5860, .6880, AMBER, ORANGE, 15, face, .4270, .4765, out)
    new.grid(face(ends(.690, .744), np.array([[.427, .4765]]), .0008), CHROME, out)
    shade(200)
    for s in np.linspace(.697, .737, 3 if lite else 7): new.grid(face(ends(s - .0012, s + .0012), np.array([[.429, .4745]]), .0022), METAL, out)
    shade(255)
    if not lite: new.grid(face(ends(.690, .744), np.array([[.427, .4765]]), .0045), CLEAR, out)
    new.rod(face(np.array((.584, .640, .700, .7455, .7455, .700, .640, .584)), np.array((.425,) * 4 + (.4785,) * 4), .002), .0026, GLOSS_BLACK, out, 5 if lite else 8, closed=True)

    # -------------------------------------------- grille, vents, intakes
    grid = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, -2.2380 + .10 * np.asarray(x) ** 2 - up), -1)
    shade(70); new.grid(grid(np.linspace(0, .295, 4)[:, None], np.array([[.545, .655]]), -.014), MATTE_BLACK, out); shade(255)
    mesh(grid, (0, .290), (.548, .652), .0085, .0009, out, openings(z < -2.0), shade=130)
    for h in (.4450, .4585, .4720):                                                                                    # slats of the small vents
        x = np.linspace(.200, .330, 3); new.rod(np.c_[x, np.full(3, h), np.full(3, -2.2600)], .0026, METAL, out, 6)
    x = np.linspace(0, .318, 5 if lite else 11)                                                                        # intercooler
    shade(70); new.grid(np.stack(np.broadcast_arrays(x[:, None], np.array([[.150, .415]]), np.array([[-2.165]])), -1), MATTE_BLACK, out); shade(190)
    for h in np.linspace(.158, .405, 9 if lite else 20): new.rod(np.c_[x, np.full(len(x), h), np.full(len(x), -2.175)], .0036, METAL, out, 5 if lite else 8, flat=.7)
    shade(255)
    side = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, np.interp(x, (.458, .735), (-2.190, -2.122)) - up), -1)
    shade(60); new.grid(side(np.linspace(.450, .745, 4)[:, None], np.array([[.130, .340]]), -.012), MATTE_BLACK, out)
    mesh(side, (.452, .742), (.135, .338), .0105, .0011, out, openings(z < -2.0), shade=110)
    rear = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, 2.2830 - (np.asarray(x) - .632) * .36 + up), -1)
    shade(60); w = np.array([[.250, .428]]); a = .645 + (.42 - w) * .17; new.grid(rear(a + (.852 - a) * np.linspace(0, 1, 4)[:, None], w, -.012), MATTE_BLACK, back)
    mesh(rear, (.628, .853), (.254, .426), .0105, .0011, back, lambda x, y, free=openings(z > 2.0): free(x, y) & (np.asarray(x) > .645 + (.42 - np.asarray(y)) * .17), shade=110)

    # -------------------------------------------------------- tail lamps
    for x0, y0, z0, sx, sy, glass in ((.4450, .7950, 2.2420, -.25, -.08, (TAIL, RED_LENS)), (.6130, .7930, 2.2070, -.40, -.08, (AMBER, ORANGE))):
        a = np.linspace(0, 2 * np.pi, 21 if lite else 73); r = np.array((.0672, .0600, .0530))[:, None]; d = np.array((-.0020, -.0150, -.0200))[:, None]
        shade(150); new.grid(np.stack(np.broadcast_arrays(x0 + r * np.cos(a), y0 + r * np.sin(a), z0 + sx * r * np.cos(a) + sy * r * np.sin(a) + d), -1), GLOSS_BLACK, back); shade(255)
        bowl(x0, y0, .0520, z0 - .0180, (sx, sy), 1, .018, 24, lens=glass, rim=.0026)
        if glass[0] == AMBER:                                                                                          # a red rim round the amber
            a = np.linspace(0, 2 * np.pi, 21 if lite else 73); r = np.array((.0600, .0535))[:, None]
            new.grid(np.stack(np.broadcast_arrays(x0 + r * np.cos(a), y0 + r * np.sin(a), z0 + sx * r * np.cos(a) + sy * r * np.sin(a) + np.array((-.0120, -.0135))[:, None]), -1), TAIL, back)
    strip = box(.29, .88, .660, .715, 2.12, 2.30) & of(CHROME); recolour(strip, GLOSS_BLACK, 170)                      # smoked strip under the lamps
    x = np.linspace(.315, .742, 6 if lite else 20); zs = np.interp(x, (.33, .36, .404, .449, .495, .54, .585, .63, .674, .72, .765, .845), (2.283, 2.280, 2.274, 2.268, 2.262, 2.255, 2.246, 2.234, 2.217, 2.193, 2.168, 2.149))
    shade(120)
    for h in np.linspace(.678, .708, 3 if lite else 7): new.rod(np.c_[x, np.full(len(x), h), zs + (h - .700) * -.35], .0011, METAL, back, 5)
    shade(255)
    fog = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, 2.3205 - (np.asarray(x) - .475) * .146 - .003 + up), -1)
    lens(.4830, .6490, RED_LENS, TAIL, 25, fog, .5370, .5765, back)
    lamp = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, 2.3370 - (np.asarray(x) - .304) * .130 + .0015 + up), -1)
    new.grid(lamp(ends(.306, .391), np.array([[.536, .579]]), .0), CHROME, back)
    for s in np.linspace(.312, .386, 5 if lite else 11): new.grid(lamp(ends(s - .0017, s + .0017), np.array([[.538, .577]]), .0012), HEADLAMP, back)
    if not lite: new.grid(lamp(ends(.306, .391), np.array([[.536, .579]]), .0035), CLEAR, back)
    new.rod(lamp(np.array((.306, .349, .391, .391, .349, .306)), np.array((.5375,) * 3 + (.5775,) * 3), .0015), .0026, GLOSS_BLACK, back, 5 if lite else 8, closed=True)

    # ------------------------------------------------- plates and badges
    def write(text, at, w, h, gap, r, tags, way):
        x = -(len(text) * (w + gap) - gap) / 2
        for i, ch in enumerate(text):
            for line in LETTERS[ch]:
                p = np.array([at(np.sign(way[2]) * (x + a * w), (b - .5) * h) for a, b in line])
                if lite and len(p) > 9: p = p[np.unique(np.linspace(0, len(p) - 1, 9).astype(int))]
                new.rod(p, r, tags[i] if isinstance(tags, (list, tuple)) else tags, way, 5 if lite else 8, (1,), flat=.7)
            x += w + gap
    def board(cx, cy, z0, w, h, bend, way, rim, frame=.0032, tilt=0.):
        s = way[2]; put = lambda x, y, up=0.: np.stack(np.broadcast_arrays(cx + x, cy + np.asarray(y), z0 + tilt * np.asarray(y) - s * bend * np.asarray(x) ** 2 + s * np.asarray(up)), -1)
        x = np.linspace(-w, w, 9)[:, None]
        shade(110); new.grid(put(x, np.array([[-h, h]])), MATTE_BLACK, way, (1,)); shade(255); new.grid(put(x, np.array([[-h, h]]), -.003), MATTE_BLACK, -way, (1,))
        e = np.array([(-w, -h), (w, -h), (w, h), (-w, h)]); e = np.concatenate([np.linspace(e[i], e[(i + 1) % 4], 8)[:-1] for i in range(4)])
        new.rod(put(e[:, 0], e[:, 1]), frame, rim, way, 5 if lite else 8, (1,), closed=True)
        return put
    R, W = 16, CREAM                                                                                                   # caliper red, white
    for cy, z0, way, bend in ((.3480, -2.3550, out, .25), (.3020, 2.2850, back, 0.)):
        h = .0600 if way[2] < 0 else .0560; put = board(0, cy, z0, .2500, h, bend, way, METAL)
        write("NISMO", lambda x, y: put(x, .0140 + y, .0014), .0400, .0500, .0140, .0056, METAL, way)
        write("GT-R LM", lambda x, y: put(x, -.0380 + y, .0010), .0170, .0170, .0075, .0024, (W, W, W, R, R, R, R), way)
        if not lite:
            for s in (-1, 1): new.rod(put(s * np.array((.105, .238, .238, .238, .150)), np.array((.046, .046, 0, -.046, -.046)), .0004), .0013, METAL, way, 6, (1,))
    for cx, cy, z0, w, h, way, bend in ((-.1700, .6000, -2.2470, .0580, .0270, out, 0.), (.2280, .7740, 2.2840, .0620, .0290, back, .20)):
        put = board(cx, cy, z0, w, h, 0., way, METAL, .0018, tilt=-.32 if way[2] > 0 else 0.)
        at = lambda x, y, up: put(x, y, up)
        write("GT-R", lambda x, y: at(x, .0125 + y, .0008), .0190, .0150, .0060, .0021, (W, W, W, R), way)
        write("LM", lambda x, y: at(x, -.0115 + y, .0008), .0380, .0170, .0120, .0028, R, way)

    keep = T[~drop]
    if lite: V, keep = coarse(V, keep, k)
    used, keep = np.unique(keep, return_inverse=True); keep = keep.reshape(-1, 3)
    W2, U = np.concatenate(new.V), np.concatenate(new.T)
    return np.concatenate([W2, V[used]]), np.concatenate([U, keep + len(W2)]), dict(new=len(U), drop=int(drop.sum()))


def fix(path):
    lite = "-lite" in path
    b = open(path, "rb").read(); f = open(path.replace("-lite", ""), "rb").read()
    k = 1e4 if struct.unpack_from("<I", f)[0] == 827479124 else 12e3
    nv, ni = struct.unpack_from("<2I", b, 28); rest = b[36 + nv * 16 + ni * 4:]
    nv, ni = struct.unpack_from("<2I", f, 28)
    V = np.frombuffer(f, "<i2", nv * 8, 36).reshape(nv, 8).copy(); T = np.frombuffer(f, "<u4", ni, 36 + nv * 16).reshape(-1, 3).astype(np.int64)
    if (V[:, 6] == ORANGE).any():
        print(path, "already finished"); return
    n = len(T); V, T, _ = su.nose_panels(V, T, k, "models/skyline-r33-lm-cockpit.bin", -1.20, False); n = len(T) - n
    if lite:
        tag = V[T[:, 0], 6]; c = V[T, :3].mean(1) / k
        T = T[~((np.abs(c[:, 0]) < .74) & (c[:, 1] > .25) & (c[:, 1] < 1.10) & (c[:, 2] > -1.2) & (c[:, 2] < 1.8) & ~np.isin(tag, (PAINT, GLASS)))]
    V, T, note = build(V, T, k, lite)
    with open(path, "wb") as h:
        h.write(b[:28] + struct.pack("<2I", len(V), T.size) + V.astype("<i2").tobytes() + T.astype("<u4").tobytes() + rest)
    print(path, note, f"{n} panels from the compartment, now {len(T)} triangles, {len(V)} vertices")


if __name__ == "__main__":
    for name in names:
        fix(name)

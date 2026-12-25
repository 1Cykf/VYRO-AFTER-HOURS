#!/usr/bin/env python3
"""Rebuild the broken parts of the DeLorean time machine.

Headlamps, grille, bumper band, badges and plate leaned on textures the game
does not have, and came out as black holes and stray triangles. This builds
them as real parts: ribbed sealed beams, a slatted grille with its DMC badge,
a perforated steel band with the amber lamps behind it, gridded tail lamps
with clear reversing lamps, DE LOREAN lettering and an OUTATIME plate.

  python3 tools/finish-delorean.py models/delorean-bttf-lite.car models/delorean-bttf.car

The light model is made from the full one, so give it first.
"""
import importlib.util
import os
import struct
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]          # the import must not run on our files
spec = importlib.util.spec_from_file_location("gto", os.path.join(os.path.dirname(os.path.abspath(__file__)), "finish-gto.py"))
gto = importlib.util.module_from_spec(spec); spec.loader.exec_module(gto)
GLASS, GLOSS_BLACK, MATTE_BLACK, METAL, CHROME, RED_LENS, TAIL, HEADLAMP, CREAM, BLUE, AMBER, CLEAR, ORANGE = 1, 2, 3, 4, 5, 7, 8, 10, 11, 12, 13, 23, 24

# The DeLorean's own lettering for the badges, plain letters for the plate.
R = .2
BADGE = {'D': [[(0, 1), (1 - R, 1), (1, 1 - R), (1, R), (1 - R, 0), (0, 0)]], 'C': [[(1, 1), (R, 1), (0, 1 - R), (0, R), (R, 0), (1, 0)]],
         'M': [[(0, 0), (0, 1), (1 - R, 1), (1, 1 - R), (1, 0)], [(.5, 1), (.5, 0)]], 'L': [[(0, 1), (0, 0), (1, 0)]],
         'E': [[(1, 1), (R, 1), (0, 1 - R), (0, R), (R, 0), (1, 0)], [(0, .5), (1, .5)]],
         'O': [[(R, 1), (1 - R, 1), (1, 1 - R), (1, R), (1 - R, 0), (R, 0), (0, R), (0, 1 - R), (R, 1)]],
         'R': [[(0, 0), (0, 1 - R), (R, 1), (1, 1)]], 'A': [[(0, 0), (0, 1), (1 - R, 1), (1, 1 - R), (1, 0)], [(0, .42), (1, .42)]],
         'N': [[(0, 0), (0, 1), (1 - R, 1), (1, 1 - R), (1, 0)]]}
PLATE = {**gto.LETTERS, 'M': [[(0, 0), (0, 1)], [(0, 1), (.5, .35)], [(.5, .35), (1, 1)], [(1, 1), (1, 0)]],
         'E': [[(0, 0), (0, 1)], [(0, 1), (.9, 1)], [(0, .5), (.75, .5)], [(0, 0), (.9, 0)]],
         'U': [[(0, 1), (0, .3), *gto.arc(.5, .3, .5, .3, 180, 360, 9), (1, 1)]]}

# The steel band in front of the bumper, from the middle to the left end.
BAND = np.array([(0, -2.183), (.093, -2.1825), (.191, -2.181), (.276, -2.179), (.37, -2.176), (.45, -2.172), (.54, -2.166), (.601, -2.162),
                 (.645, -2.158), (.689, -2.153), (.732, -2.145), (.749, -2.141), (.764, -2.135), (.778, -2.127), (.791, -2.116), (.803, -2.105),
                 (.813, -2.091), (.820, -2.077), (.826, -2.061), (.840, -2.001), (.850, -1.934)])


def coarse(V, T, k):
    """The body on a coarser grid, without the small wiring, for cars seen on the road."""
    P = V[:, :3] / k
    _, node = np.unique(V[:, :3], axis=0, return_inverse=True); node = node.ravel(); E = node[T]
    root = np.arange(node.max() + 1)
    while True:                                                    # which faces hang together
        low = root[E].min(1); new = root.copy()
        for j in range(3): np.minimum.at(new, E[:, j], low)
        new = new[new]
        if (new == root).all(): break
        root = new
    part = np.unique(root[E[:, 0]], return_inverse=True)[1].ravel()
    a, b = np.full((part.max() + 1, 3), 9.), np.full((part.max() + 1, 3), -9.)
    for j in range(3): np.minimum.at(a, part, P[T[:, j]]); np.maximum.at(b, part, P[T[:, j]])
    tag = V[T[:, 0], 6]
    T = T[(np.linalg.norm(b - a, axis=1)[part] > np.where(np.isin(tag, (MATTE_BLACK, 19)), .30, .18)) | np.isin(tag, (0, TAIL, AMBER))]
    parts, faces, n = [], [], 0
    tag = V[T[:, 0], 6]
    for t in np.unique(tag):
        U = T[tag == t]
        g = {TAIL: .005, AMBER: .005, 0: .026, GLASS: .022, CHROME: .028, MATTE_BLACK: .045, 19: .07}.get(t, .038) * k
        ids, u = np.unique(U, return_inverse=True); u = u.reshape(-1, 3); v = V[ids].astype(float)
        cell = np.unique(np.round(v[:, :3] / g), axis=0, return_inverse=True)[1].ravel()
        mean = np.stack([np.bincount(cell, v[:, j]) for j in range(3)], 1) / np.bincount(cell)[:, None]
        group = np.unique(np.c_[cell, np.round(v[:, 3:6] / 32767 * 1.4)], axis=0, return_inverse=True)[1].ravel()
        size = np.bincount(group); w = np.stack([np.bincount(group, v[:, j]) / size for j in range(8)], 1)
        w[group, :3] = mean[cell]
        w[:, 3:6] *= 32767 / np.maximum(np.linalg.norm(w[:, 3:6], axis=1, keepdims=True), 1)
        q = cell[u]; ok = (q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (q[:, 0] != q[:, 2])
        f = group[u[ok]]; f = f[np.unique(np.sort(q[ok], 1), axis=0, return_index=True)[1]]
        parts.append(np.round(w).astype("<i2")); faces.append(f + n); n += len(w)
    return np.concatenate(parts), np.concatenate(faces)


def build(V, T, k, lite):
    P, tag = V[:, :3] / k, V[T[:, 0], 6]
    Q = P[T]; lo, hi = Q.min(1), Q.max(1); c = Q.mean(1); X = np.abs(c[:, 0])
    A = np.abs(Q[:, :, 0]); xl, xh = A.min(1), A.max(1)
    box = lambda x, y, z: (xl > x[0]) & (xh < x[1]) & (lo[:, 1] > y[0]) & (hi[:, 1] < y[1]) & (lo[:, 2] > z[0]) & (hi[:, 2] < z[1])
    of = lambda *t: np.isin(tag, t)

    head = box((.350, .704), (.503, .620), (-2.045, -2.005)) & of(2, 5, 10)
    old = box((.40, .58), (.40, .452), (-2.060, -2.036)) & of(2, 5, 10)
    band = (hi[:, 2] < -1.86) & (lo[:, 1] > .39) & (hi[:, 1] < .478) & (of(2, 4, 10) | of(5) & (hi[:, 1] - lo[:, 1] > .05)) & ~old
    band |= (hi[:, 2] < -1.86) & (lo[:, 1] > .38) & (hi[:, 1] < .50) & of(2, 10) & ~old
    grille = (xh < .350) & (lo[:, 1] > .498) & (hi[:, 1] < .632) & (lo[:, 2] > -2.108) & (hi[:, 2] < -2.0155) & of(3) & (np.ptp(Q[:, :, 2], 1) + (c[:, 2] < -2.018) > 0)
    cells = box((.27, .70), (.655, .80), (1.953, 2.0145)) & of(2, 5, 11)
    script = box((.27, .70), (.500, .545), (2.059, 2.063)) & of(5)
    drop = head | old | band | grille | cells | script
    lens = box((.27, .70), (.655, .80), (1.953, 2.0145)) & of(TAIL, AMBER)

    def recolour(sel, t):
        V[T[sel].ravel(), 6] = t
    recolour(box((-1, .72), (.20, .53), (-1.93, -1.70)) & of(METAL, CHROME, CREAM), MATTE_BLACK)
    recolour(box((.18, .285), (.60, .70), (2.0, 2.03)) & of(CHROME), MATTE_BLACK)
    recolour(box((.79, .84), (.55, .59), (1.60, 1.85)) & of(AMBER), RED_LENS)                       # red at the back on American cars
    recolour((xh < .153) & (lo[:, 1] > .65) & (hi[:, 1] < .803) & (lo[:, 2] > 1.984) & (hi[:, 2] < 2.024) & of(CHROME), CREAM)
    side = of(CREAM) & (X > .69) & (c[:, 2] > .8)                                                  # steel plates behind the tubes
    recolour(side, METAL); V[T[side].ravel(), 7] = 150
    vents = of(METAL) & (c[:, 2] > 1.55) & (c[:, 1] > .70) & (X > .195) & (X < .51)
    V[T[vents].ravel(), 7] = 70                                                                     # gunmetal

    new = gto.Parts(k); out, back = np.array([0, 0, -1.]), np.array([0, 0, 1.])
    def write(font, *a, **o):
        gto.LETTERS, keep = font, gto.LETTERS
        new.write(*a, lite=lite, **o); gto.LETTERS = keep
    def rounded(x0, x1, y0, y1, r, m=5):
        q = []
        for cx, cy, s in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            w = np.radians(s + np.linspace(0, 90, 3 if lite else m)); q.append(np.stack([cx + r * np.cos(w), cy + r * np.sin(w)], 1))
        q = np.concatenate(q); return np.concatenate([q, q[:1]])

    # -------------------------------------------------------- headlamps
    W, H = .0755, .0465
    for cx, cz in ((.4375, -2.0375), (.6165, -2.0295)):
        cy = .5615
        put = lambda x, y, up: np.stack(np.broadcast_arrays(cx + x, cy + y, cz - up), -1)
        edge = lambda x, y: np.clip((np.abs(x / W) ** 6 + np.abs(y / H) ** 6) ** (1 / 6), 0, 1)
        sink = lambda x, y: -.004 - .030 * (1 - edge(x, y) ** 2)
        pitch = .0063
        x, y = np.linspace(-W, W, 13 if lite else 145), np.linspace(-H, H, 7 if lite else 17)
        wave = 0 if lite else .0008 * np.abs(np.sin(np.pi * x / pitch))[:, None]
        new.grid(put(x[:, None], y[None], sink(x[:, None], y[None]) + wave), CHROME, out)
        for i in range(-12, 12, 3 if lite else 1):
            s = (i + .5) * pitch
            if abs(s) > W * .93: continue
            g, h = s + np.linspace(-1, 1, 3) * (.0022 if lite else .0011), np.linspace(-H * .92, H * .92, 5 if lite else 13)
            new.grid(put(g[:, None], h[None], sink(g[:, None], h[None]) + .0016), HEADLAMP, out)
        for s in (() if lite else (-.5, 0, .5)):                                                    # steps moulded across the glass
            g = np.linspace(-W * .96, W * .96, 25)
            new.grid(put(g[:, None], H * s + np.array([[-.0006, .0006]]), sink(g[:, None], H * s) + .0032), METAL, out)
        a = np.linspace(0, 2 * np.pi, 9 if lite else 29)
        new.grid(np.stack([put(.0115 * np.sin(q) * np.cos(a), .0115 * np.sin(q) * np.sin(a), -.020 + .009 * np.cos(q)) for q in np.linspace(np.pi / 2, .02, 3 if lite else 6)]), CHROME, out)
        e = rounded(-W - .0045, W + .0045, -H - .0045, H + .0045, .011)
        new.rod(put(e[:-1, 0], e[:-1, 1], .0005), .0052, CHROME, out, 5 if lite else 9, closed=True)
        e = rounded(-W - .009, W + .009, -H - .009, H + .009, .013)
        new.grid(np.stack([put(e[:, 0], e[:, 1], h) for h in (-.002, -.024)]), GLOSS_BLACK, np.stack([np.c_[e - e.mean(0), 0 * e[:, 0]]] * 2))
        if not lite:
            e = rounded(-W, W, -H, H, .008)
            new.grid(np.stack([put(e[:, 0] * q, e[:, 1] * q, h) for q, h in ((1, .001), (.9, .0035), (.5, .0045), (.02, .0045))]), CLEAR, out)

    # ----------------------------------------------------------- grille
    front = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, -2.0600 - (.614 - np.asarray(y)) * .3815 + .085 * np.asarray(x) ** 2 - up), -1)
    x = np.linspace(-.345, .345, 5 if lite else 13)
    new.grid(front(x[:, None], np.array([[.4995, .6235]]), -.010), MATTE_BLACK, out)
    slats = 6 if lite else 10; step = .1215 / slats
    for i in range(slats):
        y = .5005 + step * i
        g = front(x[:, None], y + step * np.array([[.02, .10, .62, .74]]), np.array([[-.009, .0030, .0058, -.009]]))
        new.grid(g, MATTE_BLACK, out)
        new.shade = 150
        new.grid(front(x[:, None], y + step * np.array([[.50, .66]]), np.array([[.0060, .0061]])), GLOSS_BLACK, out)
        new.shade = 255
    for s in (-1, 1):
        new.grid(np.stack([np.stack([front(s * .3465, y, h) for y in (.4995, .6235)]) for h in (.004, -.045)]), MATTE_BLACK, np.array([s * 1., 0, 0]), (1,))
    write(BADGE, "DMC", lambda x, dy: front(x, .5640 + dy, .0078), (.036, .021), .011, .0036, CREAM, out, right=-1)

    # ------------------------------------------ bumper band and its lamps
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(BAND, axis=0).T))]
    def at(s, y, up=0.):
        s, y = np.broadcast_arrays(np.asarray(s, float), np.asarray(y, float))
        d = [np.interp(s + .006, seg, BAND[:, j]) - np.interp(s - .006, seg, BAND[:, j]) for j in (0, 1)]
        n = np.stack([d[1], 0 * s, -d[0]], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
        return np.stack([np.interp(s, seg, BAND[:, 0]), y, np.interp(s, seg, BAND[:, 1])], -1) + n * np.asarray(up)[..., None], n
    pitch, bar = (.0225, .0060) if lite else (.0095, .0023)
    new.shade = 215
    for s in np.arange(pitch / 2, seg[-1] - .004, pitch):
        g, n = at(s + np.array([[-bar], [bar]]), np.array([[.4035, .4755]])); new.grid(g, METAL, n)
    path = np.unique(np.r_[seg, np.linspace(0, seg[-1], 40)])
    for y in np.arange(.4085, .474, pitch):
        g, n = at(path[:, None], y + np.array([[-bar, bar]]), .0002); new.grid(g, METAL, n)
    new.shade = 255
    lampz = -2.140
    e = rounded(.4255, .5565, .4150, .4650, .006); mid = np.array([.491, .440])
    lamp = lambda q, up: np.c_[mid + (e - mid) * q, np.full(len(e), lampz - up)]
    new.grid(np.stack([lamp(1.06, .002), lamp(1.06, -.080)]), GLOSS_BLACK, np.stack([np.c_[e - mid, 0 * e[:, 0]]] * 2))
    new.grid(np.stack([lamp(1.06, .002), lamp(.99, .002)]), GLOSS_BLACK, out)
    new.grid(np.stack([lamp(q, h) for q, h in ((1, .001), (.95, .005), (.02, .006))]), AMBER, out)
    for x in np.linspace(.436, .546, 4 if lite else 12):
        new.grid(np.array([[[x + d, y, lampz - .0066] for y in (.4185, .4615)] for d in (-.0008, .0008)]), ORANGE, out)

    # -------------------------------------------------------- tail lamps
    L, lt = Q[lens], tag[lens]
    a, b, d = L[:, 0], L[:, 1], L[:, 2]
    det = (b[:, 1] - d[:, 1]) * (a[:, 0] - d[:, 0]) + (d[:, 0] - b[:, 0]) * (a[:, 1] - d[:, 1]); det = np.where(np.abs(det) < 1e-10, np.inf, det)
    def surface(x, y):
        """Height and colour of the red and amber glass at each point; tag 0 where there is none."""
        x, y = x[:, None], y[:, None]
        u = ((b[:, 1] - d[:, 1]) * (x - d[:, 0]) + (d[:, 0] - b[:, 0]) * (y - d[:, 1])) / det
        w = ((d[:, 1] - a[:, 1]) * (x - d[:, 0]) + (a[:, 0] - d[:, 0]) * (y - d[:, 1])) / det
        ok = (u > -1e-4) & (w > -1e-4) & (u + w < 1.0001) & np.isfinite(det)
        z = np.where(ok, u * a[:, 2] + w * b[:, 2] + (1 - u - w) * d[:, 2], -9.); i = z.argmax(1)
        return z[np.arange(len(z)), i], np.where(ok.any(1), lt[i], 0)
    # A fine moulded grid keeps the glass from looking like flat paint.
    fine, wide = (.0135, .0011) if lite else (.0068, .0006)
    def lines(fixed, lo, hi, upright):
        for f in fixed:
            r = np.arange(lo, hi, .0012); x, y = (np.full(len(r), f), r) if upright else (r, np.full(len(r), f))
            z, t = surface(x, y); cut = np.flatnonzero(np.diff(np.r_[0, t, 0]))
            for i, j in zip(cut[:-1], cut[1:]):
                if t[i] == 0 or j - i < 6: continue
                e = np.unique(np.linspace(i, j - 1, 2 if lite else 7).astype(int)); w = wide * np.array([-1, 1])
                g = np.array([[[x[q] + (h if upright else 0), y[q] + (0 if upright else h), z[q] + .0011] for q in e] for h in w])
                new.grid(g, RED_LENS if t[i] == TAIL else ORANGE, back)
    lines(np.arange(.336, .70, fine), .655, .80, True)
    lines(np.arange(.660, .797, fine), .330, .70, False)
    # Clear reversing lamps, the innermost column.
    slope = lambda y: 2.0077 - (y - .68) * .2473
    for y0, y1 in ((.6615, .7030), (.7135, .7500), (.7570, .7940)):
        x0, x1 = .2885, .3310
        g = lambda x, y, up: np.stack(np.broadcast_arrays(x, y, slope(np.asarray(y)) + up), -1)
        new.grid(g(np.array([[x0 - .003], [x1 + .003]]), np.array([[y0 - .003, y1 + .003]]), -.0006), GLOSS_BLACK, back)
        new.grid(g(np.array([[x0], [x1]]), np.array([[y0, y1]]), .0008), CREAM, back)
        for x in np.arange(x0 + .004, x1, .011 if lite else .0055):
            new.grid(g(np.array([[x - .0012], [x + .0012]]), np.array([[y0 + .001, y1 - .001]]), .0016), HEADLAMP, back)

    # --------------------------------------------- lettering and plate
    bumper = lambda x: np.interp(x, (-.69, -.6, -.5, -.4, -.3), (2.0398, 2.0452, 2.0498, 2.0534, 2.0561)) + .0025
    for word, cx in (("DE", -.6485), ("LOREAN", -.4390)):
        write(BADGE, word, lambda x, dy: np.array([cx + x, .522 + dy, bumper(cx + x)]), (.0335, .034), .0135, .0056, CREAM, back)
    write(PLATE, "OUTATIME", lambda x, dy: np.array([x, .727 + dy, 2.0116 - (.027 + dy) * .228 + .0026]), (.0225, .056), .0105, .0036, BLUE, (0, .22, 1))

    # New vertices go first: the game finds the calipers at the end of the list.
    keep = T[~drop]
    if lite: V, keep = coarse(V, keep, k)
    used, keep = np.unique(keep, return_inverse=True); keep = keep.reshape(-1, 3)
    W = np.concatenate([*new.V, V[used]]).astype("<i2"); U = np.concatenate([*new.T, keep + new.n]).astype(np.int64)
    note = dict(head=head, old=old, band=band, grille=grille, cells=cells, script=script, lens=lens, vents=vents)
    return W, U, dict(new=sum(map(len, new.T))) | {n: int(s.sum()) for n, s in note.items()}


def fix(path):
    lite = "-lite" in path
    b = open(path, "rb").read(); f = open(path.replace("-lite", ""), "rb").read()
    k = 1e4 if struct.unpack_from("<I", f)[0] == 827479124 else 12e3
    nv, ni = struct.unpack_from("<2I", b, 28); rest = b[36 + nv * 16 + ni * 4:]
    nv, ni = struct.unpack_from("<2I", f, 28)
    V = np.frombuffer(f, "<i2", nv * 8, 36).reshape(nv, 8).copy(); T = np.frombuffer(f, "<u4", ni, 36 + nv * 16).reshape(-1, 3).astype(np.int64)
    if (V[:, 6] == ORANGE).any():
        print(path, "already finished"); return
    if lite:
        tag = V[T[:, 0], 6]; c = V[T, :3].mean(1) / k
        # Leave out the cabin and what sits under the floor.
        inside = (np.abs(c[:, 0]) < .70) & (c[:, 1] > .25) & (c[:, 1] < 1.02) & (c[:, 2] > -.75) & (c[:, 2] < .62) & ~np.isin(tag, (0, GLASS))
        T = T[~inside]
    V, T, note = build(V, T, k, lite)
    with open(path, "wb") as h:
        h.write(b[:28] + struct.pack("<2I", len(V), T.size) + V.astype("<i2").tobytes() + T.astype("<u4").tobytes() + rest)
    print(path, note, f"now {len(T)} triangles, {len(V)} vertices")


for name in names:
    fix(name)

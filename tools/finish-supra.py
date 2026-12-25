#!/usr/bin/env python3
"""Finish the ends of the Bomex Supra.

Builds ribbed headlamp and tail lamp bowls under clear covers, amber front
indicators, an intercooler, mesh in the intakes and bonnet vents, and proper
plates. The light model for other cars is made from the full one.

  python3 tools/finish-supra.py models/supra-bomex-lite.car models/supra-bomex.car

Give the light model first, and trim the driver compartment afterwards
(tools/trim-cockpit-nose.py models/supra-bomex-cockpit.bin -1.25 .90 .84 .57 .69 .55 .90):
this takes the bumper panels that only the compartment had.
"""
import gzip
import importlib.util
import os
import struct
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]                 # the tools loaded below read no names
spec = importlib.util.spec_from_file_location("delorean", os.path.join(os.path.dirname(os.path.abspath(__file__)), "finish-delorean.py"))
dl = importlib.util.module_from_spec(spec); spec.loader.exec_module(dl)
gto, coarse = dl.gto, dl.coarse
PAINT, GLASS, GLOSS_BLACK, MATTE_BLACK, METAL, CHROME, RED_LENS, TAIL, BRAKE, HEADLAMP, CREAM, AMBER, CLEAR, ORANGE = 0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 13, 23, 24
LETTERS = {**dl.PLATE, 'B': [[(0, 0), (0, 1), (.7, 1), (.95, .85), (.95, .65), (.7, .52), (0, .52)], [(.7, .52), (1, .38), (1, .15), (.75, 0), (0, 0)]],
           'X': [[(0, 0), (1, 1)], [(0, 1), (1, 0)]]}
# Edges of the lamp openings on the left, anticlockwise from the outer end.
HEAD = np.array([(.707, .610, -1.888), (.680, .653, -1.869), (.638, .678, -1.874), (.597, .687, -1.889), (.541, .689, -1.910), (.500, .686, -1.926),
                 (.443, .687, -1.948), (.394, .682, -1.969), (.339, .658, -2.043), (.318, .610, -2.125), (.316, .555, -2.175), (.394, .537, -2.170),
                 (.447, .537, -2.157), (.500, .537, -2.140), (.561, .539, -2.103), (.591, .539, -2.083), (.640, .540, -2.039), (.712, .558, -1.929)])


def lamp_tools(new, lite, out, back):
    """Lamps and wire mesh, shared with the Skyline."""
    def bowl(x, y, r, z, slope, way, deep, ribs, lens=None, lamp=False, bulb=.2, rim=.004):
        """A round lamp: a ribbed reflector, its bulb, a chrome ring and, if asked, a coloured lens."""
        put = lambda u, v, up: np.stack(np.broadcast_arrays(x + u, y + v, z + slope[0] * np.asarray(u) + slope[1] * np.asarray(v) + way * np.asarray(up)), -1)
        a = np.linspace(0, 2 * np.pi, 17 if lite else 1 + ribs * 6); q = np.linspace(1, .03, 3 if lite else 9)[:, None]
        wave = 0 if lite else .0007 * np.abs(np.sin(ribs * a / 2)) * q
        new.grid(put(r * q * np.cos(a), r * q * np.sin(a), -.002 - deep * (1 - q ** 2) + wave), CHROME, out * -way)
        if lamp:
            for i in range(0, ribs, 3 if lite else 1):                                                    # what lights up: thin crests on the reflector
                w = 2 * np.pi * i / ribs; e = np.array([-1, 0, 1]) * (.34 if lite else .13) * 2 * np.pi / ribs
                g = np.linspace(.94, .30, 2 if lite else 6)[:, None]
                new.grid(put(r * g * np.cos(w + e), r * g * np.sin(w + e), -.002 - deep * (1 - g ** 2) + .0013), HEADLAMP, back * way)
        if lens is None:
            a = np.linspace(0, 2 * np.pi, 9 if lite else 25)
            new.grid(np.stack([put(bulb * r * np.sin(h) * np.cos(a), bulb * r * np.sin(h) * np.sin(a), -deep * .75 + bulb * r * np.cos(h)) for h in np.linspace(np.pi / 2, .02, 3 if lite else 6)]), CHROME, back * way)
        else:
            glass, line = lens
            a = np.linspace(0, 2 * np.pi, 17 if lite else 49)
            dome = lambda h: .0015 + .0075 * (1 - h ** 2)
            new.grid(np.stack([put(r * .97 * h * np.cos(a), r * .97 * h * np.sin(a), dome(h)) for h in np.linspace(1, .02, 3 if lite else 7)]), glass, back * way)
            if not lite:
                for s in np.linspace(-.86, .86, 15):                                                      # flutes moulded in the glass
                    h = np.sqrt(1 - s * s) * .97 * np.linspace(-.97, .97, 9)
                    new.grid(np.stack([put(r * (s * .97 + d), r * h, dome(np.hypot(s, h)) + .0007) for d in (-.012, .012)]), line, back * way)
                for h in (.56, .60):
                    new.rod(put(r * h * np.cos(a[:-1]), r * h * np.sin(a[:-1]), dome(h)), .0011, line, back * way, 5, closed=True)
        a = np.linspace(0, 2 * np.pi, 13 if lite else 41)[:-1]
        new.rod(put(r * np.cos(a), r * np.sin(a), .0012), rim, CHROME, back * way, 5 if lite else 8, closed=True)

    def mesh(at, x, y, pitch, bar, way, inside=lambda x, y: np.ones(np.shape(x), bool), tag_=METAL, shade=120):
        """Wire mesh over an opening, with a dark sheet behind it."""
        new.shade = shade; n = 3 if lite else 1; pitch, bar = pitch * n, bar * 1.6 if lite else bar
        for along in (0, 1):
            u, v = (x, y) if along else (y, x)
            for s in np.arange(u[0] + pitch / 2, u[1], pitch):
                e = np.arange(v[0], v[1] + 1e-9, pitch / 2); px, py = (np.full(len(e), s), e) if along else (e, np.full(len(e), s))
                ok = np.r_[False, inside(px, py), False]; cut = np.flatnonzero(np.diff(ok.astype(int)))
                for i, j in zip(cut[::2], cut[1::2]):
                    if j - i < 2: continue
                    w = np.unique(np.r_[np.arange(i, j, 6), j - 1])
                    new.grid(np.stack([at(px[w] + (d if along else 0), py[w] + (0 if along else d), .001 * along) for d in (-bar, bar)]), tag_, way)
        new.shade = 255
    return bowl, mesh


def nose_panels(V, T, k, path="models/supra-bomex-cockpit.bin", front=-1.25, supra=True):
    """Paint that the body is missing at the front and the driver compartment has."""
    raw = gzip.decompress(open(path, "rb").read()); nv, ni = struct.unpack("<2I", raw[20:28])
    v = np.frombuffer(raw, "u1", nv * 16, 28).reshape(nv, 16); U = np.frombuffer(raw, "<u4", ni, 28 + nv * 16).reshape(-1, 3).astype(np.int64)
    p = np.frombuffer(v[:, :6].tobytes(), "<i2").reshape(nv, 3) / 12000.; n = np.frombuffer(v[:, 6:9].tobytes(), "i1").reshape(nv, 3) / 127.
    q = p[U]; c = q.mean(1); m = v[U[:, 0], 9]
    uv = np.frombuffer(v[:, 10:14].tobytes(), "<i2").reshape(nv, 2)[U[:, 0]]
    stripe = (m == 91) & (uv[:, 0] > 6100) & (uv[:, 0] < 6140) & (uv[:, 1] == 504) & (np.abs(c[:, 0]) > .5) & (c[:, 1] > .5) & (c[:, 1] < .56)     # the pinstripe
    wing = (m == 91) & (uv[:, 0] > 5780) & (uv[:, 0] < 5850) & (np.abs(c[:, 0]) > .8) & (c[:, 1] > .57) & (c[:, 1] < .61)       # the seam over the wheel
    if not supra: stripe = wing = np.zeros(len(m), bool)
    key = lambda q: np.sort(np.round(q * 3000).astype(int).reshape(len(q), -1), 1)
    have = set(map(tuple, key(V[T, :3] / k)))
    want = (c[:, 2] < front) & ((m == 18) | stripe | wing)
    line = q[stripe].reshape(-1, 3)
    want[want] = [tuple(x) not in have for x in key(q[want])]
    assert want.sum() > 500 or not supra, "the driver compartment has already been trimmed"
    ids, U = np.unique(U[want], return_inverse=True)
    w = np.zeros((len(ids), 8), "<i2"); w[:, :3] = np.round((p[ids] - n[ids] * .0002) * k); w[:, 3:6] = np.round(n[ids] * 32767); w[:, 6], w[:, 7] = PAINT, 232
    return np.concatenate([V, w]), np.concatenate([T, U.reshape(-1, 3) + len(V)]), line


def build(V, T, k, lite, seam_line):
    P, tag = V[:, :3] / k, V[T[:, 0], 6]
    Q = P[T]; lo, hi = Q.min(1), Q.max(1); c = Q.mean(1); A = np.abs(Q[:, :, 0]); xl, xh = A.min(1), A.max(1); X = np.abs(c[:, 0])
    of = lambda *t: np.isin(tag, t)
    box = lambda x, y, z: (xl > x[0]) & (xh < x[1]) & (lo[:, 1] > y[0]) & (hi[:, 1] < y[1]) & (lo[:, 2] > z[0]) & (hi[:, 2] < z[1])
    def round_(x, y, r, z):
        return (np.hypot(A - x, Q[:, :, 1] - y).max(1) < r) & (lo[:, 2] > z[0]) & (hi[:, 2] < z[1])
    def recolour(sel, t, shade=None):
        V[T[sel].ravel(), 6] = t
        if shade: V[T[sel].ravel(), 7] = shade

    # ------------------------------------------------ what goes, what stays
    drop = round_(.409, .604, .0615, (-2.01, -1.93)) & of(CHROME, HEADLAMP)
    drop |= round_(.534, .601, .0365, (-2.03, -1.97)) & of(GLOSS_BLACK, CHROME)
    drop |= round_(.639, .596, .0275, (-1.96, -1.90)) & of(GLOSS_BLACK, CHROME)
    drop |= box((.553, .729), (.405, .472), (-2.17, -2.03)) & of(HEADLAMP)
    drop |= (xh < .1575) & (lo[:, 1] > .421) & (hi[:, 1] < .4575) & (hi[:, 2] < -2.15) & of(PAINT)              # bracket under the lip
    discs = [(.268, .806, .0445, HEADLAMP), (.359, .809, .0465, TAIL), (.4555, .808, .0455, TAIL), (.549, .805, .0435, AMBER)]
    drop |= round_(.485, .404, .0370, (-2.155, -2.06)) & of(GLOSS_BLACK, METAL, CHROME, HEADLAMP)                 # fog lamp
    drop |= round_(.268, .793, .0400, (2.10, 2.17)) & of(METAL)                                                    # a chip in front of the reversing lamp
    planes = []
    for x, y, r, kind in discs:
        g = round_(x, y, r, (1.98, 2.17)) & of(CHROME, TAIL, CREAM, AMBER)
        q = Q[g & of(CHROME)].reshape(-1, 3); w = np.linalg.lstsq(np.c_[np.abs(q[:, 0]) - x, q[:, 1] - y, np.ones(len(q))], q[:, 2], rcond=None)[0]
        planes.append(w); drop |= g
    drop |= (xh < .155) & (lo[:, 1] > .51) & (hi[:, 1] < .67) & (lo[:, 2] > 2.20) & of(CREAM)                     # blank plate

    outline = lambda f: HEAD[:, :2].mean(0) + (HEAD[:, :2] - HEAD[:, :2].mean(0)) * f
    def within(px, py, poly):
        ok = np.zeros(px.shape, bool); j = len(poly) - 1
        for i in range(len(poly)):
            (x0, y0), (x1, y1) = poly[i], poly[j]
            with np.errstate(divide='ignore', invalid='ignore'):
                ok ^= ((y0 > py) != (y1 > py)) & (px < (x1 - x0) * (py - y0) / (y1 - y0) + x0)
            j = i
        return ok
    shell = within(X, c[:, 1], outline(.965)) & (c[:, 2] < -1.84) & ~drop
    recolour(shell & of(GLOSS_BLACK), METAL, 95)                                                                    # smoked silver housing
    recolour(shell & of(CHROME, GLOSS_BLACK, METAL) & (c[:, 1] < .556), MATTE_BLACK)
    tail = (X > .20) & (X < .628) & (c[:, 1] > .764) & (c[:, 1] < .862) & (c[:, 2] > 1.97) & ~drop
    recolour(tail & of(GLOSS_BLACK), METAL, 80)
    chips = (X > .52) & (c[:, 1] > .507) & (c[:, 1] < .605) & (c[:, 2] < -1.52) & ~within(X, c[:, 1], outline(1.03)) & (c[:, 1] > .50)
    recolour(chips & of(GLOSS_BLACK, METAL) & (np.ptp(Q[:, :, 1], 1) < .03), PAINT, 232)                                 # torn sticker
    recolour((X > .79) & (X < .83) & (c[:, 1] > .79) & (c[:, 1] < .83) & (c[:, 2] > .6) & (c[:, 2] < .7) & of(2, 18), PAINT)
    recolour(box((.76, .835), (.50, .55), (1.77, 1.95)) & of(CREAM, CHROME), RED_LENS)                              # rear side markers

    new = gto.Parts(k); out, back = np.array([0, 0, -1.]), np.array([0, 0, 1.])
    cross = lambda x, y: np.stack(np.broadcast_arrays(x, y), -1)
    def write(text, *a, **o):
        gto.LETTERS, keep = LETTERS, gto.LETTERS
        new.write(text, *a, lite=lite, **o); gto.LETTERS = keep

    # -------------------------------------------------------- headlamps
    bowl, mesh = lamp_tools(new, lite, out, back)
    bowl(.409, .604, .0610, -1.9950, (0, 0), -1, .034, 30, lamp=True, bulb=.20)
    bowl(.534, .601, .0350, -2.0050, (0, 0), -1, .022, 20, lamp=True, bulb=.36, rim=.003)
    bowl(.639, .596, .0260, -1.9380, (0, 0), -1, .016, 16, lamp=True, bulb=.36, rim=.003)
    bowl(.485, .404, .0350, -2.1420, (0, 0), -1, .024, 20, lamp=True, bulb=.30, rim=.0035)
    if not lite:
        # The cover follows the bodywork from edge to edge of the opening.
        o = HEAD[:, :2]; m = o.mean(0); f = lambda p: np.stack([np.ones(len(p)), *(p - m).T, (p[:, 0] - m[0]) ** 2, (p[:, 0] - m[0]) * (p[:, 1] - m[1]), (p[:, 1] - m[1]) ** 2], 1)
        w = np.linalg.lstsq(f(o), HEAD[:, 2], rcond=None)[0]; e = HEAD[:, 2] - f(o) @ w; loop = np.r_[np.arange(len(o)), 0]
        rows = []
        for s in np.linspace(.99, .02, 9):
            p = m + (o - m) * s; rows.append(np.c_[p, f(p) @ w + e * s ** 2 + .003][loop])
        new.grid(np.stack(rows), CLEAR, out)

    # A strip of paint along the seam under the headlamp, where the body has holes.
    h = np.c_[np.abs(seam_line[:, 0]), seam_line[:, 1:]]; u = h[:, 0] + h[:, 2]; m = np.linspace(u.min(), u.max(), 14 if lite else 60)
    line = np.stack([np.polyval(np.polyfit(u, h[:, i], 6), m) for i in range(3)], -1)
    flow = np.gradient(line, axis=0); side = np.cross((0, 1., 0), flow); side *= np.sign(side @ (1., 0, -1.))[:, None]; side /= np.linalg.norm(side, axis=1)[:, None]
    new.shade = 232; new.grid(np.stack([line + (0, q, 0) + side * d for q, d in ((-.013, -.0030), (-.006, .0000), (.006, .0000), (.013, -.0030))], 1), PAINT, side[:, None]); new.shade = 255

    # ------------------------------------------------- front indicators
    x0, x1, y0, y1 = .565, .718, .4135, .4635
    face = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, -2.111 + (np.asarray(x) - .63) * .60 - (np.asarray(y) - .425) * .24 - up), -1)
    r = .014; q = []
    for cx, cy, s in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        w = np.radians(s + np.linspace(0, 90, 3 if lite else 6)); q.append(np.stack([cx + r * np.cos(w), cy + r * np.sin(w)], 1))
    q = np.concatenate(q); m = np.array([(x0 + x1) / 2, (y0 + y1) / 2]); loop = np.r_[np.arange(len(q)), 0]
    new.grid(np.stack([face(*(m + (q[loop] - m) * s).T, h) for s, h in ((1, .003), (.93, .0065), (.03, .0075))]), AMBER, out)
    new.rod(face(q[:, 0], q[:, 1], .0035), .0032, CHROME, out, 5 if lite else 8, closed=True)
    for x in np.linspace(x0 + .012, x1 - .012, 5 if lite else 15):
        h = np.array([y0 + .005, y1 - .005]); new.grid(np.stack([face(x + d, h, .0082) for d in (-.0009, .0009)]), ORANGE, out)
    if not lite: new.grid(np.stack([face(np.linspace(x0 + .006, x1 - .006, 9), m[1] + d, .0084) for d in (-.0008, .0008)]), ORANGE, out)

    # ------------------------------------------------ intakes and vents
    core = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, -2.124 - (np.asarray(y) - .30) * .45 - up), -1)
    new.shade = 120
    new.grid(core(np.array([[-.372], [.372]]), np.array([[.255, .452]])), MATTE_BLACK, out, (1,))
    rows = 7 if lite else 12; step = .190 / rows
    for i in range(rows):                                                                                         # intercooler tubes
        y = .258 + step * i; new.shade = 165
        new.grid(core(np.array([[-.372], [.372]]), y + step * np.array([[.08, .28, .50, .70]]), np.array([[-.004, .004, .004, -.004]])), METAL, out, (1,))
        if not lite:
            new.shade = 90                                                                                         # and the folded fins between them
            x = np.linspace(-.37, .37, 149); zig = np.where(np.arange(149) % 2, .74, 1.04)
            new.grid(np.stack([core(x, y + step * (zig + d), .0008) for d in (-.05, .05)], 1), METAL, out, (1,))
    new.shade = 255
    front = lambda x: np.interp(x, (.44, .54, .585, .63, .674, .72, .76), (-2.128, -2.112, -2.101, -2.086, -2.059, -2.030, -1.990))
    upper = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, front(x) + .020 - up), -1)
    lower = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, np.interp(x, (.44, .495, .54, .585, .63, .674, .70), (-2.154, -2.143, -2.130, -2.115, -2.096, -2.069, -2.048)) - (np.asarray(y) - .30) * .20 - up), -1)
    x = np.linspace(.545, .755, 7)[:, None]
    new.grid(upper(x, np.array([[.332, .420]]), -.012), MATTE_BLACK, out)
    mesh(upper, (.545, .755), (.334, .420), .0100, .0011, out)
    mesh(lower, (.440, .700), (.246, .320), .0100, .0011, out)
    recolour(of(CHROME) & (X > .84) & (c[:, 1] > .57) & (c[:, 1] < .69) & (c[:, 2] > .55) & (c[:, 2] < .90), PAINT, 232)  # torn scribble behind the door

    # Bonnet vents: the wire follows the bonnet, wherever there is no steel above it.
    top = (tag == PAINT) & (c[:, 1] > .62) & (c[:, 2] < -1.05) & (c[:, 2] > -2.05) & (X < .74)
    q = P[np.unique(T[top])]; f = lambda x, z: np.stack([np.asarray(x) ** (2 * i) * (np.asarray(z) + 1.6) ** j for i in range(3) for j in range(4)], -1)
    w = np.linalg.lstsq(f(q[:, 0], q[:, 2]), q[:, 1], rcond=None)[0]
    skin = top.copy(); skin[top] = c[top, 1] > (f(c[top, 0], c[top, 2]) @ w) - .015                              # the bonnet, not what is under it
    a, b, d = (Q[skin][:, j] for j in range(3)); det = (b[:, 2] - d[:, 2]) * (a[:, 0] - d[:, 0]) + (d[:, 0] - b[:, 0]) * (a[:, 2] - d[:, 2]); det = np.where(np.abs(det) < 1e-10, np.nan, det)
    def hole(x, z):
        r = np.zeros(len(x), bool)
        for i in range(len(x)):
            u = ((b[:, 2] - d[:, 2]) * (x[i] - d[:, 0]) + (d[:, 0] - b[:, 0]) * (z[i] - d[:, 2])) / det
            v = ((d[:, 2] - a[:, 2]) * (x[i] - d[:, 0]) + (a[:, 0] - d[:, 0]) * (z[i] - d[:, 2])) / det
            r[i] = not ((u > -.01) & (v > -.01) & (u + v < 1.01)).any()
        return r
    hood = lambda x, z, up=0.: np.stack(np.broadcast_arrays(x, f(x, z) @ w - .006 + up, z), -1)
    vents = (((.075, .395), (-1.815, -1.590)), ((.425, .665), (-1.790, -1.430)))
    for ex, ez in vents:
        s = np.flatnonzero((X > ex[0]) & (X < ex[1]) & (c[:, 2] > ez[0]) & (c[:, 2] < ez[1]) & ~of(PAINT) & (c[:, 1] > .60))
        drop[s[hole(X[s], c[s, 2])]] = True
    for ex, ez in vents:
        gx, gz = np.meshgrid(np.linspace(*ex, 9), np.linspace(*ez, 9), indexing='ij')
        new.shade = 90; new.grid(hood(gx, gz, -.012), MATTE_BLACK, np.array([0, 1., 0]))
        mesh(hood, ex, ez, .0120, .0012, np.array([0, 1., 0]), hole, shade=100)

    # -------------------------------------------------------- tail lamps
    for (x, y, r, kind), w in zip(discs, planes):
        lens = {TAIL: (TAIL, RED_LENS), AMBER: (AMBER, ORANGE)}.get(kind)
        bowl(x, y, r - .003, w[2] + .002, w[:2], 1, .020, 24, lens=lens, lamp=lens is None, bulb=.24, rim=.0032)
    bar = (xh < .172) & (c[:, 1] > .92) & (c[:, 1] < .955) & (c[:, 2] > 2.09) & of(CHROME, CREAM)                   # third brake lamp
    z = Q[bar][:, :, 2].max(); x = np.linspace(-.146, .146, 2)
    y = Q[bar][:, :, 1]; ym = (y.min() + y.max()) / 2
    slab = lambda x, y, up: np.stack(np.broadcast_arrays(x, y, z - .0015 - np.abs(np.asarray(x)) ** 2 * .15 + up), -1)
    x = np.linspace(-.146, .146, 9)[:, None]
    new.grid(slab(x, ym + np.array([[-.0085, -.006, .006, .0085]]), np.array([[-.004, .0022, .0022, -.004]])), TAIL, back, (1,))
    for s in np.linspace(-.140, .140, 9 if lite else 29):
        new.grid(slab(np.array([[s - .0008], [s + .0008]]), ym + np.array([[-.006, .006]]), .0030), RED_LENS, back, (1,))

    # ------------------------------------------------------------ plates
    for way, cy, z, w, h, dz in ((back, .5905, 2.2125, .1500, .0750, -.03), (out, .4000, -2.2450, .1500, .0560, 0.)):
        s = way[2]; put = lambda x, y, up: np.stack(np.broadcast_arrays(x, cy + np.asarray(y), z + dz * np.asarray(y) + s * np.asarray(up)), -1)
        new.grid(put(np.array([[-w], [w]]), np.array([[-h, h]]), .001), GLOSS_BLACK, way, (1,))
        new.grid(put(np.array([[-w], [w]]), np.array([[-h, h]]), -.002), MATTE_BLACK, -way, (1,))
        e = np.array([(-w, -h), (w, -h), (w, h), (-w, h)]); e = np.concatenate([np.linspace(e[i], e[(i + 1) % 4], 6)[:-1] for i in range(4)])
        new.rod(put(e[:, 0], e[:, 1], .001), .0035, METAL, way, 5 if lite else 8, (1,), closed=True)
        write("BOMEX", lambda x, dy: put(x, dy, .0022), (.0390, h * .95), .0140, .0052, CREAM, way, right=1 if s > 0 else -1)
        for x in () if lite else (-.105, .105):
            a = np.linspace(0, 2 * np.pi, 13)
            new.grid(np.stack([put(x + g * np.cos(a), h * .80 + g * np.sin(a), u) for g, u in ((.0055, .001), (.0045, .0035), (.0002, .004))]), CHROME, way, (1,))

    keep = T[~drop]
    if lite: V, keep = coarse(V, keep, k)
    used, keep = np.unique(keep, return_inverse=True); keep = keep.reshape(-1, 3)
    return np.concatenate([*new.V, V[used]]).astype("<i2"), np.concatenate([*new.T, keep + new.n]).astype(np.int64), dict(new=sum(map(len, new.T)), drop=int(drop.sum()), planes=np.round(planes, 3).tolist())


def lip(rest, k, lite):
    """A clean polished edge round the wheel, over the torn one."""
    nv, ni = struct.unpack_from("<2I", rest); V = np.frombuffer(rest, "<i2", nv * 8, 8).reshape(nv, 8); T = np.frombuffer(rest, "<u4", ni, 8 + nv * 16)
    ring = gto.Parts(k); a = np.linspace(0, 2 * np.pi, 33 if lite else 97)
    prof = [(.2280, .1040), (.2330, .1150), (.2380, .1235), (.2430, .1268), (.2490, .1275), (.2550, .1262), (.2600, .1200)][::2 if lite else 1]
    ring.grid(np.stack([np.stack([np.full(len(a), x), r * np.cos(a), r * np.sin(a)], -1) for r, x in prof]), 15, np.array([1., 0, 0]), (1,))
    W, U = ring.V[0].astype("<i2"), ring.T[0]
    return struct.pack("<2I", nv + len(W), ni + U.size) + W.tobytes() + V.tobytes() + U.astype("<u4").tobytes() + (T + len(W)).astype("<u4").tobytes() + rest[8 + nv * 16 + ni * 4:]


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
        T = T[~((np.abs(c[:, 0]) < .72) & (c[:, 1] > .25) & (c[:, 1] < 1.15) & (c[:, 2] > -1.0) & (c[:, 2] < 1.9) & ~np.isin(tag, (PAINT, GLASS)))]
    V, T, line = nose_panels(V, T, k)
    V, T, note = build(V, T, k, lite, line)
    with open(path, "wb") as h:
        h.write(b[:28] + struct.pack("<2I", len(V), T.size) + V.astype("<i2").tobytes() + T.astype("<u4").tobytes() + lip(rest, k, lite))
    print(path, note, f"now {len(T)} triangles, {len(V)} vertices")


if __name__ == "__main__":
    for name in names:
        fix(name)

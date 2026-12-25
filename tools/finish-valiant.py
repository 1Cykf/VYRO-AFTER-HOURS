#!/usr/bin/env python3
"""Finish the Aston Martin Valiant's front and rear.

After photographs of the road cars: round headlamps with a white ring that turns
amber, dark grille struts and a bright line round the opening, engraved wings in
place of the flat plates, a silver slotted panel across the tail with three pairs
of red blades a side (the outer pair turns amber), whole ASTON MARTIN letters, a
black VALIANT plate, dark tailpipes, carbon splitter edges and a proper high
brake lamp in the wing. The light model is made from the full one.

  python3 tools/finish-valiant.py models/aston-valiant-lite.car models/aston-valiant.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import (BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL, ellipse, finish)  # noqa: E402
spec = importlib.util.spec_from_file_location("apollo", os.path.join(HERE, "finish-apollo.py")); apollo = importlib.util.module_from_spec(spec); spec.loader.exec_module(apollo)
CARBON = 14


def wings(e, at, span, way, sides=(1,)):
    """The winged badge: black enamel between bright ribs. at(x, y, up) lays it on the bodywork."""
    s, many = span, lambda a, b: a if e.lite else b; f = lambda l: np.array(l, float) * s
    top = f([(0, .20), (.27, .20), (.30, .27), (.55, .25), (.80, .24), (1.0, .235)]); low = f([(0, -.30), (.13, -.29), (.30, -.20), (.55, -.09), (.80, .03), (.97, .15)])
    for q in (-1, 1):
        v = np.linspace(0, 1, 3)[:, None]; X, Y = low[:, 0] + (top[:, 0] - low[:, 0]) * v, low[:, 1] + (top[:, 1] - low[:, 1]) * v; e.new.grid(at(q * X, Y, .0012), GLOSS_BLACK, way, (1,))
        rib = lambda l, r, n=10: e.new.rod(at(*(apollo.along(f(l) * [q, 1], many(4, n)).T), .0016), r * s / .094, CHROME, way, many(4, 7), (1,))
        rib([(0, .20), (.27, .20), (.30, .27), (.55, .25), (1.0, .235), (.97, .15), (.55, -.09), (.30, -.20), (.13, -.29), (0, -.30)], .0013, 40)
        rib([(0, -.02), (.27, -.02), (.27, .20)], .0010, 14)
        if e.lite: continue
        for i in range(3): rib([(.27, .165 - .06 * i), (.90 - .17 * i, .185 - .072 * i)], .0008)
        for a, b in ((.05, .045), (.13, .115), (.21, .205)): rib([(a, -.02), (b, -.285 + .35 * b)], .0008, 6)


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b; right = e.c[:, 0] > 0

    # ------------------------------------------------ the wheels' carbon covers were fixed to the body: give one to the wheel
    cover = lambda z: of(CARBON) & (np.abs(e.c[:, 0]) > .94) & (np.hypot(e.Q[..., 1] - .3778, e.Q[..., 2] - z).max(1) < .303)
    front = cover(-1.3959); keep, i = np.unique(e.T[front & right], return_inverse=True); w = e.V[keep].copy(); w[:, :3] -= np.round(np.array([.8596, .3759, -1.3959]) * e.k).astype(w.dtype)
    if not lite: e.wheel = w, i.reshape(-1, 3)
    e.drop |= front | cover(1.4091); print("   wheel covers", int(front.sum()), int(cover(1.4091).sum()))

    # ------------------------------------------------ tail lamps
    blade = of(CHROME, TAIL, RED_LENS) & box(.545, .87, .636, .690, 2.05, 2.27)
    for x0, x1, y0, y1 in ((.550, .634, .668, .688), (.662, .746, .668, .688), (.774, .858, .668, .688), (.556, .640, .638, .658), (.668, .752, .638, .658), (.780, .864, .638, .658)):
        q = e.Q[blade & right & (e.X > x0) & (e.X < x1) & (e.y > y0) & (e.y < y1)].reshape(-1, 3); a, b = q[:, 0].min(), q[:, 0].max(); cy = (q[:, 1].min() + q[:, 1].max()) / 2
        x = np.linspace(a, b, 9); z = np.array([q[np.abs(q[:, 0] - i) < .016][:, 2].max() for i in x]); g = np.polyfit(x, z, 1); f = lambda x: np.polyval(g, x); lift = (z - f(x)).max()
        s = np.linspace(a - .002, b + .002, many(5, 18)); new.rod(np.c_[s, np.full(len(s), cy), f(s) + lift - .002], .0062, RED_LENS, BACK, many(6, 12)); s = np.linspace(a + .004, b - .004, many(5, 18)); new.rod(np.c_[s, np.full(len(s), cy), f(s) + lift + .0028], .0030, TAIL, BACK, many(5, 10))
        if lite: continue
        for d in (-1, 1): s = np.linspace(a - .001, b + .001, 12); new.rod(np.c_[s, np.full(12, cy + d * .0088), f(s) + lift - .006], .0011, METAL, BACK, 6)
    e.drop |= blade; e.recolour(of(TAIL) & box(.66, .82, .47, .53, 2.2, 2.3), RED_LENS)      # the bumper's reflector never lights
    e.recolour(of(CARBON) & box(0, .92, .636, .698, 2.02, 2.36), METAL); e.drop |= of(CHROME, METAL) & box(0, .19, .590, .604, 2.25, 2.33); e.drop |= of(CHROME) & box(0, .04, .64, .656, 2.28, 2.32)
    bar = np.linspace(.35, -.35, many(9, 41)); high = of(CHROME, CREAM) & box(0, .37, 1.12, 1.16, 2.34, 2.40); q = e.Q[high].reshape(-1, 3); g = np.polyfit(q[:, 0] ** 2, q[:, 1], 1); h = np.polyfit(q[:, 0] ** 2, q[:, 2], 1); e.drop |= high
    line = np.c_[bar, np.polyval(g, bar ** 2), np.polyval(h, bar ** 2)]; new.rod(line, .0062, RED_LENS, BACK, many(5, 10), (1,)); new.rod(line + [0, 0, .0048], .0026, TAIL, BACK, many(5, 8), (1,))

    # ------------------------------------------------ letters, wings and plate at the rear
    tail = box(0, .45, .75, .96, 1.9, 2.5); face = e.at(e.skin(tail & (e.y < .87), 0, .30, .77, .86, 2), BACK); old = tail & of(CHROME, METAL, MATTE_BLACK, CREAM); crest = e.at(e.skin(tail & (e.y > .86), 0, .20, .87, .96, 2), BACK); e.recolour(old, PAINT)
    e.write("ASTON MARTIN", lambda x, y: face(x, np.asarray(y) + .822, .0024), .0215, .0240, .0105, .0024, CHROME, BACK); wings(e, lambda x, y, up: crest(x, np.asarray(y) + .925, np.asarray(up) + .0022), .094, BACK)
    e.drop |= of(CREAM) & box(0, .17, .40, .59, 2.2, 2.35); at = apollo.lookup(e.Q[right & box(0, .30, .41, .59, 2.1, 2.40) & ~of(CREAM)], 1); x = np.linspace(.006, .222, 12); ys = (.450, .498, .546); Z = np.stack([at(np.c_[x, np.full(12, i)]) for i in ys]); Z = np.where(Z < 0, np.nan, Z)
    ok = np.isfinite(Z); X, Y = np.broadcast_arrays(x, np.array(ys)[:, None]); g = np.linalg.lstsq(np.c_[np.ones(ok.sum()), Y[ok] - .498, X[ok] ** 2], Z[ok], rcond=None)[0]; bend, tilt = max(0., -g[2]), g[1]; z0 = np.nanmax(Z - tilt * (Y - .498) + bend * X ** 2); print("   plate", round(z0, 3), round(tilt, 3), round(bend, 3))
    e.plate(.498, z0 + .002, tilt, bend, .2200, .0560, "VALIANT", BACK, tag=GLOSS_BLACK, ink=CREAM, frame=METAL, size=(.030, .046, .013))

    # ------------------------------------------------ dark metal: tailpipes, splitter and fin edges
    pipes = of(CHROME, METAL) & box(0, .32, .19, .39, 1.70, 2.40); e.recolour(pipes, METAL, 120); e.recolour(of(CHROME) & (box(.60, 1.1, .18, .48, 1.80, 2.36) | box(0, 1.1, .17, .19, -2.45, -1.75)), CARBON); e.recolour(of(CHROME) & box(.8, 1.15, .16, .30, -1.2, 1.2), METAL)
    if not lite:
        for cx in (.0815, .2445):
            q = e.Q[pipes & right & (np.abs(e.X - cx) < .06) & (e.z > 2.0)].reshape(-1, 3); a = np.linspace(0, 2 * np.pi, 56, endpoint=False); R = .0505; p = np.c_[cx + R * np.cos(a), .255 + R * np.sin(a)]; z = np.array([q[np.hypot(*(q[:, :2] - i).T) < .009][:, 2].max(initial=np.nan) if (np.hypot(*(q[:, :2] - i).T) < .009).any() else np.nan for i in p]); ok = np.isfinite(z); g = np.linalg.lstsq(np.c_[np.ones(ok.sum()), p[ok]], z[ok], rcond=None)[0]; new.rod(np.c_[p, np.c_[np.ones(56), p] @ g + .001], .0022, METAL, BACK, 8, closed=True)

    # ------------------------------------------------ grille: dark core, upright struts, bright line round the opening
    e.recolour(of(METAL) & box(0, .4, .30, .66, -2.30, -1.90), MATTE_BLACK, 70); slats = apollo.lookup(e.Q[of(CARBON) & right & box(0, .96, .30, .67, -2.45, -1.95)], -1)
    for x in (.0, .105, .21, .315):
        y = np.linspace(.312, .648, 60); z = slats(np.c_[np.full(60, x + .004), y]); ok = z < 0; g = np.polyfit(y[ok], z[ok], 2); y = np.linspace(.308, .650, many(4, 10)); new.grid(np.stack([np.stack([np.full(len(y), x + d), y, np.polyval(g, y) + b], -1) for d, b in ((-.0035, .07), (-.0035, .012), (.0035, .012), (.0035, .07))]), GLOSS_BLACK, OUT, (1, -1) if x else (1,))
    rim = apollo.along([(0, .2965), (.30, .2985), (.50, .3035), (.70, .3165), (.84, .3285), (.892, .345), (.918, .385), (.9245, .45), (.916, .53), (.900, .595), (.886, .627), (.862, .6465), (.84, .6495), (.70, .6435), (.56, .6355), (.51, .6355), (.47, .646), (.40, .6535), (.20, .6585), (0, .6595)], many(26, 120)); skin = apollo.lookup(e.Q[of(PAINT) & right & (e.z < -1.7)], -1)
    t = np.gradient(rim, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); z = np.min([np.where((v := skin(rim + np.c_[t[:, 1], -t[:, 0]] * d)) < 0, v, 9.) for d in (.002, .005, .008)], 0); ok = z < 0; z = np.interp(np.arange(len(z)), np.flatnonzero(ok), z[ok]); w = np.exp(-np.linspace(-2, 2, 9 if not lite else 3) ** 2); m = len(w) // 2; z = np.convolve(np.pad(z, m, mode="edge"), w / w.sum(), "valid"); new.rod(np.c_[rim, z - .001], .0036, METAL, OUT, many(5, 10))

    # ------------------------------------------------ headlamps
    cx, cy = .7475, .5770; r = np.hypot(e.X - cx, e.y - cy); near = (e.z < -2.0) & (e.z > -2.12) & (r < .092); lamp = near & of(HEADLAMP, CHROME); q = e.Q[lamp & right].reshape(-1, 3); X = np.c_[np.ones(len(q)), q[:, :2] - [cx, cy]]; w = np.ones(len(q))
    for _ in range(10): g = np.linalg.lstsq(X * w[:, None], q[:, 2] * w, rcond=None)[0]; w = np.where(q[:, 2] - X @ g > .004, .05, 1.)
    print("   headlamp plane", g.round(3)); at = e.at(lambda x, y: g[0] + g[1] * (np.asarray(x) - cx) + g[2] * (np.asarray(y) - cy), OUT); o = lambda R, n=96, x=cx, y=cy: ellipse(x, y, R, R, many(24, n)); e.drop |= lamp | (near & (r < .0855) & of(GLOSS_BLACK, MATTE_BLACK))
    a = np.linspace(0, 2 * np.pi, many(25, 97)); c, s = np.cos(a), np.sin(a); shade(90); e.dish(o(.087), (cx, cy), at, .012, GLOSS_BLACK, OUT, 6, .016); shade(255); e.wall(o(.0870), at, .001, -.018, GLOSS_BLACK, OUT, .99); e.rim(o(.0868), at, .001, .0016, METAL, OUT)
    t = np.linspace(0, np.pi, many(4, 9))[:, None]; new.grid(at(cx + (.0730 + .0068 * np.cos(t)) * c, cy + (.0730 + .0068 * np.cos(t)) * s, -.004 + .0045 * np.sin(t)), CREAM, OUT)
    e.rim(o(.0650), at, -.005, .0012, CHROME, OUT); y0 = cy + .004; new.rod(at(np.linspace(cx - .064, cx + .064, 7), np.full(7, y0), -.006), .0045, GLOSS_BLACK, OUT, many(5, 10)); new.rod(at(np.linspace(cx - .062, cx + .062, 7), np.full(7, y0), -.0025), .0011, CHROME, OUT, 6)
    P = (cx, cy + .033); e.rim(o(.0270, 48, *P), at, -.006, .0022, CHROME, OUT); shade(130); e.dish(o(.0265, 48, *P), P, at, .008, METAL, OUT, 5, .007); shade(255); e.dome(*P, .0195, .0195, at, -.012, .0100, HEADLAMP, OUT, many(11, 33))
    n = many(5, 13); u = np.linspace(-.94, .94, n); xs = cx + .0600 * u; hi = cy - .003; lo = cy - .002 - np.sqrt(np.maximum(.0600 ** 2 - (xs - cx) ** 2, 0)) * .93
    for i in range(n - 1): v = np.linspace(0, 1, many(2, 5)); X = np.stack([np.full(len(v), xs[i]), np.full(len(v), (xs[i] + xs[i + 1]) / 2), np.full(len(v), xs[i + 1])]); m = (lo[i] + lo[i + 1]) / 2; L = np.stack([b + (hi - b) * v for b in (lo[i], m, lo[i + 1])]); D = np.array([[-.010], [-.0145], [-.010]]) - .003 * v; shade(200); new.grid(at(X, L, D), CHROME, OUT); shade(255)

    # ------------------------------------------------ wings on the bonnet
    old = of(CHROME) & box(0, .12, .69, .73, -2.35, -2.25); e.drop |= old; top = apollo.lookup(np.stack([(b := e.Q[of(PAINT) & box(0, .25, .66, .80, -2.40, -2.10)])[..., 0], b[..., 2], b[..., 1]], -1), 1); u, v = np.meshgrid(np.linspace(-.11, .11, 23), np.linspace(-2.345, -2.255, 14)); H = top(np.stack([u, v], -1)); ok = H > 0; m = lambda x, z: np.stack([np.ones_like(x), z, x ** 2, z ** 2, x ** 2 * z], -1); g = np.linalg.lstsq(m(u[ok], v[ok] + 2.3), H[ok], rcond=None)[0]; k = 1 / np.hypot(1, g[1])
    wings(e, lambda x, y, up: (lambda x, z: np.stack([x, m(x, z) @ g + np.asarray(up) * k, z - 2.3 - np.asarray(up) * k * g[1]], -1))(*np.broadcast_arrays(-np.asarray(x, float), np.asarray(y, float) * k * 1.05 - .003)), .094, np.array([0, k, -k * g[1]]))
    if not lite: apollo.sharpen(e)


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE)

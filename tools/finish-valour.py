#!/usr/bin/env python3
"""Finish the Aston Martin Valour.

After the maker's photographs: the six blades on each side are the tail and
brake lamps, and the outer pair turns amber for the indicator, so all of them
sit in one line; the red piece in the bumper is only a reflector. Also the
ASTON MARTIN letters and engraved wings, the wide black VALOUR plate, three
rimmed tailpipes, and round headlamps with a white ring that turns amber. The
light model is made from the full one.

  python3 tools/finish-valour.py models/aston-valour-lite.car models/aston-valour.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import (AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, RED_LENS, TAIL, ellipse, finish)  # noqa: E402
spec = importlib.util.spec_from_file_location("apollo", os.path.join(HERE, "finish-apollo.py")); apollo = importlib.util.module_from_spec(spec); spec.loader.exec_module(apollo)


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b; right = e.c[:, 0] > 0

    # ------------------------------------------------ tail lamps: the blades themselves
    blade = of(CHROME, CREAM) & box(.545, .87, .630, .678, 2.05, 2.27)
    for x0, x1, y0, y1 in ((.550, .634, .660, .678), (.662, .746, .660, .678), (.774, .858, .660, .678), (.556, .640, .630, .648), (.668, .752, .630, .648), (.780, .864, .630, .648)):
        q = e.Q[blade & right & (e.X > x0) & (e.X < x1) & (e.y > y0) & (e.y < y1)].reshape(-1, 3); a, b = q[:, 0].min(), q[:, 0].max(); cy = (q[:, 1].min() + q[:, 1].max()) / 2; hy = np.ptp(q[:, 1]) / 2
        x = np.linspace(a, b, 9); z = np.array([q[np.abs(q[:, 0] - i) < .016][:, 2].max() for i in x]); g = np.polyfit(x, z, 1); f = lambda x: np.polyval(g, x); lift = (z - f(x)).max()
        s = np.linspace(a - .002, b + .002, many(5, 18)); new.rod(np.c_[s, np.full(len(s), cy), f(s) + lift - .002], .0062, RED_LENS, BACK, many(6, 12), flat=1.0)      # red glass
        s = np.linspace(a + .004, b - .004, many(5, 18)); new.rod(np.c_[s, np.full(len(s), cy), f(s) + lift + .0028], .0030, TAIL, BACK, many(5, 10))               # the lit blade in it
        if lite: continue
        for d in (-1, 1): s = np.linspace(a - .001, b + .001, 12); new.rod(np.c_[s, np.full(12, cy + d * .0088), f(s) + lift - .006], .0011, METAL, BACK, 6)            # thin bright lips
        for i in (a - .004, b + .004): new.rod(np.array([(i, cy - .0075, f(i) + lift - .005), (i, cy + .0075, f(i) + lift - .005)]), .0018, METAL, BACK, 6)
    e.drop |= blade; e.recolour((e.z > 1.8) & of(TAIL), RED_LENS); e.drop |= of(CHROME) & box(0, .19, .583, .593, 2.25, 2.33)

    # ------------------------------------------------ letters and wings
    tail = (e.z > 1.9) & box(0, .45, .76, .96, 1.9, 2.5); old = tail & of(CHROME) & (e.y < .85); face = e.at(e.skin(tail & (e.y < .87), 0, .30, .77, .86, 2), BACK); e.drop |= old
    e.write("ASTON MARTIN", lambda x, y: face(x, np.asarray(y) + .8155, .0016), .0205, .0225, .0118, .0019, CHROME, BACK)
    wing = tail & of(CHROME) & (e.y > .85); z = apollo.lookup(e.Q[wing], 1); e.recolour(wing, METAL, 235)

    def engrave(line, r, tag, n):
        p = apollo.along(line, n); d = z(p); ok = d > 0
        if ok.sum() > 3: d = np.interp(np.arange(n), np.flatnonzero(ok), d[ok]); new.rod(np.c_[p, d + .0004], r, tag, BACK, 6, (1,))
    if not lite:
        for sx in (-1, 1):
            for i in range(7): engrave([(sx * (.026 + .0035 * i), .9075 - .0020 * i + .0), (sx * (.088 - .0085 * i), .9320 - .0055 * i)], .00065, GLOSS_BLACK, 18)
            engrave([(sx * .020, .9345), (sx * .090, .9365)], .0010, CHROME, 18)
        engrave([(-.024, .9255), (.024, .9255)], .0042, GLOSS_BLACK, 12); engrave([(-.021, .9255), (.021, .9255)], .0014, CHROME, 12); engrave([(-.026, .9320), (.026, .9320)], .0010, CHROME, 12); engrave([(-.026, .9190), (.026, .9190)], .0010, CHROME, 12)

    # ------------------------------------------------ the black plate
    e.drop |= of(CREAM) & box(0, .17, .40, .58, 2.2, 2.35); at = apollo.lookup(e.Q[right & box(0, .36, .39, .59, 2.1, 2.36) & ~of(CREAM)], 1); x = np.linspace(.006, .262, 12); ys = (.440, .490, .540); Z = np.stack([at(np.c_[x, np.full(12, i)]) for i in ys]); bend = max(0., -float(np.polyfit(x ** 2, Z.mean(0), 1)[0])); tilt = float(np.polyfit(ys, Z.mean(1), 1)[0]); z0 = float((Z - tilt * (np.array(ys) - .49)[:, None] + bend * x ** 2).max()); print("   plate", round(z0, 3), round(tilt, 3), round(bend, 3))
    e.plate(.4900, z0 + .002, tilt, bend, .2600, .0600, "VALOUR", BACK, tag=GLOSS_BLACK, ink=CREAM, frame=METAL, size=(.034, .050, .014))

    # ------------------------------------------------ tailpipes
    for cx in (0., .0805):
        cy, R = .2435, .0350; top = float(e.Q[box(0, .125, .20, .29, 2.0, 2.4) & of(METAL, GLOSS_BLACK)][..., 2].max()); at = e.at(lambda x, y: top + 0 * (np.asarray(x) + np.asarray(y)), BACK); o = lambda f: ellipse(cx, cy, R * f, R * f, many(16, 64)); sides = (1,) if not cx else (1, -1)
        for f, up, r, tag in ((1.0, .004, .0030, CHROME), (.90, .002, .0012, METAL)): l = o(f); new.rod(at(l[:, 0], l[:, 1], up), r, tag, BACK, many(5, 10), sides, closed=True)
        a = np.linspace(0, 2 * np.pi, many(17, 65)); c, s = np.cos(a), np.sin(a); new.grid(np.stack([at(cx + R * .96 * c, cy + R * .96 * s, .004), at(cx + R * .86 * c, cy + R * .86 * s, .0012)]), METAL, BACK, sides); shade(15); new.grid(np.stack([at(cx + R * .87 * c, cy + R * .87 * s, .0010), at(cx + 0 * c, cy + 0 * s, .0008)]), MATTE_BLACK, BACK, sides); shade(255)

    # ------------------------------------------------ headlamps
    cx, cy = .7500, .5330; r = np.hypot(e.X - cx, e.y - cy); near = (e.z < -1.9) & (e.z > -2.12) & (r < .092); lamp = near & of(HEADLAMP, CHROME); q = e.Q[lamp & right].reshape(-1, 3); X = np.c_[np.ones(len(q)), q[:, :2] - [cx, cy]]; w = np.ones(len(q))
    for _ in range(10): g = np.linalg.lstsq(X * w[:, None], q[:, 2] * w, rcond=None)[0]; w = np.where(q[:, 2] - X @ g > .004, .05, 1.)
    print("   headlamp plane", g.round(3)); at = e.at(lambda x, y: g[0] + g[1] * (np.asarray(x) - cx) + g[2] * (np.asarray(y) - cy), OUT); o = lambda R, n=96, x=cx, y=cy: ellipse(x, y, R, R, many(24, n)); e.drop |= lamp | (near & (r < .084) & of(GLOSS_BLACK, MATTE_BLACK))
    a = np.linspace(0, 2 * np.pi, many(25, 97)); c, s = np.cos(a), np.sin(a); shade(90); e.dish(o(.087), (cx, cy), at, .012, GLOSS_BLACK, OUT, 6, .016); shade(255); e.wall(o(.0870), at, .001, -.018, GLOSS_BLACK, OUT, .99); e.rim(o(.0868), at, .001, .0016, METAL, OUT)
    t = np.linspace(0, np.pi, many(4, 9))[:, None]; new.grid(at(cx + (.0730 + .0068 * np.cos(t)) * c, cy + (.0730 + .0068 * np.cos(t)) * s, -.004 + .0045 * np.sin(t)), CREAM, OUT)                                                       # the ring
    e.rim(o(.0650), at, -.005, .0012, CHROME, OUT); new.rod(at(np.linspace(cx - .064, cx + .064, 7), np.full(7, .5370), -.006), .0045, GLOSS_BLACK, OUT, many(5, 10)); new.rod(at(np.linspace(cx - .062, cx + .062, 7), np.full(7, .5372), -.0025), .0011, CHROME, OUT, 6)
    P = (cx, .5660); e.rim(o(.0270, 48, *P), at, -.006, .0022, CHROME, OUT); shade(130); e.dish(o(.0265, 48, *P), P, at, .008, METAL, OUT, 5, .007); shade(255); e.dome(*P, .0195, .0195, at, -.012, .0100, HEADLAMP, OUT, many(11, 33))
    n = many(5, 13); u = np.linspace(-.94, .94, n); xs = cx + .0600 * u; lo = .5310 - (np.sqrt(np.maximum(.0600 ** 2 - (xs - cx) ** 2, 0))) * .93
    for i in range(n - 1):                                                                                                                        # fluted lower reflector
        v = np.linspace(0, 1, many(2, 5)); X = np.stack([np.full(len(v), xs[i]), np.full(len(v), (xs[i] + xs[i + 1]) / 2), np.full(len(v), xs[i + 1])]); L = np.stack([lo[i] + (.5300 - lo[i]) * v, (lo[i] + lo[i + 1]) / 2 + (.5300 - (lo[i] + lo[i + 1]) / 2) * v, lo[i + 1] + (.5300 - lo[i + 1]) * v]); D = np.array([[-.010], [-.0145], [-.010]]) - .003 * v; shade(200); new.grid(at(X, L, D), CHROME, OUT); shade(255)
    if not lite: apollo.sharpen(e)


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE)

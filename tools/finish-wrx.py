#!/usr/bin/env python3
"""Finish the Subaru WRX STI's nose and tail.

After photographs of the 2018 car: a glass projector inside the bright C of each head lamp with a fluted indicator cell beside
it, honeycomb in the grille and in the side intakes, and an orange side marker. Behind, each lamp is dark red with a lit C round
a clear fluted cell, half indicator and half reversing lamp; the rear fog lamp, the tail pipes and the number plate are made
new. The light model is made from the full one.

  python3 tools/finish-wrx.py models/subaru-wrx-sti-lite.car models/subaru-wrx-sti.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, LETTERS, MATTE_BLACK, METAL, ORANGE, OUT, RED_LENS, TAIL, finish  # noqa: E402

LETTERS['W'] = [[(0, 1), (.25, 0), (.5, .72), (.75, 0), (1, 1)]]
SILVER, DARK, MESH = 11, 18, 19                                                    # a number plate's ground, grained plastic, mesh


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; turn = np.linspace(0, 2 * np.pi, many(17, 57))
    def spin(c, profile, tag, way, lean=0.):
        """Turn (radius, height) pairs about an axis through c, along `way` and leaning outwards by `lean`; both sides of the car."""
        p = np.array(profile, float); u = p[:, :1] * np.cos(turn); h = np.broadcast_to(p[:, 1:], u.shape); C, S = np.cos(lean), np.sin(lean)
        new.grid(np.stack([c[0] + u * C + h * S, c[1] + p[:, :1] * np.sin(turn), c[2] + way[2] * (h * C - u * S)], -1), tag, np.array([S, 0, way[2] * C]))
    def fit(sel, n):
        """Smooth z(x, y) through any chosen triangles, leaning to the outermost."""
        p = e.Q[sel].reshape(-1, 3).copy(); p[:, 0] = np.abs(p[:, 0]); m0 = p[:, :2].mean(0); s = np.sign(np.median(p[:, 2])); w = np.ones(len(p)); m = lambda x, y: np.stack([((x - m0[0]) * 5) ** i * ((y - m0[1]) * 5) ** j for i in range(n + 1) for j in range(n + 1 - i)], -1)
        for _ in range(12): c = np.linalg.lstsq(m(p[:, 0], p[:, 1]) * w[:, None], p[:, 2] * w, rcond=None)[0]; d = (p[:, 2] - m(p[:, 0], p[:, 1]) @ c) * s; w = np.where(d < -.004, .05, 1.)
        print("   fitted", len(p), float(np.abs(d[w > .5]).mean().round(5))); return lambda x, y: m(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))) @ c
    def quad(tl, tr, bl, br, z, tag, way, ribs, deep):
        """A fluted lens between four corners, lying on z(x, y)."""
        u, v = np.linspace(0, 1, many(9, ribs * 8 + 1)), np.linspace(0, 1, many(3, 9))[:, None]; x, y = ((tl[i] * (1 - u) + tr[i] * u) * (1 - v) + (bl[i] * (1 - u) + br[i] * u) * v for i in (0, 1))
        shade(255); new.grid(np.stack([x, y, z(x, y) + way[2] * (0 if lite else deep * np.abs(np.sin(u * np.pi * ribs)))], -1), tag, way)
        r = np.r_[np.c_[x[0], y[0]], np.c_[x[1:-1, -1], y[1:-1, -1]], np.c_[x[-1][::-1], y[-1][::-1]], np.c_[x[1:-1, 0], y[1:-1, 0]][::-1]]; new.rod(np.c_[r, z(r[:, 0], r[:, 1])], .0014, GLOSS_BLACK, way, many(4, 8), closed=True)
    def honey(z, x0, x1, y0, y1, a, inside, r, tag, tone, sides=(1, -1)):
        """Honeycomb of flat-topped cells, side a, standing on z(x, y) wherever inside(x, y) holds."""
        shade(tone); w, h = a * 1.5, a * 3 ** .5
        for i in range(int((x1 - x0) / w) + 2):
            for j in range(int((y1 - y0) / h) + 2):
                cx, cy = x0 + i * w, y0 + (j + .5 * (i % 2)) * h; p = np.array([(cx + a * np.cos(t), cy + a * np.sin(t)) for t in np.radians((0, 60, 120, 180))])
                for k in range(3):
                    s = np.linspace(0, 1, 5)[:, None]; l = p[k] + (p[k + 1] - p[k]) * s; ok = inside(l[:, 0], l[:, 1])
                    if ok.sum() > 1: l = l[ok]; l = l[[0, -1]]; new.rod(np.c_[l, z(l[:, 0], l[:, 1])], r, tag, OUT, many(3, 5), sides)

    # ------------------------------------------------ head lamps
    c = (.7015, .6550, -1.9840); R = .0315; h = np.linspace(0, np.pi / 2, many(4, 12)); shade(255)
    spin(c, [(R + .0085, -.020), (R + .0085, .001), (R + .0065, .0050), (R + .0030, .0058), (R, .0025)], CHROME, OUT); spin(c, [(max(R * np.cos(t), .0002), .0190 * np.sin(t)) for t in h], HEADLAMP, OUT)
    e.drop |= e.of(AMBER) & e.box(.50, .63, .60, .67, -2.06, -1.98); quad((.486, .6500), (.622, .6740), (.486, .6030), (.622, .6030), lambda x, y: -2.0740 + .33 * (x - .490), CREAM, OUT, 11, .0032)
    e.recolour(e.of(AMBER) & e.box(.74, .85, .58, .76, -2.0, -1.68), ORANGE, 245)
    near = e.box(.40, .88, .54, .80, -2.25, -1.60); line = e.opening(near, .640, .668, .30, many(48, 144)); skin = e.skin(near, .44, .84, .56, .78, 5); print("   opening", line.min(0).round(3), line.max(0).round(3), "fit", e.fit)
    if e.fit[1] < .009:
        q = np.linspace(1, .001, many(4, 14))[:, None]; l = np.vstack([line, line[:1]]); m = line.mean(0); x, y = (m[i] + (l[:, i] - m[i]) * q for i in (0, 1)); shade(255); new.grid(np.stack([x, y, skin(x, y) + .0030], -1), CLEAR, OUT)

    # ------------------------------------------------ honeycomb: the grille, and the intakes under the lamps
    g = e.of(MATTE_BLACK, GLOSS_BLACK) & e.box(-1, .352, .545, .668, -2.290, -2.225); e.recolour(e.of(MATTE_BLACK) & e.box(-1, .39, .53, .68, -2.30, -2.21), MATTE_BLACK, 60)
    top, low = lambda x: np.interp(x, [0, .300, .352], [.6690, .6640, .6440]), lambda x: np.interp(x, [0, .270, .345], [.5450, .5480, .5800]); bar = lambda x, y: (y > .6085) & (y < .6370)
    face = lambda x, y: np.interp(y, [.545, .600, .645, .665], [-2.2840, -2.2835, -2.2690, -2.2600]) + .009 * (np.abs(x) / .33) ** 2
    m = g & (e.y > low(e.X)) & (e.y < top(e.X)) & ~bar(e.X, e.y) & ~((e.X < .066) & (np.abs(e.y - .614) < .036)) & (e.z > -2.2885); e.recolour(m & e.of(GLOSS_BLACK), MATTE_BLACK, 60)
    honey(face, 0, .36, .540, .672, .0135, lambda x, y: (x > -.001) & (y > low(x)) & (y < top(x)) & ~bar(x, y) & ~((np.abs(x) < .080) & (np.abs(y - .614) < .043)), .0019, DARK, 255)
    e.drop |= e.of(CHROME) & e.box(-1, .12, .25, .38, -2.30, -2.10)
    m = e.of(MESH) & e.box(.60, .82, .28, .47, -2.20, -2.02); skin = fit(m, 2); e.recolour(m, MATTE_BLACK, 70)
    honey(lambda x, y: skin(x, y) - .0030, .600, .815, .290, .470, .0135, lambda x, y: (y > .302) & (x < .802) & (y < np.interp(x, [.60, .69, .80], [.4400, .4560, .4640])) & (x > np.interp(y, [.30, .33, .44], [.636, .632, .600])), .0019, DARK, 255)

    # ------------------------------------------------ tail lamps: dark red, a lit C, and a clear fluted cell inside it
    lens = e.of(TAIL) & e.box(.49, .81, .80, 1.0, 1.77, 2.16); skin = fit(lens & e.box(.50, .755, .80, .965, 2.02, 2.16), 4)
    e.drop |= e.of(AMBER, GLOSS_BLACK) & e.box(.578, .618, .872, .920, 2.10, 2.125); e.recolour(lens, RED_LENS, 150)
    def path(p, n):
        p = np.array(p, float); 
        for _ in range(3): p = np.vstack([p[:1], *[[.75 * a + .25 * b, .25 * a + .75 * b] for a, b in zip(p[:-1], p[1:])], p[-1:]])
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t = np.linspace(0, d[-1], n); return np.stack([np.interp(t, d, p[:, i]) for i in (0, 1)], -1)
    n = many(24, 121); a = path([(.5560, .9480), (.690, .9520), (.727, .9500), (.7385, .930), (.7385, .895), (.728, .860), (.700, .838), (.650, .822), (.622, .8130)], n); b = path([(.5520, .9255), (.682, .9270), (.7010, .920), (.7030, .895), (.698, .872), (.665, .8650), (.620, .8640), (.592, .848), (.5800, .8130)], n)
    v = np.linspace(0, 1, many(3, 9))[:, None]; x, y = (a[:, i] * (1 - v) + b[:, i] * v for i in (0, 1)); shade(255); beads = 0 if lite else .0006 * np.abs(np.sin(np.arange(n) / (n - 1) * np.pi * 30)); new.grid(np.stack([x, y, skin(x, y) + .0022 + .0022 * (1 - (2 * v - 1) ** 2) + beads], -1), TAIL, BACK)
    on = lambda x, y: skin(x, y) + .0016
    quad((.5555, .9195), (.6920, .9210), (.5435, .8710), (.6920, .8720), on, CREAM, BACK, 13, .0022); quad((.5410, .8640), (.5970, .8600), (.5250, .8150), (.5740, .8150), on, HEADLAMP, BACK, 6, .0022)

    # ------------------------------------------------ rear fog lamp in the bumper, tail pipes, number plate
    e.drop |= e.of(TAIL, GLOSS_BLACK) & e.box(-1, .0425, .3500, .3900, 2.2560, 2.2660); x, y = np.linspace(-1, 1, many(7, 49)), np.linspace(0, 1, many(3, 9))[:, None]
    shade(235); new.grid(np.stack(np.broadcast_arrays(x * (.0385 + .003 * y), .3515 + .0370 * y, 2.2600 + .0040 * (1 - (2 * y - 1) ** 2) + (0 if lite else .0008 * np.cos(x * np.pi * 9))), -1), RED_LENS, BACK, (1,))
    for px in (.4890, .5845):
        e.drop |= e.of(METAL) & e.box(px - .040, px + .040, .245, .322, 2.06, 2.21); cz = 2.2140 if px < .55 else 2.2060; c = (px, .2825, cz)
        shade(255); spin(c, [(.0405, -.030), (.0405, .002), (.0395, .0045), (.0375, .0050), (.0362, .0035), (.0358, -.002)], CHROME, BACK); shade(120); spin(c, [(.0358, -.002), (.0345, -.060)], METAL, BACK); shade(45); spin(c, [(.0345, -.058), (.0002, -.058)], MATTE_BLACK, BACK)
    old = e.of(SILVER, GLOSS_BLACK, MATTE_BLACK) & e.box(-1, .160, .725, .885, 2.14, 2.210); e.drop |= old; print("   old plate", int(old.sum()))
    shade(255); e.plate(.8060, 2.1840, -.2500, .0060, .1520, .0740, "WRX STI", BACK, tag=SILVER, ink=GLOSS_BLACK, frame=GLOSS_BLACK, size=(.026, .056, .012))


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99, inside=(.60, .45, 1.10, -.60, 1.6))

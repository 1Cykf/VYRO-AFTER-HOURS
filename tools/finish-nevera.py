#!/usr/bin/env python3
"""Finish the Rimac Nevera R's lamps.

After photographs of the car at Auto Zurich 2024: one bright light line along the top of each head lamp, which turns amber as the
signal, over a satin silver frame, with two small lenses low down and the projector lit where there were dark blanks; tail
lamps in deep red glass with a thick glowing band, a fine line above it and the signal between; dark reflectors low in the
carbon, and a carbon number plate. The light model is made from the full one.

  python3 tools/finish-nevera.py models/rimac-nevera-r-lite.car models/rimac-nevera-r.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

GLASS, CARBON, AMBER = 1, 14, 13


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    def ribbon(path, half, tag, way, lift=.003, puff=.0025):
        """A glowing band along a path; its width lies across the path in the lamp's face."""
        p = np.asarray(path, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t = np.linspace(0, s[-1], many(16, 90)); q = np.stack([np.interp(t, s, p[:, i]) for i in range(3)], -1)
        for _ in range(many(1, 6)): q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
        d = np.gradient(q, axis=0); out = np.array([.25, 0, way[2] / abs(way[2])]); side = np.cross(d, out); side /= np.linalg.norm(side, axis=1)[:, None]; up = np.cross(side, d); up /= np.linalg.norm(up, axis=1)[:, None]; up *= np.sign(up[:, 2] * way[2])[:, None]
        w = half * np.sqrt(np.clip(1 - np.clip(1 - np.minimum(t, t[-1] - t) / half, 0, 1) ** 2, .03, 1)); v = np.linspace(-1, 1, many(3, 9)); new.grid(np.stack([q + side * (w * a)[:, None] + up * (lift + puff * (1 - a * a)) for a in v]), tag, way)

    # ------------------------------------------------ head lamps: the light line on top, silver frame below
    shade(255); lamp = e.of(HEADLAMP) & e.box(.53, .91, .50, .76, -2.12, -1.60); top = np.interp(e.X, [.559, .597, .654, .692, .730, .787, .844, .870], [.555, .578, .622, .648, .684, .706, .734, .736]); line = lamp & (e.y > top - .026) & (e.X < .862); print("   lamp", int(lamp.sum()), "line", int(line.sum()))
    e.recolour(lamp & ~line, METAL, 205); e.recolour(line & (e.X > .670), CREAM, 255)
    eye = lambda x0, x1, y0, y1: e.of(GLOSS_BLACK) & e.box(x0, x1, y0, y1, -2.02, -1.76)
    for x, y, r in ((.7070, .5845, .0125), (.7600, .5850, .0125), (.7935, .6400, .0190)):                                                 # two low lenses and the projector
        s = eye(x - r * 1.6, x + r * 1.6, y - r * 1.4, y + r * 1.4); z = float(np.percentile(e.Q[s][..., 2], 8)) if s.any() else -1.86; t = np.linspace(0, 2 * np.pi, many(13, 41)); g = np.linspace(.004, 1, many(3, 7))[:, None]; lean = .55; print("   eye", x, round(z, 3))
        f = lambda X, Y: z - .004 + (X - x) * lean + (Y - y) * .35; X, Y = x + r * g * np.cos(t), y + r * g * np.sin(t); new.grid(np.stack([X, Y, f(X, Y) - .006 * (1 - g ** 2)], -1), HEADLAMP, OUT); X, Y = x + r * 1.08 * np.cos(t[:-1]), y + r * 1.08 * np.sin(t[:-1]); new.rod(np.stack([X, Y, f(X, Y)], -1), r * .13, CHROME, OUT, many(5, 9), closed=True)

    # ------------------------------------------------ tail lamps: red glass, thick band, fine line, signal
    e.recolour(e.of(GLASS) & e.box(.30, .90, .68, .90, 1.75, 2.25), RED_LENS, 105); band = [(.362, .770, 2.164), (.385, .753, 2.166), (.414, .740, 2.160), (.455, .730, 2.156), (.517, .721, 2.149), (.558, .718, 2.139), (.600, .718, 2.127), (.650, .719, 2.108), (.703, .721, 2.088), (.744, .725, 2.076), (.768, .735, 2.069), (.786, .757, 2.060), (.800, .795, 2.050), (.813, .828, 2.036), (.823, .860, 2.018)]
    ribbon(band, .0080, TAIL, BACK, .0045); ribbon([(.470, .7555, 2.158), (.540, .7530, 2.140), (.620, .7520, 2.116), (.700, .7550, 2.090), (.744, .7620, 2.077), (.764, .7760, 2.070), (.780, .8050, 2.058), (.792, .8350, 2.044)], .0028, TAIL, BACK, .0040, .0010)
    ribbon([(.500, .7385, 2.152), (.560, .7362, 2.138), (.620, .7360, 2.119), (.700, .7380, 2.089), (.752, .7450, 2.073)], .0092, AMBER, BACK, .0030, .0015)

    # ------------------------------------------------ reflectors, number plate, side script
    e.recolour(e.of(TAIL) & e.box(.50, .74, .44, .49, 2.15, 2.32), RED_LENS, 150); plate = e.of(CREAM) & e.box(-1, .30, .38, .58, 2.28, 2.40); mark = e.of(GLOSS_BLACK, 3) & e.box(-1, .16, .43, .54, 2.325, 2.40); print("   plate", int(plate.sum()), "mark", int(mark.sum())); e.recolour(plate, CARBON, 255); e.recolour(mark, METAL, 235)
    side = e.of(TAIL) & (np.abs(e.z) < 1.60); print("   side script", int(side.sum())); e.recolour(side, METAL, 235)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

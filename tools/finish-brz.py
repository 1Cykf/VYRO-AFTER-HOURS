#!/usr/bin/env python3
"""Finish the Subaru BRZ's nose and tail.

After photographs of the 2013 car: a glass projector inside its light ring, the amber indicator beside it, round glass fog
lamps and a matt grille bar. Behind, clear fluted indicators next to the round red lamps, the white reversing lamp with its
red triangle under the bumper, open exhaust tips and a clean number plate. Every lamp sits under a clear cover. The light
model is made from the full one.

  python3 tools/finish-brz.py models/subaru-brz-lite.car models/subaru-brz.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, LETTERS, MATTE_BLACK, METAL, ORANGE, OUT, RED_LENS, finish  # noqa: E402

LETTERS['Z'] = [[(0, 1), (1, 1), (0, 0), (1, 0)]]
SILVER, DARK = 11, 18                                                              # a number plate's ground, and grained plastic


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; turn = np.linspace(0, 2 * np.pi, many(17, 57))
    def spin(c, profile, tag, way, lean=0.):
        """Turn (radius, height) pairs about an axis through c, along `way` and leaning outwards by `lean`; both sides of the car."""
        p = np.array(profile, float); u = p[:, :1] * np.cos(turn); h = np.broadcast_to(p[:, 1:], u.shape); C, S = np.cos(lean), np.sin(lean)
        new.grid(np.stack([c[0] + u * C + h * S, c[1] + p[:, :1] * np.sin(turn), c[2] + way[2] * (h * C - u * S)], -1), tag, np.array([S, 0, way[2] * C]))
    def cover(near, cx, cy, reach, box, up):
        """A clear lens over the hole in the paint."""
        line = e.opening(near, cx, cy, reach, many(48, 144)); skin = e.skin(near, *box, 5); print("   opening", line.min(0).round(3), line.max(0).round(3), "fit", e.fit)
        q = np.linspace(1, .001, many(4, 14))[:, None]; l = np.vstack([line, line[:1]]); m = line.mean(0); x, y = (m[i] + (l[:, i] - m[i]) * q for i in (0, 1))
        if e.fit[1] < .008: shade(255); new.grid(np.stack([x, y, skin(x, y) + up], -1), CLEAR, OUT if up < 0 else BACK)

    # ------------------------------------------------ head lamps, fog lamps, grille, side markers
    old = e.of(GLOSS_BLACK) & e.box(.652, .688, .597, .633, -1.74, -1.71); e.drop |= old; print("   projector", int(old.sum()))
    c = (.6705, .6155, -1.7480); R = .0290; h = np.linspace(0, np.pi / 2, many(4, 12)); shade(255); spin(c, [(R + .0060, -.020), (R + .0060, .001), (R + .0045, .0045), (R + .0020, .0050), (R, .002)], CHROME, OUT); spin(c, [(max(R * np.cos(t), .0002), .0185 * np.sin(t)) for t in h], HEADLAMP, OUT)
    e.drop |= e.of(GLOSS_BLACK, HEADLAMP) & e.box(.490, .515, .586, .612, -1.816, -1.800); shade(255); spin((.5010, .5975, -1.8130), [(max(.0125 * np.cos(t), .0002), .0100 * np.sin(t)) for t in h], AMBER, OUT)
    cover(e.box(.38, .84, .48, .78, -2.05, -1.45), .600, .615, .30, (.43, .79, .53, .72), -.0012)
    e.drop |= e.of(HEADLAMP) & e.box(.66, .75, .258, .347, -1.84, -1.78); f = (.7055, .3025, -1.8110)
    shade(255); spin(f, [(.0440, -.012), (.0440, .001), (.0425, .0040), (.0405, .0045), (.0390, .002)], CHROME, OUT, .50); spin(f, [(max(.0392 * np.cos(t), .0002), .0150 * np.sin(t)) for t in h], HEADLAMP, OUT, .50)
    e.recolour(e.of(GLOSS_BLACK) & e.box(-1, .56, .395, .51, -2.13, -1.92), DARK, 215); e.recolour(e.of(HEADLAMP) & e.box(.85, .90, .52, .62, -1.62, -1.44), ORANGE, 245)

    # ------------------------------------------------ tail lamps: a clear fluted cell beside the red one
    e.drop |= e.of(AMBER) & e.box(.50, .56, .74, .82, 1.85, 1.88) | e.of(GLOSS_BLACK, CHROME) & e.box(.518, .548, .764, .793, 1.863, 1.868)
    u, v = np.linspace(0, 1, many(9, 73)), np.linspace(0, 1, many(3, 9))[:, None]; mix = lambda a, b, c, d: (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v
    x, y = mix(.4700, .5560, .4890, .5560), mix(.8060, .8060, .7600, .7570); flute = 0 if lite else .0011 * np.cos(u * np.pi * 18)
    shade(255); new.grid(np.stack(np.broadcast_arrays(x, y, 1.880 - .004 * (2 * v - 1) ** 2 + flute), -1), CREAM, BACK); r = np.r_[np.c_[x[0], y[0]], np.c_[x[-1][::-1], y[-1][::-1]]]; new.rod(np.c_[r, np.full(len(r), 1.8765)], .0018, CHROME, BACK, many(4, 8), closed=True)
    cover(e.box(.38, .82, .64, .90, 1.60, 2.06), .640, .768, .26, (.43, .76, .69, .84), .0012)

    # ------------------------------------------------ under the bumper: the white lamp and its red triangle
    x, y = np.linspace(-1, 1, many(7, 61)), np.linspace(0, 1, many(3, 9))[:, None]; e.drop |= e.of(CHROME, GLOSS_BLACK, METAL) & e.box(-1, .165, .271, .338, 2.03, 2.0925); flute = 0 if lite else .0007 * np.cos(x * np.pi * 26)
    shade(255); new.grid(np.stack(np.broadcast_arrays(x * (.166 + .013 * y), .2800 + .0570 * y, 2.0865 + flute), -1), HEADLAMP, BACK, (1,))
    new.grid(np.stack(np.broadcast_arrays(x * (.0015 + .0850 * y), .2690 + .0705 * y, np.float64(2.0915)), -1), RED_LENS, BACK, (1,)); t = np.array([(-.0880, .3405, 2.0915), (.0880, .3405, 2.0915), (0, .2660, 2.0915)]); new.rod(t, .0026, CHROME, BACK, many(4, 8), (1,), closed=True)

    # ------------------------------------------------ exhaust: open round tips
    e.drop |= e.of(METAL, CHROME) & e.box(.380, .505, .225, .335, 1.975, 2.03); c = (.4437, .2790, 2.0210)
    shade(255); spin(c, [(.0480, -.060), (.0480, .001), (.0472, .0040), (.0452, .0052), (.0434, .0040), (.0428, .000)], CHROME, BACK); shade(130); spin(c, [(.0428, .000), (.0416, -.036)], METAL, BACK); shade(55); spin(c, [(.0416, -.035), (.0002, -.035)], MATTE_BLACK, BACK)

    # ------------------------------------------------ number plate
    old = e.of(SILVER, GLOSS_BLACK, MATTE_BLACK) & e.box(-1, .158, .636, .802, 1.99, 2.042); e.drop |= old; print("   old plate", int(old.sum()))
    shade(255); e.plate(.7190, 2.0225, -.2290, .0110, .1550, .0775, "BRZ", BACK, tag=SILVER, ink=GLOSS_BLACK, frame=GLOSS_BLACK, size=(.048, .074, .026))


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99, inside=(.60, .30, 1.10, -.40, 1.6))

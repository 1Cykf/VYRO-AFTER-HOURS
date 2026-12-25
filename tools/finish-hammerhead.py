#!/usr/bin/env python3
"""Finish the Hammerhead, Horizon Motorsports' 1973 Trans Am.

After photographs of the car: dark glass headlamps with a ring of LEDs that is
white for driving and turns amber for the indicator, the two ribbed red bars of
the 1973 tail lamp with prism reversing squares at their inner ends, proper
PONTIAC letters and arrowhead, the gold trumpet beside a real plate, and clean
folds in the bodywork. The light model is made from the full one.

  python3 tools/finish-hammerhead.py models/trans-am-lite.car models/trans-am.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import (BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, RED_LENS, TAIL, ellipse, finish)  # noqa: E402
spec = importlib.util.spec_from_file_location("apollo", os.path.join(HERE, "finish-apollo.py")); apollo = importlib.util.module_from_spec(spec); spec.loader.exec_module(apollo)

HOLLOW = 27
GOLD = 13      # amber-gold; far from the lamps, so it never lights


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b

    # ------------------------------------------------ headlamps
    cx, cy, R = .7085, .4705, .0785; e.drop |= (e.z < -2.2) & (np.hypot(e.X - cx, e.y - cy) < .0775) & of(GLOSS_BLACK, CHROME, HEADLAMP); o = lambda f, n=80: ellipse(cx, cy, R * f, R * f, many(20, n)); at = e.at(lambda x, y: -2.3400 + 0 * (np.asarray(x) + np.asarray(y)), OUT)
    e.wall(o(1.02), at, .004, -.012, GLOSS_BLACK, OUT, .98); e.rim(o(1.0), at, .004, .0030, METAL, OUT)                          # bezel
    e.dish(o(.985), (cx, cy), at, -.010, GLOSS_BLACK, OUT, 12, -.001)                                                       # dark domed glass
    glass = lambda r: .001 + .010 * (1 - (r / .985) ** 2)
    for a in np.linspace(0, 2 * np.pi, many(18, 40), endpoint=False): e.dome(cx + R * .845 * np.cos(a), cy + R * .845 * np.sin(a), R * .046, R * .046, at, glass(.845) - .0006, .0026, CREAM, OUT, many(6, 11))      # the ring
    if not lite:
        for f in (.93, .76): e.rim(o(f), at, glass(f), .0007, METAL, OUT)
    e.rim(o(.40, 48), at, glass(.40) - .0004, .0016, CHROME, OUT); shade(120); e.dish(o(.385, 48), (cx, cy), at, .003, METAL, OUT, 4, -glass(.4)); shade(255); e.dome(cx, cy, R * .30, R * .30, at, glass(.3) - .002, .0065, HEADLAMP, OUT, many(11, 33))
    if not lite:
        for a in np.radians((45, 135, 225, 315)): e.dome(cx + R * 1.17 * np.cos(a), cy + R * 1.17 * np.sin(a), .0035, .0035, at, -.004, .002, METAL, OUT, 9)

    # ------------------------------------------------ tail lamps: two ribbed bars
    e.drop |= of(TAIL, CHROME) & box(.42, .79, .505, .612, 2.17, 2.24); z = lambda x, y: 2.2130 - .0 * np.asarray(x) + 0 * np.asarray(y); lamp = e.at(z, BACK)
    reach = lambda y: np.interp(y, [.5165, .545, .5690, .5850, .5950, .6010, .6045], [.7785, .762, .7450, .7200, .6800, .6200, .5000])
    y = np.linspace(.5150, .6050, many(5, 13)); u = np.linspace(0, 1, 9)[:, None]; shade(110); new.grid(lamp(.4425 + (reach(y) - .4425) * u, np.broadcast_to(y, (9, len(y))), -.012), HOLLOW, BACK); shade(255)
    def bar(y0, y1, ribs):
        """A red lens with a rolled edge and fine ribs along it."""
        n = many(5, ribs * 4 + 1); v = np.linspace(0, 1, n); y = y0 + (y1 - y0) * v; edge = np.minimum(1, np.minimum(v, 1 - v) / .10); u = np.r_[0, .012, .03, np.linspace(.06, .94, many(4, 26)), .97, .988, 1][:, None]; roll = np.minimum(1, np.minimum(u, 1 - u) / .03) ** .5 * edge[None] ** .5
        x0 = .5060; up = -.010 + .0125 * roll + (0 if lite else .0007 * np.cos(2 * np.pi * ribs * v)[None] * roll); new.grid(lamp(x0 + (reach(y) - .0035 - x0) * u, np.broadcast_to(y, (len(u), n)), up), RED_LENS, BACK)
        for q in (np.arange(many(2, ribs)) + .5) / many(2, ribs): Y = y0 + .004 + (y1 - y0 - .008) * q; s = np.linspace(.012, .975, many(5, 24)); new.rod(lamp(x0 + (reach(Y) - .0035 - x0) * s, np.full(len(s), Y), .0024), many(.0042, .00135), TAIL, BACK, many(5, 6), flat=.7)      # the ribs carry the light
        w = np.array([.4475, .5010]); a, b = y0 + .0010, y1 - .0010; k = many(3, 25); m = many(3, 17); X, Y = np.meshgrid(np.linspace(*w, k), np.linspace(a, b, m), indexing="ij"); i, j = np.meshgrid(np.arange(k), np.arange(m), indexing="ij")
        new.grid(lamp(X, Y, .0008 + (0 if lite else .0016 * ((i % 2) * (j % 2)))), HEADLAMP, BACK)                                  # prism square
        for p in ([(w[0], a), (w[1], a), (w[1], b), (w[0], b)],): p = np.array(p); new.rod(lamp(p[:, 0], p[:, 1], .0008), .0019, RED_LENS, BACK, many(5, 8), closed=True)
    bar(.5200, .5570, 7); bar(.5655, .6020, 7)
    g = np.linspace(0, 1, many(8, 30)); new.rod(lamp(.4440 + (reach(.5612) - .0030 - .4440) * g, np.full(len(g), .5612), .0006), .0024, RED_LENS, BACK, many(5, 8))        # dark red spine between them
    y = np.linspace(.5165, .6040, many(12, 50)); line = np.vstack([np.c_[reach(y), y], np.c_[np.linspace(.60, .4430, many(4, 12)), np.full(many(4, 12), .6045)], [(.4430, .5165)]]); new.rod(lamp(line[:, 0], line[:, 1], .0005), .0030, GLOSS_BLACK, BACK, many(5, 10), closed=True)

    # ------------------------------------------------ letters, arrowhead, plate
    e.drop |= of(METAL, CHROME) & box(0, .22, .565, .632, 2.18, 2.23); panel = e.skin((e.z > 2.1) & box(0, .42, .55, .64, 2.1, 2.3), 0, .40, .55, .64, 2); face = e.at(panel, BACK); e.write("PONTIAC", lambda x, y: face(x, np.asarray(y) + .582, .0016), .022, .0215, .029, .0024, CHROME, BACK)
    a = np.array([(-.0075, .628), (.0075, .628), (.0045, .613), (0, .601), (-.0045, .613)]); new.rod(face(a[:, 0], a[:, 1], .0016), .0018, CHROME, BACK, many(5, 8), (1,), closed=True); new.rod(face(np.zeros(3), np.array([.624, .614, .606]), .0014), .0026, RED_LENS, BACK, many(5, 8), (1,))
    e.drop |= of(CREAM) & (e.z > 2); e.recolour(of(MATTE_BLACK) & box(0, .2, .35, .55, 2.1, 2.17), MATTE_BLACK, 90)
    e.plate(.4500, 2.1900, 0., 0., .1520, .0700, "HMRHEAD", BACK, size=(.0245, .062, .0125))
    if not lite:
        lamp2 = np.array([(-.05, .5285), (.05, .5285)]); new.rod(np.c_[lamp2, [2.190, 2.190]], .0050, GLOSS_BLACK, BACK, 10, (1,)); new.rod(np.c_[lamp2 * [.8, 1] - [0, .0035], [2.193, 2.193]], .0026, HEADLAMP, BACK, 8, (1,))

    # ------------------------------------------------ the trumpet on the left
    side = e.c[:, 0] < 0; e.drop |= side & box(.285, .335, .455, .512, 2.17, 2.25) & of(METAL, CHROME); s = np.linspace(0, 1, many(5, 16))[:, None]; a = np.linspace(0, 2 * np.pi, many(13, 49)); r, h = .0165 + .0170 * s ** 2.2, 2.205 + .085 * s; tone = GOLD
    p = lambda k: np.stack(np.broadcast_arrays(-.312 + r * k * np.cos(a), .487 + r * k * np.sin(a) - .006 * s, h), -1); new.grid(p(1.), tone, BACK, (1,)); shade(170); new.grid(p(.93), tone, BACK, (1,)); shade(255)
    f = np.linspace(0, 2 * np.pi, many(13, 49))[:-1]; new.rod(np.c_[-.312 + .0327 * np.cos(f), .481 + .0327 * np.sin(f), np.full(len(f), 2.290)], .0017, tone, BACK, many(5, 8), (1,), closed=True); shade(20); new.grid(np.stack([np.stack([-.312 + .016 * q * np.cos(a), .487 + .016 * q * np.sin(a), np.full(len(a), 2.210)], -1) for q in (0, 1)]), MATTE_BLACK, BACK, (1,)); shade(255)

    if not lite: apollo.sharpen(e)


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE)

#!/usr/bin/env python3
"""Light the GMC Sierra AT4X's lamps and finish its badges and grille like the truck's.

After photographs of the 2022-25 truck: a black grille with dark nickel bars and red letters edged in chrome; a white
line of light round two clear lenses, with amber corners outside it that flash; behind, a bright bracket round a
column of brake lamps in a smoked housing, and an inner red block for the indicator. The light model takes its
surfaces from the full one.

  python3 tools/finish-sierra.py models/gmc-sierra-at4x-lite.car models/gmc-sierra-at4x.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, AMBER, NICKEL = 28, 13, 18   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("etron", os.path.join(HERE, "finish-etron-gt.py")); etron = importlib.util.module_from_spec(spec); spec.loader.exec_module(etron); gt = etron.gt
etron.LETTERS.update({"I": [[(.5, 0), (.5, 1)]], "A": [[(0, 0), (0, .75), (.25, 1), (1, 1), (1, 0)], [(0, .4), (1, .4)]]})


def build(e):
    many, fill, kept, cover, pane, write = etron.kit(e); X, y, z = e.X, e.y, e.z; dark = e.of(GLOSS_BLACK, MATTE_BLACK)
    skin = lambda key, sel, s, order=2: kept(key, lambda: gt.skin(fill(sel), s, order)); flat = lambda level, s: lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, level + s * np.asarray(up)), -1)

    # ------------------------------------------------ badges and plates
    e.recolour(e.of(GLOSS_BLACK) & e.box(-1, .223, 1.0755, 1.1505, -2.96, -2.9365), RED_LENS, 255)
    e.recolour(dark & e.box(.437, .477, .908, .925, -2.868, -2.8595), RED_LENS, 255); e.recolour(dark & e.box(.628, .699, .843, .872, 2.7775, 2.784), RED_LENS, 255)
    e.recolour(e.box(-1, .15, .64, .73, -3, -2.9) & e.of(CREAM), GLOSS_BLACK); e.recolour(e.box(-1, .15, .66, .73, 2.7, 2.9) & e.of(CREAM), GLOSS_BLACK)
    write("SIERRA", flat(2.7885, 1), -.120, .682, .030, .034, .0420, .0032, METAL, 235, BACK); write("SIERRA", flat(-2.9565, -1), .120, .654, .030, .034, .0420, .0032, METAL, 235, OUT, -1)

    # ------------------------------------------------ grille
    face = e.box(-1, .705, .80, 1.34, -3, -2.60) & e.of(NICKEL); nose = face & ((e.Q[..., 1].max(1) > 1.2330) | (np.abs(e.Q[..., 0]).max(1) > .6620)); e.recolour(nose, GLOSS_BLACK, 110); e.recolour(face & ~nose, METAL, 105)

    # ------------------------------------------------ headlamps
    unit = e.box(.684, .946, .875, 1.27, -2.80, -2.44); line = unit & e.of(HEADLAMP) & ((X > .855) | (y > 1.205) | (y < 1.03)); lens = unit & e.of(HEADLAMP) & ~line
    e.recolour(unit & e.of(NICKEL), GLOSS_BLACK, 90); e.recolour(line, CREAM, 255); e.recolour(lens, HEADLAMP, 225)
    e.recolour(unit & e.of(CHROME) & (X < .845) & (y > 1.036) & (y < 1.193), METAL, 120); e.recolour(unit & e.of(CHROME) & (X > .885), METAL, 175)
    low = skin("low", e.box(.725, .840, 1.04, 1.10, -2.80, -2.60) & e.of(CHROME, METAL, GLOSS_BLACK), -1, 1)
    for a, b in ((.8245, .7850), (.7810, .7400)): pane(low, [(a, 1.0500), (a, 1.0915)], [(b, 1.0500), (b, 1.0915)], HEADLAMP, 150, OUT, .002, (5, 4))
    side = kept("side", lambda: cover(e.box(.898, .940, .995, 1.245, -2.66, -2.45) & e.of(GLOSS_BLACK, METAL, AMBER), -1, 3))
    pane(side, [(.9045, 1.2010), (.9045, 1.2380)], [(.9330, 1.2010), (.9235, 1.2380)], AMBER, 255, OUT, .0030, (6, 5)); pane(side, [(.9035, 1.0050), (.9035, 1.0380)], [(.9100, 1.0050), (.9210, 1.0380)], AMBER, 255, OUT, .0075, (6, 5))
    e.recolour(e.box(.815, .880, .695, .755, -2.76, -2.70) & e.of(CHROME), HEADLAMP, 235)

    # ------------------------------------------------ tail lamps
    if e.lite: e.drop |= e.box(.825, .962, .94, 1.36, 2.57, 2.79) & e.of(TAIL, STOP)   # made again with fewer facets
    lamp = e.box(.825, .962, .94, 1.36, 2.57, 2.78) & e.of(TAIL); glass = kept("tail", lambda: cover(lamp & (X < .938) & (z > 2.66), 1, 4)); e.recolour(lamp, RED_LENS, 95)
    way = np.array([(.836, 1.3215), (.908, 1.3215), (.9210, 1.3165), (.9285, 1.3040), (.9315, 1.200), (.9300, 1.080), (.9180, 1.010), (.9060, .9760), (.8960, .9680), (.850, .9660)]); d = np.r_[0, np.cumsum(np.hypot(*np.diff(way, axis=0).T))]
    t = np.unique(np.r_[d, np.linspace(0, d[-1], many(14, 60))]); p = np.stack([np.interp(t, d, way[:, c]) for c in (0, 1)], -1); n = np.gradient(p, axis=0); n = np.stack([-n[:, 1], n[:, 0]], -1) / np.hypot(*n.T)[:, None]
    across = np.array([-1, -.8, 0, .8, 1]); at = p[:, None] + n[:, None] * across[:, None] * .0052; e.new.grid(glass(at[..., 0], at[..., 1], .0035 - .003 * (np.abs(across) == 1)), TAIL, BACK)
    edge = lambda h: np.interp(h, [.990, 1.080, 1.200, 1.300], [.8990, .9150, .9190, .9180]); start = lambda h: np.interp(h, [.990, 1.080, 1.200, 1.300], [.8870, .8980, .9000, .9000])
    count = many(6, 13); step = .2860 / count
    for i in range(count): a = 1.0080 + i * step; b = a + step * .60; pane(glass, [(start(a), a), (start(b), b)], [(edge(a), a), (edge(b), b)], STOP, 235, BACK, .0035, (4, 4))
    for a, b in ((1.1120, 1.1600), (1.1660, 1.2140), (1.2200, 1.2650)): pane(glass, [(.8430, a), (.8430, b)], [(.8840, a), (.8840, b)], TAIL, 110, BACK, .0075, (5, 5))


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99, inside=(.68, .55, 1.70, -.95, .65))

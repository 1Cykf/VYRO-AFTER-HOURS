#!/usr/bin/env python3
"""Give the GMC Yukon Denali its chrome and light its lamps like the car's.

After photographs of the 2021 car: a chrome grille, bumper bars, fog lamp wedges, tailgate bar and pipes; a white
line of light round three clear lenses in front; behind, a column of brake cells with bright edges in a deep red
glass and, beside the tailgate, the ribbed clear strip that flashes amber. The light model takes its surfaces from
the full one.

  python3 tools/finish-yukon.py models/gmc-yukon-lite.car models/gmc-yukon.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP = 28   # a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("etron", os.path.join(HERE, "finish-etron-gt.py")); etron = importlib.util.module_from_spec(spec); spec.loader.exec_module(etron); gt = etron.gt
BRAKE = 9


def build(e):
    lite, shade, new = e.lite, e.shade, e.new; many, fill, kept, cover, pane, write = etron.kit(e); X, y, z = e.X, e.y, e.z
    skin = lambda key, sel, s, order=2: kept(key, lambda: gt.skin(fill(sel), s, order)); black = e.of(GLOSS_BLACK, 2)

    # ------------------------------------------------ tailgate and rear bumper
    e.recolour(black & e.box(-1, .53, 1.2235, 1.33, 2.505, 2.62), CHROME); e.recolour(black & e.box(-1, .56, .858, .888, 2.54, 2.60), CHROME)
    e.recolour(e.box(.12, .23, 1.21, 1.23, 2.49, 2.55) & e.of(TAIL), GLOSS_BLACK, 90)
    e.recolour(black & e.box(-1, .86, .6385, .668, 2.40, 2.66) & ((X > .30) | (y > .654)), CHROME)
    for x in (.595, .7195):
        r = np.hypot(np.abs(e.Q[..., 0]) - x, e.Q[..., 1] - .4735).max(1); pipe = e.box(x - .05, x + .05, .424, .523, 2.355, 2.61) & e.of(MATTE_BLACK) & (r < .0505)
        e.recolour(pipe, CHROME); e.recolour(pipe & (r < .037), GLOSS_BLACK, 40)
    mark = e.box(.50, .78, .59, .632, 2.50, 2.63); eye = skin("mark", mark & e.of(TAIL), 1); e.recolour(mark & e.of(TAIL, BRAKE), RED_LENS, 170)
    pane(eye, [(.546, .6015), (.522, .6250)], [(.764, .6010), (.757, .6250)], RED_LENS, 235, BACK, .0035, (5, 4))

    # ------------------------------------------------ tail lamps
    if lite: e.drop |= e.box(.780, .882, 1.03, 1.375, 2.36, 2.54) & e.of(TAIL, CREAM)   # made again with fewer facets
    edges = [(.787, 1.3655), (.832, 1.3655), (.846, 1.3590), (.8755, 1.300), (.8755, 1.100), (.8725, 1.069), (.8600, 1.0545), (.790, 1.0405)], [(.787, 1.3495), (.803, 1.3490), (.811, 1.3430), (.8355, 1.298), (.8355, 1.099), (.8280, 1.0920), (.790, 1.0790)]
    path = np.concatenate([np.stack([np.interp(np.linspace(0, len(r) - 1, 400), range(len(r)), [p[c] for p in r]) for c in (0, 1)], -1) for r in edges])
    lamp = e.box(.77, .95, .985, 1.41, 2.25, 2.52); cell = lamp & e.of(BRAKE) & (X < .885); ridge = lamp & e.of(TAIL) & (z > 2.40); ridge[ridge] = [np.hypot(*(path - (a, b)).T).min() < .004 for a, b in zip(X[ridge], y[ridge])]; glass = kept("cells", lambda: cover(ridge, 1, 3)); ribs = skin("ribs", e.box(.780, .834, 1.075, 1.352, 2.44, 2.505) & e.of(HEADLAMP), 1); e.recolour(lamp & e.of(TAIL), RED_LENS, 150)
    e.recolour(lamp & e.of(BRAKE) & ~cell, TAIL, 150); e.recolour(cell, STOP, 235); e.recolour(e.box(.52, .77, 1.355, 1.41, 2.40, 2.52) & e.of(TAIL), RED_LENS, 170)
    shade(255)
    def line(run, r=.0024, closed=False):
        p = np.array(run, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; t = np.unique(np.r_[d, np.linspace(0, d[-1], many(8, 30))]); p = np.stack([np.interp(t, d, p[:, c]) for c in (0, 1)], -1)
        new.rod(glass(p[:, 0], p[:, 1], .0015), r, TAIL, BACK, many(4, 7))
    for run in edges: line(run)
    for h in (1.2975, 1.2490, 1.1995, 1.1450, 1.0940): line([(.8355, h), (.8750, h)], .0017)
    strip = e.box(.780, .834, 1.075, 1.352, 2.38, 2.505); e.drop |= strip & e.of(HEADLAMP); e.recolour(strip & e.of(MATTE_BLACK, CHROME), METAL, 120)
    n = many(4, 8); step = .0405 / n; top = lambda x: np.interp(x, [.80, .8300], [1.3420, 1.2960]); low = lambda x: np.interp(x, [.788, .830], [1.0850, 1.1000])
    for i in range(n):
        a = .7885 + i * step; b = a + step * .78; pane(ribs, [(a, low(a)), (a, top(a))], [(b, low(b)), (b, top(b))], CREAM, 215, BACK, .0020, (4, 5))

    # ------------------------------------------------ grille, bumper and fog lamps
    mouth = e.box(-1, .665, .715, 1.258, -2.66, -2.44); badge = e.box(-1, .275, 1.003, 1.140, -2.66, -2.595); camera = e.box(-1, .021, .975, 1.0035, -2.66, -2.585)
    e.recolour(mouth & e.of(MATTE_BLACK), GLOSS_BLACK, 45); e.recolour(mouth & black & ~camera, CHROME); e.recolour(badge & e.of(MATTE_BLACK), GLOSS_BLACK, 90); e.recolour(badge & e.of(RED_LENS), RED_LENS, 255)
    e.recolour(e.box(-1, .60, .32, .47, -2.72, -2.35) & e.of(HEADLAMP), CHROME); e.recolour(black & e.box(.600, .935, .490, .732, -2.57, -2.32) & ~e.box(.66, .70, .665, .69, -2.6, -2.4), CHROME)
    fog = skin("fog", e.box(.811, .878, .545, .704, -2.345, -2.300) & e.of(MATTE_BLACK), -1)
    for a, b in ((.5530, .5895), (.5955, .6290), (.6355, .6610), (.6670, .6975)): pane(fog, [(.8765, a), (.8765, b)], [(.8320, a), (.8280, b)], HEADLAMP, 255, OUT, .0060, (4, 4))

    # ------------------------------------------------ headlamps
    head = e.box(.64, .945, .875, 1.205, -2.48, -2.12) & e.of(HEADLAMP); outer = head & (X > .905); upper = head & (y > 1.1815) & (X < .905); e.recolour(head & ~outer & ~upper, CREAM); e.recolour(outer, HEADLAMP, 170); e.recolour(upper, HEADLAMP, 120)
    for i, (a, b) in enumerate(((1.0935, 1.1350), (1.0205, 1.0620), (.9475, .9890))):
        at = skin("lens%d" % i, e.box(.755, .882, a - .008, b + .008, -2.42, -2.15) & e.of(GLOSS_BLACK), -1, 1); pane(at, [(.8690, a), (.8690, b)], [(.8235, a), (.8235, b)], HEADLAMP, 235, OUT, .0010, (5, 4)); pane(at, [(.8195, a), (.8195, b)], [(.7740, a), (.7740, b)], HEADLAMP, 150, OUT, .0010, (5, 4))


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99, inside=(.70, .50, 1.70, -1.00, 1.70))

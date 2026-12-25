#!/usr/bin/env python3
"""Light the Mercedes-Maybach S-Class's lamps like the car's.

After photographs of the Z223: a line of light across the top of each headlamp that turns down beside the grille, with
three lit bars between dark lenses; behind, a bright bar and a sweep round the lower corner in a deep red glass, brake
lamps under the bar and the indicator over it. The upper body is painted in the lamps' cream, so everything that
signals here wears the amber tag instead. The light model takes its surfaces from the full one.

  python3 tools/finish-maybach-s.py models/mercedes-maybach-s-lite.car models/mercedes-maybach-s.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, AMBER = 28, 13   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, METAL, OUT, PAINT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("etron", os.path.join(HERE, "finish-etron-gt.py")); etron = importlib.util.module_from_spec(spec); spec.loader.exec_module(etron); gt = etron.gt
etron.LETTERS["6"] = [[(1, 1), (0, 1), (0, 0), (1, 0), (1, .5), (0, .5)]]; etron.LETTERS["0"] = etron.LETTERS["O"]


def build(e):
    lite, shade, new = e.lite, e.shade, e.new; many, fill, kept, cover, pane, write = etron.kit(e); X, y, z = e.X, e.y, e.z

    # ------------------------------------------------ tail lamps
    lamp = e.box(.27, .858, .815, .955, 2.20, 2.67) & e.of(RED_LENS, TAIL, 9); e.recolour(lamp, RED_LENS, 70); glass = kept("tail", lambda: cover(lamp, 1, 4)); line = lambda x: np.interp(x, [.30, .575, .70], [.936, .861, .828])
    for left, right in (([(.505, .8870), (.478, .9080)], [(.5735, .8870), (.5830, .9080)]), ([(.6000, .8870), (.6095, .9080)], [(.806, .8870), (.814, .9080)])): pane(glass, left, right, TAIL, 235, BACK, .0075)
    pane(glass, [(.680, .8345), (.715, .8350), (.752, .8455), (.782, .8600), (.806, .8790), (.823, .8970), (.829, .9090), (.818, .9240), (.802, .9390)], [(.688, .8285), (.728, .8250), (.768, .8330), (.803, .8500), (.829, .8710), (.846, .8940), (.851, .9090), (.840, .9270), (.822, .9400)], TAIL, 235, BACK, .0035, (5, 18))
    pane(glass, [(.6060, .8640), (.6105, .8750)], [(.770, .8640), (.784, .8750)], STOP, 225, BACK, .0035)
    n = many(5, 9); step = .186 / n
    for i in range(n): x = .616 + i * step; pane(glass, [(x, .9190), (x + .007, .9350)], [(x + step * .80, .9190), (x + step * .80 + .007, .9350)], AMBER, 70, BACK, .0035, (4, 4))
    pane(glass, [(.352, .9330), (.336, .9390)], [(.420, .9330), (.423, .9390)], STOP, 225, BACK, .0035); pane(glass, [(.402, .9140), (.380, .9265)], [(.415, .9140), (.421, .9265)], METAL, 170, BACK, .0035)

    # ------------------------------------------------ headlamps
    head = e.box(.535, .905, .640, .815, -2.66, -2.10) & ~e.of(PAINT, CREAM); face = head & e.of(HEADLAMP); bar = np.interp(X, [.55, .5745, .5750, .60, .66, .70, .80, .87], [.60, .68, .7290, .7330, .7440, .7530, .7755, .7850])
    pill = face & (((X > .640) & (X < .665) & (y > .699) & (y < .741)) | ((X > .759) & (X < .784) & (y > .721) & (y < .764)) | ((X > .863) & (X < .891) & (y > .743) & (y < .790)))
    front = kept("head", lambda: cover(head, -1)); e.recolour(face, GLOSS_BLACK, 95); e.recolour(face & (y < .700) & (y < np.interp(X, [.60, .70, .80, .86, .90], [.668, .660, .671, .686, .735])), METAL, 130); e.recolour(face & (y > bar), AMBER, 255); e.recolour(pill, AMBER, 255)
    for left, right in (([(.798, .7345), (.795, .7560), (.797, .7690)], [(.857, .7420), (.861, .7640), (.852, .7760)]), ([(.808, .6830), (.806, .7060)], [(.861, .6930), (.857, .7150)]),
                        ([(.690, .6830), (.675, .7000), (.673, .7200), (.692, .7430), (.712, .7510)], [(.752, .6830), (.763, .6900), (.761, .7150), (.755, .7400), (.744, .7560)]), ([(.590, .6880), (.581, .7010), (.587, .7180)], [(.637, .6970), (.638, .7140), (.624, .7290)])):
        mid = np.mean(left + right, 0); grow = lambda run: [tuple(mid + (np.array(p) - mid) * 1.10) for p in run]
        pane(front, grow(left), grow(right), METAL, 105, OUT, .0030, (5, 9)); pane(front, left, right, HEADLAMP, 150, OUT, .0055, (5, 9))

    # ------------------------------------------------ the plate's recess and the model's name
    e.recolour(e.box(-1, .160, .74, .915, 2.42, 2.75) & e.of(CHROME), GLOSS_BLACK, 85)
    lid = kept("lid", lambda: gt.skin(fill(e.box(.36, .60, .978, 1.020, 2.40, 2.72) & e.of(CREAM)), 1, 2)); write("S 680", lid, .4200, .9870, .0190, .0180, .0290, .0021, CHROME, 235, BACK)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99)

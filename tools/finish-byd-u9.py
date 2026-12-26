#!/usr/bin/env python3
"""Finish the Yangwang U9's lamps, badges and tyres after photographs of the car.

The tail lamp becomes the real car's full-width row of fine red ribs over one thin line, with amber cells between the outer ribs;
the claw-shaped head lamps get a clean running light, a crisp brow and four framed projectors; the dark YANGWANG U9 plate goes in.

  python3 tools/finish-byd-u9.py models/byd-yangwang-u9-lite.car models/byd-yangwang-u9.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, OUT, TAIL, finish  # noqa: E402


def build(e):
    shade = e.shade
    # ------------------------------------------------ tail lamp: ribs, line and amber cells
    band = e.box(-1, .94, .755, .945, 1.90, 2.46) & e.of(GLOSS_BLACK, TAIL, CREAM); e.recolour(band & e.of(TAIL, CREAM), GLOSS_BLACK, 60)
    low, top = (lambda x: np.interp(x, [.07, .45, .66, .80, .90], [.8600, .8560, .8460, .8350, .8250])), (lambda x: np.interp(x, [.07, .45, .66, .80, .90], [.9190, .9130, .9040, .8950, .8860]))
    x = np.arange(.0800, .8650, .0165 * (2 if e.lite else 1)); shade(255)
    for q in x: e.ribbon([(q, low(q)), (q + .0030, top(q))], .0020, TAIL, band, BACK, .0030, step=.030, across=2)
    line = np.linspace(.055, .8800, 60); e.ribbon(np.c_[line, np.interp(line, [.05, .27, .45, .60, .70, .80, .88], [.8260, .8230, .8180, .8110, .8040, .7950, .7870])], .0032, TAIL, band, BACK, .0030)
    shade(105); c = np.arange(.6905, .8500, .0165)
    for q in c: e.ribbon([(q - .0010, low(q) + .003), (q + .0020, top(q) - .003)], .0052, AMBER, band, BACK, .0022, step=.030, across=2)
    shade(255); e.recolour(e.box(.56, .70, .70, .757, 2.1, 2.45) & e.of(CREAM), CHROME)
    tail = e.box(-1, .30, .56, .80, 2.30, 2.50); y = np.array([.640, .665, .690]); z = e.hit(0 * y + .10, y, tail, True); k = np.polyfit(y, z, 1); print("   plate", z.round(3))
    e.plate(.6620, np.polyval(k, .6620) + .006, k[0], .03, .1650, .0420, "YANGWANG U9", BACK, tag=GLOSS_BLACK, ink=CHROME, frame=CHROME, size=(.0165, .0270, .0085))

    # ------------------------------------------------ head lamps
    lamp = e.box(.38, .96, .34, .78, -2.4, -1.75); face = lamp & e.of(GLOSS_BLACK, HEADLAMP, CREAM); e.recolour(lamp & e.of(HEADLAMP), GLOSS_BLACK, 60)
    e.ribbon([(.852, .7475), (.890, .7480), (.9060, .7400), (.9140, .7200), (.9160, .6900), (.9160, .6500), (.9120, .6000), (.9070, .5500), (.8990, .5050), (.8860, .4620), (.8720, .4350), (.8520, .4170), (.8200, .4060), (.7500, .3920), (.6700, .3745), (.5980, .3610)], [.0068, .0072, .0072, .0072, .0072, .0072, .0060], CREAM, face, OUT, .0035)
    e.ribbon([(.8450, .7440), (.8000, .7290), (.7000, .6940), (.6000, .6530), (.5000, .6070), (.4120, .5680)], [.0062, .0062, .0052, .0030], HEADLAMP, face, OUT, .0070)
    for x, y, w, h in ((.8050, .6480, .0300, .0140), (.6850, .6160, .0240, .0125), (.5880, .5970, .0175, .0100), (.5300, .5850, .0120, .0080)): e.lens(x, y, w, h, HEADLAMP, face, OUT)

    def turn(W):
        letters = W[:, 6] == CREAM; print("   tyre lettering", int(letters.sum())); W[letters, 6] = 6; W[letters, 7] = np.median(W[W[:, 6] == 6, 7]); return W   # its white print was torn
    e.turn = turn


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 9)

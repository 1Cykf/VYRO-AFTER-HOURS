#!/usr/bin/env python3
"""Finish the 2023 GMC Canyon AT4X's lamps and wheels after photographs of the truck: dark red tail lamps with one bright C-shaped
line, projectors in the head and fog lamps, a red high stop lamp, and wheels that stand square on their axles.

  python3 tools/finish-gmc-canyon.py models/gmc-canyon-at4x-lite.car models/gmc-canyon-at4x.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import BACK, CHROME, CLEAR, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, OUT, RED_LENS, TAIL, finish, upright  # noqa: E402


def build(e):
    shade = e.shade
    # ------------------------------------------------ tail lamps
    lamp = e.box(.75, .94, .84, 1.21, 2.42, 2.61) & e.of(TAIL); e.recolour(lamp, RED_LENS, 135)
    e.ribbon([(.7740, 1.1760), (.8400, 1.1755), (.8620, 1.1640), (.8820, 1.1300), (.8950, 1.0800), (.8985, 1.0200), (.8960, .9600), (.8880, .9080), (.8720, .8740), (.8500, .8640), (.7740, .8640)], .0078, TAIL, lamp, BACK, .0035)
    e.ribbon([(.8560, 1.0400), (.8570, .9500), (.8500, .9080), (.8360, .8960), (.7740, .8950)], .0036, TAIL, lamp, BACK, .0035)
    high = e.box(-1, .23, 1.71, 1.80, .85, .91); e.recolour(high & e.of(CLEAR) & (e.X < .125), RED_LENS, 235); e.recolour(high & e.of(CHROME), GLOSS_BLACK, 90)
    # ------------------------------------------------ projectors
    dark = e.box(.74, .86, .85, .98, -2.60, -2.30) & e.of(GLOSS_BLACK, MATTE_BLACK, 18); e.lens(.8050, .9230, .0270, .0270, HEADLAMP, dark, OUT, power=1.)
    fog = e.box(.44, .56, .60, .68, -2.66, -2.60) & e.of(CHROME); e.lens(.5000, .6415, .0230, .0150, HEADLAMP, fog, OUT, power=.8)
    stand = e.whole.copy(); e.turn = lambda W: upright(W, e.k, stand)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 9)

#!/usr/bin/env python3
"""Finish the Cadillac CT5-V Blackwing's lamps and badges after photographs of the car: clear projector cells, unbroken light bars,
amber side markers, a clean plate, crest and V badge, and unlit reflectors in the rear bumper.

  python3 tools/finish-cadillac-blackwing.py models/cadillac-ct5v-blackwing-lite.car models/cadillac-ct5v-blackwing.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL, finish, upright  # noqa: E402


def build(e):
    shade = e.shade; right = lambda: e.c[:, 0] > 0
    # ------------------------------------------------ head lamps
    e.recolour(e.box(.53, .797, .61, .735, -2.30, -1.95) & e.of(HEADLAMP, CREAM, CHROME, METAL, 18), GLOSS_BLACK, 95); lamp = e.box(.53, .84, .61, .80, -2.30, -1.70) & e.of(GLOSS_BLACK, MATTE_BLACK)
    for x, y in ((.5950, .6680), (.6500, .6745), (.7050, .6815), (.7560, .6900)): e.lens(x, y, .0205, .0150, HEADLAMP, lamp, OUT, power=.45)
    bar = e.box(.74, .83, .30, .60, -2.35, -1.80); e.recolour(e.box(.73, .81, .305, .375, -2.35, -1.80) & ~e.of(PAINT), GLOSS_BLACK, 95); shade(255); e.ribbon([(.8010, .5760), (.7900, .4700), (.7790, .3750), (.7710, .3270)], [.0110, .0125, .0125, .0110], CREAM, bar, OUT, .0080)
    e.recolour(e.box(.90, .96, .44, .60, -2.05, -1.80) & e.of(HEADLAMP, CREAM), ORANGE, 230); e.recolour(e.box(.42, .70, .20, .48, -2.20, -1.90) & e.of(METAL, CHROME, 18, 19), MATTE_BLACK, 110)
    # ------------------------------------------------ rear badges and plate
    e.drop |= e.box(.44, .58, .885, .912, 2.24, 2.32) & ~e.of(PAINT); e.recolour(e.box(-1, .066, .940, .987, 2.35, 2.375) & e.of(GLOSS_BLACK), CHROME, 215)
    boot = e.box(.40, .62, .84, .95, 2.15, 2.35) & e.of(PAINT); z = e.hit(np.array([.4800]), np.array([.8990]), boot, True)[0]; shade(255); e.write("V", lambda x, y: (x, .8990 + y, z + .0030 - .16 * (x - .4800)), .0230, .0200, 0, .0026, CHROME, BACK, .4800)
    for y, x, tag in ((.9055, .5010, RED_LENS), (.8990, .4975, AMBER), (.8925, .4940, CHROME)): e.ribbon([(x, y), (x + .0420, y)], .0023, tag, boot, BACK, .0030, sides=(1,))
    cream = e.box(-1, .156, .735, .890, 2.29, 2.36) & e.of(CREAM); y = np.array([.760, .810, .860]); z = e.hit(0 * y + .13, y, cream, True); k = np.polyfit(y, z, 1); e.drop |= cream | (e.box(-1, .12, .785, .845, 2.30, 2.335) & e.of(GLOSS_BLACK))
    e.plate(.8130, np.polyval(k, .8130) - .001, k[0], 0., .1520, .0735, "BLKWNG", BACK, size=(.030, .060, .014))
    # ------------------------------------------------ reflectors in the bumper do not light up
    e.recolour(e.box(-1, .66, .36, .45, 2.0, 2.6) & e.of(TAIL), RED_LENS, 190)
    stand = e.whole.copy(); e.turn = lambda W: upright(W, e.k, stand)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 9)

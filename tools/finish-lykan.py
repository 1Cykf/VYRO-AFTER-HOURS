#!/usr/bin/env python3
"""Finish the Lykan HyperSport's lamps, badges and wheels after photographs of the car.

The L-shaped tail lamps are dark red glass with one thin line of light and an amber line inside it; the projectors in the head lamps
get lenses; the badges are chrome, the plate is clean, and the wheels are black and stand square on their axles.

  python3 tools/finish-lykan.py models/lykan-hypersport-lite.car models/lykan-hypersport.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish, upright  # noqa: E402


def build(e):
    shade = e.shade
    # ------------------------------------------------ tail lamps
    lamp = e.box(.30, .82, .45, .84, 1.80, 2.25) & e.of(TAIL); e.recolour(lamp, RED_LENS, 95); shade(255)
    e.ribbon([(.3850, .8060), (.5000, .8020), (.6200, .7970), (.7350, .7920)], [.0030, .0062, .0062], TAIL, lamp, BACK, .0030); e.ribbon([(.7420, .7960), (.7440, .7200), (.7400, .6400), (.7330, .5600), (.7250, .5080)], [.0062, .0062, .0062, .0035], TAIL, lamp, BACK, .0030)
    shade(130); e.ribbon([(.4600, .7700), (.5500, .7640), (.6400, .7570), (.7080, .7510)], .0085, AMBER, lamp, BACK, .0030); e.ribbon([(.7080, .7510), (.7080, .6800), (.7060, .6000), (.7040, .5350)], .0070, AMBER, lamp, BACK, .0030); shade(255)
    e.recolour(e.box(-1, .55, .58, .79, 1.40, 2.16) & e.of(METAL, CHROME), GLOSS_BLACK, 40)
    s = e.box(-1, .20, .60, .80, 2.05, 2.30) & e.of(GLOSS_BLACK); q = e.c[s]; skin = np.polyfit(q[:, 1], q[:, 2], 1); high = np.median(q[:, 2] - np.polyval(skin, q[:, 1])); badge = e.box(-1, .040, .665, .765, 2.05, 2.30) & e.of(GLOSS_BLACK)
    out = e.z - np.polyval(skin, e.y) - high; print("   mesh depth", np.percentile(out[badge], [1, 10, 25, 50, 75, 90, 99]).round(4)); e.write("W", lambda x, y: (x, .7150 + y, np.polyval(skin, .7150 + y) + high + .0100), .0520, .0480, .01, .0042, CHROME, BACK); e.drop |= badge & (out > .0035)
    panel = e.box(-1, .20, .41, .57, 2.10, 2.27); old = panel & e.of(CREAM); y = np.array([.44, .49, .54]); z = e.hit(0 * y + .13, y, old, True); k = np.polyfit(y, z, 1); mid = e.hit(np.array([.02]), np.array([.45]), old, True)[0]; e.drop |= old | (panel & e.of(GLOSS_BLACK, MATTE_BLACK) & (e.X < .10) & (e.y > .46) & (e.y < .51) & (e.z > np.polyval(k, e.y) - .004))
    print("   plate", z.round(3), mid.round(3), int(e.drop.sum())); e.plate(.4860, np.polyval(k, .4860) + .003, k[0], 0., .1520, .0700, "LYKAN", BACK, size=(.030, .056, .016))

    # ------------------------------------------------ head lamps, front badge
    dark = e.box(.55, .76, .57, .70, -2.0, -1.45) & e.of(GLOSS_BLACK, MATTE_BLACK); shade(255); e.lens(.6860, .6380, .0230, .0230, HEADLAMP, dark, OUT, power=1.)
    nose = e.box(-1, .045, .44, .62, -2.27, -1.95) & e.of(GLOSS_BLACK, MATTE_BLACK); print("   nose badge", int(nose.sum()), e.c[nose].min(0).round(3), e.c[nose].max(0).round(3)); e.recolour(nose, CHROME, 235)
    stand = e.whole.copy()
    def turn(W):
        W = upright(W, e.k, stand); s = np.isin(W[:, 6], (METAL, CHROME, 15)); W[s, 7] = np.round(W[s, 7] * .20); return W
    e.turn = turn


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 9)

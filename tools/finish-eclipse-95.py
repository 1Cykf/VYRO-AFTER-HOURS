#!/usr/bin/env python3
"""Finish the 1995 Mitsubishi Eclipse's lamps after photographs of the car.

The tail panel becomes the real one: amber outer lamps, red ones beside them, and a dark red middle with the ECLIPSE name; the head
lamps get bright reflectors with their own bulbs behind the glass, and amber corners. The wheels are stood square on their axles.

  python3 tools/finish-eclipse-95.py models/mitsubishi-eclipse-95-lite.car models/mitsubishi-eclipse-95.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, OUT, RED_LENS, TAIL, finish, upright  # noqa: E402


def build(e):
    shade = e.shade; many = lambda a, b: a if e.lite else b
    # ------------------------------------------------ tail panel
    lamp = e.box(-1, .76, .70, .86, 1.70, 2.17) & e.of(TAIL); mid = lamp & (e.X < .2870); e.recolour(lamp & ~mid, RED_LENS, 175); e.recolour(mid, RED_LENS, 85)
    top = lambda x: np.interp(x, [.29, .50, .60, .65, .70, .72, .742], [.8000, .7960, .7950, .7850, .7600, .7420, .7180])
    def patch(x0, x1, inset, tag, lift):
        x = np.linspace(x0, x1, many(6, 30)); t = np.linspace(0, 1, many(2, 7))[:, None]; y = .7135 + inset + (top(x) - .7135 - 2 * inset) * t; z = e.hit(np.broadcast_to(x, y.shape), y, lamp, True); ok = ~np.isnan(z)
        z = np.stack([np.interp(x, x[o], r[o]) if o.any() else np.nan * r for r, o in zip(z, ok)]); z = np.where(np.isnan(z), np.nanmean(z, 0), z); e.new.grid(np.stack([np.broadcast_to(x, y.shape), y, z + lift], -1), tag, BACK)
    shade(170); patch(.5200, .7330, .0015, AMBER, .0020); shade(255); patch(.3080, .5020, .0100, TAIL, .0020)
    shade(40)
    for x in (.5170,): e.ribbon([(x, .7140), (x, float(top(x)))], .0022, GLOSS_BLACK, lamp, BACK, .0030, step=.02)
    shade(120)
    for x in np.arange(.5400, .7000, .0200): e.ribbon([(x, .7165), (x, float(top(x)) - .004)], .0007, AMBER, lamp, BACK, .0032, step=.03, across=2)
    y = np.array([.735, .775]); z = e.hit(0 * y + .06, y, lamp, True); k = np.polyfit(y, z, 1); far = e.hit(np.array([.20]), np.array([.755]), lamp, True)[0]; bend = (np.polyval(k, .755) - far) / .04; print("   name", k.round(3), bend.round(3))
    shade(255); e.write("ECLIPSE", lambda x, y: (x, .7480 + y, np.polyval(k, .7480 + y) - bend * x * x + .0030), .0260, .0210, .0140, .0019, CHROME, BACK)
    e.recolour(e.box(.42, .53, .51, .60, 1.9, 2.2) & e.of(1), CHROME, 150); e.recolour(e.box(-1, .30, 1.12, 1.27, 1.4, 2.2) & e.of(GLOSS_BLACK, MATTE_BLACK), CHROME, 232)

    # ------------------------------------------------ head lamps
    front = e.box(.29, .78, .49, .62, -2.05, -1.70); glass = front & e.of(HEADLAMP); e.recolour(glass, CHROME, 150); e.recolour(front & e.of(CREAM), AMBER, 190); shade(255)
    e.lens(.5250, .5500, .0420, .0330, HEADLAMP, glass, OUT, power=.9); e.lens(.3620, .5460, .0270, .0230, HEADLAMP, glass, OUT, power=.9)
    stand = e.whole.copy(); e.turn = lambda W: upright(W, e.k, stand)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 9)

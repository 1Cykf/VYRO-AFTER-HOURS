#!/usr/bin/env python3
"""Finish the Mercedes-Benz GLS (X167) after photographs of the car: dark head lamps with a bright line, a silver grille and star, tail
lamps under one red glass, black window pillars, a chrome bar and star at the back, and number plates.

  python3 tools/finish-mercedes-gls.py models/mercedes-gls-lite.car models/mercedes-gls.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish, upright  # noqa: E402


def build(e):
    shade = e.shade
    # ------------------------------------------------ parts of the original in the wrong finish
    bars, ring, star, back = (e.like(b) for b in ((-.515, .517, .710, .979, -2.575, -2.350), (-.101, .104, .742, .947, -2.575, -2.549), (-.080, .083, .796, .937, -2.562, -2.550), (-.079, .085, .793, .938, -2.579, -2.554)))
    pillars = e.like((.515, .734, 1.345, 1.694, 2.071, 2.311), (.633, .785, 1.279, 1.710, 1.078, 1.318), (.640, .792, 1.284, 1.676, 1.082, 1.227), (.651, .838, 1.160, 1.699, -1.051, .153), (.632, .830, 1.100, 1.685, -.912, .096), (.492, .762, 1.205, 1.795, -1.194, 2.019), (.665, .814, 1.243, 1.674, -.017, .083), (.729, .822, 1.193, 1.391, -.869, -.743), (.764, .823, 1.162, 1.366, -1.030, -.836), (.743, .961, 1.179, 1.432, -1.017, -.734), near=.022)
    inside = e.like((-.726, .750, 1.160, 1.294, -1.428, -1.047), (-.723, .737, .798, 1.796, 2.014, 2.523), (-.630, .644, 1.546, 1.673, -.615, -.469), (-.538, .585, 1.680, 1.802, -.409, 1.319), (-.538, .552, 1.775, 1.801, .308, .476), (-.143, .163, 1.544, 1.634, -.768, -.582), (-.100, .110, 1.612, 1.679, -.569, -.321))
    strip = e.box(-1, .90, 1.185, 1.232, 2.10, 2.56) & e.of(GLOSS_BLACK) & (e.X < .375); rear = e.box(-1, .06, 1.23, 1.325, 2.46, 2.54) & e.of(GLOSS_BLACK); wiper = e.box(-1, .36, 1.33, 1.40, 2.41, 2.51) & e.of(CHROME)
    e.recolour(bars, METAL, 225); e.recolour(ring | star | back, CHROME, 235); e.recolour(pillars, GLOSS_BLACK, 120); e.recolour(inside, MATTE_BLACK, 150); e.recolour(strip | rear, CHROME, 225); e.recolour(wiper, MATTE_BLACK, 130)
    e.recolour(e.box(-1, .05, 1.06, 1.105, -2.52, -2.44) & e.of(GLOSS_BLACK, MATTE_BLACK), CHROME, 190)
    # ------------------------------------------------ head lamps
    e.recolour(e.box(.565, .905, .835, 1.050, -2.55, -1.90) & e.of(CHROME, METAL), GLOSS_BLACK, 120); lamp = e.box(.565, .905, .835, 1.050, -2.55, -1.90) & ~e.of(PAINT)
    shade(255); e.ribbon([(.8150, 1.0170), (.7400, 1.0080), (.6700, .9930), (.6200, .9760), (.6030, .9580), (.5930, .9080)], .0066, CREAM, lamp, OUT, .0040)
    for x, y in ((.7000, .9400), (.6350, .9330)): e.lens(x, y, .0130, .0220, HEADLAMP, lamp, OUT, power=.45)
    # ------------------------------------------------ tail lamps: everything under one red glass
    glass = e.box(.36, .93, 1.050, 1.226, 1.95, 2.56); e.recolour(glass & e.of(CHROME, METAL), RED_LENS, 105); e.recolour(glass & e.of(GLOSS_BLACK, MATTE_BLACK) & (e.y < 1.198) & (e.X > .385), RED_LENS, 60)
    # ------------------------------------------------ bumper reflectors, plates and badge
    e.ribbon([(.4900, .5640), (.7200, .5640)], .0110, RED_LENS, e.box(.44, .78, .53, .60, 2.2, 2.75), BACK, .0040)
    skin = e.box(-1, .28, .92, 1.16, 2.2, 2.60) & e.of(PAINT); y = np.array([1.00, 1.05, 1.10]); z = e.hit(0 * y + .02, y, skin, True); k = np.polyfit(y, z, 1); print("   boot", z.round(3)); e.plate(1.0600, np.polyval(k, 1.0600) + .006, k[0], 0., .1560, .0680, "GLS", BACK, size=(.036, .064, .018))
    box = e.box(-1, .26, .51, .655, -2.75, -2.40) & e.of(GLOSS_BLACK, MATTE_BLACK); y = np.array([.545, .580, .615]); z = e.hit(0 * y + .02, y, box, False); print("   nose", z.round(3)); e.plate(.5800, z.min() - .007, 0., 0., .1900, .0560, "GLS", OUT, size=(.034, .062, .018))
    skin = e.box(.40, .68, 1.24, 1.33, 2.2, 2.60) & e.of(PAINT); shade(255)
    e.write("GLS", lambda x, y: (x, 1.2680 + y, float(e.hit(np.array([x]), np.array([1.2680 + y]), skin, True)[0]) + .0035), .0230, .0230, .0060, .0021, CHROME, BACK, -.5600)
    stand = e.whole.copy(); e.turn = lambda W: upright(W, e.k, stand)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 29)

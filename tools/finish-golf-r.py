#!/usr/bin/env python3
"""Light the Volkswagen Golf R's lamps like the car's.

After photographs of the 2024 facelift: six blocks and a broad hook of red light, a ribbed clear strip below them
that signals in amber, a white line over the headlamps running on through the grille to the lit badge, and the R's
blue line above it. The scraps in the exhaust tips and lamps go.

  python3 tools/finish-golf-r.py models/vw-golf-r-lite.car models/vw-golf-r.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, BLUE, TRIM_GREY, TRIM_BLACK = 28, 12, 18, 19   # STOP: a red lens that only the brakes light
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, RED_LENS, TAIL, finish  # noqa: E402


def build(e):
    # ------------------------------------------------ tail lamps
    lamp = e.box(.32, .805, .825, .975, 1.62, 2.06); rib = lamp & (e.X > .62) & (e.X < .775) & (e.y > .842) & (e.y < .862) & (e.z > 1.78); block = lamp & (e.X > .44) & (e.X < .71) & (e.y > .903) & (e.y < .937)
    dots = lamp & (e.X < .442) & (e.y > .915) & (e.y < .94)
    e.recolour(lamp & e.of(CHROME, METAL) & ~rib & ~block & ~dots, RED_LENS, 90); e.recolour(lamp & e.of(TRIM_GREY, TRIM_BLACK, 9), GLOSS_BLACK, 90)
    e.recolour(lamp & e.of(TAIL), TAIL, 215); e.recolour(block & e.of(RED_LENS, TAIL), TAIL, 235); e.recolour(block & e.of(CHROME, METAL), STOP, 235); e.recolour(rib & e.of(CHROME, METAL), CREAM, 150); e.recolour(dots & e.of(CHROME, METAL), CREAM, 110)

    # ------------------------------------------------ exhaust tips, brushed and clean
    for x in (.4415, .5695): r = np.hypot(np.abs(e.Q[..., 0]) - x, e.Q[..., 1] - .3115); e.recolour(e.box(.38, .63, .25, .375, 1.95, 2.13) & (r < .0525).all(1) & (r > .029).all(1) & (np.hypot(e.X - x, e.y - .3115) > .0335) & e.of(CHROME, METAL, GLOSS_BLACK), METAL, 125)
    a = np.linspace(0, 2 * np.pi, 13 if e.lite else 41); e.shade(165)
    for x in (-.5695, -.4415, .4415, .5695): e.new.rod(np.c_[x + .0462 * np.cos(a), .311 + .0478 * np.sin(a), np.full(len(a), 2.1125)], .0022, METAL, BACK, 4 if e.lite else 8, (1,))
    e.shade(255)

    # ------------------------------------------------ headlamps, the line of light and the badge
    face = e.box(-1, .86, .60, .78, -2.12, -1.45); line = e.y > np.interp(e.X, [.0, .47, .62, .72, .81], [.679, .6885, .697, .709, .725]); badge = face & (np.hypot(e.X, e.y - .652) < .070)
    e.recolour(face & e.of(CREAM), METAL, 150); e.recolour(face & e.of(HEADLAMP) & line & ~badge, CREAM, 255); e.recolour(face & e.of(HEADLAMP) & ~line & (e.y < .672) & ((e.X < .665) | (e.y < .6525)) & (e.X > .5), CREAM, 215); e.recolour(badge & e.of(HEADLAMP), CREAM, 235)
    e.recolour(face & e.of(BLUE) & (e.y > .688), BLUE, 255); e.recolour(face & e.of(BLUE) & (e.y <= .688), GLOSS_BLACK, 90); e.recolour(e.box(-1, .85, .15, .60, -2.15, -1.2) & e.of(TRIM_GREY, TRIM_BLACK), MATTE_BLACK, 22)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99)

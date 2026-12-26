#!/usr/bin/env python3
"""Finish the Mercedes-Benz Silver Lightning's nose and tail.

After pictures of the 2011 design study: a bright star in its ring, silver louvres across the grille, a thin light line under the
grille's upper edge, a running light in each corner that turns amber as the signal, white light rings on the front hoops, and at the
back signals under the red light band, two reversing lamps and a bright star. The light model is made from the full one.

  python3 tools/finish-silver-lightning.py models/mercedes-silver-lightning-lite.car models/mercedes-silver-lightning.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, OUT, PAINT, RED_LENS, finish  # noqa: E402

GLASS = 1


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    def band(xs, ys, zs, half, tag, way, lift, puff=.003):
        """A lamp strip with round ends following the body through given points."""
        s = np.linspace(0, 1, many(10, 60)); x = xs[0] + (xs[-1] - xs[0]) * s; c = np.polyfit(xs, zs, 3); y = np.interp(x, xs, ys); v = np.linspace(-1, 1, many(3, 9))[:, None]; h = half * np.sqrt(np.clip(1 - np.clip(1 - np.minimum(x - x[0], x[-1] - x) / half, 0, 1) ** 2, .02, 1)); d = way[2] / abs(way[2])
        new.grid(np.dstack([np.broadcast_to(x, (len(v), len(x))), y + v * h, np.polyval(c, x) + d * (lift + puff * (1 - v ** 2))]), tag, way)

    # ------------------------------------------------ grille: star, louvres, light line
    shade(255); star = e.of(GLOSS_BLACK) & e.box(-1, .092, .255, .445, -1.93, -1.885); print("   star", int(star.sum())); e.recolour(star, CHROME, 255); bar = e.of(HEADLAMP) & e.box(.10, .45, .33, .39, -1.90, -1.65); print("   louvre", int(bar.sum())); e.recolour(bar, PAINT, 255)
    x = np.array([.2500, .2970, .3500, .4040, .4340]); new.rod(np.stack([x, np.full(5, .4315), np.array([-1.822, -1.796, -1.763, -1.724, -1.698])], -1), .0055, HEADLAMP, OUT, many(5, 12))
    corner = e.of(GLASS) & e.box(.46, .63, .35, .41, -1.66, -1.28); print("   corner", int(corner.sum())); e.recolour(corner, CREAM, 255)

    # ------------------------------------------------ hoops
    ring = e.of(RED_LENS) & (e.z < -1.4); print("   front ring", int(ring.sum())); e.recolour(ring, HEADLAMP, 255)

    # ------------------------------------------------ tail
    x = np.array([.440, .480, .520, .560, .600, .635]); band(x, np.full(6, .5690), np.array([2.203, 2.160, 2.107, 2.043, 1.967, 1.880]), .0115, AMBER, BACK, .012)
    x = np.array([.120, .160, .200, .240, .280]); band(x, np.full(5, .5690), np.array([2.336, 2.333, 2.329, 2.323, 2.317]), .0080, HEADLAMP, BACK, .012)
    badge = e.of(GLOSS_BLACK) & e.box(-1, .080, .645, .712, 2.24, 2.42); print("   badge", int(badge.sum())); e.recolour(badge, CHROME, 255)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

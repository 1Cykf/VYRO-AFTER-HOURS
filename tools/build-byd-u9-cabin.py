#!/usr/bin/env python3
"""Finish the Yangwang U9's cabin: whole suede seats with copper stitching in place of the blurred, torn ones, trimmed mats, and
closed gaps under the dash and round the seats.

  python3 tools/build-byd-u9-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, MAP, METAL, MIRROR, PLASTIC, WING, Cabin, box, disc, picture, turn
from cabin_parts import tube

SOURCE = "9c38d03"
COLOUR = {"hide": (46, 46, 49), "suede": (72, 72, 76), "thread": (206, 128, 74), "seam": (20, 20, 22), "alloy": (128, 131, 136), "chrome": (206, 208, 212), "gloss": (8, 9, 11), "dark": (19, 19, 21), "plastic": (24, 24, 26), "carpet": (26, 26, 29), "red": (150, 16, 14)}
FINISH = {"hide": HIDE, "suede": CLOTH, "thread": PLASTIC, "seam": PLASTIC, "alloy": METAL, "chrome": METAL, "gloss": GLOSS, "dark": PLASTIC, "plastic": PLASTIC, "carpet": CLOTH, "red": GLOSS}


def main():
    K = Cabin("byd-yangwang-u9", SOURCE, COLOUR, FINISH, room=2); c = K.c; lo, hi = c.lo, c.hi; live = np.isin(c.m, (DIALS, MAP, MIRROR, WING))
    near, wide = np.minimum(np.abs(lo[:, 0]), np.abs(hi[:, 0])), np.maximum(np.abs(lo[:, 0]), np.abs(hi[:, 0])); one = lo[:, 0] * hi[:, 0] > 0
    old = one & (near > .090) & (wide < .628) & (lo[:, 1] > .27) & (hi[:, 1] < 1.225) & (lo[:, 2] > -.260) & (hi[:, 2] < .600); s = old[c.k] & ~live; print("   old seats", int(s.sum())); c.keep &= ~s
    for s in (-1, 1):
        K.seat(s * .358, dy=.070, dz=-.105, word="U9", slim=1.03)
        K.add(turn(box(.400, .012, .440, .005, 3), (s * .350, .2360, -.520)), "carpet", 235); m = np.array([(-.2, -.22), (.2, -.22), (.2, .22), (-.2, .22), (-.2, -.22)]); K.add(tube(np.c_[m[:, 0] + s * .350, 0 * m[:, 0] + .2430, m[:, 1] - .520], .0032, 8), "thread")
        K.add(turn(box(.120, .012, 1.300, .003, 2), (s * .130, .2200, -.250)), "dark", 170)
    K.add(turn(box(1.30, .012, 1.100, .003, 2), (0, .2140, .350)), "dark", 170); K.add(turn(box(1.16, .180, .010, .003, 2), (0, .7150, -.6200)), "dark", 110)
    for s in (-1, 1): K.add(turn(box(.460, .110, .008, .003, 3), (s * .325, .7750, -.5790)), "hide", 175)
    K.save(trim=True)


if __name__ == "__main__": main()

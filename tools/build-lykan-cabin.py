#!/usr/bin/env python3
"""Finish the Lykan HyperSport's cabin: dark alcantara in place of glaring white leather, as W Motors trims its cars, and the driver's
faceted seat mirrored in place of the torn passenger one, each with a clean emblem.

  python3 tools/build-lykan-cabin.py
"""
import struct

import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, MAP, METAL, MIRROR, PLASTIC, WING, Cabin, box, disc, picture, turn
from cabin_parts import tube

SOURCE = "9c38d03"
COLOUR = {"hide": (40, 41, 45), "suede": (70, 74, 86), "alloy": (150, 152, 156), "chrome": (206, 208, 212), "gloss": (8, 9, 11), "dark": (19, 19, 21), "plastic": (24, 24, 26), "sign": (54, 54, 58)}
FINISH = {"hide": HIDE, "suede": CLOTH, "alloy": METAL, "chrome": METAL, "gloss": GLOSS, "dark": PLASTIC, "plastic": PLASTIC, "sign": HIDE}


def main():
    K = Cabin("lykan-hypersport", SOURCE, COLOUR, FINISH, room=2); c = K.c; lo, hi = c.lo, c.hi; live = np.isin(c.m, (DIALS, MAP, MIRROR, WING)); p = c.v["p"].astype(float).mean(1) / 12000
    seat = lambda s: ((lo[:, 0] * s > .058) & (hi[:, 0] * s > .058) & (np.maximum(np.abs(lo[:, 0]), np.abs(hi[:, 0])) < .6095) & (lo[:, 1] > .160) & (hi[:, 1] < 1.045) & (lo[:, 2] > (-.255 if s < 0 else -.310)) & (hi[:, 2] < .545))[c.k] & ~live
    sill = (lo[:, 1] > .43) & (hi[:, 2] < .22); keys = sill[c.k]; pale = (c.base.min(1) > 225) & (c.m == HIDE); sign = (c.base.min(1) > 200) & (p[:, 1] > .855) & (p[:, 1] < .955) & (np.abs(np.abs(p[:, 0]) - .336) < .06) & (p[:, 2] > .36) & (p[:, 2] < .50)
    left, right = seat(-1) & ~keys, seat(1) & ~keys; print("   seats", int(left.sum()), int(right.sum()), "signs", int(sign.sum())); K.give(pale & ~live & ~sign, "suede"); c.keep &= ~sign; c.keep &= ~right; K.twin(left, dz=-.055)
    def emblem(d, u):
        for q in ([(14, 18), (34, 10), (38, 62), (30, 74), (14, 56)], [(86, 18), (66, 10), (62, 62), (70, 74), (86, 56)], [(42, 14), (58, 14), (56, 80), (50, 92), (44, 80)]): d.polygon([(x * u, y * u) for x, y in q], fill=(196, 199, 205))
    for s, dz in ((-1, 0.), (1, -.055)): K.show((.0900, .0900), (s * .3360, .9045, .4690 + dz), picture(100, 100, COLOUR["sign"], emblem), HIDE, y=np.pi, x=-.13)
    K.add(turn(box(1.30, .012, 1.700, .003, 2), (0, .1500, -.150)), "dark", 170); K.add(turn(box(1.24, .330, .010, .003, 2), (0, .560, -.760)), "dark", 110)
    c.keep &= c.m != DIALS; K.add(turn(box(.196, .084, .006, .002, 2), (-.3335, .8135, -.4815), x=-.12), "gloss", 200); K.screen((.1870, .0728), (-.3335, .8135, -.4768), DIALS, x=-.12)   # the display was set below its opening, half hidden
    x, y, z, lean = struct.unpack("<4f", K.head[4:20]); K.head = K.head[:4] + struct.pack("<4f", x, .782, z, lean)   # the wheel sits a little higher, clear of the display (index-CobbB2bV.js holds the same height)
    K.save(trim=True)


if __name__ == "__main__": main()

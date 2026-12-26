#!/usr/bin/env python3
"""Finish the 2023 GMC Canyon AT4X's cabin: the driver's seat and the whole rear bench mirrored in place of the torn ones, softer white
leather with satin trims, a badge on the steering wheel, a floor without holes, and the map beside the volume knob, not under it.

  python3 tools/build-gmc-canyon-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, MAP, METAL, MIRROR, PLASTIC, WING, Cabin, box, disc, turn

SOURCE = "9c38d03"
COLOUR = {"white": (146, 144, 140), "satin": (112, 114, 119), "chrome": (206, 208, 212), "gloss": (8, 9, 11), "panel": (10, 14, 20), "dark": (17, 17, 19), "carpet": (30, 30, 32), "mat": (22, 22, 24)}
FINISH = {"white": HIDE, "satin": METAL, "chrome": METAL, "gloss": GLOSS, "panel": GLOSS, "dark": PLASTIC, "carpet": CLOTH, "mat": PLASTIC}


def main():
    K = Cabin("gmc-canyon-at4x", SOURCE, COLOUR, FINISH, room=2); c, w = K.c, K.w; lo, hi = c.lo, c.hi; live = np.isin(c.m, (DIALS, MAP, MIRROR, WING)); k = c.k
    # ------------------------------------------------ finishes
    K.give((c.base.min(1) > 180) & (c.base.max(1) < 192) & (c.m == HIDE), "white"); K.give((c.base.min(1) > 245) & (c.m == METAL), "satin")
    # ------------------------------------------------ seats
    def front(s):
        a, b = np.minimum(lo[:, 0] * s, hi[:, 0] * s), np.maximum(lo[:, 0] * s, hi[:, 0] * s); belt = (a > .635) & (lo[:, 1] > 1.10)
        return ((a > .139) & (b < .692) & (lo[:, 1] > .58) & (hi[:, 1] < 1.62) & (lo[:, 2] > -.760) & (hi[:, 2] < -.030) & ~belt)[k] & ~live
    sign = np.isin(k, (425, 431, 632, 635)); left, right = front(-1) & ~sign, front(1) & ~sign;   # each seat keeps its own lettering
    print("   seats", int(left.sum()), int(right.sum())); c.keep &= ~right; K.twin(left)
    bench = ((lo[:, 0] > .160) & (hi[:, 0] < .690) & (lo[:, 1] > .690) & (hi[:, 1] < .900) & (lo[:, 2] > .185) & (hi[:, 2] < .680))[k] & ~live; print("   bench", int(bench.sum())); K.twin(bench)
    # ------------------------------------------------ floor
    K.add(turn(box(1.46, .012, 2.100, .003, 2), (0, .5760, -.150)), "carpet", 170); K.add(turn(box(.300, .200, .560, .010, 2), (0, .6850, .420)), "carpet", 150)
    for s in (-1, 1): K.add(turn(box(.420, .012, .420, .005, 3), (s * .4200, .5900, -.980)), "mat", 225); K.add(turn(box(.030, .260, 1.700, .004, 2), (s * .7350, .7000, -.150)), "dark", 160)
    # ------------------------------------------------ centre screen: a side bar for the knob, the map beside it
    whole = c.keep.copy(); c.keep &= (hi[:, 2] < -.930)[k]; q = K.hit([-.05, -.05], [1.36, 1.25], 2, 1); t = -np.arctan2(q[1, 2] - q[0, 2], .11); print("   screen", q.round(4), round(float(t), 3)); start = K.hit([-.232], [1.216], 2, 1)[0]; c.keep[:] = whole & (c.m != MAP)
    n = np.array([0, -np.sin(t), np.cos(t)]); up = np.array([0, np.cos(t), np.sin(t)]); at = np.array([-.0395, 1.3015, np.interp(1.3015, [1.25, 1.36], [q[1, 2], q[0, 2]])]) + n * .0030; K.add(turn(box(.4240, .1620, .0040, .002, 2), at, x=t), "panel", 235)
    K.screen((.3260, .1530), at + n * .0036 + [.0460, 0, 0], MAP, x=t)
    for i, name in enumerate(("NAV", "AUDIO", "PHONE", "TRAIL")): K.text((.0560, .0150), at + n * .0036 + [-.1660, 0, 0] + up * (-.0050 - .0190 * i), name, bg="panel", ink=(255, 92, 78) if i == 0 else (168, 176, 186), scale=.62, x=t)
    # ------------------------------------------------ steering wheel badge; the start button and stalk stay on the dash
    w.keep &= ~np.isin(w.k, (3, 4, 29, 66, 68)); K.text((.0700, .0170), (.0015, .0048, .0040), "GMC", bg="gloss", ink=(214, 34, 36), scale=.98, to=w)
    for r, z, name in ((.0215, .0010, "chrome"), (.0178, .0018, "gloss")): K.add(turn(disc((0, 0, 0), r, r, 0.)[:2], (-.2320, 1.1860, start[2] + z)), name, 230)
    K.text((.0260, .0090), (-.2320, 1.1860, start[2] + .0024), "START", bg="gloss", scale=.72)
    K.save(trim=True)


if __name__ == "__main__": main()

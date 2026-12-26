#!/usr/bin/env python3
"""Finish the 1995 Mitsubishi Eclipse's cabin: the driver's bucket seat and harness mirrored in place of the torn passenger one, clean
Sparco lettering on the seats and the steering wheel with real bolts round its hub, dark carpet, and a head unit with a map.

  python3 tools/build-eclipse-95-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, MAP, METAL, MIRROR, PLASTIC, WING, Cabin, box, disc, picture, turn
from cabin_parts import tube

SOURCE = "9c38d03"
COLOUR = {"hide": (40, 40, 42), "alloy": (150, 152, 156), "chrome": (206, 208, 212), "gloss": (8, 9, 11), "dark": (19, 19, 21), "plastic": (24, 24, 26), "carpet": (33, 33, 36), "word": (38, 38, 40)}
FINISH = {"hide": HIDE, "alloy": METAL, "chrome": METAL, "gloss": GLOSS, "dark": PLASTIC, "plastic": PLASTIC, "carpet": CLOTH, "word": HIDE}


def main():
    K = Cabin("mitsubishi-eclipse-95", SOURCE, COLOUR, FINISH, room=2); c, w = K.c, K.w; lo, hi = c.lo, c.hi; live = np.isin(c.m, (DIALS, MAP, MIRROR, WING)); p = c.v["p"].astype(float).mean(1) / 12000
    # ------------------------------------------------ seats and harnesses
    seat = lambda s: ((lo[:, 0] * s > .090) & (hi[:, 0] * s > .090) & (np.maximum(np.abs(lo[:, 0]), np.abs(hi[:, 0])) < .624) & (lo[:, 1] > .195) & (hi[:, 1] < 1.075) & (lo[:, 2] > -.225) & (hi[:, 2] < .575))[c.k] & ~live & (p[:, 2] < .53)
    pale = c.base.min(1) > 200; sign = pale & (p[:, 1] > .94) & (p[:, 1] < 1.01) & (p[:, 2] > .42) & (p[:, 2] < .50); left, right = seat(-1), seat(1); print("   seats", int(left.sum()), int(right.sum()), "signs", int(sign.sum())); c.keep &= ~sign; c.keep &= ~right; K.twin(left & ~sign)
    for s in (-1, 1): K.text((.1500, .0440), (s * .3620, .9785, .4300), "sparco", bg="word", ink=(236, 238, 240), scale=.86, y=np.pi, x=-.12)
    # ------------------------------------------------ carpet
    floor = (p[:, 1] < .190) & (np.abs(p[:, 0]) < .60) & (p[:, 2] > -.80) & (p[:, 2] < .0); K.give(floor & ~live, "carpet"); K.add(turn(box(1.24, .012, 1.500, .003, 2), (0, .1560, .100)), "dark", 170)
    for s in (-1, 1): K.add(turn(box(.390, .010, .400, .004, 3), (s * .362, .1780, -.480)), "plastic", 230)
    # ------------------------------------------------ steering wheel hub
    flat = np.isin(w.k, (73, 74, 75, 77, 78, 81, 82)); print("   hub", int(flat.sum())); w.keep &= ~flat; K.text((.0620, .0190), (0, -.0090, -.0228), "sparco", bg="word", ink=(244, 214, 18), scale=.92, to=w)
    for x, y in ((-.034, -.030), (.034, -.030), (-.034, .009), (.034, .009), (0, -.049), (0, .028)):
        q, n, _ = disc((0, 0, 0), .0066, .0066, 0.); K.add(turn((q, n), (x, y, -.0222)), "chrome", 230, w); q, n, _ = disc((0, 0, 0), .0032, .0032, 0.); K.add(turn((q, n), (x, y, -.0216)), "gloss", 200, w)
    # ------------------------------------------------ head unit with a map, in the empty slot over the stereo
    whole = c.keep.copy(); c.keep &= (hi[:, 2] < -.20)[c.k]; a = K.hit([-.008, -.008], [.612, .536], 2, 1); c.keep[:] = whole; print("   slot", a.round(3)); t = -np.arctan2(a[1, 2] - a[0, 2], .076); at = (a[0] + a[1]) / 2; n = np.array([0, -np.sin(t), np.cos(t)]); K.add(turn(box(.178, .098, .010, .003, 3), at + n * .003, x=t), "gloss", 230); K.screen((.1500, .0850), at + n * .0088, MAP, x=t)
    K.save(trim=True)


if __name__ == "__main__": main()

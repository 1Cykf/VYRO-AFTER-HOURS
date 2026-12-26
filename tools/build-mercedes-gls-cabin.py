#!/usr/bin/env python3
"""Finish the Mercedes-Benz GLS's cabin: a steering wheel that turns whole, black leather with satin silver trim, whole seats in both
rows, and a carpet without holes.

  python3 tools/build-mercedes-gls-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, MAP, METAL, MIRROR, PLASTIC, WING, Cabin, box, turn

SOURCE, OLD, GRIP = "9c38d03", .921, .983  # GRIP: this car's `grip` in the game's TRUCK_HELM table; the model was made with OLD
COLOUR = {"seat": (42, 42, 45), "dash": (34, 34, 36), "black": (22, 22, 24), "gloss": (10, 10, 12), "trim": (44, 44, 47), "satin": (134, 136, 140), "band": (116, 118, 122), "steel": (92, 94, 98), "chrome": (208, 210, 214), "carpet": (28, 28, 30), "mat": (20, 20, 22)}
FINISH = {"seat": HIDE, "dash": HIDE, "black": PLASTIC, "gloss": GLOSS, "trim": PLASTIC, "satin": METAL, "band": PLASTIC, "steel": METAL, "chrome": METAL, "carpet": CLOTH, "mat": CLOTH}


def main():
    K = Cabin("mercedes-gls", SOURCE, COLOUR, FINISH, room=2); c, w = K.c, K.w; lo, hi, k = c.lo, c.hi, c.k; live = np.isin(c.m, (DIALS, MAP, MIRROR, WING)); tone = c.base.astype(int).mean(1)
    # ------------------------------------------------ finishes
    is_ = lambda m, a, b: (c.m == m) & (tone >= a) & (tone <= b)
    for s, name in ((is_(HIDE, 74, 76), "seat"), (is_(HIDE, 58, 60), "dash"), (is_(HIDE, 104, 106), "black"), (is_(PLASTIC, 86, 122), "trim"), (is_(PLASTIC, 150, 158), "trim"), (is_(METAL, 181, 183), "steel"), (is_(METAL, 228, 233), "satin")): K.give(s, name)
    K.give(np.isin(k, (115, 296)), "band"); K.give(np.isin(k, (330, 373, 447, 503)), "satin"); K.give(np.isin(k, (23, 26, 37, 277, 285, 319)), "trim"); K.give(np.isin(k, (394, 395, 396, 417, 468, 479, 480)), "gloss"); c.keep &= ~np.isin(k, (124, 323, 331, 587))
    K.add(turn(box(.3400, .0580, .0100, .002, 2), (-.3500, 1.0860, -.7700)), "band", 215)  # the trim had a gap behind the wheel
    # ------------------------------------------------ steering wheel: its rim was part of the dash and stood still
    w.v["p"] = np.round(w.v["p"] * (OLD / GRIP)); rim = ((c.m == HIDE) & (np.abs(tone - 33) < 1.5) & (lo[:, 0] > -.570)[k] & (hi[:, 0] < -.208)[k] & (lo[:, 1] > 1.02)[k] & (hi[:, 1] < 1.36)[k] & (lo[:, 2] > -.720)[k] & (hi[:, 2] < -.500)[k]); K.move(rim, grip=GRIP)
    for i, name in ((0, "steel"), (2, "satin"), (17, "satin"), (14, "chrome"), (15, "chrome")): s = w.k == i; w.v["uv"][s] = np.round(K.sheet.uv(K.tile[name], .5, .5) * 8192); w.v["m"][s] = FINISH[name]
    s = np.isin(w.k, (3, 4, 5, 7, 9, 10, 11, 18, 19, 20, 22, 24, 25, 26)); w.v["uv"][s] = np.round(K.sheet.uv(K.tile["gloss"], .5, .5) * 8192); w.v["m"][s] = GLOSS
    # ------------------------------------------------ seats: the driver's and the right rear one, mirrored
    def pieces(s, x0, x1, y0, y1, z0, z1):
        a, b = np.minimum(lo[:, 0] * s, hi[:, 0] * s), np.maximum(lo[:, 0] * s, hi[:, 0] * s); return ((a > x0) & (b < x1) & (lo[:, 1] > y0) & (hi[:, 1] < y1) & (lo[:, 2] > z0) & (hi[:, 2] < z1))[k] & ~live & c.keep
    front = (.095, .717, .54, 1.56, -.600, .300); kind = np.isin(c.m, (HIDE, METAL)) & ~np.isin(k, (155,)); left, right = pieces(-1, *front) & kind, pieces(1, *front) & kind; print("   seats", int(left.sum()), int(right.sum())); c.keep &= ~right; K.twin(left)
    rear = pieces(1, .114, .752, .45, 1.52, .112, 1.500) & (~np.isin(c.m, (PLASTIC,))) & (hi[:, 0] < .690)[k] | (np.isin(k, (545, 559)) & c.keep); print("   bench", int(rear.sum())); K.twin(rear)
    # ------------------------------------------------ rear console and floor
    mid = pieces(1, -.070, .130, .70, 1.05, .120, 1.200); K.give(mid & (c.m != HIDE), "black"); K.twin(np.isin(k, (474, 481, 490, 496)))
    K.add(turn(box(.215, .500, .640, .012, 3), (0, .6200, .4300)), "black", 200); K.add(turn(box(1.420, .012, 1.500, .003, 2), (0, .4660, -.3500)), "carpet", 165); K.add(turn(box(1.420, .012, 1.900, .003, 2), (0, .4640, 1.3000)), "carpet", 150)
    for s in (-1, 1): K.add(turn(box(.010, .400, 1.080, .003, 2), (s * .1200, .6600, -.4000)), "black", 170); K.add(turn(box(.420, .010, .420, .004, 3), (s * .4060, .5150, -.8200)), "mat", 220); K.add(turn(box(.020, .460, 1.800, .003, 2), (s * .7300, .7000, -.1000)), "black", 150)
    K.add(turn(box(1.400, .660, .012, .003, 2), (0, .7900, 1.6200)), "black", 150)
    K.save(trim=True)


if __name__ == "__main__": main()

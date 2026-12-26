#!/usr/bin/env python3
"""Finish the Cadillac CT5-V Blackwing's cabin: whole seats on both sides, an even instrument hood, a leather boot round the gear lever,
cup holders with a bottom, and a carpet without holes.

  python3 tools/build-cadillac-blackwing-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, MAP, MIRROR, PLASTIC, WING, Cabin, box, surface, turn

SOURCE = "9c38d03"
COLOUR = {"hide": (30, 30, 32), "dark": (22, 22, 24), "gloss": (9, 9, 11), "carpet": (30, 30, 32), "mat": (21, 21, 23)}
FINISH = {"hide": HIDE, "dark": PLASTIC, "gloss": GLOSS, "carpet": CLOTH, "mat": CLOTH}
HOOD = (294, 994, 996, 1001, 1013, 1048, 1080, 1081, 1103, 1104, 1107, 1110, 1121, 1135, 1143, 1144, 1151, 1201, 1302, 1304, 1305, 1325, 1332, 1333, 1337, 1340, 1348, 1350, 1353)


def main():
    K = Cabin("cadillac-ct5v-blackwing", SOURCE, COLOUR, FINISH, room=2); c = K.c; lo, hi, k = c.lo, c.hi, c.k; live = np.isin(c.m, (DIALS, MAP, MIRROR, WING))
    # ------------------------------------------------ seats: the driver's and the right half of the bench, mirrored
    def pieces(s, x0, x1, y0, y1, z0, z1):
        a, b = np.minimum(lo[:, 0] * s, hi[:, 0] * s), np.maximum(lo[:, 0] * s, hi[:, 0] * s); return ((a > x0) & (b < x1) & (lo[:, 1] > y0) & (hi[:, 1] < y1) & (lo[:, 2] > z0) & (hi[:, 2] < z1))[k] & ~live
    clip = np.isin(k, (835, 850, 924)); left, right = pieces(-1, .114, .645, .32, 1.27, -.380, .440) & ~clip, pieces(1, .114, .645, .32, 1.27, -.380, .440); print("   seats", int(left.sum()), int(right.sum())); c.keep &= ~right; K.twin(left)
    rear = (.108, .682, .40, 1.17, .500, 1.480); left, right = pieces(-1, *rear), pieces(1, *rear); print("   bench", int(left.sum()), int(right.sum())); c.keep &= ~left; K.twin(right | (k == 2278))
    # ------------------------------------------------ instrument hood
    K.give(np.isin(k, HOOD), "dark"); K.add(turn(box(.110, .190, .010, .003, 2), (-.1650, .8600, -.6950)), "dark", 170); K.add(turn(box(.420, .180, .010, .003, 2), (-.4000, .8700, -.7200)), "dark", 150)
    # ------------------------------------------------ console: gear-lever boot, cup holders, armrest
    n, m = 40, 14; a = np.linspace(0, 2 * np.pi, n + 1); t = np.linspace(0, 1, m)[:, None]; sq = lambda f: np.sign(f) * np.abs(f) ** .45; w = (1 - t) ** 1.35; fold = 1 + .05 * np.sin(7 * a) * np.sin(np.pi * t)
    x, z = (.0560 * sq(np.cos(a)) * w + .0125 * np.cos(a) * (1 - w)) * fold, -.3640 + (.0700 * sq(np.sin(a)) * w + .0125 * np.sin(a) * (1 - w)) * fold; p = np.stack([x, .6010 + .1000 * t + 0 * x, z], -1); q = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)); q /= np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-9); q *= np.sign((q[..., :1] * np.cos(a)[None, :, None] + q[..., 2:] * np.sin(a)[None, :, None]).mean()); K.add(surface(p, q), "hide", 225)
    for z0 in (-.0700, -.1850):
        p = np.stack([np.stack([.0450 + .0390 * np.cos(a), 0 * a + y, z0 + .0390 * np.sin(a)], -1) for y in (.600, .535)]); q = np.broadcast_to(np.stack([-np.cos(a), 0 * a, -np.sin(a)], -1), p.shape); K.add(surface(p, q), "dark", 200)
    K.add(turn(box(.200, .012, .340, .003, 2), (0, .5320, -.1200)), "dark", 190); K.add(turn(box(.1900, .0420, .3300, .008, 3), (0, .6350, .1400)), "hide", 215)
    # ------------------------------------------------ floor
    K.add(turn(box(1.360, .012, 1.360, .003, 2), (0, .2560, -.3600)), "carpet", 165); K.add(turn(box(1.360, .012, .760, .003, 2), (0, .2160, .6800)), "carpet", 165); K.add(turn(box(.210, .330, .760, .012, 2), (0, .3300, .6800)), "carpet", 180)
    for s in (-1, 1): K.add(turn(box(.010, .330, 1.200, .003, 2), (s * .1130, .4300, -.2600)), "dark", 175); K.add(turn(box(.420, .010, .420, .004, 3), (s * .3900, .2980, -.6200)), "mat", 220); K.add(turn(box(.020, .560, 1.900, .003, 2), (s * .7450, .5200, .0500)), "dark", 160)
    K.save(trim=True)


if __name__ == "__main__": main()

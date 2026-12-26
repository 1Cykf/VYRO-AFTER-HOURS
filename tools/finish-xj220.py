#!/usr/bin/env python3
"""Finish the Jaguar XJ220's nose and tail.

After photographs of the 1992 car: twin headlamps in a black housing behind painted covers, which open when the lights
come on; a dark, close-set grille round the badge; and behind the black slats across the tail, lamps with an amber
indicator and a clear reversing lamp above and red below. JAGUAR stands in bright letters over them, the exhausts are
open pipes and the tail carries a number plate. The light model gets the same parts, drawn more simply.

  python3 tools/finish-xj220.py models/jaguar-xj220-lite.car models/jaguar-xj220.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, BRAKE, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish  # noqa: E402


def load(name, path):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


viper, apollo = load("viper", "finish-viper.py"), load("apollo", "finish-apollo.py")
import car_ends  # noqa: E402
for c, l in {"J": [[(.15, .18), (.3, .02), (.6, 0), (.85, .15), (.85, 1)]], "X": [[(0, 0), (1, 1)], [(0, 1), (1, 0)]], "2": [[(0, .78), (.2, 1), (.8, 1), (1, .8), (1, .62), (0, 0), (1, 0)]],
             "0": [[(.5, 0), (.12, .1), (0, .3), (0, .7), (.12, .9), (.5, 1), (.88, .9), (1, .7), (1, .3), (.88, .1), (.5, 0)]]}.items(): car_ends.LETTERS.setdefault(c, l)
COVER, WHITE = 29, 11                                                              # painted, and gone while the lights are on


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    k = viper.ghost.pieces(e); n = k.max() + 1; lo, hi = np.full((n, 3), 9.), np.full((n, 3), -9.)
    for a in range(3): np.minimum.at(lo[:, a], k, e.Q[..., a].min(1)); np.maximum.at(hi[:, a], k, e.Q[..., a].max(1))
    LO, HI = lo[k], hi[k]; within = lambda a, b: (((LO > a) & (HI < b)).all(1)) | (((LO > (-b[0], a[1], a[2])) & (HI < (-a[0], b[1], b[2]))).all(1))
    turn = np.linspace(0, 2 * np.pi, many(17, 57))
    def spin(c, profile, tag, way):
        p = np.array(profile, float); new.grid(np.stack([c[0] + p[:, :1] * np.cos(turn), c[1] + p[:, :1] * np.sin(turn), np.broadcast_to(c[2] + way[2] * p[:, 1:], (len(p), len(turn)))], -1), tag, way)

    # ------------------------------------------------ headlamps behind their covers
    lid = e.of(PAINT) & within((.565, .505, -2.31), (.865, .710, -1.88)) & e.box(.57, .86, .51, .71, -2.31, -1.88); print("   cover", int(lid.sum())); e.recolour(lid, COVER, 255)
    e.drop |= e.of(HEADLAMP, METAL, CHROME) & e.box(.57, .86, .52, .68, -1.93, -1.80)
    q = np.abs(e.Q[lid].reshape(-1, 3)) * [1, 1, -1]; c = (q[:, :2].min(0) + q[:, :2].max(0)) / 2; a = np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0]); r = np.hypot(q[:, 0] - c[0], q[:, 1] - c[1]); t = np.linspace(-np.pi, np.pi, many(25, 73)); edge = []
    for v in t[:-1]: near = np.abs((a - v + np.pi) % (2 * np.pi) - np.pi) < .16; i = np.where(near)[0][np.argmax(r[near])] if near.any() else None; edge.append([v, r[i], q[i, 2]] if i is not None else edge[-1])
    edge = np.array(edge); edge = np.r_[edge, edge[:1]]; ring = np.c_[c[0] + edge[:, 1] * .992 * np.cos(edge[:, 0]), c[1] + edge[:, 1] * .992 * np.sin(edge[:, 0]), edge[:, 2] + .004]; back = np.c_[c + (ring[:, :2] - c) * .985, np.maximum(ring[:, 2] + .012, -1.868)]
    skin = apollo.lookup(e.Q[lid & (e.c[:, 0] > 0)], -1); a = np.arctan2(e.y - c[1], e.X - c[0]); near = np.where(~lid & e.box(.55, .88, .50, .72, -2.3, -1.79) & (np.hypot(e.X - c[0], e.y - c[1]) < .985 * np.interp(a, edge[:-1, 0], edge[:-1, 1])))[0]; e.drop[near[e.z[near] > skin(np.c_[e.X, e.y][near]) + .006]] = True
    for j in range(3):                                                             # and torn sheet that reaches in from outside
        X, Y, Z = np.abs(e.Q[:, j, 0]), e.Q[:, j, 1], e.Q[:, j, 2]; near = np.where(~lid & ~e.drop & (Z > -2.25) & (Z < -1.80) & (np.hypot(X - c[0], Y - c[1]) < .93 * np.interp(np.arctan2(Y - c[1], X - c[0]), edge[:-1, 0], edge[:-1, 1])))[0]; e.drop[near[Z[near] > skin(np.c_[X, Y][near]) + .015]] = True
    shade(160); new.grid(np.stack([ring, back]), MATTE_BLACK, OUT); shade(150); new.grid(np.stack([back, np.c_[np.repeat(c[None], len(back), 0), np.full(len(back), -1.868)]]), MATTE_BLACK, OUT)
    for x, y, R in ((.638, .5985, .0500), (.7735, .6000, .0610)):
        o = (x, y, -1.890); shade(255); spin(o, [(R + .0060, -.020), (R + .0060, .010), (R + .0040, .0145), (R + .0010, .0135), (R, .008)], CHROME, OUT); shade(225); spin(o, [(R, .009), (R * .80, -.002), (R * .60, -.010)], METAL, OUT)
        h = np.linspace(0, np.pi / 2, many(4, 10)); shade(255); spin(o, [(max(R * .60 * np.cos(v), .0002), -.010 + .026 * np.sin(v)) for v in h], HEADLAMP, OUT)

    # ------------------------------------------------ nose: dark behind the grille, bright badge
    e.recolour(within((-.03, .34, -2.45), (.03, .42, -2.42)) & e.of(METAL, CHROME), METAL, 255)
    bars = e.of(GLOSS_BLACK) & e.box(-1, .56, .30, .46, -2.46, -2.30); p = e.Q[bars].reshape(-1, 3); xs = np.linspace(-.525, .525, many(11, 41)); front = np.array([p[np.abs(np.abs(p[:, 0]) - abs(v)) < .05][:, 2].min() for v in xs]); front = np.polyval(np.polyfit(xs, front, 4), xs)
    shade(70); new.grid(np.stack([np.c_[xs, np.full(len(xs), y), front + .055] for y in (.300, .455)]), MATTE_BLACK, OUT, (1,))
    low = e.box(-1, .56, .17, .30, -2.36, -1.6) & ~e.of(PAINT); e.recolour(low, MATTE_BLACK, 110)

    # ------------------------------------------------ tail lamps
    old = e.of(TAIL) & e.box(.49, .79, .50, .71, 2.17, 2.36); at = apollo.lookup(e.Q[old & (e.c[:, 0] > 0)], 1); print("   old lamps", int(old.sum())); e.drop |= old
    e.drop |= e.of(TAIL, RED_LENS) & e.box(.300, .325, .38, .47, 2.36, 2.46)
    ys = np.linspace(.522, .690, 60); top = lambda x: max([y for y in ys if abs(at(np.array([[x, y]]))[0]) < 5], default=np.nan)
    X = np.linspace(.512, .766, many(9, 60)); T_ = np.array([top(x) for x in X]); X, T_ = X[~np.isnan(T_)], T_[~np.isnan(T_)]
    def lens(x0, x1, y0, y1, tag, s, ribs):
        x = np.linspace(x0, x1, many(6, max(8, int((x1 - x0) / .0035)))); y = np.linspace(0, 1, many(3, ribs * 6 + 1))[:, None]; cap = np.minimum(np.interp(x, X, T_) - .002, y1); Y = y0 + (np.maximum(cap, y0 + .002) - y0) * y; xx = np.broadcast_to(x, Y.shape); z = at(np.stack([xx, np.clip(Y, .5225, .689)], -1).reshape(-1, 2)).reshape(Y.shape)
        bad = np.abs(z) > 5; z = np.where(bad, np.nanmedian(np.where(bad, np.nan, z)), z); rim = np.minimum(np.minimum(x - x0, x1 - x) / .004, 1); rim = rim * np.minimum(np.minimum(y, 1 - y) * (y1 - y0) / .004, 1); shade(s)
        new.grid(np.stack([xx, Y, z + .003 * np.clip(rim, 0, 1) + (0 if lite else .0016 * np.abs(np.sin(np.pi * ribs * y)))], -1), tag, BACK)
    lens(.6175, .7650, .6130, .690, AMBER, 255, 5); lens(.5120, .6145, .6130, .690, METAL, 255, 5); lens(.5120, .6145, .5225, .6100, RED_LENS, 255, 6); lens(.6175, .7650, .5225, .6100, TAIL, 255, 6)

    # ------------------------------------------------ slats, close together, with the dark behind them
    wire = within((-.80, .48, 2.20), (.80, .745, 2.44)) & e.of(GLOSS_BLACK) & (HI[:, 0] - LO[:, 0] > 1.4); p = e.Q[wire].reshape(-1, 3); print("   slats", int(wire.sum()), len(p))
    if len(p):
        grid = np.linspace(0, .78, 27); z = np.array([p[np.abs(np.abs(p[:, 0]) - v) < .04][:, 2].max() if (np.abs(np.abs(p[:, 0]) - v) < .04).any() else np.nan for v in grid]); ok = ~np.isnan(z); curve = np.polyfit(grid[ok] ** 2, z[ok], 3); rows = np.unique(np.round(p[:, 1], 2)); wide = np.array([np.abs(p[np.abs(p[:, 1] - y) < .008][:, 0]).max() for y in rows]); e.drop |= wire
        shade(165)
        for y in np.linspace(.4960, .7280, 14):
            x = np.linspace(-1, 1, many(13, 49)) * (np.interp(y, rows, wide) - .002); new.rod(np.c_[x, np.full(len(x), y), np.polyval(curve, x ** 2) - .004], many(.0030, .0027), GLOSS_BLACK, BACK, many(4, 6), (1,), flat=1.5)
    shade(60); new.grid(np.stack([np.c_[np.linspace(-.500, .500, 9), np.full(9, y), np.full(9, 2.072)] for y in (.40, .76)]), MATTE_BLACK, BACK, (1,)); silencer = e.of(CHROME) & e.box(-1, .50, .44, .66, 1.9, 2.32); e.recolour(silencer, METAL, 70)

    # ------------------------------------------------ letters, plate and pipes
    name = e.of(GLOSS_BLACK) & e.box(-1, .33, .738, .780, 2.405, 2.445); e.recolour(name, CHROME, 255); print("   letters", int(name.sum()))
    beam = e.Q[e.of(18, GLOSS_BLACK, MATTE_BLACK) & e.box(-1, .26, .39, .47, 2.2, 2.5)][..., 2]; z = float(beam.max()) if beam.size else 2.44; print("   beam", round(z, 3)); shade(255); e.plate(.4280, z + .0040, .0, .06, .2450, .0520, "XJ220", BACK, tag=WHITE, ink=GLOSS_BLACK, frame=GLOSS_BLACK, size=(.050, .062, .024))
    pipe = e.of(CHROME, METAL) & e.box(.60, .76, .26, .38, 2.10, 2.32) & (e.c[:, 0] > 0); p = e.Q[pipe].reshape(-1, 3); end = p[p[:, 2] > p[:, 2].max() - .035]; print("   pipe end", p[:, 2].max().round(3), end.min(0).round(3), end.max(0).round(3)); o = (end.min(0) + end.max(0)) / 2; R = .042
    shade(255); spin((o[0], o[1], p[:, 2].max()), [(R, -.060), (R, .002), (R - .0010, .0045), (R - .0030, .0052), (R - .0046, .0035), (R - .0050, .000)], CHROME, BACK); shade(45); spin((o[0], o[1], p[:, 2].max()), [(R - .0050, .001), (.0002, .0008)], MATTE_BLACK, BACK)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99, inside=(.60, .30, 1.05, -.60, 1.6))

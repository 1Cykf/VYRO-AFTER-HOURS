#!/usr/bin/env python3
"""Rebuild the Lamborghini Diablo GT's lamps, whose discs and lenses were ragged and flat.

After photographs of the car: at the back an inner round lamp that is all red, and an outer one of clear
fluted glass with an amber wedge on its outer side; at the front dark lamps behind fluted glass, a bumper
lens that is amber between clear ends, and two round holes beside it that are ducts, not lamps.
The light model is made from the full one.

  python3 tools/finish-diablo.py models/lamborghini-diablo-gt-lite.car models/lamborghini-diablo-gt.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, TRIM_BLACK = 28, 19   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)


def surface(q, way, curve=False):
    """A plane (or one bent across the car) through the outermost of some points."""
    m = lambda x, y: np.stack([np.ones(np.shape(x)), x, y] + ([np.square(x)] if curve else []), -1); w = np.ones(len(q)); M = m(q[:, 0], q[:, 1])
    for _ in range(14): k = np.linalg.lstsq(M * w[:, None], q[:, 2] * w, rcond=None)[0]; o = (q[:, 2] - M @ k) * way; w = np.where(o < -.0015, .04, 1.)
    def put(x, y, up=0.): x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); return np.stack([x, y, m(x, y) @ k + way * np.asarray(up)], -1)
    return put


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    R = .0660; turn = np.linspace(0, 2 * np.pi, many(17, 65)); ring = turn[:-1]

    # ------------------------------------------------ round tail lamps
    e.recolour(e.of(TAIL, 9) & (e.y > .95) & (e.z > .5), STOP, 235)                        # the high brake lamp
    e.recolour(e.of(TAIL, 9) & (e.y < .645) & (e.z > 1.6), RED_LENS, 200)
    for cx, red in ((.5970, True), (.7585, False)):
        cy = .7385; near = (np.hypot(e.X - cx, e.y - cy) < .0725) & (e.z > 2.05) & (e.z < 2.21); old = near & e.of(TAIL, AMBER)
        q = e.Q[old].reshape(-1, 3).copy(); q[:, 0] = np.abs(q[:, 0]); at = surface(q, 1); e.drop |= near & e.of(TAIL, AMBER, GLOSS_BLACK, 9)
        disc = lambda r, up: at(cx + r * np.cos(turn), cy + r * np.sin(turn), up)
        dome = lambda x, y: .0085 * (1 - np.clip(np.hypot(x - cx, y - cy) / R, 0, 1) ** 2.4)
        shade(120); new.grid(np.stack([disc(.0725, -.004), disc(R + .002, -.006), disc(R, -.012)]), GLOSS_BLACK, BACK)
        shade(255); new.rod(at(cx + (R + .0012) * np.cos(ring), cy + (R + .0012) * np.sin(ring), -.0035), .0020, CHROME, BACK, many(4, 8), closed=True)
        lay = lambda x, y, up=0.: at(x, y, dome(x, y) - .006 + np.asarray(up))
        if red:
            for r0, r1, tag, tone in ((0., .0400, STOP, 230), (.0415, R, TAIL, 150)):
                r = np.linspace(max(r0, 1e-4), r1, many(3, 9))[:, None]; shade(tone); new.grid(lay(cx + r * np.cos(turn), cy + r * np.sin(turn)), tag, BACK)
            shade(255); new.rod(lay(cx + .0407 * np.cos(ring), cy + .0407 * np.sin(ring), .0002), .0010, RED_LENS, BACK, many(3, 6), closed=True)
        else:
            Y = .0475; bow = lambda y: .0025 + .0435 * (np.abs(y) / Y) ** 1.75             # the wedge: narrow end at the middle of the lamp
            t = np.unique(np.r_[np.linspace(-np.pi / 2 + .02, np.pi / 2 - .02, many(9, 41)), -np.arcsin(Y / R), np.arcsin(Y / R)]); y = (R * np.sin(t))[:, None]; far = (R * np.cos(t))[:, None]
            u = np.linspace(0, 1, many(4, 17))[None]; cut = np.where(np.abs(y) < Y - 1e-6, np.minimum(bow(y), far), far)
            shade(190); new.grid(lay(cx - far + (cut - .0006 + far) * u, cy + y), METAL, BACK)
            k = np.abs(y[:, 0]) <= Y + 1e-6; shade(255); new.grid(lay(cx + np.minimum(bow(y[k]), far[k]) + (far[k] - np.minimum(bow(y[k]), far[k])) * u, cy + y[k]), AMBER, BACK)
            l = np.linspace(-Y, Y, many(7, 25)); new.rod(lay(cx + np.minimum(bow(l), np.sqrt(R * R - l * l)), cy + l, .0004), .0011, CHROME, BACK, many(3, 6))
        if not lite:                                                                      # fluted glass: fine lines both ways
            for d in np.arange(-.060, .0601, .0060):
                h = np.sqrt((R - .001) ** 2 - d * d)
                for up in (0, 1):
                    s = np.linspace(-h, h, 25); x, y = (cx + d, cy + s) if up else (cx + s, cy + d); x, y = np.broadcast_arrays(x, y)
                    side = np.zeros(25, bool) if red else (np.abs(y - cy) < .0475) & (x - cx > bow(y - cy))
                    for part, tag, tone in ((side, AMBER, 175), (~side, RED_LENS if red else METAL, 170 if red else 105)):
                        for run in np.split(np.flatnonzero(part), np.flatnonzero(np.diff(np.flatnonzero(part)) > 1) + 1):
                            if len(run) > 1: shade(tone); new.rod(lay(x[run], y[run], .0001), .00055, tag, BACK, 4)
        for a in (np.pi, 1.02, -1.02):                                                     # three screws
            shade(150); e.dome(cx + .056 * np.cos(a), cy + .056 * np.sin(a), .0036, .0036, lambda x, y, up=0.: lay(x, y, up), .0004, .0014, GLOSS_BLACK, BACK)

    # ------------------------------------------------ headlamps
    lamp = e.box(.40, .76, .425, .55, -1.80, -1.60)
    bowl = np.abs(e.X - .511) ** 4 / .0925 ** 4 + np.abs(e.y - .4855) ** 4 / .0425 ** 4 < 1       # the reflector's own rounded outline
    e.recolour(lamp & bowl & e.of(HEADLAMP, GLOSS_BLACK) & (e.z > -1.79) & (e.z < -1.68), CHROME, 165)
    at = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), -1.722 - np.asarray(up)), -1)
    shade(150); e.dome(.511, .4855, .0225, .0225, at, .0, .010, HEADLAMP, OUT); shade(255); new.rod(at(.511 + .0245 * np.cos(ring), .4855 + .0245 * np.sin(ring), .001), .0020, METAL, OUT, many(4, 8), closed=True)
    if not lite:                                                                          # the upright flutes of the lamp glass
        for x in np.arange(.428, .596, .0075):
            h = .0400 * (1 - (abs(x - .511) / .0925) ** 4) ** .25; shade(120); new.rod(at(np.full(5, x), .4855 + np.linspace(-h, h, 5), .040), .00045, METAL, OUT, 4)
    round_ = lamp & (np.hypot(e.X - .657, e.y - .487) < .040); e.recolour(round_ & e.of(HEADLAMP), METAL, 120)
    at = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), -1.7475 - np.asarray(up)), -1)
    shade(170); e.dome(.657, .487, .0290, .0290, at, -.004, .002, CHROME, OUT); shade(120); e.dome(.657, .487, .0175, .0175, at, .0, .009, HEADLAMP, OUT)
    a = ring; shade(255); new.rod(at(.657 + .0312 * np.cos(a), .487 + .0312 * np.sin(a), .001), .0022, CHROME, OUT, many(4, 8), closed=True)
    if not lite:
        rim = e.box(.40, .765, .427, .55, -1.96, -1.60) & e.of(GLOSS_BLACK, 14); q = e.Q[rim].reshape(-1, 3).copy(); q[:, 0] = np.abs(q[:, 0]); at = surface(q, -1, True)
        y = np.linspace(.4365, .5325, 7)[None]; out = np.interp(y, [.4365, .445, .458, .5325], [.680, .698, .708, .740]); u = np.linspace(0, 1, 97)[:, None]
        shade(255); new.grid(at(.4065 + (out - .4065) * u, y, -.010 + .0007 * (np.arange(97) % 2)[:, None]), CLEAR, OUT)

    # ------------------------------------------------ bumper lenses
    old = e.box(.41, .64, .258, .30, -2.15, -2.07) & e.of(HEADLAMP, AMBER); q = e.Q[old].reshape(-1, 3).copy(); q[:, 0] = np.abs(q[:, 0]); at = surface(q, -1); e.drop |= old
    y = np.array([.2655, .2672, .2925, .2942])[None]; up = np.array([0, .0022, .0022, 0])
    shade(110); new.grid(at(np.array([[.4165], [.6335]]), np.array([[.2632, .2965]]), -.004), GLOSS_BLACK, OUT)
    for x0, x1, tag, tone in ((.4205, .4540, METAL, 200), (.4552, .5790, AMBER, 255), (.5802, .6295, METAL, 200)):
        shade(tone); x = np.array([x0, x0 + .0012, x1 - .0012, x1])[:, None]; new.grid(at(x, y, up * np.array([0, 1, 1, 0])[:, None]), tag, OUT)
        if not lite:
            for x in np.arange(x0 + .004, x1 - .003, .0045): shade(170 if tag == AMBER else 105); new.rod(at(np.full(3, x), np.linspace(.268, .2918, 3), .0023), .0006, tag, OUT, 4)
    ring_ = np.array([(.4190, .2640), (.6310, .2640), (.6320, .2655), (.6320, .2945), (.6310, .2957), (.4190, .2957), (.4180, .2945), (.4180, .2655)]); shade(255); new.rod(at(ring_[:, 0], ring_[:, 1], .0004), .0014, GLOSS_BLACK, OUT, many(4, 6), closed=True)

    e.recolour(e.of(CHROME) & e.box(-1, .50, .66, .73, 1.9, 2.25), CREAM, 225)             # the script, which as chrome mirrored the blue sky

    # ------------------------------------------------ ducts and mesh
    e.recolour((np.hypot(e.X - .6925, e.y - .2465) < .0275) & (e.z < -1.9) & e.of(HEADLAMP, GLOSS_BLACK), MATTE_BLACK, 35)
    e.recolour(e.box(-1, .29, .125, .26, -2.12, -2.05) & e.of(TRIM_BLACK, MATTE_BLACK), MATTE_BLACK, 80)
    if not lite:
        flat = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), -2.0745 - np.asarray(up)), -1)
        shade(170); viper.comb(new, flat, lambda x, y: (x > -.004) & (x < .280) & (y > .128) & (y < .256), 0., .285, .130, .256, .0130, .0008, METAL, OUT, 3)


if __name__ == "__main__":
    for name in names: finish(name, build, 99)

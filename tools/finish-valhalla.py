#!/usr/bin/env python3
"""Finish the Aston Martin Valhalla's lamps and tail.

After photographs of the car: eight cut-glass blades stand out of the tail at each side, dark red
glass round a bright core. The front lamps hold two satin metal brackets, each with a pair of
crystal running lights, over two dark projectors. The tail also gets open exhausts and its plate.
Photographs do not show which blades flash: here the outer pair is clear and does.
The light model is made from the full one.

  python3 tools/finish-valhalla.py models/aston-valhalla-lite.car models/aston-valhalla.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, CARBON, SHEET = 28, 14, 18   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)
BLADES = [(.518, .739, 0), (.624, .738, 0), (.729, .736, 0), (.834, .734, 1), (.532, .7025, 0), (.637, .7035, 0), (.743, .704, 0), (.847, .704, 1)]


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    turn = np.linspace(0, 2 * np.pi, many(17, 49))

    # ------------------------------------------------ tail blades
    panel = viper.seen(e, e.of(SHEET) & e.box(.44, .93, .62, .78, 1.9, 2.3), 1); L, H, D = .0410, .0082, .0190
    e.drop |= e.of(TAIL) & e.box(.44, .93, .68, .76, 1.95, 2.25)
    for cx, cy, flash in BLADES:
        x = np.array([cx - .03, cx, cx + .03]); z = np.median([panel.z(np.c_[x, np.full(3, cy + d)]) for d in (-.013, .013)], 0); k = np.polyfit(x - cx, z, 1); n = np.array([-k[0], 0, 1]) / np.hypot(k[0], 1)
        def at(s, h, d): return np.stack(np.broadcast_arrays(cx + s * L + n[0] * d, cy + h, k[1] + k[0] * s * L + n[2] * d), -1)
        def facet(rows, tag, light=255): shade(light); new.grid(np.array([[at(*p) for p in row] for row in rows]), tag, BACK)
        side, core = (CREAM, CREAM) if flash else (STOP, TAIL)
        shade(90); facet([[(-1.10, H * 1.25, .0008), (1.10, H * 1.25, .0008)], [(-1.10, -H * 1.25, .0008), (1.10, -H * 1.25, .0008)]], MATTE_BLACK, 90)
        a, b, t = .66, H * .42, H                                                                              # front edge: half length, half height
        for s in (1, -1):
            facet([[(-.80, s * t, .001), (.80, s * t, .001)], [(-a, s * b, D), (a, s * b, D)]], TAIL if flash and s > 0 else side, 225)
            facet([[(s * .80, t, .001), (s * a, b, D)], [(s * 1.0, 0, .001), (s * a, 0, D)]], RED_LENS if not flash else side, 235)
            facet([[(s * 1.0, 0, .001), (s * a, 0, D)], [(s * .80, -t, .001), (s * a, -b, D)]], RED_LENS if not flash else side, 200)
        facet([[(-a, b, D), (a, b, D)], [(-a, -b, D), (a, -b, D)]], core)
        if not lite:
            shade(255); edge = METAL if flash else RED_LENS
            for s in (1, -1): new.rod(at(np.linspace(-a, a, 3), s * b, D), .00055, edge, BACK, 5)
            for q in np.linspace(-.5, .5, 7): new.rod(at(np.full(2, q), np.array([-b, b]), D + .0002), .00035, edge, BACK, 4)   # cuts in the glass
    e.recolour(e.of(TAIL) & e.box(-1, .16, .85, .89, 2.2, 2.3), STOP); e.recolour(e.of(TAIL) & e.box(-1, .03, .53, .545, 2.27, 2.29), GLOSS_BLACK)

    # ------------------------------------------------ exhausts and plate
    e.drop |= e.of(METAL, CHROME) & (np.hypot(e.X - .26, e.y - .257) < .08) & (e.z > 2.0)
    def pipe(profile, tag, light):
        r, z = np.array(profile).T; r = r[:, None]; shade(light); new.grid(np.stack(np.broadcast_arrays(.2600 + r * np.cos(turn), .2570 + r * np.sin(turn), z[:, None]), -1), tag, BACK)
    pipe([(.0405, 2.060), (.0405, 2.240), (.0395, 2.2435)], CHROME, 255); pipe([(.0395, 2.2435), (.0365, 2.2435), (.0355, 2.240)], METAL, 255); pipe([(.0355, 2.240), (.0350, 2.150)], METAL, 90); pipe([(.0350, 2.150), (.0005, 2.148)], MATTE_BLACK, 20)
    face = viper.seen(e, (e.X < .27) & (e.y > .33) & (e.y < .48) & (e.z > 2.0) & ~e.drop, 1); lo, hi, side = face.z(np.array([[.0, .355], [.0, .445], [.2, .400]])); tilt = (hi - lo) / .09; mid = (lo + hi) / 2; print("   plate", lo, hi, side)
    e.plate(.4000, mid + .004, tilt, max(0, (mid - side) / .04), .235, .050, "VALHALLA", BACK, tag=GLOSS_BLACK, ink=CREAM, frame=METAL, size=(.034, .054, .014))

    # ------------------------------------------------ front lamps
    lamp = e.of(HEADLAMP) & (e.z < -1.6); k = viper.ghost.pieces(e)
    for i in np.unique(k[lamp]):
        part = k == i; q = e.Q[part].reshape(-1, 3); w = np.ptp(np.abs(q[:, 0])); top = q[:, 1].min() > .605; h = np.ptp(q[:, 1])
        if not top: e.drop |= part & lamp                                                                    # broken glass in the projectors
        elif w > .085: e.recolour(part, METAL)                                                               # bracket
        elif w > .05: e.recolour(part, CREAM)                                                                # crystal
        else: e.recolour(part, CHROME if w > .01 else CREAM)                                                 # end screw and its light
    crystal = e.of(CREAM) & e.box(.69, .90, .60, .70, -1.82, -1.66) & ~e.drop
    if not lite:
        skin = viper.seen(e, crystal, -1); shade(255)
        for x0, x1, y0, slope in ((.728, .768, .6445, .045), (.827, .866, .6680, .045)):
            for x in np.linspace(x0, x1, 9):
                y = y0 + (x - x0) * slope + np.linspace(-.0075, .0075, 4); z = skin.z(np.c_[np.full(4, x), y]); new.rod(np.c_[np.full(4, x), y, z - .0002], .00040, METAL, OUT, 4)
    for x0, x1, y0, y1, z0 in ((.7098, .7902, .548, .598, -1.8800), (.8198, .8732, .571, .613, -1.8330)):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; body = np.zeros(len(k), bool)
        for i in np.unique(k[e.of(GLOSS_BLACK) & e.box(x0, x1, y0, y1, z0 - .002, z0 + .026)]):
            q = e.Q[k == i].reshape(-1, 3); ax = np.abs(q[:, 0])
            if ax.min() > x0 - .002 and ax.max() < x1 + .002 and q[:, 1].min() > y0 - .002 and q[:, 1].max() < y1 + .002: body |= k == i
        print("   projector", int(body.sum())); e.drop |= body; R = .0205
        def bowl(profile, tag, light=255): r, up = np.array(profile).T; r = r[:, None]; shade(light); new.grid(np.stack(np.broadcast_arrays(cx + r * np.cos(turn), cy + r * np.sin(turn), z0 + .018 - up[:, None] + .35 * r * np.sin(turn) * -1 * 0), -1), tag, OUT)
        bowl([(.0285, -.012), (.0250, .004), (R, .010)], GLOSS_BLACK, 200); bowl([(R, .010), (R - .0014, .0112), (R - .0026, .0090)], CHROME)
        r = np.linspace(R - .0026, .0002, many(4, 9)); bowl([(q, .0090 + .0115 * np.sqrt(1 - (q / (R - .0024)) ** 2 * .98)) for q in r], HEADLAMP)
        if not lite: bowl([(.0118, .0190), (.0113, .0196), (.0108, .0193)], METAL)


if __name__ == "__main__":
    for name in names: finish(name, build, 99)

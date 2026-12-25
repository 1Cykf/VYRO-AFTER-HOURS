#!/usr/bin/env python3
"""Finish the Corvette C8's lamps, tail and nose.

After photographs of the car and GM Authority's film of its indicators: the long hockey-stick
strip in the head lamp is white and turns amber; the short upright one stays white. Behind, the
red bands are tail and brake lamps only; the four outer cells above them are the indicator, which
sweeps outwards, and the four inner ones the reversing lamp. The light model is made from the full one.

  python3 tools/finish-corvette-c8.py models/corvette-c8-lite.car models/corvette-c8.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper); pad, seen, crisp = viper.pad, viper.seen, viper.crisp


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b; right = e.c[:, 0] > 0; k = viper.ghost.pieces(e)
    lo, hi = np.full((k.max() + 1, 3), 9.), np.full((k.max() + 1, 3), -9.)
    for j in range(3): np.minimum.at(lo[:, j], k, e.Q[..., j].min(1)); np.maximum.at(hi[:, j], k, e.Q[..., j].max(1))
    def part(tag, a, b, near=.006):
        out = np.zeros(len(k), bool)
        for A, B in ((a, b), ((-b[0], a[1], a[2]), (-a[0], b[1], b[2]))): out |= ((np.abs(lo - A).max(1) < near) & (np.abs(hi - B).max(1) < near))[k]
        out &= of(tag); assert (out & right).any() and (out & ~right).any(), (tag, a); return out
    # ------------------------------------------------ tail lamps: eight cells over the red bands
    for (a, b), (TL, TR, BR, BL), edges, tag in ((((.624, .819, 1.985), (.803, .865, 2.112)), ((.626, .8475), (.788, .8610), (.7995, .8285), (.669, .8200)), (.624, .668, .712, .755, .802), CREAM),
                                                 (((.407, .806, 2.086), (.556, .845, 2.188)), ((.407, .8315), (.541, .8445), (.5535, .8115), (.436, .8065)), (.405, .4405, .4765, .5125, .556), HEADLAMP)):
        old = part(TAIL, a, b); q = e.Q[old & right].reshape(-1, 3); m = lambda x, y: np.stack([np.ones_like(x), x, y, x * x], -1); w = np.ones(len(q))
        for _ in range(12): c, *_ = np.linalg.lstsq(m(q[:, 0], q[:, 1]) * w[:, None], q[:, 2] * w, rcond=None); w = np.where(q[:, 2] - m(q[:, 0], q[:, 1]) @ c < -.003, .04, 1.)
        put = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, m(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))) @ c + up), -1); e.recolour(old, GLOSS_BLACK, 70)
        line = lambda p, r, x: p[1] + (r[1] - p[1]) * (x - p[0]) / (r[0] - p[0])
        for i, (x0, x1) in enumerate(zip(edges, edges[1:])):
            x0, x1 = x0 + .0022, x1 - .0022; t0, t1 = max(x0, TL[0]), min(x1, TR[0]); b0, b1 = max(x0, BL[0] if i == 0 else x0), min(x1, BR[0])
            if i == 0: b0, b1 = x1 - .004, x1
            pad(new, put, ((t0, line(TL, TR, t0) - .002), (t1, line(TL, TR, t1) - .002), (b1, line(BL, BR, b1) + .002), (b0, line(BL, BR, b0) + .002)), tag, BACK, .0002, .0030, many(3, 7))
            if not lite:                                                                                                     # fine flutes in each cell
                for x in np.linspace(max(t0, b0), min(t1, b1), 7)[1:-1]: y = np.linspace(line(TL, TR, x) - .006, line(BL, BR, x) + .006, 5); new.rod(put(np.full(5, x), y, .0031), .00035, METAL, BACK, 4)
    # ------------------------------------------------ head lamps
    long, short, mark = part(HEADLAMP, (.468, .576, -2.025), (.812, .752, -1.582)), part(HEADLAMP, (.793, .623, -1.805), (.837, .756, -1.552)), part(HEADLAMP, (.838, .667, -1.699), (.865, .744, -1.497))
    e.recolour(long, CREAM, 255); e.recolour(mark, AMBER, 200); face = seen(e, right & of(GLOSS_BLACK) & box(.64, .77, .60, .69, -1.9, -1.6), -1); q = np.linspace(0, 2 * np.pi, many(12, 40)); t = np.linspace(np.pi / 2, .001, many(3, 7))[:, None]
    z = np.median(face.z(np.stack([.706 + .020 * np.cos(q), .648 + .012 * np.sin(q)], -1))); print("   projector", z); f = (np.abs(np.cos(q)) ** 5 + np.abs(np.sin(q)) ** 5) ** -.2
    at = lambda x, y, up: np.stack(np.broadcast_arrays(x, y, z - up), -1); new.grid(at(.706 + .0290 * f * np.sin(t) * np.cos(q), .648 + .0175 * f * np.sin(t) * np.sin(q), .003 + .006 * np.cos(t)), HEADLAMP, OUT)
    new.rod(at(.706 + .0315 * f[:-1] * np.cos(q[:-1]), .648 + .0200 * f[:-1] * np.sin(q[:-1]), .003), .0022, METAL, OUT, many(4, 8), closed=True)
    # ------------------------------------------------ name, plate, exhausts
    name = of(GLOSS_BLACK, MATTE_BLACK, METAL) & (e.X < .26) & (e.y > .840) & (e.y < .872) & (e.z > 2.17) & (hi[k][:, 1] < .875) & (lo[k][:, 1] > .838); print("   old name", int(name.sum())); e.drop |= name
    paint = seen(e, of(0) & (e.X < .3) & (e.y > .55) & (e.y < .89) & (e.z > 2.0), 1); e.write("CORVETTE", lambda x, y: paint(x, .855 + np.asarray(y), .0014), .0420, .0135, .0190, .0024, GLOSS_BLACK, BACK)
    a, b = paint.z(np.array([[.0, .63], [.0, .73]])); print("   plate", a, b); e.plate(.680, (a + b) / 2 + .004, (b - a) / .1, 0., .150, .072, "STINGRAY", BACK, size=(.0195, .050, .0140))
    tips = of(GLOSS_BLACK) & box(.51, .86, .225, .365, 1.84, 2.17); pass
    pipe = tips & (e.X > .620) & (e.X < .850) & (e.y > .260) & (e.y < .364); f = seen(e, pipe & right, 1); q = np.linspace(0, 2 * np.pi, many(16, 64), endpoint=False)
    e.recolour(pipe & (e.z > 2.02), METAL, 235)
    for cx, cy in ((.6825, .3085), (.7925, .3095)):                                                                         # clean round bores in the square tips
        r = np.hypot(e.X - cx, e.y - cy); e.recolour(pipe & (r < .0345), MATTE_BLACK, 40); z = f.z(np.stack([cx + .037 * np.cos(q), cy + .037 * np.sin(q)], -1)); z = np.median(z[np.abs(z) < 8]); print("   pipe", z)
        at = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, z + np.asarray(up)), -1); ring = np.c_[cx + .0335 * np.cos(q), cy + .0335 * np.sin(q)]
        shade(255); new.rod(at(ring[:, 0], ring[:, 1], .001), .0030, CHROME, BACK, many(5, 12), closed=True); shade(150); e.wall(ring, at, .001, -.030, METAL, BACK, .94); shade(20); e.dish(ring * .0 + np.array([cx, cy]) + (ring - [cx, cy]) * .95, (cx, cy), at, .004, MATTE_BLACK, BACK, start=.028); shade(255)
    if not lite: crisp(e)


if __name__ == "__main__":
    for path in names: finish(path, build, ORANGE)

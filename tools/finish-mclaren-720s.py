#!/usr/bin/env python3
"""Finish the McLaren 720S's lamps and tail.

After photographs of the 720S: a row of lit LED lenses over a full light blade in each head lamp, one long tail lamp blade
with its LEDs showing, honeycomb mesh over the vents beside the tail pipes and between them with the McLaren name on it, and
dark red reflectors in the bumper and flanks. The light model is made from the full one.

  python3 tools/finish-mclaren-720s.py models/mclaren-720s-lite.car models/mclaren-720s.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; t = np.linspace(0, 2 * np.pi, many(9, 33))
    def bead(x, y, z, r, high, tag, way): h = np.linspace(.01, np.pi / 2, many(2, 7))[:, None]; new.grid(np.stack([x + r * np.sin(h) * np.cos(t), y + r * np.sin(h) * np.sin(t), z + way[2] * high * np.cos(h) + 0 * t], -1), tag, way)
    def honeycomb(at, x0, x1, y0, y1, cell, r):
        """Hexagon mesh as short bars on a surface."""
        a = cell / np.sqrt(3); n = 3 if lite else 4
        for i in range(int((x1 - x0) / cell) + 2):
            for j in range(int((y1 - y0) / (1.5 * a)) + 2):
                cx, cy = x0 + (i + (j % 2) / 2) * cell, y0 + j * 1.5 * a; p = [(cx + a * np.cos(g), cy + a * np.sin(g)) for g in np.pi * (np.array([1, 3, 5, 7]) / 6)]
                for (xa, ya), (xb, yb) in zip(p[:3], p[1:]):
                    if min(xa, xb) >= x0 - 1e-6 and max(xa, xb) <= x1 and min(ya, yb) >= y0 and max(ya, yb) <= y1: new.rod(np.array([(xa, ya, at(xa, ya)), (xb, yb, at(xb, yb))]), r, GLOSS_BLACK, BACK, n)

    # ------------------------------------------------ head lamps: LED lenses, light blade
    for x, y, z, r in ((.821, .641, -1.656, .0125), (.782, .637, -1.678, .0115), (.738, .624, -1.699, .0100), (.709, .616, -1.718, .0090), (.682, .608, -1.744, .0080), (.651, .598, -1.767, .0070)):
        shade(255); bead(x, y, z - .0010, r * .78, r * .55, HEADLAMP, OUT); new.rod(np.stack([x + r * np.cos(t[:-1]), y + r * np.sin(t[:-1]), np.full(len(t) - 1, z - .0015)], -1), .0013, CHROME, OUT, many(4, 8), closed=True)
    blade = e.of(HEADLAMP) & e.box(.55, .90, .45, .60, -2.2, -1.6); q = np.concatenate([e.Q[blade].reshape(-1, 3)]); q = q[q[:, 0] > 0]; print("   light blade", int(blade.sum())); k = np.polyfit(q[:, 0], q[:, 1:], 3); x = np.linspace(q[:, 0].min() - .008, q[:, 0].max() + .004, many(7, 40)); p = np.stack([x] + [np.polyval(k[:, i], x) for i in (0, 1)], -1); new.rod(p + [0, 0, -.0015], .0056, HEADLAMP, OUT, many(5, 12))

    # ------------------------------------------------ tail lamps: blade and LEDs
    path = np.array([(.384, .8065, 2.149), (.403, .8085, 2.144), (.430, .8110, 2.137), (.463, .8150, 2.127), (.502, .8200, 2.113), (.537, .8240, 2.099), (.574, .8280, 2.083), (.604, .8305, 2.067), (.632, .8310, 2.051), (.656, .8305, 2.034), (.683, .8270, 2.012), (.707, .8220, 1.990), (.730, .8155, 1.964), (.756, .8065, 1.9325), (.778, .7980, 1.904), (.795, .7910, 1.8815), (.808, .7845, 1.8640)])
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; on = lambda s: np.stack([np.interp(s, d, path[:, i]) for i in range(3)], -1); shade(235); new.rod(on(np.linspace(0, d[-1], many(12, 60))) + [.0006, 0, .0010], .0058, TAIL, BACK, many(5, 12)); shade(255)
    if not lite:
        for s in np.arange(.008, d[-1] - .004, .0125): x, y, z = on(s); bead(x + .0020, y, z + .0045, .0040, .0040, TAIL, BACK)
    low = e.of(TAIL) & (e.box(.33, .58, .490, .545, 2.12, 2.25) | e.box(.87, .97, .64, .74, 1.60, 1.90)); print("   reflectors", int(low.sum())); e.recolour(low, RED_LENS, 140)

    # ------------------------------------------------ honeycomb over the vents, the name between the tail pipes
    back = e.of(14) & e.box(.43, .83, .655, .772, 1.70, 2.06); print("   panels behind the vents", int(back.sum())); e.recolour(back, METAL, 120); X = [.48, .50, .55, .60, .65, .70, .75, .80]
    zl = lambda x: np.interp(x, X, [2.155, 2.145, 2.115, 2.075, 2.035, 1.995, 1.965, 1.925]); zu = lambda x: np.interp(x, X, [2.092, 2.087, 2.067, 2.037, 2.002, 1.942, 1.897, 1.840]); side = lambda x, y: zl(x) + (zu(x) - zl(x)) * (y - .675) / .090
    shade(120); honeycomb(side, .505, .785, .655, .772, .030 if lite else .0150, .00115)
    x, y = np.meshgrid(np.linspace(0, .232, 5), np.linspace(.698, .766, 3)); mid = lambda x, y: 2.1720 - .10 * np.asarray(x) ** 2; shade(60); new.grid(np.stack([x, y, mid(x, y)], -1), MATTE_BLACK, BACK); shade(120); honeycomb(lambda x, y: mid(x, y) + .0050, 0, .232, .698, .766, .030 if lite else .0150, .00115)
    shade(255)
    for h in (.6985, .7655): x = np.linspace(0, .232, 7); new.rod(np.stack([x, 0 * x + h, mid(x, 0) + .0060], -1), .0022, GLOSS_BLACK, BACK, many(4, 8))
    e.write("MCLAREN", lambda x, y: np.array([x, .7325 + y + 0 * x, mid(x, 0) + .0110]), .0190, .0190, .0075, .0019, CHROME, BACK)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

#!/usr/bin/env python3
"""Finish the Jeep Grand Commander's lamps.

After photographs of the K8: each head lamp has four lit LED cells, a running-light line along its lower blade and a clear
cover; the slim lamp in the bumper is one clean indicator instead of a speckled strip; the fog lamp is a real projector; behind
the hairline of amber is a full indicator with the reversing lamp at its end, and the lamps low in the bumper are reflectors, not tail lights.
The light model is made from the full one.

  python3 tools/finish-grand-commander.py models/jeep-grand-commander-lite.car models/jeep-grand-commander.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, OUT, RED_LENS, TAIL, finish  # noqa: E402


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    def ray(x, y, sel):
        """Frontmost z of chosen triangles at points on the car's left half."""
        q = e.Q[sel]; A, B, C = q[:, 0], q[:, 1], q[:, 2]; d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); d = np.where(np.abs(d) < 1e-12, 1e-12, d); out = []
        for s, t in zip(np.ravel(x), np.ravel(y)):
            u = ((s - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (t - A[:, 1])) / d; v = ((B[:, 0] - A[:, 0]) * (t - A[:, 1]) - (s - A[:, 0]) * (B[:, 1] - A[:, 1])) / d; k = (u >= 0) & (v >= 0) & (u + v <= 1)
            out.append((A[k, 2] + u[k] * (B[k, 2] - A[k, 2]) + v[k] * (C[k, 2] - A[k, 2])).min() if k.any() else np.nan)
        return np.array(out)
    def bar(x0, x1, mid, half, z, tag, way, puff=.0014, n=None):
        """A lamp bar with round ends; mid(x) is its centre line and z(x) its depth."""
        s = np.linspace(0, 1, n or many(8, 48)); x = x0 + (x1 - x0) * s; v = np.linspace(-1, 1, many(3, 9))[:, None]; h = half * np.sqrt(np.clip(1 - np.clip(1 - np.minimum(x - x0, x1 - x) / half, 0, 1) ** 2, .02, 1)); d = way[2] / abs(way[2]); new.grid(np.dstack([np.broadcast_to(x, (len(v), len(x))), mid(x) + v * h, z(x) + d * puff * (1 - v ** 2)]), tag, way)

    near = e.box(.50, .90, .56, 1.03, -2.50, -1.80)
    # ------------------------------------------------ head lamp: four lit cells, running light, clear cover
    shade(255)
    for x0, x1, y0, y1 in ((.6205, .6590, .9120, .9480), (.6680, .7060, .9120, .9480), (.7180, .7560, .9120, .9480), (.7660, .8040, .9120, .9480)):
        z = np.nanmedian(ray(np.linspace(x0, x1, 5).repeat(3), np.tile([.922, .932, .942], 5), near)); bar(x0, x1, lambda x: 0 * x + (y0 + y1) / 2, (y1 - y0) / 2 * .86, lambda x: 0 * x + z - .0030, HEADLAMP, OUT, .0030, many(6, 20)); print("   cell", round(float(z), 3), end="")
    x = np.linspace(.572, .775, 30); line = lambda v: np.interp(v, [.565, .70, .80], [.8850, .8860, .8900]); z = ray(x, line(x), near & e.of(CHROME)); k = ~np.isnan(z); c = np.polyfit(x[k], z[k], 3); print("  blade", float(np.abs(np.polyval(c, x[k]) - z[k]).max().round(4))); bar(.572, .775, line, .0048, lambda v: np.polyval(c, v) - .0030, HEADLAMP, OUT, .0010)
    lo, hi = lambda v: np.interp(v, [.560, .830], [.8700, .9120]), lambda v: np.interp(v, [.560, .830], [.9760, .9880]); x = np.linspace(.565, .822, 14); f = lambda x, y: np.stack([x * 0 + 1, x, y, x * x, x * y, x ** 3], -1)
    px, py = np.r_[x, x], np.r_[lo(x), hi(x)]; z = ray(px, py, near); k = ~np.isnan(z); px, py, z = px[k], py[k], z[k]; c = np.linalg.lstsq(f(px, py), z, rcond=None)[0]; off = float((f(px, py) @ c - z).max()); print("   cover stands", round(off, 4)); x = np.linspace(.565, .822, many(8, 30)); v = np.linspace(0, 1, many(4, 14))[:, None]; y = lo(x) + (hi(x) - lo(x)) * v; X = np.broadcast_to(x, y.shape); new.grid(np.dstack([X, y, f(X, y) @ c - min(off, .012) - .0010]), CLEAR, OUT)

    # ------------------------------------------------ the slim bumper lamp: a clean indicator
    body = near & ~e.of(HEADLAMP); e.drop |= e.of(HEADLAMP) & e.box(.55, .82, .695, .735, -2.40, -2.15); x = np.linspace(.585, .790, 24); line = lambda v: np.interp(v, [.57, .80], [.7120, .7200]); z = ray(x, line(x), body); k = ~np.isnan(z); c = np.polyfit(x[k], z[k], 2); print("   slim", float(np.abs(np.polyval(c, x[k]) - z[k]).max().round(4)))
    bar(.582, .792, line, .0058, lambda v: np.polyval(c, v) - .0065, CREAM, OUT); bar(.580, .794, line, .0070, lambda v: np.polyval(c, v) - .0085, CLEAR, OUT)

    # ------------------------------------------------ fog lamp
    e.drop |= e.of(HEADLAMP) & e.box(.68, .76, .59, .64, -2.20, -2.15); cx, cy, cz = .7190, .6140, -2.1830; t = np.linspace(0, 2 * np.pi, many(14, 49)); disc = lambda r, z0, high, tag: new.grid(np.stack([np.stack([cx + r * g * np.cos(t), cy + r * g * np.sin(t), cz + z0 - high * (1 - g * g) + (cx + r * g * np.cos(t) - cx) * .22], -1) for g in np.linspace(.01, 1, many(3, 8))]), tag, OUT)
    disc(.0200, -.0030, 0, GLOSS_BLACK); disc(.0150, -.0045, .0050, HEADLAMP); new.rod(np.stack([cx + .0172 * np.cos(t[:-1]), cy + .0172 * np.sin(t[:-1]), cz - .0060 + .0172 * np.cos(t[:-1]) * .22], -1), .0022, CHROME, OUT, many(5, 10), closed=True)

    # ------------------------------------------------ behind: reversing bars and reflectors
    p = e.Q[e.of(AMBER) & e.box(.50, .81, 1.03, 1.07, 2.10, 2.40)].reshape(-1, 3); x = np.abs(p[:, 0]); print("   amber", len(p))
    for x0, x1, tag in ((.565, .658, AMBER), (.689, .754, AMBER), (.760, .792, HEADLAMP)):
        k = (x > x0 - .03) & (x < x1 + .02); c = np.polyfit(x[k], p[k, 2], 2); bar(x0, x1, lambda v: 0 * v + 1.0435, .0115, lambda v: np.polyval(c, v) + .0014, tag, BACK, .0014)
    low = e.of(TAIL) & e.box(.40, .82, .57, .66, 2.10, 2.42); print("   reflectors", int(low.sum())); e.recolour(low, RED_LENS, 255)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

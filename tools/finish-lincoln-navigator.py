#!/usr/bin/env python3
"""Finish the Lincoln Navigator's lamps.

After photographs of the 2022 car: one clean L-shaped running light round two bright projectors, a solid amber lens in the
corner of each head lamp, and tail lamps with an unbroken red band over a clear ribbed lower half that holds the signals
and the reversing lamps. The light model is made from the full one.

  python3 tools/finish-lincoln-navigator.py models/lincoln-navigator-lite.car models/lincoln-navigator.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, OUT, TAIL, finish  # noqa: E402
from cabin_parts import spline  # noqa: E402

SIDE = (1, 0, 0)


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    def ray(a, b, sel, axis, far):
        """Outermost surface of chosen triangles: axis 2 looks along the car at (x, y), axis 0 from the side at (z, y)."""
        i, j = (0, 1) if axis == 2 else (2, 1); q = e.Q[sel]; A, B, C = q[:, 0], q[:, 1], q[:, 2]; d = (B[:, i] - A[:, i]) * (C[:, j] - A[:, j]) - (C[:, i] - A[:, i]) * (B[:, j] - A[:, j]); ok = np.abs(d) > 1e-9; A, B, C, d = A[ok], B[ok], C[ok], d[ok]; out = []
        for s, t in zip(np.ravel(a), np.ravel(b)):
            u = ((s - A[:, i]) * (C[:, j] - A[:, j]) - (C[:, i] - A[:, i]) * (t - A[:, j])) / d; v = ((B[:, i] - A[:, i]) * (t - A[:, j]) - (s - A[:, i]) * (B[:, j] - A[:, j])) / d; k = (u >= 0) & (v >= 0) & (u + v <= 1)
            z = A[k, axis] + u[k] * (B[k, axis] - A[k, axis]) + v[k] * (C[k, axis] - A[k, axis]); out.append((z.max() if far else z.min()) if k.any() else np.nan)
        return np.array(out).reshape(np.shape(a))

    # ------------------------------------------------ head lamps: running light, projectors, amber corner
    shade(255); line = spline([(.8400, 1.0420, -2.1530), (.8400, 1.0220, -2.1740), (.8400, 1.0000, -2.1990), (.8392, .9800, -2.2360), (.8340, .9640, -2.2740), (.8200, .9490, -2.3070), (.7950, .9425, -2.3420), (.7600, .9420, -2.3720), (.7200, .9420, -2.3995), (.6600, .9420, -2.4275), (.6100, .9420, -2.4475), (.5680, .9420, -2.4650)], many(3, 9))
    t = np.gradient(line[:, :2], axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; n = np.stack([-t[:, 1], t[:, 0]], 1); w = np.linspace(-1, 1, many(3, 7)); new.grid(np.stack([np.c_[line[:, :2] + n * a * .0066, line[:, 2] - .0030 * (1 - a * a)] for a in w]), HEADLAMP, OUT)
    a = np.linspace(0, 2 * np.pi, many(17, 65)); c, s = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .6, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .6; g = np.linspace(.004, 1, many(3, 11))[:, None]
    for x, z, slope in ((.6440, -2.4000, .30), (.7650, -2.3200, .22)):
        X, Y = x + .0215 * g * c, .9985 + .0195 * g * s; new.grid(np.stack([X, Y, z + (X - x) * slope - .0110 * (1 - g ** 2)], -1), HEADLAMP, OUT); new.rod(np.stack([x + .0232 * c[:-1], .9985 + .0212 * s[:-1], z + .0232 * c[:-1] * slope - .0010], -1), .0014, CHROME, OUT, many(5, 9), closed=True)
    cover = e.of(CLEAR) & e.box(.78, .90, .90, 1.08, -2.34, -1.95); y = np.linspace(.9520, 1.0500, many(4, 12)); u = np.linspace(0, 1, many(4, 14)); Y, U = np.meshgrid(y, u); front = -2.1580 + 0 * Y; back = np.interp(Y, [.9520, 1.0500], [-2.0800, -2.0080]); Z = front + (back - front) * U; X = ray(Z, Y, cover, 0, True); print("   amber corner", int(np.isnan(X).sum()), "missed"); X = np.where(np.isnan(X), np.nanmean(X), X) - .0030; new.grid(np.stack([X, Y, Z], -1), AMBER, SIDE)
    if not lite:
        for k in range(1, 11): new.rod(np.stack([X[:, k] + .0007, Y[:, k], Z[:, k]], -1), .0007, AMBER, SIDE, 5)

    # ------------------------------------------------ tail lamps: red over clear, with signals and reversing lamps
    back = e.of(2, 3, 7, TAIL, 28) & e.box(.40, .92, 1.00, 1.10, 2.05, 2.56)
    def band(x0, x1, y0, y1, tag, lift, nx, ny=2):
        x, y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny)); mid = ray(x[0], 0 * x[0] + 1.0560, back, 2, True); ok = ~np.isnan(mid); z = np.interp(x, x[0][ok], mid[ok]); bulge = lift + .0030 * np.sin(np.pi * np.linspace(0, 1, ny))[:, None]; new.grid(np.stack([x, y, z + bulge + (1.056 - y) * .10], -1), tag, BACK); return x[0], z[0]
    for x0, x1, n in ((.6000, .7400, 12), (.7580, .8700, 26)):
        shade(200); band(x0, x1, 1.0230, 1.0980, GLOSS_BLACK, .0025, many(5, n)); shade(255); band(x0, x1, 1.0660, 1.0970, TAIL, .0045, many(5, n), many(3, 7))
        band(x0, x1, 1.0250, 1.0620, AMBER if x0 > .75 else CREAM, .0045, many(5, n), many(3, 7)); shade(230)
        for y in np.linspace(1.0330, 1.0540, many(2, 4)): x, z = band(x0, x1, y - .0004, y + .0004, CHROME, .0078, many(5, n)); 
        for y in (1.0240, 1.0640): x = np.linspace(x0, x1, many(5, n)); z = ray(x, 0 * x + 1.056, back, 2, True); ok = ~np.isnan(z); new.rod(np.stack([x[ok], 0 * x[ok] + y, z[ok] + .0062 + (1.056 - y) * .10], -1), .0013, CHROME, BACK, many(4, 8))


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

#!/usr/bin/env python3
"""Finish the Jeep Gladiator's nose and tail.

After photographs of the JT Rubicon: round LED head lamps with a halo, twin low beams between chrome lips and a clear cover
where there were dark holes; whole fog lamps; clean fender lamps, white with the turn signal in them and amber at the end; tail
lamps with a red ring, red cells above and below and the white reversing lamp and turn signal between; reflectors in the rear
bumper; and bumpers and wheel arches in dull plastic instead of gloss black. The light model is made from the full one.

  python3 tools/finish-gladiator.py models/jeep-gladiator-lite.car models/jeep-gladiator.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish  # noqa: E402

PLASTIC = 18


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    def ray(x, y, sel):
        """Frontmost z of chosen triangles at points on the car's left half."""
        q = e.Q[sel]; A, B, C = q[:, 0], q[:, 1], q[:, 2]; d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); d = np.where(np.abs(d) < 1e-12, 1e-12, d); out = []
        for s, t in zip(np.ravel(x), np.ravel(y)):
            u = ((s - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (t - A[:, 1])) / d; v = ((B[:, 0] - A[:, 0]) * (t - A[:, 1]) - (s - A[:, 0]) * (B[:, 1] - A[:, 1])) / d; k = (u >= 0) & (v >= 0) & (u + v <= 1)
            out.append((A[k, 2] + u[k] * (B[k, 2] - A[k, 2]) + v[k] * (C[k, 2] - A[k, 2])).min() if k.any() else np.nan)
        return np.array(out)
    def block(x0, x1, y0, y1, r, z, tag, way, puff=.0016):
        """A lamp face with rounded corners, slightly domed, lying on z(x, y)."""
        t = np.linspace(0, 2 * np.pi, many(17, 65)); c, s = np.cos(t), np.sin(t); px, py = np.sign(c) * np.minimum(np.abs(c) * 9, 1), np.sign(s) * np.minimum(np.abs(s) * 9, 1); hx, hy = (x1 - x0) / 2, (y1 - y0) / 2; ex, ey = np.where(np.abs(c) > .02, np.sign(c), 0) * (hx - r) + r * c, np.where(np.abs(s) > .02, np.sign(s), 0) * (hy - r) + r * s
        g = np.linspace(0.002, 1, many(3, 8))[:, None]; X, Y = (x0 + x1) / 2 + ex * g, (y0 + y1) / 2 + ey * g; new.grid(np.stack([X, Y, z(X, Y) + way[2] / abs(way[2]) * puff * (1 - g ** 4)], -1), tag, way)

    # ------------------------------------------------ dull plastic bumpers and wheel arches
    shade(255); gloss = e.of(GLOSS_BLACK); m = gloss & (((e.z < -2.33) & (e.y > .34) & (e.y < .82)) | ((e.z > 2.20) & (e.y > .48) & (e.y < .80)) | ((e.X > .61) & (np.abs(e.z) > .75) & (e.y > .50) & (e.y < 1.20) & ~((e.z > 2.10) & (e.y > .88)))); print("   plastic", int(m.sum())); e.recolour(m, PLASTIC, 235)

    # ------------------------------------------------ head lamps
    cx, cy, R = .4840, 1.0450, .0900; t = np.linspace(0, 2 * np.pi, 25)[:-1]; near = e.box(.30, .70, .80, 1.25, -2.60, -2.20)
    for r in (.080, .086, .092, .098, .104): z = ray(cx + r * np.cos(t), cy + r * np.sin(t), near); print("   ring", r, np.nanmin(z).round(3), np.nanmedian(z).round(3), np.nanmax(z).round(3))
    r = .094; x, y = cx + r * np.cos(t), cy + r * np.sin(t); z = ray(x, y, near); k = ~np.isnan(z); M = np.stack([x * 0 + 1, x, y], -1); c = np.linalg.lstsq(M[k], z[k], rcond=None)[0]; print("   plane", c.round(3), "off", np.abs(M[k] @ c - z[k]).max().round(4)); on = lambda up: lambda x, y: c[0] + c[1] * x + c[2] * y + up
    far = np.hypot(e.X - cx, e.y - cy); e.drop |= (far < .0850) & near & ~e.of(PAINT); T = np.linspace(0, 2 * np.pi, many(25, 97))
    def disc(r0, r1, deep0, deep1, tag, s=255): shade(s); g = np.linspace(0, 1, many(3, 7))[:, None]; q = r0 + (r1 - r0) * g; X, Y = cx + q * np.cos(T), cy + q * np.sin(T); new.grid(np.stack([X, Y, on(0)(X, Y) + deep0 + (deep1 - deep0) * g], -1), tag, OUT)
    disc(.0004, .0800, .0300, .0220, GLOSS_BLACK); disc(.0800, .0930, .0220, .0010, CHROME, 200)
    X, Y = cx + .0775 * np.cos(T[:-1]), cy + .0775 * np.sin(T[:-1]); new.rod(np.stack([X, Y, on(.0170)(X, Y)], -1), .0040, HEADLAMP, OUT, many(5, 12), closed=True)
    for s in (-1, 1):
        block(cx + s * .0300 - .0260, cx + s * .0300 + .0260, cy - .0165, cy + .0165, .0050, on(.0130), HEADLAMP, OUT, .0050)          # low beams, side by side
        X = np.linspace(-.0600, .0600, many(9, 40)); Y = np.full(len(X), s * .0225); new.rod(np.stack([cx + X, cy + Y, on(.0115)(cx + X, cy + Y)], -1), .0030, CHROME, OUT, many(5, 10))
        a = np.linspace(-.95, .95, many(7, 34)); g = np.linspace(0, 1, many(2, 7))[:, None]; lo = .0300; hi = .0690 * np.cos(a); hx = .0690 * np.sin(a) * .92; YY = lo + (np.maximum(hi, lo + .001) - lo) * g; XX = np.broadcast_to(hx, YY.shape); shade(205); new.grid(np.stack([cx + XX, cy + s * YY, on(.0210)(cx + XX, cy + s * YY) - .0050 * g], -1), METAL, OUT); shade(255)
        block(cx - .0200, cx + .0200, cy + s * .0460 - .0095, cy + s * .0460 + .0095, .0040, on(.0140), HEADLAMP, OUT, .0030)          # high beams, above and below
    g = np.linspace(.005, 1, many(4, 12))[:, None]; X, Y = cx + .0925 * g * np.cos(T), cy + .0925 * g * np.sin(T); new.grid(np.stack([X, Y, on(-.0015)(X, Y) - .0130 * (1 - g ** 2)], -1), CLEAR, OUT)

    # ------------------------------------------------ fog lamps
    e.drop |= e.of(HEADLAMP) & e.box(.49, .62, .60, .73, -2.70, -2.56); fx, fy, fz = .5560, .6670, -2.6180; ring = lambda r0, r1, a, b, tag: new.grid(np.stack([np.stack([fx + q * np.cos(T), fy + q * np.sin(T), fz + a + (b - a) * (q - r0) / (r1 - r0) + 0 * T], -1) for q in np.linspace(r0, r1, many(3, 7))]), tag, OUT)
    ring(.0004, .0400, .0000, .0000, GLOSS_BLACK); ring(.0230, .0370, -.0010, -.0100, CHROME); ring(.0004, .0235, -.0085, -.0030, HEADLAMP); ring(.0004, .0385, -.0160, -.0105, CLEAR)

    # ------------------------------------------------ fender lamps
    old = e.of(HEADLAMP) & e.box(.68, .92, .94, 1.08, -2.52, -2.36); p = e.Q[old].reshape(-1, 3); X = np.abs(p[:, 0]); x0, x1, y0, y1 = X.min(), X.max(), p[:, 1].min(), p[:, 1].max(); f = lambda x, y: np.stack([x * 0 + 1, x, y, x * x, x * y, x ** 3], -1); c2 = np.linalg.lstsq(f(X, p[:, 1]), p[:, 2], rcond=None)[0]; err = np.abs(f(X, p[:, 1]) @ c2 - p[:, 2]).max(); print("   fender", [round(float(v), 3) for v in (x0, x1, y0, y1)], "fit", err.round(4))
    e.drop |= old; x1 = min(x1, .8960); h = y1 - y0; s = lambda up: lambda x, y: f(x, y) @ c2 + up - .0035
    block(x0 + .002, x1 - .002, y0 + .002, y1 - .002, .005, s(-.0030), CLEAR, OUT, .0050); block(x0 + .004, x1 - .003, y0 + h * .36, y1 - .004, .004, s(-.0020), CREAM, OUT, .0020); block(x0 + .004, x1 - .003, y0 + .004, y0 + h * .30, .003, s(-.0020), HEADLAMP, OUT, .0016)

    # ------------------------------------------------ tail lamps and rear reflectors
    e.drop |= e.of(TAIL) & e.box(.727, .823, .975, 1.147, 2.60, 2.66); flat = lambda z: lambda x, y: 0 * x + z
    block(.7270, .8190, .9740, 1.1470, .008, flat(2.6365), GLOSS_BLACK, BACK, 0)
    for a, b, tag in ((1.1045, 1.1400, TAIL), (1.0390, 1.0990, CREAM), (1.0120, 1.0335, HEADLAMP), (.9810, 1.0065, TAIL)): block(.7345, .8110, a, b, .005, flat(2.6385), tag, BACK, .0022)
    low = e.of(TAIL) & e.box(.50, .80, .60, .76, 2.55, 2.72); print("   reflectors", int(low.sum())); e.recolour(low, RED_LENS, 255)
    sign = e.of(METAL, CHROME, CREAM, 19) & e.box(-1, .36, .98, 1.22, 2.58, 2.70); print("   badge", int(sign.sum())); e.recolour(sign, METAL, 255)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

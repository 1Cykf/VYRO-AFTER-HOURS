#!/usr/bin/env python3
"""Finish the Mazda Furai's nose and tail.

After photographs of the 2008 car: each head lamp is a clear lens over blue-lit blades instead of a white blank, with a slim
amber indicator along its lower edge; the wing is red; and an amber strand runs inside the outermost red one behind.
The light model is made from the full one.

  python3 tools/finish-furai.py models/mazda-furai-lite.car models/mazda-furai.car
"""
import os
import sys

import numpy as np
from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CLEAR, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

BLUE = 12


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    def fit(sel, n):
        """Smooth z(x, y) through chosen triangles."""
        p = e.Q[sel].reshape(-1, 3).copy(); p[:, 0] = np.abs(p[:, 0]); m0 = p[:, :2].mean(0); m = lambda x, y: np.stack([((x - m0[0]) * 5) ** i * ((y - m0[1]) * 5) ** j for i in range(n + 1) for j in range(n + 1 - i)], -1)
        c = np.linalg.lstsq(m(p[:, 0], p[:, 1]), p[:, 2], rcond=None)[0]; print("   fitted", len(p), float(np.abs(m(p[:, 0], p[:, 1]) @ c - p[:, 2]).mean().round(5))); return lambda x, y: m(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))) @ c
    def curve(p, n):
        p = np.array(p, float)
        for _ in range(3): p = np.vstack([p[:1], *[[.75 * a + .25 * b, .25 * a + .75 * b] for a, b in zip(p[:-1], p[1:])], p[-1:]])
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t = np.linspace(0, d[-1], n); return np.stack([np.interp(t, d, p[:, i]) for i in (0, 1)], -1)

    # ------------------------------------------------ head lamps
    big = np.linalg.norm(np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]), axis=1) / 2
    lens = e.of(HEADLAMP) & e.box(.655, .855, .425, .625, -1.86, -1.58) & (big > 3e-5); p = e.Q[lens].reshape(-1, 3); print("   lens", int(lens.sum()), np.abs(p[:, 0]).min().round(3), np.abs(p[:, 0]).max().round(3), p.min(0).round(3), p.max(0).round(3))
    g = np.unique(np.c_[np.abs(p[:, 0]), p[:, 1:]].round(4), axis=0); _, k = np.unique(g[:, :2], axis=0, return_index=True); g = g[k]; flat, edge = LinearNDInterpolator(g[:, :2], g[:, 2]), NearestNDInterpolator(g[:, :2], g[:, 2])
    def skin(x, y): z = flat(x, y); return np.where(np.isnan(z), edge(x, y), z)
    p = np.unique(np.c_[np.abs(p[:, 0]), p[:, 1]].round(4), axis=0); c = p.mean(0); w, V = np.linalg.eigh(np.cov((p - c).T)); long = V[:, 1] * np.sign(V[1, 1]); wide = np.array([-long[1], long[0]]); s, t = (p - c) @ long, (p - c) @ wide; print("   axis", c.round(3), long.round(3), s.min().round(3), s.max().round(3), t.min().round(3), t.max().round(3))
    bins = np.linspace(s.min(), s.max(), 15); top = np.array([t[np.abs(s - b) < .014].max() if (np.abs(s - b) < .014).any() else 0 for b in bins]); low = np.array([t[np.abs(s - b) < .014].min() if (np.abs(s - b) < .014).any() else 0 for b in bins])
    e.drop |= lens; u = np.linspace(s.min(), s.max(), many(10, 60)); T, L = np.interp(u, bins, top), np.interp(u, bins, low)
    sheet = lambda a, b, n: tuple((c[:, None, None] + long[:, None, None] * u + wide[:, None, None] * ((L + (T - L) * a) * (1 - n) + (L + (T - L) * b) * n)))
    v = np.linspace(0, 1, many(3, 9))[:, None]; x, y = sheet(0, 1, v); shade(70); new.grid(np.stack([x, y, skin(x, y) + .0100], -1), GLOSS_BLACK, OUT)
    for i, (a, b, tag, up) in enumerate(((.04, .17, AMBER, .0015), (.24, .40, HEADLAMP, .0035), (.42, .47, BLUE, .0045), (.52, .68, HEADLAMP, .0035), (.70, .75, BLUE, .0045), (.80, .95, HEADLAMP, .0035))):
        x, y = sheet(a, b, v); shade(255); new.grid(np.stack([x, y, skin(x, y) + up - .0025 * (1 - (2 * v - 1) ** 2)], -1), tag, OUT)
    x, y = sheet(0, 1, v); shade(255); new.grid(np.stack([x, y, skin(x, y) - .0010], -1), CLEAR, OUT)

    # ------------------------------------------------ the wing, red as on the real car
    m = e.of(MATTE_BLACK, 14, RED_LENS, GLOSS_BLACK) & e.box(-1, .950, .800, .930, 1.900, 2.225); m &= ~((e.X > .095) & (e.X < .125)); print("   wing", int(m.sum())); e.recolour(m, 24, 235); e.recolour(m & (e.y > .872) & (e.z > 2.18), GLOSS_BLACK, 255)

    # ------------------------------------------------ behind: an amber strand inside the outer red one
    red = fit(e.of(TAIL) & e.box(.50, .83, .19, .60, 1.93, 2.07), 4); l = curve([(.560, .5790), (.640, .5660), (.708, .5400), (.748, .4800), (.764, .4000), (.785, .3000)], many(20, 90)); v = np.linspace(-1, 1, many(3, 7))
    d = np.gradient(l, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; n = np.c_[-d[:, 1], d[:, 0]]; q = l[None] + n[None] * v[:, None, None] * .0050; z = red(q[..., 0], q[..., 1]) + .0060 + .0030 * (1 - v[:, None] ** 2); print("   strand z", z.min().round(3), z.max().round(3)); shade(255); new.grid(np.dstack([q[..., 0], q[..., 1], z]), AMBER, BACK)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

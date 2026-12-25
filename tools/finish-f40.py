#!/usr/bin/env python3
"""Finish the Ferrari F40 LM's lamps.

After photographs of the car: at each side of the tail a ribbed amber lamp, the indicator, with a
clear reversing lamp in its middle, beside a ribbed red one whose middle lights with the brakes.
In the nose two round lamps of different sizes, ribbed glass in bright bowls and chrome rims; the
only amber in front is the little round lamp on the wing. The light model is made from the full one.

  python3 tools/finish-f40.py models/ferrari-f40-lm-lite.car models/ferrari-f40-lm.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP = 28   # a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL, finish  # noqa: E402


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    def face(cx, cy, z, way):
        """Points on a lamp's face: (x, y, lift) from its middle -> xyz."""
        return lambda x, y, up=0.: np.stack(np.broadcast_arrays(cx + np.asarray(x, float), cy + np.asarray(y, float), z + way[2] * np.asarray(up, float)), -1)
    turn = np.linspace(0, 2 * np.pi, many(25, 73))
    def band(put, profile, tag, way): r, up = np.array(profile).T; r = r[:, None]; new.grid(put(r * np.cos(turn), r * np.sin(turn), up[:, None]), tag, way)
    def ring(put, r, up, thick, tag, way): new.rod(put(r * np.cos(turn[:-1]), r * np.sin(turn[:-1]), up), thick, tag, way, many(5, 10), closed=True)
    def ribs(put, r0, r1, lift, tag, line, way, pitch=.0056, deep=.0011):
        """Glass between two radii with upright ribs, each parted from the next by a dark line."""
        n = int(np.ceil(r1 / pitch)); edges = np.r_[-r1, np.arange(-n + 1, n) * pitch, r1]; edges = np.unique(np.r_[edges, -r0, r0] if r0 else edges)
        for a, b in zip(edges, edges[1:]):
            if b - a < 1e-5: continue
            x = np.linspace(a, b, many(2, 5)); hump = deep * np.sin(np.linspace(0, np.pi, len(x))); far = np.sqrt(np.maximum(r1 ** 2 - x ** 2, 0)); near = np.sqrt(np.maximum(r0 ** 2 - x ** 2, 0)); mid = abs(a + b) / 2 < r0
            for s in ((1, -1) if mid else (0,)):
                y = np.linspace(near, far, many(3, 5)) * s if s else np.linspace(-far, far, many(5, 9))
                new.grid(put(x, y, lift(np.hypot(x, y)) + hump), tag, way)
                if not lite and a > -r1 + 1e-6: yy = y[:, 0]; new.rod(put(np.full(len(yy), a), yy, lift(np.hypot(a, yy)) + .0002), .00042, line, way, 4)

    # ------------------------------------------------ tail lamps
    for cx, cy, z, amber in ((.550, .673, 2.2125, False), (.7265, .678, 2.1960, True)):
        e.drop |= e.of(TAIL, AMBER, RED_LENS, STOP) & (np.hypot(e.X - cx, e.y - cy) < .080) & (e.z > 2.13)
        e.drop |= e.of(MATTE_BLACK) & (np.hypot(np.abs(e.Q[..., 0]) - cx, e.Q[..., 1] - cy).max(1) < .0715) & (e.z > 2.13); put = face(cx, cy, z, BACK)   # the holder behind the old lens
        lift = lambda r: .0125 - .0085 * (np.asarray(r) / .070) ** 2; inner = .0275 if amber else .0305
        shade(90); band(put, [(.0705, .002), (.001, .001)], MATTE_BLACK, BACK); shade(235)
        ribs(put, inner + .0012, .0690, lift, AMBER if amber else TAIL, MATTE_BLACK if amber else RED_LENS, BACK)
        shade(255); ring(put, .0700, .0042, .0024, GLOSS_BLACK, BACK); ring(put, inner + .0006, lift(inner) + .0006, .0011, METAL if amber else RED_LENS, BACK)
        if amber: shade(255); ribs(put, 0, inner, lambda r: lift(r) + .0008, HEADLAMP, METAL, BACK, .0046)
        else: shade(190); ribs(put, 0, inner, lambda r: lift(r) + .0008, STOP, RED_LENS, BACK, .0046); shade(255)

    # ------------------------------------------------ head lamps
    e.drop |= e.of(HEADLAMP) & e.box(.52, .82, .40, .58, -1.75, -1.64)
    for cx, cy, z, R in ((.7345, .4935, -1.6800, .0735), (.5950, .4915, -1.7080, .0610)):
        put = face(cx, cy, z, OUT); lift = lambda r, R=R: .0120 - .0080 * (np.asarray(r) / R) ** 2
        shade(120); band(put, [(R + .010, -.004), (R + .009, .001), (R, .002)], MATTE_BLACK, OUT)                             # rubber seat
        shade(255); q = np.linspace(1, .02, many(4, 10)); band(put, [(R * s, .003 - .030 * (1 - s * s)) for s in q], CHROME, OUT)   # bowl
        ribs(put, .0165, R - .0015, lift, HEADLAMP, METAL, OUT, .0062, .0014)
        band(put, [(.0168, lift(.0165)), (.0150, lift(.0150) + .0016), (.0085, lift(.0085) + .0010), (.0080, lift(.008) - .003), (.001, lift(0) - .003)], CHROME, OUT)   # cap over the bulb
        ring(put, R + .0004, .0044, .0034, CHROME, OUT); ring(put, .0168, lift(.0165) + .0004, .0010, METAL, OUT)

    # ------------------------------------------------ indicator on the wing
    old = e.of(AMBER) & e.box(.88, .94, .48, .55, -1.55, -1.45); q = e.Q[old & (e.c[:, 0] > 0)].reshape(-1, 3); c = (q.min(0) + q.max(0)) / 2; e.drop |= old
    near = e.of(PAINT) & (e.c[:, 0] > 0) & (np.linalg.norm(e.c - c, axis=1) < .07); a, b, d = np.moveaxis(e.Q[near], 1, 0); n = np.cross(b - a, d - a); n *= np.sign(n[:, :1]); n = n.sum(0); n /= np.linalg.norm(n)
    v = e.Q[near].reshape(-1, 3); m = v.mean(0); c = c - n * ((c - m) @ n); u = np.cross([0, 1., 0], n); u /= np.linalg.norm(u); w = np.cross(n, u); print("   wing lamp", c.round(4), n.round(3))
    at = lambda r, up: c + (r * np.cos(turn))[..., None] * u + (r * np.sin(turn))[..., None] * w + np.asarray(up, float)[..., None] * n
    prof = lambda p: at(np.array(p)[:, :1], np.array(p)[:, 1:] * np.ones_like(turn))
    new.grid(prof([(.0205, -.004), (.0205, .0030), (.0185, .0046), (.0165, .0040)]), GLOSS_BLACK, n)
    new.grid(prof([(.0168, .0030), (.0160, .0072), (.0130, .0100), (.0080, .0120), (.0002, .0126)]), AMBER, n)
    if not lite:
        for r, up in ((.0135, .0099), (.0100, .0115), (.0062, .0124)): new.rod(at(r, np.full(len(turn), up))[:-1], .0005, METAL, n, 4, closed=True)

    # ------------------------------------------------ exhaust: bare steel rims, not painted ones
    pipes = e.of(PAINT) & (e.X < .15) & (e.y > .285) & (e.y < .395) & (e.z > 2.0)
    r = np.minimum(np.hypot(e.X - .092, e.y - .343), np.hypot(e.X, e.y - .353)); pipes &= (r < .047); print("   exhaust rims", int(pipes.sum())); e.recolour(pipes, METAL, 220)


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE)

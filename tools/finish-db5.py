#!/usr/bin/env python3
"""Finish the Aston Martin DB5's lamps and tail.

After photographs of the car: at each side of the tail an amber indicator over a red tail and brake
lamp over a clear reversing lamp, all with rings moulded in the glass; plain red reflectors in the
bumper, a black number plate and open exhausts. In front, ribbed head lamps in bright bowls, and
under each a small clear lamp that is side light and indicator.
The light model is made from the full one.

  python3 tools/finish-db5.py models/aston-db5-lite.car models/aston-db5.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP = 28   # a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    turn = np.linspace(0, 2 * np.pi, many(21, 73))
    def lamp(cx, cy, z, tilt, way):
        """A round lamp whose face leans by `tilt`: helpers for points, bands and rings on it."""
        put = lambda x, y, up=0.: np.stack(np.broadcast_arrays(cx + np.asarray(x, float), cy + np.asarray(y, float), z + tilt[0] * np.asarray(x) + tilt[1] * np.asarray(y) + way[2] * np.asarray(up, float)), -1)
        def band(profile, tag): r, up = np.array(profile).T; r = r[:, None]; new.grid(put(r * np.cos(turn), r * np.sin(turn), up[:, None]), tag, way)
        def ring(r, up, thick, tag, sides=many(4, 8)): new.rod(put(r * np.cos(turn[:-1]), r * np.sin(turn[:-1]), up), thick, tag, way, sides, closed=True)
        return put, band, ring
    def ringed(l, R, high, tag, line, middle, pitch):
        """Domed glass with rings moulded in it, and a bull's-eye in another finish."""
        put, band, ring = l; dome = lambda r: high * np.sqrt(np.maximum(1 - (np.asarray(r) / R) ** 2 * .96, 0)); edge = R * .36; n = max(2, int(round((R - edge) / pitch)))
        r = np.linspace(R, edge, n + 1)
        for a, b in zip(r, r[1:]):
            q = np.linspace(a, b, many(2, 5)); band([(x, dome(x) + .0007 * np.sin(np.pi * (a - x) / (a - b))) for x in q], tag)
            if not lite: ring(b, dome(b) + .0002, .00038, line, 4)
        band([(x, dome(x) + .0004) for x in np.linspace(edge, .0002, many(3, 7))], middle)
        if not lite: ring(edge * .5, dome(edge * .5) + .0006, .00030, line, 4)

    # ------------------------------------------------ tail lamps
    e.drop |= e.of(TAIL, AMBER) & e.box(.57, .68, .54, .81, 2.10, 2.20)
    for cy, tag, line, middle in ((.7602, AMBER, MATTE_BLACK, AMBER), (.6750, TAIL, RED_LENS, STOP), (.5900, HEADLAMP, METAL, HEADLAMP)):
        l = put, band, ring = lamp(.6241, cy, 2.1555, (.015, -.016), BACK)
        shade(150); band([(.0398, .001), (.0010, .0005)], METAL if tag == HEADLAMP else MATTE_BLACK); shade(255)
        ringed(l, .0388, .0300, tag, line, middle, .0044); ring(.0394, .0030, .0016, CHROME)
        for s in (-1, 1): a = np.linspace(0, 2 * np.pi, many(6, 13)); h = np.linspace(np.pi / 2, .001, many(2, 4))[:, None]; new.grid(put(s * .0340 + .0024 * np.sin(h) * np.cos(a), .0024 * np.sin(h) * np.sin(a), .0160 + .0022 * np.cos(h)), CHROME, BACK)   # screws

    # ------------------------------------------------ bumper reflectors, exhausts
    e.recolour(e.of(TAIL) & e.box(.60, .65, .36, .415, 2.25, 2.28), RED_LENS, 235)
    k = viper.ghost.pieces(e); n = np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    for x0, x1 in ((-.531, -.465), (-.400, -.334)):
        near = e.of(CHROME) & (e.c[:, 0] > x0) & (e.c[:, 0] < x1) & (e.y > .24) & (e.y < .326) & (e.z > 1.985) & (e.z < 2.262)
        for i in np.unique(k[near]):
            pipe = k == i; q = e.Q[pipe].reshape(-1, 3)
            if np.abs(np.r_[q.min(0), q.max(0)] - [x0 + .001, .242, 1.989, x1 - .001, .324, 2.259]).max() > .004: continue
            m = q.mean(0); w = np.linalg.eigh(np.cov((q - m).T))[1][:, -1]; w *= np.sign(w[2]); d = e.c - m; out = d - (d @ w)[:, None] * w; r = np.linalg.norm(out, axis=1)
            bore = pipe & (((out * n).sum(1) < -.3 * r) | ((n @ w > .5) & (r < r[pipe].max() * .8))); print("   exhaust", int(pipe.sum()), int(bore.sum())); e.recolour(bore, MATTE_BLACK, 40)

    # ------------------------------------------------ number plate
    face = viper.seen(e, e.of(CHROME) & (e.X < .262) & (e.y > .545) & (e.y < .668) & (e.z > 2.1), 1); a, b = face.z(np.array([[.0, .565], [.0, .650]])); print("   plate", a, b); x = face.z(np.array([[.22, .607]]))[0]
    e.plate(.6070, (a + b) / 2 + .002, (b - a) / .085, max(0, ((a + b) / 2 - x) / .22 ** 2), .252, .056, "VANTAGE", BACK, tag=GLOSS_BLACK, ink=CREAM, frame=METAL, size=(.040, .066, .020))

    # ------------------------------------------------ head lamps
    e.drop |= e.of(HEADLAMP) & e.box(.57, .76, .60, .80, -2.05, -1.95); R = .0775; put, band, ring = lamp(.6644, .6985, -2.0190, (-.021, .047), OUT); lift = lambda r: .0130 - .0100 * (np.asarray(r) / R) ** 2
    shade(255); band([(R * s, .001 - .034 * (1 - s * s)) for s in np.linspace(1, .02, many(4, 10))], CHROME)
    pitch = .0062; edges = np.unique(np.r_[-R + .001, np.arange(-12, 13) * pitch, R - .001, -.0165, .0165]); inner = .0165
    for a, b in zip(edges, edges[1:]):                                                                       # upright ribs
        if b - a < 1e-4: continue
        x = np.linspace(a, b, many(2, 5)); hump = .0014 * np.sin(np.linspace(0, np.pi, len(x))); far = np.sqrt(np.maximum((R - .001) ** 2 - x ** 2, 0)); near = np.sqrt(np.maximum(inner ** 2 - x ** 2, 0)); mid = abs(a + b) / 2 < inner
        for s in ((1, -1) if mid else (0,)):
            y = np.linspace(near, far, many(3, 5)) * s if s else np.linspace(-far, far, many(5, 9)); new.grid(put(x, y, lift(np.hypot(x, y)) + hump), HEADLAMP, OUT)
            if not lite and a > -R + .002: new.rod(put(np.full(len(y), a), y[:, 0], lift(np.hypot(a, y[:, 0])) + .0002), .00045, METAL, OUT, 4)
    band([(.0168, .0125), (.0150, .0142), (.0085, .0138), (.0080, .0100), (.001, .0100)], CHROME); ring(R, .0035, .0032, CHROME)

    # ------------------------------------------------ side light and indicator
    e.drop |= e.of(HEADLAMP) & e.box(.61, .70, .49, .575, -2.23, -2.17); l = put, band, ring = lamp(.6544, .5320, -2.1800, (0, -.079), OUT)
    shade(170); band([(.0322, .001), (.001, .001)], METAL); shade(255); ringed(l, .0316, .0330, CREAM, METAL, CREAM, .0046); ring(.0324, .0030, .0018, CHROME)


if __name__ == "__main__":
    for name in names: finish(name, build, 99)

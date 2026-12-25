#!/usr/bin/env python3
"""Finish the Ferrari 599XX Evoluzione's lamps.

After photographs of the car: the round holes where a 599 has its tail lamps are the black outlets
of the boot's fans and carry no light. The lamps are small round LED units down in the diffuser, a
red ring round a clear middle on each side (its LEDs are the tail lamp, the whole ring the brake lamp), with a clear lamp inboard of the left one and a red tow
strap in its place on the right. The nose has a single projector in a carbon pod. No photograph
shows its indicator, so a fine ring of LEDs at the foot of the projector's tunnel, dark until it
flashes, stands in for one. The light model is made from the full one.

  python3 tools/finish-599xx.py models/ferrari-599xx-lite.car models/ferrari-599xx.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP = 28   # a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("ghost", os.path.join(HERE, "finish-ghost.py")); ghost = importlib.util.module_from_spec(spec); spec.loader.exec_module(ghost)


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; k = ghost.pieces(e)
    lo, hi = np.full((k.max() + 1, 3), 9.), np.full((k.max() + 1, 3), -9.)
    for j in range(3): np.minimum.at(lo[:, j], k, e.Q[..., j].min(1)); np.maximum.at(hi[:, j], k, e.Q[..., j].max(1))
    def part(a, b, both=True):
        """The piece with this extent, and its twin on the other side."""
        out = np.zeros(len(k), bool)
        for A, B in ((a, b), ((-b[0], a[1], a[2]), (-a[0], b[1], b[2])))[:2 if both else 1]: out |= ((np.abs(lo - A).max(1) < .003) & (np.abs(hi - B).max(1) < .003))[k]
        assert out.any(), a; return out
    def face(cx, cy, z, tilt, way):
        """Polar points on a lamp's face: (radius, angle, lift) -> xyz."""
        n = np.array([-tilt[0], -tilt[1], 1.]) * way; n /= np.linalg.norm(n)
        def put(r, a, up=0.):
            r, a, up = np.broadcast_arrays(np.asarray(r, float), np.asarray(a, float), np.asarray(up, float)); x, y = r * np.cos(a), r * np.sin(a)
            return np.stack([cx + x, cy + y, z + tilt[0] * x + tilt[1] * y], -1) + up[..., None] * n
        put.n = n; return put
    turn = np.linspace(0, 2 * np.pi, many(17, 65))
    def band(put, profile, tag, sides): r, up = np.array(profile).T; new.grid(put(r[:, None], turn, up[:, None]), tag, put.n, sides)
    def ring(put, r, up, thick, tag, sides): new.rod(put(r, turn[:-1], up), thick, tag, put.n, many(4, 10), sides, closed=True)
    def leds(put, spots, size, high, up, tag, sides):
        a, h = np.linspace(0, 2 * np.pi, many(6, 13)), np.linspace(np.pi / 2, .001, many(2, 5))[:, None]
        for r, b in spots: x, y = r * np.cos(b) + size * np.sin(h) * np.cos(a), r * np.sin(b) + size * np.sin(h) * np.sin(a); new.grid(put(np.hypot(x, y), np.arctan2(y, x), up + high * np.cos(h)), tag, put.n, sides)
    cluster = lambda s: [(0, 0)] + [(s, i * np.pi / 3) for i in range(6)] + [(2 * s, (i + .5) * np.pi / 6) for i in range(12)]

    # ------------------------------------------------ the fan outlets: black, no light
    vent = part((.600, .717, 1.975), (.771, .882, 2.099)); e.recolour(vent, MATTE_BLACK, e.V[e.T[vent].ravel(), 7])

    # ------------------------------------------------ outer lamps: red ring, clear middle that is the indicator
    e.drop |= part((.586, .326, 2.186), (.692, .432, 2.197)); put = face(.639, .379, 2.186, (0, 0), 1); both = (1, -1)
    shade(120); band(put, [(.0545, 0), (.001, 0)], MATTE_BLACK, both)
    shade(150); band(put, [(.0505, .001), (.0490, .0055), (.0425, .0078), (.0360, .0055), (.0345, .001)], STOP, both)
    shade(255); leds(put, [(.0425, i * 2 * np.pi / many(12, 24)) for i in range(many(12, 24))], .0036, .0034, .0070, TAIL, both)
    ring(put, .0522, .0060, .0020, GLOSS_BLACK, both); ring(put, .0325, .0062, .0023, GLOSS_BLACK, both)
    shade(200); band(put, [(.0310, .0055), (.0290, .0034), (.001, .0030)], CREAM, both)                       # frosted glass with an LED behind every pip
    shade(255); leds(put, cluster(.0118), .0058, .0044, .0030, CREAM, both)
    if not lite:
        a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        for r, b in cluster(.0118): x, y = r * np.cos(b) + .0060 * np.cos(a), r * np.sin(b) + .0060 * np.sin(a); new.rod(put(np.hypot(x, y), np.arctan2(y, x), .0036), .0007, GLOSS_BLACK, put.n, 6, both, closed=True)

    # ------------------------------------------------ the clear lamp inboard on the left, in its empty socket
    put = face(-.4560, .3796, 2.2753, (.2145, .2189), 1); one = (1,)
    shade(170); band(put, [(.0395, .0070), (.0320, .0036), (.001, .0025)], METAL, one); shade(255)
    ring(put, .0410, .0066, .0024, GLOSS_BLACK, one); leds(put, cluster(.0150), .0070, .0048, .0034, HEADLAMP, one)

    # ------------------------------------------------ red tow straps
    for a, b in (((.398, .324, 2.066), (.499, .335, 2.354)), ((.348, .302, -2.316), (.449, .311, -2.117))): e.recolour(part(a, b, False), RED_LENS, 255)

    # ------------------------------------------------ front indicators at the foot of the projector's tunnel
    put = face(.749, .624, -1.9105, (0, 0), -1)
    shade(90); band(put, [(.0455, -.004), (.0440, .0012), (.0310, .0012), (.0295, -.004)], GLOSS_BLACK, both)
    shade(70); leds(put, [(.0375, i * 2 * np.pi / many(12, 24)) for i in range(many(12, 24))], .0040, .0026, .0012, CREAM, both); shade(255)


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE)

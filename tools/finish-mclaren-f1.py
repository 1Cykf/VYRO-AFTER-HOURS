#!/usr/bin/env python3
"""Finish the McLaren F1 LM's lamps, intakes and tail.

After photographs of the F1 LM: fluted round head lamps with bright bowls in black housings, ribbed clear and amber front
lamps, black mesh in the nose, round ribbed tail lamps with the amber signal outside and red inside, dark reflectors in the
lower slots, the engine open to view behind the bars, dark exhaust ends and a black band on the windscreen. The light model
is made from the full one.

  python3 tools/finish-mclaren-f1.py models/mclaren-f1-lm-lite.car models/mclaren-f1-lm.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish  # noqa: E402


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; t = np.linspace(0, 2 * np.pi, many(17, 73))
    def face(q, x, y):
        """Outermost z of triangles in the nose at points on the car's left half."""
        A, B, C = q[:, 0], q[:, 1], q[:, 2]; d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); d = np.where(np.abs(d) < 1e-12, 1e-12, d); out = []
        for s, h in zip(np.ravel(x), np.ravel(y)):
            u = ((s - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (h - A[:, 1])) / d; v = ((B[:, 0] - A[:, 0]) * (h - A[:, 1]) - (s - A[:, 0]) * (B[:, 1] - A[:, 1])) / d; k = (u >= 0) & (v >= 0) & (u + v <= 1)
            out.append((A[k, 2] + u[k] * (B[k, 2] - A[k, 2]) + v[k] * (C[k, 2] - A[k, 2])).min() if k.any() else np.nan)
        return np.array(out)
    def turned(x, y, r0, r1, z, tag, way, n=8):
        """A ring (or disc) of a lamp between two radii; z gives the depth at each radius."""
        g = np.linspace(r0, r1, many(3, n))[:, None]; new.grid(np.stack([x + g * np.cos(t), y + g * np.sin(t), z(g) + 0 * t], -1), tag, way)
    circle = lambda x, y, r, z: np.stack([x + r * np.cos(t[:-1]), y + r * np.sin(t[:-1]), np.full(len(t) - 1, z)], -1)

    # ------------------------------------------------ head lamps: bright bowl, lens in the middle, upright flutes
    old = e.of(GLOSS_BLACK, HEADLAMP) & e.box(.486, .784, .468, .628, -1.565, -1.498); print("   old head lamps", int(old.sum())); e.drop |= old
    for x, y, r in ((.7040, .5510, .0690), (.5570, .5470, .0625)):
        shade(225); turned(x, y, .0005, r, lambda g: -1.5180 - .0330 * (g / r) ** 2, CHROME, OUT, 12); shade(255); turned(x, y, .0005, r * .44, lambda g: -1.5400 + .0130 * (g / (r * .44)) ** 2, HEADLAMP, OUT)
        shade(150); turned(x, y, r * .44, r * .53, lambda g: -1.5330 + 0 * g, GLOSS_BLACK, OUT, 3); shade(255); new.rod(circle(x, y, r, -1.5530), .0030, CHROME, OUT, many(5, 10), closed=True); shade(120); new.rod(circle(x, y, r + .0060, -1.5490), .0050, GLOSS_BLACK, OUT, many(5, 10), closed=True); shade(255)
        if not lite:
            for s in np.arange(-.84, .85, .14): h = np.sqrt(1 - s * s) * r * .96; v = np.linspace(-h, h, 9); new.rod(np.stack([np.full(9, x + s * r), y + v, -1.5520 - .0060 * (1 - s * s - (v / r) ** 2)], -1), .00055, METAL, OUT, 4)
    for x, y, z in ((.4420, .4890, -1.8270), (.6560, .4972, -1.7790), (.5110, .6255, -1.5190), (.8160, .6460, -1.4990)): h = np.linspace(.01, np.pi / 2, many(2, 6))[:, None]; new.grid(np.stack([x + .0062 * np.sin(h) * np.cos(t), y + .0062 * np.sin(h) * np.sin(t), z - .0062 * np.cos(h) + 0 * t], -1), METAL, OUT)

    # ------------------------------------------------ front signals: ribs in the glass
    amber, clear = (e.of(tag) & e.box(.39, .66, .365, .415, -1.98, -1.87) & (e.Q[:, :, 0].min(1) > 0) for tag in (AMBER, HEADLAMP)); print("   front signals", int(amber.sum()), int(clear.sum()))
    if not lite:
        for sel, a, b, tag in ((amber, .420, .552, AMBER), (clear, .566, .632, HEADLAMP)):
            q = e.Q[sel]
            for x in np.arange(a, b, .0066):
                y = np.linspace(.3765, .4015, 6); z = face(q, np.full(6, x), y); k = np.isfinite(z)
                if k.sum() > 2: new.rod(np.stack([np.full(k.sum(), x), y[k], z[k] - .0002], -1), .0013, tag, OUT, 5)

    # ------------------------------------------------ nose openings: black inside, square mesh over the brake ducts
    duct = e.of(2, 3, 4, 5, 14, 18, 19) & e.box(.345, .735, .140, .345, -2.02, -1.70); print("   ducts", int(duct.sum())); e.recolour(duct, MATTE_BLACK, 55); back = e.of(PAINT) & e.box(-1, .165, .220, .318, -2.112, -2.06); print("   paint behind the middle mesh", int(back.sum())); e.recolour(back, MATTE_BLACK, 45)
    shade(120); q = e.Q[e.of(MATTE_BLACK) & e.box(.345, .735, .140, .345, -2.02, -1.70) & (e.Q[:, :, 0].min(1) > 0)]
    def wire(x, y): z = face(q, x, y); k = np.isfinite(z); z = np.interp(np.arange(len(z)), np.arange(len(z))[k], z[k]) if k.sum() > 1 else z; new.rod(np.stack([x, y, z - .0035], -1), .0011, METAL, OUT, 3 if lite else 4)
    for x in np.arange(.386, .706, .040 if lite else .0135): v = np.linspace(.164, .300, many(3, 9)); wire(np.full(len(v), x), v)
    for y in np.arange(.168, .302, .040 if lite else .0135): v = np.linspace(.380, .706, many(5, 21)); wire(v, np.full(len(v), y))
    shade(255)

    # ------------------------------------------------ tail lamps: ribbed domes with stepped rings
    old = e.of(GLOSS_BLACK, TAIL, AMBER) & e.box(.424, .726, .628, .774, 2.024, 2.054); print("   old tail lamps", int(old.sum())); e.drop |= old
    for x, y, r, tag in ((.6540, .6990, .0650, AMBER), (.4935, .7045, .0640, TAIL)):
        dome = lambda g: 2.0350 + .0150 * (1 - (g / r) ** 2); edge = RED_LENS if tag == TAIL else AMBER
        shade(255); turned(x, y, .0005, r * .60, dome, tag, BACK); turned(x, y, r * .655, r * .90, dome, tag, BACK); shade(120); turned(x, y, r * .60, r * .655, lambda g: dome(g) - .0012, edge, BACK, 3); turned(x, y, r * .90, r, dome, edge, BACK, 3)
        shade(110); new.rod(circle(x, y, r + .0022, 2.0350), .0034, GLOSS_BLACK, BACK, many(5, 10), closed=True); shade(200)
        if not lite:
            for s in np.arange(-.54, .55, .09): h = np.sqrt(.60 ** 2 - s * s) * r * .97; v = np.linspace(-h, h, 9); new.rod(np.stack([np.full(9, x + s * r), y + v, dome(np.hypot(s * r, v))], -1), .0011, tag, BACK, 5)
        shade(255)
    low = e.of(TAIL) & e.box(.60, .74, .470, .585, 2.06, 2.09); print("   lower reflectors", int(low.sum())); e.recolour(low, RED_LENS, 130)

    # ------------------------------------------------ open middle, engine bay, exhaust, windscreen band
    plate = (e.of(RED_LENS, CREAM) & e.box(-1, .158, .615, .785, 2.076, 2.092)) | (e.of(GLOSS_BLACK) & e.box(-1, .102, .686, .712, 2.082, 2.088)); print("   show plate", int(plate.sum())); e.drop |= plate
    for tag, s in ((METAL, 120), (CHROME, 95), (20, 120)): e.recolour(e.of(tag) & e.box(-1, .42, .44, .84, 1.35, 2.055), tag, s)
    pipe = e.of(METAL, CHROME) & e.box(.004, .180, .296, .395, 1.86, 2.10); print("   exhaust", int(pipe.sum())); e.recolour(pipe, 18, 70)
    band = e.of(CREAM) & e.box(-1, .62, .90, 1.10, -.65, -.15); print("   windscreen band", int(band.sum())); e.recolour(band, GLOSS_BLACK, 110)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

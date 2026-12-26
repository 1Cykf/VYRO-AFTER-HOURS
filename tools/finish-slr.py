#!/usr/bin/env python3
"""Finish the Mercedes-Benz SLR McLaren's lamps and grilles.

After photographs of the C199: twin head lamps with bright reflector bowls, a glass lens in a dark collar in each and a clear
small lamp above; clear signal lamps in the wings; wire mesh in the lower intake and a black disc behind the star; smoked red
tail lamps with the silver band folded round its row of LEDs; signals under the band; reversing lamps in the inner ends of the
bumper lamps and a whole third brake lamp. The light model is made from the full one.

  python3 tools/finish-slr.py models/mercedes-slr-lite.car models/mercedes-slr.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish  # noqa: E402

TRIM_BLACK = 19


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    def ray(x, y, sel, rear=False):
        """Outermost z of chosen triangles at points on the car's left half."""
        q = e.Q[sel]; A, B, C = q[:, 0], q[:, 1], q[:, 2]; d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); d = np.where(np.abs(d) < 1e-12, 1e-12, d); out = []
        for s, t in zip(np.ravel(x), np.ravel(y)):
            u = ((s - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (t - A[:, 1])) / d; v = ((B[:, 0] - A[:, 0]) * (t - A[:, 1]) - (s - A[:, 0]) * (B[:, 1] - A[:, 1])) / d; k = (u >= 0) & (v >= 0) & (u + v <= 1)
            z = A[k, 2] + u[k] * (B[k, 2] - A[k, 2]) + v[k] * (C[k, 2] - A[k, 2]); out.append((z.max() if rear else z.min()) if k.any() else np.nan)
        return np.array(out)
    def lens(x, y, z, r, tag, bulge, collar=None, ring=True):
        """A round glass facing forward, in a dark collar with a bright rim."""
        t = np.linspace(0, 2 * np.pi, many(15, 57)); g = np.linspace(.004, 1, many(3, 10))[:, None]; new.grid(np.stack([x + r * g * np.cos(t), y + r * g * np.sin(t), z - bulge * (1 - g ** 2) + 0 * t], -1), tag, OUT)
        if collar: g = np.array([[1.0], [1.0], [collar / r], [collar / r]]); d = np.array([[.004], [-.002], [-.004], [.010]]); new.grid(np.stack([x + r * g * np.cos(t), y + r * g * np.sin(t), z + d + 0 * t], -1), GLOSS_BLACK, OUT)
        if ring: k = (collar or r) + .0012; new.rod(np.stack([x + k * np.cos(t[:-1]), y + k * np.sin(t[:-1]), np.full(len(t) - 1, z - .002)], -1), .0016, CHROME, OUT, many(5, 10), closed=True)

    # ------------------------------------------------ head lamps, fog lamps, wing lamps
    shade(235); bowl = e.of(HEADLAMP) & e.box(.485, .84, .50, .72, -2.06, -1.69); print("   bowls", int(bowl.sum())); e.recolour(bowl, CHROME, 205); wing = e.of(HEADLAMP) & e.box(.84, .92, .42, .49, -1.92, -1.74); print("   wing lamps", int(wing.sum())); e.recolour(wing, CREAM, 255); shade(255)
    lens(.7180, .5790, -1.8640, .0320, HEADLAMP, .0160, .0385); lens(.5640, .5570, -1.9200, .0280, HEADLAMP, .0140, .0335); lens(.7590, .6560, -1.7180, .0205, CREAM, .0060); lens(.5985, .6290, -1.8300, .0190, HEADLAMP, .0060)
    lens(.6685, .3490, -2.0200, .0200, HEADLAMP, .0070)

    # ------------------------------------------------ star on black, wire mesh in the lower intake
    t = np.linspace(0, 2 * np.pi, many(17, 61)); g = np.linspace(.01, 1, 4)[:, None]; X, Y = .0830 * g * np.cos(t), .5715 + .0800 * g * np.sin(t); new.grid(np.stack([X, Y, -2.0100 + (Y - .5715) * .88], -1), GLOSS_BLACK, OUT)
    low = e.of(2, 3, 4, 14, 19) & e.box(-1, .66, .150, .400, -2.20, -1.50); print("   intake", int(low.sum())); e.recolour(low, MATTE_BLACK, 60)
    torn = e.of(19) & e.box(-1, .66, .225, .385, -2.30, -1.90); print("   torn mesh", int(torn.sum())); e.drop |= torn
    face = lambda x: -2.207 + .30 * np.maximum(np.abs(x) - .10, 0)
    pitch = .040 if lite else .0165
    for way in (-1, 1):
        for s in np.arange(-.30, .95, pitch):
            y = np.linspace(.232, .372, many(2, 5)); x = s + way * (y - .30) * 1.15; k = (x > .001) & (x < .640)
            if k.sum() > 1: new.rod(np.stack([x[k], y[k], face(x[k]) + .012], -1), .0013, METAL, OUT, 3 if lite else 4)
    shade(255); slot = e.of(PAINT) & e.box(.215, .40, .562, .602, -2.00, -1.88); print("   painted block in the upper intake", int(slot.sum())); e.recolour(slot, MATTE_BLACK, 90)

    # ------------------------------------------------ tail lamps: smoked red glass, silver band, LEDs, signal
    lamp = e.of(TAIL) & e.box(.465, .87, .715, .905, 1.77, 2.18); ledge = np.array([(.598, .7765), (.760, .7765)]); print("   tail", int(lamp.sum()))
    q = e.Q[lamp]; e.recolour(lamp, RED_LENS, 120); inner = lamp & (e.X < .600 + (e.y - .775) * -.2); e.recolour(inner, RED_LENS, 62)
    path = np.array([(.838, .8395), (.800, .8390), (.7697, .8392), (.7406, .8395), (.7132, .8398), (.6841, .8398), (.6572, .8396), (.6423, .8395), (.6310, .8365), (.6225, .8250), (.6140, .8130), (.6060, .8020), (.5981, .7919), (.5960, .7810), (.6032, .7772), (.6172, .7770), (.6311, .7770), (.6586, .7770), (.6875, .7770), (.7150, .7770), (.7435, .7770), (.7700, .7768), (.7960, .7766)])
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; s = np.linspace(0, d[-1], many(26, 150)); xy = np.stack([np.interp(s, d, path[:, i]) for i in (0, 1)], -1)
    known = np.array([(.5981, .7919, 2.1165), (.6032, .7766, 2.1190), (.6172, .7766, 2.1119), (.6225, .8250, 2.0922), (.6310, .8365, 2.0829), (.6423, .8395, 2.0756), (.6571, .8397, 2.0676), (.6451, .7766, 2.0994), (.6705, .8397, 2.0566), (.6872, .7767, 2.0727), (.6984, .8398, 2.0382), (.7012, .7766, 2.0627), (.7132, .8399, 2.0283), (.7294, .7763, 2.0402), (.7407, .8394, 2.0044), (.7432, .7769, 2.0268), (.7554, .8391, 1.9902), (.7570, .7767, 2.0130), (.7697, .8390, 1.9745), (.7827, .8390, 1.9564), (.7968, .8386, 1.9365), (.8380, .8395, 1.8700), (.7960, .7766, 1.9720)])
    F = lambda x, y: np.stack([1 + 0 * x, x, y, x * x, x * y, x ** 3], -1); k = np.linalg.lstsq(F(known[:, 0], known[:, 1]), known[:, 2], rcond=None)[0]; print("   band off by", np.abs(F(known[:, 0], known[:, 1]) @ k - known[:, 2]).max().round(4)); on = lambda x, y: F(x, y) @ k
    T = np.gradient(xy, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; N = np.stack([-T[:, 1], T[:, 0]], -1); w = .0098 * np.sqrt(np.clip(1 - np.clip(1 - np.minimum(s, s[-1] - s) / .030, 0, 1) ** 2, .02, 1)); v = np.linspace(-1, 1, many(3, 9)); shade(235)
    p = np.stack([xy + N * (w * a)[:, None] for a in v]); new.grid(np.dstack([p, on(p[..., 0].ravel(), p[..., 1].ravel()).reshape(p.shape[:2]) + .0100 + .0030 * (1 - v ** 2)[:, None]]), METAL, BACK); shade(255)
    for at in np.arange(.052, s[-1] - .040, .028 if lite else .0142):
        x, y = np.interp(at, s, xy[:, 0]), np.interp(at, s, xy[:, 1]); t = np.linspace(0, 2 * np.pi, many(7, 19)); g = np.linspace(.01, 1, many(2, 4))[:, None]; X, Y = x + .0056 * g * np.cos(t), y + .0056 * g * np.sin(t); new.grid(np.stack([X, Y, on(X.ravel(), Y.ravel()).reshape(X.shape) + .0135 + .0020 * (1 - g ** 2)], -1), TAIL, BACK)
    x = np.linspace(.522, .705, many(9, 50)); v = np.linspace(-1, 1, many(3, 9))[:, None]; h = .0140 * np.sqrt(np.clip(1 - np.clip(1 - np.minimum(x - x[0], x[-1] - x) / .014, 0, 1) ** 2, .02, 1)); y = .7480 + 0 * x; z = np.interp(x, [.510, .535, .560, .585, .610, .635, .660, .685, .710], [2.139, 2.131, 2.124, 2.116, 2.107, 2.097, 2.084, 2.070, 2.052]); new.grid(np.dstack([np.broadcast_to(x, (len(v), len(x))), y + v * h, z + .010 + .003 * (1 - v ** 2)]), AMBER, BACK)

    # ------------------------------------------------ bumper lamps, grille between them, third brake lamp
    fog = e.of(TAIL) & e.box(.30, .68, .47, .58, 2.10, 2.29); e.recolour(fog, RED_LENS, 200); e.recolour(fog & (e.X < .430), HEADLAMP, 235); mesh = e.of(2, 3) & e.box(-1, .372, .495, .580, 2.14, 2.30); print("   bumper lamp", int(fog.sum()), "grille", int(mesh.sum())); e.recolour(mesh, TRIM_BLACK, 90)
    x = np.linspace(-.168, .168, many(9, 41)); v = np.linspace(-1, 1, many(3, 7))[:, None]; new.grid(np.dstack([np.broadcast_to(x, (len(v), len(x))), .9970 + v * .0068 - .030 * x * x, 2.2475 - .35 * x * x + v * .003 + .002 * (1 - v ** 2)]), TAIL, BACK)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

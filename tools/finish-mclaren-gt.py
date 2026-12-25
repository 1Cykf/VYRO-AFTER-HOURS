#!/usr/bin/env python3
"""Rebuild the McLaren GT's lamps, meshes and exhaust tips, which were ragged scraps of colour.

After photographs of the car: at the back two thin lines of light, one over the other, lie in a black fin in
front of an open honeycomb; at the front a broad white line wraps the upper and outer edge of the lamp, with
small dark lenses under it, and turns amber to signal. The red bars in the bumper are only reflectors.
The light model is made from the full one.

  python3 tools/finish-mclaren-gt.py models/mclaren-gt-lite.car models/mclaren-gt.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, TRIM_BLACK = 28, 19   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)


FIT = {}


def skin(q, s, order=3, slack=.002):
    """A smooth surface through the outermost of some points; s = 1 seen from behind, -1 from in front."""
    q = q.copy(); q[:, 0] = np.abs(q[:, 0]); mid, half = q[:, :2].mean(0), np.ptp(q[:, :2], axis=0) / 2 + 1e-6
    m = lambda x, y: np.stack([((x - mid[0]) / half[0]) ** i * ((y - mid[1]) / half[1]) ** j for i in range(order + 1) for j in range(order + 1 - i)], -1)
    M = m(q[:, 0], q[:, 1]); w = np.ones(len(q))
    for _ in range(14): k = np.linalg.lstsq(M * w[:, None], q[:, 2] * w, rcond=None)[0]; o = (q[:, 2] - M @ k) * s; w = np.where(o < -slack, .05, 1.)
    def put(x, y, up=0.): x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); return np.stack([x, y, m(np.abs(x), y) @ k + s * np.asarray(up)], -1)
    return put


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    corners = lambda sel: e.Q[sel].reshape(-1, 3)
    kept = lambda key, make: FIT.setdefault(key, None if lite else make())                 # the light model lies on the full one's surfaces

    # ------------------------------------------------ honeycomb
    for area, s, pitch, r, tone in ((e.box(-1, .82, .834, .912, 1.90, 2.30), 1, .0145, .0010, 120), (e.box(-1, .82, .745, .806, 1.90, 2.30), 1, .0145, .0011, 215), (e.box(-1, .61, .28, .485, 2.05, 2.34), 1, .0135, .0009, 120),
                                    (e.box(.61, .85, .28, .405, 1.90, 2.25), 1, .0135, .0009, 120), (e.box(.62, .85, .51, .685, 1.95, 2.12), 1, .0120, .0009, 120), (e.box(.60, .80, .18, .425, -1.92, -1.77), -1, .0125, .0009, 120)):
        net = area & e.of(TRIM_BLACK)
        if not net.any(): continue
        tree = cKDTree(np.c_[e.X[net], e.y[net]]); at = None if lite else skin(corners(net), s); e.recolour(net, MATTE_BLACK, 45); e.recolour(area & e.of(MATTE_BLACK) & (tree.query(np.c_[e.X, e.y])[0] < .012), MATTE_BLACK, 45)
        if lite: continue
        pipe = lambda x, y: np.hypot(np.abs(x) - .475, y - .375) > .078
        fits = lambda x, y: (tree.query(np.stack([np.abs(x), y], -1))[0] < .0075) & ((s < 0) | pipe(x, y))
        x0, x1, y0, y1 = e.X[net].min(), e.X[net].max(), e.y[net].min(), e.y[net].max(); shade(tone)
        viper.comb(new, lambda x, y: at(x, y, .0065), fits, 0. if x0 < .05 else x0, x1, y0, y1, pitch, r, METAL, BACK if s > 0 else OUT, 3)

    e.recolour(e.of(TRIM_BLACK) & ((e.z > 1.85) | (e.z < -1.70)), MATTE_BLACK, 45)

    # ------------------------------------------------ tail lamps
    lamp = e.box(.29, .78, .806, .828, 1.95, 2.20) & e.of(TAIL, 9, 13); spread = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12; q = np.einsum('kc,fcd->fkd', spread, e.Q[lamp]).reshape(-1, 3); x, z = np.abs(q[:, 0]), q[:, 2]; b = np.arange(.315, .757, .02)
    k = kept('lamp', lambda: np.polyfit(b, [z[np.abs(x - i) < .012].max() for i in b], 3)); at = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.polyval(k, np.abs(x)) + np.asarray(up)), -1)
    e.drop |= lamp; n = many(8, 46); shade(120)
    u = np.linspace(.303, .764, n)[:, None]; new.grid(at(u, np.array([[.8035, .8300]]), -.011), GLOSS_BLACK, BACK)
    u = np.linspace(.306, .762, n)[:, None]; shade(255); new.grid(at(u, np.array([[.8152, .8160, .8174, .8182]]), np.array([[-.010, -.002, -.002, -.010]])), GLOSS_BLACK, BACK)
    y = np.array([0, .10, .30, .70, .90, 1]); up = np.array([-.006, -.0012, .0008, .0008, -.0012, -.006])
    for x0, x1, y0, y1, tag, tone in ((.308, .7595, .8182, .8258, TAIL, 205), (.308, .5480, .8076, .8152, STOP, 235), (.5500, .7595, .8076, .8152, CREAM, 70)):
        u = np.linspace(x0, x1, max(3, int(n * (x1 - x0) / .45)))[:, None]; ends = np.where((u == u[0]) | (u == u[-1]), -.003, 0); shade(tone); new.grid(at(u, y0 + (y1 - y0) * y[None], up + ends), tag, BACK)
    e.recolour(e.of(TAIL, 9) & (e.X < .15) & (e.y > .88) & (e.y < .92), STOP, 235)
    e.recolour(e.of(TAIL, 9) & (e.z > 0) & ((e.y < .47) | (e.X > .84)), RED_LENS, 215)

    # ------------------------------------------------ badge and exhaust
    e.recolour(e.box(-1, .29, .82, .892, 1.9, 2.30) & e.of(METAL), METAL, 105); e.recolour(e.box(-1, .29, .82, .892, 1.9, 2.30) & e.of(CHROME), METAL, 255)
    cx, cy = .475, .375; ring = np.linspace(0, 2 * np.pi, many(17, 65)); e.drop |= (np.hypot(e.X - cx, e.y - cy) < .072) & (e.z > 2.10) & e.of(METAL, CHROME)
    tube = lambda rz, tag, tone: (shade(tone), new.grid(np.stack([np.stack([cx + r * np.cos(ring), cy + r * np.sin(ring), np.full(len(ring), z) + .012 * np.sin(ring)], -1) for r, z in rz]), tag, BACK))
    tube([(.0600, 2.150), (.0615, 2.290), (.0625, 2.322), (.0615, 2.3265)], METAL, 215); tube([(.0615, 2.3265), (.0575, 2.3270), (.0560, 2.3230)], METAL, 255)
    tube([(.0560, 2.3230), (.0535, 2.300), (.0520, 2.200)], METAL, 90); tube([(.0520, 2.200), (.0010, 2.200)], MATTE_BLACK, 25)

    e.recolour(e.of(CHROME) & e.box(-1, .64, .30, 1.00, -.45, 1.00), CREAM, 200)          # the pale leather, which mirrored like chrome

    # ------------------------------------------------ headlamps
    way = np.array([(.8738, .5960), (.8718, .6150), (.8675, .6400), (.8610, .6550), (.8500, .6635), (.8350, .6675), (.8100, .6660), (.7800, .6590), (.7500, .6495), (.7000, .6325), (.6500, .6145), (.6000, .5955), (.5600, .5795), (.5420, .5715)])
    path = viper.along(way, 400); area = e.box(.51, .90, .55, .69, -2.10, -1.60) & e.of(HEADLAMP); near = cKDTree(path).query(np.c_[e.X, e.y])[0]; band = area & (near < .0125); at = kept('band', lambda: skin(corners(band), -1)); eyes = area & ~band
    e.recolour(band, GLOSS_BLACK, 200); l = viper.soft(way, many(18, 90), 2); d = np.gradient(l, axis=0); side = np.c_[-d[:, 1], d[:, 0]] / np.hypot(*d.T)[:, None]
    wide = np.interp(np.linspace(0, 1, len(l)), [0, .15, .75, 1], [.0052, .0068, .0062, .0030]); v = np.array([-1, -.80, 0, .80, 1])
    q = l[:, None] + side[:, None] * (wide[:, None] * v)[..., None]; shade(255); new.grid(at(q[..., 0], q[..., 1], np.array([.0020, .0055, .0065, .0055, .0020])), CREAM, OUT)
    face = viper.seen(e, e.box(.60, .87, .56, .66, -2.10, -1.60) & e.of(HEADLAMP, GLOSS_BLACK) & (near > .0125), -1); e.recolour(eyes, GLOSS_BLACK, 235); a = np.linspace(0, 2 * np.pi, many(8, 28), endpoint=False)
    for x, y, r in ((.8240, .6330, .0125), (.7840, .6230, .0125), (.7455, .6125, .0095), (.7170, .6070, .0090), (.6860, .5985, .0080), (.6595, .5910, .0070)):
        out = kept(x, lambda: np.nanmin(np.where(np.abs(z := face(x + r * np.cos(a), y + r * np.sin(a))[:, 2]) < 8, z, np.nan))); flat = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), out - np.asarray(up)), -1)
        shade(200); e.dome(x, y, r, r, flat, .0, r * .45, HEADLAMP, OUT); shade(255); new.rod(flat(x + r * 1.05 * np.cos(a), y + r * 1.05 * np.sin(a), .0004), .0011, METAL, OUT, many(3, 6), closed=True)


if __name__ == "__main__":
    for name in sorted(names, key=lambda n: '-lite' in n): finish(name, build, 99)

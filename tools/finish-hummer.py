#!/usr/bin/env python3
"""Rebuild the GMC Hummer EV's light bar and tail lamps like the car's.

After photographs of the 2024 SUV: six ribbed cells of white light across the nose, each with a dark letter of
HUMMER, longer ribbed lamps beside them and an amber end that flashes; behind, a red outline with a pinched waist
whose middle only the brakes light. The number plate moves from behind the tow hitch to its left, where the car
carries it. The light model takes its surfaces from the full one.

  python3 tools/finish-hummer.py models/gmc-hummer-ev-lite.car models/gmc-hummer-ev.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, AMBER = 28, 13   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("etron", os.path.join(HERE, "finish-etron-gt.py")); etron = importlib.util.module_from_spec(spec); spec.loader.exec_module(etron); gt = etron.gt
etron.LETTERS.update({"H": [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]], "U": [[(0, 1), (0, 0), (1, 0), (1, 1)]], "M": [[(0, 0), (0, 1), (1, 1), (1, 0)], [(.5, 1), (.5, 0)]],
                      "W": [[(0, 0), (0, 1), (.5, .25), (1, 1), (1, 0)]], "C": [[(1, 1), (0, 1), (0, 0), (1, 0)]]})
CELLS = (.0050, .1810), (.1910, .3620), (.3740, .5460)   # the light bar's cells, from the middle outwards


def build(e):
    many, fill, kept, cover, pane, write = etron.kit(e); X, y, z = e.X, e.y, e.z
    skin = lambda key, sel, s, order=2: kept(key, lambda: gt.skin(fill(sel), s, order)); flat = lambda level, s: lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, level(x) + s * np.asarray(up)), -1)

    if e.lite:   # the full model's own new pieces, which are made again here with fewer facets
        e.drop |= e.box(-1, .88, 1.04, 1.156, -2.50, -2.20) & (e.of(CREAM) | e.of(GLOSS_BLACK) & (y > 1.085) & (y < 1.125) & (X < .53) & (z < -2.43)) | e.box(.72, .85, .99, 1.345, 2.10, 2.25) & e.of(TAIL, STOP) | e.box(.80, .90, .78, .85, -2.30, -2.27) & e.of(HEADLAMP)
    # ------------------------------------------------ light bar
    teeth = e.box(-1, .8725, 1.045, 1.156, -2.48, -2.20) & e.of(CHROME); lit = (y > 1.080) & (y < 1.132)
    middle = skin("middle", teeth & lit & (X < .553), -1); side = skin("side", teeth & lit & (X > .560), -1)
    e.drop |= e.box(-1, .875, 1.082, 1.1305, -2.48, -2.20) & (e.of(HEADLAMP) | e.of(MATTE_BLACK) & ((X < .54) & (z < -2.40) | (X > .566) & (X < .872) & (y > 1.086) & (y < 1.1275))); e.drop |= e.box(.56, .875, 1.05, 1.155, -2.42, -2.215) & e.of(CREAM)
    crown = skin("crown", teeth & (y > 1.1385) & (X < .553), -1, 1); brow = skin("brow", teeth & (y > 1.1385) & (X > .560), -1, 2)
    e.recolour(teeth, GLOSS_BLACK, 60); e.recolour(e.box(-1, .553, 1.045, 1.1475, -2.46, -2.30) & e.of(PAINT), GLOSS_BLACK, 60); low, high, up = 1.0790, 1.1310, .0085
    for at, a, b in (*((crown, a + .006, b - .006) for a, b in CELLS), (brow, .5760, .8660)): pane(at, [(b, 1.1365), (b, 1.1450)], [(a, 1.1365), (a, 1.1450)], METAL, 190, OUT, .0060, (3, 3))
    for a, b in CELLS:
        mid = (a + b) / 2; half = .0265; a, b = a + .006, b - .006; n = many(2, 5)
        for p, q in ((a, mid - half), (mid + half, b)):
            step = (q - p) / n
            for i in range(n): pane(middle, [(p + (i + .90) * step, low), (p + (i + .90) * step, high)], [(p + (i + .10) * step, low), (p + (i + .10) * step, high)], CREAM, 255, OUT, up, (3, 4))
        pane(middle, [(mid + half - .001, low - .002), (mid + half - .001, high + .002)], [(mid - half + .001, low - .002), (mid - half + .001, high + .002)], CREAM, 255, OUT, up, (3, 4))
    n = many(7, 17); step = .2900 / n
    for i in range(n): a = .5760 + i * step; h = .003 * np.sin(np.pi * i / n); pane(side, [(a + step * .86, low + h), (a + step * .86, high - h)], [(a, low + h), (a, high - h)], CREAM, 255, OUT, up, (3, 4))
    def signed(x, y, lift=0.): p = middle(np.abs(x), y, lift); return np.concatenate([np.broadcast_to(np.asarray(x)[..., None], p[..., :1].shape), p[..., 1:]], -1)
    for ch, place in zip("HUMMER", (*[sum(c) / 2 for c in CELLS[::-1]], *[-sum(c) / 2 for c in CELLS])): write(ch, lambda x, y, lift=0.: signed(x, y, lift + up + .0008), place + .0150, 1.0905, .0300, .0290, 0, .0030, GLOSS_BLACK, 60, OUT, -1)

    # ------------------------------------------------ fog lamps and front badge
    e.recolour(e.box(.795, .905, .755, .866, -2.29, -2.24) & e.of(HEADLAMP, CHROME), GLOSS_BLACK, 80)
    for a, b in ((.8860, .8570), (.8530, .8240)): pane(flat(lambda x: -2.2785 + 0 * x, -1), [(a, .7900), (a, .8360)], [(b, .7900), (b, .8340)], HEADLAMP, 255, OUT, .0050, (5, 4))
    e.drop |= e.box(.40, .52, .75, .78, -2.49, -2.44) & e.of(METAL, CHROME) & (e.c[:, 0] < 0); write("GMC", flat(lambda x: -2.4650 + 0 * x, -1), -.4080, .7560, .0290, .0170, .0390, .0036, CHROME, 245, OUT, -1)

    # ------------------------------------------------ tail lamps
    ring = e.box(.722, .850, .995, 1.342, 2.10, 2.225) & e.of(TAIL); inset = ring & (y > 1.118) & (y < 1.238) & (np.abs(X - .7865) > np.interp(np.abs(y - 1.1780), [.0370, .0600], [.0455, .0590])); glass = kept("ring", lambda: cover(ring & ~inset, 1, 4)); e.recolour(ring, RED_LENS, 130)
    def loop(side, waist, top, w, tag, tone, lift):
        c, k = .7865, 1.1690; run = np.array([(0, top), (side, top), (side, .0700), (waist, .0430), (waist, -.0260), (side, -.0530), (side, -top), (0, -top)]); run = np.concatenate([run, run[-2:0:-1] * (-1, 1), run[:1]]) + (c, k)
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(run, axis=0).T))]; t = np.linspace(0, d[-1], many(40, 120)); t = np.unique(np.r_[t, d]); p = np.stack([np.interp(t, d, run[:, i]) for i in (0, 1)], -1)
        g = np.gradient(p, axis=0); g[0] = g[-1] = p[1] - p[0]; m = np.stack([-g[:, 1], g[:, 0]], -1) / np.hypot(*g.T)[:, None]; u = np.array([-1, -.7, .7, 1]); at = p[:, None] + m[:, None] * u[:, None] * w
        e.shade(tone); e.new.grid(glass(at[..., 0], at[..., 1], lift - .0025 * (np.abs(u) == 1)), tag, BACK); e.shade(255)
    loop(.0555, .0415, .1635, .0026, TAIL, 255, .0075); loop(.0460, .0320, .1470, .0024, TAIL, 255, .0075); loop(.0508, .0368, .1553, .0021, STOP, 240, .0068)
    for s in (-1, 1): c = .7865 + s * .0540; pane(glass, [(c - .0040, 1.1420), (c - .0040, 1.2130)], [(c + .0040, 1.1420), (c + .0040, 1.2130)], TAIL, 110, BACK, .0060, (4, 4))
    e.recolour(e.box(.885, .910, 1.07, 1.27, 2.14, 2.20) & e.of(TAIL), RED_LENS, 220); e.recolour(e.box(.825, .875, .76, .895, 2.26, 2.30) & e.of(TAIL), RED_LENS, 235)

    # ------------------------------------------------ tailgate badge and number plate
    e.drop |= e.box(.517, .692, 1.003, 1.039, 2.213, 2.245) & (e.c[:, 0] > 0) & e.of(CHROME, MATTE_BLACK)
    write("GMC", flat(lambda x: 2.2290 - (x - .52) * .045, 1), .5230, 1.0090, .0440, .0250, .0590, .0050, CHROME, 245, BACK)
    q = e.Q; plate = (np.abs(q[..., 0]).max(1) < .1562) & (q[..., 2].min(1) > 2.176) & (q[..., 2].max(1) < 2.2435) & (e.of(CREAM) & (y > .575) & (y < .745) | e.of(GLOSS_BLACK) & (np.abs(q[..., 0]).max(1) < .1385) & (q[..., 1].min(1) > .6345) & (q[..., 1].max(1) < .6905) & (q[..., 2].min(1) > 2.2055))
    if (plate & e.of(CREAM)).any():
        i = e.T[plate]; v = e.V[i.ravel()].copy(); v[:, 0] -= np.round(.400 * e.k).astype(v.dtype); v[:, 1] += np.round(.055 * e.k).astype(v.dtype); v[:, 2] += np.round(PLATE_OUT * e.k).astype(v.dtype); e.T = e.T.copy(); e.T[plate] = len(e.V) + np.arange(i.size).reshape(-1, 3); e.V = np.concatenate([e.V, v])


PLATE_OUT = .080   # the bumper beside the hitch stands this much further out

if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99, inside=(.70, .50, 1.75, -1.20, 1.50))

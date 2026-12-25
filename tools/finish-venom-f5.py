#!/usr/bin/env python3
"""Finish the Hennessey Venom F5's lamps, grilles and exhausts.

After photographs of the car: a white light strip bends round two bright reflectors with LED cells in
front. Behind, one red glass wraps a dark air outlet, with a light line running round it and the
brake lamp as a blade inside. No amber shows at the tail, so the light line flashes red there.
The light model is made from the full one.

  python3 tools/finish-venom-f5.py models/hennessey-venom-f5-lite.car models/hennessey-venom-f5.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, CARBON, SHEET = 28, 14, 18   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)


def line(path, n, turns=2):
    """An even line through the points, its corners rounded; with the way across it."""
    p = np.array(path, float)
    for _ in range(turns): p = np.r_[p[:1], np.stack([.75 * p[:-1] + .25 * p[1:], .25 * p[:-1] + .75 * p[1:]], 1).reshape(-1, 2), p[-1:]]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; t = np.linspace(0, s[-1], n); q = np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]
    d = np.gradient(q, axis=0); d /= np.hypot(*d.T)[:, None]; return q, np.c_[-d[:, 1], d[:, 0]]


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; k = viper.ghost.pieces(e)
    lo, hi = np.full((k.max() + 1, 3), 9.), np.full((k.max() + 1, 3), -9.); A = np.stack([np.abs(e.Q[..., 0]), e.Q[..., 1], e.Q[..., 2]], -1)
    for j in range(3): np.minimum.at(lo[:, j], k, A[..., j].min(1)); np.maximum.at(hi[:, j], k, A[..., j].max(1))
    within = lambda a, b: ((lo > np.array(a)) & (hi < np.array(b))).all(1)[k]

    # ------------------------------------------------ tail lamps
    glass = e.of(TAIL, GLOSS_BLACK) & within((.27, .678, 2.0), (.825, .842, 2.24)); blade = glass & within((.396, .711, 2.03), (.766, .782, 2.225)); shell = glass & ~blade
    skin = viper.seen(e, shell, 1); e.recolour(shell, RED_LENS, 225); e.recolour(blade, STOP, 255); print("   tail", int(shell.sum()), int(blade.sum()))
    q, n = line([(.325, .757), (.45, .788), (.595, .819), (.622, .819), (.70, .798), (.768, .779), (.790, .763), (.794, .740), (.782, .717), (.750, .706), (.60, .700), (.42, .694), (.378, .700)], many(60, 220))
    w = .0055 * np.minimum(1, np.minimum(np.arange(len(q)), np.arange(len(q))[::-1]) / len(q) * 14 + .25)[:, None]
    z = np.median([skin.z(q + n * w * d) for d in (-.6, 0, .6)], 0); z = np.convolve(np.pad(z, 3, "edge"), np.ones(7) / 7, "valid")
    at = lambda c, up: np.stack([q[:, 0] + n[:, 0] * w[:, 0] * c, q[:, 1] + n[:, 1] * w[:, 0] * c, z + up], -1)
    shade(255); new.grid(np.stack([at(1, .0004), at(.6, .0034), at(-.6, .0034), at(-1, .0004)], 1), TAIL, BACK)
    if not lite:
        a, b = at(.62, .0037), at(-.62, .0037)
        for i in range(6, len(q) - 5, 4): new.rod(np.stack([a[i], b[i]]), .00055, RED_LENS, BACK, 4)                       # LED cells
        for c in (1.12, -1.12): new.rod(at(c, .0012), .0009, GLOSS_BLACK, BACK, 5)
    e.recolour(e.of(TAIL) & e.box(.07, .19, .57, .59, 2.19, 2.25), RED_LENS)

    # ------------------------------------------------ exhausts
    n3 = np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]); n3 /= np.maximum(np.linalg.norm(n3, axis=1, keepdims=True), 1e-12)
    for cx in (.099, .199):
        pipe = e.of(CHROME) & (np.hypot(e.X - cx, e.y - .671) < .042) & (e.z > 2.08); m = np.array([cx, .671]); out = np.c_[e.X, e.y] - m; r = np.hypot(*out.T); nx = np.c_[n3[:, 0] * np.sign(e.c[:, 0]), n3[:, 1]]
        bore = pipe & ((out * nx).sum(1) < -.2 * r); e.recolour(pipe & ~bore, METAL, 200); e.recolour(bore, MATTE_BLACK, 60)
        a = np.linspace(0, 2 * np.pi, many(17, 49)); new.grid(np.stack([np.stack([cx + R * np.cos(a), .671 + R * np.sin(a), np.full(len(a), 2.145)], -1) for R in (.0365, .0005)]), MATTE_BLACK, BACK)

    # ------------------------------------------------ head lamps
    old = e.of(HEADLAMP) & e.box(.58, .88, .38, .67, -2.08, -1.58); strip = old & within((.59, .39, -2.06), (.86, .66, -1.60)) & ((hi - lo)[k][:, 1] > .2)
    unit = (old | (e.of(GLOSS_BLACK) & within((.70, .500, -1.84), (.80, .60, -1.67)))) & ~strip; skin = viper.seen(e, unit, -1); front = viper.seen(e, strip, -1); e.recolour(strip, CREAM, 255); e.recolour(unit, METAL, 190); print("   head", int(strip.sum()), int(unit.sum()))
    for x0, y0, wide, high, lean in ((.7230, .5665, .0300, .0105, .010), (.6930, .5180, .0275, .0115, .010)):
        for i in range(3):
            cx = x0 + wide * (i + .5) + .002; t = np.linspace(0, 2 * np.pi, many(17, 41)); f = (np.abs(np.cos(t)) ** 5 + np.abs(np.sin(t)) ** 5) ** -.2; W = wide * .42; base = np.median(skin.z(np.c_[cx + np.linspace(-W, W, 5), np.full(5, y0)])); tilt = np.polyfit(np.linspace(-W, W, 5), skin.z(np.c_[cx + np.linspace(-W, W, 5), np.full(5, y0)]), 1)[0]
            def ringed(prof, tag, light=255): s, up = np.array(prof).T; s = s[:, None]; u = s * W * f * np.cos(t); v = s * high * f * np.sin(t); shade(light); new.grid(np.stack([cx + u + v * lean * 10 * .2, y0 + v, base + np.clip(tilt, -.9, .9) * u - up[:, None]], -1), tag, OUT)
            ringed([(1.12, .0004), (1.08, .0045), (1.0, .0050)], CHROME); ringed([(1.0, .0050), (.93, .0030)], GLOSS_BLACK, 160); ringed([(s, .0030 + .0036 * np.sqrt(1 - s * s * .98)) for s in np.linspace(.93, .001, many(3, 7))], HEADLAMP)
    if not lite:
        q, n = line([(.6065, .4045), (.655, .490), (.7135, .592), (.745, .6235), (.80, .641), (.845, .652)], 46); z = front.z(q); shade(255)
        for i in range(1, 45): new.rod(np.array([np.r_[q[i] + n[i] * s, z[i] - .0006] for s in (-.0045, .0045)]), .00050, METAL, OUT, 4)

    # ------------------------------------------------ front grilles
    torn = e.of(SHEET) & e.box(.26, .76, .15, .33, -2.4, -1.4); mesh = viper.seen(e, e.of(SHEET, MATTE_BLACK, GLOSS_BLACK, CARBON) & e.box(.26, .76, .15, .33, -2.4, -1.4), -1); e.recolour(torn, MATTE_BLACK, 150)
    if not lite:
        shade(235)
        for hole in ([(.283, .172), (.283, .306), (.352, .306), (.398, .292), (.488, .172)], [(.560, .205), (.470, .312), (.676, .316), (.700, .300), (.728, .205)]):
            h = np.array(hole); d = np.roll(h, -1, 0) - h
            def inside(x, y): return np.all([(d[i, 0] * (y - h[i, 1]) - d[i, 1] * (x - h[i, 0])) < 0 for i in range(len(h))], 0)
            viper.comb(new, lambda x, y: mesh(x, y, .003), inside, h[:, 0].min(), h[:, 0].max(), h[:, 1].min(), h[:, 1].max(), .0150, .0011, GLOSS_BLACK, OUT)


if __name__ == "__main__":
    for name in names: finish(name, build, 99)

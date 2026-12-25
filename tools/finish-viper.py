#!/usr/bin/env python3
"""Finish the Dodge Viper ACR's lamps, nose and tail.

After photographs of the car and its press kit: tail lamps whose one red element, under a
snakeskin lens, is tail, brake and indicator, round a clear honeycomb reversing lamp; head
lamps with a projector in a bright bowl, a row of white LEDs along the brow and a thin light
line along the foot that turns amber as the indicator. The light model is made from the full one.

  python3 tools/finish-viper.py models/viper-acr-lite.car models/viper-acr.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, LETTERS, MATTE_BLACK, METAL, ORANGE, OUT, RED_LENS, TAIL, finish  # noqa: E402

LETTERS.setdefault("I", [[(.5, 0), (.5, 1)]])


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


ghost = load("ghost", "finish-ghost.py"); apollo = ghost.apollo; along = apollo.along


def soft(line, n, times=6):
    """A polyline with even points and its corners eased."""
    p = along(np.array(line, float), n)
    for _ in range(times): p[1:-1] = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
    return p


def pad(new, put, corners, tag, way, up, high, n=4, bevel=.18):
    """A small cushion lens over four corners (top left, top right, bottom right, bottom left)."""
    a = np.r_[0, np.linspace(bevel, 1 - bevel, n - 2), 1]; u, v = np.meshgrid(a, a); A, B, C, D = (np.array(p, float) for p in corners)
    p = A * ((1 - u) * (1 - v))[..., None] + B * (u * (1 - v))[..., None] + C * (u * v)[..., None] + D * ((1 - u) * v)[..., None]
    new.grid(put(p[..., 0], p[..., 1], up + high * ((u > 0) & (u < 1) & (v > 0) & (v < 1))), tag, way)


def seen(e, sel, s, up=0.):
    """Points (x, y) laid on what shows from behind (s = 1) or in front (-1)."""
    f = apollo.lookup(e.Q[sel], s)
    def put(x, y, u=0.): x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); return np.stack([x, y, f(np.stack([x, y], -1)) + s * (up + np.asarray(u))], -1)
    put.z = f; return put


def comb(new, put, inside, x0, x1, y0, y1, pitch, r, tag, way, sides=3):
    """Honeycomb wires wherever inside(x, y) holds."""
    a = np.linspace(0, 2 * np.pi, 6, endpoint=False) + np.pi / 6
    for row, y in enumerate(np.arange(y0, y1 + pitch, pitch * .866)):
        for x in np.arange(x0 + (row % 2) * pitch / 2, x1 + pitch, pitch):
            l = np.c_[x + pitch / np.sqrt(3) * np.cos(a), y + pitch / np.sqrt(3) * np.sin(a)]
            if inside(l[:, 0], l[:, 1]).all(): new.rod(put(l[:, 0], l[:, 1]), r, tag, way, sides, closed=True)


def crisp(e):
    """Crisp folds; hairline faces keep the shading they had."""
    old = e.T.copy(); long = np.linalg.norm(e.Q - np.roll(e.Q, 1, 1), axis=2).max(1); thin = np.linalg.norm(np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]), axis=1) / np.maximum(long, 1e-9) < .0020
    apollo.sharpen(e); e.T[thin] = old[thin]


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b; right = e.c[:, 0] > 0; ok = lambda z: np.abs(z) < 8

    # ------------------------------------------------ tail lamps: a red snakeskin ring, clear in the middle
    ring = of(TAIL) & box(.36, .87, .66, .83, 1.8, 2.2); mid = of(RED_LENS) & box(.46, .78, .70, .80, 1.9, 2.12); zr, zm = seen(e, ring & right, 1), seen(e, mid & right, 1)
    is_mid = lambda x, y: ok(zm.z(np.stack([x, y], -1))) & (zm.z(np.stack([x, y], -1)) > zr.z(np.stack([x, y], -1)) - .004)
    w, h = many((.021, .0125), (.0078, .0056)); k = 0
    for row, y in enumerate(np.arange(.684, .818, h)):
        for x in np.arange(.392 + (row % 2) * w / 2, .852, w):
            X, Y = np.array([x, x + w, x + w, x]), np.array([y + h, y + h, y, y]); mx, my = x + w / 2, y + h / 2
            gx, gy = mx + (X - mx) * .90, my + (Y - my) * 1.5; z = zr.z(np.stack([gx, gy], -1))
            if not ok(z).all() or np.ptp(z) > .03 or is_mid(gx, gy).any() or is_mid(np.array([mx]), np.array([my])).any(): continue
            q = np.stack([mx + (X - mx) * .84, my + (Y - my) * .80], -1); shade(255)
            if lite: g = zr(q[[0, 1, 3, 2], 0].reshape(2, 2), q[[0, 1, 3, 2], 1].reshape(2, 2), .0015); new.grid(g, TAIL, BACK)
            else: pad(new, zr, q, TAIL, BACK, .0004, .0014)
            k += 1
    a = np.linspace(0, 2 * np.pi, many(40, 200), endpoint=False); r = np.arange(.02, .30, .0008)                                                                                     # a light line all round tidies the edge
    for f, keep, shrink, thick, tag in ((zr.z, 1, .0050, .0016, TAIL), (zm.z, 1, -.0012, .0014, GLOSS_BLACK)):
        x, y = .612 + r * np.cos(a)[:, None], .752 + r * np.sin(a)[:, None]; hit = ok(f(np.stack([x, y], -1))); R = r[len(r) - 1 - np.argmax(hit[:, ::-1], 1)]; l = np.c_[.612 + R * np.cos(a), .752 + R * np.sin(a)]
        for _ in range(many(1, 3)): l = (np.roll(l, 1, 0) + 2 * l + np.roll(l, -1, 0)) / 4
        t = np.roll(l, -1, 0) - np.roll(l, 1, 0); t /= np.linalg.norm(t, axis=1, keepdims=True); l = l + np.c_[-t[:, 1], t[:, 0]] * shrink; z = zr.z(l); z = np.where(ok(z), z, np.nan); z = np.where(np.isnan(z), np.interp(np.arange(len(z)), np.flatnonzero(~np.isnan(z)), z[~np.isnan(z)]), z)
        for _ in range(4): z = (np.roll(z, 1) + 2 * z + np.roll(z, -1)) / 4
        new.rod(np.c_[l, z + .0012], thick, tag, BACK, many(4, 8), closed=True)
    print("   lens cells", k); e.recolour(ring, RED_LENS, 120); e.recolour(mid, HEADLAMP, 190); shade(120)
    comb(new, lambda x, y: zm(x, y, .0006), lambda x, y: ok(zm.z(np.stack([x, y], -1))), .47, .775, .715, .785, many(.018, .0088), many(.0011, .0008), GLOSS_BLACK, BACK); shade(255)
    # ------------------------------------------------ number plate
    e.drop |= of(MATTE_BLACK) & (e.X < .22) & (e.y > .68) & (e.y < .785) & (e.z > 2.13) & (e.z < 2.17); back = seen(e, (e.X < .2) & (e.y > .69) & (e.y < .775) & (e.z > 2.0) & (e.z < 2.2) & ~e.drop, 1); a, b = back.z(np.array([[0., .70], [0., .765]])); tilt = (b - a) / .065
    print("   plate", a, b); e.plate(.7325, 2.1505, -.35, .0, .150, .046, "VIPER ACR", BACK, size=(.0185, .040, .0085))

    # ------------------------------------------------ head lamps
    lamp = of(HEADLAMP) & box(.52, .87, .53, .74, -2.05, -1.5); r = np.hypot(e.X - .728, e.y - .635); bowl = lamp & (r < .056) & (e.z > -1.80); strip = lamp & ~bowl; f = seen(e, strip & right, -1)
    core = box(.688, .775, .592, .672, -1.80, -1.74) & ~of(0, HEADLAMP) & (r < .045); e.drop |= core; e.recolour(bowl, METAL, 215); e.recolour(strip, METAL, 70)
    q = np.linspace(0, 2 * np.pi, many(12, 48), endpoint=False); zc = np.median(seen(e, bowl & right, -1).z(np.stack([.7285 + .036 * np.cos(q), .635 + .036 * np.sin(q)], -1))); print("   projector", zc)
    at = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), zc - np.asarray(up)), -1); a = np.linspace(0, 2 * np.pi, many(13, 49)); t = np.linspace(np.pi / 2, .001, many(3, 9))[:, None]
    new.grid(at(.7285 + .0270 * np.sin(t) * np.cos(a), .635 + .0270 * np.sin(t) * np.sin(a), .002 + .011 * np.cos(t)), HEADLAMP, OUT)
    for rad, up, thick, tag in ((.0290, .003, .0030, GLOSS_BLACK), (.0335, .0005, .0020, CHROME)): new.rod(at(.7285 + rad * np.cos(q), .635 + rad * np.sin(q), up), thick, tag, OUT, many(4, 10), closed=True)
    s = np.linspace(.002, .038, 5); shade(60); new.grid(at(.7285 + s[:, None] * np.cos(a), .635 + s[:, None] * np.sin(a), -.004), GLOSS_BLACK, OUT); shade(255)
    brow = soft([(.586, .602), (.600, .612), (.640, .648), (.680, .6815), (.720, .7015), (.760, .7125), (.800, .7165), (.836, .7135)], 121, 4); n = many(9, 15)                      # a row of white LEDs
    for i in range(n):
        j0, j1 = int(120 * (i + .10) / n), int(120 * (i + .90) / n); a, b = brow[j0], brow[j1]; d = (b - a) / np.linalg.norm(b - a); o = np.array([-d[1], d[0]]) * .0050
        pad(new, f, (a + o, b + o, b - o, a - o), HEADLAMP, OUT, .0004, .0022, many(3, 6))
    foot = soft([(.550, .5605), (.600, .5565), (.650, .5630), (.700, .5705), (.740, .5770), (.768, .5840), (.787, .5950), (.800, .6120), (.8150, .6450), (.8275, .6800), (.8315, .6915)], many(26, 150), many(1, 5))
    p = f(foot[:, 0], foot[:, 1], .0012); p = p[ok(p[:, 2])]; new.rod(p, .0046, CREAM, OUT, many(5, 12), flat=.6)                                                                   # the light line, amber as the indicator
    rods = of(CREAM) & (e.z < -1.5); e.recolour(rods, METAL, 235); slats = of(MATTE_BLACK) & box(0, .63, .24, .445, -2.16, -1.90); e.recolour(slats, GLOSS_BLACK, 200)                       # splitter stays, grille bars
    # ------------------------------------------------ badge, reflectors, meshes
    e.recolour(of(9) & box(0, .06, .86, .96, 2.1, 2.3), GLOSS_BLACK, 255); e.recolour(of(CREAM) & box(0, .06, .86, .96, 2.1, 2.3), CHROME, 255)                                        # a badge does not light up
    e.recolour(of(METAL) & box(.36, .52, .32, .39, 2.05, 2.16), RED_LENS, 255)
    for near, s, way, (x0, x1, y0, y1), pitch in ((box(0, .14, .66, .74, -1.80, -1.72), -1, OUT, (-.13, .13, .676, .722), .0125), (box(.03, .31, .33, .38, 1.6, 2.3), 1, BACK, (.082, .288, .341, .366), .0105)):
        mesh = near & of(18); print("   mesh", int(mesh.sum())); e.recolour(mesh, MATTE_BLACK, 60); f2 = seen(e, near & (right | (s < 0)), s); shade(200)
        for m in ((1,) if s < 0 else (1, -1)):
            comb(new, lambda x, y: f2(x, y, .0012) * [m, 1, 1], lambda x, y: (x > x0) & (x < x1) & (y > y0) & (y < y1) & ok(f2.z(np.stack([x, y], -1))), x0, x1, y0, y1, many(.03, pitch), .0009, GLOSS_BLACK, way) if not lite else None
        shade(255)
    e.recolour(of(18) & box(0, .33, .24, .28, 1.6, 2.3), MATTE_BLACK, 90)
    front = of(RED_LENS) & box(.88, 1.0, .35, .70, -1.75, -.9); print("   side marker", int(front.sum())); e.recolour(front, AMBER, 190)
    if not lite: crisp(e)


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE)

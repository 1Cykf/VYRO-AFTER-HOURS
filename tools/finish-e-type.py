#!/usr/bin/env python3
"""Finish the Jaguar E-Type's nose and tail like a British Series 1 4.2.

After photographs of the car: ribbed round head lamps deep in body-coloured bowls under a glass cover; below each, an
amber indicator with a clear side light at its tip, in a chrome housing. Behind, the red reflector, the reversing lamp
and a black number plate. The model wore the overrider hoops of cars sold in America, though it is right-hand drive.
The light model is made from the full one.

  python3 tools/finish-e-type.py models/jaguar-e-type-lite.car models/jaguar-e-type.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, ellipse, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)
LAMP, R, MOUTH = (.6405, .5755), .0800, ((.6375, .5700), (.1065, .1000))   # MOUTH: the inner edge of the lamp's chrome surround


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    k = viper.ghost.pieces(e); n = k.max() + 1; lo, hi = np.full((n, 3), 9.), np.full((n, 3), -9.)
    for a in range(3): np.minimum.at(lo[:, a], k, e.Q[..., a].min(1)); np.maximum.at(hi[:, a], k, e.Q[..., a].max(1))
    size = np.maximum(np.abs(lo), np.abs(hi))[:, 0]

    # ------------------------------------------------ overrider hoops
    hoop = ((lo[:, 0] < -.25) & (hi[:, 0] > .25) & (size < .37) & ((hi[:, 2] < -2.15) | (lo[:, 2] > 2.15)))[k] & e.of(CHROME); e.drop |= hoop; print("   hoops", int(hoop.sum()))

    # ------------------------------------------------ head lamps
    C, S = np.array(MOUTH[0]), np.array(MOUTH[1]); unit = e.of(CHROME) & e.box(.50, .775, .455, .712, -2.07, -1.60); far = np.hypot((e.X - C[0]) / S[0], (e.y - C[1]) / S[1]); inside = np.hypot((np.abs(e.Q[..., 0]) - C[0]) / S[0], (e.Q[..., 1] - C[1]) / S[1]) < 1
    bowl = unit & inside.all(1); across = unit & inside.any(1) & ~bowl; e.recolour(bowl, PAINT, 215)
    q, m = e.Q[across], e.V[e.T[across], 3:6] / 32767.                             # the paint ends in a clean line, not along the triangles
    for _ in range(3):
        cut = lambda a: np.concatenate([np.stack(c, 1) for a0, a1, a2 in [(a[:, 0], a[:, 1], a[:, 2])] for ab, bc, ca in [((a0 + a1) / 2, (a1 + a2) / 2, (a2 + a0) / 2)] for c in ((a0, ab, ca), (ab, a1, bc), (ca, bc, a2), (ab, bc, ca))]); q, m = (q, m) if lite else (cut(q), cut(m))
    c = q.mean(1); paint = np.hypot((np.abs(c[:, 0]) - C[0]) / S[0], (c[:, 1] - C[1]) / S[1]) < 1; e.drop |= across
    for sel, tag, tone in ((paint, PAINT, 215), (~paint, CHROME, 255)): shade(tone); e.solid((q[sel], m[sel]), (0, 0, 0), np.eye(3), tag)
    shade(255); print("   bowl", int(bowl.sum()))
    q = e.Q[unit & (e.c[:, 0] > 0) & (far > .97) & (far < 1.14)].reshape(-1, 3); u = (q[:, :2] - C) / S; turn = np.linspace(-np.pi, np.pi, 49)[:-1]; near = [q[np.abs((np.arctan2(u[:, 1], u[:, 0]) - t + np.pi) % (2 * np.pi) - np.pi) < .12, 2] for t in turn]
    waves = lambda t: np.stack([f(i * np.asarray(t)) for i in range(4) for f in ((np.cos, np.sin) if i else (np.cos,))], -1); edge = np.array([np.percentile(i, 12) for i in near]); fit = np.linalg.lstsq(waves(turn), edge, rcond=None)[0]; print("   rim fit within %.4f" % np.abs(waves(turn) @ fit - edge).max())
    e.drop |= e.of(HEADLAMP) & e.box(.55, .73, .49, .66, -1.78, -1.69)
    ring_at = np.linspace(0, 2 * np.pi, many(25, 73)); put = lambda x, y, up=0.: np.stack(np.broadcast_arrays(LAMP[0] + np.asarray(x, float), LAMP[1] + np.asarray(y, float), -1.7360 - np.asarray(up, float)), -1)
    band = lambda profile, tag: new.grid(put(np.array(profile)[:, :1] * np.cos(ring_at), np.array(profile)[:, :1] * np.sin(ring_at), np.array(profile)[:, 1:]), tag, OUT)
    ring = lambda r, up, thick, tag: new.rod(put(r * np.cos(ring_at[:-1]), r * np.sin(ring_at[:-1]), up), thick, tag, OUT, many(4, 8), closed=True)
    lift = lambda r: .0240 - .0200 * (np.asarray(r) / R) ** 2; pitch = .0062; edges = np.unique(np.r_[-R + .001, np.arange(-12, 13) * pitch, R - .001])
    shade(255); band([(R * s, .001 - .034 * (1 - s * s)) for s in np.linspace(1, .02, many(4, 10))], CHROME)
    for a, b in zip(edges, edges[1:]):                                             # upright ribs moulded in the glass
        if b - a < 1e-4: continue
        x = np.linspace(a, b, many(2, 5)); hump = .0014 * np.sin(np.linspace(0, np.pi, len(x))); top = np.sqrt(np.maximum((R - .001) ** 2 - x ** 2, 0)); y = np.linspace(-top, top, many(5, 11)); new.grid(put(x, y, lift(np.hypot(x, y)) + hump), HEADLAMP, OUT)
        if not lite and a > -R + .002: new.rod(put(np.full(len(y), a), y[:, 0], lift(np.hypot(a, y[:, 0])) + .0002), .00040, METAL, OUT, 4)
    band([(.0120, .0250), (.0110, .0262), (.001, .0262)], CHROME); ring(R + .0012, .0045, .0042, CHROME)
    t = np.linspace(-np.pi, np.pi, many(25, 73)); s = np.linspace(1, .001, many(4, 11))[:, None]; tilt = fit[0] + s * (waves(t)[:, 1:3] @ fit[1:3]); new.grid(np.stack([C[0] + S[0] * 1.01 * s * np.cos(t), C[1] + S[1] * 1.01 * s * np.sin(t), tilt + s ** 3 * (waves(t)[:, 3:] @ fit[3:]) + .001 - .013 * (1 - s ** 2)], -1), CLEAR, OUT)

    # ------------------------------------------------ indicators and side lights
    side = e.box(.630, .790, .400, .470, -2.0, -1.77); glass = side & e.of(HEADLAMP); e.recolour(glass & (e.X > .7065), AMBER, 255); e.recolour(glass & (e.X <= .7065), METAL, 255); e.recolour(side & e.of(GLOSS_BLACK, MATTE_BLACK) & ((lo[:, 0] > .6) | (hi[:, 0] < -.6))[k], CHROME, 235)

    # ------------------------------------------------ badge and number plate in front
    shade(255); face = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), .3885 + np.asarray(y, float), -2.1372 - np.asarray(up, float)), -1)
    a = np.linspace(0, 2 * np.pi, many(13, 49)); q = np.array([1, .8, .4, .01])[:, None]; new.grid(face(.0205 * q * np.cos(a), .0205 * q * np.sin(a), .0010 + .0025 * (1 - q * q)), GLOSS_BLACK, OUT, (1,)); new.rod(face(.0205 * np.cos(a[:-1]), .0205 * np.sin(a[:-1]), .001), .0016, CHROME, OUT, many(4, 8), (1,), closed=True)
    if not lite:
        shade(230)                                                                 # the growler's face: brow, eyes, muzzle
        for x, y, rx, ry, up in ((0, .0030, .0110, .0085, .0040), (0, -.0060, .0062, .0056, .0058), (-.0085, .0098, .0032, .0034, .0034), (.0085, .0098, .0032, .0034, .0034)): e.dome(x, y, rx, ry, face, .002, up, METAL, OUT, sides=(1,))
        shade(255)
        for x in (-.0044, .0044): e.dome(x, .0040, .0017, .0013, face, .0052, .0014, RED_LENS, OUT, sides=(1,))
    nose = e.skin(e.z < -1.9, 0, .26, .485, .60, 3); print("   nose fit", e.fit); on = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, nose(np.abs(x), y) - np.asarray(up)), -1); cy, w, h = .5440, .2150, .0300
    x = np.linspace(-w, w, many(9, 25))[:, None]; y = np.linspace(-h, h, many(3, 7)); new.grid(on(x, cy + y, .0022), MATTE_BLACK, OUT, (1,)); l = ellipse(0, cy, w, h, many(32, 96), 16.); new.rod(on(l[:, 0], l[:, 1], .0016), .0014, METAL, OUT, many(4, 6), (1,), closed=True)
    e.write("E-TYPE", lambda x, y: on(x, cy + y, .0046), .034, .042, .016, .0032, CREAM, OUT)

    # ------------------------------------------------ tail: reflector, reversing lamp, number plate
    e.recolour(e.of(TAIL) & (lo[k][:, 2] > 2.126), RED_LENS, 245); e.recolour(e.of(METAL) & e.box(-1, .056, .339, .403, 2.0, 2.09), CREAM, 255)
    back = e.of(PAINT) & e.box(-1, .26, .42, .53, 1.9, 2.2); mid, out = (float(e.Q[back & (np.abs(e.X - v) < .03)][..., 2].max()) for v in (.02, .22)); print("   valance", mid, out)
    e.plate(.4760, mid + .0030, 0, max(0, (mid - out) / .2 ** 2), .236, .0530, "E-TYPE", BACK, tag=GLOSS_BLACK, ink=CREAM, frame=METAL, size=(.042, .066, .020))


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99, inside=(.55, .30, 1.15, -.40, 1.9))

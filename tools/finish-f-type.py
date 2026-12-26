#!/usr/bin/env python3
"""Finish the Jaguar F-Type R Coupe's nose and tail.

After photographs of the 2015 car: a glass projector lens in a chrome ring, the J-shaped running light and an amber
indicator beside it, all in a black housing under a clear cover. Behind, a deep red lamp with a lit ring and light lines,
round exhaust tips, the letter missing from JAGUAR and clean number plates front and rear. The light model is made from
the full one.

  python3 tools/finish-f-type.py models/jaguar-f-type-r-lite.car models/jaguar-f-type-r.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, BRAKE, CHROME, CLEAR, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish, tidy  # noqa: E402


def load(name, path):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


viper, apollo = load("viper", "finish-viper.py"), load("apollo", "finish-apollo.py")
SILVER = 11                                                                        # the pale ground of a number plate


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    k = viper.ghost.pieces(e); n = k.max() + 1; lo, hi = np.full((n, 3), 9.), np.full((n, 3), -9.)
    for a in range(3): np.minimum.at(lo[:, a], k, e.Q[..., a].min(1)); np.maximum.at(hi[:, a], k, e.Q[..., a].max(1))
    def part(a, b, near=.004):
        """The piece with this extent on the right-hand side, and its twin."""
        out = np.zeros(len(k), bool)
        for s in (1, -1): A, B = np.array(a, float), np.array(b, float); A[0], B[0] = (a[0], b[0]) if s > 0 else (-b[0], -a[0]); i = np.abs(lo - A).max(1) + np.abs(hi - B).max(1); j = int(i.argmin()); out |= (k == j) if i[j] < near * 2 else False
        if not out.any(): print("   missing", a, b)
        return out
    turn = np.linspace(0, 2 * np.pi, many(17, 57))
    def spin(c, profile, tag, way, squash=1.):
        """Turn (radius, height) pairs about an axis along z through c; height points along `way`."""
        p = np.array(profile, float); new.grid(np.stack([c[0] + p[:, :1] * np.cos(turn), c[1] + p[:, :1] * np.sin(turn) * squash, np.broadcast_to(c[2] + way[2] * p[:, 1:], (len(p), len(turn)))], -1), tag, way)

    # ------------------------------------------------ head lamps
    lamp = e.box(.45, 1., .58, .83, -2.1, -1.4) & e.of(HEADLAMP); blade = part((.516, .615, -2.067), (.761, .783, -1.636), .006); e.recolour(lamp & ~blade, GLOSS_BLACK, 235)
    bowl = part((.533, .640, -1.991), (.588, .726, -1.822), .006) | part((.604, .654, -1.878), (.709, .764, -1.752), .006); e.recolour(bowl, METAL, 200)
    e.drop |= part((.581, .635, -1.853), (.675, .731, -1.838)) | part((.590, .644, -1.830), (.666, .722, -1.826)) | part((.590, .644, -1.847), (.665, .722, -1.825)); e.recolour(part((.581, .635, -1.842), (.674, .731, -1.722), .006) & ~e.drop, METAL, 120)
    c = (.6280, .6830, -1.8480); R = .0385; shade(255); spin(c, [(R + .0095, -.030), (R + .0095, .000), (R + .0075, .0050), (R + .0035, .0060), (R + .0010, .0030), (R, -.004)], CHROME, OUT); shade(90); spin(c, [(R + .001, -.003), (R - .0010, -.006)], GLOSS_BLACK, OUT)
    h = np.linspace(0, np.pi / 2, many(4, 12)); shade(255); spin(c, [(max(R * np.cos(t), .0002), -.006 + .0230 * np.sin(t)) for t in h], HEADLAMP, OUT)
    if not lite: shade(210); spin(c, [(R * .72, .0104), (R * .70, .0116), (R * .68, .0113)], METAL, OUT)
    shade(255); near = e.box(.44, .92, .56, .84, -2.15, -1.42); line = e.opening(near, .655, .690, .26, many(48, 144)); skin = e.skin(near, .47, .90, .575, .83, 5); print("   lamp opening", line.min(0).round(3), line.max(0).round(3), "fit", e.fit)
    q = np.linspace(1, .001, many(4, 14))[:, None]; l = np.vstack([line, line[:1]]); m = line.mean(0); x, y = (m[i] + (l[:, i] - m[i]) * q for i in (0, 1)); cover = np.stack([x, y, skin(x, y) + .0015], -1)
    if e.fit[1] < .006: new.grid(cover, CLEAR, OUT)
    else: print("   no cover")
    # ------------------------------------------------ white slabs behind the windscreen
    e.drop |= part((.341, 1.059, .614), (.423, 1.097, .623)); e.recolour(e.of(CHROME, METAL) & e.box(-1, .03, 1.10, 1.20, -.30, -.18), MATTE_BLACK, 160)

    # ------------------------------------------------ tail lamps
    tail = e.of(TAIL) & e.box(.3, 1, .7, .86, 1.7, 2.3); at = apollo.lookup(e.Q[tail & (e.c[:, 0] > 0)], 1); z = lambda x, y: at(np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)), -1).reshape(-1, 2))
    inner = part((.390, .745, 2.040), (.615, .814, 2.140), .006); rings = part((.515, .770, 2.020), (.590, .810, 2.091), .006); core = part((.534, .788, 2.027), (.569, .811, 2.076), .006)
    e.recolour(tail & ~(inner | rings | core), RED_LENS, 235); e.recolour(rings, TAIL, 255); e.recolour(core, BRAKE, 255); e.recolour(inner & tail, RED_LENS, 200); e.recolour(e.of(TAIL) & e.box(.6, .75, .25, .38, 1.9, 2.1), RED_LENS, 255)
    def light(points, r, tag, up=.0012):
        p = np.array(points); zz = z(p[:, 0], p[:, 1]); ok = np.isfinite(zz) & (np.abs(zz) < 5); p, zz = p[ok], zz[ok]
        if len(p) > 5: w = np.ones(7) / 7; g = np.convolve(np.pad(zz, 3, mode="edge"), w, "valid"); new.rod(np.c_[p, np.maximum(g, zz) + up], r, tag, BACK, many(4, 8))
        return len(p)
    shade(255); a = np.radians(np.linspace(-172, -8, many(14, 60))); print("   ring", light(np.c_[.5525 + .0640 * np.cos(a), .8020 + .0560 * np.sin(a)], .0026, TAIL))
    for y0, y1, x0, x1 in ((.7985, .8000, .640, .800), (.7850, .7870, .640, .805), (.7715, .7745, .640, .810)): xs = np.linspace(x0, x1, many(12, 40)); print("   line", light(np.c_[xs, np.linspace(y0, y1, len(xs))], .0021, TAIL))

    # ------------------------------------------------ exhaust: open round tips
    e.drop |= part((.362, .268, 1.998), (.440, .357, 2.172)) | part((.370, .285, 2.142), (.432, .346, 2.158)) | part((.467, .271, 1.974), (.545, .357, 2.141)) | part((.475, .286, 2.111), (.537, .346, 2.127)) | part((.354, .266, 1.962), (.421, .322, 2.009)) | part((.471, .264, 1.810), (.535, .327, 2.009))
    for c in ((.4010, .3135, 2.1720), (.5065, .3135, 2.1410)): shade(255); spin(c, [(.0445, -.060), (.0445, .001), (.0438, .0040), (.0420, .0052), (.0402, .0040), (.0396, .000)], CHROME, BACK); shade(130); spin(c, [(.0396, .000), (.0385, -.070)], METAL, BACK); shade(60); spin(c, [(.0385, -.069), (.0002, -.069)], MATTE_BLACK, BACK)

    # ------------------------------------------------ the U of JAGUAR
    u = e.of(METAL, CHROME) & (e.c[:, 0] > -.0135) & (e.c[:, 0] < .0252) & (e.y > .886) & (e.y < .897) & (e.z > 2.14) & (e.z < 2.17); e.drop |= u; print("   old U", int(u.sum()))
    shade(255); t = np.linspace(0, np.pi, 9); p = np.r_[[(-.0085, 2.1462)], np.c_[.0055 - .0140 * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .5, 2.1570 + .0045 * np.sin(t)], [(.0195, 2.1462)]]; new.rod(np.c_[p[:, 0], .8958 - (p[:, 1] - 2.1455) * .372, p[:, 1]], .0023, CHROME, BACK, many(4, 8), (1,), flat=.6)

    # ------------------------------------------------ number plates
    old = (np.abs(lo - [-.180, .624, 2.157]).max(1) < .006)[k] | (e.of(SILVER) & e.box(-1, .2, .6, .8, 2.1, 2.25)) | (e.of(GLOSS_BLACK) & e.box(-1, .182, .62, .78, 2.155, 2.20)); e.drop |= old; print("   old plate", int(old.sum()))
    back = e.of(PAINT) & ~e.drop; print("   panel", [round(float(np.nanmax(np.r_[-9, e.Q[back & (np.abs(e.X - v) < .03) & (np.abs(e.y - .70) < .05) & (e.z > 1.9)][..., 2].ravel()])), 3) for v in (0, .1, .2, .25, .3)])
    e.plate(.7215, 2.1800, -.215, .10, .2450, .0545, "F-TYPE", BACK, tag=SILVER, ink=GLOSS_BLACK, frame=GLOSS_BLACK, size=(.044, .058, .020))
    shade(225); e.plate(.4230, -2.2380, .0, .10, .2100, .0460, "F-TYPE", OUT, tag=SILVER, ink=GLOSS_BLACK, frame=GLOSS_BLACK, size=(.037, .048, .018))


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99, inside=(.60, .30, 1.10, -.40, 1.6))

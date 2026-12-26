#!/usr/bin/env python3
"""Finish the Lexus LFA's nose and tail.

After photographs of the 2011 car: a glass projector in a chrome ring, fluted bright cells beside it with the indicator in
the middle one, all under a clear cover. Behind, two rows of red LEDs with a smoked amber indicator at the end, clear
reversing lamps in the bumper, bright rims on the three exhaust tips, a chrome badge and a clean number plate. The light
model is made from the full one.

  python3 tools/finish-lfa.py models/lexus-lfa-lite.car models/lexus-lfa.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, RED_LENS, TAIL, finish  # noqa: E402

s = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(s); s.loader.exec_module(viper)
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
    def within(x0, x1, y0, y1, z0, z1): L, H = np.where(lo[:, 0] < 0, -hi[:, 0], lo[:, 0]), np.where(lo[:, 0] < 0, -lo[:, 0], hi[:, 0]); return ((L > x0) & (H < x1) & (lo[:, 1] > y0) & (hi[:, 1] < y1) & (lo[:, 2] > z0) & (hi[:, 2] < z1))[k]
    turn = np.linspace(0, 2 * np.pi, many(17, 57))
    def spin(c, profile, tag, way, sides=(1, -1)):
        """Turn (radius, height) pairs about an axis along z through c; height points along `way`."""
        p = np.array(profile, float); new.grid(np.stack([c[0] + p[:, :1] * np.cos(turn), c[1] + p[:, :1] * np.sin(turn), np.broadcast_to(c[2] + way[2] * p[:, 1:], (len(p), len(turn)))], -1), tag, way, sides)

    # ------------------------------------------------ head lamps: the projector
    e.drop |= part((.632, .574, -1.832), (.701, .643, -1.809)); c = (.6670, .6085, -1.8320); R = .0335
    shade(255); spin(c, [(R + .0095, -.024), (R + .0095, .000), (R + .0075, .0050), (R + .0035, .0060), (R + .0010, .0030), (R, -.004)], CHROME, OUT); shade(90); spin(c, [(R + .001, -.003), (R - .0010, -.006)], GLOSS_BLACK, OUT)
    h = np.linspace(0, np.pi / 2, many(4, 12)); shade(255); spin(c, [(max(R * np.cos(t), .0002), -.006 + .0200 * np.sin(t)) for t in h], HEADLAMP, OUT)
    near = e.box(.36, .84, .48, .76, -2.16, -1.52); line = e.opening(near, .640, .610, .30, many(48, 144)); skin = e.skin(near, .41, .80, .53, .73, 5); print("   lamp opening", line.min(0).round(3), line.max(0).round(3), "fit", e.fit)
    # the bright cells beside it, standing just ahead of the torn ones
    e.drop |= part((.447, .551, -1.975), (.486, .596, -1.975)) | part((.496, .554, -1.908), (.539, .620, -1.908)) | part((.551, .555, -1.830), (.603, .641, -1.829)) | within(.49, .565, .56, .61, -1.97, -1.82) | (e.of(AMBER) & e.box(.50, .53, .57, .61, -1.92, -1.90))
    top = line[line[:, 1] > np.interp(line[:, 0], (.42, .77), (.545, .585))]; low = line[line[:, 1] <= np.interp(line[:, 0], (.42, .77), (.545, .585))]; edge = lambda q, x: np.interp(x, q[np.argsort(q[:, 0]), 0], q[np.argsort(q[:, 0]), 1])
    for x0, x1, z0, tag in ((.4520, .4880, -1.975, METAL), (.4980, .5440, -1.908, CREAM), (.5540, .6000, -1.830, METAL)):
        u = np.linspace(-1, 1, many(7, 49)); v = np.linspace(-1, 1, many(3, 11))[:, None]; x = (x0 + x1) / 2 + u * (x1 - x0) / 2; b, t = edge(low, x) + .006, edge(top, x) - .007; y = (b + t) / 2 + v * (t - b) / 2
        flute = 0 if lite else .0011 * np.cos(u * np.pi * 7); shade(255); new.grid(np.stack(np.broadcast_arrays(x, y, z0 - .016 + .011 * (1 - v ** 2) * (1 - .5 * u ** 2) + flute), -1), tag, OUT)
        r = np.r_[np.c_[x, b], np.c_[x[::-1], t[::-1]]]; shade(200); new.rod(np.c_[r, np.full(len(r), z0 - .0165)], .0016, CHROME, OUT, many(4, 8), closed=True)
    q = np.linspace(1, .001, many(4, 14))[:, None]; l = np.vstack([line, line[:1]]); m = line.mean(0); x, y = (m[i] + (l[:, i] - m[i]) * q for i in (0, 1))
    if e.fit[1] < .006: shade(255); new.grid(np.stack([x, y, skin(x, y) + .0010], -1), CLEAR, OUT)
    else: print("   no cover")
    # ------------------------------------------------ side markers, and the pale specks in the grille
    e.recolour(e.of(AMBER) & e.box(.82, .93, .46, .54, -1.9, -1.7), ORANGE, 235); e.recolour(e.of(18, 19) & e.box(-1, .85, .15, .47, -2.25, -1.85), MATTE_BLACK, 70)

    e.drop |= part((-.281, .169, -2.154), (.281, .275, -2.118))                       # a loose mesh that glittered in the grille
    e.drop |= (np.bincount(k)[k] < 60) & e.of(MATTE_BLACK, 18, 19) & e.box(-1, .50, .16, .34, -2.21, -2.05)   # and its loose slivers
    e.recolour(e.of(CHROME, GLOSS_BLACK, METAL) & e.box(-1, .50, .16, .34, -2.185, -1.90), MATTE_BLACK, 40)   # bright radiator slats behind it
    e.recolour(e.of(HEADLAMP) & e.box(.68, .78, .55, .72, -1.92, -1.60), METAL, 90)     # torn against the housing, so kept dark
    def sheet(sel, x, y, up, tag, way, bend=2):
        """A clean panel following the triangles it stands in for."""
        p = e.Q[sel].reshape(-1, 3); X, cx, cy = np.abs(p[:, 0]), np.mean(x), np.mean(y); m = lambda a, b: np.stack([(a - cx) ** i * (b - cy) ** j for i in range(bend + 1) for j in range(2)], -1)
        c = np.linalg.lstsq(m(X, p[:, 1]), p[:, 2], rcond=None)[0]; u, v = np.meshgrid(np.linspace(*x, many(5, 25)), np.linspace(*y, many(3, 9))); new.grid(np.stack([u, v, m(u, v) @ c + way[2] * up], -1), tag, way)
    shade(40)                                                                       # dark walls behind the meshes, where daylight came through
    sheet(e.of(MATTE_BLACK) & e.box(-1, .47, .17, .33, -2.21, -2.08), (0, .470), (.165, .336), -.045, MATTE_BLACK, OUT); sheet(e.of(MATTE_BLACK) & e.box(.10, .78, .21, .40, 1.94, 2.21), (.10, .780), (.205, .395), -.045, MATTE_BLACK, BACK); shade(255)

    # ------------------------------------------------ tail lamps
    tail = e.of(TAIL) & e.box(.4, .9, .74, .87, 1.55, 2.15); rows = part((.444, .808, 1.981), (.712, .852, 2.095)); end = part((.707, .763, 1.868), (.825, .851, 1.987)); print("   rows", int((rows & tail).sum()), "end", int((end & tail).sum()))
    e.recolour(tail & ~rows & ~end, RED_LENS, 235); e.recolour(end & tail, AMBER, 245)
    e.drop |= within(.735, .80, .755, .816, 1.86, 1.905)                              # a bulb holder that stuck out through the lens
    shade(245); sheet(end & tail & e.box(.722, .82, .765, .85, 1.85, 1.98), (.722, .8235), (.7700, .8465), .006, AMBER, BACK)
    e.recolour(e.of(TAIL) & e.box(.38, .57, .30, .39, 2.05, 2.2), HEADLAMP, 235); e.recolour(e.of(TAIL) & e.box(-1, .16, .75, .78, 2.1, 2.2), METAL, 200)

    # ------------------------------------------------ exhaust: three round tips with bright rims
    for c in ((.067, .351, 2.2290), (-.067, .351, 2.2290), (-.0005, .263, 2.2160)):
        for tag, s, p in ((CHROME, 255, [(.0470, -.030), (.0470, .008), (.0458, .0115), (.0436, .0125), (.0414, .0110), (.0404, .006)]), (METAL, 110, [(.0404, .006), (.0392, -.060)]), (MATTE_BLACK, 50, [(.0392, -.059), (.0002, -.059)])):
            p = np.array(p); shade(s); new.grid(np.stack([c[0] + p[:, :1] * np.cos(turn), c[1] + p[:, :1] * np.sin(turn), np.broadcast_to(c[2] + p[:, 1:], (len(p), len(turn)))], -1), tag, BACK, (1,))

    # ------------------------------------------------ badge and number plate
    e.recolour(e.of(GLOSS_BLACK) & e.box(.36, .48, .65, .68, 2.15, 2.19) & (e.c[:, 0] > 0), CHROME, 255)
    old = (e.of(SILVER) | e.of(GLOSS_BLACK)) & within(-1, .16, .60, .76, 2.13, 2.19) | (e.of(SILVER) & e.box(-1, .16, .60, .76, 2.13, 2.19)) | (e.of(GLOSS_BLACK) & e.box(-1, .075, .65, .715, 2.15, 2.18)); e.drop |= old; p = e.Q[old & e.of(SILVER)].reshape(-1, 3); A = np.linalg.lstsq(np.c_[np.ones(len(p)), p[:, 1] - .6825, p[:, 0] ** 2], p[:, 2], rcond=None)[0]; print("   old plate", int(old.sum()), A.round(4))
    shade(255); e.plate(.6825, A[0] + .004, A[1], -A[2], .1520, .0725, "LFA", BACK, tag=SILVER, ink=GLOSS_BLACK, frame=GLOSS_BLACK, size=(.050, .072, .026))


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99, inside=(.60, .30, 1.10, -.40, 1.6))

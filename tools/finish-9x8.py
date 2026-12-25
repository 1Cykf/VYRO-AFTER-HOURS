#!/usr/bin/env python3
"""Finish the Peugeot 9X8 (2024, with the rear wing).

After photographs of the race car: closed headlamp housings with six chrome
reflectors behind three framed claws, which turn amber for the indicator;
tail lamps as three blades with slanted light slats, the outer one amber when
signalling; three small claws in the middle for reversing; black fin, wing and
lower side, with the race number and lettering. The light model is made from
the full one.

  python3 tools/finish-9x8.py models/peugeot-9x8-lite.car models/peugeot-9x8.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import (BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, LETTERS, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL, ellipse, finish, gto, smooth)  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


apollo, batur = load("apollo", "finish-apollo.py"), load("batur", "finish-batur.py"); DONE, CARBON = 28, 14
gto.LETTERS.update(LETTERS); gto.LETTERS.update({
    '4': [[(.78, 0), (.78, 1), (0, .3), (1, .3)]], '9': [[(.05, .1), (.25, 0), (.8, 0), (1, .2), (1, .8), (.8, 1), (.2, 1), (0, .82), (0, .62), (.2, .46), (1, .46)]],
    '8': [[(.2, .52), (0, .68), (0, .84), (.2, 1), (.8, 1), (1, .84), (1, .68), (.8, .52), (.2, .52), (0, .36), (0, .16), (.2, 0), (.8, 0), (1, .16), (1, .36), (.8, .52)]]})


def cut(e, sel, f):
    """Split the chosen triangles where f(points) changes sign."""
    p = e.P[e.T[sel]]; v = f(p); batur.cut(e, sel, lambda *_: v)


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b

    # ------------------------------------------------ black fin, wing and lower side
    low = lambda p: np.minimum(np.interp(p[..., 2], [-.42, .06, .24, 1.3], [.20, .46, .505, .505]), 1.) - p[..., 1]
    side = of(PAINT) & (e.X > .50) & (e.z > -.55) & (e.z < 1.32) & (e.y < .56); cut(e, side, low)
    zs = np.linspace(-.72, 2.24, 75); top = e.Q[of(PAINT) & (e.y > .45) & (e.X < .40)]; roof = apollo.lookup(np.stack([top[..., 2], top[..., 0], top[..., 1]], -1), 1); base = np.maximum(roof(np.c_[zs, np.full(75, .15)]), roof(np.c_[zs, np.full(75, -.15)]))
    ridge = lambda p: p[..., 1] - np.interp(p[..., 2], zs, base) - .034; crest = of(PAINT) & (e.X < .15) & (e.y > .6) & (e.z > -.70) & (e.z < 2.2); cut(e, crest, ridge)
    mid = e.c; low_side = of(PAINT) & (e.X > .50) & (e.z > -.55) & (e.z < 1.30) & (low(mid) > 0); fin = of(PAINT) & (e.X < .13) & (e.z > -.70) & (e.z < 2.2) & (ridge(mid) > 0); wing = of(PAINT) & (e.z > 2.2) & (e.y > .80)
    e.recolour(low_side | fin | wing, GLOSS_BLACK)

    # ------------------------------------------------ headlamp housings
    plane = lambda x, y: -2.888 + .866 * np.asarray(x) + .187 * np.asarray(y); behind = lambda x: .050 + .045 * np.clip((np.asarray(x) - .88) / .03, 0, 1)
    ys = np.linspace(.225, .60, many(7, 24)); L = np.interp(ys, [.225, .48, .53, .60], [.575, .575, .640, .80]); R = np.interp(ys, [.225, .30, .47, .56, .60], [.985, .985, .965, .940, .900])
    u = np.linspace(0, 1, many(9, 30)); X = L[:, None] + (R - L)[:, None] * u; Y = np.broadcast_to(ys[:, None], X.shape)
    shade(120); new.grid(np.stack([X, Y, plane(X, Y) + behind(X)], -1), GLOSS_BLACK, OUT)
    x = np.linspace(.585, .97, many(6, 20)); f = np.linspace(0, 1, 4)[:, None]; b = np.interp(x, [.58, .65, .90, .97], [.236, .247, .264, .264]); X = np.broadcast_to(x, (4, len(x)))      # the carbon tray under the claws
    new.grid(np.stack([X, b + .002 + 0 * f, plane(X, b) - .004 + (behind(X) + .004) * f], -1), CARBON, np.array([0, 1., 0])); shade(255)
    near = (e.z < -1.85) & box(.58, .98, .26, .56, -2.4, -1.85)
    front = e.Q[near & of(GLOSS_BLACK) & (e.c[:, 0] > 0)]; face = apollo.lookup(front, -1)
    for cx, cy in ((.640, .478), (.627, .413), (.758, .503), (.745, .436), (.862, .522), (.850, .455)):
        hx, hy = .036, .0265; g = np.stack(np.meshgrid(np.linspace(-hx, hx, 5), np.linspace(-hy, hy, 5)), -1) + [cx, cy]; d = face(g) - plane(g[..., 0], g[..., 1]); d = d[np.abs(d) < .2]; back = float(np.clip(d.min() if len(d) else .03, .008, .045)) - .003
        at = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, plane(x, y) + back - np.asarray(up)), -1); v = np.linspace(-1, 1, many(4, 13))[:, None]; h = np.linspace(-1, 1, many(3, 7))[None]
        X = cx + hx * h + .17 * hy * v; Y = cy + hy * np.broadcast_to(v, X.shape); shade(235); new.grid(at(X, Y, .004 - .012 * (1 - v ** 2) * (1 - .4 * h ** 2)), CHROME, OUT); shade(255)      # curved reflector
        o = np.array([(-hx - .17 * hy, -hy), (hx - .17 * hy, -hy), (hx + .17 * hy, hy), (-hx + .17 * hy, hy)]) + [cx, cy]; new.rod(at(o[:, 0], o[:, 1], .005), .0022, GLOSS_BLACK, OUT, many(4, 6), closed=True)
        new.rod(at(np.linspace(cx - hx * .9, cx + hx * .9, 5), np.full(5, cy + hy * .62), .006), .0052, HEADLAMP, OUT, many(5, 10))                                                                       # the lit element under its hood
        if not lite:
            for q in (-.34, .34): new.rod(at(np.array([cx + hx * q - .1 * hy, cx + hx * q + .1 * hy]), np.array([cy - hy * .9, cy + hy * .4]), -.001), .0010, METAL, OUT, 5)
    strip = of(HEADLAMP) & near; e.recolour(strip, CREAM)                                                                                                                                              # the claws
    for (x0, y0), (x1, y1), w in (((.6600, .264), (.7100, .512), .0068), ((.7650, .276), (.8150, .5245), .0064), ((.8655, .271), (.9185, .538), .0066)):
        s = np.linspace(0, 1, many(4, 10)); X, Y = x0 + (x1 - x0) * s, y0 + (y1 - y0) * s
        for d in (-1, 1): new.rod(np.stack([X + d * (w + .0030), Y, plane(X, Y) + .001], -1), .0030, GLOSS_BLACK, OUT, many(4, 7)); new.rod(np.stack([X + d * (w + .0034), Y, plane(X, Y) - .0022], -1), .0008, METAL, OUT, 5)
        new.rod(np.stack([X[[0, -1]], Y[[0, -1]] , plane(X[[0, -1]], Y[[0, -1]]) + .010], -1), w + .004, MATTE_BLACK, OUT, 5, flat=.4)
    beam = of(CHROME) & near & (e.X > .895); e.drop |= beam
    for cy in (.366, .3165):                                                                                                                                                                          # the two outer projectors
        cx = .9330; zf = -2.026 + .5 * (cy - .34) * .187; at = e.at(lambda x, y: zf + .55 * (np.asarray(x) - cx) + .187 * (np.asarray(y) - cy), OUT); o = lambda r: ellipse(cx, cy, r, r, many(14, 40))
        e.rim(o(.0205), at, 0, .0020, CHROME, OUT); shade(120); e.dish(o(.0200), (cx, cy), at, .008, METAL, OUT, 4, .005); shade(255); e.wall(o(.0208), at, 0, -.030, GLOSS_BLACK, OUT); e.dome(cx, cy, .0135, .0135, at, -.006, .009, HEADLAMP, OUT, many(9, 25))

    # ------------------------------------------------ nose badge
    q = e.Q[box(0, .12, .17, .40, -2.5, -1.8)]; z = apollo.lookup(q, -1); line = lambda p, m: (lambda s: np.c_[s, z(s) - .0025])(apollo.along(p, m))
    S = smooth(np.array([(-.040, .352), (0, .358), (.040, .352), (.043, .300), (.030, .262), (0, .240), (-.030, .262), (-.043, .300)]), many(20, 64)); new.rod(np.c_[S, z(S) - .0025], .0024, CHROME, OUT, many(5, 8), (1,), closed=True)
    for p in ([(-.022, .330), (-.004, .338), (.014, .332), (.024, .318), (.012, .312), (.022, .302), (.008, .296)], [(-.022, .330), (-.028, .306), (-.020, .282), (-.004, .262), (.010, .272), (.006, .288)], [(-.012, .322), (-.016, .302), (-.006, .284)], [(0, .322), (.008, .320)]): new.rod(line(p, many(5, 22)), .0017, CHROME, OUT, many(4, 7), (1,))        # the lion's head

    # ------------------------------------------------ tail lamps
    e.drop |= of(TAIL) & (e.y < .70); e.recolour(of(CREAM) & (e.z > 2.4) & (e.y > .75), RED_LENS)
    for a, b, z0, z1, lo, hi in ((.688, .713, 2.372, 2.431, .183, .570), (.770, .795, 2.290, 2.349, .188, .576), (.853, .878, 2.208, 2.267, .193, .582)):
        rear = lambda y: z1 - .012 * np.clip((lo + .03 - y) / .03, 0, 1) - .012 * np.clip((y - hi + .03) / .03, 0, 1); Y = np.linspace(lo, hi, many(6, 24)); r = rear(Y)
        for x, way in ((a, -1.), (b, 1.)): new.grid(np.stack([np.stack([np.full(len(Y), x), Y, np.full(len(Y), z0)], -1), np.stack([np.full(len(Y), x), Y, r], -1)]), RED_LENS, np.array([way, 0, 0]))
        new.grid(np.stack([np.stack([np.full(len(Y), a), Y, r], -1), np.stack([np.full(len(Y), b), Y, r], -1)]), RED_LENS, BACK)
        for y, way in ((lo, -1.), (hi, 1.)): new.grid(np.array([[(a, y, z0), (b, y, z0)], [(a, y, rear(y)), (b, y, rear(y))]]), RED_LENS, np.array([0, way, 0]))
        m = (a + b) / 2; Y = np.linspace(lo + .010, hi - .010, many(6, 28)); new.rod(np.stack([np.full(len(Y), m), Y, rear(Y) + .0005], -1), .0046, TAIL, BACK, many(5, 10))                                # the bright trailing edge
        k = many(9, 23)
        for i in range(k):                                                                                                                                                                            # slanted slats on both flanks
            y = lo + .012 + (hi - lo - .046) * i / (k - 1)
            for x, way in ((a - .0004, -1.), (b + .0004, 1.)): new.rod(np.array([(x, y, z0 + .004), (x, y + .022, rear(y + .022) - .004)]), many(.0050, .0031), TAIL, np.array([way, 0, 0]), many(4, 6), flat=.55)
        for x in (a - .0005, b + .0005): new.rod(np.array([(x, lo, z0), (x, hi, z0)]), .0022, GLOSS_BLACK, BACK, many(4, 6))

    # ------------------------------------------------ the middle lamp, for reversing
    w, h, cy, zc = .046, .030, .420, 2.462; o = ellipse(0, cy, w, h, many(16, 56), 8.); at = e.at(lambda x, y: zc + 0 * (np.asarray(x) + np.asarray(y)), BACK)
    e.wall(o, at, 0, -.060, GLOSS_BLACK, BACK); e.dish(o, (0, cy), at, .004, GLOSS_BLACK, BACK, 3, .0); e.rim(o, at, 0, .0022, METAL, BACK)
    for i in (-1, 0, 1): new.rod(at(np.array([i * .021 - .006, i * .021 + .006]), np.array([cy - .017, cy + .017]), -.001), .0050, HEADLAMP, BACK, many(5, 10), (1,))

    # ------------------------------------------------ numbers and lettering
    for s in (1, -1):
        way = np.array([s, 0, 0.]); q = e.Q[(e.c[:, 0] * s > .45) & (e.y > .12) & (e.y < .95) & (e.z > -1.2) & (e.z < 2.3) & ~e.drop]; q = np.stack([q[..., 2], q[..., 1], q[..., 0] * s], -1); X = apollo.lookup(q, 1)
        def put(z0, y0, up, s=s, X=X):
            def at(u, v): z = z0 - s * u; x = X(np.array([[z, y0 + v]]))[0]; return np.array([s * (x + up), y0 + v, z])
            return at
        size = (.170, .092); U, V = np.meshgrid(np.linspace(-size[0], size[0], many(5, 24)) + .47, np.linspace(-size[1], size[1], many(4, 14)) + .392, indexing="ij"); D = X(np.stack([U, V], -1)); ok = D > 0
        D = np.where(ok, D, np.median(D[ok])); new.grid(np.stack([s * (D + .003), V, U], -1), ORANGE, way, (1,)); new.write("94", put(.47, .392, .0055), (.098, .128), .034, .0095, CHROME, way, lite=lite)
        new.write("PEUGEOT", put(-.36, .520, .0030), (.030, .034), .012, .0036, GLOSS_BLACK, way, lite=lite); new.write("9X8", put(-.36, .470, .0030), (.028, .026), .010, .0030, GLOSS_BLACK, way, lite=lite)
        q = e.Q[(e.c[:, 0] * s > .60) & (e.X < .68) & (e.y > .70) & (e.z > 1.1) & (e.z < 2.4)]; q = np.stack([q[..., 2], q[..., 1], q[..., 0] * s], -1); F = apollo.lookup(q, 1)
        new.write("PEUGEOT", put(1.545, .838, .0030, X=F), (.036, .044), .013, .0046, GLOSS_BLACK, way, lite=lite)
    if not lite: apollo.sharpen(e)


if __name__ == "__main__":
    for name in names: finish(name, build, DONE)

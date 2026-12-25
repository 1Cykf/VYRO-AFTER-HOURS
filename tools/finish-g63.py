#!/usr/bin/env python3
"""Finish the ends of the Mercedes-AMG G 63.

Takes off the tube bar the real car does not have, rebuilds the headlamps
inside their light rings, puts clear indicators in the pods on the wings, mesh
in the bumper and a dark grid behind the grille; at the back, looped tail lamps
with a clear centre bar for the indicator and reversing lamp, plain reflectors,
raised badges and a proper plate. The light model is made from the full one.

  python3 tools/finish-g63.py models/amg-g63-lite.car models/amg-g63.car

The driver compartment had a copy of the old nose, which showed through:
  python3 tools/trim-cockpit-nose.py models/amg-g63-cockpit.bin -1.50 1.035
"""
import os
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import (AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL,  # noqa: E402
                      ellipse, finish, su)

BRAKE = 9


def box_line(x0, x1, y0, y1, r, n=10):
    """Rounded rectangle; r is the corner radius on the inner and the outer side."""
    p = []
    for (x, y), a, q in (((x1, y1), 0, r[1]), ((x0, y1), 90, r[0]), ((x0, y0), 180, r[0]), ((x1, y0), 270, r[1])):
        t = np.radians(np.linspace(a, a + 90, n)); cx, cy = x + (-q if x == x1 else q), y + (-q if y == y1 else q); p.append(np.c_[cx + q * np.cos(t), cy + q * np.sin(t)])
    p = np.concatenate(p); d = np.r_[0, np.cumsum(np.hypot(*np.diff(np.vstack([p, p[:1]]), axis=0).T))]; s = np.linspace(0, d[-1], len(p) * 2, endpoint=False)
    return np.c_[np.interp(s, d, np.r_[p[:, 0], p[0, 0]]), np.interp(s, d, np.r_[p[:, 1], p[0, 1]])]


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b
    _, mesh = su.lamp_tools(new, lite, OUT, BACK)
    corners = lambda sel: e.V[np.unique(e.T[sel]), :3] / e.k * [1, 1, 1]

    # ------------------------------------------------ the tube bar: loose pieces, all matt black, that reach past the bumper
    _, w = np.unique(np.round(e.P * 1500).astype(int), axis=0, return_inverse=True); f = w.reshape(-1)[e.T]; n = f.max() + 1
    part = connected_components(coo_matrix((np.ones(len(f) * 2), (f[:, [0, 1]].T.ravel(), f[:, [1, 2]].T.ravel())), (n, n)), False)[1][f[:, 0]]; m = part.max() + 1
    size = np.bincount(part, minlength=m); black = np.bincount(part, of(MATTE_BLACK), m); near = np.full(m, 9.); np.minimum.at(near, part, e.Q[:, :, 2].min(1))
    bar = (black == size) & (size > 60) & (near < -2.36); e.drop |= bar[part]; print("tube bar", int(bar.sum()), "pieces")

    # ------------------------------------------------ headlamps: new insides behind the light rings
    C = (.6335, .8850); r = np.hypot(e.X - C[0], e.y - C[1]); lamp = (e.z < -2.0) & (e.z > -2.23)
    p = corners(lamp & of(HEADLAMP) & (r > .086) & (r < .11)); A = np.c_[np.ones(len(p)), np.abs(p[:, 0]) - C[0], p[:, 1] - C[1]]; g, *_ = np.linalg.lstsq(A, p[:, 2], rcond=None); print("lamp plane", g.round(3))
    e.drop |= lamp & (r < .0850) & ~of(PAINT)
    at = e.at(lambda x, y: g[0] + g[1] * (np.asarray(x) - C[0]) + g[2] * (np.asarray(y) - C[1]), OUT); o = lambda R, n=96: ellipse(*C, R, R, many(24, n))
    shade(120); e.wall(o(.0870), at, .002, -.040, GLOSS_BLACK, OUT, .94); shade(70); e.dish(o(.0830), C, at, .002, GLOSS_BLACK, OUT, 5, .040); shade(255); e.rim(o(.0850), at, .001, .0022, CHROME, OUT)
    if lite:                                                                                               # thinning the old light ring would leave it ragged
        e.drop |= lamp & (r < .1005) & of(HEADLAMP)
        for t0 in (6, 186):
            t = np.radians(np.linspace(t0, t0 + 168, 15)); new.grid(np.stack([at(C[0] + R * np.cos(t), C[1] + R * np.sin(t), .006) for R in (.0890, .0985)]), HEADLAMP, OUT)
    chord = lambda y, R: np.sqrt(max(R * R - y * y, 0))
    for s in (1, -1):                                                                                      # ribbed reflectors above and below
        for i, (a, b) in enumerate(zip(np.linspace(.0330, .0760, many(3, 6)), np.linspace(.0330, .0760, many(3, 6))[1:])):
            x = np.linspace(-1, 1, many(5, 25)); X = C[0] + x * chord(b, .0800); shell = -.034 + .020 * x ** 2
            new.grid(np.stack([at(X, C[1] + s * a, shell - .002), at(X, C[1] + s * (a + b) / 2, shell + .0045), at(X, C[1] + s * b, shell - .002)]), CHROME, OUT)
    for s in (1, -1): new.rod(at(C[0] + np.linspace(-.0755, .0755, 9), C[1] + s * .0305, -.012), .0024, GLOSS_BLACK, OUT, many(5, 9))
    for dx, R in ((-.0385, .0275), (.0275, .0320)):                                                        # low and high beam
        q = lambda k, n=72: ellipse(C[0] + dx, C[1], R * k, R * k * .92, many(18, n)); c = (C[0] + dx, C[1])
        e.wall(q(1.), at, -.010, -.034, METAL, OUT, .84); e.rim(q(1.), at, -.010, .0026, CHROME, OUT); e.rim(q(.88), at, -.016, .0014, METAL, OUT)
        e.dome(*c, R * .80, R * .74, at, -.028, .0170, HEADLAMP, OUT, many(13, 49))
    for x in (-.0735, .0685): new.rod(at(np.full(5, C[0] + x), C[1] + np.linspace(-.021, .021, 5), -.014), .0030, HEADLAMP, OUT, many(5, 9))
    if not lite: e.dish(o(.0865), C, at, -.010, CLEAR, OUT, 11, .001)

    # ------------------------------------------------ indicators in the pods on the wings
    pod = box(.63, .80, 1.03, 1.12, -2.10, -1.86); shell = pod & of(CHROME); p = corners(shell); print("pod lens", np.abs(p).min(0).round(3), np.abs(p).max(0).round(3), int(shell.sum()))
    e.drop |= pod & of(HEADLAMP)
    e.recolour(shell, CLEAR)
    lo, hi = p[:, 1].min(), p[:, 1].max(); x0, x1 = np.abs(p[:, 0]).min(), np.abs(p[:, 0]).max(); cx = (x0 + x1) / 2
    base = lambda y: np.interp(y, [lo, hi], [p[p[:, 1] < lo + .008, 2].min(), p[p[:, 1] > hi - .008, 2].min()])
    wide = lambda y: np.interp(y, [lo, hi], [(x1 - x0) / 2, np.ptp(np.abs(p[p[:, 1] > hi - .008, 0])) / 2])
    Y = np.linspace(lo + .010, hi - .007, many(3, 6))
    shade(60); new.grid(np.stack([[[cx + s * wide(y) * .86, y, base(y) + .022] for s in (-1, 0, 1)] for y in (lo + .002, hi - .003)]), GLOSS_BLACK, OUT); shade(255)
    for y in Y: new.rod(np.array([(cx + s * wide(y) * .80, y, base(y) + .012) for s in np.linspace(-1, 1, 7)]), many(.0050, .0036), CREAM, OUT, many(5, 9))

    # ------------------------------------------------ grille and bumper
    e.recolour(box(0, .50, .40, 1.0, -2.23, -2.05) & of(METAL), MATTE_BLACK, 70)                             # radiator: the real one hides in the dark
    e.drop |= box(.49, .86, .39, .60, -2.14, -1.90) & of(METAL)
    sensor = box(.283, .337, .533, .587, -2.41, -2.37) & (np.ptp(e.Q[:, :, 0], axis=1) < .03) & (np.ptp(e.Q[:, :, 1], axis=1) < .03); hole = box(0, .372, .452, .600, -2.397, -2.368) & of(GLOSS_BLACK, MATTE_BLACK) & ~sensor; e.drop |= hole
    shade(12); new.grid(np.array([[[x, y, -2.310 + .06 * x * x] for y in (.43, .62)] for x in np.linspace(0, .39, 4)]), MATTE_BLACK, OUT); shade(255)
    middle = e.at(lambda x, y: -2.372 + .06 * np.asarray(x) ** 2 + 0 * np.asarray(y), OUT)
    e.diamonds(middle, (0, .366), (.448, .598), .0215, .0021, OUT, lambda x, y: np.hypot(x - .31, y - .56) > .024, GLOSS_BLACK, 255, .62)
    side = box(.49, .87, .39, .61, -2.40, -2.05) & of(MATTE_BLACK, GLOSS_BLACK); q = e.Q[side]; print("side intake", int(side.sum()))
    back = side & of(MATTE_BLACK); e.recolour(back, MATTE_BLACK, 25)
    v = corners(back); v = v[np.abs(v[:, 0]) > .5]; X = np.abs(v[:, 0])
    duct = e.at(lambda x, y: -2.340 + .55 * (np.asarray(x) - .56) + .55 * np.maximum(np.asarray(x) - .70, 0) ** 2 * 4 + 0 * np.asarray(y), OUT)
    for y in ((.402, .474), (.546, .594)):
        e.diamonds(duct, (.505, .856), y, .0215, .0021, OUT, lambda x, y: (x + .9 * (.47 - y) > .505) & (x < .850) & (y > .414 + .9 * np.maximum(x - .805, 0)) & (y < .590 - .9 * np.maximum(x - .825, 0)), GLOSS_BLACK, 255, .62)
    e.drop |= box(.388, .482, .450, .652, -2.40, -2.325) & of(MATTE_BLACK)                                   # uprights: gloss black, over the edge of the bumper
    prof = np.array([(.457, -2.366), (.468, -2.378), (.50, -2.384), (.55, -2.387), (.60, -2.384), (.625, -2.372), (.640, -2.356), (.650, -2.336)]); x = np.linspace(.392, .479, 7)
    new.grid(np.stack([[[a, y, z + .10 * (a - .43) + (.004 if a in (x[0], x[-1]) else 0)] for y, z in prof] for a in x]), GLOSS_BLACK, OUT)
    badge = box(0, .035, 1.125, 1.165, -2.17, -2.06); p = corners(badge & of(CHROME)); A = np.c_[np.ones(len(p)), p[:, 1] - 1.145]; b, *_ = np.linalg.lstsq(A, p[:, 2], rcond=None)
    e.drop |= badge & of(CHROME, MATTE_BLACK); up = np.array([0, .9, -.45]); up /= np.linalg.norm(up); lift = lambda x, y, h: np.stack(np.broadcast_arrays(x, y, b[0] + b[1] * (np.asarray(y) - 1.145)), -1) + up * h
    a = np.linspace(0, 2 * np.pi, many(17, 49)); q = np.linspace(1, .001, 4)[:, None]; new.grid(lift(.0310 * q * np.cos(a), 1.145 + .0135 * q * np.sin(a), .0016), GLOSS_BLACK, up, (1,))
    new.rod(lift(.0310 * np.cos(a[:-1]), 1.145 + .0135 * np.sin(a[:-1]), .0018), .0016, CHROME, up, many(5, 8), (1,), closed=True)
    for t in np.radians((90, 210, 330)): new.rod(lift(np.linspace(0, .0290, 4) * np.cos(t), 1.145 + np.linspace(0, .0126, 4) * np.sin(t), .0020), .0013, CHROME, up, many(5, 7), (1,))

    # ------------------------------------------------ tail lamps
    old = box(.57, .85, .67, .79, 2.0, 2.15) & of(TAIL, CHROME); p = corners(old & of(TAIL)); X = np.abs(p[:, 0]); bins = np.linspace(.585, .835, 11); Z = np.array([p[np.abs(X - b) < .016, 2].max(initial=0) for b in bins])
    ok = Z > 2; co = np.polyfit(bins[ok] - .7, Z[ok], 3); e.drop |= old | box(.583, .838, .680, .780, 1.98, 2.15) & of(GLOSS_BLACK)
    at = e.at(lambda x, y: np.polyval(co, np.asarray(x) - .7) + 0 * np.asarray(y), BACK); c = np.array([.7090, .7300]); L = lambda d, n=many(4, 14): box_line(.5815 + d, .8390 - d, .6785 + d, .7815 - d, (max(.010 - d, .003), max(.030 - d, .006)), n)
    S = lambda d, n=many(4, 14): box_line(.6130 - d, .8020 + d, .7150 - d, .7455 + d, (.0100 + d, .0100 + d), n)

    def fill(line, up, tag, deep=0.):
        q = np.linspace(1, .001, many(3, 7))[:, None]; l = np.vstack([line, line[:1]]); m = line.mean(0); half = np.array([np.ptp(line[:, 0]) - np.ptp(line[:, 1]), 0]) / 2   # shrink to the middle line, not to a point
        spine = np.c_[np.clip(l[:, 0], m[0] - half[0], m[0] + half[0]), np.full(len(l), m[1])]; new.grid(at(spine[:, 0] + (l[:, 0] - spine[:, 0]) * q, spine[:, 1] + (l[:, 1] - spine[:, 1]) * q, up - deep * (1 - q ** 2)), tag, BACK)

    def band(a, b, up, tag): new.grid(np.stack([at(l[:, 0], l[:, 1], up) for l in (np.vstack([a, a[:1]]), np.vstack([b, b[:1]]))]), tag, BACK)
    shade(100); e.wall(L(0), at, .001, -.034, GLOSS_BLACK, BACK, .985); shade(255); e.rim(L(.0005), at, .001, .0026, GLOSS_BLACK, BACK)
    shade(95); band(L(.002), S(.004), -.024, RED_LENS); shade(255)                                          # dark red floor
    for d, r in ((.0120, .0040),): e.rim(L(d), at, -.012, r, TAIL, BACK); e.rim(L(d + .0065), at, -.017, .0011, METAL, BACK)
    e.rim(S(.0075), at, -.012, .0032, TAIL, BACK); e.rim(S(.0020), at, -.007, .0020, CHROME, BACK)
    for y in (.7630, .6970):                                                                                # brake lamp: a row of cells above and below the bar
        for x in np.linspace(.614, .800, many(7, 19)):
            h = .0040; u = many(.0110, .0036); new.grid(at(np.array([x - u, x - u * .5, x + u * .5, x + u])[:, None], y + np.array([[-h, -h * .4, h * .4, h]]), np.array([[-.022] * 4, [-.022, -.017, -.017, -.022], [-.022, -.017, -.017, -.022], [-.022] * 4])), BRAKE, BACK)
    e.wall(S(0), at, -.006, -.024, CHROME, BACK, .985); shade(130); fill(S(0), -.023, CHROME, .002); shade(255)
    for y0, y1, tag in ((.7315, .7435, CREAM), (.7170, .7285, HEADLAMP)):                                    # indicator above, reversing lamp below
        x = np.linspace(.6190, .7960, many(7, 61)); h = np.array([0, .25, .5, .75, 1])[None]; wave = 0 if lite else .0010 * np.abs(np.sin(np.arange(len(x)) * np.pi / 2))[:, None]
        new.grid(at(x[:, None], y0 + (y1 - y0) * h, -.018 + .0060 * np.sin(np.pi * h) + wave), tag, BACK)
    if not lite: fill(L(.001), -.001, CLEAR, -.003)

    # ------------------------------------------------ third brake lamp, reflectors, side strips
    top = box(0, .30, 1.74, 1.82, 1.93, 2.05) & of(TAIL); p = corners(top); A = np.c_[np.ones(len(p)), p[:, 1] - 1.78, p[:, 0] ** 2]; h, *_ = np.linalg.lstsq(A, p[:, 2], rcond=None); e.recolour(top, RED_LENS, 120)
    f = e.at(lambda x, y: h[0] + h[1] * (np.asarray(y) - 1.78) + h[2] * np.asarray(x) ** 2, BACK); X = np.linspace(-.212, .212, many(9, 33))
    for a, b in zip(X, X[1:]):
        w = np.array([a + .0008, a + .0028, b - .0028, b - .0008])[:, None]; new.grid(f(w, np.array([[1.7720, 1.7745, 1.7865, 1.7890]]), .0015 + .0035 * np.array([[0, 0, 0, 0], [0, 1, 1, 0], [0, 1, 1, 0], [0, 0, 0, 0]])), TAIL, BACK, (1,))
    ref = box(.56, .81, .56, .61, 2.10, 2.25) & of(TAIL); p = corners(ref); X = np.abs(p[:, 0]); e.recolour(ref, RED_LENS); co2 = np.polyfit(X - .68, p[:, 2], 3); f = e.at(lambda x, y: np.polyval(co2, np.asarray(x) - .68) + 0 * np.asarray(y), BACK)
    e.rim(box_line(.5730, .7885, .5695, .5970, (.005, .005), many(4, 10)), f, .001, .0018, GLOSS_BLACK, BACK)
    for x in () if lite else np.arange(.580, .784, .0062): new.rod(f(np.full(3, x), np.linspace(.5735, .5930, 3), .0012), .0011, RED_LENS, BACK, 6)
    e.recolour(box(.84, .91, .94, 1.0, 1.60, 2.0) & of(TAIL, CHROME), MATTE_BLACK); e.recolour(box(.84, .91, .94, 1.0, -2.05, -1.65) & of(AMBER, CHROME), MATTE_BLACK)
    e.recolour(box(.41, .50, .46, .64, 2.17, 2.23) & of(MATTE_BLACK), GLOSS_BLACK)

    # ------------------------------------------------ badges and plate
    e.drop |= box(.58, .80, .94, .99, 2.05, 2.13) & of(CHROME)
    e.drop |= box(.18, .36, .70, .79, 2.22, 2.33) & (e.c[:, 0] < 0) & (of(CHROME) | of(GLOSS_BLACK) & (e.Q[:, :, 1].max(1) < .766))      # tool left hanging under the spare wheel
    body = (e.z > 2.0) & (e.z < 2.13); skin = e.skin(body, .59, .78, .90, 1.02, 2); b2 = e.at(skin, BACK); word = lambda x, y: b2(np.abs(x), .965 + np.asarray(y), .0022) * [np.sign(x), 1, 1]
    e.write("G 63", word, .0215, .0235, .0085, .0030, CHROME, BACK, .670); e.write("AMG", word, .0290, .0235, .0085, .0030, CHROME, BACK, -.700)
    e.drop |= box(0, .16, .45, .63, 2.12, 2.15) & of(CREAM)
    e.plate(.5410, 2.1340, 0., .02, .1580, .0600, "AMG G63", BACK, size=(.0262, .0560, .0135))


for name in names: finish(name, build, ORANGE)

#!/usr/bin/env python3
"""Finish the ends of the Continental GT Speed.

Deep twin headlamps with a projector tube and crystal LEDs, diamond grille
and intakes, the winged B front and rear, LED tail lamps with their own amber
indicator band, plates and oval exhausts. The light model for other cars is
made from the full one.

  python3 tools/finish-bentley.py models/bentley-continental-gt-lite.car models/bentley-continental-gt.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cabin_parts import flying_b  # noqa: E402
from car_ends import (AMBER, BACK, CHROME, CLEAR, CREAM, GLASS, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL,  # noqa: E402
                      ellipse, finish, smooth, tidy)


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade
    front, rear = e.z < -1.5, e.z > 1.5; many = lambda a, b: a if lite else b

    # ------------------------------------------------ what goes, what is repainted
    e.drop |= (box(.44, .70, .53, .78, -2.33, -1.95) | box(.685, .86, .61, .79, -2.12, -1.86)) & ~of(PAINT)            # headlamps
    e.drop |= box(0, .40, .475, .79, -2.42, -2.10) & ~of(PAINT)                                                       # grille
    e.drop |= (box(0, .635, .215, .432, -2.40, -2.12) | box(.60, .86, .27, .432, -2.22, -2.02)) & ~of(PAINT)           # intakes
    e.drop |= box(.47, .86, .70, .91, 1.98, 2.31) & ~of(PAINT)                                                        # tail lamps
    e.drop |= box(.44, .74, .28, .405, 2.08, 2.34) & ~of(PAINT)                                                       # exhausts
    e.recolour(box(0, .11, .795, .825, -2.30, -2.2) & ~of(PAINT), PAINT); e.recolour(box(0, .11, .862, .915, 2.28, 2.33) & ~of(PAINT), PAINT)  # blank badge patches
    e.recolour(box(.78, 1., .39, .49, 1.68, 2.15) & of(TAIL), CHROME)                                                 # bright blades on the bumper corners
    e.recolour(box(0, .75, .92, 1.13, 1.60, 2.16) & ~of(PAINT, GLASS), GLOSS_BLACK, 70)                               # scraps under the rear glass

    # ------------------------------------------------ headlamps
    def lamp(cx, cy, reach, window, tube, back, crystals, arc, r, lit, eye):
        near = front & box(*window, -2.4, -1.7); line = smooth(tidy(e.opening(near, cx, cy, reach, 96), 3), many(24, 96)); c = line.mean(0); R = np.hypot(*(line - c).T).mean()
        at = e.at(e.skin(near, window[0], window[1], window[2], window[3], 2), OUT); q = lambda f: c + (line - c) * f
        shade(120); e.wall(q(1.03), at, -.004, -.016, GLOSS_BLACK, OUT, .97); shade(255)
        e.rim(q(.955), at, -.0035, .0046, CHROME, OUT); e.wall(q(.95), at, -.004, -.026, CHROME, OUT, .93)
        e.dish(q(.885), c, at, .012, CHROME, OUT, start=.026)                                                          # bright bowl
        t = c + np.array([0, tube * .16]); ring = lambda f: ellipse(*t, tube * f, tube * f, many(20, 72))
        e.wall(ring(1.), at, -.040, -.010, METAL, OUT, 1.0); e.rim(ring(.965), at, -.0095, .0036, METAL, OUT)          # the tube round the main lamp
        e.wall(ring(.94), at, -.0095, -back, CHROME, OUT, .82)
        for i in range(many(1, 5)): e.rim(ring(.915 - .022 * i), at, -.016 - (back - .018) * i / 5, .0011, METAL, OUT)
        if lit:                                                                                                       # projector lens
            shade(90); e.dish(ring(.80), t, at, .001, GLOSS_BLACK, OUT, 3, back - .001); shade(255)
            e.rim(ellipse(*t, tube * .74, tube * .74, many(16, 48)), at, -back + .004, .0030, CHROME, OUT)
            e.dome(*t, tube * .70, tube * .70, at, -back + .001, .014, HEADLAMP, OUT, many(13, 41))
        else:                                                                                                         # the indicator, clear until it flashes
            e.dome(*t, tube * .78, tube * .78, at, -back + .001, .008, CREAM, OUT, many(13, 41))
            for f in (() if lite else (.22, .36, .50, .64)): e.rim(ellipse(*t, tube * f, tube * f, 40), at, -back + .009 - .008 * (1 - np.sqrt(1 - (f / .78) ** 2)), .0009, METAL, OUT)
        for a in np.radians(np.linspace(*arc, crystals))[::many(2, 1)]:                                               # crystal LEDs round it
            d = np.array([np.cos(a), np.sin(a)]); p = c + d * R * eye; w = np.array([-d[1], d[0]])
            s = np.linspace(0, 2 * np.pi, many(7, 17)); h = np.linspace(np.pi / 2, .02, many(2, 5))[:, None]; u, v = r * np.sin(h) * np.cos(s), r * 1.45 * np.sin(h) * np.sin(s)
            new.grid(at(p[0] + w[0] * u + d[0] * v, p[1] + w[1] * u + d[1] * v, -.0215 + .0095 * np.cos(h)), CHROME, OUT)
            u, v = r * .72 * np.sin(h) * np.cos(s), r * .80 * np.sin(h) * np.sin(s) - r * .20
            new.grid(at(p[0] + w[0] * u + d[0] * v, p[1] + w[1] * u + d[1] * v, -.0160 + .0075 * np.cos(h)), HEADLAMP if not lit else METAL, OUT)
        if not lite: e.dish(q(.95), c, at, -.007, CLEAR, OUT, 8, .004)
        return line, e.fit
    a = lamp(.572, .656, .16, (.42, .70, .52, .80), .0500, .050, 9, (200, 382), .0098, True, .765)
    b = lamp(.773, .697, .12, (.68, .87, .60, .80), .0330, .034, 16, (-90, 250), .0066, False, .755)

    # ------------------------------------------------ grille
    free = e.openings(front & box(0, .46, .44, .86, -2.45, -2.0)); gz = lambda x, y: -(2.330 + (.71 - np.asarray(y)) * .20 - .15 * np.asarray(x) ** 2)
    g = e.at(gz, OUT); line = e.opening(front & box(0, .46, .44, .86, -2.45, -2.0), .16, .63, .30, 140); line = line[line[:, 0] > .004]
    inside = lambda x, y: free(x, y) & (np.asarray(x) > .008)
    shade(40); new.grid(g(np.linspace(0, .372, 7)[:, None], np.array([[.47, .748]]), -.022), MATTE_BLACK, OUT); shade(255)
    e.diamonds(g, (0, .40), (.47, .79), .0172, .00135, OUT, inside, METAL, 150, .86)
    edge = e.opening(front & box(0, .46, .44, .86, -2.45, -2.0), .16, .63, .30, 200); keep = edge[:, 0] > .003; edge = np.roll(edge[keep], -int(np.flatnonzero(np.diff(keep.astype(int)) == 1)[0] + 1) if (~keep).any() and keep[0] and keep[-1] else 0, 0)
    m = np.array([.16, .63]); lip = m + (edge - m) * .985; lip[:, 0] = np.where(edge[:, 0] < .02, 0, lip[:, 0])
    ang = np.arctan2(lip[:, 1] - .63, lip[:, 0]); lip = lip[np.argsort(ang)]; lip = np.vstack([[0, lip[0, 1]], lip, [0, lip[-1, 1]]])
    lip = np.c_[np.interp(np.linspace(0, 1, many(24, 90)), np.linspace(0, 1, len(lip)), lip[:, 0]), np.interp(np.linspace(0, 1, many(24, 90)), np.linspace(0, 1, len(lip)), lip[:, 1])]
    new.rod(g(lip[:, 0], lip[:, 1], .006), .0068, CHROME, OUT, many(6, 12))
    h = np.linspace(lip[0, 1], lip[-1, 1], 9); new.rod(g(np.zeros(9), h, .006), .0050, CHROME, OUT, many(6, 10), (1,))

    # ------------------------------------------------ intakes in the bumper
    low = e.at(lambda x, y: -(2.372 - .455 * np.asarray(x) ** 2 + (.31 - np.asarray(y)) * -.05), OUT); side = e.at(lambda x, y: -(2.182 + (np.asarray(y) - .36) * .32 - .60 * (np.asarray(x) - .64)), OUT)
    free = e.openings(front & box(0, .90, .17, .50, -2.45, -1.8)); shade(35)
    new.grid(low(np.linspace(0, .615, 9)[:, None], np.array([[.215, .345]]), -.026), MATTE_BLACK, OUT); new.grid(low(np.linspace(.36, .615, 5)[:, None], np.array([[.34, .43]]), -.026), MATTE_BLACK, OUT)
    new.grid(side(np.linspace(.625, .86, 4)[:, None], np.array([[.255, .43]]), -.024), MATTE_BLACK, OUT); shade(255)
    e.diamonds(low, (0, .612), (.215, .432), .0205, .0015, OUT, free, METAL, 110, .7); e.diamonds(side, (.625, .855), (.255, .432), .0205, .0015, OUT, free, METAL, 110, .7)
    e.plate(.408, -2.3925, .02, .10, .245, .052, "VYRO GT", OUT)

    # ------------------------------------------------ tail lamps
    near = rear & box(.44, .90, .66, .95, 1.85, 2.4); line = smooth(tidy(e.opening(near, .665, .803, .24, 160), 9), many(28, 120)); c = np.array([(line[:, 0].min() + line[:, 0].max()) / 2, (line[:, 1].min() + line[:, 1].max()) / 2])
    at = e.at(e.skin(near, .46, .87, .68, .93, 3), BACK); q = lambda f: c + (line - c) * f; hx, hy = np.ptp(line[:, 0]) / 2, np.ptp(line[:, 1]) / 2; fit = e.fit
    shade(110); e.wall(q(1.02), at, -.003, -.014, GLOSS_BLACK, BACK, .985); shade(255)
    e.rim(q(.968), at, -.0005, .0048, CHROME, BACK); e.wall(q(.95), at, -.002, -.015, CHROME, BACK, .985)
    shade(150); e.dish(q(.935), c, at, .010, RED_LENS, BACK, start=.013); shade(255)
    free = lambda x, y, f=.90: (lambda d: d <= f)(np.hypot(np.asarray(x) - c[0], np.asarray(y) - c[1]) / np.interp(np.arctan2(np.asarray(y) - c[1], np.asarray(x) - c[0]), *(lambda t, r: (np.r_[t[-1] - 2 * np.pi, t, t[0] + 2 * np.pi], np.r_[r[-1], r, r[0]]))(*(lambda t, r: (t[np.argsort(t)], r[np.argsort(t)]))(np.arctan2(*(line - c).T[::-1]), np.hypot(*(line - c).T)))))
    # the big lower ellipse: a bright outer hoop, rows of LEDs within
    o = c + [0, -.30 * hy]; E = lambda f, n=72: ellipse(*o, hx * .84 * f, hy * .50 * f, many(20, n))
    shade(120); e.dish(E(1.), o, at, .004, RED_LENS, BACK, 4, .010); shade(255); e.rim(E(.97), at, -.0050, .0052, TAIL, BACK, .8)
    n = many(6, 15)
    for i, f in enumerate((.66, .32)):
        k = max(4, int(n * (1.9 if i == 0 else .95)))
        for a_ in np.linspace(0, 2 * np.pi, k, endpoint=False): e.dome(o[0] + hx * .84 * f * np.cos(a_), o[1] + hy * .50 * f * np.sin(a_), .0052, .0040, at, -.0085, .0050, TAIL, BACK, many(6, 11))
    # the upper crescent: amber cells for the indicator, a red hoop over them
    lens = lambda u, v: (c[0] + hx * u, c[1] + hy * (v - .10 * u * u))
    U = np.linspace(-.57, .57, many(6, 14))
    for a_, b_ in zip(U[:-1], U[1:]):
        g_ = np.array([[a_ + .012], [a_ + .030], [b_ - .030], [b_ - .012]]); v = np.array([[.36, .39, .54, .57]]); x, y = lens(g_, v); up = np.array([[0, 0, 0, 0], [0, 1, 1, 0], [0, 1, 1, 0], [0, 0, 0, 0]]) * .0042
        if free(x, y).all(): new.grid(at(x, y, -.0085 + up), AMBER, BACK)
    u = np.linspace(-.86, .86, many(9, 33)); x, y = lens(u, np.full(len(u), .31)); s = free(x, y, .93); new.rod(at(x[s], y[s], -.0062), .0022, CHROME, BACK, many(5, 8))
    x, y = lens(u, np.full(len(u), .74)); s = free(x, y, .90); new.rod(at(x[s], y[s], -.0060), .0058, TAIL, BACK, many(5, 10), flat=.7)
    for v in () if lite else (.64, .845):
        x, y = lens(u, np.full(len(u), v)); s = free(x, y, .90); new.rod(at(x[s], y[s], -.0085), .0010, ORANGE, BACK, 5)
    if not lite: e.dish(q(.95), c, at, -.004, CLEAR, BACK, 8, .0005)

    # ------------------------------------------------ badges, plate, valance
    for cy, z0, slope, span, way in ((.8060, -2.2790, 1.75, .125, OUT), (.8900, 2.3080, -.39, .165, BACK)):
        up = np.array([0, 1, slope]) / np.hypot(1, slope); right = np.array([-1. if way is OUT else 1., 0, 0]); R = np.stack([right, up, np.cross(right, up)], 1)
        metal, disc, _ = flying_b(span); e.solid(metal, (0, cy, z0), R, CHROME); e.solid(disc[:2], (0, cy, z0), R, GLOSS_BLACK)
        f = lambda x, y: (np.array([0, cy, z0]) + (np.stack(np.broadcast_arrays(x, y, np.full(np.shape(x), .0024 * span / .08)), -1)) @ R.T)
        w = .0036 * span / .08
        for l in ([(-.8, -1), (-.8, 1), (.4, 1), (.8, .65), (.8, .4), (.4, .06), (-.8, .06)], [(.4, .06), (.95, -.3), (.95, -.7), (.5, -1), (-.8, -1)]):
            l = np.array(l) * w; new.rod(f(l[:, 0], l[:, 1]), .00055 * span / .08, CREAM, way, many(4, 8), (1,))
    e.plate(.6120, 2.3270, -.26, .10, .245, .052, "VYRO GT", BACK)
    low = e.at(lambda x, y: 2.3455 - .27 * np.asarray(x) ** 2 + (np.asarray(y) - .355) * .8, BACK); x = np.linspace(0, .405, many(6, 18)); shade(255)
    new.rod(low(x, np.full(len(x), .352), .004), .0085, CHROME, BACK, many(6, 12), flat=.55)
    pipe = e.at(lambda x, y: 2.262 - .46 * (np.asarray(x) - .585) + (np.asarray(y) - .355) * .35, BACK); o = np.array([.585, .352]); E = lambda f: ellipse(*o, .1080 * f, .0345 * f + .0, many(24, 96), 2.3)
    shade(45); e.dish(E(1.18), o, pipe, .002, MATTE_BLACK, BACK, 3, .055); shade(255)
    e.wall(E(1.), pipe, .010, -.055, CHROME, BACK, 1.0); e.rim(E(.985), pipe, .010, .0044, CHROME, BACK); e.wall(E(.955), pipe, .010, -.045, METAL, BACK, .97)
    shade(25); e.dish(E(.93), o, pipe, .001, MATTE_BLACK, BACK, 3, .044); shade(255); new.rod(pipe(np.linspace(o[0] - .10, o[0] + .10, 5), np.full(5, o[1]), -.030), .0032, METAL, BACK, many(5, 8))
    print("  lamps", np.ptp(a[0], 0).round(3), a[1], np.ptp(b[0], 0).round(3), b[1], "tail", c.round(3), (2 * hx).round(3), (2 * hy).round(3), fit)


for name in names:
    finish(name, build, ORANGE, (.78, .30, 1.12, -1.15, 1.6))

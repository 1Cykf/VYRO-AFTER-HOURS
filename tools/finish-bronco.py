#!/usr/bin/env python3
"""Finish the ends of the Ford Bronco.

Rebuilds the headlamps (light ring, tiled reflectors, and the white bar that the
indicator takes over), makes the side markers amber and puts lamps in the front
bumper; at the back, tail lamps in layers with an amber strip of their own for
the indicator, clear reversing lamps, a horse badge and a proper plate. The
light model is made from the full one.

  python3 tools/finish-bronco.py models/ford-bronco-lite.car models/ford-bronco.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import (AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL,  # noqa: E402
                      LETTERS, ellipse, finish)

LETTERS.setdefault('C', [[(1, .8), (.8, 1), (.2, 1), (0, .8), (0, .2), (.2, 0), (.8, 0), (1, .2)]])
LETTERS.setdefault('B', [[(0, 0), (0, 1), (.7, 1), (.95, .85), (.95, .65), (.7, .52), (0, .52)], [(.7, .52), (1, .36), (1, .15), (.75, 0), (0, 0)]])


def even(p, n):
    p = np.vstack([p, p[:1]]); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; s = np.linspace(0, d[-1], n, endpoint=False)
    return np.c_[np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])]


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b

    def pad(at, x, y, up, high, tag, way, edge=.25, n=4):
        """A small raised tile with bevelled sides."""
        (x0, x1), (y0, y1) = x, y; u = np.array([0, edge, 1 - edge, 1]); h = np.array([0, 1, 1, 0.])
        new.grid(at((x0 + (x1 - x0) * u)[:, None], (y0 + (y1 - y0) * u)[None], up + high * h[:, None] * h[None]), tag, way)

    # ------------------------------------------------ headlamps
    C = (.6680, 1.0280); r = np.hypot(e.X - C[0], e.y - C[1]); lamp = (e.z < -1.94) & (e.z > -2.13); bar = box(.41, .775, 1.0, 1.057, -2.13, -1.98)
    at = e.at(lambda x, y: -2.0535 + .150 * (np.asarray(x) - C[0]) + 0 * np.asarray(y), OUT); o = lambda R, n=112: ellipse(*C, R, R, many(24, n))
    e.drop |= lamp & (r < .112) & of(HEADLAMP) | bar & of(HEADLAMP) | lamp & (r < .0885) & of(GLOSS_BLACK, MATTE_BLACK) & ~(bar & (e.z < -2.045)) & (e.z < -1.985)
    shade(110); e.wall(o(.0900), at, .004, -.046, GLOSS_BLACK, OUT, .93); shade(60); e.dish(o(.0850), C, at, .003, GLOSS_BLACK, OUT, 5, .044); shade(255)
    t = np.linspace(0, 2 * np.pi, many(25, 113)); prof = [(.0905, .002), (.0925, .0070), (.0970, .0090), (.1015, .0070), (.1035, .002)]            # the light ring: a rounded tube of light
    new.grid(np.stack([at(C[0] + R * np.cos(t), C[1] + R * np.sin(t), h) for R, h in prof]), HEADLAMP, OUT)
    e.rim(o(.0895), at, .003, .0016, CHROME, OUT); e.rim(o(.1048), at, .002, .0018, GLOSS_BLACK, OUT)
    # above: one wide reflector, split by a lamp in the middle; below: rows of small tilted mirrors
    for (y0, y1, rows), cols in (((1.0580, 1.0980, 2), 5), ((.9560, .9990, 3), 6)):
        Y = np.linspace(y0, y1, rows + 1)
        for j, (ya, yb) in enumerate(zip(Y, Y[1:])):
            half = np.sqrt(.0835 ** 2 - max(abs(ya - C[1]), abs(yb - C[1])) ** 2); X = np.linspace(C[0] - half, C[0] + half, cols + 1)      # each row reaches the ring
            for i, (xa, xb) in enumerate(zip(X, X[1:])):
                mid = i in ((2,) if cols == 5 else (2, 3)); g = .0009
                pad(at, (xa + g, xb - g), (ya + g, yb - g), -.036 + .006 * abs(i + .5 - cols / 2) / cols * 2, .0055 + .002 * ((i + j) % 2), CHROME, OUT, .22)
                if mid: e.dome((xa + xb) / 2, (ya + yb) / 2, (xb - xa) * .34, (yb - ya) * .34, at, -.031, .0055, HEADLAMP, OUT, many(9, 25))
        for y in (y0 - .003, y1 + .003):
            w = min(.066, np.sqrt(.080 ** 2 - (y - C[1]) ** 2)); new.rod(at(np.linspace(C[0] - w, C[0] + w, 9), y, -.028), .0016, METAL, OUT, many(5, 8))
    # the bar: white while driving, amber while indicating
    x0, x1, yc, h = .4300, .7060, 1.0290, .0118; L = e.at(lambda x, y: np.interp(np.asarray(x), [.43, .50, .60, .70, .77], [-2.1140, -2.1080, -2.0920, -2.0680, -2.0500]) + 0 * np.asarray(y), OUT)
    X = np.linspace(x0, x1, many(6, 25)); v = np.linspace(-1, 1, many(3, 7)); new.grid(L(X[:, None], yc + h * v[None], .0030 + .0050 * np.sqrt(np.maximum(1 - (v * .97) ** 2, 0))[None]), CREAM, OUT)
    f = even(np.array([(x0 - .0015, yc - h - .001), (x1 + .0015, yc - h - .001), (x1 + .0015, yc + h + .001), (x0 - .0015, yc + h + .001)]), many(24, 96)); e.rim(f, L, .0025, .0015, CHROME, OUT)
    if not lite: e.dish(o(.0895), C, at, -.006, CLEAR, OUT, 9, .002)
    marker = (e.X > .80) & (e.z < -1.9) & of(RED_LENS); print("side marker", int(marker.sum())); e.recolour(marker, AMBER)

    # ------------------------------------------------ front bumper: three square lamps in each opening, dark parts behind
    P = e.at(lambda x, y: -2.030 + .32 * (np.asarray(x) - .60) + 0 * np.asarray(y), OUT)
    shade(35); new.grid(P(np.array([.588, .67, .75, .866])[:, None], np.array([[.625, .755]]) + np.array([[0, 0], [.008, 0], [.018, 0], [.024, 0]]), -.050), MATTE_BLACK, OUT); shade(255)
    for cx in (.632, .700, .768):
        q = lambda s, n=48: ellipse(cx, .7080, .0285 * s, .0270 * s, many(16, n), 7.); c = (cx, .7080)
        e.wall(q(1.), P, .004, -.046, GLOSS_BLACK, OUT, 1.02); e.rim(q(1.), P, .004, .0026, GLOSS_BLACK, OUT); shade(120); e.dish(q(.96), c, P, .012, CHROME, OUT, 6, .004); shade(255)
        new.rod(P(np.linspace(cx - .025, cx + .025, 3), .7080, -.002), .0016, GLOSS_BLACK, OUT, many(5, 8))
        for s in (1, -1): e.dome(cx, .7080 + s * .0130, .0125, .0085, P, -.011, .0060, HEADLAMP, OUT, many(9, 25))
        if not lite: e.dish(q(.96), c, P, -.0015, CLEAR, OUT, 4, -.002)
    e.recolour(box(.30, .40, .82, 1.08, -2.07, -2.03) & of(METAL), MATTE_BLACK, 25)                        # a support that shone through the grille
    e.recolour(box(0, .23, .62, .73, -1.98, -1.90) & of(CHROME, METAL), MATTE_BLACK, 45)
    low = box(.46, .77, .26, .56, -1.52, 1.15) & of(PAINT) | box(.46, .62, .38, .83, -1.60, .30) & of(PAINT); print("painted suspension", int(low.sum())); e.recolour(low, MATTE_BLACK, 120)

    e.recolour(box(0, .93, .52, .81, -2.25, -1.85) & of(CHROME, METAL), MATTE_BLACK, 110)                   # white bolts on the black bumper
    seats = box(0, .72, .75, 1.86, .20, 1.70) & of(CHROME); print("bright trim on the seats", int(seats.sum())); e.recolour(seats, MATTE_BLACK, 120)

    # ------------------------------------------------ tail lamps
    lens = box(.690, .812, .90, 1.24, 1.795, 1.845); e.drop |= lens & of(TAIL, CHROME, CREAM); e.drop |= lens & of(GLOSS_BLACK) & (e.X > .705) & (e.X < .798) & (e.y > .935) & (e.y < 1.205)
    e.recolour((e.X > .812) & (e.z > 1.7) & (e.y > .9) & (e.y < 1.25) & of(TAIL), RED_LENS)
    at = e.at(lambda x, y: 1.8390 - .205 * (np.asarray(x) - .700) + 0 * np.asarray(y), BACK); m = np.array([.7525, 1.0700])

    def outline(d, n=None):
        p = np.array([(.6975, 1.2110), (.7035, 1.2175), (.7985, 1.2160), (.8075, 1.2070), (.8075, .9700), (.7960, .9450), (.7780, .9290), (.7600, .9225), (.7035, .9215), (.6975, .9280)]); s = (np.ptp(p, axis=0) / 2 - d) / (np.ptp(p, axis=0) / 2)
        return even(m + (p - m) * s, n or many(28, 120))

    shade(80); e.wall(outline(0), at, .001, -.036, GLOSS_BLACK, BACK, .99); q = np.linspace(1, .001, 3)[:, None]; l = np.vstack([outline(0), outline(0)[:1]])
    shade(85); new.grid(at(m[0] + (l[:, 0] - m[0]) * q, m[1] + (l[:, 1] - m[1]) * q, -.0300), RED_LENS, BACK); shade(255)                          # dark red floor
    e.rim(outline(.0005), at, .001, .0024, GLOSS_BLACK, BACK); e.rim(outline(.0085), at, -.0090, .0046, TAIL, BACK); e.rim(outline(.0150), at, -.0150, .0011, METAL, BACK)
    for a, b in ((.7150, .7290), (.7760, .7915)):                                                          # brake lamp: columns of ribbed cells either side
        Y = np.linspace(.9520, 1.1960, many(9, 23))
        for ya, yb in zip(Y, Y[1:]):
            if a > .75 and (ya < 1.0840 and yb > 1.0620 or yb < .9680): continue
            pad(at, (a, b), (ya + .0009, yb - .0009), -.0240, .0070, TAIL, BACK, .3)      # TAIL is dim until the brakes go on; BRAKE always glows
    core = even(np.array([(.7315, 1.1960), (.7735, 1.1960), (.7735, .9680), (.7655, .9520), (.7315, .9520)]), many(20, 72)); c = np.array([.7525, 1.0740]); l = np.vstack([core, core[:1]])
    shade(45); new.grid(at(c[0] + (l[:, 0] - c[0]) * q, c[1] + (l[:, 1] - c[1]) * q, -.0200), GLOSS_BLACK, BACK); shade(255); e.rim(core, at, -.0150, .0014, GLOSS_BLACK, BACK)
    for ya, yb in ((1.1560, 1.1920), (.9560, .9890)):                                                      # reversing lamps, top and bottom
        for i in range(2): pad(at, (.7345 + i * .0185, .7525 + i * .0185), (ya, yb), -.0180, .0060, HEADLAMP, BACK, .2)
        e.rim(even(np.array([(.7335, ya - .001), (.7720, ya - .001), (.7720, yb + .001), (.7335, yb + .001)]), many(16, 48)), at, -.0140, .0011, CHROME, BACK)
    Y = np.linspace(.9950, 1.1500, many(8, 20))                                                            # indicator: its own amber strip up the middle
    for ya, yb in zip(Y, Y[1:]): pad(at, (.7390, .7660), (ya + .0006, yb - .0006), -.0160, .0075, CREAM, BACK, .25)
    for x in (.7365, .7685): new.rod(at(x, np.linspace(.9940, 1.1510, 5), -.0110), .0014, CHROME, BACK, many(5, 8))
    pad(at, (.7730, .8010), (1.0650, 1.0810), -.0160, .0090, CHROME, BACK, .15)
    if not lite: new.grid(at(m[0] + (np.vstack([outline(.002), outline(.002)[:1]])[:, 0] - m[0]) * q, m[1] + (np.vstack([outline(.002), outline(.002)[:1]])[:, 1] - m[1]) * q, .0015 * (1 - q ** 2)), CLEAR, BACK)

    # ------------------------------------------------ badge and plate, each on one side only
    square = box(.455, .605, 1.0, 1.17, 1.825, 1.85) & of(GLOSS_BLACK) & (e.c[:, 0] > 0); e.drop |= square; print("black square", int(square.sum()))
    g = e.at(lambda x, y: 1.8395 - .06 * (np.asarray(x) - .45) + 0 * np.asarray(y), BACK); J = lambda p: g(.530 + np.array(p)[:, 0], 1.085 + np.array(p)[:, 1], .002)
    for p, w in (([(-.022, .012), (.000, .004), (.022, -.006)], .0125), ([(-.022, .014), (-.034, .030), (-.040, .040)], .0075), ([(-.040, .040), (-.050, .034), (-.056, .026)], .0050),
                 ([(-.024, .006), (-.040, -.006), (-.034, -.024)], .0042), ([(-.018, .002), (-.026, -.018), (-.014, -.032)], .0042),
                 ([(.022, -.006), (.036, .010), (.050, .020)], .0046), ([(.020, -.010), (.030, -.004), (.046, .004)], .0042), ([(.024, .002), (.030, .022), (.044, .036)], .0034), ([(-.030, .034), (-.020, .030), (-.012, .020)], .0036)):
        new.rod(J(p), w, CHROME, BACK, many(5, 9), (1,), flat=.35)
    top = e.of(CREAM) & (e.X < .3) & (e.y > 1.4) & (e.z > 1.8); q = e.Q[top].reshape(-1, 3); lo, hi = q.min(0), q.max(0); print("third brake lamp", int(top.sum()), lo.round(3), hi.round(3)); e.recolour(top, RED_LENS, 130)
    f = e.at(lambda x, y: np.interp(np.asarray(y), [lo[1], hi[1]], [hi[2], hi[2]]) + 0 * np.asarray(x), BACK); X = np.linspace(-min(hi[0], -lo[0]) + .006, min(hi[0], -lo[0]) - .006, many(7, 17))
    for xa, xb in zip(X, X[1:]): pad(f, (xa + .0008, xb - .0008), (lo[1] + .006, hi[1] - .006), .0005, .0035, TAIL, BACK)
    e.recolour(box(.28, .31, .57, .65, 1.88, 1.96) & of(TAIL), MATTE_BLACK)                               # sliver beside the plate
    e.drop |= box(.43, .57, .81, .90, 1.70, 1.86) & (e.c[:, 0] < 0) & of(12, CHROME)                       # oval badge that had fallen apart
    O = e.at(lambda x, y: 1.8460 + .075 * (np.asarray(x) + .493) + .07 * (np.asarray(y) - .8530), BACK); o = lambda k: ellipse(-.4930, .8530, .0560 * k, .0265 * k, many(20, 72)); mid = len(new.V)
    l = np.vstack([o(1.), o(1.)[:1]]); s = np.linspace(1, .001, 4)[:, None]; new.grid(O(-.4930 + (l[:, 0] + .4930) * s, .8530 + (l[:, 1] - .8530) * s, .0010 + .0030 * (1 - s ** 2)), 12, BACK, (1,))
    new.rod(O(o(.99)[:, 0], o(.99)[:, 1], .0016), .0024, CHROME, BACK, many(5, 9), (1,), closed=True)
    e.write("FORD", lambda x, y: O(x - .4930, .8530 + np.asarray(y), .0042), .0135, .0200, .0062, .0017, CHROME, BACK)
    old = len(new.V); e.plate(.6050, 1.8790, 0., .02, .1500, .0740, "BRONCO", BACK, size=(.0290, .0620, .0130))
    for v in new.V[old:]: v[:, 0] -= int(.507 * e.k)


for name in names: finish(name, build, ORANGE, inside=(.70, .45, 1.80, -.95, 1.60))

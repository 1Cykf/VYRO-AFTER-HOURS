#!/usr/bin/env python3
"""Finish the ends of the TCP Magic RX-7.

Projector headlamps in the lids, bumper lamps with a projector inboard and an
amber indicator outboard, an intercooler and oil coolers in the intakes, three
round tail lamps with LED rings, reflectors with a separate reversing lamp, a
real plate and a big-bore exhaust. The light model is made from the full one.

  python3 tools/finish-rx7.py models/mazda-rx7-tcp-lite.car models/mazda-rx7-tcp.car

The driver compartment had a copy of the old nose, which showed through:
  python3 tools/trim-cockpit-nose.py models/mazda-rx7-tcp-cockpit.bin -1.52 .66
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import (AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL,  # noqa: E402
                      ellipse, finish, smooth)

INTERIOR = 14


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b
    right = e.c[:, 0] > 0; nose, tail = e.z < -1.5, e.z > 1.5

    # ------------------------------------------------ what goes, what is repainted
    e.drop |= box(.43, .74, .36, .50, -2.10, -1.60) & ~of(PAINT)                                          # bumper lamps: empty tubes
    e.drop |= box(.44, .71, .54, .625, -1.92, -1.55) & ~of(PAINT)                                         # headlamps
    e.drop |= box(0, .40, .15, .37, -2.08, -1.55) & of(MATTE_BLACK, METAL)                                # radiator, its fins flickering through it
    e.drop |= box(.47, .70, .19, .35, -1.83, -1.60) & of(MATTE_BLACK, METAL)                              # side ducts
    e.drop |= box(.40, .68, .64, .76, 1.93, 2.03) & of(TAIL, CREAM, AMBER, CHROME)                                # tail lamps: flat discs
    e.drop |= box(.40, .65, .41, .48, 2.03, 2.14) & of(TAIL, CREAM, METAL, CHROME)                        # reflectors
    e.drop |= box(0, .16, .77, .80, 2.05, 2.10) & of(TAIL, CREAM)                                         # third brake lamp
    e.drop |= box(0, .16, .31, .46, 2.126, 2.14) & of(CREAM)                                              # blank plate
    e.drop |= box(0, .045, .66, .73, 2.055, 2.075) & of(CHROME)                                           # half a badge
    e.drop |= right & box(.40, .61, .13, .34, 1.74, 2.10) & of(METAL)                                     # exhaust tip with a cone in it
    e.recolour((nose | tail) & of(INTERIOR), MATTE_BLACK, 150)                                            # canards, splitter and diffuser: satin carbon
    shield = box(.40, .66, .29, .40, 2.00, 2.13) & of(MATTE_BLACK) & right; i = np.unique(e.T[shield])
    keep = e.tag; e.tag = np.where(shield, PAINT, 99); free = e.openings(tail); e.tag = keep                # heat shield above the exhaust: lift it clear of the paint it lay in
    e.drop |= of(PAINT) & right & box(.38, .68, .27, .42, 2.00, 2.13) & ~free(np.abs(e.Q[:, :, 0]), e.Q[:, :, 1]).any(1)
    e.V = e.V.copy(); e.V[i, 2] += int(.009 * e.k)

    # ------------------------------------------------ bumper lamps
    near = nose & (e.z < -1.70) & (e.y > .33) & (e.y < .53)
    edge = e.opening(near, .60, .428, .20, many(40, 144)); l = smooth(edge, many(28, 120))
    skin = e.skin(near, .38, .78, .345, .52, 3); at = e.at(skin, OUT); print("bumper lamp", edge.min(0).round(3), edge.max(0).round(3), e.fit)
    c = np.array([.592, .430]); inset = lambda f: c + (l - c) * f
    shade(110); e.wall(l, at, -.001, -.020, GLOSS_BLACK, OUT, .985); shade(255); e.rim(inset(.985), at, -.0040, .0036, GLOSS_BLACK, OUT)
    flat = lambda x, y: -(1.922 - .46 * (np.asarray(x) - .592) - .30 * (np.asarray(y) - .43))             # floor of the chrome housing
    shade(150); q = np.linspace(1, .001, many(3, 9))[:, None, None]; ring = np.vstack([inset(.97), inset(.97)[:1]])
    p = c + (ring - c) * q; z = np.where(q[..., 0] > .99, skin(p[..., 0], p[..., 1]) + .012, flat(p[..., 0], p[..., 1])); new.grid(np.stack([p[..., 0], p[..., 1], z], -1), METAL, OUT); shade(255)
    base = lambda cx, cy, up: e.at(lambda x, y: flat(cx, cy) - .46 * (np.asarray(x) - cx) * -1 * .55 + 0 * np.asarray(y) - up, OUT)
    for cx, cy, r, amber in ((.5480, .4240, .0330, False), (.6420, .4370, .0355, True)):
        f = base(cx, cy, .010); o = lambda k, n=72: ellipse(cx, cy, r * k, r * k, many(18, n))
        e.wall(o(1.), f, .006, -.012, CHROME, OUT, .93); e.rim(o(1.), f, .006, .0024, CHROME, OUT); shade(80); e.dish(o(.95), (cx, cy), f, .001, GLOSS_BLACK, OUT, 3, .0115); shade(255)
        if amber:
            e.dome(cx, cy, r * .86, r * .86, f, -.010, .0165, AMBER, OUT, many(13, 49))
            for k in () if lite else (.78, .62, .46): e.rim(o(k), f, -.010 + .0165 * np.sqrt(1 - (k / .86) ** 2) + .0002, .0010, AMBER, OUT)
            e.rim(o(.88), f, -.0085, .0018, CHROME, OUT)
        else:
            for k in () if lite else (.84, .74, .64): e.rim(o(k), f, -.0095, .0013, METAL, OUT)
            e.wall(o(.60), f, -.002, -.012, CHROME, OUT, .92); e.rim(o(.60), f, -.002, .0020, CHROME, OUT); e.dome(cx, cy, r * .54, r * .54, f, -.010, .0140, HEADLAMP, OUT, many(11, 41))
    if not lite: e.dish(inset(.975), c, at, -.003, CLEAR, OUT, 9, .0035)

    # ------------------------------------------------ headlamps under the lids
    near = nose & (e.z < -1.62) & (e.y > .50) & (e.y < .66); edge = e.opening(near, .585, .575, .16, many(40, 144)); l = smooth(edge, many(28, 120)); print("headlamp", edge.min(0).round(3), edge.max(0).round(3))
    skin = lambda x, y: -(1.848 - .16 * np.maximum(np.asarray(x) - .56, 0) - 1.72 * (np.asarray(y) - .5725)); at = e.at(skin, OUT); c = np.array([.580, .5745]); inset = lambda f: c + (l - c) * f
    shade(60); x = np.linspace(.44, .715, many(4, 12))[:, None]; new.grid(np.stack(np.broadcast_arrays(x, np.array([[.535, .625]]), np.array([[-1.755, -1.700]]) + .10 * np.maximum(x - .56, 0)), -1), GLOSS_BLACK, OUT)
    x = np.linspace(.455, .690, many(4, 12))[:, None]; new.grid(np.stack(np.broadcast_arrays(x, np.array([[.5420, .5425]]), np.concatenate([-1.825 + .48 * np.maximum(x - .47, 0), 0 * x - 1.700], 1)), -1), GLOSS_BLACK, np.array([0, 1., 0])); shade(255)
    for cx, cy, r in ((.505, .5715, .0245), (.612, .5740, .0235)):
        f = e.at(lambda x, y, cx=cx: -(1.782 - .55 * max(cx - .56, 0)) + .12 * (np.asarray(x) - cx) + 0 * np.asarray(y), OUT); o = lambda k, n=72: ellipse(cx, cy, r * k, r * k, many(18, n))
        e.wall(o(1.18), f, .006, -.022, METAL, OUT, .86); e.rim(o(1.18), f, .006, .0020, CHROME, OUT); e.wall(o(.98), f, .004, -.012, CHROME, OUT, .97); e.rim(o(.95), f, .004, .0026, CHROME, OUT)
        e.dome(cx, cy, r * .90, r * .90, f, .000, .0150, HEADLAMP, OUT, many(13, 57))
    x = np.linspace(.482, .668, many(7, 25)); brow = np.stack([x, [np.interp(a, *(lambda u: u[np.argsort(u[:, 0])].T)(l[l[:, 1] > .5765])) for a in x]], -1)
    new.rod(at(brow[:, 0], brow[:, 1] - .0060, -.016), .0022, HEADLAMP, OUT, many(5, 9))   # daylight strip along the lid's edge
    e.rim(inset(.985), at, -.004, .0024, GLOSS_BLACK, OUT)
    if not lite: e.dish(inset(.985), c, at, -.002, CLEAR, OUT, 7, .003)

    # ------------------------------------------------ intercooler and oil coolers
    def cooler(x0, x1, y0, y1, z, rows, pitch, sides=(1, -1)):
        shade(25); new.grid(np.array([[[x, y, z + .030] for y in (y0, y1)] for x in (x0, x1)]), MATTE_BLACK, OUT, sides); shade(255); Y = np.linspace(y0, y1, rows + 1); h = (y1 - y0) / rows
        for y in Y: new.grid(np.array([[[x, y + s * h * .17, z - (.004 if abs(s) < 1 else 0)] for s in (-1, -.6, .6, 1)] for x in (x0, x1)]), METAL, OUT, sides)
        if lite: return
        shade(95); n = int((x1 - x0) / pitch)
        for a, b in zip(Y, Y[1:]):                                                                          # folded fins between the tubes
            x = np.linspace(x0, x1, n * 2 + 1); y = np.where(np.arange(len(x)) % 2, a + h * .17, b - h * .17)
            new.grid(np.stack([np.stack([x - .0007, y, 0 * x + z + .004], -1), np.stack([x + .0007, y, 0 * x + z + .004], -1)]), METAL, OUT, sides)
        shade(255)
    cooler(0, .300, .172, .345, -1.950, many(5, 9), .0085)
    for y0, y1, x0, x1 in ((.165, .352, .300, .385),): new.grid(np.array([[[x, y, -1.956 + .06 * (x - x0)] for y in np.linspace(y0, y1, 3)] for x in np.linspace(x0, x1, 5)]), METAL, OUT)   # end tanks
    new.rod(np.array([(.300, .165, -1.962), (.300, .352, -1.962)]), .0045, METAL, OUT, many(5, 9))
    cooler(.475, .690, .200, .350, -1.795, many(5, 11), .0085)

    # ------------------------------------------------ tail lamps: two red, amber outboard
    slope = (-.30, .02)
    for i, (cx, cy, r, z) in enumerate(((.4490, .7070, .0385, 2.0030), (.5440, .6980, .0368, 1.9800), (.6320, .6890, .0330, 1.9530))):
        amber = i == 2; f = e.at(lambda x, y, cx=cx, cy=cy, z=z: z + slope[0] * (np.asarray(x) - cx) + slope[1] * (np.asarray(y) - cy), BACK); o = lambda k, n=72: ellipse(cx, cy, r * k, r * k, many(18, n)); C = (cx, cy)
        shade(90); e.wall(o(1.0), f, .001, -.030, GLOSS_BLACK, BACK, .98); shade(255); e.rim(o(1.0), f, .0015, .0030, GLOSS_BLACK, BACK); e.rim(o(.925), f, .0010, .0013, CHROME, BACK)
        e.dish(o(.92), C, f, .010, CHROME, BACK, 7, .012)
        if amber:
            e.dome(cx, cy, r * .80, r * .80, f, -.016, .0140, AMBER, BACK, many(13, 49))
            for k in () if lite else (.70, .54, .36): e.rim(o(k), f, -.016 + .0140 * np.sqrt(1 - (k / .80) ** 2) + .0002, .0010, AMBER, BACK)
        else:
            shade(130); e.dish(o(.90), C, f, .006, RED_LENS, BACK, 5, .0095); shade(255); e.rim(o(.76), f, -.0085, .0052, TAIL, BACK, .8)      # LED ring
            e.rim(o(.60), f, -.0110, .0014, METAL, BACK); e.dome(cx, cy, r * .40, r * .40, f, -.0135, .0085, TAIL, BACK, many(9, 33))
        if not lite: e.dish(o(.95), C, f, -.0045, CLEAR, BACK, 7, .001)

    # ------------------------------------------------ third brake lamp: a row of cells
    f = e.at(lambda x, y: 2.0765 - .22 * np.asarray(x) ** 2 + .22 * (np.asarray(y) - .781), BACK)
    shade(70); x = np.linspace(-.153, .153, many(5, 17))[:, None]; new.grid(f(x, np.array([[.7690, .7930]]), -.0020), GLOSS_BLACK, BACK, (1,)); shade(255)
    X = np.linspace(-.148, .148, many(9, 25))
    for a, b in zip(X, X[1:]):
        u, v = np.array([a + .0009, a + .0024, b - .0024, b - .0009])[:, None], np.array([[.7735, .7755, .7865, .7885]])
        new.grid(f(u, v, .0004 + .0032 * np.array([[0, 0, 0, 0], [0, 1, 1, 0], [0, 1, 1, 0], [0, 0, 0, 0]])), TAIL, BACK, (1,))

    # ------------------------------------------------ bumper reflectors with the reversing lamp in them
    near = tail & (e.y > .38) & (e.y < .50) & (e.z > 1.98); edge = e.opening(near, .52, .4435, .14, many(40, 144)); l = smooth(edge, many(28, 110)); print("reflector", edge.min(0).round(3), edge.max(0).round(3))
    skin = e.skin(near, .39, .66, .395, .495, 3); at = e.at(skin, BACK); c = np.array([.520, .4435]); inset = lambda k: c + (l - c) * k
    shade(100); e.wall(l, at, -.001, -.014, GLOSS_BLACK, BACK, .99); shade(255); e.rim(inset(.985), at, -.0020, .0026, GLOSS_BLACK, BACK); e.dish(inset(.97), c, at, -.003, RED_LENS, BACK, 9, .006)
    if not lite:
        for x in np.arange(.516, .628, .0062):                                                            # prisms moulded in the red lens
            y = l[np.abs(l[:, 0] - x) < .006, 1]
            if len(y) > 1 and np.ptp(y) > .016: new.rod(at(np.full(5, x), np.linspace(y.min() + .006, y.max() - .006, 5), -.0040), .0010, RED_LENS, BACK, 6)
    o = lambda k: ellipse(.4660, .4440, .0385 * k, .0135 * (1 + (k - 1) * 2), many(24, 80), 5.)
    e.rim(o(1.03), at, -.0010, .0020, CHROME, BACK); e.dish(o(1.), (.466, .444), at, -.004, HEADLAMP, BACK, 7, .0010)

    # ------------------------------------------------ badge, plate, exhaust
    e.write("RX-7", lambda x, y: np.stack(np.broadcast_arrays(x, .700 + np.asarray(y), 2.0650 - .30 * np.asarray(x) ** 2), -1), .0185, .0215, .0100, .0023, CHROME, BACK)
    e.plate(.3900, 2.1325, -.055, .0, .1500, .0660, "TCP RX7", BACK, size=(.0250, .0560, .0135))
    tip = lambda r, z, n=many(17, 65): np.stack([.505 + r * np.cos(np.linspace(0, 2 * np.pi, n)), .234 + r * np.sin(np.linspace(0, 2 * np.pi, n)), np.full(n, z)], -1); radial = lambda G: (G - [.505, .234, 0]) * [1, 1, 0]
    prof = [(.0560, 1.700), (.0600, 1.760), (.0640, 1.800), (.0640, 2.066), (.0660, 2.074), (.0650, 2.081), (.0620, 2.083), (.0595, 2.078)]; G = np.stack([tip(r, z) for r, z in prof]); new.grid(G, CHROME, radial(G) + [0, 0, 1e-3], (1,))
    G = np.stack([tip(.0595, 2.078), tip(.0590, 2.030)]); new.grid(G, METAL, -radial(G), (1,)); shade(50); G = np.stack([tip(.0590, 2.030), tip(.0560, 1.840)]); new.grid(G, MATTE_BLACK, -radial(G), (1,)); shade(15); G = np.stack([tip(.0560, 1.840), tip(.0005, 1.840)]); new.grid(G, MATTE_BLACK, BACK, (1,)); shade(255)
    for z in (1.815, 2.000) if not lite else (): new.rod(tip(.0642, z)[:-1], .0022, METAL, BACK, 7, (1,), closed=True)


for name in names: finish(name, build, ORANGE, (.62, .30, 1.10, -1.05, 1.2))

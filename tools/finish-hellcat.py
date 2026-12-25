#!/usr/bin/env python3
"""Finish the ends of the Challenger SRT Hellcat.

Fine mesh grilles with the SRT badge, four round halo lamps with the inner
left one open as the engine's air inlet, tail lamps with an LED loop round
separate amber indicator and reversing sections, DODGE lettering and a real
plate. The light model for other cars is made from the full one.

  python3 tools/finish-hellcat.py models/challenger-hellcat-lite.car models/challenger-hellcat.car
"""
import os
import struct
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import (AMBER, BACK, CHROME, CLEAR, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL,  # noqa: E402
                      ellipse, finish, smooth)

SRT = ([(1.15, .80), (1.05, 1), (.25, 1), (0, .84), (0, .66), (.18, .54), (.86, .48), (1.02, .36), (1.02, .16), (.82, 0), (-.05, 0), (-.12, .18)],
       [(1.38, 0), (1.38, 1), (2.23, 1), (2.40, .86), (2.40, .66), (2.23, .50), (1.48, .50)], [(1.83, .50), (2.43, 0)], [(2.57, 1), (3.87, 1)], [(3.17, 1), (3.17, 0)])


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b
    front, rear = e.z < -1.5, e.z > 1.5

    # ------------------------------------------------ what goes, what is repainted
    e.drop |= box(0, .86, .566, .702, -2.33, -2.08) & ~of(PAINT)                                          # old grille and lamps
    e.drop |= box(0, .80, .195, .345, -2.36, -2.10) & ~of(PAINT)                                          # old intakes
    e.recolour(box(.40, .68, .82, .87, -1.92, -1.68) & ~of(PAINT), MATTE_BLACK, 120)                      # hood extractors
    e.drop |= box(0, .80, .735, .862, 2.30, 2.42) & ~of(PAINT, MATTE_BLACK)                               # tail lamps, blank badge
    track = lambda x, y, k=1.: (np.maximum(np.abs(x - .487) - .248 * k, 0) ** 2 + (y - .797) ** 2) < (.050 * k) ** 2
    e.drop |= rear & (e.z > 2.30) & track(e.X, e.y, .96) & ~of(PAINT)
    e.drop |= box(0, .16, .38, .54, 2.44, 2.50) & of(CREAM)                                               # blank plate
    e.recolour(rear & of(TAIL) & ~e.drop & (e.y < .55), RED_LENS)                                         # bumper reflectors do not light up

    e.recolour(box(.92, .96, .59, .68, -1.01, -.90) & of(CHROME), PAINT)                                   # blank fender patch
    if not lite: e.drop |= box(.10, .68, .20, 1.20, -.32, .64) & ~of(PAINT, 1)                            # the cabin brings its own seats

    def script(z, x0, cy, h, r, tag, side):
        for g in SRT:
            p = np.array([[(x - 1.95) * h * .95 + (y - .5) * h * .42, (y - .5) * h] for x, y in g]); x = x0 + side * p[:, 0]
            new.rod(z(x, cy + p[:, 1]), r, tag, OUT if side < 0 else BACK, many(5, 9), (1,), flat=.8)

    # ------------------------------------------------ grille
    face = e.at(lambda x, y: -(2.388 - .23 * np.asarray(x) ** 2 + 0 * np.asarray(y)), OUT)
    shade(30); new.grid(face(np.linspace(0, .845, many(6, 16))[:, None], np.array([[.545, .715]]), -.105), MATTE_BLACK, OUT); shade(255)
    lamps = ((.572, .0605), (.735, .0605)); cy = .6260
    clear = lambda x, y: np.all([np.hypot(np.asarray(x) - a, np.asarray(y) - cy) > r + .003 for a, r in lamps], 0)
    e.diamonds(lambda x, y, up=0.: face(x, y, np.asarray(up) - .030), (0, .83), (.545, .715), .0150, .00125, OUT, clear, METAL, 120, .62)
    script(lambda x, y: face(x, y, -.022), -.315, .632, .036, .0032, CHROME, -1.)

    # ------------------------------------------------ four lamps: tube, halo, bowl, projector
    for i, (cx, R) in enumerate(lamps):
        slope = .46 * cx * .55; at = e.at(lambda x, y, cx=cx, slope=slope: -(2.388 - .23 * cx ** 2 - slope * (np.asarray(x) - cx) + 0 * np.asarray(y)) + .030, OUT)
        ring = lambda f, n=72: ellipse(cx, cy, R * f, R * f, many(22, n)); c = (cx, cy)
        shade(90); e.wall(ring(1.), at, .004, -.060, GLOSS_BLACK, OUT, 1.); e.rim(ring(1.), at, .004, .0030, GLOSS_BLACK, OUT); shade(255)
        e.wall(ring(.955), at, .003, -.012, METAL, OUT, .97); shade(120); e.dish(ring(.93), c, at, .001, GLOSS_BLACK, OUT, 3, .013); shade(255)
        e.rim(ring(.815), at, -.0095, .0058, CREAM if i else HEADLAMP, OUT, .7)                            # halo; the outer pair flash amber as indicators
        for f in () if lite else (.905, .735): e.rim(ring(f), at, -.0115, .0011, CHROME, OUT)
        e.wall(ring(.69), at, -.012, -.026, CHROME if i else METAL, OUT, .84); e.rim(ring(.69), at, -.012, .0016, CHROME, OUT)
        if i:
            for f in () if lite else (.665, .640, .615, .590): e.rim(ring(f), at, -.012 - (.69 - f) * .126, .0008, METAL, OUT)
        shade(60); e.dish(ring(.56), c, at, .002, MATTE_BLACK, OUT, 3, .0262); shade(255)
        side = (1, -1) if i else (1,)                                                                     # the car's left inner lamp is the air inlet
        e.dome(cx, cy, R * .53, R * .53, at, -.0255, .0185, HEADLAMP, OUT, many(15, 49), side)
        if i: e.rim(ring(.55), at, -.0245, .0028, CHROME, OUT)
        else:
            e.rim(ring(.55), at, -.0245, .0024, METAL, OUT)
            for a in np.radians(range(0, 360, 60)) if not lite else (): new.rod(at(cx + R * .54 * np.array([0, np.cos(a)]), cy + R * .54 * np.array([0, np.sin(a)]), -.0245), .0012, METAL, OUT, 6, (-1,))
        if not lite: e.dish(ring(.945), c, at, -.007, CLEAR, OUT, 9, -.002)

    # ------------------------------------------------ lower grille and the inlets either side
    low = e.at(lambda x, y: -(2.345 + (np.asarray(y) - .27) * .6 - .21 * np.asarray(x) ** 2), OUT); everywhere = lambda x, y: np.ones(np.broadcast(x, y).shape, bool); deep = lambda f: (lambda x, y, up=0.: f(x, y, np.asarray(up) - .020))
    shade(30); new.grid(low(np.linspace(0, .60, many(5, 12))[:, None], np.array([[.185, .350]]), -.050), MATTE_BLACK, OUT)
    pod = e.at(lambda x, y: -(2.215 + (np.asarray(y) - .27) * .45 - .20 * (np.asarray(x) - .70)), OUT); new.grid(pod(np.linspace(.60, .80, 4)[:, None], np.array([[.185, .350]]), -.050), MATTE_BLACK, OUT); shade(255)
    e.diamonds(deep(low), (0, .595), (.190, .345), .0185, .0015, OUT, everywhere, METAL, 120, .62)
    e.diamonds(deep(pod), (.605, .80), (.190, .345), .0185, .0015, OUT, everywhere, METAL, 120, .62)

    # ------------------------------------------------ tail lamps
    z = lambda x, y: 2.403 - .074 * np.asarray(x) ** 2 - .19 * (np.asarray(y) - .797); at = e.at(z, BACK)
    def loop(d, n=120):
        """Racetrack a distance d inside the lamp's edge."""
        a = np.linspace(-np.pi / 2, np.pi / 2, 25); r = .050 - d; right = np.c_[.735 + r * np.cos(a), .797 + r * np.sin(a)]; left = np.c_[.239 - r * np.cos(a), .797 - r * np.sin(a)]
        return smooth(np.vstack([right, left]), many(32, n))
    shade(70); l = loop(0); e.wall(l, at, .002, -.034, GLOSS_BLACK, BACK, 1.); e.rim(l, at, .002, .0030, GLOSS_BLACK, BACK); shade(255)
    strip = lambda d, d2, up, up2, tag: new.grid(np.stack([at(*np.vstack([loop(d), loop(d)[:1]]).T, up), at(*np.vstack([loop(d2), loop(d2)[:1]]).T, up2)]), tag, BACK)
    shade(90); strip(.0025, .0050, .001, -.012, GLOSS_BLACK); shade(120); strip(.0050, .0240, -.0125, -.0125, RED_LENS); shade(255)
    e.rim(loop(.0135), at, -.0075, .0082, TAIL, BACK, .75)                                                  # the LED loop: tail lamp, brighter with the brakes
    if not lite:
        for d in (.0052, .0222): e.rim(loop(d), at, -.0105, .0011, METAL, BACK)
    strip(.0235, .0247, -.008, -.022, CHROME)
    # inside the loop: amber indicator cells outboard, clear reversing lamp inboard, a chrome post between
    shade(60); x = np.linspace(.239 - .025, .735 + .025, many(5, 17))[:, None]; new.grid(at(x, np.array([[.7715, .8225]]), -.0222), MATTE_BLACK, BACK); shade(255)
    def cell(x0, x1, y0, y1, tag, high=.0055, up=-.0205):
        u, v = np.array([x0, x0 + .0022, x1 - .0022, x1])[:, None], np.array([[y0, y0 + .0022, y1 - .0022, y1]]); new.grid(at(u, v, up + high * np.array([[0, 0, 0, 0], [0, 1, 1, 0], [0, 1, 1, 0], [0, 0, 0, 0]])), tag, BACK)
    n = many(6, 13); X = np.linspace(.527, .7235, n + 1)
    for a, b in zip(X, X[1:]):
        for y0, y1 in ((.7795, .7955), (.7985, .8145)) if not lite else ((.7795, .8145),): cell(a + .0010, b - .0010, y0, y1, AMBER)
    X = np.linspace(.236, .500, many(4, 9) + 1)
    for a, b in zip(X, X[1:]): cell(a + .0010, b - .0010, .7835, .8105, HEADLAMP)
    new.rod(at(np.array([.5135, .5135]), np.array([.7745, .8195]), -.0150), .0034, CHROME, BACK, many(5, 9))
    if not lite:
        l = loop(.004); L = np.vstack([l, l[:1]]); q = np.linspace(1, 0, 7)[:, None]                         # one clear cover over the lot, gently crowned
        mx = np.clip(L[:, 0], .239, .735); new.grid(at(mx + (L[:, 0] - mx) * q, .797 + (L[:, 1] - .797) * q, .0005 + .0045 * (1 - q ** 2)), CLEAR, BACK)

    # ------------------------------------------------ lettering, plate
    panel = e.at(lambda x, y: 2.3935 - .11 * np.asarray(x) ** 2 - .17 * (np.asarray(y) - .797), BACK)
    e.write("DODGE", lambda x, y: panel(x, np.asarray(y) + .800, .0015), .0170, .0225, .0155, .0024, CHROME, BACK)
    e.plate(.4600, 2.4775, -.17, .0, .150, .0740, "HELLCAT", BACK, size=(.0245, .056, .0135))
    shade(255); new.rod(e.at(lambda x, y: 2.470 + 0 * np.asarray(x), BACK)(np.array([-.05, .05]), np.array([.5500, .5500]), .004), .0045, CREAM, BACK, many(5, 8), (1,), flat=.7)


def wheels(path):
    """The wheel was modelled 2.3 degrees off its axle, and its bead ring in alternate tyre and rim triangles."""
    b = open(path, "rb").read(); k = 12e3; nv, ni = struct.unpack_from("<2I", b, 28); o = 36 + nv * 16 + ni * 4; nv, ni = struct.unpack_from("<2I", b, o); o += 8
    V = np.frombuffer(b, "<i2", nv * 8, o).reshape(nv, 8).copy(); T = np.frombuffer(b, "<u4", ni, o + nv * 16).reshape(-1, 3).astype(np.int64); tail = b[o + nv * 16 + ni * 4:]
    P = V[:, :3] / k; s = np.flatnonzero((np.abs(P[:, 0] + .17) < .02) & (np.hypot(P[:, 1], P[:, 2]) > .29)); A = np.c_[np.ones(len(s)), P[s, 1:]]; w = np.ones(len(s))
    for _ in range(20): c = np.linalg.lstsq(A * w[:, None], P[s, 0] * w, rcond=None)[0]; e = np.abs(P[s, 0] - A @ c); w = 1 / (e + .0004) ** .5     # the plane of the inner sidewall ring
    a = np.array([1, -c[1], -c[2]]); a /= np.linalg.norm(a); u = np.cross(a, [0, 1., 0]); u /= np.linalg.norm(u); M = np.stack([a, np.cross(u, a), u], 1)
    q = P @ M; p = q[s[e < .0008], 1:]; z = np.linalg.lstsq(np.c_[2 * p, np.ones(len(p))], (p ** 2).sum(1), rcond=None)[0][:2]; q[:, 1:] -= z
    V[:, :3] = np.round(q * k); V[:, 3:6] = np.round(np.clip(V[:, 3:6] @ M, -32767, 32767)); R = np.hypot(q[:, 1], q[:, 2])[T]; x = q[T, 0].mean(1); tag = V[T[:, 0], 6].copy()
    TYRE, RIM = 6, 15; band = np.isin(tag, (TYRE, RIM)) & (R.mean(1) > .234) & ((x > .055) | (x < -.12)); tag[band] = np.where(np.where(x[band] > 0, R[band].max(1) > .2765, R[band].mean(1) > .256), TYRE, RIM)
    v = V[T.ravel()]; v[:, 6] = np.repeat(tag, 3); v, i = np.unique(v, axis=0, return_inverse=True)
    with open(path, "wb") as h: h.write(b[:o - 8] + struct.pack("<2I", len(v), T.size) + v.astype("<i2").tobytes() + i.astype("<u4").tobytes() + tail)
    print(path, "wheel axis was", np.degrees(np.arccos(a[0])).round(2), "degrees out")


for name in names:
    if finish(name, build, ORANGE, (.78, .30, 1.12, -1.10, 1.6)): wheels(name)

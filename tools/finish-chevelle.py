#!/usr/bin/env python3
"""Finish the Ringbrothers Chevelle Recoil's nose and tail.

After photographs of the car: cut reflectors with chrome rings, a black grille opening,
a black centre bumper inside a thin body-coloured arch, ribbed amber indicators in the
bumper slots; behind, two bolted black windows a side with red LED honeycombs (the outer
one is the indicator, the inner one always stays a tail and brake lamp), a satin panel
between them with the RECOIL badge, meshed vents and a black plate.
The light model is made from the full one.

  python3 tools/finish-chevelle.py models/chevelle-recoil-lite.car models/chevelle-recoil.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import (AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, LETTERS, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL, ellipse, finish, smooth)  # noqa: E402
spec = importlib.util.spec_from_file_location("apollo", os.path.join(HERE, "finish-apollo.py")); apollo = importlib.util.module_from_spec(spec); spec.loader.exec_module(apollo)
CARBON = 14


def inside(line):
    """Test for points within a closed outline."""
    a, b = line, np.roll(line, -1, 0)
    def test(x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); X, Y = x[..., None], y[..., None]
        with np.errstate(divide="ignore", invalid="ignore"): hit = ((a[:, 1] > Y) != (b[:, 1] > Y)) & (X < (b[:, 0] - a[:, 0]) * (Y - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0])
        return hit.sum(-1) % 2 == 1
    return test


def rounded(line, n, soft):
    """Closed outline with its corners eased."""
    p = smooth(np.array(line, float), 240); g = np.exp(-np.linspace(-2, 2, 2 * soft + 1) ** 2); g /= g.sum()
    p = np.stack([np.convolve(np.r_[p[-soft:, j], p[:, j], p[:soft, j]], g, "valid") for j in (0, 1)], 1); return p[np.linspace(0, 240, n, endpoint=False).astype(int)]


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b; right = e.c[:, 0] > 0
    f = np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]); lit = e.V[e.T, 3:6].sum(1); f *= np.where((f * lit).sum(1) < 0, -1, 1)[:, None]; n = f / np.maximum(np.linalg.norm(f, axis=1), 1e-12)[:, None]
    fit = lambda sel: (lambda q: np.linalg.lstsq(np.c_[np.ones(len(q)), q[:, 0], q[:, 1]], q[:, 2], rcond=None)[0])(e.Q[sel & right].reshape(-1, 3))
    flat = lambda g, way: e.at(lambda x, y: g[0] + g[1] * np.asarray(x) + g[2] * np.asarray(y), way)

    # ------------------------------------------------ headlamps
    for cx, cy in ((.6105, .5895), (.7830, .5890)):
        r = np.hypot(e.X - cx, e.y - cy); g = fit(of(CHROME) & (r > .069) & (r < .078) & (e.z < -2.28)); e.drop |= (r < .0768) & of(CHROME, HEADLAMP, GLOSS_BLACK, METAL) & (e.z < -2.25) & (e.z > -2.40); at = flat(g, OUT); o = lambda R, k=96: ellipse(cx, cy, R, R, many(20, k))
        shade(70); e.wall(o(.0785), at, -.012, -.002, GLOSS_BLACK, OUT, .95); shade(255); e.rim(o(.0735), at, 0, .0030, CHROME, OUT); shade(60); e.wall(o(.0715), at, .001, -.006, GLOSS_BLACK, OUT, .955); shade(255)
        R = .0675; cup = lambda q: -.002 - .022 * (1 - np.asarray(q) ** 2); polar = lambda q, a, up=0.: at(cx + R * q * np.cos(a), cy + R * q * np.sin(a), cup(q) + up)
        w = np.linspace(0, 2 * np.pi, many(25, 145)); ripple = 0 if lite else .0010 * np.abs(np.sin(12 * w))
        new.grid(polar(np.linspace(1, .84, many(2, 4))[:, None], w, ripple), CHROME, OUT); new.grid(polar(np.linspace(.84, .16, many(3, 10))[:, None], w, ripple * .8), HEADLAMP, OUT)          # bright edge, then the lit reflector
        new.grid(np.stack([at(cx + .0165 * np.sin(h) * np.cos(w), cy + .0165 * np.sin(h) * np.sin(w), -.0155 + .0110 * np.cos(h)) for h in np.linspace(np.pi / 2, .02, many(3, 7))]), CHROME, OUT); e.rim(o(.0185), at, -.0175, .0020, GLOSS_BLACK, OUT)
        if not lite:
            shade(150)
            for q in np.linspace(-.80, .80, 13):                                                   # upright flutes below, cut facets above, as on the real lens
                h = np.linspace(-np.sqrt(1 - q * q) * .96, -.34, 9); new.rod(at(np.full(9, cx + R * q), cy + R * h, cup(np.hypot(q, h)) + .0008), .0005, CHROME, OUT, 5)
            for b in np.radians(np.arange(-10, 191, 20)): t = np.linspace(.50, .97, 8); new.rod(polar(t, np.full(8, b), .0008), .0005, CHROME, OUT, 5)
            shade(255)

    # ------------------------------------------------ grille opening
    e.recolour(of(METAL, CHROME) & box(0, .32, .30, .68, -2.32, -1.5), MATTE_BLACK, 90); e.recolour(of(PAINT) & (box(0, .60, .655, .692, -2.424, -2.29) | box(.20, .68, .485, .70, -2.29, -1.95)), MATTE_BLACK, 90)
    face = lambda x, y, up=0.: (lambda x, y, up: np.stack([x, y, -2.3905 - .217 * (x + .374) - up], -1))(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(up, float)))
    for line in LETTERS["R"]: p = np.array(line); new.rod(face(-.3125 - .053 * p[:, 0], .5575 + .0305 * p[:, 1], .0035), .0052, RED_LENS, OUT, many(5, 8), (1,), flat=.6)

    # ------------------------------------------------ front bumper: black middle, painted arch
    skin = apollo.lookup(e.Q[right & of(PAINT, CARBON, GLOSS_BLACK) & box(0, .95, .18, .47, -2.5, -2.05)], -1)
    arch = np.array([(0, .4200), (.20, .4185), (.33, .4170), (.375, .4120), (.402, .3980), (.418, .3740), (.4400, .3330), (.4640, .2850)]); test = inside(np.vstack([arch + [.006, .010], [(.47, .272), (.456, .2500), (.38, .2490), (.285, .2420), (.262, .2350), (.262, .19), (0, .19)]]))
    e.recolour(of(PAINT) & box(0, .48, .18, .435, -2.5, -2.02) & test(e.X, e.y), MATTE_BLACK, 200)
    p = apollo.along(arch, many(14, 90)); g = np.exp(-np.linspace(-2, 2, 9) ** 2); g /= g.sum(); z = skin(p); ok = z < -1; z = np.interp(np.arange(len(z)), np.flatnonzero(ok), z[ok]); sm = lambda v: v if lite else np.convolve(np.pad(v, 4, mode="reflect", reflect_type="odd"), g, "valid"); p = np.c_[sm(p[:, 0]), sm(p[:, 1]), sm(z) - .001]; p[0, 0] = 0; new.rod(p, .0082, PAINT, OUT, many(5, 12), flat=.7)

    # ------------------------------------------------ indicators in the bumper slots
    old = of(AMBER) & box(.55, .80, .34, .41, -2.4, -2.28); g = fit(old); e.drop |= old; at = flat(g, OUT); end = lambda y: .7590 + (y - .354) * .52; y = np.linspace(.3570, .3985, many(3, 9))[:, None]; s = np.linspace(0, 1, many(9, 177)); x = .5965 + (end(y) - .0030 - .5965) * s
    shade(60); new.grid(at(np.array([[.5925], [.5925]]) + (end(np.array([[.3535], [.4015]])) + .002 - .5925) * np.array([[0, 1]]), np.array([[.3535], [.4015]]), .0002), GLOSS_BLACK, OUT); shade(255)
    new.grid(at(x, y, .0026 + (0 if lite else .0022 * np.abs(np.sin(np.pi * s * 22))) - .0022 * (np.abs(y - .3778) / .0208) ** 4), AMBER, OUT)
    e.recolour(of(CHROME, METAL) & box(.55, .80, .34, .41, -2.42, -2.28), GLOSS_BLACK, 70); lip = apollo.along(np.array([(.408, .4040), (.600, .4045), (.7860, .4030)]), many(8, 50)); z = skin(lip); z = np.interp(np.arange(len(z)), np.flatnonzero(z < -1), z[z < -1]); new.rod(np.c_[lip, np.polyval(np.polyfit(lip[:, 0], z, 2), lip[:, 0]) - .0005], .0042, PAINT, OUT, many(5, 10), flat=.7)      # the slot's upper edge
    l = rounded([(.5945, .3550), (.7600, .3550), (.7810, .4000), (.5945, .4000)], many(20, 90), 5); e.rim(l, at, .0022, .0016, GLOSS_BLACK, OUT)

    # ------------------------------------------------ tail lamps
    bolts = of(METAL) & box(.44, .82, .63, .75, 2.36, 2.41); g = fit(bolts); top = flat(g, BACK); lamp = box(.43, .825, .625, .752, 2.32, 2.41); e.drop |= lamp & of(TAIL, CHROME, METAL, GLOSS_BLACK)
    shade(120); new.grid(top(np.array([[.4400, .6250, .8130], [.4400, .6250, .8130]]) + np.array([[.012], [0]]) * [1, 0, -1], np.array([[.6300, .6340, .6370], [.7440, .7460, .7490]]), -.0125), GLOSS_BLACK, BACK); shade(255)
    A = [(.4500, .7380), (.4560, .7120), (.4650, .6800), (.4720, .6560), (.4840, .6440), (.5000, .6430), (.5850, .6450), (.6010, .6490), (.6100, .6620), (.6150, .6900), (.6200, .7390)], [(.4680, .7330), (.4790, .6780), (.4860, .6640), (.4990, .6590), (.5840, .6615), (.5950, .6660), (.5990, .6780), (.6050, .7340)]
    B = [(.6430, .7400), (.6450, .7000), (.6490, .6700), (.6570, .6550), (.6700, .6490), (.7740, .6500), (.7890, .6550), (.7980, .6700), (.8050, .7000), (.8110, .7420)], [(.6590, .7350), (.6620, .6840), (.6660, .6700), (.6760, .6640), (.7700, .6655), (.7800, .6710), (.7850, .6850), (.7925, .7365)]
    dots = ([(.4600, .7195), (.4680, .6840), (.5080, .6515), (.5660, .6530), (.6115, .6875), (.6140, .7205)], [(.6520, .7230), (.6550, .6865), (.6970, .6560), (.7540, .6570), (.7925, .6865), (.7990, .7250)])
    for (outer, inner), pins in zip((A, B), dots):
        k = many(24, 120); O, I = rounded(outer, k, 6), rounded(inner, k, 6); c = O.mean(0)
        roll = lambda L: np.roll(L, -np.argmin(np.arctan2(L[:, 1] - c[1], L[:, 0] - c[0])), 0); O, I = (np.vstack([L, L[:1]]) for L in (roll(O), roll(I))); d = O - c; d /= np.linalg.norm(d, axis=1)[:, None]; low = np.where(O[:, 1] > .735, 0, 1)[:, None]
        rings = [(O + d * .0105 * low, -.0125), (O + d * .0010, -.0008), (O, 0.), (I - (I - O) * .04, 0.), (I, -.0010)]
        new.grid(np.stack([top(L[:, 0], L[:, 1], u) for L, u in rings]), GLOSS_BLACK, BACK); shade(80); new.grid(np.stack([top(I[:, 0], I[:, 1], u) for u in (-.0010, -.0130)]), GLOSS_BLACK, BACK); shade(255)
        m = I.mean(0); q = np.linspace(1, .001, many(2, 4))[:, None]; new.grid(top(m[0] + (I[:, 0] - m[0]) * q, m[1] + (I[:, 1] - m[1]) * q, -.0112), RED_LENS, BACK)
        pitch, R = (.0190, .0062) if lite else (.0068, .00275); clear = inside(m + (I[:-1] - m) * (1 - 1.15 * R / .04)); a = np.linspace(0, 2 * np.pi, many(6, 9)); h = np.linspace(np.pi / 2, .001, many(2, 3))[:, None]                 # LED honeycomb
        for j, y in enumerate(np.arange(I[:, 1].min() + R, I[:, 1].max(), pitch * .866)):
            for x in np.arange(I[:, 0].min() + (j % 2) * pitch / 2, I[:, 0].max(), pitch):
                if clear(x, y): new.grid(top(x + R * np.sin(h) * np.cos(a), y + R * np.sin(h) * np.sin(a), -.0108 + .0022 * np.cos(h)), TAIL, BACK)
        for x, y in pins:
            e.dome(x, y, .0042, .0042, top, 0, .0022, CHROME, BACK, many(7, 21)); 
            if not lite: shade(40); e.dish(ellipse(x, y, .0017, .0017, 13), (x, y), top, -.0004, GLOSS_BLACK, BACK, 2, -.0022); shade(255)

    # ------------------------------------------------ satin panel between the lamps, badge
    wall = apollo.lookup(e.Q[right & of(PAINT) & box(0, .85, .59, .80, 2.3, 2.5) & (n[:, 2] > .5)], 1); t = np.linspace(0, 1, many(3, 9)); x = np.linspace(0, 1, many(8, 30))[:, None] * (.4715 - .0330 * t); lo, hi = .6190 + .030 * x, .7270 + .0250 * x; y = lo + (hi - lo) * t; z = wall(np.stack([np.minimum(x, .428), y], -1)) + (x - np.minimum(x, .428)) * -.10
    shade(48); new.grid(np.stack([x, y, z + many(.0065, .0014)], -1), METAL, BACK); shade(255)
    old = of(GLOSS_BLACK, METAL, CHROME) & box(.24, .40, .625, .675, 2.36, 2.41) & right; e.drop |= old; zb = lambda x, y, up=0.: (lambda x, y, up: np.stack([x, y, wall(np.stack([x, y], -1)) + up], -1))(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(up, float)))
    X0, X1, Y0, Y1 = .2500, .3940, .6330, .6700; new.grid(zb(np.linspace(X0, X1, 5)[:, None], np.array([[Y0, Y1]]), .0050), GLOSS_BLACK, BACK, (1,)); l = ellipse((X0 + X1) / 2, (Y0 + Y1) / 2, (X1 - X0) / 2, (Y1 - Y0) / 2, many(20, 72), 14.); new.rod(zb(l[:, 0], l[:, 1], .0040), .0024, METAL, BACK, many(5, 8), (1,), closed=True); x = X0 + .0125
    for ch, w in (("R", .0165), ("E", .0135), ("C", .0165), ("O", .0165), ("I", .0040), ("L", .0130)):
        if ch == "I": new.rod(zb([x + w / 2] * 2, [Y0 + .0085, Y1 - .0085], .0055), .0040, RED_LENS, BACK, many(5, 8), (1,), flat=.6)
        else:
            for line in LETTERS[ch]: p = np.array(line); new.rod(zb(x + p[:, 0] * w, Y0 + .0085 + p[:, 1] * (Y1 - Y0 - .017), .0055), .0025, METAL, BACK, many(5, 8), (1,), flat=.6)
        x += w + .0080

    # ------------------------------------------------ plate and vents
    old = of(CREAM) & box(0, .16, .35, .52, 2.38, 2.41); g = fit(old); e.drop |= old; cy = .4360; e.plate(cy, g[0] + g[2] * cy + .001, g[2], 0., .1500, .0740, "RECOIL" if not lite else "", BACK, GLOSS_BLACK, METAL, MATTE_BLACK, (.0290, .0480, .0125))
    vent = ellipse(.4795, .3555, .2715, .0185, 96, 5.); mesh = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, 2.3660 - .048 * (np.asarray(x) - .385) + np.asarray(up)), -1); shade(40); new.grid(mesh(np.array([[.200], [.760]]), np.array([[.332, .381]]), -.0015), MATTE_BLACK, BACK); shade(255)
    e.diamonds(mesh, (.205, .755), (.336, .376), many(.034, .0095), many(.0022, .0011), BACK, inside(vent), METAL, 70); shade(255)
    if not lite:                                                                                 # crisp folds; hairline faces keep the shading they had
        old = e.T.copy(); long = np.linalg.norm(e.Q - np.roll(e.Q, 1, 1), axis=2).max(1); thin = np.linalg.norm(f, axis=1) / np.maximum(long, 1e-9) < .0020; apollo.sharpen(e); e.T[thin] = old[thin]; print("   hairlines", int(thin.sum()))


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE)

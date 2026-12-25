#!/usr/bin/env python3
"""Finish the Rolls-Royce Ghost's nose and tail.

After photographs of the Series II: a painted surround with the polished grille set in it, the
stepped white ring that stays lit, clear reflectors and a projector inside it, and the ribbed
indicator in the slot below; behind, lamps in a chrome frame with a red light band, a ribbed
brake cell and a white indicator let into its foot; RR badges, black plates, chrome round the
windows. The light model is made from the full one.

  python3 tools/finish-ghost.py models/rolls-royce-ghost-lite.car models/rolls-royce-ghost.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import (AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, LETTERS, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL, ellipse, finish)  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


apollo, chev = load("apollo", "finish-apollo.py"), load("chev", "finish-chevelle.py"); inside, rounded = chev.inside, chev.rounded


def pieces(e):
    """Number the parts whose faces meet at a corner and share a finish."""
    w = np.unique(np.c_[e.V[e.T].reshape(-1, 8)[:, :3], np.repeat(e.tag, 3)], axis=0, return_inverse=True)[1].reshape(-1, 3)
    g = coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (w.max() + 1,) * 2); return connected_components(g, False)[1][w[:, 0]]


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b; right = e.c[:, 0] > 0; k = pieces(e)
    lo, hi = np.full((k.max() + 1, 3), 9.), np.full((k.max() + 1, 3), -9.)
    for j in range(3): np.minimum.at(lo[:, j], k, e.Q[..., j].min(1)); np.maximum.at(hi[:, j], k, e.Q[..., j].max(1))
    def part(a, b, near=.004):
        """The piece with this extent (right side), and its twin."""
        out = np.zeros(len(k), bool)
        for A, B in ((a, b), ((-b[0], a[1], a[2]), (-a[0], b[1], b[2]))): out |= ((np.abs(lo - A).max(1) < near * (1 if A is a else 3)) & (np.abs(hi - B).max(1) < near * (1 if A is a else 3)))[k]
        return out
    def on(sel, s, up=0.):
        """Points laid on a surface: (x, y, lift) -> xyz, with holes in the surface bridged by a plane."""
        q = e.Q[sel]; f = apollo.lookup(q, s); p = q.reshape(-1, 3); m = lambda x, y: np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], -1); g = np.linalg.lstsq(m(p[:, 0], p[:, 1]), p[:, 2], rcond=None)[0]
        def put(x, y, u=0.):
            x, y, u = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(u, float)); z = f(np.stack([x, y], -1)); return np.stack([x, y, np.where(np.abs(z) > 8, m(x, y) @ g, z) + s * (u + up)], -1)
        put.plane = lambda x, y, u=0.: (lambda x, y, u: np.stack([x, y, m(x, y) @ g + s * (u + up)], -1))(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(u, float))); return put
    def across(put):
        """The right half's surface, used on both sides of the middle."""
        def both(x, y, u=0.): p = put(np.abs(x), y, u); p[..., 0] = np.broadcast_to(x, p.shape[:-1]); return p
        return both
    def initials(at, cx, cy, h, r, tag, way, turn):
        """The two linked Rs, one a step down and across from the other."""
        w = h * .40
        for dx, dy in ((-.30 * w, .13 * h), (.30 * w, -.13 * h)):
            for line in LETTERS["R"]: p = apollo.along(np.array(line), many(6, 18)); new.rod(at(cx + turn * (dx + (p[:, 0] - .5) * w), cy + dy + (p[:, 1] - .5) * h * .74), r, tag, way, many(4, 8), (1,), flat=.7)
            for a, b in ((-.16, .20), (.82, 1.16)): new.rod(at(cx + turn * (dx + (np.array([a, b]) - .5) * w), cy + dy - .37 * h), r * .8, tag, way, many(4, 6), (1,), flat=.7)
    def words(at, cx, cy, text, h, r, tag, way, turn):
        w = h * .72; x = -(len(text) * (w * 1.36) - w * .36) / 2
        for ch in text:
            for line in LETTERS[ch]: p = np.array(line); new.rod(at(cx + turn * (x + p[:, 0] * w), cy + (p[:, 1] - .5) * h), r, tag, way, 5, (1,), flat=.6)
            x += w * 1.36
    def badge(at, cx, cy, w, h, way, turn):
        """ROLLS / RR / ROYCE on a bright tablet in a black line."""
        shade(200); t = np.linspace(0, 1, 5); new.grid(at(cx + (t[:, None] - .5) * w, cy + (t - .5) * h, .0010), METAL, way, (1,)); shade(255)
        l = ellipse(cx, cy, w / 2, h / 2, many(20, 72), 12.); new.rod(at(l[:, 0], l[:, 1], .0008), .0013, GLOSS_BLACK, way, many(4, 8), (1,), closed=True); l = ellipse(cx, cy, w / 2 + .0026, h / 2 + .0026, many(20, 72), 12.); new.rod(at(l[:, 0], l[:, 1], .0004), .0015, CHROME, way, many(4, 8), (1,), closed=True)
        up = lambda x, y: at(x, y, .0016); initials(up, cx, cy, h * .50, h * .021, GLOSS_BLACK, way, turn)
        if not lite:
            for s, text in ((1, "ROLLS"), (-1, "ROYCE")): words(up, cx, cy + s * h * .405, text, h * .095, h * .0085, GLOSS_BLACK, way, turn)
            for s in (1, -1): new.rod(up(cx + np.array([-.5, .5]) * w, cy + s * h * .325), h * .006, GLOSS_BLACK, way, 5, (1,))
    def plate(at, cx, cy, w, h, way, turn):
        """Black show plate with the initials, in a chrome edge."""
        t = np.linspace(-1, 1, 9); shade(255); new.grid(at(cx + t[:, None] * w, cy + np.array([-1, 0, 1]) * h, .0045), GLOSS_BLACK, way, (1,)); l = ellipse(cx, cy, w, h, many(28, 96), 18.)
        new.rod(at(l[:, 0], l[:, 1], .0040), .0030, CHROME, way, many(5, 8), (1,), closed=True); shade(60); g = np.stack([at(cx + (l[:, 0] - cx) * f, cy + (l[:, 1] - cy) * f, u) for f, u in ((1.0, .004), (1.006, -.004))]); new.grid(np.concatenate([g, g[:, :1]], 1), MATTE_BLACK, way, (1,)); shade(255)
        initials(lambda x, y: at(x, y, .0062), cx, cy, h * 1.45, h * .052, CHROME, way, turn)

    # ------------------------------------------------ grille: painted surround, bright header, badge
    seam = lambda x: np.interp(x, [0, .10, .20, .30, .37, .385, .392], [.9115, .9095, .9015, .8880, .8755, .8700, .8600])
    head = of(CHROME) & box(0, .52, .53, .985, -2.72, -2.42) & (np.ptp(e.Q[..., 1], axis=1) < .40) & (hi[k][:, 0] - lo[k][:, 0] > .30); edge = .3825 + (e.y - .552) * .0305
    surround = head & ((e.X > edge) | (e.y > seam(e.X))); e.recolour(surround, PAINT, 255); print("   surround", int(surround.sum()), "of", int(head.sum()))
    front = on(head & ~surround & (e.y > .83), -1); badge(front, .0045, .8690, .0410, .0590, OUT, -1)
    e.recolour(of(AMBER, CREAM) & box(.80, 1.05, .4, .9, -1.4, -.9), CHROME, 255)                                                                       # badge behind the front wheel
    gap = on(of(PAINT, CHROME) & box(.30, .50, .50, .95, -2.72, -2.42), -1); y = np.linspace(.554, .864, many(6, 40)); new.rod(np.stack([.3835 + (y - .552) * .0305, y, np.min([gap(.3835 + (y - .552) * .0305 + o, y)[:, 2] for o in (-.006, 0, .006)], 0)], -1), .0052, CHROME, OUT, many(5, 10), flat=.6)
    strip = of(MATTE_BLACK) & box(0, .03, .95, 1.12, -2.45, -1.30) & (hi[k][:, 1] > .99) & (hi[k][:, 0] - lo[k][:, 0] < .05); e.recolour(strip, CHROME, 240); print("   strip", int(strip.sum()))      # bright strip down the middle of the bonnet

    # ------------------------------------------------ headlamps
    pot = box(.51, .82, .73, .84, -2.53, -2.32) & of(MATTE_BLACK); bowls = part((.549, .783, -2.437), (.612, .814, -2.384), .006) | part((.612, .784, -2.394), (.679, .816, -2.345), .006); ring = of(HEADLAMP) & box(.51, .82, .73, .84, -2.53, -2.34) & (hi[k][:, 0] - lo[k][:, 0] > .25)
    f = np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]); lit = e.V[e.T, 3:6].sum(1); f *= np.where((f * lit).sum(1) < 0, -1, 1)[:, None]; n = f / np.maximum(np.linalg.norm(f, axis=1), 1e-12)[:, None]
    hole = np.array([(.5400, .7735), (.6500, .7760), (.6680, .7715), (.6960, .7540), (.7500, .7535), (.7800, .7570), (.7900, .7640), (.7950, .8060), (.7900, .8145), (.7700, .8180), (.6000, .8170), (.5600, .8160), (.5480, .8100)]); within = inside(hole)(e.X, e.y)
    e.recolour(pot & ~within, GLOSS_BLACK, 120); e.recolour(pot & within & ~bowls, METAL, 235); e.recolour(bowls, CHROME, 255); e.recolour(of(HEADLAMP) & box(.51, .82, .73, .84, -2.53, -2.30) & ~ring, CHROME, 255)
    well = lambda x, y, up=0.: (lambda x, y, up: np.stack([x, y, -2.3560 - .30 * (.737 - x) - up], -1))(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(up, float)))
    cx, cy, R = .7370, .7865, .0235; e.drop |= box(.700, .772, .7575, .8155, -2.40, -2.20) & ~ring & (np.hypot(e.X - cx, e.y - cy) < .030) & of(METAL, CHROME, MATTE_BLACK, GLOSS_BLACK, HEADLAMP)
    eye = lambda s, m=many(20, 88): (lambda p: np.c_[p[:, 0], np.minimum(p[:, 1], cy + s * .74)])(ellipse(cx, cy, s, s, m, 2.3)); shut = lambda L: np.vstack([L, L[:1]])                 # projector: round below, flat above
    prof = [(.0350, .004, METAL), (.0325, .012, CHROME), (.0290, .0135, CHROME), (.0275, .008, CHROME)]
    shade(235); new.grid(np.stack([well(*shut(eye(s)).T, u) for s, u, _ in prof[:2]]), METAL, OUT); shade(255); new.grid(np.stack([well(*shut(eye(s)).T, u) for s, u, _ in prof[1:]]), CHROME, OUT); shade(70); new.grid(np.stack([well(*shut(eye(s)).T, u) for s, u in ((.0275, .008), (.0250, .002))]), GLOSS_BLACK, OUT); shade(255)
    lens = lambda q: .0020 + .0120 * (1 - np.asarray(q) ** 2); L = shut(eye(.0250)) - [cx, cy]; q = lambda a, b, m: np.linspace(a, b, m)[:, None]
    new.grid(well(cx + L[:, 0] * q(1, .72, many(2, 4)), cy + L[:, 1] * q(1, .72, many(2, 4)), lens(q(1, .72, many(2, 4)))), GLOSS_BLACK, OUT); new.grid(well(cx + L[:, 0] * q(.72, .001, many(3, 9)), cy + L[:, 1] * q(.72, .001, many(3, 9)), lens(q(.72, .001, many(3, 9)))), HEADLAMP, OUT)
    for x0, x1, z0 in ((.5535, .6090, -2.4240), (.6165, .6720, -2.3890)):                                                                                # high beams: a lit bar and upright flutes in each bowl
        cup = lambda x, y, up=0., x0=x0, z0=z0: (lambda x, y, up: np.stack([x, y, z0 + .42 * (x - x0) - up], -1))(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(up, float)))
        x = np.linspace(x0 + .003, x1 - .003, many(3, 60)); wave = 0 if lite else .0012 * np.abs(np.sin(np.linspace(0, 9 * np.pi, len(x)))); new.grid(np.stack([cup(x, .8000 + b * .0125, wave - .010 * (1 - b * b)) for b in np.linspace(-1, 1, many(3, 9))]), CHROME, OUT)
        shade(120); new.grid(np.stack([cup(np.linspace(x0 - .004, x1 + .004, 5), y, -.0125) for y in (.7830, .8150)]), METAL, OUT); shade(255)
        new.grid(np.stack([cup(x[2:-2] if not lite else x, .8000 + b * .0030, wave[2:-2] - .0070 if not lite else -.007) for b in (-1, 0, 1)]), HEADLAMP, OUT)

    # ------------------------------------------------ indicators: ribbed strip in the slot, repeater on the wing
    old = of(AMBER) & box(.48, .80, .59, .645, -2.55, -2.37); g = np.linalg.lstsq(np.c_[np.ones((old & right).sum() * 3), (lambda p: np.c_[p[:, 0], p[:, 0] ** 2])(e.Q[old & right].reshape(-1, 3))], e.Q[old & right].reshape(-1, 3)[:, 2], rcond=None)[0]; e.drop |= old | part((.491, .599, -2.537), (.788, .642, -2.382), .006)      # and the black lid that hid it
    slot = lambda x, y, up=0.: (lambda x, y, up: np.stack([x, y, g[0] + g[1] * x + g[2] * x * x - up], -1))(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(up, float)))
    x = np.linspace(.4960, .7860, many(9, 281)); a, b = np.interp(x, [.496, .513, .588, .755, .787], [.618, .5985, .5995, .6085, .6310]), np.interp(x, [.496, .55, .787], [.6245, .6290, .6385]); wave = 0 if lite else .0016 * np.abs(np.sin(np.pi * (x - .496) / .0058))
    shade(255); new.grid(np.stack([slot(x, a + (b - a) * t, .0010 + wave * (1 - (2 * t - 1) ** 4)) for t in np.linspace(0, 1, many(2, 9))]), CREAM, OUT)
    if not lite:
        shade(90)
        for t in (.34, .67): new.rod(slot(x[::4], (a + (b - a) * t)[::4], .0022), .0006, METAL, OUT, 5)
        shade(255)
    wing = box(.86, .95, .735, .79, -2.33, -2.15) & (of(HEADLAMP) | (of(MATTE_BLACK) & (hi[k][:, 0] - lo[k][:, 0] < .012))); e.recolour(wing, CREAM, 255)

    # ------------------------------------------------ plate under the grille
    face = on(of(PAINT) & box(0, .40, .40, .56, -2.78, -2.62), -1); plate(across(face), 0., .4830, .2300, .0420, OUT, -1)

    # ------------------------------------------------ tail lamps
    rim = part((.562, .730, 2.415), (.792, .958, 2.604), .006); band = part((.574, .741, 2.423), (.783, .950, 2.596), .006); all8 = of(TAIL) & box(.55, .80, .72, .97, 2.38, 2.62); cell = part((.626, .780, 2.467), (.737, .907, 2.569), .006); step = all8 & ~rim & ~band & ~cell
    print("   tail", int(rim.sum()), int(band.sum()), int(cell.sum()), int(step.sum())); lamp = on(all8 & right & ~rim & (n[:, 2] > .15), 1); out = np.array([.38, .10, .92]); out /= np.linalg.norm(out)
    c0 = np.array([.6780, .8280]); outer = np.array([(.5790, .7465), (.6620, .9450), (.7420, .9330), (.7640, .9000), (.7830, .7480)]); inner = np.array([(.6070, .7660), (.6700, .9200), (.7330, .9120), (.7440, .8850), (.7560, .7640)]); mid = np.array([(.6200, .7755), (.6760, .9080), (.7200, .9010), (.7300, .8720), (.7420, .7755)])
    e.recolour(rim, CHROME, 255); e.recolour(band, RED_LENS, 210); e.recolour(step, RED_LENS, 90); e.recolour(cell, RED_LENS, 120); m = many(24, 130); roll = lambda L: (lambda p: np.vstack([p, p[:1]]))(np.roll(L, -np.argmin(np.arctan2(L[:, 1] - c0[1], L[:, 0] - c0[0])), 0))
    A, B = (roll(rounded(L, m, 6)) for L in (outer, inner)); tier = lambda t: A + (B - A) * t; zz = lambda L: lamp.plane(L[:, 0], L[:, 1])                       # a light guide all the way round, two fine red lines inside it
    for t0, t1, up, tag, sh in ((.20, .56, .0135, TAIL, 255),):
        G = [tier(t) for t in np.linspace(t0, t1, many(3, 9))]; h = [up + .0040 * (1 - (2 * u - 1) ** 2) for u in np.linspace(0, 1, len(G))]; shade(sh); new.grid(np.stack([lamp.plane(L[:, 0], L[:, 1], u) for L, u in zip(G, h)]), tag, out)
    shade(120); new.grid(np.stack([lamp.plane(L[:, 0], L[:, 1], u) for L, u in ((tier(.60), .0130), (tier(.80), .0125), (tier(1.0), .0060), (tier(1.0), -.0040))]), RED_LENS, out); shade(255)
    if not lite:
        shade(255)
        for t in (.68, .78): L = tier(t)[:-1]; new.rod(lamp.plane(L[:, 0], L[:, 1], .0132), .0007, TAIL, out, 6, closed=True)
    C = roll(rounded(mid, m, 6)); foot, top = .7970, .8260; test = inside(C[:-1]); shade(150); q = np.linspace(1, .001, many(2, 5))[:, None]; new.grid(lamp.plane(c0[0] + (C[:, 0] - c0[0]) * q, c0[1] + (C[:, 1] - c0[1]) * q, -.0010), RED_LENS, out); shade(255)
    def span(y):
        x = np.linspace(.60, .76, 700); w = x[test(x, np.full(700, y))]; return w.min() + .003, w.max() - .003
    ys = np.linspace(top + .0045, .9000, many(9, 81)); X = np.array([span(y) for y in ys]); s = np.linspace(0, 1, many(4, 25)); ribs = 0 if lite else .0022 * np.abs(np.sin(np.linspace(0, 13 * np.pi, len(ys))))[:, None]
    new.grid(lamp.plane(X[:, :1] + (X[:, 1:] - X[:, :1]) * s, ys[:, None], .0010 + ribs), TAIL, out)                                                                 # ribbed brake cell
    ys = np.linspace(foot, top, many(2, 9)); X = np.array([span(y) for y in ys]); s = np.linspace(0, 1, many(6, 169)); ribs = 0 if lite else .0018 * np.abs(np.sin(s * np.pi * 21))
    new.grid(lamp.plane(X[:, :1] + (X[:, 1:] - X[:, :1]) * s, ys[:, None], .0014 + ribs), CREAM, out); shade(110)                                                      # white indicator let into its foot
    x0, x1 = span(top + .002); new.rod(lamp.plane(np.linspace(x0, x1, 9), top + .0022, .0018), .0016, GLOSS_BLACK, out, many(4, 8)); shade(255)

    # ------------------------------------------------ the cabin as seen from outside: cream hide under a black dash roll
    cabin = of(20, 21) & box(0, .86, .30, 1.36, -1.15, 1.70); keep = e.V[e.T[cabin].ravel(), 7].copy(); e.recolour(cabin, 20); e.V[-len(keep):, 7] = keep
    e.recolour(of(20, 21) & box(0, .80, 1.035, 1.20, -1.20, -.70), 19, 200)

    # ------------------------------------------------ badge on the boot rail, rear plate, tailpipes, door handles
    rail = on(of(CHROME) & box(0, .40, .90, 1.01, 2.60, 2.70), 1); badge(rail, .0055, .9640, .0400, .0610, BACK, 1)
    boot = on(of(PAINT) & box(0, .27, .745, .90, 2.59, 2.66), 1); plate(across(boot), 0., .8170, .2300, .0500, BACK, 1)
    e.recolour(of(MATTE_BLACK) & box(.39, .61, .30, .37, 2.38, 2.60) & (n[:, 2] > -.2), METAL, 90)
    grips = of(MATTE_BLACK) & box(.88, .99, .905, .985, -.24, .39) & (hi[k][:, 0] * np.sign(e.c[:, 0]) > -9) & (hi[k][:, 2] - lo[k][:, 2] < .7); e.recolour(grips, CHROME, 255); print("   handles", int(grips.sum()))

    # ------------------------------------------------ bright line round the side windows
    seal = of(MATTE_BLACK) & right & box(.55, .95, .95, 1.50, -1.00, 1.45) & (hi[k][:, 2] - lo[k][:, 2] > 2.); a = e.Q[seal].reshape(-1, 3); b = np.roll(e.Q[seal], -1, 1).reshape(-1, 3); print("   window seal", int(seal.sum()))
    top, low = [], []
    for z in np.linspace(-.925, 1.385, many(24, 150)):                                                                                                      # where the seal meets the paint, station by station
        w = (a[:, 2] - z) * (b[:, 2] - z) < 0; u = ((z - a[w, 2]) / (b[w, 2] - a[w, 2]))[:, None]; q = a[w] + (b[w] - a[w]) * u; q = q[q[:, 1] > 1.030]
        if len(q) > 3:
            h = q[q[:, 1] > q[:, 1].max() - .006]; top.append(h[np.argmax(h[:, 0])]); h = q[q[:, 1] < 1.075]
            if len(h): h = h[h[:, 1] < h[:, 1].min() + .006]; low.append(h[np.argmax(h[:, 0])])
    low = np.array(low); m = np.vander(low[:, 2], 4)
    for _ in range(3): fit = [np.linalg.lstsq(m[w], low[w][:, j], rcond=None)[0] for w in [np.ones(len(low), bool) if _ == 0 else np.abs(low[:, 0] - m @ fit[0]) + np.abs(low[:, 1] - m @ fit[1]) < .006] for j in (0, 1)]
    low[:, 0], low[:, 1] = m @ fit[0], m @ fit[1]
    for L, dy in ((np.array(top), -.0045), (low, .0060)):
        for _ in range(many(0, 4)): L[1:-1] = (L[:-2] + 2 * L[1:-1] + L[2:]) / 4
        new.rod(L + [.0038, dy, 0], .0058, CHROME, np.array([.93, .37, 0]), many(5, 10), flat=.6)

    if not lite:                                                                                                                                           # crisp folds; hairline faces keep the shading they had
        old = e.T.copy(); long = np.linalg.norm(e.Q - np.roll(e.Q, 1, 1), axis=2).max(1); thin = np.linalg.norm(np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]), axis=1) / np.maximum(long, 1e-9) < .0020; apollo.sharpen(e); e.T[thin] = old[thin]


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE)

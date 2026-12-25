#!/usr/bin/env python3
"""Rebuild the 1968 Cadillac Eldorado's nose and tail, whose lamps and grille were crude.

After photographs of the 1968 car: one even egg-crate grille from corner to corner with the headlamps
hidden in the dark behind its outer doors, tall clear prismatic lamps wrapped round the wing tips
that light amber, and at the back a tall ribbed red lens in a chrome frame on the end of each wing, with
a plain chrome plate on its inner side. The lamps in the back bumper are clear reversing lamps.
The red lens is tail, brake and turn signal in one, as American cars of the day had it.
The light model is made from the full one.

  python3 tools/finish-eldorado.py models/cadillac-eldorado-68-lite.car models/cadillac-eldorado-68.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, LETTERS, MATTE_BLACK, METAL, OUT, PAINT, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)
STOP = 28   # a red lens that only the brakes light
UP, DOWN, SIDE = np.array([0, 1., 0]), np.array([0, -1., 0]), np.array([1., 0, 0])
LETTERS.setdefault("6", [[(.9, .95), (.3, 1), (0, .7), (0, .2), (.2, 0), (.8, 0), (1, .2), (1, .4), (.8, .55), (.2, .55), (0, .4)]])
LETTERS.setdefault("8", [[(.2, .52), (0, .7), (0, .85), (.2, 1), (.8, 1), (1, .85), (1, .7), (.8, .52), (.2, .52), (0, .35), (0, .15), (.2, 0), (.8, 0), (1, .15), (1, .35), (.8, .52)]])


def badge(e, x0, x1, y0, y1, z0, z1):
    """Loose pieces that lie wholly inside a window: the script on the grille."""
    pick = np.flatnonzero((e.c[:, 0] > x0 - .02) & (e.c[:, 0] < x1 + .02) & (e.y > .60) & (e.y < .78) & (e.z < -2.55) & e.of(CHROME))
    _, node = np.unique(e.V[e.T[pick].ravel(), :3], axis=0, return_inverse=True); t = node.reshape(-1, 3)
    _, part = connected_components(coo_matrix((np.ones(len(t) * 2), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), shape=(node.max() + 1,) * 2), directed=False); part = part[t[:, 0]]
    out = np.zeros(len(e.T), bool)
    for j in np.unique(part):
        q = e.Q[pick[part == j]].reshape(-1, 3); a, b = q.min(0), q.max(0)
        if (a > (x0, y0, z0)).all() and (b < (x1, y1, z1)).all(): out[pick[part == j]] = True
    return out


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    if not lite:
        old = e.of; e.of = lambda *t: old(CHROME) & (np.abs(e.z) > 2.2) & (e.y < .61) & (e.y > .3)   # the bumpers: smooth plating, crisp folds
        viper.crisp(e); e.of = old

    # ------------------------------------------------ grille
    script = badge(e, -.72, -.51, .655, .722, -2.583, -2.574)
    e.drop |= e.box(-1, .783, .608, .764, -2.80, -2.5) & e.of(CHROME, METAL, HEADLAMP) & ~script
    v = np.unique(e.T[script]); e.V[v, 2] -= int(.0095 * e.k)
    centre = lambda x: np.interp(np.abs(x), [0, .40], [-2.768, -2.603]); door = lambda x: np.full(np.shape(x), -2.584)

    def across(x0, x1, y, front, w, deep, sides=(1, -1)):
        x = np.linspace(x0, x1, 2)[:, None]; z = front(x)
        shade(255); new.grid(np.concatenate([np.stack(np.broadcast_arrays(x, y + s * w / 2, z + d), -1) for s, d in ((1, .0012), (.55, 0), (-.55, 0), (-1, .0012))], 1), CHROME, OUT, sides)
        shade(150)
        for s, way in ((1, UP), (-1, DOWN)): new.grid(np.concatenate([np.stack(np.broadcast_arrays(x, y + s * w / 2, z + d), -1) for d in (.0012, deep)], 1), METAL, way, sides)

    def down(x, y0, y1, front, w, deep, sides=(1, -1)):
        y = np.array([[y0], [y1]]); z = float(front(np.array(x)))
        shade(255); new.grid(np.concatenate([np.stack(np.broadcast_arrays(x + s * w / 2, y, z + d), -1) for s, d in ((1, .0022), (.55, .001), (-.55, .001), (-1, .0022))], 1), CHROME, OUT, sides)
        shade(135)
        for s in (1, -1): new.grid(np.concatenate([np.stack(np.broadcast_arrays(x + s * w / 2, y, z + d), -1) for d in (.0022, deep)], 1), METAL, SIDE * s, sides)

    rows = np.linspace(.605, .767, 6)[1:-1]
    for y in rows: across(0, .402, y, centre, .0062, .034); across(.412, .786, y, door, .0052, .020)
    for x in (.08, .16, .24, .32): down(x, .603, .768, centre, .0050, .036)
    down(0., .603, .768, centre, .0060, .036, (1,)); down(.400, .603, .768, centre, .0066, .040)
    for x in np.linspace(.414, .784, 6)[1:-1]: down(x, .603, .768, door, .0046, .022)
    down(.414, .603, .768, door, .0050, .022)
    e.drop |= e.box(.41, .786, .60, .772, -2.5785, -2.548) & e.of(MATTE_BLACK, GLOSS_BLACK)
    # dark behind the doors, with the headlamps in it: they only show when they are on
    shade(60); new.grid(np.array([[[.405, y, -2.545], [.79, y, -2.545]] for y in (.60, .772)]), MATTE_BLACK, OUT)
    at = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), -2.551 - np.asarray(up)), -1)
    for x in (.522, .688):
        shade(35); e.dome(x, .686, .060, .060, at, .001, .007, HEADLAMP, OUT)
        a = np.linspace(0, 2 * np.pi, many(12, 40), endpoint=False); shade(70); new.rod(at(x + .064 * np.cos(a), .686 + .064 * np.sin(a), .003), .0045, METAL, OUT, many(4, 7), closed=True)

    # ------------------------------------------------ wing-tip lamps
    e.drop |= e.box(.83, .952, .602, .82, -2.70, -2.58) & e.of(CREAM)
    px = [.836, .845, .855, .865, .878, .893, .908, .925, .938, .949]; pz = [-2.600, -2.616, -2.638, -2.656, -2.672, -2.679, -2.670, -2.652, -2.626, -2.598]
    nose = lambda x, up=0.: np.interp(x, px, pz) + .010 - np.asarray(up)
    top = lambda x: np.interp(x, [.836, .840, .848, .860, .925, .937, .945, .949], [.762, .784, .800, .808, .808, .798, .782, .762])
    x = np.unique(np.r_[px, np.linspace(.836, .949, many(5, 21))]) if not lite else np.array(px)
    v = np.linspace(0, 1, many(4, 14)); face = lambda x, v, up=0.: np.stack(np.broadcast_arrays(x, .604 + (top(x) - .604) * v, nose(x, up)), -1)
    shade(150); new.grid(face(x[:, None], v[None]), CREAM, OUT)
    if not lite:                                                                          # the prisms run across, inside a clear border
        l = x[(x > .845) & (x < .941)]
        for y in np.arange(.622, .795, .0072): shade(255); new.rod(np.stack(np.broadcast_arrays(l, y, nose(l, .0002)), -1), .0009, METAL, OUT, 5)
        ring = np.r_[[(a, .616) for a in l], [(a, top(a) - .010) for a in l[::-1]]]; shade(255); new.rod(np.c_[ring, nose(ring[:, 0], .0012)], .0016, CHROME, OUT, 6, closed=True)
    edge = np.r_[[(a, .605) for a in x], [(a, top(a)) for a in x[::-1]]]; shade(255); new.rod(np.c_[edge, nose(edge[:, 0], .003)], .0046, CHROME, OUT, many(4, 9), closed=True)
    e.recolour(e.box(.93, 1.02, .44, .56, -2.6, -1.9) & e.of(AMBER, CREAM), CREAM, 150)   # cornering lamp: clear

    # ------------------------------------------------ tail lamps
    e.drop |= e.box(.785, .8885, .5625, .88, 2.42, 2.84) & e.of(CHROME, METAL, TAIL)
    yy = [.556, .580, .620, .660, .700, .740, .780, .820, .866]; zz = [2.775, 2.738, 2.676, 2.624, 2.584, 2.553, 2.526, 2.501, 2.475]
    fit = np.polyfit(yy, zz, 3); fin = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.polyval(fit, y) + .004 + np.asarray(up)), -1)
    line = lambda a, b, y: a + (b - a) * (np.asarray(y) - .560) / (.866 - .560)
    left, right = lambda y: line(.7885, .8260, y), lambda y: line(.8850, .8800, y)
    y = np.linspace(.560, .866, many(6, 22))[:, None]; u = np.array([[0., 1.]])
    shade(235); new.grid(fin(left(y) + (right(y) - left(y)) * u, y), CHROME, BACK)
    ring = np.r_[[(left(b), b) for b in y[:, 0]], [(right(b), b) for b in y[::-1, 0]]]
    shade(255); new.rod(fin(ring[:, 0], ring[:, 1], .001), .0036, CHROME, BACK, many(4, 8), closed=True)
    c = ring.mean(0); wall = np.vstack([ring, ring[:1]]); d = np.array([0, .022, .06])[:, None]
    shade(200); new.grid(np.stack(np.broadcast_arrays(wall[:, 0], wall[:, 1], fin(wall[:, 0], wall[:, 1])[:, 2] - d), -1), CHROME, np.broadcast_to(np.c_[wall - c, np.zeros(len(wall))], (3, len(wall), 3)))
    f = np.array([.562, .580, .620, .660, .700, .740, .780, .820])[:, None]; g = np.array([2.752, 2.722, 2.640, 2.566, 2.530, 2.505, 2.483, 2.458])[:, None]   # the wing's end beside it
    u = np.array([[0., 1.]]); x0 = np.interp(f, [.56, .66, .82], [.785, .786, .815]); shade(255); new.grid(np.stack(np.broadcast_arrays(x0 + (left(f) + .006 - x0) * u, f, g), -1), PAINT, BACK)
    a0, a1 = lambda y: line(.8110, .8380, y), lambda y: line(.8795, .8755, y); lo, hi = .5760, .8560
    n = many(6, 27); cut = np.linspace(lo, hi, n + 1); w = np.array([0, .06, .30, .55, .80, .95, 1.]) if not lite else np.array([0, .5, 1.])
    crown = np.interp(w, [0, .06, .5, .94, 1], [0, .0065, .0095, .0065, 0])
    for b0, b1 in zip(cut[:-1], cut[1:]):                                                 # one prism after another: the upper face glows with the tail lamp, the lower one joins in with the brakes
        for t, h, tag, tone in (((0, .10, .52), (-.0030, .0002, .0022), STOP, 235), ((.52, .90, 1.), (.0022, .0002, -.0030), TAIL, 150)):
            q = b0 + (b1 - b0) * np.array(t)[:, None]; shade(tone); new.grid(fin(a0(q) + (a1(q) - a0(q)) * w, q, .0022 + crown + np.array(h)[:, None]), tag, BACK)
    ring = np.r_[[(a0(b), b) for b in np.linspace(lo, hi, many(4, 16))], [(a1(b), b) for b in np.linspace(hi, lo, many(4, 16))]]
    shade(255); new.rod(fin(ring[:, 0], ring[:, 1], .002), .0026, CHROME, BACK, many(4, 8), closed=True)

    # ------------------------------------------------ reversing lamps in the bumper
    slot = e.box(.37, .59, .455, .512, 2.55, 2.70) & e.of(TAIL); z = float(np.percentile(e.z[slot], 95)) if slot.any() else 2.64; e.recolour(slot, CREAM, 120)
    if not lite:
        put = viper.seen(e, slot, 1); l = np.linspace(.386, .576, 13)
        for y in (.472, .483, .494): shade(255); new.rod(put(l, np.full(13, y), .0015), .0013, CHROME, BACK, 6)

    # ------------------------------------------------ the name on the boot lid
    bar = e.box(.43, .65, .64, .67, 2.2, 2.9) & ~e.of(PAINT) & (e.c[:, 0] > 0)
    if bar.any() and not lite:
        q = e.Q[bar].reshape(-1, 3); q = q[q[:, 2] > np.median(q[:, 2]) - .02]; mid = (q.max(0) + q.min(0)) / 2; m = np.c_[q[:, :2] - mid[:2], np.ones(len(q))]
        k = np.linalg.lstsq(m, q[:, 2], rcond=None)[0]; k[2] += (q[:, 2] - m @ k).max()
        e.write("ELDORADO", lambda x, y: (mid[0] + x, mid[1] + y, k[0] * x + k[1] * y + k[2] + .0004), .0125, .0085, .0095, .0012, GLOSS_BLACK, BACK)

    # ------------------------------------------------ number plates
    for way, y0, y1, zc in ((OUT, .349, .458, -2.7015), (BACK, .378, .497, 2.708)):
        s = e.box(-1, .15, y0 - .01, y1 + .01, *((-2.72, -2.68) if way[2] < 0 else (2.64, 2.73))) & e.of(CREAM)
        if not s.any(): print("no plate", way); continue
        q = e.Q[s].reshape(-1, 3); m = np.linalg.lstsq(np.c_[q[:, 1] - (y0 + y1) / 2, np.ones(len(q))], q[:, 2], rcond=None)[0]; e.drop |= s
        e.plate((y0 + y1) / 2, m[1], m[0], 0., .118, (y1 - y0) / 2, "ELDO 68", way, size=(.017, .052, .009))
        shade(255)


if __name__ == "__main__":
    for name in names: finish(name, build, 99)

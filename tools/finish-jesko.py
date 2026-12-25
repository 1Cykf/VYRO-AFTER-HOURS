#!/usr/bin/env python3
"""Finish the Koenigsegg Jesko Sadair's Spear's nose and tail.

After photographs of the car: behind, a red band that hooks round a dark smoked tray, with a ribbed
clear bar in the middle of it; the band is the tail and brake lamp and never the indicator, which is
the bar. Black exhaust housing with a bright inner line, black plate, plain red
reflectors. In front, a white light line round the foot of a black lamp, dark reflectors inside it
and fine fins above; the line turns amber as the indicator. Honeycomb in the intakes. The light
model is made from the full one.

  python3 tools/finish-jesko.py models/koenigsegg-jesko-lite.car models/koenigsegg-jesko.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, LETTERS, MATTE_BLACK, METAL, ORANGE, OUT, RED_LENS, TAIL, finish  # noqa: E402

STOP = 28   # a red lens that only the brakes light


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


ghost = load("ghost", "finish-ghost.py"); apollo = ghost.apollo; along = apollo.along
FONT = {**LETTERS, "J": [[(1, 1), (1, .18), (.8, 0), (.2, 0), (0, .18)]], "I": [[(.5, 0), (.5, 1)]], "'": [[(.5, 1), (.4, .78)]],
        "K": [[(0, 0), (0, 1)], [(1, 1), (0, .42)], [(.32, .6), (1, 0)]]}
# the head lamp lies on this plane: origin, then across, up the slope, outwards
O, AXES = np.array([.80359, .60169, -1.77629]), np.array([[.998606, -.044570, .028292], [0, .535928, .844264], [.052791, .843087, -.535180]])


def soft(line, n, times=6):
    """A polyline with even points and its corners eased."""
    p = along(np.array(line, float), n)
    for _ in range(times): p[1:-1] = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
    return p


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b; right = e.c[:, 0] > 0; k = ghost.pieces(e)
    lo, hi = np.full((k.max() + 1, 3), 9.), np.full((k.max() + 1, 3), -9.); size = np.bincount(k)
    for j in range(3): np.minimum.at(lo[:, j], k, e.Q[..., j].min(1)); np.maximum.at(hi[:, j], k, e.Q[..., j].max(1))
    def part(tag, a, b, near=.006):
        """The piece of this finish with this extent (right side), and its twin."""
        out = np.zeros(len(k), bool)
        for A, B in ((a, b), ((-b[0], a[1], a[2]), (-a[0], b[1], b[2]))): out |= ((np.abs(lo - A).max(1) < near) & (np.abs(hi - B).max(1) < near))[k]
        out &= of(tag); assert (out & right).any() and (out & ~right).any(), (tag, a); return out
    def seen(sel, s, up=0.):
        """Points (x, y) laid on what shows from behind (s = 1) or in front (-1)."""
        f = apollo.lookup(e.Q[sel], s)
        def put(x, y, u=0.): x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); return np.stack([x, y, f(np.stack([x, y], -1)) + s * (up + np.asarray(u))], -1)
        return put
    def words(put, text, cx, cy, h, w, gap, r, slant, tag, way, sides=(1,)):
        x = cx - (len(text) * (w + gap) - gap) / 2
        for ch in text:
            for line in FONT.get(ch, []): p = along(np.array(line, float), many(5, 16)); new.rod(put(x + p[:, 0] * w + slant * (p[:, 1] - .5) * h, cy + (p[:, 1] - .5) * h), r, tag, way, many(4, 8), sides, flat=.7)
            x += w + gap

    # ------------------------------------------------ tail lamps
    band = part(TAIL, (.582, .646, 1.814), (.887, .728, 2.177)); tray = part(CHROME, (.595, .645, 1.840), (.882, .729, 2.061)); bar = part(CHROME, (.664, .678, 1.888), (.823, .708, 2.104))
    e.recolour(band, STOP, 235); e.recolour(tray, GLOSS_BLACK, 130); e.recolour(bar, CREAM, 255)
    up = e.c[:, 1] * .8 - e.c[:, 2] * .6; col = np.round(e.X * 100).astype(int)                                              # a dark foot under the bar keeps the amber clear of the red
    for i in np.unique(col[bar]): m = bar & (np.abs(col - i) <= 1); a, b = up[m].min(), up[m].max(); e.recolour(bar & (col == i) & (up < a + .34 * (b - a)), GLOSS_BLACK, 120)
    way = np.array([.10, .45, .89]); way /= np.linalg.norm(way)
    guide = soft([(.838, .7225), (.852, .712), (.8675, .698), (.8725, .688), (.863, .6795), (.832, .6735), (.780, .667), (.720, .6605), (.680, .6595), (.645, .6625), (.612, .669), (.597, .6695)], many(26, 160), many(1, 10))
    p = seen(band & right, 1, .0012)(guide[:, 0], guide[:, 1]); p = p[np.abs(p[:, 2]) < 8]                                     # the light guide in the band is the tail lamp
    for _ in range(many(1, 8)): p[1:-1, 2] = np.maximum(p[1:-1, 2], (p[:-2, 2] + p[2:, 2]) / 2)
    new.rod(p, .0052, TAIL, way, many(5, 12), flat=.55)
    if not lite:                                                                                                              # fine ribs across the clear bar
        q = e.Q[bar & right]; m = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); old = e.V[e.T[bar & right], 3:6].mean(1); q = q[(old * [0, .6, .8]).sum(1) > .30 * np.maximum(np.linalg.norm(old, axis=1), 1)]
        a, b = q.reshape(-1, 3), np.roll(q, -1, 1).reshape(-1, 3)
        for x in np.linspace(.676, .814, 34):
            w = (a[:, 0] - x) * (b[:, 0] - x) < 0; u = ((x - a[w, 0]) / (b[w, 0] - a[w, 0]))[:, None]; l = a[w] + (b[w] - a[w]) * u
            if len(l) > 3: l = l[np.argsort(l[:, 2] * .6 - l[:, 1] * .8)]; l = l[np.r_[True, np.linalg.norm(np.diff(l, axis=0), axis=1) > .0004]]; new.rod(l + way * .0001, .00045, GLOSS_BLACK, way, 5)
    e.recolour(part(TAIL, (.395, .366, 2.107), (.526, .392, 2.133), .008), RED_LENS, 255)
    small = of(TAIL) & box(.39, .53, .36, .40, 2.09, 2.14); e.recolour(small, RED_LENS, 255)

    # ------------------------------------------------ exhaust, plate, badge
    pipe = of(METAL) & box(0, .20, .465, .585, 2.06, 2.33); e.recolour(pipe, GLOSS_BLACK, 255); m = e.V[e.T, 3:6].mean(1); arm = e.c - [0, .5275, 0]                # what faces its own middle is the inside
    inner = pipe & (((m[:, 0] * arm[:, 0] * .4 + m[:, 1] * arm[:, 1]) < 0) | (np.abs(e.c[:, 0]) < .012)) & (np.abs(arm[:, 1]) < .036) & (e.X < .170); e.recolour(inner, MATTE_BLACK, 40)
    e.recolour(of(CHROME) & box(0, .14, .57, .61, 2.02, 2.19), METAL, 225)
    half = [(0, .5585), (.126, .5585), (.1605, .5285), (.126, .4965), (0, .4965)]; loop = np.array(half + [(-x, y) for x, y in half[-2:0:-1]]); loop = soft(np.vstack([loop, loop[:1]]), many(40, 220), many(1, 4))[:-1]
    z = seen(pipe, 1)(loop[:, 0] * 1.05, .5275 + (loop[:, 1] - .5275) * 1.12)[:, 2]; z = np.where((z > 2.24) & (z < 2.4), z, np.median(z))
    for _ in range(12): z = (np.roll(z, 1) + 2 * z + np.roll(z, -1)) / 4
    new.rod(np.c_[loop, z + .001], .0019, METAL, BACK, many(4, 8), (1,), closed=True)
    e.drop |= (size[k] < 60) & box(.40, .61, .500, .590, 2.08, 2.16) & ~of(0)                                                 # scraps left hanging where the badge was
    shade(255)
    plate = seen(of(14) & box(0, .17, .31, .42, 2.10, 2.20), 1, .0012); words(plate, "JESKO", 0, .371, .046, .040, .013, .0026, .30, METAL, BACK)
    l = soft([(-.158, .338), (.158, .338), (.158, .404), (-.158, .404), (-.158, .338)], many(30, 120), 1); new.rod(plate(l[:, 0], l[:, 1]), .0011, METAL, BACK, many(4, 6), (1,))

    shade(60); new.grid(np.stack(np.broadcast_arrays(np.array([[.855], [.924]]), np.array([[.262, .628]]), 1.8035), -1), MATTE_BLACK, BACK); shade(255)   # closes the gaps at the ends of the side louvres

    # ------------------------------------------------ head lamps, laid out on their own plane
    line = of(HEADLAMP) & box(.72, .88, .52, .66, -1.90, -1.66); assert line.any(); e.drop |= line
    e.drop |= of(CHROME) & box(.855, .875, .68, .71, -1.60, -1.53); e.drop |= of(MATTE_BLACK) & (size[k] < 60) & box(.80, .862, .630, .692, -1.672, -1.572)
    bowls = of(CHROME) & box(.75, .855, .53, .63, -1.77, -1.61); e.recolour(bowls, METAL, 105)
    floor = right & ~of(0, HEADLAMP) & ~e.drop & box(.70, .90, .50, .76, -2.0, -1.45); f = apollo.lookup((e.Q[floor] - O) @ AXES.T, 1); N = AXES[2]
    def at(u, v, w): u, v, w = np.broadcast_arrays(*(np.asarray(a, float) for a in (u, v, w))); return O + np.stack([u, v, w], -1) @ AXES
    c = soft([(.0595, .101), (.0580, .045), (.0550, -.012), (.0300, -.055), (-.0040, -.1035), (-.0330, -.1135), (-.0560, -.0980), (-.0622, -.0770), (-.0540, -.0400), (-.0430, .0060), (-.0330, .0480)], many(30, 170), many(1, 5))
    t = np.gradient(c, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); side = np.c_[-t[:, 1], t[:, 0]]; s = np.linspace(0, 1, len(c)); w = np.interp(s, [0, .62, .75, 1], [.0060, .0062, .0052, .0030])
    b = np.linspace(-1, 1, many(3, 9)); g = c[:, None] + side[:, None] * (w[:, None] * b)[..., None]; shade(255)
    new.grid(at(g[..., 0], g[..., 1], -.0072 + .0022 * np.sqrt(np.maximum(0, 1 - b ** 2 * .98))), CREAM, N)                    # white light line, and the indicator
    for d in (-1, 1): m = c + side * (w[:, None] * 1.12) * d; new.rod(at(m[:, 0], m[:, 1], -.0076), .0011, GLOSS_BLACK, N, many(4, 6))
    fins = many(5, 10)
    for i, u in enumerate(np.linspace(.014, .050, fins)):                                                                     # fine fins above the reflectors
        v = np.linspace(.116, np.interp(u, [.004, .050], [.140, .186]), many(3, 14)); h = f(np.stack([np.full_like(v, u), v], -1)); h = np.where(np.abs(h) < .05, h, -.026); h = np.full_like(h, np.median(h))
        shade(255); new.grid(at(u, np.stack([v, v]), np.stack([h - .004, h + .005])), GLOSS_BLACK, AXES[0]); new.grid(at(u + .0012, np.stack([v, v]), np.stack([h - .004, h + .005])), GLOSS_BLACK, AXES[0])
        shade(150); new.rod(at(u + .0006, v, h + .0052), .0008, METAL, N, many(4, 6)); shade(255)
        if not lite: a, q = np.linspace(0, 2 * np.pi, 9), np.linspace(np.pi / 2, .001, 4)[:, None]; new.grid(at(u + .0006 + .0015 * np.sin(q) * np.cos(a), .1115 + .0015 * np.sin(q) * np.sin(a), h[0] + .005 + .001 * np.cos(q)), METAL, N)
    for x, y, half in ((.7915, .5600, .017), (.8170, .6050, .017)):                                                           # an LED bar across each reflector
        put = seen(bowls & right & box(x - .04, x + .04, y - .03, y + .03, -1.8, -1.6), -1); zc = np.median(put(np.linspace(x - half, x + half, 9), y)[:, 2]); a = np.linspace(-1, 1, many(4, 13)); q = np.linspace(0, 2 * np.pi, many(6, 13))
        new.grid(np.stack(np.broadcast_arrays(x + a[:, None] * half, y + .0042 * np.cos(q) * (1 - .3 * a[:, None] ** 4), zc - .006 - .004 * np.sin(q)), -1), HEADLAMP, OUT)
        l = np.array([(x + half * 1.12 * np.cos(r), y + .0072 * np.sin(r)) for r in np.linspace(0, 2 * np.pi, many(12, 40), endpoint=False)]); new.rod(np.c_[l, np.full(len(l), zc - .0055)], .0013, GLOSS_BLACK, OUT, many(4, 8), closed=True)

    # ------------------------------------------------ honeycomb in the intakes
    for zone, pitch in ((box(0, .36, .16, .24, -1.94, -1.92), .0125), (box(.55, .73, .195, .325, -1.92, -1.83), .0125)):
        old = zone & of(GLOSS_BLACK); q = np.abs(e.Q[old].reshape(-1, 3) * [1, 1, 0]) + e.Q[old].reshape(-1, 3) * [0, 0, 1]; tree = cKDTree(q[:, :2]); m = np.linalg.lstsq(np.c_[np.ones(len(q)), q[:, :2]], q[:, 2], rcond=None)[0]; e.drop |= old
        if lite: pitch *= 2.6
        lo2, hi2 = q[:, :2].min(0), q[:, :2].max(0); hexa = np.linspace(0, 2 * np.pi, 6, endpoint=False) + np.pi / 6; shade(120)
        for row, y in enumerate(np.arange(lo2[1], hi2[1] + pitch, pitch * .866)):
            for x in np.arange(lo2[0] + (row % 2) * pitch / 2, hi2[0] + pitch, pitch):
                if tree.query((x, y))[0] > pitch * .62: continue
                l = np.c_[x + pitch / np.sqrt(3) * np.cos(hexa), y + pitch / np.sqrt(3) * np.sin(hexa)]; new.rod(np.c_[l, m[0] + l @ m[1:]], .0011, METAL, OUT, many(3, 4), closed=True)
        shade(255)

    if not lite:                                                                                                              # crisp folds; hairline faces keep the shading they had
        old = e.T.copy(); long = np.linalg.norm(e.Q - np.roll(e.Q, 1, 1), axis=2).max(1); thin = np.linalg.norm(np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]), axis=1) / np.maximum(long, 1e-9) < .0020; apollo.sharpen(e); e.T[thin] = old[thin]
        pick = e.T[of(14)]; key = np.c_[np.round(e.V[pick.ravel(), :3] / e.k * 6000), np.round(e.V[pick.ravel(), 3:6] / 3000)].astype(int); _, node = np.unique(key, axis=0, return_inverse=True); node = node.ravel()   # even out the carbon's reflections, not its folds
        a = np.bincount(node); g = np.stack([np.bincount(node, e.V[pick.ravel(), 3 + j]) / a for j in range(3)], 1); g /= np.maximum(np.linalg.norm(g, axis=1), 1e-9)[:, None]; F = node.reshape(-1, 3); I, J = np.r_[F[:, 0], F[:, 1], F[:, 2]], np.r_[F[:, 1], F[:, 2], F[:, 0]]; I, J = np.r_[I, J], np.r_[J, I]
        for _ in range(14):
            near = (g[I] * g[J]).sum(1) > .88; h = g.copy()
            for j in range(3): h[:, j] += np.bincount(I[near], g[J[near], j], len(g)) * .5
            g = h / np.maximum(np.linalg.norm(h, axis=1), 1e-9)[:, None]
        v = e.V[pick.ravel()].copy(); v[:, 3:6] = np.round(g[node] * 32767); v, i = np.unique(v, axis=0, return_inverse=True); T = e.T.copy(); T[of(14)] = i.reshape(-1, 3) + len(e.V); e.T, e.V = T, np.concatenate([e.V, v])


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE)

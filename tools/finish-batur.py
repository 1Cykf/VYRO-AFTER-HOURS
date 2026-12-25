#!/usr/bin/env python3
"""Finish the Bentley Mulliner Batur.

Three proper projector lamps under a white light strip that turns amber for the
indicator, crossed-wire mesh in the lower intakes, the winged B front and rear,
bright strakes in the fender vents, a body-coloured rear bumper over the black
diffuser, slim layered tail lamps with their own amber cells, a full-width
plate. The light model is made from the full one.

  python3 tools/finish-batur.py models/bentley-batur-lite.car models/bentley-batur.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from cabin_parts import flying_b  # noqa: E402
from car_ends import (AMBER, BACK, CHROME, CREAM, GLASS, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL, ellipse, finish)  # noqa: E402
spec = importlib.util.spec_from_file_location("apollo", os.path.join(HERE, "finish-apollo.py")); apollo = importlib.util.module_from_spec(spec); spec.loader.exec_module(apollo)
lookup, along, sharpen = apollo.lookup, apollo.along, apollo.sharpen

CALIPER, HOLLOW = 16, 27
EDGE, FLOOR = lambda x, y: x - np.interp(y, [.45, .50, .60, .66], [.897, .866, .851, .838]), lambda x, y: y - .4545      # where the bumper's paint stops


def sheet(q, s, order=3):
    """Smooth z(x, y) lying on the outermost of these triangles; s = -1 for the nose, 1 for the tail."""
    p = q.reshape(-1, 3); p = np.c_[np.abs(p[:, 0]), p[:, 1], p[:, 2]]; c = p.mean(0); F = lambda x, y: np.stack([((x - c[0]) * 4) ** i * ((y - c[1]) * 4) ** j for i in range(order + 1) for j in range(order + 1 - i)], -1)
    X, w = F(p[:, 0], p[:, 1]), np.ones(len(p))
    for _ in range(15): g, *_ = np.linalg.lstsq(X * w[:, None], p[:, 2] * w, rcond=None); e = (p[:, 2] - X @ g) * s; w = np.where(e < -.004, .03, 1.)
    print("   sheet", len(q), "worst poke", round(float(e.max()), 4)); return lambda x, y: F(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))) @ g


def cut(e, sel, line):
    """Split the chosen triangles where line(x, y) changes sign, so a colour can end on a clean edge."""
    V = e.V.astype(float); T = e.T[sel]; p = V[T, :3] / e.k; f = line(np.abs(p[..., 0]), p[..., 1]); s = f > 0; cross = s.any(1) & ~s.all(1); idx = np.flatnonzero(sel)[cross]; new, tri = [], []; n = len(V)
    for t, g in zip(T[cross], f[cross]):
        lone = [i for i in range(3) if (g > 0).sum() == 1 and g[i] > 0 or (g > 0).sum() == 2 and g[i] <= 0][0]; a, b, c = t[lone], t[(lone + 1) % 3], t[(lone + 2) % 3]; ga, gb, gc = g[lone], g[(lone + 1) % 3], g[(lone + 2) % 3]
        ab, ac = (V[a] + (V[o] - V[a]) * ga / (ga - go) for o, go in ((b, gb), (c, gc))); i, j = n + len(new), n + len(new) + 1; new += [ab, ac]; tri += [(a, i, j), (i, b, c), (i, c, j)]
    if not new: return
    old = np.ones(len(e.T), bool); old[idx] = False; e.V = np.concatenate([e.V, np.round(new).astype(e.V.dtype)]); e.T = np.concatenate([e.T[old], np.array(tri)]); drop = np.r_[e.drop[old], np.zeros(len(tri), bool)]
    e.P, e.tag = e.V[:, :3] / e.k, e.V[e.T[:, 0], 6].copy(); e.Q = e.P[e.T]; e.c = e.Q.mean(1); e.X, e.y, e.z = np.abs(e.c[:, 0]), e.c[:, 1], e.c[:, 2]; e.drop = drop; print("   cut", len(idx))


def build(e):
    for line in (EDGE, FLOOR): cut(e, e.of(GLOSS_BLACK) & e.box(0, .95, .38, .74, 1.8, 2.5), line)
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; front, rear = e.z < -1.5, e.z > 1.5; many = lambda a, b: a if lite else b
    up = np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]); up /= np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-12); right = e.c[:, 0] > 0

    # ------------------------------------------------ headlamps
    top = np.interp(e.X, [.60, .93], [.648, .705]); lamp = box(.57, .945, .555, .72, -2.35, -1.85); strip = lamp & of(HEADLAMP) & (e.y > top - .010); e.recolour(strip, CREAM)
    bars = lamp & of(HEADLAMP) & ~strip; eyes = ((.6225, .6135, .0275, .0205), (.7020, .6170, .0400, .0300), (.7900, .6370, .0265, .0205))
    for cx, cy, rx, ry in eyes:
        near = ((e.X - cx) / (rx * 1.28)) ** 2 + ((e.y - cy) / (ry * 1.28)) ** 2 < 1; old = lamp & near & of(CHROME, HEADLAMP); face = e.Q[old & right & (up[:, 2] < -.3)]; z = np.sort(face[..., 2].ravel()); front_z = z[int(len(z) * .04)]
        g = np.linalg.lstsq(np.c_[np.ones(len(face) * 3), face.reshape(-1, 3)[:, :2]], face.reshape(-1, 3)[:, 2], rcond=None)[0]; lean = np.clip(g[1], -.2, .9)
        e.drop |= old | (lamp & near & of(GLOSS_BLACK, MATTE_BLACK, METAL)); at = e.at(lambda x, y: front_z + lean * (np.asarray(x) - cx) * .6, OUT); o = lambda f, n=72: ellipse(cx, cy, rx * f, ry * f, many(18, n), 3.0); r = lambda f, n=64: ellipse(cx, cy, ry * f, ry * f, many(16, n))
        shade(90); e.dish(o(1.24), (cx, cy), at, .004, GLOSS_BLACK, OUT, 4, .014); shade(255)
        e.wall(o(1.10), at, .002, -.013, METAL, OUT, .97); e.rim(o(1.09), at, .002, .0026, CHROME, OUT)                       # squared bezel
        shade(150); e.dish(o(1.03), (cx, cy), at, .008, METAL, OUT, 6, .004); shade(255)
        for f in () if lite else (.99, .92): e.rim(r(f), at, -.0045, .0009, CHROME, OUT)
        e.wall(r(.86), at, -.003, -.012, GLOSS_BLACK, OUT, .96); e.rim(r(.84), at, -.002, .0016, CHROME, OUT); e.dome(cx, cy, ry * .78, ry * .78, at, -.010, .0105, HEADLAMP, OUT, many(11, 41))
    e.recolour(bars, HEADLAMP, 190)

    if lite:      # thinned out, the strip would break up: one bar instead
        q = e.Q[strip & right].reshape(-1, 3); x = np.linspace(q[:, 0].min() + .004, q[:, 0].max() - .004, 8); near = [q[np.abs(q[:, 0] - i) < .03] for i in x]; e.drop |= strip
        new.rod(np.array([(i, np.interp(i, [.60, .93], [.651, .7045]), np.interp(i, x, np.poly1d(np.polyfit(x, [n[:, 2].min() for n in near], 2))(x)) - .002) for i in x]), .0048, CREAM, OUT, 6)

    # ------------------------------------------------ nose
    e.recolour(front & of(CALIPER) & box(0, .02, .30, .62, -2.6, -2.0), GLOSS_BLACK); e.recolour(front & of(CALIPER) & box(.02, .53, .30, .62, -2.6, -1.9), CALIPER, 150)      # black spine, red behind the frames
    e.recolour(of(METAL) & box(0, .56, .76, .81, -2.3, -2.0), MATTE_BLACK, 60)
    dark = front & of(GLOSS_BLACK, MATTE_BLACK) & (up[:, 2] * np.sign((e.V[e.T, 5].mean(1)) * up[:, 2] + 1e-9) < -.25); free = e.openings(front & box(0, .97, .14, .47, -2.6, -1.6))
    for x0, x1, y0, y1, keep in ((.0, .705, .165, .425, lambda x, y: y < np.interp(x, [0, .45, .50, .60, .66, .71], [.262, .270, .285, .375, .405, .422])), (.705, .905, .240, .428, lambda x, y: np.hypot(x - .778, y - .294) > .022)):
        s = dark & right & (e.X > x0) & (e.X < x1) & (e.y > y0) & (e.y < y1); s &= keep(e.X, e.y) if x0 < .5 else True; f = sheet(e.Q[s], -1); e.diamonds(e.at(f, OUT), (x0, x1), (y0, y1), many(.034, .0170), .0014, OUT, lambda x, y, keep=keep: free(x, y) & keep(x, y), METAL, 150, .80)

    # ------------------------------------------------ winged B's
    for zone, span, way, name in ((front & box(0, .092, .615, .662, -2.6, -2.2), .172, OUT, "front"), (rear & box(0, .092, .79, .860, 2.35, 2.5), .172, BACK, "rear")):
        patch = zone & of(MATTE_BLACK); q = e.Q[patch].reshape(-1, 3); z = (q[:, 2].min() if way is OUT else q[:, 2].max()); a = np.linalg.lstsq(np.c_[np.ones(len(q)), q[:, 1], q[:, 0] ** 2], q[:, 2], rcond=None)[0]; slope = float(np.clip(a[1], -.3, 1.3)); mid = q[np.abs(q[:, 0]) < .05]; poke = ((mid[:, 2] - slope * mid[:, 1]) * way[2]).max(); e.recolour(patch, GLOSS_BLACK, 120)
        u = np.array([0, 1, slope]) / np.hypot(1, slope); r = np.array([-1. if way is OUT else 1., 0, 0]); R = np.stack([r, u, np.cross(r, u)], 1); cy = (q[:, 1].min() + q[:, 1].max()) / 2 + .006; at = np.array([0, cy, slope * cy + way[2] * (poke + .002)]); print("   badge", name, at.round(3), round(float(slope), 3))
        metal, disc, _ = flying_b(span); e.solid(metal, at, R, CHROME); e.solid(disc[:2], at, R, GLOSS_BLACK); f = lambda x, y: at + (np.stack(np.broadcast_arrays(x, y, np.full(np.shape(x), .0024 * span / .08)), -1)) @ R.T; w = .0036 * span / .08
        for l in ([(-.8, -1), (-.8, 1), (.4, 1), (.8, .65), (.8, .4), (.4, .06), (-.8, .06)], [(.4, .06), (.95, -.3), (.95, -.7), (.5, -1), (-.8, -1)]): l = np.array(l) * w; new.rod(f(l[:, 0], l[:, 1]), .00055 * span / .08, CHROME, way, many(4, 8), (1,))

    # ------------------------------------------------ fender vents: a bright blade and strakes
    side = box(.6, 1.2, .24, .52, -1.03, -.86) & right & (e.X > .85); q = e.Q[side][..., [2, 1, 0]]; wing = lookup(q, 1); S = np.array([1., 0, 0])
    p = along([(-1.0000, .2640), (-.9450, .3640), (-.8880, .4700)], many(6, 24)); x = wing(p + [-.004, .002]); x = np.where(x > .5, x, np.median(x[x > .5])); g = np.polyfit(p[:, 1], x, 2); new.rod(np.c_[np.polyval(g, p[:, 1]) + .001, p[:, 1], p[:, 0]], .0042, CHROME, S, many(5, 10))
    for y in np.linspace(.315, .425, many(3, 6)):
        a, b = np.interp(y, [.264, .364, .470], [-1.0, -.945, -.888]) + .006, np.interp(y, [.262, .36, .39, .48], [-1.0, -.902, -.883, -.884]) - .006; new.rod(np.array([(np.polyval(g, y) - .004 - .006 * i, y + .004 * i, a + (b - a) * i) for i in np.linspace(0, 1, 5)]), .0026, METAL, S, many(5, 8))

    # wheel centres: black with a B, not brake-caliper red
    for z0, y0, x0 in ((-1.5105, .362, .949), (1.3405, .373, .922)):
        e.recolour(of(CALIPER) & (e.X > .905) & (np.hypot(e.y - y0, e.z - z0) < .036) & (np.abs(e.X - x0) < .012), GLOSS_BLACK); a = np.linspace(0, 2 * np.pi, many(14, 48), endpoint=False)
        new.rod(np.c_[np.full(len(a), x0 - .001), y0 + .0285 * np.cos(a), z0 + .0285 * np.sin(a)], .0016, CHROME, S, many(5, 8), closed=True)
        if lite: continue
        for sx in (1, -1):
            for l in ([(-.8, -1), (-.8, 1), (.4, 1), (.8, .65), (.8, .4), (.4, .06), (-.8, .06)], [(.4, .06), (.95, -.3), (.95, -.7), (.5, -1), (-.8, -1)]): l = np.array(l) * .0125; new.rod(np.c_[np.full(len(l), sx * (x0 + .0012)), y0 + l[:, 1], z0 - sx * l[:, 0]], .0016, CHROME, S * sx, 6, (1,))

    # ------------------------------------------------ rear bumper in body colour, black only below
    skin = rear & of(GLOSS_BLACK) & box(0, .93, .4545, .676, 1.85, 2.5) & (EDGE(e.X, e.y) < 0); z = lookup(e.Q[skin & right], 1); q = np.c_[e.X[skin], e.y[skin]]; outer = np.zeros(len(e.X), bool); outer[np.flatnonzero(skin)[z(q) - e.z[skin] < .012]] = True; e.recolour(outer, PAINT); print("   bumper", int(outer.sum()))
    e.recolour(rear & of(TAIL) & box(.58, .79, .41, .455, 1.9, 2.5), RED_LENS); e.recolour(rear & of(MATTE_BLACK) & box(.44, .82, .30, .43, 1.9, 2.5), MATTE_BLACK, 50)

    # ------------------------------------------------ tail lamps
    old = rear & of(TAIL) & box(.38, .93, .79, .88, 1.8, 2.5); hull = e.Q[old & right & (up[:, 2] * np.sign(e.V[e.T, 5].mean(1) * up[:, 2] + 1e-9) > .0)]; face = lookup(hull, 1); e.recolour(old, RED_LENS, 110); e.recolour(old & (e.y < .8345), HOLLOW, 150)

    def on(line, n, lift, tail=0.):
        """A line laid on the lamp, a little proud of it."""
        p = along(line, n); z = face(p); ok = z > 0; z = np.interp(np.arange(n), np.flatnonzero(ok), z[ok]); g = np.polyfit(np.linspace(-1, 1, n), z, 5 if n > 12 else 3); f = np.polyval(g, np.linspace(-1, 1, n)); return np.c_[p, f + max(0, (z - f).max()) + lift]
    new.rod(on([(.418, .8465), (.440, .8555), (.500, .8580), (.700, .8575), (.850, .8545), (.895, .8465)], many(12, 60), .0012), .0036, TAIL, BACK, many(5, 10))      # the light line round the top
    new.rod(on([(.418, .8400), (.480, .8385), (.700, .8370), (.880, .8405)], many(10, 50), .0010), .0024, TAIL, BACK, many(5, 10))
    if not lite: new.rod(on([(.430, .8478), (.700, .8480), (.885, .8468)], 50, .0002), .0008, METAL, BACK, 5)
    cells = np.linspace(.500, .735, many(6, 13))
    for a, b in zip(cells[:-1], cells[1:]):                                                                                 # amber cells of their own, below the red
        s, v = np.meshgrid(np.linspace(a + .0018, b - .0018, 4), np.array([.8120, .8145, .8265, .8290]), indexing="ij"); z = face(np.stack([s, v], -1)); z = np.where(z > 0, z, z.max()); bump = np.array([[0, 0, 0, 0], [0, 1, 1, 0], [0, 1, 1, 0], [0, 0, 0, 0]]) * .003; new.grid(np.stack([s, v, np.full_like(z, z.max()) + .0015 + bump], -1), AMBER, BACK)
    s, v = np.meshgrid(np.linspace(.742, .775, 4), np.array([.8165, .8225, .8285]), indexing="ij"); z = face(np.stack([s, v], -1)); new.grid(np.stack([s, v, np.full_like(z, z.max()) + .003], -1), HEADLAMP, BACK)      # reversing lamp

    # ------------------------------------------------ plate
    blank = of(CREAM) & rear & box(0, .16, .49, .69, 2.3, 2.45); q = e.Q[blank]; q = q[np.abs(up[blank][:, 2]) > .5].reshape(-1, 3); z0 = np.median(q[:, 2]); e.drop |= blank; at = lookup(e.Q[rear & right & ~blank & (up[:, 2] ** 2 > .05) & box(0, .32, .48, .68, 2.2, 2.5)], 1)
    x = np.linspace(.005, .25, 12); Z = np.stack([at(np.c_[x, np.full(12, y)]) for y in (.525, .580, .635)]); bend = max(0., float(-np.polyfit(x ** 2, Z.max(0), 1)[0])); tilt = float(np.clip(np.polyfit([.525, .580, .635], Z.mean(1), 1)[0], -.4, .1)); need = (Z - tilt * (np.array([.525, .580, .635]) - .58)[:, None] + bend * x ** 2).max(); print("   plate", round(float(z0), 3), round(float(need), 3), round(tilt, 3), round(bend, 3))
    e.plate(.580, need + .003, tilt, bend, .245, .054, "BATUR", BACK, size=(.044, .066, .016))
    if not lite: sharpen(e)


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE, (.72, .30, 1.12, -1.0, 1.2))

"""Smooth lofted coachwork shared by the generated classic cars.

A body is one sheet splined through guide curves. Openings and shut lines are
cut into the finished sheet, so highlights run across panels without creases.
"""
import os
import struct

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree

import car_sculpt
from car_sculpt import CHROME, MATTE_BLACK, rot_matrix

CLEAR = 23  # see-through glass, drawn in its own blended pass


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def curve(pairs):
    p = np.array(pairs, float)
    return CubicSpline(p[:, 0], p[:, 1], bc_type="natural")


def end_round(d, length, p):
    """1 well inside the body, falling to 0 along a superellipse at its tip."""
    t = np.clip(1 - d / length, 0, 1)
    return (1 - t ** p) ** (1 / p)


def spread_stations(n, nose, tail, tip=.50, pull=.62):
    """Stations crowd toward both tips, where the skin turns end-on."""
    a = np.linspace(0, 1, n)
    z = nose + (tail - nose) * (a - pull * np.sin(2 * np.pi * a) / (2 * np.pi))
    for sgn, end in ((1, nose), (-1, tail)):
        d = (z - end) * sgn
        near = d < tip
        z[near] = end + sgn * tip * (1 - np.cos(d[near] / tip * np.pi / 2))
    return np.unique(np.round(z, 6))


def sheet(z, v, guides):
    """Surface points over the stations z and section parameters v."""
    g = guides(z)
    out = np.zeros((len(z), len(v), 3))
    for i in range(len(z)):
        q = g[i]
        d = np.linalg.norm(np.diff(q, axis=0), axis=1) ** .5
        t = np.concatenate([[0], np.cumsum(np.maximum(d, 1e-5))]); t /= t[-1]
        # Level across the centreline, above and below.
        out[i, :, :2] = CubicSpline(t, q, bc_type=((1, np.array([max(q[1, 0], 1e-6) / t[1], 0.])), (1, np.array([-max(q[-2, 0], 1e-6) / (1 - t[-2]), 0.]))))(v)
    out[:, 0, 0] = out[:, -1, 0] = 0
    out[..., 2] = z[:, None]
    return out


def normals_of(P):
    du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1)
    n = np.cross(du, dv)
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)


def skin(z, v, guides, relief=None, over=1, mould=None):
    """Loft the half body, emboss its relief, and thin it back to density."""
    P = sheet(z, v, guides)
    if mould is not None:
        P = mould(P)
    N = normals_of(P)
    if relief is not None:
        P = P + N * relief(P)[..., None]
    P[:, 0, 0] = P[:, -1, 0] = 0
    N = normals_of(P)
    N[:, 0, 0] = N[:, -1, 0] = 0
    N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-12)
    return grid_sheet(P[::over, ::over], N[::over, ::over])


def grid_sheet(P, N=None):
    if N is None:
        N = normals_of(P)
    nu, nw = P.shape[:2]
    idx = np.arange(nu * nw).reshape(nu, nw)
    a, b, c, d = idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]
    T = np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([a, d, c], -1).reshape(-1, 3)])
    return Sheet(P.reshape(-1, 3), N.reshape(-1, 3), T)


class Sheet:
    def __init__(self, P, N, T):
        self.P, self.N, self.T = P, N, T
        fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        if (fn * N[T[:, 0]]).sum() < 0:
            self.T = T[:, ::-1]

    def split(self, f):
        """Cut along f = 0. Returns (inside f<0, outside, border segments)."""
        val = f(self.P)
        val = np.where(np.abs(val) < 1e-9, 1e-9, val)
        P, N = [self.P], [self.N]
        count = len(self.P)
        cache = {}
        extraP, extraN = [], []

        def mid(i, j):
            key = (i, j) if i < j else (j, i)
            if key not in cache:
                t = val[key[0]] / (val[key[0]] - val[key[1]])
                extraP.append(self.P[key[0]] * (1 - t) + self.P[key[1]] * t)
                q = self.N[key[0]] * (1 - t) + self.N[key[1]] * t
                extraN.append(q / max(np.linalg.norm(q), 1e-12))
                cache[key] = count + len(extraP) - 1
            return cache[key]

        s = val[self.T] < 0
        k = s.sum(1)
        inn, out = [self.T[k == 3]], [self.T[k == 0]]
        seg = []
        ti, to = [], []
        for tri, sg, n in zip(self.T[(k > 0) & (k < 3)], s[(k > 0) & (k < 3)], k[(k > 0) & (k < 3)]):
            lone = int(np.argmax(sg)) if n == 1 else int(np.argmin(sg))
            a, b, c = int(tri[lone]), int(tri[(lone + 1) % 3]), int(tri[(lone + 2) % 3])
            ab, ac = mid(a, b), mid(a, c)
            one, two = [(a, ab, ac)], [(ab, b, c), (ab, c, ac)]
            if n == 1: ti += one; to += two
            else: to += one; ti += two
            seg.append((ab, ac))
        if extraP:
            P.append(np.array(extraP)); N.append(np.array(extraN))
        P, N = np.concatenate(P), np.concatenate(N)
        if ti: inn.append(np.array(ti))
        if to: out.append(np.array(to))
        mk = lambda t: Sheet.raw(P, N, np.concatenate(t).astype(np.int64))
        seg = np.array(seg, np.int64).reshape(-1, 2)
        return mk(inn), mk(out), (P[seg], N[seg])

    @staticmethod
    def raw(P, N, T):
        s = Sheet.__new__(Sheet)
        used = np.unique(T)
        remap = np.full(len(P), -1); remap[used] = np.arange(len(used))
        s.P, s.N, s.T = P[used], N[used], remap[T]
        return s

    @staticmethod
    def join(a, b):
        return Sheet.raw(np.concatenate([a.P, b.P]), np.concatenate([a.N, b.N]), np.concatenate([a.T, b.T + len(a.P)]))


def super_oval(a, b, ca, cb, ra, rb, p):
    return (np.abs((a - ca) / ra) ** p + np.abs((b - cb) / rb) ** p) ** (1 / p) - 1


def rounded_box(a, b, a0, a1, b0, b1, r):
    qa = np.abs(a - (a0 + a1) / 2) - (a1 - a0) / 2 + r
    qb = np.abs(b - (b0 + b1) / 2) - (b1 - b0) / 2 + r
    return np.hypot(np.maximum(qa, 0), np.maximum(qb, 0)) + np.minimum(np.maximum(qa, qb), 0) - r


class Probe:
    """Looks up points on the finished skin for parts that sit on it."""

    def __init__(self, s, ends=1.5):
        self.s = s
        top = (s.N[:, 1] > .12) & (s.P[:, 1] > .5)
        side = (s.N[:, 0] > .25) & (s.P[:, 0] > .3)
        self.top = cKDTree(s.P[top][:, [0, 2]]), s.P[top], s.N[top]
        self.side = cKDTree(s.P[side][:, [1, 2]]), s.P[side], s.N[side]
        front, rear = (s.N[:, 2] < -.12) & (s.P[:, 2] < -ends), (s.N[:, 2] > .12) & (s.P[:, 2] > ends)
        self.front = cKDTree(s.P[front][:, [0, 1]]), s.P[front], s.N[front]
        self.rear = cKDTree(s.P[rear][:, [0, 1]]), s.P[rear], s.N[rear]

    @staticmethod
    def _look(store, q, axis):
        tree, P, N = store
        q = np.atleast_2d(q)
        d, i = tree.query(q, k=4)
        w = 1 / np.maximum(d, 1e-6) ** 2
        w /= w.sum(1, keepdims=True)
        n = (N[i] * w[..., None]).sum(1)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        # Fit the local plane so that the value stays exact between samples.
        p = (P[i] * w[..., None]).sum(1)
        others = [k for k in range(3) if k != axis]
        delta = q - p[:, others]
        out = np.zeros((len(q), 3))
        out[:, others] = q
        out[:, axis] = p[:, axis] - np.clip((n[:, others] * delta).sum(1) / n[:, axis], -.02, .02)
        return out, n

    def on_top(self, x, z):
        x, z = np.broadcast_arrays(np.atleast_1d(np.asarray(x, float)), np.asarray(z, float))
        p, n = self._look(self.top, np.stack([np.abs(x), z], 1), 1)
        p[:, 0] = x; n[:, 0] *= np.where(x < 0, -1, 1)
        return p, n

    def on_side(self, y, z):
        y, z = np.broadcast_arrays(np.atleast_1d(np.asarray(y, float)), np.asarray(z, float))
        return self._look(self.side, np.stack([y, z], 1), 0)

    def on_front(self, x, y):
        x, y = np.broadcast_arrays(np.atleast_1d(np.asarray(x, float)), np.asarray(y, float))
        p, n = self._look(self.front, np.stack([np.abs(x), y], 1), 2)
        p[:, 0] = x; n[:, 0] *= np.where(x < 0, -1, 1)
        return p, n

    def on_rear(self, x, y):
        x, y = np.broadcast_arrays(np.atleast_1d(np.asarray(x, float)), np.asarray(y, float))
        p, n = self._look(self.rear, np.stack([np.abs(x), y], 1), 2)
        p[:, 0] = x; n[:, 0] *= np.where(x < 0, -1, 1)
        return p, n


def sweep(mb, segs, steps, tag):
    """Fold the raw edge of an opening through a series of offsets."""
    prev = segs[0].reshape(-1, 3)
    for step in steps:
        cur = step(prev)
        n = len(prev) // 2
        pts = np.concatenate([prev, cur])
        i = np.arange(n) * 2
        o = len(prev)
        tris = np.concatenate([np.stack([i, i + 1, i + 1 + o], 1), np.stack([i, i + 1 + o, i + o], 1)])
        for side in (1, -1):
            q = pts * [side, 1, 1]
            # Weld first so that the folded lip shades as one smooth roll.
            key, inv = np.unique(np.round(q, 5), axis=0, return_inverse=True)
            mb._append_part(key, inv.ravel()[tris], tag, smooth=True)
        prev = cur


def loop(segs, axes, centre, full=True, step=1):
    """Order the edge points of an opening around its centre."""
    p = np.unique(np.round(segs[0].reshape(-1, 3), 5), axis=0)
    if full:
        p = np.unique(np.concatenate([p, p * [-1, 1, 1]]), axis=0)
    a = np.arctan2(p[:, axes[1]] - centre[1], p[:, axes[0]] - centre[0])
    order = np.argsort(a); p, a = p[order], a[order]
    keep = np.concatenate([[True], np.diff(a) > 1e-4]); p, a = p[keep], a[keep]
    n = max(24, len(p) // step)
    t = np.linspace(-np.pi, np.pi, n)
    aw = np.concatenate([a - 2 * np.pi, a, a + 2 * np.pi]); pw = np.concatenate([p, p, p])
    out = np.stack([np.interp(t, aw, pw[:, k]) for k in range(3)], 1)
    for _ in range(2):
        out[1:-1] = (out[:-2] + 2 * out[1:-1] + out[2:]) / 4
    return out


def add_mercedes_star(mb, center, radius=0.11, depth=0.015, tilt_x=0.0, rear=False):
    """Slim three-pointed star with ridged arms in a thin ring."""
    R = rot_matrix(rx=tilt_x, ry=np.pi if rear else 0.)
    place = lambda p: np.asarray(p, float) @ R.T + np.asarray(center, float)
    th = np.linspace(0, 2 * np.pi, 41)
    mb.add_tube(place(np.stack([radius * np.cos(th), radius * np.sin(th), 0 * th], -1)), radius * 0.062, CHROME,
                segs=8, closed_ends=False)
    for k in range(3):
        a = np.pi / 2 + k * 2 * np.pi / 3
        at = lambda r, t, z: (r * np.cos(t), r * np.sin(t), z)
        hub, tip = (0, 0, -depth), at(radius * .99, a, 0)
        left, right = at(radius * .155, a + np.pi / 3, 0), at(radius * .155, a - np.pi / 3, 0)
        pts = place([hub, tip, left, right, (0, 0, .004)])
        mb._append_part(pts, np.array([[0, 1, 2], [0, 3, 1], [1, 4, 2], [1, 3, 4]]), CHROME, smooth=False)


def number_plate(mb, text, y, z):
    strokes = {'S': [[(1, .9), (.7, 1), (.2, 1), (0, .8), (.1, .58), (.9, .42), (1, .2), (.8, 0), (.25, 0), (0, .12)]],
               'L': [[(0, 1), (0, 0), (1, 0)]],
               '3': [[(0, 1), (1, 1), (.45, .58), (.9, .45), (1, .2), (.75, 0), (.2, 0), (0, .12)]],
               '0': [[(.25, 1), (.75, 1), (1, .75), (1, .25), (.75, 0), (.25, 0), (0, .25), (0, .75), (.25, 1)]],
               'C': [[(1, .85), (.75, 1), (.25, 1), (0, .75), (0, .25), (.25, 0), (.75, 0), (1, .15)]],
               'X': [[(0, 0), (1, 1)], [(0, 1), (1, 0)]], '4': [[(.75, 0), (.75, 1), (0, .3), (1, .3)]],
               '2': [[(0, .8), (.2, 1), (.8, 1), (1, .78), (0, 0), (1, 0)]], '7': [[(0, 1), (1, 1), (.3, 0)]],
               '8': [[(.5, .54), (.1, .72), (.25, 1), (.75, 1), (.9, .72), (.5, .54), (0, .28), (.25, 0), (.75, 0), (1, .28), (.5, .54)]],
               'A': [[(0, 0), (.5, 1), (1, 0)], [(.2, .38), (.8, .38)]], ' ': []}
    w, h, gap = .032, .066, .020
    x = -(len(text) * (w + gap) - gap) / 2
    for ch in text:
        for line in strokes[ch]:
            p = np.array(line)
            for a, b in zip(p[:-1], p[1:]):
                q = [(x + c[0] * w, y + (c[1] - .5) * h, z) for c in (a, b)]
                mb.add_tube(q, .0042, MATTE_BLACK, segs=6, aspect=(1., .2) if a[0] == b[0] else (1., 1.))
        x += w + gap


def tidy(P, N, T, tags, k):
    """Drop triangles that collapse at file precision and repair empty normals.

    The crash simulation divides by both, so neither may reach the game."""
    q = np.round(P * k)
    area = np.linalg.norm(np.cross(q[T[:, 1]] - q[T[:, 0]], q[T[:, 2]] - q[T[:, 0]]), axis=1)
    T = T[area > 0]
    bad = np.linalg.norm(N, axis=1) < 0.5
    if bad.any():
        N = N.copy()
        for i in np.nonzero(bad)[0]:
            t = T[(T == i).any(1)]
            n = np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]])[:1].sum(0) if len(t) else np.zeros(3)
            N[i] = n / np.linalg.norm(n) if np.linalg.norm(n) > 0 else (0, 1, 0)
    used = np.unique(T)
    remap = np.full(len(P), -1); remap[used] = np.arange(len(used))
    return P[used], N[used], remap[T], tags[used]


class MeshBuilder(car_sculpt.MeshBuilder):
    """The shared builder, with coarser tubes and balls for traffic copies."""

    def __init__(self, lite=False):
        super().__init__()
        self.lite = lite

    def add_tube(self, path_pts, radii, tag, segs=14, **kw):
        path = np.asarray(path_pts, float)
        if self.lite:
            segs = max(5, segs // 2)
            if len(path) > 16:
                keep = np.unique(np.r_[np.arange(0, len(path), 2), len(path) - 1])
                radii = radii if np.ndim(radii) == 0 else np.asarray(radii)[keep]
                path = path[keep]
        super().add_tube(path, radii, tag, segs=segs, **kw)

    def add_ellipsoid(self, center, radii, tag, nu=14, nv=20, **kw):
        if self.lite:
            nu, nv = max(5, nu // 2), max(8, nv // 2)
        super().add_ellipsoid(center, radii, tag, nu=nu, nv=nv, **kw)


def turn(mb, profile, tag, segs=44, sweep=None):
    """Lathe a (x, radius) profile around the axle."""
    a = np.linspace(0, 2 * np.pi, segs) if sweep is None else sweep
    g = np.zeros((len(profile), len(a), 3))
    for i, (px, pr) in enumerate(profile):
        g[i] = np.stack([np.full(len(a), px), pr * np.sin(a), pr * np.cos(a)], 1)
    mb.add_grid(g, tag, flip=True)


def mirrored(parts):
    """Both halves of every trimmed skin, as one (P, N, T, tags)."""
    P, N, T, TAG, n = [], [], [], [], 0
    for part, tag in parts:
        for side in (1, -1):
            P.append(part.P * [side, 1, 1]); N.append(part.N * [side, 1, 1])
            T.append((part.T if side > 0 else part.T[:, ::-1]) + n)
            TAG.append(np.full(len(part.P), tag)); n += len(part.P)
    return tuple(map(np.concatenate, (P, N, T, TAG)))


def shut_lines(sheet, shapes, half, parts):
    for shape in shapes:
        near, outer, _ = sheet.split(lambda P: shape(P) - half)
        inner, gap, _ = near.split(lambda P: shape(P) + half)
        parts.append((gap, MATTE_BLACK))
        sheet = Sheet.join(inner, outer)
    return sheet


def write_car(path, mb, parts, wheel, offset, radius, rear, front, tail, k=12000.0):
    """Weld the fittings, add the exact skin and write a .car file."""
    magic = 827479123 if k == 12000.0 else 827479124
    header = struct.pack("<I6f", magic, offset, radius, radius, rear, front, tail)
    P, N, T, tags = car_sculpt.smooth_weld_by_tag(*mb.build(), 0.0008)
    skin_ = mirrored(parts)
    T = np.concatenate([T, skin_[2] + len(P)])
    P, N, tags = (np.concatenate(x) for x in ((P, skin_[0]), (N, skin_[1]), (tags, skin_[3])))
    W = car_sculpt.weld(*wheel, 0.0005, nbins=4)
    body_, wheel_ = tidy(P, N, T, tags, k), tidy(*W, k)
    data = header + car_sculpt.pack(*body_, k) + car_sculpt.pack(*wheel_, k)
    with open(path, "wb") as f:
        f.write(data)
    print(f"{os.path.basename(path)}: body={len(body_[2])} tris, wheel={len(wheel_[2])} tris, size={len(data) // 1024} KB")

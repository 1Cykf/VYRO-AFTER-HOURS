#!/usr/bin/env python3
"""Rebuild the torn fittings of the Land Cruiser LC300 around its good shell.

The paint, side glass, roof rails, window surround and wheels are kept. The
grille, lamps, mirrors, pillars, rear screen, bumpers, lettering, arch liners
and floor were shredded by the original size reduction and are modelled anew.

  python3 tools/fix-land-cruiser.py [source.car]     (default: git's original)
"""
import os
import struct
import subprocess
import sys

import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import gaussian_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_sculpt
from car_sculpt import rot_matrix
from coachwork import CLEAR, MeshBuilder, tidy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAINT, GLASS, GLOSS, BLACK, METAL, CHROME, RED, TAIL, LAMP, CREAM, AMBER = 0, 1, 2, 3, 4, 5, 7, 8, 10, 11, 13
SOURCE = "4abdcc8:models/land-cruiser-300.car"
AXLES = (-1.5537, 1.2962)


def load(b):
    k = 1e4 if struct.unpack_from("<I", b)[0] == 827479124 else 12e3
    h, parts = 28, []
    for _ in range(2):
        nv, ni = struct.unpack_from("<2I", b, h)
        V = np.frombuffer(b, "<i2", nv * 8, h + 8).reshape(nv, 8)
        T = np.frombuffer(b, "<u4", ni, h + 8 + nv * 16).reshape(-1, 3).astype(np.int64)
        h += 8 + nv * 16 + ni * 4
        parts.append((V[:, :3] / k, V[:, 3:6] / 32767, T, V[:, 6].astype(np.int64)))
    return b[:28], k, parts


def components(P, T):
    _, w = np.unique(np.round(P, 4), axis=0, return_inverse=True)
    q = w.ravel()[T]
    n = len(P)
    _, lab = connected_components(coo_matrix((np.ones(len(q) * 2), (np.r_[q[:, 0], q[:, 1]], np.r_[q[:, 1], q[:, 2]])), shape=(n, n)), directed=False)
    return lab[q[:, 0]]


def surface(points):
    """Smooth height field through (a, b, height) control points."""
    p = np.array(points, float)
    f = RBFInterpolator(p[:, :2], p[:, 2], kernel="thin_plate_spline", smoothing=1e-5)
    return lambda a, b: f(np.stack(np.broadcast_arrays(a, b), -1).reshape(-1, 2).astype(float)).reshape(np.broadcast(a, b).shape)


def even(points):
    """Mirror control points so that the surface is level over the centreline."""
    return [p for q in points for p in ([q] if q[0] == 0 else [q, (-q[0], *q[1:])])]


# Where the outer skin would run if it had no openings: z over (x, y).
NOSE = surface(even([
    (0, 1.17, -2.37), (.3, 1.17, -2.355), (.5, 1.17, -2.32), (.7, 1.17, -2.19), (.85, 1.17, -2.07), (.92, 1.17, -1.93),
    (0, 1.06, -2.425), (.3, 1.06, -2.41), (.5, 1.06, -2.37), (.6, 1.05, -2.335), (.75, 1.05, -2.235), (.88, 1.05, -2.09), (.95, 1.05, -1.97),
    (0, .94, -2.455), (.3, .94, -2.44), (.5, .94, -2.40), (.6, .94, -2.36), (.85, .94, -2.21), (.9, .94, -2.16), (.95, .94, -2.06),
    (0, .75, -2.475), (.2, .75, -2.47), (.5, .75, -2.43), (.6, .75, -2.38), (.85, .75, -2.25), (.95, .75, -2.13),
    (0, .63, -2.49), (.45, .63, -2.47), (.6, .63, -2.41), (.75, .63, -2.35), (.85, .63, -2.28), (.95, .63, -2.14),
    (0, .39, -2.51), (.45, .39, -2.48), (.6, .39, -2.455), (.75, .39, -2.40), (.85, .39, -2.35), (.95, .39, -2.09)]))
TAILSKIN = surface(even([
    (x, y, z) for y in (.66, .50, .36) for x, z in
    ((0, 2.48), (.3, 2.478), (.5, 2.46), (.6, 2.44), (.7, 2.40), (.8, 2.30), (.85, 2.22), (.9, 2.11), (.95, 1.96))]))


class Kit(MeshBuilder):
    """Parts that are laid out in front view and pressed onto a skin."""

    def panel(self, skin, sign, x0, x1, ys, off, tag, nx=24, mirror=False):
        """Sheet between x0(y) and x1(y); off is the depth below the skin."""
        ys = np.asarray(ys, float)
        u = np.linspace(0, 1, max(6, nx // 3) if self.lite else nx)
        a = np.array([x0(y) if callable(x0) else x0 for y in ys])[:, None]
        b = np.array([x1(y) if callable(x1) else x1 for y in ys])[:, None]
        X, Y = a + (b - a) * u, np.repeat(ys[:, None], len(u), 1)
        d = np.asarray(off, float)
        d = d[:, None] if d.ndim else d
        g = np.stack([X, Y, skin(X, Y) - sign * d], -1)
        self.add_grid(g, tag, flip=sign < 0, mirror_x=mirror)

    def strip(self, skin, sign, path, off, r, tag, segs=12, aspect=(1, 1), mirror=False, n=40):
        p = np.array(path, float)
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        s = np.unique(np.r_[np.linspace(0, t[-1], n), t])
        x, y = np.interp(s, t, p[:, 0]), np.interp(s, t, p[:, 1])
        for _ in range(3):  # ease the corners
            x[1:-1], y[1:-1] = (x[:-2] + 2 * x[1:-1] + x[2:]) / 4, (y[:-2] + 2 * y[1:-1] + y[2:]) / 4
        self.add_tube(np.stack([x, y, skin(x, y) - sign * off], 1), r, tag, segs=segs, aspect=aspect, mirror_x=mirror)

    def ring(self, centre, rx, ry, r, tag, yaw=0., mirror=False, n=48):
        a = np.linspace(0, 2 * np.pi, n)
        p = np.stack([rx * np.cos(a), ry * np.sin(a), 0 * a], 1) @ rot_matrix(ry=yaw).T + centre
        self.add_tube(p, r, tag, segs=10, closed_ends=False, mirror_x=mirror)


GLYPH = {"L": [[(0, 1), (0, 0), (.9, 0)]], "A": [[(0, 0), (.5, 1), (1, 0)], [(.2, .35), (.8, .35)]], "N": [[(0, 0), (0, 1), (1, 0), (1, 1)]],
         "D": [[(0, 0), (0, 1), (.6, 1), (1, .7), (1, .3), (.6, 0), (0, 0)]], "C": [[(1, .85), (.75, 1), (.25, 1), (0, .75), (0, .25), (.25, 0), (.75, 0), (1, .15)]],
         "R": [[(0, 0), (0, 1), (.75, 1), (1, .85), (1, .6), (.75, .45), (0, .45)], [(.55, .45), (1, 0)]], "U": [[(0, 1), (0, .25), (.25, 0), (.75, 0), (1, .25), (1, 1)]],
         "I": [[(.5, 0), (.5, 1)]], "S": [[(1, .85), (.75, 1), (.25, 1), (0, .8), (.1, .57), (.9, .43), (1, .2), (.75, 0), (.25, 0), (0, .15)]],
         "E": [[(.95, 1), (0, 1), (0, 0), (.95, 0)], [(0, .5), (.8, .5)]], "V": [[(0, 1), (.5, 0), (1, 1)]], "X": [[(0, 0), (1, 1)], [(0, 1), (1, 0)]],
         "3": [[(0, 1), (1, 1), (.45, .58), (.9, .45), (1, .2), (.75, 0), (.2, 0), (0, .12)]], "0": [[(.25, 1), (.75, 1), (1, .75), (1, .25), (.75, 0), (.25, 0), (0, .25), (0, .75), (.25, 1)]],
         " ": []}


def lettering(mb, text, place, w, h, gap, r, tag):
    """Raised letters; place maps (along, up) to a point on the car."""
    if mb.lite:
        return
    x = -(len(text) * (w + gap) - gap) / 2
    for ch in text:
        for line in GLYPH[ch]:
            mb.add_tube(np.array([place(x + a * w, (b - .5) * h) for a, b in line]), r, tag, segs=8)
        x += w + gap


def emblem(mb, c, sx, tilt, sign):
    """Three ovals: one round the outside, one upright, one across the top."""
    R = rot_matrix(rx=tilt)
    a = np.linspace(0, 2 * np.pi, 49)
    for rx, ry, dy, r in ((1, .70, 0, .085), (.30, .66, 0, .070), (.66, .24, .40, .070)):
        p = np.stack([rx * np.cos(a), ry * np.sin(a) + dy, 0 * a], 1) * sx @ R.T + c
        mb.add_tube(p, r * sx, CHROME, segs=10, closed_ends=False)


def build_front(mb):
    ys = np.linspace(.36, 1.165, 30)
    mb.panel(NOSE, -1, -.93, .93, ys, np.interp(ys, [.58, .68], [.11, .065]), BLACK, nx=60)

    # Grille: four chrome slats in a chrome frame around the emblem.
    edge = lambda y: np.interp(y, [.785, .95, 1.125], [.497, .552, .597])
    for y, h in ((1.078, .021), (.992, .023), (.908, .021), (.832, .019)):
        a = np.linspace(-1, 1, 5 if mb.lite else 11)
        mb.panel(NOSE, -1, lambda v: -edge(v), edge, y + h * a, .012 + .030 * a ** 4 - .004 * (a < 0) * a, CHROME, nx=48)
        for s in (-1, 1):
            mb.panel(NOSE, -1, lambda v: -edge(v), edge, np.array([y + s * h, y + s * h * 1.02])[::s], np.array([.042, .064])[::s], GLOSS, nx=24)
    half = [(0, 1.130), (.45, 1.126), (.585, 1.112), (.575, 1.03), (.552, .95), (.505, .80), (.47, .782), (0, .782)]
    mb.strip(NOSE, -1, half + [(-x, y) for x, y in half[-2::-1]], .014, .0095, CHROME, n=120)
    a = np.linspace(0, 2 * np.pi, 41)
    pad = np.stack([np.stack([.108 * k * np.cos(a), 1.0 + .080 * k * np.sin(a)], 1) for k in (1., .8, .5, .002)])
    z = NOSE(pad[..., 0], pad[..., 1]) - np.array([-.004, .004, .008, .009])[:, None]
    mb.add_grid(np.concatenate([pad, z[..., None]], -1), GLOSS, flip=False)
    emblem(mb, (0, 1.0, float(NOSE(0, 1.0)) - .014), .088, .12, -1)

    ys = np.linspace(.742, .962, 12)
    mb.panel(NOSE, -1, lambda y: .612 + .10 * (y - .74), lambda y: .668 + .10 * (y - .74), ys, .004, BLACK, nx=12, mirror=True)

    # Headlamp, laid out along the plan curve that wraps onto the wing.
    plan = np.array([(.600, -2.335), (.68, -2.287), (.76, -2.222), (.83, -2.150), (.885, -2.080), (.922, -2.015), (.943, -1.950), (.946, -1.925)])
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(plan, axis=0), axis=1))]; t /= t[-1]
    from scipy.interpolate import CubicSpline
    curve = CubicSpline(t, plan)
    low = lambda s: np.interp(s, [0, .62, .80, 1.], [.984, .972, .995, 1.105])
    def at(s, y, d):
        p, q = curve(s), curve(s, 1)
        n = np.stack([-q[..., 1], q[..., 0]], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)   # points inwards
        n *= np.where(n[..., 1:] < 0, -1, 1)
        return np.stack([p[..., 0] + n[..., 0] * d, np.broadcast_to(y, p.shape[:-1]), p[..., 1] + n[..., 1] * d], -1)
    s = np.linspace(0, 1, 10 if mb.lite else 30)
    rows = np.linspace(0, 1, 4 if mb.lite else 8)
    sheet = lambda d: np.stack([at(s, low(s) + (1.135 - low(s)) * v, d) for v in rows])
    mb.add_grid(sheet(.050), GLOSS, flip=True, mirror_x=True)
    if not mb.lite:
        mb.add_grid(sheet(.004), CLEAR, flip=True, mirror_x=True)
    q = np.r_[np.linspace(.0, .70, 24), np.linspace(.715, .80, 10)]
    h = np.r_[np.linspace(1.014, 1.010, 24), 1.010 + .085 * np.linspace(0, 1, 11)[1:] ** 1.2]
    mb.add_tube(np.stack([at(a, b, .020) for a, b in zip(q, h)]), .0105, LAMP, segs=10, mirror_x=True)
    q = np.linspace(0, .72, 26)
    mb.add_tube(np.stack([at(a, .990, .012) for a in q]), .0075, CHROME, segs=8, mirror_x=True)
    mb.add_tube(np.stack([at(a, 1.108, .022) for a in np.linspace(.02, .70, 24)]), .0045, CHROME, segs=8, mirror_x=True)
    for a in (.17, .34, .51):
        c, deep = at(np.array(a), 1.062, .030), at(np.array(a), 1.062, .046)
        yaw = np.arctan2(*(c - deep)[[0, 2]]) + np.pi
        mb.ring(c, .030, .026, .0042, CHROME, yaw=yaw, mirror=True)
        mb.add_ellipsoid(deep, (.027, .023, .012), CHROME, nu=10, nv=18, rot=(0, yaw, 0), mirror_x=True)
        mb.add_ellipsoid(c, (.015, .015, .012), LAMP, nu=10, nv=18, rot=(0, yaw, 0), mirror_x=True)

    # Bumper: slats in the intake, fog lamps, skid plate and number plate.
    for y in (.500, .545):
        w = np.interp(y, [.46, .59], [.60, .50])
        mb.strip(NOSE, -1, [(-w, y), (w, y)], .060, .010, GLOSS, aspect=(1.6, .8))
    for x, y in ((.815, .515),):
        z = float(NOSE(x, y)) + .062
        n = np.array([.30, 0, -1.]); n /= np.linalg.norm(n); yaw = np.arctan2(n[0], n[2]) + np.pi
        c = np.array([x, y, z])
        mb.ring(c, .038, .038, .0055, CHROME, yaw=yaw, mirror=True)
        mb.add_ellipsoid(c - n * .010, (.036, .036, .014), CHROME, rot=(0, yaw, 0), mirror_x=True)
        mb.add_ellipsoid(c, (.022, .022, .013), LAMP, rot=(0, yaw, 0), mirror_x=True)
        mb.strip(NOSE, -1, [(.735, .455), (.90, .455)], .060, .006, CHROME, mirror=True, n=12)
    y = np.linspace(.335, .432, 6)
    mb.panel(NOSE, -1, lambda v: -np.interp(v, [.33, .43], [.40, .33]), lambda v: np.interp(v, [.33, .43], [.40, .33]), y, np.array([.10, .060, .042, .036, .036, .045]), METAL)
    plate(mb, .668, float(NOSE(0, .668)) - .016, -1)


def plate(mb, y, z, sign):
    mb.add_box((0, y, z), (.262, .058, .004), GLOSS)
    mb.add_box((0, y, z + sign * .003), (.255, .052, .004), CREAM)
    lettering(mb, "LC 300", lambda a, b: (a * sign, y + b, z + sign * .0075), .040, .062, .026, .0042, GLOSS)


def build_mirror(mb):
    """Chrome cap over a black housing on a short arm."""
    c, yaw = np.array([.995, 1.362, -.585]), .22
    R = rot_matrix(ry=-yaw)
    nu, nv = (10, 16) if mb.lite else (25, 45)
    u, v = np.meshgrid(np.linspace(0, np.pi, nu), np.linspace(0, 2 * np.pi, nv), indexing="ij")
    pw = lambda a, e: np.sign(a) * np.abs(a) ** e
    x = .112 * pw(np.sin(u), .62) * pw(np.cos(v), .62)
    y = .078 * pw(np.cos(u), .62)
    z = .080 * pw(np.sin(u), .62) * pw(np.sin(v), .75)
    z = np.where(z > 0, z * .62, z)                          # flatter where the glass sits
    y = y * (1 - .16 * np.clip(x / .112, -1, 1) ** 2) + .004
    g = np.stack([x, y, z], -1) @ R.T + c
    cap = (g[..., 1] > 1.322) & ((g - c) @ R[:, 2] < .022)
    idx = np.arange(nu * nv).reshape(nu, nv)
    quad = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
    tri = np.concatenate([quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]])
    pts, full = g.reshape(-1, 3), cap.reshape(-1)[tri].all(1)
    ctr = pts[tri].mean(1) - c
    if (np.cross(pts[tri[:, 1]] - pts[tri[:, 0]], pts[tri[:, 2]] - pts[tri[:, 0]]) * ctr).sum() < 0:
        tri = tri[:, ::-1]
    n = np.zeros_like(pts)
    f = np.cross(pts[tri[:, 1]] - pts[tri[:, 0]], pts[tri[:, 2]] - pts[tri[:, 0]])
    for j in range(3):
        np.add.at(n, tri[:, j], f)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    n[np.linalg.norm(n, axis=1) < .5] = (0, 1, 0)
    for side in (1, -1):
        m = [side, 1, 1]
        for pick, tag, grow in ((full, CHROME, .0012), (~full, GLOSS, 0)):
            t = tri[pick]
            mb._append_part((pts + n * grow) * m, t if side > 0 else t[:, ::-1], tag, normals=n * m)
    a = np.linspace(0, 2 * np.pi, 33)
    face = np.stack([np.stack([.094 * k * pw(np.cos(a), .6), .060 * k * pw(np.sin(a), .6), np.full(33, .0515)], 1) for k in (1, .6, .002)]) @ R.T + c + [0, .004, 0]
    mb.add_grid(face, CHROME, flip=True, mirror_x=True)
    # Repeater along the leading edge of the cap.
    p = np.array([(.052, .012, -.0745), (.078, .012, -.067), (.097, .012, -.050), (.108, .012, -.024)]) @ R.T + c
    mb.add_tube(p, .0062, AMBER, segs=8, mirror_x=True, aspect=(1, .8))
    arm = np.array([(.960, 1.292, -.600), (.930, 1.268, -.625), (.895, 1.250, -.650), (.845, 1.243, -.672)])
    mb.add_tube(arm, [.034, .036, .038, .042], BLACK, segs=16, mirror_x=True, aspect=(1.25, .62))


def hull_test(q, pts, grow=0.):
    """Signed distance of q outside the convex outline of pts, less grow."""
    h = ConvexHull(pts)
    return (q @ h.equations[:, :2].T + h.equations[:, 2]).max(1) - grow


def fit(pts, vals, deg=3):
    """Polynomial height field."""
    pw = [(i, j) for i in range(deg + 1) for j in range(deg + 1 - i)]
    M = lambda q: np.stack([q[..., 0] ** i * q[..., 1] ** j for i, j in pw], -1)
    c = np.linalg.lstsq(M(pts), vals, rcond=None)[0]
    return lambda q: M(q) @ c


def trimmed(mb, G, keep, tag, outward, mirror=False):
    """Grid sheet from which only the cells inside keep survive."""
    nu, nv = G.shape[:2]
    idx = np.arange(nu * nv).reshape(nu, nv)
    quad = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
    quad = quad[keep.reshape(-1)[quad].all(1)]
    tri = np.concatenate([quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]])
    pts = G.reshape(-1, 3)
    if (np.cross(pts[tri[:, 1]] - pts[tri[:, 0]], pts[tri[:, 2]] - pts[tri[:, 0]]) @ np.asarray(outward, float)).sum() < 0:
        tri = tri[:, ::-1]
    mb._append_part(pts, tri, tag)
    if mirror:
        mb._append_part(pts * [-1, 1, 1], tri[:, ::-1], tag)


def build_windows(mb, P, T, tags):
    """Black pillars behind the side glass, frit round the screens, cowl."""
    step = .03 if mb.lite else .010
    t = T[tags[T[:, 0]] == GLASS]
    lab = components(P, t)
    door = np.isin(lab, [l for l in np.unique(lab) if P[t[lab == l], 0].min() > .60])
    g = P[t[door]]
    c = g.mean(1)
    side = g[(c[:, 0] > .64) & (c[:, 2] < 1.8) & (c[:, 2] > -.72)]
    v = side.reshape(-1, 3)
    skin = fit(v[:, [2, 1]], v[:, 0], 3)
    zz, yy = np.meshgrid(np.arange(-.90, 1.80, step), np.arange(1.262, 1.785, step), indexing="ij")
    q = np.stack([zz, yy], -1)
    frame = np.concatenate([v[:, [2, 1]], [(-.25, 1.757), (-.40, 1.717), (-.50, 1.647), (-.60, 1.562), (-.70, 1.468), (-.80, 1.385), (-.85, 1.335), (-.845, 1.292)]])
    inside = hull_test(q.reshape(-1, 2), frame, .006).reshape(zz.shape) < 0
    # Only the gaps between the panes: door pillar, quarter bars, mirror corner.
    lean = (yy - 1.29) / .47
    gaps = [(.090 + .06 * lean, .240 + .06 * lean), (.805 + .05 * lean, .872 + .03 * lean), (1.095 + .0 * lean, 1.165 - .03 * lean)]
    front = side[side[:, :, 2].mean(1) < .17].reshape(-1, 3)[:, [2, 1]]
    ahead = (hull_test(q.reshape(-1, 2), front, -.014).reshape(zz.shape) > 0) & (zz < .05)
    inside &= np.any([(zz > a) & (zz < b) for a, b in gaps], axis=0) | ahead
    x = skin(np.stack([np.maximum(zz, -.70), yy], -1))
    trimmed(mb, np.stack([x - .0045, yy, zz], -1), inside, GLOSS, (1, 0, 0), True)
    return skin


def screen(mb, g, axis_fit, x, y, border, tag, off, outward, keep=None):
    z = axis_fit(np.stack([np.abs(x), y], -1))
    pts = np.stack([x, y, z + off], -1)
    trimmed(mb, pts, np.ones(x.shape, bool) if keep is None else keep, tag, outward)


def build_screens(mb, P, T, tags):
    g = P[T[tags[T[:, 0]] == GLASS]]
    c = g.mean(1)
    n = .04 if mb.lite else .0125
    # Windscreen: black band outside the glass, then down to the bonnet.
    ws = g[(c[:, 2] < -.42) & (np.abs(c[:, 0]) < .80) & (c[:, 1] > 1.30)].reshape(-1, 3)
    ws = ws[np.abs(ws[:, 0]) < .792]
    f = fit(np.c_[np.abs(ws[:, 0]), ws[:, 1]], ws[:, 2], 3)
    y, u = np.meshgrid(np.arange(1.285, 1.80, n), np.linspace(-1, 1, int(1.7 / n)), indexing="ij")
    x = u * np.interp(y, [1.28, 1.80], [.812, .650])
    out = hull_test(np.stack([x, y], -1).reshape(-1, 2), ws[:, :2], -.016).reshape(x.shape) > 0
    out &= y < 1.778 - .045 * (x / .65) ** 2
    screen(mb, ws, f, x, y, 0, GLOSS, .010, (0, .5, -1), out)
    x, s = np.meshgrid(np.linspace(-.80, .80, 41), np.linspace(0, 1, 5), indexing="ij")
    z0 = f(np.stack([np.abs(x), np.full(x.shape, 1.305)], -1)) + .03
    cowl = np.stack([x, 1.312 + .012 * s, z0 - .24 * s], -1)
    mb.add_grid(cowl, BLACK, flip=False)
    # Rear screen in one whole piece, with the same curve as the old top half.
    rs = g[(c[:, 2] > 2.) & (np.abs(c[:, 0]) < .70)].reshape(-1, 3)
    pts = np.c_[np.abs(rs[:, 0]), rs[:, 1]]
    low = np.array([(x, 1.318) for x in np.linspace(0, .65, 14)])
    zl = np.interp(low[:, 0], [0, .3, .5, .65], [2.345, 2.336, 2.315, 2.272])
    w = max(1, len(pts) // 40)
    r = fit(np.r_[pts, np.repeat(low, w, 0)], np.r_[rs[:, 2], np.repeat(zl, w)], 2)
    y, u = np.meshgrid(np.linspace(1.315, 1.745, 5 if mb.lite else 18), np.linspace(-1, 1, 11 if mb.lite else 41), indexing="ij")
    x = u * np.interp(y, [1.315, 1.745], [.672, .610])
    screen(mb, rs, r, x, y, 0, GLASS, 0, (0, .3, 1))
    mb.add_tube([(0, 1.335, float(r(np.array([0, 1.335]))) + .012), (.17, 1.350, float(r(np.array([.17, 1.35]))) + .012), (.40, 1.360, float(r(np.array([.40, 1.36]))) + .010)], [.011, .008, .005], BLACK, segs=8)
    # Sunroof.
    top = np.array([(x, z, yv) for z, yv in ((-.30, 1.825), (0, 1.838), (.28, 1.850)) for x, d in ((0, 0.),) for x, yv in ((0, yv), (.25, yv - .003), (.50, yv - .012))])
    h = fit(top[:, :2], top[:, 2], 2)
    z, x = np.meshgrid(np.linspace(-.285, .29, 8), np.linspace(-.53, .53, 13), indexing="ij")
    trimmed(mb, np.stack([x, h(np.stack([np.abs(x), z], -1)) - .008, z], -1), np.ones(x.shape, bool), GLASS, (0, 1, 0))


def build_rear(mb, P, T, tags):
    # Lower half of the lamps: continue the red lens down to the bumper line.
    lens = P[T[tags[T[:, 0]] == RED]].reshape(-1, 3)
    lens = lens[(np.abs(lens[:, 1] - 1.155) < .022)]
    lens = np.abs(lens[:, [0]]), lens[:, 2]
    xs = np.linspace(.462, .888, 12 if mb.lite else 40)
    zl = np.array([lens[1][np.abs(lens[0][:, 0] - x) < .022].max(initial=0) for x in xs])
    ok = zl > 0
    zl = np.poly1d(np.polyfit(xs[ok], zl[ok], 5))(xs)
    zp = np.interp(xs, [.45, .5, .55, .6, .65, .7, .75, .8, .85, .9], [2.395, 2.385, 2.372, 2.357, 2.342, 2.322, 2.295, 2.245, 2.165, 2.035])
    rows = np.linspace(0, 1, 6)
    g = np.stack([np.stack([np.maximum(xs, .462 + .04 * v), np.full(len(xs), 1.150 - .070 * v), zl * (1 - v) + zp * v - .003], 1) for v in rows])
    mb.add_grid(g, GLOSS, flip=True, mirror_x=True)
    for y, r, tag, a, b in ((1.124, .0085, TAIL, 2, -3), (1.101, .0050, RED, 4, -5)):
        v = (1.150 - y) / .070
        k = slice(a if not mb.lite else 1, b if not mb.lite else -1)
        mb.add_tube(np.stack([xs[k], np.full(len(xs[k]), y), (zl * (1 - v) + zp * v)[k] + .001], 1), r, tag, segs=8, mirror_x=True, aspect=(1, .7))
    mb.add_box((0, 1.737, 2.192), (.165, .0075, .010), TAIL)

    # Tailgate: emblem, name, chrome handle bar, number plate.
    emblem(mb, (0, 1.212, 2.417), .062, 0, 1)
    lettering(mb, "LAND CRUISER", lambda a, b: (a, 1.122 + b, 2.4125 - .05 * a * a), .029, .030, .016, .0032, CHROME)
    lettering(mb, "VXR", lambda a, b: (.60 + a, 1.000 + b, 2.3665 - .33 * a), .026, .026, .010, .0030, CHROME)
    mb.add_box((0, 1.075, 2.345), (.40, .035, .012), BLACK)
    x = np.linspace(-.375, .375, 41)
    mb.add_tube(np.stack([x, np.full(41, 1.060), 2.394 - .02 * x * x], 1), .0115, CHROME, segs=12, aspect=(1.5, .8))
    plate(mb, .955, 2.386, 1)
    x = np.linspace(-.69, .69, 41)
    mb.add_tube(np.stack([x, np.full(41, .716), np.interp(np.abs(x), [0, .4, .55, .69], [2.372, 2.370, 2.345, 2.312])], 1), .0085, CHROME, segs=10)

    # Bumper: dark back, chrome bar with turned-down ends, skid plate.
    ys = np.linspace(.33, .655, 14)
    side = lambda v: np.interp(v, [.33, .40, .46], [.66, .76, .89])
    mb.panel(TAILSKIN, 1, lambda v: -side(v), side, ys, np.interp(ys, [.33, .40, .5], [.20, .10, .085]), BLACK, nx=60)
    a = np.linspace(-1, 1, 5 if mb.lite else 11)
    mb.panel(TAILSKIN, 1, -.668, .668, .583 + .030 * a, .012 + .034 * a ** 4, CHROME, nx=60)
    mb.panel(TAILSKIN, 1, -.655, .655, .505 + .045 * a, .038 + .022 * a ** 4, GLOSS, nx=60)
    mb.strip(TAILSKIN, 1, [(.655, .588), (.672, .570), (.700, .500), (.722, .425)], .040, .019, CHROME, mirror=True, n=20, aspect=(1.2, .8))
    y = np.linspace(.345, .452, 6)
    mb.panel(TAILSKIN, 1, lambda v: -np.interp(v, [.34, .45], [.42, .36]), lambda v: np.interp(v, [.34, .45], [.42, .36]), y, np.array([.110, .060, .040, .034, .034, .045]), METAL)
    mb.strip(TAILSKIN, 1, [(.47, .505), (.62, .505)], .032, .009, RED, mirror=True, n=8, aspect=(1.4, .6))


def build_under(mb):
    """Arch liners, floor, axles and brakes."""
    n = 14 if mb.lite else 40
    for z in AXLES:
        a = np.linspace(np.radians(-28), np.radians(208), n)
        r = .555
        g = np.stack([np.stack([np.full(n, x), np.maximum(.414 + r * k * np.sin(a), .30), z + r * k * np.cos(a)], 1) for x, k in ((.935, 1.), (.75, 1.), (.56, 1.), (.50, .97), (.50, .6), (.50, .02))])
        mb.add_grid(g, BLACK, flip=True, mirror_x=True)
        mb.add_cylinder((-.66, .414, z), (.66, .414, z), .045, .045, BLACK, segs=12)
        mb.add_ellipsoid((0, .40, z), (.14, .115, .13), BLACK)
        mb.add_cylinder((.715, .414, z), (.735, .414, z), .178, .178, METAL, segs=36, mirror_x=True)
        b = np.linspace(np.radians(20), np.radians(85), 10)
        s = -1 if z < 0 else 1
        pad = np.stack([np.stack([np.full(10, x), .414 + k * np.sin(b), z - s * k * np.cos(b)], 1) for x, k in ((.700, .112), (.762, .118), (.766, .165), (.760, .192), (.700, .196))])
        mb.add_grid(pad, GLOSS, flip=s < 0, mirror_x=True)
    for z0, z1, w in ((-2.28, -2.04, .78), (-2.04, -1.02, .52), (-1.02, .80, .87), (.80, 1.80, .52), (1.80, 2.18, .72)):
        mb.add_quad((-w, .372, z0), (w, .372, z0), (w, .372, z1), (-w, .372, z1), BLACK, up=(0, -1, 0), subdiv=(4, 2))
    mb.add_box((.912, .357, .070), (.045, .005, .78), BLACK, mirror_x=True)          # step tread


def patch_wing(mb, P, T, tags):
    """A triangle is missing from the front wing behind the lamp."""
    skin = outer_x(P[T[tags[T[:, 0]] == PAINT]])
    z, y = np.meshgrid(np.arange(-1.96, -1.66, .01), np.arange(1.03, 1.180, .01), indexing="ij")
    x = skin(np.stack([0 * z, y, z], -1).reshape(-1, 3))
    ok = np.isfinite(x) & (x > .88)
    f = fit(np.stack([z, y], -1).reshape(-1, 2)[ok], x[ok], 3)
    z, y = np.meshgrid(np.linspace(-1.90, -1.74, 9), np.linspace(1.06, 1.176, 8), indexing="ij")
    trimmed(mb, np.stack([f(np.stack([z, y], -1)) - .0012, y, z], -1), np.ones(z.shape, bool), PAINT, (1, 0, 0), True)


def outer_x(tri, step=.01):
    """Furthest-out x of the paint over a (z, y) grid."""
    lo = np.array([-1.2, .3])
    S = np.full((310, 170), -np.inf)
    for t in tri[tri[:, :, 0].mean(1) > .4]:
        a = (t[:, [2, 1]] - lo) / step
        i0, i1 = np.clip([np.ceil(a[:, 0].min()), np.floor(a[:, 0].max()) + 1], 0, 310).astype(int)
        j0, j1 = np.clip([np.ceil(a[:, 1].min()), np.floor(a[:, 1].max()) + 1], 0, 170).astype(int)
        if i1 <= i0 or j1 <= j0: continue
        I, J = np.mgrid[i0:i1, j0:j1]
        d = (a[1, 1] - a[2, 1]) * (a[0, 0] - a[2, 0]) + (a[2, 0] - a[1, 0]) * (a[0, 1] - a[2, 1])
        if abs(d) < 1e-9: continue
        u = ((a[1, 1] - a[2, 1]) * (I - a[2, 0]) + (a[2, 0] - a[1, 0]) * (J - a[2, 1])) / d
        w = ((a[2, 1] - a[0, 1]) * (I - a[2, 0]) + (a[0, 0] - a[2, 0]) * (J - a[2, 1])) / d
        ok = (u >= 0) & (w >= 0) & (u + w <= 1)
        S[i0:i1, j0:j1][ok] = np.maximum(S[i0:i1, j0:j1][ok], (u * t[0, 0] + w * t[1, 0] + (1 - u - w) * t[2, 0])[ok])
    look = lambda q: S[tuple(np.clip(((q[:, [2, 1]] - lo) / step).round().astype(int), 0, [309, 169]).T)]
    look.grid = S
    return look


def kept(P, T, tags):
    """The good original parts: shell, side glass and bright trim."""
    g, tri = tags[T[:, 0]], P[T]
    c, lo, hi = tri.mean(1), tri.min(1), tri.max(1)
    ax = np.abs(c[:, 0])
    keep = g == PAINT
    # Stray shell pieces inside the door windows and behind the rear lamps.
    keep &= ~((ax > .60) & (c[:, 1] > 1.335) & (c[:, 1] < 1.752) & (c[:, 2] > -.02) & (c[:, 2] < 1.28))
    # Torn inner edge of the grille surround, recut in build_front.
    keep &= ~((ax > .660) & (ax < .768) & (c[:, 1] > .735) & (c[:, 1] < .965) & (c[:, 2] < -1.95))
    keep &= ~((ax > .615) & (ax < .70) & (c[:, 1] > .735) & (c[:, 1] < .965) & (c[:, 2] > -2.325) & (c[:, 2] < -1.95) & (g == PAINT))
    keep |= (g == GLASS) & (ax > .64) & (c[:, 2] > -.72) & (c[:, 2] < 1.8)
    keep |= (g == GLASS) & (c[:, 2] < -.42) & (ax < .80) & (c[:, 1] > 1.30) & (hi[:, 1] - lo[:, 1] > 0)
    keep |= g == RED
    bright = np.nonzero(np.isin(g, (METAL, CHROME)))[0]
    lab = components(P, T[bright])
    for l in np.unique(lab):
        k = bright[lab == l]
        a, b = lo[k].min(0), hi[k].max(0)
        surround = len(k) > 200 and a[1] > 1.2 and b[2] - a[2] > 1.5                      # window surround, roof rails
        roof = a[1] > 1.78
        if surround or roof:
            keep[k] = True
    # Handles and mouldings that stand proud of the doors.
    skin = outer_x(tri[g == PAINT] * [1, 1, 1])
    flip = np.where(c[:, 0] < 0, -1, 1)[:, None, None]
    q = (tri * flip * [1, 1, 1]).copy(); q[:, :, 1:] = tri[:, :, 1:]
    proud = np.ones(len(T), bool)
    for j in range(3):
        proud &= q[:, j, 0] > skin(q[:, j]) - .010
    door = np.isin(g, (METAL, CHROME)) & (ax > .85) & (c[:, 2] > -.95) & (c[:, 2] < 1.25) & (c[:, 1] > .45) & (c[:, 1] < 1.2)
    badge = (c[:, 1] > .62) & (c[:, 1] < .74) & (c[:, 2] > -.95) & (c[:, 2] < -.35) & ~(c[:, 1] < .66)
    keep |= door & proud & ~badge
    return keep


def smooth_paint(P, N, T, tags):
    """Iron out the ripples left by the reduction, without touching creases."""
    t = T[tags[T[:, 0]] == PAINT]
    used, inv = np.unique(t, return_inverse=True)
    p, t = P[used], inv.reshape(-1, 3)
    n = N[used] / np.maximum(np.linalg.norm(N[used], axis=1, keepdims=True), 1e-12)
    f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    area = np.zeros(len(p))
    for j in range(3):
        np.add.at(area, t[:, j], np.linalg.norm(f, axis=1) + 1e-9)
    tree = cKDTree(p)
    for radius, cosine in ((.014, .90), (.030, .955), (.045, .975), (.045, .98)):
        d, i = tree.query(p, k=48, distance_upper_bound=radius, workers=-1)
        far = np.isinf(d)
        i = np.where(far, 0, i)
        dot = (n[i] * n[:, None]).sum(-1)
        # Weights fade out with both distance and angle, so nothing can flip.
        w = np.where(far, 0, area[i] * (1 - np.minimum(d, radius) / radius) * np.clip((dot - cosine) / (1 - cosine), 0, 1))
        s = (n[i] * w[..., None]).sum(1) + n * 1e-9
        n = s / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-12)
    # The doors were dented: take their shading from a smoothed copy of the skin.
    S = outer_x(p[t]).grid
    ok = np.isfinite(S) & (S > .85)
    blur = lambda a: gaussian_filter(a, 4.5)
    flat = blur(np.where(ok, S, 0)) / np.maximum(blur(ok.astype(float)), 1e-6)
    gz, gy = np.gradient(flat, .01)
    i = np.clip(((p[:, [2, 1]] - [-1.2, .3]) / .01).round().astype(int), 0, [309, 169])
    m = np.stack([np.ones(len(p)), -gy[i[:, 0], i[:, 1]], -gz[i[:, 0], i[:, 1]]], 1)
    m /= np.linalg.norm(m, axis=1, keepdims=True)
    m[:, 0] *= np.sign(p[:, 0])
    ease = lambda a, lo, hi, d: np.clip(np.minimum(a - lo, hi - a) / d, 0, 1)
    w = ease(p[:, 2], -.885, .98, .04) * ease(p[:, 1], .625, 1.085, .03) * (np.abs(np.abs(p[:, 0]) - flat[i[:, 0], i[:, 1]]) < .014) * ((m * n).sum(1) > .70)
    n = n * (1 - w[:, None]) + m * w[:, None]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    # Close the pinholes: short boundary loops in the welded shell.
    _, w = np.unique(np.round(p, 4), axis=0, return_inverse=True)
    w = w.ravel()
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    key, first, cnt = np.unique(np.sort(w[e], 1), axis=0, return_index=True, return_counts=True)
    after = {}
    for i, j in e[first[cnt == 1]]:
        after.setdefault(w[i], []).append((i, j))
    fill, seen = [], set()
    for start in after:
        loop, at = [], start
        while at in after and at not in seen and len(after[at]) == 1 and len(loop) < 9:
            seen.add(at); loop.append(after[at][0][0]); at = w[after[at][0][1]]
        if at == start and 3 <= len(loop) < 9 and np.ptp(p[loop], axis=0).max() < .07:
            fill += [(loop[0], loop[j + 1], loop[j]) for j in range(1, len(loop) - 1)]
    print("pinholes closed:", len(fill), "faces")
    return p, n, np.concatenate([t, np.array(fill, np.int64).reshape(-1, 3)])


def seen_from_outside(P, N, T, tags):
    """Drop the shell's hidden inner layers."""
    S = P[T]
    c = S.mean(1)
    show = np.zeros(len(T), bool)
    for az in np.radians(np.arange(0, 360, 30)):
        for el in np.radians((-5, 25, 65)):
            f = np.array([np.sin(az) * np.cos(el), np.sin(el), np.cos(az) * np.cos(el)])
            r = np.array([np.cos(az), 0, -np.sin(az)])
            u = np.cross(f, r)
            # Depth buffer from points sprinkled over every face.
            w = np.array([(a, b, 1 - a - b) for a in (.05, .2, .35, .5, .65, .8, .9) for b in (.05, .2, .35, .5, .65, .8, .9) if a + b < 1])
            q = np.einsum("kj,njd->nkd", w, S)
            i = np.floor((q @ r + 3.5) / .02).astype(int) * 400 + np.floor((q @ u + 3.) / .02).astype(int)
            d = q @ f
            z = np.full(400 * 400, -np.inf); np.maximum.at(z, i.ravel(), d.ravel())
            show |= (d > z[i] - .012).any(1)
    return tidy(P, N, T[show], tags, 12000.)


def reduce(P, N, T, tags, cell):
    """Cluster for the distant copy, keeping each material apart."""
    q = np.round(P / cell).astype(np.int64)
    key = np.c_[q, tags, np.round(N * 1.2).astype(np.int64)]
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel(); n = inv.max() + 1
    cnt = np.bincount(inv, minlength=n)[:, None]
    NP, NN = np.zeros((n, 3)), np.zeros((n, 3))
    np.add.at(NP, inv, P); np.add.at(NN, inv, N)
    NT = np.zeros(n, np.int64); NT[inv] = tags
    t = inv[T]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    _, i = np.unique(np.sort(t, 1), axis=0, return_index=True)
    return NP / cnt, NN / np.maximum(np.linalg.norm(NN, axis=1, keepdims=True), 1e-12), t[np.sort(i)], NT


def assemble(body, lite):
    P, N, T, tags = body
    mb = Kit(lite)
    build_front(mb); build_mirror(mb); build_windows(mb, P, T, tags); build_screens(mb, P, T, tags)
    build_rear(mb, P, T, tags); build_under(mb); patch_wing(mb, P, T, tags)
    keep = kept(P, T, tags)
    Tk = T[keep]
    pp, pn, pt = smooth_paint(P, N, Tk, tags)
    rest = Tk[tags[Tk[:, 0]] != PAINT]
    old = [(pp, pn, pt, np.full(len(pp), PAINT)), (P, N, rest, tags)]
    if lite:
        old = [tidy(*o, 12000.) for o in old]
        old[0] = seen_from_outside(*old[0])
        old = [reduce(*old[0], .062), reduce(*old[1], .040)]
    parts = [car_sculpt.smooth_weld_by_tag(*mb.build(), .0006 if not lite else .003)] + old
    if lite:
        parts[0] = reduce(*parts[0], .022)
        print("distant copy:", *(len(q[2]) for q in parts))
    n, out = 0, [[], [], [], []]
    for p, q, t, g in parts:
        out[0].append(p); out[1].append(q); out[2].append(t + n); out[3].append(g); n += len(p)
    return [np.concatenate(o) for o in out]


def main():
    if len(sys.argv) > 1:
        src = {"": sys.argv[1], "-lite": sys.argv[1].replace(".car", "-lite.car")}
        read = {s: open(p, "rb").read() for s, p in src.items()}
    else:
        read = {s: subprocess.check_output(["git", "-C", ROOT, "show", SOURCE.replace(".car", s + ".car")]) for s in ("", "-lite")}
    header, k, (body, _) = load(read[""])
    for suffix in ("", "-lite"):
        head, _, (_, wheel) = load(read[suffix])
        full = tidy(*assemble(body, bool(suffix)), k)
        wheel = tidy(*wheel, k)
        path = os.path.join(ROOT, "models", f"land-cruiser-300{suffix}.car")
        data = head + car_sculpt.pack(*full, k) + car_sculpt.pack(*wheel, k)
        with open(path, "wb") as f:
            f.write(data)
        print(f"{os.path.basename(path)}: body {len(full[2])} tris, wheel {len(wheel[2])} tris, {len(data) // 1024} KB")


if __name__ == "__main__":
    main()

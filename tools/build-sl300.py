#!/usr/bin/env python3
"""Procedural 3D generator for the 1957 Mercedes-Benz 300 SL Roadster (W198).

Generates:
  - models/sl300-roadster.car
  - models/sl300-roadster-lite.car
  - models/sl300-roadster-cockpit.bin
  - models/sl300-roadster-cockpit.webp
  - tools/previews/sl300-roadster.png
  - tools/previews/sl300-roadster-lite.png

Game space: +x right, +y up from ground (y=0), -z nose (forward), +z tail.
"""
import gzip
import importlib.util
import os
import struct
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import preview_car  # noqa: E402
import sl300_body as body  # noqa: E402
from coachwork import Probe, Sheet, add_mercedes_star, loop, number_plate, sweep, tidy  # noqa: E402
from car_sculpt import (  # noqa: E402
    ATLAS_UV,
    CkMesh as SharedCkMesh,
    add_pleated_seat,
    make_classic_atlas,
    smooth_weld_by_tag,
)

_spec = importlib.util.spec_from_file_location("convert_car", os.path.join(HERE, "convert-car.py"))
_cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cc)

PAINT, GLASS, GLOSS_BLACK, MATTE_BLACK, METAL, CHROME, TYRE = (
    _cc.PAINT, _cc.GLASS, _cc.GLOSS_BLACK, _cc.MATTE_BLACK, _cc.METAL, _cc.CHROME, _cc.TYRE
)
RED_LENS, TAIL, BRAKE, HEADLAMP, CREAM, BLUE, AMBER = (
    _cc.RED_LENS, _cc.TAIL, _cc.BRAKE, _cc.HEADLAMP, _cc.CREAM, _cc.BLUE, _cc.AMBER
)
INTERIOR, RIM, CALIPER, DISC = _cc.INTERIOR, _cc.RIM, _cc.CALIPER, _cc.DISC
TRIM_GREY, TRIM_BLACK, TRIM_TAN, TRIM_NAVY = (
    _cc.TRIM_GREY, _cc.TRIM_BLACK, _cc.TRIM_TAN, _cc.TRIM_NAVY
)

CLEAR = 23  # see-through glass, drawn in its own blended pass

# Vehicle dimensions (metres)
Z_FRONT = -1.200
Z_REAR = 1.200
HALF_TRACK = 0.720
R_WHEEL = 0.345
R_RIM = 0.205
WHEEL_W = 0.205
PROBE = Probe(body.build())

# Driver eye & steering wheel pivot (shared between exterior & cockpit)
EYE = (-0.355, 1.015, 0.140)
WHEEL_CENTER = (-0.355, 0.815, -0.455)
WHEEL_PHI = -0.43


class MeshBuilder:
    """Accumulates vertices, explicit/computed normals, triangle indices, and material tags."""

    def __init__(self, lite=False):
        self.lite = lite
        self.P = []
        self.N = []
        self.T = []
        self.TAG = []
        self.n_verts = 0

    def add_grid(self, grid_pts, tag, flip=False, mirror_x=False, smooth=True):
        nu, nv, _ = grid_pts.shape
        pts = grid_pts.reshape(-1, 3)
        tris = []
        for i in range(nu - 1):
            for j in range(nv - 1):
                a = i * nv + j
                b = (i + 1) * nv + j
                c = (i + 1) * nv + (j + 1)
                d = i * nv + (j + 1)
                if flip:
                    tris.append((a, c, b))
                    tris.append((a, d, c))
                else:
                    tris.append((a, b, c))
                    tris.append((a, c, d))
        tris = np.array(tris, dtype=np.int64)
        self._append_part(pts, tris, tag, smooth=smooth)
        if mirror_x:
            mpts = pts.copy()
            mpts[:, 0] *= -1.0
            self._append_part(mpts, tris[:, ::-1].copy(), tag, smooth=smooth)

    def _append_part(self, pts, tris, tag, normals=None, smooth=True):
        if len(tris) == 0 or len(pts) == 0:
            return
        if normals is None:
            if smooth:
                normals = _cc.face_normals(pts, tris)
            else:
                p_flat = pts[tris].reshape(-1, 3)
                a, b, c = p_flat[0::3], p_flat[1::3], p_flat[2::3]
                fn = np.cross(b - a, c - a)
                fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
                normals = np.repeat(fn, 3, axis=0)
                pts = p_flat
                tris = np.arange(len(pts), dtype=np.int64).reshape(-1, 3)
        normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        base = self.n_verts
        self.P.append(pts)
        self.N.append(normals)
        self.T.append(tris + base)
        if np.ndim(tag) == 0:
            self.TAG.append(np.full(len(pts), int(tag), dtype=np.int64))
        else:
            self.TAG.append(np.asarray(tag, dtype=np.int64))
        self.n_verts += len(pts)

    def add_quad(self, a, b, c, d, tag, up=None, mirror_x=False, subdiv=(1, 1)):
        nu, nv = subdiv
        a, b, c, d = map(lambda x: np.asarray(x, dtype=np.float64), (a, b, c, d))
        n = np.cross(b - a, d - a)
        if up is not None and np.dot(n, up) < 0:
            b, d = d, b
        u = np.linspace(0.0, 1.0, nu + 1)
        v = np.linspace(0.0, 1.0, nv + 1)
        uu, vv = np.meshgrid(u, v, indexing="ij")
        grid = (
            (1 - uu)[..., None] * (1 - vv)[..., None] * a
            + uu[..., None] * (1 - vv)[..., None] * b
            + uu[..., None] * vv[..., None] * c
            + (1 - uu)[..., None] * vv[..., None] * d
        )
        self.add_grid(grid, tag, flip=False, mirror_x=mirror_x, smooth=False)

    def add_box(self, center, half_size, tag, rot_x=0.0, rot_y=0.0, rot_z=0.0, mirror_x=False, subdiv=(1, 1)):
        cx, cy, cz = center
        hx, hy, hz = half_size
        corners = np.array([
            [-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
            [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz],
        ], dtype=np.float64)
        R = rot_matrix(rot_x, rot_y, rot_z)
        pts = corners @ R.T + np.array([cx, cy, cz])
        faces = [
            (0, 3, 2, 1), (4, 5, 6, 7),
            (0, 1, 5, 4), (2, 3, 7, 6),
            (0, 4, 7, 3), (1, 2, 6, 5),
        ]
        for i0, i1, i2, i3 in faces:
            self.add_quad(pts[i0], pts[i1], pts[i2], pts[i3], tag, mirror_x=mirror_x, subdiv=subdiv)

    def add_tube(self, path_pts, radii, tag, segs=14, closed_ends=True, mirror_x=False,
                 aspect=(1.0, 1.0), smooth=True):
        path = np.asarray(path_pts, dtype=np.float64)
        if self.lite:
            # Distant traffic copies: fewer rings and facets.
            segs = max(5, segs // 2)
            if len(path) > 16:
                keep = np.unique(np.r_[np.arange(0, len(path), 2), len(path) - 1])
                radii = radii if np.ndim(radii) == 0 else np.asarray(radii)[keep]
                path = path[keep]
        n = len(path)
        if np.ndim(radii) == 0:
            radii = np.full(n, float(radii))
        else:
            radii = np.asarray(radii, dtype=np.float64)
        tangents = np.zeros_like(path)
        tangents[0] = path[1] - path[0]
        tangents[-1] = path[-1] - path[-2]
        if n > 2:
            tangents[1:-1] = path[2:] - path[:-2]
        tangents /= np.maximum(np.linalg.norm(tangents, axis=1, keepdims=True), 1e-12)

        angles = np.linspace(0, 2 * np.pi, segs + 1)
        ca, sa = np.cos(angles) * aspect[0], np.sin(angles) * aspect[1]
        grid = np.zeros((n, segs + 1, 3), dtype=np.float64)

        t0 = tangents[0]
        up_ref = np.array([0.0, 1.0, 0.0]) if abs(t0[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
        u_vec = np.cross(t0, up_ref)
        u_vec /= np.linalg.norm(u_vec)
        v_vec = np.cross(t0, u_vec)
        for i in range(n):
            if i > 0:
                t_prev, t_curr = tangents[i - 1], tangents[i]
                axis = np.cross(t_prev, t_curr)
                sin_a = np.linalg.norm(axis)
                if sin_a > 1e-8:
                    axis /= sin_a
                    cos_a = np.clip(np.dot(t_prev, t_curr), -1.0, 1.0)
                    u_vec = rotate_vec(u_vec, axis, cos_a, sin_a)
                    v_vec = np.cross(t_curr, u_vec)
            r = radii[i]
            grid[i] = path[i] + r * (ca[:, None] * u_vec + sa[:, None] * v_vec)

        self.add_grid(grid, tag, flip=False, mirror_x=mirror_x, smooth=smooth)
        if closed_ends:
            for idx, rev in ((0, True), (-1, False)):
                center = path[idx]
                ring = grid[idx]
                cap_pts = np.vstack([center[None, :], ring])
                cap_tris = []
                for j in range(segs):
                    tri = (0, j + 2, j + 1) if rev else (0, j + 1, j + 2)
                    cap_tris.append(tri)
                cap_tris = np.array(cap_tris, dtype=np.int64)
                self._append_part(cap_pts, cap_tris, tag, smooth=False)
                if mirror_x:
                    mp = cap_pts.copy()
                    mp[:, 0] *= -1.0
                    self._append_part(mp, cap_tris[:, ::-1].copy(), tag, smooth=False)

    def add_cylinder(self, p0, p1, r0, r1, tag, segs=20, caps=True, mirror_x=False, aspect=(1.0, 1.0)):
        self.add_tube([p0, p1], [r0, r1], tag, segs=segs, closed_ends=caps, mirror_x=mirror_x, aspect=aspect)

    def add_ellipsoid(self, center, radii, tag, nu=14, nv=20, rot=(0.0, 0.0, 0.0),
                      u_range=(0.0, np.pi), v_range=(0.0, 2 * np.pi), mirror_x=False):
        if self.lite:
            nu, nv = max(5, nu // 2), max(8, nv // 2)
        u = np.linspace(u_range[0], u_range[1], nu)
        v = np.linspace(v_range[0], v_range[1], nv)
        uu, vv = np.meshgrid(u, v, indexing="ij")
        rx, ry, rz = radii
        pts = np.stack([
            rx * np.sin(uu) * np.cos(vv),
            ry * np.cos(uu),
            rz * np.sin(uu) * np.sin(vv),
        ], axis=-1)
        R = rot_matrix(*rot)
        pts = pts @ R.T + np.asarray(center)
        self.add_grid(pts, tag, flip=False, mirror_x=mirror_x, smooth=True)

    def build(self):
        return (
            np.concatenate(self.P, axis=0),
            np.concatenate(self.N, axis=0),
            np.concatenate(self.T, axis=0),
            np.concatenate(self.TAG, axis=0),
        )


def rot_matrix(rx=0.0, ry=0.0, rz=0.0):
    cx, sx = np.cos(rx), np.sin(rx)
    cy, sy = np.cos(ry), np.sin(ry)
    cz, sz = np.cos(rz), np.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def rotate_vec(v, axis, cos_a, sin_a):
    return v * cos_a + np.cross(axis, v) * sin_a + axis * np.dot(axis, v) * (1.0 - cos_a)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0 + 1e-12), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# Body shell and brightwork (the surface itself lives in sl300_body.py)
# ---------------------------------------------------------------------------

def build_body_and_exterior(mb: MeshBuilder, lite=False):
    skin = []                                  # (Sheet, tag), normals kept exact

    sheet = body.build(lite)
    for axle in (Z_FRONT, Z_REAR):
        _, sheet, edge = sheet.split(body.arch(axle))
        build_wheelhouse(mb, edge, axle)
    _, sheet, edge = sheet.split(body.grille)
    build_grille(mb, edge, lite)
    _, sheet, edge = sheet.split(body.cabin)
    build_coaming(mb, edge)

    lens, sheet, edge = sheet.split(body.lamp)
    build_headlamp(mb, lens, edge, lite)
    if not lite:
        skin.append((lens, CLEAR))
    lens, sheet, edge = sheet.split(body.tail_lamp)
    for part, tag in zip(split_tail_lens(lens), (TAIL, AMBER)):
        part.P = part.P + part.N * 0.010 * np.clip(-body.tail_lamp(part.P) / 0.02, 0, 1)[:, None]
        skin.append((part, tag))
    mb.add_tube(loop(edge, (0, 1), body.TAIL_LAMP[:2], full=False, step=2), 0.0085, CHROME, segs=10,
                closed_ends=False, mirror_x=True)

    z0, z1, y0, y1 = body.VENT
    deep, sheet, _ = sheet.split(lambda P: np.where(
        P[:, 0] > .6, body.rounded_box(P[:, 2], P[:, 1], z0 + .013, z1 - .050, y0 + .011, y1 - .011, .012), 9.))
    skin.append((deep, MATTE_BLACK))
    under, sheet, _ = sheet.split(lambda P: P[:, 1] - 0.196)
    skin.append((under, MATTE_BLACK))

    # Shut lines, about four millimetres wide.
    for shape in (body.door, body.bonnet, body.boot, body.hood_lid):
        w = 0.0034 if lite else 0.0026
        near, outer, _ = sheet.split(lambda P: shape(P) - w)
        inner, gap, _ = near.split(lambda P: shape(P) + w)
        skin.append((gap, MATTE_BLACK))
        sheet = Sheet.join(inner, outer)
    skin.append((sheet, PAINT))

    build_side_trim(mb)
    build_bumpers(mb)
    build_rear(mb)
    build_windshield(mb, lite)
    build_underbody_and_cockpit(mb)

    P, N, T, TAG, n = [], [], [], [], 0
    for part, tag in skin:
        for side in (1, -1):
            P.append(part.P * [side, 1, 1]); N.append(part.N * [side, 1, 1])
            T.append((part.T if side > 0 else part.T[:, ::-1]) + n)
            TAG.append(np.full(len(part.P), tag)); n += len(part.P)
    return tuple(map(np.concatenate, (P, N, T, TAG)))


def split_tail_lens(lens):
    amber, red, _ = lens.split(lambda P: 0.645 - P[:, 0])
    return red, amber


def build_wheelhouse(mb, edge, axle):
    """Rolled steel lip, then a dark barrel and inner wall around the wheel."""
    def tuck(P):
        q = P.copy()
        q[:, 0] -= .007
        return q

    def back(P):
        q = P.copy()
        q[:, 0] = np.minimum(q[:, 0], .44)
        return q

    def centre(P):
        return np.stack([np.full(len(P), .44), np.full(len(P), .30), np.full(len(P), axle)], 1)
    outer = edge[0][(edge[0][:, :, 0] > .4405).any(1)]
    outer = (outer, None)
    sweep(mb, outer, [tuck], PAINT)
    inner = (tuck(outer[0].reshape(-1, 3)).reshape(-1, 2, 3), None)
    sweep(mb, inner, [back, centre], MATTE_BLACK)


def build_grille(mb, edge, lite):
    cy, rx, ry = body.GRILLE
    push = lambda dz, k: (lambda P: np.stack([P[:, 0] * k, cy + (P[:, 1] - cy) * k, P[:, 2] + dz], 1))
    sweep(mb, edge, [push(.030, .985)], PAINT)
    inside = (push(.030, .985)(edge[0].reshape(-1, 3)).reshape(-1, 2, 3), None)
    sweep(mb, inside, [push(.15, .96), lambda P: np.stack([P[:, 0] * 0, P[:, 1] * 0 + cy, P[:, 2] * 0 + P[:, 2].max()], 1)], MATTE_BLACK)
    ring = loop(edge, (0, 1), (0, cy), step=2)
    mb.add_tube(ring, 0.012, CHROME, segs=10, closed_ends=False)
    face = ring[np.argmin(np.abs(ring[:, 0]) + (ring[:, 1] < cy) * 9), 2] + .020
    arc = lambda x: face + .30 * x ** 2
    # Fine egg-crate behind the star.
    for x in np.linspace(-.36, .36, 13 if lite else 25):
        h = ry * (1 - min(1, abs(x) / rx) ** 2.5) ** (1 / 2.5) * .96
        mb.add_box((x, cy, arc(x) + .055), (.0022, h, .014), METAL)
    for k in (-.66, -.33, .33, .66):
        w = rx * (1 - abs(k) ** 2.5) ** (1 / 2.5) * .96
        xs = np.linspace(-w, w, 13)
        mb.add_tube(np.stack([xs, np.full(13, cy + k * ry), arc(xs) + .058], 1), .0026, METAL, segs=6)
    for sx in (-1, 1):
        xs = np.linspace(.098, rx - .006, 12) * sx
        mb.add_tube(np.stack([xs, np.full(12, cy), arc(xs) + .016], 1), np.linspace(.0150, .0125, 12), CHROME,
                    segs=12, aspect=(.8, 1.05))
    add_mercedes_star(mb, (0.0, cy, face + .010), radius=0.100, depth=0.015)


def build_headlamp(mb, lens, edge, lite):
    """Upright glass set into the wing: round main lamp above, fog lamp below."""
    x, y, a, b = body.LAMP
    ring = loop(edge, (0, 1), (x, y), full=False, step=2)
    mb.add_tube(ring, 0.0095, CHROME, segs=10, closed_ends=False, mirror_x=True)
    (mid,), (n,) = PROBE.on_front(x, y)
    # Reflector tray: the rim of the opening drawn back into the wing.
    depth = -np.array([n[0], n[1], n[2]])
    shells = []
    for k, d in ((.985, .004), (.93, .045), (.60, .062), (.02, .066)):
        shells.append(mid + (ring - mid) * k + depth * d)
    mb.add_grid(np.stack(shells), METAL, mirror_x=True)
    R = rot_matrix(rx=np.arcsin(n[1]) * .55, ry=-np.arctan2(n[0], -n[2]) * .75)
    def at(dy, back):
        (p,), _ = PROBE.on_front(x, y + dy)
        return p + depth * back
    th = np.linspace(0, 2 * np.pi, 29)
    for dy, r, back, core in ((.040, .078, .040, HEADLAMP), (-.092, .043, .034, HEADLAMP)):
        c = at(dy, back)
        rim = np.stack([r * np.cos(th), r * np.sin(th), 0 * th], 1) @ R.T + c
        mb.add_tube(rim, .0055, CHROME, segs=8, closed_ends=False, mirror_x=True)
        rings = [np.stack([r * k * np.cos(th), r * k * np.sin(th), 0 * th + z], 1) @ R.T + c
                 for k, z in ((.98, 0.), (.90, .012), (.66, .024), (.40, .030))]
        mb.add_grid(np.stack(rings), CHROME, mirror_x=True)
        mb.add_ellipsoid(c + np.array([0, 0, .026]) @ R.T, (r * .42, r * .42, .020), core, nu=9, nv=18,
                         mirror_x=True)
    if lite:
        return


def build_coaming(mb, edge):
    """Padded leather roll around the cockpit, then trimmed walls to the floor."""
    cz = body.CABIN_Z
    pull = lambda k, dy: (lambda P: np.stack([P[:, 0] * k, P[:, 1] + dy, cz + (P[:, 2] - cz) * k], 1))
    ring = loop(edge, (0, 2), (0, cz), step=2)
    mb.add_tube(ring + [0, .002, 0], 0.013, TRIM_TAN, segs=10, closed_ends=False)
    walls = (edge[0], None)
    sweep(mb, walls, [pull(.955, -.030), pull(.985, -.20), lambda P: np.stack([P[:, 0], P[:, 1] * 0 + .25, P[:, 2]], 1)], TRIM_TAN)


def build_side_trim(mb: MeshBuilder):
    z0, z1, y0, y1 = body.VENT
    # Two bright bars bridge the cooling vent, following the wing surface.
    for y, end in ((y0 + .062, z1 - .035), (y1 - .062, z1 - .010)):
        zs = np.linspace(z0 - .004, end, 18)
        low, _ = PROBE.on_side(y0 - .030, zs)
        high, _ = PROBE.on_side(y1 + .030, zs)
        t = (y - y0) / (y1 - y0)
        xs = low[:, 0] * (1 - t) + high[:, 0] * t + .006
        r = .0115 * np.sqrt(np.clip(np.sin(np.pi * np.linspace(.06, .985, 18)), .05, 1)) * np.linspace(1.05, .7, 18)
        mb.add_tube(np.stack([xs, np.full(18, y), zs], 1), r, CHROME, segs=10, mirror_x=True, aspect=(.75, 1.))
    # Sill moulding between the wheel openings.
    zs = np.linspace(-.765, .765, 34)
    p, n = PROBE.on_side(.262, zs)
    mb.add_tube(p + n * .003, .0095, CHROME, segs=8, mirror_x=True, aspect=(.7, 1.2))
    # Door handle standing just off the skin.
    zs = np.linspace(.300, .440, 12)
    p, n = PROBE.on_side(.715, zs)
    lift = .004 + .024 * np.clip(np.sin(np.linspace(0, np.pi, 12)), 0, 1) ** .4
    mb.add_tube(p + n * lift[:, None], .0078, CHROME, segs=10, mirror_x=True, aspect=(.8, 1.1))
    p, n = PROBE.on_side(.715, .462)
    mb.add_ellipsoid(p[0] + n[0] * .003, (.008, .013, .013), CHROME, nu=8, nv=12, mirror_x=True)
    # Round door mirror on a slim stalk.
    (foot,), _ = PROBE.on_top(-.775, -.36)
    head = foot + [-.040, .105, -.012]
    mb.add_tube([foot, foot + [-.012, .055, -.006], head], [.0085, .0062, .0062], CHROME, segs=10)
    mb.add_ellipsoid(foot, (.017, .006, .022), CHROME, nu=8, nv=14)
    mb.add_ellipsoid(head, (.054, .054, .026), CHROME, nu=14, nv=22, rot=(0., .16, 0.))
    mb.add_ellipsoid(head + [.003, 0, .021], (.047, .047, .007), METAL, nu=8, nv=20, rot=(0., .16, 0.))


def plan_outline(height, front, reach):
    """Outline of the body seen from above at one height, right end to left."""
    P = PROBE.s.P
    # The bumper stands clear of everything from the sill to the grille.
    near = (P[:, 1] > height - .05) & (P[:, 1] < height + .15) & (P[:, 2] < -1.45 if front else P[:, 2] > 1.45) & (P[:, 0] > 0)
    P = P[near]
    c = -1.45 if front else 1.45
    a = np.arctan2(P[:, 0], np.abs(P[:, 2] - c))
    r = np.hypot(P[:, 0], P[:, 2] - c)
    bins = np.linspace(0, reach, 30)
    rr = np.array([r[np.abs(a - b) < .05].max() if (np.abs(a - b) < .05).any() else np.nan for b in bins])
    ok = ~np.isnan(rr)
    rr = np.interp(bins, bins[ok], rr[ok])
    # Pull tight like a strap: a pressed bumper never bends inwards.
    pts = np.stack([rr * np.sin(bins), rr * np.cos(bins)], 1)
    pts = np.concatenate([pts[:0:-1] * [-1, 1], pts])
    keep = []
    for q in pts:
        while len(keep) > 1 and np.cross(keep[-1] - keep[-2], q - keep[-1]) >= 0: keep.pop()
        keep.append(q)
    keep = np.array(keep); ka = np.arctan2(keep[:, 0], keep[:, 1])
    fine = np.concatenate([np.stack([np.linspace(a[k], b[k], 40) for k in (0, 1)], 1) for a, b in zip(keep[:-1], keep[1:])])
    rr = np.interp(bins, np.arctan2(fine[:, 0], fine[:, 1]), np.hypot(fine[:, 0], fine[:, 1]))
    for _ in range(6):
        rr[1:-1] = (rr[:-2] + 2 * rr[1:-1] + rr[2:]) / 4
        rr[0] = rr[1]
    half = np.stack([rr * np.sin(bins), np.full(30, height), c + np.where(front, -1, 1) * rr * np.cos(bins)], 1)
    return np.concatenate([half[:0:-1], half * [-1, 1, 1]])


def build_bumpers(mb: MeshBuilder):
    for front, y, reach, ox in ((True, .312, 1.22, .40), (False, .392, 1.16, .47)):
        line = plan_outline(y, front, reach)
        t = np.gradient(line, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
        out = np.cross(t, [0, 1, 0]); out *= np.sign((out[len(out) // 2, 2])) * (-1 if front else 1)
        line = line + out * .052
        n = len(line)
        taper = np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / 4., .0, 1.) ** .5
        mb.add_tube(line, .040 * (.35 + .65 * taper), CHROME, segs=16, aspect=(.46, 1.08))
        i = int(np.argmin(np.abs(line[:, 0] - ox)))
        c, o = line[i], out[i]
        mb.add_ellipsoid(c + o * .012 + [0, .022, 0], (.023, .088, .032), CHROME, nu=16, nv=16, mirror_x=True)
        mb.add_tube([c - o * .12, c], .012, MATTE_BLACK, segs=8, mirror_x=True)


def build_rear(mb: MeshBuilder):
    top = body.TAIL
    (p,), (n,) = PROBE.on_rear(0., .628)
    add_mercedes_star(mb, p + n * .004, radius=.042, depth=.007, tilt_x=float(np.arcsin(n[1])), rear=True)
    (p,), _ = PROBE.on_rear(0., .585)
    mb.add_tube([p + [-.055, -.02, .016], p + [0, -.023, .022], p + [.055, -.02, .016]], .0062, CHROME, segs=10)
    mb.add_box((0., .492, top + .010), (.262, .060, .005), CHROME)
    mb.add_box((0., .492, top + .0135), (.255, .053, .005), CREAM)
    number_plate(mb, 'S SL 300', .492, top + .0190)
    # Bright bar between the stop lamp and the indicator.
    ys = np.linspace(body.TAIL_LAMP[1] - .045, body.TAIL_LAMP[1] + .045, 9)
    p, n = PROBE.on_rear(.645, ys)
    mb.add_tube(p + n * .009, .0035, CHROME, segs=8, mirror_x=True)
    for x in (-.47, -.40):
        mb.add_tube([(x, .205, 1.95), (x, .205, 2.22), (x, .200, 2.345)], .0235, CHROME, segs=16, closed_ends=False)
        mb.add_tube([(x, .205, 1.95), (x, .205, 2.22), (x, .200, 2.340)], .0195, MATTE_BLACK, segs=14, closed_ends=True)


def build_windshield(mb: MeshBuilder, lite=False):
    ws = body.screen_grid(PROBE)
    if not lite:
        mb.add_grid(ws, CLEAR)
    mb.add_tube(ws[0], .0095, CHROME, segs=10)
    mb.add_tube(ws[-1], .0105, CHROME, segs=10)
    for side in (0, -1):
        mb.add_tube(ws[:, side], np.linspace(.0165, .0115, len(ws)), CHROME, segs=12, aspect=(.8, 1.15))
    # Wipers resting on the glass.
    for x0 in (-.34, .16):
        i = np.argmin(np.abs(ws[0, :, 0] - x0)); j = np.argmin(np.abs(ws[0, :, 0] - x0 - .30))
        off = np.array([0, .004, -.012])
        root, tip = ws[0, i] + off, ws[1, j] + off
        mb.add_tube([root, (root + tip) / 2 + [0, .004, -.003], tip], .0034, CHROME, segs=6)
        a, b = ws[1, max(i, 1)] + off, ws[1, min(j + 3, ws.shape[1] - 1)] + off
        mb.add_tube(np.linspace(a, b, 8), .0032, MATTE_BLACK, segs=6)
    # Interior mirror on the scuttle.
    mb.add_tube([(0, .870, -.655), (0, .965, -.625)], .006, CHROME, segs=8)
    mb.add_ellipsoid((0, .978, -.620), (.078, .024, .012), CHROME, nu=10, nv=20)


def build_underbody_and_cockpit(mb: MeshBuilder):
    """Underbody tray, subdivided floor/bulkhead, leather seats, dash, gauges, wheel, shifter."""
    # Cockpit carpet floor (subdivided so preview & shading are solid)
    mb.add_box((0.0, 0.225, -0.05), (0.66, 0.035, 0.66), TRIM_BLACK, subdiv=(8, 8))

    # Center transmission tunnel
    tun_z = np.linspace(-0.76, 0.58, 14)
    tun_u = np.linspace(-1.0, 1.0, 11)
    tun_grid = np.zeros((len(tun_z), len(tun_u), 3), dtype=np.float64)
    for i, z in enumerate(tun_z):
        tun_grid[i, :, 0] = tun_u * 0.135
        tun_grid[i, :, 1] = 0.24 + 0.21 * np.cos(tun_u * np.pi / 2) ** 0.75
        tun_grid[i, :, 2] = z
    mb.add_grid(tun_grid, TRIM_TAN, flip=True, smooth=True)

    # Front cockpit firewall & rear cockpit bulkhead (subdivided)
    mb.add_box((0.0, 0.51, -0.70), (0.66, 0.28, 0.02), TRIM_BLACK, subdiv=(6, 4))
    mb.add_box((0.0, 0.53, 0.60), (0.63, 0.27, 0.02), TRIM_TAN, subdiv=(6, 4))

    # Painted dashboard face + saddle-tan leather upper cowl pad (gently curved)
    mb.add_box((0.0, 0.745, -0.66), (0.64, 0.085, 0.06), PAINT, subdiv=(8, 2))
    pad_x = np.linspace(-0.63, 0.63, 24)
    pad_u = np.linspace(0.0, np.pi, 10)
    pad_grid = np.zeros((len(pad_x), len(pad_u), 3), dtype=np.float64)
    for i, x in enumerate(pad_x):
        arc_z = -0.045 * (x / 0.69) ** 2
        pad_grid[i, :, 0] = x
        pad_grid[i, :, 1] = 0.815 + 0.035 * np.sin(pad_u)
        pad_grid[i, :, 2] = -0.75 + arc_z + 0.11 * (1.0 - np.cos(pad_u)) * 0.5
    mb.add_grid(pad_grid, TRIM_TAN, flip=True, smooth=True)

    # Driver instrument binnacle hood + twin round chrome VDO dials
    mb.add_ellipsoid((-0.355, 0.825, -0.65), (0.165, 0.065, 0.085), TRIM_TAN, nu=12, nv=18,
                     u_range=(0.0, np.pi * 0.55))
    for gx in (-0.425, -0.285):
        mb.add_cylinder((gx, 0.775, -0.62), (gx, 0.775, -0.602), 0.046, 0.046, CHROME, segs=20)
        mb.add_cylinder((gx, 0.775, -0.608), (gx, 0.775, -0.600), 0.039, 0.039, CREAM, segs=20)

    mb.add_box((0.0, 0.745, -0.618), (0.095, 0.055, 0.015), CHROME)
    mb.add_box((0.0, 0.745, -0.612), (0.082, 0.042, 0.010), MATTE_BLACK)
    mb.add_tube([(0.20, 0.76, -0.62), (0.22, 0.76, -0.57), (0.50, 0.76, -0.57), (0.52, 0.76, -0.62)],
                0.0085, CHROME, segs=8)

    # Classic 300 SL slender 2-spoke ivory & chrome steering wheel
    wc = np.array(WHEEL_CENTER)
    R_w = rot_matrix(rx=WHEEL_PHI)
    col_end = wc + np.array([0.0, 0.0, -0.24]) @ R_w.T
    mb.add_cylinder(col_end, wc, 0.020, 0.018, TRIM_BLACK, segs=12)
    th_w = np.linspace(0, 2 * np.pi, 40)
    rim_local = np.stack([0.195 * np.cos(th_w), 0.195 * np.sin(th_w), np.zeros_like(th_w)], axis=-1)
    mb.add_tube(rim_local @ R_w.T + wc, 0.0092, CREAM, segs=12, closed_ends=False, smooth=True)
    th_hr = np.linspace(-0.15 * np.pi, 1.15 * np.pi, 22)
    hr_local = np.stack([0.135 * np.cos(th_hr), 0.135 * np.sin(th_hr), np.full_like(th_hr, 0.014)], axis=-1)
    mb.add_tube(hr_local @ R_w.T + wc, 0.004, CHROME, segs=8, closed_ends=True)
    for sx in (-1, 1):
        p0 = np.array([0.0, 0.0, 0.005]) @ R_w.T + wc
        p1 = np.array([sx * 0.19, -0.014, 0.0]) @ R_w.T + wc
        mb.add_cylinder(p0, p1, 0.010, 0.007, CHROME, segs=8)
    mb.add_ellipsoid(wc + np.array([0.0, 0.0, 0.012]) @ R_w.T, (0.026, 0.026, 0.010), CREAM, nu=8, nv=14, rot=(WHEEL_PHI, 0, 0))

    # Gear shifter & ivory knob
    mb.add_cylinder((0.0, 0.43, -0.34), (0.0, 0.61, -0.27), 0.0065, 0.0055, CHROME, segs=8)
    mb.add_ellipsoid((0.0, 0.622, -0.264), (0.020, 0.020, 0.020), CREAM, nu=8, nv=12)

    # Sculpted pleated saddle-tan leather bucket seats (properly detailed & visible!)
    add_pleated_seat(mb, -0.355, 0.345, 0.255, width=0.45, depth=0.46, back_h=0.61, recline=0.26,
                     leather_m=TRIM_TAN, mirror_x=True)


# ---------------------------------------------------------------------------
# Classic 1957 300 SL Wheel
# ---------------------------------------------------------------------------

def build_wheel():
    mb = MeshBuilder()
    hw = WHEEL_W * 0.5

    prof = [
        (-hw * 0.84, R_RIM),
        (-hw * 0.99, R_RIM + 0.038),
        (-hw * 1.00, R_RIM + 0.088),
        (-hw * 0.90, R_WHEEL - 0.015),
        (-hw * 0.65, R_WHEEL),
        (0.0, R_WHEEL + 0.002),
        (hw * 0.65, R_WHEEL),
        (hw * 0.90, R_WHEEL - 0.015),
        (hw * 1.00, R_RIM + 0.088),
        (hw * 0.99, R_RIM + 0.038),
        (hw * 0.84, R_RIM),
    ]
    n_seg = 44
    th = np.linspace(0, 2 * np.pi, n_seg)
    tyre_grid = np.zeros((len(prof), n_seg, 3), dtype=np.float64)
    for i, (px, pr) in enumerate(prof):
        tyre_grid[i, :, 0] = px
        tyre_grid[i, :, 1] = pr * np.sin(th)
        tyre_grid[i, :, 2] = pr * np.cos(th)
    mb.add_grid(tyre_grid, TYRE, flip=True, smooth=True)

    mb.add_cylinder((-hw * 0.62, 0.0, 0.0), (hw * 0.05, 0.0, 0.0),
                    R_RIM * 0.78, R_RIM * 0.78, DISC, segs=32)

    def turn(profile, tag, segs=n_seg):
        a = np.linspace(0, 2 * np.pi, segs)
        g = np.zeros((len(profile), segs, 3))
        for i, (px, pr) in enumerate(profile):
            g[i] = np.stack([np.full(segs, px), pr * np.sin(a), pr * np.cos(a)], 1)
        mb.add_grid(g, tag, flip=True)

    # Pressed steel disc in body colour inside a bright trim ring.
    face = [(.030, .186), (.034, .178), (.030, .172), (.046, .160), (.055, .146), (.057, .132), (.052, .116), (.046, .100), (.046, .080)]
    turn(face, PAINT)
    turn([(-hw * .84, .204), (.020, .186), (.030, .184)], METAL)
    turn([(.028, .184), (.052, .187), (.070, .194), (.079, .203), (.080, .211), (.074, .216)], CHROME)
    # Cooling slots punched around the shoulder of the disc.
    for k in range(12):
        a = 2 * np.pi * k / 12 + np.linspace(-.115, .115, 7)
        half = .0075 * np.sqrt(np.clip(1 - np.linspace(-1, 1, 7) ** 4, 0, 1))
        g = np.zeros((2, 7, 3))
        for i, sgn in enumerate((-1, 1)):
            r = .1605 + sgn * half
            g[i] = np.stack([np.interp(r, [.146, .160, .172], [.055, .046, .030]) + .0012, r * np.sin(a), r * np.cos(a)], 1)
        mb.add_grid(g, MATTE_BLACK, flip=True)
    # Domed hub cap with a raised star.
    turn([(.046, .101), (.054, .100), (.062, .094), (.070, .080), (.075, .060), (.0775, .036), (.078, .001)], CHROME)
    for k in range(3):
        a = np.pi / 2 + k * 2 * np.pi / 3
        at = lambda r, t, x: (x, r * np.sin(t), r * np.cos(t))
        pts = np.array([(.0835, 0, 0), at(.050, a, .0785), at(.0085, a + np.pi / 3, .0785), at(.0085, a - np.pi / 3, .0785)])
        mb._append_part(pts, np.array([[0, 2, 1], [0, 1, 3]]), METAL, smooth=False)

    return mb.build()


# ---------------------------------------------------------------------------
# Cockpit Builder (CKP4 format)
# ---------------------------------------------------------------------------

def build_cockpit_files(outdir):
    CK_PAINT = 18
    CK_DIALS = 20
    CK_MIRROR = 24
    CK_WING = 25
    CK_SCREEN = 26
    CK_SIDE = 27
    CK_CHROME = 7
    CK_METAL_SATIN = 31
    CK_BLACK_GLOSS = 5
    CK_LEATHER = 90
    CK_PLASTIC = 91
    CK_GLOSS = 92
    CK_METAL = 93
    CK_FABRIC = 94

    sheet = make_classic_atlas(seed=1957, size=512, leather_rgb=(0.64, 0.34, 0.16))
    cabin, wheel, glass = SharedCkMesh(), SharedCkMesh(), SharedCkMesh()

    # The same bonnet and wings as the outside of the car, scuttle to lamps.
    z_h = np.linspace(-2.00, -0.655, 44)
    u_h = np.linspace(-1.0, 1.0, 61)
    hood_ck = np.zeros((len(z_h), len(u_h), 3), dtype=np.float64)
    for i, z in enumerate(z_h):
        reach = (body.WIDTH(z) - 0.030) * body.end_round(z - body.NOSE, .50, 2.35)
        hood_ck[i], _ = PROBE.on_top(u_h * reach, z)
    cabin.add_grid(hood_ck, CK_PAINT, flip=True)
    # Padded lip that rolls from the scuttle edge down behind the dash top.
    lip = np.zeros((6, 41, 3))
    xs = np.linspace(-0.700, 0.700, 41)
    edge, _ = PROBE.on_top(xs, np.full(41, -0.662))
    for k, (dy, dz) in enumerate(((-.004, 0.), (.007, .010), (.008, .022), (-.002, .034), (-.030, .038), (-.085, .030))):
        lip[k] = edge + [0, dy, dz]
    cabin.add_grid(lip, CK_LEATHER, uv_box=ATLAS_UV["leather_tan"], flip=True)
    for nx in (-0.22, 0.22):
        cabin.add_ellipsoid((nx, 0.888, -0.805), (0.008, 0.007, 0.010), CK_CHROME)

    # Door tops, stitched leather coaming, and inner door cards
    z_dc = np.linspace(-0.74, 0.56, 16)
    coam = np.zeros((len(z_dc), 4, 3), dtype=np.float64)
    for i, z in enumerate(z_dc):
        xe = body.WIDTH(z) - 0.048
        ye = PROBE.on_top(xe, z)[0][0, 1]
        coam[i] = [(xe, ye, z), (xe - 0.045, ye + 0.014, z), (xe - 0.13, ye + 0.010, z), (xe - 0.145, 0.35, z)]
    cabin.add_grid(coam[:, :2], CK_PAINT, flip=True, mirror_x=True)
    cabin.add_grid(coam[:, 1:], CK_LEATHER, uv_box=ATLAS_UV["leather_tan"], flip=True, mirror_x=True)
    # Chrome door latch & window winder handle inside doors
    cabin.add_box((-0.715, 0.720, -0.34), (0.008, 0.012, 0.055), CK_CHROME, mirror_x=True)
    cabin.add_tube([(-0.710, 0.630, -0.45), (-0.692, 0.630, -0.45), (-0.692, 0.680, -0.48)], 0.007, CK_CHROME, segs=8, mirror_x=True)
    cabin.add_ellipsoid((-0.688, 0.682, -0.482), (0.011, 0.011, 0.011), 34)

    # Curved painted W198 Roadster lower dashboard + stitched leather padded upper dash cowl
    nu_d = 32
    xs_d = np.linspace(-0.69, 0.69, nu_d)
    ys_l = np.linspace(0.615, 0.816, 10)
    dash_g = np.zeros((len(ys_l), nu_d, 3), dtype=np.float64)
    for j, y in enumerate(ys_l):
        t = (y - 0.615) / (0.816 - 0.615)
        dash_g[j, :, 0] = xs_d
        dash_g[j, :, 1] = y - 0.016 * (xs_d / 0.69) ** 2
        dash_g[j, :, 2] = -0.592 - 0.055 * (xs_d / 0.69) ** 2 - 0.014 * t
    cabin.add_grid(dash_g, CK_PAINT, flip=False)

    # Double-arched stitched saddle-tan leather upper dash roll
    pad_x = np.linspace(-0.70, 0.70, 32)
    pad_u = np.linspace(0.0, np.pi, 14)
    pad_g = np.zeros((len(pad_x), len(pad_u), 3), dtype=np.float64)
    for i, x in enumerate(pad_x):
        arc_z = -0.055 * (x / 0.69) ** 2
        eyebrow = 0.068 * np.exp(-((x + 0.355) / 0.165) ** 2)
        y_drop = -0.016 * (x / 0.69) ** 2
        pad_g[i, :, 0] = x
        pad_g[i, :, 1] = 0.815 + y_drop + (0.030 + eyebrow) * np.sin(pad_u)
        pad_g[i, :, 2] = -0.755 + arc_z + (0.145 + eyebrow * 0.45) * (1.0 - np.cos(pad_u)) * 0.5
    cabin.add_grid(pad_g, CK_LEATHER, uv_box=ATLAS_UV["leather_tan"], flip=True)

    # Recessed black instrument surround backing card (safely behind proud chrome dial bezels)
    cabin.add_quad((-0.505, 0.715, -0.614), (-0.205, 0.715, -0.606),
                   (-0.205, 0.835, -0.616), (-0.505, 0.835, -0.624), CK_BLACK_GLOSS, flip=False)
    for k_g, gx, u0, u1 in ((0, -0.428, 0.04, 0.44), (1, -0.282, 0.56, 0.96)):
        g_z = -0.582 - 0.048 * (gx / 0.69) ** 2
        cabin.add_dial_pod((gx, 0.775, g_z), 0.047, -0.06, u0, u1, bezel_m=CK_CHROME, cup_m=CK_BLACK_GLOSS,
                           uv_bezel=ATLAS_UV["brushed_alu"], rim_w=0.0055, segs=32)

    # Center VDO quartz clock + brushed aluminum Becker Mexico radio faceplate + dash speaker grille
    cabin.add_quad((-0.092, 0.822, -0.665), (0.092, 0.822, -0.665),
                   (0.092, 0.830, -0.715), (-0.092, 0.830, -0.715), CK_FABRIC, uv_box=ATLAS_UV["carpet"])
    cabin.add_dial_pod((0.0, 0.785, -0.588), 0.028, -0.05, 0.44, 0.56, bezel_m=CK_CHROME, cup_m=CK_BLACK_GLOSS, rim_w=0.004)
    # Becker radio brushed fascia + ivory push-buttons + chrome rotary tuning knobs
    cabin.add_box((0.0, 0.712, -0.588), (0.088, 0.028, 0.008), CK_METAL, uv_box=ATLAS_UV["brushed_alu"])
    cabin.add_box((0.0, 0.718, -0.579), (0.056, 0.011, 0.004), CK_BLACK_GLOSS)
    for bx in np.linspace(-0.042, 0.042, 5):
        cabin.add_box((bx, 0.696, -0.577), (0.007, 0.004, 0.005), 34)
    for kx in (-0.072, 0.072):
        cabin.add_tube([(kx, 0.712, -0.584), (kx, 0.712, -0.564)], 0.009, CK_CHROME, segs=12)
        cabin.add_ellipsoid((kx, 0.712, -0.562), (0.007, 0.007, 0.004), 34)

    # Row of classic ivory/chrome toggle knobs & starter button along lower dash edge
    for kx in (-0.54, -0.17, -0.12, 0.13):
        kz = -0.594 - 0.055 * (kx / 0.69) ** 2
        cabin.add_tube([(kx, 0.658, kz), (kx, 0.658, kz + 0.018)], 0.006, CK_CHROME, segs=10)
        cabin.add_ellipsoid((kx, 0.658, kz + 0.020), (0.008, 0.008, 0.005), 34)

    # Passenger curved chrome grab handle & stitched glovebox door border
    cabin.add_tube([(0.18, 0.755, -0.605), (0.20, 0.755, -0.548), (0.48, 0.755, -0.548), (0.50, 0.755, -0.618)],
                   0.0075, CK_CHROME, segs=10)
    cabin.add_box((0.34, 0.705, -0.600), (0.145, 0.048, 0.005), CK_PAINT)
    cabin.add_box((0.46, 0.715, -0.594), (0.010, 0.010, 0.006), CK_CHROME)

    # Under-dash woven footwell bulkhead + leather center transmission tunnel + slender shifter
    cabin.add_quad((-0.68, 0.25, -0.64), (0.68, 0.25, -0.64), (0.68, 0.615, -0.60), (-0.68, 0.615, -0.60),
                   CK_FABRIC, uv_box=ATLAS_UV["leather_tan"])
    tun_z = np.linspace(-0.62, 0.45, 14)
    tun_u = np.linspace(-1.0, 1.0, 11)
    tun_g = np.zeros((len(tun_z), len(tun_u), 3), dtype=np.float64)
    for i, z in enumerate(tun_z):
        tun_g[i, :, 0] = tun_u * 0.135
        tun_g[i, :, 1] = 0.25 + 0.21 * np.cos(tun_u * np.pi / 2) ** 0.75
        tun_g[i, :, 2] = z
    cabin.add_grid(tun_g, CK_LEATHER, uv_box=ATLAS_UV["leather_tan"], flip=True)
    # Pleated leather shifter gaiter + slim chrome stalk + ivory knob
    cabin.add_ellipsoid((0.0, 0.46, -0.34), (0.048, 0.032, 0.056), CK_LEATHER, uv_box=ATLAS_UV["leather_tan"])
    cabin.add_tube([(0.0, 0.46, -0.34), (0.0, 0.615, -0.275)], 0.0058, CK_CHROME, segs=10)
    cabin.add_ellipsoid((0.0, 0.628, -0.268), (0.020, 0.019, 0.020), 34)

    # Panoramic curved windscreen + polished chrome frame + quarter vent glass wings!
    ws = body.screen_grid(PROBE, 41, 10)
    glass.add_grid(ws, CK_SCREEN, uv_box=(0.04, 0.04, 0.96, 0.96), flip=False)
    cabin.add_tube(ws[0], 0.011, CK_CHROME, segs=10)
    cabin.add_tube(ws[-1], 0.012, CK_CHROME, segs=10)
    cabin.add_tube(ws[:, 0], 0.013, CK_CHROME, segs=10)
    cabin.add_tube(ws[:, -1], 0.013, CK_CHROME, segs=10)
    # Slender chrome dash-mounted rearview mirror + beveled silver backing
    cabin.add_tube([(0.0, 0.840, -0.66), (0.0, 0.945, -0.635)], 0.0055, CK_CHROME, segs=10)
    cabin.add_box((0.0, 0.955, -0.630), (0.074, 0.022, 0.007), CK_CHROME)
    cabin.add_quad((-0.068, 0.938, -0.621), (0.068, 0.938, -0.621),
                   (0.068, 0.972, -0.621), (-0.068, 0.972, -0.621),
                   CK_MIRROR, uv_box=(0.05, 0.05, 0.95, 0.95))

    # Driver's door mirror, where the outside model carries it.
    (foot,), _ = PROBE.on_top(-.775, -.36)
    head = foot + [-.040, .105, -.012]
    cabin.add_tube([foot, foot + [-.012, .055, -.006], head], .0070, CK_CHROME, segs=10)
    cabin.add_ellipsoid(head, (.054, .054, .026), CK_CHROME)
    r = .036
    cabin.add_quad(head + [-r, -r, .030], head + [r, -r, .024], head + [r, r, .024], head + [-r, r, .030],
                   CK_WING, uv_box=(0.05, 0.05, 0.95, 0.95))

    # Authentic slim 300 SL ivory Bakelite 2-spoke steering wheel + slender half chrome horn ring
    wheel.add_classic_wheel(
        (0.0, 0.0, 0.0), 0.0, rim_r=0.195, tube_r=0.0085,
        rim_m=34, spoke_m=CK_CHROME, hub_m=CK_CHROME,
        rim_uv=ATLAS_UV["ivory"], spoke_uv=ATLAS_UV["brushed_alu"],
        spoke_angles=(-6.0, 186.0), spoke_w=(0.028, 0.020),
        wire_spokes=False, horn_ring=False, emblem_m=34,
    )
    # Horn ring inside the reach of the driver's thumbs.
    a = np.linspace(0, 2 * np.pi, 49)
    wheel.add_tube(np.stack([.098 * np.cos(a), .098 * np.sin(a), 0 * a + .016], 1), .0034, CK_CHROME, segs=8)
    for t in (np.radians(35), np.radians(145), np.radians(270)):
        wheel.add_tube([(.028 * np.cos(t), .028 * np.sin(t), .018), (.098 * np.cos(t), .098 * np.sin(t), .016)], .0028, CK_CHROME, segs=8)

    c0 = WHEEL_CENTER
    out = struct.pack(">I", 0x434B5034) + struct.pack("<4f", *c0, WHEEL_PHI)
    out += cabin.pack() + wheel.pack() + glass.pack()

    bin_path = os.path.join(outdir, "sl300-roadster-cockpit.bin")
    webp_path = os.path.join(outdir, "sl300-roadster-cockpit.webp")
    with open(bin_path, "wb") as f:
        f.write(gzip.compress(out, 9, mtime=0))
    Image.fromarray(sheet).save(webp_path, quality=88, method=6)
    print(f"Cockpit: {os.path.getsize(bin_path) // 1024} KB bin, {os.path.getsize(webp_path) // 1024} KB webp")


def main():
    outdir = os.path.join(ROOT, "models")
    prevdir = os.path.join(HERE, "previews")
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(prevdir, exist_ok=True)

    k = 12000.0
    magic = 827479123

    for suffix, lite, bb, bw in (("", False, 85000, 9000), ("-lite", True, 35000, 3500)):
        mb = MeshBuilder(lite)
        skin = build_body_and_exterior(mb, lite=lite)
        bp_raw, bn_raw, bt_raw, btag_raw = mb.build()
        wp_raw, wn_raw, wt_raw, wtag_raw = build_wheel()
        tail_z = body.TAIL + 0.06
        header = struct.pack("<I6f", magic, HALF_TRACK, R_WHEEL, R_WHEEL, Z_REAR, Z_FRONT, tail_z)

        bp, bn, bt, btag = smooth_weld_by_tag(bp_raw, bn_raw, bt_raw, btag_raw, 0.0008)
        # The skin keeps its exact normals, so it joins after welding.
        bt = np.concatenate([bt, skin[2] + len(bp)])
        bp, bn, btag = (np.concatenate(x) for x in ((bp, skin[0]), (bn, skin[1]), (btag, skin[3])))
        # The game peels calipers off the tail of the list; end on paint.
        wp, wn, wt, wtg = _cc.weld(wp_raw, wn_raw, wt_raw, wtag_raw, 0.0005, nbins=4)
        bp, bn, bt, btag = tidy(bp, bn, bt, btag, k)
        wp, wn, wt, wtg = tidy(wp, wn, wt, wtg, k)
        data = header + _cc.pack(bp, bn, bt, btag, k) + _cc.pack(wp, wn, wt, wtg, k)
        car_path = os.path.join(outdir, f"sl300-roadster{suffix}.car")
        with open(car_path, "wb") as f:
            f.write(data)
        print(f"sl300-roadster{suffix}.car: body={len(bt)} tris, wheel={len(wt)} tris, size={len(data)//1024} KB")

        hdr, meshes = preview_car.read_car(car_path)
        preview_car.sheet(*preview_car.assemble(hdr, meshes), os.path.join(prevdir, f"sl300-roadster{suffix}.png"))

    build_cockpit_files(outdir)


if __name__ == "__main__":
    main()

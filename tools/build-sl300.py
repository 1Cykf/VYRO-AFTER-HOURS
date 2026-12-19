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
from car_sculpt import smooth_weld_by_tag  # noqa: E402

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

# Vehicle dimensions (metres)
Z_FRONT = -1.200
Z_REAR = 1.200
HALF_TRACK = 0.720
R_WHEEL = 0.345
R_RIM = 0.205
WHEEL_W = 0.205
R_ARCH = 0.402

# Driver eye & steering wheel pivot (shared between exterior & cockpit)
EYE = (-0.355, 1.015, 0.140)
WHEEL_CENTER = (-0.355, 0.815, -0.455)
WHEEL_PHI = -0.43


class MeshBuilder:
    """Accumulates vertices, explicit/computed normals, triangle indices, and material tags."""

    def __init__(self):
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
# 300 SL Roadster Parametric Body Surface
# ---------------------------------------------------------------------------

def roadster_dimensions(z):
    """Return key sculptural parameters at station z in [-2.22, 2.24]."""
    w = 0.855 * np.ones_like(z)
    # Smooth nose rounding from z=-1.52 forward to z=-2.22
    t_nose = smoothstep(-2.22, -1.52, z)
    w = np.where(z < -1.52, 0.56 + 0.305 * (t_nose ** 0.55), w)
    # Front fender flare around z = -1.20
    w += 0.024 * np.exp(-((z - Z_FRONT) / 0.36) ** 2)
    # Subtle waist tuck around z = -0.15
    w -= 0.022 * np.exp(-((z + 0.15) / 0.55) ** 2)
    # Rear haunch swell around z = +1.12
    w += 0.030 * np.exp(-((z - 1.12) / 0.44) ** 2)
    # Graceful European boat-tail taper from z=+1.42 to +2.24
    t_tail = smoothstep(1.42, 2.24, z)
    w -= 0.235 * (t_tail ** 1.25)

    # Bottom rocker sill height
    y_bot = np.full_like(z, 0.165)
    y_bot += 0.140 * smoothstep(-1.55, -2.22, z) ** 1.4
    y_bot += 0.155 * smoothstep(1.52, 2.24, z) ** 1.35

    # Beltline / fender-top shoulder height
    y_belt = np.interp(
        z,
        [-2.22, -2.00, -1.65, -1.20, -0.74, -0.12, 0.56, 1.08, 1.65, 2.24],
        [0.640, 0.745, 0.805, 0.840, 0.835, 0.790, 0.838, 0.855, 0.790, 0.660],
    )

    # Centerline hood / deck height
    y_center = np.interp(
        z,
        [-2.22, -2.00, -1.60, -1.20, -0.74, 0.56, 0.82, 1.25, 1.75, 2.24],
        [0.645, 0.735, 0.805, 0.845, 0.875, 0.855, 0.865, 0.835, 0.768, 0.675],
    )
    return w, y_bot, y_belt, y_center


def arch_cutout_y(z):
    _, y_bot, _, _ = roadster_dimensions(z)
    y_open = y_bot.copy()
    for za in (Z_FRONT, Z_REAR):
        dz = np.abs(z - za)
        inside = dz < R_ARCH
        y_arch = R_WHEEL + np.sqrt(np.maximum(0.0, R_ARCH ** 2 - dz ** 2))
        y_open = np.where(inside, np.maximum(y_open, y_arch), y_open)
    return y_open


def eyebrow_flare(z, y):
    flare = np.zeros_like(z)
    for za in (Z_FRONT, Z_REAR):
        dz = np.abs(z - za)
        r_from_hub = np.hypot(dz, y - R_WHEEL)
        band = np.exp(-((r_from_hub - (R_ARCH + 0.032)) / 0.036) ** 2)
        above = smoothstep(R_WHEEL - 0.02, R_WHEEL + 0.14, y)
        z_mask = 1.0 - smoothstep(R_ARCH + 0.01, R_ARCH + 0.14, dz)
        flare += 0.044 * band * above * z_mask
    return flare


def hood_power_bulges(x_frac, z):
    z_env = smoothstep(-2.06, -1.76, z) * (1.0 - smoothstep(-0.92, -0.73, z))
    bx = np.exp(-((np.abs(x_frac) - 0.25) / 0.13) ** 2)
    return 0.030 * z_env * bx


def side_gill_indent(z, y):
    z_env = smoothstep(-0.84, -0.74, z) * (1.0 - smoothstep(-0.50, -0.38, z))
    y_env = smoothstep(0.47, 0.54, y) * (1.0 - smoothstep(0.65, 0.72, y))
    return -0.028 * z_env * y_env


def build_body_and_exterior(mb: MeshBuilder, lite=False):
    s = 0.45 if lite else 1.0
    z_vals = np.unique(np.concatenate([
        np.linspace(-2.22, -1.96, max(6, int(12 * s))),
        np.linspace(-1.96, -1.60, max(6, int(12 * s))),
        np.linspace(-1.60, -0.78, max(16, int(34 * s))),
        np.linspace(-0.78, -0.35, max(8, int(16 * s))),
        np.linspace(-0.35, 0.56, max(10, int(20 * s))),
        np.linspace(0.56, 0.78, max(5, int(10 * s))),
        np.linspace(0.78, 1.60, max(16, int(34 * s))),
        np.linspace(1.60, 2.24, max(10, int(20 * s))),
    ]))
    nz = len(z_vals)
    w_arr, y_bot_arr, y_belt_arr, y_center_arr = roadster_dimensions(z_vals)
    y_open_arr = arch_cutout_y(z_vals)

    # 1. Outer flank skin (right half x >= 0, mirrored to left)
    nv_side = 10 if lite else 18
    v_side = np.linspace(0.0, 1.0, nv_side)
    side_grid = np.zeros((nz, nv_side, 3), dtype=np.float64)
    for i, z in enumerate(z_vals):
        y0 = y_open_arr[i]
        y1 = y_belt_arr[i]
        ys = y0 + (y1 - y0) * v_side
        tuck_low = 0.082 * ((1.0 - smoothstep(0.16, 0.44, ys)) ** 1.6)
        tuck_top = 0.048 * (v_side ** 2.2)
        xs = w_arr[i] - tuck_low - tuck_top
        xs += eyebrow_flare(np.full_like(ys, z), ys)
        xs += side_gill_indent(np.full_like(ys, z), ys)
        nose_round = smoothstep(-1.88, -2.22, z)
        tail_round = smoothstep(1.94, 2.24, z)
        xs *= 1.0 - (0.16 * nose_round + 0.08 * tail_round) * (1.0 - np.sin(np.pi * np.clip(v_side, 0.08, 0.92))) ** 1.3
        xs -= 0.035 * nose_round * (v_side ** 3.0)
        z_curve = np.full_like(ys, z)
        if z < -1.88:
            z_curve += 0.055 * nose_round * (1.0 - v_side * 0.45)
        side_grid[i, :, 0] = xs
        side_grid[i, :, 1] = ys
        side_grid[i, :, 2] = z_curve

    mb.add_grid(side_grid, PAINT, flip=True, mirror_x=True, smooth=True)

    # 2. Inner wheel-arch return lip & recessed dark wheelhouse drums (tucked strictly below fender crown!)
    for za in (Z_FRONT, Z_REAR):
        angs = np.linspace(-0.08, np.pi + 0.08, 28)
        ca, sa = np.cos(angs), np.sin(angs)
        arch_z = np.clip(za - R_ARCH * ca, za - R_ARCH + 0.005, za + R_ARCH - 0.005)
        arch_y = R_WHEEL + R_ARCH * sa
        w_a, _, _, _ = roadster_dimensions(arch_z)
        x_outer = w_a + eyebrow_flare(arch_z, arch_y) - 0.082 * ((1.0 - smoothstep(0.16, 0.44, arch_y)) ** 1.6)
        lip_grid = np.zeros((len(angs), 3, 3), dtype=np.float64)
        lip_grid[:, 0] = np.stack([x_outer, arch_y, arch_z], axis=-1)
        lip_grid[:, 1] = np.stack([x_outer - 0.025, arch_y - 0.014, arch_z], axis=-1)
        lip_grid[:, 2] = np.stack([x_outer - 0.055, arch_y - 0.026, arch_z], axis=-1)
        mb.add_grid(lip_grid, PAINT, flip=True, mirror_x=True, smooth=True)

        # Inner dark wheelhouse drum: radius 0.365 (stays safely below 0.71m, zero poke-through!)
        r_drum = 0.362
        dz_d = np.clip(za - r_drum * ca, za - r_drum, za + r_drum)
        dy_d = R_WHEEL + r_drum * sa
        tub_grid = np.zeros((len(angs), 3, 3), dtype=np.float64)
        tub_grid[:, 0] = lip_grid[:, 2]
        tub_grid[:, 1] = np.stack([np.full_like(dy_d, 0.46), dy_d, dz_d], axis=-1)
        tub_grid[:, 2] = np.stack([np.full_like(dy_d, 0.46), np.full_like(dy_d, 0.21), dz_d], axis=-1)
        mb.add_grid(tub_grid, MATTE_BLACK, flip=True, mirror_x=True, smooth=True)

    # 3. Hood & Front Fender Crowns (z <= -0.735)
    z_hood = z_vals[z_vals <= -0.735]
    x_hood_edge = side_grid[:len(z_hood), -1, 0]
    y_hood_edge = side_grid[:len(z_hood), -1, 1]
    z_hood_edge = side_grid[:len(z_hood), -1, 2]
    _, _, _, y_hood_ctr = roadster_dimensions(z_hood)
    nu_h = 16 if lite else 28
    u_h = np.linspace(-1.0, 1.0, nu_h)
    hood_grid = np.zeros((len(z_hood), nu_h, 3), dtype=np.float64)
    for i, z in enumerate(z_hood):
        xe = x_hood_edge[i]
        ye = y_hood_edge[i]
        ze = z_hood_edge[i]
        yc = y_hood_ctr[i]
        fender_ridge = np.exp(-((np.abs(u_h) - 0.74) / 0.18) ** 2) * 0.018 * smoothstep(-2.20, -1.65, z)
        base_arch = yc + (ye - yc) * (np.abs(u_h) ** 2.1)
        bulge = hood_power_bulges(u_h, np.full_like(u_h, z))
        edge_roll = -0.010 * (np.abs(u_h) ** 6)
        hood_grid[i, :, 0] = u_h * xe
        hood_grid[i, :, 1] = base_arch + fender_ridge + bulge + edge_roll
        # Smooth nose arc in Z
        hood_grid[i, :, 2] = z + (ze - z) * (np.abs(u_h) ** 2.0)
    mb.add_grid(hood_grid, PAINT, flip=True, smooth=True)

    # 4. Rear Decklid & Boot (z >= 0.555)
    i_rear_start = int(np.searchsorted(z_vals, 0.555))
    z_deck = z_vals[i_rear_start:]
    x_deck_edge = side_grid[i_rear_start:, -1, 0]
    y_deck_edge = side_grid[i_rear_start:, -1, 1]
    z_deck_edge = side_grid[i_rear_start:, -1, 2]
    _, _, _, y_deck_ctr = roadster_dimensions(z_deck)
    deck_grid = np.zeros((len(z_deck), nu_h, 3), dtype=np.float64)
    for i, z in enumerate(z_deck):
        xe = x_deck_edge[i]
        ye = y_deck_edge[i]
        ze = z_deck_edge[i]
        yc = y_deck_ctr[i]
        tonneau = 0.028 * smoothstep(0.56, 0.68, z) * (1.0 - smoothstep(0.84, 1.05, z)) * (1.0 - u_h ** 2)
        crown = yc + (ye - yc) * (np.abs(u_h) ** 2.0) + tonneau
        deck_grid[i, :, 0] = u_h * xe
        deck_grid[i, :, 1] = crown
        deck_grid[i, :, 2] = z + (ze - z) * (np.abs(u_h) ** 2.0)
    mb.add_grid(deck_grid, PAINT, flip=True, smooth=True)

    # 5. Cockpit Top Door Sills & Coaming Roll (mirrored)
    i_cab0 = len(z_hood) - 1
    i_cab1 = i_rear_start + 1
    z_cab = z_vals[i_cab0:i_cab1]
    coam_grid = np.zeros((len(z_cab), 5, 3), dtype=np.float64)
    for i, z in enumerate(z_cab):
        xe = side_grid[i_cab0 + i, -1, 0]
        ye = side_grid[i_cab0 + i, -1, 1]
        xi = xe - 0.135
        coam_grid[i] = [
            (xe, ye, z),
            (xe - 0.035, ye + 0.012, z),
            (xi + 0.035, ye + 0.014, z),
            (xi, ye - 0.012, z),
            (xi - 0.010, 0.25, z),
        ]
    mb.add_grid(coam_grid[:, :2], PAINT, flip=True, mirror_x=True, smooth=True)
    mb.add_grid(coam_grid[:, 1:], TRIM_TAN, flip=True, mirror_x=True, smooth=True)

    # 6. Front Nose Cap, Oval Mercedes Grille Opening, & Recessed Valance
    build_front_nose_and_grille(mb, side_grid[0], hood_grid[0])

    # 7. Rear Tail Cap, Taillights, Exhausts, & Plate
    build_rear_tail(mb, side_grid[-1], deck_grid[-1])

    # 8. Underbody Floorpan & Closed Cockpit Tub
    build_underbody_and_cockpit(mb)

    # 9. Stacked Euro Headlamps (Left & Right, flush onto front fenders)
    build_headlamps(mb)

    # 10. Side Fender Cooling Gills + Chrome Spears + Rocker Trim + Door Handles + Mirror
    build_side_trim_and_mirror(mb)

    # 11. Wrap-around Chrome Front & Rear Bumpers with Overriders
    build_bumpers(mb)

    # 12. Wrap-around Panoramic Windshield, Chrome Frame & Wipers
    build_windshield(mb)


def build_front_nose_and_grille(mb: MeshBuilder, front_side_col, front_hood_row):
    """Build a watertight rounded front nose cone enclosing the oval Mercedes grille."""
    # Exact perimeter loop around the front edge of hood + left/right side_grid[0] + bottom chin
    gx, gy, gz = 0.0, 0.485, -2.238
    rx, ry = 0.390, 0.142

    # Build a smooth closed perimeter contour from front_hood_row and front_side_col
    # Top edge: right-to-left along front_hood_row[::-1]
    # Left edge: top-to-bottom along (-x, y, z) of front_side_col[::-1]
    # Bottom edge: left-to-right along chin
    # Right edge: bottom-to-top along front_side_col
    top_pts = front_hood_row[::-1]  # x from +xe to -xe
    left_pts = front_side_col[::-1].copy()
    left_pts[:, 0] *= -1.0
    bot_xs = np.linspace(left_pts[-1, 0], front_side_col[0, 0], 14)
    bot_ys = 0.305 + 0.025 * (bot_xs / front_side_col[0, 0]) ** 2
    bot_zs = -2.215 + 0.060 * (bot_xs / front_side_col[0, 0]) ** 2
    bot_pts = np.stack([bot_xs, bot_ys, bot_zs], axis=-1)
    right_pts = front_side_col

    perim = np.vstack([top_pts, left_pts[1:], bot_pts[1:], right_pts[1:]])
    # Parameterize perimeter by angle around (gx, gy) so inner oval & outer nose map 1-to-1!
    n_ang = 64
    angs = np.linspace(0, 2 * np.pi, n_ang)
    # Sample outer perimeter at each angle
    p_ang = np.arctan2(perim[:, 1] - gy, perim[:, 0] - gx)
    p_ang = np.mod(p_ang, 2 * np.pi)
    order = np.argsort(p_ang)
    p_ang = p_ang[order]
    perim = perim[order]
    # Wrap for interpolation
    p_ang_w = np.concatenate([p_ang - 2 * np.pi, p_ang, p_ang + 2 * np.pi])
    perim_w = np.vstack([perim, perim, perim])

    ring_out = np.stack([
        np.interp(angs, p_ang_w, perim_w[:, 0]),
        np.interp(angs, p_ang_w, perim_w[:, 1]),
        np.interp(angs, p_ang_w, perim_w[:, 2]),
    ], axis=-1)

    ca, sa = np.cos(angs), np.sin(angs)
    ring_in = np.stack([
        rx * ca,
        gy + ry * sa,
        gz + 0.048 * (ca ** 2),
    ], axis=-1)

    # Smooth 4-ring curved nose cone from ring_out -> ring_in
    nose_cone = np.zeros((4, n_ang, 3), dtype=np.float64)
    for k, t in enumerate([0.0, 0.35, 0.72, 1.0]):
        s = smoothstep(0.0, 1.0, t)
        nose_cone[k] = ring_out * (1.0 - s) + ring_in * s
        # Slight convex forward rounding in middle of nose cone
        nose_cone[k, :, 2] -= 0.022 * np.sin(np.pi * t)
    mb.add_grid(nose_cone, PAINT, flip=False, smooth=True)

    # Dark recessed grille tunnel & solid matte backing
    ring_back = np.stack([ring_in[:, 0] * 0.94, gy + (ring_in[:, 1] - gy) * 0.92, ring_in[:, 2] + 0.14], axis=-1)
    mb.add_grid(np.stack([ring_in, ring_back], axis=1), MATTE_BLACK, flip=False, smooth=True)
    # Dense solid radiator backing (no see-through holes in preview!)
    back_cap = np.zeros((4, n_ang, 3), dtype=np.float64)
    for k, frac in enumerate([1.0, 0.66, 0.33, 0.0]):
        back_cap[k] = np.array([gx, gy, gz + 0.14]) * (1.0 - frac) + ring_back * frac
    mb.add_grid(back_cap, MATTE_BLACK, flip=False, smooth=False)

    # Vertical dark grille slats inside the opening
    for sx in np.linspace(-0.31, 0.31, 13):
        h_max = ry * np.sqrt(max(0.0, 1.0 - (sx / rx) ** 2)) * 0.90
        mb.add_box((sx, gy, gz + 0.085), (0.005, h_max, 0.025), GLOSS_BLACK)

    # Chrome oval grille bezel ring
    mb.add_tube(ring_in, 0.017, CHROME, segs=12, closed_ends=False, smooth=True)

    # Iconic thick horizontal chrome crossbar across the grille
    bar_pts = np.array([
        [-rx + 0.01, gy, gz + 0.042],
        [-0.18, gy, gz + 0.010],
        [0.0, gy, gz - 0.002],
        [0.18, gy, gz + 0.010],
        [rx - 0.01, gy, gz + 0.042],
    ])
    mb.add_tube(bar_pts, [0.016, 0.022, 0.024, 0.022, 0.016], CHROME, segs=12, closed_ends=True, aspect=(1.0, 0.72))

    # Central 3-pointed Mercedes star in chrome ring
    add_mercedes_star(mb, (0.0, gy, gz - 0.012), radius=0.112, depth=0.015, tilt_x=0.06)

    # Hood-nose emblem badge
    add_mercedes_star(mb, (0.0, 0.674, -2.14), radius=0.026, depth=0.005, tilt_x=1.22)

    # Lower front chin valance & dark radiator air dam underneath
    mb.add_box((0.0, 0.305, -2.10), (0.56, 0.032, 0.14), PAINT, rot_x=0.16, subdiv=(4, 2))
    mb.add_box((0.0, 0.255, -1.96), (0.54, 0.065, 0.18), MATTE_BLACK, subdiv=(4, 2))


def add_mercedes_star(mb: MeshBuilder, center, radius=0.11, depth=0.015, tilt_x=0.0):
    cx, cy, cz = center
    R = rot_matrix(rx=tilt_x)
    n_seg = 36
    th = np.linspace(0, 2 * np.pi, n_seg)
    ring_local = np.stack([radius * np.cos(th), radius * np.sin(th), np.zeros_like(th)], axis=-1)
    mb.add_tube(ring_local @ R.T + np.array([cx, cy, cz]), radius * 0.085, CHROME, segs=8, closed_ends=False, smooth=True)

    hub = np.array([0.0, 0.0, -depth]) @ R.T + np.array([cx, cy, cz])
    r_in = radius * 0.19
    r_out = radius * 0.94
    for k in range(3):
        a = np.pi / 2 + k * 2 * np.pi / 3
        tip = np.array([r_out * np.cos(a), r_out * np.sin(a), 0.0]) @ R.T + np.array([cx, cy, cz])
        p_l = np.array([r_in * np.cos(a + np.pi / 3), r_in * np.sin(a + np.pi / 3), 0.0]) @ R.T + np.array([cx, cy, cz])
        p_r = np.array([r_in * np.cos(a - np.pi / 3), r_in * np.sin(a - np.pi / 3), 0.0]) @ R.T + np.array([cx, cy, cz])
        p_b = np.array([0.0, 0.0, 0.004]) @ R.T + np.array([cx, cy, cz])
        pts = np.array([hub, tip, p_l, p_r, p_b], dtype=np.float64)
        tris = np.array([[0, 1, 2], [0, 3, 1], [1, 4, 2], [1, 3, 4]], dtype=np.int64)
        mb._append_part(pts, tris, CHROME, smooth=False)


def build_headlamps(mb: MeshBuilder):
    """Iconic 300 SL vertical-oval Euro headlamps seated proud & flush on the front fender noses."""
    hx, hy, hz = 0.578, 0.588, -2.102
    rx, ry = 0.080, 0.116
    tilt_x = -0.46  # matches front fender slope cleanly
    tilt_y = -0.26
    R = rot_matrix(rx=tilt_x, ry=tilt_y)

    n_seg = 32
    th = np.linspace(0, 2 * np.pi, n_seg)
    oval_local = np.stack([
        rx * np.cos(th) * (1.0 - 0.10 * np.sin(th)),
        ry * np.sin(th),
        np.zeros_like(th),
    ], axis=-1)
    bezel_pts = oval_local @ R.T + np.array([hx, hy, hz])
    mb.add_tube(bezel_pts, 0.013, CHROME, segs=10, closed_ends=False, mirror_x=True, smooth=True)

    # Painted fender headlamp nacelle collar connecting bezel smoothly back into the fender
    collar = np.zeros((3, n_seg, 3), dtype=np.float64)
    for k, (sc, dz) in enumerate([(1.01, 0.006), (1.08, 0.045), (1.14, 0.11)]):
        p = oval_local * np.array([sc, sc, 1.0]) + np.array([0.0, 0.0, dz])
        collar[k] = p @ R.T + np.array([hx, hy, hz])
    mb.add_grid(collar, PAINT, flip=True, mirror_x=True, smooth=True)

    # Chrome reflector bowl inside
    bowl = np.zeros((4, n_seg, 3), dtype=np.float64)
    for k, (sc, dz) in enumerate([(0.95, 0.002), (0.86, 0.026), (0.55, 0.050), (0.05, 0.060)]):
        p = oval_local * np.array([sc, sc, 1.0]) + np.array([0.0, 0.0, dz])
        bowl[k] = p @ R.T + np.array([hx, hy, hz])
    mb.add_grid(bowl, CHROME, flip=False, mirror_x=True, smooth=True)

    # Upper main headlamp bulb (HEADLAMP = 10) & lower amber turn indicator (AMBER = 13)
    up_center = np.array([0.0, 0.038, 0.022]) @ R.T + np.array([hx, hy, hz])
    mb.add_ellipsoid(up_center, (0.052, 0.052, 0.018), HEADLAMP, nu=10, nv=18,
                     rot=(tilt_x, tilt_y, 0.0), mirror_x=True)
    lo_center = np.array([0.0, -0.052, 0.022]) @ R.T + np.array([hx, hy, hz])
    mb.add_ellipsoid(lo_center, (0.038, 0.034, 0.016), AMBER, nu=8, nv=14,
                     rot=(tilt_x, tilt_y, 0.0), mirror_x=True)

    # Outer convex clear glass cover lens (GLASS = 1)
    lens_pts = np.zeros((5, n_seg, 3), dtype=np.float64)
    for k, r_frac in enumerate([1.0, 0.78, 0.52, 0.25, 0.02]):
        bulge_z = -0.020 * (1.0 - r_frac ** 2)
        p = oval_local * np.array([r_frac, r_frac, 1.0]) + np.array([0.0, 0.0, bulge_z])
        lens_pts[k] = p @ R.T + np.array([hx, hy, hz])
    mb.add_grid(lens_pts, GLASS, flip=True, mirror_x=True, smooth=True)


def build_side_trim_and_mirror(mb: MeshBuilder):
    """Side cooling gills with chrome spears, chrome rocker moulding, door handles, and wing mirror."""
    for y_spear, z_end in ((0.615, -0.34), (0.555, -0.38)):
        zs = np.linspace(-0.80, z_end, 14)
        xs = np.array([
            roadster_dimensions(np.array([z]))[0][0] - 0.008 + 0.014 * smoothstep(-0.80, -0.68, z) * (1.0 - smoothstep(-0.55, z_end, z))
            for z in zs
        ])
        pts = np.stack([xs, np.full_like(zs, y_spear), zs], axis=-1)
        radii = 0.012 * (0.45 + 0.55 * (1.0 - smoothstep(-0.78, z_end, zs)))
        mb.add_tube(pts, radii, CHROME, segs=8, closed_ends=True, mirror_x=True, aspect=(0.75, 0.55))

    mb.add_box((0.834, 0.585, -0.62), (0.012, 0.085, 0.16), MATTE_BLACK, mirror_x=True)

    zs_rock = np.linspace(-0.76, 0.78, 16)
    xs_rock = np.array([roadster_dimensions(np.array([z]))[0][0] - 0.068 for z in zs_rock])
    rock_pts = np.stack([xs_rock, np.full_like(zs_rock, 0.225), zs_rock], axis=-1)
    mb.add_tube(rock_pts, 0.011, CHROME, segs=8, closed_ends=True, mirror_x=True)

    mb.add_box((0.846, 0.755, 0.25), (0.016, 0.014, 0.065), CHROME, mirror_x=True)

    # Classic driver-side round chrome bullet wing mirror (left side x < 0)
    mb.add_cylinder((-0.815, 0.835, -0.66), (-0.845, 0.900, -0.66), 0.011, 0.009, CHROME, segs=10)
    mb.add_ellipsoid((-0.850, 0.915, -0.655), (0.044, 0.036, 0.062), CHROME, nu=10, nv=16)
    mb.add_ellipsoid((-0.850, 0.915, -0.602), (0.036, 0.028, 0.006), GLASS, nu=6, nv=14)


def build_rear_tail(mb: MeshBuilder, rear_side_col, rear_deck_row):
    """Watertight rounded rear tail, classic horizontal taillights, trunk star, plate, and twin exhausts."""
    nu = len(rear_deck_row)
    u = np.linspace(-1.0, 1.0, nu)
    # Build convex rounded rear transom connecting deck_grid[-1] cleanly down to rear valance
    # Side edges match rear_side_col exactly so there is zero corner pinch!
    x_bot_edge = rear_side_col[0, 0]
    y_bot_edge = rear_side_col[0, 1]
    z_bot_edge = rear_side_col[0, 2]
    back_grid = np.zeros((10, nu, 3), dtype=np.float64)
    for k, frac in enumerate(np.linspace(0.0, 1.0, 10)):
        # Interpolate side X/Z along actual rear_side_col height
        y_side_k = rear_side_col[-1, 1] + (y_bot_edge - rear_side_col[-1, 1]) * frac
        x_side_k = float(np.interp(y_side_k, rear_side_col[:, 1], rear_side_col[:, 0]))
        for j in range(nu):
            xt, yt, zt = rear_deck_row[j]
            xs = u[j] * x_side_k
            yb = y_bot_edge - 0.02 * (1.0 - u[j] ** 2)
            zb = z_bot_edge + 0.04 * (1.0 - u[j] ** 2)
            bulge = 0.048 * np.sin(np.pi * frac) * (1.0 - 0.45 * u[j] ** 2)
            back_grid[k, j] = (xt + (xs - xt) * frac, yt + (yb - yt) * frac, zt + (zb - zt) * frac + bulge)
    mb.add_grid(back_grid, PAINT, flip=False, smooth=True)
    mb.add_box((0.0, 0.285, 2.08), (0.56, 0.055, 0.14), PAINT, rot_x=-0.12, subdiv=(6, 2))

    # Classic horizontal-oval chrome-bezel taillights seated PROUD of the rear transom
    tx, ty, tz = 0.445, 0.560, 2.265
    ry_t, rx_t = 0.042, 0.102
    R_t = rot_matrix(ry=0.14, rx=0.10)
    n_seg = 28
    th = np.linspace(0, 2 * np.pi, n_seg)
    t_local = np.stack([rx_t * np.cos(th), ry_t * np.sin(th), np.zeros_like(th)], axis=-1)
    t_bezel = t_local @ R_t.T + np.array([tx, ty, tz])
    mb.add_tube(t_bezel, 0.012, CHROME, segs=10, closed_ends=False, mirror_x=True, smooth=True)
    # Chrome housing cup behind bezel connecting cleanly into transom
    cup = np.zeros((3, n_seg, 3), dtype=np.float64)
    for k, (sc, dz) in enumerate([(1.0, 0.0), (1.02, -0.02), (1.04, -0.05)]):
        p = t_local * np.array([sc, sc, 1.0]) + np.array([0.0, 0.0, dz])
        cup[k] = p @ R_t.T + np.array([tx, ty, tz])
    mb.add_grid(cup, CHROME, flip=False, mirror_x=True, smooth=True)

    mb.add_ellipsoid((tx - 0.014, ty, tz + 0.004), (0.068, 0.032, 0.015), TAIL, nu=8, nv=16,
                     rot=(0.10, 0.14, 0.0), mirror_x=True)
    mb.add_ellipsoid((tx + 0.058, ty, tz - 0.006), (0.030, 0.026, 0.014), AMBER, nu=8, nv=14,
                     rot=(0.10, 0.14, 0.0), mirror_x=True)

    # Chrome trunk handle + rear Mercedes star + license plate frame
    mb.add_box((0.0, 0.595, 2.288), (0.065, 0.012, 0.014), CHROME)
    add_mercedes_star(mb, (0.0, 0.642, 2.275), radius=0.034, depth=0.006, tilt_x=np.pi - 0.25)
    mb.add_box((0.0, 0.445, 2.278), (0.195, 0.058, 0.010), MATTE_BLACK, subdiv=(3, 2))
    mb.add_box((0.0, 0.445, 2.274), (0.205, 0.066, 0.006), CHROME, subdiv=(3, 2))

    # Twin left-side chrome exhaust pipes (signature 300 SL Roadster layout)
    for ex in (-0.36, -0.45):
        mb.add_cylinder((ex, 0.215, 1.92), (ex, 0.205, 2.31), 0.024, 0.024, CHROME, segs=14)
        mb.add_cylinder((ex, 0.205, 2.28), (ex, 0.205, 2.312), 0.018, 0.018, MATTE_BLACK, segs=12)


def build_bumpers(mb: MeshBuilder):
    """Wrap-around chrome front & rear bumpers hugging the body corners cleanly with overriders."""
    n_b = 26
    ang = np.linspace(-0.42 * np.pi, 0.42 * np.pi, n_b)
    # Front bumper: hugs nose closely, wraps to x=±0.72, z=-1.96
    fx = 0.745 * np.sin(ang)
    fz = -2.295 + 0.34 * (1.0 - np.cos(ang)) ** 1.15
    fy = np.full_like(ang, 0.295)
    mb.add_tube(np.stack([fx, fy, fz], axis=-1), 0.026, CHROME, segs=12, closed_ends=True, aspect=(0.78, 1.12))
    for ox in (0.31,):
        mb.add_box((ox, 0.320, -2.285), (0.023, 0.068, 0.034), CHROME, mirror_x=True)
        mb.add_box((ox, 0.320, -2.316), (0.015, 0.048, 0.012), MATTE_BLACK, mirror_x=True)
    # Bumper mounting irons to body
    mb.add_box((0.31, 0.295, -2.20), (0.016, 0.014, 0.09), MATTE_BLACK, mirror_x=True)

    # Rear bumper: hugs tail closely, wraps to x=±0.72, z=+1.94
    rx = 0.745 * np.sin(ang)
    rz = 2.285 - 0.35 * (1.0 - np.cos(ang)) ** 1.15
    ry = np.full_like(ang, 0.305)
    mb.add_tube(np.stack([rx, ry, rz], axis=-1), 0.026, CHROME, segs=12, closed_ends=True, aspect=(0.78, 1.12))
    for ox in (0.33,):
        mb.add_box((ox, 0.330, 2.275), (0.023, 0.068, 0.034), CHROME, mirror_x=True)
        mb.add_box((ox, 0.330, 2.306), (0.015, 0.048, 0.012), MATTE_BLACK, mirror_x=True)
    mb.add_box((0.33, 0.305, 2.19), (0.016, 0.014, 0.09), MATTE_BLACK, mirror_x=True)


def build_windshield(mb: MeshBuilder):
    """Wrap-around curved panoramic roadster windshield, chrome surround, wipers, and mirror."""
    nu, nv = 28, 10
    u = np.linspace(-1.0, 1.0, nu)
    v = np.linspace(0.0, 1.0, nv)
    ws_grid = np.zeros((nv, nu, 3), dtype=np.float64)
    for j, t in enumerate(v):
        w = 0.725 - 0.055 * t
        y_base = 0.845 - 0.028 * (u ** 2)
        y_top = 1.185 - 0.035 * (u ** 2)
        z_base = -0.77 + 0.27 * (np.abs(u) ** 2.4)
        z_top = -0.45 + 0.24 * (np.abs(u) ** 2.4)
        ws_grid[j, :, 0] = u * w
        ws_grid[j, :, 1] = y_base + (y_top - y_base) * t
        ws_grid[j, :, 2] = z_base + (z_top - z_base) * t

    mb.add_grid(ws_grid, GLASS, flip=False, smooth=True)

    mb.add_tube(ws_grid[0], 0.012, CHROME, segs=8, closed_ends=True)
    mb.add_tube(ws_grid[-1], 0.013, CHROME, segs=8, closed_ends=True)
    mb.add_tube(ws_grid[:, 0], 0.014, CHROME, segs=8, closed_ends=True)
    mb.add_tube(ws_grid[:, -1], 0.014, CHROME, segs=8, closed_ends=True)

    for wx in (-0.34, 0.14):
        mb.add_cylinder((wx, 0.865, -0.775), (wx + 0.24, 0.878, -0.755), 0.004, 0.004, CHROME, segs=6)
        mb.add_box((wx + 0.18, 0.876, -0.752), (0.14, 0.005, 0.006), MATTE_BLACK, rot_z=0.04)

    mb.add_cylinder((0.0, 0.855, -0.68), (0.0, 0.945, -0.65), 0.007, 0.007, CHROME, segs=8)
    mb.add_box((0.0, 0.955, -0.645), (0.072, 0.021, 0.011), CHROME)
    mb.add_box((0.0, 0.955, -0.633), (0.066, 0.017, 0.003), GLASS)


def build_underbody_and_cockpit(mb: MeshBuilder):
    """Underbody tray, subdivided floor/bulkhead, leather seats, dash, gauges, wheel, shifter."""
    z_fl = np.linspace(-2.05, 2.08, 24)
    fl_grid = np.zeros((len(z_fl), 7, 3), dtype=np.float64)
    for i, z in enumerate(z_fl):
        w = roadster_dimensions(np.array([z]))[0][0] - 0.10
        for za in (Z_FRONT, Z_REAR):
            if abs(z - za) < R_ARCH + 0.03:
                w = min(w, 0.45)
        fl_grid[i, :, 0] = np.linspace(-w, w, 7)
        fl_grid[i, :, 1] = 0.178
        fl_grid[i, :, 2] = z
    mb.add_grid(fl_grid, MATTE_BLACK, flip=False, smooth=False)

    # Cockpit carpet floor (subdivided so preview & shading are solid)
    mb.add_box((0.0, 0.225, -0.09), (0.71, 0.035, 0.72), TRIM_BLACK, subdiv=(8, 8))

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
    mb.add_box((0.0, 0.53, -0.74), (0.72, 0.30, 0.03), TRIM_BLACK, subdiv=(6, 4))
    mb.add_box((0.0, 0.56, 0.57), (0.73, 0.29, 0.04), TRIM_TAN, subdiv=(6, 4))

    # Painted dashboard face + saddle-tan leather upper cowl pad
    mb.add_box((0.0, 0.745, -0.68), (0.69, 0.095, 0.08), PAINT, subdiv=(6, 2))
    pad_x = np.linspace(-0.69, 0.69, 20)
    pad_u = np.linspace(0.0, np.pi, 10)
    pad_grid = np.zeros((len(pad_x), len(pad_u), 3), dtype=np.float64)
    for i, x in enumerate(pad_x):
        pad_grid[i, :, 0] = x
        pad_grid[i, :, 1] = 0.815 + 0.035 * np.sin(pad_u)
        pad_grid[i, :, 2] = -0.75 + 0.11 * (1.0 - np.cos(pad_u)) * 0.5
    mb.add_grid(pad_grid, TRIM_TAN, flip=True, smooth=True)

    # Driver instrument binnacle hood + twin round chrome VDO dials
    mb.add_ellipsoid((-0.355, 0.825, -0.65), (0.165, 0.065, 0.085), TRIM_TAN, nu=10, nv=16,
                     u_range=(0.0, np.pi * 0.55))
    for gx in (-0.425, -0.285):
        mb.add_cylinder((gx, 0.775, -0.62), (gx, 0.775, -0.602), 0.046, 0.046, CHROME, segs=18)
        mb.add_cylinder((gx, 0.775, -0.608), (gx, 0.775, -0.600), 0.039, 0.039, CREAM, segs=18)

    mb.add_box((0.0, 0.745, -0.618), (0.095, 0.055, 0.015), CHROME)
    mb.add_box((0.0, 0.745, -0.612), (0.082, 0.042, 0.010), MATTE_BLACK)
    mb.add_tube([(0.20, 0.76, -0.62), (0.22, 0.76, -0.57), (0.50, 0.76, -0.57), (0.52, 0.76, -0.62)],
                0.009, CHROME, segs=8)

    # Classic 300 SL large 2-spoke ivory & chrome steering wheel
    wc = np.array(WHEEL_CENTER)
    R_w = rot_matrix(rx=WHEEL_PHI)
    col_end = wc + np.array([0.0, 0.0, -0.24]) @ R_w.T
    mb.add_cylinder(col_end, wc, 0.022, 0.020, TRIM_BLACK, segs=12)
    th_w = np.linspace(0, 2 * np.pi, 36)
    rim_local = np.stack([0.195 * np.cos(th_w), 0.195 * np.sin(th_w), np.zeros_like(th_w)], axis=-1)
    mb.add_tube(rim_local @ R_w.T + wc, 0.013, CREAM, segs=10, closed_ends=False, smooth=True)
    th_hr = np.linspace(np.pi * 1.05, np.pi * 1.95, 18)
    hr_local = np.stack([0.135 * np.cos(th_hr), 0.135 * np.sin(th_hr), np.full_like(th_hr, 0.012)], axis=-1)
    mb.add_tube(hr_local @ R_w.T + wc, 0.005, CHROME, segs=8, closed_ends=True)
    for sx in (-1, 1):
        p0 = np.array([0.0, 0.0, 0.005]) @ R_w.T + wc
        p1 = np.array([sx * 0.19, -0.015, 0.0]) @ R_w.T + wc
        mb.add_cylinder(p0, p1, 0.012, 0.009, CHROME, segs=8)
    mb.add_ellipsoid(wc + np.array([0.0, 0.0, 0.010]) @ R_w.T, (0.042, 0.042, 0.018), CREAM, nu=8, nv=14, rot=(WHEEL_PHI, 0, 0))

    # Gear shifter & ivory knob
    mb.add_cylinder((0.0, 0.43, -0.34), (0.0, 0.61, -0.27), 0.007, 0.006, CHROME, segs=8)
    mb.add_ellipsoid((0.0, 0.625, -0.264), (0.021, 0.021, 0.021), CREAM, nu=8, nv=12)

    # Two sculpted saddle-tan leather bucket seats (properly visible above roadster beltline!)
    for sx in (-0.355, 0.355):
        mb.add_ellipsoid((sx, 0.395, 0.03), (0.215, 0.095, 0.235), TRIM_TAN, nu=12, nv=18)
        for bx in (-0.175, 0.175):
            mb.add_ellipsoid((sx + bx, 0.425, 0.05), (0.055, 0.075, 0.22), TRIM_TAN, nu=10, nv=14)
        mb.add_ellipsoid((sx, 0.675, 0.315), (0.220, 0.265, 0.090), TRIM_TAN, nu=12, nv=18, rot=(-0.26, 0.0, 0.0))
        for bx in (-0.170, 0.170):
            mb.add_ellipsoid((sx + bx, 0.655, 0.290), (0.055, 0.235, 0.080), TRIM_TAN, nu=10, nv=14, rot=(-0.26, 0.0, 0.0))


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

    mb.add_cylinder((-hw * 0.62, 0.0, 0.0), (hw * 0.15, 0.0, 0.0),
                    R_RIM * 0.78, R_RIM * 0.78, DISC, segs=32)

    barrel_prof = [
        (-hw * 0.84, R_RIM - 0.006),
        (-hw * 0.84, R_RIM + 0.004),
        (hw * 0.72, R_RIM - 0.008),
        (hw * 0.88, R_RIM + 0.003),
        (hw * 0.92, R_RIM - 0.024),
    ]
    b_grid = np.zeros((len(barrel_prof), n_seg, 3), dtype=np.float64)
    for i, (px, pr) in enumerate(barrel_prof):
        b_grid[i, :, 0] = px
        b_grid[i, :, 1] = pr * np.sin(th)
        b_grid[i, :, 2] = pr * np.cos(th)
    mb.add_grid(b_grid, CHROME, flip=False, smooth=True)

    n_spokes = 10
    for k in range(n_spokes):
        a0 = 2 * np.pi * k / n_spokes
        da = 2 * np.pi / n_spokes * 0.66
        a_mid = np.linspace(a0 - da * 0.5, a0 + da * 0.5, 4)
        sp_grid = np.zeros((3, len(a_mid), 3), dtype=np.float64)
        for i, (px, pr) in enumerate([(hw * 0.66, 0.100), (hw * 0.76, 0.155), (hw * 0.84, 0.188)]):
            sp_grid[i, :, 0] = px
            sp_grid[i, :, 1] = pr * np.sin(a_mid)
            sp_grid[i, :, 2] = pr * np.cos(a_mid)
        mb.add_grid(sp_grid, RIM, flip=True, smooth=True)

    cap_prof = [
        (hw * 0.64, 0.112),
        (hw * 0.88, 0.095),
        (hw * 0.96, 0.062),
        (hw * 0.99, 0.028),
        (hw * 1.00, 0.001),
    ]
    c_grid = np.zeros((len(cap_prof), 28, 3), dtype=np.float64)
    th_c = np.linspace(0, 2 * np.pi, 28)
    for i, (px, pr) in enumerate(cap_prof):
        c_grid[i, :, 0] = px
        c_grid[i, :, 1] = pr * np.sin(th_c)
        c_grid[i, :, 2] = pr * np.cos(th_c)
    mb.add_grid(c_grid, CHROME, flip=True, smooth=True)
    mb.add_box((hw * 1.01, 0.0, 0.0), (0.016, 0.012, 0.074), CHROME, rot_x=0.35)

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
    CK_LEATHER = 90
    CK_PLASTIC = 91
    CK_METAL = 93

    W_tex, H_tex = 256, 128
    rng = np.random.default_rng(1957)
    sheet = np.zeros((H_tex, W_tex, 3), dtype=np.uint8)
    noise = rng.integers(-6, 7, size=(H_tex, W_tex // 2, 3))
    sheet[:, :W_tex // 2] = np.clip(np.array([128, 78, 46])[None, None, :] + noise, 0, 255).astype(np.uint8)
    m_noise = rng.integers(-5, 6, size=(H_tex // 2, W_tex // 2, 3))
    sheet[:H_tex // 2, W_tex // 2:] = np.clip(np.array([202, 207, 212])[None, None, :] + m_noise, 0, 255)
    c_noise = rng.integers(-4, 5, size=(H_tex // 2, W_tex // 2, 3))
    sheet[H_tex // 2:, W_tex // 2:] = np.clip(np.array([40, 42, 46])[None, None, :] + c_noise, 0, 255)

    class CkMesh:
        def __init__(self):
            self.P, self.N, self.UV, self.M, self.T = [], [], [], [], []
            self.nv = 0

        def add_grid(self, grid, surf, uv_box=(0.05, 0.05, 0.45, 0.95), flip=False, mirror_x=False, smooth=True):
            nu, nv, _ = grid.shape
            pts = grid.reshape(-1, 3)
            u0, v0, u1, v1 = uv_box
            us = np.linspace(u0, u1, nv)
            vs = np.linspace(v0, v1, nu)
            uu, vv = np.meshgrid(us, vs)
            uvs = np.stack([uu.ravel(), vv.ravel()], axis=-1)
            tris = []
            for i in range(nu - 1):
                for j in range(nv - 1):
                    a, b, c, d = i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1
                    tris.extend([(a, c, b), (a, d, c)] if flip else [(a, b, c), (a, c, d)])
            tris = np.array(tris, dtype=np.int64)
            self._append(pts, tris, uvs, surf, smooth=smooth)
            if mirror_x:
                mp = pts.copy()
                mp[:, 0] *= -1.0
                self._append(mp, tris[:, ::-1].copy(), uvs.copy(), surf, smooth=smooth)

        def add_quad(self, a, b, c, d, surf, uv_box=(0.05, 0.05, 0.45, 0.95), flip=False):
            pts = np.array([a, b, c, d], dtype=np.float64)
            u0, v0, u1, v1 = uv_box
            uvs = np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]], dtype=np.float64)
            tris = np.array([[0, 2, 1], [0, 3, 2]] if flip else [[0, 1, 2], [0, 2, 3]], dtype=np.int64)
            self._append(pts, tris, uvs, surf, smooth=False)

        def add_tube(self, path, r, surf, segs=12, uv_box=(0.55, 0.05, 0.95, 0.45), aspect=(1.0, 1.0)):
            mb_tmp = MeshBuilder()
            mb_tmp.add_tube(path, r, surf, segs=segs, closed_ends=True, aspect=aspect)
            pts, nrm, tris, _ = mb_tmp.build()
            u0, v0, u1, v1 = uv_box
            uvs = np.full((len(pts), 2), [(u0 + u1) * 0.5, (v0 + v1) * 0.5])
            self._append(pts, tris, uvs, surf, nrm=nrm)

        def add_ellipsoid(self, c, rad, surf, uv_box=(0.05, 0.05, 0.45, 0.95), rot=(0, 0, 0)):
            mb_tmp = MeshBuilder()
            mb_tmp.add_ellipsoid(c, rad, surf, nu=10, nv=16, rot=rot)
            pts, nrm, tris, _ = mb_tmp.build()
            u0, v0, u1, v1 = uv_box
            uvs = np.full((len(pts), 2), [(u0 + u1) * 0.5, (v0 + v1) * 0.5])
            self._append(pts, tris, uvs, surf, nrm=nrm)

        def _append(self, pts, tris, uvs, surf, nrm=None, smooth=True):
            if nrm is None:
                nrm = _cc.face_normals(pts, tris)
                nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
            base = self.nv
            self.P.append(pts)
            self.N.append(nrm)
            self.UV.append(uvs)
            self.M.append(np.full(len(pts), surf, dtype=np.uint8))
            self.T.append(tris + base)
            self.nv += len(pts)

        def pack(self, scale=12000):
            P = np.concatenate(self.P)
            N = np.concatenate(self.N)
            UV = np.concatenate(self.UV)
            M = np.concatenate(self.M)
            T = np.concatenate(self.T)
            v = np.zeros(len(P), [("p", "<i2", 3), ("n", "i1", 3), ("m", "u1"), ("uv", "<i2", 2), ("o", "u1"), ("r", "u1")])
            v["p"] = np.clip(np.round(P * scale), -32767, 32767)
            v["n"] = np.clip(np.round(N * 127), -127, 127)
            v["m"] = M
            v["uv"] = np.clip(np.round(UV * 8192), -32767, 32767)
            v["o"] = 232
            v["r"] = 0
            return struct.pack("<2I", len(v), T.size) + v.tobytes() + T.astype("<u4").tobytes()

    cabin = CkMesh()
    wheel = CkMesh()
    glass = CkMesh()

    z_h = np.linspace(-2.22, -0.73, 28)
    u_h = np.linspace(-1.0, 1.0, 24)
    w_h, _, y_belt_h, y_ctr_h = roadster_dimensions(z_h)
    hood_ck = np.zeros((len(z_h), len(u_h), 3), dtype=np.float64)
    for i, z in enumerate(z_h):
        xe = w_h[i] - 0.048
        ye = y_belt_h[i]
        yc = y_ctr_h[i]
        fender_ridge = np.exp(-((np.abs(u_h) - 0.74) / 0.18) ** 2) * 0.018 * smoothstep(-2.22, -1.65, z)
        bulge = hood_power_bulges(u_h, np.full_like(u_h, z))
        hood_ck[i, :, 0] = u_h * xe
        hood_ck[i, :, 1] = yc + (ye - yc) * (np.abs(u_h) ** 2.1) + fender_ridge + bulge - 0.010 * (np.abs(u_h) ** 6)
        hood_ck[i, :, 2] = z
    cabin.add_grid(hood_ck, CK_PAINT, flip=True)

    z_dc = np.linspace(-0.74, 0.56, 12)
    coam = np.zeros((len(z_dc), 4, 3), dtype=np.float64)
    w_dc, _, yb_dc, _ = roadster_dimensions(z_dc)
    for i, z in enumerate(z_dc):
        xe = w_dc[i] - 0.048
        ye = yb_dc[i]
        coam[i] = [(xe, ye, z), (xe - 0.045, ye + 0.012, z), (xe - 0.13, ye + 0.010, z), (xe - 0.145, 0.35, z)]
    cabin.add_grid(coam[:, :2], CK_PAINT, flip=True, mirror_x=True)
    cabin.add_grid(coam[:, 1:], CK_LEATHER, uv_box=(0.05, 0.05, 0.45, 0.95), flip=True, mirror_x=True)

    cabin.add_quad((-0.68, 0.62, -0.60), (0.68, 0.62, -0.60), (0.68, 0.815, -0.635), (-0.68, 0.815, -0.635),
                   CK_PAINT, flip=False)
    pad_x = np.linspace(-0.69, 0.69, 18)
    pad_u = np.linspace(0.0, np.pi, 8)
    pad_g = np.zeros((len(pad_x), len(pad_u), 3), dtype=np.float64)
    for i, x in enumerate(pad_x):
        pad_g[i, :, 0] = x
        pad_g[i, :, 1] = 0.812 + 0.032 * np.sin(pad_u)
        pad_g[i, :, 2] = -0.745 + 0.115 * (1.0 - np.cos(pad_u)) * 0.5
    cabin.add_grid(pad_g, CK_LEATHER, uv_box=(0.05, 0.05, 0.45, 0.95), flip=True)

    bin_x = np.linspace(-0.54, -0.17, 16)
    bin_z = np.linspace(-0.66, -0.57, 6)
    bin_g = np.zeros((len(bin_z), len(bin_x), 3), dtype=np.float64)
    for i, z in enumerate(bin_z):
        t = (z + 0.66) / 0.09
        arch = np.sqrt(np.maximum(0.0, 1.0 - ((bin_x + 0.355) / 0.185) ** 2))
        bin_g[i, :, 0] = bin_x
        bin_g[i, :, 1] = 0.805 + 0.078 * arch * (0.6 + 0.4 * t)
        bin_g[i, :, 2] = z
    cabin.add_grid(bin_g, CK_LEATHER, uv_box=(0.05, 0.05, 0.45, 0.95), flip=True)

    for gx, u_box in ((-0.430, (0.04, 0.06, 0.44, 0.94)), (-0.280, (0.56, 0.06, 0.96, 0.94))):
        th = np.linspace(0, 2 * np.pi, 28)
        bz = np.stack([gx + 0.052 * np.cos(th), 0.775 + 0.052 * np.sin(th), np.full_like(th, -0.596)], axis=-1)
        cabin.add_tube(bz, 0.006, CK_METAL, segs=8)
        r_d = 0.049
        cabin.add_quad(
            (gx - r_d, 0.775 - r_d, -0.599),
            (gx + r_d, 0.775 - r_d, -0.599),
            (gx + r_d, 0.775 + r_d, -0.606),
            (gx - r_d, 0.775 + r_d, -0.606),
            CK_DIALS, uv_box=u_box, flip=False
        )

    cabin.add_tube([(0.16, 0.76, -0.605), (0.18, 0.76, -0.55), (0.50, 0.76, -0.55), (0.52, 0.76, -0.605)],
                   0.009, CK_METAL, segs=8)
    cabin.add_quad((-0.68, 0.25, -0.62), (0.68, 0.25, -0.62), (0.68, 0.62, -0.60), (-0.68, 0.62, -0.60),
                   CK_PLASTIC, uv_box=(0.55, 0.55, 0.95, 0.95))
    tun_z = np.linspace(-0.62, 0.45, 10)
    tun_u = np.linspace(-1.0, 1.0, 9)
    tun_g = np.zeros((len(tun_z), len(tun_u), 3), dtype=np.float64)
    for i, z in enumerate(tun_z):
        tun_g[i, :, 0] = tun_u * 0.135
        tun_g[i, :, 1] = 0.25 + 0.21 * np.cos(tun_u * np.pi / 2) ** 0.75
        tun_g[i, :, 2] = z
    cabin.add_grid(tun_g, CK_LEATHER, uv_box=(0.05, 0.05, 0.45, 0.95), flip=True)
    cabin.add_tube([(0.0, 0.43, -0.34), (0.0, 0.61, -0.27)], 0.007, CK_METAL, segs=8)
    cabin.add_ellipsoid((0.0, 0.625, -0.264), (0.021, 0.021, 0.021), 34)

    nu_w, nv_w = 28, 8
    u_w = np.linspace(-1.0, 1.0, nu_w)
    v_w = np.linspace(0.0, 1.0, nv_w)
    ws = np.zeros((nv_w, nu_w, 3), dtype=np.float64)
    for j, t in enumerate(v_w):
        w = 0.725 - 0.055 * t
        yb = 0.845 - 0.028 * (u_w ** 2)
        yt = 1.185 - 0.035 * (u_w ** 2)
        zb = -0.77 + 0.27 * (np.abs(u_w) ** 2.4)
        zt = -0.45 + 0.24 * (np.abs(u_w) ** 2.4)
        ws[j, :, 0] = u_w * w
        ws[j, :, 1] = yb + (yt - yb) * t
        ws[j, :, 2] = zb + (zt - zb) * t
    glass.add_grid(ws, CK_SCREEN, uv_box=(0.04, 0.04, 0.96, 0.96), flip=False)

    cabin.add_tube(ws[0], 0.012, CK_METAL, segs=8)
    cabin.add_tube(ws[-1], 0.013, CK_METAL, segs=8)
    cabin.add_tube(ws[:, 0], 0.014, CK_METAL, segs=8)
    cabin.add_tube(ws[:, -1], 0.014, CK_METAL, segs=8)

    cabin.add_tube([(0.0, 0.845, -0.66), (0.0, 0.945, -0.63)], 0.007, CK_METAL, segs=8)
    cabin.add_quad((-0.074, 0.934, -0.625), (0.074, 0.934, -0.625),
                   (0.074, 0.976, -0.625), (-0.074, 0.976, -0.625), CK_METAL)
    cabin.add_quad((-0.068, 0.938, -0.618), (0.068, 0.938, -0.618),
                   (0.068, 0.972, -0.618), (-0.068, 0.972, -0.618),
                   CK_MIRROR, uv_box=(0.05, 0.05, 0.95, 0.95))

    cabin.add_tube([(-0.815, 0.835, -0.66), (-0.845, 0.900, -0.66)], 0.010, CK_METAL, segs=8)
    cabin.add_ellipsoid((-0.850, 0.915, -0.655), (0.044, 0.036, 0.062), CK_METAL)
    cabin.add_quad((-0.884, 0.892, -0.598), (-0.816, 0.892, -0.598),
                   (-0.816, 0.938, -0.598), (-0.884, 0.938, -0.598),
                   CK_WING, uv_box=(0.05, 0.05, 0.95, 0.95))

    th_w = np.linspace(0, 2 * np.pi, 40)
    rim_pts = np.stack([0.195 * np.cos(th_w), 0.195 * np.sin(th_w), np.zeros_like(th_w)], axis=-1)
    wheel.add_tube(rim_pts, 0.013, 34, segs=12)
    th_hr = np.linspace(np.pi * 1.04, np.pi * 1.96, 20)
    hr_pts = np.stack([0.135 * np.cos(th_hr), 0.135 * np.sin(th_hr), np.full_like(th_hr, 0.012)], axis=-1)
    wheel.add_tube(hr_pts, 0.005, CK_METAL, segs=8)
    for sx in (-1, 1):
        wheel.add_tube([(0.0, 0.0, 0.005), (sx * 0.190, -0.014, 0.0)], 0.010, CK_METAL, segs=8, aspect=(1.0, 0.6))
    wheel.add_ellipsoid((0.0, 0.0, 0.010), (0.042, 0.042, 0.018), 34)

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
        mb = MeshBuilder()
        build_body_and_exterior(mb, lite=lite)
        bp_raw, bn_raw, bt_raw, btag_raw = mb.build()
        wp_raw, wn_raw, wt_raw, wtag_raw = build_wheel()
        tail_z = float(bp_raw[:, 2].max())
        header = struct.pack("<I6f", magic, HALF_TRACK, R_WHEEL, R_WHEEL, Z_REAR, Z_FRONT, tail_z)

        bp, bn, bt, btag = smooth_weld_by_tag(bp_raw, bn_raw, bt_raw, btag_raw, 0.0008)
        wp, wn, wt, wtg = _cc.weld(wp_raw, wn_raw, wt_raw, wtag_raw, 0.0005, nbins=4)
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

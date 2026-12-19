"""Shared procedural 3D sculpting primitives for VYRO .car and CKP4 cockpit meshes."""
import gzip
import importlib.util
import os
import struct

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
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

weld = _cc.weld
pack = _cc.pack
face_normals = _cc.face_normals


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


class MeshBuilder:
    """Accumulates vertices, normals, triangles, and VYRO material tags."""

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
                normals = face_normals(pts, tris)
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


class CkMesh:
    """Cockpit mesh accumulator for CKP4 binary format."""

    def __init__(self):
        self.P, self.N, self.UV, self.M, self.T = [], [], [], [], []
        self.nv = 0

    def add_grid(self, grid, surf, uv_box=(0.02, 0.02, 0.48, 0.23), flip=False, mirror_x=False, smooth=True):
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

    def add_quad(self, a, b, c, d, surf, uv_box=(0.02, 0.02, 0.48, 0.23), flip=False):
        pts = np.array([a, b, c, d], dtype=np.float64)
        u0, v0, u1, v1 = uv_box
        uvs = np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]], dtype=np.float64)
        tris = np.array([[0, 2, 1], [0, 3, 2]] if flip else [[0, 1, 2], [0, 2, 3]], dtype=np.int64)
        self._append(pts, tris, uvs, surf, smooth=False)

    def add_box(self, center, half_ext, surf, uv_box=(0.02, 0.02, 0.48, 0.23), rot=(0.0, 0.0, 0.0), mirror_x=False):
        hx, hy, hz = half_ext
        R = rot_matrix(*rot)
        c = np.asarray(center, dtype=np.float64)
        faces = [
            ([[-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz]], False),
            ([[hx, -hy, -hz], [-hx, -hy, -hz], [-hx, hy, -hz], [hx, hy, -hz]], False),
            ([[-hx, hy, hz], [hx, hy, hz], [hx, hy, -hz], [-hx, hy, -hz]], False),
            ([[-hx, -hy, -hz], [hx, -hy, -hz], [hx, -hy, hz], [-hx, -hy, hz]], False),
            ([[hx, -hy, hz], [hx, -hy, -hz], [hx, hy, -hz], [hx, hy, hz]], False),
            ([[-hx, -hy, -hz], [-hx, -hy, hz], [-hx, hy, hz], [-hx, hy, -hz]], False),
        ]
        for corners, fl in faces:
            pts = np.array(corners, dtype=np.float64) @ R.T + c
            self.add_quad(pts[0], pts[1], pts[2], pts[3], surf, uv_box=uv_box, flip=fl)
            if mirror_x:
                mp = pts.copy(); mp[:, 0] *= -1.0
                self.add_quad(mp[0], mp[1], mp[2], mp[3], surf, uv_box=uv_box, flip=not fl)

    def add_tube(self, path, r, surf, segs=12, uv_box=(0.02, 0.02, 0.48, 0.23), aspect=(1.0, 1.0), mirror_x=False):
        mb_tmp = MeshBuilder()
        mb_tmp.add_tube(path, r, surf, segs=segs, closed_ends=True, aspect=aspect, mirror_x=False)
        pts, nrm, tris, _ = mb_tmp.build()
        n_ring = len(path)
        u0, v0, u1, v1 = uv_box
        # Map ring & circumference UVs cleanly so wood/leather grain wraps continuously
        us = np.linspace(u0, u1, segs + 1)
        vs = np.linspace(v0, v1, n_ring)
        uu, vv = np.meshgrid(us, vs)
        ring_uv = np.stack([uu.ravel(), vv.ravel()], axis=-1)
        uvs = np.full((len(pts), 2), [(u0 + u1) * 0.5, (v0 + v1) * 0.5])
        uvs[: len(ring_uv)] = ring_uv
        self._append(pts, tris, uvs, surf, nrm=nrm)
        if mirror_x:
            mp = pts.copy(); mp[:, 0] *= -1.0
            mn = nrm.copy(); mn[:, 0] *= -1.0
            self._append(mp, tris[:, ::-1].copy(), uvs.copy(), surf, nrm=mn)

    def add_torus_ring(self, center, radius, tube_r, surf, uv_box=(0.02, 0.02, 0.48, 0.23),
                       tilt_x=0.0, segs=40, tube_segs=14, theta_range=(0.0, 2 * np.pi), closed_loop=True):
        th = np.linspace(theta_range[0], theta_range[1], segs + 1)
        ph = np.linspace(0.0, 2 * np.pi, tube_segs + 1)
        tt, pp = np.meshgrid(th, ph, indexing="ij")
        r_ring = radius + tube_r * np.cos(pp)
        pts = np.stack([r_ring * np.cos(tt), r_ring * np.sin(tt), tube_r * np.sin(pp)], axis=-1)
        R = rot_matrix(rx=tilt_x)
        grid = pts @ R.T + np.asarray(center, dtype=np.float64)
        self.add_grid(grid, surf, uv_box=uv_box, flip=False, smooth=True)
        if not closed_loop:
            for ti in (0, -1):
                c_pt = np.array([radius * np.cos(th[ti]), radius * np.sin(th[ti]), 0.0]) @ R.T + np.asarray(center)
                ring = grid[ti, :-1]
                cap_pts = np.vstack([c_pt[None, :], ring])
                tris = np.array([(0, j + 1, j + 2 if j + 1 < tube_segs else 1) for j in range(tube_segs)], dtype=np.int64)
                if ti == 0:
                    tris = tris[:, ::-1]
                uvs = np.full((len(cap_pts), 2), [(uv_box[0] + uv_box[2]) * 0.5, (uv_box[1] + uv_box[3]) * 0.5])
                self._append(cap_pts, tris, uvs, surf, smooth=False)

    def add_ellipsoid(self, c, rad, surf, uv_box=(0.02, 0.02, 0.48, 0.23), rot=(0, 0, 0), nu=12, nv=20):
        mb_tmp = MeshBuilder()
        mb_tmp.add_ellipsoid(c, rad, surf, nu=nu, nv=nv, rot=rot)
        pts, nrm, tris, _ = mb_tmp.build()
        u0, v0, u1, v1 = uv_box
        uvs = np.full((len(pts), 2), [(u0 + u1) * 0.5, (v0 + v1) * 0.5])
        self._append(pts, tris, uvs, surf, nrm=nrm)

    def add_dial_pod(self, center, radius, tilt_x, dial_u0, dial_u1, bezel_m=7, face_m=20,
                     cup_m=5, uv_bezel=(0.5, 0.5, 0.9, 0.9), depth=0.022, rim_w=0.0052, segs=32):
        """Machined 3D chrome/brass bezel ring, deep black recess, and high-segment UV gauge disc."""
        R = rot_matrix(rx=tilt_x)
        c = np.asarray(center, dtype=np.float64)
        # Outer machined bezel ring sitting proud of panel
        self.add_torus_ring(c + np.array([0.0, 0.0, 0.0035]) @ R.T, radius + rim_w * 0.45,
                            rim_w * 0.55, bezel_m, uv_box=uv_bezel, tilt_x=tilt_x, segs=segs, tube_segs=10)
        # Inner dark conical bezel liner cylinder
        th = np.linspace(0.0, 2 * np.pi, segs + 1)
        rs = np.array([radius + rim_w * 0.35, radius * 0.99, radius * 0.96])
        zs = np.array([0.005, -0.005, -depth * 0.55])
        grid = np.zeros((3, segs + 1, 3), dtype=np.float64)
        for i in range(3):
            ring = np.stack([rs[i] * np.cos(th), rs[i] * np.sin(th), np.full_like(th, zs[i])], axis=-1)
            grid[i] = ring @ R.T + c
        self.add_grid(grid, cup_m, uv_box=(0.55, 0.05, 0.95, 0.20), flip=True, smooth=True)
        # Gauge face recessed behind outer bezel lip
        n_ring = segs
        ang = np.linspace(0.0, 2 * np.pi, n_ring, endpoint=False)
        du = 0.5 * (dial_u1 - dial_u0)
        cu = 0.5 * (dial_u0 + dial_u1)
        r_face = radius * 0.97
        pts_l = [np.array([0.0, 0.0, -0.006])] + [np.array([r_face * np.cos(a), r_face * np.sin(a), -0.006]) for a in ang]
        pts = np.array(pts_l, dtype=np.float64) @ R.T + c
        uvs = np.array([[cu, 0.5]] + [[cu + du * np.cos(a), 0.5 + 0.5 * np.sin(a)] for a in ang], dtype=np.float64)
        tris = np.array([(0, j + 1, (j + 1) % n_ring + 1) for j in range(n_ring)], dtype=np.int64)
        self._append(pts, tris, uvs, face_m, smooth=False)

    def add_classic_wheel(self, center, tilt_x, rim_r, tube_r, rim_m, spoke_m, hub_m,
                          rim_uv, spoke_uv, spoke_angles, spoke_w=(0.030, 0.022),
                          wire_spokes=False, horn_ring=True, emblem_m=77):
        """Slim ergonomic classic steering wheel with slotted aluminum/wire spokes and compact badge boss."""
        R = rot_matrix(rx=tilt_x)
        c = np.asarray(center, dtype=np.float64)
        self.add_torus_ring(c, rim_r, tube_r, rim_m, uv_box=rim_uv, tilt_x=tilt_x, segs=44, tube_segs=14)
        # Machined chrome/alloy collar + low-profile flat center boss + crisp badge medallion
        collar_th = np.linspace(0.0, 2 * np.pi, 29)
        dish_z = 0.034
        ring_grid = np.zeros((3, 29, 3), dtype=np.float64)
        for ri, (rr, zz) in enumerate([(0.034, -0.002), (0.032, 0.018), (0.025, 0.023)]):
            ring_grid[ri] = np.stack([rr * np.cos(collar_th), rr * np.sin(collar_th), np.full_like(collar_th, zz)], -1) @ R.T + c
        self.add_grid(ring_grid, hub_m, uv_box=spoke_uv, smooth=True)
        # Compact flat medallion face (z = 0.024)
        ang = np.linspace(0.0, 2 * np.pi, 24, endpoint=False)
        b_pts = np.array([[0.0, 0.0, 0.025]] + [[0.023 * np.cos(a), 0.023 * np.sin(a), 0.024] for a in ang]) @ R.T + c
        b_tris = np.array([(0, j + 1, (j + 1) % 24 + 1) for j in range(24)], dtype=np.int64)
        self._append(b_pts, b_tris, np.full((len(b_pts), 2), 0.5), emblem_m, smooth=False)

        for ang_deg in spoke_angles:
            a = np.radians(ang_deg)
            dx, dy = np.cos(a), np.sin(a)
            px, py = -dy, dx
            r0, r1 = 0.030, rim_r - tube_r * 0.45
            if wire_spokes:
                for off in (-0.010, 0.0, 0.010):
                    p0 = np.array([dx * r0 + px * off, dy * r0 + py * off, 0.015]) @ R.T + c
                    p1 = np.array([dx * r1 + px * off * 0.85, dy * r1 + py * off * 0.85, 0.0]) @ R.T + c
                    self.add_tube([p0, p1], 0.0024, spoke_m, segs=8, uv_box=spoke_uv)
            else:
                # Two slim side rails framing a slotted lightening opening in each spoke
                w0, w1 = spoke_w[0] * 0.5, spoke_w[1] * 0.5
                t_sp = 0.0022
                for side in (-1.0, 1.0):
                    s0, s1 = side * w0, side * w1
                    in0, in1 = side * (w0 * 0.34), side * (w1 * 0.28)
                    q_front = np.array([
                        [dx * r0 + px * s0, dy * r0 + py * s0, 0.016 + t_sp],
                        [dx * r0 + px * in0, dy * r0 + py * in0, 0.016 + t_sp],
                        [dx * r1 + px * in1, dy * r1 + py * in1, t_sp],
                        [dx * r1 + px * s1, dy * r1 + py * s1, t_sp],
                    ]) @ R.T + c
                    q_back = q_front.copy() - np.array([0.0, 0.0, 2 * t_sp]) @ R.T
                    self.add_quad(q_front[0], q_front[1], q_front[2], q_front[3], spoke_m, uv_box=spoke_uv, flip=(side < 0))
                    self.add_quad(q_back[0], q_back[1], q_back[2], q_back[3], spoke_m, uv_box=spoke_uv, flip=(side > 0))
                # Inner hub bridge & outer rim lug plate across spoke ends
                for rb, rl_end, zb in [(r0, r0 + 0.022, 0.015), (r1 - 0.020, r1, 0.001)]:
                    q = np.array([
                        [dx * rb - px * w0 * 0.45, dy * rb - py * w0 * 0.45, zb + t_sp],
                        [dx * rb + px * w0 * 0.45, dy * rb + py * w0 * 0.45, zb + t_sp],
                        [dx * rl_end + px * w1 * 0.40, dy * rl_end + py * w1 * 0.40, zb + t_sp],
                        [dx * rl_end - px * w1 * 0.40, dy * rl_end - py * w1 * 0.40, zb + t_sp],
                    ]) @ R.T + c
                    self.add_quad(q[0], q[1], q[2], q[3], spoke_m, uv_box=spoke_uv)

        if horn_ring:
            hr = rim_r * 0.69
            self.add_torus_ring(c + np.array([0.0, 0.0, 0.018]) @ R.T, hr, 0.0032, 7,
                                uv_box=spoke_uv, tilt_x=tilt_x, segs=32, tube_segs=8,
                                theta_range=(-0.15 * np.pi, 1.15 * np.pi), closed_loop=False)
            # Small radial stanchions joining horn ring to boss
            for ang_deg in (20, 160):
                a = np.radians(ang_deg)
                p0 = np.array([0.028 * np.cos(a), 0.028 * np.sin(a), 0.020]) @ R.T + c
                p1 = np.array([hr * np.cos(a), hr * np.sin(a), 0.018]) @ R.T + c
                self.add_tube([p0, p1], 0.0028, 7, segs=8, uv_box=spoke_uv)

    def _append(self, pts, tris, uvs, surf, nrm=None, smooth=True):
        if nrm is None:
            nrm = face_normals(pts, tris)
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
        v["o"] = bake_ck_occlusion(P, N, T, M)
        v["r"] = 0
        return struct.pack("<2I", len(v), T.size) + v.tobytes() + T.astype("<u4").tobytes()


ATLAS_UV = {
    "leather_tan":  (0.02, 0.02, 0.48, 0.23),
    "vinyl_black":  (0.52, 0.02, 0.98, 0.23),
    "walnut":       (0.02, 0.27, 0.48, 0.48),
    "ivory":        (0.52, 0.27, 0.98, 0.48),
    "brushed_alu":  (0.02, 0.52, 0.48, 0.73),
    "carpet":       (0.52, 0.52, 0.98, 0.73),
    "mahogany":     (0.02, 0.77, 0.48, 0.98),
    "silver_dash":  (0.52, 0.77, 0.98, 0.98),
}


def make_classic_atlas(seed=1957, size=512, leather_rgb=(0.56, 0.31, 0.16)):
    """Generate a high-resolution 512x512 2x4 stitched trim atlas for classic cockpits."""
    rng = np.random.default_rng(seed)
    H = W = size
    pw, ph = W // 2, H // 4
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    nx, ny = xx / pw, yy / ph
    sheet = np.zeros((H, W, 3), dtype=np.float64)

    def put(col, row, arr):
        sheet[row * ph : (row + 1) * ph, col * pw : (col + 1) * pw] = np.clip(arr, 0.0, 1.0)

    # 1. Saddle/cognac leather with fine pebble pores & subtle diamond/piping seam accents
    peb = rng.normal(0.0, 0.022, (ph, pw, 1))
    crease = 0.015 * np.sin(ny * 26.0 + 0.6 * np.sin(nx * 14.0))
    seam = np.exp(-((ny - 0.14) ** 2) / 0.00018) + np.exp(-((ny - 0.86) ** 2) / 0.00018)
    l_rgb = np.array(leather_rgb)[None, None, :] + peb + crease[..., None] - 0.04 * seam[..., None]
    put(0, 0, l_rgb)

    # 2. Crinkle black vinyl (1960s anti-glare dash finish)
    crk = rng.normal(0.0, 0.020, (ph, pw, 1)) + 0.010 * (np.sin(nx * 85.0) * np.cos(ny * 85.0))[..., None]
    put(1, 0, np.array([0.075, 0.078, 0.084])[None, None, :] + crk)

    # 3. Bookmatched burled walnut veneer
    grain = (
        np.sin(ny * 24.0 + 2.4 * np.sin(nx * 8.5 + 0.7 * np.cos(ny * 10.0)))
        + 0.45 * np.sin(ny * 55.0 + 1.4 * np.cos(nx * 18.0))
        + 0.25 * np.cos(np.hypot((np.abs(nx - 0.5) - 0.18) * 3.0, ny - 0.5) * 28.0)
    )
    w_t = np.clip(0.5 + 0.30 * grain + rng.normal(0.0, 0.02, (ph, pw)), 0.0, 1.0)[..., None]
    wal = (1.0 - w_t) * np.array([0.16, 0.07, 0.03]) + w_t * np.array([0.48, 0.24, 0.09])
    put(0, 1, wal)

    # 4. Aged ivory / bone Bakelite & leather
    iv_noise = rng.normal(0.0, 0.014, (ph, pw, 1)) + 0.012 * np.sin(nx * 14.0 + ny * 9.0)[..., None]
    put(1, 1, np.array([0.84, 0.80, 0.70])[None, None, :] + iv_noise)

    # 5. Horizontal brushed machined aluminum
    h_str = rng.normal(0.0, 0.025, (ph, 1, 1)) + rng.normal(0.0, 0.012, (ph, pw, 1))
    swirl = 0.020 * np.sin(nx * 60.0) * np.sin(ny * 30.0)
    put(0, 2, np.array([0.62, 0.64, 0.67])[None, None, :] + h_str + swirl[..., None])

    # 6. Woven square-weave carpet & radio mesh
    weave = 0.028 * (np.sin(nx * 130.0) + np.sin(ny * 130.0))
    put(1, 2, np.array([0.11, 0.11, 0.12])[None, None, :] + weave[..., None] + rng.normal(0.0, 0.015, (ph, pw, 1)))

    # 7. Deep cherry mahogany wheel rim wood
    mah_t = np.clip(0.5 + 0.35 * np.sin(ny * 38.0 + 1.5 * np.sin(nx * 12.0)) + rng.normal(0.0, 0.02, (ph, pw)), 0.0, 1.0)[..., None]
    put(0, 3, (1.0 - mah_t) * np.array([0.20, 0.05, 0.02]) + mah_t * np.array([0.52, 0.18, 0.06]))

    # 8. Classic metallic grey/silver painted dash
    put(1, 3, np.array([0.50, 0.52, 0.55])[None, None, :] + rng.normal(0.0, 0.010, (ph, pw, 1)))

    return np.round(sheet * 255.0).astype(np.uint8)


def bake_ck_occlusion(P, N, T, M=None):
    """Fast vectorized local cavity ambient occlusion for CKP4 vertices via cKDTree."""
    if len(T) == 0:
        return np.full(len(P), 232, dtype=np.uint8)
    tc = P[T].mean(1)
    fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    area = 0.5 * np.linalg.norm(fn, axis=1)
    solid = area > 1e-8
    if M is not None:
        solid &= ~np.isin(M[T[:, 0]], (GLASS, 24, 25, 26, 27))
    if not solid.any():
        return np.full(len(P), 232, dtype=np.uint8)
    sc, sa = tc[solid], np.sqrt(np.clip(area[solid], 1e-8, 0.02))
    if len(sc) > 90000:
        step = max(2, len(sc) // 90000)
        sc = sc[::step]
        sa = sa[::step] * np.sqrt(step)
    sa_pad = np.append(sa, 0.0)
    n_sc = len(sc)
    tree = cKDTree(sc)
    occ = np.ones(len(P), dtype=np.float64)
    nu = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    for r_step, r_ball, weight in ((0.018, 0.032, 0.42), (0.048, 0.068, 0.34)):
        probe = P + nu * r_step
        d_q, i_q = tree.query(probe, k=8, distance_upper_bound=r_ball, workers=-1)
        valid = i_q < n_sc
        falloff = np.where(valid, (1.0 - np.clip(d_q / r_ball, 0.0, 1.0)) * sa_pad[np.minimum(i_q, n_sc)], 0.0)
        blk = falloff.sum(axis=1)
        occ -= weight * np.tanh(blk * 9.5)
    occ -= 0.16 * np.clip((0.72 - P[:, 1]) / 0.40, 0.0, 1.0)
    return np.clip(np.round(occ * 246.0), 86, 250).astype(np.uint8)


def add_recessed_headlamp(mb: MeshBuilder, cx, cy, cz, radius, tilt_x=0.0, tilt_y=0.0, mirror_x=True,
                          bezel_m=CHROME, reflector_m=CHROME, glass_cover=True):
    """Sculpted parabolic headlamp bucket with recessed crystal bulb + fluted chrome bezel ring."""
    R = rot_matrix(rx=tilt_x, ry=tilt_y)
    # Outer chrome bezel rim (smooth circular torus)
    th = np.linspace(0.0, 2 * np.pi, 36)
    ring_l = np.stack([radius * np.cos(th), radius * np.sin(th), np.zeros_like(th)], axis=-1)
    mb.add_tube(ring_l @ R.T + np.array([cx, cy, cz]), radius * 0.10, bezel_m, segs=10, closed_ends=False, mirror_x=mirror_x)
    # Deep parabolic chrome reflector cone stepping inward (+z direction)
    grid = np.zeros((5, 29, 3), dtype=np.float64)
    ph = np.linspace(0.0, 2 * np.pi, 29)
    for ri, (rf, zf) in enumerate([(0.95, 0.002), (0.80, 0.018), (0.58, 0.038), (0.32, 0.056), (0.14, 0.064)]):
        r_ring = radius * rf
        grid[ri] = np.stack([r_ring * np.cos(ph), r_ring * np.sin(ph), np.full_like(ph, zf)], axis=-1) @ R.T + np.array([cx, cy, cz])
    mb.add_grid(grid, reflector_m, flip=True, mirror_x=mirror_x, smooth=True)
    # Glowing crystal optic core recessed cleanly inside reflector
    c_bulb = np.array([0.0, 0.0, 0.022]) @ R.T + np.array([cx, cy, cz])
    mb.add_ellipsoid(c_bulb, (radius * 0.56, radius * 0.56, radius * 0.24), HEADLAMP, nu=10, nv=20,
                     rot=(tilt_x, tilt_y, 0.0), mirror_x=mirror_x)
    # Clear curved lens dome over bucket
    if glass_cover:
        mb.add_ellipsoid(np.array([0.0, 0.0, -0.003]) @ R.T + np.array([cx, cy, cz]),
                         (radius * 0.94, radius * 0.94, radius * 0.24), GLASS, nu=8, nv=24,
                         u_range=(0.5 * np.pi, np.pi), rot=(tilt_x, tilt_y, 0.0), mirror_x=mirror_x)


def add_pleated_seat(mb: MeshBuilder, x_c, y_base, z_back, width=0.45, depth=0.45, back_h=0.52,
                     recline=0.22, leather_m=TRIM_TAN, stitch_m=TRIM_BLACK, mirror_x=True):
    """Multi-bolster sculpted classic leather seat (ribbed cushion + contoured backrest) for exterior cabins."""
    hw = width * 0.5
    # Contoured thigh/seat pan with raised side bolsters
    u = np.linspace(-1.0, 1.0, 17)
    v = np.linspace(0.0, 1.0, 11)
    uu, vv = np.meshgrid(u, v, indexing="ij")
    bolster = 0.042 * np.maximum(0.0, np.abs(uu) - 0.52) / 0.48
    ribs = 0.008 * np.sin(uu * 5.0 * np.pi) * (np.abs(uu) < 0.65)
    seat_g = np.stack([
        x_c + uu * hw,
        y_base + bolster + ribs + 0.025 * (1.0 - vv),
        z_back - vv * depth,
    ], axis=-1)
    mb.add_grid(seat_g, leather_m, flip=False, mirror_x=mirror_x, smooth=True)
    # Contoured backrest with lateral kidney support
    ub, vb = np.meshgrid(u, np.linspace(0.0, 1.0, 14), indexing="ij")
    side_wrap = 0.048 * (np.maximum(0.0, np.abs(ub) - 0.50) / 0.50)
    lumbar = 0.026 * np.sin(vb * np.pi)
    shoulder_round = np.sqrt(np.clip(1.0 - 0.16 * ub ** 2, 0.4, 1.0))
    back_g = np.stack([
        x_c + ub * hw * (1.0 - 0.08 * vb),
        y_base + 0.03 + vb * back_h * shoulder_round,
        z_back - lumbar - side_wrap + vb * back_h * recline,
    ], axis=-1)
    mb.add_grid(back_g, leather_m, flip=False, mirror_x=mirror_x, smooth=True)
    # Backrest rear shell + piping rim
    back_r = back_g.copy(); back_r[:, :, 2] += 0.048
    mb.add_grid(back_r, leather_m, flip=True, mirror_x=mirror_x, smooth=True)
    top_edge = back_g[:, -1, :].copy()
    mb.add_tube(top_edge, 0.018, leather_m, segs=10, closed_ends=True, mirror_x=mirror_x)


def smooth_weld_by_tag(P, N, T, tags, cell=0.0008):
    """Weld matching-tag vertices seamlessly and recompute smooth normals on smooth bodywork & trim."""
    q = np.floor(P / cell).astype(np.int64)
    q -= q.min(0)
    smooth_tags = np.isin(tags, (PAINT, CHROME, METAL, RIM, TRIM_TAN, TRIM_BLACK))
    key_n = np.where(smooth_tags[:, None], np.round((N + 1) * 0.9).astype(np.int64), np.round((N + 1) * 2.5).astype(np.int64))
    # PAINT welds completely across panel seams regardless of initial grid normal
    key_n[tags == PAINT] = 0
    key = np.stack([q[:, 0], q[:, 1], q[:, 2], key_n[:, 0], key_n[:, 1], key_n[:, 2], tags], 1)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    n = inv.max() + 1
    cnt = np.bincount(inv, minlength=n).astype(float)[:, None]
    NP = np.zeros((n, 3)); np.add.at(NP, inv, P); NP /= cnt
    NN = np.zeros((n, 3)); np.add.at(NN, inv, N)
    NT = np.zeros(n, np.int64); NT[inv] = tags
    T2 = inv[T]
    ok = (T2[:, 0] != T2[:, 1]) & (T2[:, 1] != T2[:, 2]) & (T2[:, 0] != T2[:, 2])
    T2 = T2[ok]
    s = np.sort(T2, 1)
    _, first = np.unique(s, axis=0, return_index=True)
    T2 = T2[np.sort(first)]
    used = np.unique(T2)
    remap = np.full(n, -1); remap[used] = np.arange(len(used))
    NP, NN, NT, T2 = NP[used], NN[used], NT[used], remap[T2]
    # Recompute smooth area-weighted normals on smooth tags so seams vanish
    fn = face_normals(NP, T2)
    smooth_v = np.isin(NT, (PAINT, CHROME, METAL, RIM, TRIM_TAN))
    if smooth_v.any():
        NN[smooth_v] = fn[smooth_v]
    NN /= np.maximum(np.linalg.norm(NN, axis=1, keepdims=True), 1e-12)
    return NP, NN, T2, NT


def write_cockpit_pack(outdir, slug, cabin, wheel, glass, wheel_center, wheel_phi, sheet):
    out = struct.pack(">I", 0x434B5034) + struct.pack("<4f", *wheel_center, wheel_phi)
    out += cabin.pack() + wheel.pack() + glass.pack()
    bin_path = os.path.join(outdir, f"{slug}-cockpit.bin")
    webp_path = os.path.join(outdir, f"{slug}-cockpit.webp")
    with open(bin_path, "wb") as f:
        f.write(gzip.compress(out, 9, mtime=0))
    Image.fromarray(sheet).save(webp_path, quality=88, method=6)
    print(f"{slug} cockpit: {os.path.getsize(bin_path) // 1024} KB bin, {os.path.getsize(webp_path) // 1024} KB webp")

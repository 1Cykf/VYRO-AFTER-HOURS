"""Shared procedural 3D sculpting primitives for VYRO .car and CKP4 cockpit meshes."""
import gzip
import importlib.util
import os
import struct

import numpy as np
from PIL import Image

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
        v["o"] = 232
        v["r"] = 0
        return struct.pack("<2I", len(v), T.size) + v.tobytes() + T.astype("<u4").tobytes()


def smooth_weld_by_tag(P, N, T, tags, cell=0.0008):
    """Weld matching-tag vertices seamlessly and recompute smooth normals for PAINT."""
    q = np.floor(P / cell).astype(np.int64)
    q -= q.min(0)
    # Keep non-PAINT sharp where normals differ strongly; smooth PAINT across panel grids
    is_paint = tags == PAINT
    key_n = np.where(is_paint[:, None], 0, np.round((N + 1) * 2.0).astype(np.int64))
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
    # Recompute smooth area-weighted normals on PAINT surfaces so seams vanish
    paint_verts = NT == PAINT
    if paint_verts.any():
        fn = face_normals(NP, T2)
        NN[paint_verts] = fn[paint_verts]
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

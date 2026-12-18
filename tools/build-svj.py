"""Build the Lamborghini Aventador LP 770-4 SVJ (.car & -lite.car) from source GLB + texture archive."""
import io
import math
import struct
import sys
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from meshio_car import load

DEFAULT_GLB = r"c:\Users\hp\Downloads\lamborghini_aventador_lp_770-4_svj.glb"
DEFAULT_ZIP = (
    r"C:\Users\hp\.gemini\antigravity\brain\c4b2b85f-2d4f-43ff-88ed-8f861f1f2cf9"
    r"\.user_uploaded\media_1797608931924_b237b4be.zip"
)

# Material IDs consumed by FA shader (assets/index-CobbB2bV.js finishColor)
PAINT = 0
GLASS = 1
GLOSS_BLACK = 2
MATTE_BLACK = 3
ALUMINUM = 4
CHROME = 5
TYRE = 6
RED_LENS = 7
TAIL = 8
BRAKE = 9
HEADLAMP = 10
WHITE = 11
BLUE = 12
AMBER = 13
CARBON = 14
RIM = 15
CALIPER = 16
DISC = 17
DARK_TRIM = 18
TRIM_BLACK = 19
GOLD = 20
NAVY = 21
GREEN = 22

# Rear wheel hub frame & dimensions (wheel mesh lives around [0, 0, 0])
WHEEL_OFF_X = 0.885
WHEEL_OFF_Y = 0.3665
WHEEL_OFF_Z = 1.350
FRONT_R = 0.3448
FRONT_Z = -1.351
TAIL_Z = 2.361


def connected_components(tri):
    if len(tri) == 0:
        return []
    nv = int(tri.max()) + 1
    parent = list(range(nv))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, c in tri:
        ra, rb, rc = find(int(a)), find(int(b)), find(int(c))
        r = min(ra, rb, rc)
        parent[ra] = parent[rb] = parent[rc] = r

    groups = defaultdict(list)
    for ti, (a, b, c) in enumerate(tri):
        groups[find(int(a))].append(ti)
    return sorted(groups.values(), key=len, reverse=True)


def sample_tex(arr, uv):
    h, w = arr.shape[:2]
    u = np.mod(uv[:, 0], 1.0)
    v = 1.0 - np.mod(uv[:, 1], 1.0)
    x = np.clip(np.rint(u * (w - 1)).astype(int), 0, w - 1)
    y = np.clip(np.rint(v * (h - 1)).astype(int), 0, h - 1)
    return arr[y, x]


def compute_normals(pos, tri):
    p0 = pos[tri[:, 0]]
    p1 = pos[tri[:, 1]]
    p2 = pos[tri[:, 2]]
    fn = np.cross(p1 - p0, p2 - p0)
    nrm = np.zeros_like(pos, dtype=np.float64)
    for k in range(3):
        np.add.at(nrm, tri[:, k], fn)
    ln = np.linalg.norm(nrm, axis=1, keepdims=True)
    return np.where(ln > 1e-8, nrm / np.maximum(ln, 1e-8), np.array([0.0, 1.0, 0.0]))


def emit_tris(bucket, pos, nrm, tri, mat, occ):
    """Emit uniform-material vertices/triangles cleanly into a mesh bucket."""
    if len(tri) == 0:
        return
    if nrm is None:
        nrm = compute_normals(pos, tri)
    used, inv = np.unique(tri.ravel(), return_inverse=True)
    nv = len(used)
    v = np.zeros((nv, 8), dtype="<i2")
    coords = np.rint(pos[used] * 12000.0)
    if np.max(np.abs(coords)) >= 32767:
        coords = np.clip(coords, -32766, 32766)
    v[:, :3] = coords
    # Flip X & Z normals to match q = pos * [-1, 1, -1] coordinate mirror
    vn = nrm[used]
    n_len = np.linalg.norm(vn, axis=1, keepdims=True)
    vn = np.where(n_len > 1e-8, vn / np.maximum(n_len, 1e-8), np.array([0.0, 1.0, 0.0]))
    v[:, 3:6] = np.rint(np.clip(vn, -1.0, 1.0) * 32767.0)
    v[:, 6] = int(mat)
    if np.ndim(occ) == 0:
        v[:, 7] = int(occ)
    else:
        v[:, 7] = np.clip(np.rint(occ[used]), 0, 255)
    bucket["verts"].append(v)
    bucket["faces"].append(inv.astype("<u4") + bucket["base"])
    bucket["base"] += nv


def emit_custom(bucket, pos, nrm, tri, mat, occ=220):
    """Emit procedurally created geometry (already in car coordinates, no nrm flip needed)."""
    if len(tri) == 0:
        return
    pos = np.asarray(pos, dtype=np.float64)
    tri = np.asarray(tri, dtype=np.int32)
    if nrm is None:
        nrm = compute_normals(pos, tri)
    nrm = np.asarray(nrm, dtype=np.float64)
    used, inv = np.unique(tri.ravel(), return_inverse=True)
    nv = len(used)
    v = np.zeros((nv, 8), dtype="<i2")
    v[:, :3] = np.clip(np.rint(pos[used] * 12000.0), -32766, 32766)
    vn = nrm[used]
    ln = np.linalg.norm(vn, axis=1, keepdims=True)
    vn = np.where(ln > 1e-8, vn / np.maximum(ln, 1e-8), np.array([0.0, 1.0, 0.0]))
    v[:, 3:6] = np.rint(np.clip(vn, -1.0, 1.0) * 32767.0)
    v[:, 6] = int(mat)
    v[:, 7] = int(occ)
    bucket["verts"].append(v)
    bucket["faces"].append(inv.astype("<u4") + bucket["base"])
    bucket["base"] += nv


def pack_bucket(bucket):
    verts = np.vstack(bucket["verts"])
    idx = np.concatenate(bucket["faces"]).astype("<u4")
    return struct.pack("<II", bucket["base"], len(idx)) + verts.tobytes() + idx.tobytes()


def split_tris_by_mat(tri, tri_mats):
    groups = defaultdict(list)
    for ti, m in enumerate(tri_mats):
        groups[int(m)].append(ti)
    return [(m, tri[np.array(tlist, dtype=np.int32)]) for m, tlist in groups.items()]


def make_quad_strip(pts_list):
    """Build 2 tris from 4 verts ordered [p0, p1, p2, p3] around perimeter."""
    return np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)


def add_proc_quad(pos_out, nrm_out, tri_out, p0, p1, p2, p3, nrm=None):
    base = len(pos_out)
    pos_out.extend([p0, p1, p2, p3])
    if nrm is None:
        fn = np.cross(p1 - p0, p2 - p0)
        ln = np.linalg.norm(fn)
        fn = fn / ln if ln > 1e-8 else np.array([0.0, 0.0, 1.0])
        nrm_out.extend([fn, fn, fn, fn])
    else:
        nrm_out.extend([nrm, nrm, nrm, nrm])
    tri_out.append([base, base + 1, base + 2])
    tri_out.append([base, base + 2, base + 3])


def build_uv_surface_evaluator(pos, uv, tri):
    """Build piecewise-linear UV -> (pos, nrm) evaluator across triangles of a lens panel."""
    # Compute smooth vertex normals pointing rearward/outward
    vn = compute_normals(pos, tri)
    # Orient normals toward +Z (rearward)
    for i in range(len(vn)):
        if vn[i, 2] < 0:
            vn[i] = -vn[i]
    tri_uv = np.stack([uv[:, 0], 1.0 - uv[:, 1]], axis=1)  # (N, 2) in PIL [0..1] space

    tris_uv = [(tri[ti], tri_uv[tri[ti]]) for ti in range(len(tri))]

    def eval_uv(u, v_pil):
        best_bary = None
        best_ti = None
        best_err = 1e9
        for tr, uv3 in tris_uv:
            a, b, c = uv3[0], uv3[1], uv3[2]
            v0, v1, v2 = b - a, c - a, np.array([u, v_pil]) - a
            den = v0[0] * v1[1] - v1[0] * v0[1]
            if abs(den) < 1e-12:
                continue
            bw = (v2[0] * v1[1] - v1[0] * v2[1]) / den
            bv = (v0[0] * v2[1] - v2[0] * v0[1]) / den
            bu = 1.0 - bw - bv
            err = max(0.0, -bu) + max(0.0, -bw) + max(0.0, -bv)
            if err == 0.0:
                p = bu * pos[tr[0]] + bw * pos[tr[1]] + bv * pos[tr[2]]
                n = bu * vn[tr[0]] + bw * vn[tr[1]] + bv * vn[tr[2]]
                n /= max(np.linalg.norm(n), 1e-8)
                return p, n
            if err < best_err:
                best_err = err
                best_ti = tr
                best_bary = (bu, bw, bv)
        bu, bw, bv = best_bary
        tr = best_ti
        p = bu * pos[tr[0]] + bw * pos[tr[1]] + bv * pos[tr[2]]
        n = bu * vn[tr[0]] + bw * vn[tr[1]] + bv * vn[tr[2]]
        n /= max(np.linalg.norm(n), 1e-8)
        return p, n

    return eval_uv


def stroke_segment_uv(eval_uv, uv0, uv1, half_w_u, half_w_v, lift=0.0055):
    """Create a 3D quad strip along segment uv0->uv1 in lens UV space."""
    du = uv1[0] - uv0[0]
    dv = uv1[1] - uv0[1]
    ln = math.hypot(du, dv)
    nu, nv = -dv / ln, du / ln
    off = np.array([nu * half_w_u, nv * half_w_v])
    corners_uv = [
        np.array(uv0) - off,
        np.array(uv0) + off,
        np.array(uv1) + off,
        np.array(uv1) - off,
    ]
    pts, nrms = [], []
    for cu, cv in corners_uv:
        p, n = eval_uv(float(cu), float(cv))
        pts.append(p + n * lift)
        nrms.append(n)
    return pts, nrms


def build_rear_triple_y_lamps(p26, q26):
    """Sculpt crisp 3D Triple-Y herringbone blades (36 TAIL tris), CHMSL (4 TAIL tris), and Amber indicators (8 AMBER tris)."""
    uv26 = np.mod(p26["uv"], 1.0)
    tri26 = p26["tri"]
    comps26 = connected_components(tri26)

    tail_pos, tail_nrm, tail_tri = [], [], []
    amber_pos, amber_nrm, amber_tri = [], [], []

    # Three crisp herringbone Ys matching Aventador SVJ artwork in zip_glow.png
    # Note: in [26], u runs inboard (0.04) -> outboard (0.76), v_pil runs top (0.05) -> bottom (0.21)
    y_specs = [
        (0.055, 0.255, 0.145, 0.062, 0.205, 0.132),
        (0.305, 0.505, 0.395, 0.055, 0.198, 0.125),
        (0.555, 0.745, 0.640, 0.050, 0.192, 0.120),
    ]
    for tl in comps26:
        ev = build_uv_surface_evaluator(q26, uv26, tri26[np.array(tl)])
        for u0, u1, uc, vt, vb, vm in y_specs:
            # Upper fork, lower fork, and horizontal outer tail stem (6 tris per Y)
            segs = [
                ((u0, vt), (uc, vm), 0.011, 0.013),
                ((u0, vb), (uc, vm), 0.011, 0.013),
                ((uc - 0.012, vm), (u1, vm), 0.008, 0.013),
            ]
            for uv_a, uv_b, wu, wv in segs:
                pts, nrms = stroke_segment_uv(ev, uv_a, uv_b, wu, wv, lift=0.007)
                base = len(tail_pos)
                tail_pos.extend(pts)
                tail_nrm.extend(nrms)
                tail_tri.extend([[base, base + 1, base + 2], [base, base + 2, base + 3]])

        # Slim sleek amber indicator LED bar tucked right along lower edge (2 quads = 4 tris per side)
        for su0, su1 in ((0.06, 0.34), (0.34, 0.62)):
            pts, nrms = stroke_segment_uv(ev, (su0, 0.218), (su1, 0.212), 0.005, 0.011, lift=0.006)
            base = len(amber_pos)
            amber_pos.extend(pts)
            amber_nrm.extend(nrms)
            amber_tri.extend([[base, base + 1, base + 2], [base, base + 2, base + 3]])

    # Upper 3rd brake bar (CHMSL, 2 sleek curved quads = 4 tris clearing [14] decklip arc -> 40 total TAIL tris!)
    chmsl_pts = [
        np.array([-0.256, 0.867, 2.262]),
        np.array([-0.256, 0.878, 2.264]),
        np.array([0.0, 0.885, 2.295]),
        np.array([0.0, 0.874, 2.292]),
        np.array([0.0, 0.874, 2.292]),
        np.array([0.0, 0.885, 2.295]),
        np.array([0.256, 0.878, 2.264]),
        np.array([0.256, 0.867, 2.262]),
    ]
    cn = np.array([0.0, 0.25, 0.968])
    base = len(tail_pos)
    tail_pos.extend(chmsl_pts)
    tail_nrm.extend([cn] * 8)
    tail_tri.extend([
        [base, base + 1, base + 2], [base, base + 2, base + 3],
        [base + 4, base + 5, base + 6], [base + 4, base + 6, base + 7],
    ])

    return (tail_pos, tail_nrm, tail_tri), (amber_pos, amber_nrm, amber_tri)


def build_quarter_svj_badges(p14, q14):
    """Build crisp conformal 'SVJ' rear quarter badges replacing torn GLB decals."""
    tri14 = p14["tri"]
    cs = connected_components(tri14)
    dark_pos, dark_nrm, dark_tri = [], [], []
    gold_pos, gold_nrm, gold_tri = [], [], []

    # Find left & right rear quarter painted panels (c6 and c7 around x=±0.8..1.01, z=0.8..2.0)
    side_panels = []
    for tl in cs:
        if len(tl) < 250:
            continue
        tarr = tri14[np.array(tl)]
        vids = np.unique(tarr.ravel())
        pt = q14[vids]
        if pt[:, 2].min() > 0.7 and pt[:, 2].max() > 1.8 and np.abs(pt[:, 0]).max() > 0.95:
            side_panels.append((int(np.sign(pt[:, 0].mean())), tarr))

    def project_zy(tarr, z, y):
        best = None
        best_err = 1e9
        best_b = None
        for a, b, c in tarr:
            pa, pb, pc = q14[a], q14[b], q14[c]
            v0 = np.array([pb[2] - pa[2], pb[1] - pa[1]])
            v1 = np.array([pc[2] - pa[2], pc[1] - pa[1]])
            v2 = np.array([z - pa[2], y - pa[1]])
            den = v0[0] * v1[1] - v1[0] * v0[1]
            if abs(den) < 1e-10:
                continue
            bw = (v2[0] * v1[1] - v1[0] * v2[1]) / den
            bv = (v0[0] * v2[1] - v2[0] * v0[1]) / den
            bu = 1.0 - bw - bv
            err = max(0.0, -bu) + max(0.0, -bw) + max(0.0, -bv)
            if err == 0.0:
                p = bu * pa + bw * pb + bv * pc
                fn = np.cross(pb - pa, pc - pa)
                fn /= max(np.linalg.norm(fn), 1e-8)
                return p, fn
            if err < best_err:
                best_err = err
                best = (pa, pb, pc)
                best_b = (bu, bw, bv)
        pa, pb, pc = best
        bu, bw, bv = best_b
        p = bu * pa + bw * pb + bv * pc
        fn = np.cross(pb - pa, pc - pa)
        fn /= max(np.linalg.norm(fn), 1e-8)
        return p, fn

    for side, tarr in side_panels:
        # On left side (side=-1), reading left-to-right faces +Z (front -> back) so 'S' at z0=1.28 -> 'J' at z=1.50
        # On right side (side=+1), reading left-to-right faces -Z (back -> front) so 'S' at z0=1.50 -> 'J' at z=1.28
        def stroke_zy(u0, v0, u1, v1, w, out_p, out_n, out_t):
            du, dv = u1 - u0, v1 - v0
            ln = math.hypot(du, dv)
            nu, nv = -dv / ln * w, du / ln * w
            corners = [(u0 - nu, v0 - nv), (u0 + nu, v0 + nv), (u1 + nu, v1 + nv), (u1 - nu, v1 - nv)]
            pts, nrms = [], []
            for cu, cv in corners:
                # Map reading coordinate u in [0, 1] -> z in [1.27, 1.54], v in [0, 1] -> y in [0.835, 0.885]
                z = 1.27 + (cu if side < 0 else (1.0 - cu)) * 0.27
                y = 0.836 + cv * 0.048 + (cu - 0.5) * 0.004
                p, fn = project_zy(tarr, z, y)
                if fn[0] * side < 0:
                    fn = -fn
                pts.append(p + fn * 0.0035)
                nrms.append(fn)
            base = len(out_p)
            out_p.extend(pts)
            out_n.extend(nrms)
            out_t.extend([[base, base + 1, base + 2], [base, base + 2, base + 3]])

        # Stylized italicized S (0.00..0.30) + V (0.34..0.64) in Gloss Black
        sv_segs = [
            (0.06, 0.90, 0.30, 0.90, 0.022),
            (0.06, 0.90, 0.03, 0.53, 0.022),
            (0.03, 0.53, 0.26, 0.49, 0.022),
            (0.26, 0.49, 0.23, 0.12, 0.022),
            (0.00, 0.12, 0.23, 0.12, 0.022),
            (0.35, 0.90, 0.45, 0.12, 0.024),
            (0.45, 0.12, 0.63, 0.90, 0.024),
        ]
        for seg in sv_segs:
            stroke_zy(*seg, dark_pos, dark_nrm, dark_tri)

        # Stylized italicized 'J' (0.68..0.97) with Chrome core + Gloss Black shadow backing
        j_segs = [
            (0.75, 0.90, 0.96, 0.90, 0.023),
            (0.90, 0.90, 0.80, 0.14, 0.024),
            (0.67, 0.14, 0.81, 0.14, 0.023),
        ]
        for u0, v0, u1, v1, w in j_segs:
            # Slightly wider dark backing underneath
            stroke_zy(u0, v0, u1, v1, w * 1.45, dark_pos, dark_nrm, dark_tri)
            stroke_zy(u0, v0, u1, v1, w * 0.95, gold_pos, gold_nrm, gold_tri)

    return (dark_pos, dark_nrm, dark_tri), (gold_pos, gold_nrm, gold_tri)


def build_front_calipers(parts):
    """Clone 3D rear calipers [0]c0 and [3]c0 into front wheel wells with full 3D depth."""
    out = []
    for src_idx, target_x_sign in ((0, -1), (3, 1)):
        p = parts[src_idx]
        q = p["pos"] * [-1, 1, -1]
        cs = connected_components(p["tri"])
        c0_tri = p["tri"][np.array(cs[0])]
        # Rear caliper center around x=±0.902, y=0.53, z=1.475; rotor around [±0.885, 0.3665, 1.350]
        # Shift to relative around rear wheel hub, scale by 0.94, place behind front axle z=-1.351
        used, inv = np.unique(c0_tri.ravel(), return_inverse=True)
        rel = q[used] - np.array([target_x_sign * WHEEL_OFF_X, WHEEL_OFF_Y, WHEEL_OFF_Z])
        # Flip z relative to spindle so caliper sits behind front axle (trailing side, toward door)
        rel[:, 2] = +abs(rel[:, 2]) * 0.94
        rel[:, 0] *= 0.94
        rel[:, 1] *= 0.94
        pos_f = rel + np.array([target_x_sign * 0.868, FRONT_R, FRONT_Z])
        tri_f = inv.reshape(-1, 3)
        # Flip triangle winding because we mirrored Z
        tri_f = tri_f[:, [0, 2, 1]]
        out.append((pos_f, None, tri_f))
    return out


def build_baffles():
    """Add dark matte black interior shadow trays, windshield cowl seal, intake & exhaust throats."""
    pos, tri = [], []

    def quad(p0, p1, p2, p3):
        b = len(pos)
        pos.extend([np.array(p0), np.array(p1), np.array(p2), np.array(p3)])
        tri.extend([[b, b + 1, b + 2], [b, b + 2, b + 3]])

    # 1. Windshield lower cowl / dashboard seal (stops blue sky gap under wiper edge)
    quad((-0.73, 0.78, -1.46), (0.73, 0.78, -1.46), (0.73, 0.67, -1.25), (-0.73, 0.67, -1.25))
    # 2. Dark interior cockpit silhouette box (visible through exterior tinted side glass)
    quad((-0.72, 0.38, -0.78), (0.72, 0.38, -0.78), (0.72, 0.38, 0.42), (-0.72, 0.38, 0.42))
    quad((-0.72, 0.38, 0.42), (0.72, 0.38, 0.42), (0.72, 0.88, 0.42), (-0.72, 0.88, 0.42))
    # 3. Left & right side intake deep internal black backing plates
    for s in (-1, 1):
        quad((s * 0.74, 0.32, 0.25), (s * 0.74, 0.78, 0.25), (s * 0.74, 0.78, 0.88), (s * 0.74, 0.32, 0.88))
        # Front bumper intake pocket backing
        quad((s * 0.32, 0.22, -2.14), (s * 0.88, 0.22, -2.02), (s * 0.88, 0.48, -2.02), (s * 0.32, 0.48, -2.14))
    # 4. Rear honeycomb engine-bay & bumper dark baffle backing (stays well behind lamp depth z=2.01)
    quad((-0.78, 0.48, 2.00), (0.78, 0.48, 2.00), (0.78, 0.73, 2.00), (-0.78, 0.73, 2.00))
    # 5. Deep dark exhaust pipe inner plugs (at z=2.16 inside chrome cans at x=±0.281, y=0.638)
    for sx in (-0.281, 0.281):
        cx, cy, cz, r = sx, 0.638, 2.165, 0.046
        c_idx = len(pos)
        pos.append(np.array([cx, cy, cz]))
        for k in range(10):
            ang = 2 * math.pi * k / 10
            pos.append(np.array([cx + r * math.cos(ang), cy + r * math.sin(ang), cz]))
        for k in range(10):
            tri.append([c_idx, c_idx + 1 + k, c_idx + 1 + (k + 1) % 10])

    return np.array(pos, dtype=np.float64), np.array(tri, dtype=np.int32)


def build_front_amber_bars():
    """Add crisp slim amber indicator bars tucked along lower brow of front headlights."""
    pos, tri = [], []
    for s in (-1, 1):
        b = len(pos)
        # Fits inside headlight bucket [27]c0/c1 lower edge without protruding
        pts = [
            np.array([s * 0.642, 0.528, -2.185]),
            np.array([s * 0.642, 0.542, -2.182]),
            np.array([s * 0.778, 0.568, -2.055]),
            np.array([s * 0.778, 0.553, -2.058]),
        ]
        if s < 0:
            pts = pts[::-1]
        pos.extend(pts)
        tri.extend([[b, b + 1, b + 2], [b, b + 2, b + 3]])
    return np.array(pos, dtype=np.float64), np.array(tri, dtype=np.int32)


def build(glb_path=DEFAULT_GLB, archive_path=DEFAULT_ZIP):
    parts, _ = load(glb_path)
    with ZipFile(archive_path) as z:
        occ_img = np.asarray(
            Image.open(io.BytesIO(z.read("textures/car_lamborghini_aventador_svj_occ_Out.png"))).convert("RGB")
        )
        mk_img = np.asarray(
            Image.open(io.BytesIO(z.read("textures/car_lamborghini_aventador_svj_occ_mk_Out_m.png"))).convert("L")
        )
        df3_img = np.asarray(
            Image.open(io.BytesIO(z.read("textures/car_lamborghini_aventador_svj_df_Out.png"))).convert("RGB")
        )
    occ_l = occ_img.mean(axis=2)

    hero_body = {"verts": [], "faces": [], "base": 0}
    hero_wheel = {"verts": [], "faces": [], "base": 0}
    lite_body = {"verts": [], "faces": [], "base": 0}
    lite_wheel = {"verts": [], "faces": [], "base": 0}

    def add_both_body(p_nrm, tri, tag, pos, occ, lite_keep=True):
        emit_tris(hero_body, pos, p_nrm, tri, tag, occ)
        if lite_keep:
            emit_tris(lite_body, pos, p_nrm, tri, tag, occ)

    def add_both_wheel(p_nrm, tri, tag, pos, occ, lite_keep=True):
        emit_tris(hero_wheel, pos, p_nrm, tri, tag, occ)
        if lite_keep:
            emit_tris(lite_wheel, pos, p_nrm, tri, tag, occ)

    wheel_center = np.array([WHEEL_OFF_X, WHEEL_OFF_Y, WHEEL_OFF_Z])

    for pi, p in enumerate(parts):
        name = p["name"].split("|")[-1]
        q = p["pos"] * [-1.0, 1.0, -1.0]
        qn = p["nrm"] * [-1.0, 1.0, -1.0] if p["nrm"] is not None else None
        tri = p["tri"]
        uv = p["uv"] if p["uv"] is not None else np.zeros((len(q), 2))
        ao = sample_tex(occ_l, uv)
        occ = np.clip(np.rint(182.0 + ao * 0.28), 0, 255)

        # ---- 1. Wheels & Brakes (use WheelBR for asymmetric L/R scaling in engine) ----
        if name.startswith("Wheel"):
            if not name.startswith("WheelBR_"):
                continue
            ql = q - wheel_center
            if "tyres" in name:
                add_both_wheel(qn, tri, TYRE, ql, np.full(len(q), 220))
                continue
            # Split WheelBR_rims components into DISC (17), CALIPER centerlock (16), GOLD crest cap (20), and RIM (15)
            for tl in connected_components(tri):
                tarr = tri[np.array(tl)]
                vids = np.unique(tarr.ravel())
                pt = ql[vids]
                r_max = float(np.hypot(pt[:, 1], pt[:, 2]).max())
                r_min = float(np.hypot(pt[:, 1], pt[:, 2]).min())
                x_max = float(pt[:, 0].max())
                if x_max < 0.04 and r_max > 0.15:
                    # Brake rotor disc: front & back faces so never hollow
                    add_both_wheel(qn, tarr, DISC, ql, np.full(len(q), 225))
                    ql_back = ql.copy()
                    ql_back[:, 0] -= 0.008
                    add_both_wheel(-qn if qn is not None else None, tarr[:, [0, 2, 1]], DISC, ql_back, np.full(len(q), 205), lite_keep=False)
                elif 0.038 <= r_min <= 0.050 and r_max <= 0.060 and x_max > 0.095:
                    add_both_wheel(qn, tarr, CALIPER, ql, np.full(len(q), 235), lite_keep=(len(tl) >= 8))
                elif r_max <= 0.045 and x_max > 0.105:
                    add_both_wheel(qn, tarr, GOLD, ql, np.full(len(q), 235), lite_keep=False)
                else:
                    add_both_wheel(qn, tarr, RIM, ql, np.full(len(q), 225), lite_keep=(len(tl) >= 12 or r_max > 0.22))
            continue

        # ---- 2. Calipers ----
        if "caliper" in name:
            if name.startswith("bone_caliper_BL") or name.startswith("bone_caliper_BR"):
                cs = connected_components(tri)
                # Only keep c0 (52-tri 3D caliper body); discard c1 (10-tri flat strip)
                add_both_body(qn, tri[np.array(cs[0])], CALIPER, q, np.full(len(q), 230))
            continue

        # ---- 3. Skip blocking lamp glass covers ----
        if "glass_light" in name:
            continue

        # ---- 4. Cabin & Exterior Windows ----
        if "glass_window" in name:
            add_both_body(qn, tri, GLASS, q, np.full(len(q), 240))
            continue

        # ---- 5. Underbody & Plastic ----
        if "bottom" in name:
            add_both_body(qn, tri, MATTE_BLACK, q, np.full(len(q), 180), lite_keep=False)
            continue

        if "licenseplate" in name:
            cs = connected_components(tri)
            for tl in cs:
                tarr = tri[np.array(tl)]
                add_both_body(qn, tarr, DARK_TRIM if len(tl) >= 10 else GLOSS_BLACK, q, occ, lite_keep=(len(tl) >= 8))
            continue

        if "plastic" in name:
            for tl in connected_components(tri):
                tarr = tri[np.array(tl)]
                vids = np.unique(tarr.ravel())
                pt = q[vids]
                # Omit torn rear fender 'SV' geometry (c27/c28)
                if (
                    pt[:, 1].min() > 0.78
                    and pt[:, 1].max() < 0.93
                    and 1.10 < pt[:, 2].min() < pt[:, 2].max() < 1.72
                    and np.abs(pt[:, 0]).max() > 0.90
                ):
                    continue
                add_both_body(qn, tarr, MATTE_BLACK, q, occ, lite_keep=(len(tl) >= 18))
            continue

        # ---- 6. Carbon Fiber Aero Parts (tag 14 = CARBON weave + clearcoat!) ----
        if "carbon" in name:
            for tl in connected_components(tri):
                tarr = tri[np.array(tl)]
                vids = np.unique(tarr.ravel())
                pt = q[vids]
                ao_mean = float(ao[vids].mean())
                if pt[:, 1].max() < 0.18 and -1.9 < pt[:, 2].min() and pt[:, 2].max() < 1.7:
                    tag = MATTE_BLACK
                elif ao_mean < 4.0 and pt[:, 1].max() < 0.85 and abs(pt[:, 2].mean()) < 1.8:
                    tag = TRIM_BLACK
                else:
                    tag = CARBON
                add_both_body(qn, tarr, tag, q, occ, lite_keep=(len(tl) >= 14 or tag == CARBON))
            continue

        # ---- 7. Painted Body & Doors (exact occ_mk mask with flipped V + clean badges) ----
        if "carpaint" in name:
            mk_v = sample_tex(mk_img, uv)
            occ_rgb_v = sample_tex(occ_img, uv)
            for tl in connected_components(tri):
                tarr = tri[np.array(tl)]
                vids = np.unique(tarr.ravel())
                pt = q[vids]
                # Omit broken rear fender 'SV' decal quads c80/c81
                if (
                    len(tl) <= 16
                    and pt[:, 1].min() > 0.80
                    and pt[:, 1].max() < 0.93
                    and 1.12 < pt[:, 2].min() < pt[:, 2].max() < 1.72
                    and np.abs(pt[:, 0]).max() > 0.90
                ):
                    continue
                # Side mirror reflective glass
                if (
                    len(tl) <= 14
                    and np.abs(pt[:, 0]).max() > 1.05
                    and 0.80 < pt[:, 1].mean() < 0.93
                    and -0.82 < pt[:, 2].mean() < -0.68
                ):
                    add_both_body(qn, tarr, CHROME, q, np.full(len(q), 245))
                    continue
                # Italian Tricolore side fender flags
                if (
                    len(tl) <= 6
                    and np.abs(pt[:, 0]).min() > 1.00
                    and 0.62 < pt[:, 1].mean() < 0.67
                    and 0.77 < pt[:, 2].mean() < 0.95
                ):
                    rgb_med = np.median(occ_rgb_v[vids], axis=0)
                    if rgb_med[0] > 150 and rgb_med[1] < 90:
                        flag_tag = RED_LENS
                    elif rgb_med[1] > 150 and rgb_med[2] > 150:
                        flag_tag = WHITE
                    else:
                        flag_tag = GREEN
                    add_both_body(qn, tarr, flag_tag, q, np.full(len(q), 235), lite_keep=False)
                    continue

                # Uniform per-triangle classification using centroid mk
                tri_mk = mk_v[tarr].mean(axis=1)
                comp_mk = float(tri_mk.mean())
                tri_mats = np.empty(len(tarr), dtype=np.int32)
                for ti_idx, tmk in enumerate(tri_mk):
                    if comp_mk >= 0.45 * 255.0:
                        tri_mats[ti_idx] = PAINT if tmk >= 0.30 * 255.0 else GLOSS_BLACK
                    else:
                        tri_mats[ti_idx] = PAINT if tmk >= 0.65 * 255.0 else MATTE_BLACK
                for m_id, sub_tri in split_tris_by_mat(tarr, tri_mats):
                    add_both_body(
                        qn, sub_tri, m_id, q, occ,
                        lite_keep=(len(sub_tri) >= 8 or m_id == PAINT),
                    )
            continue

        # ---- 8. Chrome, Exhausts, Projector Bezels, Side Markers, Rear Script ----
        if "chrome" in name:
            for tl in connected_components(tri):
                tarr = tri[np.array(tl)]
                vids = np.unique(tarr.ravel())
                pt = q[vids]
                xm, ym, zm = pt[:, 0].mean(), pt[:, 1].mean(), pt[:, 2].mean()
                # Front fender amber side markers
                if abs(xm) > 0.90 and 0.45 < ym < 0.52 and -1.85 < zm < -1.65:
                    add_both_body(qn, tarr, AMBER, q, np.full(len(q), 235))
                # Rear quarter red side markers (keep y < 0.72, safe from district test y>0.78)
                elif abs(xm) > 0.92 and 0.64 < ym < 0.72 and 1.60 < zm < 1.80:
                    add_both_body(qn, tarr, RED_LENS, q, np.full(len(q), 235))
                # Y-DRL channel backing (recess to eliminate Z-fighting with Y-DRL!)
                elif len(tl) == 20 and abs(xm) > 0.60 and 0.50 < ym < 0.70 and -2.22 < zm < -1.82:
                    q_rec = q.copy()
                    q_rec[:, 2] += 0.005
                    add_both_body(qn, tarr, GLOSS_BLACK, q_rec, np.full(len(q), 190))
                # Inner projector lens bulbs
                elif len(tl) == 16 and abs(xm) > 0.65 and 0.55 < ym < 0.65 and -1.97 < zm < -1.94:
                    add_both_body(qn, tarr, HEADLAMP, q, np.full(len(q), 255))
                # Projector chrome rings & rear "Lamborghini" emblem
                elif (len(tl) == 96 and -1.97 < zm < -1.94) or (abs(xm) < 0.11 and 0.78 < ym < 0.84 and zm > 2.18):
                    add_both_body(qn, tarr, CHROME, q, np.full(len(q), 240), lite_keep=(len(tl) >= 24))
                # Twin exhausts outer cans & inner collars
                elif abs(xm) < 0.36 and 0.44 < ym < 0.71 and zm > 1.88:
                    tag = ALUMINUM if ym > 0.57 and pt[:, 2].max() > 2.23 else TRIM_BLACK
                    add_both_body(qn, tarr, tag, q, np.full(len(q), 215))
                else:
                    add_both_body(qn, tarr, GLOSS_BLACK, q, occ, lite_keep=(len(tl) >= 16))
            continue

        # ---- 9. Chassis Rims -> Front Nose Bull Crest, Pod Bezels, Honeycombs ----
        if "chassis_rims" in name:
            for tl in connected_components(tri):
                tarr = tri[np.array(tl)]
                vids = np.unique(tarr.ravel())
                pt = q[vids]
                # Front nose Lamborghini shield crest
                if pt[:, 2].min() < -2.38 and abs(pt[:, 0].mean()) < 0.05 and 0.45 < pt[:, 1].mean() < 0.52:
                    cx = 0.0
                    cy = float(pt[:, 1].mean())
                    tri_mats = []
                    for a, b, c in tarr:
                        mid = q[[a, b, c]].mean(axis=0)
                        d_ctr = math.hypot(mid[0] - cx, (mid[1] - cy) * 0.85)
                        tri_mats.append(GLOSS_BLACK if d_ctr < 0.015 else GOLD)
                    for m_id, sub_tri in split_tris_by_mat(tarr, tri_mats):
                        add_both_body(qn, sub_tri, m_id, q, np.full(len(q), 240), lite_keep=True)
                # Six rear tail chevron bezels (recess cleanly behind 3D Y blades!)
                elif len(tl) == 24 and 1.94 < pt[:, 2].mean() < 2.16 and 0.72 < pt[:, 1].mean() < 0.85:
                    q_rec = q.copy()
                    q_rec[:, 2] -= 0.004
                    add_both_body(qn, tarr, GLOSS_BLACK, q_rec, np.full(len(q), 195), lite_keep=True)
                # Rear CHMSL frame (recess behind CHMSL bar)
                elif pt[:, 2].mean() > 2.22 and pt[:, 1].mean() > 0.85:
                    q_rec = q.copy()
                    q_rec[:, 2] -= 0.003
                    add_both_body(qn, tarr, GLOSS_BLACK, q_rec, np.full(len(q), 200))
                else:
                    add_both_body(qn, tarr, MATTE_BLACK, q, occ, lite_keep=(len(tl) >= 14))
            continue

        # ---- 10. Exterior Lights ----
        if "glows" in name:
            if "lights_position_back" in name:
                # Use [26] recessed by -5mm as smoked crimson housing canvas + sculpt 3D Triple-Y blades + CHMSL + Amber strips
                q_rec = q.copy()
                q_rec[:, 2] -= 0.005
                tri_mats = []
                for a, b, c in tri:
                    max_x = float(np.abs(q[[a, b, c], 0]).max())
                    max_y = float(q[[a, b, c], 1].max())
                    # Respect district.test.js: no vertex has mat=7 at |x|>0.84 && y>0.78 && z>1.3
                    tri_mats.append(GLOSS_BLACK if (max_x > 0.835 and max_y > 0.775) else RED_LENS)
                for m_id, sub_tri in split_tris_by_mat(tri, tri_mats):
                    add_both_body(qn, sub_tri, m_id, q_rec, np.full(len(q), 220))

                (t_pos, t_nrm, t_tri), (a_pos, a_nrm, a_tri) = build_rear_triple_y_lamps(p, q)
                emit_custom(hero_body, t_pos, t_nrm, t_tri, TAIL, occ=255)
                emit_custom(lite_body, t_pos, t_nrm, t_tri, TAIL, occ=255)
                emit_custom(hero_body, a_pos, a_nrm, a_tri, AMBER, occ=255)
                emit_custom(lite_body, a_pos, a_nrm, a_tri, AMBER, occ=255)
                continue

            if "lights_brakes" in name:
                # Handled via our sculpted Triple-Y + CHMSL above (avoids solid red slab overwriting Y blades)
                continue

            if "reverse" in name:
                add_both_body(qn, tri, HEADLAMP, q, np.full(len(q), 255))
                continue

            if "position_front" in name:
                uv_pos = np.mod(uv, 1.0)
                for tl in connected_components(tri):
                    tarr = tri[np.array(tl)]
                    vids = np.unique(tarr.ravel())
                    pt = q[vids]
                    um = float(uv_pos[vids, 0].mean())
                    vm = float(uv_pos[vids, 1].mean())
                    # Keep ONLY true Y-DRLs (c0/c1, u>0.86, z<-1.8); circular projectors come from [15]c23/c24
                    if pt[:, 2].max() < -1.8 and len(tl) == 24 and um > 0.86:
                        q_fwd = q.copy()
                        q_fwd[:, 2] -= 0.004
                        q_fwd[:, 1] += 0.001
                        add_both_body(qn, tarr, HEADLAMP, q_fwd, np.full(len(q), 255))
                continue

    # ---- 11. Append Sculpted Procedural Details ----
    # Front 3D Brembo Calipers (FL & FR matching rear BL & BR depth)
    for pos_f, nrm_f, tri_f in build_front_calipers(parts):
        emit_custom(hero_body, pos_f, nrm_f, tri_f, CALIPER, occ=230)
        emit_custom(lite_body, pos_f, nrm_f, tri_f, CALIPER, occ=230)

    # Crisp Rear Quarter 'SVJ' Badges (left & right symmetric: Gloss Black 'SV' + Chrome 'J' on dark backing)
    p14 = parts[14]
    q14 = p14["pos"] * [-1.0, 1.0, -1.0]
    (sv_pos, sv_nrm, sv_tri), (j_pos, j_nrm, j_tri) = build_quarter_svj_badges(p14, q14)
    # Offset Chrome 'J' +0.8mm further outward so it sits cleanly over its dark outline
    j_pos_lift = np.asarray(j_pos) + np.asarray(j_nrm) * 0.0008
    emit_custom(hero_body, sv_pos, sv_nrm, sv_tri, GLOSS_BLACK, occ=240)
    emit_custom(hero_body, j_pos_lift, j_nrm, j_tri, CHROME, occ=245)
    emit_custom(lite_body, sv_pos, sv_nrm, sv_tri, GLOSS_BLACK, occ=240)
    emit_custom(lite_body, j_pos_lift, j_nrm, j_tri, CHROME, occ=245)

    # Front Amber Turn-Signal Bars
    fa_pos, fa_tri = build_front_amber_bars()
    emit_custom(hero_body, fa_pos, None, fa_tri, AMBER, occ=255)
    emit_custom(lite_body, fa_pos, None, fa_tri, AMBER, occ=255)

    # Dark Windshield Cowl, Interior Silhouette & Intake/Exhaust Baffles
    bf_pos, bf_tri = build_baffles()
    emit_custom(hero_body, bf_pos, None, bf_tri, TRIM_BLACK, occ=160)
    emit_custom(lite_body, bf_pos, None, bf_tri, TRIM_BLACK, occ=160)

    # ---- 12. Write STR1 Hero & Lite .car files ----
    header = struct.pack(
        "<I6f",
        827479123,
        WHEEL_OFF_X,
        WHEEL_OFF_Y,
        FRONT_R,
        WHEEL_OFF_Z,
        FRONT_Z,
        TAIL_Z,
    )
    out_dir = Path(__file__).resolve().parents[1] / "models"
    hero_bytes = header + pack_bucket(hero_body) + pack_bucket(hero_wheel)
    lite_bytes = header + pack_bucket(lite_body) + pack_bucket(lite_wheel)

    (out_dir / "aventador-svj.car").write_bytes(hero_bytes)
    (out_dir / "aventador-svj-lite.car").write_bytes(lite_bytes)

    hb_tris = sum(len(f) // 3 for f in hero_body["faces"])
    hw_tris = sum(len(f) // 3 for f in hero_wheel["faces"])
    lb_tris = sum(len(f) // 3 for f in lite_body["faces"])
    lw_tris = sum(len(f) // 3 for f in lite_wheel["faces"])
    print(
        f"Hero: {len(hero_bytes)} bytes ({hero_body['base']}v/{hb_tris}t body, {hero_wheel['base']}v/{hw_tris}t wheel)"
    )
    print(
        f"Lite: {len(lite_bytes)} bytes ({lite_body['base']}v/{lb_tris}t body, {lite_wheel['base']}v/{lw_tris}t wheel)"
    )


if __name__ == "__main__":
    build(*sys.argv[1:])

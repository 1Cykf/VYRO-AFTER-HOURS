#!/usr/bin/env python3
"""Bespoke 3D interior & CKP4 cockpit generator for all 22 cars in cars/*.zip.

Generates models/<slug>-cockpit.bin, models/<slug>-cockpit.webp, and
scratch/zip_cockpits_meta.json (containing EYE, WHEEL_CENTER, PHI,
GRIP, WINDSCREEN blade coords, and LHD/RHD camera coordinates).

Pure Python + NumPy + SciPy + PIL (no C compiler required).
"""
import gzip
import importlib.util
import json
import os
import re
import struct
import sys

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

cz = __import__("convert-cars-zip")
_spec = importlib.util.spec_from_file_location("convert_car", os.path.join(HERE, "convert-car.py"))
_cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cc)

from car_sculpt import (  # noqa: E402
    ATLAS_UV, CkMesh as SharedCkMesh, bake_ck_occlusion, make_classic_atlas, rot_matrix,
)

# CKP4 Cockpit finish codes (from assets/index-CobbB2bV.js fragment shader)
CK_CARBON = 9
CK_PAINT = 18
CK_DIALS = 20
CK_MAP = 21
CK_MIRROR = 24
CK_WING = 25
CK_SCREEN = 26
CK_SIDE = 27
CK_CHROME = 7
CK_GLOSS_BLK = 5
CK_MATTE_BLK = 3
CK_BILLET = 79
CK_BRUSHED = 31
CK_IVORY = 34
CK_RED_EMBLEM = 77
CK_LEATHER = 90
CK_PLASTIC = 91
CK_GLOSS = 92
CK_METAL = 93
CK_FABRIC = 94

# Per-car cockpit styling config (gauge style, screen layout, wheel radius target)
CAR_SPEC = {
    "pontiac-gto":            {"face": "twin", "map": False, "proto": False, "g_aspect": 2.4, "r_nom": 0.195},
    "charger-f9":             {"face": "twin", "map": False, "proto": False, "g_aspect": 2.4, "r_nom": 0.180},
    "delorean-bttf":          {"face": "twin", "map": False, "proto": False, "g_aspect": 2.4, "r_nom": 0.175},
    "supra-bomex":            {"face": "twin", "map": True,  "proto": False, "g_aspect": 2.4, "r_nom": 0.175},
    "skyline-r33-lm":         {"face": "twin", "map": True,  "proto": False, "g_aspect": 2.4, "r_nom": 0.175},
    "bmw-m3-gtr":             {"face": "twin", "map": False, "proto": False, "g_aspect": 2.4, "r_nom": 0.180},
    "bentley-continental-gt": {"face": "twin", "map": True,  "proto": False, "g_aspect": 2.4, "r_nom": 0.185},
    "challenger-hellcat":     {"face": "twin", "map": True,  "proto": False, "g_aspect": 2.4, "r_nom": 0.185},
    "mazda-rx7-tcp":          {"face": "twin", "map": True,  "proto": False, "g_aspect": 2.4, "r_nom": 0.172},
    "ktm-xbow-gtx":           {"face": "hex",  "map": False, "proto": True,  "g_aspect": 2.4, "r_nom": 0.155},
    "amg-g63":                {"face": "bar",  "map": True,  "proto": False, "g_aspect": 2.5, "r_nom": 0.185},
    "ford-bronco":            {"face": "bar",  "map": True,  "proto": False, "g_aspect": 2.5, "r_nom": 0.185},
    "apollo-evo":             {"face": "hex",  "map": True,  "proto": True,  "g_aspect": 2.4, "r_nom": 0.155},
    "bentley-batur":          {"face": "bar",  "map": True,  "proto": False, "g_aspect": 2.5, "r_nom": 0.185},
    "trans-am":               {"face": "twin", "map": False, "proto": False, "g_aspect": 2.4, "r_nom": 0.175},
    "aston-valour":           {"face": "twin", "map": True,  "proto": False, "g_aspect": 2.4, "r_nom": 0.185},
    "peugeot-9x8":            {"face": "hex",  "map": False, "proto": True,  "g_aspect": 2.4, "r_nom": 0.148},
    "land-cruiser-300":       {"face": "bar",  "map": True,  "proto": False, "g_aspect": 2.5, "r_nom": 0.190},
    "aston-valiant":          {"face": "twin", "map": True,  "proto": False, "g_aspect": 2.4, "r_nom": 0.185},
    "pagani-huayra-r-evo":    {"face": "hex",  "map": False, "proto": True,  "g_aspect": 2.4, "r_nom": 0.148},
    "chevelle-recoil":        {"face": "twin", "map": True,  "proto": False, "g_aspect": 2.4, "r_nom": 0.180},
    "rolls-royce-ghost":      {"face": "twin", "map": True,  "proto": False, "g_aspect": 2.4, "r_nom": 0.195},
}


class Atlas:
    """Shelf-packed RGB texture sheet builder matching CKP4 trimMap coordinates."""

    def __init__(self, w=1024):
        self.w = w
        self.items = []

    def add(self, rgb_arr):
        self.items.append(np.clip(rgb_arr, 0.0, 1.0).astype(np.float32))
        return len(self.items) - 1

    def pack(self, pad=3):
        order = sorted(range(len(self.items)), key=lambda i: -self.items[i].shape[0])
        x = y = shelf = 0
        at = {}
        for i in order:
            h, w = self.items[i].shape[:2]
            if x + w + 2 * pad > self.w:
                x, y, shelf = 0, y + shelf, 0
            at[i] = (x + pad, y + pad)
            x += w + 2 * pad
            shelf = max(shelf, h + 2 * pad)
        H = 256
        while H < y + shelf:
            H *= 2
        if H > 2048:
            for i, im in enumerate(self.items):
                if max(im.shape[:2]) > 96:
                    nh = max(8, int(im.shape[0] * 0.68))
                    nw = max(8, int(im.shape[1] * 0.68))
                    pil = Image.fromarray(np.round(im * 255).astype(np.uint8)).resize((nw, nh), Image.LANCZOS)
                    self.items[i] = np.asarray(pil, np.float32) / 255.0
            return self.pack(pad)
        sheet = np.full((H, self.w, 3), 0.12, dtype=np.float32)
        for i, (px, py) in at.items():
            im = np.pad(self.items[i], ((pad, pad), (pad, pad), (0, 0)), mode="edge")
            sheet[py - pad : py - pad + im.shape[0], px - pad : px - pad + im.shape[1]] = im
        return sheet, at


def _make_grain_tile(rgb, ck_finish, seed=42, sz=32):
    rng = np.random.default_rng(seed)
    c = np.clip(np.array(rgb[:3], dtype=np.float32), 0.02, 0.94)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    if ck_finish == CK_GLOSS and (c[0] > c[2] * 1.35 or (abs(c[0] - c[1]) < 0.05 and c.mean() < 0.15)):
        # Warm wood veneer swirl for wood trim
        if c.mean() < 0.15:
            c = np.array([0.24, 0.13, 0.07], dtype=np.float32)
        g = 0.5 + 0.32 * np.sin(yy * 20.0 + 1.8 * np.sin(xx * 9.0))
        arr = c[None, None, :] * (0.68 + 0.52 * g[..., None]) + rng.normal(0.0, 0.014, (sz, sz, 3))
    elif ck_finish == CK_METAL:
        row_n = rng.normal(0.0, 0.022, (sz, 1, 1))
        arr = c[None, None, :] + row_n + rng.normal(0.0, 0.010, (sz, sz, 3))
    elif ck_finish == CK_FABRIC:
        weave = 0.022 * (np.sin(xx * 80.0) + np.sin(yy * 80.0))[..., None]
        arr = c[None, None, :] + weave + rng.normal(0.0, 0.014, (sz, sz, 3))
    else:
        arr = c[None, None, :] + rng.normal(0.0, 0.018, (sz, sz, 3))
    return np.clip(arr, 0.0, 1.0).astype(np.float32)


def _facing(P, T):
    e1 = P[T[:, 1]] - P[T[:, 0]]
    e2 = P[T[:, 2]] - P[T[:, 0]]
    fn = np.cross(e1, e2)
    return fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)


def _ck_finish_for_part(lbl, action, rgba):
    low = lbl.lower()
    r, g, b = rgba[:, 0], rgba[:, 1], rgba[:, 2]
    lum = (0.299 * r + 0.587 * g + 0.114 * b).mean()
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = ((mx - mn) / np.maximum(mx, 1e-5)).mean()

    if action == cz.PAINT:
        return CK_PAINT
    if "carbon" in low:
        return CK_CARBON
    if action == cz.CHROME or ("chrome" in low and lum > 0.38):
        return CK_CHROME
    if "wood" in low or ("brown" in low and sat > 0.25):
        return CK_GLOSS
    if "leather" in low or "seat" in low:
        return CK_LEATHER
    if "fabric" in low or "carpet" in low or "suede" in low or "alcantara" in low or "headliner" in low:
        return CK_FABRIC
    if "metal" in low or "alu" in low or "grille" in low or "badge" in low:
        return CK_CHROME if lum > 0.68 else CK_METAL if lum > 0.22 else CK_PLASTIC
    if action in (cz.METAL, cz.DISC) or (action == "ext" and lum > 0.42):
        return CK_CHROME if lum > 0.68 else CK_METAL
    if "gloss" in low or "piano" in low or "shiny" in low:
        return CK_GLOSS if lum < 0.28 else CK_PLASTIC
    if action == "trim":
        return CK_LEATHER if (sat > 0.14 or lum > 0.32) else CK_PLASTIC
    return CK_PLASTIC


def _weld_distant_mesh(P, N, UV, M, T, eye, far_dist=0.65, cell_far=0.0085):
    """Weld unindexed vertices cleanly and decimate ultra-dense meshes outside the dash zone."""
    if len(T) > 45000:
        special_v = np.isin(M, (CK_DIALS, CK_MAP, CK_MIRROR, CK_WING, CK_SCREEN, CK_SIDE))
        near_cell = 0.0020 if len(T) > 180000 else 0.0009
        far_cell = 0.012 if len(T) > 180000 else cell_far
        cell_base = np.where(special_v, 0.0001, near_cell)[:, None]
        d_v = np.linalg.norm(P - eye, axis=1)
        is_far = (d_v > far_dist) & (~special_v)
        cell_sz = np.where(is_far[:, None], far_cell, cell_base)
        q = np.floor(P / cell_sz).astype(np.int64)
        uq = np.round(UV * np.where(is_far[:, None], 14.0, 96.0)).astype(np.int64)
        n_q = np.round((N + 1.0) * np.where(is_far[:, None], 1.2, 3.0)).astype(np.int64)
        key = np.column_stack([q, uq, n_q, M, is_far.astype(np.int64)])
        _, inv = np.unique(key, axis=0, return_inverse=True)
        n_new = inv.max() + 1
        cnt = np.bincount(inv, minlength=n_new).astype(np.float64)[:, None]
        NP = np.zeros((n_new, 3)); np.add.at(NP, inv, P); NP /= cnt
        NN = np.zeros((n_new, 3)); np.add.at(NN, inv, N)
        NN /= np.maximum(np.linalg.norm(NN, axis=1, keepdims=True), 1e-9)
        NUV = np.zeros((n_new, 2)); np.add.at(NUV, inv, UV); NUV /= cnt
        NM = np.zeros(n_new, dtype=np.uint8); NM[inv] = M
        T2 = inv[T]
        ok = (T2[:, 0] != T2[:, 1]) & (T2[:, 1] != T2[:, 2]) & (T2[:, 0] != T2[:, 2])
        T2 = T2[ok]
        s = np.sort(T2, 1)
        _, first = np.unique(s, axis=0, return_index=True)
        T2 = T2[np.sort(first)]
        used = np.unique(T2)
        rm = np.full(len(NP), -1); rm[used] = np.arange(len(used))
        return NP[used], NN[used], NUV[used], NM[used], rm[T2]
    return P, N, UV, M, T


def _pack_raw_ck_submesh(P, N, UV, M, T, scale=12000):
    if len(P) == 0 or len(T) == 0:
        # Safe dummy triangle so buffer never empties
        P = np.zeros((3, 3), dtype=np.float64)
        N = np.tile([0.0, 0.0, 1.0], (3, 1))
        UV = np.zeros((3, 2), dtype=np.float64)
        M = np.full(3, CK_MATTE_BLK, dtype=np.uint8)
        T = np.array([[0, 1, 2]], dtype=np.int64)
    v = np.zeros(len(P), [("p", "<i2", 3), ("n", "i1", 3), ("m", "u1"), ("uv", "<i2", 2), ("o", "u1"), ("r", "u1")])
    v["p"] = np.clip(np.round(P * scale), -32767, 32767)
    v["n"] = np.clip(np.round(N * 127), -127, 127)
    v["m"] = M
    v["uv"] = np.clip(np.round(UV * 8192), -32767, 32767)
    v["o"] = bake_ck_occlusion(P, N, T, M)
    v["r"] = 0
    return struct.pack("<2I", len(v), T.size) + v.tobytes() + T.astype("<u4").tobytes()


def _add_beveled_panel(ck: SharedCkMesh, center, normal_to_eye, width, height, face_m, bezel_m=CK_GLOSS_BLK,
                       bezel_pad=0.008, depth=0.010, flip_u=False):
    """Build a crisp framed rectangular gauge/screen/mirror panel facing along normal_to_eye."""
    n = np.asarray(normal_to_eye, dtype=np.float64)
    n /= max(np.linalg.norm(n), 1e-9)
    up_ref = np.array([0.0, 1.0, 0.0])
    # u points right along viewer horizontal; v points up
    u = np.cross(up_ref, n)
    if np.linalg.norm(u) < 1e-4:
        u = np.array([1.0, 0.0, 0.0])
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    v /= np.linalg.norm(v)
    if v[1] < 0:
        v = -v
        u = -u
    c = np.asarray(center, dtype=np.float64)
    hw, hh = width * 0.5, height * 0.5

    # Backing housing box recessed behind active screen plane
    bw, bh = hw + bezel_pad, hh + bezel_pad
    f_pts = np.array([
        c - u * bw - v * bh - n * 0.002,
        c + u * bw - v * bh - n * 0.002,
        c + u * bw + v * bh - n * 0.002,
        c - u * bw + v * bh - n * 0.002,
    ])
    b_pts = f_pts - n * depth
    # Back + 4 side walls of housing
    ck.add_quad(b_pts[1], b_pts[0], b_pts[3], b_pts[2], bezel_m, uv_box=(0.1, 0.1, 0.3, 0.3))
    ck.add_quad(f_pts[0], f_pts[1], f_pts[2], f_pts[3], bezel_m, uv_box=(0.1, 0.1, 0.3, 0.3))
    for i0, i1 in ((0, 1), (1, 2), (2, 3), (3, 0)):
        ck.add_quad(b_pts[i0], b_pts[i1], f_pts[i1], f_pts[i0], bezel_m, uv_box=(0.1, 0.1, 0.3, 0.3))

    # Active textured face slightly proud of front bezel face (+0.001m toward eye)
    p00 = c - u * hw - v * hh + n * 0.001
    p10 = c + u * hw - v * hh + n * 0.001
    p11 = c + u * hw + v * hh + n * 0.001
    p01 = c - u * hw + v * hh + n * 0.001
    # Note shader reads vec2(st.x, 1.-st.y), and CanvasTexture flipY=true puts canvas top at V=1
    # Wait: in TG/dials/mirror check orientation: st.y=1 -> texture2D(..., st.y=0) = bottom!
    # Look at build-sl300.py: bottom-left (0,0) -> bottom-right (1,0) -> top-right (1,1) -> top-left (0,1)
    uv_quad = (1.0, 0.0, 0.0, 1.0) if flip_u else (0.0, 0.0, 1.0, 1.0)
    ck.add_quad(p00, p10, p11, p01, face_m, uv_box=uv_quad, flip=False)


def build_zip_cockpit(slug, cfg, outdir):
    parts, info = cz.load_archive(os.path.join(ROOT, "cars", cfg["zip"]))
    spec = CAR_SPEC[slug]
    rules = [(re.compile(rx), v) for rx, v in cfg["rules"]]
    wheel_rx = re.compile(cfg["wheel_parts"]) if cfg.get("wheel_parts") else None
    lum_vec = np.array([0.299, 0.587, 0.114])

    P_all, N_all, T_all, L_all, UV_all, RGBA_all = [], [], [], [], [], []
    part_meta = []
    base = 0

    for p in parts:
        lbl = p["mat"] + "|" + p["name"]
        act = cz.MATTE_BLACK
        for rx, v in rules:
            if rx.search(lbl):
                act = v
                break
        if act is None:
            continue
        # Drop alpha cutouts on non-glass non-paint trim
        p = cz._drop_alpha_cutout(p, info, act)
        if p is None or len(p["tri"]) == 0:
            continue

        n = len(p["pos"])
        uv = p["uv"] if p.get("uv") is not None else np.full((n, 2), 0.5, dtype=np.float64)
        rgba = p["rgba"] if p.get("rgba") is not None else np.full((n, 4), 0.22, dtype=np.float64)
        nrm = p["nrm"] if p["nrm"] is not None else _facing(p["pos"], p["tri"])

        on_w = act in ("wheel",) or act in (cz.TYRE, cz.RIM) or (wheel_rx is not None and bool(wheel_rx.search(lbl)))
        if wheel_rx is not None and not wheel_rx.search(lbl):
            on_w = False
        is_tyre = bool(on_w and act in ("wheel", cz.TYRE))
        is_glass = act == cz.GLASS or act == "m3_glass"
        is_lamp = act in ("lamp", "lamp_solid", cz.HEADLAMP, cz.TAIL, cz.AMBER, cz.RED_LENS, cz.BRAKE)

        P_all.append(p["pos"])
        N_all.append(nrm)
        T_all.append(p["tri"] + base)
        L_all.append(np.full(n, len(part_meta), dtype=np.int64))
        UV_all.append(uv)
        RGBA_all.append(rgba)
        part_meta.append({
            "lbl": lbl,
            "act": act,
            "img": p.get("img"),
            "on_w": on_w,
            "is_tyre": is_tyre,
            "is_glass": is_glass,
            "is_lamp": is_lamp,
            "rgba_mean": rgba[:, :3].mean(0),
            "ck_m": _ck_finish_for_part(lbl, act, rgba),
        })
        base += n

    P = np.concatenate(P_all)
    N = np.concatenate(N_all)
    T = np.concatenate(T_all)
    L = np.concatenate(L_all)
    UV = np.concatenate(UV_all)
    RGBA = np.concatenate(RGBA_all)

    # Identical world alignment to convert-cars-zip.py
    if info.get("upAxis") == 2:
        R = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
        P, N = P @ R.T, N @ R.T
    ext = P.max(0) - P.min(0)
    if ext[0] > ext[2]:
        R = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float)
        P, N = P @ R.T, N @ R.T
    if cfg["front"] == "+z":
        R = np.diag([-1.0, 1.0, -1.0])
        P, N = P @ R.T, N @ R.T

    WH = np.array([m["on_w"] for m in part_meta])[L]
    TY = np.array([m["is_tyre"] for m in part_meta])[L]
    GL = np.array([m["is_glass"] for m in part_meta])[L]
    LP = np.array([m["is_lamp"] for m in part_meta])[L]

    ty = TY if TY.any() else WH
    zm = (P[ty, 2].min() + P[ty, 2].max()) / 2
    quad = (P[:, 0] > 0).astype(int) * 2 + (P[:, 2] > zm).astype(int)
    cs = [
        ((np.percentile(P[ty & (quad == q)], 0.2, 0) + np.percentile(P[ty & (quad == q)], 99.8, 0)) / 2,
         (np.percentile(P[ty & (quad == q)], 99.8, 0)[1] - np.percentile(P[ty & (quad == q)], 0.2, 0)[1]) / 2)
        for q in range(4)
    ]
    zs = sorted([c[0][2] for c in cs])
    scale = cfg["wheelbase"] / ((zs[2] + zs[3]) / 2 - (zs[0] + zs[1]) / 2)
    P *= scale
    ground = min(c[0][1] * scale - c[1] * scale for c in cs)
    P[:, 1] -= ground
    bx = float(np.mean([c[0][0] * scale for c in cs]))
    body = ~WH
    bz = (P[body, 2].min() + P[body, 2].max()) / 2
    P[:, 0] -= bx
    P[:, 2] -= bz

    body_h = float(P[body, 1].max())
    body_hw = float(np.percentile(np.abs(P[body, 0]), 99.5))
    body_nose = float(-P[body, 2].min())
    tc = P[T].mean(1)
    fn = _facing(P, T)
    N_len = np.linalg.norm(N, axis=1, keepdims=True)
    N = np.where(N_len > 0.1, N / np.maximum(N_len, 1e-9), 0.0)

    # 1. Isolate rotating steering wheel triangles & measure pivot c0 + tilt phi
    cab_cand = (~WH[T[:, 0]]) & (~GL[T[:, 0]]) & (~LP[T[:, 0]]) & (np.abs(tc[:, 0]) < 0.65) & (tc[:, 2] > -0.95) & (tc[:, 2] < 0.02) & (tc[:, 1] > 0.35) & (tc[:, 1] < body_h * 0.90)
    lbl_arr = np.array([m["lbl"] for m in part_meta])
    exp_lbl = np.array([any(k in l.lower() for k in ("steer", "_sw", "sw|", "wheel_c.004", "volant", "steering")) for l in lbl_arr])
    exp_tri = exp_lbl[L[T[:, 0]]] & cab_cand

    sw_t_mask = np.zeros(len(T), dtype=bool)
    use_proc_wheel = False
    if slug == "land-cruiser-300":
        lc_lbl = np.array(["polySurface466" in l for l in lbl_arr])
        sw_t_mask = lc_lbl[L[T[:, 0]]] & cab_cand
    elif slug == "amg-g63":
        g63_lbl = np.array(["carbon1" in l.lower() for l in lbl_arr])
        g63_t = g63_lbl[L[T[:, 0]]] & cab_cand & (tc[:, 0] < -0.18) & (tc[:, 1] > 1.05) & (tc[:, 1] < 1.48) & (tc[:, 2] > -0.68) & (tc[:, 2] < -0.22)
        if g63_t.any():
            z_max_g = P[np.unique(T[g63_t]), 2].max()
            sw_t_mask = g63_t & (tc[:, 2] > z_max_g - 0.165)
    elif slug == "ktm-xbow-gtx":
        sw_t_mask = cab_cand & (tc[:, 0] < -0.12) & (tc[:, 0] > -0.48) & (tc[:, 1] > 0.50) & (tc[:, 1] < 0.78) & (tc[:, 2] > -0.62) & (tc[:, 2] < -0.42)
    elif exp_tri.sum() > 30:
        sp = P[np.unique(T[exp_tri])]
        if sp[:, 2].max() - sp[:, 2].min() > 0.24:
            sw_t_mask = exp_tri & (tc[:, 2] > sp[:, 2].max() - 0.18)
        else:
            sw_t_mask = exp_tri
    if sw_t_mask.sum() < 40:
        sel_idx = np.where(cab_cand)[0]
        sel_t = T[sel_idx]
        _, wid = np.unique(np.round(P * 800).astype(np.int64), axis=0, return_inverse=True)
        wt = wid[sel_t]
        g = coo_matrix((np.ones(len(wt) * 2), (np.r_[wt[:, 0], wt[:, 1]], np.r_[wt[:, 1], wt[:, 2]])), (wt.max() + 1,) * 2)
        comp = connected_components(g, False)[1][wt[:, 0]]
        cands = []
        for k in np.unique(comp):
            m = comp == k
            if m.sum() < 40 or m.sum() > 25000:
                continue
            q = P[np.unique(sel_t[m])]
            e = q.max(0) - q.min(0)
            c_q = (q.min(0) + q.max(0)) / 2
            if 0.22 <= e[0] <= 0.45 and 0.13 <= e[1] <= 0.45 and 0.02 <= e[2] <= 0.28 and abs(c_q[0]) < 0.56:
                err = abs(e[0] - 0.35) + abs(e[1] - 0.34) + (0.0 if abs(c_q[0]) > 0.16 else 0.12)
                cands.append((err, sel_idx[m]))
        cands.sort(key=lambda x: x[0])
        if cands:
            sw_t_mask[cands[0][1]] = True

    # Ensure steering wheel excludes dangling lower column loops outside wheel rim radius
    if slug == "bmw-m3-gtr" and sw_t_mask.any():
        c_tmp = (P[np.unique(T[sw_t_mask])].min(0) + P[np.unique(T[sw_t_mask])].max(0)) * 0.5
        d_sw = np.linalg.norm(tc[:, :2] - c_tmp[:2], axis=1)
        sw_t_mask = sw_t_mask & (d_sw < 0.215) & (tc[:, 2] > c_tmp[2] - 0.12)

    sw_pts = P[np.unique(T[sw_t_mask])]
    # Refine center from outer wheel rim band
    c_bb = (sw_pts.min(0) + sw_pts.max(0)) / 2
    rim_r = float((sw_pts[:, 0].max() - sw_pts[:, 0].min()) * 0.5)
    outer = sw_pts[np.hypot(sw_pts[:, 0] - c_bb[0], sw_pts[:, 1] - c_bb[1]) > rim_r * 0.65]
    c0 = (outer.min(0) + outer.max(0)) / 2 if len(outer) >= 12 else c_bb
    # Fit plane normal axis cleanly pointing toward +z driver
    _, vecs = np.linalg.eigh(np.cov((sw_pts - sw_pts.mean(0)).T))
    ax = vecs[:, 0] * np.sign(vecs[2, 0] if abs(vecs[2, 0]) > 0.1 else 1.0)
    ax[0] = 0.0
    ax /= max(np.linalg.norm(ax), 1e-6)
    phi = float(np.clip(-np.arcsin(np.clip(ax[1], -0.85, 0.85)), -0.58, -0.06))
    grip_s = float(np.clip((rim_r - 0.015) / 0.165, 0.78, 1.15))

    if slug == "pontiac-gto" or sw_t_mask.sum() < 120:
        use_proc_wheel = True
        phi = -0.36
        rim_r = spec["r_nom"]
        grip_s = float(np.clip((rim_r - 0.015) / 0.165, 0.85, 1.12))

    # 2. Find windshield bounds & compute exact eye position (LHD vs RHD!)
    ws_tri_mask = GL[T[:, 0]] & (tc[:, 2] < c0[2] - 0.05) & (tc[:, 2] > -body_nose + 0.35) & (tc[:, 1] > c0[1] - 0.12) & (np.abs(tc[:, 0]) < body_hw * 0.72) & (np.abs(fn[:, 2]) > 0.22)
    if ws_tri_mask.any():
        ws_pts = P[np.unique(T[ws_tri_mask])]
        ws_y0 = float(np.percentile(ws_pts[:, 1], 4.0))
        ws_y1 = float(np.percentile(ws_pts[:, 1], 96.0))
        ws_z0 = float(np.percentile(ws_pts[:, 2], 4.0))
        ws_z1 = float(np.percentile(ws_pts[:, 2], 96.0))
    else:
        ws_y0, ws_y1 = float(c0[1] + 0.04), float(body_h - 0.06)
        ws_z0, ws_z1 = float(c0[2] - 0.82), float(c0[2] - 0.16)

    eye_x = float(c0[0])
    eye_z = float(c0[2] + (0.40 if spec["proto"] else 0.45))
    eye_y_target = float(c0[1] + (0.155 if spec["proto"] else (0.245 if slug == "delorean-bttf" else 0.192)))
    eye_y = float(np.clip(eye_y_target, ws_y0 + (ws_y1 - ws_y0) * 0.38, ws_y1 - 0.095))
    eye = np.array([eye_x, eye_y, eye_z], dtype=np.float64)

    # 3. Partition triangles into cabin, wheel, glass; drop exterior noise & driver headrest intersection
    headrest = np.linalg.norm(tc - (eye + np.array([0.0, -0.05, 0.16])), axis=1) < 0.22
    too_far_back = tc[:, 2] > (eye_z + 0.90)
    too_low = tc[:, 1] < 0.09
    peugeot_side_clip = np.zeros(len(T), dtype=bool)
    if slug == "peugeot-9x8":
        paint_m = np.array([m["ck_m"] == CK_PAINT for m in part_meta])[L[T[:, 0]]]
        peugeot_side_clip = paint_m & (tc[:, 2] > -0.95)
    m3_loop_drop = np.zeros(len(T), dtype=bool)
    if slug == "bmw-m3-gtr":
        # Darken salmon-brown race trim to dark charcoal & trim hanging knee loop under wheel hub
        for pm in part_meta:
            if "details_int_004" in pm["lbl"].lower():
                pm["rgba_mean"] = np.array([0.13, 0.135, 0.145], dtype=np.float64)
                pm["ck_m"] = CK_FABRIC
        d_col = np.hypot(tc[:, 0] - c0[0], tc[:, 1] - (c0[1] - 0.22))
        m3_loop_drop = (~WH[T[:, 0]]) & (d_col < 0.11) & (tc[:, 2] > c0[2] - 0.10) & (tc[:, 2] < c0[2] + 0.08)
    drop_tri = WH[T[:, 0]] | LP[T[:, 0]] | too_far_back | too_low | (headrest & (~sw_t_mask)) | peugeot_side_clip | m3_loop_drop

    glass_tri = (~drop_tri) & GL[T[:, 0]]
    cab_tri = (~drop_tri) & (~GL[T[:, 0]]) & (~sw_t_mask)
    wheel_tri = sw_t_mask & (~GL[T[:, 0]])

    # Build packed Atlas & assign mapped UVs and CKP4 finishes per part
    atlas = Atlas(w=1024)
    shared = {}

    def emit_submesh(tri_indices, is_wheel=False):
        if not len(tri_indices):
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 2)), np.zeros(0, np.uint8), np.zeros((0, 3), np.int64)
        out_P, out_N, out_UV, out_M, out_T = [], [], [], [], []
        v_base = 0
        labs = L[T[tri_indices, 0]]
        for li in np.unique(labs):
            sub_t = tri_indices[labs == li]
            meta = part_meta[li]
            m_tag = meta["ck_m"]
            Q = P[T[sub_t]].copy()
            # Drop glass cutouts if any edge vertex was black opaque
            if m_tag in (CK_PAINT, CK_CARBON, CK_CHROME, CK_GLOSS_BLK):
                uuv = np.full((len(sub_t), 3, 2), 0.5, dtype=np.float64)
                k = None
            else:
                pic = meta["img"]
                uv_t = UV[T[sub_t]].copy()
                uv_t -= np.floor(uv_t.min(1, keepdims=True) + 1e-4)
                inside = (uv_t.max((1, 2)) <= 1.002) & (pic is not None) & (pic in info.get("img_arr", {}))
                if inside.any():
                    arr = info["img_arr"][pic]
                    h_im, w_im = arr.shape[:2]
                    rgb_im = arr[..., :3].astype(np.float32)
                    dye = meta["rgba_mean"]
                    # Recover material dye factor gently if archive uses white image + colored DiffuseColor
                    if rgb_im.mean() > 0.65 and dye.mean() < 0.35:
                        rgb_im = np.clip(rgb_im * (dye[None, None, :] / max(float(rgb_im.mean()), 0.2)), 0.0, 1.0)
                    u_in = uv_t[inside]
                    lo = np.clip(u_in.min((0, 1)), 0.0, 1.0)
                    hi = np.clip(u_in.max((0, 1)), 0.0, 1.0)
                    x0, y0 = int(lo[0] * w_im), int(lo[1] * h_im)
                    x1, y1 = max(x0 + 1, int(np.ceil(hi[0] * w_im))), max(y0 + 1, int(np.ceil(hi[1] * h_im)))
                    crop = rgb_im[y0:y1, x0:x1]
                    max_d = max(crop.shape[:2])
                    if max_d > 384:
                        sc = 384.0 / max_d
                        pil = Image.fromarray(np.round(crop * 255).astype(np.uint8)).resize(
                            (max(4, int(crop.shape[1] * sc)), max(4, int(crop.shape[0] * sc))), Image.LANCZOS
                        )
                        crop = np.asarray(pil, np.float32) / 255.0
                    elif max_d < 8:
                        crop = np.repeat(np.repeat(crop, 8, 0), 8, 1)
                    key = ("pic", pic, x0, y0, x1, y1, crop.shape, round(float(dye.mean()), 2))
                    if key not in shared:
                        shared[key] = atlas.add(crop)
                    k_pic = shared[key]
                    u_norm = (u_in * [w_im, h_im] - [x0, y0]) / [max(1, x1 - x0), max(1, y1 - y0)]
                else:
                    k_pic = None
                    u_norm = None

                # Untextured/tiled triangles get synthetic textured grain swatch
                k_solid = None
                if (~inside).any():
                    col = meta["rgba_mean"]
                    key_s = ("solid", m_tag, tuple(np.round(col * 30).astype(int)))
                    if key_s not in shared:
                        shared[key_s] = atlas.add(_make_grain_tile(col, m_tag, seed=li + cfg["id"]))
                    k_solid = shared[key_s]

                # Emit inside & outside subsets separately so each references its packed atlas tile
                for mask_sel, tile_k, uv_raw in ((inside, k_pic, u_norm), (~inside, k_solid, None)):
                    if not mask_sel.any():
                        continue
                    qs = Q[mask_sel].reshape(-1, 3)
                    ns = np.where(np.linalg.norm(N[T[sub_t[mask_sel]]], axis=2, keepdims=True) > 0.1,
                                  N[T[sub_t[mask_sel]]], fn[sub_t[mask_sel]][:, None]).reshape(-1, 3)
                    ts = np.arange(len(qs), dtype=np.int64).reshape(-1, 3) + v_base
                    uv_local = np.clip(uv_raw, 0.0, 1.0).reshape(-1, 2) if uv_raw is not None else np.full((len(qs), 2), 0.5)
                    # Stash tile_k temporarily in uuv channel or resolve after atlas.pack! Store list
                    out_P.append(qs)
                    out_N.append(ns)
                    out_UV.append((tile_k, uv_local))
                    out_M.append(np.full(len(qs), m_tag, dtype=np.uint8))
                    out_T.append(ts)
                    v_base += len(qs)
                continue

            qs = Q.reshape(-1, 3)
            ns = np.where(np.linalg.norm(N[T[sub_t]], axis=2, keepdims=True) > 0.1,
                          N[T[sub_t]], fn[sub_t][:, None]).reshape(-1, 3)
            # Box-mapped UVs in metres for CARBON/PAINT procedural grain
            u_box = np.stack([qs[:, 0] + qs[:, 2] * 0.4, qs[:, 1] + qs[:, 2] * 0.6], axis=-1)
            ts = np.arange(len(qs), dtype=np.int64).reshape(-1, 3) + v_base
            out_P.append(qs)
            out_N.append(ns)
            out_UV.append((None, u_box))
            out_M.append(np.full(len(qs), m_tag, dtype=np.uint8))
            out_T.append(ts)
            v_base += len(qs)

        return out_P, out_N, out_UV, out_M, out_T

    cab_raw = emit_submesh(np.where(cab_tri)[0], is_wheel=False)
    wh_raw = emit_submesh(np.where(wheel_tri)[0], is_wheel=True) if not use_proc_wheel else None

    # 4. Inject beveled live DIALS(20), center MAP(21), MIRROR(24), WING(25), and classic GTO wheel
    ck_extras = SharedCkMesh()
    ax_rot = np.array([0.0, -np.sin(phi), np.cos(phi)], dtype=np.float64)
    # Helper: snap panel forward onto frontmost visible cabin surface along eye ray so it never hides inside cluster glass/bezel
    cab_V = P
    cab_T_check = T[cab_tri]
    def _pull_clear(pos, width, height, min_z_cap=None):
        to_e = eye - pos
        dist_e = np.linalg.norm(to_e)
        if dist_e < 0.20 or not len(cab_T_check):
            return pos
        u_e = to_e / dist_e
        up = np.array([0.0, 1.0, 0.0])
        ax_u = np.cross(up, u_e)
        ax_u /= max(np.linalg.norm(ax_u), 1e-6)
        ax_v = np.cross(u_e, ax_u)
        offs = [np.zeros(3), ax_u * width * 0.28, -ax_u * width * 0.28, ax_v * height * 0.25, -ax_v * height * 0.25]
        v0 = cab_V[cab_T_check[:, 0]]
        e1 = cab_V[cab_T_check[:, 1]] - v0
        e2 = cab_V[cab_T_check[:, 2]] - v0
        best_adv = 0.0
        probe_dist = 0.14
        for off in offs:
            ro = pos + off + u_e * probe_dist
            rd = -u_e
            s = ro - v0
            q_b = np.cross(s, e1)
            h2 = np.cross(rd, e2)
            a2 = (e1 * h2).sum(1)
            ok2 = np.abs(a2) > 1e-7
            f2 = np.zeros_like(a2); f2[ok2] = 1.0 / a2[ok2]
            u_b = f2 * (s * h2).sum(1)
            v_b = f2 * (rd * q_b).sum(1)
            t_b = f2 * (e2 * q_b).sum(1)
            hits = ok2 & (u_b >= 0.0) & (v_b >= 0.0) & (u_b + v_b <= 1.0) & (t_b > 0.01) & (t_b < probe_dist + 0.02)
            if hits.any():
                # Frontmost hit along probe (smallest t_b -> closest to probe start -> most proud toward eye)
                adv = probe_dist - float(t_b[hits].min()) + 0.010
                if adv > best_adv:
                    best_adv = adv
        if best_adv > 0.0:
            new_p = pos + u_e * min(best_adv, 0.13)
            if min_z_cap is not None and new_p[2] > min_z_cap:
                new_p[2] = min_z_cap
            return new_p
        return pos

    # DIALS (20): find instrument cluster/screens area right behind wheel center
    scr_lbl = np.array([any(k in l.lower() for k in ("screen", "gauge", "dial", "cluster", "emiss", "speedo", "tach", "lcd", "navi", "infotain", "display", "hmi")) for l in lbl_arr])
    d_m = (~WH[T[:, 0]]) & (~GL[T[:, 0]]) & scr_lbl[L[T[:, 0]]] & (np.abs(tc[:, 0] - c0[0]) < 0.22) & (tc[:, 2] < c0[2] - 0.14) & (tc[:, 2] > c0[2] - 0.58) & (tc[:, 1] > c0[1] - 0.08) & (tc[:, 1] < c0[1] + 0.16)
    d_h = 0.098 if spec["proto"] else 0.106
    d_w = d_h * spec["g_aspect"]
    if slug == "pontiac-gto":
        d_h, d_w = 0.068, 0.068 * spec["g_aspect"]
        d_pos = np.array([c0[0], c0[1] + 0.048, c0[2] - 0.255])
    elif slug == "ktm-xbow-gtx":
        d_h, d_w = 0.070, 0.070 * spec["g_aspect"]
        d_pos = np.array([c0[0], 0.752, -0.585])
    elif slug == "apollo-evo":
        d_h, d_w = 0.064, 0.064 * spec["g_aspect"]
        d_pos = np.array([c0[0], 0.744, -0.665])
    elif d_m.sum() >= 6:
        dc = P[np.unique(T[d_m])]
        d_pos = np.array([c0[0], float(np.median(dc[:, 1])), float(dc[:, 2].max()) + 0.008])
    else:
        d_pos = np.array([c0[0], c0[1] + 0.025, c0[2] - 0.24])
    if slug == "rolls-royce-ghost":
        d_pos[1] += 0.024
    d_pos = _pull_clear(d_pos, d_w, d_h, min_z_cap=c0[2] - 0.11)
    d_to_eye = eye - d_pos
    d_to_eye[0] *= 0.25  # face largely driver along Z
    _add_beveled_panel(ck_extras, d_pos, d_to_eye, d_w, d_h, CK_DIALS, bezel_m=CK_GLOSS_BLK, bezel_pad=0.007, depth=0.012)

    # Center console MAP (21) navigation/telemetry screen
    if spec["map"]:
        m_w = 0.165 if spec["face"] == "bar" else 0.145
        m_h = m_w / 1.48
        m_m = (~WH[T[:, 0]]) & (~GL[T[:, 0]]) & scr_lbl[L[T[:, 0]]] & (np.abs(tc[:, 0]) < 0.15) & (tc[:, 2] < c0[2] - 0.08) & (tc[:, 2] > c0[2] - 0.62) & (tc[:, 1] > c0[1] - 0.22) & (tc[:, 1] < c0[1] + 0.18)
        if slug == "challenger-hellcat":
            m_w, m_h = 0.165, 0.105
            m_pos = np.array([0.015, 0.808, -0.465])
        elif slug == "amg-g63":
            m_w, m_h = 0.165, 0.108
            m_pos = np.array([-0.115, float(d_pos[1]), float(d_pos[2]) + 0.004])
        elif m_m.sum() >= 6:
            mc = P[np.unique(T[m_m])]
            m_pos = np.array([0.0, float(np.median(mc[:, 1])), float(mc[:, 2].max()) + 0.010])
        else:
            m_pos = np.array([0.0, float(np.clip(c0[1] - 0.015, ws_y0 - 0.12, ws_y0 + 0.04)), float(c0[2] - 0.26)])
        m_pos = _pull_clear(m_pos, m_w, m_h, min_z_cap=c0[2] - 0.08)
        m_to_eye = eye - m_pos
        _add_beveled_panel(ck_extras, m_pos, m_to_eye, m_w, m_h, CK_MAP, bezel_m=CK_GLOSS_BLK, bezel_pad=0.009, depth=0.012)

    # Interior center rearview MIRROR (24)
    mir_m = (~WH[T[:, 0]]) & (np.abs(tc[:, 0]) < 0.14) & (tc[:, 1] > ws_y0 + (ws_y1 - ws_y0) * 0.58) & (tc[:, 1] < ws_y1 + 0.05) & (tc[:, 2] > ws_z0) & (tc[:, 2] < eye_z - 0.15)
    if mir_m.any() and (GL[T[mir_m, 0]].any() or "mirror" in " ".join(lbl_arr[L[T[mir_m, 0]]]).lower()):
        mp = P[np.unique(T[mir_m])]
        mir_pos = np.array([0.0, float(np.clip(mp[:, 1].mean(), eye_y + 0.08, ws_y1 - 0.04)), float(mp[:, 2].max()) + 0.008])
    else:
        mir_pos = np.array([0.0, float(min(ws_y1 - 0.055, eye_y + 0.21)), float((ws_z0 + ws_z1) * 0.5 + 0.06)])
    _add_beveled_panel(ck_extras, mir_pos, eye - mir_pos, 0.148, 0.042, CK_MIRROR, bezel_m=CK_MATTE_BLK, bezel_pad=0.006, depth=0.010, flip_u=True)

    # Driver-side WING (25) exterior mirror
    rhd = c0[0] > 0.10
    side_s = 1.0 if rhd else -1.0
    wm_m = (~WH[T[:, 0]]) & (tc[:, 0] * side_s > body_hw * 0.88) & (tc[:, 1] > eye_y - 0.34) & (tc[:, 1] < eye_y + 0.10) & (tc[:, 2] > c0[2] - 0.60) & (tc[:, 2] < c0[2] + 0.15)
    if wm_m.any():
        wp = P[np.unique(T[wm_m])]
        w_pos = np.array([float(wp[:, 0].mean()), float(wp[:, 1].mean()), float(wp[:, 2].max()) + 0.005])
    else:
        w_pos = np.array([side_s * (body_hw + 0.05), float(c0[1] + 0.06), float(c0[2] - 0.22)])
    _add_beveled_panel(ck_extras, w_pos, eye - w_pos, 0.118, 0.068, CK_WING, bezel_m=CK_PAINT, bezel_pad=0.008, depth=0.014, flip_u=True)

    # Pontiac GTO upgraded 3-spoke walnut classic wheel if needed
    ck_proc_wheel = None
    if use_proc_wheel:
        ck_proc_wheel = SharedCkMesh()
        gto_col = make_classic_atlas(1965, 256, leather_rgb=(0.15, 0.15, 0.16))
        # Use small center crop from walnut swatch in atlas
        wk = atlas.add(gto_col[64:128, :128].astype(np.float32) / 255.0)
        ck_proc_wheel.add_classic_wheel(
            (0.0, 0.0, 0.0), 0.0, rim_r=rim_r, tube_r=0.009,
            rim_m=CK_GLOSS, spoke_m=CK_CHROME, hub_m=CK_CHROME,
            rim_uv=(0.05, 0.05, 0.95, 0.95), spoke_uv=(0.05, 0.05, 0.95, 0.95),
            spoke_angles=(18.0, 162.0, -90.0), spoke_w=(0.030, 0.022),
            wire_spokes=False, horn_ring=True, emblem_m=CK_RED_EMBLEM,
        )

    # Pack atlas once all crops are registered
    sheet, at = atlas.pack()
    H_s, W_s = sheet.shape[:2]

    def finalize_raw(raw_tuple):
        p_l, n_l, uv_l, m_l, t_l = raw_tuple
        if not len(p_l):
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 2)), np.zeros(0, np.uint8), np.zeros((0, 3), np.int64)
        uvs = []
        for k_tile, u_loc in uv_l:
            if k_tile is None:
                uvs.append(u_loc)
            else:
                th, tw = atlas.items[k_tile].shape[:2]
                ax, ay = at[k_tile]
                u_s = (ax + np.clip(u_loc[:, 0], 0.0, 1.0) * (tw - 1) + 0.5) / W_s
                v_s = (ay + np.clip(u_loc[:, 1], 0.0, 1.0) * (th - 1) + 0.5) / H_s
                uvs.append(np.stack([u_s, v_s], axis=-1))
        return (np.concatenate(p_l), np.concatenate(n_l), np.concatenate(uvs),
                np.concatenate(m_l), np.concatenate(t_l))

    c_P, c_N, c_UV, c_M, c_T = finalize_raw(cab_raw)
    # Weld extras (DIALS, MAP, MIRROR, WING) into cabin mesh
    e_P = np.concatenate(ck_extras.P)
    e_N = np.concatenate(ck_extras.N)
    e_UV = np.concatenate(ck_extras.UV)
    e_M = np.concatenate(ck_extras.M)
    e_T = np.concatenate(ck_extras.T) + len(c_P)
    c_P = np.concatenate([c_P, e_P]) if len(c_P) else e_P
    c_N = np.concatenate([c_N, e_N]) if len(c_N) else e_N
    c_UV = np.concatenate([c_UV, e_UV]) if len(c_UV) else e_UV
    c_M = np.concatenate([c_M, e_M]) if len(c_M) else e_M
    c_T = np.concatenate([c_T, e_T]) if len(c_T) else e_T
    c_P, c_N, c_UV, c_M, c_T = _weld_distant_mesh(c_P, c_N, c_UV, c_M, c_T, eye)

    # Finalize rotating steering wheel centered at (0,0,0) rotated by -phi about X!
    if use_proc_wheel:
        w_P = np.concatenate(ck_proc_wheel.P)
        w_N = np.concatenate(ck_proc_wheel.N)
        wh_at_x, wh_at_y = at[wk]
        wh_h, wh_w = atlas.items[wk].shape[:2]
        w_uv0 = np.concatenate(ck_proc_wheel.UV)
        w_UV = np.stack([(wh_at_x + w_uv0[:, 0] * (wh_w - 1) + 0.5) / W_s,
                         (wh_at_y + w_uv0[:, 1] * (wh_h - 1) + 0.5) / H_s], axis=-1)
        w_M = np.concatenate(ck_proc_wheel.M)
        w_T = np.concatenate(ck_proc_wheel.T)
    else:
        w_P, w_N, w_UV, w_M, w_T = finalize_raw(wh_raw)
        R_un = rot_matrix(rx=-phi)
        w_P = (w_P - c0) @ R_un.T
        w_N = w_N @ R_un.T

    # 5. Finalize transparent glass submesh (front windscreen SCREEN=26 + SIDE=27)
    g_tris_idx = np.where(glass_tri)[0]
    if len(g_tris_idx):
        g_Q = P[T[g_tris_idx]].reshape(-1, 3)
        g_N = fn[g_tris_idx][:, None].repeat(3, axis=1).reshape(-1, 3)
        g_T = np.arange(len(g_Q), dtype=np.int64).reshape(-1, 3)
        gc = tc[g_tris_idx]
        gfn = fn[g_tris_idx]
        is_front = (gc[:, 2] < eye_z - 0.05) & (np.abs(gc[:, 0]) < body_hw * 0.72) & (np.abs(gfn[:, 2]) > 0.22)
        g_M = np.where(np.repeat(is_front, 3), CK_SCREEN, CK_SIDE).astype(np.uint8)
        is_f_v = np.repeat(is_front, 3)
        # Keep UVs comfortably inside [0.06, 0.94] so side glass never clamps to 0.0/1.0 opaque ceramic frit
        u_ws = np.clip(0.06 + 0.88 * (g_Q[:, 0] + body_hw * 0.65) / max(body_hw * 1.30, 0.2), 0.06, 0.94)
        u_sd = np.clip(0.10 + 0.80 * (g_Q[:, 2] - ws_z0) / max(1.65, 0.5), 0.10, 0.90)
        u_g = np.where(is_f_v, u_ws, u_sd)
        v_g = np.clip(0.06 + 0.88 * (g_Q[:, 1] - ws_y0) / max(ws_y1 - ws_y0, 0.15), 0.06, 0.94)
        g_UV = np.stack([u_g, v_g], axis=-1)
    else:
        g_P = np.array([
            [-0.55, ws_y0, ws_z0], [0.55, ws_y0, ws_z0],
            [0.50, ws_y1, ws_z1], [-0.50, ws_y1, ws_z1],
        ])
        g_N = np.tile([0.0, 0.5, 0.86], (4, 1))
        g_T = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)
        g_M = np.full(4, CK_SCREEN, dtype=np.uint8)
        g_UV = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
        g_Q = g_P

    if len(g_tris_idx):
        g_P = g_Q

    # Pack CKP4 binary & lossless/q88 webp atlas
    out = struct.pack(">I", 0x434B5034) + struct.pack("<4f", float(c0[0]), float(c0[1]), float(c0[2]), float(phi))
    out += _pack_raw_ck_submesh(c_P, c_N, c_UV, c_M, c_T)
    out += _pack_raw_ck_submesh(w_P, w_N, w_UV, w_M, w_T)
    out += _pack_raw_ck_submesh(g_P, g_N, g_UV, g_M, g_T)

    os.makedirs(outdir, exist_ok=True)
    bin_path = os.path.join(outdir, f"{slug}-cockpit.bin")
    webp_path = os.path.join(outdir, f"{slug}-cockpit.webp")
    with open(bin_path, "wb") as f:
        f.write(gzip.compress(out, 9, mtime=0))
    Image.fromarray(np.round(sheet * 255.0).astype(np.uint8)).save(webp_path, quality=88, method=6)

    meta = {
        "id": cfg["id"],
        "slug": slug,
        "rhd": bool(rhd),
        "wheel": [round(float(x), 4) for x in c0],
        "phi": round(float(phi), 4),
        "rim": round(float(rim_r), 3),
        "grip": round(float(grip_s), 3),
        "eye": [round(float(x), 3) for x in eye],
        "screen": [round(ws_y0, 3), round(ws_z0, 3), round(max(0.18, ws_y1 - ws_y0), 3), round(max(0.10, ws_z1 - ws_z0), 3)],
        "nose": round(body_nose, 2),
        "roof": round(body_h, 2),
        "tris": [int(len(c_T)), int(len(w_T)), int(len(g_T))],
        "bin_kb": os.path.getsize(bin_path) // 1024,
        "webp_kb": os.path.getsize(webp_path) // 1024,
    }
    print(f"[{meta['id']:2d}] {slug:22s} {'RHD' if meta['rhd'] else 'LHD'} eye={meta['eye']} c={meta['wheel']} phi={meta['phi']:+.3f} tris={meta['tris']} ({meta['bin_kb']}KB + {meta['webp_kb']}KB)", flush=True)
    return meta


if __name__ == "__main__":
    targets = sys.argv[1:] or list(cz.ZIP_CARS)
    outdir = os.path.join(ROOT, "models")
    results = []
    for slug in targets:
        results.append(build_zip_cockpit(slug, cz.ZIP_CARS[slug], outdir))
    if not sys.argv[1:]:
        meta_path = os.path.join(ROOT, "tools", "previews", "zip_cockpits_meta.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        print("Wrote", meta_path)

"""Batch converter for the 22 vehicle archives in cars/*.zip.

Converts each convertible model from cars/*.zip into models/<slug>.car,
models/<slug>-lite.car, and tools/previews/<slug>.png, reusing tools/meshio_car.py,
tools/convert-car.py (reduce_to, pack), and tools/preview_car.py.

Key visual fidelity stages:
- Samples UV textures (including alpha cutouts) and FBX material colors onto vertices.
- Drops transparent alpha-cutout triangles (decals/badges/grille quads) and opaque
  outer lamp-cover lenses that would hide internal reflectors in the game shader.
- Per-vertex classifies multi-material lamp housings (HEADLAMP/CHROME/GLOSS_BLACK/
  TAIL/RED_LENS/AMBER/CREAM), exterior trim/badges (CHROME/METAL/GLOSS_BLACK/MATTE_BLACK),
  wheel meshes (TYRE/RIM/CALIPER/GLOSS_BLACK), and cabin interiors (TRIM_BLACK/
  TRIM_GREY/TRIM_TAN/TRIM_NAVY/CHROME rather than glossy exterior carbon weave).
- Preserves exterior paint/lamp/chrome detail with weighted decimation budgets and
  recomputes crease-aware smooth normals across welded seams for clean reflections.
"""
import importlib.util
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import meshio_car
import preview_car

_spec = importlib.util.spec_from_file_location("convert_car", os.path.join(os.path.dirname(__file__), "convert-car.py"))
_cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cc)

PAINT = _cc.PAINT
GLASS = _cc.GLASS
GLOSS_BLACK = _cc.GLOSS_BLACK
MATTE_BLACK = _cc.MATTE_BLACK
METAL = _cc.METAL
CHROME = _cc.CHROME
TYRE = _cc.TYRE
RED_LENS = _cc.RED_LENS
TAIL = _cc.TAIL
BRAKE = _cc.BRAKE
HEADLAMP = _cc.HEADLAMP
CREAM = _cc.CREAM
BLUE = _cc.BLUE
AMBER = _cc.AMBER
INTERIOR = _cc.INTERIOR
RIM = _cc.RIM
CALIPER = _cc.CALIPER
DISC = _cc.DISC
TRIM_GREY = _cc.TRIM_GREY
TRIM_BLACK = _cc.TRIM_BLACK
TRIM_TAN = _cc.TRIM_TAN
TRIM_NAVY = _cc.TRIM_NAVY
DROP = _cc.DROP
reduce_to = _cc.reduce_to
pack = _cc.pack


class _ZipCoarse:
    """Protect exterior paint, chrome, glass, and lamps from over-welding while
    coarsening hidden underbody and interior trim meshes."""
    @staticmethod
    def get_scale(tags, P, N):
        m = np.ones(len(tags))
        m[np.isin(tags, (PAINT, CHROME, HEADLAMP, TAIL, RED_LENS, AMBER, BRAKE))] = 0.25
        m[np.isin(tags, (GLASS, RIM, CALIPER, DISC))] = 0.70
        m[np.isin(tags, (GLOSS_BLACK, MATTE_BLACK, METAL))] = 1.60
        m[tags == TYRE] = 2.6
        m[np.isin(tags, (INTERIOR, BLUE, CREAM, TRIM_GREY, TRIM_BLACK, TRIM_TAN, TRIM_NAVY))] = 5.0
        if N is not None:
            m[(P[:, 1] < 0.35) & (N[:, 1] < -0.4)] = 6.0
        return m


_cc.COARSE = _ZipCoarse


def _fast_weld(P, N, T, tags, cell, nbins=3):
    """Grid weld splitting by material and quantized normal."""
    key_n = np.round((N + 1) * (nbins / 2.0)).astype(np.int64) if N is not None else np.zeros((len(P), 3), np.int64)
    q = np.floor(P / (cell * _cc.COARSE.get_scale(tags, P, N))[:, None]).astype(np.int64)
    q -= q.min(0)
    key = np.ascontiguousarray(np.stack([q[:, 0], q[:, 1], q[:, 2], key_n[:, 0], key_n[:, 1], key_n[:, 2], tags], 1))
    _, inv = np.unique(key.view(np.dtype((np.void, key.dtype.itemsize * key.shape[1]))).ravel(), return_inverse=True)
    n = int(inv.max()) + 1
    cnt = np.bincount(inv, minlength=n).astype(float)[:, None]
    NP = np.zeros((n, 3)); np.add.at(NP, inv, P); NP /= cnt
    NN = np.zeros((n, 3)); np.add.at(NN, inv, N if N is not None else 0)
    NT = np.zeros(n, np.int64); NT[inv] = tags
    T2 = inv[T]
    ok = (T2[:, 0] != T2[:, 1]) & (T2[:, 1] != T2[:, 2]) & (T2[:, 0] != T2[:, 2])
    T2 = T2[ok]
    s = np.ascontiguousarray(np.sort(T2, 1))
    _, first = np.unique(s.view(np.dtype((np.void, s.dtype.itemsize * s.shape[1]))).ravel(), return_index=True)
    T2 = T2[np.sort(first)]
    used = np.unique(T2)
    remap = np.full(n, -1); remap[used] = np.arange(len(used))
    NP, NN, NT = NP[used], NN[used], NT[used]
    if N is None or not np.any(NN):
        NN = _cc.face_normals(NP, remap[T2])
    NN /= np.maximum(np.linalg.norm(NN, axis=1, keepdims=True), 1e-9)
    return NP, NN, remap[T2], NT


_cc.weld = _fast_weld


def smooth_body_normals(P, N, T, tags, cos_thresh=0.72):
    """Compute crease-aware area-weighted smooth normals on exterior glossy surfaces
    (PAINT, CHROME, GLASS, RIM) and heal any folded normals from welding."""
    smooth_mask = np.isin(tags, (PAINT, CHROME, GLASS, RIM))
    if not smooth_mask.any() or not len(T):
        return N
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    fa = np.cross(b - a, c - a)
    fl = np.linalg.norm(fa, axis=1, keepdims=True)
    fn = fa / np.maximum(fl, 1e-12)

    # First ensure every triangle corner's reference normal isn't opposite its own face
    N = N.copy()
    acc = np.zeros_like(N)
    w_tri_ok = (fl[:, 0] > 1e-11)
    for k in range(3):
        vi = T[:, k]
        aligned = w_tri_ok & ((fn * N[vi]).sum(1) > -0.15)
        np.add.at(acc, vi[aligned], fa[aligned])

    acc_l = np.linalg.norm(acc, axis=1, keepdims=True)
    has_acc = (acc_l[:, 0] > 1e-12) & smooth_mask
    N[has_acc] = acc[has_acc] / acc_l[has_acc]

    # Blend across UV/submesh seam splits at the same 3D coordinate within crease angle
    sv = np.where(smooth_mask)[0]
    q = np.floor(P[sv] / 0.0008).astype(np.int64)
    q -= q.min(0)
    q_key = np.ascontiguousarray(np.stack([q[:, 0], q[:, 1], q[:, 2], tags[sv]], 1))
    _, grp = np.unique(q_key.view(np.dtype((np.void, q_key.dtype.itemsize * 4))).ravel(), return_inverse=True)
    order = np.argsort(grp)
    g_sorted = grp[order]
    splits = np.flatnonzero(np.diff(g_sorted)) + 1
    starts = np.concatenate([[0], splits])
    ends = np.concatenate([splits, [len(g_sorted)]])
    N_out = N.copy()
    for s0, e0 in zip(starts, ends):
        if e0 - s0 <= 1:
            continue
        ids = sv[order[s0:e0]]
        nv = N[ids]
        dots = nv @ nv.T
        mask = dots >= cos_thresh
        avg = mask @ nv
        al = np.linalg.norm(avg, axis=1, keepdims=True)
        ok = al[:, 0] > 1e-9
        N_out[ids[ok]] = avg[ok] / al[ok]
    return N_out


def _compact(P, N, T, tags):
    used = np.unique(T)
    remap = np.full(len(P), -1)
    remap[used] = np.arange(len(used))
    return P[used], N[used], remap[T], tags[used]


def _drop_alpha_cutout(p, info, action):
    """Drop triangles that are transparent cutouts in trim/badge/grille alpha textures.
    Never prune PAINT/TYRE/RIM/lamp meshes (which often store specular/metallic in alpha)."""
    if len(p["tri"]) == 0 or p.get("rgba") is None:
        return p
    if isinstance(action, int) and action not in (MATTE_BLACK, GLOSS_BLACK, CHROME, METAL, GLASS):
        return p
    if action in ("trim", "wheel", "lamp", "lamp_solid"):
        return p
    rgba = p["rgba"]
    a_v = rgba[:, 3]
    if a_v.min() >= 0.45:
        return p
    # Windows use GLASS blending; never punch holes in mMAT_Glass_013 (blackout borders handled as GLOSS_BLACK)
    if action == GLASS or action == "m3_glass":
        return p
    T = p["tri"]
    tri_a = a_v[T].max(axis=1)
    if p.get("uv") is not None and p.get("img") and p["img"] in info.get("img_arr", {}):
        arr = info["img_arr"][p["img"]]
        h, w = arr.shape[:2]
        uv_mid = p["uv"][T].mean(axis=1)
        ix = np.clip(np.round(np.mod(uv_mid[:, 0], 1.0) * (w - 1)), 0, w - 1).astype(int)
        iy = np.clip(np.round(np.mod(uv_mid[:, 1], 1.0) * (h - 1)), 0, h - 1).astype(int)
        tri_a = np.maximum(tri_a, arr[iy, ix, 3])
    keep = tri_a >= 0.35
    if keep.all():
        return p
    T2 = T[keep]
    if len(T2) == 0:
        return None
    used = np.unique(T2)
    remap = np.full(len(p["pos"]), -1)
    remap[used] = np.arange(len(used))
    out = dict(p, pos=p["pos"][used], tri=remap[T2], rgba=rgba[used],
               nrm=p["nrm"][used] if p["nrm"] is not None else None,
               uv=p["uv"][used] if p.get("uv") is not None else None)
    return out


def classify_lamp(rgba, z_pos):
    """Per-vertex lamp classification from sRGB diffuse texture + front/rear Z."""
    r, g, b = rgba[:, 0], rgba[:, 1], rgba[:, 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    front = z_pos < 0
    out = np.full(len(r), GLOSS_BLACK)
    # Neutral bright regions -> DRL / reverse / chrome reflector bowl
    neu = (lum >= 0.20) & (sat < 0.28)
    out[neu & front] = CHROME
    out[neu & front & (lum >= 0.56)] = HEADLAMP
    out[neu & ~front] = CHROME
    out[neu & ~front & (lum >= 0.62)] = CREAM
    # Amber turn signals
    amber = (sat > 0.34) & (r > 0.35) & (g > r * 0.22) & (g < r * 0.85) & (b < g * 0.60)
    out[amber] = AMBER
    # Red tail/marker optics
    red = (sat > 0.30) & (r > g * 1.65) & (r > b * 1.65) & (r > 0.16)
    out[red & front] = RED_LENS
    out[red & ~front] = RED_LENS
    out[red & ~front & (r >= 0.44)] = TAIL
    return out


def classify_ext_trim(rgba):
    """Classify exterior trim/grille/badge/textured parts from diffuse sRGB."""
    r, g, b = rgba[:, 0], rgba[:, 1], rgba[:, 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    out = np.full(len(r), MATTE_BLACK)
    out[lum >= 0.11] = GLOSS_BLACK
    out[(lum >= 0.24) & (sat < 0.26)] = METAL
    out[(lum >= 0.58) & (sat < 0.22)] = CHROME
    red = (sat > 0.36) & (r > g * 1.8) & (r > b * 1.8) & (r > 0.20)
    amber = (sat > 0.36) & (r > 0.36) & (g > r * 0.28) & (g < r * 0.82) & (b < g * 0.58)
    blue = (sat > 0.36) & (b > r * 1.45) & (b > 0.18)
    out[red] = RED_LENS
    out[amber] = AMBER
    out[blue] = BLUE
    return out


def classify_interior_trim(rgba):
    """Classify cabin upholstery/dash/stitching into matte interior tags (NOT carbon)."""
    r, g, b = rgba[:, 0], rgba[:, 1], rgba[:, 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    out = np.full(len(r), TRIM_BLACK)
    out[lum >= 0.15] = TRIM_GREY
    warm = (sat > 0.16) & (r > b * 1.20) & (lum >= 0.14)
    out[warm] = TRIM_TAN
    out[(lum >= 0.42) & (sat < 0.16)] = METAL
    out[(lum >= 0.68) & (sat < 0.14)] = CHROME
    out[(sat > 0.42) & (r > g * 2.0) & (r > b * 2.0) & (r > 0.22)] = RED_LENS
    out[(sat > 0.34) & (b > r * 1.35) & (b > 0.12)] = TRIM_NAVY
    return out


def classify_wheel_rgba(rgba, rho, r_rim):
    """Split combined wheel mesh into TYRE, RIM, GLOSS_BLACK, and CALIPER."""
    r, g, b = rgba[:, 0], rgba[:, 1], rgba[:, 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    wtag = np.full(len(r), TYRE)
    # Strict inner spokes / hub area
    in_rim = rho <= r_rim * 0.94
    mid_band = (rho > r_rim * 0.94) & (rho <= r_rim * 1.07)
    wtag[in_rim] = RIM
    wtag[in_rim & (lum < 0.06)] = GLOSS_BLACK
    wtag[mid_band & (lum >= 0.15)] = RIM
    # Red centerlock nuts or brake accents
    red = (rho <= r_rim * 1.02) & (sat > 0.45) & (r > g * 1.9) & (r > 0.25)
    wtag[red] = CALIPER
    return wtag


# Actions:
#   int >= 0 : literal tag
#   -1 / "wheel" : road wheel split via rho + texture rgba
#   "lamp"   : per-vertex lamp classification (HEADLAMP/CHROME/GLOSS_BLACK/TAIL/RED_LENS/AMBER/CREAM)
#   "ext"    : per-vertex exterior trim classification (CHROME/METAL/GLOSS_BLACK/MATTE_BLACK/RED_LENS)
#   "trim"   : per-vertex cabin interior classification (TRIM_BLACK/TRIM_GREY/TRIM_TAN/TRIM_NAVY/METAL)
#   None     : drop part
ZIP_CARS = {
    "pontiac-gto": {
        "id": 15,
        "zip": "1965-pontiac-gto.zip",
        "wheelbase": 2.921,
        "front": "+z",
        "rim": 0.57,
        "budget": (150000, 12000),
        "rules": [
            (r"^tire\|", TYRE),
            (r"^rims\|", RIM),
            (r"^disk\|", DISC),
            (r"^Caliper\|", CALIPER),
            (r"^phong16\|", MATTE_BLACK),
            (r"^CarPaint\|", PAINT),
            (r"^chrome\|", CHROME),
            (r"^windows\|", GLASS),
            (r"^red_glass\|", TAIL),
            # GTO has no separate inner bulb behind glass_light; glass_light IS the headlamp lens
            (r"^glass_light\|", "lamp_solid"),
            (r"^REF\|", None),
            (r"^Badges\|", CHROME),
            (r"^plate\|", CREAM),
            (r"^grille\|", "ext"),
            (r"^plastic\|", MATTE_BLACK),
            (r"^chassis\|", "ext"),
            (r"^Internal\|", "trim"),
            (r"^mirror\|", CHROME),
        ],
    },
    "charger-f9": {
        "id": 16,
        "zip": "1968-dodge-charger-mid-engine-hellacious-f9.zip",
        "wheelbase": 2.972,
        "front": "+z",
        "rim": 0.70,
        "budget": (185000, 16000),
        "rules": [
            (r"CalliperBadge", CHROME),
            (r"Callipers|CalliperGloss|^phong1\|", CALIPER),
            (r"_Wheel1A", "wheel"),
            (r"Paint_Material", PAINT),
            (r"ManufacturerPlate", CREAM),
            (r"Badge_Geo|BadgeA_Material", "ext"),
            (r"red_glass", TAIL),
            (r"Window.*Material", GLASS),
            (r"LightA_Material", "lamp"),
            (r"SeatBelt", TRIM_BLACK),
            (r"Coloured_Material|Base_Material|Grille", "ext"),
            (r"EngineA_Material", METAL),  # Mid-engine exposed under rear deck
            (r"Interior", "trim"),
        ],
    },
    "delorean-bttf": {
        "id": 17,
        "zip": "1985-delorean-dmc-12-time-machine-bttf.zip",
        "wheelbase": 2.413,
        "front": "+z",
        "rim": 0.65,
        "budget": (210000, 16000),
        "rules": [
            (r"^map2:.*(Grille|Interior)", None),
            (r"map2:.*LightEmissive", "lamp"),
            (r"_Callipers", CALIPER),
            (r"_Wheel1A", "wheel"),
            (r"Time:.*Paint_Material", PAINT),
            (r"^paint_2\|", METAL),
            (r"ManufacturerPlate", CREAM),
            (r"Badge", "ext"),
            (r"red_glas", TAIL),
            (r"orange_glass", AMBER),
            (r"light_glass", None),
            (r"Window.*Material", GLASS),
            (r"Time:.*LightA_Material", "lamp"),
            (r"SeatBelt", TRIM_BLACK),
            (r"Coloured_Material|Base_Material|Grille", "ext"),
            (r"EngineA_Material", "ext"),  # BTTF rear flux bands/pipes
            (r"Interior|Textured", "trim"),
        ],
    },
    "supra-bomex": {
        "id": 18,
        "zip": "1994-toyota-supra-mk-iv-bomex-fast-furious.zip",
        "wheelbase": 2.550,
        "front": "+z",
        "rim": 0.72,
        "budget": (190000, 16000),
        "rules": [
            (r"UnderLighting", None),
            (r"EngineA_Material", None),  # Hidden under closed hood
            (r"CalliperBadge", CHROME),
            (r"Calliper", CALIPER),
            (r"_Wheel1A", "wheel"),
            (r"PaintA_Material", PAINT),
            (r"ManufacturerPlate", CREAM),
            (r"Badge", "ext"),
            (r"red_glass", TAIL),
            (r"orange_glass", AMBER),
            (r"light_glass", None),
            (r"Window.*Material", GLASS),
            (r"LightA_Material", "lamp"),
            (r"SeatBelt", TRIM_BLACK),
            (r"TexturedA", "supra_tex"),
            (r"Coloured_Material|Base_Material|Grille", "ext"),
            (r"Interior", "trim"),
        ],
    },
    "skyline-r33-lm": {
        "id": 19,
        "zip": "1995-nissan-skyline-gt-r-skyline-r33-lm.zip",
        "wheelbase": 2.720,
        "front": "+z",
        "rim": 0.72,
        "budget": (150000, 14000),
        "rules": [
            (r"mm_tyre", TYRE),
            (r"mm_wheel", RIM),
            (r"mm_rotor", DISC),
            (r"BRAKE_CALIPER", CALIPER),
            (r"^carpiaint\|", PAINT),
            (r"mm_ext1", CHROME),
            (r"mm_windows|glass_surr", GLASS),
            (r"^glow\|", TAIL),
            (r"mm_lights", "lamp"),
            (r"mm_badges", "ext"),
            (r"carbon", GLOSS_BLACK),
            (r"mm_chassis|mm_misc", "ext"),
            (r"^int1\||^mat0|^sw\||mm_cab1", "trim"),
        ],
    },
    "bmw-m3-gtr": {
        "id": 20,
        "zip": "2005-bmw-m3-gtr-need-for-speed-most-wanted.zip",
        "wheelbase": 2.725,
        "front": "+z",
        "rim": 0.73,
        "budget": (150000, 14000),
        "rules": [
            (r"^tire\|", TYRE),
            (r"mMAT_Tire_Brake.*\|.*SM_Hub", RIM),
            (r"mMAT_Tire_Brake.*\|.*SM_Brake", CALIPER),
            (r"mMAT_Details_Disk", DISC),
            (r"mMAT_Carpaint_Blue", PAINT),
            (r"mMAT_Carbon", GLOSS_BLACK),  # Carbon wing / louvers
            (r"mMAT_Glass.*SM_FrontKit", None),  # Outer headlight cover hides bulbs
            (r"mMAT_Glass", "m3_glass"),
            (r"^red_glass\|", TAIL),
            (r"mMAT_Lights", "lamp"),
            (r"mMAT_Details_INT", "trim"),
            (r"mMAT_Details_EXT|mMAT_Details_Grid|mMAT_Details_MAT|mMAT_Details_Chassis", "ext"),
        ],
    },
    "bentley-continental-gt": {
        "id": 21,
        "zip": "2013-bentley-continental-gt-speed.zip",
        "wheelbase": 2.746,
        "front": "+z",
        "rim": 0.74,
        "budget": (150000, 14000),
        "rules": [
            (r"mm_tyre", TYRE),
            (r"mm_wheel", RIM),
            (r"mm_rotor", DISC),
            (r"BRAKE_CALIPER", CALIPER),
            (r"mm_ext1", PAINT),
            (r"mm_windows|glass_surr", GLASS),
            (r"^glaass_light\|", None),
            (r"^red_glaass\||^emissive\|", TAIL),
            (r"LOD_A_(DOOR|MIRROR)_.*mm_lights", CHROME),
            (r"mm_lights", "lamp"),
            (r"mm_badges", "ext"),
            (r"mm_chassis|mm_misc", "ext"),
            (r"^int:|mm_cab1", "trim"),
        ],
    },
    "challenger-hellcat": {
        "id": 22,
        "zip": "2015-dodge-challenger-srt-hellcat-lbworks.zip",
        "wheelbase": 2.946,
        "front": "+z",
        "rim": 0.73,
        "budget": (170000, 16000),
        "rules": [
            (r"EngineA_Material", None),
            (r"CalliperBadge", CHROME),
            (r"Calliper", CALIPER),
            (r"_Wheel_2Combined|_Wheel1A", "wheel"),
            (r"Paint_Material", PAINT),
            (r"ManufacturerPlate", CREAM),
            (r"Badge", "ext"),
            (r"red_glass", TAIL),
            (r"orange_glass", AMBER),
            (r"Glass_Light", None),
            (r"Window.*Material", GLASS),
            (r"LightA_Material", "lamp"),
            (r"SeatBelt", TRIM_BLACK),
            (r"Coloured_Material|Base_Material|Grille", "ext"),
            (r"Interior", "trim"),
        ],
    },
    "mazda-rx7-tcp": {
        "id": 23,
        "zip": "2019-tcp-magic-g-face-type-tt-mazda-rx-7-ver3.zip",
        "wheelbase": 2.426,
        "front": "+z",
        "rim": 0.73,
        "budget": (185000, 16000),
        "rules": [
            (r"EngineA_Material", None),
            (r"TireBlur", TYRE),
            (r"3DWheel3A", RIM),
            (r"BrakeDisc", DISC),
            (r"CalliperBadge", CHROME),
            (r"Callipers|Calip_Col", CALIPER),
            (r"PaintTNR", PAINT),
            (r"ManufacturerPlate", CREAM),
            (r"BadgeG", "ext"),
            (r"red_glass", TAIL),
            (r"orange_glass", AMBER),
            (r"light_glass", None),
            (r"glass_surr|Window.*Material", GLASS),
            (r"LightG_Material", "lamp"),
            (r"Carbon1", INTERIOR),
            (r"SeatBelt", TRIM_BLACK),
            (r"Coloured_Material|Base_Material|Grille", "ext"),
            (r"Interior", "trim"),
        ],
    },
    "ktm-xbow-gtx": {
        "id": 24,
        "zip": "2020-ktm-x-bow-gtx.zip",
        "wheelbase": 2.850,
        "front": "+z",
        "rim": 0.74,
        "budget": (190000, 16000),
        "rules": [
            (r"KTM:phong1\|", CALIPER),
            (r"^phong3\|", "trim"),
            (r"_Wheel1A", "wheel"),
            (r"Paint_Material", PAINT),
            (r"Badge", "ext"),
            (r"red_glass", TAIL),
            (r"Window.*Material", GLASS),
            (r"LightA_Material", "lamp"),
            (r"Carbon", INTERIOR),
            (r"Coloured_Material|Base_Material|Grille", "ext"),
            (r"Interior", "trim"),
        ],
    },
    "amg-g63": {
        "id": 25,
        "zip": "2020-mercedes-benz-g-class-amg-g-63.zip",
        "wheelbase": 2.890,
        "front": "+z",
        "rim": 0.68,
        "budget": (210000, 18000),
        "rules": [
            (r"EngineA_Material", None),
            (r"Callipers|calip_C2", CALIPER),
            (r"_Wheel1A", "wheel"),
            (r"Paint_Material", PAINT),
            (r"ManufacturerPlate", CREAM),
            (r"Badge", "ext"),
            (r"red_glass", TAIL),
            (r"orange_glass", AMBER),
            (r"Window.*Material", GLASS),
            (r"LightA_Material", "lamp"),
            (r"Carbon1", INTERIOR),
            (r"SeatBelt", TRIM_BLACK),
            (r"Coloured_Material|Base_Material|Grille|Textured", "ext"),
            (r"Interior|^sw\|", "trim"),
        ],
    },
    "ford-bronco": {
        "id": 26,
        "zip": "2021-ford-bronco-2-door.zip",
        "wheelbase": 2.550,
        "front": "+z",
        "rim": 0.56,
        "budget": (180000, 16000),
        "wheel_parts": r"(Wheel_Stock|CameraTargets|Target_Wheel)",
        "rules": [
            (r"BR:Trunk_XSG1\|.*(Wheel_Stock|CameraTargets|Target_Wheel)", TYRE),
            (r"BR:BumperFront_XSG9\|.*(Wheel_Stock|CameraTargets|Target_Wheel)", RIM),
            (r"BR:Chassis_XZSG5\|.*(Wheel_Stock|CameraTargets|Target_Wheel)", TRIM_GREY),
            (r"BR:Trunk_XSG3\|.*(Wheel_Stock|CameraTargets|Target_Wheel)", GLOSS_BLACK),
            (r"BR:BrakeFL_XYSG1", DISC),
            (r"BR:Trunk_XSG1\|.*Trunk_XTrunk", TYRE),
            (r"Windows_XZWindows", GLASS),
            (r"BR:Headlights_XSG1\|", None),  # Outer lens hiding projector
            (r"BR:Headlights_XSG3\|", "lamp"),
            (r"BR:BumperRear_XSG5\|", "lamp"),
            (r"BR:BumperRear_XSG7\|", None),  # Outer lens hiding tail LEDs
            (r"Taillights_XTaillights", "lamp"),
            (r"BR:Chassis_XZSG1\|", PAINT),
            (r"BR:Mirrors_XSG1\|", CHROME),
            (r"BR:Doors_XSG1\|", "ext"),
            (r"BR:Interior_|BR:Seats_|SteeringWheel|Interior_XInterior", "trim"),
            (r"BR:BumperFront_XSG3\|.*(Roof|Fenders|Bumper|Grille|Doors|Trunk)", MATTE_BLACK),
            (r"BR:BumperFront_XSG[13579]|BR:Chassis_XZSG[3579]|BR:BumperRear_|BR:Roof_|BR:Doors_|BR:Trunk_|BR:Suspension", "ext"),
        ],
    },
    "apollo-evo": {
        "id": 27,
        "zip": "2022-apollo-project-evo.zip",
        "wheelbase": 2.700,
        "front": "+z",
        "rim": 0.74,
        "budget": (160000, 16000),
        "rules": [
            (r"steering_wheel", "trim"),
            (r"tires#wheel|wheel_.*tires", TYRE),
            (r"rims#wheel", RIM),
            (r"details#detach_anim_01.*(bone_wheel|tirebone)", RIM),
            (r"bone_anim_brake", TAIL),
            (r"phong1SG1", GLASS),
            (r"phong2SG1", INTERIOR),
            (r"phong3SG1", PAINT),
            (r"phong4SG1", TYRE),
            (r"phong5SG1", RIM),
            (r"phong6SG1", CALIPER),
            (r"phong7SG1", "trim"),
            (r"phong8SG1", CREAM),
            (r"phong9SG1|phong10SG1", "ext"),
        ],
    },
    "bentley-batur": {
        "id": 28,
        "zip": "2023-bentley-mulliner-batur.zip",
        "wheelbase": 2.851,
        "front": "+z",
        "rim": 0.74,
        "budget": (210000, 18000),
        "rules": [
            (r"CalliperBadge", CHROME),
            (r"Calliper|^phong[23]\|", CALIPER),
            (r"_Wheel1A", "wheel"),
            (r"Paint_Material", PAINT),
            (r"ManufacturerPlate", CREAM),
            (r"Badge", "ext"),
            (r"RED_GLASS|red_glass", TAIL),
            (r"Window.*Material", GLASS),
            (r"LightA_Material", "lamp"),
            (r"SeatBelt", TRIM_BLACK),
            (r"Coloured_Material|Base_Material|Grille", "ext"),
            (r"EngineA_Material", None),
            (r"Interior", "trim"),
        ],
    },
    "trans-am": {
        "id": 29,
        "zip": "2023-hammerhead-horizon-motorsport-trans-am.zip",
        "wheelbase": 2.743,
        "front": "+z",
        "rim": 0.68,
        "budget": (210000, 18000),
        "rules": [
            (r"Caliper_color|Calliper", CALIPER),
            (r"_Wheel1A", "wheel"),
            (r"PaintA_Material", PAINT),
            (r"ManufacturerPlate", CREAM),
            (r"Badge", "ext"),
            (r"red_glass", TAIL),
            (r"Light_Glass", None),
            (r"Window.*Material", GLASS),
            (r"LightA_Material", "lamp"),
            (r"Carbon1", INTERIOR),
            (r"Coloured_Material|Base_Material|Grille|Textured|Livery", "ext"),
            (r"EngineA_Material", None),
            (r"Interior", "trim"),
        ],
    },
    "aston-valour": {
        "id": 30,
        "zip": "2024-aston-martin-valour.zip",
        "wheelbase": 2.805,
        "front": "+z",
        "rim": 0.74,
        "budget": (200000, 18000),
        "rules": [
            (r"CalliperBadge", CHROME),
            (r"Calliper", CALIPER),
            (r"_Wheel1A", "wheel"),
            (r"Paint_Material", PAINT),
            (r"ManufacturerPlate", CREAM),
            (r"Badge", "ext"),
            (r"red_glass", TAIL),
            (r"Window.*Material", GLASS),
            (r"LightA_Material", "lamp"),
            (r"Carbon1", INTERIOR),
            (r"SeatBelt", TRIM_BLACK),
            (r"Coloured_Material|Base_Material|Grille|Textured", "ext"),
            (r"EngineA_Material", None),
            (r"Interior", "trim"),
        ],
    },
    "peugeot-9x8": {
        "id": 31,
        "zip": "2024-peugeot-9x8-hybrid-hypercar-lmh.zip",
        "wheelbase": 3.045,
        "front": "+z",
        "rim": 0.72,
        "budget": (150000, 14000),
        "rules": [
            (r"LOD_A_BONNETCAM|carbon\|.*_mm_ext|mm_chassis1\|.*LOD_A_(HOOD|BODY|BOOT)", None),
            (r"mm_tyre", TYRE),
            (r"mm_wheel", RIM),
            (r"mm_rotor", DISC),
            (r"BRAKE_CALIPER", CALIPER),
            (r"mm_ext1", PAINT),
            (r"^light_glass_R\|", TAIL),
            (r"^light_glass\|", None),
            (r"mm_windows", GLASS),
            (r"^Glass_Emiss\|", "lamp"),
            (r"^emiss\||mm_lights", "lamp"),
            (r"mm_badges", None),
            (r"carbon", INTERIOR),
            (r"mm_chassis|mm_misc", "ext"),
            (r"^int|^mt0|^mat0|^sw\|", "trim"),
        ],
    },
    "land-cruiser-300": {
        "id": 32,
        "zip": "2024-toyota-land-cruiser-lc300-vxr-409-tt.zip",
        "wheelbase": 2.850,
        "front": "+z",
        "rim": 0.60,
        "budget": (280000, 16000),
        "rules": [
            (r"^Buttons\|^Wood\|^Screens\|^Leather_Points\|^Leather_Handles\|^Fabric", None),  # Drop tiny buried cabin clutter to preserve Paint curves
            (r"^Wheel\|", "wheel"),
            (r"^CarPaint\|", PAINT),
            (r"^Light_glass\|", None),
            (r"^ClearGlass\|Rooftop", GLOSS_BLACK),
            # Fog lights & side mirror signals in ClearGlass -> HEADLAMP/AMBER; drop lamp covers
            (r"^ClearGlass\|polySurface(867|913)\b", HEADLAMP),
            (r"^ClearGlass\|polySurface(293|294)\b", None),
            (r"^ClearGlass\|polySurface(134|50)\b", AMBER),
            (r"^ClearGlass\|", GLASS),
            (r"^Chrome\|", CHROME),
            # Interior dome ceiling lights -> TRIM_GREY so they don't glow externally
            (r"^Front_Light\|polySurface92[5-9]\b|^Front_Light\|polySurface93[0-6]\b", TRIM_GREY),
            (r"^Front_Light\|", HEADLAMP),
            (r"^SpotLight\|", HEADLAMP),
            (r"^BackSpotLight\|", TAIL),
            (r"^RearMirror_Light\|", AMBER),
            (r"^Light_Red_Back", TAIL),
            (r"^Light_White_Back", CREAM),
            (r"^GlassRed\|", RED_LENS),
            (r"^BlackPlastic|^Rubber", MATTE_BLACK),
            (r"^Metal_Grey|^MetalBlack", METAL),
            (r"^White_Leather|^Black_Leather|^Leather_|^Fabric|^Buttons|^Screens|^Wood", "trim"),
        ],
    },
    "aston-valiant": {
        "id": 33,
        "zip": "2025-aston-martin-valiant.zip",
        "wheelbase": 2.805,
        "front": "+z",
        "rim": 0.74,
        "budget": (220000, 20000),
        "rules": [
            (r"EngineA_Material", None),
            (r"emiss:AstonMartin_Valiant_2025Interior", None),
            (r"emiss:AstonMartin_Valiant_2025LightEmissive", "lamp"),
            (r"CalliperBadge", CHROME),
            (r"Calliper", CALIPER),
            (r"_Wheel1A", "wheel"),
            (r"Paint_Material", PAINT),
            (r"ManufacturerPlate", CREAM),
            (r"Badge", "ext"),
            (r"red_glass|glass_light", None),  # Note red_glass/glass_light checked: LightA holds tail LEDs behind red_glass? Wait keep red_glass as TAIL if needed!
            (r"Window.*Material", GLASS),
            (r"LightA_Material", "lamp"),
            (r"Carbon1", INTERIOR),
            (r"swatch1", "ext"),
            (r"SeatBelt", TRIM_BLACK),
            (r"Coloured_Material|Base_Material|Grille|Textured", "ext"),
            (r"Interior|INT_Color|int_Color", "trim"),
        ],
    },
    "pagani-huayra-r-evo": {
        "id": 34,
        "zip": "2025-pagani-huayra-r-evo-roadster.zip",
        "wheelbase": 2.795,
        "front": "+z",
        "rim": 0.74,
        "budget": (220000, 20000),
        "rules": [
            (r"CalliperBadge", CHROME),
            (r"Calliper|^color\|", CALIPER),
            (r"_Wheel1A", "wheel"),
            (r"PaintA_Material", PAINT),
            (r"Badge", "ext"),
            (r"red_glass", TAIL),
            (r"light_glass|SpecularTint", None),
            (r"Window.*Material", GLASS),
            (r"LightA_Material", "lamp"),
            (r"Carbon1", INTERIOR),
            (r"Coloured_Material|Base_Material|Grille", "ext"),
            (r"EngineA_Material", METAL),  # Exposed Pagani V12 bay
            (r"Interior|int_color|Textured", "trim"),
        ],
    },
    "chevelle-recoil": {
        "id": 35,
        "zip": "ringbrothers-1966-chevrolet-chevelle-recoil.zip",
        "wheelbase": 2.921,
        "front": "+z",
        "rim": 0.70,
        "budget": (210000, 18000),
        "rules": [
            (r"EngineA_Material", None),
            (r"CalliperBa", CHROME),
            (r"Calliper", CALIPER),
            (r"_Wheel1A", "wheel"),
            (r"carPaint_Color|PaintA_Material", PAINT),
            (r"ManufacturerPlate", CREAM),
            (r"Badge", "ext"),
            (r"red_glass", TAIL),
            (r"orange_glass", AMBER),
            (r"light_glass", None),
            (r"glass_surr|WindowA_Material", GLASS),
            (r"LightA_Material|^emiss\|", "lamp"),
            (r"Carbon1", INTERIOR),
            (r"Coloured_Material|Base_Material|Grille|Livery", "ext"),
            (r"Interior", "trim"),
        ],
    },
    "rolls-royce-ghost": {
        "id": 36,
        "zip": "rolls-royce-ghost.zip",
        "wheelbase": 3.295,
        "front": "+z",
        "rim": 0.68,
        "budget": (250000, 24000),
        "rules": [
            # Drop steering wheel & engine; keep rrghost_wheel_c.003 (real multi-spoke RR rim!)
            (r"etk_engine|gavril_v8|rrghost_engine", None),
            (r"rrghost_wheel_c\.004", "trim"),
            # rrghost_wheel_c.003 will be translated onto FR tire (Object_4.002) and flagged as wheel RIM
            (r"etk_wheel_05a\|rrghost_wheel_c\.003", "ghost_rim_chrome"),
            (r"rrghost_main_b\|rrghost_wheel_c\.003", "ghost_rim_alloy"),
            # 4 road tires (Scene_-_Root)
            (r"^Scene_-_Root\|", "wheel"),
            # Brakes
            (r"amdb11_caliper", CALIPER),
            (r"amdb11_brake", DISC),
            (r"amdb11_misc_chrome", CHROME),
            # Paint & chrome exterior trim (hood, trunk, shoulder & door trim match PAINT to avoid seams)
            (r"^rrghost_paint\|", PAINT),
            (r"^rrghost_paint_b\|rrghost_(hood|trunk_b|body|door|fender)", PAINT),
            (r"^rrghost_paint_b\|", CHROME),
            # Drop outer taillight & headlight glass covers BEFORE matching taillight/headlight
            (r"rrghost_headlightglass|rrghost_taillightglass|rrghost_glass\|rrghost_(fender|seats_R)", None),
            # Lamps
            (r"rrghost_headlight$|rrghost_runninglight", HEADLAMP),
            (r"rrghost_taillight_b$|rrghost_taillight", TAIL),
            (r"rrghost_reverselight", CREAM),
            (r"rrghost_signal", AMBER),
            (r"rrghost_lights", "lamp_solid"),
            # True cabin windows ONLY; fix sunroof/dash/bumper glass
            (r"rrghost_glass\|rrghost_(sunroof|bumper_F|body|dash)", GLOSS_BLACK),
            (r"rrghost_glass", GLASS),
            # Trim, emblems & luxury leather/wood cabin
            (r"^mirror\|", CHROME),
            (r"rrghost_rolls_royce_logo|rrghost_rrlogo|rrghost_badges", CHROME),
            (r"rrghost_wood|rrghost_goodwood", TRIM_TAN),
            (r"rrghost_leatherlight|rrghost_alcantara", TRIM_TAN),
            (r"rrghost_leatherblue", TRIM_NAVY),
            (r"rrghost_leatherdark|rrghost_carpet|rrghost_belt|rrghost_interior|rrghost_speaker|rrghost_perforated", TRIM_BLACK),
            (r"rrghost_main_c", CHROME),
            (r"rrghost_main", MATTE_BLACK),
        ],
    },
}

# Preserve Valiant tail lens visibility cleanly (red_glass -> TAIL, glass_light -> None)
ZIP_CARS["aston-valiant"]["rules"] = [
    (r"red_glass", TAIL) if r == (r"red_glass|glass_light", None) else r
    for r in ZIP_CARS["aston-valiant"]["rules"]
]


def load_archive(zip_path):
    """Extract outer zip + any nested zip/rar in temp dir and return meshio_car.load()."""
    with tempfile.TemporaryDirectory() as d:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(d)
        for root, _, files in os.walk(d):
            for fname in files:
                fp = os.path.join(root, fname)
                low = fname.lower()
                if low.endswith(".zip"):
                    with zipfile.ZipFile(fp) as z2:
                        z2.extractall(root)
                elif low.endswith(".rar"):
                    subprocess.run(["tar", "-xf", fp, "-C", root], check=False,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for root, _, files in os.walk(d):
            for fname in files:
                if fname.lower().endswith((".fbx", ".glb", ".gltf")):
                    return meshio_car.load(os.path.join(root, fname))
    raise FileNotFoundError(f"No 3D model found in {zip_path}")


def split_mixed_tris(P, N, T, tags, WHEEL, LAB, RGBA, hub):
    """Ensure every triangle in T has identical vertex tags."""
    tt = tags[T]
    mixed = np.where((tt != tt[:, :1]).any(1))[0]
    if not len(mixed):
        return P, N, T, tags, WHEEL, LAB, RGBA, hub
    major = np.where(tt[mixed, 1] == tt[mixed, 2], tt[mixed, 1], tt[mixed, 0])
    old = T[mixed].ravel()
    new = np.arange(len(P), len(P) + len(old))
    P = np.concatenate([P, P[old]])
    N = np.concatenate([N, N[old]])
    WHEEL = np.concatenate([WHEEL, WHEEL[old]])
    LAB = np.concatenate([LAB, LAB[old]])
    RGBA = np.concatenate([RGBA, RGBA[old]])
    tags = np.concatenate([tags, np.repeat(major, 3)])
    hub = {q: (c, r, np.concatenate([sel, sel[old]])) for q, (c, r, sel) in hub.items()}
    T = T.copy()
    T[mixed] = new.reshape(-1, 3)
    return P, N, T, tags, WHEEL, LAB, RGBA, hub


def _drop_tri_mask(P, N, T, TAG, WHEEL, LAB, RGBA, ACTION, drop_tri_bool):
    """Remove triangles matching drop_tri_bool and compact arrays."""
    if not drop_tri_bool.any():
        return P, N, T, TAG, WHEEL, LAB, RGBA, ACTION
    T = T[~drop_tri_bool]
    used = np.unique(T)
    remap = np.full(len(P), -1)
    remap[used] = np.arange(len(used))
    return P[used], N[used], remap[T], TAG[used], WHEEL[used], LAB[used], RGBA[used], ACTION[used]


def convert_one(slug, cfg, outdir):
    parts, info = load_archive(os.path.join(ROOT, "cars", cfg["zip"]))
    P, N, T, TAG, WHEEL, LAB, RGBA, ACTION = [], [], [], [], [], [], [], []
    base = 0
    rules = [(re.compile(rx), v) for rx, v in cfg["rules"]]
    wheel_rx = re.compile(cfg["wheel_parts"]) if cfg.get("wheel_parts") else None
    ghost_rim_parts = []

    for p in parts:
        label = p["mat"] + "|" + p["name"]
        action = MATTE_BLACK
        for rx, v in rules:
            if rx.search(label):
                action = v
                break
        if action is None:
            continue
        used = np.unique(p["tri"])
        if len(used) < len(p["pos"]):
            remap = np.full(len(p["pos"]), -1)
            remap[used] = np.arange(len(used))
            p = dict(
                p,
                pos=p["pos"][used],
                tri=remap[p["tri"]],
                nrm=p["nrm"][used] if p["nrm"] is not None else None,
                rgba=p["rgba"][used] if p.get("rgba") is not None else None,
                uv=p["uv"][used] if p.get("uv") is not None else None,
            )
        p = _drop_alpha_cutout(p, info, action)
        if p is None:
            continue

        # Rolls-Royce Ghost: stash rrghost_wheel_c.003 rim parts to graft onto FR wheel hub
        if action in ("ghost_rim_chrome", "ghost_rim_alloy"):
            ghost_rim_parts.append((p, CHROME if action == "ghost_rim_chrome" else RIM))
            continue

        n = len(p["pos"])
        nrm = p["nrm"] if p["nrm"] is not None else np.zeros((n, 3))
        rgba = p["rgba"] if p.get("rgba") is not None else np.full((n, 4), 0.25)

        if isinstance(action, int):
            tags = np.full(n, action)
            act_code = 0
        elif action == "lamp":
            tags = np.full(n, -2)
            act_code = 2
        elif action == "lamp_solid":
            tags = np.full(n, -3)
            act_code = 3
        elif action == "ext":
            tags = classify_ext_trim(rgba)
            act_code = 0
        elif action == "supra_tex":
            # Supra TexturedA has a jagged door decal on X outer side; keep trim/mirrors/grilles as ext
            tags = classify_ext_trim(rgba)
            act_code = 4
        elif action == "m3_glass":
            tags = np.full(n, GLASS)
            act_code = 5
        elif action == "trim":
            tags = classify_interior_trim(rgba)
            act_code = 0
        else:  # "wheel"
            tags = np.full(n, -1)
            act_code = 1

        on_wheel = action in ("wheel",) or action in (TYRE, RIM) or (wheel_rx is not None and bool(wheel_rx.search(label)))
        if wheel_rx is not None and not wheel_rx.search(label):
            on_wheel = False
        P.append(p["pos"])
        N.append(nrm)
        T.append(p["tri"] + base)
        TAG.append(tags)
        WHEEL.append(np.full(n, on_wheel))
        LAB.append(np.zeros(n, int))
        RGBA.append(rgba)
        ACTION.append(np.full(n, act_code, int))
        base += n

    # Graft Rolls-Royce Ghost multi-spoke rim onto FR wheel hub (Object_4.002)
    if ghost_rim_parts:
        # Target hub center in source space is Scene_-_Root|Object_4.002
        fr_tires = [P[i] for i in range(len(P)) if WHEEL[i].any()]
        # Object_4.002 in Ghost source space is (-76.3, 34.6, +139.8) vs wheel_c.003 at (-76.9, 34.6, -180.8)
        rim_all = np.concatenate([gp["pos"] for gp, _ in ghost_rim_parts])
        rim_c = (rim_all.min(0) + rim_all.max(0)) / 2
        # Find nearest tire quad center on same X side, opposite Z
        wt_all = np.concatenate(fr_tires)
        pos_z_tire = wt_all[(wt_all[:, 0] < 0) & (wt_all[:, 2] > 0)]
        target_c = (pos_z_tire.min(0) + pos_z_tire.max(0)) / 2
        shift = np.array([0.0, target_c[1] - rim_c[1], target_c[2] - rim_c[2]])
        for gp, g_tag in ghost_rim_parts:
            n = len(gp["pos"])
            nrm = gp["nrm"] if gp["nrm"] is not None else np.zeros((n, 3))
            rgba = gp["rgba"] if gp.get("rgba") is not None else np.full((n, 4), 0.7)
            P.append(gp["pos"] + shift)
            N.append(nrm)
            T.append(gp["tri"] + base)
            TAG.append(np.full(n, g_tag))
            WHEEL.append(np.ones(n, bool))
            LAB.append(np.zeros(n, int))
            RGBA.append(rgba)
            ACTION.append(np.zeros(n, int))
            base += n

    P = np.concatenate(P)
    N = np.concatenate(N)
    T = np.concatenate(T)
    TAG = np.concatenate(TAG)
    WHEEL = np.concatenate(WHEEL)
    LAB = np.concatenate(LAB)
    RGBA = np.concatenate(RGBA)
    ACTION = np.concatenate(ACTION)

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

    # Split 4 wheels into quadrants & measure hubs
    wv = WHEEL.copy()
    tyre = wv & np.isin(TAG, (TYRE, -1))
    if not tyre.any():
        tyre = wv
    z_mid = (P[tyre, 2].min() + P[tyre, 2].max()) / 2
    quad = (P[:, 0] > 0).astype(int) * 2 + (P[:, 2] > z_mid).astype(int)
    hub = {}
    for qd in range(4):
        sel = wv & (quad == qd)
        t = P[tyre & (quad == qd)]
        lo, hi = np.percentile(t, 0.2, axis=0), np.percentile(t, 99.8, axis=0)
        hub[qd] = (lo + hi) / 2, (hi[1] - lo[1]) / 2, sel

    zs = sorted([hub[q][0][2] for q in range(4)])
    wb_src = (zs[2] + zs[3]) / 2 - (zs[0] + zs[1]) / 2
    s = cfg["wheelbase"] / wb_src
    P = P * s
    hub = {q: (c * s, r * s, sel) for q, (c, r, sel) in hub.items()}
    ground = min(c[1] - r for c, r, _ in hub.values())
    P[:, 1] -= ground
    hub = {q: (c - np.array([0, ground, 0]), r, sel) for q, (c, r, sel) in hub.items()}
    body = ~wv
    bx = float(np.mean([c[0] for c, _, _ in hub.values()]))
    bz = (P[body, 2].min() + P[body, 2].max()) / 2
    P[:, 0] -= bx
    P[:, 2] -= bz
    hub = {q: (c - np.array([bx, 0, bz]), r, sel) for q, (c, r, sel) in hub.items()}

    fr = [q for q in hub if hub[q][0][0] > 0 and hub[q][0][2] < 0][0]
    rr = [q for q in hub if hub[q][0][0] > 0 and hub[q][0][2] > 0][0]
    fl = [q for q in hub if hub[q][0][0] < 0 and hub[q][0][2] < 0][0]
    rl = [q for q in hub if hub[q][0][0] < 0 and hub[q][0][2] > 0][0]

    z_front_ax = (hub[fr][0][2] + hub[fl][0][2]) / 2
    z_rear_ax = (hub[rr][0][2] + hub[rl][0][2]) / 2
    body_h = float(P[body, 1].max())
    body_tail = float(P[body, 2].max())

    # Supra door gladiator graphic (TexturedA) sits inside a physical cutout in PaintA;
    # re-tag its outer door flank vertices as PAINT so the door skin is solid and seamless.
    if (ACTION == 4).any():
        door_fill = (ACTION == 4) & (np.abs(P[:, 0]) > 0.72) & (P[:, 2] > -1.25) & (P[:, 2] < 0.65) & (P[:, 1] > 0.30) & (P[:, 1] < 0.84)
        TAG[door_fill] = PAINT

    # BMW M3 GTR mMAT_Glass: blackout borders (alpha >= 0.70) become GLOSS_BLACK instead of punching holes;
    # keep rear-quarter Lexan window clean by not turning quarter-window decals black and dropping protruding fuel-cap rings.
    if (ACTION == 5).any():
        in_qtr = (np.abs(P[:, 0]) > 0.63) & (P[:, 2] > 0.78) & (P[:, 2] < 1.18) & (P[:, 1] > 0.87)
        frit = (ACTION == 5) & (RGBA[:, 3] >= 0.70) & (~in_qtr)
        TAG[frit] = GLOSS_BLACK
        qtr_tc = P[T].mean(1)
        qtr_ring = (np.abs(qtr_tc[:, 0]) > 0.64) & (qtr_tc[:, 2] > 0.82) & (qtr_tc[:, 2] < 1.14) & (qtr_tc[:, 1] > 0.88) & (qtr_tc[:, 1] < 1.08) & np.isin(TAG[T[:, 0]], (MATTE_BLACK, CHROME))
        if qtr_ring.any():
            P, N, T, TAG, WHEEL, LAB, RGBA, ACTION = _drop_tri_mask(P, N, T, TAG, WHEEL, LAB, RGBA, ACTION, qtr_ring)
            body = ~WHEEL

    # LC300: capture wheel spokes/barrels/hubs (Chrome/MetalBlack/etc. inside the 4 wheel wells)
    if slug == "land-cruiser-300":
        for qd, (c, r, sel) in hub.items():
            rho_v = np.hypot(P[:, 1] - c[1], P[:, 2] - c[2])
            in_v = (rho_v < r * 0.95) & (np.abs(P[:, 0] - c[0]) < 0.18)
            in_w = in_v[T].all(1)
            if in_w.any():
                # Avoid stray exterior body paint/glass near wheel arch lip
                v_in = np.unique(T[in_w])
                cand_v = v_in[~np.isin(TAG[v_in], (PAINT, GLASS, HEADLAMP, TAIL, AMBER, RED_LENS))]
                if len(cand_v):
                    WHEEL[cand_v] = True
                    # Bright metallic parts inside wheel well -> RIM, dark metallic -> GLOSS_BLACK
                    is_bright = np.isin(TAG[cand_v], (CHROME, METAL)) & (RGBA[cand_v, :3].max(1) > 0.40)
                    TAG[cand_v[is_bright]] = RIM
                    TAG[cand_v[~is_bright]] = GLOSS_BLACK

    # Drop hidden inward-facing sheet-metal back-walls of thin double-walled PAINT shells (e.g. LC300, Ghost)
    from scipy.spatial import cKDTree
    p_tri_idx = np.where((~WHEEL[T].any(1)) & (TAG[T[:, 0]] == PAINT) & (TAG[T[:, 1]] == PAINT) & (TAG[T[:, 2]] == PAINT))[0]
    if len(p_tri_idx) > 20:
        ptc = P[T[p_tri_idx]].mean(1)
        pfn = np.cross(P[T[p_tri_idx, 1]] - P[T[p_tri_idx, 0]], P[T[p_tri_idx, 2]] - P[T[p_tri_idx, 0]])
        pfn /= np.maximum(np.linalg.norm(pfn, axis=1, keepdims=True), 1e-9)
        ptree = cKDTree(ptc)
        d_pp, idx_pp = ptree.query(ptc, k=min(8, len(ptc)), workers=-1)
        spine = np.column_stack([np.zeros(len(ptc)), np.full(len(ptc), body_h * 0.44), np.clip(ptc[:, 2], z_front_ax, z_rear_ax)])
        dvec = ptc - spine
        out_score = (dvec * pfn).sum(1) / np.maximum(np.linalg.norm(dvec, axis=1), 1e-6)
        drop_local = np.zeros(len(p_tri_idx), bool)
        for k_col in range(1, d_pp.shape[1]):
            nbr = idx_pp[:, k_col]
            dist = d_pp[:, k_col]
            back_to_back = (dist < 0.014) & ((pfn * pfn[nbr]).sum(1) < -0.55) & (((ptc[nbr] - ptc) * pfn).sum(1) < -0.15 * np.maximum(dist, 1e-5))
            drop_local |= back_to_back & (out_score < -0.04) & (out_score[nbr] > 0.04)
        if drop_local.any():
            drop_mask_dw = np.zeros(len(T), bool)
            drop_mask_dw[p_tri_idx[drop_local]] = True
            P, N, T, TAG, WHEEL, LAB, RGBA, ACTION = _drop_tri_mask(P, N, T, TAG, WHEEL, LAB, RGBA, ACTION, drop_mask_dw)
            body = ~WHEEL

    # Prevent coplanar Z-fighting / interior bleed on PAINT across all vehicles
    p_tri_idx = np.where((~WHEEL[T].any(1)) & (TAG[T[:, 0]] == PAINT) & (TAG[T[:, 1]] == PAINT) & (TAG[T[:, 2]] == PAINT))[0]
    if len(p_tri_idx) > 20:
        p_v0, p_v1, p_v2 = P[T[p_tri_idx, 0]], P[T[p_tri_idx, 1]], P[T[p_tri_idx, 2]]
        ptc = (p_v0 + p_v1 + p_v2) / 3.0
        pfn = np.cross(p_v1 - p_v0, p_v2 - p_v0)
        pfn /= np.maximum(np.linalg.norm(pfn, axis=1, keepdims=True), 1e-9)
        if slug == "peugeot-9x8":
            p_samples = np.concatenate([p_v0, p_v1, p_v2, ptc, 0.5 * (p_v0 + p_v1), 0.5 * (p_v1 + p_v2), 0.5 * (p_v2 + p_v0)])
            ptree = cKDTree(p_samples)
            p_sample_n = np.tile(pfn, (7, 1))
        else:
            p_samples = ptc
            ptree = cKDTree(ptc)
            p_sample_n = pfn
        back_tags = (INTERIOR, MATTE_BLACK, GLOSS_BLACK, TRIM_BLACK, TRIM_GREY, METAL) + ((CHROME,) if slug == "peugeot-9x8" else ())
        c_tri_idx = np.where((~WHEEL[T].any(1)) & np.isin(TAG[T[:, 0]], back_tags) & np.isin(TAG[T[:, 1]], back_tags) & np.isin(TAG[T[:, 2]], back_tags))[0]
        if len(c_tri_idx):
            ctc = P[T[c_tri_idx]].mean(1)
            cfn = np.cross(P[T[c_tri_idx, 1]] - P[T[c_tri_idx, 0]], P[T[c_tri_idx, 2]] - P[T[c_tri_idx, 0]])
            cfn /= np.maximum(np.linalg.norm(cfn, axis=1, keepdims=True), 1e-9)
            d_cp, nn_cp = ptree.query(ctc, k=1, workers=-1)
            pn_near = p_sample_n[nn_cp]
            signed_off = ((ctc - p_samples[nn_cp]) * pn_near).sum(1)
            cos_cp = (cfn * pn_near).sum(1)
            tt0 = TAG[T[c_tri_idx, 0]]
            is_cab_tag = np.isin(tt0, (INTERIOR, TRIM_BLACK, TRIM_GREY))
            # Drop strictly hidden coplanar backing triangles right on/under PAINT (prevents Z-fighting & reduce_to bleed)
            drop_copl = (
                (is_cab_tag & (d_cp < 0.0055) & (cos_cp > 0.35) & (signed_off > -0.0035) & (signed_off < 0.0020))
                | ((~is_cab_tag) & (d_cp < 0.0045) & (cos_cp > 0.45) & (signed_off > -0.0030) & (signed_off < 0.0003))
            )
            if slug == "peugeot-9x8":
                # Drop floating race-decal / overlapping carbon layers (-5..+8mm over Lizard Green body panels)
                drop_copl |= (d_cp < 0.015) & (np.abs(cos_cp) > 0.65) & (signed_off > -0.0050) & (signed_off < 0.0080)
            # Inset deeper nearby backing (up to 7.5mm behind PAINT, only moving vertices purely in bleed tris)
            need_inset = (~drop_copl) & (
                (is_cab_tag & (d_cp < 0.0085) & (signed_off < 0.0040))
                | ((~is_cab_tag) & (d_cp < 0.0075) & (np.abs(cos_cp) > 0.50) & (signed_off > -0.0075) & (signed_off < 0.0003))
            )
            if need_inset.any():
                bleed_t = c_tri_idx[need_inset]
                non_bleed_mask = np.ones(len(T), bool)
                non_bleed_mask[bleed_t] = False
                non_bleed_mask[c_tri_idx[drop_copl]] = False
                fixed_v = np.unique(T[non_bleed_mask])
                bleed_v = np.unique(T[bleed_t])
                move_v = bleed_v[~np.isin(bleed_v, fixed_v)]
                if len(move_v):
                    # Push each safe backing vertex inward along its nearest PAINT face normal
                    _, v_nn = ptree.query(P[move_v], k=1, workers=-1)
                    P[move_v] -= p_sample_n[v_nn] * 0.0065
            if drop_copl.any():
                drop_mask_cp = np.zeros(len(T), bool)
                drop_mask_cp[c_tri_idx[drop_copl]] = True
                P, N, T, TAG, WHEEL, LAB, RGBA, ACTION = _drop_tri_mask(P, N, T, TAG, WHEEL, LAB, RGBA, ACTION, drop_mask_cp)
                body = ~WHEEL

    # Drop GLASS (m==1) outer lamp cover triangles ahead of front axle / inside taillight zones
    # (Windshields & rear cabin windows NEVER live over the headlights or low inside rear bumper!)
    if (TAG == GLASS).any():
        tc = P[T].mean(1)
        tg = (TAG[T] == GLASS).all(1)
        lamp_cover = tg & (
            (tc[:, 2] < z_front_ax * 0.92)
            | ((tc[:, 2] > z_rear_ax * 0.95) & (tc[:, 1] < body_h * 0.68))
            | ((tc[:, 2] > body_tail - 0.35) & (tc[:, 1] < body_h * 0.78))
            | (tc[:, 1] < 0.50)
        )
        if lamp_cover.any():
            P, N, T, TAG, WHEEL, LAB, RGBA, ACTION = _drop_tri_mask(P, N, T, TAG, WHEEL, LAB, RGBA, ACTION, lamp_cover)
            body = ~WHEEL

    # Resolve textured lamp housings (-2) and solid lamp lenses (-3)
    lamp_tex = TAG == -2
    if lamp_tex.any():
        TAG[lamp_tex] = classify_lamp(RGBA[lamp_tex], P[lamp_tex, 2])
    # Never paint non-taillight Bentley CGT trim (from mm_lights or mm_misc) red
    if slug == "bentley-continental-gt":
        non_tail_red = np.isin(TAG, (RED_LENS, TAIL)) & (P[:, 2] < 1.65)
        TAG[non_tail_red & (P[:, 1] > 0.52)] = CHROME
        TAG[non_tail_red & (P[:, 1] <= 0.52)] = GLOSS_BLACK
    lamp_sol = TAG == -3
    if lamp_sol.any():
        TAG[lamp_sol & (P[:, 2] < 0)] = HEADLAMP
        TAG[lamp_sol & (P[:, 2] >= 0)] = TAIL
    TAG[(TAG == TAIL) & (P[:, 2] < -0.5)] = RED_LENS

    # Recompute exact FR hub mask after any triangle pruning
    z_mid2 = (P[WHEEL, 2].min() + P[WHEEL, 2].max()) / 2
    quad2 = (P[:, 0] > 0).astype(int) * 2 + (P[:, 2] > z_mid2).astype(int)
    hub = {q: (c, r, WHEEL & (quad2 == q)) for q, (c, r, _) in hub.items()}

    P, N, T, TAG, WHEEL, LAB, RGBA, hub = split_mixed_tris(P, N, T, TAG, WHEEL, LAB, RGBA, hub)
    body = ~WHEEL

    c_fr, r_fr, sel_fr = hub[fr]
    r_rear = (hub[rr][1] + hub[rl][1]) / 2
    r_front = (hub[fr][1] + hub[fl][1]) / 2
    z_rear = (hub[rr][0][2] + hub[rl][0][2]) / 2
    z_front = (hub[fr][0][2] + hub[fl][0][2]) / 2
    offset = (hub[fr][0][0] - hub[fl][0][0] + hub[rr][0][0] - hub[rl][0][0]) / 4

    tri_b = body[T].all(1)
    tri_w = WHEEL[T].all(1) & (sel_fr[T].all(1))

    # Build normalized wheel mesh centered on FR hub with RGBA-aware TYRE/RIM classification
    WP = P - c_fr
    WP[:, 1:] *= r_rear / r_fr
    rho = np.hypot(WP[:, 1], WP[:, 2])
    wtag = TAG.copy()
    split = wtag == -1
    if split.any():
        wtag[split] = classify_wheel_rgba(RGBA[split], rho[split], cfg["rim"] * r_rear)
    wtt = wtag[T[tri_w]]
    wmix = np.where((wtt != wtt[:, :1]).any(1))[0]
    if len(wmix):
        widx = np.where(tri_w)[0][wmix]
        major = np.where(wtt[wmix, 1] == wtt[wmix, 2], wtt[wmix, 1], wtt[wmix, 0])
        old = T[widx].ravel()
        new = np.arange(len(WP), len(WP) + len(old))
        WP = np.concatenate([WP, WP[old]])
        WN = np.concatenate([N, N[old]])
        wtag = np.concatenate([wtag, np.repeat(major, 3)])
        T_w = T[tri_w].copy()
        T_w[wmix] = new.reshape(-1, 3)
    else:
        WN = N
        T_w = T[tri_w]

    TAG[TAG == -1] = MATTE_BLACK

    bp0, bn0, bt0, btag0 = _compact(P, N, T[tri_b], TAG)
    wp0, wn0, wt0, wtag0 = _compact(WP, WN, T_w, wtag)

    max_abs = float(max(np.abs(bp0).max(), np.abs(wp0).max()))
    k = 1e4 if max_abs > 2.7 else 12e3
    magic = 827479124 if k == 1e4 else 827479123
    header = struct.pack("<I6f", magic, offset, r_rear, r_front, z_rear, z_front, float(bp0[:, 2].max()))

    os.makedirs(outdir, exist_ok=True)
    stats = {}
    full_b, full_w = cfg.get("budget", (180000, 16000))
    for suffix, bb, bw, nb in (("", full_b, full_w, 5), ("-lite", 14000, 1800, 2)):
        hi_cell = 1.8 if suffix == "-lite" else 0.6
        bp, bn, bt, btag = reduce_to(bp0, bn0, bt0, btag0, bb, hi=hi_cell, nbins=nb)
        wp, wn, wt, wtg = reduce_to(wp0, wn0, wt0, wtag0, bw, hi=hi_cell, nbins=nb)
        if suffix == "":
            bn = smooth_body_normals(bp, bn, bt, btag)
            wn = smooth_body_normals(wp, wn, wt, wtg)
        data = header + pack(bp, bn, bt, btag, k) + pack(wp, wn, wt, wtg, k)
        path = os.path.join(outdir, slug + suffix + ".car")
        with open(path, "wb") as f:
            f.write(data)
        if suffix == "":
            # Measure paint normal consistency after smoothing
            pt = bt[btag[bt[:, 0]] == PAINT]
            p_dot = 1.0
            if len(pt):
                fn = np.cross(bp[pt[:, 1]] - bp[pt[:, 0]], bp[pt[:, 2]] - bp[pt[:, 0]])
                fl_n = np.linalg.norm(fn, axis=1, keepdims=True)
                ok = fl_n[:, 0] > 1e-10
                vn = bn[pt[ok, 0]] + bn[pt[ok, 1]] + bn[pt[ok, 2]]
                vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
                p_dot = float(((fn[ok] / fl_n[ok]) * vn).sum(1).mean())
        stats[suffix or "full"] = (len(bt), len(wt), len(data))

    hl = P[body & (TAG == HEADLAMP) & (P[:, 0] > 0.1)]
    tl = P[body & (TAG == TAIL) & (P[:, 0] > 0.1)]
    if not len(hl):
        hl = P[body & (P[:, 2] < float(P[body, 2].min()) + 0.35) & (P[:, 0] > 0.2)]
    if not len(tl):
        tl = P[body & (P[:, 2] > float(P[body, 2].max()) - 0.35) & (P[:, 0] > 0.2)]

    return {
        "id": cfg["id"],
        "slug": slug,
        "offset": round(offset, 3),
        "rearRadius": round(float(r_rear), 3),
        "frontRadius": round(float(r_front), 3),
        "rear": round(float(z_rear), 3),
        "front": round(float(z_front), 3),
        "nose": round(-float(P[body, 2].min()), 3),
        "tail": round(float(P[body, 2].max()), 3),
        "halfWidth": round(float(np.percentile(np.abs(P[body, 0]), 99.5)), 3),
        "height": round(float(P[body, 1].max()), 3),
        "frontLamp": [round(float(np.median(hl[:, 0])), 2), round(float(np.median(hl[:, 1])), 2), round(float(np.median(hl[:, 2])), 2)],
        "rearLamp": [round(float(np.median(tl[:, 0])), 2), round(float(np.median(tl[:, 1])), 2), round(float(np.median(tl[:, 2])), 2)],
        "maxAbs": round(max_abs, 3),
        "pDot": round(p_dot, 3),
        "stats": stats,
    }


if __name__ == "__main__":
    targets = sys.argv[1:] or list(ZIP_CARS)
    out = os.path.join(ROOT, "models")
    prev = os.path.join(ROOT, "tools", "previews")
    os.makedirs(prev, exist_ok=True)
    results = []
    for slug in targets:
        info = convert_one(slug, ZIP_CARS[slug], out)
        results.append(info)
        print(f"[{info['id']:2d}] {slug:24s} wb={info['rear']-info['front']:.3f} r={info['rearRadius']:.3f}/{info['frontRadius']:.3f} pDot={info['pDot']:.3f} stats={info['stats']}", flush=True)
        hdr, meshes = preview_car.read_car(os.path.join(out, slug + ".car"))
        preview_car.sheet(*preview_car.assemble(hdr, meshes), os.path.join(prev, slug + ".png"))
    with open(os.path.join(prev, "cars_pack_meta.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

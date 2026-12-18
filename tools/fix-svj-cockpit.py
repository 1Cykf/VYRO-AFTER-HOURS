"""
Rebuilds d:/VYRO PULL/models/aventador-svj-cockpit.bin and .webp into an authentic
Lamborghini Aventador LP 770-4 SVJ Coupe cabin:
 - Removes all 3rd-party Mansory / Carbonado GTS 3D lettering & textures
 - Seals the open Roadster roof gap with a sleek Nero Ade Alcantara Coupe headliner + cant-rails
 - Replaces all solid 0.60 pale-grey & dotted-Y atlas patches with rich Nero Ade leather,
   Nero Alcantara grain, and isolated SVJ detail tiles (Gold Bull crest, Rosso Start/Stop cover,
   backlit console toggles, 12-o'clock Giallo stripe, dark titanium trim)
 - Remaps any non-hero vertex sampling the custom bottom decal strip so ZERO accidental bleed occurs
 - Assigns proper shader material tags (9 twill carbon w/ continuous metre UVs, 94 suede Alcantara,
   90 smooth leather, 92 gloss paint, 93 brushed metal switches, 5 piano black, 6 aluminum paddles/pedals,
   17 matte carpet) and sets role=1/2 on shift paddles.
"""
import os, gzip, struct, shutil
import numpy as np
from collections import defaultdict, deque
from PIL import Image, ImageDraw

ROOT = r"d:\VYRO PULL"
BIN_PATH = os.path.join(ROOT, "models", "aventador-svj-cockpit.bin")
IMG_PATH = os.path.join(ROOT, "models", "aventador-svj-cockpit.webp")

SCRATCH = r"C:\Users\hp\.gemini\antigravity\brain\c4b2b85f-2d4f-43ff-88ed-8f861f1f2cf9\scratch"
ORIG_BIN = os.path.join(SCRATCH, "orig_svj_cockpit.bin")
ORIG_IMG = os.path.join(SCRATCH, "orig_svj_cockpit.webp")

os.makedirs(SCRATCH, exist_ok=True)
if not os.path.exists(ORIG_BIN):
    shutil.copy2(BIN_PATH, ORIG_BIN)
if not os.path.exists(ORIG_IMG):
    shutil.copy2(IMG_PATH, ORIG_IMG)


def load_ckp4(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    assert raw[:4] == b"CKP4", f"Unexpected header {raw[:4]}"
    pos = 4
    eye = struct.unpack_from("<4f", raw, pos)
    pos += 16

    def read_sec():
        nonlocal pos
        nv, ni = struct.unpack_from("<2I", raw, pos)
        pos += 8
        v = np.empty((nv, 3), np.float32)
        n = np.empty((nv, 3), np.float32)
        tag = np.empty(nv, np.uint8)
        uv = np.empty((nv, 2), np.float32)
        occ = np.empty(nv, np.uint8)
        role = np.empty(nv, np.uint8)
        for i in range(nv):
            px, py, pz, nx, ny, nz, t, u, vv, o, r = struct.unpack_from("<3h3bB2h2B", raw, pos)
            pos += 16
            v[i] = [px / 12000.0, py / 12000.0, pz / 12000.0]
            n[i] = [nx / 127.0, ny / 127.0, nz / 127.0]
            tag[i] = t
            uv[i] = [u / 8192.0, vv / (64.0 if t in (12, 57) else 8192.0)]
            occ[i] = o
            role[i] = r
        idx = np.frombuffer(raw, dtype="<u4", count=ni, offset=pos).reshape(-1, 3).copy()
        pos += ni * 4
        return {"v": v, "n": n, "tag": tag, "uv": uv, "occ": occ, "role": role, "idx": idx}

    return eye, read_sec(), read_sec(), read_sec()


def save_ckp4(path, eye, cabin, wheel, glass):
    chunks = [b"CKP4", struct.pack("<4f", *eye)]
    for sec in (cabin, wheel, glass):
        v, n, tag, uv, occ, role, idx = (
            sec["v"], sec["n"], sec["tag"], sec["uv"], sec["occ"], sec["role"], sec["idx"]
        )
        nv = len(v)
        ni = idx.size
        chunks.append(struct.pack("<2I", nv, ni))
        nl = np.linalg.norm(n, axis=1, keepdims=True)
        nn = np.where(nl > 1e-6, n / np.maximum(nl, 1e-6), np.array([[0.0, 1.0, 0.0]], np.float32))
        px = np.clip(np.round(v * 12000.0), -32767, 32767).astype("<i2")
        nb = np.clip(np.round(nn * 127.0), -127, 127).astype("i1")
        vscale = np.where((tag == 12) | (tag == 57), 64.0, 8192.0)
        ui = np.clip(np.round(uv[:, 0] * 8192.0), -32767, 32767).astype("<i2")
        vi = np.clip(np.round(uv[:, 1] * vscale), -32767, 32767).astype("<i2")
        vbuf = bytearray(nv * 16)
        for i in range(nv):
            struct.pack_into(
                "<3h3bB2h2B", vbuf, i * 16,
                int(px[i, 0]), int(px[i, 1]), int(px[i, 2]),
                int(nb[i, 0]), int(nb[i, 1]), int(nb[i, 2]),
                int(tag[i]), int(ui[i]), int(vi[i]),
                int(occ[i]), int(role[i])
            )
        chunks.append(bytes(vbuf))
        chunks.append(idx.astype("<u4").ravel().tobytes())
    raw = b"".join(chunks)
    with open(path, "wb") as f:
        f.write(gzip.compress(raw, compresslevel=6))


def find_mansory_letter_tris(sec):
    v, tag, uv, idx = sec["v"], sec["tag"], sec["uv"], sec["idx"]
    tt = tag[idx[:, 2]]
    tu = (uv[idx, 0] % 1.0).mean(1)
    tv = (uv[idx, 1] % 1.0).mean(1)

    keys = np.round(v * 2000.0).astype(np.int64)
    kmap = {}
    v2w = np.empty(len(v), np.int32)
    for i, k in enumerate(map(tuple, keys)):
        w = kmap.get(k)
        if w is None:
            w = len(kmap)
            kmap[k] = w
        v2w[i] = w

    wt = defaultdict(list)
    for ti, tri in enumerate(idx):
        for vi in tri:
            wt[int(v2w[vi])].append(ti)

    cand = (tt >= 90) & (tu <= 0.255) & (tv <= 0.145)
    cand_plaque = (tt >= 90) & (tu >= 0.795) & (tu <= 0.995) & (tv >= 0.405) & (tv <= 0.435)

    drop = np.zeros(len(idx), bool)
    seen = np.zeros(len(idx), bool)

    for start_mask, check_ext in [(cand, 0.115), (cand_plaque, 0.09)]:
        for ti in np.where(start_mask)[0]:
            if seen[ti]:
                continue
            q = deque([ti])
            seen[ti] = True
            comp = []
            while q:
                c = q.popleft()
                comp.append(c)
                for vi in idx[c]:
                    for nb in wt[int(v2w[vi])]:
                        if not seen[nb] and start_mask[nb]:
                            seen[nb] = True
                            q.append(nb)
            pts = v[np.unique(idx[comp])]
            mn, mx = pts.min(0), pts.max(0)
            ext = mx - mn
            cx, cy, cz = (mn + mx) * 0.5
            in_dash_mansory = (0.24 < cx < 0.41) and (0.625 < cy < 0.650) and (-0.605 < cz < -0.572) and (ext[1] < 0.03)
            in_tunnel_text = (0.125 < abs(cx) < 0.165) and (0.29 < cy < 0.41) and (-0.65 < cz < -0.25) and (ext[0] < 0.025)
            in_door_text = (abs(cx) > 0.74) and (0.68 < cy < 0.80) and (cz < -0.75) and (ext.max() < 0.08)
            in_sunvisor_tiny = (ext.max() < 0.035) and (abs(cx) > 0.25) and (cy > 0.88)
            if in_dash_mansory or in_tunnel_text or in_door_text or in_sunvisor_tiny or (ext.max() < check_ext and cy > 0.30):
                in_console_controls = (abs(cx) < 0.11) and (0.42 < cy < 0.66) and (-0.50 < cz < -0.10)
                in_cluster_bezel = (-0.56 < cx < -0.18) and (0.66 < cy < 0.85) and (-0.66 < cz < -0.59)
                if not in_console_controls and not in_cluster_bezel:
                    drop[comp] = True

    return drop


def drop_tris(sec, drop_mask):
    keep_idx = sec["idx"][~drop_mask]
    used, inv = np.unique(keep_idx, return_inverse=True)
    return {
        "v": sec["v"][used],
        "n": sec["n"][used],
        "tag": sec["tag"][used],
        "uv": sec["uv"][used],
        "occ": sec["occ"][used],
        "role": sec["role"][used],
        "idx": inv.reshape(-1, 3).astype(np.uint32),
    }


def make_isolated_verts(sec, tri_mask, new_tag, new_uv_fn=None, new_role=None, hero_verts_set=None):
    if not np.any(tri_mask):
        return sec
    idx = sec["idx"]
    m_tris = np.where(tri_mask)[0]
    u_verts, inv = np.unique(idx[m_tris], return_inverse=True)
    base = len(sec["v"])

    nv_pts = sec["v"][u_verts].copy()
    nv_nrm = sec["n"][u_verts].copy()
    nv_tag = np.full(len(u_verts), new_tag, dtype=np.uint8)
    nv_uv = new_uv_fn(nv_pts, nv_nrm) if new_uv_fn is not None else sec["uv"][u_verts].copy()
    nv_occ = sec["occ"][u_verts].copy()
    nv_role = np.full(len(u_verts), new_role, dtype=np.uint8) if new_role is not None else sec["role"][u_verts].copy()

    sec["v"] = np.vstack([sec["v"], nv_pts])
    sec["n"] = np.vstack([sec["n"], nv_nrm])
    sec["tag"] = np.concatenate([sec["tag"], nv_tag])
    sec["uv"] = np.vstack([sec["uv"], nv_uv])
    sec["occ"] = np.concatenate([sec["occ"], nv_occ])
    sec["role"] = np.concatenate([sec["role"], nv_role])
    idx[m_tris] = (base + inv).reshape(-1, 3)

    if hero_verts_set is not None and new_uv_fn is not None:
        hero_verts_set.update(range(base, base + len(u_verts)))
    return sec


def carbon_uv(pts, nrms):
    """Smooth continuous 3D planar/oblique projection in metres (zero seams on curved spokes)."""
    u = pts[:, 0] * 0.78 + pts[:, 2] * 0.62
    v = pts[:, 1] * 0.80 + (pts[:, 2] - pts[:, 0]) * 0.42
    return np.stack([u, v], axis=1).astype(np.float32)


def wheel_carbon_uv(pts, nrms):
    """Continuous wheel-space carbon weave projection in metres."""
    u = pts[:, 0] * 0.88 + pts[:, 2] * 0.45
    v = pts[:, 1] * 0.88 - pts[:, 2] * 0.35
    return np.stack([u, v], axis=1).astype(np.float32)


def planar_tile_uv(pts, nrms, u0, u1, v0, v1, x_range=None, y_range=None, z_range=None):
    def norm_axis(vals, rng):
        span = rng[1] - rng[0]
        denom = span if abs(span) > 1e-5 else 1e-5
        return np.clip((vals - rng[0]) / denom, 0.02, 0.98)

    tx = norm_axis(pts[:, 0], x_range) if x_range is not None else np.full(len(pts), 0.5)
    if y_range is not None:
        ty = norm_axis(pts[:, 1], y_range)
    elif z_range is not None:
        ty = norm_axis(pts[:, 2], z_range)
    else:
        ty = np.full(len(pts), 0.5)
    return np.stack([u0 + tx * (u1 - u0), v0 + ty * (v1 - v0)], axis=1).astype(np.float32)


def scrub_custom_uv_bleed(sec, hero_verts_set):
    """Ensure NO non-hero vertex accidentally samples the bottom decal region (v%1 < 0.35)."""
    v_mod = sec["uv"][:, 1] % 1.0
    t_ok = (sec["tag"] >= 90)
    bleed = t_ok & (v_mod < 0.35)
    if hero_verts_set:
        mask = np.ones(len(sec["v"]), bool)
        mask[list(hero_verts_set)] = False
        bleed &= mask
    cnt = int(bleed.sum())
    if cnt:
        sec["uv"][bleed, 0] = 0.75
        sec["uv"][bleed, 1] = 0.68
    return cnt


def add_coupe_roof_headliner(sec):
    nz, nx = 16, 18
    zs = np.linspace(-0.46, 0.42, nz, dtype=np.float32)
    us = np.linspace(-1.0, 1.0, nx, dtype=np.float32)
    verts, norms, tags, uvs, occs, roles, tris = [], [], [], [], [], [], []

    def add_grid(grid_pts, grid_occ, uv_box=(0.56, 0.88, 0.68, 0.92), flip=False):
        rows, cols = grid_pts.shape[:2]
        base = len(verts)
        for r in range(rows):
            for c in range(cols):
                p = grid_pts[r, c]
                dp_r = grid_pts[min(r+1, rows-1), c] - grid_pts[max(r-1, 0), c]
                dp_c = grid_pts[r, min(c+1, cols-1)] - grid_pts[r, max(c-1, 0)]
                nm = np.cross(dp_c, dp_r)
                if flip:
                    nm = -nm
                ln = np.linalg.norm(nm)
                nm = nm / ln if ln > 1e-6 else np.array([0.0, -1.0, 0.0], np.float32)
                verts.append(p); norms.append(nm); tags.append(94)
                uvs.append([uv_box[0] + (c / (cols - 1)) * (uv_box[1] - uv_box[0]),
                            uv_box[2] + (r / (rows - 1)) * (uv_box[3] - uv_box[2])])
                occs.append(int(grid_occ[r, c])); roles.append(0)
        for r in range(rows - 1):
            for c in range(cols - 1):
                i0 = base + r * cols + c; i1 = i0 + 1; i2 = i0 + cols; i3 = i2 + 1
                tris.extend([[i0, i2, i1], [i1, i2, i3]] if flip else [[i0, i1, i2], [i1, i3, i2]])

    grid = np.zeros((nz, nx, 3), np.float32)
    occ_g = np.full((nz, nx), 215, np.uint8)
    for rz, z in enumerate(zs):
        tz = (z - (-0.46)) / 0.88
        half_w = 0.605 - 0.025 * max(0.0, tz - 0.4)
        # Crown smoothly above glass header at front (-0.46 -> y=1.044) to arch at 1.076 mid-cabin
        y_center = 1.042 + 0.035 * np.sin(np.pi * tz) + 0.004 * tz
        for cx, u in enumerate(us):
            x = u * half_w
            rib = 0.005 * np.exp(-((u / 0.25) ** 2))
            tuck = -0.018 if rz == 0 else 0.0  # front lip tucks behind windshield bezel (zero slit!)
            grid[rz, cx] = [x, y_center - 0.032 * (u ** 2) - rib + tuck, z]
            occ_g[rz, cx] = int(195 + 45 * (1.0 - abs(u) * 0.6))
    add_grid(grid, occ_g, flip=False)

    grid_top = grid.copy()
    grid_top[:, :, 1] += 0.010
    add_grid(grid_top, occ_g, flip=True)

    for side in (-1.0, 1.0):
        sk = np.zeros((nz, 4, 3), np.float32)
        sk_occ = np.full((nz, 4), 190, np.uint8)
        for rz, z in enumerate(zs):
            edge_pt = grid[rz, -1 if side > 0 else 0]
            in_x, in_y = edge_pt[0], edge_pt[1]
            sk[rz, 0] = [in_x, in_y, z]
            sk[rz, 1] = [side * (abs(in_x) + 0.015), in_y - 0.018, z]
            sk[rz, 2] = [side * (abs(in_x) + 0.028), in_y - 0.044, z]
            sk[rz, 3] = [in_x, in_y - 0.015, z]
        add_grid(sk, sk_occ, flip=(side < 0))

    old_nv = len(sec["v"])
    sec["v"] = np.vstack([sec["v"], np.array(verts, np.float32)])
    sec["n"] = np.vstack([sec["n"], np.array(norms, np.float32)])
    sec["tag"] = np.concatenate([sec["tag"], np.array(tags, np.uint8)])
    sec["uv"] = np.vstack([sec["uv"], np.array(uvs, np.float32)])
    sec["occ"] = np.concatenate([sec["occ"], np.array(occs, np.uint8)])
    sec["role"] = np.concatenate([sec["role"], np.array(roles, np.uint8)])
    sec["idx"] = np.vstack([sec["idx"], np.array(tris, np.uint32) + old_nv])
    return sec


def build_svj_cockpit_atlas(orig_img_path, out_img_path):
    rng = np.random.default_rng(7704)
    im = np.array(Image.open(orig_img_path).convert("RGB"), dtype=np.int16)
    H, W, _ = im.shape

    def grain_block(h, w, base_rgb, amp=4):
        yy, xx = np.mgrid[0:h, 0:w]
        cnoise = np.sin(xx * 0.09 + yy * 0.07) * np.cos(xx * 0.05 - yy * 0.11) * (amp * 0.6)
        fnoise = rng.integers(-amp, amp + 1, size=(h, w), dtype=np.int16)
        n = (cnoise.astype(np.int16) + fnoise)[:, :, None]
        arr = np.broadcast_to(np.array(base_rgb, np.int16), (h, w, 3)).copy()
        return np.clip(arr + n, 18, 250).astype(np.uint8)

    im[0:565, 0:1080] = grain_block(565, 1080, (37, 38, 41), amp=4)
    im[555:1048, 520:980] = grain_block(493, 460, (38, 39, 42), amp=4)  # full overlap covers 1024..1048 red edge!
    im[565:1030, 0:520] = np.clip((im[565:1030, 0:520] * 0.55 + 22), 26, 72).astype(np.int16)

    yv = im[1024:1600, 525:780]
    is_dark_y = (yv[:, :, 0] < 95)
    bg_yv = grain_block(576, 255, (35, 36, 39), amp=3).astype(np.int16)
    bg_yv[is_dark_y] = np.array([68, 70, 74], np.int16)
    im[1024:1600, 525:780] = bg_yv

    im[1024:1600, 1285:1835] = grain_block(576, 550, (38, 39, 43), amp=4)

    yw = im[1600:2060, 0:1240]
    is_white_dot = (yw.max(axis=2) > 48)
    bg_yw = grain_block(460, 1240, (34, 35, 38), amp=3).astype(np.int16)
    bg_yw[is_white_dot] = np.array([50, 52, 56], np.int16)
    im[1600:2060, 0:1240] = bg_yw
    im[1600:1880, 1240:1535] = np.clip((im[1600:1880, 1240:1535] * 0.55 + 16), 20, 78).astype(np.int16)
    im[1580:1875, 1525:1815] = grain_block(295, 290, (39, 40, 44), amp=4)

    im[2045:2350, 0:1030] = grain_block(305, 1030, (36, 37, 40), amp=3)
    im[2045:2350, 1650:1900] = grain_block(305, 250, (39, 40, 44), amp=3)
    im[2045:2350, 1030:1650] = np.clip(im[2045:2350, 1030:1650] * 0.62 + 14, 22, 82).astype(np.int16)

    im[2330:2465, 1640:2048] = grain_block(135, 408, (36, 38, 42), amp=2)
    im[2330:2465, 800:1130] = grain_block(135, 330, (38, 39, 43), amp=3)

    top_lum = (im[:2650, :, 0] * 30 + im[:2650, :, 1] * 59 + im[:2650, :, 2] * 11) // 100
    top_sat = im[:2650].max(axis=2) - im[:2650].min(axis=2)
    wash = (top_lum > 85) & (top_sat < 22)
    base_dark = grain_block(2650, W, (38, 40, 44), amp=3).astype(np.int16)
    im[:2650][wash] = base_dark[wash]
    too_dark = (top_lum < 26)
    im[:2650][too_dark] = np.clip(im[:2650][too_dark] + 22, 26, 255)

    im[2680:H, :] = grain_block(H - 2680, W, (37, 38, 40), amp=3)
    pil_im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))

    def st_box_to_px(u0, u1, v0, v1):
        # Three.js CanvasTexture uses flipY=true, and SM samples trimMap at vec2(st.x, 1.-st.y),
        # so hardware lookup resolves to pixel row y_px = st.y * H (from top=0 down to H).
        return int(u0 * W), int(v0 * H), int(u1 * W), int(v1 * H)

    # --- Tile 1: Supersampled 4x Anti-Aliased Lamborghini Bull Crest (u=0.05..0.28, v=0.16..0.30) ---
    x0, y0, x1, y1 = st_box_to_px(0.05, 0.28, 0.16, 0.30)
    bw, bh = x1 - x0, y1 - y0
    ss = 4
    crest = Image.new("RGB", (bw * ss, bh * ss), (16, 17, 20))
    cd = ImageDraw.Draw(crest)
    cx, cy = (bw * ss) // 2, (bh * ss) // 2
    rw, rh = int(bw * ss * 0.43), int(bh * ss * 0.45)
    sh_o = [(cx - rw, cy - int(rh * 0.86)), (cx + rw, cy - int(rh * 0.86)),
            (cx + int(rw * 0.90), cy + int(rh * 0.16)), (cx, cy + rh),
            (cx - int(rw * 0.90), cy + int(rh * 0.16))]
    cd.polygon(sh_o, fill=(235, 190, 58), outline=(250, 216, 92))
    sh_i = [(cx + int((px - cx) * 0.88), cy + int((py - cy) * 0.88)) for px, py in sh_o]
    cd.polygon(sh_i, fill=(12, 13, 16))
    gold = (238, 194, 62)
    # Iconic top header bar
    cd.rectangle([cx - int(rw * 0.64), cy - int(rh * 0.66), cx + int(rw * 0.64), cy - int(rh * 0.50)], fill=gold)
    # Sculpted charging Lamborghini bull profile facing right (sleek muscular silhouette)
    def gp(nx, ny):
        return (cx + int(nx * rw), cy + int(ny * rh))
    # Main muscular torso + arched shoulder hump + lowered head + muzzle
    cd.polygon([
        gp(-0.48, 0.08),   # rump
        gp(-0.36, -0.08),  # back sway
        gp(-0.08, -0.14),  # mid spine
        gp(0.14, -0.32),   # towering shoulder hump
        gp(0.36, -0.22),   # arched bull neck
        gp(0.50, -0.06),   # forehead / brow
        gp(0.60, 0.06),    # nose / snout lowered to charge
        gp(0.46, 0.12),    # jaw / dewlap
        gp(0.28, 0.14),    # deep chest / brisket
        gp(0.06, 0.10),    # tucked muscular ribcage
        gp(-0.16, 0.14),   # flank
        gp(-0.36, 0.22),   # thigh upper
    ], fill=gold)
    # Swept forward twin bull horns
    cd.line([gp(0.44, -0.10), gp(0.62, -0.28)], fill=gold, width=22)
    cd.line([gp(0.38, -0.14), gp(0.50, -0.36)], fill=gold, width=18)
    # Muscular charging legs (tapered polygons look far better than uniform lines!)
    cd.polygon([gp(-0.48, 0.08), gp(-0.34, 0.14), gp(-0.56, 0.44), gp(-0.62, 0.41)], fill=gold)  # rear planted leg
    cd.polygon([gp(-0.26, 0.14), gp(-0.14, 0.12), gp(-0.18, 0.48), gp(-0.28, 0.48)], fill=gold)  # inner hind leg
    cd.polygon([gp(0.18, 0.10), gp(0.30, 0.08), gp(0.52, 0.34), gp(0.44, 0.39)], fill=gold)    # forward charging foreleg
    cd.polygon([gp(0.06, 0.08), gp(0.16, 0.10), gp(0.24, 0.48), gp(0.14, 0.48)], fill=gold)    # planted foreleg
    # Whipped flying tail above rump
    cd.line([gp(-0.46, 0.04), gp(-0.60, -0.12), gp(-0.54, -0.30)], fill=gold, width=16)
    pil_im.paste(crest.resize((bw, bh), Image.LANCZOS), (x0, y0))

    drw = ImageDraw.Draw(pil_im)

    # --- Tile 2: Full Rosso Corsa Start/Stop Flip Cover (u=0.32..0.52, v=0.16..0.30) ---
    sx0, sy0, sx1, sy1 = st_box_to_px(0.32, 0.52, 0.16, 0.30)
    drw.rectangle([sx0, sy0, sx1, sy1], fill=(224, 24, 18))
    drw.rectangle([sx0 + 18, sy0 + 18, sx1 - 18, sy1 - 18], fill=(236, 32, 22), outline=(252, 110, 82), width=6)
    rmid = (sy0 + sy1) // 2
    drw.line([(sx0 + 36, rmid - 45), (sx1 - 36, rmid - 45)], fill=(252, 220, 212), width=8)
    drw.line([(sx0 + 36, rmid + 45), (sx1 - 36, rmid + 45)], fill=(170, 14, 12), width=6)

    # --- Tile 3: Tactile Console Toggle Icons (u=0.56..0.84, v=0.16..0.30) ---
    kx0, ky0, kx1, ky1 = st_box_to_px(0.56, 0.84, 0.16, 0.30)
    drw.rectangle([kx0, ky0, kx1, ky1], fill=(32, 34, 38))
    slot_w = (kx1 - kx0) // 7
    kcy = (ky0 + ky1) // 2
    for s in range(7):
        sc = kx0 + s * slot_w + slot_w // 2
        if s == 3:
            drw.polygon([(sc, kcy - 30), (sc + 26, kcy + 18), (sc - 26, kcy + 18)], outline=(255, 68, 42), width=6)
        else:
            drw.rectangle([sc - 18, kcy - 8, sc + 18, kcy + 6], fill=(244, 242, 232))
            drw.rectangle([sc - 28, ky0 + 28, sc + 28, ky1 - 28], outline=(92, 96, 102), width=3)

    # --- Tile 4: Brushed Dark Titanium ---
    tx0, ty0, tx1, ty1 = st_box_to_px(0.05, 0.35, 0.02, 0.12)
    ti_arr = np.full((ty1 - ty0, tx1 - tx0, 3), (74, 77, 82), dtype=np.int16)
    streak = rng.integers(-6, 7, size=(ty1 - ty0, 1, 1), dtype=np.int16)
    pil_im.paste(Image.fromarray(np.clip(ti_arr + streak, 55, 98).astype(np.uint8)), (tx0, ty0))

    # --- Tile 5: Giallo Orion 12-o'clock Steering Stripe (u=0.40..0.70, v=0.02..0.12) ---
    gx0, gy0, gx1, gy1 = st_box_to_px(0.40, 0.70, 0.02, 0.12)
    drw.rectangle([gx0, gy0, gx1, gy1], fill=(28, 29, 32))
    gcx = (gx0 + gx1) // 2
    hw = (gx1 - gx0) // 4
    drw.rectangle([gcx - hw, gy0, gcx + hw, gy1], fill=(246, 198, 20))
    drw.line([(gcx - hw - 3, gy0), (gcx - hw - 3, gy1)], fill=(12, 12, 14), width=5)
    drw.line([(gcx + hw + 3, gy0), (gcx + hw + 3, gy1)], fill=(12, 12, 14), width=5)

    pil_im.save(out_img_path, "WEBP", quality=92, method=4)
    print(f"Saved clean SVJ cockpit atlas -> {out_img_path} ({pil_im.size})")


def flatten_console_mansory_relief(cabin):
    """Flatten the embossed 'Carbonado GTS' + winged badges on the center waterfall into clean carbon."""
    v, n, idx = cabin["v"], cabin["n"], cabin["idx"]
    v_pY = -v[:, 2] * 0.65 + v[:, 1] * 0.76
    v_pZ =  v[:, 1] * 0.65 + v[:, 2] * 0.76
    m_bnd = (
        (np.abs(v[:, 0]) < 0.055)
        & (((v_pY > 0.595) & (v_pY < 0.602)) | ((v_pY > 0.638) & (v_pY < 0.643)))
        & (v_pZ > 0.095)
    )
    if m_bnd.sum() >= 6:
        X = np.column_stack([v[m_bnd, 0], v_pY[m_bnd], np.ones(m_bnd.sum())])
        coef, _, _, _ = np.linalg.lstsq(X, v_pZ[m_bnd], rcond=None)
        m_plq = (np.abs(v[:, 0]) < 0.056) & (v_pY >= 0.602) & (v_pY <= 0.639) & (v_pZ > 0.085)
        if np.any(m_plq):
            target_pZ = coef[0] * v[m_plq, 0] + coef[1] * v_pY[m_plq] + coef[2]
            delta = target_pZ - v_pZ[m_plq]
            v[m_plq, 1] += delta * 0.65
            v[m_plq, 2] += delta * 0.76
            nrm_plq = np.array([-coef[0], 0.65 - coef[1] * 0.76, 0.76 + coef[1] * 0.65], dtype=np.float32)
            nrm_plq /= np.linalg.norm(nrm_plq)
            n[m_plq] = nrm_plq
            tri_pts = v[idx]
            areas = 0.5 * np.linalg.norm(np.cross(tri_pts[:, 1] - tri_pts[:, 0], tri_pts[:, 2] - tri_pts[:, 0]), axis=1)
            in_zone = np.any(m_plq[idx], axis=1)
            degen = in_zone & (areas < 1e-10)
            if np.any(degen):
                print(f"Removed {int(degen.sum())} flattened console letter sidewall tris")
                cabin = drop_tris(cabin, degen)
    return cabin


def find_start_stop_cover_comp(cabin):
    """Find the exact welded START/STOP flip cover lid component (prevents bleed onto housing)."""
    v, idx = cabin["v"], cabin["idx"]
    cc = v[idx].mean(1)
    cY = -cc[:, 2] * 0.65 + cc[:, 1] * 0.76
    cZ =  cc[:, 1] * 0.65 + cc[:, 2] * 0.76
    m_ss = (np.abs(cc[:, 0]) < 0.055) & (cY >= 0.638) & (cY <= 0.678) & (cZ > 0.075)
    keys = np.round(v * 3000.0).astype(np.int64)
    km = {}; vw = np.empty(len(v), np.int32)
    for i, k in enumerate(map(tuple, keys)):
        w = km.get(k)
        if w is None:
            w = len(km)
            km[k] = w
        vw[i] = w
    wt = defaultdict(list)
    for ti in np.where(m_ss)[0]:
        for vi in idx[ti]:
            wt[int(vw[vi])].append(ti)
    lid = np.zeros(len(idx), bool)
    hinges = np.zeros(len(idx), bool)
    seen = set()
    for ti in np.where(m_ss)[0]:
        if ti in seen:
            continue
        q = deque([ti])
        seen.add(ti)
        comp = []
        while q:
            u = q.popleft()
            comp.append(u)
            for vi in idx[u]:
                for nb in wt[int(vw[vi])]:
                    if nb not in seen:
                        seen.add(nb)
                        q.append(nb)
        pts = v[np.unique(idx[comp])]
        ext = pts.max(0) - pts.min(0)
        cx = pts[:, 0].mean()
        # Center lid is ~6.3cm wide centered at x=0; flanking titanium ears sit at |cx| ~ 0.036
        if abs(cx) < 0.008 and 0.050 < ext[0] < 0.075:
            lid[comp] = True
        elif 0.028 < abs(cx) < 0.044 and ext[0] < 0.026:
            hinges[comp] = True
    return lid, hinges


def find_wheel_shield_letter_tris(wheel):
    """Identify floating 3D 'MANSORY' & 'Carbonado GTS' embossed letters inside the steering wheel center crest."""
    v, idx = wheel["v"], wheel["idx"]
    wc = v[idx].mean(1)
    wa = 0.5 * np.linalg.norm(np.cross(v[idx[:, 1]] - v[idx[:, 0]], v[idx[:, 2]] - v[idx[:, 0]]), axis=1)
    cx = -0.023
    me = (np.abs(wc[:, 0] - cx) < 0.023) & (np.abs(wc[:, 1]) < 0.026) & (wc[:, 2] > 0.024)

    keys = np.round(v * 10000.0).astype(np.int64)
    kmap = {}
    vw = np.empty(len(v), np.int32)
    for i, k in enumerate(map(tuple, keys)):
        w = kmap.get(k)
        if w is None:
            w = len(kmap)
            kmap[k] = w
        vw[i] = w

    wt = defaultdict(list)
    for ti in np.where(me)[0]:
        for vi in idx[ti]:
            wt[int(vw[vi])].append(ti)

    drop = np.zeros(len(idx), bool)
    seen = set()
    for ti in np.where(me)[0]:
        if ti in seen:
            continue
        q = deque([ti])
        seen.add(ti)
        comp = []
        while q:
            u = q.popleft()
            comp.append(u)
            for vi in idx[u]:
                for nb in wt[int(vw[vi])]:
                    if nb not in seen:
                        seen.add(nb)
                        q.append(nb)
        if wa[comp].max() < 4e-7:
            drop[comp] = True
    return drop


def find_pedal_slats_only(cabin):
    """Isolate ONLY brushed-aluminum pedal slats & brake pad (keep backing plate matte black!)."""
    v, idx = cabin["v"], cabin["idx"]
    cc = v[idx].mean(1)
    mp = (cc[:, 0] > -0.45) & (cc[:, 0] < -0.14) & (cc[:, 1] > 0.15) & (cc[:, 1] < 0.38) & (cc[:, 2] > -1.10) & (cc[:, 2] < -0.85)
    keys = np.round(v * 2000.0).astype(np.int64)
    kmap = {}
    vw = np.empty(len(v), np.int32)
    for i, k in enumerate(map(tuple, keys)):
        w = kmap.get(k)
        if w is None:
            w = len(kmap)
            kmap[k] = w
        vw[i] = w
    wt = defaultdict(list)
    for ti in np.where(mp)[0]:
        for vi in idx[ti]:
            wt[int(vw[vi])].append(ti)
    slats = np.zeros(len(idx), bool)
    backing = np.zeros(len(idx), bool)
    seen = set()
    for ti in np.where(mp)[0]:
        if ti in seen:
            continue
        q = deque([ti])
        seen.add(ti)
        comp = []
        while q:
            u = q.popleft()
            comp.append(u)
            for vi in idx[u]:
                for nb in wt[int(vw[vi])]:
                    if nb not in seen:
                        seen.add(nb)
                        q.append(nb)
        pts = v[np.unique(idx[comp])]
        ext = pts.max(0) - pts.min(0)
        cx = pts[:, 0].mean()
        # Small horizontal slats on throttle (ext[1] < 0.015) OR brake pedal face (x=-0.37..-0.30, ext[1]<0.025)
        if ext[1] < 0.022 and ext[0] < 0.085 and pts[:, 1].min() > 0.175:
            slats[comp] = True
        elif cx > -0.45 and cx < -0.15 and pts[:, 1].min() > 0.145:
            backing[comp] = True
    return slats, backing


def process_cockpit():
    eye, cabin, wheel, glass = load_ckp4(ORIG_BIN)

    drop_m = find_mansory_letter_tris(cabin)
    print(f"Removing {drop_m.sum()} Mansory/Carbonado 3D letter tris from cabin")
    cabin = drop_tris(cabin, drop_m)
    cabin = flatten_console_mansory_relief(cabin)

    cv, cn, ct, cuv, cidx = cabin["v"], cabin["n"], cabin["tag"], cabin["uv"], cabin["idx"]
    cc = cv[cidx].mean(1)
    tt = ct[cidx[:, 2]]
    cu = (cuv[cidx] % 1.0).mean(1)
    sv = tt >= 90

    hero_c = set()
    m_in_waterfall = sv & (np.abs(cc[:, 0]) < 0.155) & (cc[:, 1] > 0.39) & (cc[:, 1] < 0.678) & (cc[:, 2] > -0.625) & (cc[:, 2] < -0.05)
    m_tog_bank = sv & (np.abs(cc[:, 0]) < 0.092) & (cc[:, 1] > 0.596) & (cc[:, 1] < 0.617) & (cc[:, 2] > -0.466) & (cc[:, 2] < -0.446)
    # Exact Lamborghini Rosso Corsa START/STOP flip cover lid + metallic side hinges
    ss_lid, ss_hinges = find_start_stop_cover_comp(cabin)
    m_start_cover = sv & ss_lid
    m_start_hinges = sv & ss_hinges
    m_console_knobs = sv & (~m_start_cover) & (~m_start_hinges) & (np.abs(cc[:, 0]) < 0.092) & (cc[:, 1] > 0.500) & (cc[:, 1] < 0.596) & (cc[:, 2] > -0.422) & (cc[:, 2] < -0.235) & (cu[:, 0] > 0.35) & (cu[:, 0] < 0.46) & (cu[:, 1] > 0.60) & (cu[:, 1] < 0.64)
    m_mmi_bezel = sv & (np.abs(cc[:, 0]) < 0.102) & (cc[:, 1] > 0.585) & (cc[:, 1] < 0.668) & (cc[:, 2] > -0.592) & (cc[:, 2] < -0.485) & (~((np.abs(cc[:, 0]) > 0.090) & (cc[:, 1] < 0.615)))
    m_cluster_hex = sv & (cc[:, 0] > -0.555) & (cc[:, 0] < -0.185) & (cc[:, 1] > 0.678) & (cc[:, 1] < 0.840) & (cc[:, 2] > -0.654) & (cc[:, 2] < -0.604)
    m_console_carbon = m_in_waterfall & (~m_tog_bank) & (~m_start_cover) & (~m_start_hinges) & (~m_console_knobs) & (~m_mmi_bezel)
    m_center_vents = sv & (np.abs(cc[:, 0]) < 0.115) & (cc[:, 1] > 0.655) & (cc[:, 1] < 0.725) & (cc[:, 2] > -0.715) & (cc[:, 2] < -0.625)
    m_side_vents = sv & (np.abs(cc[:, 0]) > 0.59) & (np.abs(cc[:, 0]) < 0.76) & (cc[:, 1] > 0.665) & (cc[:, 1] < 0.735) & (cc[:, 2] > -0.85) & (cc[:, 2] < -0.74)
    m_door_sill_carbon = sv & (np.abs(cc[:, 0]) > 0.65) & (cc[:, 1] < 0.42) & (cc[:, 2] > -0.55) & (cc[:, 2] < 0.10)

    # Strict pedal aluminum slats + brake pedal face ONLY (keep backing pad & bulkhead dark!)
    m_pedal_slats, m_pedal_backing = find_pedal_slats_only(cabin)
    m_pedals = sv & m_pedal_slats
    m_pedal_pad_dark = sv & m_pedal_backing & (~m_pedals)
    m_carpet = sv & (np.abs(cc[:, 0]) < 0.65) & (cc[:, 1] < 0.34) & (~m_pedals) & (~m_pedal_pad_dark) & (~m_door_sill_carbon)
    m_alcantara_upper = sv & (
        (cc[:, 1] > 0.90) |
        ((cc[:, 1] > 0.725) & (cc[:, 2] < -0.45) & (~m_center_vents) & (~m_side_vents) & (~m_cluster_hex))
    )
    m_seats = sv & (cc[:, 2] > -0.24) & (cc[:, 2] < 0.42) & (np.abs(cc[:, 0]) > 0.13) & (np.abs(cc[:, 0]) < 0.62) & (cc[:, 1] > 0.28) & (cc[:, 1] < 0.92)
    m_seat_center = m_seats & (np.abs(np.abs(cc[:, 0]) - 0.365) < 0.125)
    m_seat_bolster = m_seats & (~m_seat_center)

    cabin = make_isolated_verts(cabin, (m_alcantara_upper | m_seat_center) & (~m_cluster_hex), 94)
    cabin = make_isolated_verts(cabin, m_seat_bolster, 90)
    cabin = make_isolated_verts(cabin, m_carpet, 17)
    cabin = make_isolated_verts(cabin, m_pedal_pad_dark, 3)
    cabin = make_isolated_verts(cabin, m_pedals, 6)
    cabin = make_isolated_verts(cabin, m_start_hinges | m_console_knobs, 8)
    cabin = make_isolated_verts(cabin, m_center_vents | m_side_vents | m_mmi_bezel | m_cluster_hex, 5)
    cabin = make_isolated_verts(cabin, m_console_carbon | m_door_sill_carbon, 9, new_uv_fn=carbon_uv, hero_verts_set=hero_c)
    cabin = make_isolated_verts(
        cabin, m_tog_bank, 93,
        new_uv_fn=lambda p, n: planar_tile_uv(p, n, 0.57, 0.83, 0.17, 0.29, x_range=(-0.092, 0.092), z_range=(-0.47, -0.44)),
        hero_verts_set=hero_c
    )
    cabin = make_isolated_verts(
        cabin, m_start_cover, 92,
        new_uv_fn=lambda p, n: planar_tile_uv(p, n, 0.34, 0.50, 0.18, 0.28, x_range=(-0.032, 0.032), z_range=(-0.360, -0.335)),
        hero_verts_set=hero_c
    )
    cb = scrub_custom_uv_bleed(cabin, hero_c)
    cabin = add_coupe_roof_headliner(cabin)
    print(f"Cabin built: {len(cabin['v'])} verts, {len(cabin['idx'])} tris (scrubbed {cb} non-hero bottom UVs)")

    # === 2. STEERING WHEEL CLEANUP & SVJ TAGGING ===
    wc = wheel["v"][wheel["idx"]].mean(1)
    cx = -0.023
    w_drop_bot = (wc[:, 1] < -0.176) & (wc[:, 2] > 0.0254)
    w_drop_shield = find_wheel_shield_letter_tris(wheel)
    w_drop = w_drop_bot | w_drop_shield
    print(f"Removing {int(w_drop_bot.sum())} bottom-spoke + {int(w_drop_shield.sum())} shield Mansory letter tris from wheel")
    wheel = drop_tris(wheel, w_drop)

    wv, wn, wt, wuv, widx = wheel["v"], wheel["n"], wheel["tag"], wheel["uv"], wheel["idx"]
    wc = wv[widx].mean(1)
    r_xy = np.hypot(wc[:, 0] - cx, wc[:, 1])
    ang = np.degrees(np.arctan2(wc[:, 1], wc[:, 0] - cx))  # 90=top, +-180/0=sides, -90=bottom
    wsv = wt[widx[:, 2]] >= 90
    hero_w = set()

    w_stalk = wsv & (wc[:, 2] < -0.098) & (wc[:, 0] > 0.06) & (wc[:, 1] < -0.01)
    w_paddle_L = wsv & (~w_stalk) & (wc[:, 2] < -0.048) & (wc[:, 0] < cx - 0.075)
    w_paddle_R = wsv & (~w_stalk) & (wc[:, 2] < -0.048) & (wc[:, 0] > cx + 0.075)
    # Inner shield emblem plate (m=92 rich gloss gold/black Bull) vs outer chrome shield bezel (m=7)
    w_emblem_core = wsv & (wc[:, 0] > -0.0430) & (wc[:, 0] < -0.0030) & (wc[:, 1] > -0.0245) & (wc[:, 1] < 0.0230) & (wc[:, 2] > 0.0250)
    w_emblem_ring = wsv & (~w_emblem_core) & (wc[:, 0] > cx - 0.025) & (wc[:, 0] < cx + 0.025) & (wc[:, 1] > -0.028) & (wc[:, 1] < 0.029) & (wc[:, 2] > 0.026)
    w_airbag = wsv & (r_xy < 0.092) & (wc[:, 2] > -0.038) & (~w_emblem_core) & (~w_emblem_ring)
    w_12h = wsv & (r_xy > 0.145) & (np.abs(wc[:, 0] - cx) < 0.016) & (wc[:, 1] > 0.155) & (wc[:, 2] > -0.035)
    w_grips = wsv & (r_xy > 0.140) & (wc[:, 2] > -0.045) & ((np.abs(ang) < 42.0) | (np.abs(ang) > 138.0)) & (~w_12h)
    w_rim_and_spokes = wsv & (~w_stalk) & (~w_paddle_L) & (~w_paddle_R) & (~w_emblem_core) & (~w_emblem_ring) & (~w_airbag) & (~w_12h) & (~w_grips)

    wheel = make_isolated_verts(wheel, w_stalk, 3)
    wheel = make_isolated_verts(wheel, w_paddle_L, 6, new_role=1)
    wheel = make_isolated_verts(wheel, w_paddle_R, 6, new_role=2)
    wheel = make_isolated_verts(wheel, w_emblem_ring, 5)
    wheel = make_isolated_verts(wheel, w_airbag, 90)
    wheel = make_isolated_verts(wheel, w_grips, 94)
    wheel = make_isolated_verts(wheel, w_rim_and_spokes, 9, new_uv_fn=wheel_carbon_uv, hero_verts_set=hero_w)
    wheel = make_isolated_verts(
        wheel, w_emblem_core, 92,
        new_uv_fn=lambda p, n: planar_tile_uv(p, n, 0.06, 0.27, 0.168, 0.292, x_range=(-0.0425, -0.0037), y_range=(0.0225, -0.0241)),
        hero_verts_set=hero_w
    )
    wheel = make_isolated_verts(
        wheel, w_12h, 90,
        new_uv_fn=lambda p, n: planar_tile_uv(p, n, 0.40, 0.70, 0.03, 0.11, x_range=(cx - 0.016, cx + 0.016), z_range=(-0.027, 0.015)),
        hero_verts_set=hero_w
    )
    wb = scrub_custom_uv_bleed(wheel, hero_w)
    print(f"Wheel built: {len(wheel['v'])} verts, {len(wheel['idx'])} tris (scrubbed {wb} non-hero bottom UVs)")

    build_svj_cockpit_atlas(ORIG_IMG, IMG_PATH)
    save_ckp4(BIN_PATH, eye, cabin, wheel, glass)
    print(f"Saved SVJ CKP4 -> {BIN_PATH} ({os.path.getsize(BIN_PATH):,} bytes)")


if __name__ == "__main__":
    process_cockpit()

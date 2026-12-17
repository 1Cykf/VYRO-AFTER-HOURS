"""Convert a GLB or binary FBX car model into the game's .car format.

    python3 tools/convert-car.py ram-trx            # one car from CARS below
    python3 tools/convert-car.py all

Writes models/<name>.car (full detail) and models/<name>-lite.car (traffic,
mirrors and the other player's car), plus a preview sheet in tools/previews/.

.car layout (little endian)
    u32  magic  827479123 -> positions / 12000, 827479124 -> positions / 10000
    f32  offset (half track), rear wheel radius, front wheel radius,
         rear axle z, front axle z (negative), tail
    body mesh, then one right-hand wheel mesh centred on its hub:
        u32 vertex count, u32 index count
        per vertex 8 x i16: position xyz, normal xyz (normalised),
                            material tag, occlusion 0-255
        u32 indices
Game space: x to the right, y up from the ground, the nose towards -z.
"""
import os
import re
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import meshio_car  # noqa: E402
import preview_car  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get("CAR_SOURCES", os.path.join(ROOT, "tools", "sources"))

# Material tags understood by the car shader (see finishColor in the bundle).
PAINT, GLASS, GLOSS_BLACK, MATTE_BLACK, METAL, CHROME, TYRE = 0, 1, 2, 3, 4, 5, 6
RED_LENS, TAIL, BRAKE, HEADLAMP, CREAM, BLUE, AMBER = 7, 8, 9, 10, 11, 12, 13
INTERIOR, RIM, CALIPER, DISC = 14, 15, 16, 17

# Per-car settings. "rules" are tried in order against "material|node name";
# the first match decides. Special values:
#   "lamp"  front half -> headlamp, rear half -> tail lamp
#   "wheel" part of a road wheel, split into tyre and rim by radius
#   "auto"  decide from the sampled texture colour and metalness
#   None    drop the triangles
CARS = {
    "ram-trx": {
        "src": "ram/FINAL_MODEL_L.fbx",
        "front": "+z", "wheelbase": 3.685, "rim": 0.58,
        "rules": [
            (r"Wheel", "wheel"),
            (r"Calliper", CALIPER),
            (r"Paint_Material", PAINT),
            (r"WindowInside|Window_Material", GLASS),
            (r"RED_GLASS", TAIL),
            (r"ORANGE_GLASS", AMBER),
            (r"LightA_Material", "lamp"),
            (r"Interior|SeatBelt|InteriorTilling", INTERIOR),
            (r"Engine", MATTE_BLACK),
            (r"Badge|ManufacturerPlate", CHROME),
            (r"Carbon", GLOSS_BLACK),
            (r"Grille[1-9]", GLOSS_BLACK),
            (r"Coloured|Base|Textured", MATTE_BLACK),
        ],
    },
    "raptor-r": {
        "src": "ford/2024_ford_f-150_raptor_r.glb",
        "front": "+z", "wheelbase": 3.693, "rim": 0.57,
        "rules": [
            (r"^tire\|", TYRE),
            (r"^Rim_T\||^material\|", RIM),
            (r"^Breaks\|", DISC),
            (r"^RaptorPaaint\|", PAINT),
            (r"^Window\||^Light_glass\|", GLASS),
            (r"^Light\|", "lamp"),
            (r"^Raptordummy_material", AMBER),
            (r"^(Int_T|Leather_Int|costuras|Metal_Int|INT_Plastic|RaptorINT_cloth|Cabin_C|Dashb|Caarbon)\|", INTERIOR),
            (r"^mirror\|", CHROME),
            (r"^Exhaust\|", METAL),
            (r"^(RaptorENG|RaptorMETAL_ENG|Raptorcaalb)", MATTE_BLACK),
            (r"^(Logo|Logo_D)\|", "auto"),
            (r"^(RaptorGrille_F|Raptorgrid_a|Raptorgrid_B|RaptorMAT|Suspension)\|", "auto"),
            (r".", "auto"),
        ],
    },
    "g700": {
        "src": "g700/G701.glb",
        "front": "+z", "wheelbase": 2.89, "rim": 0.66, "budget": (300000, 26000),
        "wheel_parts": r"^monoblock_m_",
        "front_red": GLOSS_BLACK,
        "badges": [{"c": (-0.007, 0.988, -2.383), "r": 0.097}],
        "zones": [
            # round Multibeam headlamps: LED ring, dark housing, projector in the middle
            {"c": (0.64, 0.985, -2.23), "r": 0.16, "mirror": True, "mat": r"^leather02_weave_18\.", "tag": HEADLAMP, "rmin": 0.083},
            {"c": (0.64, 0.985, -2.23), "r": 0.16, "mirror": True, "mat": r"^leather02_weave_18\.", "tag": GLOSS_BLACK, "rmin": 0.032, "rmax": 0.083},
            {"c": (0.64, 0.985, -2.23), "r": 0.16, "mirror": True, "mat": r"^leather02_weave_18\.", "tag": CHROME, "rmax": 0.032},
            {"c": (0.64, 0.985, -2.23), "r": 0.16, "mirror": True, "mat": r"^plastic5_10\.", "tag": GLOSS_BLACK},
            # wing-top indicator pods: clear lens, amber bulbs
            {"c": (0.72, 1.19, -2.08), "r": 0.08, "mirror": True, "mat": r"^leather02_weave_25\.", "tag": CREAM},
            # the domed lamp lens renders as a mirror ball; leave it out so the lamp internals show
            {"c": (0.64, 0.985, -2.23), "r": 0.16, "mirror": True, "mat": r"^ExtWindowsGlass(_0)?\.", "tag": "drop"},
        ],
        "rules": [
            (r"^Tire_Shader", TYRE),
            (r"^monoblock_m_black", GLOSS_BLACK),
            (r"^monoblock_m_(silver|chrome)", CHROME),
            (r"^monoblock_m_bolts", METAL),
            (r"^bodypaint", PAINT),
            # round LED headlamp rings, the Brabus roof light bar and fog lamps
            (r"^leather02_weave_(18|25|26)\.", HEADLAMP),
            (r"^plastic5_10\.", TAIL),
            (r"^plastic5_14\.", TAIL),
            (r"^right_wheel_0\.", DISC),
            (r"^m_carbon_a", GLOSS_BLACK),
            (r"^door_handles_0\.", GLOSS_BLACK),
            (r"^(ExtWindowsGlass|IntWindows)", GLASS),
            (r".", "auto"),
        ],
    },
}


def classify_colour(rgba, metal, rough):
    """Material tag from an sRGB albedo, for parts without a useful name."""
    r, g, b = rgba[:, 0], rgba[:, 1], rgba[:, 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    out = np.full(len(r), MATTE_BLACK)
    out[(rough < 0.35) & (lum < 0.25)] = GLOSS_BLACK
    out[(lum >= 0.25) & (sat < 0.25)] = METAL
    out[(lum >= 0.45) & (sat < 0.2) & (metal > 0.5)] = CHROME
    red = (sat > 0.45) & (r > g * 2.2) & (r > b * 2.2) & (r > 0.25)
    amber = (sat > 0.45) & (r > 0.45) & (g > r * 0.35) & (g < r * 0.8) & (b < g * 0.6)
    blue = (sat > 0.45) & (b > r * 1.6) & (b > 0.18)
    out[red] = TAIL
    out[amber] = AMBER
    out[blue] = BLUE
    return out


class COARSE:
    """Grid cell multipliers: tyre tread, cabin trim and the underside can be
    simplified harder than paint, lamps, grille and rims."""
    @staticmethod
    def get_scale(tags, P, N):
        m = np.ones(len(tags))
        m[tags == TYRE] = 2.6
        m[np.isin(tags, (INTERIOR, BLUE, CREAM))] = 2.2
        if N is not None:
            m[(P[:, 1] < 0.42) & (N[:, 1] < -0.3)] = 3.0
        m[np.isin(tags, (HEADLAMP, TAIL, BRAKE, AMBER, CHROME, RED_LENS))] = 0.6
        return m


def weld(P, N, T, tags, cell, nbins=3):
    """Cluster vertices on a grid, splitting by material and normal so
    creases and material edges stay sharp. Returns the simplified mesh."""
    key_n = np.round((N + 1) * (nbins / 2.0)).astype(np.int64) if N is not None else np.zeros((len(P), 3), np.int64)
    q = np.floor(P / (cell * COARSE.get_scale(tags, P, N))[:, None]).astype(np.int64)
    q -= q.min(0)
    key = np.stack([q[:, 0], q[:, 1], q[:, 2], key_n[:, 0], key_n[:, 1], key_n[:, 2], tags], 1)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    n = inv.max() + 1
    cnt = np.bincount(inv, minlength=n).astype(float)[:, None]
    NP = np.zeros((n, 3)); np.add.at(NP, inv, P); NP /= cnt
    NN = np.zeros((n, 3)); np.add.at(NN, inv, N if N is not None else 0);
    NT = np.zeros(n, np.int64); NT[inv] = tags
    T2 = inv[T]
    ok = (T2[:, 0] != T2[:, 1]) & (T2[:, 1] != T2[:, 2]) & (T2[:, 0] != T2[:, 2])
    T2 = T2[ok]
    # drop exact duplicate triangles
    s = np.sort(T2, 1)
    _, first = np.unique(s, axis=0, return_index=True)
    T2 = T2[np.sort(first)]
    used = np.unique(T2)
    remap = np.full(n, -1); remap[used] = np.arange(len(used))
    NP, NN, NT = NP[used], NN[used], NT[used]
    if N is None or not np.any(NN):
        NN = face_normals(NP, remap[T2])
    NN /= np.maximum(np.linalg.norm(NN, axis=1, keepdims=True), 1e-9)
    return NP, NN, remap[T2], NT


def face_normals(P, T):
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    fn = np.cross(b - a, c - a)
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, T[:, k], fn)
    return N


def reduce_to(P, N, T, tags, target, lo=0.0005, hi=0.6, nbins=3):
    """Grid weld with the finest cell that meets the triangle budget."""
    best = weld(P, N, T, tags, lo, nbins)
    if len(best[2]) <= target:
        return best
    for _ in range(14):
        mid = (lo * hi) ** 0.5
        res = weld(P, N, T, tags, mid, nbins)
        if len(res[2]) > target:
            lo = mid
        else:
            hi, best = mid, res
    if len(best[2]) > target:
        best = weld(P, N, T, tags, hi, nbins)
    return best


def occlusion(P, N, tags):
    occ = np.full(len(P), 232.0)
    occ[tags == INTERIOR] = 196
    occ[np.isin(tags, (MATTE_BLACK, GLOSS_BLACK)) & (P[:, 1] < 0.45)] = 170
    down = N[:, 1] < -0.6
    occ[down] -= 45
    return np.clip(occ, 60, 255).astype(np.int16)


def pack(P, N, T, tags, k):
    v = np.zeros((len(P), 8), np.int16)
    v[:, :3] = np.clip(np.round(P * k), -32767, 32767)
    v[:, 3:6] = np.clip(np.round(N * 32767), -32767, 32767)
    v[:, 6] = tags
    v[:, 7] = occlusion(P, N, tags)
    return struct.pack("<2I", len(v), T.size) + v.tobytes() + T.astype(np.uint32).tobytes()


DROP = -9


def convert(name, cfg, outdir):
    parts, info = meshio_car.load(os.path.join(SRC, cfg["src"]))
    P, N, T, TAG, WHEEL, LAB = [], [], [], [], [], []
    labels = []
    base = 0
    rules = [(re.compile(rx), v) for rx, v in cfg["rules"]]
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
            remap = np.full(len(p["pos"]), -1); remap[used] = np.arange(len(used))
            p = dict(p, pos=p["pos"][used], tri=remap[p["tri"]],
                     nrm=p["nrm"][used] if p["nrm"] is not None else None,
                     rgba=p["rgba"][used] if "rgba" in p else None)
            if p["rgba"] is None:
                p.pop("rgba")
        n = len(p["pos"])
        nrm = p["nrm"] if p["nrm"] is not None else np.zeros((n, 3))
        if action == "auto":
            rgba = p.get("rgba", np.full((n, 4), 0.2))
            if p.get("blend") and np.median(rgba[:, 3]) < 0.6:
                tags = np.full(n, GLASS)
            else:
                tags = classify_colour(rgba, p.get("metal", 0.0), p.get("rough", 0.5))
        elif isinstance(action, int):
            tags = np.full(n, action)
        else:
            tags = np.full(n, -1 if action == "wheel" else -2)
        P.append(p["pos"]); N.append(nrm); T.append(p["tri"] + base); TAG.append(tags)
        on_wheel = action in ("wheel",) or action in (TYRE, RIM) or bool(re.search(cfg.get("wheel_parts", "^$"), label))
        WHEEL.append(np.full(n, on_wheel))
        LAB.append(np.full(n, len(labels))); labels.append(label)
        base += n
    P = np.concatenate(P); N = np.concatenate(N); T = np.concatenate(T)
    TAG = np.concatenate(TAG); WHEEL = np.concatenate(WHEEL); LAB = np.concatenate(LAB)

    # FBX files can be Z-up; bring everything to Y-up.
    if info.get("upAxis") == 2:
        R = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
        P, N = P @ R.T, N @ R.T

    # Length runs along z.
    ext = P.max(0) - P.min(0)
    if ext[0] > ext[2]:
        R = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float)
        P, N = P @ R.T, N @ R.T

    if cfg["front"] == "+z":
        R = np.diag([-1.0, 1.0, -1.0])
        P, N = P @ R.T, N @ R.T

    # Wheels: split into four corners and measure each hub from its tyre.
    wv = WHEEL.copy()
    tyre = wv & np.isin(TAG, (TYRE, -1))
    quad = (P[:, 0] > 0).astype(int) * 2 + (P[:, 2] > np.median(P[tyre, 2])).astype(int)
    hub = {}
    for qd in range(4):
        sel = wv & (quad == qd)
        t = P[tyre & (quad == qd)]
        lo, hi = np.percentile(t, 0.2, axis=0), np.percentile(t, 99.8, axis=0)
        hub[qd] = (lo + hi) / 2, (hi[1] - lo[1]) / 2, sel
    zs = sorted([hub[q][0][2] for q in range(4)])
    wb_src = (zs[2] + zs[3]) / 2 - (zs[0] + zs[1]) / 2
    if os.environ.get('CAR_DEBUG'):
        print({q: (hub[q][0].round(4), round(hub[q][1], 4), int(hub[q][2].sum())) for q in hub}, 'wb', wb_src)
    s = cfg["wheelbase"] / wb_src
    P = P * s
    hub = {q: (c * s, r * s, sel) for q, (c, r, sel) in hub.items()}
    ground = min(c[1] - r for c, r, _ in hub.values())
    P[:, 1] -= ground
    hub = {q: (c - np.array([0, ground, 0]), r, sel) for q, (c, r, sel) in hub.items()}
    body = ~wv
    bx = float(np.mean([c[0] for c, _, _ in hub.values()]))
    bz = (P[body, 2].min() + P[body, 2].max()) / 2
    P[:, 0] -= bx; P[:, 2] -= bz
    hub = {q: (c - np.array([bx, 0, bz]), r, sel) for q, (c, r, sel) in hub.items()}

    # Lamps: front half headlamps, rear half tail lamps.
    lamp = TAG == -2
    TAG[lamp & (P[:, 2] < 0)] = HEADLAMP
    TAG[lamp & (P[:, 2] >= 0)] = TAIL
    # Red pieces in the front half are reflectors or badges, not tail lamps.
    TAG[(TAG == TAIL) & (P[:, 2] < -0.5)] = RED_LENS
    if "front_red" in cfg:
        TAG[(TAG == RED_LENS) & (P[:, 2] < -1.5) & (P[:, 1] < 1.5)] = cfg["front_red"]
    if os.environ.get("CAR_PROBE"):
        x, y, z, r = map(float, os.environ["CAR_PROBE"].split(","))
        d = np.sqrt(np.sum((P - np.array([x, y, z])) ** 2, 1)); inside = d < r
        for li in np.unique(LAB[inside]):
            m = inside & (LAB == li)
            q = P[m]
            print(f"{labels[li][:48]:48s} n={m.sum():5d} tag={np.bincount(TAG[m]+2).argmax()-2:3d} "
                  f"x {q[:,0].min():.3f}..{q[:,0].max():.3f} y {q[:,1].min():.3f}..{q[:,1].max():.3f} z {q[:,2].min():.3f}..{q[:,2].max():.3f} radial {np.hypot(q[:,0]-x,q[:,1]-y).min():.3f}..{np.hypot(q[:,0]-x,q[:,1]-y).max():.3f}")
        raise SystemExit
    # Zones: re-tag one source material inside a sphere, optionally only within
    # a radial band around the z axis through the centre (round lamps, badges).
    for zn in cfg.get("zones", []):
        rx = re.compile(zn["mat"])
        hit = np.array([bool(rx.search(l)) for l in labels])[LAB]
        for sx in ((1, -1) if zn.get("mirror") else (1,)):
            cx, cy, cz = zn["c"]; cx *= sx
            inside = np.sum((P - np.array([cx, cy, cz])) ** 2, 1) < zn["r"] ** 2
            rad = np.hypot(P[:, 0] - cx, P[:, 1] - cy)
            band = (rad >= zn.get("rmin", 0)) & (rad < zn.get("rmax", 9))
            front = P[:, 2] < zn.get("zmax", 9)
            TAG[hit & inside & band & front] = DROP if zn["tag"] == "drop" else zn["tag"]
    if (TAG == DROP).any():
        T = T[~(TAG[T] == DROP).any(1)]
        TAG[TAG == DROP] = GLOSS_BLACK

    # Wheel geometry: front-right wheel (x>0, z<0) becomes the template.
    fr = [q for q in hub if hub[q][0][0] > 0 and hub[q][0][2] < 0][0]
    rr = [q for q in hub if hub[q][0][0] > 0 and hub[q][0][2] > 0][0]
    fl = [q for q in hub if hub[q][0][0] < 0 and hub[q][0][2] < 0][0]
    rl = [q for q in hub if hub[q][0][0] < 0 and hub[q][0][2] > 0][0]
    c_fr, r_fr, sel_fr = hub[fr]
    r_rear = (hub[rr][1] + hub[rl][1]) / 2
    r_front = (hub[fr][1] + hub[fl][1]) / 2
    z_rear = (hub[rr][0][2] + hub[rl][0][2]) / 2
    z_front = (hub[fr][0][2] + hub[fl][0][2]) / 2
    offset = (hub[fr][0][0] - hub[fl][0][0] + hub[rr][0][0] - hub[rl][0][0]) / 4

    tri_w = sel_fr[T].all(1)
    WP = P - c_fr
    WP[:, 1:] *= r_rear / r_fr  # the game scales one mesh per axle from the rear radius
    rho = np.hypot(WP[:, 1], WP[:, 2])
    wtag = TAG.copy()
    split = wtag == -1
    wtag[split & (rho > cfg["rim"] * r_rear)] = TYRE
    wtag[split & (rho <= cfg["rim"] * r_rear)] = RIM
    tri_b = body[T].all(1)

    k = 1e4 if np.abs(P).max() > 2.7 else 12e3
    magic = 827479124 if k == 1e4 else 827479123
    header = struct.pack("<I6f", magic, offset, r_rear, r_front, z_rear, z_front, float(P[body, 2].max()))

    # Badges the source only has as a texture: a three-pointed star in a ring, built as
    # real chrome geometry standing just proud of the badge disc.
    for bd in cfg.get("badges", []):
        cx, cy, cz = bd["c"]; ro, ri = bd["r"], bd["r"] * 0.88
        pts, tris = [], []
        def tri(a, b, c):
            n = np.cross(np.subtract(b, a), np.subtract(c, a)); n = n / (np.linalg.norm(n) + 1e-12)
            if n[2] > 0: b, c, n = c, b, -n   # face forward (-z)
            base = len(pts); pts.extend([(a, n), (b, n), (c, n)]); tris.append((base, base + 1, base + 2))
        seg = 64
        for i in range(seg):
            a0, a1 = 2 * np.pi * i / seg, 2 * np.pi * (i + 1) / seg
            q = [(cx + r * np.cos(a), cy + r * np.sin(a), cz - 0.004) for r, a in ((ri, a0), (ro, a0), (ro, a1), (ri, a1))]
            tri(q[0], q[1], q[2]); tri(q[0], q[2], q[3])
        hub_pt = (cx, cy, cz - 0.013)
        for k_ in range(3):
            th = np.pi / 2 + k_ * 2 * np.pi / 3
            tip = (cx + ri * np.cos(th), cy + ri * np.sin(th), cz - 0.004)
            l = (cx + 0.016 * np.cos(th + np.pi / 3), cy + 0.016 * np.sin(th + np.pi / 3), cz - 0.004)
            r_ = (cx + 0.016 * np.cos(th - np.pi / 3), cy + 0.016 * np.sin(th - np.pi / 3), cz - 0.004)
            tri(tip, l, hub_pt); tri(tip, hub_pt, r_)
        n0 = len(P)
        P = np.vstack([P, np.array([q for q, _ in pts])]); N = np.vstack([N, np.array([n for _, n in pts])])
        TAG = np.concatenate([TAG, np.full(len(pts), bd.get("tag", CHROME))])
        body = np.concatenate([body, np.ones(len(pts), bool)])
        WP = np.vstack([WP, np.zeros((len(pts), 3))]); wtag = np.concatenate([wtag, np.full(len(pts), GLOSS_BLACK)])
        T = np.vstack([T, np.array(tris) + n0]); tri_b = np.concatenate([tri_b, np.ones(len(tris), bool)])
        tri_w = np.concatenate([tri_w, np.zeros(len(tris), bool)])

    def build(budget_body, budget_wheel, nbins):
        b = reduce_to(P, N, T[tri_b], TAG, budget_body, nbins=nbins)
        w = reduce_to(WP, N, T[tri_w], wtag, budget_wheel, nbins=nbins)
        return b, w

    os.makedirs(outdir, exist_ok=True)
    stats = {}
    full_b, full_w = cfg.get("budget", (150000, 9000))
    for suffix, bb, bw, nb in (("", full_b, full_w, 3), ("-lite", 14000, 1800, 1)):
        (bp, bn, bt, btag), (wp, wn, wt, wtg) = build(bb, bw, nb)
        data = header + pack(bp, bn, bt, btag, k) + pack(wp, wn, wt, wtg, k)
        path = os.path.join(outdir, name + suffix + ".car")
        open(path, "wb").write(data)
        stats[suffix or "full"] = (len(bt), len(wt), len(data))
    info = {
        "offset": round(offset, 3), "rearRadius": round(r_rear, 3), "frontRadius": round(r_front, 3),
        "rear": round(z_rear, 3), "front": round(z_front, 3),
        "nose": round(-float(P[body, 2].min()), 3), "tail": round(float(P[body, 2].max()), 3),
        "halfWidth": round(float(np.percentile(np.abs(P[body, 0]), 99.5)), 3),
        "height": round(float(P[body, 1].max()), 3), "stats": stats,
    }
    return info


if __name__ == "__main__":
    names = list(CARS) if sys.argv[1:] in ([], ["all"]) else sys.argv[1:]
    out = os.path.join(ROOT, "models")
    prev = os.path.join(ROOT, "tools", "previews")
    os.makedirs(prev, exist_ok=True)
    for n in names:
        info = convert(n, CARS[n], out)
        print(n, info)
        hdr, meshes = preview_car.read_car(os.path.join(out, n + ".car"))
        preview_car.sheet(*preview_car.assemble(hdr, meshes), os.path.join(prev, n + ".png"))

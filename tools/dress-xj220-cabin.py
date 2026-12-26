#!/usr/bin/env python3
"""Finish the Jaguar XJ220's cabin like the 1992 car's.

The converter had left everything in one dark grey, with the passenger seat, its footwell and the left door torn. After
photographs of the car this gives it cream leather over the seats, doors, console and pillars, brown carpet, a black dash
with satin panels and bright rings round the instruments, a whole passenger seat, and closed floors and sides. A
navigation screen takes the place of the cassette radio.
The cabin it starts from comes from this repository's history.

  python3 tools/dress-xj220-cabin.py
"""
import gzip
import importlib.util
import io
import os
import struct
import subprocess

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("dress", os.path.join(HERE, "dress-german-cabins.py")); dress = importlib.util.module_from_spec(spec); spec.loader.exec_module(dress)
parts, trim, VERTEX, HIDE, PLASTIC, GLOSS, METAL, CLOTH, MAP = dress.cabin_parts, dress.cabin_trim, dress.VERTEX, dress.HIDE, dress.PLASTIC, dress.GLOSS, dress.METAL, dress.CLOTH, dress.MAP
SOURCE, NAME = "72a9eef", "jaguar-xj220"
CREAM, PIPING, CARPET, BLACK, SATIN, BRIGHT, PIANO, MAT = (178, 151, 117), (92, 68, 46), (74, 54, 38), (24, 24, 26), (92, 95, 100), (208, 210, 215), (11, 11, 13), (30, 28, 27)


def groups(w):
    g = coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (w.max() + 1,) * 2); return connected_components(g, False)[1][w[:, 0]]


def loops(w, at, longest):
    """Closed edges of a panel: point rings, longest first."""
    e = np.r_[w[:, :2], w[:, 1:], w[:, [2, 0]]]; e = e[e[:, 0] != e[:, 1]]; u, n = np.unique(np.sort(e, 1), axis=0, return_counts=True); u = u[n == 1]; near = {}
    for a, b in u: near.setdefault(a, []).append(b); near.setdefault(b, []).append(a)
    out, used = [], set()
    for s in near:
        if s in used: continue
        line = [s]; used.add(s)
        while True:
            nxt = [q for q in near[line[-1]] if q not in used]
            if not nxt: break
            line.append(nxt[0]); used.add(nxt[0])
        out.append(np.array([at[i] for i in line]))
    return sorted(out, key=lambda p: -np.linalg.norm(np.diff(p, axis=0), axis=1).sum())[:longest]


def main():
    git = lambda f: subprocess.check_output(["git", "-C", ROOT, "show", f"{SOURCE}:models/{f}"]); raw = gzip.decompress(git(NAME + "-cockpit.bin")); sheet = np.array(Image.open(io.BytesIO(git(NAME + "-cockpit.webp"))).convert("RGB")); old = sheet.copy(); o, pieces = 20, []
    while o < len(raw):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8; v = np.frombuffer(raw[o:o + 16 * nv], VERTEX); o += 16 * nv; pieces.append([v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(int)]); o += 4 * ni
    at = trim.swatches(sheet, [CREAM, PIPING, CARPET, BLACK, SATIN, BRIGHT, PIANO, MAT])
    h, w = sheet.shape[:2]; a, b = (np.array([6622, 285]) / 8192 * (w, h)).astype(int) - 1, (np.array([6764, 1812]) / 8192 * (w, h)).astype(int) + 2; patch = old[a[1]:b[1], a[0]:b[0]].mean(-1); sheet[a[1]:b[1], a[0]:b[0]] = np.clip(np.array(CREAM) * (1 - .55 * np.clip(np.abs(patch - np.median(patch)) / max(np.ptp(patch) * .5, 1), 0, 1))[..., None], 0, 255)   # the name on the headrests

    v, T = pieces[0]; v = v.copy(); P = v["p"] / 12000.
    weld = np.unique(np.c_[np.round(P * 3000).astype(int), v["uv"] // 24], axis=0, return_inverse=True)[1].ravel()[T]; k = groups(weld); count = np.bincount(k); rank = np.empty(len(count), int); rank[np.argsort(-count)] = np.arange(len(count)); k = rank[k]   # panels, largest first
    body = groups(np.unique(np.round(P * 3000).astype(int), axis=0, return_inverse=True)[1].ravel()[T]); q = P[T]; mid = q.mean(1); m = v["m"][T[:, 0]].copy()
    n = body.max() + 1; lo, hi = np.full((n, 3), 9.), np.full((n, 3), -9.)
    for j in range(3): np.minimum.at(lo[:, j], body, q[..., j].min(1)); np.maximum.at(hi[:, j], body, q[..., j].max(1))
    lo, hi = lo[body], hi[body]; panel = lambda *i: np.isin(k, i); within = lambda a, b: ((lo > a) & (hi < b)).all(1)

    # ------------------------------------------------ materials, panel by panel
    seat = within((.040, .14, -.62), (.615, .96, .36)) & ~((lo[:, 1] > .45) & (hi[:, 2] < -.30)); strap = panel(116, 173); tri = v[T]; plain = trim.colours(v, T, old).mean(1) < 60
    def tint(sel, colour, finish, s=None):
        sel = sel & plain & (m >= HIDE) & (m <= CLOTH); tri["uv"][sel] = at[colour]; tri["m"][sel] = finish
        if s: tri["o"][sel] = np.clip(tri["o"][sel].astype(int) * s, 0, 255)
    label = panel(797, 827)
    tint(seat & (m == HIDE) & ~strap & ~label, CREAM, HIDE); tint(panel(5, 8, 10, 11, 14, 16, 34, 48, 58, 26, 59, 65, 63, 200, 67, 62, 18, 36, 49, 99, 160, 139, 89, 468), CREAM, HIDE)
    tint(panel(53, 152, 56, 64), CARPET, CLOTH); tint(panel(61, 236, 269), CARPET, CLOTH); tint(panel(435), MAT, CLOTH); tint(panel(3, 4, 15, 17, 45, 47, 42, 20, 9, 60, 69), BLACK, HIDE); tint(panel(57, 66, 84, 88), BLACK, PLASTIC)
    face = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); size = np.linalg.norm(face, axis=1); tint((panel(1) & (np.abs(face[:, 2]) > .45 * size)) | (panel(12) & (face[:, 0:3:2] @ [-.6, .8] > .5 * size)) | (panel(12) & (face[:, 0:3:2] @ [.6, -.8] > .5 * size)), SATIN, METAL); tint(strap, BLACK, CLOTH)

    # ------------------------------------------------ out: the torn seat and the radio
    gone = within((-.615, .14, -.62), (-.040, .96, .36)) | panel(13) | ((lo > (-.215, .610, -.760)) & (hi < (.004, .702, -.690))).all(1) & ~panel(1, 3) | ((lo[:, 0] > -9) & (mid > (-.205, .618, -.745)).all(1) & (mid < (-.002, .698, -.690)).all(1) & ~panel(1, 3, 22, 24)) | ((mid[:, :2] > (-.225, .596)).all(1) & (mid[:, :2] < (-.002, .702)).all(1) & (mid[:, 2] + .24 * mid[:, 1] > -.5560) & (mid[:, 2] < -.66) & ~panel(3, 22, 24)) | panel(31, 38, 781, 436, 907) | ((np.abs(mid - [-.33, .55, .1]) < [.27, .36, .3]).all(1) & panel(2, 40, 68, 100, 105, 827, 154, 142, 138, 595)); print("  taken out", int(gone.sum()))
    cover = seat & (m != MAP); copy = lambda sel, f: f(tri[sel].copy())
    def shift(g): g["p"][..., 0] -= int(.650 * 12000); return g
    def flip(g): g["p"][..., 0] *= -1; g["n"][..., 0] = -np.clip(g["n"][..., 0], -127, 127); return g[:, ::-1]
    more = [copy(cover, shift), copy(panel(49, 53, 435, 48, 36, 89), flip)]; every = np.concatenate([tri[~gone]] + more)
    u, i = np.unique(every.reshape(-1).view(np.dtype((np.void, 16))), return_inverse=True); v, T = u.view(VERTEX).copy(), i.reshape(-1, 3)
    def put(mesh, colour, finish, shade=235):
        nonlocal v, T; c = len(v); v, T = dress.add(v, T, mesh, at[colour], finish); v["o"][c:] = shade

    # ------------------------------------------------ piping round the seat cushions
    for j in (23, 41, 35, 70):
        for line in loops(weld[k == j], dict(zip(weld[k == j].ravel(), P[T_ := pieces[0][1][k == j].ravel()])), 1):
            line = np.r_[line, line[:1]]; keep = np.r_[True, np.linalg.norm(np.diff(line, axis=0), axis=1) > .004]; line = line[keep]
            for dx in (0, -.650): put(parts.tube(line + [dx, 0, 0], .0024, 6), PIPING, HIDE, 225)

    # ------------------------------------------------ closed floor, sides and bulkhead
    for s in (-1, 1): put(parts.box(.010, .46, 1.20, .003, 2) if 0 else parts.turn(parts.box(.010, .62, 1.18, .003, 2), (s * .832, .450, -.190)), CREAM, HIDE, 170)
    put(parts.turn(parts.box(1.50, .010, 1.75, .003, 2), (0, .1420, -.440)), CARPET, CLOTH, 150); put(parts.turn(parts.box(1.52, .66, .012, .003, 2), (0, .470, .392)), CARPET, CLOTH, 140)
    put(parts.turn(parts.box(1.44, .010, 1.30, .003, 2), (0, .600, 1.050)), BLACK, PLASTIC, 90)
    for s in (-1, 1):
        put(parts.turn(parts.box(.140, .24, .010, .003, 2), (s * .765, .620, -.800)), BLACK, HIDE, 120)
        for x in (.3145, -.3355): put(parts.turn(parts.box(.104, .120, .150, .045, 7), (x + s * .168, .326, -.090), x=-.55, z=-s * .25), CREAM, HIDE, 205)
    p = q[k == 15].reshape(-1, 3); p = p[(p[:, 0] > -.42) & (p[:, 0] < -.325)][:, 1:] - [.640, -.960]; angle = np.arctan2(p[:, 1], p[:, 0]); reach = np.hypot(p[:, 0], p[:, 1]); steps = np.radians(np.arange(-20, 131, 8))   # the shape of the dash, carried on across the gap
    R = np.array([reach[np.abs(angle - t) < .11].max() if (np.abs(angle - t) < .11).any() else np.nan for t in steps]); ok = ~np.isnan(R); R = np.polyval(np.polyfit(steps[ok], R[ok], 5), steps) - .030 * np.clip((.35 - steps) / .7, 0, 1); line = parts.spline(np.c_[.640 + (R + .001) * np.cos(steps), -.960 + (R + .001) * np.sin(steps)], 4)
    d = np.gradient(line, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]; xs = np.linspace(-.350, -.215, 4); g = np.stack([np.repeat(xs[:, None], len(line), 1), np.repeat(line[None, :, 0], 4, 0), np.repeat(line[None, :, 1], 4, 0)], -1); nn = np.zeros_like(g); nn[..., 1], nn[..., 2] = d[:, 1], -d[:, 0]
    if (nn[0] * (g[0] - [g[0, 0, 0], .640, -.960])).sum() < 0: nn = -nn
    put(parts.surface(g, nn), BLACK, HIDE, 220)

    # ------------------------------------------------ bright rings round the instruments
    turn = np.linspace(0, 2 * np.pi, 49); done = 0
    for j in range(200, 420):
        e = k == j
        if not e.any() or m[e][0] in (MAP, 24, 25): continue
        c = q[e].reshape(-1, 3); a, b = c.min(0), c.max(0); o_ = (a + b) / 2; r = (b[1] - a[1]) / 2
        if not (.018 < r < .056 and .60 < o_[1] < .78 and -.87 < o_[2] < -.58 and o_[0] > .10 and count[np.where(rank == j)[0][0]] < 60): continue
        f = c - c.mean(0); _, s, R = np.linalg.svd(f, full_matrices=False)
        if s[2] > .12 * s[0] or s[1] < .8 * s[0]: continue
        z = R[2] * np.sign(R[2] @ (np.array([.324, .906, .048]) - o_)); x = np.cross([0, 1, 0], z); x /= np.linalg.norm(x); y = np.cross(z, x); r = np.sqrt((f ** 2).sum(1)).max(); done += 1
        put(parts.tube(o_ + z * .0010 + r * .985 * (np.cos(turn)[:, None] * x + np.sin(turn)[:, None] * y), .0019 if r < .035 else .0026, 7), BRIGHT, METAL, 245)
    print("  rings", done)

    # ------------------------------------------------ navigation where the radio was
    c = q[k == 13].reshape(-1, 3); s = np.polyfit(c[:, 1], c[:, 2], 1); cx, cy, W, H = float(c[:, 0].min() + c[:, 0].max()) / 2, .6565, .196, .0880; front = max((c[:, 2] - np.polyval(s, c[:, 1])).max() - .004, 0); lean = np.arctan(s[0]); print("  radio", c.min(0).round(3), c.max(0).round(3), "slope %.2f front %.4f" % (s[0], front))
    unit = lambda mesh, up: parts.turn(mesh, (cx, cy - np.sin(lean) * up, np.polyval(s, cy) + front + np.cos(lean) * up), x=lean)
    put(unit(parts.box(W + .014, H + .014, .020, .0050, 6), .0000), PIANO, GLOSS, 235)
    e = np.array([(sx * (W / 2 + .0030) + .003 * np.cos(a), sy * (H / 2 + .0030) + .003 * np.sin(a), 0) for sx, sy, a0 in ((1, 1, 0), (-1, 1, np.pi / 2), (-1, -1, np.pi), (1, -1, 1.5 * np.pi)) for a in np.linspace(a0, a0 + np.pi / 2, 5)]); put(unit(parts.tube(np.r_[e, e[:1]], .0011, 7), .0098), BRIGHT, METAL, 245)
    g, nn, _ = parts.plate(W, H); c = len(v); put(unit((g, nn), .0108), PIANO, MAP, 255); v["uv"][c:] = np.array([[(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]], float).reshape(-1, 2) * 8192; pieces[0] = [v, T]

    # ------------------------------------------------ wheel: black leather, stitched, with a ring round the boss
    v, T = pieces[1]; v = v.copy(); v["uv"][v["m"] == HIDE] = at[BLACK]; a = np.linspace(0, 2 * np.pi, 61); w_ = v["p"][v["m"] == HIDE] / 12000.; hub = w_[np.hypot(w_[:, 0], w_[:, 1]) < .034]; z = hub[:, 2].max(); c = len(v)
    v, T = dress.add(v, T, parts.tube(np.stack([.0335 * np.cos(a), .0335 * np.sin(a), np.full(61, z + .0002)], -1), .0011, 7), at[BRIGHT], METAL); pieces[1] = [v, T]

    out = [raw[:20]]
    for v, T in pieces: u, i = np.unique(T, return_inverse=True); v = v[u]; print("  piece", len(v), len(T)); out += [struct.pack("<2I", len(v), T.size), v.tobytes(), i.reshape(-1).astype("<u4").tobytes()]
    with open(os.path.join(ROOT, "models", NAME + "-cockpit.bin"), "wb") as f: f.write(gzip.compress(b"".join(out), 9, mtime=0))
    Image.fromarray(sheet).save(os.path.join(ROOT, "models", NAME + "-cockpit.webp"), lossless=True, method=6)


if __name__ == "__main__": main()

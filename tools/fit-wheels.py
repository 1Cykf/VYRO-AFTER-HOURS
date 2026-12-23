#!/usr/bin/env python3
"""Make the steering wheels of the zip-sourced cars turn in one piece.

build-zip-cockpits.py picks the wheel out of a car by the names of its parts, so
hub plates, buttons, paddles and badges could stay behind on the dashboard. This
moves every part that sits on the wheel to the wheel, sets the tilt and centre
where the first fit was off, and stores the rim at the size it was modelled.
Cars listed in cabin_trim.py also get real materials in place of flat grey, and all get clear glass to the edge of every window
and the live map on their own centre screen.
It starts from the cockpits in this repository's history (after fit-mirrors.py),
so it can be run again at any time:  python3 tools/fit-wheels.py [car ...]

It prints the wheel's centre, tilt and grip for TRUCK_HELM in the bundle."""
import gzip
import io
import math
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cabin_trim  # noqa: E402
REV = "6d78985"
RED = 77
V = np.dtype([("p", "<i2", 3), ("n", "i1", 3), ("m", "u1"), ("uv", "<i2", 2), ("o", "u1"), ("r", "u1")])
# phi, move: a better tilt (radians) and centre (metres, in the wheel's frame).
# back: how far behind the rim a part may reach and still be on the wheel.
# reach: how far from the centre parts may lie, when the first fit missed some rim.
# mark: fill the gap at 12 o'clock with red leather (radius, thickness, half width).
# cut: hub and column are one piece; split it this far behind the rim.
# centre: slide the seat, wheel and dash this far right, to the middle of the car.
# stay, drop: a point on a part that belongs to the car, or is a torn duplicate.
CARS = {
    "charger-f9": {}, "delorean-bttf": {}, "supra-bomex": {}, "skyline-r33-lm": {},
    "bmw-m3-gtr": {"stay": [(.035, -.06)]}, "bentley-continental-gt": {}, "challenger-hellcat": {},
    "mazda-rx7-tcp": {}, "ktm-xbow-gtx": {},
    "amg-g63": {"cut": -.115, "drop": [(0, .165)], "mark": (.165, .0165, .0045)},
    "ford-bronco": {}, "apollo-evo": {}, "bentley-batur": {}, "trans-am": {},
    "aston-valour": {"phi": -.25, "reach": .235}, "peugeot-9x8": {"centre": .1531}, "land-cruiser-300": {},
    "aston-valiant": {"phi": -.255, "reach": .225}, "pagani-huayra-r-evo": {"move": (-.0095, 0)},
    "chevelle-recoil": {}, "rolls-royce-ghost": {"phi": -.245},
}


def tilt(phi):
    c, s = math.cos(phi), math.sin(phi)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def parts_of(p, T):
    """Which connected part each triangle belongs to."""
    w = np.unique(np.round(p * 4000).astype(int), axis=0, return_inverse=True)[1].reshape(-1)[T]
    g = coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (w.max() + 1,) * 2)
    return connected_components(g, False)[1][w[:, 0]]


def on_wheel(q, k, r, spec):
    """Cabin triangles (wheel frame) that turn with a rim of radius r, and those to drop."""
    n = k.max() + 1; rad = np.hypot(q[..., 0], q[..., 1]).max(1)
    def far(v, start, f): a = np.full(n, start); f.at(a, k, v); return a
    R, lo, hi = far(rad, 0., np.maximum), far(q[..., 2].min(1), 9., np.minimum), far(q[..., 2].max(1), -9., np.maximum)
    ok = ((R < spec.get("reach", r * 1.03)) & (lo > spec.get("back", -.10)) & (hi > -.045) & (hi < .13))[k]
    mid = q.mean(1); drop = np.zeros(len(q), bool)
    near = lambda at: np.where(ok, np.hypot(mid[:, 0] - at[0], mid[:, 1] - at[1]), 9.)
    for at in spec.get("stay", []): ok[k == k[near(at).argmin()]] = False
    for at in spec.get("drop", []): drop |= k == k[near(at).argmin()]
    if "cut" in spec:
        long = ((R < r * 1.06) & (lo <= -.10) & (hi > -.045) & (hi < .13))[k]
        ok |= long & (q[..., 2].mean(1) > spec["cut"])
    return ok & ~drop, drop


def read(raw):
    o = 20; out = []
    for _ in range(3):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8
        v = np.frombuffer(raw[o:o + 16 * nv], V); o += 16 * nv
        out.append((v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(np.int64))); o += 4 * ni
    return struct.unpack("<4f", raw[4:20]), out


def trim(v, T):
    used, T = np.unique(T, return_inverse=True)
    return v[used], T.reshape(-1, 3)


def fit(name):
    raw = gzip.decompress(subprocess.check_output(["git", "-C", ROOT, "show", f"{REV}:models/{name}-cockpit.bin"]))
    (x, y, z, phi), ((cv, cT), (wv, wT), glass) = read(raw); spec = CARS[name]
    c0, R0 = np.array([x, y, z]), tilt(phi); phi = spec.get("phi", phi); R = tilt(phi)
    c = c0 + R @ np.array([*spec.get("move", (0, 0)), 0.])
    rim = (wv["p"] / 12000. @ R0.T + c0 - c) @ R; rn = wv["n"] / 127. @ R0.T @ R
    r = np.hypot(rim[:, 0], rim[:, 1]).max()
    p = (cv["p"] / 12000. - c) @ R; q = p[cT]; on, drop = on_wheel(q, parts_of(cv["p"] / 12000., cT), r, spec)
    hv, hT = trim(cv, cT[on]); hub = (hv["p"] / 12000. - c) @ R; hn = hv["n"] / 127. @ R
    P, N = np.r_[rim, hub], np.r_[rn, hn]; v = np.concatenate([wv, hv]); T = np.r_[wT, hT + len(wv)]
    if "mark" in spec:
        far, thick, half = spec["mark"]; a = np.linspace(0, 2 * np.pi, 25)[:-1]; n = np.stack([0 * a, np.cos(a), np.sin(a)], 1)
        ring = np.r_[n * thick + [-half, far, 0], n * thick + [half, far, 0]]; i = np.arange(24); j = (i + 1) % 24
        g = np.zeros(48, V); g["m"] = RED; g["o"] = 255
        T = np.r_[T, len(v) + np.c_[i, j, j + 24], len(v) + np.c_[i, j + 24, i + 24]]; P, N, v = np.r_[P, ring], np.r_[N, n, n], np.concatenate([v, g])
    grip = float(np.clip((np.abs(P[:, 0]).max() - .015) / .165, .78, 1.15))
    v["p"] = np.round(P / grip * 12000); v["n"] = np.clip(np.round(N * 127), -127, 127)
    # Glass mapped to the very edge of its texture shows the black ceramic border.
    pane = glass[0].copy(); clear = np.isin(pane["m"], (26, 27))
    pane["uv"][clear] = np.clip(pane["uv"][clear], .06 * 8192, .94 * 8192); glass = (pane, glass[1])
    return raw, (*c, phi), grip, trim(cv, cT[~on & ~drop]), (v, T), glass, int(on.sum()), int(drop.sum())


def main(names):
    for name in names or CARS:
        raw, head, grip, cabin, wheel, glass, moved, dropped = fit(name)
        if name in cabin_trim.CARS:
            path = f"models/{name}-cockpit.webp"
            sheet = Image.open(io.BytesIO(subprocess.check_output(["git", "-C", ROOT, "show", f"{REV}:{path}"]))).convert("RGB")
            cabin, wheel, sheet = cabin_trim.dress(name, cabin, wheel, grip, sheet)
            Image.fromarray(sheet).save(os.path.join(ROOT, path), quality=94, method=6)
        if name in cabin_trim.SCREENS: cabin = cabin_trim.seat_map(name, *cabin)
        by = CARS[name].get("centre")
        if by:
            cabin = cabin_trim.centre(*cabin, by); head = (head[0] + by, *head[1:])
        out = raw[:4] + struct.pack("<4f", *head)
        for v, T in (cabin, wheel, glass): out += struct.pack("<2I", len(v), T.size) + v.tobytes() + T.astype("<u4").tobytes()
        with open(os.path.join(ROOT, f"models/{name}-cockpit.bin"), "wb") as f: f.write(gzip.compress(out, 9, mtime=0))
        print(f"{name}: moved {moved}, dropped {dropped}; c:[{','.join(f'{a:.4g}' for a in head[:3])}],phi:{head[3]:.3f},grip:{grip:.3f}")


if __name__ == "__main__":
    main(sys.argv[1:])

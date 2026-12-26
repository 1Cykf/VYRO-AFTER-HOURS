#!/usr/bin/env python3
"""Cut the McLaren X2's lettering out of its source file as clean, thin shapes: tools/x2-lettering.npz.

The converter sorted whole triangles by colour, which tore the sponsor names. Here every row of the artwork becomes its own
strip, laid on the panel it belongs to. finish-mclaren-x2.py puts the result on the car.

  python3 tools/x2_art.py ~/Downloads/2018_mclaren_x2.glb
"""
import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

UP, SCALE, MOVE = 3, 1.08867, np.array([.0073, .00024, .21374]); BLACK, WHITE, BLUE = 2, 11, 12
# material: size the boxes were read at, then (x0, y0, x1, y1, what counts as ink, finish)
BODY = [(118, 140, 250, 192, "dark", BLACK), (118, 474, 250, 528, "dark", BLACK), (44, 222, 88, 252, "dark", BLACK), (44, 414, 92, 444, "dark", BLACK), (132, 234, 232, 272, "dark", BLACK), (112, 394, 206, 434, "dark", BLACK), (182, 288, 252, 318, "dark", BLACK), (182, 348, 252, 378, "dark", BLACK),
        (292, 212, 356, 252, "dark", BLACK), (292, 414, 356, 452, "dark", BLACK), (645, 80, 726, 104, "dark", BLACK), (645, 154, 726, 178, "dark", BLACK), (512, 96, 556, 168, "dark", BLACK), (556, 96, 588, 168, "blue", BLUE), (588, 96, 612, 168, "dark", BLACK),
        (424, 488, 508, 542, "dark", BLACK), (586, 682, 668, 738, "dark", BLACK), (308, 674, 480, 714, "white", WHITE)]
SHEETS = {5: (790, BODY), 1: (512, [(0, 266, 205, 512, "white", None), (205, 266, 512, 512, "white", WHITE)]), 0: (512, [(66, 270, 300, 316, "white", WHITE), (104, 376, 156, 418, "white", WHITE), (360, 456, 412, 500, "white", WHITE)])}


def main(path):
    b = open(path, "rb").read(); n = struct.unpack_from("<I", b, 12)[0]; j = json.loads(b[20:20 + n]); B = b[28 + n:]; out, tags, rows, plain, kinds = [], [], [], [], []
    def acc(i):
        a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]; t = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[a["componentType"]]; k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]; w = np.dtype(t).itemsize
        return np.ndarray((a["count"], k), t, B, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride", w * k), w)).copy()
    for m in j["meshes"]:
        g = m["primitives"][0]
        if g["material"] not in SHEETS or "lights" in m["name"]: continue
        size, boxes = SHEETS[g["material"]]; im = j["images"][j["materials"][g["material"]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]]; v = j["bufferViews"][im["bufferView"]]
        im = Image.open(io.BytesIO(B[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])).convert("RGB"); W = im.size[0] * UP; a = np.asarray(im.resize((W, W), Image.BICUBIC)).astype(float) / 255; lum = a.mean(-1); kind = np.zeros((W, W), np.uint8); zone = np.zeros((W, W), bool)
        for x0, y0, x1, y1, ink, tag in boxes:
            s = np.s_[int(y0 / size * W):int(y1 / size * W), int(x0 / size * W):int(x1 / size * W)]; zone[s] = True; blue = a[..., 2] - a[..., 0] > .25; hit = {"dark": (lum < .52) & ~blue, "blue": blue, "white": a.min(-1) > .55}[ink][s]; kind[s][hit] = tag or 99
        P = acc(g["attributes"]["POSITION"]).astype(float); P = np.stack([-P[:, 0], P[:, 2], P[:, 1]], -1) * SCALE + MOVE; U = acc(g["attributes"]["TEXCOORD_0"]).astype(float) * W; count = 0
        for t in acc(g["indices"]).reshape(-1, 3):
            u, p = U[t], P[t]; u = u - np.floor(u.mean(0) / W) * W; lo, hi = np.floor(u.min(0)).astype(int), np.ceil(u.max(0)).astype(int)
            if (lo < 0).any() or (hi >= W).any() or not zone[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1].any(): continue
            d = np.linalg.det(np.stack([u[1] - u[0], u[2] - u[0]]))
            if abs(d) < 1e-6: continue
            inv = np.linalg.inv(np.stack([u[1] - u[0], u[2] - u[0]])); put = lambda x, y: p[0] + (np.array([x - u[0, 0], y - u[0, 1]]) @ inv) @ np.stack([p[1] - p[0], p[2] - p[0]])
            nrm = np.cross(p[1] - p[0], p[2] - p[0]); ln = np.linalg.norm(nrm)
            if ln < 1e-12: continue
            nrm /= ln; mid = u.mean(0).astype(int)
            for q in np.random.default_rng(1).dirichlet((1, 1, 1), max(3, int(ln * 4e4))):
                x, y = (q @ u).astype(int)
                if zone[y, x]: plain.append(q @ p); kinds.append(g["material"])
            if not kind[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1].any(): continue
            for y in range(lo[1], hi[1]):
                xs = []
                for i in range(3):
                    A, C = u[i], u[(i + 1) % 3]
                    if (A[1] <= y + .5) != (C[1] <= y + .5): xs.append(A[0] + (y + .5 - A[1]) * (C[0] - A[0]) / (C[1] - A[1]))
                if len(xs) < 2: continue
                x0, x1 = min(xs), max(xs); row = kind[y, int(x0):int(x1) + 1]
                if not row.any(): continue
                cut = np.flatnonzero(np.diff(np.r_[0, row, 0].astype(int))); edges = cut[:-1], cut[1:]
                for s, f in zip(*edges):
                    if s >= len(row) or not row[s]: continue
                    L, R = max(int(x0) + s, x0), min(int(x0) + f, x1); tag = int(row[s]); q = np.array([put(L, y), put(R, y), put(R, y + 1), put(L, y + 1)])
                    if tag == 99: tag = BLACK
                    out.append((q, nrm)); tags.append(tag); rows.append(y % 4); count += 1
        print(m["name"].split(":")[1][:40], g["material"], count, "strips")
    np.savez_compressed(os.path.join(os.path.dirname(os.path.abspath(__file__)), "x2-lettering.npz"), q=np.array([o[0] for o in out], np.float32), n=np.array([o[1] for o in out], np.float32), tag=np.array(tags, np.uint8), row=np.array(rows, np.uint8), plain=np.array(plain, np.float32), kind=np.array(kinds, np.uint8))


if __name__ == "__main__": main(os.path.expanduser(sys.argv[1]))

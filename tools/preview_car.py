"""Quick software preview of a converted .car file (or loose triangles).

python3 tools/preview_car.py models/ram-trx.car out.png
Draws side, front, rear, top and three-quarter views with simple shading,
colouring every triangle by the material tag the game shader will use.
"""
import struct
import sys

import numpy as np
from PIL import Image

TAG_RGB = {0: (150, 40, 40), 1: (70, 110, 150), 2: (25, 25, 30), 3: (55, 55, 60),
           4: (150, 155, 165), 5: (215, 215, 220), 6: (35, 35, 35), 7: (160, 20, 30),
           8: (230, 30, 40), 9: (255, 60, 60), 10: (235, 240, 255), 11: (230, 225, 200),
           12: (30, 70, 180), 13: (250, 160, 20), 14: (120, 100, 80), 15: (120, 130, 145),
           16: (200, 30, 30), 17: (100, 95, 90), 18: (40, 40, 40), 19: (20, 20, 20), 20: (130, 120, 90)}


def read_car(path):
    b = open(path, "rb").read()
    magic, = struct.unpack_from("<I", b, 0)
    k = 1e4 if magic == 827479124 else 12e3
    hdr = struct.unpack_from("<6f", b, 4)
    h = 28
    out = []
    for _ in range(2):
        p, v = struct.unpack_from("<2I", b, h); h += 8
        a = np.frombuffer(b, np.int16, p * 8, h).reshape(p, 8).astype(float); h += p * 16
        idx = np.frombuffer(b, np.uint32, v, h).reshape(-1, 3); h += v * 4
        out.append((a[:, :3] / k, a[:, 6].astype(int), idx))
    return hdr, out


def assemble(hdr, meshes):
    """Body plus four wheels placed as the game places them."""
    offset, rr, fr, rear, front, tail = hdr
    (bp, bm, bi), (wp, wm, wi) = meshes
    P, M, I = [bp], [bm], [bi]
    n = len(bp)
    for z in (rear, front):
        for c in (-1, 1):
            r = rr if z > 0 else fr
            s = r / rr
            q = wp * np.array([c, s, c * s]) + np.array([c * offset, r, z])
            P.append(q); M.append(wm)
            tri = wi + n
            I.append(tri if c > 0 else tri[:, ::-1])
            n += len(q)
    return np.concatenate(P), np.concatenate(M), np.concatenate(I)


def render(P, tags, tri, view, size=(520, 300)):
    W, H = size
    yaw, pitch = view
    cy, sy, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    R = np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]])
    R = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]) @ R
    Q = P @ R.T
    a, b, c = Q[tri[:, 0]], Q[tri[:, 1]], Q[tri[:, 2]]
    nrm = np.cross(b - a, c - a)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    light = np.abs(nrm @ np.array([0.3, 0.6, 0.74]))
    lo, hi = Q[:, :2].min(0), Q[:, :2].max(0)
    scale = 0.92 * min(W / (hi[0] - lo[0]), H / (hi[1] - lo[1]))
    mid = (lo + hi) / 2
    img = np.full((H, W, 3), 245, np.uint8)
    depth = np.full(H * W, np.inf)
    col = np.array([TAG_RGB.get(int(t), (255, 0, 255)) for t in range(64)], float)
    # sample each triangle densely enough to cover its screen area
    for (u, v) in [(x / 6, y / 6) for x in range(7) for y in range(7 - x)]:
        p = a * (1 - u - v) + b * u + c * v
        sx = ((p[:, 0] - mid[0]) * scale + W / 2).astype(int)
        sy_ = (H / 2 - (p[:, 1] - mid[1]) * scale).astype(int)
        ok = (sx >= 0) & (sx < W) & (sy_ >= 0) & (sy_ < H)
        pix = sy_[ok] * W + sx[ok]
        z = -p[ok, 2]
        order = np.argsort(-z)
        pix, z, ids = pix[order], z[order], np.nonzero(ok)[0][order]
        closer = z < depth[pix]
        pix, z, ids = pix[closer], z[closer], ids[closer]
        depth[pix] = z
        shade = (0.35 + 0.65 * light[ids])[:, None]
        img.reshape(-1, 3)[pix] = np.clip(col[tags[tri[ids, 0]]] * shade, 0, 255).astype(np.uint8)
    return img


def sheet(P, tags, tri, path):
    views = [(np.pi / 2, 0), (0, 0), (np.pi, 0), (np.pi * 0.75, 0.35), (np.pi / 2, np.pi / 2), (-np.pi * 0.25, 0.3)]
    imgs = [render(P, tags, tri, v) for v in views]
    rows = [np.concatenate(imgs[i:i + 3], 1) for i in (0, 3)]
    Image.fromarray(np.concatenate(rows, 0)).save(path)


if __name__ == "__main__":
    hdr, meshes = read_car(sys.argv[1])
    P, M, I = assemble(hdr, meshes)
    sheet(P, M, I, sys.argv[2])
    print("header", [round(x, 3) for x in hdr], "tris", len(I))

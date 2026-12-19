#!/usr/bin/env python3
"""Repair thin panels whose front and back faces were welded together.

Such a panel ends up with sideways normals, so its reflections warp into
bubbles. The hidden back face is dropped and the front is shaded smoothly.

  python3 tools/fix-doubled-panels.py models/amg-gt3.car [tag for the sun strip]
"""
import struct
import sys

import numpy as np
from scipy.spatial import cKDTree


def repair(path, strip_tag=None):
    b = open(path, "rb").read()
    k = 1e4 if struct.unpack_from("<I", b)[0] == 827479124 else 12e3
    nv, ni = struct.unpack_from("<2I", b, 28)
    V = np.frombuffer(b, "<i2", nv * 8, 36).reshape(nv, 8).copy()
    T = np.frombuffer(b, "<u4", ni, 36 + nv * 16).reshape(-1, 3).astype(np.int64)
    rest = b[36 + nv * 16 + ni * 4:]
    P, N = V[:, :3] / k, V[:, 3:6] / 32767
    f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    area = np.linalg.norm(f, axis=1)
    f /= np.maximum(area, 1e-12)[:, None]
    worst = (f[:, None] * N[T]).sum(2).min(1)
    c = P[T].mean(1)
    # A doubled panel has a twin triangle at the same place facing the other way.
    pairs = cKDTree(c).query_pairs(.0012, output_type="ndarray")
    twin = pairs[(f[pairs[:, 0]] * f[pairs[:, 1]]).sum(1) < -.95]
    twin = twin[(worst[twin] < .5).any(1)]
    # Calipers and rims must stay where they are in the list.
    fixed = np.isin(V[T, 6], (15, 16, 17)).any(1)
    twin = twin[~fixed[twin].any(1)]
    # Keep the side that looks away from the middle of the car.
    out = (f * (c - [0, .55, 0])).sum(1)
    back = np.unique(np.where(out[twin[:, 0]] < out[twin[:, 1]], twin[:, 0], twin[:, 1]))
    panel = np.unique(twin)
    panel = panel[~np.isin(panel, back)]
    if not len(panel):
        print(path, "nothing to repair"); return
    # Fresh vertices for the panel, smoothed only across its own face.
    corner = T[panel].reshape(-1)
    key, inv = np.unique(np.c_[V[corner, :3], V[corner, 6:]], axis=0, return_inverse=True)
    inv = inv.ravel()
    place, pinv = np.unique(key[:, :3], axis=0, return_inverse=True)
    n = np.zeros((len(place), 3))
    np.add.at(n, pinv.ravel()[inv], np.repeat(f[panel] * area[panel, None], 3, 0))
    n = n[pinv.ravel()]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    fresh = np.c_[key[:, :3], np.round(n * 32767), key[:, 3:]].astype("<i2")
    if strip_tag is not None:
        fresh[(fresh[:, 2] / k > -.3) & (fresh[:, 2] / k < .12) & (fresh[:, 6] == 14), 6] = strip_tag
    # New vertices go first: the game finds the calipers at the end of the list.
    T = T + len(fresh)
    T[panel] = inv.reshape(-1, 3)
    T = np.delete(T, back, 0)
    V = np.r_[fresh, V]
    with open(path, "wb") as h:
        h.write(b[:28] + struct.pack("<2I", len(V), T.size) + V.astype("<i2").tobytes() + T.astype("<u4").tobytes() + rest)
    z = c[panel][:, 2]
    print(path, f"{len(panel)} panel faces repaired, {len(back)} hidden faces dropped, z {z.min():.2f}..{z.max():.2f}")


if __name__ == "__main__":
    repair(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None)

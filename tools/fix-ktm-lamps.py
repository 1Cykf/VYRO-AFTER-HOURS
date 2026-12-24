#!/usr/bin/env python3
"""Mark the KTM X-Bow GTX's front lamps as lamps.

The source paints the whole unit as trim. The five LEDs become headlamps, and
the pane at the inner end of the unit becomes the amber indicator.

  python3 tools/fix-ktm-lamps.py models/ktm-xbow-gtx.car models/ktm-xbow-gtx-lite.car
"""
import struct
import sys

import numpy as np

CHROME, HEADLAMP, AMBER = 5, 10, 13


def read(path):
    b = open(path, "rb").read()
    k = 1e4 if struct.unpack_from("<I", b)[0] == 827479124 else 12e3
    nv, ni = struct.unpack_from("<2I", b, 28)
    V = np.frombuffer(b, "<i2", nv * 8, 36).reshape(nv, 8)
    T = np.frombuffer(b, "<u4", ni, 36 + nv * 16).reshape(-1, 3)
    c, tag = V[T][:, :, :3].mean(1) / k, V[T[:, 0], 6]
    x, y, z = np.abs(c[:, 0]), c[:, 1], c[:, 2]
    unit = np.isin(tag, (CHROME, HEADLAMP, AMBER)) & (x > .52) & (x < .82) & (y > .49) & (y < .56) & (z > -1.92) & (z < -1.74)
    return b, k, V, T, unit, x < .553, tag


def fix(path, full):
    b, k, V, T, unit, inner, tag = read(path)
    if not (tag[unit] == CHROME).any():
        print(path, "already fixed")
        return
    v = V[T[unit].reshape(-1)].copy()
    v[:, 6] = np.repeat(np.where(inner[unit], AMBER, HEADLAMP), 3)
    if not (unit & inner).any():  # the light model lost its pane: use the full one's
        _, q, W, U, u, i, _ = read(full)
        w = W[U[u & i].reshape(-1)].copy()
        w[:, :3], w[:, 6] = np.round(w[:, :3] * k / q), AMBER
        v = np.concatenate([v, w])
    # New vertices go first: the game finds the calipers at the end of the list.
    T2 = np.concatenate([np.arange(len(v)).reshape(-1, 3), T[~unit] + len(v)]).astype("<u4")
    V2 = np.concatenate([v, V]).astype("<i2")
    with open(path, "wb") as h:
        h.write(b[:28] + struct.pack("<2I", len(V2), T2.size) + V2.tobytes() + T2.tobytes() + b[36 + V.nbytes + T.nbytes:])
    print(path, (v[::3, 6] == HEADLAMP).sum(), "headlamp and", (v[::3, 6] == AMBER).sum(), "indicator triangles")


for name in sys.argv[1:]:
    fix(name, sys.argv[1])

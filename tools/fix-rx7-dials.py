#!/usr/bin/env python3
"""Make the RX-7's five instruments live: models/mazda-rx7-tcp-cockpit.bin.

The dials were a printed picture, needles and all, and the live sheet hung out
of sight behind them. Each printed face now shows its own part of that sheet
(drawn by face:"dials" in the game), so the needles move.

  python3 tools/fix-rx7-dials.py models/mazda-rx7-tcp-cockpit.bin
"""
import gzip
import struct
import sys

import numpy as np

W, H = 384 * 2.2, 384.                                    # the live sheet, as GAUGE[23].a in the game
# printed centre and radius in the 1024 px atlas -> centre and radius on the sheet
DIALS = (((66.75, 113), 61.7, (188, 192), 184), ((192.4, 113), 61.7, (542, 192), 160),
         ((37.2, 207), 33.4, (770, 64), 62), ((37.1, 277.5), 33.2, (770, 192), 62), ((37.3, 347), 33.2, (770, 320), 62))

path = sys.argv[1]; raw = gzip.decompress(open(path, "rb").read()); nv, ni = struct.unpack_from("<2I", raw, 20)
V = np.frombuffer(raw, "u1", nv * 16, 28).reshape(nv, 16).copy(); o = 28 + nv * 16; T = np.frombuffer(raw, "<u4", ni, o).reshape(-1, 3).copy(); rest = raw[o + ni * 4:]
P = np.frombuffer(V[:, :6].tobytes(), "<i2").reshape(nv, 3) / 12e3; uv = np.frombuffer(V[:, 10:14].tobytes(), "<i2").reshape(nv, 2) / 8.; m = V[:, 9]
assert (m == 5).any(), "already done"
c = P[T].mean(1); q = uv[T]; area = np.abs(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])); there = (c[:, 0] > -.62) & (c[:, 0] < -.15) & (c[:, 1] > .6) & (c[:, 2] > -.5) & (c[:, 2] < -.28) & (area > 1)
new = []; gone = np.isin(m[T[:, 0]], (5, 20))
for at, r, to, R in DIALS:
    s = there & (np.hypot(*(q - at).transpose(2, 0, 1)) < r + 2.5).all(1) & ~gone; assert s.sum() > 9, (at, s.sum())
    v = V[T[s].ravel()].copy(); w = (uv[T[s].ravel()] - at) * R / r + to
    v[:, 9] = 20; v[:, 10:14] = np.round(np.c_[w[:, 0] / W, 1 - w[:, 1] / H] * 8192).astype("<i2").view("u1").reshape(-1, 4); new.append(v); gone |= s
n = sum(map(len, new)); T = np.concatenate([T[~gone], (nv + np.arange(n)).reshape(-1, 3).astype(T.dtype)]); V = np.concatenate([V, *new])
used, T = np.unique(T, return_inverse=True); V = V[used]
with open(path, "wb") as f: f.write(gzip.compress(raw[:20] + struct.pack("<2I", len(V), T.size) + V.tobytes() + T.astype("<u4").tobytes() + rest, 9, mtime=0))
print(path, n // 3, "triangles now show the live instruments")

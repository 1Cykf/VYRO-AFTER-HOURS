"""Give every triangle of a .car file a single finish (run last, after the finish-*.py tools).

A triangle whose corners carry different material tags blends two finishes across itself and shows as a smear.
Each such triangle takes the tag most of its corners have, on corners of its own.

    python3 tools/one_finish.py models/delorean-bttf.car models/delorean-bttf-lite.car
"""
import struct
import sys

import numpy as np

for path in sys.argv[1:]:
    b = open(path, "rb").read(); out, o, fixed = [b[:28]], 28, 0
    for _ in range(2):
        n, i = struct.unpack_from("<2I", b, o); o += 8
        V = np.frombuffer(b, "<i2", n * 8, o).reshape(n, 8); o += n * 16
        T = np.frombuffer(b, "<u4", i, o).reshape(-1, 3).copy(); o += i * 4
        g = V[T, 6]; bad = np.flatnonzero((g != g[:, :1]).any(1)); g = g[bad]
        most = np.where(g[:, 1] == g[:, 2], g[:, 1], g[:, 0])
        own = V[T[bad]].copy(); own[:, :, 6] = most[:, None]
        T[bad] = n + np.arange(len(bad) * 3).reshape(-1, 3); V = np.concatenate([V, own.reshape(-1, 8)]); fixed += len(bad)
        out += [struct.pack("<2I", len(V), T.size), V.astype("<i2").tobytes(), T.astype("<u4").tobytes()]
    if fixed:
        with open(path, "wb") as h: h.write(b"".join(out) + b[o:])
    print(path, fixed, "triangles given one finish")

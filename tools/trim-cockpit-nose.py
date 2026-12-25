#!/usr/bin/env python3
"""Take the outside nose of the car out of its driver compartment.

Some compartments kept a copy of the old bumper and lamps, which showed
through the rebuilt ones from outside. The driver never sees them.

  python3 tools/trim-cockpit-nose.py models/delorean-bttf-cockpit.bin -1.86 .63

The numbers are how far forward the cut starts and the height it stays below.
"""
import gzip
import struct
import sys

import numpy as np

path, front, top = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
raw = gzip.decompress(open(path, "rb").read())
nv, ni = struct.unpack("<2I", raw[20:28])
v = np.frombuffer(raw, "u1", nv * 16, 28).reshape(nv, 16)
T = np.frombuffer(raw, "<u4", ni, 28 + nv * 16).reshape(-1, 3)
p = np.frombuffer(v[:, :6].tobytes(), "<i2").reshape(nv, 3) / 12000.
gone = (p[T][:, :, 2].max(1) < front) & (p[T][:, :, 1].max(1) < top)
used, K = np.unique(T[~gone], return_inverse=True)
out = raw[:20] + struct.pack("<2I", len(used), K.size) + v[used].tobytes() + K.astype("<u4").tobytes() + raw[28 + nv * 16 + ni * 4:]
with open(path, "wb") as f:
    f.write(gzip.compress(out, 9, mtime=0))
print(path, "removed", int(gone.sum()), "of", len(T), "triangles")

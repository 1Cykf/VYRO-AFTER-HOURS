#!/usr/bin/env python3
"""Give the 1968 Dodge Charger real indicator lamps.

Nose: round clear lamps in the two empty holes of the valance, under the
bumper. Tail: a segmented ring round a dark tunnel in each of the four red
lamps, and the clear lamp between each pair as a reversing lamp.

The light model for other cars on the road had crumpled bumpers, lamps and
plate, so it takes those from the full model. Give it first, while the full
model is still as it was:

  python3 tools/finish-charger.py models/charger-f9-lite.car models/charger-f9.car
"""
import importlib.util
import os
import struct
import sys

import numpy as np

spec = importlib.util.spec_from_file_location("gto", os.path.join(os.path.dirname(os.path.abspath(__file__)), "finish-gto.py"))
names, sys.argv = sys.argv[1:], sys.argv[:1]          # the import must not run on our files
gto = importlib.util.module_from_spec(spec); spec.loader.exec_module(gto)
GLOSS_BLACK, MATTE_BLACK, METAL, CHROME, RED_LENS, TAIL, HEADLAMP, CREAM = 2, 3, 4, 5, 7, 8, 10, 11
TAILS = ((.5195, .629), (.667, .6225))


def body(path):
    b = open(path, "rb").read(); nv, ni = struct.unpack_from("<2I", b, 28)
    return (np.frombuffer(b, "<i2", nv * 8, 36).reshape(nv, 8).copy(),
            np.frombuffer(b, "<u4", ni, 36 + nv * 16).reshape(-1, 3).astype(np.int64))


def trim_from_full(V, T, path, k):
    """Swap the trim at both ends for the full model's, on a coarser grid."""
    F, U = body(path)
    end = lambda V, T: (lambda z: (z > 2.25) | (z < -2.1))(V[T, 2].mean(1) / k) & (V[T[:, 0], 6] != 0)
    keep = T[~end(V, T)]; U = U[end(F, U)]; tag = F[U[:, 0], 6]
    parts, faces, n = [V], [keep], len(V)
    for t in np.unique(tag):
        g = (.004 if t in (RED_LENS, TAIL, HEADLAMP, CREAM) else .007 if t == CHROME else .010) * k
        ids, u = np.unique(U[tag == t], return_inverse=True); u = u.reshape(-1, 3); v = F[ids].astype(float)
        cell = np.unique(np.round(v[:, :3] / g), axis=0, return_inverse=True)[1].ravel()
        mean = np.stack([np.bincount(cell, v[:, j]) for j in range(3)], 1) / np.bincount(cell)[:, None]
        # Corners that face different ways stay apart, so edges remain crisp.
        group = np.unique(np.c_[cell, np.round(v[:, 3:6] / 32767 * 1.4)], axis=0, return_inverse=True)[1].ravel()
        size = np.bincount(group); w = np.stack([np.bincount(group, v[:, j]) / size for j in range(8)], 1)
        w[group, :3] = mean[cell]
        w[:, 3:6] *= 32767 / np.maximum(np.linalg.norm(w[:, 3:6], axis=1, keepdims=True), 1)
        q = cell[u]; ok = (q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (q[:, 0] != q[:, 2])
        f = group[u[ok]]; f = f[np.unique(np.sort(f, 1), axis=0, return_index=True)[1]]
        parts.append(np.round(w).astype("<i2")); faces.append(f + n); n += len(w)
    V, T = np.concatenate(parts), np.concatenate(faces)
    used, T = np.unique(T, return_inverse=True)
    return V[used], T.reshape(-1, 3)


def fix(path):
    lite = "-lite" in path
    b = open(path, "rb").read()
    k = 1e4 if struct.unpack_from("<I", b)[0] == 827479124 else 12e3
    nv, ni = struct.unpack_from("<2I", b, 28)
    V = np.frombuffer(b, "<i2", nv * 8, 36).reshape(nv, 8).copy()
    T = np.frombuffer(b, "<u4", ni, 36 + nv * 16).reshape(-1, 3).astype(np.int64)
    rest = b[36 + nv * 16 + ni * 4:]
    if lite and not ((V[T[:, 0], 6] == CREAM) & (V[T, 2].mean(1) / k < -2.3)).any():
        V, T = trim_from_full(V, T, path.replace("-lite", ""), k); nv = len(V)
    P, tag = V[:, :3] / k, V[T[:, 0], 6]
    c = P[T].mean(1); X = np.abs(c[:, 0])
    if ((tag == CREAM) & (c[:, 2] < -2.3)).any():
        print(path, "already finished"); return
    new = gto.Parts(k); a = np.linspace(0, 2 * np.pi, 17 if lite else 49)

    # ------------------------------------------------------------- tail
    rear = (c[:, 2] > 2.38) & (c[:, 1] > .57) & (c[:, 1] < .69) & (X > .47) & (X < .72)
    own = np.array(T)                                     # faces may share corners, so recoloured ones get their own
    extra = []
    def recolour(sel, t):
        i = np.where(sel)[0]
        v = V[T[i].ravel()].copy(); v[:, 6] = t
        own[i] = nv + sum(map(len, extra)) + np.arange(len(v)).reshape(-1, 3); extra.append(v)
    between = (X > .558) & (X < .637) & (c[:, 1] > .65)
    recolour(rear & (tag == CREAM) & between, HEADLAMP)
    recolour(rear & (tag == CREAM) & ~between, RED_LENS)
    f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); f /= np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-12)
    red = rear & (tag == TAIL)
    recolour(red & (np.abs(f[:, 2]) < .5) & (c[:, 2] > 2.411) & (c[:, 2] < 2.4565), RED_LENS)
    # Fine dark lines part the outer ring into segments.
    back = np.array([0, 0, 1.])
    for cx, cy in (() if lite else TAILS):
        ring = P[T[red & (np.hypot(c[:, 0] - cx, c[:, 1] - cy) > .031) & (c[:, 2] > 2.4565)]].reshape(-1, 3)
        fit = np.linalg.lstsq(np.c_[ring[:, :2], np.ones(len(ring))], ring[:, 2], rcond=None)[0]
        put = lambda r, w: np.stack([cx + r * np.cos(w), cy + r * np.sin(w), (cx + r * np.cos(w)) * fit[0] + (cy + r * np.sin(w)) * fit[1] + fit[2] + .0011], -1)
        for w in np.linspace(0, 2 * np.pi, 37)[:-1]:
            new.grid(put(np.array([[.0312, .0392]]), w + np.array([[-.016], [.016]])), RED_LENS, back)
        new.rod(put(np.full(48, .0352), a[:-1]), .0005, RED_LENS, back, 5, closed=True)

    # ------------------------------------------------------------- nose
    out = np.array([0, -.42, -1.]); out /= np.linalg.norm(out)
    cx, cy = .599, .2325
    lip = lambda r, up: np.stack([cx + r * np.cos(a), cy + r * np.sin(a), .057 * (cx + r * np.cos(a)) - .733 * (cy + r * np.sin(a)) - 2.249 - up], -1)
    up = np.cross([1, 0, 0], out); up /= np.linalg.norm(up)
    up *= np.sign(up[1]); heart = np.array([cx, cy, -2.377])
    lens = lambda r, h: heart + r * (np.cos(a)[:, None] * [1, 0, 0] + np.sin(a)[:, None] * up) + out * h
    R = .0375
    inward = heart - lens(R, 0) + out * .02
    new.shade = 110
    new.grid(np.stack([lip(.0425, .001), lens(.0405, .001), lens(R, -.002)]), METAL, np.stack([inward] * 3))
    new.shade = 255
    new.rod(lip(.0435, .002)[:-1], .0028, CHROME, out, 5 if lite else 8, closed=True)
    # Clear glass, dished towards the middle, with moulded rings.
    prof = [(1, 0), (.9, .003), (.62, .0045), (.34, .0035), (.02, .0035)]
    new.grid(np.stack([lens(R * q, h) for q, h in prof]), CREAM, out)
    height = lambda q: np.interp(q, [p[0] for p in prof][::-1], [p[1] for p in prof][::-1])
    new.rod(lens(R * .98, .001)[:-1], .0016, CHROME, out, 5 if lite else 7, closed=True)
    for q in (() if lite else (.84, .70, .56)):
        new.rod(lens(R * q, height(q))[:-1], .0006, METAL, out, 5, closed=True)
    # The three-pointed Dodge star on a black button.
    new.grid(np.stack([lens(R * .30, .0036), lens(R * .27, .0056), lens(R * .01, .0058)]), GLOSS_BLACK, out)
    at = lambda r, w, h: heart + r * (np.cos(w) * np.array([1, 0, 0]) + np.sin(w) * up) + out * h
    for w in (() if lite else np.radians((90, 210, 330))):
        d = [at(.0010, w, .0064), at(.0050, w + .42, .0064), at(.0088, w, .0064), at(.0050, w - .42, .0064)]
        new.grid(np.array([[d[0], d[1]], [d[3], d[2]]]), CHROME, out)

    # New vertices go first: the game finds the calipers at the end of the list.
    n = new.n
    W = np.concatenate([*new.V, *extra, V]).astype("<i2"); m = sum(map(len, extra))
    own = np.where(own >= nv, own - nv + n, own + n + m)
    U = np.concatenate([*new.T, own]).astype("<u4")
    with open(path, "wb") as h:
        h.write(b[:28] + struct.pack("<2I", len(W), U.size) + W.tobytes() + U.tobytes() + rest)
    print(path, f"{m // 3} rear faces recoloured; now {len(U)} triangles, {len(W)} vertices")


for name in names:
    fix(name)

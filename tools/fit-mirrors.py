#!/usr/bin/env python3
"""Put the live mirrors of the zip-sourced cars on the glass they were modelled with.

build-zip-cockpits.py hangs flat framed panels near the mirrors. This takes the
panels off and turns the real glass inside each housing into the live surface.
It starts from the cockpits kept in this repository's history, so it can be run
again at any time:  python3 tools/fit-mirrors.py [car ...]"""
import gzip
import os
import struct
import subprocess
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from car_sculpt import CkMesh  # noqa: E402
from classic_tub import mirror as housed, slab  # noqa: E402

REV = "0cd1df9"
IN, OUT, BLACK = 24, 25, 5
# A point on the glass of each inside (24) and door (25) mirror. The mirror on
# the other door is found by symmetry. "hang" adds an inside mirror to a car
# modelled without one; the others without use their door mirrors or screens.
CARS = {
    "charger-f9": "hang",
    "delorean-bttf": [(IN, (-.024, .998, -.189)), (OUT, (-.9, .794, -.414))],
    "supra-bomex": [(IN, (-.024, 1.078, -.153)), (OUT, (-.867, .904, -.263))],
    "skyline-r33-lm": [(IN, (.036, 1.162, -.238)), (OUT, (.883, .952, -.381))],
    "bmw-m3-gtr": [(IN, (-.051, 1.167, -.284)), (OUT, (-.895, .926, -.503))],
    "bentley-continental-gt": [(IN, (-.002, 1.223, -.376)), (OUT, (-.994, 1.047, -.453))],
    "challenger-hellcat": [(IN, (-.039, 1.176, -.394)), (OUT, (-1.021, .938, -.333))],
    "mazda-rx7-tcp": [(IN, (-.017, 1.033, -.159)), (OUT, (-.786, .869, -.211))],
    "ktm-xbow-gtx": [(OUT, (-.576, .672, -.54))],      # rear-view screens on the door sills
    "amg-g63": [(IN, (-.038, 1.662, -.457)), (OUT, (-1.02, 1.309, -.584))],
    "ford-bronco": [(IN, (-.029, 1.674, -.473)), (OUT, (-1.019, 1.421, -.598))],
    "apollo-evo": "hang",
    "bentley-batur": [(IN, (.014, 1.179, -.387)), (OUT, (-.98, 1.026, -.38))],
    "trans-am": [(OUT, (-.999, .856, -.273))],
    "aston-valour": [(IN, (-.024, 1.162, .005)), (OUT, (-.973, 1.006, -.179))],
    "peugeot-9x8": [(IN, (.021, .866, -.529)), (OUT, (-.866, .7, -.762))],
    "land-cruiser-300": [(IN, (-.016, 1.662, -.488)), (OUT, (-.993, 1.344, -.54))],
    "aston-valiant": [(IN, (-.025, 1.188, .003)), (OUT, (-.982, 1.032, -.177))],
    "pagani-huayra-r-evo": [(OUT, (-1.064, .876, -.821))],
    "chevelle-recoil": [(IN, (-.012, 1.238, -.436)), (OUT, (-.928, .991, -.559))],
    "rolls-royce-ghost": [(IN, (.044, 1.322, -.471)), (OUT, (.951, 1.2, -.579))],
}
HANG = {"charger-f9", "apollo-evo", "trans-am"}


def edges(w):
    """Triangles on each edge, for welded corners w."""
    E = defaultdict(list)
    for t, (a, b, c) in enumerate(w):
        for e in ((a, b), (b, c), (c, a)): E[min(e), max(e)].append(t)
    return E


def weld(q):
    return np.unique(np.round(q.reshape(-1, 3) * 4000).astype(int), axis=0, return_inverse=True)[1].reshape(-1, 3)


def strip(q, m):
    """Mask of the added panels: a two-triangle glass and the frame round it."""
    w = weld(q); parent = np.arange(w.max() + 1)
    def find(a):
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for a, b, c in w:
        r = find(a); parent[find(b)] = r; parent[find(c)] = r
    comp = np.array([find(a) for a in w[:, 0]]); off = np.zeros(len(q), bool)
    lo, hi = q.min(1), q.max(1)
    clo, chi = {}, {}
    for k in np.unique(comp):
        s = comp == k; clo[k], chi[k] = lo[s].min(0), hi[s].max(0)
    for surf in (IN, OUT):
        g = m == surf
        if not g.any(): continue
        p = q[g].reshape(-1, 3); c = (p.min(0) + p.max(0)) / 2
        n = np.cross(q[g][0, 1] - q[g][0, 0], q[g][0, 2] - q[g][0, 0]); n /= np.linalg.norm(n)
        u = np.cross([0, 1, 0], n); u /= np.linalg.norm(u); f = np.stack([u, np.cross(n, u), n], 1)
        l = (p - c) @ f; a, b = l.min(0) - [.014, .014, .035], l.max(0) + [.014, .014, .035]
        inside = (((q - c) @ f > a) & ((q - c) @ f < b)).all((1, 2))
        for k in np.unique(comp[inside]):
            s = comp == k
            if inside[s].all(): off |= s
        off |= g
    return off


def glass(q, seed, E, w, reach=.012):
    """Triangles of the pane under `seed`: neighbours that keep facing its way."""
    d = np.linalg.norm(q.mean(1) - seed, axis=1); t = int(np.argmin(d))
    if d[t] > reach: return None, None
    fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); area = np.linalg.norm(fn, axis=1); fn /= np.maximum(area, 1e-12)[:, None]
    got, todo = {t}, [t]
    while todo:
        k = todo.pop(); a, b, c = w[k]
        for e in ((a, b), (b, c), (c, a)):
            for j in E[min(e), max(e)]:
                if j not in got and area[j] > 1e-12 and abs(fn[j] @ fn[t]) > .955 and abs(fn[j] @ fn[k]) > .90: got.add(j); todo.append(j)
    ids = np.array(sorted(got)); s = np.sign(fn[ids] @ fn[t])
    n = (fn[ids] * (s * area[ids])[:, None]).sum(0); n /= np.linalg.norm(n)
    return ids, n * (1 if n[2] > 0 else -1)


def pane_uv(q, n):
    """The image fills the glass: left to right and bottom to top, as the driver sees it."""
    u = np.cross([0, 1, 0], n); u /= np.linalg.norm(u); v = np.cross(n, u)
    t = np.stack([q @ u, q @ v], -1); lo, hi = t.min((0, 1)), t.max((0, 1))
    return .03 + .94 * (t - lo) / (hi - lo)


def main(names):
    V = np.dtype([("p", "<i2", 3), ("n", "i1", 3), ("m", "u1"), ("uv", "<i2", 2), ("o", "u1"), ("r", "u1")])
    for name in names or CARS:
        path = f"models/{name}-cockpit.bin"
        raw = gzip.decompress(subprocess.check_output(["git", "-C", ROOT, "show", f"{REV}:{path}"]))
        nv, ni = struct.unpack("<2I", raw[20:28]); o = 28
        v = np.frombuffer(raw[o:o + 16 * nv], V); o += 16 * nv
        T = np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(np.int64); o += 4 * ni
        q = v["p"][T] / 12000.; m = v["m"][T[:, 0]]
        keep = ~strip(q, m); T, q = T[keep], q[keep]
        w = weld(q); E = edges(w); extra, note = [], []
        live = np.zeros(len(T), bool)
        spec = CARS[name] if CARS[name] != "hang" else []
        for surf, seed in spec:
            for s in (1, -1) if surf == OUT else (1,):
                ids, n = glass(q, np.array(seed) * [s, 1, 1], E, w)
                if ids is None: note.append("no twin"); continue
                assert not live[ids].any(), name
                Q = q[ids]; g = np.zeros(3 * len(ids), V)
                g["p"] = v["p"][T[ids]].reshape(-1, 3); g["n"] = np.round(n * 127); g["m"] = surf
                g["uv"] = np.round(pane_uv(Q, n).reshape(-1, 2) * 8192); g["o"] = 255
                live[ids] = True; extra.append((g, np.arange(3 * len(ids)).reshape(-1, 3)))
                size = np.ptp(Q.reshape(-1, 3), 0); note.append(f"{surf}{'' if s > 0 else ' twin'} {np.hypot(size[0], size[2]):.3f}x{size[1]:.3f}")
        T = T[~live]
        if name in HANG:
            helm = np.array(struct.unpack("<4f", raw[4:20])[:3]); a, b, c = q[:, 0], q[:, 1], q[:, 2]
            def roof(z, x=.003):
                d = (b[:, 0] - a[:, 0]) * (c[:, 2] - a[:, 2]) - (c[:, 0] - a[:, 0]) * (b[:, 2] - a[:, 2]); d = np.where(abs(d) < 1e-9, np.nan, d)
                s = ((x - a[:, 0]) * (c[:, 2] - a[:, 2]) - (c[:, 0] - a[:, 0]) * (z - a[:, 2])) / d
                t = ((b[:, 0] - a[:, 0]) * (z - a[:, 2]) - (x - a[:, 0]) * (b[:, 2] - a[:, 2])) / d
                y = a[:, 1] + s * (b[:, 1] - a[:, 1]) + t * (c[:, 1] - a[:, 1])
                y = y[(s >= 0) & (t >= 0) & (s + t <= 1) & (y > helm[1] + .27)]
                return y.min() if len(y) else None
            z = next(z for z in np.arange(helm[2] - .5, helm[2] + .6, .01) if roof(z) is not None)
            y = roof(z + .015); at = np.array([0, y - .070, z + .035]); side = np.sign(helm[0]) or -1
            ck = CkMesh(); back = housed(ck, at, slab(.205, .052, .017), yaw=.20 * side, pitch=.05, surf=IN, depth=.024, lip=.0042, shell=BLACK)
            ck.add_tube([(0, y + .004, z + .012), (0, y - .030, z + .010), back + [0, .004, .004]], .0062, BLACK, segs=10)
            blob = ck.pack(); k, h = struct.unpack("<2I", blob[:8])
            extra.append((np.frombuffer(blob[8:8 + 16 * k], V), np.frombuffer(blob[8 + 16 * k:], "<u4").reshape(-1, 3).astype(np.int64)))
            note.append(f"hung at {at.round(3)}")
        used, T = np.unique(T, return_inverse=True); verts, tris = [v[used]], [T.reshape(-1, 3)]; base = len(used)
        for g, t in extra: verts.append(g); tris.append(t + base); base += len(g)
        verts, tris = np.concatenate(verts), np.concatenate(tris)
        out = raw[:20] + struct.pack("<2I", len(verts), tris.size) + verts.tobytes() + tris.astype("<u4").tobytes() + raw[o:]
        with open(os.path.join(ROOT, path), "wb") as f: f.write(gzip.compress(out, 9, mtime=0))
        print(f"{name}: {', '.join(note)}")


if __name__ == "__main__":
    main(sys.argv[1:])

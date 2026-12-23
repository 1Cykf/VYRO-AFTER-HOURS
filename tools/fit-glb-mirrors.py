#!/usr/bin/env python3
"""Finish the mirrors of the cars build-cockpit.py makes.

That tool lights only the door mirror on the driver's side. This finds the same
glass on the other door and makes it live too, turns the inside mirrors that
were built facing the passenger towards the driver, lights the whole of the
F40's inside glass, and clears what was left hanging in the 599XX's windows.
Run it after build-cockpit.py. It skips what is already done, so it can be run
again at any time:  python3 tools/fit-glb-mirrors.py [car ...]"""
import gzip
import importlib.util
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("fit_mirrors", os.path.join(HERE, "fit-mirrors.py"))
fm = importlib.util.module_from_spec(spec); spec.loader.exec_module(fm)
IN, OUT = fm.IN, fm.OUT

V = np.dtype([("p", "<i2", 3), ("n", "i1", 3), ("m", "u1"), ("uv", "<i2", 2), ("o", "u1"), ("r", "u1")])
TWINS = ["ram-trx", "raptor-r", "g700", "aventador-svj", "wrangler", "defender-130", "ferrari-599xx", "koenigsegg-jesko",
         "viper-acr", "corvette-c8", "ferrari-f40-lm", "lamborghini-veneno", "aston-db5"]
TURN = {"wrangler", "defender-130", "koenigsegg-jesko"}
INSIDE = {"ferrari-f40-lm": (-.024, 1.036, -.149)}


def parts(w):
    """The connected piece each triangle belongs to."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    g = coo_matrix((np.ones(len(w) * 2), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (w.max() + 1,) * 2)
    return connected_components(g, False)[1][w[:, 0]]


def clear(q, w):
    """The 599XX: window fasteners with no window round them, and the sun strip's corners and lower edge."""
    k = parts(w); c = q.mean(1); off = np.zeros(len(q), bool)
    for j in np.unique(k):
        s = k == j; v = q[s].reshape(-1, 3); lo, hi = v.min(0), v.max(0)
        x = np.abs(v[:, 0])
        if (hi - lo).max() < .05 and x.min() > .64 and lo[1] > .8 and lo[2] > -.25 and hi[2] < 1.1: off |= s
    main = k == np.bincount(k[(c[:, 1] > 1.05) & (c[:, 2] < -.1) & (np.abs(c[:, 0]) < .56)]).argmax()
    return off | main & (np.abs(c[:, 0]) < .62) & (c[:, 1] > 1.05) & (c[:, 1] < 1.2) & (c[:, 2] < .06)


def main(names):
    for name in names or TWINS:
        path = f"models/{name}-cockpit.bin"
        raw = gzip.decompress(open(os.path.join(ROOT, path), "rb").read())
        nv, ni = struct.unpack("<2I", raw[20:28]); o = 28
        v = np.frombuffer(raw[o:o + 16 * nv], V).copy(); o += 16 * nv
        T = np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(np.int64); o += 4 * ni
        q = v["p"][T] / 12000.; w = fm.weld(q); note = []
        if name == "ferrari-599xx":
            off = clear(q, w); T, q = T[~off], q[~off]; w = fm.weld(q); note.append(f"cleared {off.sum()}")
        m = v["m"][T[:, 0]]; g = np.where(m == IN)[0]
        if name in TURN and np.cross(q[g[0], 1] - q[g[0], 0], q[g[0], 2] - q[g[0], 0]) @ [1, 0, 0] > 0:
            # shell, glass and stalk, mirrored about the middle of the shell
            g = q[m == IN].reshape(-1, 3); c = (g.min(0) + g.max(0)) / 2; k = parts(w); body = np.zeros(len(T), bool)
            for j in np.unique(k):
                s = k == j; b = q[s].reshape(-1, 3)
                if (np.abs(b - c) < [.16, .13, .11]).all(): body |= s
            ids = np.unique(T[body]); T[body] = T[body][:, ::-1]
            p = v["p"][ids]; p[:, 0] = np.round(2 * c[0] * 12000) - p[:, 0]; v["p"][ids] = p
            n = v["n"][ids]; n[:, 0] = -n[:, 0]; v["n"][ids] = n
            glass = ids[v["m"][ids] == IN]; uv = v["uv"][glass]; uv[:, 0] = uv[:, 0].max() + uv[:, 0].min() - uv[:, 0]; v["uv"][glass] = uv
            q = v["p"][T] / 12000.; w = fm.weld(q); note.append(f"turned {body.sum()}")
        m = v["m"][T[:, 0]]; E = fm.edges(w); live = np.zeros(len(T), bool); extra = []

        def light(surf, seed, reach=.02):
            ids, n = fm.glass(q, np.array(seed), E, w, reach)
            assert ids is not None, (name, surf)
            Q = q[ids]; g = np.zeros(3 * len(ids), V)
            g["p"] = v["p"][T[ids]].reshape(-1, 3); g["n"] = np.round(n * 127); g["m"] = surf
            g["uv"] = np.round(fm.pane_uv(Q, n).reshape(-1, 2) * 8192); g["o"] = 255
            live[ids] = True; extra.append((g, np.arange(3 * len(ids)).reshape(-1, 3)))
            size = np.ptp(Q.reshape(-1, 3), 0); note.append(f"{surf} {len(ids)}t {np.hypot(size[0], size[2]):.3f}x{size[1]:.3f}")

        door = m == OUT
        both = (q[door][..., 0] > 0).any() and (q[door][..., 0] < 0).any()
        pane = q[door]; b = pane.reshape(-1, 3); c = (b.min(0) + b.max(0)) / 2
        size = np.ptp(b, 0); note.append(f"was {np.hypot(size[0], size[2]):.3f}x{size[1]:.3f}")
        mid = pane.mean(1)
        if not both: light(OUT, mid[np.linalg.norm(mid - c, axis=1).argmin()] * [-1, 1, 1])
        if name in INSIDE and not both: light(IN, INSIDE[name])
        if not extra and not note[:-1]: print(f"{name}: already done"); continue
        T = T[~live]; used, T = np.unique(T, return_inverse=True); verts, tris, base = [v[used]], [T.reshape(-1, 3)], len(used)
        for g, t in extra: verts.append(g); tris.append(t + base); base += len(g)
        verts, tris = np.concatenate(verts), np.concatenate(tris)
        out = raw[:20] + struct.pack("<2I", len(verts), tris.size) + verts.tobytes() + tris.astype("<u4").tobytes() + raw[o:]
        with open(os.path.join(ROOT, path), "wb") as f: f.write(gzip.compress(out, 9, mtime=0))
        print(f"{name}: {', '.join(note)}")


if __name__ == "__main__":
    main(sys.argv[1:])

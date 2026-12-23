"""Cut what a car only has as a picture into geometry. The car shader colours by
material tag, so badges, lettering, mesh grilles and tyre logos have to be
triangles: a triangle splits wherever the picture changes under it."""
import numpy as np
from scipy import ndimage

GRID = np.array([(a, b, 6 - a - b) for a in range(7) for b in range(7 - a)], float) / 6


def look(codes, uv):
    h, w = codes.shape
    u = uv % 1
    return codes[np.minimum((u[..., 1] * h).astype(int), h - 1), np.minimum((u[..., 0] * w).astype(int), w - 1)]


def cut(p, codes, edge, where=None, coarse=None):
    """Triangle soup of a part, split at colour changes down to `edge` (in the
    part's own units). Returns the part and a code for every vertex; triangles
    whose centre fails `where` stay whole and get 99. `coarse` is the largest
    piece that may pass as one colour, for thin lettering on a big panel."""
    n = p["nrm"] if p["nrm"] is not None else np.zeros_like(p["pos"])
    V = np.concatenate([p["pos"], n, p["uv"]], 1).astype(float)[p["tri"]]
    done, tags = [], []
    if where is not None:
        on = where(V[:, :, :3].mean(1))
        done.append(V[~on]); tags.append(np.full((~on).sum(), 99)); V = V[on]
    for _ in range(14):
        seen = look(codes, np.einsum("gk,tkc->tgc", GRID, V[:, :, 6:8]))
        side = np.linalg.norm(V[:, [1, 2, 0], :3] - V[:, [0, 1, 2], :3], axis=2)
        leaf = ((seen == seen[:, :1]).all(1) & (side.max(1) < (coarse or np.inf))) | (side.max(1) < edge)
        s = np.sort(seen[leaf], 1)
        done.append(V[leaf])
        tags.append(np.array([np.bincount(r).argmax() for r in s], int) if len(s) else np.zeros(0, int))
        V, side = V[~leaf], side[~leaf]
        if not len(V):
            break
        k = side.argmax(1); i = np.arange(len(V))      # halve the longest side
        a, b, c = V[i, k], V[i, (k + 1) % 3], V[i, (k + 2) % 3]
        m = (a + b) / 2
        V = np.concatenate([np.stack([a, m, c], 1), np.stack([m, b, c], 1)])
    else:
        done.append(V); tags.append(look(codes, V[:, :, 6:8].mean(1)))
    Q = np.concatenate(done).reshape(-1, 8); t = np.repeat(np.concatenate(tags), 3)
    q = dict(p, pos=Q[:, :3], nrm=Q[:, 3:6], uv=Q[:, 6:8], tri=np.arange(len(Q)).reshape(-1, 3))
    return q, t


def raised(normal, flat=26):
    """Shapes that stand out in a normal map, filled in."""
    n = np.asarray(normal.convert("RGB"), float)
    edge = np.abs(n[..., :2] - 128).max(2) > flat
    return ndimage.binary_fill_holes(ndimage.binary_closing(edge, iterations=1))

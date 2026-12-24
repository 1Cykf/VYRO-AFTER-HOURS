#!/usr/bin/env python3
"""Put crisp lights behind the lamp covers of models/ram-trx.car, after convert-car.py.

    python3 tools/finish-trx.py

The source only has blurred pictures of them. Each light is a slice of the
lamp's own cover, set a little way behind it, so it follows the curve exactly."""
import importlib.util
import os

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("lamps", os.path.join(HERE, "repair-m3-gtr.py"))
m3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m3)
GLOSS_BLACK, CHROME, TAIL, HEADLAMP, CREAM, AMBER, CLEAR, SMOKED, HOLLOW = 2, 5, 8, 10, 11, 13, 23, 26, 27
LIT = 231   # marks what this script added


def tail_lights(V, fine):
    """The lamp seen from inside: rays outwards at every height and angle find
    its outer face. The lights are cut from a smooth sheet a little behind it."""
    ny, na = (41, 61) if fine else (13, 13)
    ys, an = np.linspace(V[..., 1].min(), V[..., 1].max(), ny), np.linspace(-.12, 1.5, na); o = np.array([.80, 0, 2.60])
    a, e1, e2 = V[:, 0], V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]; far = np.full((ny, na), np.nan)
    for j, w in enumerate(an):
        d = np.array([np.sin(w), 0, np.cos(w)]); h = np.cross(d, e2); det = (e1 * h).sum(1); det = np.where(np.abs(det) < 1e-12, np.nan, det)
        for i, y in enumerate(ys):
            r = o + [0, y, 0] - a; u = (r * h).sum(1) / det; k = np.cross(r, e1); v = k @ d / det; t = (e2 * k).sum(1) / det
            ok = (u >= 0) & (v >= 0) & (u + v <= 1) & (t > .02)
            if ok.any(): far[i, j] = t[ok].max()
    lit = seen = ~np.isnan(far)
    if fine: lit = ndimage.binary_opening(lit); lit = np.maximum.accumulate(lit, 1) & np.maximum.accumulate(lit[:, ::-1], 1)[:, ::-1]   # no gaps in a row
    near = ndimage.distance_transform_edt(~seen, return_distances=False, return_indices=True); far = ndimage.median_filter(far[tuple(near)], 5 if fine else 1)
    far = ndimage.gaussian_filter(far, 1.5 if fine else .5)
    pos = lambda back: np.stack([o[0] + (far - back) * np.sin(an), np.tile(ys[:, None], na), o[2] + (far - back) * np.cos(an)], 2)
    F = pos(0); du, dv = np.gradient(F, axis=1), np.gradient(F, axis=0); N = np.cross(dv, du); N /= np.linalg.norm(N, axis=2, keepdims=True); N *= np.sign((N * (F - [o[0], 0, o[2]]) * [1, 0, 1]).sum(2))[..., None]
    step = float(np.linalg.norm(du, axis=2)[lit].mean()); inset = ndimage.gaussian_filter(ndimage.distance_transform_edt(np.pad(lit, 1), (ys[1] - ys[0], step))[1:-1, 1:-1], .8 if fine else 0)
    wrap = np.cumsum(np.linalg.norm(du, axis=2), 1)
    ij = np.arange(ny * na).reshape(ny, na); quads = np.concatenate([np.stack([ij[:-1, :-1], ij[:-1, 1:], ij[1:, 1:]], -1).reshape(-1, 3), np.stack([ij[:-1, :-1], ij[1:, 1:], ij[1:, :-1]], -1).reshape(-1, 3)]); quads = quads[lit.ravel()[quads].any(1)]
    def sheet(back): return list(np.concatenate([F - N * back, N, inset[..., None], wrap[..., None]], 2).reshape(-1, 8)[quads])
    def keep(tris, f): return [k for t in tris for k in m3.cut6(t, -f(t))[0]]
    def band(tris, f, lo, hi): return keep(keep(tris, lambda t: f(t) - lo), lambda t: hi - f(t))
    ins, y = (lambda t: t[:, 6]), (lambda t: t[:, 1]); out = [(t, HOLLOW) for t in keep(sheet(.020), lambda t: ins(t) - .001)]; face = sheet(.007)
    out += [(t, TAIL) for t in band(face, ins, .013, .023)]                      # one light guide all round
    inner = keep(face, lambda t: ins(t) - .034); lo, hi = ys[0] + .040, ys[-1] - .040; h = (hi - lo - .020) / 3
    for k, (code, n) in enumerate(((TAIL, 5), (HEADLAMP, 1), (AMBER, 5))):       # red below, reversing lamp, indicator above
        a = lo + k * (h + .010); p = h / n if fine else h
        for i in range(n if fine else 1): out += [(t, code) for t in band(inner, y, a + i * p + .0016 * (n > 1), a + (i + 1) * p - .0016 * (n > 1))]
    return out


def finish(path, fine):
    head, q, parts = m3.read(path); g, T = parts[0]
    if np.isin(g[:, 7], (LIT,)).any(): raise SystemExit(path + " has its lights already; run convert-car.py first")
    P = g[:, :3] / q
    # The dark back of each tail lamp has ridges that would cut through the lights:
    # a smooth one takes its place. The headlamp's lid moves back a little.
    T = T[~((g[T, 6] == HOLLOW).all(1) & (P[T][:, :, 2] > 2.5).all(1) & (P[T][:, :, 1] < 1.45).all(1))]; lid = (g[:, 6] == GLOSS_BLACK) & (P[:, 2] < -2.3) & (P[:, 1] > 1.165) & (np.abs(P[:, 0]) > .6) & (np.abs(P[:, 0]) < .95)
    P[lid, 2] += .022
    g = g.copy(); g[:, :3] = np.round(P * q); N = g[:, 3:6] / 32767; tag = g[T[:, 0], 6]; c = P[T].mean(1); fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); rows = []
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
    out = np.abs(np.sign(c[:, 0]) * fn[:, 0] * .35 + np.sign(c[:, 2]) * fn[:, 2]) > .15   # not the rims of the covers
    for side in (1, -1):
        def cover(on): return [np.hstack([P[T[i]] * [side, 1, 1], N[T[i]] * [side, 1, 1]]) for i in np.where(on & out & (c[:, 0] * side > .5))[0]]
        def keep(tris, f):
            r = []
            for t in tris: r += m3.cut6(t, -f(t[:, :3]))[0]
            return r
        def add(tris, code, sink):
            for t in tris:
                v = t.copy(); v[:, 3:] /= np.maximum(np.linalg.norm(v[:, 3:], axis=1, keepdims=True), 1e-9); v[:, 3:] *= np.where(v[:, 3] * .35 + v[:, 5] * np.sign(v[:, 2]) < 0, -1, 1)[:, None]; v[:, :3] -= v[:, 3:] * sink
                rows.append(np.round(np.hstack([v[:, :3] * [side, 1, 1] * q, v[:, 3:] * [side, 1, 1] * 32767, np.full((3, 1), code), np.full((3, 1), LIT)])))
        between = lambda f, a, b: lambda p: np.minimum(f(p) - a, b - f(p))
        x, y = (lambda p: p[:, 0]), (lambda p: p[:, 1])
        # Tail lamp: clean lights on the measured outer face of its nested covers.
        red = cover(((tag == SMOKED) | (tag == CLEAR)) & (c[:, 2] > 2.5) & (c[:, 1] < 1.45) & (c[:, 1] > .95))
        for t, code in tail_lights(np.array(red)[:, :, :3], fine): rows.append(np.round(np.hstack([t[:, :3] * [side, 1, 1] * q, t[:, 3:6] * [side, 1, 1] * 32767, np.full((3, 1), code), np.full((3, 1), LIT)])))
        # Headlamp: a white strip under the upper edge; it turns amber with the indicator.
        glass = cover((tag == CLEAR) & (c[:, 2] < -2.3) & (c[:, 1] > 1.0)); v = np.array(glass).reshape(-1, 6)[:, :3]; ks = np.array([k for k in np.linspace(.60, .94, 12) if (np.abs(v[:, 0] - k) < .03).any()])
        if len(ks) < 2: continue                                                  # the far model has no glass here
        top = np.array([v[np.abs(v[:, 0] - k) < .03, 1].max() for k in ks]); line = np.polyfit(ks, top, 1); below = lambda p: np.polyval(line, p[:, 0]) - p[:, 1]
        add(keep(keep(glass, between(below, .010, .0225)), between(x, .632, .908)), CREAM, .0015)
        add(keep(keep(glass, between(below, .0250, .0275)), between(x, .60, .94)), CHROME, .002)
    print(path, "lights", len(rows))
    add_, inv = np.unique(np.concatenate(rows).astype(np.int16), axis=0, return_inverse=True); f = inv.ravel().reshape(-1, 3)
    a = add_[f][:, :, :3].astype(float); n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); ok = np.linalg.norm(n, axis=1) > 1
    back = (n * add_[f][:, :, 3:6].astype(float).mean(1)).sum(1) < 0; f[back] = f[back][:, ::-1]
    parts[0] = (np.vstack([add_, g]), np.vstack([f[ok], T + len(add_)])); m3.write(path, head, parts)


if __name__ == "__main__":
    models = os.path.join(os.path.dirname(HERE), "models")
    finish(os.path.join(models, "ram-trx.car"), True); finish(os.path.join(models, "ram-trx-lite.car"), False)

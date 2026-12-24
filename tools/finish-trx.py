#!/usr/bin/env python3
"""Put crisp lights behind the lamp covers of models/ram-trx.car, after convert-car.py.

    python3 tools/finish-trx.py

The source only has blurred pictures of them. Each light is a slice of the
lamp's own cover, set a little way behind it, so it follows the curve exactly."""
import importlib.util
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("lamps", os.path.join(HERE, "repair-m3-gtr.py"))
m3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m3)
GLOSS_BLACK, CHROME, TAIL, HEADLAMP, CREAM, AMBER, CLEAR, SMOKED, HOLLOW = 2, 5, 8, 10, 11, 13, 23, 26, 27
LIT = 231   # marks what this script added


def finish(path, fine):
    head, q, parts = m3.read(path); g, T = parts[0]
    if np.isin(g[:, 7], (LIT,)).any(): raise SystemExit(path + " has its lights already; run convert-car.py first")
    P = g[:, :3] / q
    # Set the dark back of each lamp a little deeper, to leave room for the lights.
    rear = (g[:, 6] == HOLLOW) & (P[:, 2] > 2.5) & (P[:, 1] < 1.45); lid = (g[:, 6] == GLOSS_BLACK) & (P[:, 2] < -2.3) & (P[:, 1] > 1.165) & (np.abs(P[:, 0]) > .6) & (np.abs(P[:, 0]) < .95)
    P[rear] -= np.stack([np.sign(P[rear, 0]) * .014, P[rear, 0] * 0, P[rear, 0] * 0 + .018], 1); P[lid, 2] += .022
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
        # Tail lamp. `u` runs round the corner of the car, `inset` from the edge.
        u = lambda p: (p[:, 0] - .80) + np.maximum(0, 2.87 - p[:, 2]); red = cover((tag == SMOKED) & (c[:, 2] > 2.5) & (c[:, 1] < 1.45))
        v = np.array(red)[:, :, :3].reshape(-1, 3); y0, y1, u1 = v[:, 1].min(), v[:, 1].max(), min(u(v).max(), .24)
        inset = lambda p: np.minimum(np.minimum(p[:, 1] - y0, y1 - p[:, 1]), np.minimum(u(p), u1 - u(p)))
        add(keep(red, between(inset, .016, .029)), TAIL, .006)                      # one light guide all round
        inner = keep(red, lambda p: inset(p) - .042); a, b = y0 + .044, y1 - .044; h = (b - a - .024) / 3
        for k, (code, n) in enumerate(((TAIL, 7), (HEADLAMP, 1), (AMBER, 5))):    # red below, reversing lamp, indicator above
            lo = a + k * (h + .012); block = keep(inner, between(y, lo, lo + h)); pitch = h / n
            if not fine: add(block, code, .007); continue
            for i in range(n): add(keep(block, between(y, lo + i * pitch + .0012 * (n > 1), lo + (i + 1) * pitch - .0012 * (n > 1))), code, .007)
        # Headlamp: a white strip under the upper edge; it turns amber with the indicator.
        glass = cover((tag == CLEAR) & (c[:, 2] < -2.3) & (c[:, 1] > 1.0)); v = np.array(glass).reshape(-1, 6)[:, :3]; ks = np.array([k for k in np.linspace(.60, .94, 12) if (np.abs(v[:, 0] - k) < .03).any()])
        if len(ks) < 2: continue                                                  # the far model has no glass here
        top = np.array([v[np.abs(v[:, 0] - k) < .03, 1].max() for k in ks]); line = np.polyfit(ks, top, 1); below = lambda p: np.polyval(line, p[:, 0]) - p[:, 1]
        add(keep(keep(glass, between(below, .010, .0225)), between(x, .632, .908)), CREAM, .005)
        add(keep(keep(glass, between(below, .0250, .0275)), between(x, .60, .94)), CHROME, .007)
    print(path, "lights", len(rows))
    add_, inv = np.unique(np.concatenate(rows).astype(np.int16), axis=0, return_inverse=True); f = inv.ravel().reshape(-1, 3)
    a = add_[f][:, :, :3].astype(float); n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); ok = np.linalg.norm(n, axis=1) > 1
    back = (n * add_[f][:, :, 3:6].astype(float).mean(1)).sum(1) < 0; f[back] = f[back][:, ::-1]
    parts[0] = (np.vstack([add_, g]), np.vstack([f[ok], T + len(add_)])); m3.write(path, head, parts)


if __name__ == "__main__":
    models = os.path.join(os.path.dirname(HERE), "models")
    finish(os.path.join(models, "ram-trx.car"), True); finish(os.path.join(models, "ram-trx-lite.car"), False)

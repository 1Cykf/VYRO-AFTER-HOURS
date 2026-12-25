#!/usr/bin/env python3
"""Finish the Pagani Huayra R Evo Roadster's nose and tail.

After the maker's photographs: a projector tucked into each carbon eye with a white
ring (the outer one turns amber), a clean oval badge and painted centre keel; at the
rear red light guides round a dark hollow, whose outer leg turns amber, an LED
rain lamp that brightens with the brakes, satin exhausts with thin lips, black engine
bay, painted side plates and PAGANI on the wing. The carbon rings beside the wheels
now belong to the wheels. The light model is made from the full one.

  python3 tools/finish-huayra-r-evo.py models/pagani-huayra-r-evo-lite.car models/pagani-huayra-r-evo.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import (BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL, ellipse, finish)  # noqa: E402
spec = importlib.util.spec_from_file_location("apollo", os.path.join(HERE, "finish-apollo.py")); apollo = importlib.util.module_from_spec(spec); spec.loader.exec_module(apollo)
CARBON = 14
HUB, FRONT, REAR = .85487, (.33439, -1.47063), (.35675, 1.32437)           # wheel: distance from the middle; tyre radius and z of each axle


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b; right = e.c[:, 0] > 0
    f = np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]); lit = e.V[e.T, 3:6].sum(1); f *= np.where((f * lit).sum(1) < 0, -1, 1)[:, None]; n = f / np.maximum(np.linalg.norm(f, axis=1), 1e-12)[:, None]; side = n[:, 0] * np.sign(e.c[:, 0])

    # ------------------------------------------------ the carbon rings turn with the wheels
    ring = lambda axle: of(CARBON) & (e.X > .95) & (np.hypot(e.Q[..., 1] - axle[0], e.Q[..., 2] - axle[1]).max(1) < .29); a, b = ring(FRONT), ring(REAR); print("   wheel rings", int(a.sum()), int(b.sum()))
    keep, i = np.unique(e.T[a & right], return_inverse=True); w = e.V[keep].copy(); p = w[:, :3] / e.k; m = (p.max(0) + p.min(0)) / 2; p = (p - [HUB, m[1], m[2]]) * [1, REAR[0] / FRONT[0], REAR[0] / FRONT[0]]; w[:, :3] = np.round(p * e.k)
    if not lite: e.wheel = w, i.reshape(-1, 3)
    e.drop |= a | b

    # ------------------------------------------------ headlamps
    paint = apollo.lookup(e.Q[of(PAINT) & right & box(.52, .95, .42, .76, -2.3, -1.6)], -1)
    for cx, cy, z0 in ((.6660, .5830, -1.9990), (.7915, .5980, -1.9570)):
        near = np.hypot(e.X - cx, e.y - cy) < .048; e.drop |= near & (e.z < -1.86) & (e.z > -2.03) & of(METAL, CHROME, GLOSS_BLACK, MATTE_BLACK)
        at = e.at(lambda x, y: z0 + 0 * (np.asarray(x) + np.asarray(y)), OUT); o = lambda R, k=96: ellipse(cx, cy, R, R, many(20, k)); a = np.linspace(0, 2 * np.pi, many(21, 97)); c, s = np.cos(a), np.sin(a)
        shade(60); new.grid(np.stack([at(cx + r * c, cy + r * s, u) for r, u in ((.0480, -.040), (.0370, -.012), (.0345, 0.))]), GLOSS_BLACK, OUT); shade(255)
        e.rim(o(.0345), at, 0, .0014, METAL, OUT); t = np.linspace(0, np.pi, many(4, 9))[:, None]; new.grid(at(cx + (.0288 + .0050 * np.cos(t)) * c, cy + (.0288 + .0050 * np.cos(t)) * s, -.002 + .0040 * np.sin(t)), CREAM, OUT)      # running light
        e.rim(o(.0232), at, -.001, .0014, CHROME, OUT); shade(150); e.dish(o(.0228), (cx, cy), at, .012, METAL, OUT, 6, .003); shade(255); e.dome(cx, cy, .0165, .0165, at, -.013, .0110, HEADLAMP, OUT, many(11, 41)); e.rim(o(.0175, 64), at, -.011, .0011, CHROME, OUT)
        if lite: continue
        l = e.opening(box(.52, .95, .42, .76, -2.3, -1.6), cx, cy, .13, 160); d = l - [cx, cy]; q = l + d / np.linalg.norm(d, axis=1)[:, None] * .004; z = paint(q); ok = z < 0
        if ok.sum() > 80:                                                                        # a thin seal where the carbon meets the paint
            z = np.interp(np.arange(len(z)), np.flatnonzero(ok), z[ok], period=len(z)); g = np.exp(-np.linspace(-2, 2, 7) ** 2); g /= g.sum(); sm = lambda v: np.convolve(np.r_[v[-3:], v, v[:3]], g, "valid"); new.rod(np.c_[sm(l[:, 0]), sm(l[:, 1]), sm(z) - .0002], .0016, GLOSS_BLACK, OUT, 8, closed=True)

    # ------------------------------------------------ nose: dark ducts, painted keel, badge
    e.recolour(of(METAL) & box(0, .47, .17, .40, -2.4, -1.75), MATTE_BLACK, 90); e.recolour(of(CARBON) & box(0, .16, .19, .34, -2.48, -2.2) & (side > .35) & (e.X < .07), PAINT)
    old = of(CHROME) & box(0, .06, .67, .70, -1.76, -1.69); q = e.Q[old].reshape(-1, 3); g = np.linalg.lstsq(np.c_[np.ones(len(q)), q[:, 2], q[:, 0] ** 2], q[:, 1], rcond=None)[0]; zc = (q[:, 2].min() + q[:, 2].max()) / 2; k = 1 / np.hypot(1, g[1]); up3 = np.array([0, k, -k * g[1]])
    face = lambda x, s, up=0.: (lambda x, z, up: np.stack([x, g[0] + g[1] * z + g[2] * x ** 2 + up * k, z - up * k * g[1]], -1))(*np.broadcast_arrays(-np.asarray(x, float), zc + np.asarray(s, float), np.asarray(up, float)))
    e.drop |= old; a = np.linspace(0, 2 * np.pi, many(21, 73)); r = np.array([[1.], [.5], [.001]]); X, S = .0440 * r * np.cos(a), .0205 * r * np.sin(a); new.grid(face(X, S, .0005), METAL, up3, (1,)); new.rod(face(X[0, :-1], S[0, :-1], .0008), .0016, CHROME, up3, many(5, 8), (1,), closed=True)
    if not lite:
        new.rod(face(X[0, :-1] * .88, S[0, :-1] * .80, .0008), .0006, GLOSS_BLACK, up3, 6, (1,), closed=True)
        text(e, "PAGANI", lambda x, s: face(x, s, .0009), .0078, .0110, .0030, .0010, GLOSS_BLACK, up3)

    # ------------------------------------------------ tail lamps
    old = of(CREAM) & box(.66, .92, .40, .66, 2.2, 2.45); z = apollo.lookup(e.Q[old & right], 1); e.drop |= old
    outer = [(.6870, .5990), (.7000, .6160), (.7200, .6300), (.7450, .6390), (.7780, .6432), (.8100, .6405), (.8450, .6305), (.8660, .6195), (.8790, .6040), (.8885, .5750), (.8960, .5400), (.9000, .5050), (.8995, .4720), (.8935, .4500), (.8790, .4335)]
    inner = [(.7250, .5760), (.7330, .5805), (.7440, .5840), (.7580, .5862), (.7800, .5868), (.8060, .5832), (.8300, .5772), (.8450, .5715), (.8545, .5610), (.8605, .5430), (.8655, .5180), (.8695, .4920), (.8725, .4680), (.8745, .4490), (.8760, .4340)]
    N = many(15, 85); ends = np.linspace(0, 14, 15); s = np.linspace(0, 14, N); fine = lambda l: np.stack([np.interp(s, ends, np.array(l)[:, j]) for j in (0, 1)], 1); g = np.exp(-np.linspace(-2, 2, 9) ** 2); g /= g.sum()
    sm = lambda v: v if lite else np.convolve(np.pad(v, 4, mode="reflect", reflect_type="odd"), g, "valid"); A, B = (np.c_[sm(l[:, 0]), sm(l[:, 1])] for l in (fine(outer), fine(inner))); ts = np.linspace(0, 1, many(5, 13)); D = np.stack([z(A + (B - A) * np.clip(t, .06, .94)) for t in ts])
    for j in range(len(ts)): ok = D[j] > 0; D[j] = sm(np.interp(np.arange(N), np.flatnonzero(ok), D[j][ok]))
    def at(t, s_, up=0.):
        """t: 0 on the outer edge, 1 at the hollow; s_: 0..14 along the band."""
        t, s_ = np.broadcast_arrays(np.asarray(t, float), np.asarray(s_, float)); i = s_ / 14 * (N - 1); P = np.stack([np.interp(i, np.arange(N), A[:, j]) * (1 - t) + np.interp(i, np.arange(N), B[:, j]) * t for j in (0, 1)], -1)
        from scipy.ndimage import map_coordinates
        return np.concatenate([P, map_coordinates(D, [t * (len(ts) - 1), i], order=1, mode="nearest")[..., None] + np.asarray(up)], -1)
    way = np.array([-.35, -.5, .79]); out = lambda G, u: G + way * u; S = np.linspace(0, 14, many(15, 85))
    new.grid(at(np.linspace(0, .66, many(3, 9))[:, None], S), RED_LENS, way); shade(70); new.grid(at(np.linspace(.66, 1, many(2, 5))[:, None], S), GLOSS_BLACK, way); shade(255)
    cut = float(np.interp(-.5640, -A[N // 2:, 1], np.linspace(0, 14, N)[N // 2:])); print("   leg starts at", round(cut, 2))      # above: tail lamp only; below: tail lamp and indicator
    for t, r in ((.05, .0032), (.36, .0026)) if lite else ((.05, .0032), (.20, .0023), (.33, .0023), (.46, .0023), (.59, .0023)):
        for a, b in ((0, cut - .10), (cut + .10, 14)): u = np.linspace(a, b, many(9, 60)); new.rod(out(at(t, u), .0010), r, TAIL, way, many(5, 10), flat=.9)
    new.rod(out(at(.655, S), .0008), .0011, METAL, way, many(4, 8)); new.rod(out(at(np.linspace(0, .66, 6), cut), .0012), .0016, GLOSS_BLACK, way, 6)

    # ------------------------------------------------ rain lamp: brightens with the brakes
    pane = of(MATTE_BLACK) & (e.c[:, 0] < -.15) & (e.c[:, 0] > -.25) & (e.y > .42) & (e.y < .505) & (e.z > 2.3); z0 = float(e.Q[pane][..., 2].max()); x0, x1, y0, y1 = -.2440, -.1625, .4260, .4990; put = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, z0 + np.asarray(up)), -1)
    new.grid(put(np.array([[x0], [x1]]), np.array([[y0, y1]]), .0006), RED_LENS, BACK, (1,)); nx, ny = many(4, 7), many(3, 6); px, py = (x1 - x0) / nx, (y1 - y0) / ny; a = np.linspace(0, 2 * np.pi, many(6, 13)); h = np.linspace(np.pi / 2, .001, many(2, 4))[:, None]
    for i in range(nx):
        for j in range(ny): new.grid(put(x0 + px * (i + .5) + px * .40 * np.sin(h) * np.cos(a), y0 + py * (j + .5) + py * .40 * np.sin(h) * np.sin(a), .0008 + .0026 * np.cos(h)), TAIL, BACK, (1,))

    # ------------------------------------------------ exhausts and engine bay
    pipes = of(CHROME) & box(0, .39, .40, .64, 1.80, 2.60); e.recolour(pipes, METAL, 150); e.recolour(of(METAL) & box(0, .72, .20, .47, 1.80, 2.40) & ~pipes, METAL, 70); e.recolour(of(METAL) & box(0, .165, .53, .68, 1.84, 2.56) & ~pipes, MATTE_BLACK, 110)
    if not lite:
        a = np.linspace(0, 2 * np.pi, 64, endpoint=False)
        for cy in (.5920, .5120):
            q = e.Q[pipes & right & (np.hypot(e.X - .0403, e.y - cy) < .042) & (e.z > 2.45)].reshape(-1, 3); r = np.hypot(q[:, 0] - .0403, q[:, 1] - cy); p = np.c_[.0403 + .0362 * np.cos(a), cy + .0350 * np.sin(a)]; q = q[(r > .031) & (r < .041)]; d = np.hypot(p[:, None, 0] - q[None, :, 0], p[:, None, 1] - q[None, :, 1]); z = np.where(d < .008, q[None, :, 2], -9).max(1); ok = z > 0
            g = np.linalg.lstsq(np.c_[np.ones(ok.sum()), p[ok]], z[ok], rcond=None)[0]; new.rod(np.c_[p, np.c_[np.ones(64), p] @ g + .0005], .0017, METAL, BACK, 8, closed=True)

    # ------------------------------------------------ painted side plates, black wing posts, the name on the wing
    e.recolour(of(CARBON) & box(.735, 1.02, .10, .60, 1.68, 2.47) & (((side > .22) & (e.X < .80)) | ((e.X > .885) & (side > -.3)) | ((e.X > .80) & (e.y < .385) & ((side > .0) | (n[:, 2] > .3))) | ((n[:, 2] > .6) & (e.X < .81) & (e.X > .77) & (e.z > 2.2))), PAINT)
    e.recolour(of(CARBON) & box(.852, .94, .40, .545, 1.72, 2.25), PAINT, 170)                      # the wall seen through the panel's seam
    e.recolour(of(PAINT) & (box(0, .021, .83, .965, 2.54, 2.62) | box(.794, .833, .862, .997, 2.33, 2.50)), GLOSS_BLACK)
    e.recolour(of(METAL, CHROME) & box(0, .012, .84, .95, 2.5, 2.62), GLOSS_BLACK)
    if not lite:
        blade = of(CARBON) & box(0, .60, .86, 1.0, 1.9, 2.6); q = e.Q[blade]; top = apollo.lookup(np.stack([q[..., 0], q[..., 2], q[..., 1]], -1), 1); gx, gz = np.meshgrid(np.linspace(.03, .24, 12), np.linspace(2.0, 2.6, 60)); H = top(np.stack([gx, gz], -1)); has = (H > .90).sum(1) > 9; zs = gz[has, 0]; zc = (zs.min() + zs.max()) / 2; print("   wing chord", zs.min().round(3), zs.max().round(3))
        ok = (H > .9) & (np.abs(gz - zc) < .05); m = lambda x, z: np.stack([np.ones_like(x), z, x ** 2, z ** 2], -1); g = np.linalg.lstsq(m(gx[ok], gz[ok] - zc), H[ok], rcond=None)[0]; print("   wing fit", np.abs(m(gx[ok], gz[ok] - zc) @ g - H[ok]).max().round(4)); k = 1 / np.hypot(1, g[1]); up3 = np.array([0, k, -k * g[1]])
        on = lambda x, s, up=0.: (lambda x, s, up: np.stack([x, m(x, s) @ g + up * k, zc + s - up * k * g[1]], -1))(*np.broadcast_arrays(-np.asarray(x, float), np.asarray(s, float), np.asarray(up, float)))
        text(e, "PAGANI", lambda x, s: on(x, s, .0012), .040, .030, .018, .0030, METAL, up3); l = ellipse(0, 0, .225, .027, 96, 2.3); new.rod(on(l[:, 0], l[:, 1], .0010), .0014, METAL, up3, 8, (1,), closed=True); apollo.sharpen(e)


def text(e, word, at, w, h, gap, r, tag, way):
    from car_ends import LETTERS
    x = -(len(word) * (w + gap) - gap) / 2
    for ch in word:
        for line in LETTERS[ch]: e.new.rod(at(np.array([x + a * w for a, _ in line]), np.array([(b - .5) * h for _, b in line])), r, tag, way, 8, (1,), flat=.6)
        x += w + gap


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE)

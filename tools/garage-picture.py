#!/usr/bin/env python3
"""Draw a car's picture for the garage list again, at the angle and size of the one it replaces.

  python3 tools/garage-picture.py plates/garage/75.webp jaguar-e-type .62,.07,.02
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from preview_car import assemble, read_car  # noqa: E402

W, H, UP = 360, 180, 4
LOOK = {1: ((.006, .008, .011), .025), 2: ((.02, .02, .022), .08), 3: ((.022, .022, .024), .05), 4: ((.42, .43, .45), .5), 5: ((.62, .63, .65), .9), 6: ((.018, .018, .018), .03), 7: ((.35, .01, .012), .3), 8: ((.45, .012, .015), .3), 9: ((.45, .012, .015), .3),
        10: ((.72, .75, .78), .5), 11: ((.80, .79, .74), .2), 12: ((.012, .045, .20), .1), 13: ((.85, .33, .03), .3), 14: ((.03, .03, .03), .1), 17: ((.3, .3, .31), .4), 18: ((.03, .03, .03), .1), 24: ((.62, .02, .012), .3)}


def project(P, az, el, far):
    c = (P.min(0) + P.max(0)) / 2; q = P - c; f = np.array([np.sin(az) * np.cos(el), np.sin(el), -np.cos(az) * np.cos(el)]); r = np.cross([0, 1, 0], f); r /= np.linalg.norm(r); u = np.cross(-f, r) * -1; u = u if u[1] > 0 else -u
    d = far - q @ f; return np.stack([q @ r / d, -(q @ u) / d, d], -1), f, r, u


def fit(p, box):
    lo, hi = p[:, :2].min(0), p[:, :2].max(0); k = (box[2] - box[0]) / (hi[0] - lo[0]); return k, np.array([box[0], (box[1] + box[3]) / 2]) - np.array([lo[0], (lo[1] + hi[1]) / 2]) * k


def main(path, name, paint):
    old = np.array(Image.open(path).convert("RGBA"))[..., 3] > 128; ys, xs = np.where(old); box = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    P, tag, T = assemble(*read_car(os.path.join(HERE, "..", "models", name + ".car"))); tag = np.where(tag == 29, 0, tag); keep = ~np.isin(tag[T[:, 0]], (23,)); T = T[keep]; cloud = np.r_[P[np.unique(T)], P[T].mean(1)][::5]; best = (-1,); C = 5; small = old[:H // C * C, :W // C * C].reshape(H // C, C, W // C, C).mean((1, 3)) > .5
    for flip in (1, -1):
        for az in np.radians(np.arange(25, 66, 3)):
            for el in np.radians(np.arange(6, 28, 3)):
                for far in (6, 8, 12, 20):
                    p = project(cloud, flip * az, el, far)[0]; k, o = fit(p, box); i = np.floor((p[:, :2] * k + o) / C).astype(int); ok = ((i >= 0) & (i < (W // C, H // C))).all(1); m = np.zeros(small.shape, bool); m[i[ok, 1], i[ok, 0]] = True; score = (m & small).sum() / (m | small).sum()
                    if score > best[0]: best = (score, flip * az, el, far)
    print("overlap %.2f, turned %.0f, raised %.0f, from %g m" % (best[0], np.degrees(best[1]), np.degrees(best[2]), best[3]))
    p, f, r, u = project(P, *best[1:]); k, o = fit(p[np.unique(T)], box); p = np.c_[(p[:, :2] * k + o) * UP, p[:, 2]]
    face = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); n = np.zeros_like(P)
    for i in range(3): np.add.at(n, T[:, i], face)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]; q = p[T]; a, b = q[:, 1, :2] - q[:, 0, :2], q[:, 2, :2] - q[:, 0, :2]; long = np.maximum(np.maximum(np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)), np.linalg.norm(a - b, axis=1)); steps = np.clip(np.ceil(long * 1.5), 1, 400).astype(int)
    depth = np.full(W * H * UP * UP, 1e9); N = np.zeros((len(depth), 3)); M = np.full(len(depth), -1)
    for s in np.unique(steps):
        t = np.where(steps == s)[0]; g = np.array([(i / s, j / s) for i in range(s + 1) for j in range(s + 1 - i)]) if s > 1 else np.array([(1 / 3, 1 / 3)]); w = np.c_[1 - g.sum(1), g]
        for part in np.array_split(t, max(1, len(t) * len(w) // 2000000)):
            x = np.einsum("kv,tvc->tkc", w, q[part]).reshape(-1, 3); j = np.floor(x[:, :2]).astype(int); ok = (j[:, 0] >= 0) & (j[:, 0] < W * UP) & (j[:, 1] >= 0) & (j[:, 1] < H * UP); at = j[ok, 1] * W * UP + j[ok, 0]; z = x[ok, 2]; m = np.einsum("kv,tvc->tkc", w, n[T[part]]).reshape(-1, 3)[ok]; g_ = np.repeat(tag[T[part, 0]], len(w))[ok]
            order = np.argsort(-z, kind="stable"); at, z, m, g_ = at[order], z[order], m[order], g_[order]; near = np.zeros(len(depth)); near[:] = 1e9; near[at] = z; win = near[at] == z; win &= z < depth[at]; depth[at[win]] = z[win]; N[at[win]] = m[win]; M[at[win]] = g_[win]
    hit = M >= 0; n = N[hit]; n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; n *= np.where(n @ f < 0, -1, 1)[:, None]; colour = np.zeros((hit.sum(), 3)); shine = np.zeros(hit.sum())
    for t in np.unique(M[hit]):
        c, s = (paint, .02) if t == 0 else LOOK.get(int(t), ((.05, .05, .05), .1)); e = M[hit] == t; colour[e] = c; shine[e] = s
    sun = np.array([.35, .80, 0]) + f * .55; sun /= np.linalg.norm(sun); mirror = 2 * (n @ f)[:, None] * n - f; sky = np.clip(mirror[:, 1] * 1.4 + .25, 0, 1) ** 1.5; light = .34 + .22 * n[:, 1] + .62 * np.clip(n @ sun, 0, 1); edge = (1 - np.clip(n @ f, 0, 1)) ** 4
    out = colour * light[:, None] + ((shine * .55 + edge * .02 * (shine > 0)) * sky + shine * .5 * np.clip(mirror @ sun, 0, 1) ** 60)[:, None] * np.where(shine[:, None] > .4, colour + .15, 1); img = np.zeros((len(depth), 4)); img[hit, :3] = np.clip(out, 0, 1); img[hit, 3] = 1
    img = img.reshape(H, UP, W, UP, 4).mean((1, 3)); alpha = img[..., 3:]; rgb = np.where(alpha > 0, img[..., :3] / np.maximum(alpha, 1e-6), 0) ** (1 / 2.2); Image.fromarray((np.concatenate([rgb, alpha], -1) * 255).round().astype(np.uint8), "RGBA").save(path, quality=88, method=6)


if __name__ == "__main__": main(sys.argv[1], sys.argv[2], tuple(float(v) for v in sys.argv[3].split(",")))

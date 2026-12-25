#!/usr/bin/env python3
"""Finish the Apollo Project EVO.

Works the shading out again so folds in the bodywork are sharp, lights the
X-shaped lamps at the front (white, their outer arms turning amber for the
indicator) and the three light blades on each side at the back. The rear deck
was one big tail lamp; it is gloss black now. Also a mesh over the engine,
rims on the exhausts, radiator fins and a plate. The light model is made from
the full one.

  python3 tools/finish-apollo.py models/apollo-evo-lite.car models/apollo-evo.car
"""
import os
import sys

import numpy as np
from scipy.sparse import coo_matrix

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import (BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, TAIL, ellipse, finish)  # noqa: E402

CARBON = 14
UP = np.array([0, 1., 0])


def sharpen(e, angle=32.):
    """Smooth only across faces that nearly line up, so every real fold is an edge."""
    pick = np.flatnonzero(e.of(PAINT, CARBON, MATTE_BLACK, GLOSS_BLACK)); T = e.T[pick]; Q = e.Q[pick]; old = e.V[T, 3:6] / 32767.
    f = np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]); area = np.linalg.norm(f, axis=1); f = f / np.maximum(area, 1e-12)[:, None]
    f *= np.where((f * old.mean(1)).sum(1) < 0, -1, 1)[:, None]                     # the side the face was lit from
    key = np.c_[np.round(e.V[T.ravel(), :3] / e.k * 6000).astype(int), np.repeat(e.tag[pick], 3)]; _, node = np.unique(key, axis=0, return_inverse=True); node = node.ravel(); m = len(node)
    M = coo_matrix((np.ones(m), (np.arange(m), node))).tocsr(); pair = (M @ M.T).tocoo(); a, b = pair.row, pair.col
    near = (f[a // 3] * f[b // 3]).sum(1) > np.cos(np.radians(angle)); a, b = a[near], b[near]
    n = np.zeros((m, 3)); w = area[b // 3]; np.add.at(n, a, f[b // 3] * w[:, None]); s = np.linalg.norm(n, axis=1); bad = s < 1e-12; n[bad] = old.reshape(-1, 3)[bad]; n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    v = e.V[T.ravel()].copy(); v[:, 3:6] = np.round(n * 32767); v, i = np.unique(v, axis=0, return_inverse=True)
    e.T = e.T.copy(); e.T[pick] = i.reshape(-1, 3) + len(e.V); e.V = np.concatenate([e.V, v]); print("sharpened", len(pick), "faces")


def lookup(q, s):
    """Outermost surface at points (x, y): s = -1 seen from the front, 1 from behind."""
    a, b, d = q[:, 0], q[:, 1], q[:, 2]; det = (b[:, 1] - d[:, 1]) * (a[:, 0] - d[:, 0]) + (d[:, 0] - b[:, 0]) * (a[:, 1] - d[:, 1]); ok = np.abs(det) > 1e-10; a, b, d, det = a[ok], b[ok], d[ok], det[ok]

    def z(p):
        x, y = p[..., 0].ravel()[:, None], p[..., 1].ravel()[:, None]
        u = ((b[:, 1] - d[:, 1]) * (x - d[:, 0]) + (d[:, 0] - b[:, 0]) * (y - d[:, 1])) / det; v = ((d[:, 1] - a[:, 1]) * (x - d[:, 0]) + (a[:, 0] - d[:, 0]) * (y - d[:, 1])) / det; w = 1 - u - v
        return (np.where((u > -.002) & (v > -.002) & (w > -.002), u * a[:, 2] + v * b[:, 2] + w * d[:, 2], -9. * s) * s).max(1).reshape(p.shape[:-1]) * s
    return z


def along(p, n):
    p = np.asarray(p, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; s = np.linspace(0, d[-1], n)
    return np.stack([np.interp(s, d, p[:, j]) for j in range(p.shape[1])], -1)


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b

    # ------------------------------------------------ front surface behind the X, looked up by ray
    ray = lambda sel, s: lookup(e.Q[sel & (e.c[:, 0] > 0)], s)
    front = ray(box(.44, .95, .30, .72, -2.4, -1.5) & of(MATTE_BLACK), -1); rear = ray(box(.0, 1.0, .15, 1.25, 1.9, 2.45) & ~of(TAIL), 1)

    # the X: four arms round a middle piece
    A, B, C, D = np.array([(.6620, .5510), (.7300, .5765), (.7085, .5325), (.6460, .5090)]); m, n = many(3, 7), many(6, 28)
    arms = [("in", [A, (.4965, .5012)], [D, (.4960, .4998)]), ("up", [A, (.7030, .5870), (.7880, .6690)], [B, (.7560, .6130), (.7900, .6675)]),
            ("out", [B, (.8640, .6140), (.8800, .6135)], [C, (.7500, .5490), (.8620, .6060), (.8800, .6125)]), ("down", [C, (.6950, .5130), (.6670, .4690), (.5670, .3355)], [D, (.6010, .4150), (.5645, .3375)])]
    k = np.linspace(.05, .95, m)[None, :, None]; pieces = [along(l, n)[:, None] * (1 - k) + along(r, n)[:, None] * k for _, l, r in arms]
    u, v = np.linspace(0, 1, many(3, 9))[:, None, None], np.linspace(0, 1, many(3, 9))[None, :, None]; pieces.append((A * (1 - u) + D * u) * (1 - v) + (B * (1 - u) + C * u) * v)
    for p in pieces:
        z = front(p); hit = z < 5; F = lambda p: np.stack([p[..., 0] ** i * p[..., 1] ** j for i in range(4) for j in range(4 - i)], -1); X, w = F(p[hit]), np.ones(hit.sum())
        for _ in range(15): g, *_ = np.linalg.lstsq(X * w[:, None], z[hit] * w, rcond=None); w = np.where(z[hit] - X @ g > .004, .02, 1.)       # a smooth sheet, not drawn back by gaps
        s = F(p) @ g; poke = np.clip(s[hit] - z[hit], 0, .02).max(); print("arm", round(float(poke), 4)); s = s - poke; h = np.linspace(-1, 1, p.shape[1]) ** 2
        new.grid(np.concatenate([p, (s - many(.0090, .0012) - .0025 * (1 - h)[None])[..., None]], -1), CREAM, OUT)

    # projectors in the pod below the outer arm, and the radiator's fins
    for x, y, z, R in ((.7730, .5300, -1.8250, .0170),):
        at = e.at(lambda X, Y: z + 0 * (np.asarray(X) + np.asarray(Y)), OUT); o = lambda s, c=48: ellipse(x, y, R * s, R * s, many(14, c))
        shade(60); e.dish(o(1.), (x, y), at, .004, GLOSS_BLACK, OUT, 4, -.002); shade(255); e.rim(o(1.), at, .003, .0022, CHROME, OUT); e.dome(x, y, R * .70, R * .70, at, .001, .008, HEADLAMP, OUT, many(9, 33))
    if not lite:
        shade(150)
        for x in np.arange(.652, .800, .0105): new.rod(np.array([(x, y, -1.8535 + (x - .67) * .52 - .003 * 1) for y in (.265, .33, .40)]), .0017, GLOSS_BLACK, OUT, 5)
        shade(255)

    # ------------------------------------------------ rear deck: bodywork, not a lamp
    deck = of(TAIL) & (e.z > 1.9); print("deck", int(deck.sum())); e.recolour(deck, GLOSS_BLACK)

    # three light blades each side, along the back edge of the fins
    blades = {"up": [(.4180, .8080, 2.1350), (.4400, .8330, 2.1550), (.4870, .9080, 2.2200), (.5600, 1.0140, 2.2940), (.6040, 1.0660, 2.3240), (.6400, 1.1150, 2.3680)],
              "in": [(.4720, .6670, 2.1350), (.5000, .6690, 2.1560), (.5730, .6770, 2.2020), (.6550, .6860, 2.2390)], "out": [(.6630, .6870, 2.2430), (.7490, .6970, 2.2900), (.8070, .7020, 2.3300), (.8520, .7070, 2.3640)],
              "down": [(.4300, .5480, 2.1450), (.4550, .5130, 2.1660), (.5040, .4400, 2.2240), (.5750, .3430, 2.2930), (.6340, .2700, 2.3410), (.6580, .2380, 2.3700)]}
    for p in blades.values():
        p = along(p, many(8, 40)); z = rear(p); z = np.where((z > p[:, 2] - .02) & (z < p[:, 2] + .03), z, p[:, 2]); z = np.maximum(z, p[:, 2]); z = np.max([np.r_[z[max(-j, 0):], [z[-1]] * max(-j, 0)] if j < 0 else np.r_[[z[0]] * j, z[:len(z) - j]] for j in (-1, 0, 1)], 0); p[:, 2] = z + .0045; new.rod(p, .0092, TAIL, BACK, many(5, 14), flat=.62)
        for i, j in ((0, 1), (-1, -2)):                                                              # rounded ends
            t = p[i] - p[j]; t /= np.linalg.norm(t); new.rod(np.stack([p[i], p[i] + t * .003, p[i] + t * .006]), .0070, GLOSS_BLACK, BACK, many(5, 10), flat=.6)

    # ------------------------------------------------ engine, exhausts, plate
    bright = of(METAL, CHROME) & (e.y > .75) & (e.X < .40) & (e.z > .60) & (e.z < 2.05); print("engine", int(bright.sum())); e.recolour(bright, MATTE_BLACK, 60)
    top = lambda z: np.interp(z, [1.20, 1.36, 1.52, 1.76, 1.92], [.9330, .9070, .8790, .8330, .8150]); cover = lambda x, z, up=0.: np.stack(np.broadcast_arrays(x, top(np.asarray(z) + 1.6) + .004 + np.asarray(up), np.asarray(z) + 1.6), -1)
    e.diamonds(cover, (0, .128), (-.26, .31), many(.040, .0190), .0022, UP, lambda x, z: x < .125, METAL, 210)
    for cx, cy, sides in ((.0900, .6600, (1, -1)), (.0, .5240, (1,))):
        z = max(float(rear(ellipse(cx, cy, R, R, 16)[:8 if not cx else 16]).max()) for R in (.0515, .0530)); print("pipe", round(z, 3)); r = e.at(lambda x, y: z + 0 * (np.asarray(x) + np.asarray(y)), BACK); o = ellipse(cx, cy, .0525, .0525, many(16, 64)); new.rod(r(o[:, 0], o[:, 1], .0010), .0048, METAL, BACK, many(5, 10), sides, closed=True)
        o = ellipse(cx, cy, .0455, .0455, many(16, 64)); new.rod(r(o[:, 0], o[:, 1], -.004), .0022, CHROME, BACK, many(5, 8), sides, closed=True)
    old = of(CREAM) & (e.X < .26) & (e.y < .45) & (e.z > 2.2); print("blank plate", int(old.sum())); e.recolour(old, GLOSS_BLACK)
    e.plate(.3740, 2.3035, -.200, 0., .2350, .0560, "APOLLO EVO", BACK, size=(.0300, .0620, .0125))
    p = np.array([[(x, y) for y in (.352, .360, .368)] for x in np.linspace(.290, .352, 8)]); z = rear(p); print("reversing", z.min().round(3), z.max().round(3)); new.grid(np.concatenate([p, np.full(z.shape, z.max())[..., None] + .005], -1), HEADLAMP, BACK)      # reversing lamps beside the plate
    if not lite: sharpen(e)


for name in names: finish(name, build, ORANGE)

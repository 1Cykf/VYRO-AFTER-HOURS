#!/usr/bin/env python3
"""Finish the McLaren X2: clean lettering, blue wings, lamps, and yellow-marked tyres.

After McLaren's own photographs. The real car shows no headlamps or indicators, so the ones a road needs sit where they do not
change its shape: a white bar and LED lenses inside the slot of each front wheel cover, turning amber as an indicator, and thin
LED strips on the trailing edges of the rear wing's end plates, as Formula One cars carry. The light model is made from the full one.

  python3 tools/finish-mclaren-x2.py models/mclaren-x2-lite.car models/mclaren-x2.car
"""
import os
import struct
import sys

import numpy as np
from scipy.spatial import cKDTree

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CREAM, GLOSS_BLACK, HEADLAMP, OUT, PAINT, TAIL, finish  # noqa: E402

TYRE, BLUE, GREY, TAN, INSIDE = 6, 12, 18, 20, 14


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; t = np.linspace(0, 2 * np.pi, many(8, 25))
    art = np.load(os.path.join(HERE, "x2-lettering.npz")); q, n, tag, plain, kind = (art[k] for k in ("q", "n", "tag", "plain", "kind"))
    # ------------------------------------------------ the torn lettering goes back to the colour of its panel
    def near(k, d=.006): return cKDTree(plain[kind == k]).query(e.c, distance_upper_bound=d)[0] < d
    small = np.abs(e.Q - e.c[:, None]).max((1, 2)) < .05; body = near(5); ink = e.of(GLOSS_BLACK, 3, CREAM, BLUE, 7, GREY, INSIDE)
    wing = (e.z > 2.28) & (e.X < .53) & (e.y > .74); fin = (e.X < .03) & (e.y > .68) & (e.z > .9) & (e.z < 2.3); side = (e.z > 2.28) & (e.X > .525) & (e.X < .56)
    s = body & small & ink & ~wing & ~fin & ~((e.X > .95) & (e.y < .2)); print("   torn letters on the body", int(s.sum())); e.recolour(s, PAINT)
    s = e.of(GLOSS_BLACK, CREAM) & (e.X < .125) & (e.z < -2.49) & (np.abs(e.y - .3805 - .27 * (e.z + 2.76)) < .005); print("   nose stickers", int(s.sum())); e.drop |= s
    s = fin & e.of(CREAM, GREY); e.recolour(s, BLUE); s = wing & (e.of(CREAM) | body & e.of(GLOSS_BLACK, PAINT) & (e.z < 2.62)) & (e.y > .80) & near(5, .004); e.recolour(s, BLUE)
    s = wing & e.of(GREY, CREAM); print("   back of the wing", int(s.sum())); e.recolour(s, GLOSS_BLACK, 200); e.recolour(side & e.of(GREY), GLOSS_BLACK, 150)
    s = (e.of(HEADLAMP) | e.of(CREAM) & (e.X < .16) & (e.y > .69)) & (e.z < 1); print("   canopy grid", int(s.sum())); e.recolour(s, BLUE, 95)
    # ------------------------------------------------ clean lettering
    if lite:      # every fourth row, four rows deep
        keep = (art["row"] == 0) & (np.linalg.norm(q[:, 1] - q[:, 0], axis=1) > .008); q, n, tag = q[keep].copy(), n[keep], tag[keep]; q[:, 2:] = q[:, [1, 0]] + 4 * (q[:, 2:] - q[:, [1, 0]])
    nose = (np.abs(q[..., 0]).max(1) < .33) & (q[..., 2].mean(1) < -2.3) & (q[..., 1].mean(1) > .40); tag = tag.copy(); tag[nose] = GLOSS_BLACK; tag[(np.abs(q[..., 0]).min(1) > .9) & (q[..., 2].mean(1) < -2.0) & (q[..., 1].mean(1) > .3)] = GLOSS_BLACK
    for k in np.unique(tag):
        m = tag == k; a = q[m] + n[m][:, None] * .0022; tri = np.concatenate([a[:, [0, 1, 2]], a[:, [0, 2, 3]]]).astype(float); nn = np.repeat(np.concatenate([n[m], n[m]])[:, None], 3, 1).astype(float)
        f = np.einsum("ij,ij->i", np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), nn[:, 0]) < 0; tri[f] = tri[f][:, ::-1]; e.solid((tri, nn), (0, 0, 0), np.eye(3), int(k))
    print("   strips of lettering", len(q))
    # ------------------------------------------------ front: light bar and LED lenses in the slot
    shade(255); x = np.linspace(.782, .912, many(4, 24)); z = np.interp(x, [.775, .91], [-2.006, -1.983]); new.rod(np.stack([x, 0 * x + .6765, z - .008], -1), .0062, CREAM, OUT, many(5, 12))
    for a in np.linspace(.790, .904, 5):
        w = np.interp(a, [.775, .91], [-2.006, -1.983]) - .003; h = np.linspace(.02, np.pi / 2, many(2, 6))[:, None]; new.grid(np.stack([a + .0072 * np.sin(h) * np.cos(t), .6915 + .0060 * np.sin(h) * np.sin(t), w - .006 * np.cos(h) + 0 * t], -1), HEADLAMP, OUT)
    # ------------------------------------------------ rear: strips on the end plates
    y = np.linspace(.575, .930, many(6, 36)); z = np.interp(y, [.54, .58, .62, .66, .86, .90, .94], [2.728, 2.751, 2.761, 2.768, 2.769, 2.766, 2.739]); new.rod(np.stack([0 * y + .5352, y, z + .0025], -1), .0068, TAIL, BACK, many(5, 12))


def tyres(path):
    """Yellow stripe, maker's name and P ZERO on the side walls, drawn on the wheel itself."""
    lite = "-lite" in path; b = open(path, "rb").read(); k = 1e4 if struct.unpack_from("<I", b)[0] == 827479124 else 12e3; nv, ni = struct.unpack_from("<2I", b, 28); o = 36 + nv * 16 + ni * 4; head, rest = b[:o], b[o:]
    nv, ni = struct.unpack_from("<2I", rest); W = np.frombuffer(rest, "<i2", nv * 8, 8).reshape(-1, 8).copy(); I = np.frombuffer(rest, "<u4", ni, 8 + nv * 16); W[W[:, 6] == TAN, 6] = TYRE; V, T = [W], [I]; base = nv
    from PIL import Image, ImageDraw, ImageFont
    font = next(f for f in ("/System/Library/Fonts/Supplemental/Arial Black.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") if os.path.exists(f)); H, L = (18, 1100) if lite else (44, 2600); art = Image.new("L", (L, H)); d = ImageDraw.Draw(art)
    r0, r1 = .2420, .2820; per = 2 * np.pi * (r0 + r1) / 2 / L; lines = [[0, L]]; mid = lambda deg: deg / 360 * L
    for words, at in (("PIRELLI", 90), ("P ZERO", 270)):      # degrees round the tyre: 90 is the top
        f = ImageFont.truetype(font, int(H * 1.28)); im = Image.new("L", (H * 14, H * 2)); ImageDraw.Draw(im).text((8, H), words, fill=255, font=f, anchor="lm"); im = im.crop(im.getbbox()); wide = int(.150 / per); im = im.resize((wide, H)); art.paste(im, (int(mid(at)) - wide // 2, 0)); gap = wide / 2 + .012 / per
        lines = [s for a, z in lines for s in (([a, mid(at) - gap], [mid(at) + gap, z]) if a < mid(at) < z else ([a, z],))]
    for a, z in lines: d.rectangle([a, H * .30, z, H * .58], fill=255)
    a = np.asarray(art) > 120
    for side in (-1, 1):
        wall = lambda r: np.interp(r, C, X)
        C = np.array([.222, .234, .247, .260, .280, .300]); X = np.array([.137, .1415, .1455, .1462, .1458, .1448]) + (.005 if lite else .002)      # section of the side wall
        q = []
        for j in range(H):
            row = np.r_[0, a[j], 0].astype(int); cut = np.flatnonzero(np.diff(row)); top, low = r1 - (r1 - r0) * j / H, r1 - (r1 - r0) * (j + 1) / H
            for s, f in zip(cut[::2], cut[1::2]):
                g = np.linspace(s, f, max(2, int((f - s) / (L / (72 if lite else 180))) + 2)); th = np.pi - g / L * 2 * np.pi      # letters run clockwise for whoever faces the wall
                for u, v in zip(th[:-1], th[1:]): q.append([(side * wall(r), r * np.sin(c), -side * r * np.cos(c)) for r, c in ((top, u), (top, v), (low, v), (low, u))])
        q = np.array(q); tri = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); f = n[:, 0] * side < 0; tri[f] = tri[f][:, ::-1]; v = np.zeros((len(tri) * 3, 8), np.int64); v[:, :3] = np.round(tri.reshape(-1, 3) * k); v[:, 3] = side * 32767; v[:, 6] = AMBER; v[:, 7] = 255; u, i = np.unique(v, axis=0, return_inverse=True); V.append(u); T.append(i.ravel() + base); base += len(u)
    V, T = np.concatenate(V), np.concatenate(T); open(path, "wb").write(head + struct.pack("<2I", len(V), len(T)) + V.astype("<i2").tobytes() + T.astype("<u4").tobytes()); print("   wheel now", len(T) // 3, "triangles")


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n):
        if finish(path, build, 99): tyres(path)

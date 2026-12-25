#!/usr/bin/env python3
"""Trim the Continental GT Speed's cabin: models/bentley-continental-gt-cockpit.bin and .webp.

The converter had turned the car's interior pictures upside down and left the
rest one charcoal. The cabin's own shapes are kept from this repository's
history and given hide, piping, walnut and chrome; the instruments, screen
surround, seats, steering wheel and small fittings are made here."""
import functools
import gzip
import importlib.util
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cabin_parts import box, flying_b, lathe, plate, spline, stitches, surface, tube, turn  # noqa: E402

_s = importlib.util.spec_from_file_location("gto", os.path.join(HERE, "build-gto-cabin.py"))
gto = importlib.util.module_from_spec(_s); _s.loader.exec_module(gto)
bc, disc, rounded, fill, text = gto.bc, gto.disc, gto.rounded, gto.fill, gto.text
LEATHER, PLASTIC, GLOSS, METAL, FABRIC, CHROME_M = 90, 91, 92, 93, 94, 7
DIALS, MAP, MIRROR = 20, 21, 24
NAME, SOURCE = "bentley-continental-gt", "d43be5a:models/bentley-continental-gt-cockpit.bin"
EYE, HUB, PHI, RIM = (-.372, 1.140, -.05), (-.37522, .90545, -.40258), -.37641, .184
ASPECT = 2.4   # of the live gauge sheet, as in GAUGE[21]
DARK, SADDLE, CREAM, LINEN = (.060, .066, .088), (.52, .305, .175), (.70, .63, .52), (.50, .46, .40)
BLACK, CARPET, CHROME, SILVER = (.030, .031, .034), (.055, .057, .066), (.80, .81, .82), (.62, .63, .65)
THREAD = (.80, .74, .64)


def shell():
    raw = gzip.decompress(subprocess.check_output(["git", "-C", bc.ROOT, "show", SOURCE])); o, out = 20, []
    for _ in range(3):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8
        v = np.frombuffer(raw[o:o + 16 * nv], [("p", "<i2", 3), ("n", "i1", 3), ("m", "u1"), ("uv", "<i2", 2), ("o", "u1"), ("r", "u1")]); o += 16 * nv
        t = np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(np.int64); o += 4 * ni
        out.append((v["p"][t] / 12000., v["n"][t] / 127., v["uv"][t] / 8192., v["m"][t[:, 0]].astype(int)))
    return out[0], out[2]


def charts(q, uv, m):
    """Number the pieces that share corners, picture and finish, as the car's modeller cut them."""
    key = np.c_[np.round(q.reshape(-1, 3) * 4000), np.round(uv.reshape(-1, 2) * 4000), np.repeat(m, 3)].astype(int)
    w = np.unique(key, axis=0, return_inverse=True)[1].reshape(-1, 3)
    g = coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (w.max() + 1,) * 2)
    return connected_components(g, False)[1][w[:, 0]]


def split(q, n, uv, m, value, cut):
    """Divide the triangles that straddle value(points) = cut, so a change of colour there has a clean edge."""
    d = value(q) - cut; d = np.where(np.abs(d) < 2e-4, 0, d); s = (d.max(1) > 0) & (d.min(1) < 0); out = [(q[~s], n[~s], uv[~s], m[~s])]
    Q, N, U, M, D = q[s], n[s], uv[s], m[s], d[s]; lone = np.argmax(np.sign(D) * -np.sign(D.sum(1, keepdims=True)) + (np.sign(D) * -np.sign(np.sign(D).sum(1, keepdims=True))) * 9, 1)
    i = np.arange(len(Q)); o = np.stack([lone, (lone + 1) % 3, (lone + 2) % 3], 1); Q, N, U = (v[i[:, None], o] for v in (Q, N, U)); D = D[i[:, None], o]
    ta, tb = (np.clip(D[:, 0] / np.where(D[:, 0] - D[:, j] == 0, 1, D[:, 0] - D[:, j]), 0, 1)[:, None] for j in (1, 2))
    mix = lambda v: (v[:, 0], v[:, 1], v[:, 2], v[:, 0] + (v[:, 1] - v[:, 0]) * ta, v[:, 0] + (v[:, 2] - v[:, 0]) * tb)
    for f in ((0, 3, 4), (3, 1, 2), (3, 2, 4)): out.append((*(np.stack([mix(v)[j] for j in f], 1) for v in (Q, N, U)), M))
    q, n, uv, m = (np.concatenate(v) for v in zip(*out)); ok = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) > 1e-9
    return q[ok], n[ok], uv[ok], m[ok]


def quilt(w, h, colour, pitch=46, thread=THREAD):
    """Diamond-stitched hide, w x h pixels: soft pillows, a crease, and twin rows of thread."""
    y, x = np.mgrid[0:h, 0:w].astype(float)
    a, b = (x / pitch + y / pitch / 1.25), (x / pitch - y / pitch / 1.25)
    da, db = np.abs(a - np.round(a)), np.abs(b - np.round(b)); near = np.minimum(da, db)
    lift = np.clip(near / .5, 0, 1) ** .55
    fa, fb = a - np.floor(a) - .5, b - np.floor(b) - .5
    shade = .50 + .56 * lift - .20 * (fa - fb) * (1 - lift * .4)
    r = np.random.default_rng(5); grain = np.asarray(Image.fromarray((r.random((h, w)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.1)), float) / 255 - .5
    im = np.array(colour) * (shade + grain * .30)[..., None]
    for d, run in ((da, b), (db, a)):
        s = (np.abs(d - .045) < .017) & ((run * 7) % 1 < .62); im[s] = np.array(thread) * .92
    return np.clip(im, 0, 1)


def veneer(w, h, seed=3):
    """Burr walnut: swirling dark figure under a deep lacquer."""
    r = np.random.default_rng(seed)
    def noise(a, b): return np.asarray(Image.fromarray((r.random((max(2, int(b)), max(2, int(a)))) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), float) / 255 - .5
    y, x = np.mgrid[0:h, 0:w].astype(float); s = 120.
    wx, wy = noise(w / s, h / s) * 150 + noise(w / 40, h / 40) * 34, noise(w / s, h / s) * 150 + noise(w / 40, h / 40) * 34
    g = np.sin((y + wy) / 7.2 + (x + wx) / 38) * .5 + np.sin((x + wx) / 15 - (y + wy) / 21) * .28
    v = .80 + .30 * g + noise(w / 3, h / 9) * .30 + noise(w / 18, h / 18) * .34
    eyes = np.clip(noise(w / 13, h / 13) + noise(w / 26, h / 26) - .42, 0, 1) * 1.6
    return np.clip(np.array([.40, .195, .088]) * (v - eyes)[..., None], .02, 1)


def turned(w, h, step=26):
    """Engine-spun aluminium: rows of overlapping brushed discs."""
    y, x = np.mgrid[0:h, 0:w].astype(float); im = np.zeros((h, w))
    for row in range(-1, int(h / step) + 2):
        for col in range(-1, int(w / step) + 2):
            cx, cy = (col + .5 * (row % 2)) * step, row * step
            x0, x1, y0, y1 = [int(np.clip(v, 0, l)) for v, l in ((cx - step, w), (cx + step, w), (cy - step, h), (cy + step, h))]
            if x0 >= x1 or y0 >= y1: continue
            X, Y = x[y0:y1, x0:x1] - cx, y[y0:y1, x0:x1] - cy; R = np.hypot(X, Y); on = R < step * .72
            im[y0:y1, x0:x1][on] = (.56 + .20 * np.cos(2 * np.arctan2(Y, X) + .7) - .16 * (R > step * .66))[on]
    return np.repeat(im[..., None], 3, 2)


def small_dial(labels, value, sign_, red):
    n = 220; im = Image.new("RGB", (2 * n, 2 * n), (9, 10, 12)); d = ImageDraw.Draw(im); c = n
    P = lambda f, r: (c + np.cos(np.pi * (1.25 - 1.5 * f)) * r * n, c - np.sin(np.pi * (1.25 - 1.5 * f)) * r * n)
    for i in range(25):
        f = i / 24; col = (236, 96, 40) if red[0] <= f <= red[1] else (232, 233, 234); d.line([P(f, .78 if i % 8 == 0 else .85), P(f, .94)], fill=col, width=9 if i % 8 == 0 else 5)
    for i, s in enumerate(labels): text(d, P(i / (len(labels) - 1), .56), s, 58)
    text(d, (c, c + n * .62), sign_, 46, (190, 192, 194))
    d.line([P(value, -.16), P(value, .80)], fill=(242, 140, 62), width=13); d.ellipse([c - 26, c - 26, c + 26, c + 26], fill=(34, 34, 37))
    return np.asarray(im.resize((n, n), Image.LANCZOS), float) / 255


def clock():
    n = 256; im = Image.new("RGB", (2 * n, 2 * n), (8, 9, 11)); d = ImageDraw.Draw(im); c = n
    P = lambda a, r: (c + np.sin(a) * r * n, c - np.cos(a) * r * n)
    for i in range(60): d.line([P(i * np.pi / 30, .84 if i % 5 == 0 else .89), P(i * np.pi / 30, .95)], fill=(236, 236, 232), width=10 if i % 5 == 0 else 4)
    for i in range(1, 13): text(d, P(i * np.pi / 6, .67), str(i), 76)
    text(d, (c, c + .30 * n), "BREITLING", 26, (200, 200, 196))
    for a, l, w in ((5.15, .46, 20), (1.05, .74, 13)): d.line([P(a, -.1), P(a, l)], fill=(240, 240, 236), width=w)
    d.ellipse([c - 18, c - 18, c + 18, c + 18], fill=(210, 210, 208))
    return np.asarray(im.resize((n, n), Image.LANCZOS), float) / 255


def climate():
    W, H = 1160, 300; im = Image.new("RGB", (W, H), (12, 13, 15)); d = ImageDraw.Draw(im); ink = (222, 224, 226)
    for s, x in ((1, 0), (-1, W)):
        X = lambda v: x + s * v
        for i, y in enumerate((52, 150, 248)):   # airflow keys
            a, b = sorted((X(18), X(112))); d.rounded_rectangle([a, y - 40, b, y + 40], 9, fill=(25, 26, 29), outline=(52, 54, 58), width=2)
            text(d, (X(64), y), ("FACE", "FEET", "REAR")[i], 25, ink)
        a, b = sorted((X(136), X(330))); d.rounded_rectangle([a, 14, b, 86], 8, fill=(5, 8, 10)); text(d, (X(233), 50), "21.5\u00b0", 54, (196, 226, 240))
    for r, row in enumerate((("AUTO", "A/C", "DEFROST", "SYNC"), ("REST", "FAN  \u2212", "FAN  +", "RECIRC"), ("SEAT", "HEAT", "COOL", "OFF"))):
        for i, s in enumerate(row):
            x0 = 356 + i * 113; y0 = 12 + r * 96; d.rounded_rectangle([x0, y0, x0 + 104, y0 + 82], 9, fill=(25, 26, 29), outline=(52, 54, 58), width=2); text(d, (x0 + 52, y0 + 40), s, 22, ink)
            if (r, i) in ((0, 0), (0, 1)): d.line([(x0 + 34, y0 + 68), (x0 + 70, y0 + 68)], fill=(255, 150, 60), width=6)
    return np.asarray(im, float) / 255


def keys():
    W, H = 1300, 120; im = Image.new("RGB", (W, H), (14, 15, 17)); d = ImageDraw.Draw(im)
    for i, s in enumerate(("TONE", "RADIO", "MEDIA", "TEL", "MAP", "NAV", "INFO", "CAR")):
        x = 14 + i * 160; d.rounded_rectangle([x, 14, x + 150, 106], 10, fill=(27, 28, 31), outline=(66, 68, 72), width=3); text(d, (x + 75, 60), s, 36, (226, 227, 228))
    return np.asarray(im, float) / 255


def padding(spine, across, half, deep, wing, seg=44, power=.62):
    """Upholstered pad: a rounded section carried along a spine (n x 3), with raised side
    wings on its face. Returns points, normals and the section's place across (-1..1)."""
    p = np.array(spine, float); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); f = np.cross(t, across); a = np.linspace(-np.pi / 2, 1.5 * np.pi, seg + 1)
    c, s = np.cos(a), np.sin(a); u = np.sign(c) * np.abs(c) ** power; v = np.sign(s) * np.abs(s) ** power
    lift = np.where(v > 0, np.exp(-((np.abs(u) - .80) / .17) ** 2), 0)
    g = p[:, None] + across * (half[:, None] * u)[..., None] + f[:, None] * (deep[:, None] * v + wing[:, None] * lift)[..., None]
    du, dv = np.gradient(g, axis=1), np.gradient(g, axis=0); du[:, 0] = du[:, -1] = g[:, 1] - g[:, -2]
    n = np.cross(du, dv); n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    mid = p[:, None]; n *= np.where(np.sum(n * (g - mid), 2).mean() < 0, -1, 1)
    return g, n, u, v


def seat(add, x, dz=0., SADDLE=SADDLE, CREAM=CREAM, quilt=quilt, crest=True):
    """Bucket seat: quilted centre, plain wings, cream piping, embroidered headrest."""
    across = np.array([1., 0, 0])
    def pad(line, wide, thick, wing, pic, ends=.10):
        line = line + [0, 0, dz]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]; s /= s[-1]
        e = np.sqrt(np.clip(1 - np.clip(1 - s / ends, 0, 1) ** 2, .0, 1)) * np.sqrt(np.clip(1 - np.clip(1 - (1 - s) / ends, 0, 1) ** 2, .0, 1)); e = np.maximum(e, .02)
        g, n, u, v = padding(line, across, wide(s) * (.80 + .20 * e), thick * e, wing(s) * e)
        core = (np.abs(u) < .60) & (v > 0); j = np.where(core)[0]; j0, j1 = j[0], j[-1] + 1
        front = np.s_[:, j0:j1]; add.photo((*surface(g[front], n[front]), surface(np.stack([np.broadcast_to((u[j0:j1] + .62) / 1.24, g[front].shape[:2]), np.broadcast_to(1 - s[:, None], g[front].shape[:2]), 0 * g[front][..., 0]], -1), n[front])[0][..., :2]), pic, LEATHER)
        add(surface(g[:, :j0 + 1], n[:, :j0 + 1]), SADDLE, LEATHER); add(surface(g[:, j1 - 1:], n[:, j1 - 1:]), SADDLE, LEATHER)
        k = slice(4, -4)
        for j in (j0, j1 - 1): add(tube(g[k, j] + n[k, j] * .0012, .0030, 8), CREAM, LEATHER)
    lin = lambda *v: (lambda s: np.interp(s, np.linspace(0, 1, len(v)), v))
    q = quilt(420, 560, SADDLE, 60)
    pad(spline([(x, .418, -.415), (x, .432, -.36), (x, .412, -.22), (x, .405, -.05), (x, .415, .115)], 9), lin(.245, .255, .25, .235), .066, lin(.010, .034, .040, .030), q)
    pad(spline([(x, .41, .095), (x, .55, .118), (x, .72, .160), (x, .90, .212), (x, .995, .245)], 9), lin(.225, .25, .26, .235, .175), .062, lin(.020, .044, .046, .028, .006), quilt(420, 720, SADDLE, 60))
    head = quilt(300, 200, SADDLE, 400, SADDLE) * 1.0
    pad(spline([(x, 1.030, .235), (x, 1.10, .246), (x, 1.195, .262)], 9), lin(.122, .135, .118), .043, lin(0, 0), np.full_like(head, 1) * SADDLE, .3)
    if crest: add(turn(flying_b(.105, .0004)[0], (x, 1.118, .2045), -.10, np.pi), CREAM, LEATHER)
    for s in (-1, 1): add(tube([(x + s * .05, .985, .246 + dz), (x + s * .05, 1.05, .248 + dz)], .006, 10), CHROME, CHROME_M)
    add(turn(box(.40, .16, .40, .03), (x, .31, -.12 + dz)), CARPET, FABRIC)


def cover(add, w, line, z, h, colour, kind, edge=.012, rings=9):
    """Padded cover inside a closed outline."""
    c = line[:-1].mean(0); r = np.linspace(1, 0, rings)
    prof = z + h * (1 - r ** 3.2); g = np.stack([np.c_[c[0] + (line[:, 0] - c[0]) * k, c[1] + (line[:, 1] - c[1]) * k, np.full(len(line), p)] for k, p in zip(r, prof)])
    side = np.stack([np.c_[line[:, 0], line[:, 1], np.full(len(line), z - edge)], g[0]])
    t = np.gradient(line[:, :2], axis=0); t[0] = t[-1] = line[1, :2] - line[-2, :2]; out = np.stack([t[:, 1], -t[:, 0], 0 * t[:, 0]], 1); out /= np.linalg.norm(out, axis=1, keepdims=True)
    if ((line[:, :2] - c[:2]) * out[:, :2]).sum() < 0: out = -out
    slope = h * 3.2 * r ** 2.2 / .055; n = out[None] * slope[:, None, None] + [0, 0, 1.]; n[0] += out * .8; n /= np.linalg.norm(n, axis=2, keepdims=True)
    add(surface(side, np.broadcast_to(out, side.shape)), colour, kind, **w); add(surface(g, n), colour, kind, **w)


def wheel(add):
    w = dict(wheel=True); a = np.linspace(0, 2 * np.pi, 145)
    circle = lambda r, z=0.: np.stack([r * np.cos(a), r * np.sin(a), 0 * a + z], 1)
    fat = .0148 + .0022 * (np.exp(-((a - np.pi * .83) / .22) ** 2) + np.exp(-((a - np.pi * .17) / .22) ** 2))
    add(tube(circle(RIM), fat, 22, caps=False), DARK, LEATHER, **w)
    for z in (.0062,):
        r = RIM - .0128; c = circle(r, z)
        for i0 in range(0, 144, 8):   # the thread leans in towards the hub all the way round
            seg = c[i0:i0 + 9]; mid = seg[4]; up = np.array([-mid[0], -mid[1], .05 * 1.8]); add(stitches(seg, up / np.linalg.norm(up), .0040, .0064), THREAD, PLASTIC, **w)
    for ang in (.36, np.pi - .36, -.95, np.pi + .95):   # seams across the rim
        t = np.linspace(-2.2, 2.2, 17); d = np.array([np.cos(ang), np.sin(ang), 0]); add(tube(d * (RIM + .0162 * np.sin(0)) + np.stack([-d[0] * np.cos(t) * .0163, -d[1] * np.cos(t) * .0163, np.sin(t) * .0163], 1), .0007, 6), BLACK, PLASTIC, **w)

    dome = functools.partial(cover, add, w)
    half = [(0, .056), (.040, .055), (.070, .048), (.079, .034), (.074, .010), (.064, -.022), (.054, -.052), (.045, -.070), (.026, -.080), (0, -.082)]
    pts = half + [(-x, y) for x, y in half[-2:0:-1]]
    line = np.c_[spline(pts, 5, True), np.zeros(5 * len(pts) + 1)]
    dome(line, .010, .017, DARK, LEATHER)
    # spokes: hide-covered arms, bright switch plates across them, and the split lower pair
    for s in (-1, 1):
        arm = spline([(s * .060, .020, -.004), (s * .105, .024, -.006), (s * .150, .030, -.004), (s * (RIM - .008), .034, 0)], 7)
        add(tube(arm, np.interp(np.linspace(0, 1, len(arm)), [0, .5, 1], [.030, .024, .021]), 18, flat=.42, caps=False), DARK, LEATHER, **w)
        leg = spline([(s * .036, -.060, .004), (s * .045, -.105, -.002), (s * .060, -.150, -.003), (s * .075, -RIM + .018, 0)], 7)
        add(tube(leg, np.interp(np.linspace(0, 1, len(leg)), [0, .5, 1], [.020, .0135, .015]), 18, flat=.55, caps=False), DARK, LEATHER, **w)
        out = [(.068, .046), (.100, .048), (.128, .046), (.139, .036), (.134, .008), (.122, -.012), (.100, -.018), (.074, -.012), (.069, .012)]
        o = np.c_[spline([(s * x, y) for x, y in out], 4, True), np.zeros(4 * len(out) + 1)]
        dome(o, .0085, .004, SILVER, METAL, .010, 5)
        im = Image.new("RGB", (240, 330), (15, 16, 18)); d = ImageDraw.Draw(im)
        for i, (t, u) in enumerate((("RES +", "VOL +"), ("SET \u2212", "VOL \u2212"))): text(d, (120, 84 + i * 160), t if s < 0 else u, 50, (232, 233, 234))
        d.line([(16, 165), (224, 165)], fill=(60, 62, 66), width=5)
        b, n, uv = plate(.024, .036); add.photo((*turn((b, n), (s * .114, .012, .0132), 0, s * .06), uv), np.asarray(im, float) / 255, GLOSS, **w)
        add(turn(lathe([(.0052, -.007), (.0060, -.006), (.0060, .006), (.0052, .007)], 24), (s * .0885, .012, .0135), 0, np.pi / 2), CHROME, CHROME_M, **w)
        for i, t in enumerate(("CANCEL", "ON", "OFF") if s < 0 else ("PHONE", "MUTE", "INFO")):
            im = Image.new("RGB", (220, 110), (15, 16, 18)); text(ImageDraw.Draw(im), (110, 56), t, 46, (232, 233, 234)); b, n, uv = plate(.0165, .0085)
            add.photo((*turn((b, n), (s * (.083 + (i if s > 0 else 2 - i) * .0185) if s > 0 else -(.083 + (2 - i) * .0185), .037, .0134)), uv), np.asarray(im, float) / 255, GLOSS, **w)
    m, panel, pic = flying_b(.074); add(turn(m, (0, .012, .0262)), CHROME, CHROME_M, **w); add.photo((*turn(panel[:2], (0, .012, .0262)), panel[2]), pic, GLOSS, **w)
    add(lathe([(.036, -.030), (.050, -.012), (.046, .004)], 40), BLACK, PLASTIC, **w)


def piping(add, at, side_strip):
    """One unbroken cream cord where the dash roll and the door tops are sewn."""
    for s in (1, -1): add(tube(spline(at * [s, 1, 1], 6), .0040, 10), DARK, LEATHER)
    strip = side_strip
    for s in (1, -1): add(tube(spline(strip * [-s, 1, 1], 6), .0042, 10), CHROME, CHROME_M)


def furnish(add):
    chrome = lambda m, **k: add(m, CHROME, CHROME_M, **k)
    # ---- instruments: rev counter left, speedometer right, both live
    lean = -.312; W = 384 * ASPECT; r = min(158, W * .2); at = max(r + 34, W / 2 - 390)
    plane = lambda x, y, z=0.: (x, y + z * np.sin(-lean), -.6575 - (y - .9265) * .3227 + z * np.cos(lean))
    for x, u in ((-.4735, 1 - at / W), (-.2830, at / W)):
        q, n, uv = disc(.0500, 64); add.live(*turn((q, n), plane(x, .9265, .002), lean), np.stack([u + (uv[..., 0] - .5) * 2 * r * 1.10 / W, 1 - 196 / 384 - (uv[..., 1] - .5) * 2 * r * 1.10 / 384], -1), DIALS)
        chrome(turn(lathe([(.0492, .003), (.0500, .012), (.0520, .0165), (.0552, .0165), (.0572, .012), (.0580, -.004)], 72), plane(x, .9265), lean))
    for x, pic in ((-.4045, small_dial(("30", "60", "90", "120", "150"), .47, "\u00b0C", (.8, 1))), (-.3520, small_dial(("0", "\u00bc", "\u00bd", "\u00be", "1"), .62, "FUEL", (0, .13)))):
        q, n, uv = disc(.0205, 40); add.photo((*turn((q, n), plane(x, .8985, .009), lean), uv), pic, GLOSS)
        chrome(turn(lathe([(.0202, .010), (.0206, .0135), (.0222, .0150), (.0242, .0135), (.0248, .002)], 48), plane(x, .8985), lean))
    a, b = (at + r + 14) / W, 1 - (at + r + 14) / W; q, n, uv = plate(.078, .048)
    add.live(*turn((q, n), plane(-.3783, .9525, .009), lean), np.stack([a + uv[..., 0] * (b - a), 1 - (22 + uv[..., 1] * 268) / 384], -1), DIALS)
    chrome(turn(tube(rounded(.080, .050, .006), .0012, 8), plane(-.3783, .9525, .009), lean))
    # ---- clock, start button, light switch
    q, n, uv = disc(.0178, 48); add.photo((*turn((q, n), (0, .9565, -.6275), -.29), uv), clock(), GLOSS)
    # ---- screen surround and the panels under it
    tilt = -np.arcsin(.478); s, c = .478, .878; mid = np.array([0, .822, -.5035])
    on = lambda x, y, z=0.: (x, mid[1] + y * c + z * s, mid[2] - y * s + z * c)
    chrome(turn(tube(rounded(.224, .160, .008), .0024, 12), on(0, 0, .003), tilt))
    q, n, uv = plate(.186, .017); add.photo((*turn((q, n), (0, .7385, -.4615), -.40), uv), keys(), GLOSS)
    q, n, uv = plate(.190, .049); add.photo((*turn((q, n), (0, .7035, -.4603), -.361), uv), climate(), GLOSS)
    for x in (-.0555, .0555): chrome(turn(lathe([(.0112, 0), (.0112, .010), (.0098, .0125), (.0040, .0125)], 32), (x, .6965, -.4585), -.361)); add(turn(lathe([(.0095, .0126), (0, .0126)], 24), (x, .6965, -.4585), -.361), BLACK, GLOSS)
    # ---- selector: chrome gate, hide and chrome lever with the B on top
    im = Image.new("RGB", (360, 560), (150, 152, 156)); d = ImageDraw.Draw(im); d.rounded_rectangle([150, 70, 214, 490], 32, fill=(10, 10, 12)); d.rounded_rectangle([150, 70, 296, 214], 32, fill=(10, 10, 12))
    for i, t in enumerate("PRNDS"): text(d, (92, 100 + i * 88), t, 52, (20, 21, 24))
    line = rounded(.096, .158, .044); q, n, uv = fill(line); g = lambda m, lift=0.: turn(m, (0, .6215 + lift, -.3145), -np.pi / 2 + .172)
    add.photo((*g((q, n), .0075), uv), np.asarray(im, float) / 255, METAL); chrome(g(tube(line, .0036, 12), .0075))
    q, n, uv = disc(.0195, 40); im = Image.new("RGB", (200, 200), (10, 11, 13)); d = ImageDraw.Draw(im); _, _, pic = flying_b(.08)
    add.photo((*turn((q, n), (0, .7672, -.2910), -np.pi / 2), uv), pic, GLOSS); chrome(turn(lathe([(.0195, .0004), (.0205, .0024), (.0225, .0024), (.0245, -.003)], 40), (0, .7662, -.2910), -np.pi / 2))
    for s, t in ((-1, "START"), (1, "P")):
        im = Image.new("RGB", (200, 200), (16, 17, 19)); d = ImageDraw.Draw(im); text(d, (100, 100), t, 50 if s < 0 else 100, (236, 236, 236) if s < 0 else (255, 120, 60))
        q, n, uv = disc(.0135, 36); add.photo((*turn((q, n), (s * .0855, .6235, -.302), -np.pi / 2 + .1), uv), np.asarray(im, float) / 255, GLOSS); chrome(turn(lathe([(.0135, 0), (.0142, .0025), (.0165, .0025), (.0178, -.004)], 36), (s * .0855, .6232, -.302), -np.pi / 2 + .1))
    # ---- sewn lines: along the dash roll, the armrests
    for s in (-1, 1):
        for x0, x1 in ((.30, .705),): add(stitches([(s * x0, 1.0455, -.5865), (s * x1, 1.002, -.5865)], (0, .27, .96)), DARK, PLASTIC)
        for z in (.012, .080): add(stitches([(s * z, .7675, -.03), (s * z, .7675, .22)], (0, 1, 0), .0044, .0075), THREAD, PLASTIC)
        chrome(turn(tube(rounded(.170, .170, .0849), .0032, 10), (s * .729, .527, -.598), 0, -s * np.pi / 2))
        seat(add, s * .389)


# Pieces by a point on them: (x, y, z), what it becomes. Later lines win.
def surfaces(q, n, uv, m, k):
    """Colour, finish and picture for every triangle of the old cabin; None drops it."""
    c = q.mean(1); ax = np.abs(c[:, 0]); job = np.full(len(q), "dark", object)
    y, z = c[:, 1], c[:, 2]
    size = {i: (q[k == i].reshape(-1, 3).min(0), q[k == i].reshape(-1, 3).max(0)) for i in np.unique(k)}
    lo = np.array([size[i][0] for i in k]); hi = np.array([size[i][1] for i in k]); face = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-12)
    def whole(x, y_, z_, near=.004):   # pieces whose extent is this box (x measured outward)
        a, b = np.minimum(np.abs(lo[:, 0]), np.abs(hi[:, 0])), np.maximum(np.abs(lo[:, 0]), np.abs(hi[:, 0]))
        return (np.abs(np.c_[a, b, lo[:, 1], hi[:, 1], lo[:, 2], hi[:, 2]] - np.r_[x, y_, z_]) < near).all(1)
    exact = lambda a, b, near=.004: (np.abs(lo - a).max(1) < near) & (np.abs(hi - b).max(1) < near)
    # the big leather piece, by where it is
    job[(z > -.62) & (y < .872) & (y > .36)] = "saddle"
    job[(ax > .70) & (y > .905)] = "dark"
    job[(y > 1.055) & (z > -.75)] = "linen"
    job[y < .40] = "carpet"; job[(ax > .56) & (z < -.50) & (y < .80) & (y > .3)] = "carpet"; job[(z < -.62) & (y < .80)] = "carpet"
    job[z > .42] = np.where(y[z > .42] > 1.03, "linen", np.where(y[z > .42] < .45, "carpet", "saddle"))
    old_job = job.copy(); t = uv.mean(1); job[(t[:, 0] > .392) & (t[:, 0] < .55) & (t[:, 1] > .697) & (t[:, 1] < .732) & (m == LEATHER)] = "piping"; piping = job == "piping"; job[piping] = old_job[piping]
    line = lambda zz: np.interp(zz, [-.60, -.477, -.2, .417], [.80, .806, .876, .958])   # the bright strip along each door
    door = (ax > .70) & (z > -.63) & (z < .42) & (y > .55) & (y < 1.03); job[door & (y > line(z))] = "dark"; job[door & (y <= line(z)) & (y > .66)] = "saddle"
    big = k == np.bincount(k).argmax(); job[big & (ax > .60) & (z < -.40) & (z > -.9) & (y > .50) & (y < .93)] = "dark"
    job[(np.abs(lo[:, 0]) < .13) & (hi[:, 0] < .13) & (lo[:, 1] > 1.18) & (z < -.33)] = "dark"
    for a, b, w in (
        ((-.708, .87, -.654), (-.158, 1.02, -.605), "veneer"), ((.158, .87, -.654), (.708, 1.02, -.605), "veneer"),
        ((-.733, .879, -.631), (-.646, .990, -.597), "dark"), ((-.142, .591, -.668), (.142, .992, -.444), "stack"),
        ((-.112, .563, -.373), (.112, .693, .891), "deck"), ((-.119, .675, -.557), (.120, .889, -.445), "chrome"),
        ((-.114, .740, -.557), (.115, .884, -.473), "black"), ((-.096, .679, -.474), (.096, .728, -.451), None),
        ((-.531, .871, -.701), (-.225, 1.002, -.622), "black"), ((-.534, .872, -.664), (-.222, 1.011, -.605), "chrome"),
        ((-.510, .848, -.662), (-.240, .969, -.618), None), ((-.502, .860, -.645), (-.248, .962, -.617), None), ((-.433, .917, -.701), (-.325, .990, -.676), None),
        ((-.528, .872, -.685), (-.420, .982, -.630), None), ((-.337, .872, -.688), (-.228, .982, -.633), None),
        ((-.525, .875, -.685), (-.422, .976, -.640), None), ((-.334, .875, -.688), (-.231, .976, -.643), None),
        ((-.525, .875, -.685), (-.423, .972, -.654), None), ((-.334, .875, -.688), (-.232, .972, -.657), None),
        ((-.018, .940, -.637), (.018, .973, -.627), "black"), ((-.021, .933, -.658), (.021, .979, -.618), "chrome"),
        ((-.012, .896, -.570), (.011, .907, -.562), "chrome"), ((-.141, .985, -.855), (.141, 1.036, -.664), "mesh"),
        ((-.059, .596, -.406), (.054, .641, -.223), "chrome"), ((-.028, .745, -.320), (.028, .762, -.264), "chrome"), ((-.021, .758, -.312), (.021, .765, -.270), None),
        ((-.106, .610, -.324), (-.069, .622, -.275), "chrome"), ((.065, .610, -.327), (.104, .619, -.289), None),
        ((-.455, .682, -.753), (-.293, .916, -.471), "dark"), ((-.707, .247, -.953), (-.581, .499, -.851), "black"),
    ): job[exact(a, b)] = w
    for x, y_, z_, w in (
        ((.026, .029), (.0, .0), (0, 0), "dark"), ((.032, .121), (.878, .979), (-.670, -.576), "chrome"), ((.031, .123), (.862, .973), (-.680, -.572), "black"), ((.588, .672), (.896, .978), (-.644, -.612), "chrome"),
        ((.017, .035), (.916, .931), (-.572, -.559), "chrome"), ((.572, .591), (.973, .992), (-.632, -.622), "chrome"),
        ((.0, .097), (.669, .766), (-.059, .263), "saddle"), ((.750, .759), (.694, .905), (-.425, .311), "quilt"), ((.753, .762), (.726, .947), (-.053, .404), "quilt"),
        ((.696, .749), (.683, .697), (-.308, -.140), "saddle"), ((.742, .766), (.712, .784), (-.356, -.193), "chrome"), ((.728, .735), (.441, .613), (-.682, -.514), "mesh"),
    ): job[whole(x, y_, z_, .006)] = w
    ring = (ax < .672) & (y > .86) & (y < .995) & (z > -.69) & (z < -.565) & (hi[:, 0] - lo[:, 0] < .10) & (hi[:, 1] - lo[:, 1] < .10)
    job[ring & ~piping & (job != None) & (job != "black") & (m == LEATHER)] = "chrome"; job[ring & (job == "dark") & (m == PLASTIC)] = "black"  # noqa: E711
    small = (y > .80) & (y < .97) & (z > -.60) & (z < -.45) & (c[:, 0] < -.18) & (hi[:, 0] - lo[:, 0] < .13) & (hi[:, 2] - lo[:, 2] < .09) & (job == "saddle"); job[small] = "switch"
    old = (lo[:, 1] > .29) & (np.minimum(np.abs(lo[:, 0]), np.abs(hi[:, 0])) > .112) & (np.maximum(np.abs(lo[:, 0]), np.abs(hi[:, 0])) < .664) & (lo[:, 2] > -.42) & (hi[:, 2] < .36) & (hi[:, 1] < 1.256) & (lo[:, 1] < 1.10) & ~((hi[:, 1] < .66) & (np.maximum(np.abs(lo[:, 0]), np.abs(hi[:, 0])) < .20))
    job[old & (m >= 90)] = None
    job[(z < -1.06) & (y < .93)] = None
    job[(lo[:, 0] > .062) & (hi[:, 0] < .108) & (lo[:, 1] > .60) & (hi[:, 1] < .66) & (lo[:, 2] > -.345) & (hi[:, 2] < -.265)] = None
    job[(np.abs(q[..., 0]).max(1) < .031) & (y > .664) & (y < .752) & (z > -.33) & (z < -.26) & (job == "saddle")] = "dark"
    # one colour each for the kick panel, the front of the door, the window sill and the foot of the pillar
    soft = np.isin(job.astype(str), ("dark", "saddle", "carpet", "switch", "linen", "quilt", "veneer", "black")) & (ax > .60)
    job[soft & (y > .40) & (y < .80) & (z < -.50) & (z > -.95) & (hi[:, 1] - lo[:, 1] > .02) & (job != "black")] = "dark"
    w = soft & (y > .50) & (y < .80) & (z >= -.50) & (z < .30) & (job != "quilt") & (job != "black"); job[w] = np.where((y < line(z) - .012)[w], "saddle", "dark")
    job[soft & (ax > .70) & (y > .935) & (y < 1.075) & (z > -.95) & (z < .60)] = "dark"
    def strip(x, y_, z_, axis, bins):
        p = q[whole(x, y_, z_, .006) & (c[:, 0] > 0)].reshape(-1, 3); b = np.linspace(*bins)
        return np.array([p[s].mean(0) for u, w in zip(b, b[1:]) for s in [(p[:, axis] >= u) & (p[:, axis] <= w)] if s.any()])
    side = strip((.734, .745), (.804, .958), (-.477, .417), 2, (-.478, .418, 8)) - [.004, 0, 0]
    roll = strip((.290, .716), (.997, 1.048), (-.599, -.589), 0, (.289, .718, 8)) + [0, -.001, .003]
    return job, (roll, side)


def main():
    os.makedirs(bc.CACHE, exist_ok=True); C = bc.lib()
    atlas, pending, cabin, helm, panes = bc.Atlas(), [], bc.Mesh(), bc.Mesh(), bc.Mesh()
    grip = (RIM - .015) / .165; add = bc.Extra(atlas, pending, cabin, HUB, PHI, grip)
    (q, n, uv, m), glass = shell()
    ours = (m >= 90) | np.isin(m, (5, DIALS)); bright = np.isin(m, (5,)) & (np.abs(q[:, :, 0]).max(1) < .60) & (q[:, :, 2].mean(1) > -.7)
    screen = (m == 5) & (np.abs(q.reshape(len(q), 3, 3)[..., 0]).max(1) < .13)
    ours &= ~((m == 5) & ~bright) & ~screen
    keep = ~ours; cabin.add(q[keep], n[keep], uv[keep], m[keep])
    q, n, uv, m = q[ours], n[ours], uv[ours], m[ours]
    X, Y, Z = (lambda p: np.abs(p[..., 0])), (lambda p: p[..., 1]), (lambda p: p[..., 2])
    for value, cut in ((Z, -.62), (Y, .872), (Y, .40), (X, .70), (Y, .905), (Y, .80), (X, .60), (X, .56), (Z, -.50), (Z, -.40), (Y, .50), (Y, .93), (Y, .935), (Y, 1.075), (Y, 1.055), (Z, .42)): q, n, uv, m = split(q, n, uv, m, value, cut)
    k = charts(q, uv, m); job, seam = surfaces(q, n, uv, m, k)
    plain = {"dark": (DARK, LEATHER), "saddle": (SADDLE, LEATHER), "cream": (CREAM, LEATHER), "linen": (LINEN, FABRIC), "carpet": (CARPET, FABRIC), "black": (BLACK, PLASTIC),
             "chrome": (CHROME, CHROME_M), "metal": (SILVER, METAL), "switch": (BLACK, GLOSS)}
    for w, (colour, kind) in plain.items():
        s = job == w
        if s.any(): add((q[s], n[s]), colour, kind)
        print("  ", w, int(s.sum()))
    def picture(s, u, v, im, kind):
        a, b = q[s] @ np.array(u, float), q[s] @ np.array(v, float)
        add.photo((q[s], n[s], np.stack([(a - a.min()) / np.ptp(a), (b.max() - b) / np.ptp(b)], -1)), im, kind)
    left = q.mean(1)[:, 0] < 0; v = job == "veneer"
    for s, seed in ((v & left, 3), (v & ~left, 8)): picture(s, (1, 0, 0), (0, 1, 0), veneer(1000, 270, seed), GLOSS)
    picture(job == "stack", (1, 0, 0), (0, .8, -.6), veneer(520, 760, 5), GLOSS); picture(job == "deck", (1, 0, 0), (0, 0, -1), veneer(300, 1000, 11), GLOSS)
    for s in (left, ~left): picture((job == "quilt") & s, (0, 0, 1), (0, 1, 0), quilt(1100, 340, SADDLE, 52), LEATHER)
    dots = np.full((160, 160, 3), .035); yy, xx = np.mgrid[0:160, 0:160]; dots[((xx + 4 * (yy // 8 % 2)) % 8 - 4) ** 2 + (yy % 8 - 4) ** 2 < 6] = .13
    for s in (left, ~left):
        w = (job == "mesh") & s & (np.abs(q.mean(1)[:, 0]) > .3)
        if w.any(): picture(w, (0, 0, 1), (0, 1, 0), dots, PLASTIC)
    w = (job == "mesh") & (np.abs(q.mean(1)[:, 0]) < .3); picture(w, (1, 0, 0), (0, 0, -1), dots, PLASTIC)
    panes.add(*glass); piping(add, *seam); furnish(add); wheel(add)

    sheet, at = atlas.pack(); H, W = sheet.shape[:2]
    for i, Q, M, t, kind, tw in pending:
        h, w = atlas.items[i].shape[:2]; x, y = at[i]
        t = np.stack([(x + np.clip(t[..., 0], 0, 1) * (w - 1) + .5) / W, (y + np.clip(t[..., 1], 0, 1) * (h - 1) + .5) / H], -1)
        cabin.add(Q[~tw], M[~tw], t[~tw], kind[~tw]); helm.add(Q[tw], M[tw], t[tw], kind[tw])
    print(NAME); bc.write(NAME, C, {"eye": EYE}, cabin, helm, panes, np.array(HUB), PHI, grip, sheet)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Trim the Challenger SRT Hellcat's cabin: models/challenger-hellcat-cockpit.bin and .webp.

The converter had hung a flat instrument screen in front of the binnacle,
turned the car's prints upside down and left the rest one charcoal. The dash,
doors and console keep their own shapes from this repository's history; the
live dials go back into the binnacle, and the vents, bezel, climate panel,
wheel and seats are made here."""
import functools
import importlib.util
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cabin_parts import box, lathe, plate, spline, stitches, tube, turn  # noqa: E402

_s = importlib.util.spec_from_file_location("bentley", os.path.join(HERE, "build-bentley-cabin.py"))
bb = importlib.util.module_from_spec(_s); _s.loader.exec_module(bb)
bc, disc, rounded, fill, text = bb.bc, bb.disc, bb.rounded, bb.fill, bb.text
LEATHER, PLASTIC, GLOSS, METAL, FABRIC, CHROME_M = 90, 91, 92, 93, 94, 7
DIALS, MAP, PAINT = 20, 21, 18
NAME = "challenger-hellcat"; bb.SOURCE = "d43be5a:models/challenger-hellcat-cockpit.bin"
EYE, HUB, PHI, RIM = (-.375, 1.075, .169), (-.37517, .85337, -.28131), -.39182, .1899
ASPECT = 2.4   # of the live gauge sheet, as in GAUGE[22]
DARK, TAN, BLACK, CARPET = (.052, .053, .057), (.53, .285, .135), (.028, .029, .031), (.060, .060, .064)
ROOF, CHROME, SILVER, SATIN, THREAD = (.115, .115, .12), (.80, .81, .82), (.56, .57, .59), (.40, .41, .43), (.72, .72, .73)
RED = (.62, .03, .03)


def weave(w, h, pitch=7):
    """The bezel's gunmetal finish: rows of small raised lozenges."""
    y, x = np.mgrid[0:h, 0:w].astype(float); a, b = (x + y) / pitch, (x - y) / pitch
    f = np.minimum(np.abs(a - np.round(a)), np.abs(b - np.round(b))) * 2; tone = np.where((np.round(a) + np.round(b)) % 2 < 1, .30, .22)
    return np.repeat((tone * (.45 + .75 * f))[..., None], 3, 2) * [.98, 1., 1.05]


def pores(w, h, colour, pitch=46, thread=None):
    """Perforated hide with stitched cross flutes."""
    y, x = np.mgrid[0:h, 0:w].astype(float); r = np.random.default_rng(4).random((h, w)); s = np.full((h, w), .97) + (r - .5) * .06
    s[((x + 4 * (y // 8 % 2)) % 8 - 4) ** 2 + (y % 8 - 4) ** 2 < 2.6] = .42
    side = np.abs(x / w - .5) * 2; bow = y + 70 * side ** 2; f = np.abs(bow / (h / 9) - np.round(bow / (h / 9))) * h / 9
    s *= .62 + .38 * np.clip(f / 11, 0, 1); im = np.array(colour) * s[..., None]
    im[(f < 1.6) & (x % 11 < 7)] = np.array(colour) * 1.35
    return np.clip(im, 0, 1)


def climate(rows):
    W, H = 1160, 260; im = Image.new("RGB", (W, H), (20, 21, 23)); d = ImageDraw.Draw(im)
    for x0, x1, s, ink in rows:
        d.rounded_rectangle([x0, 48, x1, H - 48], 20, fill=(33, 34, 37), outline=(70, 72, 76), width=4)
        if s == "!": d.polygon([((x0 + x1) / 2, 74), ((x0 + x1) / 2 - 42, 176), ((x0 + x1) / 2 + 42, 176)], outline=(236, 50, 36), width=10)
        else: text(d, ((x0 + x1) / 2, H / 2 - 6), s, 40, ink)
        d.line([((x0 + x1) / 2 - 22, H - 66), ((x0 + x1) / 2 + 22, H - 66)], fill=(255, 120, 50) if s in ("SRT", "A/C") else (60, 62, 66), width=7)
    return np.asarray(im, float) / 255


def srt(add, at, h, r, place, colour, kind, wheel=False):
    """The slanted SRT script in raised strokes."""
    glyphs = ([(1.15, .80), (1.05, 1), (.25, 1), (0, .84), (0, .66), (.18, .54), (.86, .48), (1.02, .36), (1.02, .16), (.82, 0), (-.05, 0), (-.12, .18)],
              [(0, 0), (0, 1), (.85, 1), (1.02, .86), (1.02, .66), (.85, .50), (.1, .50)], [(.45, .50), (1.05, 0)], [(-.05, 1), (1.25, 1)], [(.55, 1), (.55, 0)])
    for g, dx in zip(glyphs, (0, 1.38, 1.38, 2.62, 2.62)):
        p = np.array([[(x + dx - 1.95) * h * .95 + (y - .5) * h * .42, (y - .5) * h, 0] for x, y in g]); add(place(tube(p + at, r, 8)), colour, kind, wheel=wheel)


def wheel(add):
    w = dict(wheel=True); a = np.linspace(0, 2 * np.pi, 145)
    R = RIM * np.where(np.sin(a) < -.86, np.minimum(1, .925 / np.maximum(-np.sin(a), .1)), 1.)   # flattened at the bottom
    ring = lambda k, z=0.: np.stack([(R + k) * np.cos(a), (R + k) * np.sin(a), 0 * a + z], 1)
    fat = .0152 + .0024 * (np.exp(-((a - np.pi * .84) / .20) ** 2) + np.exp(-((a - np.pi * .16) / .20) ** 2))
    add(tube(ring(0), fat, 22, caps=False), DARK, LEATHER, **w); c = ring(-.0130, .0066)
    for i0 in range(0, 144, 8):
        seg = c[i0:i0 + 9]; up = np.array([-seg[4][0], -seg[4][1], .09]); add(stitches(seg, up / np.linalg.norm(up), .0042, .0064), THREAD, PLASTIC, **w)
    dome = functools.partial(bb.cover, add, w)
    # the padded boss, with a bright line round the horn pad and the satin foot below it
    half = [(0, .066), (.044, .064), (.074, .055), (.081, .040), (.078, .008), (.070, -.030), (.058, -.062), (.044, -.078), (.022, -.084), (0, -.085)]
    dome(np.c_[spline(half + [(-x, y) for x, y in half[-2:0:-1]], 5, True), np.zeros(5 * (2 * len(half) - 2) + 1)], .008, .016, DARK, LEATHER)
    pad = [(0, .040), (.038, .039), (.056, .033), (.058, .020), (.050, -.018), (.038, -.050), (.024, -.062), (0, -.064)]
    p = spline(pad + [(-x, y) for x, y in pad[-2:0:-1]], 6, True); lift = lambda q: .0238 - .010 * np.clip(np.hypot(q[:, 0] / .080, q[:, 1] / .080), 0, 1) ** 3.2
    line = np.c_[p, lift(p)]; add(tube(line, .0019, 10, caps=False), CHROME, CHROME_M, **w)
    foot = [(-.034, -.0545), (.034, -.0545), (.024, -.0645), (-.024, -.0645)]; dome(np.c_[spline(foot, 5, True), np.zeros(21)], .0190, .0036, SILVER, METAL, .004, 5)
    srt(add, (0, .002, .0245), .0175, .0018, lambda m: m, CHROME, CHROME_M, True)
    for s in (-1, 1):
        # satin arm carrying two switch pods
        arm = [(.062, .050), (.108, .052), (.150, .044), (.172, .024), (.176, .000), (.166, -.022), (.146, -.040), (.112, -.040), (.074, -.034), (.064, .000)]
        dome(np.c_[spline([(s * x, y) for x, y in arm], 5, True), np.zeros(5 * len(arm) + 1)], .0035, .0050, SILVER, METAL, .013, 6)
        up = [(.080, .040), (.112, .043), (.146, .036), (.160, .018), (.158, .001), (.112, -.004), (.080, -.001), (.077, .018)]
        low = [(.080, -.011), (.112, -.013), (.150, -.010), (.153, -.020), (.142, -.031), (.112, -.032), (.084, -.028)]
        for l, z in ((up, .0075), (low, .0070)): dome(np.c_[spline([(s * x, y) for x, y in l], 5, True), np.zeros(5 * len(l) + 1)], z, .0030, BLACK, GLOSS, .006, 5)
        im = Image.new("RGB", (560, 300), (13, 14, 15)); d = ImageDraw.Draw(im); ink = (230, 231, 232)
        if s < 0:
            text(d, (280, 150), "OK", 58, ink)
            for x, y, t in ((280, 40, ((-26, 18), (26, 18), (0, -20))), (280, 262, ((-26, -18), (26, -18), (0, 20))), (92, 150, ((18, -26), (18, 26), (-20, 0))), (468, 150, ((-18, -26), (-18, 26), (20, 0)))): d.polygon([(x + a_, y + b_) for a_, b_ in t], outline=ink, width=6)
        else:
            for x, y, t in ((280, 46, "SET +"), (280, 258, "SET \u2212"), (86, 152, "CANC"), (478, 152, "RES")): text(d, (x, y), t, 50, ink)
            d.ellipse([240, 112, 320, 192], outline=ink, width=6); d.line([(280, 152), (304, 128)], fill=ink, width=7)
        for l in ([(184, 80), (376, 80)], [(184, 222), (376, 222)], [(186, 84), (186, 218)], [(374, 84), (374, 218)]): d.line(l, fill=(56, 58, 62), width=5)
        q, n, uv = plate(.068, .034); add.photo((*turn((q, n), (s * .117, .0195, .0110)), uv), np.asarray(im, float) / 255, GLOSS, **w)
        im = Image.new("RGB", (560, 130), (13, 14, 15)); d = ImageDraw.Draw(im)
        for i, (t, k) in enumerate((("TEL", (90, 200, 110)), ("VR", ink), ("END", (226, 70, 60))) if s < 0 else (("+", ink), ("SEL", ink), ("\u2212", ink))): text(d, (100 + i * 180, 65), t, 50, k)
        for x in (190, 370): d.line([(x, 12), (x, 118)], fill=(56, 58, 62), width=5)
        q, n, uv = plate(.058, .0125); add.photo((*turn((q, n), (s * .114, -.0215, .0104)), uv), np.asarray(im, float) / 255, GLOSS, **w)
        # the split lower spoke and the shift paddle
        leg = spline([(s * .030, -.066, .004), (s * .036, -.105, -.001), (s * .046, -.145, -.002), (s * .056, -RIM * .925 + .012, 0)], 7)
        add(tube(leg, np.interp(np.linspace(0, 1, len(leg)), [0, .5, 1], [.021, .0145, .016]), 18, flat=.55, caps=False), SILVER, METAL, **w)
        pad = [(.108, .030), (.128, .090), (.146, .092), (.158, .082), (.152, .026)]
        dome(np.c_[spline([(s * x, y) for x, y in pad], 5, True), np.zeros(26)], -.032, .0040, CHROME, METAL, .005, 5)
        for l in ([(-.0045, 0), (.0045, 0)], [(0, -.0045), (0, .0045)]) if s > 0 else ([(-.0045, 0), (.0045, 0)],): add(tube([(s * .140 + x, .076 + y, -.0282) for x, y in l], .0009, 6), BLACK, PLASTIC, **w)
    add(lathe([(.036, -.045), (.052, -.016), (.050, .006)], 40), BLACK, PLASTIC, **w)


def outlines(q):
    """The free edges of a surface, longest first."""
    key = np.round(q * 3000).astype(int).reshape(-1, 3); pos, w = np.unique(key, axis=0, return_inverse=True); w = w.reshape(-1, 3); pos = pos / 3000.
    e, n = np.unique(np.sort(np.concatenate([w[:, [0, 1]], w[:, [1, 2]], w[:, [2, 0]]]), 1), axis=0, return_counts=True); near = {}
    for a, b in e[(n == 1) & (e[:, 0] != e[:, 1])]: near.setdefault(a, []).append(b); near.setdefault(b, []).append(a)
    seen, out = set(), []
    for s in near:
        if s in seen: continue
        ends = [[s]]; seen.add(s)
        for _ in range(2):   # walk both ways from the first point
            l = [s]
            while (nx := [x for x in near[l[-1]] if x not in seen]): l.append(nx[0]); seen.add(nx[0])
            ends.append(l)
        l = ends[2][:0:-1] + ends[1]; shut = l[0] in near[l[-1]] and len(l) > 2; out.append(pos[l + l[:1] if shut else l])
    return sorted(out, key=lambda l: -np.linalg.norm(np.diff(l, axis=0), axis=1).sum())


def cord(line, r, seg=8, step=.006):
    """A tube along a modelled edge, evened out so it bends smoothly."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]; k = np.r_[True, np.diff(s) > 1e-6]; t = np.linspace(0, s[-1], max(8, int(s[-1] / step)))
    p = np.stack([np.interp(t, s[k], line[k, j]) for j in range(3)], 1); p[1:-1] = p[1:-1] * .5 + (p[:-2] + p[2:]) * .25
    return tube(p, r, seg)


def vent(add, q):
    """Louvres and a satin frame over one of the dash's air outlets."""
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]).sum(0); n /= np.linalg.norm(n); n = n if n[2] > 0 else -n
    r = np.cross([0, 1., 0], n); r /= np.linalg.norm(r); u = np.cross(n, r); o = q.reshape(-1, 3).mean(0); d = (q - o) @ n
    a, b = (q - o) @ r, (q - o) @ u; f = np.percentile(d, 92); w = np.random.default_rng(2).dirichlet([1, 1, 1], 60); A, B = np.r_[a.ravel(), (a @ w.T).ravel()], np.r_[b.ravel(), (b @ w.T).ravel()]
    lo, hi = b.min(), b.max(); m = 9
    for i in range(1, m):
        y = lo + (hi - lo) * i / m; near = np.abs(B - y) < (hi - lo) * .06
        x0, x1 = A[near].min() + .006, A[near].max() - .006
        if x1 - x0 < .02: continue
        blade = lambda up, out: o + r * np.array([x0, (x0 + x1) / 2, x1])[:, None] + u * (y + up) + n * (f + out)
        add(tube(blade(0, .0052), .0031, 10), (.085, .086, .092), PLASTIC); add(tube(blade(.0008, .0080), .0008, 6), SATIN, METAL)
    add(turn(box(.036, .012, .010, .003), o + r * (A.max() + A.min()) / 2 + n * (f + .010), -np.arcsin(n[1]), np.arctan2(n[0], n[2])), SILVER, METAL)
    h = np.stack([A, B], 1); ang = np.linspace(0, 2 * np.pi, 181); D = np.stack([np.cos(ang), np.sin(ang)], 1); p = h[np.argmax(h @ D.T, 0)]
    edge = np.stack([o + r * p[:, :1] * 1.13 + u * p[:, 1:] * 1.13 + n * (f - .012)] * 2); edge[1] = o + n * (f - .012)
    t = np.concatenate([np.stack([edge[1][:-1], edge[0][:-1], edge[0][1:]], 1)]); add((t, np.broadcast_to(n, t.shape)), BLACK, PLASTIC)     # closes the gap behind the frame
    p = p[np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-5]]; add(cord(o + r * p[:, :1] + u * p[:, 1:] + n * (f + .004), .0024), SATIN, METAL)


def main():
    os.makedirs(bc.CACHE, exist_ok=True); C = bc.lib()
    atlas, pending, cabin, helm, panes = bc.Atlas(), [], bc.Mesh(), bc.Mesh(), bc.Mesh()
    grip = (RIM - .015) / .165; add = bc.Extra(atlas, pending, cabin, HUB, PHI, grip); chrome = lambda m, **k: add(m, CHROME, CHROME_M, **k)
    (q, n, uv, m), glass = bb.shell(); s = m != PAINT; cabin.add(q[~s], n[~s], uv[~s], m[~s]); q, n, uv, m = q[s], n[s], uv[s], m[s]
    k = bb.charts(q, uv, m); o = np.argsort(-np.bincount(k), kind="stable"); rank = np.empty_like(o); rank[o] = np.arange(len(o)); k = rank[k]
    lo = np.stack([np.minimum.reduceat(q.min(1)[(i := np.argsort(k, kind="stable"))], np.r_[0, np.flatnonzero(np.diff(k[i])) + 1])[k]])[0]
    hi = np.maximum.reduceat(q.max(1)[i], np.r_[0, np.flatnonzero(np.diff(k[i])) + 1])[k]
    c = q.mean(1); ax, y, z = np.abs(c[:, 0]), c[:, 1], c[:, 2]; job = np.full(len(q), "dark", object); of = lambda *a: np.isin(k, a)
    near, far = np.minimum(np.abs(lo[:, 0]), np.abs(hi[:, 0])), np.maximum(np.abs(lo[:, 0]), np.abs(hi[:, 0]))

    big = of(0); job[big & (y < .40)] = "carpet"; job[(z < -.70) & (y < .60)] = "carpet"; job[of(4, 72, 85, 97)] = "carpet"; job[(z > .60) & (y < .44)] = "carpet"
    job[of(2, 45, 56, 79, 96, 262, 293)] = "roof"; job[(y > 1.10) & (z > .2) & big] = "roof"
    job[of(8, 9, 46, 126)] = "tan"; job[of(23, 24)] = "tan"; job[of(54, 57)] = "chrome"; job[of(77, 104, 207, 209)] = "gloss"; job[of(339, 376, 303, 305)] = "mesh"
    job[of(6, 52, 55, 429, 439, 443, 86, 88, 423)] = "black"; job[of(25)] = "bezel"; job[of(37)] = "deck"; job[of(53)] = "satin"; job[of(118, 121, 124)] = "satin"; job[of(74, 452)] = "black"
    job[of(73, 82)] = "satin"; job[of(360)] = "upper"; job[of(361)] = "lower"; job[of(464)] = "gate"; job[of(130, 109)] = "satin"
    size = np.linalg.norm(hi - lo, axis=1); job[(size < .035) & (z < -.33) & (ax < .16) & (y > .57) & (y < .68) & ~of(118, 121, 124)] = None    # the old prints, upside down
    job[(near > .112) & (far < .672) & (lo[:, 1] > .185) & (hi[:, 1] < 1.18) & (lo[:, 2] > -.31) & (hi[:, 2] < .612) & ~of(77, 104, 54, 57)] = None   # old seats
    job[(ax > .69) & (size < .05) & (y > .47) & (y < .57) & (z < -.30)] = None; job[of(290, 434, 52, 55, 135, 137, 145, 148, 150, 374)] = None; job[(z < -1.06) & (y < .93) & (m != 9)] = None
    hub = np.array(HUB); job[big & (np.abs(q - [-.373, .82025, -.33475]).max(2).min(1) < .002)] = None        # a cap the converter put over the column
    old = np.isin(m, (24, 25, 7, MAP)) | of(28, 40, 106, 120); cabin.add(q[old], n[old], uv[old], m[old]); job[old] = None
    plain = {"dark": (DARK, LEATHER), "tan": (TAN, LEATHER), "carpet": (CARPET, FABRIC), "roof": (ROOF, FABRIC), "black": (BLACK, PLASTIC), "gloss": (BLACK, GLOSS), "chrome": (CHROME, CHROME_M), "satin": (SILVER, METAL)}
    for w, (colour, kind) in plain.items(): add((q[job == w], n[job == w]), colour, kind)

    def picture(s, u, v, im, kind):
        a, b = q[s] @ np.array(u, float), q[s] @ np.array(v, float); add.photo((q[s], n[s], np.stack([(a - a.min()) / np.ptp(a), (b.max() - b) / np.ptp(b)], -1)), im, kind)
    picture(job == "bezel", (1, 0, 0), (0, 1, 0), weave(1960, 470), PLASTIC); picture(job == "deck", (1, 0, 0), (0, 0, -1), weave(480, 1120), PLASTIC)
    dots = np.full((160, 160, 3), .035); yy, xx = np.mgrid[0:160, 0:160]; dots[((xx + 4 * (yy // 8 % 2)) % 8 - 4) ** 2 + (yy % 8 - 4) ** 2 < 6] = .13
    for t in (339, 376): picture(k == t, (0, 0, 1), (0, 1, 0), dots, PLASTIC)
    for t in (303, 305): picture(k == t, (1, 0, 0), (0, 0, -1), dots, PLASTIC)
    ink = (226, 227, 228); right = (.983, -.009, .186)
    picture(job == "upper", right, (.02, .85, -.55), climate([(270, 400, "\u25b2", ink), (420, 560, "MAX", ink), (580, 720, "!", ink), (740, 880, "OFF", ink)]), GLOSS)
    picture(job == "lower", right, (.02, .78, -.62), climate([(30, 170, "SEAT", ink), (190, 330, "HEAT", ink), (690, 820, "SRT", (240, 60, 46)), (840, 970, "A/C", ink), (990, 1130, "SEAT", ink)]), GLOSS)
    im = Image.new("RGB", (120, 400), (16, 17, 18)); d = ImageDraw.Draw(im)
    for j, t in enumerate("PRNDS"): text(d, (60, 44 + 78 * j), t, 60, (238, 60, 46) if t == "P" else ink)
    picture(job == "gate", (1, 0, 0), (0, 0, -1), np.asarray(im, float) / 255, GLOSS)

    # ---- the binnacle: rev counter left, speedometer right, information display between them, all live
    lean = -.315; W = 384 * ASPECT; r = min(158, W * .2); at = max(r + 34, W / 2 - 390)
    for x, zz, u in ((-.4685, -.5510, 1 - at / W), (-.2610, -.5530, at / W)):
        a, b, t = disc(.0490, 64); add.live(*turn((a, b), (x, .8665, zz), lean), np.stack([u + (t[..., 0] - .5) * 2 * r * 1.06 / W, 1 - 196 / 384 - (t[..., 1] - .5) * 2 * r * 1.06 / 384], -1), DIALS)
        add(turn(lathe([(.0485, .001), (.0492, .006), (.0506, .0085), (.0528, .0085), (.0545, .004), (.0550, -.012)], 72), (x, .8665, zz), lean), SILVER, METAL)
    a, b = (at + r + 14) / W, 1 - (at + r + 14) / W; Q, N, t = plate(.092, .070); add.live(*turn((Q, N), (-.3648, .8690, -.5510), lean), np.stack([a + t[..., 0] * (b - a), 1 - (18 + t[..., 1] * 300) / 384], -1), DIALS)
    add(turn(tube(rounded(.094, .072, .005), .0011, 8), (-.3648, .8690, -.5510), lean), SATIN, METAL)
    # ---- bright edges round the bezel and the console, louvred vents, the start button
    for l in outlines(q[k == 25])[:2]: add(cord(l, .0030), SILVER, METAL)
    for t in (423, 88, 86): vent(add, q[k == t])
    on = lambda m, up=0.: turn(m, np.array([-.147, .718, -.421]) + up * np.array([0, .42, .9]), -.42)
    chrome(on(lathe([(.0135, 0), (.0145, .004), (.0170, .004), (.0190, -.004)], 40))); im = Image.new("RGB", (220, 220), (168, 14, 12)); d = ImageDraw.Draw(im)
    for j, t in enumerate(("ENGINE", "START", "STOP")): text(d, (110, 66 + 44 * j), t, 38, (246, 240, 236))
    Q, N, t = disc(.0137, 40); add.photo((*on((Q, N), .004), t), np.asarray(im, float) / 255, GLOSS)
    # ---- climate knobs, shifter crown, cup-holder rings, sewn lines
    face = np.array([-.15, .59, .79]); yaw = np.arctan2(face[0], face[2]); tip = -np.arcsin(.59)
    for t in (118, 121, 124):
        p = q[k == t].reshape(-1, 3); o = (p.min(0) + p.max(0)) / 2 + face * .006
        for prof, col, kind in (([(.0190, -.006), (.0195, .004), (.0178, .0085), (.0150, .0092)], SILVER, METAL), ([(.0150, .0092), (.0140, .0100), (0, .0100)], BLACK, GLOSS)): add(turn(lathe(prof, 40), o, tip, yaw), col, kind)
        add(turn(tube([(0, .006, .0104), (0, .0135, .0104)], .0010, 6), o, tip, yaw), (.92, .92, .92), PLASTIC)
    top = q[of(6)].reshape(-1, 3); g = top[top[:, 1] > .645].mean(0); add(turn(box(.080, .012, .034, .005), (g[0], .668, g[2])), SILVER, METAL)
    srt(add, (0, 0, 0), .0085, .0009, lambda m: turn(m, (g[0], .6752, g[2]), -np.pi / 2), BLACK, PLASTIC)
    for x, zz in ((.0225, -.0895), (-.0445, -.0135)): chrome(turn(lathe([(.0385, -.002), (.0392, .002), (.0412, .002), (.0424, -.003)], 48), (x, .571, zz), -np.pi / 2))
    for x in (-.082, .082): add(stitches([(x, .6425, .03), (x, .6425, .34)], (0, 1, 0), .0044, .0076), THREAD, PLASTIC)
    add(turn(lathe([(.030, -.012), (.038, -.026), (.042, -.090), (.040, -.20), (0, -.20)], 36), hub, PHI), DARK, PLASTIC)

    # ---- seats: tan hide, perforated and fluted, the badge pressed into the backrest
    hide = lambda w, h, colour, pitch=46, thread=None: pores(w, h, colour)
    for x in (-.378, .378):
        bb.seat(add, x, .135, TAN, (.60, .34, .17), hide, False)
        srt(add, (0, 0, 0), .042, .0026, lambda m: turn(m, (x, .795, .2705), -.29), tuple(v * .62 for v in TAN), LEATHER)
    panes.add(*glass); wheel(add)

    sheet, at = atlas.pack(); H, W = sheet.shape[:2]
    for i, Q, M, t, kind, tw in pending:
        h, w = atlas.items[i].shape[:2]; x, y = at[i]
        t = np.stack([(x + np.clip(t[..., 0], 0, 1) * (w - 1) + .5) / W, (y + np.clip(t[..., 1], 0, 1) * (h - 1) + .5) / H], -1)
        cabin.add(Q[~tw], M[~tw], t[~tw], kind[~tw]); helm.add(Q[tw], M[tw], t[tw], kind[tw])
    print(NAME); bc.write(NAME, C, {"eye": EYE}, cabin, helm, panes, np.array(HUB), PHI, grip, sheet)


if __name__ == "__main__":
    main()

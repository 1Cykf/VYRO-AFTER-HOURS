#!/usr/bin/env python3
"""Improve the Jeep Grand Commander's cabin: models/jeep-grand-commander-cockpit.bin and .webp.

After Jeep's own pictures of the car. The dash, doors and roof of the source cabin are kept, the pale trim greyed a little and
torn roof lining mended from the other side. Made new: the steering wheel, whose rim used to be fixed to the dash, with its
column and the panel under the dials; the navigation screen and the bright line round it; climate, drive-mode and gear
controls; cup holders and armrest; and all three rows of seats, with a floor and side walls under them.

  python3 tools/build-grand-commander-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, GLOSS, HIDE, MAP, METAL, PLASTIC, Cabin, box, font, pad as _pad, picture, rounded, skin, sweep  # noqa: F401
from cabin_parts import disc, lathe, stitches, tube, turn

COLOUR = {"hide": (160, 152, 139), "inset": (150, 142, 129), "black": (34, 34, 36), "carpet": (24, 23, 23), "gloss": (11, 11, 13), "plastic": (30, 30, 32), "soft": (44, 44, 47), "silver": (150, 152, 156), "alloy": (166, 168, 172),
          "dark": (74, 76, 80), "chrome": (222, 224, 227), "void": (5, 5, 6), "thread": (112, 105, 94), "red": (170, 18, 18), "seam": (12, 12, 13), "roof": (104, 100, 93)}
FINISH = {"hide": HIDE, "inset": HIDE, "black": HIDE, "carpet": CLOTH, "gloss": GLOSS, "plastic": PLASTIC, "soft": PLASTIC, "silver": METAL, "alloy": METAL, "dark": METAL, "chrome": METAL, "void": PLASTIC, "thread": PLASTIC, "red": GLOSS, "seam": PLASTIC, "roof": CLOTH}
FLAT = -np.pi / 2


def chair(K, x, dy, dz, slim=1., belts=True):
    """A broad, soft armchair of a seat: shallow bolsters, a seam across the back, and a separate headrest on two posts."""
    go = np.array([x, dy, dz]); soft = lambda p: np.round(np.clip(140 + (p[..., 1] - .28 - dy) * 520, 125, 240)).astype(int); put = lambda m, name, s=235: K.add((m[0] * [slim, 1, 1] + go, m[1]), name, s); n = 34
    for j, (way, across, high, dip, roll) in enumerate((([(.290, -.135), (.345, -.065), (.338, .135), (.322, .400)], [(0, .206), (.3, .230), (1, .226)], .066, .006, .66), ([(.340, .385), (.505, .470), (.705, .535), (.895, .580)], [(0, .220), (.5, .232), (.85, .224), (1, .176)], .056, .008, .66), ([(.938, .570), (1.015, .594), (1.105, .606)], [(0, .070), (.16, .098), (.45, .118), (.75, .114), (.92, .092), (1, .066)], .050, 0., .80))):
        q, line, up = _pad(way, across, high, 1, 0, dip, n, roll, .012 if j < 2 else .002); put(q, "hide", soft)
        if j == 2: continue
        for g in (-.64, .64): put(tube(line(g, .0004)[2:-3], .0017, 7), "thread"); put(stitches(line(g * 1.05, .0012)[3:-3], np.abs(up).mean(0) * [0, 1, -1], .0032, .0066), "thread", 255)
        for i in ((15, 26) if j else (17,)): row = np.array([[np.interp(i, np.arange(n), line(g, .0004)[:, k]) for k in range(3)] for g in np.linspace(-.63, .63, 25)]); put(tube(row, .0017, 7), "thread")
    for s in (-1, 1): put(tube([(s * .048, .880, .578), (s * .048, .960, .592)], .0060, 12), "chrome"); put(turn(box(.026, .095, .46, .012), (s * .212, .235, .145)), "hide", 190)
    put(turn(box(.37, .48, .034, .016), (0, .575, .612), -.30), "hide", 190); put(turn(box(.40, .060, .46, .020), (0, .230, .145)), "plastic", 120); s = -np.sign(x)
    if belts: put(turn(box(.024, .055, .030, .006), (s * .236, .385, .375), .3), "gloss"); put(turn(box(.018, .016, .006, .002, 3), (s * .236, .4110, .3870), .3 - np.pi / 2), "red")


def main():
    K = Cabin("jeep-grand-commander", "72a9eef", COLOUR, FINISH); c, w = K.c, K.w; add, text, show, sew = K.add, K.text, K.show, K.sew; lo, hi, wide = c.lo, c.hi, K.wide
    inside = lambda x0, x1, y0, y1, z0, z1: (lo[:, 0] > x0) & (hi[:, 0] < x1) & (lo[:, 1] > y0) & (hi[:, 1] < y1) & (lo[:, 2] > z0) & (hi[:, 2] < z1)

    # ------------------------------------------------ the cream trim, toned down in the picture itself
    im = K.sheet.im; top = im[:im.shape[0] // 2]; f = top.astype(float); r, g, b = f[..., 0], f[..., 1], f[..., 2]; cream = np.clip((f.mean(-1) - 105) / 45, 0, 1) * np.clip((r - b - 4) / 6, 0, 1) * (r >= g - 2); f *= 1 - cream[..., None] * np.array([.20, .187, .163]); top[:] = np.round(f).astype(np.uint8); print("   cream", round(float(cream.mean()), 3))

    # ------------------------------------------------ what goes: the fixed wheel, all seats, the lever and smeared switches
    wheel = inside(-.575, -.175, .860, 1.225, -.582, -.390); seats = inside(-.64, .64, .50, 1.46, -.480, .365) & (hi[:, 2] > -.10) & (wide > .20) | inside(-.64, .64, .55, 1.40, .42, 1.26) & (lo[:, 1] < 1.24)
    lever = inside(-.03, .070, .715, .880, -.530, -.340) | inside(-.080, -.010, .720, .795, -.632, -.570); gone = wheel | seats | lever | inside(-.115, .115, .630, .730, -.325, -.205) | inside(-.12, .12, .78, .91, -.20, .20) | inside(-.53, -.21, .98, 1.10, -.79, -.67) & (np.bincount(c.k, c.m == 91) == 0); print("   gone", int(wheel.sum()), int(seats.sum()), int(lever.sum())); c.keep &= ~gone[c.k]; m = c.c; c.keep &= ~((c.m == 92) & (m[:, 0] > -.62) & (m[:, 0] < -.20) & (m[:, 1] > .94) & (m[:, 1] < 1.02) & (m[:, 2] > -.75) & (m[:, 2] < -.66))   # the broken end of the wood strip
    q = c.v["p"].reshape(-1, 3, 3) / 12000.; m = q.mean(1); have = m[c.keep]; up = c.keep & np.isin(c.m, (90, 91)) & (m[:, 2] > .90) & (m[:, 1] > 1.02)   # roof lining and pillars missing on one side come from the other
    from scipy.spatial import cKDTree
    far = cKDTree(have).query(m[up] * [-1, 1, 1])[0] > .035; t = np.where(up)[0][far]; v = c.v.reshape(-1, 3)[t][:, ::-1].copy(); v["p"][..., 0] *= -1; v["n"][..., 0] *= -1; c.extra.append(v); print("   mended", len(t))

    # ------------------------------------------------ navigation screen: glass, frame, keys and two knobs
    s = c.v["p"].reshape(-1, 3, 3)[(c.m == MAP)].reshape(-1, 3) / 12000.; a, b_ = s[s[:, 1] < s[:, 1].min() + .004].mean(0), s[s[:, 1] > s[:, 1].max() - .004].mean(0); lean = float(np.arctan2(a[2] - b_[2], b_[1] - a[1])); mid = (s.min(0) + s.max(0)) / 2; W, H = np.ptp(s[:, 0]), float(np.hypot(b_[1] - a[1], b_[2] - a[2])); print("   screen", mid.round(3), W.round(3), round(H, 3), "aspect", round(float(W / H), 2), "lean", round(lean, 2))
    c.keep &= c.m != MAP; k = dict(x=-lean); on = lambda x, y, up=0.: mid + [x, y * np.cos(lean) + up * np.sin(lean), -y * np.sin(lean) + up * np.cos(lean)]
    add(turn(box(W + .014, H + .030, .008, .0035), on(0, -.006, .0030), **k), "gloss"); K.screen((W, H), on(0, 0, .0078), MAP, **k); add(turn(tube(rounded(W + .015, H + .031, .006), .0013, 7), on(0, -.006, .0062), **k), "dark"); text((W * .9, .0075), on(0, -H / 2 - .0100, .0076), "HOME     MAP     MEDIA     PHONE     APPS", scale=.74, **k)

    way_ = np.array([(-.196, 1.108), (-.100, 1.114), (.020, 1.116), (.120, 1.114), (.214, 1.108), (.226, 1.090), (.216, 1.050), (.196, 1.012), (.165, .990), (.135, .974), (.110, .966), (.010, .965), (-.090, .966), (-.115, .974), (-.145, .990), (-.176, 1.012), (-.198, 1.050), (-.208, 1.090), (-.196, 1.108)]); c0 = c.keep.copy(); c.keep &= hi[c.k][:, 2] < -.45
    t = np.linspace(0, len(way_) - 1, 145); xy = np.stack([np.interp(t, np.arange(len(way_)), way_[:, i]) for i in (0, 1)], -1); ring = lambda a, n: np.stack([np.convolve(np.r_[a[-n - 1:-1, i], a[:, i], a[1:n + 1, i]], np.ones(2 * n + 1) / (2 * n + 1), "valid") for i in range(a.shape[1])], -1); xy = ring(xy, 2); z = K.hit(xy[:, 0], xy[:, 1], 2, 1)[:, 2]; z = np.interp(np.arange(145), np.where(np.isfinite(z))[0], z[np.isfinite(z)]); z = np.array([z[np.arange(i - 3, i + 4) % 144].max() for i in range(145)]); add(tube(np.c_[xy, ring(z[:, None], 4)[:, 0] + .0012], .0024, 10), "chrome")

    # ------------------------------------------------ climate panel and the switches under it
    p = np.array([.0095, .9100, -.5990]); k = dict(x=-.10); at = lambda x, y, up=0.: p + [x, y + up * .10, -y * .10 + up]
    add(turn(box(.292, .074, .010, .004), at(0, 0, .0010), **k), "gloss"); add(turn(tube(rounded(.293, .075, .010), .0015, 8), at(0, 0, .0052), **k), "alloy"); add(turn(box(.206, .058, .004, .0018), at(0, 0, .0062), **k), "soft")
    for x in (-.1235, .1235): K.knob(at(x, 0, .0060), .0150, .0130, "", "dark", **k)
    K.knob(at(0, -.0130, .0080), .0095, .0100, "", "alloy", **k)
    for i, (t, ink) in enumerate((("AUTO", (232, 234, 237)), ("SYNC", (232, 234, 237)), ("+", (236, 120, 40)), ("FRONT", (232, 234, 237)), ("+", (236, 120, 40)), ("REAR", (232, 234, 237)))): text((.0300, .0170), at((i - 2.5) * .0325, .0150, .0088), t, "gloss", ink, .74 if t == "+" else .50, **k)
    for x, t in ((-.0815, "A/C"), (-.0480, "MAX"), (.0480, "MODE"), (.0815, "OFF")): text((.0300, .0170), at(x, -.0120, .0088), t, "gloss", scale=.50, **k)
    q = np.array([.0090, .8180, -.6220]); add(turn(box(.186, .036, .008, .003), q, **k), "gloss"); add(turn(tube(rounded(.187, .037, .006), .0010, 7), q + [0, 0, .0036], **k), "dark")
    for x, t in ((-.052, "ESC"), (.052, "P-VIEW")): text((.0420, .0180), q + [x, 0, .0046], t, "soft", scale=.42, **k)
    show((.0420, .0180), q + [0, 0, .0046], picture(210, 90, (44, 44, 47), lambda d, u: (d.polygon([(105 * u, 16 * u), (74 * u, 72 * u), (136 * u, 72 * u)], outline=(226, 34, 28), width=7 * u), d.polygon([(105 * u, 38 * u), (92 * u, 62 * u), (118 * u, 62 * u)], outline=(226, 34, 28), width=5 * u))), **k)
    k = dict(x=-.54); K.knob(np.array([-.0480, .7660, -.5990]), .0215, .0170, "AUTO", "alloy", **k); show((.0580, .0100), (-.0480, .7360, -.5830), picture(300, 52, (30, 30, 32), lambda d, u: d.text((150 * u, 26 * u), "SELEC-TERRAIN", fill=(228, 229, 230), font=font(32 * u), anchor="mm")), **k)

    # ------------------------------------------------ console: gear lever in its bright frame, buttons, cup holders, armrest
    add(turn(box(.196, .392, .010, .004), (.0095, .7200, -.4000), x=FLAT), "gloss"); add(turn(tube(rounded(.197, .393, .012), .0022, 9), (.0095, .7250, -.4000), x=FLAT), "alloy"); k = dict(x=FLAT)
    g0 = np.array([.0480, .7255, -.4850]); add(turn(tube(rounded(.088, .150, .012), .0034, 10), g0, **k), "alloy"); sq = lambda a, b: np.array(rounded(a, b, min(a, b) * .3)); rows = [np.c_[g0[0] + o[:, 0], np.full(len(o), g0[1] + h), g0[2] - .006 * h / .06 + o[:, 1]] for o, h in ((sq(.082, .144), .001), (sq(.074, .118), .012), (sq(.060, .088), .024), (sq(.050, .064), .038), (sq(.034, .044), .054), (sq(.026, .032), .066))]; rows = [np.vstack([r, r[:1]]) for r in rows]; add(skin(rows, tuple(g0), True), "black")
    lean_ = .10; tip = lambda h: g0 + [0, .058 + h * np.cos(lean_), h * np.sin(lean_)]; q_ = np.linspace(0, 1, 18); add(sweep(np.array([tip(h) for h in .094 * q_]), np.interp(q_, [0, .2, .6, .9, 1], [.0130, .0150, .0205, .0220, .0100]), np.interp(q_, [0, .2, .6, .9, 1], [.0150, .0170, .0270, .0300, .0130]), (0, 0, 1), 32, 3)[0], "black")
    for s in (-1, 1): add(sweep(np.array([tip(h) + [s * w_, 0, .002] for h, w_ in ((.004, .0128), (.025, .0158), (.050, .0196), (.072, .0212))]), .0110, .0026, (1, 0, 0), 16, 2)[0], "alloy")
    show((.0150, .0600), g0 + [-.0560, .0012, 0], picture(75, 300, (11, 11, 13), lambda d, u: [d.text((37 * u, (45 + i * 70) * u), t, fill=(238, 96, 40) if i == 0 else (222, 224, 227), font=font(48 * u), anchor="mm") for i, t in enumerate("PRND")]), **k)
    for i, t in enumerate(("(P)", "HOLD", "ECO")): p_ = np.array([-.0500, .7265, -.5300 + i * .0400]); add(turn(box(.0420, .0310, .0060, .0025), p_, **k), "soft"); text((.0360, .0170), p_ + [0, .0033, 0], t, "soft", scale=.56, **k)
    a = np.linspace(-np.pi + .30, np.pi - .30, 49); cups = np.array([(.0095 + .0465 + .0440 * np.cos(b), .0440 * np.sin(b)) for b in a] + [(.0095 - .0465 - .0440 * np.cos(b), -.0440 * np.sin(b)) for b in a]); cups = np.vstack([cups, cups[:1]]); add(tube(np.c_[cups[:, 0], np.full(len(cups), .7262), -.3000 + cups[:, 1]], .0042, 12), "chrome")
    for x in (-.0370, .0560): add(turn(lathe([(.0430, .0012), (.0400, .0010), (0, .0010)], 48), (x, .7250, -.3000), **k), "void", 110); add(turn(tube(np.c_[.036 * np.cos(np.linspace(0, 2 * np.pi, 49)), .036 * np.sin(np.linspace(0, 2 * np.pi, 49)), np.zeros(49)], .0010, 6), (x, .7264, -.3000), **k), "dark")
    add(turn(box(.196, .125, .350, .010), (.0050, .7830, -.0150)), "plastic", 170); add(turn(box(.212, .064, .368, .026, 7), (.0050, .8700, -.0200)), "hide"); edge = np.array(rounded(.176, .332, .030)); edge = np.vstack([edge, edge[:1]]); sew(np.c_[.0050 + edge[:, 0], np.full(len(edge), .9018), -.0200 + edge[:, 1]], np.array([0, 1., 0]))

    # ------------------------------------------------ under the dials: the lower panel, steering column, stalks and start button
    u = np.linspace(0, 1, 25); top_ = lambda y: np.interp(y, [.780, .800, .900, .938, .946, .984, .998, 1.004], [-.790, -.757, -.712, -.704, -.684, -.680, -.690, -.770]); face = lambda ys: skin(np.array([[(-.600 + .405 * b, y, top_(y) + .034 * b ** 3) for b in u] for y in ys]), (-.4, .9, -1.4)); add(face(np.linspace(.780, .936, 12)), "hide", 200); add(face(np.linspace(.940, 1.004, 17)), "soft", 190); add(tube(np.array([(-.600 + .405 * b, .940, -.6960 + .034 * b ** 3) for b in u]), .0024, 8), "alloy")
    K.cluster((-.4820, 1.0470, -.7695), (-.2710, 1.0470, -.7695), .0440, .20, .046); add(turn(box(.310, .110, .006, .002), (-.3700, 1.1180, -.8150)), "void", 120)
    f = np.linspace(0, 1, 10); hub = np.array([-.3750, 1.0350, -.5800]); add(sweep(np.c_[np.full(10, hub[0]), .9700 + .0560 * f, -.7400 + .1650 * f], .0700 - .0120 * f, .0500 - .0060 * f, (0, 1, 0), 28, 3)[0], "plastic", 200)
    for s in (-1, 1): add(sweep(np.array([hub + [s * (.045 + .120 * b), .012 + .010 * b, .004] for b in f]), .0075 + .0040 * (f > .55), .0065 + .0030 * (f > .55), (0, 0, 1), 16, 2)[0], "plastic")
    k = dict(y=-.42); b0 = np.array([-.1960, .9280, -.6190]); add(turn(lathe([(.0230, -.006), (.0230, .0040), (.0205, .0065), (.0180, .0045)], 48), b0, **k), "alloy"); K.face(b0 + [0, 0, .0046], .0184, picture(180, 180, (18, 18, 20), lambda d, u: [d.text((90 * u, (62 + i * 29) * u), t, fill=(150, 214, 240), font=font(24 * u), anchor="mm") for i, t in enumerate(("ENGINE", "START", "STOP"))]), **k)

    # ------------------------------------------------ three rows of seats, floor, walls and the gap beside the dials
    c.keep = c0
    from scipy.interpolate import RectBivariateSpline
    lining = RectBivariateSpline([1.02, 1.20, 1.40, 1.60, 1.82], [0, .1, .2, .3, .4, .5, .6], np.array([[1.566, 1.566, 1.565, 1.560, 1.550, 1.538, 1.512], [1.560, 1.560, 1.560, 1.550, 1.540, 1.525, 1.470], [1.595, 1.595, 1.590, 1.580, 1.565, 1.540, 1.505], [1.612, 1.610, 1.603, 1.590, 1.568, 1.530, 1.485], [1.545, 1.548, 1.545, 1.535, 1.515, 1.460, 1.410]]), kx=2, ky=2); add(skin(np.array([[(x, float(lining(z, abs(x))[0, 0]) - .012, z) for x in np.linspace(-.6, .6, 41)] for z in np.linspace(1.02, 1.82, 25)]), (0, 3, 1.4)), "roof", 215); add(turn(box(.200, .060, .014, .004), (-.2300, 1.5860, 1.0050)), "roof", 215)
    for x in (-.3700, .3700): chair(K, x, .360, -.335, 1.08)
    for x in (-.3500, .3500): chair(K, x, .370, .560, 1.14, False)
    for x in (-.2700, .2700): chair(K, x, .390, 1.250, 1.06, False)
    for s in (-1, 1): add(skin(np.array([[(s * .800, h, z) for h in np.linspace(.36, 1.00, 8)] for z in np.linspace(-1.00, 2.05, 18)]), (s * 1.6, .6, .5)), "inset", 120)
    add(turn(box(1.58, .008, 3.05, .003, 2), (0, .3700, .530)), "carpet", 150); add(turn(box(1.50, .640, .010, .004, 2), (0, .700, 2.060)), "inset", 120); add(turn(box(.620, .400, .008, .003, 2), (-.340, .920, -.830)), "void", 150); add(turn(box(1.40, .480, .008, .003, 2), (0, .600, -1.120)), "void", 120)
    for x in (-.370, .370): add(turn(box(.44, .010, .52, .004), (x, .3830, -.62)), "black", 190); add(tube(np.array([(x + p_[0], .3890, -.62 + p_[1]) for p_ in rounded(.432, .512, .03)]), .0032, 7), "thread", 200)

    # ------------------------------------------------ the wheel: stitched leather, shield pad, bright loops round the buttons, framed lower spoke
    w.keep[:] = False; on = dict(to=w); R0, r = .1860, .0168; a = np.linspace(0, 2 * np.pi, 161); loop = np.c_[np.sin(a) * R0, np.cos(a) * R0, np.full(161, .010)]; add(tube(loop, r, 28), "black", **on)
    for j in (24, 57, 103, 136): add(tube(loop[j - 1:j + 1] * [1, 1, 1], r + .0003, 28), "seam", **on)
    inner = loop * [1 - r * 1.03 / R0, 1 - r * 1.03 / R0, 1]
    for i in range(0, 160, 5): n = -loop[min(i + 2, 160)] * [1, 1, 0]; sew(inner[i:i + 6] + [0, 0, .003], n / np.linalg.norm(n), to=w)
    f = np.linspace(0, 1, 18)
    for s in (-1, 1):
        add(sweep(np.c_[s * (.050 + .124 * f), .008 - .002 * f, .009 + 0 * f], .0350 - .0060 * np.sin(f * np.pi / 2) - .006 * f ** 4, .0085, (0, 0, 1), 28, 4)[0], "black", **on)
        pod = np.array([(.0740, .0370), (.1100, .0385), (.1420, .0360), (.1560, .0270), (.1590, .0120), (.1540, -.0060), (.1420, -.0190), (.1180, -.0225), (.0740, -.0230)]); t = np.linspace(0, 8, 41); e = np.stack([np.convolve(np.pad(np.interp(t, np.arange(9), pod[:, i]), 2, "edge"), np.ones(5) / 5, "valid") for i in (0, 1)], -1); put = lambda e_, z: np.c_[s * e_[:, 0], e_[:, 1], np.full(len(e_), z)]
        shut = np.vstack([e, e[:1]]); mid_ = np.array([.115, .008]); add(skin([put(shut, .0120), put(shut, .0190), put(mid_ + (shut - mid_) * .97, .0205), put(mid_ + (shut - mid_) * .5, .0208), put(mid_ + (shut - mid_) * .01, .0208)], (s * .115, .008, 0), True), "gloss", **on); add(tube(put(e[:33], .0200), np.interp(np.arange(33), [0, 8, 20, 32], [.0016, .0024, .0034, .0012]), 12), "alloy", **on)
        for y, h_, l in ((.0190, .0220, ("<", "OK", ">") if s < 0 else ("SET+", "RES", "SET-")), (-.0085, .0200, ("VOICE", "CALL", "END") if s < 0 else ("CNCL", "GAP", "LIM"))):
            for j, t_ in enumerate(l): x_ = (.0915 + .0225 * (2 - j if s < 0 else j)) ; p_ = np.array([s * x_, y, .0222]); add(turn(box(.0212, h_, .0046, .0018), p_), "soft", **on); text((.0190, .0110), p_ + [0, 0, .0026], t_, "soft", (226, 60, 46) if t_ == "END" else (228, 229, 230), .72 if len(t_) < 3 else .50, to=w)
        add(sweep(np.c_[s * (.0500 - .0060 * f), -.060 - .118 * f, .0095 + 0 * f], .0125 + .004 * f ** 3, .0085, (0, 0, 1), 22, 4)[0], "black", **on)
    add(turn(box(.0800, .0300, .0150, .0060), (0, -.1610, .0095)), "black", **on); u_ = np.array([(-.0370, -.0700), (-.0335, -.1100), (-.0300, -.1360), (-.0230, -.1455), (0, -.1470), (.0230, -.1455), (.0300, -.1360), (.0335, -.1100), (.0370, -.0700)]); t = np.linspace(0, 8, 41); add(tube(np.c_[np.stack([np.convolve(np.pad(np.interp(t, np.arange(9), u_[:, i]), 2, "edge"), np.ones(5) / 5, "valid") for i in (0, 1)], -1), np.full(41, .0165)], .0032, 12), "alloy", **on)
    t = np.linspace(0, 2 * np.pi, 97); pw = lambda f_, e_: np.sign(f_) * np.abs(f_) ** e_; pad = lambda f_, z: np.stack([.0860 * f_ * pw(np.cos(t), .50) * np.where(np.sin(t) < 0, 1 + .30 * np.sin(t), 1 + .03 * np.sin(t)), -.0020 + np.where(np.sin(t) > 0, .0560, .0760) * f_ * pw(np.sin(t), .62), np.full(97, z)], -1)
    add(skin([pad(.80, -.040), pad(.95, -.015), pad(1.0, .006), pad(1.0, .0170), pad(.965, .0245), pad(.88, .0290), pad(.65, .0318), pad(.3, .0332), pad(.01, .0335)], (0, 0, -.02), True), "black", **on)
    q, n, uv = disc((0, .004, .0350), .0275, .0275); K.panel((q, n, uv), K.sheet.put(picture(200, 200, (24, 24, 26), lambda d, u: d.text((100 * u, 98 * u), "Jeep", fill=(226, 228, 231), font=font(76 * u), anchor="mm"))), GLOSS, w); add(tube(np.c_[.0285 * np.cos(t), .004 + .0285 * np.sin(t), np.full(97, .0346)], .0022, 12), "chrome", **on)
    K.save()


if __name__ == "__main__": main()

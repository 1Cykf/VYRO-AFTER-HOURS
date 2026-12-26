#!/usr/bin/env python3
"""Finish the Lincoln Navigator's cabin after photographs of the 2018-24 car.

A wider gauge display, the star on the wheel, labelled wheel, gear, climate and drive mode controls, satin trim in place of
glaring white, sun visors folded up out of the view, whole head restraints and third row, and the gaps in the dash, doors and
foot wells closed.

  python3 tools/build-lincoln-navigator-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, METAL, PLASTIC, Cabin, box, font, picture, surface, turn
from cabin_parts import stitches, tube

SOURCE = "6bfcd77"
COLOUR = {"alloy": (128, 130, 134), "hide": (112, 80, 52), "brown": (60, 42, 28), "trim": (112, 114, 118), "chrome": (205, 207, 211), "gloss": (9, 10, 12), "dark": (22, 22, 24), "glyph": (186, 188, 190), "thread": (190, 158, 118), "liner": (44, 43, 42), "red": (150, 20, 18)}
FINISH = {"alloy": METAL, "hide": HIDE, "brown": HIDE, "trim": METAL, "chrome": METAL, "gloss": GLOSS, "dark": PLASTIC, "glyph": PLASTIC, "thread": PLASTIC, "liner": CLOTH, "red": GLOSS}
INK, COPPER = (232, 233, 235), (217, 178, 124)


def star(put, at, slope, w, h, r):
    """The Lincoln star: an upright rounded frame crossed by a long four-pointed star, leaning with the pad."""
    lean = lambda q: q * [1, 1, 0] + np.outer(q[:, 1], [0, 0, slope]) + at
    a = np.linspace(0, 2 * np.pi, 49)[:-1]; q = np.stack([w / 2 * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .5, h / 2 * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .5, 0 * a], 1); put(tube(lean(np.r_[q, q[:1]]), r, 9, caps=False), "chrome")
    for d in ((0, h / 2), (0, -h / 2), (w / 2, 0), (-w / 2, 0)): d = np.array([*d, 0.]); put(tube(lean(np.array([0 * d, d * .5, d])), [r * 1.5, r * .95, r * .45], 9), "chrome")


def main():
    K = Cabin("lincoln-navigator", SOURCE, COLOUR, FINISH, room=8); c, w = K.c, K.w; lo, hi = c.lo, c.hi
    inside = lambda x0, x1, y0, y1, z0, z1: (lo[:, 0] > x0) & (hi[:, 0] < x1) & (lo[:, 1] > y0) & (hi[:, 1] < y1) & (lo[:, 2] > z0) & (hi[:, 2] < z1)
    def out(name, *b, kind=None): m = inside(*b)[c.k] & c.keep & (True if kind is None else np.isin(c.m, kind)); print("  ", name, int(m.sum())); c.keep &= ~m
    def paint(p, s, name): p.v["uv"][s] = np.round(K.sheet.uv(K.tile[name], .5, .5) * 8192); p.v["m"][s] = FINISH[name]

    # ------------------------------------------------ satin trim, dark seals, soft white symbols
    for p in (c, w):
        size = (p.hi - p.lo).max(1)[p.k]; bright = p.base.max(1) > 150; s = p.m == METAL; paint(p, s & bright, "trim"); s = p.m == PLASTIC; paint(p, s & bright & (size > .030), "dark"); paint(p, s & bright & (size <= .030), "glyph")
    paint(c, inside(-.15, .13, 1.11, 1.37, -.845, -.78)[c.k] & (c.m == METAL), "gloss")

    # ------------------------------------------------ sun visors folded up
    out("visors", -.60, .60, 1.585, 1.75, -.76, -.45, kind=(HIDE, PLASTIC, METAL)); q = c.v["p"][c.keep].astype(float) / 12000; mid = q.mean(1); up = (mid[:, 1] > 1.60) & (np.abs(mid[:, 0]) < .62) & (mid[:, 2] > -.72) & (mid[:, 2] < -.30); print("   roof over the visors", mid[up][:, 1].min().round(3), mid[up][:, 1].max().round(3)) if up.any() else print("   no roof found")
    for s in (-1, 1):
        at = np.array([s * .345, 1.700, -.545]); K.add(turn(box(.400, .012, .170, .005, 5), at, -.30), "liner"); K.add(turn(box(.150, .004, .072, .0015, 3), at + [0, -.0075, .002], -.30), "dark"); K.add(tube([at + [-s * .200, 0, -.060], at + [-s * .235, .004, -.066]], .0040, 10), "dark")

    # ------------------------------------------------ head restraints and the third row
    for b in ((-.60, .60, 1.33, 1.60, -.08, .09), (-.60, .60, 1.33, 1.60, .85, 1.02)): out("torn head restraints", *b, kind=(HIDE,))
    out("torn third row", -.62, .62, .74, 1.61, 1.21, 2.00, kind=(HIDE,))
    def rest(x, y, z, a, b, d):
        K.add(turn(box(a, b, d, .044, 7), (x, y, z), -.10), "hide"); f = z + d / 2 + .0012
        for g in (-1, 1): K.add(tube([(x + g * .045, y - b * .5 - .065, z - .004), (x + g * .045, y - b * .40, z)], .0055, 12), "chrome")
    for s in (-1, 1): rest(s * .456, 1.468, .005, .236, .205, .118); rest(s * .458, 1.462, .930, .234, .185, .108); rest(s * .330, 1.475, 1.905, .215, .160, .095)
    rest(0, 1.440, 1.900, .180, .120, .085)
    for x, a in ((-.345, .345), (0, .325), (.345, .345)):
        K.add(turn(box(a - .004, .155, .520, .042, 6), (x, .835, 1.485), -.05), "hide"); K.add(turn(box(a - .004, .600, .130, .042, 6), (x, 1.110, 1.810), -.16), "hide")
        for g in (-.30, .30): K.sew([(x + g * a, .9145, 1.270), (x + g * a, .8935, 1.690)], (0, 1, 0))
    K.add(turn(box(1.02, .420, .480, .02), (0, .560, 1.500)), "dark"); K.add(turn(box(1.02, .700, .030, .01), (0, 1.060, 1.900), -.16), "dark")

    # ------------------------------------------------ gaps closed from behind
    fill = lambda a, b, d, at, name="dark", s=150, **k: K.add(turn(box(a, b, d, .003, 2), at, **k), name, s)
    for s in (-1, 1): fill(.010, .900, 2.15, (s * .905, .760, -.120)); fill(.012, .560, .420, (s * .800, .660, -1.100)); fill(.560, .150, .012, (s * .430, 1.075, -1.010), "brown", 170); fill(.560, .012, .150, (s * .430, .985, -.930), "brown", 120)
    fill(.300, .200, .012, (0, 1.080, -.900), "brown", 150)
    fill(1.62, .460, .012, (0, .900, -1.130), "dark", 120); out("sticker on the windscreen", -.60, -.20, 1.20, 1.70, -1.60, -1.18, kind=(PLASTIC, METAL))
    def lining(A, B, axis, sel, sink, drop, keep=lambda q: True):
        """A smooth skin just behind the torn hide, showing only through its holes; not carried over real edges."""
        whole = c.keep.copy(); c.keep &= (c.m == HIDE) & sel; i, j = [k for k in range(3) if k != axis]; h = K.hit(A.ravel(), B.ravel(), axis, 1)[:, axis].reshape(A.shape); c.keep[:] = whole; print("   lining over", int(np.isnan(h).sum()), "holes of", h.size)
        for _ in range(3):
            pad = np.pad(h, 2, constant_values=np.nan); near = np.nanmedian(np.stack([pad[2 + a:pad.shape[0] - 2 + a or None, 2 + b:pad.shape[1] - 2 + b or None] for a in range(-2, 3) for b in range(-2, 3)]), 0); h = np.where(np.isnan(h) | (np.abs(h - near) > .012), near, h)
        h = np.where(np.isnan(h), -9, h) - sink; p = np.zeros(A.shape + (3,)); p[..., i], p[..., j], p[..., axis] = A, B, h; gb, ga = np.gradient(h, B[:, 0], A[0]); n = np.zeros_like(p); n[..., i], n[..., j], n[..., axis] = -ga, -gb, 1; q, n = surface(p, n / np.linalg.norm(n, axis=-1, keepdims=True)); ok = (np.ptp(q[..., axis], axis=1) < drop) & (q[..., axis].min(1) > -5) & keep(q); K.add((q[ok], n[ok]), "hide")
    x, z = np.meshgrid(np.linspace(-.700, .700, 57), np.linspace(-1.215, -.880, 19)); lining(x, z, 1, (c.c[:, 1] > 1.18) & (c.c[:, 2] < -.80), .0040, .012, lambda q: q[..., 1].min(1) > 1.285)
    x, y = np.meshgrid(np.linspace(-.310, -.140, 24), np.linspace(1.045, 1.195, 22)); lining(x, y, 2, (c.c[:, 2] < -.78) & (c.c[:, 2] > -1.0), .0025, .020)

    # ------------------------------------------------ gauge display
    out("old gauge display", -.60, -.25, 1.19, 1.32, -.965, -.915, kind=(DIALS,)); at, tilt = np.array([-.4255, 1.2460, -.9400]), -.19; K.add(turn(box(.372, .1120, .008, .003), at, tilt), "gloss"); K.screen((.3560, .0978), at + [0, .0010, .0050], DIALS, x=tilt)

    # ------------------------------------------------ gear keys, hazard, start button
    n = np.array([0, .89, .45]); lean = -np.arctan2(.89, .45)
    for x, t in ((-.1063, "P"), (-.0690, "R"), (-.0393, "N"), (-.0096, "D")): K.text((.0215, .0165), np.array([x, 1.0968, -.7903]) + n * .0016, t, ink=COPPER if t == "D" else INK, scale=.80, x=lean)
    def hazard(d, u): d.polygon([(48 * u, 14 * u), (84 * u, 76 * u), (12 * u, 76 * u)], outline=(236, 60, 44), width=int(6 * u)); d.polygon([(48 * u, 36 * u), (64 * u, 65 * u), (32 * u, 65 * u)], outline=(236, 60, 44), width=int(4 * u))
    K.show((.0190, .0180), (-.0081, 1.1472, -.7886), picture(96, 90, COLOUR["gloss"], hazard), GLOSS, x=-.33)
    def start(d, u): d.ellipse([6 * u, 6 * u, 134 * u, 134 * u], outline=(150, 152, 156), width=int(3 * u)); d.text((70 * u, 40 * u), "ENGINE", fill=INK, font=font(20 * u), anchor="mm"); d.text((70 * u, 72 * u), "START", fill=INK, font=font(28 * u), anchor="mm"); d.text((70 * u, 102 * u), "STOP", fill=COPPER, font=font(24 * u), anchor="mm")
    K.face(np.array([-.2108, 1.2106, -.8550]), .0150, picture(140, 140, COLOUR["gloss"], start), to=None, x=-1.41)

    # ------------------------------------------------ audio and climate panel
    out("blank console panel", -.112, .102, .990, 1.068, -.772, -.664); lean = -1.057; n = np.array([0, .8710, .4910]); u_ = np.array([0, .4910, -.8710]); mid = np.array([-.0045, 1.0294, -.7165]) + n * .0035; put = lambda x, y, z=0.: mid + np.array([x, 0, 0]) + u_ * y + n * z
    K.add(turn(box(.2060, .1140, .0080, .0036), mid - n * .0030, lean), "trim")
    def controls(d, u):
        T = lambda x, y, t, s=17, f=INK: d.text((x * u, y * u), t, fill=f, font=font(s * u), anchor="mm"); L = lambda *p: d.line([(a * u, b * u) for a, b in p], fill=(70, 73, 78), width=int(2 * u))
        for k, t in enumerate(("SOURCE", "SEEK -", "PLAY", "SEEK +", "SOUND")): x = 214 + k * 114; d.rounded_rectangle([(x - 50) * u, 40 * u, (x + 50) * u, 96 * u], 8 * u, outline=(70, 73, 78), width=int(2 * u)); T(x, 68, t)
        T(82, 128, "VOL", 16); T(802, 128, "TUNE", 16); L((20, 160), (864, 160))
        for x, t in ((112, "72°"), (772, "72°")): T(x, 212, t, 56, COPPER)
        for k, t in enumerate(("AUTO", "A/C")): T(250 + k * 78, 212, t, 20)
        for k, t in enumerate(("MAX", "REAR")): T(560 + k * 82, 212, t, 20)
        for k, t in enumerate(("DEFROST", "HEAT", "COOL")): x = 86 + k * 104; d.rounded_rectangle([(x - 46) * u, 300 * u, (x + 46) * u, 356 * u], 8 * u, outline=(70, 73, 78), width=int(2 * u)); T(x, 328, t, 16)
        for k, t in enumerate(("COOL", "HEAT", "RECIRC")): x = 590 + k * 104; d.rounded_rectangle([(x - 46) * u, 300 * u, (x + 46) * u, 356 * u], 8 * u, outline=(70, 73, 78), width=int(2 * u)); T(x, 328, t, 16)
        T(116, 402, "DRIVER", 15, (150, 152, 156)); T(772, 402, "PASSENGER", 15, (150, 152, 156)); T(442, 418, "FAN", 16)
        for k in range(9): a = np.radians(200 + k * 17.5); d.ellipse([(442 + 92 * np.cos(a) - 4) * u, (290 + 92 * np.sin(a) - 4) * u, (442 + 92 * np.cos(a) + 4) * u, (290 + 92 * np.sin(a) + 4) * u], fill=COPPER if k < 4 else (80, 83, 88))
    K.show((.1960, .1040), put(0, 0, .0018), picture(884, 469, COLOUR["gloss"], controls), GLOSS, x=lean)
    f = .1960 / 884; spot = lambda x, y: ((x - 442) * f, (234.5 - y) * f)
    for x, y, r, high, t in ((82, 76, .0088, .0120, ""), (802, 76, .0088, .0120, ""), (442, 290, .0150, .0150, "AUTO")): K.knob(put(*spot(x, y), .0018), r, high, t, "trim", x=lean)

    # ------------------------------------------------ drive mode dial's plate
    paint(c, inside(-.135, -.075, .985, 1.006, -.445, -.385)[c.k] & np.isin(c.m, (PLASTIC, METAL)), "gloss"); K.text((.0400, .0110), (-.1035, 1.0032, -.4270), "DRIVE", ink=INK, scale=.72, x=-np.pi / 2); K.text((.0400, .0110), (-.1035, 1.0032, -.4130), "MODES", ink=COPPER, scale=.72, x=-np.pi / 2)

    # ------------------------------------------------ wheel: star, keys, stitching
    old = np.isin(w.k, (41, 42, 43)); v = w.v["p"][w.k == 41].reshape(-1, 3).astype(float) / 12000; k = np.polyfit(v[:, 1], v[:, 2], 1); print("   star leans", k.round(3)); w.keep &= ~old; add = lambda m, name, s=240: K.add(m, name, s, w); m = np.array([.0025, -.0110, k[0] * -.0110 + k[1] + .0012])
    star(add, m, k[0], .0190, .0520, .0012)
    size = (w.hi - w.lo).max(1)
    for x, y, z, n, t in ((-.1236, -.0005, -.0056, (.23, -.05, .97), "VOL -"), (-.0862, .0017, -.0123, (.23, -.05, .97), "VOL +"), (-.0979, -.0272, -.0117, (.15, -.04, .99), "VOICE"), (-.0842, -.0264, -.0138, (.15, -.03, .99), "MUTE"), (-.0842, -.0553, -.0136, (.18, -.04, .98), "PHONE"), (-.0719, -.0548, -.0163, (.21, -.05, .98), "SEEK"),
                          (.0895, -.0269, -.0139, (-.13, -.05, .99), "GAP"), (.0920, .0019, -.0122, (-.13, -.06, .99), "SET -"), (.1051, -.0280, -.0113, (-.13, -.05, .99), "LANE"), (.1284, -.0009, -.0058, (-.19, -.06, .98), "SET +")):
        near = (np.linalg.norm((w.lo + w.hi) / 2 - [x, y, z], axis=1) < .002) & (size < .014); w.keep &= ~near[w.k]; n = np.array(n); wide = .0132 if abs(y) > .01 else .0190; high = .0082 if abs(y) > .01 else .0100
        K.text((wide, high), np.array([x, y, z]) + n * .0014, t, ink=INK, scale=.40 if abs(y) > .01 else .52, to=w, x=-np.arcsin(n[1]), y=np.arctan2(n[0], n[2]))
    K.save(trim=True)


if __name__ == "__main__": main()

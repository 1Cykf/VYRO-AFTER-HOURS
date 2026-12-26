#!/usr/bin/env python3
"""Improve the Subaru WRX STI's cabin: models/subaru-wrx-sti-cockpit.bin and .webp.

The dash, doors, pillars and rear bench of the source cabin are kept. After photographs of the 2018 car the rest is made
new: the eight-inch navigation screen where a plain radio was, the red-ringed climate knobs, the boost display on top, the two
dials with the colour display between them, the flat-bottomed wheel, the gear lever, handbrake and drive-mode dial, and the
front seats, one of which was torn open. Smeared button lettering is cleaned away.

  python3 tools/build-wrx-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, MAP, METAL, PLASTIC, Cabin, box, font, picture, rounded, skin, sweep
from cabin_parts import disc, lathe, spline, tube, turn

COLOUR = {"hide": (37, 37, 39), "suede": (27, 27, 29), "carpet": (23, 23, 25), "gloss": (11, 11, 13), "plastic": (30, 30, 32), "soft": (44, 44, 47), "silver": (150, 152, 156), "alloy": (166, 168, 172),
          "dark": (74, 76, 80), "chrome": (222, 224, 227), "void": (5, 5, 6), "thread": (188, 30, 30), "red": (170, 18, 18), "wine": (112, 18, 24), "seam": (12, 12, 13)}
FINISH = {"hide": HIDE, "suede": CLOTH, "carpet": CLOTH, "gloss": GLOSS, "plastic": PLASTIC, "soft": PLASTIC, "silver": METAL, "alloy": METAL, "dark": METAL, "chrome": METAL, "void": PLASTIC, "thread": PLASTIC, "red": GLOSS, "wine": HIDE, "seam": PLASTIC}
MAP_ASPECT = 1.93; LEAN = np.arctan(.42); FLAT = -np.pi / 2
STACK = lambda x, y, up=0.: np.array([x, y + up * np.sin(LEAN), -.518 - (y - .694) * .42 + up * np.cos(LEAN)])


def main():
    K = Cabin("subaru-wrx-sti", "72a9eef", COLOUR, FINISH); c, w = K.c, K.w; add, text, show, sew = K.add, K.text, K.show, K.sew; lo, hi, wide = c.lo, c.hi, K.wide; print("   old wheel", w.lo.min(0).round(3), w.hi.max(0).round(3))
    within = lambda x, y0, y1, z0, z1: (wide < x) & (lo[:, 1] > y0) & (hi[:, 1] < y1) & (lo[:, 2] > z0) & (hi[:, 2] < z1)

    # ------------------------------------------------ what goes
    seats = within(.635, .38, 1.22, -.46, .36) & (wide > .1115); gone = seats | within(.112, .734, .905, -.612, -.500) | within(.075, .945, .995, -.884, -.879); gone |= within(.040, .540, .722, -.453, -.296) | within(.0765, .5475, .570, -.262, -.140)
    gone |= (hi[:, 0] < -.030) & (lo[:, 0] > -.102) & (lo[:, 1] > .44) & (hi[:, 1] < .612) & (lo[:, 2] > -.350) & (hi[:, 2] < -.030) & ((lo[:, 1] > .55) | (hi[:, 1] > .55)); gone[[411, 412, 413, 426, 430, 431]] = True; c.keep &= ~gone[c.k]; tone = c.base.reshape(len(c.m), -1)[:, :3]; c.keep &= ~((np.abs(tone[:, 0] - 141) < 2.5) & (wide[c.k] < .20) & (K.y < .72))
    size = (hi - lo).max(1); grey = c.base[..., 0].reshape(len(c.m), -1)[:, 0]; near = (K.X < .76) & (K.y > .40) & (K.z > -.90) & (K.z < .40) & np.isin(c.m, (HIDE, PLASTIC, GLOSS, 9)); even = np.ptp(c.base.reshape(len(c.m), -1)[:, :3], axis=1) < 12
    K.give(near & even & (grey > 200) & (grey < 215), "silver"); K.give(near & even & ((grey >= 215) | (c.m == 9)) & (size[c.k] < .09), "gloss")

    K.give((K.X < .76) & (K.y > .40) & (K.z > -.90) & (K.z < .40) & (tone.min(1) > 150) & (size[c.k] < .05) & ~np.isin(c.m, (DIALS, MAP, 24, 25, METAL)), "gloss")

    # ------------------------------------------------ centre stack: navigation screen, keys, three knobs
    k = dict(x=-LEAN); add(turn(box(.2280, .1840, .012, .007), STACK(0, .8210, .002), **k), "gloss"); add(turn(tube(rounded(.2270, .1830, .008), .0016, 8), STACK(0, .8210, .0072), **k), "dark")
    sw = .1840; at = STACK(0, .8510, .0092); K.screen((sw, sw / MAP_ASPECT), at, MAP, **k); add(turn(tube(rounded(sw + .004, sw / MAP_ASPECT + .004, .004), .0014, 6), at, **k), "seam")
    for i, t in enumerate(("HOME", "MAP", "AUDIO", "PHONE", "INFO")): x = -.0720 + i * .0360; text((.0320, .0100), STACK(x, .7975, .0084), t, "soft", scale=.64, **k)
    for s, t in ((-1, "VOL"), (1, "TUNE")): text((.0160, .0080), STACK(s * .1030, .8780, .0084), t, scale=.60, **k); add(turn(lathe([(.0088, -.002), (.0085, .0120), (.0074, .0136), (0, .0136)], 40), STACK(s * .1030, .8600, .008), **k), "alloy")
    for x, t in ((-.0745, "21"), (0, "FAN"), (.0745, "MODE")): K.knob(STACK(x, .7625, .0070), .0215, .0180, t, "red", **k)
    # the display on top of the dash
    def boost(d, u):
        ink, dim, red = (236, 237, 239), (118, 124, 132), (232, 52, 40); f = lambda s: font(s * u); d.line([(214 * u, 14 * u), (214 * u, 176 * u)], fill=(52, 56, 62), width=2 * u); d.line([(420 * u, 14 * u), (420 * u, 176 * u)], fill=(52, 56, 62), width=2 * u)
        d.arc([46 * u, 28 * u, 178 * u, 160 * u], 140, 400, fill=dim, width=7 * u); d.arc([46 * u, 28 * u, 178 * u, 160 * u], 140, 250, fill=red, width=7 * u); d.text((112 * u, 90 * u), "0.8", fill=ink, font=f(38), anchor="mm"); d.text((112 * u, 124 * u), "BOOST bar", fill=dim, font=f(15), anchor="mm")
        d.text((317 * u, 74 * u), "12:45", fill=ink, font=f(56), anchor="mm"); d.text((317 * u, 124 * u), "OUTSIDE 21\u00b0C", fill=dim, font=f(19), anchor="mm")
        for i, (a, b) in enumerate((("C.DIFF", "AUTO"), ("OIL", "96\u00b0C"), ("RANGE", "410 km"))): d.text((440 * u, (46 + i * 46) * u), a, fill=dim, font=f(18), anchor="lm"); d.text((602 * u, (46 + i * 46) * u), b, fill=ink, font=f(22), anchor="rm")
    show((.1470, .0455), (0, .9700, -.8795), picture(620, 192, (7, 8, 10), boost))

    # ------------------------------------------------ dials, with the colour display between them
    T0 = .20; dial = lambda x, y, up=0.: np.array([-.3510 + x, y + up * np.sin(T0), -.7160 - (y - .893) * np.tan(T0) + up * np.cos(T0)]); add(turn(box(.300, .140, .006, .003), dial(0, .9010, -.008), -T0), "void", 170); W = 384 * 2.4; r0 = min(158, W * .2); off = max(r0 + 34, W / 2 - 390)
    for x, u0 in ((-.0840, W - off), (.0840, off)):
        q, n, uv = disc(dial(x, .8930), .0500, .0500, T0); uv = np.stack([u0 + (uv[..., 0] - .5) * 2 * r0 * 1.03, 196 + (uv[..., 1] - .5) * 2 * r0 * 1.03], -1) / [W, 384]; K.panel((q, n, np.clip(np.stack([uv[..., 0], 1 - uv[..., 1]], -1), .002, .998)), None, DIALS)
        add(turn(lathe([(.0555, -.008), (.0555, .0060), (.0540, .0092), (.0518, .0092), (.0502, .0060), (.0494, .0006)], 72), dial(x, .8930), -T0), "chrome")
    def trip(d, u): f = lambda s: font(s * u); d.text((70 * u, 26 * u), "SI-DRIVE", fill=(150, 154, 160), font=f(17), anchor="mm"); d.text((70 * u, 66 * u), "S#", fill=(236, 50, 38), font=f(54), anchor="mm"); d.line([(16 * u, 102 * u), (124 * u, 102 * u)], fill=(60, 64, 70), width=2 * u); d.text((70 * u, 122 * u), "ODO 12 480", fill=(226, 228, 231), font=f(17), anchor="mm")
    show((.0520, .0540), dial(0, .9090, .001), picture(140, 146, (8, 9, 11), trip), x=-T0)

    # ------------------------------------------------ gear lever, drive-mode dial, handbrake
    g0 = np.array([0, .5600, -.3750]); t = np.linspace(0, 2 * np.pi, 73); rows = []
    for f in np.linspace(0, 1, 15): r = np.interp(f, [0, .15, .5, .85, 1], [.0640, .0570, .0370, .0180, .0130]) * (1 + .07 * np.sin(np.pi * f) * np.cos(4 * t)); rows.append(np.stack([r * np.cos(t), np.full(73, g0[1] - .008 + .080 * f + .004 * np.sin(f * 9)), g0[2] + .004 * f + r * np.sin(t)], -1))
    add(skin(rows, (0, g0[1], g0[2]), True), "hide")
    for g in (9, 27, 45, 63): e = np.array([r[g] for r in rows]); d = np.array([np.cos(t[g]), .6, np.sin(t[g])]); sew(e[1:-1] + d * .0010, d)
    knob = g0 + [0, .0700, .0040]; L = FLAT + .06; add(turn(lathe([(.0110, -.004), (.0130, .0060), (.0110, .0140), (.0140, .0220), (.0205, .0330)], 48), knob, L), "alloy"); add(turn(lathe([(.0205, .0328), (.0240, .0440), (.0248, .0560), (.0225, .0660), (.0190, .0700)], 48), knob, L), "hide"); add(turn(lathe([(.0192, .0696), (.0188, .0728), (.0160, .0742), (.0150, .0744)], 48), knob, L), "red")
    K.face(knob + [0, .0746 * np.cos(.06), .0746 * np.sin(.06)], .0153, picture(110, 110, (168, 18, 18), lambda d, u: ([d.line([(x * u, 34 * u), (x * u, 76 * u)], fill=(242, 242, 243), width=4 * u) for x in (28, 46, 64, 82)], d.line([(28 * u, 55 * u), (82 * u, 55 * u)], fill=(242, 242, 243), width=4 * u), [d.text((x * u, y * u), s, fill=(250, 250, 250), font=font(18 * u), anchor="mm") for x, y, s in ((28, 22, "R"), (46, 22, "1"), (64, 22, "3"), (82, 22, "5"), (46, 90, "2"), (64, 90, "4"), (82, 90, "6"))])), x=L)
    k = dict(x=FLAT); add(turn(box(.1020, .1180, .0050, .0024), (.0255, .5500, -.2030), **k), "gloss"); K.knob(np.array([.0255, .5530, -.2230]), .0190, .0170, "S#", "red", **k)
    for x, t_ in ((-.0110, "S"), (.0620, "I")): text((.0180, .0100), (x, .5528, -.2230), t_, scale=.80, **k)
    add(turn(box(.0760, .0150, .0060, .0024), (.0255, .5545, -.1760), **k), "alloy"); text((.0700, .0110), (.0255, .5578, -.1760), "-   C.DIFF   +", "silver", (20, 20, 22), .70, **k); text((.0560, .0090), (.0255, .5528, -.1560), "AUTO / MANUAL", scale=.62, **k)
    p = spline([(-.0690, .5050, .0000), (-.0730, .5400, -.0900), (-.0760, .5760, -.2000), (-.0780, .6040, -.3000)], 9); f = np.linspace(0, 1, len(p)); add(sweep(p, np.interp(f, [0, .3, .55, 1], [.0200, .0150, .0135, .0150]), np.interp(f, [0, .3, .55, 1], [.0240, .0170, .0140, .0160]), (0, 1, .3), 28, 2.4)[0], "hide"); d = (p[-1] - p[-3]) / np.linalg.norm(p[-1] - p[-3])
    add(tube([p[-1] - d * .002, p[-1] + d * .006], .0150, 24), "alloy"); add(tube([p[-1] + d * .004, p[-1] + d * .015], .0078, 20), "chrome"); sew((p + np.array([0, .96, .28]) * np.interp(f, [0, .3, .55, 1], [.0242, .0172, .0142, .0162])[:, None])[3:-1], (0, 1, .3))

    # ------------------------------------------------ red stitching along the doors and the passenger's dash
    for s in (-1, 1):
        l = K.hit(np.full(60, .8450), np.linspace(-.50, .13, 60), 0, 1 if s < 0 else -1); l = l[np.abs(l[:, 0]) > .60]
        if len(l) > 20: sew(l - [s * .0012, 0, 0], (-s, .2, 0))
    x = np.linspace(.18, .60, 50); l = K.hit(x, np.interp(x, [.18, .60], [.852, .850]), 2, 1); l = l[(l[:, 2] > -.75) & (l[:, 2] < -.50)]; print("   dash seam", len(l))
    if len(l) > 20: sew(l + [0, 0, .0012], (0, .3, 1))

    # ------------------------------------------------ seats, floor and mats
    for x in (-.3510, .3510): K.seat(x, .145, -.275, "STI", edge="wine")
    add(turn(box(1.36, .006, 1.90, .002, 2), (0, .2620, .10)), "carpet", 150); add(turn(box(.200, .280, .16, .012), (0, .440, .300)), "plastic", 170)
    for s in (-1, 1): add(skin(np.array([[(s * .768, h, z) for h in np.linspace(.20, .850, 8)] for z in np.linspace(-.86, 1.25, 14)]), (s * 1.5, .5, .2)), "plastic", 130)
    for x in (-.351, .351): add(turn(box(.40, .010, .50, .004), (x, .2850, -.52)), "suede", 190); add(tube(np.array([(x + p[0], .2910, -.52 + p[1]) for p in rounded(.392, .492, .03)]), .0032, 7), "thread", 200)

    # ------------------------------------------------ the wheel: flat along the bottom, red stitching, silver lower spoke
    w.keep[:] = False; on = dict(to=w); R0, r = .1700, .0165; a = np.linspace(0, 2 * np.pi, 161); y = np.cos(a) * R0; flat = -.1420; y = np.where(y < flat + .030, flat + .030 * np.tanh((y - flat) / .030) * .6 - .0, y); y = np.where(np.cos(a) * R0 < flat + .030, np.interp(np.cos(a) * R0, [-R0, flat, flat + .030], [flat - .006, flat + .006, flat + .030]), y); loop = np.c_[np.sin(a) * R0, y, np.full(161, .010)]
    wrap = np.abs(np.angle(np.exp(1j * a))); add(tube(loop, r + .0026 * np.exp(-((wrap - 1.10) / .26) ** 2), 26), "hide", **on); inner = loop * [1 - r * .97 / R0, 1 - r * .97 / R0, 1]
    for i in range(0, 160, 5): n = -loop[i + 2] * [1, 1, 0]; sew(inner[i:i + 6] + [0, 0, .003], n / np.linalg.norm(n), to=w)
    for t0 in (.72, 1.95, -.72, -1.95): j = ((np.arange(3) - 1) * .012 + t0) % (2 * np.pi) / (2 * np.pi) * 160; add(tube(np.stack([np.interp(j, np.arange(161), loop[:, i]) for i in range(3)], -1), r + .0011, 24), "seam", **on)
    f = np.linspace(0, 1, 18)
    for s in (-1, 1):
        add(sweep(np.c_[s * (.040 + .117 * f), .010 - .006 * f, .010 + 0 * f], .0330 - .0090 * np.sin(f * np.pi / 2) + .004 * f ** 4, .0090, (0, 0, 1), 28, 4)[0], "plastic", **on); add(turn(box(.0600, .0440, .0100, .0045), (s * .1050, .0060, .0170), 0, s * .10), "gloss", **on)
        for i, l in enumerate((("VOL+", "MODE"), ("VOL-", "SRC")) if s < 0 else (("RES", "SET"), ("CNCL", "SI"))):
            for j, t_ in enumerate(l): at = np.array([s * (.0910 + j * .0270), .0160 - i * .0195, .0226 - s * 0 - .0027 * (j - .5)]); add(turn(box(.0240, .0160, .0040, .0018), at, 0, s * .10), "soft", **on); text((.0200, .0090), at + [0, 0, .0024], t_, "soft", scale=.62, to=w, y=s * .10)
        e = np.interp(f, [0, .55, 1], [.0350, .0290, .0330]); add(sweep(np.c_[s * e, -.046 - .094 * f, .0095 + .003 * np.sin(f * np.pi)], .0120, .0080, (0, 0, 1), 22, 4)[0], "silver", **on)
    add(turn(box(.044, .090, .008, .003), (0, -.094, .0080)), "gloss", **on); show((.0330, .0150), (0, -.1180, .0124), picture(140, 64, (176, 20, 26), lambda d, u: d.text((70 * u, 33 * u), "STI", fill=(246, 246, 247), font=font(46 * u), anchor="mm")), to=w)
    t = np.linspace(0, 2 * np.pi, 73); pad = lambda f_, z: np.stack([.0720 * f_ * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .80 * np.where(np.sin(t) < 0, 1 + .14 * np.sin(t), 1), -.0040 + np.where(np.sin(t) > 0, .0520, .0640) * f_ * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** .90, np.full(73, z)], -1)
    add(skin([pad(.80, -.060), pad(.94, -.020), pad(1.0, .002), pad(1.0, .0140), pad(.95, .0225), pad(.84, .0275), pad(.6, .0310), pad(.3, .0325), pad(.01, .0330)], (0, 0, -.02), True), "hide", **on); add(tube(pad(.90, .0262), .0011, 6), "seam", **on)
    star = lambda d, u, x, y_, r_: d.polygon([((x + r_ * k_ * np.cos(g)) * u, (y_ + .62 * r_ * k_ * np.sin(g)) * u) for g, k_ in ((i * np.pi / 4, 1 if i % 2 == 0 else .17) for i in range(8))], fill=(232, 234, 238))
    def badge(d, u): d.rectangle([0, 0, 260 * u, 150 * u], fill=(18, 42, 122)); star(d, u, 82, 62, 52); [star(d, u, *p_, 24) for p_ in ((150, 44), (204, 66), (190, 96), (142, 104), (112, 84))]
    q, n, uv = disc((0, .0030, .0342), .0260, .0145); K.panel((q, n, uv), K.sheet.put(picture(260, 150, (18, 42, 122), badge)), GLOSS, w); add(tube(np.c_[.0266 * np.cos(t), .0030 + .0150 * np.sin(t), np.full(73, .0338)], .0018, 10), "chrome", **on)
    K.save()


if __name__ == "__main__": main()

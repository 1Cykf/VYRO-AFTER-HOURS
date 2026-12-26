#!/usr/bin/env python3
"""Improve the Jeep Grand Commander's cabin: models/jeep-grand-commander-cockpit.bin and .webp.

The dash, doors and roof of the source cabin are kept, its glaring cream trim toned down to a warm beige. Made new: the
steering wheel, whose rim used to be fixed to the dash; the navigation screen's glass and keys; the climate and drive-mode
controls; the gear lever; and all three rows of seats, which were torn or missing, with a floor and side walls under them.

  python3 tools/build-grand-commander-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, GLOSS, HIDE, MAP, METAL, PLASTIC, Cabin, box, font, pad as _pad, picture, rounded, skin, sweep  # noqa: F401
from cabin_parts import disc, lathe, tube, turn

COLOUR = {"hide": (122, 108, 88), "suede": (110, 97, 79), "black": (34, 34, 36), "carpet": (24, 23, 23), "gloss": (11, 11, 13), "plastic": (30, 30, 32), "soft": (44, 44, 47), "silver": (150, 152, 156), "alloy": (166, 168, 172),
          "dark": (74, 76, 80), "chrome": (222, 224, 227), "void": (5, 5, 6), "thread": (176, 160, 134), "red": (170, 18, 18), "wood": (58, 38, 26), "seam": (12, 12, 13)}
FINISH = {"hide": HIDE, "suede": HIDE, "black": HIDE, "carpet": CLOTH, "gloss": GLOSS, "plastic": PLASTIC, "soft": PLASTIC, "silver": METAL, "alloy": METAL, "dark": METAL, "chrome": METAL, "void": PLASTIC, "thread": PLASTIC, "red": GLOSS, "wood": GLOSS, "seam": PLASTIC}
FLAT = -np.pi / 2


def main():
    K = Cabin("jeep-grand-commander", "72a9eef", COLOUR, FINISH); c, w = K.c, K.w; add, text, show, sew = K.add, K.text, K.show, K.sew; lo, hi, wide = c.lo, c.hi, K.wide
    inside = lambda x0, x1, y0, y1, z0, z1: (lo[:, 0] > x0) & (hi[:, 0] < x1) & (lo[:, 1] > y0) & (hi[:, 1] < y1) & (lo[:, 2] > z0) & (hi[:, 2] < z1)

    # ------------------------------------------------ the cream trim, toned down in the picture itself
    im = K.sheet.im; top = im[:im.shape[0] // 2]; f = top.astype(float); r, g, b = f[..., 0], f[..., 1], f[..., 2]; cream = np.clip((f.mean(-1) - 105) / 45, 0, 1) * np.clip((r - b - 4) / 6, 0, 1) * (r >= g - 2); f *= 1 - cream[..., None] * np.array([.42, .43, .46]); top[:] = np.round(f).astype(np.uint8); print("   cream", round(float(cream.mean()), 3))

    # ------------------------------------------------ what goes: the fixed wheel, all seats, the lever and smeared switches
    wheel = inside(-.575, -.175, .860, 1.225, -.582, -.390); seats = inside(-.64, .64, .50, 1.46, -.480, .365) & (hi[:, 2] > -.10) & (wide > .20) | inside(-.64, .64, .55, 1.40, .42, 1.26) & (lo[:, 1] < 1.24)
    lever = inside(-.03, .070, .715, .880, -.530, -.340) | inside(-.080, -.010, .720, .795, -.632, -.570); gone = wheel | seats | lever | inside(-.115, .115, .630, .730, -.325, -.205); print("   gone", int(wheel.sum()), int(seats.sum()), int(lever.sum())); c.keep &= ~gone[c.k]

    # ------------------------------------------------ navigation screen: glass, frame, keys and two knobs
    s = c.v["p"].reshape(-1, 3, 3)[(c.m == MAP)].reshape(-1, 3) / 12000.; a, b_ = s[s[:, 1] < s[:, 1].min() + .004].mean(0), s[s[:, 1] > s[:, 1].max() - .004].mean(0); lean = float(np.arctan2(a[2] - b_[2], b_[1] - a[1])); mid = (s.min(0) + s.max(0)) / 2; W, H = np.ptp(s[:, 0]), float(np.hypot(b_[1] - a[1], b_[2] - a[2])); print("   screen", mid.round(3), W.round(3), round(H, 3), "aspect", round(float(W / H), 2), "lean", round(lean, 2))
    c.keep &= c.m != MAP; k = dict(x=-lean); on = lambda x, y, up=0.: mid + [x, y * np.cos(lean) + up * np.sin(lean), -y * np.sin(lean) + up * np.cos(lean)]
    add(turn(box(W + .014, H + .030, .008, .0035), on(0, -.006, .0030), **k), "gloss"); K.screen((W, H), on(0, 0, .0078), MAP, **k); add(turn(tube(rounded(W + .015, H + .031, .006), .0013, 7), on(0, -.006, .0062), **k), "dark"); text((W * .9, .0075), on(0, -H / 2 - .0100, .0076), "HOME     MAP     MEDIA     PHONE     APPS", scale=.74, **k)

    # ------------------------------------------------ climate panel and the switches under it
    p = np.array([.0095, .9100, -.5990]); k = dict(x=-.10); at = lambda x, y, up=0.: p + [x, y + up * .10, -y * .10 + up]
    add(turn(box(.286, .078, .010, .004), at(0, 0, .0010), **k), "gloss"); add(turn(tube(rounded(.287, .079, .006), .0013, 7), at(0, 0, .0052), **k), "dark")
    for x, t in ((-.1130, "21"), (.1130, "21")): K.knob(at(x, .002, .0060), .0215, .0170, t, "alloy", **k)
    def air(d, u):
        ink, dim = (232, 234, 237), (120, 126, 134); f = lambda n: font(n * u); d.text((60 * u, 38 * u), "21.0\u00b0", fill=ink, font=f(34), anchor="mm"); d.text((340 * u, 38 * u), "21.0\u00b0", fill=ink, font=f(34), anchor="mm"); d.text((200 * u, 22 * u), "FAN", fill=dim, font=f(15), anchor="mm")
        for i in range(7): d.rectangle([(152 + i * 14) * u, (56 - i * 3) * u, (161 + i * 14) * u, 62 * u], fill=(214, 60, 42) if i < 4 else (52, 56, 62))
    show((.1560, .0320), at(0, .0180, .0064), picture(400, 82, (8, 9, 11), air), **k)
    for i, t in enumerate(("AUTO", "A/C", "MAX", "SYNC", "OFF")): text((.0290, .0130), at((i - 2) * .0315, -.0170, .0066), t, "soft", scale=.60, **k)
    q = np.array([.0090, .8180, -.6220]); add(turn(box(.186, .036, .008, .003), q, **k), "gloss")
    for i, t in enumerate(("SEAT L", "ESC", "HAZARD", "P-VIEW", "SEAT R")): text((.0330, .0190), q + [(i - 2) * .0360, 0, .0046], t, "red" if i == 2 else "soft", scale=.36, **k)

    # ------------------------------------------------ console: gear lever, drive-mode dial, trays
    add(turn(box(.196, .330, .010, .004), (.0095, .7200, -.4300), x=FLAT), "gloss"); add(turn(tube(rounded(.197, .331, .012), .0018, 8), (.0095, .7250, -.4300), x=FLAT), "silver")
    g0 = np.array([.0300, .7250, -.4750]); t = np.linspace(0, 2 * np.pi, 61); rows = [np.stack([g0[0] + r * np.cos(t), np.full(61, g0[1] + h), g0[2] + .010 * h / .06 + r * 1.15 * np.sin(t)], -1) for r, h in ((.0420, 0), (.0400, .010), (.0300, .028), (.0190, .046), (.0135, .056))]; add(skin(rows, tuple(g0), True), "black")
    L = FLAT + .16; k = dict(x=L); knob = g0 + [0, .0500, .0090]; add(turn(lathe([(.0100, -.004), (.0100, .0260), (.0170, .0300)], 40), knob, **k), "chrome"); tip = lambda h: knob + [0, h * np.cos(.16), h * np.sin(.16)]
    q_ = np.linspace(0, 1, 16); add(sweep(np.array([tip(h) for h in .028 + .066 * q_]), np.interp(q_, [0, .25, .75, .93, 1], [.0165, .0205, .0225, .0190, .0080]), np.interp(q_, [0, .25, .75, .93, 1], [.0180, .0230, .0260, .0215, .0090]), (0, 0, 1), 32, 2.6)[0], "black"); show((.0230, .0190), tip(.0952), picture(120, 100, (11, 11, 13), lambda d, u: d.text((60 * u, 50 * u), "P R N D", fill=(236, 238, 240), font=font(28 * u), anchor="mm")), **k)
    k = dict(x=FLAT); K.knob(np.array([-.0460, .7255, -.4600]), .0230, .0170, "AUTO", "alloy", **k); show((.0600, .0110), (-.0460, .7256, -.4240), picture(300, 55, (11, 11, 13), lambda d, u: d.text((150 * u, 28 * u), "SELEC-TERRAIN", fill=(228, 229, 230), font=font(33 * u), anchor="mm")), **k)
    for x in (-.0360, .0550): add(turn(lathe([(.0360, .001), (.0360, .0040), (.0330, .0050), (.0320, .0006), (.0310, .0002), (0, .0002)], 48), (x, .7245, -.3320), **k), "alloy"); add(turn(lathe([(.0312, .0008), (0, .0008)], 40), (x, .7245, -.3320), **k), "void", 90)

    # ------------------------------------------------ three rows of seats, floor, walls and the gap beside the dials
    for x in (-.3700, .3700): K.seat(x, .360, -.335, "", middle="suede", slim=1.14)
    for x in (-.3650, .3650): K.seat(x, .370, .560, "", middle="suede", slim=1.22, belts=False)
    for x in (-.3300, .3300): K.seat(x, .400, 1.270, "", middle="suede", slim=1.02, belts=False)
    for s in (-1, 1): add(skin(np.array([[(s * .800, h, z) for h in np.linspace(.36, 1.00, 8)] for z in np.linspace(-1.00, 2.05, 18)]), (s * 1.6, .6, .5)), "plastic", 130)
    add(turn(box(1.58, .008, 3.05, .003, 2), (0, .3700, .530)), "carpet", 150); add(turn(box(1.50, .640, .010, .004, 2), (0, .700, 2.060)), "plastic", 130); add(turn(box(.620, .400, .008, .003, 2), (-.340, .920, -.830)), "void", 150); add(turn(box(1.40, .480, .008, .003, 2), (0, .600, -1.120)), "void", 120)
    for x in (-.370, .370): add(turn(box(.44, .010, .52, .004), (x, .3830, -.62)), "black", 190); add(tube(np.array([(x + p_[0], .3890, -.62 + p_[1]) for p_ in rounded(.432, .512, .03)]), .0032, 7), "thread", 200)

    # ------------------------------------------------ the wheel: wood across the top, leather below, four chromed spokes
    w.keep[:] = False; on = dict(to=w); R0, r = .1860, .0160; a = np.linspace(0, 2 * np.pi, 161); loop = np.c_[np.sin(a) * R0, np.cos(a) * R0, np.full(161, .010)]; top_ = 24
    way = np.r_[loop[160 - top_:160], loop[:top_ + 1]]; add(tube(way, r + .0004, 28), "wood", **on); add(tube(loop[top_:161 - top_], r + .0016, 28), "black", **on)
    for j in (top_, 160 - top_): add(tube(loop[j - 1:j + 2] * [1, 1, 1], r + .0026, 28), "chrome", **on)
    inner = loop * [1 - r * 1.05 / R0, 1 - r * 1.05 / R0, 1]
    for i in range(top_ + 2, 156 - top_, 5): n = -loop[i + 2] * [1, 1, 0]; sew(inner[i:i + 6] + [0, 0, .003], n / np.linalg.norm(n), to=w)
    f = np.linspace(0, 1, 18)
    for s in (-1, 1):
        add(sweep(np.c_[s * (.050 + .124 * f), .014 - .004 * f, .010 + 0 * f], .0330 - .0090 * np.sin(f * np.pi / 2) + .004 * f ** 4, .0090, (0, 0, 1), 28, 4)[0], "black", **on); add(turn(box(.0660, .0460, .0100, .0045), (s * .1200, .0110, .0170), 0, s * .10), "gloss", **on); add(turn(tube(rounded(.0670, .0470, .009), .0016, 8), (s * .1200, .0110, .0216), 0, s * .10), "chrome", **on)
        for i, l in enumerate((("MENU", "OK"), ("PHONE", "VOICE")) if s < 0 else (("SET+", "RES"), ("SET-", "CNCL"))):
            for j, t_ in enumerate(l): p_ = np.array([s * (.1055 + j * .0290), .0210 - i * .0200, .0226 - .0029 * (j - .5)]); add(turn(box(.0260, .0165, .0040, .0018), p_, 0, s * .10), "soft", **on); text((.0220, .0090), p_ + [0, 0, .0024], t_, "soft", scale=.60, to=w, y=s * .10)
        e = np.interp(f, [0, .55, 1], [.0380, .0320, .0370]); add(sweep(np.c_[s * e, -.050 - .122 * f, .0095 + .003 * np.sin(f * np.pi)], .0120, .0080, (0, 0, 1), 22, 4)[0], "silver", **on)
    t = np.linspace(0, 2 * np.pi, 73); pad = lambda f_, z: np.stack([.0800 * f_ * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .72 * np.where(np.sin(t) < 0, 1 + .16 * np.sin(t), 1), -.0020 + np.where(np.sin(t) > 0, .0580, .0720) * f_ * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** .82, np.full(73, z)], -1)
    add(skin([pad(.80, -.060), pad(.94, -.020), pad(1.0, .002), pad(1.0, .0140), pad(.95, .0225), pad(.84, .0275), pad(.6, .0310), pad(.3, .0325), pad(.01, .0330)], (0, 0, -.02), True), "black", **on); add(tube(pad(.90, .0262), .0011, 6), "seam", **on)
    q, n, uv = disc((0, 0, .0342), .0290, .0290); K.panel((q, n, uv), K.sheet.put(picture(200, 200, (20, 20, 22), lambda d, u: d.text((100 * u, 98 * u), "Jeep", fill=(226, 228, 231), font=font(74 * u), anchor="mm"))), GLOSS, w); add(tube(np.c_[.0296 * np.cos(t), .0296 * np.sin(t), np.full(73, .0338)], .0018, 10), "chrome", **on)
    K.save()


if __name__ == "__main__": main()

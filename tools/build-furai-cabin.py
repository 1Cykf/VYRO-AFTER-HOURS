#!/usr/bin/env python3
"""Improve the Mazda Furai's cabin: models/mazda-furai-cockpit.bin and .webp.

The carbon tub, seats and harnesses of the source cabin are kept. Made new: a bolt-on navigation tablet beside the wheel, an
even red dash, the start button, and the wheel's face, whose stickers had gone blank: named buttons, screws, a rotor name strip
and the FURAI badge. Stray white scraps on the seat piping turn red like the rest of it.

  python3 tools/build-furai-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, GLOSS, HIDE, MAP, METAL, PLASTIC, Cabin, box, font, picture, rounded, skin
from cabin_parts import lathe, tube, turn

COLOUR = {"plastic": (30, 30, 32), "gloss": (11, 11, 13), "soft": (44, 44, 47), "dark": (74, 76, 80), "alloy": (166, 168, 172), "seam": (12, 12, 13), "void": (5, 5, 6), "wine": (126, 20, 24), "piping": (196, 34, 32),
          "yellow": (226, 182, 20), "red": (206, 22, 20), "blue": (18, 80, 184), "green": (18, 100, 78)}
FINISH = {"plastic": PLASTIC, "gloss": GLOSS, "soft": PLASTIC, "dark": METAL, "alloy": METAL, "seam": PLASTIC, "void": PLASTIC, "wine": CLOTH, "piping": HIDE, "yellow": GLOSS, "red": GLOSS, "blue": GLOSS, "green": GLOSS}
MAP_ASPECT = 1.75


def main():
    K = Cabin("mazda-furai", "72a9eef", COLOUR, FINISH); c, w = K.c, K.w; add, text, show = K.add, K.text, K.show; lo, hi = c.lo, c.hi; tone = c.base.reshape(len(c.m), -1)[:, :3]; size = (hi - lo).max(1)[c.k]

    # ------------------------------------------------ dash, piping, labels
    dash = (tone[:, 0] > 130) & (tone[:, 1] < 60) & (c.m == PLASTIC) & (K.y > .45) & (K.y < .67) & (K.z < -.58) & (K.z > -.77); K.give(dash, "wine")
    pale = tone.min(1) > 150; K.give(pale & (c.m == HIDE) & (K.z > -.60) & (size < .09), "soft"); K.give((tone[:, 0] > 150) & (tone[:, 0] - tone[:, 2] > 8) & (tone[:, 1] > 110) & np.isin(c.m, (HIDE, PLASTIC)) & (size < .16), "soft"); K.give(pale & (c.m == 9) & (size < .16), "gloss")
    def near(x, y):
        """The dash face at (x, y), leaving the seats and tail out of the way."""
        all_ = c.keep.copy(); c.keep = all_ & (K.z < -.55); r = K.hit([x], [y], 2, 1)[0]; c.keep = all_; return r
    a, b, at = near(-.0330, .5590), near(-.0330, .5780), near(-.0330, .5685); lean = float(np.arctan2(a[2] - b[2], b[1] - a[1])); k = dict(x=-lean); out = np.array([0, np.sin(lean), np.cos(lean)]); print("   start button", at.round(3), "lean", round(lean, 2)); at = at + out * .0010
    add(turn(lathe([(.0165, -.004), (.0165, .0020), (.0150, .0034), (.0138, .0028)], 56), at, **k), "alloy")
    K.face(at + out * .0030, .0139, picture(120, 120, (150, 16, 16), lambda d, u: [d.text((60 * u, y * u), t, fill=(248, 248, 248), font=font(s * u), anchor="mm") for t, y, s in (("ENGINE", 46, 21), ("START", 74, 24))]), **k)

    # ------------------------------------------------ navigation tablet on its bracket
    sw = .1500; sh = sw / MAP_ASPECT; at = np.array([-.1500, .5930, -.6250]); k = dict(x=-.30, y=.26); on = lambda x, y, z: at + turn((np.array([[[x, y, z]] * 3], float), np.zeros((1, 3, 3))), (0, 0, 0), **k)[0][0, 0]
    add(turn(box(sw + .020, sh + .020, .014, .007), at, **k), "plastic"); add(turn(box(sw + .012, sh + .012, .005, .004), on(0, 0, .0060), **k), "gloss"); K.screen((sw, sh), on(0, 0, .0090), MAP, **k); add(turn(tube(rounded(sw + .003, sh + .003, .003), .0010, 6), on(0, 0, .0088), **k), "seam")
    for s in (-1, 1):
        for t in (-1, 1): add(turn(lathe([(.0038, -.001), (.0036, .0014), (0, .0018)], 16), on(s * (sw / 2 + .0060), t * (sh / 2 + .0060), .0070), **k), "alloy")
    back = near(-.1500, .5300); print('   bracket', back.round(3)); add(tube([on(0, -.012, -.004), back + [0, .004, -.010]], .0095, 16), "dark"); add(turn(lathe([(.0200, -.004), (.0200, .0030), (.0180, .0050), (0, .0050)], 32), back, x=-.54), "dark")

    # ------------------------------------------------ dark panels where the bodywork showed between seat and tub
    for s in (-1, 1): add(skin(np.array([[(s * .640, h, z) for h in np.linspace(.14, .600, 6)] for z in np.linspace(-.40, .40, 10)]), (s * 1.5, .4, 0)), "void", 150)

    # ------------------------------------------------ the wheel's face
    w.keep &= ~np.isin(w.k, (23, 32, 46, 54, 55, 56, 60, 69, 70, 80, 81, 93, 96, 106)); on = dict(to=w)
    for x, y, z, t, bg, ink in ((-.0755, .0910, .0476, "RADIO", "yellow", (16, 16, 18)), (.0755, .0910, .0476, "LAMP", "green", (248, 248, 248)), (-.0680, .0400, .0378, "PUMP", "red", (248, 248, 248)), (.0680, .0400, .0378, "MODE", "blue", (248, 248, 248))): text((.0128, .0060), (x, y, z + .0008), t, bg, ink, .70, w, x=-.10)
    T = .20; z = lambda y, up=0.: -.0085 + (y + .018) * .20 + up                    # the lower plate leans back
    show((.0560, .0270), (0, -.0180, z(-.018, .0035)), picture(236, 114, (13, 13, 15), lambda d, u: (d.text((118 * u, 52 * u), "FURAI", fill=(232, 44, 34), font=font(62 * u), anchor="mm"), d.line([(26 * u, 92 * u), (210 * u, 92 * u)], fill=(232, 44, 34), width=4 * u))), to=w, x=T)
    for x, y in ((-.0305, -.0360), (-.0305, -.0015), (.0305, -.0360), (.0305, -.0015), (0, -.0525), (0, .0165)): add(turn(lathe([(.0056, -.004), (.0056, .0016), (.0046, .0028), (.0022, .0028), (.0020, .0010), (0, .0010)], 24), (x, y, z(y, .0022)), x=T), "alloy", **on)
    show((.0620, .0150), (0, .1180, .0385), picture(260, 63, (9, 10, 12), lambda d, u: d.text((130 * u, 33 * u), "R20B 3-ROTOR", fill=(155, 226, 74), font=font(33 * u), anchor="mm")), to=w, x=-.17)
    K.save()


if __name__ == "__main__": main()

#!/usr/bin/env python3
"""Improve the McLaren 720S's cabin: models/mclaren-720s-cockpit.bin and .webp.

A larger driver's display in a slim frame like the car's own folding screen, printed keys on the centre console and in the
roof, the McLaren name on the steering wheel, and soft grey contrast leather where the source had bare white. The
passenger's side was torn open wherever the driver could not see it, so it is made again as the mirror image of the driver's.

  python3 tools/build-mclaren-720s-cabin.py
"""
import numpy as np

from cabin_kit import DIALS, GLOSS, HIDE, MAP, MIRROR, PLASTIC, WING, Cabin, box, font, picture, surface, turn

SOURCE = "6bfcd77"
COLOUR = {"trim": (134, 135, 138), "back": (60, 60, 61), "mesh": (34, 34, 36), "button": (24, 24, 26), "gloss": (9, 9, 11), "dark": (16, 16, 18), "void": (6, 6, 7), "boss": (27, 27, 28), "red": (150, 16, 14)}
FINISH = {"trim": HIDE, "back": HIDE, "mesh": PLASTIC, "button": PLASTIC, "gloss": GLOSS, "dark": PLASTIC, "void": PLASTIC, "boss": PLASTIC, "red": PLASTIC}
EYE = np.array([-.32, .95, .107])


def main():
    K = Cabin("mclaren-720s", SOURCE, COLOUR, FINISH); c, w = K.c, K.w; lo, hi = c.lo, c.hi; count = np.bincount(c.k)
    def paint(p, s, name): p.v["uv"][s] = np.round(K.sheet.uv(K.tile[name], .5, .5) * 8192); p.v["m"][s] = FINISH[name]
    white = lambda p: (p.base.min(1) > 240) & (p.m == HIDE); pale = np.bincount(c.k, white(c)) == count; small = np.where(pale & (count == 2))[0]

    # ------------------------------------------------ keys with their markings
    for at, t in (((-.045, .7195, -.634), "ACTIVE"), ((-.069, .6905, -.619), "C"), ((-.0605, .6825, -.6007), "S"), ((-.046, .6915, -.6138), "T"), ((-.060, .6395, -.601), "HANDLING"), ((-.058, .662, -.607), "H"), ((-.074, .6135, -.594), "C"), ((-.065, .604, -.5765), "S"), ((-.0505, .6144, -.589), "T"), ((-.063, .585, -.582), "P"), ((-.0545, .5535, -.579), "AERO"),
                  ((-.0136, .5305, -.565), "AUTO"), ((.0035, .536, -.562), "A/C"), ((.0035, .519, -.556), "FAN"), ((.0275, .5315, -.5436), "OFF"), ((.052, .520, -.5445), "MAX"), ((.056, .536, -.5515), "FR"), ((.070, .5317, -.547), "RR"), ((.0124, .460, -.475), "D"), ((.0063, .4393, -.447), "N"), ((.0007, .4187, -.419), "R"), ((-.0045, .3935, -.3946), "LAUNCH"), ((-.0087, .380, -.3686), "P"),
                  ((-.0205, 1.112, -.307), "SOS"), ((.0009, 1.112, -.307), "DOME"), ((.0222, 1.112, -.307), "LOCK"), ((-.1355, .5857, -.657), "AUTO")): K.label(small, np.array(at), t, EYE)
    K.label(small, np.array((.024, .493, -.532)), "START\nSTOP", EYE, bg="red")
    s = white(c) & c.keep; paint(c, s, "trim"); print("   contrast leather", int(s.sum()))

    grille = (c.m == PLASTIC) & (count[c.k] > 500) & (np.abs(c.base - (132, 132, 130)) < 4).all(1); paint(c, grille, "mesh"); print("   speakers", int(grille.sum()))

    # ------------------------------------------------ the passenger's side, from the driver's
    p = c.v["p"].astype(float).mean(1) / 12000; X, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]; whole = ((lo[:, 0] < -.10) & (hi[:, 0] > .10))[c.k]; live = np.isin(c.m, (DIALS, MAP, MIRROR, WING))
    zone = (X > .070) & (X < .80) & (z > .020) & (y < 1.115) & ~whole & ~live; take, gone = zone & (p[:, 0] < 0) & c.keep, zone & (p[:, 0] > 0); print("   passenger side:", int(gone.sum()), "torn triangles out,", int(take.sum()), "in")
    m = c.v[take].reshape(-1, 3)[:, ::-1].copy(); m["p"][..., 0] *= -1; m["n"][..., 0] *= -1; c.extra.append(m); c.keep &= ~gone
    x, v = np.meshgrid(np.linspace(-.235, .235, 9), np.linspace(.330, .795, 14)); z = np.interp(v, [.330, .45, .50, .55, .60, .65, .70, .75, .80], [.210, .264, .285, .306, .325, .341, .358, .374, .390]) - .005; n = np.stack([0 * v, np.gradient(z, axis=0) / np.gradient(v, axis=0), 0 * v - 1], -1); K.add(surface(np.stack([x, v, z], -1)[::-1], (n / np.linalg.norm(n, axis=-1, keepdims=True))[::-1]), "back", 200)   # wall behind the seats

    # ------------------------------------------------ driver's display
    old = (np.bincount(c.k, c.m == DIALS) > 0)[c.k] & (c.m == DIALS); print("   old display", int(old.sum())); c.keep &= ~old; at, lean = np.array([-.3200, .8270, -.6420]), -.05
    K.add(turn(box(.2380, .0950, .0100, .0045), at - [0, 0, .0060], lean), "gloss"); K.screen((.2268, .0840), at, DIALS, x=lean)

    # ------------------------------------------------ steering wheel
    many = np.bincount(w.k); paint(w, white(w) & (many[w.k] > 12), "trim"); paint(w, white(w), "button"); old = (w.m == 92) & (np.abs(w.c[:, 0]) < .03); print("   old badge", int(old.sum())); w.keep &= ~old
    def badge(d, u): d.text((206 * u, 52 * u), "McLaren", fill=(226, 228, 231), font=font(76 * u), anchor="mm"); d.polygon([(372 * u, 40 * u), (436 * u, 14 * u), (424 * u, 36 * u), (396 * u, 52 * u), (384 * u, 50 * u)], fill=(214, 44, 26))
    K.show((.0500, .0104), (0, -.0175, .0152), picture(460, 96, COLOUR["boss"], badge), PLASTIC, w)
    K.save()


if __name__ == "__main__": main()

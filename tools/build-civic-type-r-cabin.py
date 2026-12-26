#!/usr/bin/env python3
"""Finish the Honda Civic Type R's cabin after photographs of the FL5.

Red suede seats and carpet with black mats, the honeycomb vent right across the dash, a brushed console, red stitching on the
steering wheel, a full-width driver's display with two round dials, and a map that keeps clear of the screen's own keys.

  python3 tools/build-civic-type-r-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, MAP, METAL, MIRROR, PLASTIC, WING, Cabin, box, picture, surface, turn
from cabin_parts import tube

SOURCE = "74bef27"
COLOUR = {"hide": (30, 30, 32), "suede": (150, 14, 22), "wing": (112, 10, 17), "thread": (196, 26, 30), "seam": (52, 6, 9), "alloy": (104, 106, 110), "chrome": (206, 208, 212), "gloss": (8, 9, 11), "dark": (19, 19, 21), "plastic": (24, 24, 26), "carpet": (104, 9, 15), "mat": (20, 20, 22), "red": (150, 16, 14)}
FINISH = {"hide": HIDE, "suede": CLOTH, "wing": CLOTH, "thread": PLASTIC, "seam": PLASTIC, "alloy": PLASTIC, "chrome": METAL, "gloss": GLOSS, "dark": PLASTIC, "plastic": PLASTIC, "carpet": CLOTH, "mat": CLOTH, "red": GLOSS}


def main():
    K = Cabin("honda-civic-type-r", SOURCE, COLOUR, FINISH, room=4); c, w = K.c, K.w; lo, hi = c.lo, c.hi; live = np.isin(c.m, (DIALS, MAP, MIRROR, WING)); count = np.bincount(c.k, minlength=len(lo))
    def paint(p, s, name): p.v["uv"][s] = np.round(K.sheet.uv(K.tile[name], .5, .5) * 8192); p.v["m"][s] = FINISH[name]
    def out(name, s): s = s & c.keep; print("  ", name, int(s.sum())); c.keep &= ~s
    p = c.v["p"].astype(float).mean(1) / 12000

    # ------------------------------------------------ seats, carpet and the gaps beside them
    wide = np.maximum(np.abs(lo[:, 0]), np.abs(hi[:, 0])); near = np.minimum(np.abs(lo[:, 0]), np.abs(hi[:, 0])); one = lo[:, 0] * hi[:, 0] > 0; old = one & (near > .118) & (wide < .640) & (lo[:, 1] > .262) & (hi[:, 1] < 1.24) & (lo[:, 2] > -.500) & (hi[:, 2] < .440); old &= ~((lo[:, 1] > .80) & (hi[:, 2] < .10)); old |= one & (near > .100) & (wide < .660) & (lo[:, 1] > .50) & (lo[:, 2] > .10) & (hi[:, 2] < .34) & (hi[:, 1] < 1.08); out("old seats", old[c.k] & ~live)
    pale = (c.m == CLOTH) & (c.base.min(1) > 150); paint(c, pale & (np.abs(p[:, 0]) < .13) & (p[:, 2] < .10), "alloy"); paint(c, pale & (np.abs(p[:, 0]) > .13) & (np.abs(p[:, 0]) < .65), "suede")
    for s in (-1, 1):
        K.seat(s * .350, dy=.090, dz=-.170, middle="suede", edge="wing", slim=1.02)
        K.add(turn(box(.500, .010, 1.020, .003, 2), (s * .385, .2420, -.240)), "carpet", 215); K.add(turn(box(.520, .010, .420, .003, 2), (s * .390, .2250, .440)), "carpet", 200)
        K.add(turn(box(.400, .012, .480, .005, 3), (s * .375, .2540, -.420)), "mat", 230); m = np.array([(-.2, -.24), (.2, -.24), (.2, .24), (-.2, .24), (-.2, -.24)]); K.add(tube(np.c_[m[:, 0] + s * .375, 0 * m[:, 0] + .2605, m[:, 1] - .420], .0034, 8), "thread")
        K.add(turn(box(.100, .170, 1.500, .01, 3), (s * .650, .215, .010)), "dark", 170); K.add(turn(box(.012, .600, 1.150, .004, 3), (s * .742, .500, .330)), "hide", 200)
    K.add(turn(box(.230, .300, 1.500, .02, 3), (0, .250, .080)), "dark", 150); K.add(turn(box(1.30, .420, .012, .003, 2), (0, .400, -.940)), "dark", 120)

    # ------------------------------------------------ honeycomb vent across the dash
    def comb(px, py):
        def draw(d, u):
            a = 9.0; h = a * 3 ** .5 / 2
            for i in range(int(px / (1.5 * a)) + 2):
                for j in range(-1, int(py / (2 * h)) + 2):
                    x, y = i * 1.5 * a, j * 2 * h + (i % 2) * h; q = [((x + a * np.cos(t)) * u, (y + a * np.sin(t)) * u) for t in np.arange(0, 7) * np.pi / 3]; d.line(q, fill=(118, 121, 126), width=int(2.4 * u)); d.line([(X, Y - 1.2 * u) for X, Y in q[3:6]], fill=(176, 179, 184), width=max(1, int(.9 * u)))
        return picture(px, py, (7, 7, 9), draw)
    for piece, x0, x1 in ((906, -.1560, .6890), (404, -.6930, -.5590)):
        whole = c.keep.copy(); c.keep &= c.k == piece; x = np.linspace(x0, x1, max(5, int((x1 - x0) * 40))); y = np.array([.8320, .8195, .8070]); h = np.array([K.hit(x, 0 * x + q, 2, 1)[:, 2] for q in y]); c.keep[:] = whole
        h = [np.interp(x, x[~np.isnan(r)], r[~np.isnan(r)]) if (~np.isnan(r)).any() else None for r in h]; h = np.array([r if r is not None else next(q for q in h if q is not None) for r in h])
        X, Y = np.meshgrid(x, y); q, n = surface(np.stack([X, Y, h + .0011], -1), np.zeros(X.shape + (3,)) + [0, 0, 1.]); U, V = np.meshgrid(np.linspace(0, 1, len(x)), [0, .5, 1]); uv = surface(np.stack([U, V, 0 * U], -1), np.zeros(U.shape + (3,)) + [0, 0, 1.])[0][..., :2]
        K.panel((q, n, uv), K.sheet.put(comb(int((x1 - x0) * 1500), 38)), METAL); e = np.c_[x, 0 * x + .8340, h[0] + .0008]; K.add(tube(e, .0011, 8), "chrome"); K.add(tube(e * [1, 0, 1] + [0, .8050, 0], .0011, 8), "chrome")

    # ------------------------------------------------ displays
    K.give(c.m == DIALS, "gloss"); K.screen((.2520, .0880), (-.3640, .8790, -.6805), DIALS, x=-.655); K.give(c.m == MAP, "gloss"); K.screen((.2030, .1160), (.0195, .9380, -.5755), MAP, x=-.078)
    top = np.isin(c.m, (HIDE, PLASTIC)) & (p[:, 1] > .84) & (p[:, 2] < -.60) & (p[:, 1] < .99); K.patch(top, np.linspace(-.20, .24, 34), np.linspace(-.945, -.605, 28), "hide")

    # ------------------------------------------------ steering wheel: dark satin spokes, red stitching
    paint(w, (w.k == 37) | ((w.k == 16) & (w.c[:, 2] > -.06) & (w.c[:, 1] < -.06)), "alloy"); a = np.linspace(.62, 2 * np.pi + .62, 220); a = a[(np.sin(a) > -.62)]
    for t in (a[a < np.pi + .9], a[a > 2 * np.pi - .7]):
        if len(t) > 8: K.sew(np.c_[.1475 * np.cos(t), .1475 * np.sin(t), 0 * t + .0115], (0, 0, 1), to=w)
    K.save(trim=True)


if __name__ == "__main__": main()

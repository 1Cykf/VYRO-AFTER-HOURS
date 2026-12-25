#!/usr/bin/env python3
"""Rebuild the McLaren Speedtail's lamps, meshes and lettering, which were ragged scraps of colour.

After photographs of the car: two hairlines of light lie in a black slot under the tail's edge, on a fine
black mesh with "McLaren" in the middle and SPEEDTAIL spaced out below; the exhausts hide behind dark
perforated panels. In front small round lenses sit in a dark lamp, and the white blade that curves down
beside it turns amber to signal. The light model takes its surfaces from the full one.

  python3 tools/finish-mclaren-speedtail.py models/mclaren-speedtail-lite.car models/mclaren-speedtail.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, TRIM_GREY, TRIM_BLACK = 28, 18, 19   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("elva", os.path.join(HERE, "finish-mclaren-elva.py")); elva = importlib.util.module_from_spec(spec); spec.loader.exec_module(elva); gt, viper = elva.gt, elva.viper
CARBON = 14
STROKES = dict(S=[((1, 1), (0, 1), (0, .5), (1, .5), (1, 0), (0, 0))], P=[((0, 0), (0, 1), (1, 1), (1, .45), (0, .45))], E=[((1, 1), (0, 1), (0, 0), (1, 0)), ((0, .5), (.85, .5))], D=[((0, 0), (0, 1), (.8, 1), (1, .8), (1, .2), (.8, 0), (0, 0))],
               T=[((0, 1), (1, 1)), ((.5, 1), (.5, 0))], A=[((0, 0), (.5, 1), (1, 0))], I=[((.5, 0), (.5, 1))], L=[((0, 1), (0, 0), (1, 0))])


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    corners = lambda sel: e.Q[sel].reshape(-1, 3); kept = lambda key, make: gt.FIT.setdefault(key, None if lite else make())

    def name(at, cy, pitch, w, h, r, tag, tone):
        shade(tone)
        for i, ch in enumerate("SPEEDTAIL"):
            for line in STROKES[ch]: l = np.array(line, float); new.rod(at((i - 4) * pitch + (l[:, 0] - .5) * w, cy + (l[:, 1] - .5) * h), r, tag, BACK, many(3, 6), (1,), flat=.6)
        shade(255)

    # ------------------------------------------------ tail lamps in their slot
    old = e.box(.29, .78, .618, .650, 2.20, 2.45) & e.of(TAIL, 9); spread = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12; q = np.einsum("kc,fcd->fkd", spread, e.Q[old]).reshape(-1, 3)
    b = np.arange(.33, .745, .02); k = kept("lamp", lambda: np.polyfit(b, [q[np.abs(np.abs(q[:, 0]) - i) < .012, 2].max() for i in b], 4)); e.drop |= old
    mid = lambda x: .6380 - (np.abs(x) - .32) * .0174; on = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.polyval(k, np.abs(x)) + np.asarray(up)), -1)
    u = np.linspace(.3135, .7545, many(9, 46))[:, None]; shade(130); new.grid(on(u, mid(u) + np.array([-.0118, 0, .0118]), -.009), GLOSS_BLACK, BACK)
    v = np.array([0, .12, .35, .65, .88, 1]); up = np.array([-.007, -.0010, .0010, .0010, -.0010, -.007])
    for x0, x1, y0, tag, tone in ((.3180, .7510, .0016, TAIL, 205), (.3180, .5300, -.0088, STOP, 235), (.5325, .7510, -.0088, CREAM, 70)):
        u = np.linspace(x0, x1, max(4, int(many(9, 46) * (x1 - x0) / .44)))[:, None]; end = np.where((u == u[0]) | (u == u[-1]), -.003, 0); shade(tone); new.grid(on(u, mid(u) + y0 + .0072 * v, up + end), tag, BACK)
    shade(255); e.recolour(e.of(TAIL, 9) & (e.z > 1.5) & (e.X > .30), RED_LENS, 215); e.recolour(e.of(TAIL, 9) & (e.z > 1.5) & (e.X < .17) & (e.y < .56), METAL, 150)

    # ------------------------------------------------ the mesh across the tail, and the names
    area = e.box(-1, .77, .628, .674, 2.20, 2.46); net = area & e.of(TRIM_GREY); tree = cKDTree(np.c_[e.X[net], e.y[net]]); at = kept("mesh", lambda: gt.skin(corners(net), 1, 3)); e.recolour(area & e.of(TRIM_GREY, MATTE_BLACK, GLOSS_BLACK) & (e.X < .31), MATTE_BLACK, 28); e.recolour(net, MATTE_BLACK, 28)
    if not lite: shade(105); viper.comb(new, lambda x, y: at(x, y, .0025), lambda x, y: tree.query(np.c_[np.abs(x), y])[0] < .0045, 0., .765, .630, .672, .0105, .0008, METAL, BACK, 3)
    elva.lettering(e, lambda x, y: np.stack(np.broadcast_arrays(x, y, 2.4450), -1), 0., .6480, .170, 1, METAL, 255)
    word = e.box(-1, .18, .565, .579, 2.46, 2.52) & e.of(GLOSS_BLACK); lip = kept("word", lambda: gt.skin(corners(word), 1, 2)); e.recolour(word, CARBON, 255); name(lambda x, y: lip(x, y, .0010), .5716, .0410, .0190, .0088, .0009, METAL, 255)
    ink = e.box(-1, .15, .37, .455, 2.405, 2.42) & e.of(GLOSS_BLACK); board = kept("board", lambda: gt.skin(corners(e.box(-1, .16, .32, .48, 2.405, 2.42) & e.of(CREAM)), 1, 1)); e.recolour(ink, CREAM, 255)
    elva.lettering(e, lambda x, y: board(x, y, .0012), 0., .4250, .265, 1, GLOSS_BLACK, 255); name(lambda x, y: board(x, y, .0010), .3830, .0310, .0135, .0080, .0011, GLOSS_BLACK, 255)

    # ------------------------------------------------ perforated panels over the exhausts
    side = e.box(.29, .81, .25, .545, 1.45, 2.52); far = np.hypot(e.X - .522, e.y - .455); e.recolour(side & e.of(TRIM_BLACK, MATTE_BLACK), MATTE_BLACK, 16)
    e.recolour(side & e.of(METAL, CHROME), METAL, 42); e.recolour(side & e.of(METAL) & (far < .044), MATTE_BLACK, 12); e.recolour(side & e.of(METAL) & (far > .044) & (far < .064), METAL, 100)
    e.recolour(e.box(.33, .73, .522, .55, 2.30, 2.56) & e.of(METAL, CHROME), GLOSS_BLACK, 170)

    # ------------------------------------------------ headlamps, blades and the nose badge
    e.recolour(e.box(.74, .92, .29, .61, -2.26, -1.95) & e.of(HEADLAMP), CREAM, 255)
    elva.lenses(e, e.box(.58, .85, .49, .60, -2.24, -1.95), ((.7950, .5620, .0145), (.7505, .5545, .0145), (.7110, .5420, .0105), (.6830, .5345, .0100), (.6555, .5270, .0088), (.6260, .5170, .0072)))
    badge = e.box(-1, .060, .482, .508, -2.49, -2.44); face = badge & e.of(GLOSS_BLACK); nose = kept("nose", lambda: gt.skin(np.einsum("kc,fcd->fkd", spread, e.Q[face]).reshape(-1, 3), -1, 2)); e.recolour(badge & e.of(TRIM_BLACK, TRIM_GREY), GLOSS_BLACK, 120)
    elva.lettering(e, lambda x, y: nose(x, y, .0018), 0., .4950, .094, -1, METAL, 255)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99)

#!/usr/bin/env python3
"""Rebuild the McLaren Senna's lamps, rear panel and badges, which were ragged scraps of colour.

After photographs of the car: two hairlines of light lie in a slot under the tail's edge, the inner part
bright for the brakes; below is a black panel with six-sided holes and "McLaren" in silver; the exhaust is
dark. In front small round lenses sit in a dark lamp, and the long lens in the blade below carries a white
line that turns amber to signal. The light model takes its surfaces from the full one.

  python3 tools/finish-mclaren-senna.py models/mclaren-senna-lite.car models/mclaren-senna.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, CARBON, TRIM_GREY, TRIM_BLACK = 28, 14, 18, 19   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("speedtail", os.path.join(HERE, "finish-mclaren-speedtail.py")); speedtail = importlib.util.module_from_spec(spec); spec.loader.exec_module(speedtail); elva, gt, viper = speedtail.elva, speedtail.gt, speedtail.viper
STROKES = dict(speedtail.STROKES, N=[((0, 0), (0, 1), (1, 0), (1, 1))])


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    spread = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12; fill = lambda sel: np.einsum("kc,fcd->fkd", spread, e.Q[sel]).reshape(-1, 3)
    corners = lambda sel: e.Q[sel].reshape(-1, 3); kept = lambda key, make: gt.FIT.setdefault(key, None if lite else make())

    # ------------------------------------------------ tail lamps in their slot
    old = e.box(.29, .79, .636, .660, 2.09, 2.28) & e.of(TAIL, 9); q = None if lite else fill(old)
    b = np.arange(.33, .755, .02); k = kept("lamp", lambda: np.polyfit(b, [q[np.abs(np.abs(q[:, 0]) - i) < .012, 2].max() for i in b], 4)); e.drop |= old
    on = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.polyval(k, np.abs(x)) + np.asarray(up)), -1)
    u = np.linspace(.313, .764, many(9, 46))[:, None]; shade(130); new.grid(on(u, np.array([[.6350, .6480, .6585]]), -.009), GLOSS_BLACK, BACK)
    v = np.array([0, .12, .35, .65, .88, 1]); up = np.array([-.007, -.0010, .0010, .0010, -.0010, -.007])
    for x0, x1, y0, tag, tone in ((.3180, .7600, .6492, TAIL, 205), (.3180, .5350, .6390, STOP, 235), (.5375, .7600, .6390, CREAM, 70)):
        u = np.linspace(x0, x1, max(4, int(many(9, 46) * (x1 - x0) / .44)))[:, None]; end = np.where((u == u[0]) | (u == u[-1]), -.003, 0); shade(tone); new.grid(on(u, y0 + .0072 * v, up + end), tag, BACK)
    shade(255); e.recolour(e.box(-1, .125, .870, .898, 1.525, 1.536) & e.of(TAIL, 9, GLOSS_BLACK), STOP, 235); e.recolour(e.of(TAIL, 9) & (e.z > 0) & ((e.y < .46) | (e.X > .85)), RED_LENS, 215)

    # ------------------------------------------------ the black panel, its holes and the badge
    area = e.box(-1, .80, .518, .636, 2.02, 2.32); web = area & e.of(TRIM_BLACK); tree = cKDTree(np.c_[e.X[web], e.y[web]]); near = tree.query(np.c_[e.X, e.y])[0]
    at = kept("panel", lambda: gt.skin(corners(web), 1, 4)); e.recolour(area & (near < .016) & e.of(TRIM_BLACK, MATTE_BLACK, GLOSS_BLACK), MATTE_BLACK, 26); e.recolour(e.box(-1, .80, .50, .66, 1.45, 2.18) & e.of(CHROME, METAL), MATTE_BLACK, 22)
    if not lite: wide = 1.6; shade(75); viper.comb(new, lambda x, y: at(x * wide, y, .0045), lambda x, y: (np.abs(x * wide) < .765) & (y > .5255) & (y < np.interp(np.abs(x * wide), [.10, .12, .24, .30], [.609, .634, .634, .609])), 0., .80 / wide, .524, .632, .0195, .0018, METAL, BACK, 4)
    e.recolour(e.box(-1, .11, .612, .660, 2.27, 2.30) & e.of(GLOSS_BLACK, MATTE_BLACK), MATTE_BLACK, 40); elva.lettering(e, lambda x, y: np.stack(np.broadcast_arrays(x, y, 2.2875), -1), .002, .6340, .192, 1, METAL, 255)

    # ------------------------------------------------ exhaust, number plate and what shows underneath
    pipe = e.box(-1, .18, .68, .825, .20, 2.33) & e.of(CHROME, METAL); tip = pipe & (e.X < .112) & (e.y > .702) & (e.y < .797); e.recolour(pipe & ~tip, METAL, 55); e.recolour(tip, METAL, 130)
    e.recolour(e.box(-1, .66, .28, .485, 1.10, 2.19) & e.of(CHROME, METAL), METAL, 40)
    plate = e.box(-1, .157, .314, .467, 2.305, 2.350); board = kept("board", lambda: gt.skin(corners(plate & e.of(CREAM)), 1, 1)); e.recolour(plate & e.of(GLOSS_BLACK, CARBON, MATTE_BLACK) & (np.abs(e.z - board(e.X, e.y)[..., 2]) < .006) & (e.X < .148) & (e.y < .460) & (e.y > .322), CREAM, 255)
    x = np.linspace(-.146, .146, 5)[:, None]; new.grid(board(x, np.array([[.3225, .3240, .4585, .4600]]), np.array([[-.002, .0030, .0030, -.002]])), CREAM, BACK, (1,))
    elva.lettering(e, lambda x, y: board(x, y, .0045), 0., .4150, .255, 1, GLOSS_BLACK, 255); shade(255)
    for i, ch in enumerate("SENNA"):
        for line in STROKES[ch]: l = np.array(line, float); new.rod(board((i - 2) * .030 + (l[:, 0] - .5) * .021, .3650 + (l[:, 1] - .5) * .0180, .0042), .0017, GLOSS_BLACK, BACK, many(3, 6), (1,), flat=.6)

    # ------------------------------------------------ headlamps
    elva.lenses(e, e.box(.61, .89, .48, .62, -1.93, -1.64), ((.8360, .5670, .0140), (.7890, .5620, .0140), (.7530, .5570, .0100), (.7260, .5495, .0095), (.6975, .5385, .0088), (.6680, .5300, .0078)))

    # ------------------------------------------------ the long lens in the blade
    box = e.box(.545, .862, .365, .446, -2.20, -1.80); lens = box & e.of(HEADLAMP, GLOSS_BLACK); face = kept("lens", lambda: gt.skin(fill(lens), -1, 3)); e.recolour(lens, GLOSS_BLACK, 120)
    top = np.array([(.555, .3930), (.60, .4035), (.66, .4120), (.72, .4205), (.78, .4290), (.852, .4395)]); low = np.array([(.555, .3790), (.60, .3735), (.66, .3765), (.72, .3800), (.78, .3845), (.852, .3990)])
    x = np.linspace(.556, .851, many(9, 50)); hi, lo = np.interp(x, *top.T), np.interp(x, *low.T); g = np.linspace(0, 1, 6); shade(130); new.grid(face(x[:, None], lo[:, None] + (hi - lo)[:, None] * g, np.array([-.004, .0010, .0018, .0018, .0010, -.004])), GLOSS_BLACK, OUT)
    x = np.linspace(.583, .842, many(9, 50)); y = .3880 + (x - .594) * .1190; h = np.interp(x, [.583, .61, .82, .842], [.0032, .0052, .0052, .0036]); s = np.array([-1, -.75, 0, .75, 1]); shade(255); new.grid(face(x[:, None], y[:, None] + h[:, None] * s, np.array([.0015, .0042, .0050, .0042, .0015])), CREAM, OUT)
    if not lite: x = np.linspace(.60, .838, 40); shade(190); new.rod(face(x, .4025 + (x - .594) * .1190, .0022), .0011, METAL, OUT, 6)

    # ------------------------------------------------ intake and nose badge
    e.recolour(e.box(-1, .42, .125, .312, -2.21, -1.59) & e.of(TRIM_GREY, TRIM_BLACK, CHROME, MATTE_BLACK), MATTE_BLACK, 26)
    badge = e.box(-1, .060, .449, .467, -2.24, -2.20) & e.of(GLOSS_BLACK, 9, TAIL, METAL, CHROME); nose = kept("nose", lambda: gt.skin(fill(badge), -1, 2)); e.recolour(badge, GLOSS_BLACK, 120); elva.lettering(e, lambda x, y: nose(x, y, .0016), 0., .4580, .092, -1, METAL, 255)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99)

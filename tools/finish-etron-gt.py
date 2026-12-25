#!/usr/bin/env python3
"""Rebuild the Audi RS e-tron GT's lamps, badges and grille, which were ragged scraps of colour.

After photographs of the car: slanted blocks of red light grow outwards from a line across the tail and end in a broad
sweep, over a dark red chamber; in front seven slanted white blocks grow outwards above two round lenses. They turn
amber to signal. The closed grille is black and the RS badge sits left of the number plate. The light model takes
its surfaces from the full one.

  python3 tools/finish-etron-gt.py models/audi-rs-etron-gt-lite.car models/audi-rs-etron-gt.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, BLUE, TRIM_GREY, TRIM_BLACK = 28, 12, 18, 19   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("speedtail", os.path.join(HERE, "finish-mclaren-speedtail.py")); speedtail = importlib.util.module_from_spec(spec); spec.loader.exec_module(speedtail); elva, gt, viper = speedtail.elva, speedtail.gt, speedtail.viper
LETTERS = {"E": [[(1, 1), (0, 1), (0, 0), (1, 0)], [(0, .5), (.85, .5)]], "-": [[(.1, .5), (.9, .5)]], "T": [[(0, 1), (1, 1)], [(.5, 1), (.5, 0)]], "R": [[(0, 0), (0, 1), (1, 1), (1, .5), (0, .5)], [(.45, .5), (1, 0)]],
           "O": [[(0, 0), (0, 1), (1, 1), (1, 0), (0, 0)]], "N": [[(0, 0), (0, 1), (1, 0), (1, 1)]], "S": [[(1, 1), (0, 1), (0, .5), (1, .5), (1, 0), (0, 0)]], "G": [[(1, 1), (0, 1), (0, 0), (1, 0), (1, .5), (.55, .5)]], " ": [],
           "8": [[(0, .5), (0, 1), (1, 1), (1, 0), (0, 0), (0, .5), (1, .5)]], "7": [[(0, 1), (1, 1), (.35, 0)]]}


def kit(e):
    """What the Audis' lamps and badges are drawn with."""
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    spread = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12; fill = lambda sel: np.einsum("kc,fcd->fkd", spread, e.Q[sel]).reshape(-1, 3)
    kept = lambda key, make: gt.FIT.setdefault(key, None if lite else make())

    def cover(sel, s, order=3):
        """The smooth outer glass over a lamp's broken insides: the foremost points, fitted again without the low ones."""
        q = fill(sel); q = np.c_[np.abs(q[:, 0]), q[:, 1:]]; c = np.round(q[:, :2] / .008).astype(int); i = np.lexsort((-s * q[:, 2], c[:, 1], c[:, 0])); q, c = q[i], c[i]; q = q[np.r_[True, (np.diff(c, axis=0) != 0).any(1)]]
        for cut in (.02, .012, .008): f = gt.skin(q, s, order); q = q[s * (q[:, 2] - f(q[:, 0], q[:, 1])[..., 2]) > -cut]
        return gt.skin(q, s, order)

    def pane(at, left, right, tag, tone, way, up=.003, n=(5, 7)):
        """A block of light between two edges, each a run of points from the bottom up; its rim turns down."""
        t = np.linspace(0, 1, many(4, n[1])); run = lambda p: np.stack([np.interp(t, np.linspace(0, 1, len(p)), [k[c] for k in p]) for c in (0, 1)], -1); a, b = run(left), run(right); u = np.array([0, .06, .5, .94, 1])
        p = a[:, None] * (1 - u[:, None]) + b[:, None] * u[:, None]; fall = np.zeros(p.shape[:2]); fall[:, [0, -1]] = fall[[0, -1]] = -.004; shade(tone); new.grid(at(p[..., 0], p[..., 1], up + fall), tag, way); shade(255)

    def write(text, at, x, y, w, h, pitch, r, tag, tone, way, s=1, slant=0.):
        shade(tone)
        for i, ch in enumerate(text):
            for run in LETTERS[ch]: l = np.array(run, float); new.rod(at(x + s * (i * pitch + l[:, 0] * w + l[:, 1] * slant), y + l[:, 1] * h, r * .5), r, tag, way, many(3, 6), (1,), flat=.5)
        shade(255)
    return many, fill, kept, cover, pane, write


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many, fill, kept, cover, pane, write = kit(e)

    # ------------------------------------------------ tail lamps
    lamp = e.box(.375, .862, .695, .893, 1.97, 2.40) & ~e.of(PAINT); glass = kept("tail", lambda: cover(lamp & (e.z > 2.0), 1)); e.recolour(lamp & e.of(TAIL, 9, RED_LENS, TRIM_GREY, TRIM_BLACK), RED_LENS, 40)
    roof = lambda x: np.interp(x, [.40, .58, .70, .775], [.8415, .8555, .8625, .8700])
    for left, right in (([(.405, .8070), (.412, roof(.41) + .004)], [(.574, .8070), (.580, roof(.58) + .004)]), ([(.590, .8070), (.598, roof(.60) + .004)], [(.728, .8070), (.728, .8280), (.734, .8700)]),
                        ([(.547, .7230), (.583, .8000)], [(.778, .7230), (.736, .8000)]), ([(.535, .7400), (.458, .7930)], [(.539, .7400), (.572, .7930)])): pane(glass, left, right, RED_LENS, 62, BACK, .0012)
    for x0, x1 in ((.420, .456), (.470, .510), (.528, .567), (.602, .643), (.660, .708)): pane(glass, [(x0, .8130), (x0 + .008, roof(x0))], [(x1, .8130), (x1 + .008, roof(x1))], TAIL, 215, BACK, .0040)
    pane(glass, [(.788, .7500), (.757, .7920), (.730, .8300), (.7345, .8500), (.739, .8680)], [(.817, .7500), (.793, .7920), (.770, .8300), (.7725, .8500), (.776, .8705)], TAIL, 215, BACK, .0045, (5, 14))
    pane(glass, [(.588, .7680), (.594, .7850)], [(.747, .7680), (.739, .7850)], STOP, 235, BACK, .0040)
    for i in range(5): x = .586 + i * .0335; pane(glass, [(x + .010, .7300), (x, .7560)], [(x + .036, .7300), (x + .026, .7560)], CREAM, 62, BACK, .0040)

    # ------------------------------------------------ headlamps
    head = e.box(.495, .895, .612, .775, -2.33, -1.86) & ~e.of(PAINT); front = kept("head", lambda: cover(head, -1)); e.recolour(head & e.of(HEADLAMP, CHROME, METAL, BLUE, CREAM, TRIM_GREY, TRIM_BLACK), GLOSS_BLACK, 80); e.recolour(e.box(-1, .56, .60, .68, -2.33, -2.20) & e.of(HEADLAMP), GLOSS_BLACK, 80)
    edge = lambda x: .6690 + (x - .51) * .2286
    pane(front, [(.560, .6420), (.560, .6480), (.560, edge(.560) - .004)], [(.868, .6560), (.872, .7000), (.866, edge(.866) - .002)], GLOSS_BLACK, 110, OUT, .0008, (5, 9))
    for x, w, h in ((.548, .013, .012), (.580, .015, .017), (.617, .018, .022), (.659, .021, .027), (.707, .025, .033), (.762, .029, .040), (.824, .033, .049)):
        a, b, h = x - w * .62, x + w * .62, h * 1.08; pane(front, [(a - .5 * h, edge(a) - h), (a, edge(a))], [(b - .5 * h, edge(b) - h), (b, edge(b))], CREAM, 255, OUT, .0040)
    a = np.linspace(0, 2 * np.pi, many(11, 33))[:, None]
    for x, y, r in ((.8440, .6745, .0160), (.7800, .6620, .0125)):                          # round lenses in metal rims
        for k, up, tag, tone in (((1.30, 1.22, 1.06, 1.0), (0, .0045, .0045, .0020), METAL, 120), ((1.0, .8, .45, .02), (.0020, .0046, .0064, .0070), HEADLAMP, 255)): shade(tone); new.grid(front(x + r * np.cos(a) * np.array(k), y + r * np.sin(a) * np.array(k), np.array(up)), tag, OUT)
    shade(255)

    # ------------------------------------------------ the closed grille, the badges and the plates
    e.recolour(e.box(-1, .565, .258, .652, -2.485, -2.335) & e.of(PAINT), GLOSS_BLACK, 105)
    old = e.box(.275, .46, .668, .712, 2.30, 2.395) & e.of(MATTE_BLACK, TRIM_GREY, TRIM_BLACK); lid = kept("lid", lambda: gt.skin(fill(e.box(.27, .47, .660, .720, 2.28, 2.40) & e.of(PAINT)), 1, 2)); e.drop |= old
    shade(255); v = np.linspace(0, 1, 4)[:, None]; u = np.linspace(0, 1, 4); x = -.4180 + .0110 * v + .0270 * u; new.grid(lid(x, .6780 + .0280 * v + 0 * u, .0022), RED_LENS, BACK, (1,)); write("RS", lid, -.3850, .6800, .0210, .0240, .0300, .0030, METAL, 70, BACK, 1, .0100)
    write("E-TRON GT", lid, .2960, .6860, .0110, .0120, .0165, .0013, METAL, 70, BACK)
    for way, s, zs in ((BACK, 1, (2.0, 2.5)), (OUT, -1, (-2.53, -2.48))):
        board = e.box(-1, .252, .42, .78, *zs) & e.of(CREAM); y0, y1 = (.6430, .7640) if s > 0 else (.4350, .5450)
        if way is OUT: y0, y1 = kept("front y", lambda: (float(e.y[board].min()), float(e.y[board].max())))
        else: y0, y1 = kept("rear y", lambda: (float(e.y[board].min()), float(e.y[board].max())))
        flat = kept("plate" + str(s), lambda: gt.skin(fill(board), s, 1)); c = (y0 + y1) / 2; x = np.linspace(-.170, .170, 6)[:, None]; new.grid(flat(x, np.array([[c - .042, c - .040, c + .040, c + .042]]), np.array([[-.002, .0028, .0028, -.002]])), CREAM, way, (1,)); write("E-TRON", flat, -s * .1490, c - .0290, .0330, .0580, .0530, .0042, GLOSS_BLACK, 255, way, s)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99)

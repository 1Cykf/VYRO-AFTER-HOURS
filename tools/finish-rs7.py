#!/usr/bin/env python3
"""Light the Audi RS7's lamps like the car's and give it real honeycomb where its grilles were torn scraps.

After photographs of the C8: slats of red light stand on a line that runs right across the tail, with a darker row
below that signals in amber; in front a comb of white slats over two square lenses; black honeycomb, dark oval pipes
and a black diffuser. The light model takes its surfaces from the full one.

  python3 tools/finish-rs7.py models/audi-rs7-lite.car models/audi-rs7.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, CARBON, TRIM_GREY, TRIM_BLACK = 28, 14, 18, 19   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("etron", os.path.join(HERE, "finish-etron-gt.py")); etron = importlib.util.module_from_spec(spec); spec.loader.exec_module(etron); gt, viper = etron.gt, etron.viper


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many, fill, kept, cover, pane, write = etron.kit(e); X, y, z = e.X, e.y, e.z; right = e.Q.mean(1)[:, 0] > 0

    # ------------------------------------------------ tail lamps
    red = e.box(-1, .84, .755, .890, 2.08, 2.45) & e.of(TAIL); row = red & (y > .775) & (y < .8095) & (X < .7785 - (y - .779) * .6)
    e.recolour(red, TAIL, 235); e.recolour(row & (X > .562), CREAM, 62); e.recolour(row & (X < .562), STOP, 170); e.recolour(row & (X < .515) & (y > .7995), RED_LENS, 45); e.recolour(red & (X < .055) & (y > .8505), GLOSS_BLACK, 80)

    # ------------------------------------------------ headlamps
    head = e.box(.50, .89, .612, .768, -2.40, -1.90) & ~e.of(0); e.recolour(head & e.of(HEADLAMP) & (y > .657), CREAM, 255); e.recolour(head & e.of(HEADLAMP) & (y <= .657), GLOSS_BLACK, 90)
    glass = kept("head", lambda: cover(head, -1))
    for x0, x1, y0, y1 in ((.690, .752, .6420, .6660), (.776, .826, .6430, .6720)):          # square lenses in metal frames
        for d, up, tag, tone in ((.0035, .0060, METAL, 95), (0., .0085, HEADLAMP, 235)): pane(glass, [(x0 - d, y0 - d), (x0 - d + .004, y1 + d)], [(x1 + d - .004, y0 - d), (x1 + d, y1 + d)], tag, tone, OUT, up)

    # ------------------------------------------------ pipes and diffuser
    e.recolour(e.box(.50, .72, .265, .36, 2.05, 2.30) & e.of(METAL, CHROME), METAL, 24); e.recolour(e.box(-1, .50, .20, .30, 1.95, 2.50) & e.of(METAL, CHROME), GLOSS_BLACK, 70)
    rim = kept("rim", lambda: float(z[e.box(.50, .73, .255, .37, 2.05, 2.40) & ~e.of(0, RED_LENS)].max())); a = np.linspace(0, 2 * np.pi, many(15, 49)); shade(125)
    for s in (-1, 1): new.rod(np.c_[s * .6125 + .0800 * np.cos(a), .3125 + .0390 * np.sin(a), np.full(len(a), rim + .004)], .0036, METAL, BACK, many(4, 8), (1,))
    shade(255)

    # ------------------------------------------------ black behind every mesh, honeycomb in front
    torn = e.of(TRIM_GREY, TRIM_BLACK, CHROME, METAL, CARBON, MATTE_BLACK); front, side, back = e.box(-1, .575, .288, .650, -2.52, -1.60), e.box(.57, .885, .222, .535, -2.36, -1.60), e.box(-1, .775, .265, .440, 1.90, 2.50) & ~e.of(METAL)
    for zone in (front, side, back): e.recolour(zone & torn, MATTE_BLACK, 24)
    if not lite:
        def comb(key, sel, s, inside, x0, x1, y0, y1, pitch, r, wide):
            q = kept(key, lambda: cover(sel, s, 2)); shade(140); viper.comb(new, lambda x, v: q(x * wide, v, .0045), lambda x, v: inside(np.abs(x * wide), v), x0 / wide, x1 / wide, y0, y1, pitch, r, GLOSS_BLACK, BACK if s > 0 else OUT, 4); shade(255)
        comb("front", front & e.of(MATTE_BLACK) & (z < -2.38), -1, lambda x, v: (x < np.interp(v, [.30, .33, .36, .54], [.400, .425, .452, .555])) & (v < .5385), 0., .56, .298, .540, .0250, .0023, 1.9)
        comb("side", side & e.of(MATTE_BLACK) & (z < -2.08) & (X < .83), -1, lambda x, v: (v > .309 - .30 * (x - .59)) & (v < .312 + (x - .59) * 1.12) & (x < .834 - (v - .24) * .09), .58, .84, .232, .525, .0240, .0021, 1.7)
        comb("back", e.box(-1, .47, .345, .425, 2.30, 2.50) & e.of(MATTE_BLACK), 1, lambda x, v: (v > .3525) & (v < .4190) & (x < np.interp(v, [.352, .42], [.375, .455])), 0., .47, .345, .425, .0210, .0019, 1.8)

    # ------------------------------------------------ the badge in the grille
    old = e.box(.395, .505, .568, .602, -2.50, -2.38) & right; e.drop |= old & e.of(GLOSS_BLACK, RED_LENS); net = kept("badge", lambda: gt.skin(np.abs(fill(e.box(.38, .52, .558, .612, -2.50, -2.38) & e.of(MATTE_BLACK))) * [1, 1, -1], -1, 1))
    v = np.linspace(0, 1, 3)[:, None]; u = np.linspace(0, 1, 3); new.grid(net(.4950 - (.0100 * v + .0230 * u), .5740 + .0230 * v + 0 * u, .0095), RED_LENS, OUT, (1,)); write("RS 7", net, .4660, .5755, .0165, .0200, .0225, .0026, METAL, 95, OUT, -1, .0085)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99)

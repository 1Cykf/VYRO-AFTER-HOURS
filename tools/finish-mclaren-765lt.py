#!/usr/bin/env python3
"""Rebuild the McLaren 765LT's lamps, rear mesh, exhaust rims and badges, which were ragged scraps of colour.

After photographs of the car: each tail lamp is a smoked blade with thin lines of light, over a dark panel of
six-sided holes with four pale-rimmed pipes; red reflectors sit low beside the number plate and "McLaren" is
written on the bumper. In front small round lenses sit in a dark lamp above a long lens with a white line,
which turns amber to signal. The light model takes its surfaces from the full one.

  python3 tools/finish-mclaren-765lt.py models/mclaren-765lt-lite.car models/mclaren-765lt.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, CARBON, TRIM_GREY, TRIM_BLACK = 28, 14, 18, 19   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("speedtail", os.path.join(HERE, "finish-mclaren-speedtail.py")); speedtail = importlib.util.module_from_spec(spec); spec.loader.exec_module(speedtail); elva, gt, viper = speedtail.elva, speedtail.gt, speedtail.viper
# the model's name on the plate, as strokes in a box one wide and one tall
PLATE = ("7", [(0, 1), (1, 1), (.35, 0)]), ("6", [(1, 1), (0, 1), (0, 0), (1, 0), (1, .52), (0, .52)]), ("5", [(1, 1), (0, 1), (0, .55), (1, .55), (1, 0), (0, 0)]), ("L", [(0, 1), (0, 0), (1, 0)]), ("T", [(0, 1), (1, 1)]), ("T", [(.5, 1), (.5, 0)])
# the smoked blade's two lines of light: x against y
UPPER = np.array([(.40, .7575), (.45, .7640), (.50, .7710), (.55, .7770), (.60, .7805), (.65, .7795), (.70, .7735), (.75, .7635), (.80, .7490)])
LOWER = np.array([(.40, .7430), (.45, .7465), (.50, .7510), (.55, .7540), (.60, .7550), (.65, .7515), (.70, .7430), (.75, .7290), (.785, .7170)])


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    spread = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12; fill = lambda sel: np.einsum("kc,fcd->fkd", spread, e.Q[sel]).reshape(-1, 3)
    corners = lambda sel: e.Q[sel].reshape(-1, 3); kept = lambda key, make: gt.FIT.setdefault(key, None if lite else make())

    # ------------------------------------------------ tail lamps: a smoked blade with lines of light
    blade = e.box(.345, .848, .695, .795, 1.80, 2.18) & e.of(TAIL, 9, GLOSS_BLACK); cloud = None if lite else fill(blade)

    def line(path):
        curve = np.polyfit(path[:, 0], path[:, 1], 4); xs = np.linspace(path[0, 0], path[-1, 0], 28); q = np.abs(cloud[:, 0])
        top = [cloud[(np.abs(q - x) < .009) & (np.abs(cloud[:, 1] - np.polyval(curve, x)) < .005), 2].max(initial=-9) for x in xs]; top = np.array(top); ok = top > 0
        return curve, np.polyfit(xs[ok], top[ok], 4)
    upper, lower = kept("upper", lambda: line(UPPER)), kept("lower", lambda: line(LOWER)); e.recolour(blade, GLOSS_BLACK, 95)
    v = np.array([-1, -.72, 0, .72, 1]); up = np.array([-.004, .0022, .0032, .0022, -.004])
    for (cy, cz), x0, x1, h, tag, tone in ((upper, .405, .797, .0036, TAIL, 205), (lower, .405, .632, .0038, STOP, 235), (lower, .636, .782, .0038, CREAM, 70)):
        x = np.linspace(x0, x1, max(5, int(many(12, 60) * (x1 - x0) / .39)))[:, None]; end = np.where((x == x[0]) | (x == x[-1]), -.004, 0); shade(tone)
        new.grid(np.stack(np.broadcast_arrays(x, np.polyval(cy, x) + h * v, np.polyval(cz, x) + up + end), -1), tag, BACK)
    shade(255); e.recolour(e.box(.35, .58, .425, .456, 2.18, 2.26) & e.of(GLOSS_BLACK), RED_LENS, 215)
    e.recolour(e.of(TAIL, 9) & (e.z > 0), RED_LENS, 215)

    # ------------------------------------------------ the high brake lamp under the wing
    glass = e.box(-1, .140, .818, .860, 1.40, 2.20) & e.of(GLOSS_BLACK)
    if lite or glass.any():
        pane = kept("glass", lambda: gt.skin(fill(glass), 1, 2)); shade(235); x = np.linspace(-.088, .088, many(5, 15))
        new.grid(pane(x[:, None], .8385 + .0042 * v, np.array([-.001, .0025, .0032, .0025, -.001])), STOP, BACK, (1,)); shade(255)

    # ------------------------------------------------ the black panel and its holes, and the pipes
    web = e.box(-1, .785, .62, .742, 1.90, 2.26) & e.of(TRIM_BLACK); high = e.box(.18, .37, .752, .80, 1.90, 2.15) & e.of(TRIM_BLACK)
    at, over = kept("panel", lambda: gt.skin(corners(web), 1, 4)), kept("high", lambda: gt.skin(corners(high), 1, 2))
    e.recolour(web | high | (e.box(-1, .80, .62, .80, 1.10, 2.20) & e.of(CHROME, METAL, TRIM_GREY)), MATTE_BLACK, 24)
    if not lite:
        wide = 1.5; shade(75)
        floor = lambda x: np.interp(x, [0, .30, .40, .50, .60, .70, .765], [.6555, .6555, .6465, .634, .638, .654, .686]); roof = lambda x: np.interp(x, [0, .13, .20, .25, .33, .38, .45, .55, .62, .70, .775], [.676, .676, .702, .735, .731, .718, .722, .737, .731, .718, .696])
        viper.comb(new, lambda x, y: at(x * wide, y, .004), lambda x, y: (np.abs(x * wide) < .765) & (y > floor(np.abs(x * wide)) - .006) & (y < roof(np.abs(x * wide)) + .003), 0., .79 / wide, .628, .742, .0190, .0017, METAL, BACK, 4)
        viper.comb(new, lambda x, y: over(x * wide, y, .003), lambda x, y: (np.abs(x * wide) > .215) & (np.abs(x * wide) < .335) & (y > .767) & (y < .789), .20 / wide, .345 / wide, .762, .793, .0110, .0012, METAL, BACK, 4)
    pipe = e.box(-1, .19, .69, .80, 1.90, 2.23) & e.of(MATTE_BLACK, TRIM_BLACK); body = pipe & (e.y < .7985)
    def tilt(q, c):                                                                       # the rim leans, so a line through its foremost points
        q = q[np.abs(np.hypot(np.abs(q[:, 0]) - c, (q[:, 1] - .7605) * 1.087) - .0400) < .003]; ys = np.linspace(.726, .795, 12)
        return np.polyfit(ys, [q[np.abs(q[:, 1] - y) < .005, 2].max() for y in ys], 1)
    rims = kept("rims", lambda: [tilt(fill(body), c) for c in (.0483, .1440)])
    a = np.linspace(0, 2 * np.pi, many(13, 37)); shade(150)
    for c, z in zip((.0483, .1440), rims):
        for s in (-1, 1): new.rod(np.c_[s * c + .0400 * np.cos(a), .7605 + .0368 * np.sin(a), np.polyval(z, .7605 + .0368 * np.sin(a)) + .001], .0027, METAL, BACK, many(3, 8), (1,))
    shade(255)

    # ------------------------------------------------ the maker's name on the bumper, and the number plate
    old = e.box(-1, .090, .598, .640, 2.285, 2.305) & e.of(GLOSS_BLACK); skin = kept("bumper", lambda: gt.skin(fill(e.box(-1, .16, .605, .640, 2.24, 2.31) & e.of(0)), 1, 2)); e.drop |= old
    elva.lettering(e, lambda x, y: skin(x, y, .0022), .002, .6170, .185, 1, GLOSS_BLACK, 170)
    plate = e.box(-1, .157, .430, .582, 2.240, 2.290); board = kept("board", lambda: gt.skin(corners(plate & e.of(CREAM)), 1, 1)); x = np.linspace(-.112, .112, 5)[:, None]
    shade(255); new.grid(board(x, np.array([[.4860, .4875, .5235, .5250]]), np.array([[-.002, .0030, .0030, -.002]])), CREAM, BACK, (1,))
    for i, (ch, path) in enumerate(PLATE):
        l = np.array(path, float); n = min(i, 3.72); y = .4925 + l[:, 1] * .0250; px = -.094 + n * .0395 + l[:, 0] * .0270 + (l[:, 1]) * .0085
        new.rod(board(px, y, .0042), .0030, GLOSS_BLACK if n < 3 else RED_LENS, BACK, many(3, 6), (1,), flat=.5)

    # ------------------------------------------------ headlamps
    e.recolour(e.box(.55, .885, .44, .635, -2.06, -1.45) & e.of(HEADLAMP), GLOSS_BLACK, 95)
    elva.lenses(e, e.box(.61, .875, .515, .632, -1.93, -1.58), ((.8320, .5985, .0142), (.7850, .5900, .0138), (.7490, .5800, .0104), (.7195, .5715, .0096), (.6920, .5640, .0088), (.6620, .5565, .0078)))

    # ------------------------------------------------ the long lens in the blade
    lens = e.box(.555, .872, .444, .530, -2.05, -1.69) & e.of(GLOSS_BLACK); face = kept("lens", lambda: gt.skin(fill(lens), -1, 3)); e.recolour(lens, GLOSS_BLACK, 120)
    top = np.array([(.565, .4660), (.60, .4755), (.65, .4865), (.70, .4965), (.75, .5055), (.80, .5145), (.862, .5245)]); low = np.array([(.565, .4500), (.60, .4490), (.65, .4530), (.70, .4595), (.75, .4655), (.80, .4715), (.862, .4880)])
    x = np.linspace(.567, .861, many(9, 50)); hi, lo = np.interp(x, *top.T), np.interp(x, *low.T); g = np.linspace(0, 1, 6); shade(130); new.grid(face(x[:, None], lo[:, None] + (hi - lo)[:, None] * g, np.array([-.004, .0010, .0018, .0018, .0010, -.004])), GLOSS_BLACK, OUT)
    x = np.linspace(.592, .853, many(9, 50)); y = .4655 + (x - .594) * .1350; h = np.interp(x, [.592, .62, .83, .853], [.0040, .0064, .0064, .0044]); s = np.array([-1, -.75, 0, .75, 1]); shade(255); new.grid(face(x[:, None], y[:, None] + h[:, None] * s, np.array([.0020, .0062, .0070, .0062, .0020])), CREAM, OUT)
    if not lite: x = np.linspace(.61, .85, 40); shade(190); new.rod(face(x, .4810 + (x - .594) * .1350, .0022), .0011, METAL, OUT, 6)

    # ------------------------------------------------ intakes and nose badge
    e.recolour((e.box(.62, .87, .383, .482, -1.80, -1.55) | e.box(.49, .74, .178, .288, -1.97, -1.25)) & e.of(TRIM_GREY, TRIM_BLACK, CHROME, METAL, MATTE_BLACK), MATTE_BLACK, 24)
    badge = e.box(-1, .057, .494, .508, -2.17, -2.13) & e.of(GLOSS_BLACK); nose = kept("nose", lambda: gt.skin(fill(badge), -1, 2)); e.recolour(badge, GLOSS_BLACK, 120); elva.lettering(e, lambda x, y: nose(x, y, .0016), 0., .5010, .080, -1, METAL, 255); shade(255)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99)

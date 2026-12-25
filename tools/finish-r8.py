#!/usr/bin/env python3
"""Light the Audi R8's lamps like the car's and clean up its grilles, pipes and badges.

After photographs of the 2019 facelift: thin bright hooks of light inside a dark red lamp, a ribbed clear strip under it
that signals in amber, a white blade over the headlamps that turns down at the outer end, black honeycomb in every
opening and dark oval pipes. The light model takes its surfaces from the full one.

  python3 tools/finish-r8.py models/audi-r8-green-hell-lite.car models/audi-r8-green-hell.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, CARBON, TRIM_GREY, TRIM_BLACK = 28, 14, 18, 19   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("etron", os.path.join(HERE, "finish-etron-gt.py")); etron = importlib.util.module_from_spec(spec); spec.loader.exec_module(etron); gt, viper = etron.gt, etron.viper


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many, fill, kept, cover, pane, write = etron.kit(e); X, y, z = e.X, e.y, e.z

    # ------------------------------------------------ tail lamps
    foot = lambda x: np.interp(x, [.365, .82], [.6850, .6655])                              # where the red glass ends
    lamp = e.box(.355, .845, .640, .770, 1.84, 2.13); red = lamp & e.of(TAIL); top = np.interp(X, [.40, .44, .55, .70, .815], [.712, .727, .7285, .7260, .7215])
    hook = lamp & e.of(GLOSS_BLACK, MATTE_BLACK) & (X > .383) & (X < .813) & (y > foot(X) + .012) & (y < top + .014); inner = red & (X > .40) & (X < .812) & (y > foot(X) + .016) & (y < top)
    e.recolour(red, TAIL, 95); e.recolour(inner, STOP, 150); e.recolour(hook, TAIL, 255)
    glass = kept("tail", lambda: cover(lamp & (z > 1.86), 1)); under = lambda x, d: foot(x) - d
    pane(glass, [(.372, under(.372, .0020)), (.372, under(.372, .0012))], [(.832, under(.832, .0020)), (.832, under(.832, .0012))], GLOSS_BLACK, 80, BACK, .0022, (2, 3))
    n = many(12, 23); edge = np.linspace(.378, .832, n + 1)
    for i in range(n): a, b = edge[i] + .0012, edge[i + 1] - .0008; sig = a > .60; pane(glass, [(a, under(a, .0145)), (a, under(a, .0030))], [(b, under(b, .0145)), (b, under(b, .0030))], CREAM if sig else METAL, 125 if sig else 150, BACK, .0030, (2, 3))
    pane(glass, [(.374, under(.374, .0195)), (.374, under(.374, .0165))], [(.836, under(.836, .0195)), (.836, under(.836, .0165))], TAIL, 170, BACK, .0030, (2, 3))

    # ------------------------------------------------ dark pipes, and black behind every mesh
    r = np.hypot((X - .677) / .088, (y - .2735) / .064); pipe = e.box(.57, .785, .195, .355, 1.75, 2.16) & e.of(CHROME); e.recolour(pipe, METAL, 80); e.recolour(pipe & (r < .80), METAL, 28)
    for zone in (e.box(-1, .87, .47, .655, 1.15, 2.09), e.box(-1, .52, .30, .365, 2.05, 2.20), e.box(-1, .52, .86, .905, 1.55, 1.79), e.box(-1, .50, .20, .53, -2.18, -1.0) & (y < .44), e.box(.50, .90, .16, .46, -2.05, -1.10)): e.recolour(zone & e.of(TRIM_GREY, TRIM_BLACK, CHROME, MATTE_BLACK, CARBON), MATTE_BLACK, 26)
    if not lite:
        q = kept("intake", lambda: gt.skin(np.abs(fill(e.box(.51, .815, .232, .440, -2.03, -1.74) & e.of(MATTE_BLACK))) * [1, 1, -1], -1, 2)); wide = 1.6; shade(150)
        inside = lambda x, v: (x > np.interp(v, [.235, .375, .400, .440], [.524, .590, .630, .725])) & (x < np.interp(v, [.235, .400, .455], [.760, .831, .843]))
        viper.comb(new, lambda x, v: q(x * wide, v, .0045), lambda x, v: inside(np.abs(x * wide), v), .50 / wide, .85 / wide, .232, .452, .0220, .0019, GLOSS_BLACK, OUT, 4)
        shade(255)

    # ------------------------------------------------ headlamps
    head = e.box(.42, .835, .475, .615, -2.05, -1.64); blade = np.interp(X, [.44, .55, .70, .79], [.5415, .5575, .5765, .5905]); lit = head & e.of(HEADLAMP)
    drl = lit & ((y > blade - .0015) | ((X > .784) & (X < .8065) & (y > .518))); low = lit & ~drl & (y < np.interp(X, [.45, .555, .60, .82], [.542, .4965, .499, .5075])) & ((y < .4985) | (X < .55)); qx, qy = np.abs(e.Q[..., 0]), e.Q[..., 1]; lens = head & ((qx > .700) & (qx < .772) & (qy > .507) & (qy < .570)).all(1)
    e.recolour(lit & ~drl, METAL, 150); e.recolour(low, METAL, 75); e.recolour(lit & (X >= .8065) & (y < .5985), METAL, 90); e.recolour(drl, CREAM, 255)
    e.recolour(lens & e.of(GLOSS_BLACK) & (z < -1.66), HEADLAMP, 190); e.recolour(head & (X > .508) & (X < .655) & (y > .516) & (y < .56) & e.of(GLOSS_BLACK) & (np.abs(y - np.interp(X, [.53, .575, .63], [.530, .5375, .5445])) < .0065), METAL, 150)

    # ------------------------------------------------ badges
    lid = kept("lid", lambda: gt.skin(fill(e.box(.22, .36, .690, .740, 1.95, 2.20) & e.of(PAINT)), 1, 2)); e.drop |= e.box(.235, .352, .698, .730, 2.02, 2.20) & e.of(GLOSS_BLACK, RED_LENS, MATTE_BLACK) & (e.Q.mean(1)[:, 0] < 0)
    net = kept("net", lambda: float(z[e.box(.28, .37, .432, .462, -2.20, -2.12) & (e.Q.mean(1)[:, 0] > 0) & e.of(METAL, RED_LENS)].min())); e.drop |= e.box(.285, .368, .432, .462, -2.18, -2.145) & (e.Q.mean(1)[:, 0] > 0) & e.of(METAL, RED_LENS, GLOSS_BLACK)
    flat = lambda x, v, up=0.: np.stack(np.broadcast_arrays(x, v, net + .002 - np.asarray(up) + .16 * (np.abs(x) - .32)), -1); v = np.linspace(0, 1, 3)[:, None]; u = np.linspace(0, 1, 3)
    for at, s, x0, y0_, way in ((lid, 1, -.3330, .7010, BACK), (flat, -1, .3640, .4360, OUT)):
        shade(255); new.grid(at(x0 + s * (.0100 * v + .0230 * u), y0_ + .0240 * v + 0 * u, .0022), RED_LENS, way, (1,)); write("R8", at, x0 + s * .0290, y0_ + .0015, .0165, .0210, .0245, .0026, METAL, 90, way, s, .0085)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99)

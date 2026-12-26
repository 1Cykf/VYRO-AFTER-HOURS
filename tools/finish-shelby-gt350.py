#!/usr/bin/env python3
"""Finish the 1965 Shelby GT350 after photographs of the car: Guardsman Blue stripes over the car and along its sills with the G.T.350
lettering, fluted sealed-beam head lamps, dark ribbed glass in the three-bar tail lamps, a readable badge and plate, whole tyre lettering.

  python3 tools/finish-shelby-gt350.py models/shelby-gt350-lite.car models/shelby-gt350.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, LETTERS, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish, upright  # noqa: E402

BLUE, CALIPER = 12, 16


def build(e):
    shade = e.shade; right = lambda: e.c[:, 0] > 0
    # ------------------------------------------------ rear badge and plate
    old = e.box(.375, .505, .712, .748, 2.2, 2.30) & right(); e.drop |= old & e.of(GLOSS_BLACK, CHROME); skin = e.box(.30, .53, .60, .80, 2.15, 2.30) & e.of(PAINT)
    shade(215); e.ribbon([(.3860, .7295), (.4950, .7295)], .0115, CHROME, skin, BACK, .0035, sides=(1,)); shade(255); z = e.hit(np.array([.44]), np.array([.7295]), skin, True)[0]
    e.write("G.T.350", lambda x, y: (x, .7295 + y, z + .0045), .0092, .0125, .0040, .0011, MATTE_BLACK, BACK, .4405)
    cream = e.box(-1, .155, .40, .57, 2.19, 2.24) & e.of(CREAM); y = np.array([.43, .485, .54]); z = e.hit(0 * y + .13, y, cream, True); k = np.polyfit(y, z, 1); e.drop |= cream | (e.box(-1, .13, .44, .56, 2.195, 2.23) & e.of(GLOSS_BLACK))
    e.plate(.4845, np.polyval(k, .4845) - .001, k[0], 0., .1480, .0735, "SHELBY", BACK, size=(.029, .058, .014))
    # ------------------------------------------------ tail lamps
    cell = e.box(.54, .72, .665, .80, 2.23, 2.30) & e.of(TAIL); e.recolour(cell, RED_LENS, 120)
    for x in (.5738, .6315, .6895):
        for d in (-.0122, 0, .0122): e.ribbon([(x + d, .6850), (x + d, .7840)], [.0040, .0046, .0040], TAIL, cell, BACK, .0028)
    # ------------------------------------------------ head lamps: clear glass with flutes
    s = e.box(.62, .82, .60, .80, -2.09, -2.03) & e.of(HEADLAMP); q = e.Q[s & right()].reshape(-1, 3); cx, cy = (q[:, :2].min(0) + q[:, :2].max(0)) / 2; r = (np.ptp(q[:, 0]) + np.ptp(q[:, 1])) / 4 - .0005; z0 = np.percentile(q[:, 2], 98); high = z0 - q[:, 2].min() + .004
    print("   head lamp", np.round((cx, cy, r, z0, high), 4)); e.drop |= s | (e.box(.60, .84, .58, .82, -2.09, -2.045) & e.of(GLOSS_BLACK) & (np.hypot(e.X - cx, e.y - cy) < r - .002))
    n = 11 if e.lite else 23; edge = np.linspace(-1, 1, n + 1); dome = lambda u, v: np.stack([cx + r * u, cy + r * v, z0 - high * (1 - u ** 2 - v ** 2)], -1)
    for i in range(n):
        a, b = edge[i], edge[i + 1]; u = np.linspace(a, b, 3)[:, None]; w = np.sqrt(np.maximum(1 - u ** 2, 0)); v = w * np.linspace(-1, 1, 5 if e.lite else 15)[None]; shade(255 if i % 2 else 176); p = dome(u + 0 * v, v); p[1, :, 2] -= .0012; e.new.grid(p, HEADLAMP, OUT)
    shade(255); a = np.linspace(0, 2 * np.pi, 48, endpoint=False); e.new.rod(np.stack([cx + r * np.cos(a), cy + r * np.sin(a), 0 * a + z0], -1), .0030, CHROME, OUT, 5 if e.lite else 8, closed=True)
    e.recolour(e.box(-1, .27, .55, .81, -2.02, -1.84) & e.of(METAL, CHROME), GLOSS_BLACK, 90)
    # ------------------------------------------------ stripes, cut into the paint
    top = lambda: e.of(PAINT) & (e.X < .60) & (e.y > .30) & ~((e.z > 2.05) & (e.y < .60))
    for x in (.0230, .2850):
        for s in (1, -1): e.cut(top(), (s, 0, 0), x)
    e.recolour(top() & (e.X > .0230) & (e.X < .2850), BLUE, 150)
    sill = lambda: e.of(PAINT) & (e.X > .74) & (e.z > -1.12) & (e.z < 1.12) & (e.y < .50)
    for y in (.3020, .3100, .3215, .3725, .3840, .3920): e.cut(sill(), (0, 1, 0), y)
    e.cut(sill(), (0, 0, 1), -.560); y = e.y; e.recolour(sill() & (((y > .3020) & (y < .3100)) | ((y > .3840) & (y < .3920)) | ((y > .3215) & (y < .3725) & (e.z > -.560))), BLUE, 150)
    shade(150); out = lambda y: np.interp(y, [.295, .310, .325, .340, .355, .370, .385], [.7800, .7922, .8002, .8052, .8088, .8120, .8152])
    for s in (1, -1):
        for i, ch in enumerate("G.T.350"):
            z = -.7450 - s * (np.array([0, .034, .046, .080, .092, .134, .176])[i] - .104)
            for line in LETTERS[ch]:
                p = np.array([(s * (out(.3470 + (b - .5) * .0440) + .0006), .3470 + (b - .5) * .0440, z - s * a * (.030 if ch != "." else .012)) for a, b in line]); e.new.rod(p, .0038, BLUE, np.array([s, 0, 0.]), 5 if e.lite else 8, (1,), flat=.4)
    shade(255); e.recolour(e.of(CALIPER), METAL, 110); stand = e.whole.copy()
    def turn(W):
        W = upright(W, e.k, stand); s = W[:, 6] == CREAM; p = W[:, :3] / e.k; far = np.hypot(p[:, 1], p[:, 2]); t = (W[:, 6] == 6) & (p[:, 0] > 0); edge = np.arange(.20, .35, .008); wall = np.array([p[t & (np.abs(far - m) < .012), 0].max(initial=0) for m in edge])
        W[s, 0] = np.round((np.interp(far[s], edge, wall) + .0022) * e.k); return W
    e.turn = turn


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 9)

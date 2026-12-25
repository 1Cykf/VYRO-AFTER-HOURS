#!/usr/bin/env python3
"""Finish the BMW M4 GT3's lamps, whose drawings came out blotchy.

After photographs of the car: the tail lamps are near-black red glass with thin nested laser threads,
a block of brake light under them and a clear cell in the boot lid. The headlamps are dark, with two
projectors and slanted light blades, and the bumper corners hold boomerang shaped driving lamps.
The amber bar and the blades that flash follow the road car these lamps come from.
The light model is made from the full one.

  python3 tools/finish-m4-gt3.py models/bmw-m4-gt3-lite.car models/bmw-m4-gt3.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, HOLLOW = 28, 27   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)
LAMP = (TAIL, 9, RED_LENS, AMBER, CREAM, HEADLAMP, GLOSS_BLACK, METAL, 99, HOLLOW)


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b

    def bed(put, corners):
        """A flat bed just clear of everything inside the corners, facing the way they do."""
        c = np.array(corners, float); u, v = np.meshgrid(np.linspace(0, 1, 13), np.linspace(0, 1, 7)); A, B, C, D = c
        q = (A * ((1 - u) * (1 - v))[..., None] + B * (u * (1 - v))[..., None] + C * (u * v)[..., None] + D * ((1 - u) * v)[..., None]).reshape(-1, 2); z = put(q[:, 0], q[:, 1]); way = np.sign(put(q[:1, 0], q[:1, 1], 1.)[0, 2] - z[0, 2])
        m = np.c_[q - q.mean(0), np.ones(len(q))]; w = np.ones(len(q))
        for _ in range(8): k = np.linalg.lstsq(m * w[:, None], z[:, 2] * w, rcond=None)[0]; o = (z[:, 2] - m @ k) * way; w = 1 / (1 + (o / .003) ** 2)
        lift = np.percentile((z[:, 2] - m @ k) * way, 97); o = q.mean(0)
        def on(x, y, up=0.): x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); return np.stack([x, y, (x - o[0]) * k[0] + (y - o[1]) * k[1] + k[2] + way * (lift + np.asarray(up))], -1)
        return on

    def clear(put, line, up, reach=4):
        """A path that rides over the steps under it."""
        p = put(*line.T); way = np.sign(put(*line[:1].T, 1.)[0, 2] - p[0, 2]); z = p[:, 2] * way; z = np.max([np.roll(np.pad(z, reach, mode="edge"), j)[reach:-reach] for j in range(-reach, reach + 1)], 0)
        for _ in range(reach * 3): z[1:-1] = (z[:-2] + 2 * z[1:-1] + z[2:]) / 4
        p[:, 2] = (z + up) * way; return p

    def block(put, corners, tag, way, frame=.0022, up=.0016, high=.0035, ribs=0, edge=GLOSS_BLACK):
        """A lens with a bevelled face in a dark frame, with fine ribs across it."""
        put = bed(put, corners); c = np.array(corners, float); m = c.mean(0); wide = m + (c - m) * (1 + frame * 2 / np.maximum(np.ptp(c, 0), 1e-6))
        shade(120); viper.pad(new, put, wide, edge, way, .0004, .0010, 4, .06); shade(255); viper.pad(new, put, c, tag, way, up, high, 5, .16)
        if not lite:
            for u in np.linspace(.08, .92, ribs) if ribs else (): a, b = c[0] + (c[1] - c[0]) * u, c[3] + (c[2] - c[3]) * u; l = a + (b - a) * np.linspace(.12, .88, 4)[:, None]; new.rod(put(l[:, 0], l[:, 1], up + high + .0001), .0005, edge if tag != STOP else RED_LENS, way, 4)

    # ------------------------------------------------ tail lamps
    glass = e.of(*(t for t in LAMP if t != METAL)) & e.box(.262, .835, .676, .822, 1.60, 2.45); put = viper.seen(e, glass, 1)
    hull = glass & (e.y > .682); e.recolour(hull, HOLLOW, 200)
    rim = lambda pts, tag, r, up=.0012: new.rod(clear(put, viper.soft(pts, many(14, 60)), up, many(1, 4)), r, tag, BACK, many(4, 8))
    shade(255)
    outer = [(.602, .772), (.660, .7745), (.690, .780), (.712, .793), (.735, .7985), (.778, .7985), (.795, .790), (.798, .765), (.797, .730), (.789, .698)]
    middle = [(.602, .7625), (.668, .7645), (.705, .769), (.722, .780), (.738, .7905), (.765, .7905), (.7815, .782), (.7845, .760), (.783, .728), (.777, .7)]
    inner = [(.602, .7535), (.700, .7550), (.745, .7575), (.758, .765), (.7625, .778)]
    for line in (outer, middle, inner): rim(line, TAIL, .0015)
    for x0, y0, y1 in ((.300, .7655, .7710), (.318, .7585, .7625), (.338, .7515, .7535)): rim([(x0, y0), (.45, (y0 + y1) / 2), (.576, y1)], TAIL, .0014)
    for line in ([(.300, .7735), (.44, .7885), (.583, .8020)], [(.606, .8045), (.700, .8100), (.775, .8100), (.806, .802), (.8145, .775), (.8125, .735), (.803, .705), (.785, .6905)]): rim(line, RED_LENS, .0012, .0006)
    block(put, [(.606, .7455), (.768, .7475), (.768, .7365), (.606, .7345)], CREAM, BACK, ribs=16)              # indicator
    block(put, [(.660, .7275), (.768, .7295), (.768, .6965), (.690, .7005)], STOP, BACK, ribs=10)               # brakes
    block(put, [(.455, .7430), (.566, .7430), (.560, .7235), (.463, .7240)], STOP, BACK, ribs=8)                # brakes, boot lid
    block(put, [(.375, .7430), (.446, .7430), (.452, .7255), (.408, .7280)], CREAM, BACK, ribs=5, edge=METAL)   # reversing lamp

    # ------------------------------------------------ headlamps
    box = e.of(*LAMP) & e.box(.39, .92, .47, .64, -2.40, -1.85); front = viper.seen(e, box, -1); e.recolour(box & e.of(HEADLAMP, CREAM, METAL), GLOSS_BLACK, 170)
    top = [np.array([(.8590, .6085), (.8300, .6145), (.7200, .6000), (.6150, .5800)]), np.array([(.8590, .6010), (.8300, .6035), (.7200, .5910), (.6150, .5765)])]
    n = many(5, 25); a, b = (viper.along(t, n) for t in top); w = np.array([0, .18, .82, 1])[:, None, None]; p = a + (b - a) * w
    ride = np.max([clear(front, q, 0., 1)[:, 2] * -1 for q in p], 0)
    shade(255); new.grid(np.concatenate([p, -(ride + .0010 + .0030 * np.array([0, 1, 1, 0])[:, None])[..., None]], -1), CREAM, OUT)
    for x in (.8360, .6490): block(front, [(x, .5790), (x - .0300, .5760), (x - .0500, .5060), (x - .0300, .5040)], CREAM, OUT)
    turn = np.linspace(0, 2 * np.pi, many(13, 49))
    for cx, cy in ((.7130, .5335), (.5280, .5290)):
        z0 = float(np.percentile(front.z(np.concatenate([np.c_[cx + q * 1.25 * np.cos(turn), cy + q * np.sin(turn)] for q in (.012, .02, .026)])), 12))
        def bowl(profile, tag, light=255):
            r, up = np.array(profile).T; r = r[:, None]; shade(light); new.grid(np.stack(np.broadcast_arrays(cx + r * np.cos(turn) * 1.25, cy + r * np.sin(turn), z0 - up[:, None]), -1), tag, OUT)
        bowl([(.0300, .001), (.0280, .0045), (.0235, .0050)], GLOSS_BLACK, 200); bowl([(.0235, .0050), (.0222, .0062), (.0205, .0042)], CHROME)
        r = np.linspace(.0205, .0002, many(4, 10)); bowl([(q, .0042 + .0095 * np.sqrt(1 - (q / .0206) ** 2)) for q in r], HEADLAMP)
        if not lite: bowl([(.0122, .0122), (.0117, .0129), (.0111, .0127)], METAL)

    # ------------------------------------------------ boomerang driving lamps
    lens = e.of(HEADLAMP, CREAM) & e.box(.66, .915, .22, .435, -2.30, -2.0); wing = e.of(*LAMP) & e.box(.62, .92, .21, .45, -2.32, -1.95); corner = viper.seen(e, wing, -1); e.recolour(lens, GLOSS_BLACK, 130)
    def cell(x0, x1, y0, y1, lean=0.):
        c = [(x1, y1), (x0, y1), (x0 + lean, y0), (x1 + lean, y0)]; on = bed(corner, c); shade(230); viper.pad(new, on, c, CHROME, OUT, .0030, -.0022, 4, .2); m = np.mean(c, 0); shade(255)
        viper.pad(new, on, m + (np.array(c) - m) * [.62, .5], HEADLAMP, OUT, .0020, .0036, 4, .25)
    for i, x in enumerate(np.linspace(.6860, .8620, 7)):
        cell(x, x + .0225, .3985, .4170); y = np.interp(x, [.686, .74, .862], [.3660, .3590, .3420]); cell(x, x + .0225, y, .3800)
    for y in (.3080, .2620, .2390): cell(.8690 + (.308 - y) * .16, .8920 + (.308 - y) * .08, y, y + .0185)
    shade(255)
    for path in ([(.688, .3893), (.888, .3893)], [(.871, .2842), (.893, .2842)]): l = viper.along(np.array(path), many(4, 14)); new.rod(clear(corner, l, .0022, 1), .0024, HEADLAMP, OUT, many(4, 8))
    # The spill of red inside the bodywork openings was drawing, not light.
    e.recolour(e.of(TAIL, 9) & ~hull[: len(e.tag)] & (e.z > 1.5) & (e.y < .68), RED_LENS)


if __name__ == "__main__":
    for name in names: finish(name, build, 99)

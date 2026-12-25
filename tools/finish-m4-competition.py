#!/usr/bin/env python3
"""Finish the BMW M4 Competition's ends, whose lamps were lit as one lump.

After photographs of the 2024 car: dark red tail lamps with three nested laser threads that run in from
the boot lid and hook down one after another, and a clear cell in the lid. The headlamps are black, with
one projector between two slanted double blades with blue edges and a thin bright line along the bottom.
BMW says the blades are both the running lights and the indicators; which part flashes behind is an
assumption: a smoked amber bar under the threads, clear of the brake lamps.
The light model is made from the full one.

  python3 tools/finish-m4-competition.py models/bmw-m4-competition-lite.car models/bmw-m4-competition.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, HOLLOW, SMOKED, BLUE = 28, 27, 26, 12   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)
LAMP = (TAIL, 9, RED_LENS, AMBER, CREAM, HEADLAMP, HOLLOW, SMOKED)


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

    def block(put, corners, tag, way, frame=.0022, up=.0016, high=.0035, ribs=0, edge=GLOSS_BLACK, light=255):
        """A lens with a bevelled face in a dark frame, with fine ribs across it."""
        put = bed(put, corners); c = np.array(corners, float); m = c.mean(0); wide = m + (c - m) * (1 + frame * 2 / np.maximum(np.ptp(c, 0), 1e-6))
        shade(120); viper.pad(new, put, wide, edge, way, .0004, .0010, 4, .06); shade(light); viper.pad(new, put, c, tag, way, up, high, 5, .16)
        if not lite:
            for u in np.linspace(.08, .92, ribs) if ribs else (): a, b = c[0] + (c[1] - c[0]) * u, c[3] + (c[2] - c[3]) * u; l = a + (b - a) * np.linspace(.12, .88, 4)[:, None]; new.rod(put(l[:, 0], l[:, 1], up + high + .0001), .0005, edge if tag != STOP else RED_LENS, way, 4)

    # ------------------------------------------------ tail lamps
    glass = e.of(*LAMP) & e.box(.255, .85, .772, .925, 1.75, 2.45); put = viper.seen(e, glass & e.of(SMOKED), 1)
    e.recolour(glass, HOLLOW, 175)
    rim = lambda pts, tag, r, up=.0012, soft=True: new.rod(clear(put, viper.soft(pts, many(14, 60)) if soft else viper.along(np.array(pts, float), many(6, 24)), up, many(1, 4)), r, tag, BACK, many(4, 8))
    shade(255)
    for line in ([(.6085, .8745), (.690, .8800), (.716, .8960), (.733, .9015), (.790, .9015), (.8065, .8920), (.8120, .8600), (.8105, .8180), (.8010, .8020)],
                 [(.6065, .8655), (.726, .8720), (.7470, .8915), (.7600, .8945), (.7860, .8935), (.7950, .8700), (.7965, .8230), (.7890, .7990)],
                 [(.6045, .8565), (.752, .8610), (.7660, .8700), (.7710, .8850), (.7780, .8850), (.7800, .8600), (.7820, .8250), (.7750, .7965)]): rim(line, TAIL, .0016)
    for x0, y0, y1 in ((.306, .8650, .8738), (.322, .8590, .8648), (.340, .8530, .8558)): rim([(x0, y0), (.592, y1)], TAIL, .0015, soft=False)
    for line in ([(.292, .8735), (.44, .8890), (.596, .9030)], [(.612, .9065), (.700, .9110), (.785, .9110), (.812, .9020), (.8225, .8750), (.8210, .8350), (.8120, .8000), (.795, .7855), (.700, .7920), (.640, .8110)]): rim(line, RED_LENS, .0012, .0006)
    block(put, [(.6200, .8420), (.7620, .8440), (.7620, .8310), (.6200, .8290)], CREAM, BACK, ribs=16, light=60)   # indicator, smoked until it flashes
    block(put, [(.6620, .8180), (.7620, .8195), (.7620, .7930), (.7000, .7970)], STOP, BACK, ribs=10)              # brakes
    block(put, [(.3750, .8440), (.4400, .8440), (.4460, .8290), (.3950, .8300)], STOP, BACK, ribs=6)               # brakes, boot lid
    block(put, [(.4590, .8440), (.5480, .8440), (.5430, .8280), (.4640, .8285)], CREAM, BACK, ribs=8, edge=METAL)  # reversing lamp

    # ------------------------------------------------ headlamps
    lamp = e.box(.40, .90, .585, .75, -2.36, -1.75); inner = lamp & e.of(HEADLAMP, CREAM, METAL, CHROME, BLUE, MATTE_BLACK, GLOSS_BLACK, AMBER)
    eye = lamp & e.box(.645, .735, .615, .682, -2.36, -1.75) & e.of(HEADLAMP, CHROME, METAL); front = viper.seen(e, inner, -1)
    e.recolour(inner & ~eye & e.of(HEADLAMP, CREAM, METAL, CHROME, BLUE, AMBER), GLOSS_BLACK, 150)
    for c in ([(.8160, .7080), (.7865, .7020), (.7690, .6290), (.7870, .6320)], [(.7790, .7000), (.7590, .6965), (.7450, .6270), (.7610, .6285)],
              [(.6240, .6750), (.5945, .6690), (.5825, .6130), (.6005, .6145)], [(.5870, .6670), (.5670, .6635), (.5575, .6115), (.5745, .6125)]): block(front, c, CREAM, OUT)
    for x, y, dx, dy in ((.8200, .7100, -.0290, -.0770), (.6280, .6770, -.0235, -.0610)):   # the blue edge that hooks over the top
        on = bed(front, [(x, y), (x - .05, y), (x - .05, y + dy), (x, y + dy)]); l = viper.along(np.array([(x + .0120, y + .0080), (x, y), (x + dx, y + dy)]), many(5, 20)); shade(255); new.rod(on(l[:, 0], l[:, 1], .0018), .0013, BLUE, OUT, many(4, 8))
    rim8 = np.array([(.7265, .6520), (.7190, .6715), (.6560, .6715), (.6475, .6520), (.6560, .6275), (.7180, .6275), (.7265, .6520)]); shade(255); new.rod(clear(front, viper.along(rim8, many(13, 49)), .0006, 1), .0026, CHROME, OUT, many(4, 8))
    line = viper.soft([(.8640, .6950), (.8480, .6600), (.8150, .6330), (.7600, .6165), (.6600, .6065), (.5400, .5990), (.4800, .6000), (.4350, .6220)], many(16, 70))
    shade(255); new.rod(clear(front, line, .0010, many(1, 3)), .0014, CHROME, OUT, many(4, 8))

    # ------------------------------------------------ black trim: gloss, as on the car
    e.recolour(e.of(MATTE_BLACK) & (e.box(.0, .37, .21, .70, -2.7, -2.0) | e.box(.0, .96, .10, .48, 1.6, 2.6) | e.box(.0, .96, .10, .24, -2.7, -1.4)), GLOSS_BLACK, 235)


if __name__ == "__main__":
    for name in names: finish(name, build, 99)

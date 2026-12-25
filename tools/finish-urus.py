#!/usr/bin/env python3
"""Rebuild the Lamborghini Urus SE's lamps and dress its nose and tail like the car's.

After photographs of the 2024 car: a thin red Y behind smoked glass whose thick body only the brakes light, a clear
outer tip that flashes amber, clean lenses above the front line of light, amber side markers, dark radiators and
silencers, and the show car's black URUS SE plate. The light model takes its surfaces from the full one.

  python3 tools/finish-urus.py models/lamborghini-urus-se-lite.car models/lamborghini-urus-se.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, AMBER, TRIM = 28, 13, 19   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("etron", os.path.join(HERE, "finish-etron-gt.py")); etron = importlib.util.module_from_spec(spec); spec.loader.exec_module(etron); gt = etron.gt
etron.LETTERS.update({"U": [[(0, 1), (0, 0), (1, 0), (1, 1)]]})


def build(e):
    many, fill, kept, cover, pane, write = etron.kit(e); X, y, z = e.X, e.y, e.z
    if e.lite:   # the full model's own new pieces, which are made again here with fewer facets
        e.drop |= e.box(.36, .87, 1.0, 1.13, 1.95, 2.42) & e.of(TAIL, CREAM) | e.box(.52, .845, .83, .90, -2.30, -1.95) & e.of(HEADLAMP) | e.box(-1, .15, .55, .61, 2.48, 2.53) & e.of(CHROME)

    # ------------------------------------------------ tail lamps
    red = e.box(.365, .870, 1.0, 1.125, 1.95, 2.42) & e.of(TAIL); thin = red & (y > np.interp(X, [.39, .66, .77], [1.1085, 1.1060, 1.1020])) & (X < .772); hook = red & (X > .828) & (y > 1.056); body = red & ~thin & ~hook
    glass = kept("body", lambda: cover(body, 1, 4)); tip = kept("tip", lambda: gt.skin(fill(e.box(.80, .87, 1.02, 1.105, 1.95, 2.2) & e.of(TRIM)), 1, 1))
    e.recolour(body, STOP, 105); e.recolour(thin, RED_LENS, 70); e.drop |= hook

    def line(path, half, tag, tone, lift):
        run = np.array(path, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(run, axis=0).T))]; t = np.unique(np.r_[np.linspace(0, d[-1], many(8, 30)), d]); p = np.stack([np.interp(t, d, run[:, i]) for i in (0, 1)], -1)
        g = np.gradient(p, axis=0); m = np.stack([-g[:, 1], g[:, 0]], -1) / np.hypot(*g.T)[:, None]; u = np.array([-1, -.7, .7, 1]); at = p[:, None] + m[:, None] * u[:, None] * half
        e.shade(tone); e.new.grid(glass(at[..., 0], at[..., 1], lift - .0025 * (np.abs(u) == 1)), tag, BACK); e.shade(255)
    line([(.396, 1.0920), (.500, 1.0905), (.650, 1.0880)], .0036, TAIL, 255, .0065); line([(.668, 1.0868), (.764, 1.0830), (.782, 1.0775), (.8245, 1.0190)], .0042, TAIL, 255, .0065); line([(.779, 1.0850), (.787, 1.0930), (.7955, 1.1085)], .0036, TAIL, 255, .0065)
    for a, b in ((.02, .47), (.53, .98)):
        lo, hi = np.array([(.8385, 1.0330), (.8145, 1.0760), (.8200, 1.0980)]), np.array([(.8480, 1.0540), (.8325, 1.0760), (.8265, 1.0940)]); pane(tip, lo + (hi - lo) * a, lo + (hi - lo) * b, CREAM, 120, BACK, .0110, (4, 6))
    e.recolour(e.box(.56, .90, .55, .61, 2.10, 2.42) & e.of(TAIL), RED_LENS, 225); e.recolour(e.box(-1, .18, .655, .670, 2.45, 2.55) & e.of(TAIL), METAL, 120)

    # ------------------------------------------------ script, number plate and silencers
    script = e.box(-1, .20, 1.010, 1.060, 2.41, 2.452) & e.of(METAL); e.recolour(script, CHROME, 250)
    if not e.lite: i = e.T[script]; v = e.V[i.ravel()].copy(); v[:, 2] += np.round(.005 * e.k).astype(v.dtype); e.T = e.T.copy(); e.T[script] = len(e.V) + np.arange(i.size).reshape(-1, 3); e.V = np.concatenate([e.V, v])   # clear of the honeycomb
    e.recolour(e.box(-1, .155, .500, .656, 2.47, 2.52) & e.of(CREAM, RED_LENS), GLOSS_BLACK, 45); plate = kept("plate", lambda: gt.skin(fill(e.box(-1, .150, .510, .650, 2.47, 2.52) & e.of(GLOSS_BLACK)), 1, 2))
    signed = lambda x, y, up=0.: (lambda p: np.concatenate([np.broadcast_to(np.asarray(x, float)[..., None], p[..., :1].shape), p[..., 1:]], -1))(plate(np.abs(x), y, up))
    write("URUS", signed, -.1240, .5640, .0255, .0270, .0375, .0034, CHROME, 245, BACK); write("SE", signed, .0290, .5640, .0330, .0330, .0440, .0040, CHROME, 245, BACK, 1, .0110)
    e.recolour(e.box(-1, .640, .15, .45, 1.85, 2.30) & e.of(CHROME) | e.box(.62, .88, .20, .275, 1.85, 2.20) & e.of(CHROME), METAL, 45)

    # ------------------------------------------------ headlamps, side markers, radiators
    lamp = e.box(.45, .90, .80, .94, -2.40, -1.85) & e.of(HEADLAMP); inner = lamp & (y > np.interp(X, [.50, .70, .85], [.8285, .8385, .8530])) & (X < .8435) & (y < .9025); knob = lamp & e.box(.862, .876, .888, .898, -2.4, -1.85)
    for k, (a, b, c, d) in enumerate(((.7300, .8420, .8550, .8990), (.5840, .7000, .8380, .8790), (.5250, .5600, .8290, .8530))):
        part = inner & (X > a) & (X < b); at = kept("lens%d" % k, lambda: gt.skin(fill(part), -1, 1))
        for lo, hi in {0: ((.7415, .7820), (.7920, .8330)), 1: ((.5930, .6390), (.6490, .6900)), 2: ((.5310, .5545),)}[k]:
            f = lambda x, i: (np.interp(x, [.731, .836], [(.8605, .8650), (.8815, .8915)][i]) if k == 0 else np.interp(x, [.587, .694], [(.8430, .8480), (.8605, .8735)][i]) if k == 1 else (.8345, .8485)[i])
            pane(at, [(hi, f(hi, 0)), (hi, f(hi, 1))], [(lo, f(lo, 0)), (lo, f(lo, 1))], HEADLAMP, 255, OUT, .0130, (5, 5))
    e.recolour(inner | knob, GLOSS_BLACK, 70); e.recolour(lamp & ~inner & ~knob, CREAM, 255)
    e.recolour(e.box(.93, .99, .43, .64, -2.0, -1.85) & e.of(HEADLAMP), AMBER, 225); e.recolour(e.box(-1, .88, .28, .79, -2.30, -2.0) & e.of(CHROME), GLOSS_BLACK, 75)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" in n): finish(path, build, 99, inside=(.68, .50, 1.45, -.90, 1.30))

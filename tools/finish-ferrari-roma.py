#!/usr/bin/env python3
"""Finish the Ferrari Roma's lamps and badges.

After photographs of the car: a crisp light bar right across each head lamp, over clean projectors; smoked twin tail lamps
that each light as one thin line, with an indicator line beneath it in the outer lamp; chrome horses on the grille and the
tail, the Ferrari script under the rear window, a high brake light and a tidy plate. The source left the spokes of all four wheels
in the body, where they stood still: one set moves into the wheel, square to its axle, and turns with it. The light model is made from the full one.

  python3 tools/finish-ferrari-roma.py models/ferrari-roma-lite.car models/ferrari-roma.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, OUT, RED_LENS, TAIL, coarse, finish  # noqa: E402
from cabin_parts import spline  # noqa: E402

spec = importlib.util.spec_from_file_location("daytona", os.path.join(HERE, "finish-daytona.py")); daytona = importlib.util.module_from_spec(spec); spec.loader.exec_module(daytona)
AXLES, TRACK = ((-1.2982, .3379), (1.3718, .3524)), .8252   # where the axles are, their wheels' radii, and half the track, from the model's head
STOP = 28   # a red lens that only the brakes light


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    def ray(x, y, sel, far):
        """Outermost surface of chosen triangles, looking along the car at (x, y)."""
        q = e.Q[sel]; A, B, C = q[:, 0], q[:, 1], q[:, 2]; d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); ok = np.abs(d) > 1e-9; A, B, C, d = A[ok], B[ok], C[ok], d[ok]; out = []
        for s, t in zip(np.ravel(x), np.ravel(y)):
            u = ((s - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (t - A[:, 1])) / d; v = ((B[:, 0] - A[:, 0]) * (t - A[:, 1]) - (s - A[:, 0]) * (B[:, 1] - A[:, 1])) / d; k = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
            z = A[k, 2] + u[k] * (B[k, 2] - A[k, 2]) + v[k] * (C[k, 2] - A[k, 2]); out.append((z.max() if far else z.min()) if k.any() else np.nan)
        return np.array(out).reshape(np.shape(x))

    # ------------------------------------------------ head lamps: light bar and projectors
    front = e.box(.50, .95, .48, .70, -2.10, -1.60); e.drop |= front & e.of(HEADLAMP, CREAM)
    shade(255); line = spline([(.6240, .5700, -2.0700), (.6440, .5745, -2.0520), (.6780, .5805, -2.0280), (.7130, .5865, -1.9980), (.7470, .5925, -1.9640), (.7820, .5985, -1.9310), (.8160, .6050, -1.8860), (.8510, .6120, -1.8120), (.8720, .6170, -1.7560), (.8900, .6225, -1.7000)], many(3, 9))
    t = np.gradient(line[:, :2], axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; n = np.stack([-t[:, 1], t[:, 0]], 1); f = np.linspace(0, 1, len(line)); half = .0062 * np.minimum(1, np.minimum(.35 + f * 12, .25 + (1 - f) * 5))
    new.grid(np.stack([np.c_[line[:, :2] + n * (a * half)[:, None], line[:, 2] - .0050 - .0025 * (1 - a * a)] for a in np.linspace(-1, 1, many(3, 7))]), CREAM, OUT)   # the white light bar that the indicator takes over
    shade(120)
    for s in (-1, 1): new.rod(np.c_[line[:, :2] + n * (s * (half + .0010))[:, None], line[:, 2] - .0045], .0011, CHROME, OUT, many(4, 7))
    a = np.linspace(0, 2 * np.pi, many(17, 65)); c, s = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .55, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .55; g = np.linspace(.004, 1, many(3, 11))[:, None]
    for x, y, z, slope, w, h in ((.5890, .5360, -2.0400, .90, .0150, .0150), (.6560, .5500, -1.9840, .10, .0150, .0130), (.6940, .5520, -1.9790, .22, .0150, .0130), (.7310, .5540, -1.9680, .42, .0140, .0130), (.7280, .6410, -1.8860, .02, .0150, .0120), (.7640, .6420, -1.8840, .10, .0150, .0120)):
        X, Y = x + w * g * c, y + h * g * s; shade(255); new.grid(np.stack([X, Y, z + (X - x) * slope - .0080 * (1 - g ** 2)], -1), HEADLAMP, OUT); shade(200); new.rod(np.stack([x + (w + .0014) * c[:-1], y + (h + .0014) * s[:-1], z + (w + .0014) * c[:-1] * slope], -1), .0013, CHROME, OUT, many(5, 9), closed=True)
        back = np.stack([np.stack([x + (w + .0090) * q * c, y + (h + .0070) * q * s, z + .0030 + (w + .0090) * q * c * slope], -1) for q in (.01, 1)]); shade(70); new.grid(back, GLOSS_BLACK, OUT)

    # ------------------------------------------------ tail lamps: smoked, one red line each, an indicator line in the outer pair
    lamps = e.box(.46, .86, .72, .85, 1.80, 2.25) & e.of(TAIL, RED_LENS); lens = lamps.copy(); high = lamps & (e.y > .812); e.recolour(high, RED_LENS, 120); e.recolour(lamps & ~high, GLOSS_BLACK, 60)
    def strip(x0, x1, y0, y1, tag, lift, nx):
        x, y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, many(2, 4))); z = ray(x[0], 0 * x[0] + .8000, lens, True); z2 = ray(x[0], 0 * x[0] + .8160, lens, True); ok = ~(np.isnan(z) | np.isnan(z2)); z, z2 = (np.interp(x[0], x[0][ok], w[ok]) for w in (z, z2)); g = (y - .800) / .016; new.grid(np.stack([x, y, z + (z2 - z) * g + lift], -1), tag, BACK)
    for x0, x1 in ((.4860, .6420), (.6760, .8340)):
        shade(255); strip(x0, x1, .8060, .8190, TAIL, .0062, many(6, 26)); shade(30); strip(x0, x1, .8190, .8205, GLOSS_BLACK, .0066, many(6, 26))
    shade(105); strip(.6780, .8330, .7760, .8020, AMBER, .0040, many(6, 26)); shade(255)
    e.recolour(e.box(.50, .75, .39, .44, 2.0, 2.25) & e.of(TAIL), RED_LENS, 225); e.recolour(e.box(-1, .24, .60, .64, 2.2, 2.35) & e.of(TAIL), GLOSS_BLACK, 60); e.recolour(e.box(-1, .06, .36, .40, 2.28, 2.35) & e.of(TAIL), RED_LENS, 180)
    x = np.linspace(-.1500, .1500, many(5, 21)); y = np.array([1.1420, 1.1520])[:, None]; glass = e.box(-1, .3, 1.10, 1.17, 1.15, 1.45); z = np.array([ray(x, 0 * x + q, glass, True) for q in y[:, 0]]); shade(255); new.grid(np.stack([np.tile(x, (2, 1)), np.tile(y, len(x)), z + .0030], -1), STOP, BACK, (1,))

    # ------------------------------------------------ horses, script and plate
    for way, y0, y1, z0, z1, cy, tall in ((OUT, .409, .484, -2.317, -2.280, .4470, .0800), (BACK, .698, .767, 2.275, 2.320, .7330, .0760)):
        s = e.box(-1, .030, y0, y1, z0, z1) & e.of(GLOSS_BLACK); k = daytona.plane(e.Q[s].reshape(-1, 3), way[2]); e.drop |= s; print("   horse", int(s.sum()), k.round(3)); daytona.horse(e, 0., cy, tall, lambda x, y: k[0] * x + k[1] * y + k[2], way, CHROME, 255)
    old = e.box(-1, .106, .894, .9135, 2.026, 2.060) & e.of(GLOSS_BLACK); panel = e.box(-1, .20, .85, .96, 1.85, 2.20) & ~old & e.of(1, GLOSS_BLACK, 3, 0); e.drop |= old; print("   old script", int(old.sum()))
    yy = np.linspace(.885, .925, 9); zz = ray(0 * yy + .001, yy, panel, True); ok = ~np.isnan(zz); k = np.polyfit(yy[ok], zz[ok], 1); print("   script panel", k.round(3)); at = lambda x, y: (x, .9040 + y, k[0] * (.9040 + y) + k[1] - .15 * x * x + .0060)
    shade(255); e.write("FERRARI", at, .0140, .0150, .0085, .0013, CHROME, BACK); new.rod(np.array([at(q, .0098) for q in np.linspace(-.0740, .0560, 9)]), .0012, CHROME, BACK, many(5, 8), (1,))
    e.drop |= e.box(-1, .16, .455, .606, 2.255, 2.325) & e.of(CREAM, GLOSS_BLACK, 3); e.plate(.5300, -.3486 * .5300 + 2.4782 + .0020, -.3486, .0143, .1520, .0700, "ROMA", BACK, size=(.034, .062, .018))

    # ------------------------------------------------ the spokes leave the body and turn with the wheel
    for z, r in AXLES:
        s = ((np.hypot(e.Q[..., 1] - r, e.Q[..., 2] - z) < .300) & (np.abs(e.Q[..., 0]) > .875)).all(1) & e.of(GLOSS_BLACK, CHROME); e.drop |= s; print("   spokes out of the body", int(s.sum()))
        if z < 0: T = e.T[s & (e.Q[..., 0] > 0).all(1)]; axle = np.array([TRACK, r, z]); size = r / AXLES[1][1]
    used, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3); V = e.V[used].copy(); p = V[:, :3] / e.k; _, same = np.unique(V[:, :3], axis=0, return_inverse=True); same = same.ravel(); piece = np.arange(same.max() + 1)
    for _ in range(400):
        low = piece[same[T]].min(1); new_ = piece.copy(); [np.minimum.at(new_, same[T[:, i]], low) for i in range(3)]
        if (new_ == piece).all(): break
        piece = new_
    kind = piece[same[T[:, 0]]]; T = T[kind == np.bincount(kind).argmax()]; used, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3); V = V[used]; p = p[used]
    far = np.hypot(*(p[:, 1:] - axle[1:]).T); lip = p[far > far.max() - .010]; face = np.linalg.lstsq(np.c_[lip[:, 1:], np.ones(len(lip))], lip[:, 0], rcond=None)[0]; ring = np.linalg.lstsq(np.c_[2 * lip[:, 1:], np.ones(len(lip))], (lip[:, 1:] ** 2).sum(1), rcond=None)[0][:2]
    n = np.array([1, -face[0], -face[1]]); n /= np.linalg.norm(n); v = np.cross(n, [1, 0, 0]); K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); R = np.eye(3) + K + K @ K / (1 + n[0]); print("   spokes", len(T), "lean", np.degrees(np.arccos(n[0])).round(2), "off centre", (ring - axle[1:]).round(4))
    V[:, :3] = np.round((p - [axle[0], *ring]) @ R.T * [1, 1 / size, 1 / size] * e.k); V[:, 3:6] = np.round(np.clip(V[:, 3:6] @ R.T, -32767, 32767))
    if lite: V, T = coarse(V, T, e.k); used, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3); V = V[used]
    e.wheel = V, T


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

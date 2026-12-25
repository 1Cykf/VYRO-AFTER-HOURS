#!/usr/bin/env python3
"""Rebuild the Ferrari Daytona SP3's lamps, which were wide panels that glowed all the time.

After photographs of the car: at the back a strip of black glass under the tail that lights as one thin
red line, with the brake lamps and indicators dark in it until they are used; at the front blackened
lamps under a painted lid, and one slim white strip along the foot of the black lip. Ferrari does not say
which part flashes: the outer cells behind and the front strip are an assumption. The nose has a real
honeycomb, the horses and the pipes are metal, and the plate is the black one of the show car.
The light model is made from the full one.

  python3 tools/finish-daytona.py models/ferrari-daytona-sp3-lite.car models/ferrari-daytona-sp3.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, median_filter

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, TRIM_GREY = 28, 18   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)


def comb(new, put, inside, x0, x1, y0, y1, pitch, r, tag, way, sides=4):
    """Honeycomb wires wherever inside(x, y) holds, right across the car."""
    a = np.linspace(0, 2 * np.pi, 6, endpoint=False) + np.pi / 6
    for row, y in enumerate(np.arange(y0, y1 + pitch, pitch * .866)):
        for x in np.arange(x0 + (row % 2) * pitch / 2, x1 + pitch, pitch):
            l = np.c_[x + pitch / np.sqrt(3) * np.cos(a), y + pitch / np.sqrt(3) * np.sin(a)]
            if inside(l[:, 0], l[:, 1]).all(): new.rod(put(l[:, 0], l[:, 1]), r, tag, way, sides, (1,), closed=True)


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
    strip = e.box(-1, .93, .780, .838, 1.90, 2.30) & e.of(TAIL, GLOSS_BLACK); put = viper.seen(e, strip, 1)
    e.recolour(e.box(-1, .95, .750, .838, 1.65, 2.30) & e.of(TAIL), GLOSS_BLACK, 200)
    e.recolour(e.of(TAIL) & (e.z > 1.9) & (e.y < .45), RED_LENS, 190)                       # reflectors
    e.recolour(e.of(TAIL) & (e.z < 1.9) & (e.y > .84), STOP, 220)                                        # the high brake lamp on the engine lid
    shade(255)
    l = np.c_[np.linspace(0, .502, many(4, 14)), np.full(many(4, 14), .8215)]; new.rod(clear(put, l, .0012, many(1, 2)), .0024, TAIL, BACK, many(4, 8))
    l = viper.soft([(.534, .8205), (.62, .8190), (.70, .8165), (.78, .8125), (.84, .8070), (.876, .8005)], many(9, 44)); new.rod(clear(put, l, .0012, many(1, 3)), .0024, TAIL, BACK, many(4, 8))
    hi = lambda x: np.interp(x, [.53, .60, .70, .80, .86, .90], [.8105, .8085, .8040, .7980, .7920, .7850]); lo = lambda x: np.interp(x, [.53, .60, .70, .80, .86, .90], [.8010, .7985, .7935, .7880, .7830, .7795])
    for tag, cuts, light in ((STOP, np.linspace(.538, .702, 6), 255), (CREAM, np.linspace(.712, .872, 6), 55)):
        for a, b in zip(cuts[:-1] + .0016, cuts[1:] - .0016): block(put, [(a, hi(a)), (b, hi(b)), (b, lo(b)), (a, lo(a))], tag, BACK, frame=.0008, high=.0028, light=light)

    # ------------------------------------------------ headlamps
    lamp = e.box(.70, .93, .52, .60, -1.95, -1.55); face = viper.seen(e, lamp & e.of(HEADLAMP, GLOSS_BLACK, MATTE_BLACK), -1)
    e.recolour(lamp & e.of(HEADLAMP) & (e.X > .77), GLOSS_BLACK, 170); e.recolour(lamp & e.of(HEADLAMP), HEADLAMP, 60)
    for a, b in ((.866, .890), (.837, .861), (.808, .832)):
        block(face, [(a, .5605), (b, .5615), (b, .5440), (a, .5430)], HEADLAMP, OUT, frame=.0016, high=.0030, edge=METAL, light=60)

    # ------------------------------------------------ the strip along the lip
    band = e.box(.50, .92, .39, .49, -2.30, -1.75) & e.of(HEADLAMP); foot = viper.seen(e, band, -1); e.recolour(band, GLOSS_BLACK, 215)
    l = viper.soft([(.549, .4120), (.60, .4140), (.70, .4215), (.75, .4285), (.80, .4375), (.84, .4490), (.879, .4650)], many(12, 60))
    thin = np.interp(l[:, 0], [.549, .60, .879], [.0022, .0042, .0046])
    def lay(s, up):                                                                       # follow the panel by a smooth curve: its edge is ragged
        z = foot(l[:, 0], l[:, 1] + s * .4 * thin)[:, 2]; ok = z < -1.7; fit = np.polyfit(l[ok, 0] - .7, z[ok], 5); off = z[ok] - np.polyval(fit, l[ok, 0] - .7)
        return np.c_[l[:, 0], l[:, 1] + s * thin, np.polyval(fit, l[:, 0] - .7) - max(0, -np.percentile(off, 4)) - up]
    rows = [lay(s, u) for s, u in ((1, .0014), (.7, .0032), (-.7, .0032), (-1, .0014))]
    shade(255); new.grid(np.stack(rows), CREAM, OUT)

    # ------------------------------------------------ honeycomb in the nose
    edge = np.array([(0, .388), (.54, .386), (.565, .375), (.622, .237), (.600, .207), (.45, .182), (0, .177)])
    def within(x, y, line=edge):
        x, y = np.abs(np.asarray(x)), np.asarray(y); a, b = line, np.roll(line, -1, 0); hit = np.zeros(x.shape, bool)
        for (x0, y0), (x1, y1) in zip(a, b):
            if y0 != y1: hit ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
        return hit
    mesh = e.of(MATTE_BLACK, TRIM_GREY, 14) & (e.z < -1.6) & within(e.X, e.y); horse = (e.X < .036) & (e.y > .255) & (e.y < .35)
    if not lite:
        gx, gy = np.linspace(-.64, .64, 97), np.linspace(.168, .396, 25); X, Y = np.meshgrid(gx, gy, indexing="ij")   # the old mesh is full of holes: lay a smooth skin over it
        Z = viper.seen(e, mesh & ~horse, -1).z(np.stack([X, Y], -1)); ok = (Z < -1.6) & within(X, Y); near = distance_transform_edt(~ok, return_distances=False, return_indices=True)
        Z = gaussian_filter(median_filter(Z[tuple(near)], 7, mode="nearest"), 1.6, mode="nearest"); skin = RegularGridInterpolator((gx, gy), Z, bounds_error=False, fill_value=None)
        net = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, skin(np.stack([np.asarray(x, float), np.asarray(y, float)], -1)) - up), -1)
        wide = edge * 1.; wide[:, 0] *= 1.02; wide[:, 1] = .28 + (wide[:, 1] - .28) * 1.05
        fits = lambda x, y: within(x, y, wide) & ~((np.abs(x) < .033) & (y > .263) & (y < .345))
        shade(215); comb(new, lambda x, y: net(x, y, .015), fits, -.62, .62, .175, .39, .0200, .0011, METAL, OUT, 4)
    e.recolour(mesh & ~horse, MATTE_BLACK, 70)
    e.recolour(e.of(GLOSS_BLACK) & horse & (e.z < -2.18), METAL, 190)

    e.recolour(e.of(TRIM_GREY) & (e.box(-1, .27, .49, .61, 1.9, 2.4) | e.box(.82, .93, .16, .47, -2.3, -1.2) | e.box(-1, .66, .15, .392, -2.4, -1.5)), MATTE_BLACK, 90)   # speckles in the dark vents

    # ------------------------------------------------ horse, pipes and plate behind
    e.recolour(e.of(GLOSS_BLACK) & e.box(-1, .034, .695, .792, 2.232, 2.30), CHROME, 255)
    e.recolour(e.of(GLOSS_BLACK) & e.box(.028, .228, .505, .622, 2.24, 2.36), METAL, 130)
    s = e.box(-1, .155, .31, .47, 1.9, 2.5) & e.of(CREAM)
    q = e.Q[s].reshape(-1, 3); m = np.linalg.lstsq(np.c_[q[:, 1] - .39, np.ones(len(q))], q[:, 2], rcond=None)[0]
    e.drop |= e.box(-1, .152, .314, .468, q[:, 2].min() - .004, q[:, 2].max() + .006) & ~e.of(14)
    shade(255); e.plate(.39, m[1], m[0], 0., .150, .074, "DAYTONA SP3", BACK, tag=GLOSS_BLACK, ink=CREAM, frame=METAL, size=(.0155, .026, .0068)); shade(255)


if __name__ == "__main__":
    for name in names: finish(name, build, 99)

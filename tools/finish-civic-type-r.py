#!/usr/bin/env python3
"""Finish the Honda Civic Type R's ends and wheels.

After photographs of the FL5: a honeycomb grille with the red R on it, clear square LED lenses in the head lamps, a thin lit
line round dark red tail lamps, clean Civic and Type R badges, a proper plate, and black wheels that stand square on their
axles. The light model is made from the full one.

  python3 tools/finish-civic-type-r.py models/honda-civic-type-r-lite.car models/honda-civic-type-r.car
"""
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
from car_ends import BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, PAINT, RED_LENS, TAIL, finish, upright
from cabin_parts import spline


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; X = e.c[:, 0]
    def ray(x, y, sel, far):
        """Outermost surface of chosen triangles, looking along the car at (x, y)."""
        q = e.Q[sel]; A, B, C = q[:, 0], q[:, 1], q[:, 2]; d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); ok = np.abs(d) > 1e-10; A, B, C, d = A[ok], B[ok], C[ok], d[ok]; out = []
        for s, t in zip(np.ravel(x), np.ravel(y)):
            u = ((s - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (t - A[:, 1])) / d; v = ((B[:, 0] - A[:, 0]) * (t - A[:, 1]) - (s - A[:, 0]) * (B[:, 1] - A[:, 1])) / d; k = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
            z = A[k, 2] + u[k] * (B[k, 2] - A[k, 2]) + v[k] * (C[k, 2] - A[k, 2]); out.append((z.max() if far else z.min()) if k.any() else np.nan)
        return np.array(out).reshape(np.shape(x))

    # ------------------------------------------------ grille: honeycomb over a dark panel, the red R without its white label
    panel = e.box(-1, .42, .545, .70, -2.262, -2.10) & e.of(MATTE_BLACK, CHROME, RED_LENS, GLOSS_BLACK) & (np.abs(X) > .058); label = panel & e.of(CHROME, GLOSS_BLACK) & (X > -.352) & (X < -.20) & (e.y < .60); red = panel & e.of(RED_LENS); base = panel & e.of(MATTE_BLACK, RED_LENS)
    print("   grille", int(panel.sum()), "label", int(label.sum()), "R", int(red.sum())); q = e.Q[red].reshape(-1, 3); rx0, rx1, ry0, ry1 = q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max(); e.recolour(label, MATTE_BLACK, 70); e.recolour(panel & e.of(MATTE_BLACK), GLOSS_BLACK, 45)
    gx, gy = np.linspace(-.42, .42, 43), np.linspace(.546, .700, 12); gz = np.array([ray(gx, 0 * gx + y, base, False) for y in gy]); yy, xx = np.meshgrid(gy, gx, indexing="ij"); ok = ~np.isnan(gz) & (np.abs(xx) < .345) & (yy < .668)
    A = lambda x, y: np.stack([1 + 0 * x, x * x, x ** 4, y, y * y], -1); k = np.linalg.lstsq(A(xx[ok], yy[ok]), gz[ok], rcond=None)[0]; print("   grille curve fits to", np.abs(A(xx[ok], yy[ok]) @ k - gz[ok]).max().round(4))
    at = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, A(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))) @ k - np.asarray(up)), -1); half = np.interp
    inside = lambda x, y: (np.abs(x) < half(y, [.556, .575, .60, .66], [.300, .345, .345, .330])) & ~((np.abs(x) < .060) & (y > .562)) & ~((x > rx0 - .010) & (x < rx1 + .010) & (y > ry0 - .008) & (y < ry1 + .008))
    if not lite: e.diamonds(at, (-.35, .35), (.553, .664), .0125, .0016, OUT, inside, GLOSS_BLACK, 210, 1.5)
    e.drop |= (np.abs(e.Q[..., 0]).max(1) < .37) & (e.Q[..., 1].min(1) > .37) & (e.Q[..., 1].max(1) < .69) & (e.Q[..., 2].min(1) > -2.12) & (e.Q[..., 2].max(1) < -2.06)   # the flat cooler that sparkled behind the lower mesh

    # ------------------------------------------------ head lamps: six square lenses for the mottled reflectors
    lamp = e.box(.43, .80, .57, .71, -2.03, -1.75) & e.of(HEADLAMP, GLOSS_BLACK); inner = np.zeros(len(e.tag), bool)
    a = np.linspace(0, 2 * np.pi, many(17, 57)); c, s = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .42, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .42; g = np.linspace(.004, 1, many(3, 11))[:, None]
    for x0, x1, y0, y1, z0, z1 in ((.669, .787, .610, .702, -1.924, -1.759), (.573, .670, .606, .686, -1.971, -1.853), (.447, .575, .577, .672, -2.027, -1.885)):
        old = (e.Q[..., 0].__abs__().min(1) > x0) & (e.Q[..., 0].__abs__().max(1) < x1) & (e.Q[..., 1].min(1) > y0) & (e.Q[..., 1].max(1) < y1) & (e.Q[..., 2].min(1) > z0) & (e.Q[..., 2].max(1) < z1) & e.of(HEADLAMP, GLOSS_BLACK); inner |= old; q = np.abs(e.Q[old].reshape(-1, 3)); q[:, 2] *= -1
        m = [np.percentile(q[:, 0], p) for p in (4, 96)]; f = np.polyfit(q[:, 0], q[:, 1], 1); f2 = np.polyfit(q[:, 0], q[:, 2], 1); tall = np.percentile(np.abs(q[:, 1] - np.polyval(f, q[:, 0])), 80); wide = (m[1] - m[0]) / 4; print("   lamp module", int(old.sum()), np.round(m, 3), np.round(f, 3), np.round(f2, 3), tall.round(3))
        for i in (1, 3):
            x = m[0] + i * wide; w = wide * .82; h = min(tall * .95, .024); cx, cy = x + w * g * c, np.polyval(f, x + w * g * c) + h * g * s; front = np.polyval(f2, x) - .030; z = front + (cx - x) * f2[0]
            shade(255); new.grid(np.stack([cx, cy, z - .0060 * (1 - g ** 2)], -1), HEADLAMP, OUT); shade(190); ex = x + (w + .0012) * c[:-1]; new.rod(np.stack([ex, np.polyval(f, ex) + (h + .0012) * s[:-1], front + (ex - x) * f2[0]], -1), .0013, CHROME, OUT, many(4, 7), closed=True)
        x = np.array([m[0] - .006, m[1] + .006])[:, None]; y = np.array([[-1, 1]]) * (min(tall * .95, .024) + .006); shade(60); new.grid(np.stack(np.broadcast_arrays(x, np.polyval(f, x) + y, np.polyval(f2, x) - .0265), -1), GLOSS_BLACK, OUT)
    e.drop |= inner & e.of(HEADLAMP); e.recolour(inner & e.of(GLOSS_BLACK), GLOSS_BLACK, 60)

    # ------------------------------------------------ tail lamps: dark red with one lit line round them
    lens = e.box(-1, .86, .78, .99, 1.60, 2.20) & e.of(TAIL); red = lens.copy(); e.recolour(lens, RED_LENS, 95); e.recolour(e.box(.70, .95, .28, .52, 1.6, 2.2) & e.of(TAIL), RED_LENS, 190)
    def lit(points, w, n):
        p = spline(points, n) if len(points) > 2 else np.linspace(points[0], points[1], n); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; nrm = np.c_[-t[:, 1], t[:, 0]]; rows = []
        for a in np.linspace(-1, 1, many(2, 5)): q = p + nrm * a * w; rows.append(np.c_[q, ray(q[:, 0], q[:, 1], red, True)])
        g_ = np.stack(rows); ok = ~np.isnan(g_[..., 2]).any(0); print("   lit line", int(ok.sum()), "of", n); g_ = g_[:, ok]; g_[..., 2] += .0035; g_[..., 0] += .0022 * np.clip((g_[..., 0] - .60) / .15, 0, 1); shade(255); new.grid(g_, TAIL, BACK)
    lit([(.345, .9565), (.480, .9510), (.600, .9405), (.6610, .9335)], .0062, many(8, 34)); lit([(.700, .9270), (.745, .9130), (.782, .8800), (.786, .8500), (.770, .8230), (.735, .8090), (.690, .8040), (.648, .8020)], .0062, many(12, 60)); lit([(.612, .8050), (.560, .8180), (.500, .8330), (.450, .8450)], .0056, many(6, 28))

    # ------------------------------------------------ badges and plate
    old = e.box(.40, .53, .755, .80, 2.10, 2.18) & e.of(CHROME, GLOSS_BLACK, RED_LENS, 13); red = old & (X > 0) & e.of(RED_LENS); word = old & (X > 0) & e.of(GLOSS_BLACK); civic = old & (X < 0); T = e.Q[red]; print("   Type R", int(red.sum()), int(word.sum()), "Civic", int(civic.sum())); e.drop |= civic; e.recolour(old & (X > 0) & e.of(CHROME, 13), PAINT); e.drop |= word
    e.drop |= red; n = np.zeros(T.shape) + [.28, 0, .96]; shade(230)
    for dx, dy in ((-1, 0), (1, 0), (0, 1), (0, -1)): e.solid((T + [dx * .0011, dy * .0011, .0010], n), (0, 0, 0), np.eye(3), CHROME)
    shade(255); e.solid((T + [0, 0, .0018], n), (0, 0, 0), np.eye(3), RED_LENS)
    q = e.Q[old & (X > 0) & e.of(PAINT)].reshape(-1, 3); f = np.polyfit(q[:, 0], q[:, 2], 2); left = T[..., 0].min(); shade(220); e.write('TYPE', lambda a, y: (a + left - .0340, .7775 + y, np.polyval(f, a + left - .0340) + .0018), .0105, .0110, .0040, .0011, CHROME, BACK)
    x = np.linspace(-.54, -.40, 15); body = (X < 0) & e.box(.38, .56, .74, .83, 2.05, 2.20) & e.of(PAINT); z = ray(x, 0 * x + .7785, body, True); ok = ~np.isnan(z); f = np.polyfit(x[ok], z[ok], 2); shade(200); e.write("CIVIC", lambda a, y: (a - .4700, .7790 + y, np.polyval(f, a - .4700) + .0022), .0165, .0150, .0055, .0015, CHROME, BACK)
    old = e.box(-1, .160, .622, .786, 2.130, 2.176) & e.of(CREAM, RED_LENS, 3); q = e.Q[old & e.of(CREAM)].reshape(-1, 3); f = np.polyfit(q[:, 1], q[:, 2], 1); print("   plate", int(old.sum()), f.round(3)); e.drop |= old
    e.plate(.7045, np.polyval(f, .7045) + .003, f[0], 0., .1500, .0740, "FL5", BACK, size=(.042, .072, .020))
    s = e.box(-1, .050, .855, .935, 2.16, 2.20) & e.of(RED_LENS); e.recolour(s, RED_LENS, 255)

    seat = (e.X > .14) & (e.X < .57) & (e.y > .35) & (e.y < 1.0) & (e.z > -.50) & (e.z < .32) & e.of(METAL, CHROME); print('   seats', int(seat.sum())); e.recolour(seat, RED_LENS, 105)
    stand = e.whole.copy()
    def turn(W): W = upright(W, e.k, stand); rim = W[:, 6] == 15; W[rim, 7] = np.round(W[rim, 7] * .17); return W
    e.turn = turn


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n): finish(path, build, 99)

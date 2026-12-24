#!/usr/bin/env python3
"""Give models/amg-gt3.car real tail lamps, and white running lights in front.

    git show 4abdcc8:models/amg-gt3.car > old.car        (and the same for -lite)
    python3 tools/repair-amg-gt3.py old.car old-lite.car models/amg-gt3.car models/amg-gt3-lite.car

The source has no lamps at the back, only red and yellow painted on one smooth
panel. Each lamp is made anew in the same opening: a dark housing, a light guide
round the edge, two rows of brake LEDs, an indicator and a reversing lamp between
them, and a smoked cover. The strip in the headlamp is a white running light that
turns amber with the indicator."""
import importlib.util
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("lamps", os.path.join(HERE, "repair-m3-gtr.py"))
m3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m3)
Pile, Skin, cut = m3.Pile, m3.Skin, m3.cut
PAINT, GLOSS_BLACK, MATTE_BLACK, CHROME, TAIL, BRAKE, CREAM, AMBER, SMOKED, HOLLOW = 0, 2, 3, 5, 8, 9, 11, 13, 26, 27
LENS = (4, 5, TAIL, BRAKE, 10, AMBER)


def panel(P, T, tag):
    """The painted-on lamp of the right side."""
    c = P[T].mean(1)
    return np.isin(tag, LENS) & (c > (.34, .655, 1.70)).all(1) & (c < (.86, .765, 2.20)).all(1)


def lamp(s, fine):
    out = Pile(); tri = s.mesh(.007 if fine else .035); rim = s.ab(s.edge)
    inset = lambda ab: np.min(np.linalg.norm(rim[None] - ab[:, None], axis=2), 1)
    band = lambda t, f, lo, hi: cut(cut(t, lambda ab: f(ab) - lo)[1], lambda ab: f(ab) - hi)[0]
    x = lambda ab: s.at(ab)[:, 0]
    # The middle line of the opening, which climbs towards the wing.
    a = np.linspace(rim[:, 0].min(), rim[:, 0].max(), 60); mid = []
    for lo, hi in zip(a, a[1:]):
        v = rim[(rim[:, 0] >= lo - .004) & (rim[:, 0] <= hi + .004), 1]; mid.append((v.min() + v.max()) / 2 if len(v) else np.nan)
    at = (a[1:] + a[:-1]) / 2; ok = np.isfinite(mid); fit = np.polyfit(at[ok], np.array(mid)[ok], 3)
    up = lambda ab: ab[:, 1] - np.polyval(fit, ab[:, 0])
    out.skin(s, tri, SMOKED)
    m3.walls(out, s, .042, GLOSS_BLACK)
    out.skin(s, tri, HOLLOW, .040)
    # Light guide round the edge, standing proud of a black frame
    out.skin(s, band(tri, inset, .0035, .0155), GLOSS_BLACK, .0125)
    out.skin(s, band(tri, inset, .0060, .0110), TAIL, .0070)
    inner = cut(tri, lambda ab: inset(ab) - .0165)[1]
    pitch, gap = (.0135, .0028) if fine else (.054, .004)
    def row(lo, hi, x0, x1, code, sink, flute=0., step=pitch):
        strip = band(band(inner, up, lo, hi), x, x0, x1)
        out.skin(s, band(band(inner, up, lo - .0014, hi + .0014), x, x0 - .002, x1 + .002), GLOSS_BLACK, sink + .006)
        if not step: out.skin(s, strip, code, sink, flute); return
        for k in range(int(np.ceil((x1 - x0) / step))):
            out.skin(s, band(strip, x, x0 + k * step, x0 + (k + 1) * step - gap), code, sink, flute)
    for side in (-1, 1):  # LEDs above and below, dim until the brakes come on
        c = side * .0125; row(c - .0038, c + .0038, .40, .79, TAIL, .011)
    row(-.0066, .0066, .556, .735, AMBER, .0055, .0045, step=.0225 if fine else 0)
    row(-.0062, .0062, .430, .545, CREAM, .010, .006, step=0)
    return out


def repair(head, q, parts, s, dst, fine):
    g, T = parts[0]; P = g[:, :3] / q; tag = g[T[:, 0], 6].copy(); gone = np.zeros(len(T), bool); new = []
    for side in (1, -1):
        gone |= panel(P * [side, 1, 1], T, tag); out = lamp(s, fine)
        p, n, t = (np.concatenate(k) for k in (out.p, out.n, out.t)); new.append((p * [side, 1, 1], n * [side, 1, 1], t))
    print(dst, "removed", gone.sum(), "made", sum(len(p) for p, _, _ in new) // 3)
    c = P[T].mean(1); strip = (tag == AMBER) & (np.abs(c[:, 0]) > .56) & (np.abs(c[:, 0]) < .84) & (c[:, 1] > .45) & (c[:, 1] < .66) & (c[:, 2] < -1.7) & (c[:, 2] > -2.1)
    print("  running light", strip.sum(), "triangles", np.abs(c[strip]).min(0).round(3), np.abs(c[strip]).max(0).round(3))
    r = g[T[strip].reshape(-1)].copy(); r[:, 6] = CREAM; rows = [r.astype(float)]; gone |= strip
    for p, n, t in new:
        r = np.zeros((len(p), 8)); r[:, :3] = p * q; r[:, 3:6] = n * 32767; r[:, 6] = t; r[:, 7] = 232; rows.append(np.round(r))
    add, inv = np.unique(np.concatenate(rows).astype(np.int16), axis=0, return_inverse=True); f = inv.ravel().reshape(-1, 3)
    a = add[f][:, :, :3].astype(float); fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); keep = np.linalg.norm(fn, axis=1) > 1
    back = (fn * add[f][:, :, 3:6].astype(float).mean(1)).sum(1) < 0; f[back] = f[back][:, ::-1]; f = f[keep]
    used, T2 = np.unique(T[~gone], return_inverse=True)
    # New vertices go first: the game finds the calipers at the end of the list.
    parts[0] = (np.vstack([add, g[used]]), np.vstack([f, T2.reshape(-1, 3) + len(add)])); m3.write(dst, head, parts)


def main(full, lite, dst, dst_lite):
    head, q, parts = m3.read(full); g, T = parts[0]; P = g[:, :3] / q; tag = g[T[:, 0], 6]; on = panel(P, T, tag)
    edge = m3.loop(P, T[on], (.3, .64, 1.68), (.9, .78, 2.22)); print("opening", len(edge), edge.min(0).round(3), edge.max(0).round(3))
    d = (.5, 0, .87); first = Skin(edge, d); more = m3.outermost(P[T[on]], first, .02)
    # Leave out the painted reflector's hollow, so the cover is one even curve.
    s = Skin(edge, d, more[np.abs(more @ first.d - first.h(first.ab(more))) < .007])
    repair(head, q, parts, s, dst, True)
    repair(*m3.read(lite), s, dst_lite, False)


if __name__ == "__main__":
    main(*sys.argv[1:5])

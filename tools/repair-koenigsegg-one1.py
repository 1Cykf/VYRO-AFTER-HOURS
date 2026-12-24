#!/usr/bin/env python3
"""Give models/koenigsegg-one1.car real tail lamps and indicators one can see.

    git show d367eea:models/koenigsegg-one1.car > old.car        (and the same for -lite)
    python3 tools/repair-koenigsegg-one1.py old.car old-lite.car models/koenigsegg-one1.car models/koenigsegg-one1-lite.car

The source's tail lamp is a solid red ring with a yellow rod in it. The ring is
made anew: a smoked cover over a dark channel with two light tubes and a row of
LEDs between them, and a ribbed amber indicator across the middle. The headlamp
gets a white running light down its outer edge; that strip and the row of small
LEDs turn amber with the indicator."""
import importlib.util
import os
import sys

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial import ConvexHull

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("lamps", os.path.join(HERE, "repair-m3-gtr.py"))
m3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m3)
Pile, Skin, cut = m3.Pile, m3.Skin, m3.cut
GLOSS_BLACK, TAIL, BRAKE, HEADLAMP, CREAM, AMBER, SMOKED, HOLLOW = 2, 8, 9, 10, 11, 13, 26, 27
WIDE = .0225   # of the ring


def rear(ring, fine):
    """The right tail lamp, from the points of the old ring."""
    out = Pile(); v = np.unique(ring.round(4), axis=0)
    # The old ring's face is a plane that leans forward and round the corner.
    k = ConvexHull(v[:, :2]).vertices; hull = v[k, :2]; face = v
    for _ in range(12):
        fit = np.linalg.lstsq(np.c_[face[:, :2], face[:, 0] ** 2, np.ones(len(face))], face[:, 2], rcond=None)[0]
        off = face[:, 2] - np.c_[face[:, :2], face[:, 0] ** 2, np.ones(len(face))] @ fit; face = face[off > -.004] if (off > -.004).sum() > 20 else face
    z = lambda p: np.c_[p, p[:, 0] ** 2, np.ones(len(p))] @ fit
    s = Skin(np.c_[hull, z(hull)], (.3, 0, .954)); tri = s.mesh(.005 if fine else .02); rim = s.ab(s.edge)
    a, b = rim, np.roll(rim, -1, 0); ab_ = b - a; length = np.linalg.norm(ab_, axis=1); run = np.r_[0, np.cumsum(length)[:-1]]
    def near(q):
        w = np.clip(((q[:, None] - a) * ab_).sum(2) / np.maximum((ab_ ** 2).sum(1), 1e-12), 0, 1)
        d = np.linalg.norm(q[:, None] - a - w[..., None] * ab_, axis=2); i = d.argmin(1); r = np.arange(len(q)); return d[r, i], run[i] + w[r, i] * length[i]
    inset = lambda q: near(q)[0]
    band = lambda t, lo, hi, f=inset: cut(cut(t, lambda q: f(q) - lo)[1], lambda q: f(q) - hi)[0]
    out.skin(s, band(tri, 0, WIDE), SMOKED)
    out.skin(s, band(tri, 0, WIDE), HOLLOW, .024)
    for lo, hi in ((-1, .0018), (WIDE - .0018, WIDE)): out.skin(s, band(tri, lo, hi), GLOSS_BLACK, -.0006)
    for lo, hi in ((.0030, .0060), (.0165, .0195)):
        out.skin(s, band(tri, lo - .0008, hi + .0008), GLOSS_BLACK, .0115); out.skin(s, band(tri, lo, hi), TAIL, .0060)
    leds = band(tri, .0082, .0142); out.skin(s, band(tri, .0074, .0150), GLOSS_BLACK, .0175)
    if fine:  # a gap every 13 mm along the ring
        n = round(length.sum() / .013); step = length.sum() / n; mid = leds.mean(1); at = near(mid)[1] / step
        for i in range(n):
            here = leds[np.abs((at - i - .5 + n / 2) % n - n / 2) < 1.2]
            if not len(here): continue
            f = lambda q: (near(q)[1] / step - i - .5 + n / 2) % n - n / 2
            here = here[np.ptp(np.array([f(t) for t in here]), axis=1) < 3]
            out.skin(s, band(here, -.38, .38, f), TAIL, .0130)
    else: out.skin(s, leds, TAIL, .0130)
    # Walls: the outer side of the ring, and the sides of the hole for the vent.
    e = s.edge; back = s.d * .05; f = np.roll(e, -1, 0); q = np.stack([e, f, f - back, e, f - back, e - back], 1)
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); n *= np.sign(((q.mean(1) - e.mean(0) + back / 2) * n).sum(1))[:, None]; n /= np.linalg.norm(n, axis=1, keepdims=True)
    out.add(q, np.repeat(n[:, None], 6, 1), GLOSS_BLACK)
    c = rim.mean(0); ang = np.linspace(0, 2 * np.pi, 121 if fine else 41); ray = np.stack([np.cos(ang), np.sin(ang)], -1); lo, hi = np.zeros(len(ang)), np.full(len(ang), .2)
    for _ in range(24):  # where a ray from the middle meets the inner edge
        r = (lo + hi) / 2; far = c + ray * r[:, None]; ok = (inset(far) > WIDE) & (r < .17) & m3.Path(rim).contains_points(far); lo, hi = np.where(ok, r, lo), np.where(ok, hi, r)
    e = s.at(c + ray * lo[:, None]); e, f = e[:-1], e[1:]; q = np.stack([e, f, f - back, e, f - back, e - back], 1)
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); n *= np.sign(((s.at(c[None])[0] - back / 2 - q.mean(1)) * n).sum(1))[:, None]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    out.add(q, np.repeat(n[:, None], 6, 1), GLOSS_BLACK)
    # The indicator: a bar of ribbed cells across the vent.
    x = lambda q: s.at(q)[:, 0]; y = lambda q: q[:, 1]
    bar = band(band(tri, .6085, .8115, x), .7425, .7575, y); out.skin(s, bar, GLOSS_BLACK, .0100)
    for edge in (.7425, .7575):
        p = s.at(np.stack([np.interp(np.linspace(.6085, .8115, 12), x(g := np.c_[np.linspace(rim[:, 0].min(), rim[:, 0].max(), 80), np.full(80, edge)])[::(1 if x(g)[0] < x(g)[-1] else -1)], g[::(1 if x(g)[0] < x(g)[-1] else -1), 0]), np.full(12, edge)], -1), .004)
        e, f = p[:-1], p[1:]; w = s.d * .016; q = np.stack([e, f, f - w, e, f - w, e - w], 1); out.add(q, np.array([0, np.sign(edge - .75), 0.]), GLOSS_BLACK)
    cells = 9 if fine else 1; wide = .1975 / cells
    for i in range(cells): out.skin(s, band(band(bar, .611 + i * wide, .611 + (i + 1) * wide - .0022 * fine, x), .7448, .7552, y), AMBER, .0035, .0055)
    return out


def tube(pile, line, up, wide, tall, tag, n):
    """A strip with a rounded face along a smooth line of points."""
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]; f = CubicSpline(d, line); g = CubicSpline(d, up); w = np.linspace(0, d[-1], n)
    p, t, u = f(w), f(w, 1), g(w); t /= np.linalg.norm(t, axis=1, keepdims=True); side = np.cross(u, t); side /= np.linalg.norm(side, axis=1, keepdims=True); u = np.cross(t, side)
    a = np.linspace(-np.pi / 2, np.pi / 2, 7); taper = np.minimum(1, np.minimum(w, d[-1] - w) / .010 + .25)[:, None]
    for a0, a1 in zip(a, a[1:]):
        q = [p + side * wide * np.sin(k) * taper + u * tall * np.cos(k) for k in (a0, a1)]; m = [side * np.sin(k) + u * np.cos(k) for k in (a0, a1)]
        A, B, C, D = q[0][:-1], q[1][:-1], q[1][1:], q[0][1:]; E, F, G, H = m[0][:-1], m[1][:-1], m[1][1:], m[0][1:]
        pile.add(np.stack([A, B, C, A, C, D], 1), np.stack([E, F, G, E, G, H], 1), tag)


def front(P, fine):
    """The running light, on the line of the five larger LEDs of the headlamp."""
    dots = np.array([[.779, .568, -1.917], [.797, .582, -1.890], [.808, .598, -1.864], [.817, .613, -1.834], [.822, .628, -1.801]])
    line = np.vstack([dots[0] - (dots[1] - dots[0]) * .9, dots, dots[-1] + (dots[-1] - dots[-2]) * .8]); up = np.tile([.30, .30, -.90], (len(line), 1)); up /= np.linalg.norm(up, axis=1, keepdims=True)
    out = Pile(); n = 40 if fine else 8
    tube(out, line + up * .001, up, .0150, .0050, GLOSS_BLACK, n); tube(out, line + up * .004, up, .0095, .0062, CREAM, n)
    return out


def repair(src, dst, fine):
    head, q, parts = m3.read(src); g, T = parts[0]; g = g.copy(); P = g[:, :3] / q; tag = g[T[:, 0], 6]; c = P[T].mean(1); part = m3.joined(P, T); ax = np.abs(c[:, 0])
    ring = (tag == TAIL) & (c[:, 2] > 1.7); rod = (tag == AMBER) & (c[:, 1] > .6) & (c[:, 2] > 1.7); old = (tag == BRAKE) & (c[:, 1] > .69) & (c[:, 2] > 1.7) & (ax > .5)
    front_leds = (tag == HEADLAMP) & (c[:, 2] < -1.6) & (ax > .5) & (c[:, 1] > .48)
    size = {k: np.ptp(P[T[part == k]].reshape(-1, 3), axis=0).max() for k in np.unique(part[front_leds])}
    big = front_leds & np.isin(part, [k for k, r in size.items() if .009 < r < .03]); small = front_leds & np.isin(part, [k for k, r in size.items() if r <= .009])
    print(dst, "ring", ring.sum(), "rod", rod.sum(), "hidden LEDs", old.sum(), "large", big.sum(), "small", small.sum())
    # The reflectors low in the bumper are plain tail lights, not brake lights that never go out.
    g[T[(tag == BRAKE) & (c[:, 1] < .5) & (c[:, 2] > 1.7)].reshape(-1), 6] = TAIL
    gone = ring | rod | old | big | small; new = []
    for side in (1, -1):
        for o in (rear(P[T[ring & (c[:, 0] * side > 0)]].reshape(-1, 3) * [side, 1, 1], fine), front(P, fine)):
            p, n, t = (np.concatenate(k) for k in (o.p, o.n, o.t)); new.append((p * [side, 1, 1], n * [side, 1, 1], t))
    print("  made", sum(len(p) for p, _, _ in new) // 3)
    r = g[T[small].reshape(-1)].copy(); r[:, 6] = CREAM; rows = [r.astype(float)]
    for p, n, t in new:
        r = np.zeros((len(p), 8)); r[:, :3] = p * q; r[:, 3:6] = n * 32767; r[:, 6] = t; r[:, 7] = 232; rows.append(np.round(r))
    add, inv = np.unique(np.concatenate(rows).astype(np.int16), axis=0, return_inverse=True); f = inv.ravel().reshape(-1, 3)
    a = add[f][:, :, :3].astype(float); fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); keep = np.linalg.norm(fn, axis=1) > 1
    back = (fn * add[f][:, :, 3:6].astype(float).mean(1)).sum(1) < 0; f[back] = f[back][:, ::-1]; f = f[keep]
    used, T2 = np.unique(T[~gone], return_inverse=True)
    # New vertices go first: the game finds the calipers at the end of the list.
    parts[0] = (np.vstack([add, g[used]]), np.vstack([f, T2.reshape(-1, 3) + len(add)])); m3.write(dst, head, parts)


if __name__ == "__main__":
    repair(sys.argv[1], sys.argv[3], True); repair(sys.argv[2], sys.argv[4], False)

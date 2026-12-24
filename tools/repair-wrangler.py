#!/usr/bin/env python3
"""Make models/wrangler.car look like a real Wrangler Rubicon.

    git show d367eea:models/wrangler.car > old.car        (and the same for -lite)
    python3 tools/repair-wrangler.py old.car old-lite.car models/wrangler.car models/wrangler-lite.car

The source's tyres are smooth 350-triangle drums and its lamps are plain discs.
The wheels and the spare are replaced by the Rubicon wheels with mud tyres of the
Jeep Gladiator, all lamps are made anew, the seven-slot grille and the bonnet
get the body colour, and the hardtop is matt black."""
import importlib.util
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("lamps", os.path.join(HERE, "repair-m3-gtr.py"))
m3 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m3)
Pile, Skin, cut = m3.Pile, m3.Skin, m3.cut
PAINT, GLASS, GLOSS_BLACK, MATTE_BLACK, CHROME, RED_LENS, TAIL, BRAKE, HEADLAMP, AMBER, CLEAR, SMOKED, HOLLOW = 0, 1, 2, 3, 5, 7, 8, 9, 10, 13, 23, 26, 27


def round_lamps(fine):
    out = Pile(); seg = 48 if fine else 16
    # Seven-inch headlamp: clear dome, thin running-light ring, bowl and projector.
    c, ax = np.array([.4935, 1.1095, -2.066]), (0, .22, -1)
    out.lathe(c, ax, [(.0885, .012), (.0885, -.006), (.0815, -.009), (.0790, .006), (.0755, .008), (.0700, .009), (.0670, .012), (.0590, .028), (.0460, .040), (.0370, .044), (.0360, .024), (.0310, .021), (.0300, .026), (.0180, .018), (0, .015)],
              [CHROME, CHROME, GLOSS_BLACK, GLOSS_BLACK, HEADLAMP, GLOSS_BLACK, CHROME, CHROME, CHROME, GLOSS_BLACK, CHROME, GLOSS_BLACK, HEADLAMP, HEADLAMP], seg)
    out.lathe(c, ax, [(.0805, -.007), (.066, -.017), (.045, -.024), (.022, -.028), (0, -.029)], [CLEAR] * 4, seg)
    # The round indicator below it, a Wrangler's trade mark.
    c, ax = np.array([.527, .932, -2.112]), (0, .1, -1)
    out.lathe(c, ax, [(.0640, .010), (.0640, -.008), (.0575, -.011), (.0560, -.005)], [GLOSS_BLACK, CHROME, GLOSS_BLACK], seg)
    for k in range(6 if fine else 2):  # moulded rings in the amber lens
        n = 6 if fine else 2; r0, r1 = .056 * (1 - k / n), .056 * (1 - (k + 1) / n); d = lambda r: -.006 - .016 * (1 - (r / .056) ** 2)
        out.lathe(c, ax, [(r0, d(r0)), ((r0 + r1) / 2, d((r0 + r1) / 2) - .0016), (r1, d(r1))], [AMBER, AMBER], seg)
    # Two of the four lamps on the roof bar.
    for x in (.1565, .446):
        out.lathe(np.array([x, 2.1445, -.572]), (0, 0, -1), [(.0850, .004), (.0850, -.006), (.0790, -.008), (.0770, .002), (.0560, .012), (.0300, .016), (.0240, .008), (.0230, .004), (.0130, .001), (0, 0)],
                  [GLOSS_BLACK, GLOSS_BLACK, GLOSS_BLACK, CHROME, CHROME, GLOSS_BLACK, CHROME, HEADLAMP, HEADLAMP], seg)
        out.lathe(np.array([x, 2.1445, -.572]), (0, 0, -1), [(.0785, -.007), (.045, -.013), (0, -.016)], [CLEAR] * 2, seg)
    return out


def tail_lamp(old, fine):
    """Red light above, amber indicator in the middle, white reversing light below."""
    out = Pile(); v = np.unique(old.round(4), axis=0); fit = np.linalg.lstsq(np.c_[v[:, :2], np.ones(len(v))], v[:, 2], rcond=None)[0]
    lo, hi = np.array([.647, 1.036]), np.array([.834, 1.259]); lift = np.sort(v[:, 2] - np.c_[v[:, :2], np.ones(len(v))] @ fit)[-3]
    box = lambda a, b: np.array([[a[0], a[1]], [b[0], a[1]], [b[0], b[1]], [a[0], b[1]]]); z = lambda p: np.c_[p, np.ones(len(p))] @ fit + lift
    def section(y0, y1):
        a, b = np.array([lo[0], y0]), np.array([hi[0], y1]); e = box(a, b); s = Skin(np.c_[e, z(e)], (0, 0, 1)); x = s.ab(np.c_[e, z(e)]); a, b = x.min(0), x.max(0)
        def plate(tag, by, sink, flute=0., x0=0, x1=1, y0=0, y1=1):
            p, q = a + by, b - by; w = q - p; r = box(p + w * [x0, y0], p + w * [x1, y1]); g = np.array([r[[0, 1, 2]], r[[0, 2, 3]]])
            if fine and flute:
                n = max(1, int((r[1, 0] - r[0, 0]) / .002)); k = np.linspace(r[0, 0], r[1, 0], n + 1)
                g = np.concatenate([np.array([[[i, r[0, 1]], [j, r[0, 1]], [j, r[2, 1]]], [[i, r[0, 1]], [j, r[2, 1]], [i, r[2, 1]]]]) for i, j in zip(k, k[1:])])
            out.skin(s, g, tag, sink, flute if fine else 0)
        def frame(tag, i, o, sink):
            for p, q in ((a + i, np.array([b[0] - i, a[1] + o])), (np.array([a[0] + i, b[1] - o]), b - i), (a + i, np.array([a[0] + o, b[1] - i])), (np.array([b[0] - o, a[1] + i]), b - i)):
                r = box(p, q); out.skin(s, np.array([r[[0, 1, 2]], r[[0, 2, 3]]]), tag, sink)
        m3.walls(out, s, .030, GLOSS_BLACK); frame(GLOSS_BLACK, 0, .0035, -.0012)
        return plate, frame
    plate, frame = section(1.172, hi[1])
    plate(SMOKED, .002, 0); plate(HOLLOW, 0, .029); frame(TAIL, .0085, .0130, .010); frame(GLOSS_BLACK, .0070, .0145, .013)
    for i in range(7):
        for j in range(2): plate(GLOSS_BLACK, .019, .021, 0, i / 7 + .005, (i + 1) / 7 - .005, j / 2 + .02, j / 2 + .48); plate(TAIL, .020, .016, 0, i / 7 + .014, (i + 1) / 7 - .014, j / 2 + .06, j / 2 + .44)
    plate, frame = section(1.108, 1.170)
    plate(AMBER, .0035, .001, .012); plate(GLOSS_BLACK, 0, .029)
    plate, frame = section(lo[1], 1.106)
    plate(CLEAR, .002, 0); plate(CHROME, 0, .026, .016); plate(GLOSS_BLACK, .016, .017, 0, .22, .78); plate(HEADLAMP, .019, .013, .010, .25, .75)
    return out


def grille(g, q, T, tag, part):
    """Paint the front plate of the grille. The triangles are cut where the face
    ends, so that the slots and lamp bowls behind it stay black with a clean edge."""
    P = g[:, :3] / q; c = P[T].mean(1); main = part == np.bincount(part[(c[:, 2] < -2.02) & (tag == MATTE_BLACK) & (c[:, 1] > .9) & (c[:, 1] < 1.25) & (np.abs(c[:, 0]) < .66)]).argmax()
    ys, zs = [.80, .84, .89, .93, .98, 1.03, 1.08, 1.12, 1.17, 1.22, 1.27], [2.140, 2.140, 2.138, 2.135, 2.129, 2.122, 2.112, 2.100, 2.086, 2.071, 2.045]
    def behind(p):  # metres behind the face, which bends back a little at the sides
        return np.interp(p[:, 1], ys, zs) + p[:, 2] - .016 - .05 * np.clip(np.abs(p[:, 0]) - .35, 0, 1)
    near = main & (tag == MATTE_BLACK) & (c[:, 1] > .78) & (c[:, 1] < 1.31) & (np.abs(c[:, 0]) < .72) & (c[:, 2] < -1.9)
    face, back = [], []
    for i in np.where(near)[0]:
        t = g[T[i]].astype(float); p = t[:, :3] / q; low = np.maximum(behind(p), .806 - p[:, 1])
        a, b = m3.cut6(t, low); face += a; back += b
    return near, np.array(face).reshape(-1, 8), np.array(back).reshape(-1, 8)


def mesh_panel(fine):
    """Black mesh deep in the seven slots."""
    out = Pile(); z = lambda y: -2.051 - (1.207 - y) * .194
    def quad(x0, x1, y0, y1, dz, tag):
        p = np.array([[x0, y0, z(y0) - dz], [x1, y0, z(y0) - dz], [x1, y1, z(y1) - dz], [x0, y0, z(y0) - dz], [x1, y1, z(y1) - dz], [x0, y1, z(y1) - dz]]); out.add(p, np.array([0, .19, -.98]), tag)
    quad(-.36, .36, .86, 1.235, 0, MATTE_BLACK)
    if fine:
        for x in np.arange(-.352, .36, .011): quad(x, x + .0028, .86, 1.235, .004, GLOSS_BLACK)
        for y in np.arange(.865, 1.23, .011): quad(-.36, .36, y, y + .0028, .005, GLOSS_BLACK)
    return out


def repair(src, dst, wheel, fine):
    head, q, parts = m3.read(src); g, T = parts[0]; g = g.copy(); P = g[:, :3] / q; tag = g[T[:, 0], 6].copy(); c = P[T].mean(1); part = m3.joined(P, T); ax = np.abs(c[:, 0])
    lo, hi = (np.array([f(P[T[part == k]].reshape(-1, 3), 0) if (part == k).any() else np.full(3, np.nan) for k in range(part.max() + 1)])[part] for f in (np.min, np.max))
    new = tag.copy()
    near, face, back = grille(g, q, T, tag, part); face[:, 6] = PAINT
    bonnet = (tag == GLOSS_BLACK) & (c[:, 2] < -1); latch = bonnet & (hi[:, 2] - lo[:, 2] < .2)
    new[tag == GLOSS_BLACK] = MATTE_BLACK; new[bonnet & ~latch] = PAINT
    rear = np.isin(tag, (TAIL, BRAKE, HEADLAMP)) & (ax > .6) & (c[:, 2] > 1.9); side = rear & (hi[:, 2] < 2.06); new[side] = RED_LENS
    new[(tag == BRAKE) & (ax < .2)] = TAIL
    gone = (rear & ~side) | ((tag == HEADLAMP) & (c[:, 2] < 0)) | ((tag == GLASS) & (c[:, 2] < -1.95) & (c[:, 1] < 1.25))
    spare = (tag == MATTE_BLACK) & (lo > (-.47, .66, 2.14)).all(1) & (hi < (.47, 1.62, 2.53)).all(1) & (hi[:, 1] - 1.14 < .47); gone |= spare
    v = P[T[spare]].reshape(-1, 3); mid = (v.min(0) + v.max(0)) / 2
    print(dst, "grille", near.sum(), "spare", spare.sum(), mid.round(3), "removed", gone.sum())
    gone |= near; rows = [np.round(face), np.round(back)]; made = []
    for sgn in (1, -1):
        for o in (round_lamps(fine), tail_lamp(P[T[rear & ~side & (c[:, 0] > 0)]].reshape(-1, 3), fine)):
            p, n, t = (np.concatenate(k) for k in (o.p, o.n, o.t)); made.append((p * [sgn, 1, 1], n * [sgn, 1, 1], t))
    o = mesh_panel(fine); made.append(tuple(np.concatenate(k) for k in (o.p, o.n, o.t)))
    for p, n, t in made:
        r = np.zeros((len(p), 8)); r[:, :3] = p * q; r[:, 3:6] = n * 32767; r[:, 6] = t; r[:, 7] = 232; rows.append(np.round(r))
    # Wheels: the Gladiator's, at this car's radius.
    _, wq, wp = m3.read(wheel); wg, wT = wp[1]; radius = np.frombuffer(head, "<f4", 1, 8)[0]; w = wg.astype(float); w[:, :3] *= radius / (np.hypot(wg[:, 1], wg[:, 2]).max() / wq) / wq
    turned = w.copy(); turned[:, 0], turned[:, 2] = -w[:, 2], w[:, 0]; turned[:, 3], turned[:, 5] = -w[:, 5], w[:, 3]; turned[:, :3] = (turned[:, :3] + mid) * q
    # Keep the back of the spare out of the tailgate.
    rows.append(np.round(turned[wT.reshape(-1)])); w[:, :3] *= q; parts[1] = (np.round(w).astype(np.int16), wT)
    keep = T[~gone]; r = g[keep.reshape(-1)].copy(); r[:, 6] = np.repeat(new[~gone], 3)
    order = np.argsort(new[~gone] == 16, kind="stable"); r = r.reshape(-1, 3, 8)[order].reshape(-1, 8)   # calipers stay last
    def pack(rows):
        u, inv = np.unique(rows.astype(np.int16), axis=0, return_inverse=True); return u, inv.ravel().reshape(-1, 3)
    add, f = pack(np.concatenate(rows)); a = add[f][:, :, :3].astype(float); fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); ok = np.linalg.norm(fn, axis=1) > 1
    back = (fn * add[f][:, :, 3:6].astype(float).mean(1)).sum(1) < 0; back[-len(wT):] = False; f[back] = f[back][:, ::-1]; f = f[ok]
    n = (r[:, 6] == 16).sum(); u, fu = pack(r[:len(r) - n]); k, fk = pack(r[len(r) - n:])
    parts[0] = (np.vstack([add, u, k]), np.vstack([f, fu + len(add), fk + len(add) + len(u)])); m3.write(dst, head, parts)
    print("  body", len(parts[0][1]), "wheel", len(wT))


if __name__ == "__main__":
    models = os.path.join(os.path.dirname(HERE), "models")
    repair(sys.argv[1], sys.argv[3], os.path.join(models, "jeep-gladiator.car"), True)
    repair(sys.argv[2], sys.argv[4], os.path.join(models, "jeep-gladiator-lite.car"), False)

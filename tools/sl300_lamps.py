"""Lamps, bumpers and rear trim of the 1957 300 SL Roadster.

Front: one tall ribbed glass over three lamps, in a hooded chrome rim. From
the top: amber indicator, main beam, fog lamp.
Rear: a chrome housing with four lenses. From the middle outwards: red
reflector in a raised frame, reversing lamp, amber indicator, tail lamp.
"""
import numpy as np
from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
from scipy.ndimage import gaussian_filter, map_coordinates

import sl300_body as body
from coachwork import add_mercedes_star, loop, number_plate, smoothstep

GLOSS_BLACK, MATTE_BLACK, METAL, CHROME, RED_LENS, TAIL, HEADLAMP, CREAM, AMBER, CLEAR = 2, 3, 4, 5, 7, 8, 10, 11, 13, 23
RIB = .0085


def patch(mb, grid, tag, out):
    """A grid of points facing `out`, on both sides of the car."""
    a = np.cross(grid[1:, :-1] - grid[:-1, :-1], grid[:-1, 1:] - grid[:-1, :-1]).sum((0, 1))
    mb.add_grid(grid, tag, flip=a @ out < 0, mirror_x=True)


def rim(mb, path, r, out, segs, tag=CHROME, flat=1.):
    """Closed ring without a seam. `out` is the way it faces."""
    p = path[:-1] if np.allclose(path[0], path[-1], atol=2e-3) else path
    for _ in range(3): p = (np.roll(p, 1, 0) + 2 * p + np.roll(p, -1, 0)) / 4
    r = np.broadcast_to(r(p) if callable(r) else r, len(p))[:, None]
    t = np.roll(p, -1, 0) - np.roll(p, 1, 0); t /= np.linalg.norm(t, axis=1, keepdims=True)
    u = np.cross(t, out); u /= np.linalg.norm(u, axis=1, keepdims=True)
    v = np.cross(u, t)
    a = np.linspace(0, 2 * np.pi, segs + 1)
    g = np.stack([p + r * (np.cos(k) * u + flat * np.sin(k) * v) for k in a], 1)
    g = np.concatenate([g, g[:1]])
    # Outward normals: compare one face with its offset from the path.
    f = np.cross(g[1, 0] - g[0, 0], g[0, 1] - g[0, 0])
    mb.add_grid(g, tag, flip=f @ (g[0, 0] - p[0]) < 0, mirror_x=True)


def headlamp(mb, lens, edge, lite):
    x0, y0, a, b = body.LAMP
    n = lens.N.mean(0); n /= np.linalg.norm(n)
    near, line = NearestNDInterpolator(lens.P[:, :2], lens.P[:, 2]), LinearNDInterpolator(lens.P[:, :2], lens.P[:, 2])

    def at(x, y, lift=0.):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        z = line(x, y); z = np.where(np.isnan(z), near(x, y), z)
        return np.stack([x, y, z], -1) + n * np.asarray(lift)[..., None]

    half = lambda x: b * np.clip(1 - np.abs((x - x0) / a) ** 2.15, 0, 1) ** (1 / 2.15)
    ribs = lambda x: np.abs(np.sin(np.pi * (x - x0) / RIB))

    # Hooded rim: heavy over the top, slim under the fog lamp.
    ring = loop(edge, (0, 1), (x0, y0), full=False, step=2)
    size = lambda p: .0078 + .0105 * smoothstep(-.35, 1., (p[:, 1] - y0) / b)
    rim(mb, ring + n * .002, size, n, 8 if lite else 14)
    # Dark well behind the lamps.
    mid = at(x0, y0)
    patch(mb, np.stack([mid + (ring - mid) * k - n * d for k, d in ((.99, .002), (.95, .040), (.55, .074), (.02, .078))]), METAL, n)

    # Ribbed outer glass, one bulge from top to bottom.
    def glass(lift, tag, low, high, depth, across):
        xs = np.linspace(x0 - a * .985, x0 + a * .985, across)
        lo, hi = np.maximum(low(xs), y0 - half(xs)), np.minimum(high(xs), y0 + half(xs))
        keep = hi - lo > .002
        xs, lo, hi = xs[keep], lo[keep], hi[keep]
        t = np.linspace(0, 1, 7 if lite else 15)[None]
        y = lo[:, None] + (hi - lo)[:, None] * t; x = np.repeat(xs[:, None], y.shape[1], 1)
        far = ((x - x0) / a) ** 2 + ((y - y0) / b) ** 2
        patch(mb, at(x, y, lift + .012 * np.clip(1 - far, 0, 1) + depth * ribs(x)), tag, n)
    fine = 24 if lite else 176
    top = lambda x: .706 + .012 * (1 - ((x - x0) / a) ** 2)
    whole = lambda x: 0 * x + 9.
    if not lite: glass(.002, CLEAR, lambda x: 0 * x, whole, .0009, fine)
    glass(-.009, AMBER, top, whole, .0022, fine)

    # Bright dividers under the amber cap and above the fog lamp.
    for f, d, r in ((lambda x: top(x) - .0035, .0045, .0028), (lambda x: .563 + 0 * x, .007, .0050)):
        xs = np.linspace(x0 - a * .93, x0 + a * .93, 15)
        ok = np.abs(f(xs) - y0) < half(xs) - .002
        mb.add_tube(at(xs[ok], f(xs[ok]), -d), r, CHROME, segs=8, mirror_x=True)

    # Reflector bowls behind the ribs of the glass, each with a shielded bulb.
    # The ribs are pressed into the bowl, so they catch the light at every
    # depth; their crests carry the beam, widest around the bulb.
    th = np.linspace(0, 2 * np.pi, 21 if lite else 49)
    for cy, rx, ry, deep, bulb in ((.637, .082, .064, .046, .011), (.518, .064, .036, .030, .008)):
        inner = lambda x, y: np.clip(1 - ((x - x0) / rx) ** 2 - ((y - cy) / ry) ** 2, 0, 1)
        sink = lambda x, y: -.013 - deep * inner(x, y)
        def column(xs, tag, lift, rows, trim=1.):
            h = ry * trim * np.sqrt(np.clip(1 - ((xs - x0) / rx) ** 2, 0, 1))
            y = cy + h[:, None] * np.linspace(-1, 1, rows)[None]; x = np.repeat(xs[:, None], rows, 1)
            patch(mb, at(x, y, sink(x, y) + (lift(x) if callable(lift) else lift)), tag, n)
        column(np.linspace(x0 - rx, x0 + rx, 22 if lite else 148), CHROME, lambda x: .0026 * ribs(x), 9 if lite else 21)
        rim(mb, at(x0 + rx * np.cos(th), cy + ry * np.sin(th), -.0125), .0024, n, 6)
        every = 2 if lite else 1
        for i in range(-10 * every, 10 * every + 1, every):
            x = x0 + (i + .5) * RIB
            reach = abs(x - x0) / rx
            if reach > .93: continue
            w = (.0031 - .0019 * reach) * (1.7 if lite else 1.)
            column(x + np.linspace(-w, w, 3), HEADLAMP, .0032, 7 if lite else 13, .93)
        c = at(x0, cy, -.013 - deep * .52)
        mb.add_ellipsoid(c, (bulb,) * 3, HEADLAMP, nu=9, nv=14, mirror_x=True)
        mb.add_ellipsoid(c + n * bulb * .6, (bulb * .9, bulb * .9, bulb * .7), CHROME, nu=9, nv=14, mirror_x=True)


# ---------------------------------------------------------------- tail lamp

LOW, HIGH = body.TAIL_LAMP[1] - .038, body.TAIL_LAMP[1] + .038
INNER, OUTER = .418, .728


def inside(x, y, x0, x1, y0, y1, r):
    """Depth inside a rounded box, positive within."""
    return -body.rounded_box(x, y, x0, x1, y0, y1, r)


def tail_lamp(mb, probe, lite):
    step = .009 if lite else .0024
    xs = np.arange(INNER - .006, OUTER + .0061, step); ys = np.arange(LOW - .006, HIGH + .0061, step)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    P, N = probe.on_rear(X.ravel(), Y.ravel())
    s = .006 / step
    P, N = (np.stack([gaussian_filter(q.reshape(X.shape + (3,))[..., k], s, mode="nearest") for k in range(3)], -1) for q in (P, N))
    P[..., 0], P[..., 1] = X, Y
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    out = N.mean((0, 1))

    def raise_(h, tag, box=None):
        sel = (slice(None), slice(None))
        if box:
            pad = step * 1.5
            sel = (np.where((xs > box[0] - pad) & (xs < box[1] + pad))[0], np.where((ys > box[2] - pad) & (ys < box[3] + pad))[0])
            sel = np.ix_(*sel)
        patch(mb, P[sel] + N[sel] * h[sel][..., None], tag, out)

    shape = lambda d, w: np.clip(1 - np.clip(1 - d / w, 0, 1) ** 2, 0, 1) ** .5   # a quarter-round shoulder
    # Housing: blunt towards the plate, half-round at the wing.
    d = np.maximum(np.minimum(inside(X, Y, INNER, OUTER, LOW, HIGH, .010), X * 0 + 1),
                   -9)
    d = np.where(X > OUTER - .038, .038 - np.hypot(X - (OUTER - .038), Y - (LOW + HIGH) / 2), d)
    rail = shape(d, .009) * .017
    floor = np.where(inside(X, Y, INNER + .062, OUTER - .022, LOW + .011, HIGH - .011, .010) > 0, .008, rail)
    # The reflector stands in a square frame of its own.
    frame = inside(X, Y, INNER, INNER + .058, LOW, HIGH, .007)
    h = np.maximum(floor, np.where(frame > 0, shape(frame, .007) * .026, 0))
    h = np.where(inside(X, Y, INNER + .009, INNER + .049, LOW + .010, HIGH - .010, .004) > 0, .018, h)
    raise_(np.where(d > 0, h, -.004), CHROME)

    ribs = lambda k: np.abs(np.sin(np.pi * X / k))
    def block(x0, x1, y0, y1, top, tag, pattern):
        e = inside(X, Y, x0, x1, y0, y1, .005)
        raise_(np.where(e > 0, top - .009 + shape(e, .005) * .009 + pattern * smoothstep(.002, .006, e), .001), tag, (x0, x1, y0, y1))
    y0, y1 = LOW + .0135, HIGH - .0135
    cube = .0016 * np.maximum(ribs(.0095), np.abs(np.sin(np.pi * Y / .0095)))
    block(INNER + .0095, INNER + .0485, LOW + .0105, HIGH - .0105, .0245, RED_LENS, cube)
    block(INNER + .069, INNER + .117, y0, y1, .0185, HEADLAMP, .0020 * ribs(.0105))
    block(INNER + .1255, INNER + .1745, y0, y1, .0195, AMBER, .0020 * ribs(.0105))
    block(INNER + .184, OUTER - .027, y0, y1, .0195, RED_LENS, .0016 * ribs(.0105))
    # Raised ribs. On the tail lamp they carry the light and the deep red glass
    # shows between them; on the others they are thin lines in the glass.
    def ribbed(x0, x1, tag, top, w, pitch):
        n = int(round((x1 - x0 - .008) / pitch)); t = np.linspace(-1, 1, 3 if lite else 5)
        for x in x0 + .004 + (np.arange(n) + .5) * (x1 - x0 - .008) / n:
            gx, gy = np.meshgrid(x + w * t, np.linspace(y0 + .0035, y1 - .0035, 5 if lite else 13), indexing="ij")
            i, j = (gx - xs[0]) / step, (gy - ys[0]) / step
            at = lambda F: np.stack([map_coordinates(F[..., k], [i, j], order=1, mode="nearest") for k in range(3)], -1)
            lift = top + .0014 * (1 - np.abs(t) ** 2)[:, None] * np.ones_like(gy)
            patch(mb, at(P) + at(N) * lift[..., None], tag, out)
    ribbed(INNER + .184, OUTER - .027, TAIL, .0212, .0030, .0085)
    if lite: return
    ribbed(INNER + .1255, INNER + .1745, 24, .0212, .0007, .0065)
    ribbed(INNER + .069, INNER + .117, METAL, .0202, .0008, .0065)


# --------------------------------------------------- bumpers, plate, badges

def horn(mb, foot, out, low, high):
    """Upright bumper horn: a tall blade, its top swept back to the body."""
    t = np.linspace(0, 1, 15)
    y = low + (high - low) * t
    lean = .030 * np.sin(np.pi * np.clip(t * .82 + .10, 0, 1)) - .050 * smoothstep(.72, 1., t) - .016 * (1 - smoothstep(0, .16, t))
    path = np.stack([np.full(15, foot[0]), y, np.full(15, foot[2])], 1) + out * lean[:, None]
    r = .024 * np.clip(np.minimum(t / .10, (1 - t) / .10), .18, 1) ** .5
    mb.add_tube(path, r, CHROME, segs=20, mirror_x=True, aspect=(.92, 1.25))


def bumpers(mb, outline):
    for front, y, reach, ox, low, high in ((True, .312, 1.22, .385, .225, .432), (False, .400, 1.16, .325, .315, .520)):
        line = outline(y, front, reach)
        t = np.gradient(line, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
        out = np.cross(t, [0, 1, 0]); out *= np.sign(out[len(out) // 2, 2]) * (-1 if front else 1)
        line = line + out * .052
        n = len(line)
        taper = np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / 4., .0, 1.) ** .5
        size = .040 * (.35 + .65 * taper)
        if front:
            mb.add_tube(line, size, CHROME, segs=20, aspect=(.46, 1.08))
        else:  # two halves, with only a slim bar behind the number plate
            i = np.argsort(line[:, 0]); L, r = line[i], size[i]
            keep = L[:, 0] > ox
            start = np.array([ox, y, np.interp(ox, L[:, 0], L[:, 2])])
            mb.add_tube(np.concatenate([start[None], L[keep]]), np.concatenate([[.040], r[keep]]), CHROME, segs=20,
                        mirror_x=True, aspect=(.46, 1.08))
            xs = np.linspace(-ox, ox, 13)
            mb.add_tube(np.stack([xs, np.full(13, y), np.interp(xs, L[:, 0], L[:, 2]) - .012], 1), .016, CHROME, segs=12, aspect=(.5, 1.2))
        i = int(np.argmin(np.abs(line[:, 0] - ox)))
        c, o = line[i], out[i]
        horn(mb, c + o * .004, o * [0, 0, 1], low, high)
        mb.add_tube([c - o * .12, c], .012, MATTE_BLACK, segs=8, mirror_x=True)
        if not front: back = line[n // 2, 2]
    # Plate between the horns on a slim chrome surround.
    mb.add_box((0., .418, back + .012), (.268, .0600, .004), CHROME)
    mb.add_box((0., .418, back + .0155), (.262, .0540, .004), CREAM)
    number_plate(mb, 'S SL 300', .418, back + .0205)
    for x in (-.235, .235):
        mb.add_ellipsoid((x, .418, back + .0205), (.0055, .0055, .003), METAL, nu=7, nv=10)


SCRIPT = {'3': [(.05, .92), (.4, 1), (.75, .88), (.7, .66), (.35, .54), (.7, .44), (.8, .2), (.5, 0), (.12, .06), (0, .2)],
          '0': [(.5, 1), (.15, .8), (.05, .4), (.2, .06), (.5, 0), (.8, .25), (.88, .65), (.72, .95), (.5, 1)],
          'S': [(.85, .86), (.6, 1), (.25, .92), (.2, .7), (.5, .52), (.72, .3), (.55, .04), (.2, 0), (0, .16)],
          'L': [(.35, 1), (.22, .5), (.05, .04), (.4, .02), (.85, .1)]}


def rear(mb, probe, lite):
    # Star and script on the boot lid, as on the real car.
    def lid(x, z, lift):
        p, n = probe.on_top(x, z); return p + n * lift
    (p,), (n,) = probe.on_top(0., 1.79)
    add_mercedes_star(mb, p + n * .006, radius=.046, depth=.008, tilt_x=float(np.arcsin(n[1])), rear=True)
    x = -.120
    for ch in "300 SL":
        if ch == ' ': x += .026; continue
        q = np.array(SCRIPT[ch])
        if not lite:
            k = np.linspace(0, len(q) - 1, len(q) * 3); q = np.stack([np.interp(k, np.arange(len(q)), q[:, j]) for j in (0, 1)], 1)
            q[1:-1] = (q[:-2] + q[1:-1] + q[2:]) / 3
        mb.add_tube(lid(x + .030 * q[:, 0] + .010 * q[:, 1], 1.905 - .040 * q[:, 1], .0045), .0030, CHROME, segs=8)
        x += .040
    xs = np.linspace(-.150, .150, 17)
    mb.add_tube(lid(xs, 1.920 - .010 * (xs / .15) ** 2, .0035), .0028 * np.clip(1.15 - np.abs(xs) / .17, .3, 1), CHROME, segs=8)
    # Boot catch below the lid.
    (p,), (n,) = probe.on_rear(0., .598)
    up = np.array([0, n[2], -n[1]])
    mb.add_ellipsoid(p, (.019, .026, .007), CHROME, nu=10, nv=16, rot=(-float(np.arcsin(n[1])), 0., 0.))
    mb.add_tube([p + up * .012 + n * .004, p + up * .004 + n * .017, p - up * .026 + n * .020], [.008, .0085, .006], CHROME, segs=12)
    # One flared, flattened exhaust under the left-hand horn.
    path = np.array([(-.40, .235, 1.95), (-.40, .235, 2.22), (-.40, .238, 2.285), (-.40, .238, 2.355)])
    mb.add_tube(path, [.030, .034, .050, .066], CHROME, segs=28, closed_ends=False, aspect=(1., .44))
    mb.add_tube(path - [0, 0, .003], [.027, .031, .046, .061], MATTE_BLACK, segs=24, closed_ends=False, aspect=(1., .42))
    mb.add_tube([path[1], path[2]], [.032, .046], MATTE_BLACK, segs=20, aspect=(1., .42))

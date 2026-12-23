"""Floor, footwells, seats, pedals and mirrors for the hand-sculpted classics."""
import numpy as np

from cabin_parts import box, spline, tube, turn

CHROME, PLASTIC, LEATHER, FABRIC, METAL = 7, 91, 90, 94, 93


def soup(ck, mesh, surf, uv, k=1.):
    """Loose triangles into a CkMesh, their texture laid flat over the piece."""
    q, n = mesh
    n = np.broadcast_to(n, q.shape).reshape(-1, 3); p = q.reshape(-1, 3)
    lo, size = p.min(0), np.maximum(np.ptp(p, 0), 1e-6); a, b = np.argsort(-size)[:2]
    u0, v0, u1, v1 = uv
    t = np.stack([u0 + (u1 - u0) * (.04 + .92 * k * (p[:, a] - lo[a]) / size[a]), v0 + (v1 - v0) * (.04 + .92 * k * (p[:, b] - lo[b]) / size[b])], -1)
    ck._append(p, np.arange(len(p)).reshape(-1, 3), t, surf, nrm=n)


def grid(f, us, vs):
    return np.array([[f(u, v) for v in vs] for u in us], float)


def seat(ck, x, y, z, w, uv, tilt=.22, back=.50, depth=.50, piping=None):
    """Pleated leather bucket: cushion top at y, backrest foot at z."""
    piping = piping or uv
    soup(ck, turn(box(w, .15, depth, .05, 7), (x, y - .085, z - depth / 2), .06), LEATHER, uv)
    up = np.array([0, np.cos(tilt), np.sin(tilt)]); out = np.array([0, np.sin(tilt), -np.cos(tilt)])
    mid = np.array([x, y - .02, z + .055]) + up * back / 2
    soup(ck, turn(box(w * .98, back, .12, .05, 7), mid, tilt), LEATHER, uv)
    n = 7; step = w * .74 / n
    for k in range(n):
        o = np.array([(k - (n - 1) / 2) * step, 0, 0])
        a = [np.array([x, y - .004 + .06 * s * (depth - .1) + .002, z - .05 - s * (depth - .12)]) + o for s in np.linspace(0, 1, 5)]
        soup(ck, tube(a, step * .50, 10, flat=.42), LEATHER, uv, .35)
        b = [mid + out * .056 + up * back * s + o for s in np.linspace(-.40, .38, 5)]
        soup(ck, tube(b, step * .50, 10, flat=.42), LEATHER, uv, .35)
    for s in (-1, 1):       # side bolsters
        soup(ck, tube([[x + s * w * .435, y + .010, z - .03], [x + s * w * .44, y + .026, z - depth * .5], [x + s * w * .43, y + .012, z - depth + .04]], .036, 14), LEATHER, uv, .5)
        soup(ck, tube([mid + out * .046 + up * back * t + [s * w * .425, 0, 0] for t in (-.42, 0, .40)], .034, 14), LEATHER, uv, .5)


def tub(ck, wall, foot, floor, z0, z1, dash, carpet, trim, seats, tunnel=.13, crown=.21, pedals=-.36, nose=.54):
    """Close the cabin below the dash and doors.

    wall(z): half width at the foot of the door cards; foot: their height.
    z0, z1: toe board and rear wall. dash: (y, z) of the lower dash edge.
    seats: (x, cushion height, z of the backrest, width) for each seat."""
    zs = np.linspace(z0, z1, 22); door = dash[1] - .06
    half = lambda z: float(np.interp(z, [z0, door - .10, door], [nose, wall(door) - .03, wall(door) + .004])) if z < door else wall(z) + .004
    ck.add_grid(grid(lambda z, u: [u * half(z), floor, z], zs, np.linspace(-1, 1, 25)), FABRIC, uv_box=carpet, flip=True)
    top = lambda z: dash[0] + .05 if z < door + .02 else foot + .03
    for s in (-1, 1):
        ck.add_grid(grid(lambda z, v: [s * half(z), floor + v * (top(z) - floor), z], zs, np.linspace(0, 1, 6)), FABRIC, uv_box=carpet, flip=s > 0)
        ck.add_tube([[s * (half(z) - .008), foot + .012, z] for z in np.linspace(door + .03, z1, 9)], .006, CHROME, segs=8)
    # sloping toe board, bulkhead, and the dark underside of the scuttle
    prof = [(floor, z0 + .20), (floor + .10, z0 + .06), (floor + .20, z0), (dash[0] + .05, z0 + .01), (dash[0] + .05, dash[1] - .03), (dash[0] - .004, dash[1] - .004)]
    ck.add_grid(grid(lambda p, u: [u * (half(p[1]) + .02), p[0], p[1]], prof, np.linspace(-1, 1, 15)), FABRIC, uv_box=carpet, flip=False)
    ck.add_grid(grid(lambda y, u: [u * (wall(z1) + .02), y, z1 + (y - floor) * .12], np.linspace(floor, foot + .42, 6), np.linspace(-1, 1, 15)), FABRIC, uv_box=carpet, flip=True)
    if tunnel:
        w = lambda z: tunnel * float(np.interp(z, [z0, z0 + .5, z1], [1.25, 1., .95]))
        ck.add_grid(grid(lambda z, u: [u * w(z), floor + crown * np.cos(u * np.pi / 2) ** .6, z], np.linspace(z0 + .02, z1, 18), np.linspace(-1, 1, 21)), FABRIC, uv_box=carpet, flip=True)
    for x, y, z, sw in seats:
        soup(ck, turn(box(sw * .82, max(y - .14 - floor, .03), .40, .008, 3), (x, (y - .14 + floor) / 2, z - .25)), PLASTIC, trim)
        seat(ck, x, y, z, sw, ck.hide)
        # ribbed rubber mat with a bright edge in front of each seat
        a = z0 + .24; b = z - .58
        if b - a > .12:
            m = min(x + .19, half(a) - .02) if x > 0 else max(x - .19, -half(a) + .02); m = abs(m) - abs(x)
            soup(ck, turn(box(2 * m, .010, b - a, .004, 3), (x, floor + .007, (a + b) / 2)), PLASTIC, trim)
            for t in np.linspace(-.85, .85, 9): ck.add_tube([(x + t * m, floor + .013, a + .02), (x + t * m, floor + .013, b - .02)], .0035, PLASTIC, segs=6, uv_box=trim)
    for x, w, h, dy in ((pedals - .115, .062, .052, .17), (pedals, .070, .052, .17), (pedals + .115, .046, .125, .11)):
        at = np.array([x, floor + dy, z0 + .125])
        soup(ck, turn(box(w, h, .014, .005, 4), at, -.45), PLASTIC, trim)
        e = np.array([[-w / 2, -h / 2, .004], [w / 2, -h / 2, .004], [w / 2, h / 2, .004], [-w / 2, h / 2, .004], [-w / 2, -h / 2, .004]])
        ck.add_tube(turn((e[None], e[None]), at, -.45)[0][0], .0028, CHROME, segs=6)
        ck.add_tube([at + [0, 0, -.006], at + [0, .16, -.045], [x, dash[0] + .02, z0 + .05]], .0065, METAL, segs=8)


def mirror(ck, at, outline, yaw=0., pitch=0., surf=24, depth=.018, lip=.0032, shell=CHROME, uv=(.55, .05, .95, .2), bulge=1.):
    """Mirror whose live glass is cut to the shape of its housing.

    outline: closed loop of (x, y) round the glass, seen from the driver."""
    e = np.asarray(outline, float)
    if np.allclose(e[0], e[-1]): e = e[:-1]
    if np.sum(e[:, 0] * np.roll(e[:, 1], -1) - np.roll(e[:, 0], -1) * e[:, 1]) < 0: e = e[::-1]
    loop = np.vstack([e, e[:1]]); lo, hi = e.min(0), e.max(0); r = np.linalg.norm(loop, axis=1, keepdims=True)
    put = lambda p: turn((np.asarray(p, float)[None], np.zeros((1, len(p), 3))), at, pitch, yaw)[0][0]
    flat = lambda q, z: np.column_stack([q, np.full(len(q), z)])
    # glass, a hair inside the rolled rim
    pts = put(flat(np.vstack([[0, 0], e]), 0.)); t = (np.vstack([[0, 0], e]) - lo) / (hi - lo)
    tris = np.array([(0, k + 1, (k + 1) % len(e) + 1) for k in range(len(e))])
    ck._append(pts, tris, .04 + .92 * t, surf, smooth=False)
    ck.add_tube(put(flat(loop * (1 + lip * .6 / r), .0008)), lip, shell, segs=10, uv_box=uv)
    # domed back
    rows = [put(flat(loop * (1 + lip / r) * np.cos(a) ** .55 if a < 1.5 else loop * .001, -.001 - depth * np.sin(a) * bulge)) for a in np.linspace(0, np.pi / 2, 9)]
    ck.add_grid(np.array(rows), shell, uv_box=uv, flip=False)
    return put([[0, 0, -depth * bulge]])[0]


def disc(r, n=40):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); return np.column_stack([r * np.cos(a), r * np.sin(a)])


def slab(w, h, r, n=7):
    """Rounded rectangle."""
    out = []
    for cx, cy, q in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
        a = np.linspace(0, np.pi / 2, n) + q * np.pi / 2
        out.append(np.column_stack([cx * (w / 2 - r) + r * np.cos(a), cy * (h / 2 - r) + r * np.sin(a)]))
    return np.concatenate(out)

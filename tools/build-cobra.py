#!/usr/bin/env python3
"""Procedural 3D generator for the 1965 Cobra 427 S/C.

Generates:
  - models/shelby-cobra.car and -lite.car
  - models/shelby-cobra-cockpit.bin and .webp
  - tools/previews/shelby-cobra.png and -lite.png

Game space: +x right, +y up from ground (y=0), -z nose (forward), +z tail.
The skin itself lives in cobra_body.py.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import cobra_body as body  # noqa: E402
import preview_car  # noqa: E402
from car_sculpt import (  # noqa: E402
    AMBER, ATLAS_UV, CHROME, CREAM, DISC, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL,
    PAINT, TAIL, TRIM_BLACK, TRIM_TAN, TYRE,
    CkMesh, add_pleated_seat, make_classic_atlas, rot_matrix, smoothstep, write_cockpit_pack,
)
from coachwork import CLEAR, MeshBuilder, Probe, Sheet, end_round, grid_sheet, loop, number_plate, shut_lines, sweep, turn, write_car  # noqa: E402

Z_FRONT, Z_REAR = body.AXLE_F, body.AXLE_R
HALF_TRACK = 0.715
R_WHEEL = body.HUB_Y
R_RIM = 0.195
WHEEL_W = 0.225

EYE = (-0.345, 0.990, 0.160)
WHEEL_CENTER = (-0.345, 0.790, -0.435)
WHEEL_PHI = -0.42

PROBE = Probe(body.build())
SCREEN = body.screen_grid(PROBE)
SCOOP = body.scoop_grid(PROBE)

def build_exterior(mb, lite=False):
    parts = []
    sheet = body.build(lite)
    for axle in (Z_FRONT, Z_REAR):
        _, sheet, edge = sheet.split(body.arch(axle))
        build_wheelhouse(mb, edge, axle)
    _, sheet, edge = sheet.split(body.mouth)
    build_mouth(mb, edge, lite)
    deep, sheet, edge = sheet.split(body.cooler)
    parts.append((deep, MATTE_BLACK))
    _, sheet, edge = sheet.split(body.vent)
    build_vent(mb, edge)
    _, sheet, edge = sheet.split(body.cabin)
    build_coaming(mb, edge)
    lens, sheet, edge = sheet.split(body.lamp)
    build_headlamp(mb, edge)
    if not lite:
        rho = np.hypot(lens.P[:, 0] - body.LAMP[0], lens.P[:, 1] - body.LAMP[1]) / body.LAMP[2]
        lens.P = lens.P + lens.N * (.022 * np.clip(1 - rho ** 2, 0, 1))[:, None]
        lens.N = lens.N + np.stack([(lens.P[:, 0] - body.LAMP[0]) * 5, (lens.P[:, 1] - body.LAMP[1]) * 5, 0 * rho], 1)
        lens.N /= np.linalg.norm(lens.N, axis=1, keepdims=True)
        parts.append((lens, CLEAR))
    under, sheet, _ = sheet.split(lambda P: P[:, 1] - .188)
    parts.append((under, MATTE_BLACK))
    sheet = shut_lines(sheet, (body.door, body.bonnet, body.boot), .0034 if lite else .0026, parts)

    # Twin racing stripes are cut from the same surface, so they follow every curve.
    band, sheet, _ = sheet.split(body.stripe)
    parts.append((band, CREAM))
    half = SCOOP[:, SCOOP.shape[1] // 2:]
    scoop = grid_sheet(half)
    if (scoop.N[:, 1] < 0).mean() > .5:
        scoop = Sheet(scoop.P, -scoop.N, scoop.T)
    band, rest, _ = scoop.split(body.stripe)
    parts += [(band, CREAM), (rest, PAINT), (sheet, PAINT)]

    build_scoop(mb)
    build_front(mb)
    build_tail(mb)
    build_pipes(mb)
    build_hoop_and_mirrors(mb)
    build_windshield(mb, lite)
    build_cabin(mb)
    return parts

def build_wheelhouse(mb, edge, axle):
    """Rolled lip, then a dark barrel and inner wall around the wheel."""
    tuck = lambda P: P - [.010, 0, 0]
    back = lambda P: np.stack([np.minimum(P[:, 0], .44), P[:, 1], P[:, 2]], 1)
    centre = lambda P: np.stack([0 * P[:, 0] + .44, 0 * P[:, 0] + .30, 0 * P[:, 0] + axle], 1)
    outer = edge[0][(edge[0][:, :, 0] > .4405).any(1)]
    sweep(mb, (outer, None), [tuck], PAINT)
    sweep(mb, (tuck(outer.reshape(-1, 3)).reshape(-1, 2, 3), None), [back, centre], MATTE_BLACK)

def build_mouth(mb, edge, lite):
    """Rolled intake with the radiator set well back behind a fine mesh."""
    cy, rx, ry = body.MOUTH
    push = lambda dz, k: (lambda P: np.stack([P[:, 0] * k, cy + (P[:, 1] - cy) * k, P[:, 2] + dz], 1))
    flat = lambda P: np.stack([P[:, 0] * 0, P[:, 1] * 0 + cy, P[:, 2] * 0 - 1.70], 1)
    sweep(mb, edge, [push(.014, .985), push(.050, .955)], PAINT)
    inside = push(.050, .955)(push(.014, .985)(edge[0].reshape(-1, 3))).reshape(-1, 2, 3)
    sweep(mb, (inside, None), [lambda P: np.stack([P[:, 0] * .95, cy + (P[:, 1] - cy) * .95, 0 * P[:, 2] - 1.72], 1), flat], MATTE_BLACK)
    face = -1.775
    reach = lambda k: (1 - min(1, abs(k)) ** 2.3) ** (1 / 2.3) * .93
    for x in np.linspace(-.30, .30, 13 if lite else 31):
        h = ry * reach(x / rx)
        mb.add_box((x, cy, face), (.0013, h, .003), METAL)
    for y in np.linspace(-.105, .105, 5 if lite else 11):
        w = rx * reach(y / ry)
        mb.add_box((0, cy + y, face - .003), (w, .0013, .003), METAL)

def build_headlamp(mb, edge):
    x, y, r = body.LAMP
    ring = loop(edge, (0, 1), (x, y), full=False, step=2)
    mid = ring[:-1].mean(0)
    u = ring - mid
    n = np.cross(u[len(u) // 4], u[0]); n /= np.linalg.norm(n); n *= -np.sign(n[2])   # faces forward
    n = -n if n[2] > 0 else n
    mb.add_tube(ring + n * .004, .0110, CHROME, segs=12, closed_ends=False, mirror_x=True)
    mb.add_grid(np.stack([mid + u * k - n * d for k, d in ((.97, .004), (.90, .020), (.66, .038), (.36, .047), (.02, .050))]),
                CHROME, mirror_x=True)
    mb.add_ellipsoid(mid - n * .030, (.040, .040, .022), HEADLAMP, nu=10, nv=20, mirror_x=True)
    # Small round indicator under each lamp.
    (p,), (m,) = PROBE.on_front(.565, .428)
    tilt = (np.arcsin(m[1]), -np.arctan2(m[0], -m[2]), 0.)
    disc(mb, p, m, .034, CHROME, AMBER, tilt)

def disc(mb, p, n, r, rim, lens, rot):
    """Round lamp in a bright ring, lying on the skin and facing along n."""
    a = np.cross(n, [0, 1, 0]); a /= np.linalg.norm(a); b = np.cross(a, n)
    th = np.linspace(0, 2 * np.pi, 25)
    ring = lambda k, d: p + n * d + r * k * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
    mb.add_tube(ring(1, .004), r * .16, rim, segs=10, closed_ends=False, mirror_x=True)
    dome = np.stack([ring(k, .004 + .016 * np.sqrt(1 - min(k, .97) ** 2)) for k in (.97, .86, .68, .45, .22, .01)])
    mb.add_grid(dome, lens, flip=True, mirror_x=True)

def build_vent(mb, edge):
    """Wing vent: folded edge, dark duct and slanted alloy louvres."""
    z0, z1, y0, y1 = body.VENT
    cy, cz = (y0 + y1) / 2, (z0 + z1) / 2
    inn = lambda d, k: (lambda P: np.stack([P[:, 0] - d, cy + (P[:, 1] - cy) * k, cz + (P[:, 2] - cz) * k], 1))
    sweep(mb, edge, [inn(.012, .99)], PAINT)
    lip = inn(.012, .99)(edge[0].reshape(-1, 3)).reshape(-1, 2, 3)
    sweep(mb, (lip, None), [inn(.09, 1.), lambda P: np.stack([0 * P[:, 0] + .66, 0 * P[:, 1] + cy, 0 * P[:, 2] + cz], 1)], MATTE_BLACK)
    for t in (.16, .39, .62, .85):
        ys = np.linspace(y0 + .010, y1 - .010, 8)
        zs = z0 + (z1 - z0) * t + .10 * (ys - y0)
        p, _ = PROBE.on_side(ys, zs)
        front, rear = p + [-.034, 0, -.012], p + [-.005, 0, .012]
        mb.add_grid(np.stack([front, rear]), METAL, mirror_x=True)
        mb.add_grid(np.stack([front, rear]) - [.003, 0, 0], METAL, flip=True, mirror_x=True)
        mb.add_tube(rear, .0026, METAL, segs=6, mirror_x=True)

def build_coaming(mb, edge):
    """Leather roll around the cockpit, then trimmed walls to the floor."""
    cz = body.CABIN_Z
    pull = lambda k, dy: (lambda P: np.stack([P[:, 0] * k, P[:, 1] + dy, cz + (P[:, 2] - cz) * k], 1))
    ring = loop(edge, (0, 2), (0, cz), step=2)
    mb.add_tube(ring + [0, .001, 0], .0115, TRIM_BLACK, segs=10, closed_ends=False)
    sweep(mb, (edge[0], None), [pull(.965, -.030), pull(.985, -.20),
                               lambda P: np.stack([P[:, 0], P[:, 1] * 0 + .21, P[:, 2]], 1)], TRIM_BLACK)

def build_scoop(mb):
    """Dark throat, rolled lip and rivets of the bonnet scoop."""
    rim = SCOOP[0]
    floor, _ = PROBE.on_top(rim[:, 0], rim[:, 2])
    floor[:, 1] += .003
    mouth = np.stack([rim, (rim + floor) / 2, floor])
    mb.add_grid(mouth + [0, 0, .030], MATTE_BLACK)
    inner = np.stack([rim - [0, .004, 0], rim + [0, -.004, .030]])
    mb.add_grid(inner, MATTE_BLACK, flip=True)
    mb.add_tube(rim, .0055, PAINT, segs=8)
    for i in range(2, len(SCOOP) - 2, 3):
        for side in (0, -1):
            p = SCOOP[i, side]
            q, n = PROBE.on_top(p[0] + np.sign(p[0]) * .012, p[2])
            mb.add_ellipsoid(q[0] + n[0] * .001, (.0046, .0030, .0046), CHROME, nu=6, nv=8)

def jack_bar(mb, front):
    """Slim tube bumperettes: an upright loop on two arms each side."""
    z = body.NOSE - .050 if front else body.TAIL + .052
    s = -1 if front else 1
    x, y, w, h = (.245, .400, .050, .150) if front else (.270, .440, .050, .135)
    t = np.linspace(0, 2 * np.pi, 33)
    sq = lambda v: np.sign(v) * np.abs(v) ** .55
    loop_ = np.stack([x + w * sq(np.cos(t)), y + h * sq(np.sin(t)), np.full(33, z)], 1)
    mb.add_tube(loop_, .0125, CHROME, segs=12, closed_ends=False, mirror_x=True)
    for dy in (-.085, .085) if not front else (-.145,):
        mb.add_tube([(x, y + dy, z), (x, y + dy, z - s * .17)], .011, CHROME, segs=10, mirror_x=True)
    if front:
        bar = np.linspace(-x, x, 9)
        mb.add_tube(np.stack([bar, 0 * bar + y - h, 0 * bar + z], 1), .0125, CHROME, segs=12)

def build_front(mb):
    jack_bar(mb, True)
    # Enamel badge on the nose, above the mouth.
    (p,), (n,) = PROBE.on_front(0., .600)
    tilt = float(np.arcsin(n[1]))
    mb.add_ellipsoid(p + n * .002, (.024, .024, .005), CHROME, nu=8, nv=20, rot=(tilt, 0, 0))
    mb.add_ellipsoid(p + n * .005, (.019, .019, .004), GLOSS_BLACK, nu=8, nv=20, rot=(tilt, 0, 0))
    # Bonnet catches.
    for z in (-1.50, -.90):
        (q,), (m,) = PROBE.on_top(.335 if z < -1.2 else .385, z)
        mb.add_ellipsoid(q + m * .002, (.017, .005, .017), CHROME, nu=6, nv=14, mirror_x=True)

def build_tail(mb):
    jack_bar(mb, False)
    for y, tag in ((.585, TAIL), (.500, AMBER)):
        (p,), (n,) = PROBE.on_rear(.535, y)
        disc(mb, p, n, .036, CHROME, tag, None)
    # Plate on a small bracket with its own lamp.
    z = body.TAIL + .010
    mb.add_box((0, .432, z), (.186, .062, .005), CHROME)
    mb.add_box((0, .432, z + .003), (.180, .056, .005), CREAM)
    number_plate(mb, 'CSX 427', .432, z + .008)
    mb.add_ellipsoid((0, .512, z + .004), (.042, .012, .016), CHROME, nu=8, nv=16)
    (p,), (n,) = PROBE.on_rear(0., .625)
    mb.add_tube([p + [-.045, 0, .004], p + [-.030, 0, .024], p + [.030, 0, .024], p + [.045, 0, .004]], .006, CHROME, segs=8)
    # Flip-up racing filler on the right rear wing.
    (p,), (n,) = PROBE.on_top(.520, 1.40)
    side = np.cross(n, [0, 0, 1]); side /= np.linalg.norm(side)
    mb.add_cylinder(p - n * .006, p + n * .022, .060, .056, CHROME, segs=28)
    mb.add_cylinder(p + n * .020, p + n * .032, .046, .040, CHROME, segs=28)
    mb.add_tube([p + n * .030 - side * .060, p + n * .042, p + n * .030 + side * .072], .0065, CHROME, segs=8)
    for k in range(8):
        a = k * np.pi / 4
        back = np.cross(side, n)
        q = p + (side * np.cos(a) + back * np.sin(a)) * .068
        mb.add_ellipsoid(q + n * .001, (.004, .003, .004), CHROME, nu=5, nv=8)

def smooth_path(points, n):
    from scipy.interpolate import CubicSpline
    p = np.array(points, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .5)]
    return CubicSpline(t, p)(np.linspace(0, t[-1], n))

def build_pipes(mb):
    """Four headers a side sweep out of the wing into one long side pipe."""
    for i, z in enumerate((-.700, -.625, -.550, -.475)):
        y = .345 - .012 * i
        (p,), _ = PROBE.on_side(y, z)
        path = smooth_path([p + [-.06, .006, -.01], p + [.012, 0, 0], [.872, y - .050, z + .050],
                            [.880, .252, z + .125 - i * .012], [.880, .244, -.260]], 20)
        mb.add_tube(path, .0205, CHROME, segs=12, mirror_x=True)
    zs = np.array([-.300, -.235, -.180, .30, .50, .60, .665])
    r = np.array([.040, .050, .0505, .0505, .0500, .040, .0385])
    x = np.array([.880, .882, .882, .882, .884, .894, .912])
    mb.add_tube(np.stack([x, np.full(7, .243), zs], 1), r, CHROME, segs=20, mirror_x=True)
    mb.add_tube([(.908, .243, .648), (.9135, .243, .667)], .031, MATTE_BLACK, segs=16, mirror_x=True)
    for z in (-.12, .42):
        mb.add_tube([(.790, .250, z), (.870, .246, z)], .010, MATTE_BLACK, segs=8, mirror_x=True)
        th = np.linspace(0, 2 * np.pi, 21)
        mb.add_tube(np.stack([.882 + .052 * np.cos(th), .243 + .052 * np.sin(th), 0 * th + z], 1), .0045, METAL, segs=6,
                    closed_ends=False, mirror_x=True)

def build_hoop_and_mirrors(mb):
    th = np.linspace(0, np.pi, 25)
    cx, half, z = -.345, .200, .600
    (base,), _ = PROBE.on_top(cx, z)
    y0 = base[1] - .02
    hoop = np.stack([cx + half * np.sign(np.cos(th)) * np.abs(np.cos(th)) ** .62,
                     y0 + .345 * np.sin(th) ** .62, np.full(25, z)], 1)
    mb.add_tube(hoop, .0225, CHROME, segs=14)
    (foot,), _ = PROBE.on_top(cx + .10, 1.02)
    mb.add_tube([(cx + .02, y0 + .335, z + .006), foot - [0, .01, 0]], .0195, CHROME, segs=12)
    for x, zz in ((cx - half, z), (cx + half, z), (foot[0], 1.02)):
        (p,), _ = PROBE.on_top(x, zz)
        mb.add_ellipsoid(p, (.038, .008, .038), CHROME, nu=8, nv=18)
    (foot,), _ = PROBE.on_top(-.700, -.60)
    head = foot + [-.035, .095, 0]
    mb.add_tube([foot, foot + [-.010, .055, 0], head], [.008, .006, .006], CHROME, segs=10)
    mb.add_ellipsoid(foot, (.016, .005, .020), CHROME, nu=8, nv=14)
    mb.add_ellipsoid(head, (.050, .050, .030), CHROME, nu=14, nv=22)
    mb.add_ellipsoid(head + [0, 0, .023], (.043, .043, .008), METAL, nu=8, nv=20)

def build_windshield(mb, lite):
    ws = SCREEN
    if not lite:
        mb.add_grid(ws, CLEAR)
    mb.add_tube(ws[0], .0090, CHROME, segs=10)
    mb.add_tube(ws[-1], .0100, CHROME, segs=10)
    for side in (0, -1):
        foot = ws[0, side] - (ws[-1, side] - ws[0, side]) * .18
        mb.add_tube(np.vstack([foot, ws[:, side]]), .0125, CHROME, segs=12, aspect=(.8, 1.1))
    mid = len(ws[0]) // 2
    for i, j in ((4, 13), (19, 28)):
        off = np.array([0, .004, -.011])
        root, tip = ws[0, i] + off, ws[1, j] + off
        mb.add_tube([root, (root + tip) / 2 + [0, .004, -.003], tip], .0032, CHROME, segs=6)
        mb.add_tube(np.linspace(ws[1, i] + off, ws[1, j + 2] + off, 8), .0030, MATTE_BLACK, segs=6)
    # Wind wings hinged on the side posts.
    for side, s in ((0, -1), (-1, 1)):
        a, b = ws[1, side] + [s * .006, 0, .012], ws[-2, side] + [s * .006, 0, .012]
        c, d = b + [s * .022, -.050, .150], a + [s * .022, .010, .215]
        if not lite:
            mb.add_quad(a, b, c, d, CLEAR)
        mb.add_tube([a, b, c, d, a], .0040, CHROME, segs=6)
    top = ws[-1, mid]
    mb.add_tube([ws[0, mid] + [0, .004, .020], top + [0, -.130, .012]], .0050, CHROME, segs=8)
    mb.add_ellipsoid(top + [0, -.118, .014], (.072, .021, .011), CHROME, nu=10, nv=20)

def build_cabin(mb):
    mb.add_box((0.0, 0.200, -0.04), (0.61, 0.030, 0.60), TRIM_BLACK, subdiv=(8, 8))
    tun_u = np.linspace(-1.0, 1.0, 11)
    tun = np.array([np.stack([tun_u * .130, .23 + .20 * np.cos(tun_u * np.pi / 2) ** .75, 0 * tun_u + z], 1)
                    for z in np.linspace(-.64, .54, 12)])
    mb.add_grid(tun, TRIM_BLACK, flip=True)
    mb.add_box((0.0, 0.48, -0.635), (0.61, 0.27, 0.02), TRIM_BLACK, subdiv=(6, 4))
    # Crinkle dash with round instruments.
    xs = np.linspace(-.60, .60, 25)
    top, _ = PROBE.on_top(xs, np.full(25, -.632))
    lip = top + [0, -.012, .012]
    roll = lip + [0, -.004, .060]
    face = roll + [0, -.030, .010]
    low = face + [0, -.115, -.010]
    mb.add_grid(np.stack([top, lip, roll, face, low]), TRIM_BLACK)
    dash = lambda x: face[np.argmin(np.abs(xs - x))]
    for gx, dy, rg in ((-.435, -.050, .043), (-.262, -.050, .043), (-.150, -.042, .025), (-.075, -.042, .025),
                       (0., -.042, .025), (.075, -.042, .025)):
        c = dash(gx); c = np.array([gx, c[1] + dy, c[2]])
        mb.add_cylinder(c + [0, 0, -.01], c + [0, 0, .006], rg, rg, CHROME, segs=20)
        mb.add_cylinder(c + [0, 0, .004], c + [0, 0, .008], rg * .85, rg * .85, MATTE_BLACK, segs=20)
        mb.add_box(c + [rg * .25, rg * .2, .009], (rg * .42, .0012, .0008), CREAM, rot_z=.7)
    wc = np.array(WHEEL_CENTER)
    R = rot_matrix(rx=WHEEL_PHI)
    put = lambda p: np.asarray(p, float) @ R.T + wc
    mb.add_cylinder(put([0, 0, -.22]), wc, .019, .017, TRIM_BLACK, segs=10)
    th = np.linspace(0, 2 * np.pi, 40)
    mb.add_tube(put(np.stack([.185 * np.cos(th), .185 * np.sin(th), 0 * th], 1)), .0105, TRIM_TAN, segs=12, closed_ends=False)
    for deg in (20., 160., -90.):
        a = np.radians(deg)
        mb.add_tube([wc, put([.180 * np.cos(a), .180 * np.sin(a), 0])], [.016, .010], CHROME, segs=8, aspect=(1., .35))
    mb.add_ellipsoid(put([0, 0, .010]), (.030, .030, .010), GLOSS_BLACK, nu=8, nv=16, rot=(WHEEL_PHI, 0, 0))
    mb.add_cylinder((0., .42, -.34), (0., .59, -.40), .0065, .0055, CHROME, segs=8)
    mb.add_ellipsoid((0., .605, -.405), (.019, .019, .019), GLOSS_BLACK, nu=8, nv=12)
    add_pleated_seat(mb, -.315, .325, .255, width=.43, depth=.44, back_h=.48, recline=.22, leather_m=TRIM_BLACK, mirror_x=True)

def build_wheel(lite=False):
    """Cast six-window racing wheel with a three-eared spinner."""
    mb = MeshBuilder()
    hw = WHEEL_W / 2
    turn(mb, [(-hw * .84, R_RIM), (-hw * .97, R_RIM + .012), (-hw, R_RIM + .050), (-hw * .985, R_RIM + .092), (-hw * .90, R_WHEEL - .014),
              (-hw * .74, R_WHEEL - .003), (-hw * .40, R_WHEEL), (-hw * .36, R_WHEEL - .006), (-hw * .30, R_WHEEL - .006), (-hw * .26, R_WHEEL),
              (hw * .26, R_WHEEL), (hw * .30, R_WHEEL - .006), (hw * .36, R_WHEEL - .006), (hw * .40, R_WHEEL),
              (hw * .74, R_WHEEL - .003), (hw * .90, R_WHEEL - .014), (hw * .985, R_RIM + .092), (hw, R_RIM + .050),
              (hw * .97, R_RIM + .012), (hw * .84, R_RIM)], TYRE, segs=28 if lite else 48)
    mb.add_cylinder((-hw * .60, 0, 0), (-.004, 0, 0), R_RIM * .80, R_RIM * .80, DISC, segs=32)
    turn(mb, [(-hw * .84, R_RIM - .006), (-.010, R_RIM - .014), (.006, R_RIM - .018)], MATTE_BLACK)
    turn(mb, [(.004, R_RIM - .024), (hw * .80, R_RIM - .010), (hw * .88, R_RIM - .006), (hw * .92, R_RIM + .002), (hw * .88, R_RIM + .009), (hw * .80, R_RIM + .006)], CHROME)
    # Dished face with rounded windows, each with a thick cast edge.
    rr, aa = np.linspace(.040, R_RIM - .018, 9 if lite else 16), np.linspace(0, 2 * np.pi, 61 if lite else 97)
    dish = lambda r: .034 - .030 * smoothstep(.060, .165, r)
    g = np.array([np.stack([np.full(len(aa), dish(r)), r * np.sin(aa), r * np.cos(aa)], 1) for r in rr])
    disc_ = grid_sheet(g)
    if disc_.N[:, 0].mean() < 0:
        disc_ = Sheet(disc_.P, -disc_.N, disc_.T)

    def windows(P):
        r, a = np.hypot(P[:, 1], P[:, 2]), np.arctan2(P[:, 1], P[:, 2])
        a = (a + np.pi / 6) % (np.pi / 3) - np.pi / 6
        x, y = r * np.sin(a), r * np.cos(a)
        half = .020 + .019 * np.clip((y - .085) / .070, 0, 1)
        return np.hypot(np.maximum(np.abs(x) - half + .015, 0), np.maximum(np.abs(y - .121) - .036 + .015, 0)) - .015 \
            + np.minimum(np.maximum(np.abs(x) - half, np.abs(y - .121) - .036) + .015, 0)
    _, face, edge = disc_.split(windows)
    mb._append_part(face.P, face.T, METAL, normals=face.N)
    pts = edge[0].reshape(-1, 3)
    cast = np.concatenate([pts, pts - [.026, 0, 0]])
    i = np.arange(len(edge[0])) * 2; o = len(pts)
    tris = np.concatenate([np.stack([i, i + 1, i + 1 + o], 1), np.stack([i, i + 1 + o, i + o], 1)])
    key, inv = np.unique(np.round(cast, 5), axis=0, return_inverse=True)
    tris = inv.ravel()[tris]
    mb._append_part(key, np.concatenate([tris, tris[:, ::-1]]), METAL, smooth=False)
    turn(mb, [(.030, .058), (.044, .054), (.054, .046), (.056, .036)], METAL, segs=36)
    # Knock-off spinner.
    turn(mb, [(.050, .040), (.068, .036), (.080, .026), (.086, .012), (.087, .001)], CHROME, segs=28)
    for k in range(3):
        a = k * 2 * np.pi / 3 + .3
        d = np.array([0, np.sin(a), np.cos(a)])
        mb.add_tube([d * .018 + [.066, 0, 0], d * .050 + [.074, 0, 0], d * .084 + [.086, 0, 0]], [.015, .012, .006], CHROME, segs=10, aspect=(1., .6))
    return mb.build()

def build_cobra_cockpit(outdir):
    CK_PAINT, CK_DIALS, CK_MIRROR, CK_WING, CK_SCREEN, CK_SIDE = 18, 20, 24, 25, 26, 27
    CK_CHROME, CK_BLACK_GLOSS, CK_BILLET, CK_STRIPE = 7, 5, 79, 34
    CK_LEATHER, CK_PLASTIC, CK_GLOSS, CK_METAL, CK_FABRIC = 90, 91, 92, 93, 94

    sheet = make_classic_atlas(seed=1965, size=512, leather_rgb=(0.45, 0.25, 0.13))
    cabin, wheel, glass = CkMesh(), CkMesh(), CkMesh()

    # The same bonnet, stripes and wings as the outside, from scuttle to lamps.
    z_h = np.linspace(-1.90, -0.640, 44)
    reach = (body.WIDTH(z_h) - 0.030) * end_round(z_h - body.NOSE, .66, 2.15)
    a, b = body.STRIPE
    for x0, x1, n, surf in ((-1., -b, 19, CK_PAINT), (-b, -a, 7, CK_STRIPE), (-a, a, 4, CK_PAINT), (a, b, 7, CK_STRIPE), (b, 1., 19, CK_PAINT)):
        strip = np.zeros((len(z_h), n, 3))
        for i, z in enumerate(z_h):
            lo, hi = (np.sign(v) * reach[i] if abs(v) == 1. else v for v in (x0, x1))
            strip[i], _ = PROBE.on_top(np.linspace(lo, hi, n), z)
        cabin.add_grid(strip, surf, flip=True)
    for k in range(SCOOP.shape[1] - 1):
        mid = abs(SCOOP[0, k, 0] + SCOOP[0, k + 1, 0]) / 2
        cabin.add_grid(SCOOP[:, k:k + 2], CK_STRIPE if mid > a else CK_PAINT, flip=True)
    # Padded lip that rolls from the scuttle edge down behind the dash top.
    xs = np.linspace(-0.640, 0.640, 41)
    edge, _ = PROBE.on_top(xs, np.full(41, -0.645))
    lip = np.stack([edge + [0, dy, dz] for dy, dz in ((-.004, 0.), (.006, .010), (.007, .022), (-.003, .034), (-.030, .038), (-.085, .030))])
    cabin.add_grid(lip, CK_PLASTIC, uv_box=ATLAS_UV["vinyl_black"], flip=True)

    # Door tops, padded coaming and door cards
    z_dc = np.linspace(-0.70, 0.54, 16)
    coam = np.zeros((len(z_dc), 5, 3))
    for i, z in enumerate(z_dc):
        w = body.WIDTH(z)
        skin_, _ = PROBE.on_top(np.array([w - .020, w - .085, .640]), z)
        coam[i, :3] = skin_
        coam[i, 3:] = skin_[2] + [-.026, .006, 0], (.600, .30, z)
    cabin.add_grid(coam[:, :3], CK_PAINT, flip=True, mirror_x=True)
    cabin.add_grid(coam[:, 2:], CK_PLASTIC, uv_box=ATLAS_UV["vinyl_black"], flip=True, mirror_x=True)
    cabin.add_box((-0.605, 0.66, -0.35), (0.008, 0.010, 0.048), CK_CHROME, mirror_x=True)

    # Contoured 1965 Shelby 427 S/C crinkle-black dashboard with subtle curved wrap & padded roll
    xs_d = np.linspace(-0.66, 0.66, 32)
    ys_d = np.linspace(0.595, 0.792, 10)
    dash_g = np.zeros((len(ys_d), len(xs_d), 3), dtype=np.float64)
    for j, y in enumerate(ys_d):
        t = (y - 0.595) / (0.792 - 0.595)
        dash_g[j, :, 0] = xs_d
        dash_g[j, :, 1] = y - 0.014 * (xs_d / 0.66) ** 2
        dash_g[j, :, 2] = -0.576 - 0.044 * (xs_d / 0.66) ** 2 - 0.018 * t
    cabin.add_grid(dash_g, CK_PLASTIC, uv_box=ATLAS_UV["vinyl_black"], flip=False)

    pad_x = np.linspace(-0.67, 0.67, 30)
    pad_u = np.linspace(0.0, np.pi, 12)
    pad_g = np.zeros((len(pad_x), len(pad_u), 3), dtype=np.float64)
    for i, x in enumerate(pad_x):
        arc_z = -0.044 * (x / 0.66) ** 2
        y_drop = -0.014 * (x / 0.66) ** 2
        pad_g[i, :, 0] = x
        pad_g[i, :, 1] = 0.792 + y_drop + 0.024 * np.sin(pad_u)
        pad_g[i, :, 2] = -0.715 + arc_z + 0.125 * (1.0 - np.cos(pad_u)) * 0.5
    cabin.add_grid(pad_g, CK_PLASTIC, uv_box=ATLAS_UV["vinyl_black"], flip=True)

    # Brushed billet instrument bezel strip + 7 classic Smiths chrome-bezel gauges!
    cabin.add_box((-0.14, 0.742, -0.588), (0.38, 0.062, 0.004), CK_METAL, uv_box=ATLAS_UV["brushed_alu"])
    # Primary 4-inch Speedometer & Reverse-Sweep 427 Tachometer pods
    for gx, u0, u1 in ((-0.415, 0.04, 0.44), (-0.275, 0.56, 0.96)):
        gz = -0.570
        cabin.add_dial_pod((gx, 0.745, gz), 0.044, -0.06, u0, u1, bezel_m=CK_CHROME, cup_m=CK_BLACK_GLOSS, rim_w=0.005)
    # Four 2-inch Smiths auxiliary gauges + center clock/voltmeter
    for gx, gy, u0, u1 in ((-0.165, 0.758, 0.42, 0.58), (-0.088, 0.758, 0.42, 0.58),
                           (-0.012, 0.758, 0.42, 0.58), (0.065, 0.758, 0.42, 0.58)):
        gz = -0.568
        cabin.add_dial_pod((gx, gy, gz), 0.024, -0.05, u0, u1, bezel_m=CK_CHROME, cup_m=CK_BLACK_GLOSS, rim_w=0.0038, segs=24)

    # Iconic Cobra toggle switch bank + red ignition button + amber/red warning lamps
    for tx in np.linspace(-0.155, 0.145, 7):
        tz = -0.572 - 0.044 * (tx / 0.66) ** 2
        cabin.add_ellipsoid((tx, 0.680, tz), (0.005, 0.005, 0.004), CK_CHROME)
        cabin.add_tube([(tx, 0.680, tz + 0.002), (tx, 0.685, tz + 0.016)], 0.0022, CK_CHROME, segs=6)
    cabin.add_ellipsoid((-0.205, 0.680, -0.576), (0.011, 0.011, 0.007), 77)  # Red starter button
    cabin.add_ellipsoid((-0.345, 0.778, -0.582), (0.0055, 0.0055, 0.004), 77)  # Ignition warning jewel

    # Passenger chrome grab rail + glovebox crease & latch
    cabin.add_tube([(0.20, 0.735, -0.582), (0.22, 0.735, -0.532), (0.50, 0.735, -0.532), (0.52, 0.735, -0.592)],
                   0.007, CK_CHROME, segs=10)
    cabin.add_box((0.36, 0.692, -0.584), (0.145, 0.042, 0.005), CK_PLASTIC, uv_box=ATLAS_UV["vinyl_black"])
    cabin.add_ellipsoid((0.235, 0.708, -0.578), (0.009, 0.009, 0.006), CK_CHROME)

    # Under-dash carpet bulkhead + transmission tunnel + forward-bent classic shifter
    cabin.add_quad((-0.66, 0.24, -0.60), (0.66, 0.24, -0.60), (0.66, 0.595, -0.58), (-0.66, 0.595, -0.58),
                   CK_FABRIC, uv_box=ATLAS_UV["carpet"])
    tun_z = np.linspace(-0.62, 0.44, 14)
    tun_u = np.linspace(-1.0, 1.0, 10)
    tun_g = np.zeros((len(tun_z), len(tun_u), 3), dtype=np.float64)
    for i, z in enumerate(tun_z):
        tun_g[i, :, 0] = tun_u * 0.132
        tun_g[i, :, 1] = 0.24 + 0.20 * np.cos(tun_u * np.pi / 2) ** 0.75
        tun_g[i, :, 2] = z
    cabin.add_grid(tun_g, CK_FABRIC, uv_box=ATLAS_UV["carpet"], flip=True)
    cabin.add_ellipsoid((0.0, 0.44, -0.34), (0.048, 0.030, 0.054), CK_PLASTIC, uv_box=ATLAS_UV["vinyl_black"])
    cabin.add_tube([(0.0, 0.44, -0.34), (0.0, 0.595, -0.40)], 0.0058, CK_CHROME, segs=10)
    cabin.add_ellipsoid((0.0, 0.608, -0.406), (0.019, 0.019, 0.019), 34)

    # The same low windscreen as the outside, with its clear wind wings
    ws = SCREEN
    glass.add_grid(ws, CK_SCREEN, uv_box=(0.04, 0.04, 0.96, 0.96))
    cabin.add_tube(ws[0], 0.009, CK_CHROME, segs=10)
    cabin.add_tube(ws[-1], 0.010, CK_CHROME, segs=10)
    for side, sgn in ((0, -1), (-1, 1)):
        cabin.add_tube(ws[:, side], 0.0125, CK_CHROME, segs=10)
        q0, q1 = ws[1, side] + [sgn * .006, 0, .012], ws[-2, side] + [sgn * .006, 0, .012]
        q2, q3 = q1 + [sgn * .022, -.050, .150], q0 + [sgn * .022, .010, .215]
        cabin.add_tube([q0, q1, q2, q3, q0], 0.004, CK_CHROME, segs=8)
        glass.add_quad(q0, q3, q2, q1, CK_SIDE, flip=(sgn < 0))

    # Dash-stalk chrome rearview mirror & driver fender wing mirror
    cabin.add_tube([(0.0, 0.808, -0.62), (0.0, 0.910, -0.595)], 0.0055, CK_CHROME, segs=10)
    cabin.add_box((0.0, 0.922, -0.592), (0.070, 0.020, 0.007), CK_CHROME)
    cabin.add_quad((-0.066, 0.906, -0.583), (0.066, 0.906, -0.583),
                   (0.066, 0.938, -0.583), (-0.066, 0.938, -0.583), CK_MIRROR, uv_box=(0.05, 0.05, 0.95, 0.95))

    (foot,), _ = PROBE.on_top(-.700, -.60)
    head = foot + [-.035, .095, 0]
    cabin.add_tube([foot, foot + [-.010, .055, 0], head], .0065, CK_CHROME, segs=10)
    cabin.add_ellipsoid(head, (.050, .050, .030), CK_CHROME)
    r = .033
    cabin.add_quad(head + [-r, -r, .033], head + [r, -r, .033], head + [r, r, .033], head + [-r, r, .033],
                   CK_WING, uv_box=(0.05, 0.05, 0.95, 0.95))

    # Authentic 1965 AC Cobra 3-spoke mahogany-rim slotted-aluminum steering wheel
    wheel.add_classic_wheel(
        (0.0, 0.0, 0.0), 0.0, rim_r=0.185, tube_r=0.0085,
        rim_m=CK_GLOSS, spoke_m=CK_BILLET, hub_m=CK_CHROME,
        rim_uv=ATLAS_UV["mahogany"], spoke_uv=ATLAS_UV["brushed_alu"],
        spoke_angles=(20.0, 160.0, -90.0), spoke_w=(0.032, 0.022),
        wire_spokes=False, horn_ring=False, emblem_m=77,
    )

    write_cockpit_pack(outdir, "shelby-cobra", cabin, wheel, glass, WHEEL_CENTER, WHEEL_PHI, sheet)

def main():
    outdir = os.path.join(ROOT, "models")
    prevdir = os.path.join(HERE, "previews")
    os.makedirs(prevdir, exist_ok=True)
    for suffix, lite in (("", False), ("-lite", True)):
        mb = MeshBuilder(lite)
        parts = build_exterior(mb, lite)
        path = os.path.join(outdir, f"shelby-cobra{suffix}.car")
        write_car(path, mb, parts, build_wheel(lite), HALF_TRACK, R_WHEEL, Z_REAR, Z_FRONT, body.TAIL + .06)
        preview_car.sheet(*preview_car.assemble(*preview_car.read_car(path)), os.path.join(prevdir, f"shelby-cobra{suffix}.png"))
    build_cobra_cockpit(outdir)

if __name__ == "__main__":
    main()

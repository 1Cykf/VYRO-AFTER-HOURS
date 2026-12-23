#!/usr/bin/env python3
"""Procedural 3D generator for the 1938 Mercedes-Benz 770K open tourer.

Generates:
  - models/mb-770k.car and -lite.car
  - models/mb-770k-cockpit.bin and .webp
  - tools/previews/mb-770k.png and -lite.png

The body and wing surfaces live in grosser_body.py.
"""
import os
import sys

import numpy as np
from scipy.interpolate import CubicSpline

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import grosser_body as body  # noqa: E402
import preview_car  # noqa: E402
from car_sculpt import (  # noqa: E402
    AMBER, ATLAS_UV, CHROME, CREAM, DISC, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL,
    PAINT, TAIL, TRIM_BLACK, TRIM_TAN, TYRE,
    CkMesh, add_pleated_seat, make_classic_atlas, rot_matrix, write_cockpit_pack,
)
from coachwork import CLEAR, MeshBuilder, Probe, add_mercedes_star, loop, number_plate, shut_lines, sweep, turn, write_car  # noqa: E402

Z_FRONT, Z_REAR = body.AXLE_F, body.AXLE_R
HALF_TRACK = 0.780
R_WHEEL = body.HUB_Y
R_RIM = 0.255
WHEEL_W = 0.200

EYE = (-0.370, 1.380, 0.080)
WHEEL_CENTER = (-0.370, 1.120, -0.440)
WHEEL_PHI = -0.36

PROBE = Probe(body.build())
SCREEN = body.screen_grid(PROBE)


from classic_tub import disc as circle, mirror, slab, tub  # noqa: E402


def build_exterior(mb, lite=False):
    parts = []
    sheet = body.build(lite)
    _, sheet, edge = sheet.split(body.cabin)
    build_coaming(mb, edge)
    under, sheet, _ = sheet.split(lambda P: P[:, 1] - .415)
    parts.append((under, MATTE_BLACK))
    shapes = [body.door(*d) for d in body.DOORS] + [body.bonnet, body.hinge, body.boot]
    sheet = shut_lines(sheet, shapes, .0036 if lite else .0028, parts)

    for front in (True, False):
        G = body.wing(front, *((40, 14) if lite else (120, 36)))
        parts.append((body.wing_sheet(G), PAINT))
        build_wing_underside(mb, G, front)
    parts.append((sheet, PAINT))

    build_boards(mb)
    build_radiator(mb, lite)
    build_bonnet_sides(mb, lite)
    build_lamps(mb, lite)
    build_bumpers(mb)
    build_spares(mb, lite)
    build_trim(mb)
    build_hood(mb)
    build_windshield(mb, lite)
    build_cabin(mb)
    return parts


def build_wing_underside(mb, G, front):
    """Rolled outer lip, dark lining, and the apron down to the chassis."""
    step = G[::2]
    lip = step[:, -1]
    mb.add_tube(lip, .0075, PAINT, segs=8, mirror_x=True)
    lining = step[:, ::3].copy()
    ctr = np.array([0, body.HUB_Y, Z_FRONT if front else Z_REAR])
    d = lining - ctr; d[..., 0] = 0
    lining -= d / np.linalg.norm(d, axis=-1, keepdims=True) * .012
    lining[..., 0] -= .006
    mb.add_grid(lining, MATTE_BLACK, mirror_x=True)
    mb.add_grid(lining, MATTE_BLACK, flip=True, mirror_x=True)
    if front:
        edge = step[:, 0]
        edge = edge[edge[:, 2] < -.95]
        w = np.minimum(body.WIDTH(edge[:, 2]) - .02, edge[:, 0] - .02)
        mid = np.stack([w + .02, edge[:, 1] - .07, edge[:, 2]], 1)
        low = np.stack([w, np.minimum(edge[:, 1] - .12, .46), np.maximum(edge[:, 2], -2.36)], 1)
        mb.add_grid(np.stack([edge, mid, low]), PAINT, mirror_x=True)
        mb.add_grid(np.stack([edge, mid, low]) + [.004, -.01, 0], MATTE_BLACK, flip=True, mirror_x=True)


def build_boards(mb):
    zs = np.linspace(-.62, .78, 29)
    y = body.BOARD_Y
    section = [(.66, y - .015), (.70, y), (.935, y), (.952, y - .012), (.952, y - .040), (.66, y - .046)]
    g = np.array([[(x, yy, z) for z in zs] for x, yy in section])
    mb.add_grid(g, PAINT, flip=True, mirror_x=True)
    # Ribbed rubber mat with a bright edge.
    xs = np.linspace(.735, .915, 37)
    rib = y + .0035 + .0035 * np.sign(np.sin(np.linspace(0, 18 * np.pi, 37) + .01))
    mb.add_grid(np.array([np.stack([xs, rib, 0 * xs + z], 1) for z in np.linspace(-.50, .66, 5)]), MATTE_BLACK, flip=True, mirror_x=True)
    mb.add_tube([(.953, y - .024, -.60), (.953, y - .024, .76)], .010, CHROME, segs=10, mirror_x=True, aspect=(.6, 1.3))
    # Apron between the board and the coachwork.
    zz = np.linspace(-.86, 1.16, 30)
    mb.add_grid(np.stack([np.stack([body.WIDTH(zz) - .045, 0 * zz + .450, zz], 1), np.stack([body.WIDTH(zz) - .02, 0 * zz + y - .02, zz], 1)]),
                PAINT, mirror_x=True)


def build_radiator(mb, lite):
    """Tall pointed radiator: polished shell, slats, badge and standing star."""
    t = np.linspace(-1, 1, 61 if lite else 97)
    rings = []
    for grow, dz in ((-.200, .028), (-.185, .006), (-.150, -.006), (-.060, -.012), (-.012, -.006), (.012, .014), (.014, .05), (.014, .30)):
        p = body.radiator(t, grow)
        z = body.vee(p[:, 0]) + dz
        if dz > .2:
            z = np.full(len(t), -2.372)
        rings.append(np.column_stack([p, z]))
    g = np.array(rings)
    g[..., 1] = np.maximum(g[..., 1], .440)
    mb.add_grid(g, CHROME, flip=False)
    foot = [(x, .440, float(body.vee(x)) - .006) for x in np.linspace(-.31, .31, 21)]
    mb.add_tube(foot, .020, CHROME, segs=12, aspect=(.7, 1.2))
    top = lambda x: float(np.interp(abs(x), body.radiator(np.linspace(0, .6, 60), -.17)[:, 0], body.radiator(np.linspace(0, .6, 60), -.17)[:, 1]))
    for s in (-1, 1):
        xs = np.linspace(0, .285, 8) * s
        back = np.array([[(x, yy, float(body.vee(x)) + .040) for x in xs] for yy in (.44, .8, 1.02)] + [[(x, max(1.02, top(x)), float(body.vee(x)) + .040) for x in xs]])
        mb.add_grid(back, MATTE_BLACK, flip=s < 0)
    for x in np.linspace(.013, .252, 12 if lite else 20):
        z = float(body.vee(x)) + .012
        mb.add_box((x, (.45 + top(x)) / 2, z), (.0022, (top(x) - .45) / 2, .012), CHROME, mirror_x=True)
    mb.add_tube([(0, .445, -2.548), (0, 1.16, -2.548)], .0095, CHROME, segs=10)
    add_mercedes_star(mb, (0, 1.168, -2.556), radius=.026, depth=.006)
    mb.add_cylinder((0, 1.205, -2.470), (0, 1.232, -2.470), .026, .020, CHROME, segs=24)
    mb.add_ellipsoid((0, 1.234, -2.470), (.020, .010, .020), CHROME, nu=8, nv=16)
    add_mercedes_star(mb, (0, 1.297, -2.470), radius=.054, depth=.008)


def build_bonnet_sides(mb, lite):
    """Piano hinge, pressed louvres, and three armoured exhaust pipes."""
    zs = np.linspace(-2.37, -.80, 20)
    p, _ = PROBE.on_top(0 * zs, zs)
    mb.add_tube(p + [0, .002, 0], .0065, CHROME, segs=8)
    for k, z in enumerate(np.linspace(-2.20, -.97, 16 if lite else 30)):
        ys = np.linspace(.690, .930, 7)
        a, n = PROBE.on_side(ys, z)
        b, _ = PROBE.on_side(ys, z + .026)
        rise = .012 * np.sin(np.linspace(.12, np.pi - .12, 7)) ** .4
        blade = np.stack([a + n * .0005, (a + b) / 2 + n * rise[:, None] * .7, b + n * rise[:, None]])
        mb.add_grid(blade, PAINT, mirror_x=True)
        mb.add_grid(np.stack([b + n * rise[:, None], b + n * .001 + [0, 0, .004]]), MATTE_BLACK, mirror_x=True)
    for i, z in enumerate((-1.92, -1.66, -1.40)):
        (c,), (n,) = PROBE.on_side(.800, z)
        mb.add_cylinder(c - n * .004, c + n * .012, .052, .048, CHROME, segs=20)
        pts = np.array([c, c + [.055, -.006, .01], c + [.108, -.075, .06], [c[0] + .115, .60, z + .17], [c[0] + .085, .42, z + .27]])
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        n_r = 24 if lite else 72
        path = CubicSpline(t, pts)(np.linspace(0, t[-1], n_r))
        ribs = .0315 + .0022 * np.cos(np.arange(n_r) * np.pi)
        mb.add_tube(path, ribs, CHROME, segs=14)


def drum_lamp(mb, c, r, length, lite, tag=HEADLAMP):
    """Deep chrome shell with a reflector behind clear glass."""
    c = np.array(c)
    prof = [(1.0, -.02), (1.05, 0), (1.05, .10), (1.0, .16), (.97, .40), (.84, .66), (.58, .87), (.26, .98), (.01, 1.)]
    th = np.linspace(0, 2 * np.pi, 33)
    ring = lambda k, z: np.stack([c[0] + r * k * np.cos(th), c[1] + r * k * np.sin(th), np.full(33, c[2] + z)], 1)
    mb.add_grid(np.array([ring(k, z * length) for k, z in prof]), CHROME, flip=True, mirror_x=True)
    mb.add_tube(ring(1.0, -.02 * length), r * .085, CHROME, segs=10, closed_ends=False, mirror_x=True)
    mb.add_grid(np.array([ring(k, z * r) for k, z in ((.96, .02), (.86, .16), (.62, .34), (.32, .44), (.02, .48))]), CHROME, mirror_x=True)
    mb.add_ellipsoid(c + [0, 0, r * .26], (r * .36, r * .36, r * .20), tag, nu=9, nv=18, mirror_x=True)
    if not lite:
        mb.add_grid(np.array([ring(k, -r * (.02 + .20 * (1 - k * k))) for k in (.97, .80, .55, .28, .01)]), CLEAR, flip=True, mirror_x=True)


def build_lamps(mb, lite):
    xs = np.linspace(-.52, .52, 17)
    mb.add_tube(np.stack([xs, .745 + .020 * np.cos(xs * 3), -2.395 + .10 * np.abs(xs)], 1), .0145, CHROME, segs=12)
    drum_lamp(mb, (.475, .905, -2.420), .122, .250, lite)
    mb.add_tube([(.475, .745, -2.345), (.475, .80, -2.345)], [.024, .018], CHROME, segs=12, mirror_x=True)
    # Wing lamps and trumpet horns.
    mb.add_ellipsoid((.800, 1.030, -2.000), (.026, .026, .050), CHROME, nu=10, nv=18, mirror_x=True)
    mb.add_ellipsoid((.800, 1.030, -2.040), (.021, .021, .014), AMBER, nu=8, nv=16, mirror_x=True)
    mb.add_tube([(.215, .640, -2.395), (.215, .640, -2.470), (.215, .640, -2.540), (.215, .640, -2.572)],
                [.012, .014, .026, .046], CHROME, segs=18, mirror_x=True)
    mb.add_ellipsoid((.215, .640, -2.570), (.040, .040, .004), MATTE_BLACK, nu=8, nv=18, mirror_x=True)
    # Tail lamps stand on the rear wings.
    for y, tag in ((.690, TAIL), (.610, AMBER)):
        z = 2.395 if y > .65 else 2.425
        mb.add_ellipsoid((.760, y, z), (.036, .036, .050), CHROME, nu=10, nv=18, mirror_x=True)
        mb.add_ellipsoid((.760, y, z + .040), (.030, .030, .016), tag, nu=8, nv=16, mirror_x=True)
    mb.add_box((0, .500, 2.395), (.276, .062, .005), CHROME)
    mb.add_box((0, .500, 2.399), (.270, .056, .005), CREAM)
    number_plate(mb, 'A 770 384', .500, 2.4045)
    mb.add_tube([(0, .50, 2.28), (0, .50, 2.395)], .014, MATTE_BLACK, segs=8)


def build_bumpers(mb):
    """Twin spring-steel blades, bowed, on two irons with rounded guards."""
    x = np.linspace(-.90, .90, 41)
    taper = np.clip(1 - np.abs(x / .905) ** 10, .25, 1)
    for s, z0 in ((-1, -2.690), (1, 2.590)):
        bow = z0 - s * .115 * np.abs(x / .9) ** 2.6
        for y in (.372, .452):
            mb.add_tube(np.stack([x, 0 * x + y, bow], 1), .032 * taper, CHROME, segs=14, aspect=(.34, 1.))
        mb.add_ellipsoid((.370, .412, z0 + s * .010), (.026, .092, .022), CHROME, nu=14, nv=16, mirror_x=True)
        mb.add_tube([(.370, .40, z0), (.370, .39, z0 - s * .20), (.360, .39, z0 - s * .42)], .017, MATTE_BLACK, segs=10, mirror_x=True)


def build_spares(mb, lite):
    """Spare wheel sunk into each front wing, with a painted disc and strap."""
    c = np.array([.835, .700, -.900])
    th = np.linspace(0, 2 * np.pi, 33 if lite else 57)
    prof = [(-.085, .25), (-.095, .30), (-.088, .345), (-.060, .375), (0, .385), (.060, .375), (.088, .345), (.095, .30), (.085, .255), (.070, .235)]
    ring = lambda x, r: np.stack([np.full(len(th), c[0] + x), c[1] + r * np.sin(th), c[2] + r * np.cos(th)], 1)
    mb.add_grid(np.array([ring(*q) for q in prof]), TYRE, flip=True, mirror_x=True)
    mb.add_grid(np.array([ring(*q) for q in ((.066, .245), (.078, .236), (.080, .222))]), CHROME, flip=True, mirror_x=True)
    mb.add_grid(np.array([ring(*q) for q in ((.078, .224), (.066, .200), (.072, .165), (.086, .125), (.088, .090))]), PAINT, flip=True, mirror_x=True)
    mb.add_grid(np.array([ring(*q) for q in ((.086, .096), (.104, .086), (.116, .055), (.120, .001))]), CHROME, flip=True, mirror_x=True)


def build_trim(mb):
    for z0, z1 in body.DOORS:
        hz = z1 - .11 if z0 < 0 else z0 + .11
        zs = np.linspace(hz - .065, hz + .065, 12)
        p, n = PROBE.on_side(.930, zs)
        lift = .006 + .026 * np.clip(np.sin(np.linspace(0, np.pi, 12)), 0, 1) ** .4
        mb.add_tube(p + n * lift[:, None], .0085, CHROME, segs=10, mirror_x=True, aspect=(.8, 1.15))
        for hy in (.66, .95):
            hinge_z = z0 + .002 if z0 < 0 else z1 - .002
            p, n = PROBE.on_side(hy, hinge_z)
            mb.add_tube([p[0] + n[0] * .004 - [0, .026, 0], p[0] + n[0] * .004 + [0, .026, 0]], .0075, CHROME, segs=8, mirror_x=True)
    # Bright line along the belt moulding.
    zs = np.linspace(-2.36, 1.90, 70)
    ys = body.BELT(zs) - .075
    p, n = PROBE.on_side(ys, zs)
    mb.add_tube(p + n * .002, .0052, CHROME, segs=8, mirror_x=True)
    # Boot handle, and round mirrors on the spare wheels.
    (p,), (n,) = PROBE.on_rear(0, .640)
    mb.add_tube([p + [-.07, 0, .004], p + [-.05, 0, .028], p + [.05, 0, .028], p + [.07, 0, .004]], .008, CHROME, segs=10)
    mb.add_tube([(-.835, 1.070, -.900), (-.838, 1.150, -.890), (-.840, 1.205, -.880)], [.010, .007, .007], CHROME, segs=10)
    mb.add_ellipsoid((-.840, 1.240, -.880), (.058, .058, .024), CHROME, nu=14, nv=22)
    mb.add_ellipsoid((-.840, 1.240, -.861), (.050, .050, .008), METAL, nu=8, nv=20)


def build_coaming(mb, edge):
    cz = body.CABIN_Z
    pull = lambda k, dy: (lambda P: np.stack([P[:, 0] * k, P[:, 1] + dy, cz + (P[:, 2] - cz) * k], 1))
    ring = loop(edge, (0, 2), (0, cz), step=2)
    mb.add_tube(ring + [0, .002, 0], .0165, TRIM_TAN, segs=10, closed_ends=False)
    sweep(mb, (edge[0], None), [pull(.955, -.035), pull(.985, -.25),
                               lambda P: np.stack([P[:, 0], P[:, 1] * 0 + .42, P[:, 2]], 1)], TRIM_TAN)


def build_hood(mb):
    """Soft top folded down behind the rear seat, under its leather cover."""
    a = np.linspace(-np.pi / 2, np.pi / 2, 49)
    tip = np.pi / 2 - np.geomspace(.0004, .05, 6)
    a = np.r_[-np.pi / 2, -tip, a[1:-1], tip[::-1], np.pi / 2]
    end = np.sqrt(np.clip(1 - (1 - np.minimum((np.pi / 2 - np.abs(a)) / .012, 1)) ** 2, .02, 1))
    sq = lambda v, p: np.sign(v) * np.abs(v) ** p
    for lift, w, back, fat in ((.052, .655, .500, .074), (.128, .615, .455, .060)):
        x, z = w * sq(np.sin(a), .62), .800 + back * np.cos(a) ** .55
        x2 = np.clip(np.abs(x), 0, .64)
        base, _ = PROBE.on_top(x2, np.clip(z, 1.15, 1.6))
        ys = np.where(z > 1.12, base[:, 1], body.BELT(z) + .035) + lift
        r = fat * end * (.62 + .38 * np.cos(a) ** .5) * (1 + .035 * np.sin(a * 22))
        mb.add_tube(np.stack([x, ys, z], 1), r, TRIM_BLACK, segs=18)
    iron = [(.690, 1.130, .800), (.718, 1.190, .930), (.700, 1.205, 1.080), (.655, 1.170, 1.220)]
    t = np.linspace(0, 1, 4)
    mb.add_tube(CubicSpline(t, iron)(np.linspace(0, 1, 18)), .0105, CHROME, segs=10, mirror_x=True)
    mb.add_ellipsoid(iron[1], (.014, .020, .020), CHROME, nu=8, nv=14, mirror_x=True)


def build_windshield(mb, lite):
    ws = SCREEN
    m = ws.shape[1] // 2
    if not lite:
        mb.add_grid(ws[:, :m + 1], CLEAR)
        mb.add_grid(ws[:, m:], CLEAR)
    mb.add_tube(ws[0], .012, CHROME, segs=10)
    mb.add_tube(ws[-1], .013, CHROME, segs=10)
    for i, r in ((0, .015), (m, .010), (-1, .015)):
        mb.add_tube(ws[:, i], r, CHROME, segs=12)
    for s in (-1, 1):
        i = m + s * 6
        top = ws[-1, i] + [0, -.010, -.016]
        mb.add_ellipsoid(top, (.022, .014, .014), CHROME, nu=8, nv=12)
        mb.add_tube([top, ws[2, i + s * 3] + [0, 0, -.012]], .0034, MATTE_BLACK, segs=6)
    mb.add_ellipsoid(ws[-1, m] + [0, -.075, .030], (.080, .024, .012), CHROME, nu=10, nv=20)


def build_cabin(mb):
    mb.add_box((0.0, 0.36, 0.0), (0.46, 0.035, 2.20), MATTE_BLACK, subdiv=(6, 14))
    mb.add_box((0.0, 0.43, 0.22), (0.62, 0.02, 0.90), TRIM_BLACK, subdiv=(6, 8))
    mb.add_box((0.0, 0.76, -0.62), (0.58, 0.32, 0.02), TRIM_BLACK, subdiv=(6, 4))
    for z in (Z_FRONT, Z_REAR):
        mb.add_tube([(-.70, .415, z), (.70, .415, z)], .038, MATTE_BLACK, segs=10)
    # Walnut dash with ivory instruments.
    mb.add_box((0.0, 1.050, -0.590), (0.580, 0.075, 0.020), TRIM_TAN, subdiv=(6, 2))
    for gx, r in ((-.455, .042), (-.285, .042), (0., .050), (.14, .030)):
        mb.add_cylinder((gx, 1.055, -.572), (gx, 1.055, -.560), r, r, CHROME, segs=20)
        mb.add_cylinder((gx, 1.055, -.562), (gx, 1.055, -.557), r * .85, r * .85, CREAM, segs=20)
        mb.add_box((gx + r * .2, 1.055 + r * .2, -.556), (r * .42, .0014, .0008), MATTE_BLACK, rot_z=.7)
    wc = np.array(WHEEL_CENTER)
    R = rot_matrix(rx=WHEEL_PHI)
    put = lambda p: np.asarray(p, float) @ R.T + wc
    mb.add_cylinder(put([0, 0, -.24]), wc, .020, .018, TRIM_BLACK, segs=10)
    th = np.linspace(0, 2 * np.pi, 40)
    mb.add_tube(put(np.stack([.212 * np.cos(th), .212 * np.sin(th), 0 * th], 1)), .0100, CREAM, segs=12, closed_ends=False)
    mb.add_tube(put(np.stack([.120 * np.cos(th), .120 * np.sin(th), 0 * th + .012], 1)), .0040, CHROME, segs=8, closed_ends=False)
    for k in range(4):
        a = np.pi / 4 + k * np.pi / 2
        for off in (-.009, .009):
            px, py = -np.sin(a) * off, np.cos(a) * off
            mb.add_cylinder(put([px, py, .008]), put([.208 * np.cos(a) + px, .208 * np.sin(a) + py, 0]), .0030, .0030, CHROME, segs=6)
    mb.add_ellipsoid(put([0, 0, .012]), (.030, .030, .012), CREAM, nu=8, nv=14, rot=(WHEEL_PHI, 0, 0))
    mb.add_cylinder((0., .50, -.36), (0., .80, -.24), .008, .006, CHROME, segs=8)
    mb.add_ellipsoid((0., .815, -.234), (.022, .022, .022), CREAM, nu=8, nv=12)
    add_pleated_seat(mb, -0.30, 0.52, 0.28, width=0.52, depth=0.48, back_h=0.55, recline=0.18, leather_m=TRIM_TAN, mirror_x=True)
    add_pleated_seat(mb, -0.30, 0.54, 1.02, width=0.56, depth=0.46, back_h=0.56, recline=0.12, leather_m=TRIM_TAN, mirror_x=True)


def build_wheel(lite=False):
    """Tall disc wheel in body colour with a bright ring and starred hub cap."""
    mb = MeshBuilder()
    hw = WHEEL_W / 2
    n = 32 if lite else 56
    turn(mb, [(-hw * .80, R_RIM), (-hw * .96, R_RIM + .014), (-hw, R_RIM + .060), (-hw * .97, R_RIM + .110), (-hw * .82, R_WHEEL - .012),
              (-hw * .62, R_WHEEL - .002), (-hw * .34, R_WHEEL), (-hw * .28, R_WHEEL - .007), (-hw * .16, R_WHEEL - .007), (-hw * .10, R_WHEEL),
              (hw * .10, R_WHEEL), (hw * .16, R_WHEEL - .007), (hw * .28, R_WHEEL - .007), (hw * .34, R_WHEEL), (hw * .62, R_WHEEL - .002),
              (hw * .82, R_WHEEL - .012), (hw * .97, R_RIM + .110), (hw, R_RIM + .060), (hw * .96, R_RIM + .014), (hw * .80, R_RIM)], TYRE, segs=n)
    mb.add_cylinder((-hw * .60, 0, 0), (-.006, 0, 0), R_RIM * .78, R_RIM * .78, DISC, segs=32)
    turn(mb, [(-hw * .80, R_RIM - .004), (.020, R_RIM - .030), (.034, R_RIM - .034)], METAL, segs=n)
    turn(mb, [(.030, .222), (.056, .228), (.074, .240), (.080, .252), (.079, .262), (.072, .266)], CHROME, segs=n)
    turn(mb, [(.032, .226), (.040, .214), (.034, .205), (.054, .190), (.066, .170), (.068, .152), (.062, .134), (.058, .110)], PAINT, segs=n)
    for k in range(12):
        a = k * np.pi / 6
        mb.add_ellipsoid((.0565, .196 * np.sin(a), .196 * np.cos(a)), (.006, .021, .0085), MATTE_BLACK, nu=8, nv=12, rot=(-a, 0, 0))
    turn(mb, [(.058, .116), (.074, .112), (.088, .098), (.098, .070), (.103, .036), (.104, .001)], CHROME, segs=n)
    turn(mb, [(.1035, .040), (.107, .038), (.1075, .034), (.1045, .031)], CHROME, segs=28)
    return mb.build()


def build_770k_cockpit(outdir):
    CK_PAINT, CK_DIALS, CK_MIRROR, CK_WING, CK_SCREEN, CK_SIDE = 18, 20, 24, 25, 26, 27
    CK_CHROME, CK_BLACK_GLOSS = 7, 5
    CK_LEATHER, CK_PLASTIC, CK_GLOSS, CK_METAL, CK_FABRIC = 90, 91, 92, 93, 94

    sheet = make_classic_atlas(seed=1936, size=512, leather_rgb=(0.48, 0.25, 0.14))
    cabin, wheel, glass = CkMesh(), CkMesh(), CkMesh()

    # The same bonnet as the outside, then the crowns of both front wings.
    z_h = np.linspace(-2.385, -0.600, 40)
    u_h = np.linspace(-1.0, 1.0, 49)
    hood_ck = np.array([PROBE.on_top(u_h * (body.WIDTH(z) - .012), z)[0] for z in z_h])
    cabin.add_grid(hood_ck, CK_PAINT, flip=True)
    hinge, _ = PROBE.on_top(0 * z_h, z_h)
    cabin.add_tube(hinge[z_h < -.78] + [0, .002, 0], 0.0065, CK_CHROME, segs=8)
    side = np.array([[(body.WIDTH(z) + .002, y, z) for y in np.linspace(body.BELT(z) - .02, .60, 5)] for z in z_h])
    cabin.add_grid(side, CK_PAINT, flip=True, mirror_x=True)
    wing = body.wing(True, 60, 16)
    cabin.add_grid(wing, CK_PAINT, flip=True, mirror_x=True)
    # Radiator cap, drum lamps and the spare wheels in view beside the bonnet.
    shell = body.radiator(np.linspace(-.55, .55, 25), .014)
    z0 = body.vee(shell[:, 0])
    cabin.add_grid(np.stack([np.column_stack([shell, z0]), np.column_stack([shell, 0 * z0 - 2.372])]), CK_CHROME)
    for sx in (-1, 1):
        cabin.add_ellipsoid((sx * .475, .905, -2.30), (.126, .126, .150), CK_CHROME)
        cabin.add_ellipsoid((sx * .835, .700, -.900), (.095, .385, .385), CK_PLASTIC, uv_box=ATLAS_UV["vinyl_black"])
    # Padded lip from the scuttle down behind the dash top.
    xs = np.linspace(-.640, .640, 41)
    edge, _ = PROBE.on_top(xs, np.full(41, -.612))
    lip = np.stack([edge + [0, dy, dz] for dy, dz in ((-.004, 0.), (.007, .008), (.008, .018), (-.002, .027), (-.014, .026), (-.022, .010))])
    cabin.add_grid(lip, CK_LEATHER, uv_box=ATLAS_UV["leather_tan"], flip=True)

    # Standing radiator star mascot visible at nose tip
    cabin.add_tube([(0.0, 1.20, -2.470), (0.0, 1.240, -2.470)], 0.016, CK_CHROME, segs=12)
    th_s = np.linspace(0, 2 * np.pi, 28)
    cabin.add_tube(np.stack([.054 * np.cos(th_s), 1.297 + .054 * np.sin(th_s), 0 * th_s - 2.470], axis=-1), 0.0040, CK_CHROME, segs=8)
    for k in range(3):
        a = np.pi / 2 + k * 2 * np.pi / 3
        cabin.add_tube([(0.0, 1.297, -2.470), (.052 * np.cos(a), 1.297 + .052 * np.sin(a), -2.470)], 0.003, CK_CHROME, segs=6)

    # Door coaming roll, burled walnut wood cappings & stitched saddle leather door panels
    z_dc = np.linspace(-0.66, 0.60, 14)
    coam = np.zeros((len(z_dc), 4, 3), dtype=np.float64)
    for i, z in enumerate(z_dc):
        w = float(body.WIDTH(z))
        p, _ = PROBE.on_top(np.array([w - .012, w - .050, w - .100]), z)
        coam[i, :3] = p + [[0, 0, 0], [0, .002, 0], [0, .004, 0]]
        coam[i, 3] = (w - .112, .50, z)
    cabin.add_grid(coam[:, :2], CK_PAINT, flip=True, mirror_x=True)
    cabin.add_grid(coam[:, 1:3], CK_GLOSS, uv_box=ATLAS_UV["walnut"], flip=True, mirror_x=True)
    cabin.add_grid(coam[:, 2:], CK_LEATHER, uv_box=ATLAS_UV["leather_tan"], flip=True, mirror_x=True)

    # Gently curved book-matched burled walnut dashboard + saddle leather cowl eyebrow
    xs_d = np.linspace(-0.64, 0.64, 30)
    top_d = PROBE.on_top(xs_d, np.full(30, -.612))[0][:, 1] - .016
    ts_d = np.linspace(0.0, 1.0, 10)
    dash_g = np.zeros((len(ts_d), len(xs_d), 3), dtype=np.float64)
    for j, t in enumerate(ts_d):
        dash_g[j, :, 0] = xs_d
        dash_g[j, :, 1] = .925 + t * (top_d - .925)
        dash_g[j, :, 2] = -.600 - .010 * t
    cabin.add_grid(dash_g, CK_GLOSS, uv_box=ATLAS_UV["walnut"], flip=False)

    # Recessed black-Bakelite VDO gauge binnacle + twin large chrome-ringed pre-war dials + center clock
    cabin.add_box((-0.37, 1.030, -0.600), (0.130, 0.056, 0.004), CK_BLACK_GLOSS)
    for gx, u0, u1 in ((-0.440, 0.04, 0.44), (-0.300, 0.56, 0.96)):
        gz = -0.588
        cabin.add_dial_pod((gx, 1.030, gz), 0.045, -0.05, u0, u1, bezel_m=CK_CHROME, cup_m=CK_BLACK_GLOSS, rim_w=0.005)
    cabin.add_dial_pod((0.0, 1.040, -0.588), 0.034, -0.04, 0.44, 0.56, bezel_m=CK_CHROME, cup_m=CK_BLACK_GLOSS, rim_w=0.0045)

    # Pre-war Bakelite/ivory rotary & pull switches + passenger chrome grab handle + walnut glovebox
    for kx in (-0.16, -0.09, 0.09, 0.16):
        kz = -0.604
        cabin.add_tube([(kx, 0.985, kz), (kx, 0.985, kz + 0.016)], 0.0055, CK_CHROME, segs=10)
        cabin.add_ellipsoid((kx, 0.985, kz + 0.018), (0.009, 0.009, 0.005), 34)
    cabin.add_tube([(0.24, 1.030, -0.606), (0.26, 1.030, -0.560), (0.52, 1.030, -0.560), (0.54, 1.030, -0.606)],
                   0.007, CK_CHROME, segs=10)

    # Carpeted floor, footwells, pedals and the front seats
    cabin.hide = ATLAS_UV["leather_tan"]
    tub(cabin, lambda z: float(body.WIDTH(z)) - .112, .50, .42, -1.24, .52, (.925, -.602), ATLAS_UV["carpet"], ATLAS_UV["vinyl_black"],
        [(-.355, .790, .34, .60), (.355, .790, .34, .60)], tunnel=.11, crown=.10, pedals=-.37)

    # Two flat panes in a chrome frame, as on the outside
    ws = SCREEN
    mid = ws.shape[1] // 2
    glass.add_grid(ws, CK_SCREEN, uv_box=(0.04, 0.04, 0.96, 0.96))
    cabin.add_tube(ws[0], 0.012, CK_CHROME, segs=10)
    cabin.add_tube(ws[-1], 0.013, CK_CHROME, segs=10)
    for i, r in ((0, .015), (mid, .010), (-1, .015)):
        cabin.add_tube(ws[:, i], r, CK_CHROME, segs=10)
    for wx in (-0.30, 0.30):
        cabin.add_ellipsoid((wx, 1.552, -0.585), (0.024, 0.015, 0.018), CK_CHROME)

    # Inside mirror on the screen pillar, and the round mirror on the spare wheel
    back = mirror(cabin, (0.0, 1.482, -0.594), slab(.166, .050, .012), yaw=-.18, pitch=.05, surf=CK_MIRROR, depth=.013)
    cabin.add_tube([(0.0, 1.482, -0.625), back], 0.0060, CK_CHROME, segs=10)
    head = np.array([-.840, 1.240, -.866])
    back = mirror(cabin, head, circle(.056), yaw=.30, pitch=.04, surf=CK_WING, depth=.030, lip=.0042)
    cabin.add_tube([(-.835, 1.070, -.900), (-.838, 1.150, -.895), head + (back - head) * .75 + [0, -.026, 0]], 0.0075, CK_CHROME, segs=10)

    # Authentic 1936 770K pre-war 4-spoke triple-wire banjo steering wheel (ivory rim + chrome wires)
    wheel.add_classic_wheel(
        (0.0, 0.0, 0.0), 0.0, rim_r=0.212, tube_r=0.0085,
        rim_m=34, spoke_m=CK_CHROME, hub_m=CK_CHROME,
        rim_uv=ATLAS_UV["ivory"], spoke_uv=ATLAS_UV["brushed_alu"],
        spoke_angles=(45.0, 135.0, 225.0, 315.0),
        wire_spokes=True, horn_ring=True, emblem_m=34,
    )

    write_cockpit_pack(outdir, "mb-770k", cabin, wheel, glass, WHEEL_CENTER, WHEEL_PHI, sheet)


def main():
    outdir = os.path.join(ROOT, "models")
    prevdir = os.path.join(HERE, "previews")
    os.makedirs(prevdir, exist_ok=True)
    for suffix, lite in (("", False), ("-lite", True)):
        mb = MeshBuilder(lite)
        parts = build_exterior(mb, lite)
        path = os.path.join(outdir, f"mb-770k{suffix}.car")
        # The wide format, as the car is too long for the usual one.
        write_car(path, mb, parts, build_wheel(lite), HALF_TRACK, R_WHEEL, Z_REAR, Z_FRONT, 2.62, k=10000.0)
        preview_car.sheet(*preview_car.assemble(*preview_car.read_car(path)), os.path.join(prevdir, f"mb-770k{suffix}.png"))
    build_770k_cockpit(outdir)


if __name__ == "__main__":
    main()

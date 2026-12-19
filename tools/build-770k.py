#!/usr/bin/env python3
"""Procedural 3D generator for the 1936 Mercedes-Benz 770K ("Grosser Mercedes").

Generates:
  - models/mb-770k.car
  - models/mb-770k-lite.car
  - models/mb-770k-cockpit.bin
  - models/mb-770k-cockpit.webp
  - tools/previews/mb-770k.png
  - tools/previews/mb-770k-lite.png
"""
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import preview_car  # noqa: E402
from car_sculpt import (  # noqa: E402
    AMBER, ATLAS_UV, BLUE, CHROME, CREAM, DISC, GLASS, GLOSS_BLACK, HEADLAMP, MATTE_BLACK,
    PAINT, RIM, TAIL, TRIM_BLACK, TRIM_GREY, TRIM_TAN, TYRE,
    CkMesh, MeshBuilder, add_mercedes_star, add_pleated_seat, add_recessed_headlamp,
    make_classic_atlas, pack, rot_matrix, smooth_weld_by_tag, smoothstep, weld,
    write_cockpit_pack,
)

Z_FRONT = -1.800
Z_REAR = 1.800
HALF_TRACK = 0.780
R_WHEEL = 0.415
R_RIM = 0.255
WHEEL_W = 0.200

EYE = (-0.370, 1.380, 0.080)
WHEEL_CENTER = (-0.370, 1.120, -0.440)
WHEEL_PHI = -0.36


def build_770k_body(mb: MeshBuilder, lite=False):
    s = 0.55 if lite else 1.0

    # 1. Long tapered Straight-Eight Bonnet & Cowl (z from -2.42 to -0.74)
    z_hood = np.linspace(-2.42, -0.74, max(16, int(34 * s)))
    u_h = np.linspace(-1.0, 1.0, max(16, int(28 * s)))
    hood_grid = np.zeros((len(z_hood), len(u_h), 3), dtype=np.float64)
    # Side hood walls down to chassis frame
    side_hood_r = np.zeros((len(z_hood), 6, 3), dtype=np.float64)
    for i, z in enumerate(z_hood):
        t = (z + 2.42) / 1.68  # 0 at radiator, 1 at cowl
        hw = 0.34 + 0.32 * (t ** 0.85)
        y_top = 1.16 + 0.04 * t
        y_side_top = 1.04 + 0.04 * t
        y_bot = 0.50
        hood_grid[i, :, 0] = u_h * hw
        hood_grid[i, :, 1] = y_side_top + (y_top - y_side_top) * np.cos(u_h * np.pi / 2) ** 0.85
        hood_grid[i, :, 2] = z
        ys = np.linspace(y_bot, y_side_top, 6)
        side_hood_r[i, :, 0] = hw + 0.015 * np.sin((ys - y_bot) / (y_side_top - y_bot) * np.pi)
        side_hood_r[i, :, 1] = ys
        side_hood_r[i, :, 2] = z
    mb.add_grid(hood_grid, PAINT, flip=True, smooth=True)
    mb.add_grid(side_hood_r, PAINT, flip=True, mirror_x=True, smooth=True)

    # Central chrome hood piano-hinge & hood louvers
    mb.add_tube([(0.0, 1.166, -2.40), (0.0, 1.206, -0.75)], 0.008, CHROME, segs=6)
    for zl in np.linspace(-2.15, -1.10, 8):
        mb.add_box((0.40 + 0.14 * ((zl + 2.42) / 1.68), 0.88, zl), (0.010, 0.12, 0.012), MATTE_BLACK, mirror_x=True)

    # Signature external chrome flexible armored exhaust pipes on RIGHT hood side!
    for idx_p, y_off in enumerate((0.92, 0.82, 0.72)):
        z_exit = -1.95 + idx_p * 0.22
        pipe = np.array([
            [0.39 + 0.04 * idx_p, y_off, z_exit],
            [0.52 + 0.03 * idx_p, y_off - 0.06, z_exit + 0.12],
            [0.58, 0.56, z_exit + 0.34],
            [0.54, 0.36, -1.05],
        ])
        mb.add_tube(pipe, 0.024, CHROME, segs=10, closed_ends=True)
    # Main exhaust collector running back along right chassis frame
    mb.add_cylinder((0.52, 0.24, -1.10), (0.48, 0.22, 2.52), 0.026, 0.026, CHROME, segs=10)

    # 2. Tall Upright V-Pointed Chrome Mercedes Radiator Grille + Standing 3-Pointed Star Mascot (z=-2.42)
    rx_g = 0.34
    th_r = np.linspace(0.0, np.pi, 26)
    z_v = -2.435 - 0.030 * (1.0 - np.abs(np.cos(th_r)))
    arch_pts = np.stack([rx_g * np.cos(th_r), 1.04 + 0.13 * np.sin(th_r), z_v], axis=-1)
    rad_path = np.vstack([
        np.array([[rx_g, 0.46, -2.435]]),
        arch_pts,
        np.array([[-rx_g, 0.46, -2.435], [0.0, 0.46, -2.465], [rx_g, 0.46, -2.435]]),
    ])
    mb.add_tube(rad_path, 0.024, CHROME, segs=12, closed_ends=False)
    # Recessed honeycomb radiator core + 15 V-angled vertical chrome slats + center spine
    mb.add_box((0.0, 0.78, -2.405), (0.32, 0.32, 0.022), MATTE_BLACK, subdiv=(10, 10))
    for sx in np.linspace(-0.29, 0.29, 15):
        h_top = 1.04 + 0.125 * np.sqrt(max(0.0, 1.0 - (sx / rx_g) ** 2))
        zs = -2.432 - 0.028 * (1.0 - abs(sx) / rx_g)
        mb.add_cylinder((sx, 0.47, zs), (sx, h_top, zs), 0.0048, 0.0048, CHROME, segs=6)
    mb.add_cylinder((0.0, 0.46, -2.466), (0.0, 1.17, -2.466), 0.015, 0.015, CHROME, segs=10)
    # Blue Mercedes badge at top of radiator + upright standing 3-pointed star mascot!
    mb.add_ellipsoid((0.0, 1.115, -2.468), (0.026, 0.026, 0.008), BLUE, nu=8, nv=12)
    mb.add_cylinder((0.0, 1.175, -2.41), (0.0, 1.215, -2.41), 0.018, 0.014, CHROME, segs=12)
    add_mercedes_star(mb, (0.0, 1.270, -2.41), radius=0.052, depth=0.008, tilt_x=0.0)

    # 3. Main Coach Cabin Body Tub (z from -0.74 to +2.38, width ~ 0.72 -> 0.66)
    z_cab = np.linspace(-0.74, 2.38, max(20, int(44 * s)))
    cab_side = np.zeros((len(z_cab), 12, 3), dtype=np.float64)
    for i, z in enumerate(z_cab):
        hw = 0.66 + 0.075 * smoothstep(-0.74, -0.10, z) - 0.14 * smoothstep(1.55, 2.38, z) ** 1.4
        yb = 0.34
        yt = 1.08 + 0.04 * np.sin(smoothstep(-0.74, 1.55, z) * np.pi) - 0.12 * smoothstep(1.75, 2.38, z)
        ys = np.linspace(yb, yt, 12)
        flare = 0.04 * np.sin((ys - yb) / (yt - yb) * np.pi)
        cab_side[i, :, 0] = hw + flare
        cab_side[i, :, 1] = ys
        cab_side[i, :, 2] = z
    mb.add_grid(cab_side, PAINT, flip=True, mirror_x=True, smooth=True)

    # Coaming leather roll along cabin doors (z in [-0.74, +1.05])
    i_c = int(np.searchsorted(z_cab, 1.05))
    coam = np.zeros((i_c, 4, 3), dtype=np.float64)
    for i in range(i_c):
        xe, ye, z = cab_side[i, -1]
        coam[i] = [(xe, ye, z), (xe - 0.035, ye + 0.012, z), (xe - 0.095, ye + 0.010, z), (xe - 0.105, 0.42, z)]
    mb.add_grid(coam[:, :2], PAINT, flip=True, mirror_x=True)
    mb.add_grid(coam[:, 1:], TRIM_TAN, flip=True, mirror_x=True)

    # Folded canvas cabriolet soft-top boot behind rear seats (z in [0.95, 1.52])
    z_top = np.linspace(0.95, 1.52, 10)
    u_t = np.linspace(-1.0, 1.0, 14)
    top_g = np.zeros((len(z_top), len(u_t), 3), dtype=np.float64)
    for i, z in enumerate(z_top):
        t = (z - 0.95) / 0.57
        hw_t = 0.72 * (1.0 - 0.05 * t)
        h_t = 1.11 + 0.16 * (np.maximum(0.0, np.sin(np.pi * t)) ** 0.7)
        top_g[i, :, 0] = u_t * hw_t
        top_g[i, :, 1] = h_t - 0.06 * (u_t ** 2)
        top_g[i, :, 2] = z
    mb.add_grid(top_g, TRIM_BLACK, flip=True, smooth=True)
    # Chrome landau S-bars on rear soft-top sides
    mb.add_tube([(0.72, 1.10, 1.02), (0.735, 1.17, 1.24), (0.71, 1.12, 1.44)], 0.012, CHROME, segs=8, mirror_x=True)

    # Rear trunk deck (z in [1.50, 2.38]) & rounded rear panel
    z_dk = np.linspace(1.50, 2.38, 10)
    dk_g = np.zeros((len(z_dk), len(u_t), 3), dtype=np.float64)
    for i, z in enumerate(z_dk):
        hw_d = 0.72 - 0.14 * smoothstep(1.55, 2.38, z) ** 1.4
        yd = 1.08 - 0.16 * smoothstep(1.55, 2.38, z)
        dk_g[i, :, 0] = u_t * hw_d
        dk_g[i, :, 1] = yd - 0.05 * (u_t ** 2)
        dk_g[i, :, 2] = z
    mb.add_grid(dk_g, PAINT, flip=True, smooth=True)
    # Rear vertical trunk back + spare/luggage trunk box
    mb.add_box((0.0, 0.66, 2.28), (0.58, 0.28, 0.14), PAINT, subdiv=(6, 4))
    mb.add_box((0.0, 0.68, 2.425), (0.34, 0.18, 0.015), PAINT, subdiv=(4, 3))
    for sx in (-0.18, 0.18):
        mb.add_box((sx, 0.68, 2.442), (0.016, 0.18, 0.008), CHROME)

    # 4. Grand Sweeping Pontoon Fenders & Running Boards (mirrored left & right!)
    build_770k_fenders_and_boards(mb, lite=lite)

    # 5. Dual Side-Mounted Spare Wheels in Front Fender Wells
    for sx in (-1, 1):
        sc = (sx * 0.78, 0.67, -1.00)
        # Tire torus + painted cover + chrome hub ring
        mb.add_ellipsoid(sc, (0.095, 0.365, 0.365), TYRE, nu=14, nv=22)
        mb.add_ellipsoid((sc[0] + sx * 0.035, sc[1], sc[2]), (0.068, 0.275, 0.275), PAINT, nu=10, nv=18)
        mb.add_ellipsoid((sc[0] + sx * 0.075, sc[1], sc[2]), (0.032, 0.115, 0.115), CHROME, nu=8, nv=14)

    # 6. Classic Drum Headlamps on Crossbar + Marker Lamps + Taillights + Twin-Blade Bumpers
    build_770k_lamps_and_bumpers(mb)

    # 7. Split-V Chrome Windshield + 4-Seat Classic Cabriolet Interior
    build_770k_cockpit_and_windshield(mb)


def build_770k_fenders_and_boards(mb: MeshBuilder, lite=False):
    """Sweeping flowing pontoon front/rear fenders connected by full-length running boards."""
    # Front sweeping fender arch (z from -2.42 over Z_FRONT=-1.80 down to running board at z=-0.95)
    n_f = 18 if lite else 32
    zs_f = np.linspace(-2.40, -0.92, n_f)
    us_f = np.linspace(0.0, 1.0, 10)  # inner chassis edge -> outer crown -> outer lip
    fg = np.zeros((len(zs_f), len(us_f), 3), dtype=np.float64)
    for i, z in enumerate(zs_f):
        # Sweeping arch height peaking at z=-1.80 (y=0.95), swooping smoothly to y=0.31 at z=-0.92
        dz = z - Z_FRONT
        if z < Z_FRONT:
            yc = 0.42 + 0.53 * (np.maximum(0.0, np.cos((dz / 0.60) * np.pi / 2)) ** 0.72)
        else:
            t_back = smoothstep(Z_FRONT, -0.92, z)
            yc = 0.95 - 0.64 * (t_back ** 1.25)
        x_in = 0.44 + 0.18 * smoothstep(-2.40, -0.92, z)
        x_out = 0.945 - 0.06 * smoothstep(-1.80, -2.40, z) ** 2
        xs = x_in + (x_out - x_in) * (us_f ** 0.85)
        # Crown down on outer lip
        ys = yc + 0.025 * np.sin(us_f * np.pi) - 0.085 * (us_f ** 4)
        fg[i, :, 0] = xs
        fg[i, :, 1] = ys
        fg[i, :, 2] = z
    mb.add_grid(fg, PAINT, flip=True, mirror_x=True, smooth=True)
    # Inner fender apron skirt closing space between fender and hood
    sk_f = np.zeros((len(zs_f), 3, 3), dtype=np.float64)
    sk_f[:, 0] = fg[:, 0]
    sk_f[:, 1] = np.stack([fg[:, 0, 0] - 0.04, np.maximum(0.32, fg[:, 0, 1] - 0.28), zs_f], axis=-1)
    sk_f[:, 2] = np.stack([np.full_like(zs_f, 0.36), np.full_like(zs_f, 0.32), zs_f], axis=-1)
    mb.add_grid(sk_f, PAINT, flip=False, mirror_x=True, smooth=True)

    # Full-length running board connecting front & rear fenders (z from -0.95 to +1.08)
    mb.add_box((0.79, 0.295, 0.06), (0.155, 0.022, 1.03), MATTE_BLACK, mirror_x=True, subdiv=(3, 12))
    mb.add_cylinder((0.945, 0.295, -0.96), (0.945, 0.295, 1.09), 0.012, 0.012, CHROME, segs=8, mirror_x=True)

    # Rear sweeping fender arch (z from +1.06 up over Z_REAR=+1.80 down to +2.44)
    zs_r = np.linspace(1.06, 2.44, n_f)
    rg = np.zeros((len(zs_r), len(us_f), 3), dtype=np.float64)
    for i, z in enumerate(zs_r):
        if z < Z_REAR:
            t_up = smoothstep(1.06, Z_REAR, z)
            yc = 0.31 + 0.64 * (t_up ** 0.78)
        else:
            t_dn = smoothstep(Z_REAR, 2.44, z)
            yc = 0.95 - 0.56 * (t_dn ** 1.35)
        x_in = 0.66 - 0.12 * smoothstep(1.80, 2.44, z)
        x_out = 0.945 - 0.08 * smoothstep(1.85, 2.44, z) ** 2
        xs = x_in + (x_out - x_in) * (us_f ** 0.85)
        ys = yc + 0.025 * np.sin(us_f * np.pi) - 0.085 * (us_f ** 4)
        rg[i, :, 0] = xs
        rg[i, :, 1] = ys
        rg[i, :, 2] = z
    mb.add_grid(rg, PAINT, flip=True, mirror_x=True, smooth=True)
    sk_r = np.zeros((len(zs_r), 3, 3), dtype=np.float64)
    sk_r[:, 0] = rg[:, 0]
    sk_r[:, 1] = np.stack([rg[:, 0, 0] - 0.04, np.maximum(0.32, rg[:, 0, 1] - 0.28), zs_r], axis=-1)
    sk_r[:, 2] = np.stack([np.full_like(zs_r, 0.50), np.full_like(zs_r, 0.32), zs_r], axis=-1)
    mb.add_grid(sk_r, PAINT, flip=False, mirror_x=True, smooth=True)


def build_770k_lamps_and_bumpers(mb: MeshBuilder):
    # Chrome headlamp crossbar across front + twin chrome Bosch trumpet horns
    mb.add_tube([(-0.62, 0.74, -2.26), (0.0, 0.76, -2.32), (0.62, 0.74, -2.26)], 0.014, CHROME, segs=10)
    for sx in (-1.0, 1.0):
        mb.add_ellipsoid((sx * 0.25, 0.70, -2.33), (0.030, 0.030, 0.028), CHROME, nu=8, nv=12)
        mb.add_cylinder((sx * 0.25, 0.70, -2.35), (sx * 0.25, 0.695, -2.405), 0.016, 0.026, CHROME, segs=10)

    # Large classic chrome drum headlamps (x = ±0.50, y = 0.88, z = -2.26)
    hx, hy, hz = 0.50, 0.88, -2.26
    mb.add_cylinder((hx, 0.75, hz), (hx, hy - 0.06, hz), 0.018, 0.016, CHROME, segs=10, mirror_x=True)
    mb.add_ellipsoid((hx, hy, hz + 0.045), (0.114, 0.114, 0.125), CHROME, nu=14, nv=22, mirror_x=True)
    add_recessed_headlamp(mb, hx, hy, hz - 0.072, 0.098, tilt_x=0.0, tilt_y=0.0, mirror_x=True, glass_cover=False)

    # Smaller round chrome cowl marker/fog lamps + front fender indicator pods
    mb.add_ellipsoid((0.635, 1.04, -0.86), (0.042, 0.042, 0.055), CHROME, nu=8, nv=14, mirror_x=True)
    mb.add_ellipsoid((0.635, 1.04, -0.91), (0.034, 0.034, 0.010), AMBER, nu=6, nv=12, mirror_x=True)
    # Amber signal on front bumper/fender edge
    mb.add_ellipsoid((0.76, 0.62, -2.28), (0.026, 0.022, 0.018), AMBER, nu=6, nv=12, mirror_x=True)

    # Rear round chrome taillights
    for ty, tag in ((0.64, TAIL), (0.56, AMBER)):
        mb.add_ellipsoid((0.68, ty, 2.34), (0.042, 0.036, 0.045), CHROME, nu=8, nv=14, mirror_x=True)
        mb.add_ellipsoid((0.68, ty, 2.382), (0.032, 0.028, 0.010), tag, nu=6, nv=12, mirror_x=True)

    # Pre-war twin-blade chrome front & rear bumpers with vertical overriders
    for bz_sign, bz in ((-1, -2.62), (1, 2.60)):
        for dy in (-0.025, 0.025):
            mb.add_tube([(-0.84, 0.36 + dy, bz - bz_sign * 0.04), (0.0, 0.36 + dy, bz), (0.84, 0.36 + dy, bz - bz_sign * 0.04)],
                        0.018, CHROME, segs=8, aspect=(0.7, 1.1))
        mb.add_box((0.36, 0.36, bz + bz_sign * 0.02), (0.022, 0.085, 0.024), CHROME, mirror_x=True)
        mb.add_box((0.36, 0.36, bz - bz_sign * 0.12), (0.016, 0.016, 0.14), MATTE_BLACK, mirror_x=True)

    # Driver-side chrome wing mirror
    mb.add_cylinder((-0.72, 1.14, -0.78), (-0.82, 1.21, -0.78), 0.010, 0.008, CHROME, segs=8)
    mb.add_ellipsoid((-0.83, 1.22, -0.775), (0.044, 0.044, 0.022), CHROME, nu=8, nv=14)
    mb.add_ellipsoid((-0.83, 1.22, -0.752), (0.036, 0.036, 0.006), GLASS, nu=6, nv=12)


def build_770k_cockpit_and_windshield(mb: MeshBuilder):
    # Upright split-V chrome-framed windshield
    nu, nv = 16, 8
    u = np.linspace(-1.0, 1.0, nu)
    v = np.linspace(0.0, 1.0, nv)
    ws = np.zeros((nv, nu, 3), dtype=np.float64)
    for j, t in enumerate(v):
        w = 0.65 - 0.03 * t
        yb, yt = 1.14, 1.54
        zb = -0.75 + 0.08 * np.abs(u)
        zt = -0.62 + 0.08 * np.abs(u)
        ws[j, :, 0] = u * w
        ws[j, :, 1] = yb + (yt - yb) * t
        ws[j, :, 2] = zb + (zt - zb) * t
    mb.add_grid(ws, GLASS, flip=False, smooth=True)
    mb.add_tube(ws[0], 0.013, CHROME, segs=8)
    mb.add_tube(ws[-1], 0.014, CHROME, segs=8)
    mb.add_tube(ws[:, 0], 0.015, CHROME, segs=8)
    mb.add_tube(ws[:, -1], 0.015, CHROME, segs=8)
    # Center V-divider bar
    mb.add_tube([(0.0, 1.14, -0.75), (0.0, 1.54, -0.62)], 0.012, CHROME, segs=8)

    # Underbody chassis & cabin floor
    mb.add_box((0.0, 0.31, 0.0), (0.48, 0.05, 2.28), MATTE_BLACK, subdiv=(6, 14))
    mb.add_box((0.0, 0.37, 0.12), (0.64, 0.04, 1.05), TRIM_BLACK, subdiv=(6, 8))
    mb.add_box((0.0, 0.72, -0.74), (0.65, 0.38, 0.04), TRIM_BLACK, subdiv=(6, 4))
    mb.add_box((0.0, 0.74, 1.02), (0.66, 0.34, 0.04), TRIM_TAN, subdiv=(6, 4))

    # Classic walnut/tan dashboard + twin chrome VDO gauges
    mb.add_box((0.0, 1.06, -0.66), (0.63, 0.10, 0.08), TRIM_TAN, subdiv=(6, 2))
    for gx in (-0.43, -0.30, 0.0):
        mb.add_cylinder((gx, 1.06, -0.615), (gx, 1.06, -0.602), 0.046, 0.046, CHROME, segs=16)
        mb.add_cylinder((gx, 1.06, -0.608), (gx, 1.06, -0.600), 0.039, 0.039, CREAM, segs=16)

    # Classic 4-spoke slender ivory/chrome banjo steering wheel
    wc = np.array(WHEEL_CENTER)
    R_w = rot_matrix(rx=WHEEL_PHI)
    mb.add_cylinder(wc + np.array([0.0, 0.0, -0.24]) @ R_w.T, wc, 0.020, 0.018, TRIM_BLACK, segs=10)
    th_w = np.linspace(0, 2 * np.pi, 40)
    rim_l = np.stack([0.212 * np.cos(th_w), 0.212 * np.sin(th_w), np.zeros_like(th_w)], axis=-1)
    mb.add_tube(rim_l @ R_w.T + wc, 0.0092, CREAM, segs=12, closed_ends=False, smooth=True)
    for k in range(4):
        a = np.pi / 4 + k * np.pi / 2
        for off in (-0.010, 0.0, 0.010):
            px, py = -np.sin(a) * off, np.cos(a) * off
            p0 = np.array([px, py, 0.010]) @ R_w.T + wc
            p1 = np.array([0.206 * np.cos(a) + px * 0.85, 0.206 * np.sin(a) + py * 0.85, 0.0]) @ R_w.T + wc
            mb.add_cylinder(p0, p1, 0.0028, 0.0028, CHROME, segs=6)
    mb.add_ellipsoid(wc + np.array([0.0, 0.0, 0.012]) @ R_w.T, (0.028, 0.028, 0.010), CREAM, nu=8, nv=14, rot=(WHEEL_PHI, 0, 0))

    # Front & rear classic pleated leather grand tourer seats!
    add_pleated_seat(mb, -0.32, 0.45, 0.24, width=0.52, depth=0.46, back_h=0.52, recline=0.20, leather_m=TRIM_TAN, mirror_x=True)
    add_pleated_seat(mb, -0.32, 0.47, 0.90, width=0.50, depth=0.44, back_h=0.48, recline=0.18, leather_m=TRIM_TAN, mirror_x=True)

    # Chrome door handles on front & rear coach doors
    for zd in (0.14, 0.28):
        mb.add_box((0.755, 0.96, zd), (0.016, 0.012, 0.06), CHROME, mirror_x=True)


def build_770k_wheel():
    """Tall classic 1936 pre-war Mercedes 770K artillery/disc wheel with chrome center hubcap."""
    mb = MeshBuilder()
    hw = WHEEL_W * 0.5
    prof = [
        (-hw * 0.84, R_RIM),
        (-hw * 0.99, R_RIM + 0.048),
        (-hw * 1.00, R_RIM + 0.102),
        (-hw * 0.90, R_WHEEL - 0.016),
        (-hw * 0.65, R_WHEEL),
        (0.0, R_WHEEL + 0.002),
        (hw * 0.65, R_WHEEL),
        (hw * 0.90, R_WHEEL - 0.016),
        (hw * 1.00, R_RIM + 0.102),
        (hw * 0.99, R_RIM + 0.048),
        (hw * 0.84, R_RIM),
    ]
    n_seg = 44
    th = np.linspace(0, 2 * np.pi, n_seg)
    tg = np.zeros((len(prof), n_seg, 3), dtype=np.float64)
    for i, (px, pr) in enumerate(prof):
        tg[i, :, 0] = px
        tg[i, :, 1] = pr * np.sin(th)
        tg[i, :, 2] = pr * np.cos(th)
    mb.add_grid(tg, TYRE, flip=True, smooth=True)
    mb.add_cylinder((-hw * 0.60, 0.0, 0.0), (hw * 0.14, 0.0, 0.0), R_RIM * 0.78, R_RIM * 0.78, DISC, segs=32)

    barrel = [(-hw * 0.84, R_RIM - 0.006), (-hw * 0.84, R_RIM + 0.004), (hw * 0.72, R_RIM - 0.008), (hw * 0.88, R_RIM + 0.003), (hw * 0.92, R_RIM - 0.025)]
    bg = np.zeros((len(barrel), n_seg, 3), dtype=np.float64)
    for i, (px, pr) in enumerate(barrel):
        bg[i, :, 0] = px
        bg[i, :, 1] = pr * np.sin(th)
        bg[i, :, 2] = pr * np.cos(th)
    mb.add_grid(bg, CHROME, flip=False, smooth=True)

    # Classic solid/slotted artillery wheel face + wide chrome center hubcap
    for k in range(12):
        a0 = 2 * np.pi * k / 12
        am = np.linspace(a0 - 0.19, a0 + 0.19, 4)
        sg = np.zeros((3, 4, 3), dtype=np.float64)
        for i, (px, pr) in enumerate([(hw * 0.64, 0.125), (hw * 0.74, 0.190), (hw * 0.84, 0.236)]):
            sg[i, :, 0] = px
            sg[i, :, 1] = pr * np.sin(am)
            sg[i, :, 2] = pr * np.cos(am)
        mb.add_grid(sg, RIM, flip=True, smooth=True)

    cap_prof = [(hw * 0.64, 0.142), (hw * 0.90, 0.118), (hw * 0.98, 0.075), (hw * 1.00, 0.001)]
    cg = np.zeros((len(cap_prof), 28, 3), dtype=np.float64)
    th_c = np.linspace(0, 2 * np.pi, 28)
    for i, (px, pr) in enumerate(cap_prof):
        cg[i, :, 0] = px
        cg[i, :, 1] = pr * np.sin(th_c)
        cg[i, :, 2] = pr * np.cos(th_c)
    mb.add_grid(cg, CHROME, flip=True, smooth=True)
    return mb.build()


def build_770k_cockpit(outdir):
    CK_PAINT, CK_DIALS, CK_MIRROR, CK_WING, CK_SCREEN, CK_SIDE = 18, 20, 24, 25, 26, 27
    CK_CHROME, CK_BLACK_GLOSS = 7, 5
    CK_LEATHER, CK_PLASTIC, CK_GLOSS, CK_METAL, CK_FABRIC = 90, 91, 92, 93, 94

    sheet = make_classic_atlas(seed=1936, size=512, leather_rgb=(0.48, 0.25, 0.14))
    cabin, wheel, glass = CkMesh(), CkMesh(), CkMesh()

    # Long painted bonnet + side pontoon fender ridges + radiator star visible down the hood!
    z_h = np.linspace(-2.42, -0.74, 28)
    u_h = np.linspace(-1.0, 1.0, 24)
    hood_ck = np.zeros((len(z_h), len(u_h), 3), dtype=np.float64)
    for i, z in enumerate(z_h):
        t = (z + 2.42) / 1.68
        hw = 0.34 + 0.32 * (t ** 0.85)
        y_top, y_st = 1.16 + 0.04 * t, 1.04 + 0.04 * t
        hood_ck[i, :, 0] = u_h * hw
        hood_ck[i, :, 1] = y_st + (y_top - y_st) * np.cos(u_h * np.pi / 2) ** 0.85
        hood_ck[i, :, 2] = z
    cabin.add_grid(hood_ck, CK_PAINT, flip=True)
    cabin.add_tube([(0.0, 1.166, -2.40), (0.0, 1.206, -0.75)], 0.007, CK_CHROME, segs=8)
    # Swept front fender crests peeking left & right beyond radiator
    zs_f = np.linspace(-2.35, -0.95, 18)
    fg_l = np.zeros((len(zs_f), 5, 3), dtype=np.float64)
    for i, z in enumerate(zs_f):
        yc = 0.42 + 0.53 * (np.maximum(0.0, np.cos(((z + 1.80) / 0.60) * np.pi / 2)) ** 0.72) if z < -1.80 else 0.95 - 0.64 * (smoothstep(-1.80, -0.92, z) ** 1.25)
        fg_l[i, :, 0] = np.linspace(0.56, 0.92, 5)
        fg_l[i, :, 1] = yc + np.array([-0.02, 0.015, 0.022, 0.008, -0.04])
        fg_l[i, :, 2] = z
    cabin.add_grid(fg_l, CK_PAINT, flip=True, mirror_x=True)
    # Standing radiator star mascot visible at nose tip
    cabin.add_tube([(0.0, 1.17, -2.41), (0.0, 1.22, -2.41)], 0.014, CK_CHROME, segs=10)
    th_s = np.linspace(0, 2 * np.pi, 28)
    cabin.add_tube(np.stack([0.052 * np.cos(th_s), 1.270 + 0.052 * np.sin(th_s), np.full_like(th_s, -2.41)], axis=-1),
                   0.0045, CK_CHROME, segs=8)
    for k in range(3):
        a = np.pi / 2 + k * 2 * np.pi / 3
        cabin.add_tube([(0.0, 1.270, -2.41), (0.048 * np.cos(a), 1.270 + 0.048 * np.sin(a), -2.41)], 0.003, CK_CHROME, segs=6)

    # Door coaming roll, burled walnut wood cappings & stitched saddle leather door panels
    z_dc = np.linspace(-0.74, 0.56, 14)
    coam = np.zeros((len(z_dc), 4, 3), dtype=np.float64)
    for i, z in enumerate(z_dc):
        xe = 0.66 + 0.075 * smoothstep(-0.74, -0.10, z)
        ye = 1.08 + 0.04 * np.sin(smoothstep(-0.74, 1.55, z) * np.pi)
        coam[i] = [(xe, ye, z), (xe - 0.035, ye + 0.012, z), (xe - 0.10, ye + 0.008, z), (xe - 0.11, 0.56, z)]
    cabin.add_grid(coam[:, :2], CK_PAINT, flip=True, mirror_x=True)
    cabin.add_grid(coam[:, 1:3], CK_GLOSS, uv_box=ATLAS_UV["walnut"], flip=True, mirror_x=True)
    cabin.add_grid(coam[:, 2:], CK_LEATHER, uv_box=ATLAS_UV["leather_tan"], flip=True, mirror_x=True)

    # Gently curved book-matched burled walnut dashboard + saddle leather cowl eyebrow
    xs_d = np.linspace(-0.64, 0.64, 30)
    ys_d = np.linspace(0.955, 1.138, 10)
    dash_g = np.zeros((len(ys_d), len(xs_d), 3), dtype=np.float64)
    for j, y in enumerate(ys_d):
        t = (y - 0.955) / (1.138 - 0.955)
        dash_g[j, :, 0] = xs_d
        dash_g[j, :, 1] = y - 0.010 * (xs_d / 0.64) ** 2
        dash_g[j, :, 2] = -0.614 - 0.038 * (xs_d / 0.64) ** 2 - 0.016 * t
    cabin.add_grid(dash_g, CK_GLOSS, uv_box=ATLAS_UV["walnut"], flip=False)

    pad_x = np.linspace(-0.65, 0.65, 28)
    pad_u = np.linspace(0.0, np.pi, 10)
    pad_g = np.zeros((len(pad_x), len(pad_u), 3), dtype=np.float64)
    for i, x in enumerate(pad_x):
        arc_z = -0.038 * (x / 0.64) ** 2
        y_drop = -0.010 * (x / 0.64) ** 2
        pad_g[i, :, 0] = x
        pad_g[i, :, 1] = 1.138 + y_drop + 0.022 * np.sin(pad_u)
        pad_g[i, :, 2] = -0.755 + arc_z + 0.135 * (1.0 - np.cos(pad_u)) * 0.5
    cabin.add_grid(pad_g, CK_LEATHER, uv_box=ATLAS_UV["leather_tan"], flip=True)

    # Recessed black-Bakelite VDO gauge binnacle + twin large chrome-ringed pre-war dials + center clock
    cabin.add_box((-0.34, 1.070, -0.630), (0.195, 0.064, 0.004), CK_BLACK_GLOSS)
    for gx, u0, u1 in ((-0.440, 0.04, 0.44), (-0.300, 0.56, 0.96)):
        gz = -0.602 - 0.036 * (gx / 0.64) ** 2
        cabin.add_dial_pod((gx, 1.070, gz), 0.045, -0.05, u0, u1, bezel_m=CK_CHROME, cup_m=CK_BLACK_GLOSS, rim_w=0.005)
    cabin.add_dial_pod((0.0, 1.072, -0.598), 0.034, -0.04, 0.44, 0.56, bezel_m=CK_CHROME, cup_m=CK_BLACK_GLOSS, rim_w=0.0045)

    # Pre-war Bakelite/ivory rotary & pull switches + passenger chrome grab handle + walnut glovebox
    for kx in (-0.16, -0.09, 0.09, 0.16):
        kz = -0.614 - 0.038 * (kx / 0.64) ** 2
        cabin.add_tube([(kx, 1.012, kz), (kx, 1.012, kz + 0.016)], 0.0055, CK_CHROME, segs=10)
        cabin.add_ellipsoid((kx, 1.012, kz + 0.018), (0.009, 0.009, 0.005), 34)
    cabin.add_tube([(0.24, 1.055, -0.622), (0.26, 1.055, -0.568), (0.52, 1.055, -0.568), (0.54, 1.055, -0.635)],
                   0.007, CK_CHROME, segs=10)

    # Under-dash dark wool carpet bulkhead & transmission tunnel
    cabin.add_quad((-0.64, 0.42, -0.66), (0.64, 0.42, -0.66), (0.64, 0.955, -0.62), (-0.64, 0.955, -0.62),
                   CK_FABRIC, uv_box=ATLAS_UV["carpet"])

    # Split-V cast chrome windshield + top wiper motors + side mirror & hanging center mirror
    nu_w, nv_w = 20, 8
    u_w, v_w = np.linspace(-1.0, 1.0, nu_w), np.linspace(0.0, 1.0, nv_w)
    ws = np.zeros((nv_w, nu_w, 3), dtype=np.float64)
    for j, t in enumerate(v_w):
        w = 0.65 - 0.03 * t
        ws[j, :, 0] = u_w * w
        ws[j, :, 1] = 1.14 + 0.40 * t
        ws[j, :, 2] = (-0.75 + 0.08 * np.abs(u_w)) * (1 - t) + (-0.62 + 0.08 * np.abs(u_w)) * t
    glass.add_grid(ws, CK_SCREEN, uv_box=(0.04, 0.04, 0.96, 0.96))
    cabin.add_tube(ws[0], 0.013, CK_CHROME, segs=10)
    cabin.add_tube(ws[-1], 0.014, CK_CHROME, segs=10)
    cabin.add_tube(ws[:, 0], 0.015, CK_CHROME, segs=10)
    cabin.add_tube(ws[:, -1], 0.015, CK_CHROME, segs=10)
    cabin.add_tube([(0.0, 1.14, -0.75), (0.0, 1.54, -0.62)], 0.012, CK_CHROME, segs=10)
    for wx in (-0.32, 0.32):
        cabin.add_ellipsoid((wx, 1.535, -0.60), (0.026, 0.018, 0.022), CK_CHROME)

    # Tall center mirror stalk & beveled chrome mirror
    cabin.add_tube([(0.0, 1.15, -0.72), (0.0, 1.46, -0.63)], 0.0055, CK_CHROME, segs=10)
    cabin.add_box((0.0, 1.46, -0.626), (0.072, 0.021, 0.007), CK_CHROME)
    cabin.add_quad((-0.066, 1.444, -0.618), (0.066, 1.444, -0.618), (0.066, 1.476, -0.618), (-0.066, 1.476, -0.618),
                   CK_MIRROR, uv_box=(0.05, 0.05, 0.95, 0.95))

    # Wing mirror
    cabin.add_tube([(-0.72, 1.14, -0.78), (-0.82, 1.21, -0.78)], 0.0085, CK_CHROME, segs=10)
    cabin.add_ellipsoid((-0.83, 1.22, -0.775), (0.044, 0.044, 0.022), CK_CHROME)
    cabin.add_quad((-0.865, 1.185, -0.748), (-0.795, 1.185, -0.748), (-0.795, 1.255, -0.748), (-0.865, 1.255, -0.748),
                   CK_WING, uv_box=(0.05, 0.05, 0.95, 0.95))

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
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(prevdir, exist_ok=True)

    # Wide .car format (positions / 10000) since 770K length reaches z ~ 2.65m
    k = 10000.0
    magic = 827479124
    for suffix, lite in (("", False), ("-lite", True)):
        mb = MeshBuilder()
        build_770k_body(mb, lite=lite)
        bp_raw, bn_raw, bt_raw, btag_raw = mb.build()
        wp_raw, wn_raw, wt_raw, wtag_raw = build_770k_wheel()
        header = struct.pack("<I6f", magic, HALF_TRACK, R_WHEEL, R_WHEEL, Z_REAR, Z_FRONT, float(bp_raw[:, 2].max()))

        bp, bn, bt, btag = smooth_weld_by_tag(bp_raw, bn_raw, bt_raw, btag_raw, 0.0008)
        wp, wn, wt, wtg = weld(wp_raw, wn_raw, wt_raw, wtag_raw, 0.0005, nbins=4)
        data = header + pack(bp, bn, bt, btag, k) + pack(wp, wn, wt, wtg, k)
        path = os.path.join(outdir, f"mb-770k{suffix}.car")
        open(path, "wb").write(data)
        print(f"mb-770k{suffix}.car: body={len(bt)} tris, wheel={len(wt)} tris, size={len(data)//1024} KB")
        hdr, meshes = preview_car.read_car(path)
        preview_car.sheet(*preview_car.assemble(hdr, meshes), os.path.join(prevdir, f"mb-770k{suffix}.png"))

    build_770k_cockpit(outdir)


if __name__ == "__main__":
    main()

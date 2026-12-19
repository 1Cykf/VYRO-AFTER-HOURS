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
    AMBER, BLUE, CHROME, CREAM, DISC, GLASS, GLOSS_BLACK, HEADLAMP, MATTE_BLACK,
    PAINT, RIM, TAIL, TRIM_BLACK, TRIM_GREY, TRIM_TAN, TYRE,
    CkMesh, MeshBuilder, add_mercedes_star, pack, rot_matrix, smooth_weld_by_tag, smoothstep, weld,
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

    # 2. Tall Upright Chrome Mercedes Radiator Grille + Standing 3-Pointed Star Mascot (z=-2.42)
    rx_g = 0.34
    # Arched radiator surround
    th_r = np.linspace(0.0, np.pi, 22)
    arch_pts = np.stack([rx_g * np.cos(th_r), 1.04 + 0.13 * np.sin(th_r), np.full_like(th_r, -2.435)], axis=-1)
    rad_path = np.vstack([
        np.array([[rx_g, 0.46, -2.435]]),
        arch_pts,
        np.array([[-rx_g, 0.46, -2.435], [rx_g, 0.46, -2.435]]),
    ])
    mb.add_tube(rad_path, 0.022, CHROME, segs=10, closed_ends=False)
    # Dark radiator core + vertical chrome slats + center V-spine
    mb.add_box((0.0, 0.78, -2.41), (0.32, 0.32, 0.022), MATTE_BLACK, subdiv=(8, 8))
    for sx in np.linspace(-0.28, 0.28, 11):
        h_top = 1.04 + 0.125 * np.sqrt(max(0.0, 1.0 - (sx / rx_g) ** 2))
        mb.add_cylinder((sx, 0.47, -2.432), (sx, h_top, -2.432), 0.006, 0.006, CHROME, segs=6)
    mb.add_cylinder((0.0, 0.46, -2.455), (0.0, 1.17, -2.455), 0.014, 0.014, CHROME, segs=8)
    # Blue Mercedes badge at top of radiator + upright standing 3-pointed star mascot!
    mb.add_ellipsoid((0.0, 1.115, -2.455), (0.026, 0.026, 0.008), BLUE, nu=8, nv=12)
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
    # Chrome headlamp crossbar across front
    mb.add_tube([(-0.62, 0.74, -2.26), (0.0, 0.76, -2.32), (0.62, 0.74, -2.26)], 0.014, CHROME, segs=8)

    # Large classic chrome drum headlamps (x = ±0.50, y = 0.88, z = -2.26)
    hx, hy, hz = 0.50, 0.88, -2.26
    mb.add_cylinder((hx, 0.75, hz), (hx, hy - 0.06, hz), 0.018, 0.016, CHROME, segs=10, mirror_x=True)
    mb.add_ellipsoid((hx, hy, hz + 0.03), (0.115, 0.115, 0.125), CHROME, nu=12, nv=20, mirror_x=True)
    mb.add_ellipsoid((hx, hy, hz - 0.075), (0.095, 0.095, 0.018), HEADLAMP, nu=8, nv=16, mirror_x=True)
    mb.add_ellipsoid((hx, hy, hz - 0.092), (0.102, 0.102, 0.014), GLASS, nu=8, nv=16, mirror_x=True)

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

    # Classic 4-spoke large ivory/chrome steering wheel
    wc = np.array(WHEEL_CENTER)
    R_w = rot_matrix(rx=WHEEL_PHI)
    mb.add_cylinder(wc + np.array([0.0, 0.0, -0.24]) @ R_w.T, wc, 0.022, 0.020, TRIM_BLACK, segs=10)
    th_w = np.linspace(0, 2 * np.pi, 36)
    rim_l = np.stack([0.215 * np.cos(th_w), 0.215 * np.sin(th_w), np.zeros_like(th_w)], axis=-1)
    mb.add_tube(rim_l @ R_w.T + wc, 0.013, CREAM, segs=10, closed_ends=False)
    for k in range(4):
        a = np.pi / 4 + k * np.pi / 2
        p1 = np.array([0.210 * np.cos(a), 0.210 * np.sin(a), 0.0]) @ R_w.T + wc
        mb.add_cylinder(wc, p1, 0.010, 0.008, CHROME, segs=8)
    mb.add_ellipsoid(wc + np.array([0.0, 0.0, 0.010]) @ R_w.T, (0.042, 0.042, 0.016), CREAM, nu=8, nv=14, rot=(WHEEL_PHI, 0, 0))

    # Front & rear classic bench leather seats (4-seat grand tourer!)
    for z_seat in (-0.02, 0.66):
        mb.add_ellipsoid((0.0, 0.56, z_seat), (0.56, 0.11, 0.25), TRIM_TAN, nu=10, nv=18)
        mb.add_ellipsoid((0.0, 0.85, z_seat + 0.24), (0.56, 0.27, 0.10), TRIM_TAN, nu=10, nv=18, rot=(-0.20, 0.0, 0.0))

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
    CK_PAINT, CK_DIALS, CK_MIRROR, CK_WING, CK_SCREEN = 18, 20, 24, 25, 26
    CK_LEATHER, CK_METAL = 90, 93

    W_tex, H_tex = 256, 128
    rng = np.random.default_rng(1936)
    sheet = np.zeros((H_tex, W_tex, 3), dtype=np.uint8)
    sheet[:, :W_tex // 2] = np.clip(np.array([122, 72, 42])[None, None, :] + rng.integers(-6, 7, (H_tex, W_tex // 2, 3)), 0, 255)
    sheet[:, W_tex // 2:] = np.clip(np.array([205, 210, 215])[None, None, :] + rng.integers(-5, 6, (H_tex, W_tex // 2, 3)), 0, 255)

    cabin, wheel, glass = CkMesh(), CkMesh(), CkMesh()

    # Long painted bonnet + radiator cap + standing 3-pointed star visible ahead!
    z_h = np.linspace(-2.42, -0.74, 20)
    u_h = np.linspace(-1.0, 1.0, 16)
    hood_ck = np.zeros((len(z_h), len(u_h), 3), dtype=np.float64)
    for i, z in enumerate(z_h):
        t = (z + 2.42) / 1.68
        hw = 0.34 + 0.32 * (t ** 0.85)
        y_top, y_st = 1.16 + 0.04 * t, 1.04 + 0.04 * t
        hood_ck[i, :, 0] = u_h * hw
        hood_ck[i, :, 1] = y_st + (y_top - y_st) * np.cos(u_h * np.pi / 2) ** 0.85
        hood_ck[i, :, 2] = z
    cabin.add_grid(hood_ck, CK_PAINT, flip=True)
    cabin.add_tube([(0.0, 1.166, -2.40), (0.0, 1.206, -0.75)], 0.008, CK_METAL, segs=6)
    # Standing radiator star mascot visible at nose tip
    cabin.add_tube([(0.0, 1.17, -2.41), (0.0, 1.22, -2.41)], 0.015, CK_METAL, segs=10)
    th_s = np.linspace(0, 2 * np.pi, 24)
    cabin.add_tube(np.stack([0.052 * np.cos(th_s), 1.270 + 0.052 * np.sin(th_s), np.full_like(th_s, -2.41)], axis=-1),
                   0.005, CK_METAL, segs=6)

    # Walnut dash + leather cowl + twin VDO gauges
    cabin.add_quad((-0.63, 0.96, -0.62), (0.63, 0.96, -0.62), (0.63, 1.14, -0.64), (-0.63, 1.14, -0.64),
                   65, uv_box=(0.05, 0.05, 0.45, 0.95))
    cabin.add_quad((-0.64, 1.14, -0.64), (0.64, 1.14, -0.64), (0.64, 1.15, -0.76), (-0.64, 1.15, -0.76),
                   CK_LEATHER, uv_box=(0.05, 0.05, 0.45, 0.95))
    for gx, u_box in ((-0.440, (0.04, 0.06, 0.44, 0.94)), (-0.300, (0.56, 0.06, 0.96, 0.94))):
        th = np.linspace(0, 2 * np.pi, 24)
        bz = np.stack([gx + 0.050 * np.cos(th), 1.07 + 0.050 * np.sin(th), np.full_like(th, -0.616)], axis=-1)
        cabin.add_tube(bz, 0.005, CK_METAL, segs=8)
        r_d = 0.046
        cabin.add_quad((gx - r_d, 1.07 - r_d, -0.618), (gx + r_d, 1.07 - r_d, -0.618),
                       (gx + r_d, 1.07 + r_d, -0.622), (gx - r_d, 1.07 + r_d, -0.622),
                       CK_DIALS, uv_box=u_box)

    # Split-V chrome windshield & mirrors
    nu_w, nv_w = 16, 8
    u_w, v_w = np.linspace(-1.0, 1.0, nu_w), np.linspace(0.0, 1.0, nv_w)
    ws = np.zeros((nv_w, nu_w, 3), dtype=np.float64)
    for j, t in enumerate(v_w):
        w = 0.65 - 0.03 * t
        ws[j, :, 0] = u_w * w
        ws[j, :, 1] = 1.14 + 0.40 * t
        ws[j, :, 2] = (-0.75 + 0.08 * np.abs(u_w)) * (1 - t) + (-0.62 + 0.08 * np.abs(u_w)) * t
    glass.add_grid(ws, CK_SCREEN, uv_box=(0.04, 0.04, 0.96, 0.96))
    cabin.add_tube(ws[0], 0.013, CK_METAL, segs=8)
    cabin.add_tube(ws[-1], 0.014, CK_METAL, segs=8)
    cabin.add_tube(ws[:, 0], 0.015, CK_METAL, segs=8)
    cabin.add_tube(ws[:, -1], 0.015, CK_METAL, segs=8)
    cabin.add_tube([(0.0, 1.14, -0.75), (0.0, 1.54, -0.62)], 0.012, CK_METAL, segs=8)

    # Center mirror
    cabin.add_tube([(0.0, 1.15, -0.72), (0.0, 1.46, -0.63)], 0.006, CK_METAL, segs=8)
    cabin.add_quad((-0.072, 1.44, -0.625), (0.072, 1.44, -0.625), (0.072, 1.48, -0.625), (-0.072, 1.48, -0.625), CK_METAL)
    cabin.add_quad((-0.066, 1.444, -0.618), (0.066, 1.444, -0.618), (0.066, 1.476, -0.618), (-0.066, 1.476, -0.618),
                   CK_MIRROR, uv_box=(0.05, 0.05, 0.95, 0.95))

    # Wing mirror
    cabin.add_tube([(-0.72, 1.14, -0.78), (-0.82, 1.21, -0.78)], 0.009, CK_METAL, segs=8)
    cabin.add_ellipsoid((-0.83, 1.22, -0.775), (0.044, 0.044, 0.022), CK_METAL)
    cabin.add_quad((-0.865, 1.185, -0.748), (-0.795, 1.185, -0.748), (-0.795, 1.255, -0.748), (-0.865, 1.255, -0.748),
                   CK_WING, uv_box=(0.05, 0.05, 0.95, 0.95))

    # Rotating 4-spoke classic ivory/chrome steering wheel
    th_w = np.linspace(0, 2 * np.pi, 36)
    wheel.add_tube(np.stack([0.215 * np.cos(th_w), 0.215 * np.sin(th_w), np.zeros_like(th_w)], axis=-1), 0.013, 34, segs=12)
    for k in range(4):
        a = np.pi / 4 + k * np.pi / 2
        wheel.add_tube([(0.0, 0.0, 0.004), (0.210 * np.cos(a), 0.210 * np.sin(a), 0.0)], 0.009, CK_METAL, segs=8)
    wheel.add_ellipsoid((0.0, 0.0, 0.010), (0.042, 0.042, 0.016), 34)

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

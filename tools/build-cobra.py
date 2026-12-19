#!/usr/bin/env python3
"""Procedural 3D generator for the 1965 AC Shelby Cobra 427 Roadster.

Generates:
  - models/shelby-cobra.car
  - models/shelby-cobra-lite.car
  - models/shelby-cobra-cockpit.bin
  - models/shelby-cobra-cockpit.webp
  - tools/previews/shelby-cobra.png
  - tools/previews/shelby-cobra-lite.png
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
    AMBER, ATLAS_UV, CHROME, CREAM, DISC, GLASS, GLOSS_BLACK, HEADLAMP, MATTE_BLACK,
    PAINT, RIM, TAIL, TRIM_BLACK, TRIM_GREY, TRIM_TAN, TYRE,
    CkMesh, MeshBuilder, add_pleated_seat, add_recessed_headlamp,
    make_classic_atlas, pack, rot_matrix, smooth_weld_by_tag, smoothstep, weld, write_cockpit_pack,
)

Z_FRONT = -1.143
Z_REAR = 1.143
HALF_TRACK = 0.715
R_WHEEL = 0.338
R_RIM = 0.195
WHEEL_W = 0.225
R_ARCH = 0.392

EYE = (-0.345, 0.990, 0.160)
WHEEL_CENTER = (-0.345, 0.790, -0.435)
WHEEL_PHI = -0.42


def cobra_dimensions(z):
    """Muscular flared-haunch 427 Cobra body proportions over z in [-1.98, 2.00]."""
    w = 0.815 * np.ones_like(z)
    # Taper nose smoothly from z=-1.35 to -1.98
    t_nose = smoothstep(-1.98, -1.35, z)
    w = np.where(z < -1.35, 0.50 + 0.335 * (t_nose ** 0.56), w)
    # Flared 427 front & rear wheel arch swells
    w += 0.068 * np.exp(-((z - Z_FRONT) / 0.34) ** 2)
    w += 0.078 * np.exp(-((z - Z_REAR) / 0.38) ** 2)
    # Taper rounded tail from z=1.35 to 2.00
    t_tail = smoothstep(1.35, 2.00, z)
    w -= 0.265 * (t_tail ** 1.25)

    y_bot = np.full_like(z, 0.158)
    y_bot += 0.150 * smoothstep(-1.40, -1.98, z) ** 1.4
    y_bot += 0.160 * smoothstep(1.38, 2.00, z) ** 1.35

    y_belt = np.interp(
        z,
        [-1.98, -1.78, -1.42, -1.14, -0.68, -0.05, 0.55, 1.14, 1.62, 2.00],
        [0.575, 0.695, 0.770, 0.805, 0.795, 0.750, 0.805, 0.835, 0.765, 0.625],
    )
    y_center = np.interp(
        z,
        [-1.98, -1.76, -1.40, -1.14, -0.68, 0.55, 0.82, 1.25, 1.68, 2.00],
        [0.585, 0.690, 0.775, 0.815, 0.840, 0.825, 0.845, 0.825, 0.745, 0.635],
    )
    return w, y_bot, y_belt, y_center


def arch_cutout_y(z):
    _, y_bot, _, _ = cobra_dimensions(z)
    y_open = y_bot.copy()
    for za in (Z_FRONT, Z_REAR):
        dz = np.abs(z - za)
        inside = dz < R_ARCH
        y_arch = R_WHEEL + np.sqrt(np.maximum(0.0, R_ARCH ** 2 - dz ** 2))
        y_open = np.where(inside, np.maximum(y_open, y_arch), y_open)
    return y_open


def arch_flare(z, y):
    flare = np.zeros_like(z)
    for za in (Z_FRONT, Z_REAR):
        dz = np.abs(z - za)
        r_hub = np.hypot(dz, y - R_WHEEL)
        band = np.exp(-((r_hub - (R_ARCH + 0.025)) / 0.042) ** 2)
        above = smoothstep(R_WHEEL - 0.02, R_WHEEL + 0.14, y)
        z_mask = 1.0 - smoothstep(R_ARCH + 0.02, R_ARCH + 0.15, dz)
        flare += 0.042 * band * above * z_mask
    return flare


def build_cobra_body(mb: MeshBuilder, lite=False):
    s = 0.48 if lite else 1.0
    z_vals = np.unique(np.concatenate([
        np.linspace(-1.98, -1.72, max(6, int(12 * s))),
        np.linspace(-1.72, -1.48, max(5, int(10 * s))),
        np.linspace(-1.48, -0.74, max(16, int(32 * s))),
        np.linspace(-0.74, -0.35, max(8, int(14 * s))),
        np.linspace(-0.35, 0.54, max(10, int(18 * s))),
        np.linspace(0.54, 0.78, max(5, int(10 * s))),
        np.linspace(0.78, 1.52, max(16, int(32 * s))),
        np.linspace(1.52, 2.00, max(10, int(18 * s))),
    ]))
    nz = len(z_vals)
    w_arr, _, y_belt_arr, _ = cobra_dimensions(z_vals)
    y_open_arr = arch_cutout_y(z_vals)

    # 1. Outer flank skin
    nv_side = 10 if lite else 18
    v_side = np.linspace(0.0, 1.0, nv_side)
    side_grid = np.zeros((nz, nv_side, 3), dtype=np.float64)
    for i, z in enumerate(z_vals):
        y0, y1 = y_open_arr[i], y_belt_arr[i]
        ys = y0 + (y1 - y0) * v_side
        tuck_low = 0.085 * ((1.0 - smoothstep(0.15, 0.44, ys)) ** 1.6)
        tuck_top = 0.050 * (v_side ** 2.2)
        xs = w_arr[i] - tuck_low - tuck_top + arch_flare(np.full_like(ys, z), ys)
        nose_r = smoothstep(-1.68, -1.98, z)
        tail_r = smoothstep(1.70, 2.00, z)
        xs *= 1.0 - (0.16 * nose_r + 0.08 * tail_r) * (1.0 - np.sin(np.pi * np.clip(v_side, 0.08, 0.92))) ** 1.3
        xs -= 0.036 * nose_r * (v_side ** 3.0)
        z_curve = np.full_like(ys, z)
        if z < -1.68:
            z_curve += 0.055 * nose_r * (1.0 - v_side * 0.45)
        side_grid[i, :, 0] = xs
        side_grid[i, :, 1] = ys
        side_grid[i, :, 2] = z_curve
    mb.add_grid(side_grid, PAINT, flip=True, mirror_x=True, smooth=True)

    # 2. Wheel arch lips & dark recessed wheelhouse drums
    for za in (Z_FRONT, Z_REAR):
        angs = np.linspace(-0.08, np.pi + 0.08, 26)
        ca, sa = np.cos(angs), np.sin(angs)
        arch_z = np.clip(za - R_ARCH * ca, za - R_ARCH + 0.005, za + R_ARCH - 0.005)
        arch_y = R_WHEEL + R_ARCH * sa
        w_a, _, _, _ = cobra_dimensions(arch_z)
        x_out = w_a + arch_flare(arch_z, arch_y) - 0.085 * ((1.0 - smoothstep(0.15, 0.44, arch_y)) ** 1.6)
        lip = np.zeros((len(angs), 3, 3), dtype=np.float64)
        lip[:, 0] = np.stack([x_out, arch_y, arch_z], axis=-1)
        lip[:, 1] = np.stack([x_out - 0.025, arch_y - 0.012, arch_z], axis=-1)
        lip[:, 2] = np.stack([x_out - 0.055, arch_y - 0.022, arch_z], axis=-1)
        mb.add_grid(lip, PAINT, flip=True, mirror_x=True, smooth=True)

        r_d = 0.355
        dz_d = np.clip(za - r_d * ca, za - r_d, za + r_d)
        dy_d = R_WHEEL + r_d * sa
        tub = np.zeros((len(angs), 3, 3), dtype=np.float64)
        tub[:, 0] = lip[:, 2]
        tub[:, 1] = np.stack([np.full_like(dy_d, 0.44), dy_d, dz_d], axis=-1)
        tub[:, 2] = np.stack([np.full_like(dy_d, 0.44), np.full_like(dy_d, 0.20), dz_d], axis=-1)
        mb.add_grid(tub, MATTE_BLACK, flip=True, mirror_x=True, smooth=True)

    # 3. Hood & front fender crown (z <= -0.68) + 427 Hood Scoop
    z_hood = z_vals[z_vals <= -0.675]
    x_he, y_he, z_he = side_grid[:len(z_hood), -1, 0], side_grid[:len(z_hood), -1, 1], side_grid[:len(z_hood), -1, 2]
    _, _, _, y_hc = cobra_dimensions(z_hood)
    nu_h = 16 if lite else 26
    u_h = np.linspace(-1.0, 1.0, nu_h)
    hood_grid = np.zeros((len(z_hood), nu_h, 3), dtype=np.float64)
    for i, z in enumerate(z_hood):
        xe, ye, ze, yc = x_he[i], y_he[i], z_he[i], y_hc[i]
        ridge = np.exp(-((np.abs(u_h) - 0.72) / 0.18) ** 2) * 0.016 * smoothstep(-1.95, -1.42, z)
        hood_grid[i, :, 0] = u_h * xe
        hood_grid[i, :, 1] = yc + (ye - yc) * (np.abs(u_h) ** 2.05) + ridge - 0.010 * (np.abs(u_h) ** 6)
        hood_grid[i, :, 2] = z + (ze - z) * (np.abs(u_h) ** 2.0)
    mb.add_grid(hood_grid, PAINT, flip=True, smooth=True)

    # Signature 427 Cobra Hood Scoop (z in [-1.32, -0.78])
    sc_z = np.linspace(-1.32, -0.78, 12)
    sc_u = np.linspace(-1.0, 1.0, 14)
    sc_grid = np.zeros((len(sc_z), len(sc_u), 3), dtype=np.float64)
    for i, z in enumerate(sc_z):
        t = (z + 1.32) / 0.54
        hw_s = 0.14 + 0.03 * (1.0 - t)
        _, _, _, yc = cobra_dimensions(np.array([z]))
        h_s = 0.048 * (1.0 - t ** 1.7) + 0.008
        sc_grid[i, :, 0] = sc_u * hw_s
        sc_grid[i, :, 1] = yc[0] - 0.004 + h_s * np.cos(sc_u * np.pi / 2) ** 0.7
        sc_grid[i, :, 2] = z
    mb.add_grid(sc_grid, PAINT, flip=True, smooth=True)
    # Dark open scoop mouth facing forward
    mb.add_ellipsoid((0.0, 0.835, -1.315), (0.125, 0.028, 0.012), MATTE_BLACK, nu=8, nv=14)
    mb.add_tube(sc_grid[0], 0.006, CHROME, segs=6)

    # 4. Rear decklid & boot (z >= 0.54)
    i_rs = int(np.searchsorted(z_vals, 0.535))
    z_deck = z_vals[i_rs:]
    x_de, y_de, z_de = side_grid[i_rs:, -1, 0], side_grid[i_rs:, -1, 1], side_grid[i_rs:, -1, 2]
    _, _, _, y_dc = cobra_dimensions(z_deck)
    deck_grid = np.zeros((len(z_deck), nu_h, 3), dtype=np.float64)
    for i, z in enumerate(z_deck):
        xe, ye, ze, yc = x_de[i], y_de[i], z_de[i], y_dc[i]
        deck_grid[i, :, 0] = u_h * xe
        deck_grid[i, :, 1] = yc + (ye - yc) * (np.abs(u_h) ** 2.0)
        deck_grid[i, :, 2] = z + (ze - z) * (np.abs(u_h) ** 2.0)
    mb.add_grid(deck_grid, PAINT, flip=True, smooth=True)

    # 5. Cockpit coaming & door tops
    i_c0, i_c1 = len(z_hood) - 1, i_rs + 1
    z_cab = z_vals[i_c0:i_c1]
    coam = np.zeros((len(z_cab), 5, 3), dtype=np.float64)
    for i, z in enumerate(z_cab):
        xe, ye = side_grid[i_c0 + i, -1, 0], side_grid[i_c0 + i, -1, 1]
        xi = xe - 0.130
        coam[i] = [(xe, ye, z), (xe - 0.032, ye + 0.011, z), (xi + 0.032, ye + 0.012, z), (xi, ye - 0.012, z), (xi - 0.01, 0.24, z)]
    mb.add_grid(coam[:, :2], PAINT, flip=True, mirror_x=True, smooth=True)
    mb.add_grid(coam[:, 1:], TRIM_BLACK, flip=True, mirror_x=True, smooth=True)

    # 6. Front nose cone & iconic Cobra oval radiator mouth + oil cooler scoop
    build_cobra_nose(mb, side_grid[0], hood_grid[0])

    # 7. Rear rounded tail + twin round taillights + Le Mans fuel cap
    build_cobra_tail(mb, side_grid[-1], deck_grid[-1])

    # 8. Round headlamps + amber front blinkers + nerf bumperettes
    build_cobra_lamps_and_bumpers(mb)

    # 9. Signature chrome sidepipes + side fender gill vents + wing mirror + roll hoop
    build_cobra_sidepipes_and_trim(mb)

    # 10. Low swept windshield + cockpit tub + seats + 3-spoke steering wheel
    build_cobra_cockpit_and_windshield(mb)


def build_cobra_nose(mb: MeshBuilder, front_side_col, front_hood_row):
    gx, gy, gz = 0.0, 0.435, -1.985
    rx, ry = 0.325, 0.128

    top_pts = front_hood_row[::-1]
    left_pts = front_side_col[::-1].copy()
    left_pts[:, 0] *= -1.0
    bot_xs = np.linspace(left_pts[-1, 0], front_side_col[0, 0], 14)
    bot_ys = 0.275 + 0.03 * (bot_xs / front_side_col[0, 0]) ** 2
    bot_zs = -1.965 + 0.06 * (bot_xs / front_side_col[0, 0]) ** 2
    bot_pts = np.stack([bot_xs, bot_ys, bot_zs], axis=-1)
    perim = np.vstack([top_pts, left_pts[1:], bot_pts[1:], front_side_col[1:]])

    n_ang = 56
    angs = np.linspace(0, 2 * np.pi, n_ang)
    p_ang = np.mod(np.arctan2(perim[:, 1] - gy, perim[:, 0] - gx), 2 * np.pi)
    order = np.argsort(p_ang)
    p_ang, perim = p_ang[order], perim[order]
    p_ang_w = np.concatenate([p_ang - 2 * np.pi, p_ang, p_ang + 2 * np.pi])
    perim_w = np.vstack([perim, perim, perim])

    ring_out = np.stack([
        np.interp(angs, p_ang_w, perim_w[:, 0]),
        np.interp(angs, p_ang_w, perim_w[:, 1]),
        np.interp(angs, p_ang_w, perim_w[:, 2]),
    ], axis=-1)
    ca, sa = np.cos(angs), np.sin(angs)
    ring_in = np.stack([rx * ca, gy + ry * sa, gz + 0.045 * (ca ** 2)], axis=-1)

    nose_cone = np.zeros((4, n_ang, 3), dtype=np.float64)
    for k, t in enumerate([0.0, 0.35, 0.72, 1.0]):
        s = smoothstep(0.0, 1.0, t)
        nose_cone[k] = ring_out * (1.0 - s) + ring_in * s
        nose_cone[k, :, 2] -= 0.020 * np.sin(np.pi * t)
    mb.add_grid(nose_cone, PAINT, flip=False, smooth=True)

    # Dark radiator mouth + aluminum radiator core fins + chrome lip
    ring_back = np.stack([ring_in[:, 0] * 0.92, gy + (ring_in[:, 1] - gy) * 0.90, ring_in[:, 2] + 0.16], axis=-1)
    mb.add_grid(np.stack([ring_in, ring_back], axis=1), MATTE_BLACK, flip=False, smooth=True)
    back_cap = np.zeros((4, n_ang, 3), dtype=np.float64)
    for k, frac in enumerate([1.0, 0.66, 0.33, 0.0]):
        back_cap[k] = np.array([gx, gy, gz + 0.16]) * (1.0 - frac) + ring_back * frac
    mb.add_grid(back_cap, MATTE_BLACK, flip=False, smooth=False)
    mb.add_tube(ring_in, 0.011, CHROME, segs=10, closed_ends=False)
    # Lower oil cooler scoop
    mb.add_box((0.0, 0.275, -1.94), (0.20, 0.026, 0.04), MATTE_BLACK, subdiv=(4, 2))
    mb.add_box((0.0, 0.255, -1.86), (0.50, 0.055, 0.16), MATTE_BLACK, subdiv=(4, 2))


def build_cobra_tail(mb: MeshBuilder, rear_side_col, rear_deck_row):
    nu = len(rear_deck_row)
    u = np.linspace(-1.0, 1.0, nu)
    y_bot_e, z_bot_e = rear_side_col[0, 1], rear_side_col[0, 2]
    back_grid = np.zeros((10, nu, 3), dtype=np.float64)
    for k, frac in enumerate(np.linspace(0.0, 1.0, 10)):
        y_side_k = rear_side_col[-1, 1] + (y_bot_e - rear_side_col[-1, 1]) * frac
        x_side_k = float(np.interp(y_side_k, rear_side_col[:, 1], rear_side_col[:, 0]))
        for j in range(nu):
            xt, yt, zt = rear_deck_row[j]
            xs = u[j] * x_side_k
            yb = y_bot_e - 0.02 * (1.0 - u[j] ** 2)
            zb = z_bot_e + 0.04 * (1.0 - u[j] ** 2)
            bulge = 0.045 * np.sin(np.pi * frac) * (1.0 - 0.42 * u[j] ** 2)
            back_grid[k, j] = (xt + (xs - xt) * frac, yt + (yb - yt) * frac, zt + (zb - zt) * frac + bulge)
    mb.add_grid(back_grid, PAINT, flip=False, smooth=True)
    mb.add_box((0.0, 0.275, 1.84), (0.52, 0.05, 0.13), PAINT, rot_x=-0.12, subdiv=(6, 2))

    # Classic Cobra vertical twin round taillights seated proud of rear transom
    for ty, tag in ((0.555, TAIL), (0.475, AMBER)):
        tx, tz = 0.445, 2.025
        th = np.linspace(0, 2 * np.pi, 22)
        R_t = rot_matrix(ry=0.14, rx=0.08)
        bez = np.stack([0.036 * np.cos(th), 0.036 * np.sin(th), np.zeros_like(th)], axis=-1) @ R_t.T + np.array([tx, ty, tz])
        mb.add_tube(bez, 0.009, CHROME, segs=8, closed_ends=False, mirror_x=True)
        mb.add_ellipsoid((tx, ty, tz + 0.002), (0.032, 0.032, 0.014), tag, nu=8, nv=14, rot=(0.08, 0.14, 0.0), mirror_x=True)

    # Chrome trunk handle, license plate & Le Mans flip-top fuel cap (right rear fender)
    mb.add_box((0.0, 0.565, 2.045), (0.055, 0.011, 0.012), CHROME)
    mb.add_box((0.0, 0.445, 2.035), (0.175, 0.052, 0.008), MATTE_BLACK, subdiv=(3, 2))
    mb.add_cylinder((0.55, 0.785, 1.48), (0.55, 0.810, 1.48), 0.038, 0.036, CHROME, segs=16)


def build_cobra_lamps_and_bumpers(mb: MeshBuilder):
    # Classic round chrome-bezel Cobra headlamps seated deep in parabolic reflector cones
    hx, hy, hz = 0.535, 0.575, -1.875
    r_hl = 0.092
    tilt_x, tilt_y = -0.35, -0.22
    R = rot_matrix(rx=tilt_x, ry=tilt_y)
    th = np.linspace(0, 2 * np.pi, 32)
    collar = np.zeros((3, 32, 3), dtype=np.float64)
    for k, (sc, dz) in enumerate([(1.01, 0.005), (1.08, 0.045), (1.14, 0.11)]):
        p = np.stack([r_hl * sc * np.cos(th), r_hl * sc * np.sin(th), np.full_like(th, dz)], axis=-1)
        collar[k] = p @ R.T + np.array([hx, hy, hz])
    mb.add_grid(collar, PAINT, flip=True, mirror_x=True, smooth=True)
    add_recessed_headlamp(mb, hx, hy, hz, r_hl, tilt_x=tilt_x, tilt_y=tilt_y, mirror_x=True, glass_cover=False)

    # Round amber front indicator pods below headlamps
    mb.add_ellipsoid((0.520, 0.425, -1.905), (0.028, 0.028, 0.016), AMBER, nu=8, nv=14, rot=(0.0, -0.20, 0.0), mirror_x=True)

    # Classic 427 vertical chrome quick-jack bumperettes (front & rear)
    for ox in (0.31,):
        mb.add_box((ox, 0.340, -2.015), (0.020, 0.085, 0.026), CHROME, mirror_x=True)
        mb.add_box((ox, 0.340, -1.965), (0.012, 0.014, 0.055), MATTE_BLACK, mirror_x=True)
        mb.add_box((ox, 0.350, 1.995), (0.020, 0.085, 0.026), CHROME, mirror_x=True)
        mb.add_box((ox, 0.350, 1.945), (0.012, 0.014, 0.055), MATTE_BLACK, mirror_x=True)


def build_cobra_sidepipes_and_trim(mb: MeshBuilder):
    # Signature Cobra chrome side-exit exhaust pipes along both rocker sills
    pipe_pts = np.vstack([
        np.array([[0.77, 0.31, -0.78], [0.855, 0.23, -0.68]]),
        np.stack([np.full(10, 0.875), np.full(10, 0.205), np.linspace(-0.56, 0.52, 10)], axis=-1),
        np.array([[0.895, 0.205, 0.64], [0.925, 0.205, 0.69]]),
    ])
    mb.add_tube(pipe_pts, 0.030, CHROME, segs=12, closed_ends=True, mirror_x=True)
    # Dark exhaust bore at tip
    mb.add_cylinder((0.90, 0.205, 0.65), (0.928, 0.205, 0.692), 0.022, 0.022, MATTE_BLACK, segs=10, mirror_x=True)

    # Front fender side gill vents (dark recessed louvers + small chrome trim bars)
    mb.add_box((0.818, 0.565, -0.62), (0.012, 0.075, 0.11), MATTE_BLACK, mirror_x=True)
    mb.add_box((0.828, 0.565, -0.62), (0.008, 0.008, 0.11), CHROME, mirror_x=True)

    # Classic driver-side chrome roll hoop behind driver's head!
    th_r = np.linspace(0, np.pi, 18)
    hoop_pts = np.stack([
        -0.345 + 0.175 * np.cos(th_r),
        0.82 + 0.32 * np.sin(th_r),
        np.full_like(th_r, 0.56),
    ], axis=-1)
    mb.add_tube(hoop_pts, 0.022, CHROME, segs=10, closed_ends=True)
    # Rear diagonal brace
    brace = np.stack([
        np.linspace(-0.345, -0.18, 6),
        np.linspace(1.13, 0.84, 6),
        np.linspace(0.56, 0.92, 6),
    ], axis=-1)
    mb.add_tube(brace, 0.018, CHROME, segs=10)

    # Classic driver-side round chrome fender mirror
    mb.add_cylinder((-0.785, 0.805, -0.64), (-0.815, 0.875, -0.64), 0.010, 0.008, CHROME, segs=8)
    mb.add_ellipsoid((-0.820, 0.890, -0.635), (0.042, 0.035, 0.058), CHROME, nu=10, nv=14)
    mb.add_ellipsoid((-0.820, 0.890, -0.585), (0.034, 0.027, 0.006), GLASS, nu=6, nv=12)


def build_cobra_cockpit_and_windshield(mb: MeshBuilder):
    # Low swept Cobra chrome-framed windshield
    nu, nv = 24, 10
    u = np.linspace(-1.0, 1.0, nu)
    v = np.linspace(0.0, 1.0, nv)
    ws = np.zeros((nv, nu, 3), dtype=np.float64)
    for j, t in enumerate(v):
        w = 0.700 - 0.045 * t
        yb = 0.810 - 0.024 * (u ** 2)
        yt = 1.135 - 0.028 * (u ** 2)
        zb = -0.70 + 0.24 * (np.abs(u) ** 2.2)
        zt = -0.42 + 0.22 * (np.abs(u) ** 2.2)
        ws[j, :, 0] = u * w
        ws[j, :, 1] = yb + (yt - yb) * t
        ws[j, :, 2] = zb + (zt - zb) * t
    mb.add_grid(ws, GLASS, flip=False, smooth=True)
    mb.add_tube(ws[0], 0.011, CHROME, segs=8)
    mb.add_tube(ws[-1], 0.012, CHROME, segs=8)
    mb.add_tube(ws[:, 0], 0.013, CHROME, segs=8)
    mb.add_tube(ws[:, -1], 0.013, CHROME, segs=8)

    for wx in (-0.30, 0.14):
        mb.add_cylinder((wx, 0.835, -0.705), (wx + 0.22, 0.848, -0.685), 0.004, 0.004, CHROME, segs=6)
    mb.add_cylinder((0.0, 0.825, -0.62), (0.0, 0.915, -0.60), 0.006, 0.006, CHROME, segs=8)
    mb.add_box((0.0, 0.925, -0.595), (0.068, 0.019, 0.010), CHROME)

    # Underbody + cockpit tub
    z_fl = np.linspace(-1.82, 1.82, 22)
    fl = np.zeros((len(z_fl), 7, 3), dtype=np.float64)
    for i, z in enumerate(z_fl):
        w = cobra_dimensions(np.array([z]))[0][0] - 0.10
        for za in (Z_FRONT, Z_REAR):
            if abs(z - za) < R_ARCH + 0.03:
                w = min(w, 0.43)
        fl[i, :, 0] = np.linspace(-w, w, 7)
        fl[i, :, 1] = 0.172
        fl[i, :, 2] = z
    mb.add_grid(fl, MATTE_BLACK, flip=False, smooth=False)

    mb.add_box((0.0, 0.215, -0.08), (0.68, 0.035, 0.66), TRIM_BLACK, subdiv=(8, 8))
    tun_z = np.linspace(-0.70, 0.54, 12)
    tun_u = np.linspace(-1.0, 1.0, 11)
    tun = np.zeros((len(tun_z), len(tun_u), 3), dtype=np.float64)
    for i, z in enumerate(tun_z):
        tun[i, :, 0] = tun_u * 0.130
        tun[i, :, 1] = 0.23 + 0.20 * np.cos(tun_u * np.pi / 2) ** 0.75
        tun[i, :, 2] = z
    mb.add_grid(tun, TRIM_BLACK, flip=True, smooth=True)
    mb.add_box((0.0, 0.51, -0.68), (0.68, 0.28, 0.03), TRIM_BLACK, subdiv=(6, 4))
    mb.add_box((0.0, 0.54, 0.55), (0.69, 0.28, 0.04), TRIM_BLACK, subdiv=(6, 4))

    # Black crinkle dash + classic AC 7-gauge panel & slim 3-spoke mahogany steering wheel
    mb.add_box((0.0, 0.725, -0.62), (0.66, 0.095, 0.07), TRIM_BLACK, subdiv=(8, 2))
    for gx in (-0.42, -0.345, -0.27, -0.14, -0.05, 0.04, 0.13):
        rg = 0.036 if gx < -0.20 else 0.023
        mb.add_cylinder((gx, 0.745, -0.575), (gx, 0.745, -0.562), rg, rg, CHROME, segs=16)
        mb.add_cylinder((gx, 0.745, -0.568), (gx, 0.745, -0.560), rg * 0.82, rg * 0.82, MATTE_BLACK, segs=16)

    # Windshield side acrylic wind-wings
    mb.add_quad((0.70, 0.81, -0.45), (0.72, 0.82, -0.28),
                (0.67, 1.06, -0.22), (0.65, 1.12, -0.40), GLASS, mirror_x=True)

    # Classic 3-spoke slim wood-rim Cobra steering wheel
    wc = np.array(WHEEL_CENTER)
    R_w = rot_matrix(rx=WHEEL_PHI)
    mb.add_cylinder(wc + np.array([0.0, 0.0, -0.22]) @ R_w.T, wc, 0.019, 0.017, TRIM_BLACK, segs=10)
    th_w = np.linspace(0, 2 * np.pi, 36)
    rim_l = np.stack([0.185 * np.cos(th_w), 0.185 * np.sin(th_w), np.zeros_like(th_w)], axis=-1)
    mb.add_tube(rim_l @ R_w.T + wc, 0.0092, TRIM_TAN, segs=12, closed_ends=False, smooth=True)
    for ang_deg in (20.0, 160.0, -90.0):
        a = np.radians(ang_deg)
        p1 = np.array([0.180 * np.cos(a), 0.180 * np.sin(a), 0.0]) @ R_w.T + wc
        mb.add_cylinder(wc, p1, 0.010, 0.007, CHROME, segs=8)
    mb.add_ellipsoid(wc + np.array([0.0, 0.0, 0.010]) @ R_w.T, (0.026, 0.026, 0.010), CHROME, nu=8, nv=14, rot=(WHEEL_PHI, 0, 0))

    # Forward-bent Cobra shifter
    mb.add_cylinder((0.0, 0.42, -0.34), (0.0, 0.59, -0.40), 0.0065, 0.0055, CHROME, segs=8)
    mb.add_ellipsoid((0.0, 0.605, -0.405), (0.019, 0.019, 0.019), CREAM, nu=8, nv=12)

    # Pleated black leather Cobra bucket seats
    add_pleated_seat(mb, -0.345, 0.325, 0.255, width=0.43, depth=0.44, back_h=0.48, recline=0.22,
                     leather_m=TRIM_BLACK, mirror_x=True)


def build_cobra_wheel():
    """Classic 15-inch Halibrand 6-kidney-slot Cobra wheel with 3-wing knock-off spinner."""
    mb = MeshBuilder()
    hw = WHEEL_W * 0.5
    prof = [
        (-hw * 0.85, R_RIM),
        (-hw * 0.99, R_RIM + 0.036),
        (-hw * 1.00, R_RIM + 0.082),
        (-hw * 0.92, R_WHEEL - 0.014),
        (-hw * 0.68, R_WHEEL),
        (0.0, R_WHEEL + 0.002),
        (hw * 0.68, R_WHEEL),
        (hw * 0.92, R_WHEEL - 0.014),
        (hw * 1.00, R_RIM + 0.082),
        (hw * 0.99, R_RIM + 0.036),
        (hw * 0.85, R_RIM),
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

    barrel = [(-hw * 0.85, R_RIM - 0.006), (-hw * 0.85, R_RIM + 0.004), (hw * 0.75, R_RIM - 0.010), (hw * 0.90, R_RIM + 0.003), (hw * 0.93, R_RIM - 0.022)]
    bg = np.zeros((len(barrel), n_seg, 3), dtype=np.float64)
    for i, (px, pr) in enumerate(barrel):
        bg[i, :, 0] = px
        bg[i, :, 1] = pr * np.sin(th)
        bg[i, :, 2] = pr * np.cos(th)
    mb.add_grid(bg, CHROME, flip=False, smooth=True)

    # 6 Halibrand dish spokes
    for k in range(6):
        a0 = 2 * np.pi * k / 6
        am = np.linspace(a0 - 0.28, a0 + 0.28, 4)
        sg = np.zeros((3, 4, 3), dtype=np.float64)
        for i, (px, pr) in enumerate([(hw * 0.56, 0.075), (hw * 0.66, 0.132), (hw * 0.78, 0.178)]):
            sg[i, :, 0] = px
            sg[i, :, 1] = pr * np.sin(am)
            sg[i, :, 2] = pr * np.cos(am)
        mb.add_grid(sg, RIM, flip=True, smooth=True)

    # Chrome center cone + 5 pin-drive lug nuts + 3-ear knock-off spinner
    mb.add_cylinder((hw * 0.52, 0.0, 0.0), (hw * 0.92, 0.0, 0.0), 0.068, 0.044, CHROME, segs=24)
    for k in range(5):
        a = k * 2 * np.pi / 5
        mb.add_cylinder((hw * 0.72, 0.072 * np.sin(a), 0.072 * np.cos(a)),
                        (hw * 0.80, 0.072 * np.sin(a), 0.072 * np.cos(a)), 0.008, 0.007, CHROME, segs=8)
    for k in range(3):
        a = k * 2 * np.pi / 3
        mb.add_box((hw * 0.95, 0.036 * np.sin(a), 0.036 * np.cos(a)), (0.015, 0.011, 0.042), CHROME, rot_x=-a)
    return mb.build()


def build_cobra_cockpit(outdir):
    CK_PAINT, CK_DIALS, CK_MIRROR, CK_WING, CK_SCREEN, CK_SIDE = 18, 20, 24, 25, 26, 27
    CK_CHROME, CK_BLACK_GLOSS, CK_BILLET = 7, 5, 79
    CK_LEATHER, CK_PLASTIC, CK_GLOSS, CK_METAL, CK_FABRIC = 90, 91, 92, 93, 94

    sheet = make_classic_atlas(seed=1965, size=512, leather_rgb=(0.45, 0.25, 0.13))
    cabin, wheel, glass = CkMesh(), CkMesh(), CkMesh()

    # Visible painted hood + flared front fender tops + riveted hood scoop ahead of windscreen
    z_h = np.linspace(-1.97, -0.68, 28)
    u_h = np.linspace(-1.0, 1.0, 26)
    w_h, _, yb_h, yc_h = cobra_dimensions(z_h)
    hood_ck = np.zeros((len(z_h), len(u_h), 3), dtype=np.float64)
    for i, z in enumerate(z_h):
        xe, ye, yc = w_h[i] - 0.048, yb_h[i], yc_h[i]
        ridge = np.exp(-((np.abs(u_h) - 0.72) / 0.18) ** 2) * 0.016 * smoothstep(-1.95, -1.42, z)
        hood_ck[i, :, 0] = u_h * xe
        hood_ck[i, :, 1] = yc + (ye - yc) * (np.abs(u_h) ** 2.05) + ridge - 0.010 * (np.abs(u_h) ** 6)
        hood_ck[i, :, 2] = z
    cabin.add_grid(hood_ck, CK_PAINT, flip=True)

    sc_z = np.linspace(-1.32, -0.78, 16)
    sc_u = np.linspace(-1.0, 1.0, 18)
    sc_g = np.zeros((len(sc_z), len(sc_u), 3), dtype=np.float64)
    for i, z in enumerate(sc_z):
        t = (z + 1.32) / 0.54
        hw_s = 0.145 + 0.03 * (1.0 - t)
        yc = cobra_dimensions(np.array([z]))[3][0]
        h_s = 0.050 * (1.0 - t ** 1.7) + 0.008
        sc_g[i, :, 0] = sc_u * hw_s
        sc_g[i, :, 1] = yc - 0.004 + h_s * np.cos(sc_u * np.pi / 2) ** 0.7
        sc_g[i, :, 2] = z
    cabin.add_grid(sc_g, CK_PAINT, flip=True)
    # Brushed aluminum riveted scoop flange skirt + rivets visible from driver's eye
    cabin.add_tube(sc_g[:, 0], 0.005, CK_CHROME, segs=6, uv_box=ATLAS_UV["brushed_alu"], mirror_x=True)
    for rz in np.linspace(-1.28, -0.84, 7):
        yc_r = cobra_dimensions(np.array([rz]))[3][0]
        cabin.add_ellipsoid((0.155, yc_r + 0.004, rz), (0.005, 0.004, 0.005), CK_CHROME)
        cabin.add_ellipsoid((-0.155, yc_r + 0.004, rz), (0.005, 0.004, 0.005), CK_CHROME)

    # Door tops, black quilted/crinkle door cards, and chrome pull latches
    z_dc = np.linspace(-0.68, 0.54, 14)
    coam = np.zeros((len(z_dc), 4, 3), dtype=np.float64)
    w_dc, _, yb_dc, _ = cobra_dimensions(z_dc)
    for i, z in enumerate(z_dc):
        xe, ye = w_dc[i] - 0.048, yb_dc[i]
        coam[i] = [(xe, ye, z), (xe - 0.04, ye + 0.012, z), (xe - 0.125, ye + 0.008, z), (xe - 0.14, 0.34, z)]
    cabin.add_grid(coam[:, :2], CK_PAINT, flip=True, mirror_x=True)
    cabin.add_grid(coam[:, 1:], CK_PLASTIC, uv_box=ATLAS_UV["vinyl_black"], flip=True, mirror_x=True)
    cabin.add_box((-0.68, 0.68, -0.35), (0.008, 0.010, 0.048), CK_CHROME, mirror_x=True)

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
        gz = -0.568 - 0.042 * (gx / 0.66) ** 2
        cabin.add_dial_pod((gx, 0.745, gz), 0.044, -0.06, u0, u1, bezel_m=CK_CHROME, cup_m=CK_BLACK_GLOSS, rim_w=0.005)
    # Four 2-inch Smiths auxiliary gauges + center clock/voltmeter
    for gx, gy, u0, u1 in ((-0.165, 0.758, 0.42, 0.58), (-0.088, 0.758, 0.42, 0.58),
                           (-0.012, 0.758, 0.42, 0.58), (0.065, 0.758, 0.42, 0.58)):
        gz = -0.566 - 0.042 * (gx / 0.66) ** 2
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

    # Swept chrome-framed windshield + iconic clear side wind-wings
    nu_w, nv_w = 28, 10
    u_w, v_w = np.linspace(-1.0, 1.0, nu_w), np.linspace(0.0, 1.0, nv_w)
    ws = np.zeros((nv_w, nu_w, 3), dtype=np.float64)
    for j, t in enumerate(v_w):
        w = 0.700 - 0.045 * t
        yb, yt = 0.810 - 0.024 * (u_w ** 2), 1.135 - 0.028 * (u_w ** 2)
        zb, zt = -0.70 + 0.24 * (np.abs(u_w) ** 2.2), -0.42 + 0.22 * (np.abs(u_w) ** 2.2)
        ws[j, :, 0] = u_w * w
        ws[j, :, 1] = yb + (yt - yb) * t
        ws[j, :, 2] = zb + (zt - zb) * t
    glass.add_grid(ws, CK_SCREEN, uv_box=(0.04, 0.04, 0.96, 0.96))
    cabin.add_tube(ws[0], 0.011, CK_CHROME, segs=10)
    cabin.add_tube(ws[-1], 0.012, CK_CHROME, segs=10)
    cabin.add_tube(ws[:, 0], 0.013, CK_CHROME, segs=10)
    cabin.add_tube(ws[:, -1], 0.013, CK_CHROME, segs=10)
    for sx in (-1.0, 1.0):
        wb = np.array([sx * 0.702, 0.805, -0.455])
        wt = np.array([sx * 0.655, 1.095, -0.215])
        back_b = np.array([sx * 0.720, 0.815, -0.280])
        cabin.add_tube([wb, back_b, wt], 0.0055, CK_CHROME, segs=8)
        glass.add_quad(wb, back_b, wt, wt * 0.99 + wb * 0.01, CK_SIDE, flip=(sx < 0))

    # Dash-stalk chrome rearview mirror & driver fender wing mirror
    cabin.add_tube([(0.0, 0.808, -0.62), (0.0, 0.910, -0.595)], 0.0055, CK_CHROME, segs=10)
    cabin.add_box((0.0, 0.922, -0.592), (0.070, 0.020, 0.007), CK_CHROME)
    cabin.add_quad((-0.066, 0.906, -0.583), (0.066, 0.906, -0.583),
                   (0.066, 0.938, -0.583), (-0.066, 0.938, -0.583), CK_MIRROR, uv_box=(0.05, 0.05, 0.95, 0.95))

    cabin.add_tube([(-0.785, 0.805, -0.64), (-0.815, 0.875, -0.64)], 0.0085, CK_CHROME, segs=10)
    cabin.add_ellipsoid((-0.820, 0.890, -0.635), (0.042, 0.035, 0.058), CK_CHROME)
    cabin.add_quad((-0.852, 0.868, -0.576), (-0.788, 0.868, -0.576),
                   (-0.788, 0.912, -0.576), (-0.852, 0.912, -0.576), CK_WING, uv_box=(0.05, 0.05, 0.95, 0.95))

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
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(prevdir, exist_ok=True)

    k = 12000.0
    magic = 827479123
    for suffix, lite in (("", False), ("-lite", True)):
        mb = MeshBuilder()
        build_cobra_body(mb, lite=lite)
        bp_raw, bn_raw, bt_raw, btag_raw = mb.build()
        wp_raw, wn_raw, wt_raw, wtag_raw = build_cobra_wheel()
        header = struct.pack("<I6f", magic, HALF_TRACK, R_WHEEL, R_WHEEL, Z_REAR, Z_FRONT, float(bp_raw[:, 2].max()))

        bp, bn, bt, btag = smooth_weld_by_tag(bp_raw, bn_raw, bt_raw, btag_raw, 0.0008)
        wp, wn, wt, wtg = weld(wp_raw, wn_raw, wt_raw, wtag_raw, 0.0005, nbins=4)
        data = header + pack(bp, bn, bt, btag, k) + pack(wp, wn, wt, wtg, k)
        path = os.path.join(outdir, f"shelby-cobra{suffix}.car")
        open(path, "wb").write(data)
        print(f"shelby-cobra{suffix}.car: body={len(bt)} tris, wheel={len(wt)} tris, size={len(data)//1024} KB")
        hdr, meshes = preview_car.read_car(path)
        preview_car.sheet(*preview_car.assemble(hdr, meshes), os.path.join(prevdir, f"shelby-cobra{suffix}.png"))

    build_cobra_cockpit(outdir)


if __name__ == "__main__":
    main()

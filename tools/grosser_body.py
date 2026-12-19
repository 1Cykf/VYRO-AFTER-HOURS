"""Coachwork of the 770K open tourer: one lofted body and two pairs of wings.

+x right, +y up, -z forward. Every function works on the right-hand half; see
coachwork.py for how the sheets are lofted and cut.
"""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

from coachwork import Sheet, curve, end_round, grid_sheet, rounded_box, skin, smoothstep, spread_stations, super_oval

NOSE, TAIL = -2.390, 2.330
AXLE_F, AXLE_R, HUB_Y = -1.800, 1.800, 0.415
CABIN_Z, CABIN_L, CABIN_W = 0.270, 0.860, 0.615
DOORS = ((-0.520, 0.215), (0.245, 0.960))
BOARD_Y = 0.350

WIDTH = curve([(-2.39, .300), (-1.9, .362), (-1.3, .478), (-.80, .600), (-.35, .690), (.3, .722), (.9, .720), (1.4, .692), (1.8, .668), (2.33, .620)])
BELT = curve([(-2.39, 1.035), (-1.5, 1.050), (-.75, 1.070), (0, 1.078), (.8, 1.098), (1.3, 1.090), (1.8, 1.030), (2.33, .920)])
CENTRE = curve([(-2.39, 1.150), (-1.5, 1.160), (-.75, 1.166), (0, 1.160), (.9, 1.155), (1.35, 1.138), (1.8, 1.070), (2.33, .950)])
SILL = PchipInterpolator([-2.39, 1.6, 2.0, 2.33], [.400, .400, .440, .500])


def guides(z):
    w, belt, mid, low = WIDTH(z), BELT(z), CENTRE(z), SILL(z)
    pts = [
        (0 * z, mid),
        (w * .42, mid - .012),
        (w * .74, mid * .58 + belt * .42),
        (w * .93, belt + .004),
        (w * .992, belt - .062),
        (w + .004, belt - .180),
        (w + .006, .740 + 0 * z),
        (w - .004, .600 + 0 * z),
        (w - .024, low + .075),
        (w - .060, low + .014),
        (w - .130, low),
        (0 * z, low),
    ]
    P = np.array(pts).transpose(2, 0, 1)
    P[:, :, 0] *= end_round(TAIL - z, .46, 2.5)[:, None]
    P[:, :, 1] = .700 + (P[:, :, 1] - .700) * end_round(TAIL - z, .44, 2.3)[:, None]
    return P


def section_params(nv):
    u = np.linspace(0, 1, 2001)
    density = 1 + .8 * smoothstep(.22, .34, u) * (1 - smoothstep(.50, .62, u)) - .5 * smoothstep(.80, .86, u)
    c = np.cumsum(density); c = (c - c[0]) / (c[-1] - c[0])
    return np.interp(np.linspace(0, 1, nv), c, u)


def relief(P):
    """Raised belt moulding running from the radiator round the tail."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    d = y - (BELT(z) - .075)
    return .010 * np.exp(-(d / .016) ** 4) * (x > .2) * (1 - smoothstep(1.9, 2.15, z))


def build(lite=False):
    nz, nv, over = (74, 34, 3) if lite else (220, 92, 3)
    return skin(spread_stations((nz - 1) * over + 1, NOSE, TAIL, .36, .35), section_params((nv - 1) * over + 1), guides, relief, over)


# ------------------------------------------------- openings and shut lines

def cabin(P):
    return np.maximum(super_oval(P[:, 0], P[:, 2], 0, CABIN_Z, CABIN_W, CABIN_L, 5.) * .6, .9 - P[:, 1])


def door(z0, z1):
    return lambda P: np.maximum(rounded_box(P[:, 2], P[:, 1], z0, z1, .455, 1.6, .050), .5 - P[:, 0])


def bonnet(P):
    return rounded_box(P[:, 2], -P[:, 1], -3., -.835, -2., -.560, .035)


def hinge(P):
    """Side of the bonnet lifts on a hinge just under the belt."""
    return np.maximum(P[:, 1] - 1.012 - .010 * (P[:, 2] + 2.39), P[:, 2] + .835)


def boot(P):
    half = .50 - .05 * smoothstep(1.6, 2.2, P[:, 2])
    return np.maximum(rounded_box(P[:, 0] / half * .5, P[:, 1], -.5, .5, .560, .985, .09), 1.92 - P[:, 2])


# ----------------------------------------------------------------- wings

FRONT = [(-2.500, .585), (-2.425, .770), (-2.240, .930), (-1.980, 1.008), (-1.720, 1.010), (-1.430, .905), (-1.180, .742),
         (-.950, .575), (-.750, .440), (-.590, .376), (-.440, .356)]
REAR = [(.600, .356), (.760, .374), (.940, .440), (1.130, .592), (1.320, .790), (1.530, .945), (1.800, 1.008), (2.060, .965),
        (2.280, .838), (2.430, .660), (2.510, .480)]


def wing(front, ns, nv):
    """Crown line swept through a rolled section: (ns, nv, 3) points."""
    path = np.array(FRONT if front else REAR)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    s = np.linspace(0, t[-1], ns)
    tip = np.linspace(0, 1, ns)
    s = t[-1] * (1 - np.cos(tip * np.pi * .5)) if front else t[-1] * np.sin(tip * np.pi * .5)
    s = .5 * s + .5 * t[-1] * tip
    line = CubicSpline(t, path)
    c, d = line(s), line(s, 1)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    up = np.stack([-d[:, 1], d[:, 0]], 1)                      # (z, y), away from the wheel
    inner = np.maximum(WIDTH(c[:, 0]) - .030, .440 if front else 0)
    # How far the outer edge turns down: deep at the wheel, flat at the board.
    board = smoothstep(-1.15, -.50, c[:, 0]) if front else 1 - smoothstep(.66, 1.30, c[:, 0])
    depth = 1 - .82 * board
    from_tip = s if front else t[-1] - s
    round_ = end_round(from_tip + .002, .26, 2.3)
    v = np.linspace(0, 1, nv)
    out = np.zeros((ns, nv, 3))
    for i in range(ns):
        x0 = inner[i]
        q = np.array([(x0, -.060), (x0 + .05, -.022), (.5 * x0 + .37, 0.), (.790, .004), (.868, -.014), (.925, -.052), (.953, -.108), (.957, -.175)])
        q[:, 1] *= depth[i]
        k = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1) ** .5)]
        p = CubicSpline(k / k[-1], q)(v)
        x = .700 + (p[:, 0] - .700) * round_[i]
        h = p[:, 1] - .05 * (1 - round_[i]) * 1.4
        out[i] = np.stack([x, c[i, 1] + up[i, 1] * h, c[i, 0] + up[i, 0] * h], 1)
    return out


def wing_sheet(G):
    s = grid_sheet(G)
    mid = len(G) // 2 * G.shape[1] + G.shape[1] // 2
    return Sheet(s.P, -s.N, s.T) if s.N[mid, 1] < 0 else s


def screen_grid(probe, nu=25, nv=7):
    """Upright windscreen in two flat panes meeting at a centre post."""
    u = np.linspace(-1, 1, nu)
    base, _ = probe.on_top(.600 * u, -.760 + .085 * np.abs(u))
    base[:, 1] += .012
    top = np.stack([.590 * u, 0 * u + 1.560, -.630 + .085 * np.abs(u)], 1)
    v = np.linspace(0, 1, nv)[:, None, None]
    return base * (1 - v) + top * v


def radiator(t, grow=0.):
    """Outline of the V radiator for t in [-1, 1], left foot over the top to right."""
    a = np.abs(t)
    key = np.array([(0, 1.212), (.10, 1.203), (.205, 1.172), (.283, 1.112), (.318, 1.020), (.322, .80), (.312, .60), (.300, .440)])
    k = np.r_[0, np.cumsum(np.linalg.norm(np.diff(key, axis=0), axis=1))]
    p = CubicSpline(k / k[-1], key, bc_type=((1, [.8, 0.]), 'not-a-knot'))(a)
    c = np.array([0, .80])
    p = c + (p - c) * (1 + grow)
    return np.stack([np.sign(t) * p[:, 0], p[:, 1]], 1)


def vee(x):
    """Depth of the pointed radiator face."""
    return -2.535 + .33 * np.abs(x)

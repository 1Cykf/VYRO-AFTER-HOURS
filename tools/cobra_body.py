"""Outer skin of the Cobra 427 S/C as one smooth trimmed surface.

+x right, +y up, -z forward. Every function works on the right-hand half; see
coachwork.py for how the sheet is lofted and cut.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

from coachwork import curve, end_round, rounded_box, skin, smoothstep, spread_stations, super_oval

NOSE, TAIL = -1.98, 1.99
AXLE_F, AXLE_R, HUB_Y = -1.143, 1.143, 0.338
ARCH = 0.392

MOUTH = (0.425, 0.330, 0.126)            # centre y, half width, half height
LAMP = (0.560, 0.598, 0.094)             # x, y, radius
CABIN_Z, CABIN_L, CABIN_W = -0.055, 0.600, 0.620
VENT = (-0.660, -0.475, 0.480, 0.650)    # z0, z1, y0, y1
DOOR = (-0.400, 0.330, 0.285)            # front z, rear z, bottom y
STRIPE = (0.045, 0.235)                  # inner and outer edge

WIDTH = curve([(-1.98, .735), (-1.62, .815), (-1.14, .872), (-.62, .822), (-.05, .796), (.45, .832), (1.10, .918), (1.55, .868), (1.99, .730)])
CREST = curve([(-1.98, .610), (-1.75, .700), (-1.45, .782), (-1.14, .818), (-.75, .800), (-.2, .768), (.25, .776), (.70, .842), (1.08, .876), (1.45, .822), (1.75, .730), (1.99, .630)])
CENTRE = curve([(-1.98, .590), (-1.75, .655), (-1.45, .722), (-1.10, .778), (-.72, .812), (0, .822), (.55, .838), (.95, .838), (1.35, .784), (1.7, .706), (1.99, .620)])
BELLY = PchipInterpolator([-1.98, -1.65, -1.45, 1.45, 1.7, 1.99], [.270, .200, .175, .175, .215, .300])


def guides(z):
    w, crest, mid, belly = WIDTH(z), CREST(z), CENTRE(z), BELLY(z)
    valley = .016 * smoothstep(-1.95, -1.5, z) * (1 - smoothstep(-.85, -.5, z)) + .004
    pts = [
        (0 * z, mid),
        (w * .25, mid - .004),
        (w * .47, mid * .72 + crest * .28 - valley * .7),
        (w * .64, mid * .22 + crest * .78 - valley * .4),
        (w * .785, crest),
        (w * .905, crest - .046),
        (w * .975, crest - .140),
        (w, .555 + 0 * z),
        (w - .010, .425 + 0 * z),
        (w - .046, belly + .120),
        (w - .115, belly + .030),
        (w - .230, belly),
        (0 * z, belly),
    ]
    P = np.array(pts).transpose(2, 0, 1)
    P[:, :, 0] *= (end_round(z - NOSE, .66, 2.15) * end_round(TAIL - z, .62, 2.25))[:, None]
    P[:, :, 1] = .425 + (P[:, :, 1] - .425) * end_round(z - NOSE, .34, 2.1)[:, None]
    P[:, :, 1] = .480 + (P[:, :, 1] - .480) * end_round(TAIL - z, .40, 2.15)[:, None]
    return P


def section_params(nv):
    u = np.linspace(0, 1, 2001)
    density = 1 + .9 * smoothstep(.34, .46, u) * (1 - smoothstep(.78, .85, u)) - .5 * smoothstep(.84, .9, u)
    c = np.cumsum(density); c = (c - c[0]) / (c[-1] - c[0])
    return np.interp(np.linspace(0, 1, nv), c, u)


def mould(P):
    """Draw the wing forward into a round bucket around each headlamp."""
    P = P.copy()
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    lx, ly, r = LAMP
    rho = np.hypot(x - lx, y - ly)
    face = -1.790 + .34 * (x - lx) + .30 * (y - ly)
    k = (1 - smoothstep(r + .006, r + .105, rho)) * (z < -1.35)
    P[..., 2] = np.where(z > face, z + (face - z) * k, z + (face - z) * k * .6)
    return P


def relief(P):
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    out = np.zeros(x.shape)
    side = smoothstep(.62, .74, x) * smoothstep(.20, .34, y)
    for axle, flare in ((AXLE_F, .016), (AXLE_R, .030)):
        r = np.hypot(z - axle, y - HUB_Y) / ARCH
        out += flare * np.exp(-((r - .99) / .17) ** 2) * side
        out += .006 * np.exp(-((r - 1) / .035) ** 2) * side
    # Rolled lip around the radiator mouth.
    cy, rx, ry = MOUTH
    q = super_oval(x, y, 0, cy, rx, ry, 2.3)
    out += .018 * np.exp(-((q - .06) / .16) ** 2) * (z < -1.6)
    return out


def build(lite=False):
    nz, nv, over = (80, 40, 3) if lite else (240, 100, 3)
    return skin(spread_stations((nz - 1) * over + 1, NOSE, TAIL), section_params((nv - 1) * over + 1), guides, relief, over, mould)


# ------------------------------------------------- openings and shut lines

def arch(axle):
    def f(P):
        r = np.hypot(P[:, 2] - axle, np.maximum(P[:, 1], HUB_Y) - HUB_Y) - ARCH
        return np.maximum(r, .44 - P[:, 0])
    return f


def mouth(P):
    cy, rx, ry = MOUTH
    return np.maximum(super_oval(P[:, 0], P[:, 1], 0, cy, rx, ry, 2.3) * .13, P[:, 2] + 1.6)


def cooler(P):
    """Slim oil cooler intake under the mouth."""
    return np.maximum(rounded_box(P[:, 0], P[:, 1], -.170, .170, .208, .250, .020), P[:, 2] + 1.45)


def lamp(P):
    return np.maximum(np.hypot(P[:, 0] - LAMP[0], P[:, 1] - LAMP[1]) - LAMP[2], P[:, 2] + 1.45)


def vent(P):
    z0, z1, y0, y1 = VENT
    lean = .10 * (P[:, 1] - y0)
    return np.maximum(rounded_box(P[:, 2] - lean, P[:, 1], z0, z1, y0, y1, .030), .6 - P[:, 0])


def cabin(P):
    return np.maximum(super_oval(P[:, 0], P[:, 2], 0, CABIN_Z, CABIN_W, CABIN_L, 4.4) * .6, .62 - P[:, 1])


def door(P):
    return np.maximum(rounded_box(P[:, 2], P[:, 1], DOOR[0], DOOR[1], DOOR[2], 1.5, .085), .5 - P[:, 0])


def bonnet(P):
    half = .395 + .07 * smoothstep(-1.6, -.9, P[:, 2])
    d = rounded_box(P[:, 0] / half * .45, P[:, 2] + .05 * (P[:, 0] / .45) ** 2, -.45, .45, -1.605, -.800, .10)
    return np.maximum(d, .56 - P[:, 1])


def boot(P):
    half = .46 - .07 * smoothstep(1.0, 1.8, P[:, 2])
    d = rounded_box(P[:, 0] / half * .45, P[:, 2], -.45, .45, 1.02, 1.800, .12)
    return np.maximum(d, .52 - P[:, 1])


def stripe(P):
    a, b = STRIPE
    d = np.abs(np.abs(P[:, 0]) - (a + b) / 2) - (b - a) / 2
    return np.maximum(d, .300 - P[:, 1])


def screen_grid(probe, nu=33, nv=9):
    """Low, lightly curved windscreen: (nv, nu, 3)."""
    u = np.linspace(-1, 1, nu)
    bend = np.abs(u) ** 2.2
    base, _ = probe.on_top(.655 * u, -.715 + .175 * bend)
    base[:, 1] += .010
    top = np.stack([.622 * u, 1.130 - .020 * u ** 2, -.520 + .165 * bend], 1)
    v = np.linspace(0, 1, nv)[:, None, None]
    return base * (1 - v) + top * v


def scoop_grid(probe, nz=28, nu=31):
    """Riveted bonnet scoop, open at the front: (nz, nu, 3)."""
    z = np.linspace(-1.300, -.830, nz)
    u = np.linspace(-1, 1, nu)
    g = np.zeros((nz, nu, 3))
    for i, zz in enumerate(z):
        t = (zz - z[0]) / (z[-1] - z[0])
        half = .172 - .022 * t
        p, _ = probe.on_top(u * half, zz)
        rise = .062 * (1 - smoothstep(.15, 1, t) ** .9) * np.clip(1 - np.abs(u) ** 3.6, 0, 1) ** .62
        g[i] = p + np.stack([0 * u, rise + .002, 0 * u - .030 * (1 - t) ** 8 * (1 - u ** 2)], 1)
    return g

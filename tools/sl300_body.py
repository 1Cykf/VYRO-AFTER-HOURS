"""Outer skin of the 300 SL Roadster as one smooth trimmed surface.

The half body is a single lofted sheet: longitudinal guide curves are splined
along the car, then a spline runs through them around every cross-section.
Openings (wheel arches, grille, lamps, cockpit, vents) and shut lines are cut
into the finished sheet, so highlights flow across panels without creases.

+x right, +y up, -z forward. Every function works on the right-hand half.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

from coachwork import curve, end_round, rounded_box, skin, smoothstep, super_oval

NOSE, TAIL = -2.15, 2.40
AXLE_F, AXLE_R, HUB_Y = -1.200, 1.200, 0.345
ARCH_Z, ARCH_Y = 0.398, 0.372

GRILLE = (0.482, 0.392, 0.124)          # centre y, half width, half height
LAMP = (0.655, 0.628, 0.094, 0.152)      # x, y, half width, half height
TAIL_LAMP = (0.590, 0.625, 0.118, 0.050)
CABIN_Z, CABIN_L, CABIN_W = -0.030, 0.640, 0.640
VENT = (-0.775, -0.415, 0.515, 0.690)    # z0, z1, y0, y1
DOOR = (-0.345, 0.500, 0.300)            # front z, rear z, bottom y


WIDTH = curve([(-2.15, .800), (-1.75, .846), (-1.2, .872), (-.35, .860), (.35, .866), (1.2, .888), (1.75, .856), (2.40, .770)])
CREST = curve([(-2.15, .735), (-1.85, .792), (-1.55, .836), (-1.2, .860), (-.75, .858), (-.2, .834), (.3, .836), (.85, .868), (1.25, .872), (1.7, .822), (2.40, .672)])
CENTRE = curve([(-2.15, .672), (-1.9, .712), (-1.6, .765), (-1.2, .826), (-.85, .872), (-.5, .886), (.5, .880), (.9, .872), (1.4, .826), (1.9, .748), (2.40, .655)])
BELLY = PchipInterpolator([-2.15, -1.75, -1.5, 1.55, 1.9, 2.40], [.285, .205, .178, .178, .215, .325])
SILL_IN = PchipInterpolator([-2.15, -1.6, 1.6, 2.40], [.105, .082, .082, .115])


def guides(z):
    """Guide points of the cross-section at every station: (n, 11, 2)."""
    w, crest, mid, belly, sill = WIDTH(z), CREST(z), CENTRE(z), BELLY(z), SILL_IN(z)
    valley = .010 * smoothstep(-2.1, -1.6, z) * (1 - smoothstep(-.9, -.5, z)) + .006
    pts = [
        (0 * z, mid),
        (w * .26, mid - .004),
        (w * .52, mid * .62 + crest * .38 - valley * .55),
        (w * .70, mid * .15 + crest * .85 - valley * .25),
        (w * .835, crest),
        (w * .945, crest - .052),
        (w * .991, crest - .150),
        (w, .545 + 0 * z),
        (w - .014, .395 + 0 * z),
        (w - .042, belly + .085),
        (w - sill, belly + .012),
        (w - sill - .09, belly),
        (0 * z, belly),
    ]
    P = np.array(pts).transpose(2, 0, 1)
    fx = end_round(z - NOSE, .50, 2.35) * end_round(TAIL - z, .56, 2.3)
    fy_n, fy_t = end_round(z - NOSE, .30, 2.1), end_round(TAIL - z, .36, 2.1)
    P[:, :, 0] *= fx[:, None]
    P[:, :, 1] = .480 + (P[:, :, 1] - .480) * fy_n[:, None]
    P[:, :, 1] = .520 + (P[:, :, 1] - .520) * fy_t[:, None]
    return P


def section_params(nv):
    """Spacing around the section, finer over the sides where the detail is."""
    u = np.linspace(0, 1, 2001)
    density = 1 + 1.1 * smoothstep(.36, .46, u) * (1 - smoothstep(.80, .86, u)) - .55 * smoothstep(.84, .9, u)
    c = np.cumsum(density); c = (c - c[0]) / (c[-1] - c[0])
    return np.interp(np.linspace(0, 1, nv), c, u)


def relief(P):
    """Raised and sunk detail, in metres along the surface normal."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    out = np.zeros(x.shape)
    # Long blisters over the wheel openings, crisp underneath, soft on top.
    for axle, ahead, behind in ((AXLE_F, .56, .60), (AXLE_R, .58, .56)):
        s = np.where(z < axle, (axle - z) / ahead, (z - axle) / behind)
        ridge = HUB_Y + ARCH_Y + .020 - .075 * s ** 2
        t = y - ridge
        prof = np.where(t > 0, 1 - smoothstep(0, .072, t), 1 - smoothstep(0, .030, -t))
        out += .036 * prof * np.clip(1 - s ** 2, 0, 1) ** 1.2 * smoothstep(.70, .80, x)
        # A slight roll at the lip of the opening itself.
        r = np.hypot((z - axle) / ARCH_Z, (y - HUB_Y) / ARCH_Y)
        out += .005 * np.exp(-((r - 1) / .09) ** 2) * smoothstep(.6, .75, x) * smoothstep(.22, .36, y)
    # Twin power bulges running the length of the bonnet.
    top = smoothstep(.60, .70, y)
    run = smoothstep(-2.0, -1.25, z) * (1 - smoothstep(-1.05, -.70, z))
    out += .022 * top * run * np.exp(-((x - .235) / .085) ** 2)
    # Cooling vent pressed into the wing.
    z0, z1, y0, y1 = VENT
    mask = smoothstep(z0, z0 + .016, z) * (1 - smoothstep(z1 - .11, z1, z)) * smoothstep(y0, y0 + .014, y) * (1 - smoothstep(y1 - .014, y1, y))
    out -= .032 * mask * (x > .7)
    return out


def mould(P):
    """Bring the middle of the nose forward. The loft alone ends in a flat
    face whose centre sits behind its corners; the real car's grille leads."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    P = P.copy()
    along = 1 - smoothstep(-2.12, -1.45, z)
    P[..., 2] -= .105 * np.cos(np.clip(x / .74, 0, 1) * np.pi / 2) ** 2 * along * (.55 + .45 * smoothstep(.22, .42, y))
    return P


def stations(n):
    """Stations crowd toward both tips, where the skin turns end-on."""
    a = np.linspace(0, 1, n)
    ends = lambda t, k: t - k * np.sin(2 * np.pi * t) / (2 * np.pi)
    e = ends(a, .62)
    z = NOSE + (TAIL - NOSE) * e
    tip = .50
    for sgn, end in ((1, NOSE), (-1, TAIL)):
        d = (z - end) * sgn
        near = d < tip
        z[near] = end + sgn * tip * (1 - np.cos(d[near] / tip * np.pi / 2)) * 1.0
    return np.unique(np.round(z, 6))


def build(lite=False):
    nz, nv, over = (84, 40, 3) if lite else (250, 100, 3)
    return skin(stations((nz - 1) * over + 1), section_params((nv - 1) * over + 1), guides, relief, over, mould)


# ------------------------------------------------- openings and shut lines

def arch(axle):
    def f(P):
        r = np.hypot((P[:, 2] - axle) / ARCH_Z, (np.maximum(P[:, 1], HUB_Y) - HUB_Y) / ARCH_Y) - 1
        return np.maximum(r * .38, .44 - P[:, 0])
    return f


def grille(P):
    return np.maximum(super_oval(P[:, 0], P[:, 1], 0, GRILLE[0], GRILLE[1], GRILLE[2], 2.5) * .14, P[:, 2] + 1.6)


def lamp(P, grow=0.):
    x, y, a, b = LAMP
    return np.maximum(super_oval(P[:, 0], P[:, 1], x, y, a + grow, b + grow, 2.15) * .1, P[:, 2] + 1.55)


def tail_lamp(P, grow=0.):
    x, y, a, b = TAIL_LAMP
    return np.maximum(super_oval(P[:, 0], P[:, 1], x, y, a + grow, b + grow, 2.6) * .06, 1.7 - P[:, 2])


def cabin(P, grow=0.):
    return np.maximum(super_oval(P[:, 0], P[:, 2], 0, CABIN_Z, CABIN_W + grow, CABIN_L + grow, 4.6) * .62, .62 - P[:, 1])


def door(P):
    return np.maximum(rounded_box(P[:, 2], P[:, 1], DOOR[0], DOOR[1], DOOR[2], 1.5, .07), .5 - P[:, 0])


def bonnet(P):
    half = .475 + .10 * smoothstep(-1.95, -1.0, P[:, 2])
    d = rounded_box(P[:, 0] / half * .55, P[:, 2] + .045 * (P[:, 0] / .55) ** 2, -.55, .55, -1.955, -.835, .10)
    return np.maximum(d, .62 - P[:, 1])


def boot(P):
    half = .56 - .10 * smoothstep(1.2, 2.2, P[:, 2])
    d = rounded_box(P[:, 0] / half * .55, P[:, 2], -.55, .55, 1.06, 2.145, .13)
    return np.maximum(d, .58 - P[:, 1])


def hood_lid(P):
    """Metal lid that hides the folded soft top."""
    d = rounded_box(P[:, 0], P[:, 2] + .05 * (P[:, 0] / .6) ** 2, -.70, .70, .40, .965, .10)
    return np.maximum(d, .6 - P[:, 1])


# ------------------------------------------------------------- windscreen

def screen_grid(probe, nu=41, nv=10):
    """Wrap-round windscreen rising from the scuttle: (nv, nu, 3)."""
    a = np.linspace(-1, 1, nu) * 1.32
    u = np.sin(a) / np.sin(1.32)
    bend = (1 - np.cos(a)) / (1 - np.cos(1.32))
    xb, zb = .700 * u, -.745 + .200 * bend
    base, _ = probe.on_top(xb, zb)
    base[:, 1] += .004
    xt, zt = .640 * u, -.560 + .140 * bend
    top = np.stack([xt, 1.165 - .028 * u ** 2, zt], 1)
    v = np.linspace(0, 1, nv)[:, None, None]
    g = base * (1 - v) + top * v
    bow = np.sin(np.pi * v) * .012
    g[..., 2:3] -= bow * np.cos(a)[None, :, None]
    g[..., 0:1] += bow * np.sin(a)[None, :, None]
    return g

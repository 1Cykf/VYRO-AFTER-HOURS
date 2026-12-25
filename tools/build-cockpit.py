#!/usr/bin/env python3
"""Build a driver compartment (models/<car>-cockpit.bin and .webp) from a car's
source model, in the format the 911, GT3 and Koenigsegg cockpits use.

    CAR_SOURCES=<folder> python3 tools/build-cockpit.py [car ...]

Everything the driver can see is kept at the source's own detail, with its own
textures packed into one atlas. Screens, mirrors and the windscreen become live
surfaces; the steering wheel becomes a separate mesh so it can turn."""
import ctypes
import gzip
import os
import pickle
import re
import struct
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cabin_parts  # noqa: E402
ROOT = os.path.dirname(HERE)
CACHE = os.environ.get("CABIN_CACHE", os.path.join(tempfile.gettempdir(), "vyro-cabins"))

# Surface numbers in the cabin shader.
PAINT, CARBON, DIALS, MAP, MIRROR, WING, SCREEN, SIDE = 18, 9, 20, 21, 24, 25, 26, 27
LEATHER, PLASTIC, GLOSS, METAL, FABRIC = 90, 91, 92, 93, 94
G = ctypes.POINTER(ctypes.c_float)
I = ctypes.POINTER(ctypes.c_int)


def lib():
    so = os.path.join(CACHE, "cabin_rays.so")
    src = os.path.join(HERE, "cabin_rays.c")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        subprocess.check_call(["cc", "-O2", "-shared", "-fPIC", "-o", so, src, "-lm"])
    return ctypes.CDLL(so)


def fp(a): return a.ctypes.data_as(G)
def ip(a): return a.ctypes.data_as(I)


def navy(c):
    """The G-Class file's leather is pure cobalt; bring it to Brabus navy."""
    lum = c @ np.array([.25, .45, .3])
    return np.stack([.028 + .16 * lum, .045 + .24 * lum, .095 + .46 * lum], -1)


def same(c): return c


def gain(k, lift=0.0): return lambda c: np.clip(c * k + lift, 0, 1)



def soften(c):
    """Black trim a little lighter, printed white panels toned to satin silver."""
    c = np.asarray(c, float) * 1.13 + .015
    return np.where(c > .45, .45 + (c - .45) * .22, c)

# Positions are in game space: metres, -z ahead, origin on the ground.


def eldorado_trim(c, n, lo, hi):
    """The 1968 Eldorado's cabin comes all black: name each piece's material."""
    size, ax, out = hi - lo, np.abs(c[:, 0]), np.full(len(c), "chrome", object)
    big = size[:, 0] > 1.2
    out[big] = "leather"                                                            # benches and door cards
    out[big & (c[:, 2] < -.5) & (hi[:, 2] > .5) & (ax < .74)] = "carpet"             # footwell
    out[big & (c[:, 1] < .42) & (lo[:, 1] < .35) & (ax > .6)] = "carpet"
    out[(lo[:, 1] > .4) & (hi[:, 1] > 1.1)  & (hi[:, 2] > .6)] = "leather"
    dash = big & (hi[:, 2] < -.35) & (hi[:, 1] > 1.)
    out[dash] = "pad"
    out[dash & (n[:, 2] > .6) & (c[:, 2] < -.585) & (c[:, 1] < .965)] = "walnut"
    out[big & (hi[:, 1] < .9) & (hi[:, 2] < -.5)] = "pad"                            # lower dash
    wheel = (lo[:, 0] > -.61) & (hi[:, 0] < -.25) & (hi[:, 2] < -.22) & (lo[:, 2] > -.37)
    out[wheel & (size[:, 0] > .3)] = "rim"
    out[(size[:, 1] > .14) & (size[:, 2] > .3) & (size[:, 0] < .2)] = "pad"          # column
    out[(size[:, 0] > .11) & (size[:, 0] < .13) & (hi[:, 2] < -.54)] = "black"        # dial faces
    out[(np.abs(size[:, 0] - .07) < .003) & (hi[:, 2] < -.59)] = "black"
    out[(size[:, 0] < .009) & (hi[:, 2] < -.57)] = "black"
    out[(lo[:, 0] < -.58) & (hi[:, 0] > -.46) & (size[:, 1] < .03) & (lo[:, 2] > -.37)] = "stalk"
    out[(size[:, 0] > 1.7) & (hi[:, 1] > 1.3)] = "lining"
    out[(size[:, 0] > 1.7) & (hi[:, 1] > 1.3) & (c[:, 1] < .96)] = "body"
    return out


def walnut(w=900, h=260):
    """Straight-grained veneer."""
    g = np.random.default_rng(68); y, x = np.mgrid[0:h, 0:w]; v = np.zeros((h, w))
    for f, a, k in ((5, 1., .9), (13, .6, 1.7), (31, .45, 3.1), (70, .3, 6.)):
        v += a * np.sin(2 * np.pi * (f * y / h + .35 * np.sin(x / w * k * 2 + f) + .12 * np.sin(x / w * k * 9 + f * 2)) + g.uniform(0, 6))
    v += np.asarray(Image.fromarray(g.normal(0, 1, (h, w // 30)).astype(np.float32)).resize((w, h)), float) * .5
    t = np.clip(.5 + v / 4.2, 0, 1)[..., None]
    return Image.fromarray(((np.array([.20, .092, .042]) * (1 - t) + np.array([.47, .255, .125]) * t) * 255).astype(np.uint8))


def jesko_trim(c, n, lo, hi):
    """The Jesko's cabin is one colourless mesh. Name the material of each
    triangle from the piece it belongs to (its bounds) and where it sits."""
    mid, size = (lo + hi) / 2, hi - lo
    ax, out = np.abs(c[:, 0]), np.full(len(c), "leather", object)
    is_ = lambda x, y, z, t=.03: (np.abs(np.abs(mid[:, 0]) - abs(x)) < t) & (np.abs(mid[:, 1] - y) < t) & (np.abs(mid[:, 2] - z) < t)
    shell = size[:, 0] > 1.5
    out[shell] = "carbon"
    out[shell & ((c[:, 1] > .8) | (c[:, 2] < -.8) & (c[:, 1] > .6))] = "suede"
    out[shell & (c[:, 1] > .8)] = "lining"
    out[shell & (c[:, 1] < .2)] = "carpet"
    out[(size[:, 0] > .6) & (hi[:, 1] < .56)] = "carpet"
    out[is_(0, .705, -.96, .06) & (size[:, 0] > 1.4)] = "suede"                    # dashboard top
    seat = is_(.37, .51, -.175, .03)
    out[seat] = "leather"
    inside = np.abs(ax - .37) < .125
    out[seat & inside & (n[:, 1] * .75 - n[:, 2] * .65 > .45)] = "accent"
    out[seat & (n[:, 2] > .35)] = "carbon"                                          # the shell behind
    out[is_(.705, .615, -.3)] = "accent"                                            # door pads
    out[is_(.69, .585, -.615)] = "carbon"
    out[(size[:, 1] < .13) & (lo[:, 1] > .5) & (hi[:, 1] < .64) & (hi[:, 2] < -.65) & (size[:, 0] > .1)] = "accent"   # dash face
    out[(size[:, 1] < .045) & (lo[:, 1] > .6) & (hi[:, 2] < -.65)] = "metal"        # its bright line
    out[(size[:, 1] > .3) & (size[:, 0] < .07) & (hi[:, 2] < -.6)] = "metal"        # console rails
    out[is_(0, .5, -.66)] = "gloss"
    out[is_(0, .26, .275, .05)] = "carbon"
    out[(size[:, 0] < .2) & (size[:, 1] > .1) & (hi[:, 0] < .06) & (lo[:, 0] > -.07) & (lo[:, 1] > .6)] = "gloss"
    out[is_(0, .77, -.745)] = "metal"
    out[is_(.475, .70, -.685) | is_(.22, .70, -.685) | is_(.61, .68, -.705)] = "metal"
    out[is_(.35, .585, -.69, .02)] = "gloss"
    out[is_(.35, .73, -.755, .012) & (size[:, 0] > .3)] = "suede"
    wheel = (np.abs(mid[:, 0] + .352) < .16) & (hi[:, 2] < -.45) & (lo[:, 2] > -.62) & (hi[:, 1] < .83)
    out[wheel] = "gloss"
    out[wheel & (size[:, 0] > .3)] = "suede"
    out[wheel & (size[:, 0] > .3) & (hi[:, 1] < .72) & (np.hypot(c[:, 0] + .352, c[:, 1] - .637) < .145)] = "carbon"
    out[wheel & (np.abs(size[:, 0] - .14) < .02)] = "leather"
    out[wheel & (np.abs(size[:, 0] - .05) < .015)] = "metal"
    return out
def speedmark(c):
    """McLaren's mark is black on black in these sheets: give it its silver."""
    l = c[..., :3].mean(-1); mark = (l > .112) & (l < .165) & (np.ptp(c[..., :3], -1) < .02)
    return np.where(mark[..., None], .72, c[..., :3])


def cut_out(c):
    """A mark that is drawn by the transparency of its picture."""
    return c[..., :3] * c[..., 3:] * 1.5 + .03 * (1 - c[..., 3:])


def calm(c):
    """Bright trim toned down, dark trim left alone."""
    return c / (1 + 1.1 * np.asarray(c).mean(-1, keepdims=True) ** 2)


def satin(c):
    """Silver trim painted near white in the sheet: satin metal, a shade darker."""
    c = c[..., :3]; silver = (np.ptp(c, -1) < .07) & (c.mean(-1) > .45)
    return np.where(silver[..., None], c * .62, c)


def ash(c):
    """Open-pored black ash in place of an orange veneer."""
    return np.repeat(np.asarray(c).mean(-1, keepdims=True), 3, -1) * [.36, .34, .32] + .02


def forza(eye, wheel, screens, leather=(1.15, .02), first=(), **more):
    """Cars whose materials are named Paint, Carbon, Interior, Coloured, Badge..."""
    return dict(eye=eye, wheel=wheel, screens=screens, linear=True,
                rules=[*first, (r"Paint(A|_|\d*_)", PAINT), (r"Carbon", CARBON), (r"InteriorTilling|SeatBelt", FABRIC), (r"Interior", LEATHER, gain(*leather)),
                       (r"Coloured|Badge", GLOSS), (r".", PLASTIC)], **more)


CARS = {
    "ram-trx": {
        "eye": (-.47, 1.73, -.18), "wheel": (24, (-.4785, 1.398, -.91), .2),
        "screens": [(DIALS, (-.47, 1.417, -1.188), None), (MAP, (0, 1.386, -1.0265), (.166, .262, .233)),
                    (MIRROR, (-.034, 1.76, -.956), None), (WING, (-1.06, 1.509, -1.039), None)],
        "rules": [(r"Paint_Mat", PAINT), (r"Carbon", CARBON), (r"InteriorTilling|Grille9", LEATHER, gain(1.15, .02)),
                  (r"InteriorA", LEATHER), (r"Coloured", METAL), (r"Engine", GLOSS), (r".", PLASTIC)],
    },
    "raptor-r": {
        "eye": (-.48, 1.75, -.26), "wheel": (8, (-.4575, 1.43, -.94), .21),
        "screens": [(DIALS, (-.503, 1.454, -1.205), None), (MAP, (.048, 1.456, -1.079), None),
                    (MIRROR, (-.056, 1.805, -1.03), None), (WING, (-1.063, 1.393, -1.064), None)],
        "rules": [(r"Paaint", PAINT), (r"Caarbon", CARBON), (r"INT_cloth", FABRIC), (r"Leather_Int", LEATHER, gain(1, .045)),
                  (r"costuras", PLASTIC), (r"Metal_Int|Exhaust|Cabin_C", METAL, gain(.8, .02)), (r".", PLASTIC, gain(1, .03))],
    },
    "g700": {
        "eye": (-.435, 1.66, .2), "wheel": (88, (-.4345, 1.345, -.445), .215),
        "screens": [(DIALS, (-.446, 1.401, -.699), None), (MAP, (.014, 1.432, -.706), None),
                    (MIRROR, (-.033, 1.815, -.506), None),
                    (WING, (-1.001, 1.383, -.679), None)],
        "rules": [(r"bodypaint", PAINT), (r"m_carbon", CARBON), (r"plastic5_(1|2|12|17)\.|ptn_leather", LEATHER, navy),
                  (r"leather02_weave_0\.", FABRIC), (r"right_wheel", GLOSS), (r"plastic5_4\.", GLOSS),
                  (r"door_handles", PLASTIC, gain(1, .04)), (r".", PLASTIC, gain(1, .03))],
    },
    "aventador-svj": {
        "eye": (-.37, .93, .16), "solid": r"_9_14\|", "wheel": (146, (-.349, .7235, -.38), .19),
        "screens": [(DIALS, (-.373, .78, -.638), None), (MAP, (0, .625, -.546), None), (MIRROR, (-.0, .964, -.504), None),
                    (WING, (-.97, .826, -.658), None)],
        "rules": [(r"_9_14\|", FABRIC, (.05, .05, .053)), (r"Material\.(007|020|010)\b", LEATHER, gain(1, .03)), (r"Material\.019", FABRIC),
                  (r".", PLASTIC, lambda c: np.minimum(c * .9 + .03, .6))],
    },
    "ferrari-599xx": {
        "eye": (-.4, 1.03, .48), "wheel": (9, (-.4005, .804, .05), .175),
        # the rear-view is a camera monitor in this car
        "screens": [(DIALS, (-.4, .835, -.27), None), (MIRROR, (-.01, 1.09, .068), None), (WING, (-.98, .95, -.13), None)],
        # the sun strip would hide the road from the game's seat: keep its top edge
        "drop": lambda c, l: (l == 13) | (np.isin(l, (3, 4, 9)) & (c[:, 1] > 1.0) & (c[:, 2] < .045) & (c[:, 2] > -.3) & (np.abs(c[:, 0]) < .56)
                                          & (c[:, 1] > 1.05 + (c[:, 2] + .22) * .36) & ~((np.abs(c[:, 0]) < .085) & (c[:, 2] > .02))),
        "rules": [(r"Paint_Material", PAINT), (r"Carbon", CARBON), (r"SeatBelt", FABRIC, (.16, .16, .165)), (r"SpecularTint", METAL),
                  (r"InteriorA", PLASTIC, gain(1.05, .02)), (r".", PLASTIC, gain(1, .02))],
    },
    "koenigsegg-jesko": {
        "eye": (-.36, .912, .06), "wheel": ("cabin wheel", (-.352, .637, -.515), .185), "pivot": ((-.3515, .632, -.521), -.2326, .186), "deep": -.1,
        "split": (r"Object_61", jesko_trim),
        # three blank dials make way for the live display, the blank centre panel for the map
        "drop": lambda c, l: (np.abs(c[:, 0] + .349) < .13) & (np.abs(c[:, 1] - .733) < .068) & (c[:, 2] < -.638) & (c[:, 2] > -.735) & (c[:, 1] > .69) & (l >= 0) & (c[:, 2] < -.64),
        "screens": [(DIALS, (-.349, .735, -.665), (.23, .092, .21)), (MAP, (-.004, .505, -.6455), (.186, .17, .24)), (WING, (-1.007, .882, -.346), None)],
        "rules": [(r"^cabin suede", FABRIC, (.1, .1, .106)), (r"^cabin lining", FABRIC, (.2, .195, .19)), (r"^cabin carpet", FABRIC, (.045, .045, .05)), (r"^cabin carbon", CARBON),
                  (r"^cabin accent", LEATHER, (.42, .27, .12)), (r"^cabin leather", LEATHER, (.085, .083, .085)),
                  (r"^cabin metal", METAL, (.62, .62, .64)), (r"^cabin gloss", GLOSS, (.03, .03, .034)),
                  (r"^body|^Golden", PAINT), (r"Carbon|pearl|white", CARBON), (r"silver|Brushed", METAL, (.6, .6, .62)), (r".", PLASTIC, (.05, .05, .055))],
        "extra": cabin_parts.jesko,
    },
    "viper-acr": {
        "eye": (-.36, 1.015, .55), "wheel": (19, (-.36, .77, .1), .2),
        "screens": [(DIALS, (-.383, .803, -.152), (.198, .076, -.08)), (MAP, (.022, .68, -.081), None), (MIRROR, (-.051, 1.053, .071), None), (WING, (-.875, .908, .11), None)],
        "rules": [(r"^CarPaint_AO", PAINT), (r"^CarPaint_Black", GLOSS, (.02, .02, .022)), (r"^carbon", CARBON), (r"^interior", LEATHER), (r".", PLASTIC)],
    },
    "corvette-c8": {
        "eye": (-.38, 1.0, .1), "wheel": (5, (-.38, .74, -.31), .185), "pivot": ((-.355, .747, -.3115), -.28, .184), "fused": -.11,
        "screens": [(DIALS, (-.38, .754, -.606), None), (MAP, (-.06, .749, -.483), None), (MIRROR, (-.07, 1.043, -.312), None), (WING, (-.95, .905, -.505), None)],
        "rules": [(r"_Paint", PAINT), (r"Carbon1", CARBON), (r"TELA|Tilling", LEATHER), (r"interior", LEATHER, gain(.9)), (r"Coloured", GLOSS), (r".", PLASTIC)],
    },
    "ferrari-f40-lm": {
        "eye": (-.345, .94, .25), "wheel": (77, (-.3135, .728, -.355), .16),
        "screens": [(DIALS, (-.316, .764, -.5645), (.228, .098, .336)), (MIRROR, (-.049, 1.03, -.155), None), (WING, (-.786, .892, -.205), None)],
        "rules": [(r"^material\|", PAINT), (r"^int1.*DOOR", PLASTIC, "red is paint"), (r"^carbon", CARBON), (r"^mat0[24]|^mat01", FABRIC), (r".", PLASTIC)],
    },
    "lamborghini-veneno": {
        "eye": (-.38, .93, .12), "wheel": (15, (-.38, .7, -.37), .19),
        "screens": [(DIALS, (-.361, .724, -.657), None), (MIRROR, (-.008, .95, -.481), None), (WING, (-1.025, .823, -.627), None)],
        "rules": [(r"_2014Paint", PAINT), (r"Carbon1", CARBON), (r"InteriorA", LEATHER), (r".", PLASTIC)],
    },
    "bugatti-bolide": {
        "eye": (-.4165, .8, .2), "wheel": (13, (-.4165, .575, -.325), .155),
        "screens": [(DIALS, (-.379, .685, -.57), None), (MIRROR, (-.104, .884, -.398), None)],
        "rules": [(r"_2024Paint", PAINT), (r"Carbon1M", CARBON), (r"InteriorA", LEATHER), (r"Coloured", GLOSS), (r".", PLASTIC)],
    },
    "pagani-zonda-revolucion": {
        "eye": (-.2925, .93, 0), "wheel": (17, (-.2925, .678, -.576), .178), "pivot": ((-.2925, .678, -.576), -.3577, .178),
        "screens": [(DIALS, (-.279, .727, -.747), None), (WING, (-.96, .9, -1.13), r"_2013Coloured"), (WING, (.96, .9, -1.13), r"_2013Coloured")],
        "rules": [(r"_2013Paint", PAINT), (r"Carbon1M", CARBON), (r"InteriorA", LEATHER), (r"Zondared_Interior", LEATHER, lambda c: c * np.array([.62, .04, .05])), (r"Coloured", METAL), (r".", PLASTIC)],
    },
    "ford-gt-heritage": {
        "eye": (-.2655, .93, .2), "wheel": (615, (-.2655, .66, -.385), .176),
        "screens": [(DIALS, (-.304, .695, -.635), None), (MAP, (.066, .601, -.484), None), (MIRROR, (.04, .91, -.425), None), (WING, (-.982, .83, -.481), None), (WING, (.982, .83, -.481), None)],
        "rules": [(r"_2017Paint", PAINT), (r"^ORANGE", GLOSS, (.93, .42, .06)), (r"Carbon1", CARBON), (r"InteriorB", LEATHER), (r"Tilling", FABRIC), (r"Coloured", GLOSS), (r".", PLASTIC)],
    },
    "aston-db5": {  # right-hand drive, like the real one
        "extra": cabin_parts.db5, "eye": (.3365, 1.1, .41), "wheel": (1, (.3365, .865, -.245), .2125),
        "screens": [(MIRROR, (.031, 1.185, -.31), None), (WING, (.764, .97, -.222), None)],
        "rules": [(r"1330010001_004", PAINT), (r"wood", GLOSS), (r"Leather", LEATHER, gain(1.1, .02)), (r"Carpet|Belt", FABRIC, gain(1, .02)),
                  (r"Exhaust|Mirror", METAL, gain(.9)), (r".", PLASTIC)],
    },
    "aston-valkyrie-spider": {
        "eye": (-.2255, .82, 0), "wheel": (4, (-.2255, .655, -.525), .157),
        "screens": [(DIALS, (-.207, .699, -.53), None), (MAP, (.089, .741, -.698), None), (MIRROR, (-.035, .903, -.628), None),
                    (WING, (-.35, .759, -.737), None), (WING, (.346, .748, -.68), None)],
        "rules": [(r"_2022Paint", PAINT), (r"Carbon1", CARBON), (r"InteriorA|Tilling|Textured", LEATHER), (r"Coloured", GLOSS), (r".", PLASTIC)],
    },
    "aston-valhalla": {
        "eye": (-.3295, .95, .18), "wheel": (251, (-.3295, .7235, -.38), .176),
        "screens": [(DIALS, (-.374, .755, -.536), None), (MAP, (-.043, .771, -.522), None), (MIRROR, (.039, .987, -.518), None),
                    (WING, (-.972, .854, -.532), None), (WING, (.972, .854, -.532), None)],
        "rules": [(r"Valhalla_032", PAINT), (r"Carbon1", CARBON), (r"INT1", LEATHER), (r"MAT1", GLOSS), (r".", PLASTIC)],
    },
    "hennessey-venom-f5": {
        "eye": (-.278, .9, .2), "wheel": (24, (-.278, .695, -.33), .165),
        "screens": [(DIALS, (-.278, .725, -.619), None), (MAP, (.085, .679, -.568), ((-.003, .68, -.59), (.125, .08, .06))), (WING, (-.909, .87, -.468), None), (WING, (.909, .87, -.468), None)],
        "rules": [(r"_2023Paint", PAINT), (r"Carbon1", CARBON), (r"^INT_Color1", LEATHER, lambda c: c * np.array([.62, .035, .04])),
                  (r"^Int_Color_2", LEATHER, lambda c: c * .13), (r"InteriorA", LEATHER), (r"Coloured", GLOSS), (r".", PLASTIC)],
    },
    "hennessey-exorcist": {
        "eye": (-.371, 1.07, .33), "wheel": (1239, (-.371, .843, -.262), .178),
        "screens": [(DIALS, (-.371, .853, -.504), (.3, .1, .08)), (MAP, (.035, .852, -.397), None), (MIRROR, (-.001, 1.153, -.207), None),
                    (WING, (-.936, 1.003, -.333), None), (WING, (.936, 1.003, -.333), None)],
        "rules": [(r"_2017Paint", PAINT), (r"Carbon1", CARBON), (r"InteriorA", LEATHER), (r"Tilling", FABRIC), (r"Coloured", GLOSS), (r".", PLASTIC)],
    },
    "mustang-gt": {
        "eye": (-.3715, 1.1, .34), "wheel": (324, (-.3715, .882, -.265), .1885),
        "screens": [(DIALS, (-.367, .873, -.54), (.285, .098, -.11)), (MAP, (.024, .783, -.472), None), (MIRROR, (-.011, 1.197, -.237), None),
                    (WING, (-.977, 1.006, -.341), None), (WING, (.977, 1.006, -.341), None)],
        "rules": [(r"_2018PaintTNR", PAINT), (r"InteriorA", LEATHER), (r"TexturedA", METAL, gain(.8)), (r"Tilling|SeatBelt", FABRIC), (r"Coloured", GLOSS), (r".", PLASTIC)],
    },
    "mustang-gtd": {
        "eye": (-.3705, 1.09, .39), "wheel": (1094, (-.3705, .877, -.2), .1875),
        "screens": [(DIALS, (-.321, .935, -.433), None), (MAP, (.035, .91, -.393), None), (MIRROR, (-.02, 1.194, -.154), None),
                    (WING, (-.925, .965, -.274), ((-.925, .965, -.28), (.125, .09, .07))), (WING, (.925, .965, -.274), ((.925, .965, -.28), (.125, .09, .07)))],
        "rules": [(r"_2025Paint", PAINT), (r"Carbon1", CARBON), (r"InteriorA", LEATHER), (r"BadgeA", METAL), (r"Coloured", GLOSS, gain(.85)), (r".", PLASTIC)],
    },
    "bmw-m4-gt3": {
        "eye": (-.3115, 1., .5), "wheel": ("any", (-.3115, .745, -.04), .155),
        "screens": [(DIALS, (-.312, .804, -.36), None), (MAP, (-.029, .861, -.4), None), (MIRROR, (.2, 1.05, -.112), (r"MAT1", .24)),
                    (WING, (-.969, .922, -.372), ((-.935, .94, -.385), (.07, .055, .04))), (WING, (.972, .93, -.37), ((.935, .94, -.385), (.07, .055, .04)))],
        "rules": [(r"car_paint1\|", PAINT), (r"^carbon_1", CARBON), (r"Add_02", FABRIC, gain(.62)), (r"Add_04", FABRIC), (r"Add_06", FABRIC, gain(.7)),
                  (r"Details_MAT1", GLOSS), (r".", PLASTIC)],
    },
    "bmw-m4-competition": {
        "eye": (-.3755, 1.1, .26), "wheel": (207, (-.3755, .89, -.35), .19), "pivot": ((-.3755, .88, -.342), -.36, .19),
        "screens": [(DIALS, (-.392, .951, -.584), (r"m4car_interior", .2)), (MAP, (.042, .907, -.542), (r"m4car_interior", .16)), (MIRROR, (-.019, 1.19, -.357), None),
                    (WING, (-.967, 1.028, -.466), None), (WING, (.967, 1.028, -.466), None)],
        "rules": [(r"m4car_(body1|bodykit1|hood1)", PAINT), (r"m4car_interior", LEATHER, gain(1.15, .01)), (r"m4car_(bodykit_)?plast", GLOSS), (r".", PLASTIC)],
    },
    "cadillac-eldorado-68": {
        "eye": (-.4335, 1.155, .22), "wheel": ("any", (-.4335, .945, -.3), .167), "still": r"cabin stalk",
        "split": (r"Scene_-_Root|Grille1A\||Plane\.003_2", eldorado_trim), "veneer": ("cabin walnut", walnut),
        "screens": [(WING, (-.94, 1.0, -.46), (r"material_17|Material\.013", .12)), (WING, (.94, 1.0, -.46), (r"material_17|Material\.013", .12))],
        "rules": [(r"cabin leather", LEATHER, (.40, .085, .07)), (r"cabin carpet", FABRIC, (.21, .045, .042)), (r"cabin pad", LEATHER, (.085, .08, .08)),
                  (r"cabin walnut", GLOSS), (r"cabin (chrome|stalk)", METAL, (.74, .75, .76)), (r"cabin rim", GLOSS, (.27, .05, .045)), (r"cabin black", PLASTIC, (.03, .03, .032)),
                  (r"cabin lining", FABRIC, (.86, .82, .74)), (r"cabin body|^material\|", PAINT), (r"^material_1", METAL, (.74, .75, .76)), (r".", PLASTIC, (.05, .05, .052))],
        "extra": cabin_parts.eldorado,
    },
    "ferrari-daytona-sp3": {
        "eye": (-.3245, .9, .12), "wheel": (14, (-.3245, .7275, -.383), .178),
        "screens": [(DIALS, (-.3245, .72, -.757), (r"InteriorA", .26)), (MIRROR, (0, 1.023, -.311), None), (WING, (-1.01, .796, -1.082), None), (WING, (1.01, .796, -1.082), None)],
        "rules": [(r"_2022Paint", PAINT), (r"Carbon1", CARBON), (r"InteriorA", LEATHER, gain(1.15, .01)), (r"Tilling|SeatBelt", FABRIC), (r"Coloured", GLOSS), (r".", PLASTIC)],
    },
    "cadillac-biarritz-59": {
        "eye": (-.406, 1.14, .06), "wheel": (1, (-.406, .821, -.61), .218), "pivot": ((-.406, .821, -.61), -.47, .218),
        "screens": [(DIALS, (-.403, .862, -1.07), (.3, .066, .11)), (MIRROR, (.02, 1.112, -.74), (r"windowa0051", .16)), (WING, (-.945, .926, -.773), None)],
        "rules": [(r"basea0031", PAINT), (r"caddy1", LEATHER, gain(1.06, .008)), (r"windowa0051|roofa0071", METAL), (r"roofa0051", PLASTIC), (r".", PLASTIC)],
    },
    "nissan-gtr-pandem": {
        "whole": True, "round": r"^baseM_(Interior|Opaque_Plastic|Opaque_Chrome)", "eye": (-.3715, 1.08, .3), "wheel": (150, (-.3715, .821, -.2225), .187),
        "twin": lambda c, x: (("baseM_Interior" in x) & (c[:, 0] > .68) & (c[:, 2] > -.66), ("Interior" in x or "CarPaint" in x or "SmoothBlack" in x) & (c[:, 0] < -.68) & (c[:, 2] > -.66) & (c[:, 2] < .68) & (c[:, 0] > -.95) & (c[:, 1] < 1.03)),
        "screens": [(DIALS, (-.3745, .853, -.4535), (.255, .114, .243)), (MAP, (-.05, .863, -.339), None), (MIRROR, (0, 1.17, -.265), None),
                    (WING, (-.9, .95, -.28), (r"GlassOpaque_Mirror", .14)), (WING, (.9, .95, -.28), (r"GlassOpaque_Mirror", .14))],
        "rules": [(r"^baseM_CarPaint_Max1", PAINT), (r"^baseM_InteriorTiled", FABRIC), (r"^baseM_Interior", LEATHER, gain(1.08, .01)), (r"^baseM_Opaque_Chrome", METAL), (r"SmoothBlack", GLOSS), (r".", PLASTIC)],
    },
    "lamborghini-diablo-gt": forza((-.3397, .9, .14), (25, (-.3397, .6783, -.4455), .1611),
        [(DIALS, (-.34, .655, -.714), (.3, .1, .16)), (WING, (-.985, .724, -.749), None), (WING, (.985, .724, -.749), None)]),
    "mclaren-gt": dict(eye=(-.3198, .94, .09), wheel=(65, (-.3198, .717, -.4889), .184), linear=True, tinted=True,
        screens=[(DIALS, (-.36, .766, -.696), None), (MAP, (-.015, .625, -.585), None), (MIRROR, (-.006, 1.031, -.416), None),
                 (WING, (-.918, .914, -.587), None), (WING, (.918, .914, -.587), None)],
        rules=[(r"Mclaren_GT_Base", PAINT), (r"INT1", GLOSS), (r"MAT1", LEATHER), (r".", PLASTIC)]),
    "mclaren-elva": forza((-.3194, .95, .12), (8, (-.3194, .7286, -.464), .187),
        [(DIALS, (-.329, .81, -.593), None), (MAP, (-.005, .731, -.504), None), (WING, (-.954, .877, -.568), None), (WING, (.954, .877, -.568), None)],
        first=[(r"CUERO_INT", LEATHER)], redraw={r"BadgeA": speedmark}),
    "mclaren-speedtail": forza((-.0, .95, -.17), (5, (-.012, .7284, -.7521), .1867),
        [(DIALS, (-.016, .769, -.976), None), (WING, (-.563, .836, -.846), None), (WING, (.563, .836, -.846), None)],
        first=[(r"BLACK_GLASS", GLOSS), (r"METAL|TexturedA", METAL)]),
    "mclaren-senna": forza((-.3185, .92, .16), (896, (-.3185, .6969, -.4237), .1787),
        [(DIALS, (-.3185, .777, -.622), (.2, .055, -.1)), (MAP, (-.007, .738, -.508), None), (MIRROR, (-.005, 1.008, -.433), None),
         (WING, (-.98, .853, -.624), None), (WING, (.98, .853, -.624), None)]),
    "mclaren-765lt": forza((-.3204, .92, .13), (0, (-.3204, .6994, -.4528), .181),
        [(DIALS, (-.3204, .77, -.622), (.19, .055, -.1)), (MAP, (.058, .624, -.581), None), (MIRROR, (.003, 1.026, -.378), None),
         (WING, (-.956, .88, -.563), None), (WING, (.956, .88, -.563), None)], redraw={r"BadgeA": speedmark}),
    "vw-id-r": forza((-.19, .84, -.23), ("any", (-.187, .58, -.675), .153),
        [(DIALS, (-.202, .613, -.67), None)], pivot=((-.187, .58, -.675), 0., .153), leather=(1, 0)),
    "vw-golf-r": dict(eye=(-.3493, 1.13, .28), wheel=(124, (-.3493, .9196, -.2943), .1914), linear=True, tinted=True,
        screens=[(DIALS, (-.391, .96, -.565), None), (MAP, (.057, 1.011, -.468), None), (MIRROR, (.017, 1.228, -.354), None),
                 (WING, (-.928, .973, -.512), None), (WING, (.928, .973, -.512), None)],
        rules=[(r"CarPaint", PAINT), (r"Carbon", CARBON), (r"[Ll]eather", LEATHER), (r"fabric|Costura|Carpet|seatb", FABRIC), (r"atlas|blue|Light|D_glass|Display", GLOSS), (r".", PLASTIC)]),
    "audi-rs-etron-gt": dict(eye=(.365, 1.1, .2), wheel=("any", (.365, .874, -.34), .191), pivot=((.365, .874, -.34), -.34, .191), linear=True,  # right-hand drive
        screens=[(DIALS, (.33, .943, -.641), None), (MAP, (-.078, .904, -.523), None), (MIRROR, (-.028, 1.196, -.431), None),
                 (WING, (.908, .97, -.466), None), (WING, (-.908, .97, -.466), None)],
        rules=[(r"EXT_AO_CP", PAINT), (r"Carbon", CARBON), (r"(?i)chrome", METAL), (r"(?i)leather|Seat_Normal|Motted", LEATHER), (r"(?i)costura|Fabric|Cloth|seatb|roof", FABRIC),
               (r"BLACK_S|ICONS|Glass|display|^material\|", GLOSS), (r".", PLASTIC)]),
    "audi-r8-green-hell": forza((-.3598, .955, .2), (3, (-.3598, .7336, -.3816), .1883),
        [(DIALS, (-.342, .744, -.628), None), (MIRROR, (.007, 1.044, -.526), None), (WING, (-.946, .872, -.525), None), (WING, (.946, .872, -.525), None)], leather=(1.3, .02), redraw={r"BadgeB": cut_out}),
    "audi-rs7": forza((-.3794, 1.12, .11), (3, (-.3794, .9072, -.473), .1941),
        [(DIALS, (-.321, .94, -.732), None), (MAP, (-.025, .859, -.615), None), (MIRROR, (.026, 1.21, -.499), None),
         (WING, (-.942, .997, -.576), None), (WING, (.942, .997, -.576), None)], first=[(r"TexturedB", FABRIC)]),
    "mercedes-maybach-s": dict(eye=(-.4012, 1.17, -.03), wheel=(33, (-.4012, .9579, -.6189), .191), linear=True, one_sheet=True, redraw={r"^Mphong(14|18)SG1": satin},
        screens=[(DIALS, (-.352, 1.032, -.838), None), (MAP, (.027, .858, -.701), None), (MIRROR, (-.034, 1.317, -.522), None),
                 (WING, (-.965, 1.123, -.749), None), (WING, (.944, 1.123, -.742), None)],
        rules=[(r"^Mphong4SG1", PAINT), (r"^Mphong(14|18)SG1", PLASTIC), (r"^Mphong(6|7)SG1", METAL), (r"^Mphong(5|10|13)SG1", GLOSS), (r".", PLASTIC)]),
    "gmc-yukon": dict(eye=(-.4581, 1.51, -.12), wheel=(5, (-.4581, 1.291, -.6987), .2047), linear=True,
        screens=[(DIALS, (-.458, 1.303, -.974), (.33, .105, .21)), (MAP, (-.017, 1.346, -.855), None), (MIRROR, (-.001, 1.716, -.714), None),
                 (WING, (-1.115, 1.456, -.867), None), (WING, (1.115, 1.456, -.867), None)],
        rules=[(r"^62_sex19", GLOSS, (.02, .02, .022)), (r"pintura", PAINT), (r"wood", GLOSS, ash), (r"tara|leather", LEATHER, calm), (r"stitch|carpet|seatbelt", FABRIC),
               (r"ilum|dials|rgba(b6|93)", GLOSS), (r".", PLASTIC, gain(1, .035))]),
    "gmc-sierra-at4x": dict(eye=(-.3811, 1.51, -.54), wheel=(112, (-.3811, 1.2923, -1.1206), .2001), linear=True, redraw={r"^GMC_RED": lambda c: c[::-1, :, :3]},
        screens=[(DIALS, (-.35, 1.315, -1.39), None), (MAP, (.049, 1.291, -1.316), None), (MIRROR, (.033, 1.701, -1.084), None),
                 (WING, (-1.017, 1.441, -1.252), None), (WING, (1.017, 1.441, -1.252), None)],
        rules=[(r"CarPaint", PAINT), (r"^chrome|alum|white_plas", METAL), (r"(?i)^leather|Plastic_Leather|door_Pattrn", LEATHER), (r"(?i)costur|stitch|carpet|seatbe", FABRIC),
               (r"BlackPaint|I[Cc]on|GMC_RED|Logo|Orange|display", GLOSS), (r".", PLASTIC)]),
    "gmc-hummer-ev": dict(eye=(-.4367, 1.55, -.0), wheel=(144, (-.4367, 1.3352, -.5851), .1868), linear=True,
        screens=[(DIALS, (-.49, 1.374, -.799), None), (MAP, (.054, 1.355, -.691), None), (MIRROR, (.021, 1.677, -.796), None),
                 (WING, (-1.117, 1.467, -.703), None), (WING, (1.117, 1.467, -.703), None)],
        rules=[(r"CarPaint", PAINT), (r"(?i)alum|chrome", METAL), (r"Leather|blackpaint1", LEATHER), (r"(?i)fabric|stitch|costura|cerpet|seatb", FABRIC),
               (r"Icons|D_glass|red_plas|orange|screen", GLOSS), (r".", PLASTIC)]),
    "lamborghini-urus-se": forza((-.394, 1.287, .168), (12, (-.3943, 1.0769, -.4118), .1926),
        [(DIALS, (-.444, 1.089, -.672), None), (MAP, (.05, 1.041, -.571), None), (MIRROR, (.003, 1.397, -.479), None),
         (WING, (-.959, 1.225, -.558), None), (WING, (.959, 1.225, -.558), None)]),
    "jaguar-e-type": dict(eye=(.328, .941, .658), wheel=(119, (.3282, .7312, .078), .2026), linear=True, tinted=True,  # right-hand drive
        extra=cabin_parts.gauges(("left", (.258, .759, -.067), (.0455, .0455), .13), ("right", (.402, .759, -.067), (.0455, .0455), .13)),
        screens=[(MIRROR, (.013, 1.068, .096), None)],
        rules=[(r"^Jag1body1", PAINT), (r"wood", GLOSS), (r"(?i)leather", LEATHER), (r"(?i)chrome|metal", METAL), (r"undercarriage", FABRIC), (r"plastic4|Glass|emissive", GLOSS), (r".", PLASTIC)]),
    "jaguar-f-type-r": dict(redraw={r"jM_Interior_Max": lambda a: a[..., :3] * a[..., 3:] + .13 * (1 - a[..., 3:])},
        eye=(-.38, 1.03, .553), wheel=(23, (-.3805, .8196, -.0266), .1893), linear=True, round=r"jM_Interior_Max",
        extra=cabin_parts.gauges(("right", (-.49, .86, -.300), (.047, .058), .12), ("left", (-.271, .86, -.300), (.047, .058), .12)),
        screens=[(MAP, (.03, .802, -.164), None), (MIRROR, (.03, 1.097, -.136), None), (WING, (-.873, .976, -.191), None), (WING, (.873, .976, -.191), None)],
        rules=[(r"CarPaint_Max", PAINT), (r"InteriorTiled", FABRIC), (r"Interior", LEATHER, soften), (r"Chrome|Aluminum", METAL), (r"Smooth|Badge", GLOSS), (r".", PLASTIC)]),
    "jaguar-xj220": dict(eye=(.324, .906, .048), wheel=(1, (.3241, .6965, -.5322), .1815), linear=True, tinted=True, whole=True,  # right-hand drive
        extra=cabin_parts.gauges(("left", (.32, .68, -.838), (.052, .052), .36), ("right", (.444, .68, -.838), (.052, .052), .36)),
        screens=[(MIRROR, (-.001, .983, -.523), None), (WING, (-.979, .816, -.911), (r"Mirror", .14)), (WING, (.979, .816, -.911), (r"Mirror", .14))],
        rules=[(r"1256010001", PAINT), (r"Leather", LEATHER, gain(1.05, .01)), (r"Carpet|Belt", FABRIC), (r"Exhaust|Mirror", METAL), (r"Dashboard|Logo", GLOSS), (r".", PLASTIC)]),
    "lexus-lfa": forza((-.387, .95, .501), (2, (-.3874, .7403, -.0789), .2032),
        [(DIALS, (-.39, .772, -.292), None), (MAP, (.061, .672, -.413), None), (MIRROR, (.008, 1.069, -.127), None),
         (WING, (-.957, .95, -.14), None), (WING, (.957, .95, -.14), None)], first=[(r"^CHROME|MIRROR", METAL)],
        extra=cabin_parts.gauges(("arc", (-.3895, .7725, -.2885), (.0515, .0515), .14), aspect=1.79)),
    "subaru-brz": dict(eye=(-.34, .979, .364), wheel=(252, (-.3401, .7694, -.2157), .1838), linear=True, round=r"S1M_Interior",
        screens=[(DIALS, (-.37, .817, -.478), (.27, .112, .1)), (MAP, (-.034, .789, -.323), None), (MIRROR, (-.032, 1.118, -.159), None),
                 (WING, (-.933, .89, -.225), None), (WING, (.933, .89, -.225), None)],
        rules=[(r"CarPaint(Normal)?_Max", PAINT), (r"InteriorTiled", FABRIC), (r"Interior", LEATHER, soften), (r"Chrome|Nickel", METAL), (r"Smooth|Badge", GLOSS), (r".", PLASTIC)]),
    "subaru-wrx-sti": forza((-.351, 1.122, .151), (23, (-.351, .9125, -.4287), .1913),
        [(MAP, (.024, .963, -.882), None), (MIRROR, (-.04, 1.244, -.407), None), (WING, (-.91, .99, -.509), None), (WING, (.91, .99, -.509), None)],
        extra=cabin_parts.gauges(("right", (-.434, .893, -.724), (.046, .046), .2), ("left", (-.266, .893, -.724), (.046, .046), .2))),
    "mazda-furai": forza((.184, .745, -.025), ("any", (.1837, .5347, -.6052), .1372), pivot=((.1837, .5347, -.6052), -.4593, .1372), screens=
        [(DIALS, (.177, .605, -.616), None), (WING, (-.447, .88, -.471), None), (WING, (.447, .88, -.471), None)], leather=(1.25, .02)),  # driven from the right
    "jeep-gladiator": forza((-.379, 1.518, -.185), (12, (-.379, 1.3084, -.765), .1902),
        [(MAP, (-.023, 1.3, -.905), None), (MIRROR, (.006, 1.622, -.759), None), (WING, (-.866, 1.386, -.917), None), (WING, (.866, 1.386, -.917), None)],
        extra=cabin_parts.gauges(("right", (-.488, 1.318, -.962), (.05, .05), .2), ("left", (-.273, 1.318, -.962), (.05, .05), .2))),
    "rimac-nevera-r": forza((-.385, 1.002, .32), (19, (-.3853, .7922, -.2596), .1764),
        [(DIALS, (-.331, .82, -.497), None), (MAP, (.067, .646, -.312), None), (MIRROR, (.005, 1.034, -.239), None),
         (WING, (-.983, .926, -.393), None), (WING, (.983, .926, -.393), None)], first=[(r"motteed|grey_Mot", LEATHER), (r"emiss|swaatch", GLOSS)]),
    "mercedes-slr": dict(eye=(-.362, 1.015, .756), wheel=(242, (-.3621, .8046, .1759), .192), linear=True, tinted=True,
        extra=cabin_parts.gauges(("right", (-.430, .855, .004), (.045, .045), .35), ("left", (-.294, .855, .004), (.045, .045), .35)),
        screens=[(MIRROR, (-.036, 1.115, .295), None), (WING, (-.857, .967, .103), None), (WING, (.857, .967, .103), None)],
        rules=[(r"^CarPaint", PAINT), (r"^Carbon", CARBON), (r"(?i)leather|Motted", LEATHER), (r"(?i)cloth|stitch", FABRIC), (r"(?i)metal|mirror", METAL), (r"Map|Emiss|gauge", GLOSS), (r".", PLASTIC)]),
    "mclaren-f1-lm": forza((0, .829, .114), (85, (0, .6192, -.4661), .1732),  # the driver sits in the middle
        [(WING, (-.905, .81, -.70), None), (WING, (.905, .81, -.70), None)],
        extra=cabin_parts.gauges(("left", (0, .661, -.791), (.056, .056), .08), ("right", (.116, .643, -.789), (.048, .048), .08))),
    "mclaren-720s": forza((-.32, .95, .107), (27, (-.32, .7397, -.4725), .1813),
        [(DIALS, (-.32, .81, -.65), (.2, .052, -.05)), (MAP, (.058, .665, -.6), None), (MIRROR, (.013, 1.048, -.398), None),
         (WING, (-.955, .92, -.583), None), (WING, (.955, .92, -.583), None)]),
    "jeep-grand-commander": dict(eye=(-.38, 1.28, .1), wheel=("any", (-.392, 1.05, -.475), .19), linear=True, tinted=True,
        extra=cabin_parts.gauges(("right", (-.482, 1.047, -.77), (.046, .046), .2), ("left", (-.271, 1.047, -.77), (.046, .046), .2)),
        screens=[(MAP, (.043, 1.062, -.667), None), (MIRROR, (.005, 1.419, -.492), None), (WING, (-.963, 1.214, -.699), None), (WING, (.963, 1.214, -.699), None)],
        rules=[(r"CarPaint", PAINT), (r"wood", GLOSS), (r"(?i)seats|leather", LEATHER), (r"floor|roof", FABRIC), (r"(?i)chrome|metal", METAL), (r"Textures|Map|emiss|glass", GLOSS), (r".", PLASTIC)]),
    "mercedes-silver-lightning": dict(eye=(-.33, .86, .72), wheel=("any", (-.33, .69, .2), .2), pivot=((-.33, .69, .2), -.3, .2), linear=True, tinted=True,
        extra=cabin_parts.silver, screens=[],
        rules=[(r"carpaint", PAINT), (r"details_normal1", LEATHER, gain(.42, .02)), (r"details1", METAL, gain(.7)), (r"emiss", GLOSS), (r".", PLASTIC, gain(1, .03))]),
    "ferrari-roma": forza((-.3773, 1.02, .52), ("any", (-.3773, .814, .0), .19), [(DIALS, (-.3794, .8713, -.2607), None), (MAP, (.0083, .8136, -.0678), None), (MIRROR, (-.0189, 1.1086, .0065), None),
        (WING, (-.905, .9704, -.0545), None), (WING, (.905, .9704, -.0545), None)], first=[(r"BadgeA", GLOSS)]),
    "honda-civic-type-r": forza((-.3705, 1.12, .18), ("any", (-.3705, .846, -.40), .185), [(DIALS, (-.3616, .8728, -.6816), None), (MAP, (.049, .9511, -.5788), None), (MIRROR, (-.0047, 1.1866, -.4396), None),
        (WING, (-.9352, .9919, -.5213), None), (WING, (.9352, .9919, -.5213), None)]),
    "byd-yangwang-u9": dict(eye=(-.356, 1.05, .22), wheel=("any", (-.356, .854, -.27), .18), linear=True, tinted=True,
        screens=[(DIALS, (-.3442, .89, -.5612), None), (MAP, (.003, .779, -.380), (.096, .222, .938)), (MIRROR, (-.0109, 1.159, -.3532), None), (WING, (-1.0232, .9315, -.5144), None), (WING, (1.0232, .9315, -.5144), None)],
        rules=[(r"^MAT_CarPaint|^carpaint", PAINT), (r"(?i)leather|INT", LEATHER), (r"(?i)fabric|alcant|carpet", FABRIC), (r"(?i)carbon", CARBON), (r".", PLASTIC)]),
    "mitsubishi-eclipse-95": forza((-.3583, 1.03, .38), ("any", (-.3583, .777, -.225), .18), [(WING, (-.778, .944, -.463), None), (WING, (.778, .944, -.463), None)],
        extra=cabin_parts.gauges(("left", (-.450, .8075, -.495), (.034, .034), .2), ("right", (-.3622, .8235, -.501), (.044, .044), .2), mirror_at=dict(at=(0, 1.075, -.13), stem=.07))),
    "lykan-hypersport": forza((-.3384, 1.0, .30), ("any", (-.3384, .752, -.2), .2), [(DIALS, (-.333, .765, -.488), (.19, .074, .1)), (MAP, (.024, .692, -.392), (.132, .092, .2)),
        (WING, (-.8907, .9176, -.3231), None), (WING, (.8105, .9166, -.3551), None)], pivot=((-.3384, .752, -.2), -.25, .158), extra=cabin_parts.gauges(mirror_at=dict(at=(0, 1.022, -.205), stem=.05))),
    "shelby-gt350": dict(eye=(-.377, 1.09, .34), wheel=("any", (-.377, .845, -.255), .208), linear=True, tinted=True,
        screens=[(MIRROR, (.0018, 1.2089, -.2483), None)],
        extra=cabin_parts.gauges(("right", (.0137, .9812, -.388), (.043, .043), .28)),
        rules=[(r"Paint", PAINT), (r"SteeringWheel", GLOSS), (r"Interior", LEATHER), (r"Coloured", METAL), (r".", PLASTIC)]),
    "gmc-canyon-at4x": dict(eye=(-.377, 1.50, -.24), wheel=("any", (-.377, 1.2268, -.79), .19), linear=True, tinted=True,
        screens=[(DIALS, (-.3971, 1.2648, -1.0358), None), (MAP, (-.0243, 1.2827, -.9895), None), (MIRROR, (.0109, 1.5915, -.8153), None), (WING, (-1.0082, 1.3389, -.9532), None), (WING, (1.0082, 1.3389, -.9532), None)],
        rules=[(r"CarPaint", PAINT), (r"(?i)^chrome|alum|white_plas", METAL), (r"(?i)^leather|Plastic_Leather|door_Pattrn", LEATHER), (r"(?i)costur|stitch|carpet|seatbe", FABRIC),
               (r"(?i)BlackPaint|ICon|Logo|Orange|screen|red", GLOSS), (r".", PLASTIC)]),
    "cadillac-ct5v-blackwing": forza((-.3752, 1.13, .2), ("any", (-.3752, .8866, -.405), .185), [(DIALS, (-.379, .9042, -.6767), None), (MAP, (.0027, .9167, -.624), None), (MIRROR, (.0043, 1.199, -.3816), None),
        (WING, (-.9258, 1.0172, -.5379), None), (WING, (.9258, 1.0172, -.5379), None)]),
    "mercedes-gls": dict(eye=(-.3894, 1.47, -.0), wheel=("any", (-.3894, 1.185, -.575), .185), linear=True,
        pivot=((-.3894, 1.185, -.575), -.5, .168),
        screens=[(DIALS, (-.4234, 1.2117, -.8096), (r"gls_gauges_screen", .5)), (MAP, (-.0134, 1.2125, -.8069), (r"gls_gps_screen", .5)), (MIRROR, (.0203, 1.5185, -.6717), None), (WING, (-.9532, 1.2621, -.7578), None), (WING, (.9532, 1.2621, -.7578), None)],
        rules=[(r"(?i)paint", PAINT), (r"(?i)chrome|alum|_ras", METAL), (r"(?i)kaki|interior|leather", LEATHER), (r"(?i)carpet|belt|fabric", FABRIC), (r"(?i)screen|glass|gloss", GLOSS), (r".", PLASTIC)]),
    "lincoln-navigator": dict(eye=(-.4328, 1.48, -.08), wheel=("any", (-.4328, 1.2243, -.65), .2), pivot=((-.4328, 1.2243, -.65), -.45, .172), linear=True,
        screens=[(DIALS, (-.4394, 1.2384, -.9515), None), (MAP, (-.0077, 1.2916, -.8302), None), (MIRROR, (-.0473, 1.5561, -.8394), None), (WING, (-.9525, 1.3146, -.8496), None), (WING, (.9525, 1.3146, -.8496), None)],
        rules=[(r"(?i)paint|^body", PAINT), (r"(?i)chrome|alum", METAL), (r"(?i)^woo", GLOSS, (.20, .095, .045)), (r"^rgba.*5\|", LEATHER, (.44, .31, .205)), (r"(?i)leather|rgba", LEATHER), (r"(?i)carpet|belt|fabric|stitch", FABRIC), (r"(?i)glass|gloss|screen", GLOSS), (r".", PLASTIC)]),
    "lincoln-continental-mark-v": {
        "eye": (-.408, 1.12, .26), "helm": ((-.408, .834, -.282), -.30, 1.075),
        "screens": [(WING, (-.98, .98, -.45), None), (WING, (.98, .98, -.45), None)],
        # the source's blocked-out dash, half a wheel rim and seat blocks make way for a whole cabin
        "drop": lambda c, l: np.isin(l, (0, 1)) & (np.abs(c[:, 0]) < .795) & (((c[:, 1] < 1.062) & (c[:, 2] > -.84) & (c[:, 2] < -.2)) | ((c[:, 1] < 1.10) & (c[:, 2] > -.05) & (c[:, 2] < 1.2))) & ~((np.abs(c[:, 0]) > .755) & (c[:, 1] > .90)) | np.isin(l, (0, 1)) & (np.abs(c[:, 0]) > .7) & (np.abs(c[:, 0]) < .92) & (c[:, 1] > .60) & (c[:, 1] < .885) & (c[:, 2] > -.84) & (c[:, 2] < 1.2)
            | (l == 0) & (c[:, 1] > 1.215) & (np.abs(c[:, 0]) < .66) & (c[:, 2] > -.24) & (c[:, 2] < 1.3)
            | (np.abs(c[:, 1] - .86) < .012) & (np.abs(c[:, 0]) < .79) & (c[:, 2] > -.7)
            | (np.abs(c[:, 0]) < .17) & (c[:, 1] > 1.13) & (c[:, 1] < 1.22) & (c[:, 2] > -.45) & (c[:, 2] < -.30),
        "split": (r"^Paint", lambda c, n, lo, hi: np.where((c[:, 1] < .99) & (c[:, 2] > np.where(c[:, 1] < .82, -1.3, -.90)) & (c[:, 2] < 1.7), "card", np.where((c[:, 1] >= .99) & (c[:, 2] > -.75) & (c[:, 2] < 1.7), "lining", "body"))),
        "rules": [(r"cabin card", LEATHER, (.50, .345, .20)), (r"cabin lining", FABRIC, (.80, .72, .58)), (r"^Paint|cabin body", PAINT), (r"^Badges_IOR|^Glass", GLOSS), (r".", PLASTIC)], "linear": True, "extra": cabin_parts.mark_v,
    },
    "mclaren-x2": dict(eye=(0, .756, -.162), wheel=("any", (0, .645, -.575), .2), pivot=((0, .645, -.575), 0., .2), linear=True, tinted=True, extra=cabin_parts.x2, screens=[],
        rules=[(r"^carpaint", PAINT), (r"None1", LEATHER, gain(.55, .01)), (r"details|glows", GLOSS), (r".", PLASTIC, gain(.6, .01))]),
    "defender-130": {
        "eye": (-.455, 1.60, -.1), "wheel": (50, (-.455, 1.2065, -.66), .22),
        "screens": [(DIALS, (-.415, 1.21, -.914), None), (MAP, (.034, 1.196, -.784), None), (WING, (-.911, 1.364, -.714), None)],
        "rules": [(r"^bodypaint", PAINT), (r"VPLEP0517", PLASTIC), (r"^interior", LEATHER), (r"^(crom|Crom)", METAL), (r".", PLASTIC)],
        "tinted": True, "extra": cabin_parts.defender,
    },
    "wrangler": {
        "eye": (-.404, 1.675, .24), "helm": ((-.404, 1.415, -.365), -.39, 1.121),
        "screens": [(WING, None, None)],
        # the source's blocky dash, wheel and mirror make way for a modelled one
        "drop": lambda c, l: ((np.abs(c[:, 0]) < .8) & (c[:, 2] < -.27) & (c[:, 2] > -1.0) & (c[:, 1] > .95) & (c[:, 1] < 1.6) & np.isin(l, (22, 23)) & (np.abs(c[:, 0]) < np.where(c[:, 1] > 1.46, .6, .8)))
            | ((np.abs(c[:, 0]) < .2) & (c[:, 2] < -.2) & (c[:, 2] > -.8) & (c[:, 1] > 1.6) & (c[:, 1] < 1.812) & np.isin(l, (22, 23))),
        "rules": [(r"CarPaaint", PAINT), (r"^interior", LEATHER, (.115, .116, .12)), (r"^CP", PLASTIC, (.075, .077, .081)),
                  (r"^C2", PLASTIC, (.05, .051, .054)), (r".", PLASTIC, (.045, .046, .05))],
        "extra": cabin_parts.wrangler,
    },
}


def dump(name):
    """Game-space geometry of the source, straight from the car converter."""
    path = os.path.join(CACHE, name + ".npz")
    if not os.path.exists(path) or os.environ.get("CABIN_FRESH"):
        subprocess.run([sys.executable, "-W", "ignore", os.path.join(HERE, "convert-car.py"), name],
                       env=dict(os.environ, CAR_DUMP=path), check=False)
    d = np.load(path)
    d = {k: d[k] for k in d.files}
    with open(path + ".img", "rb") as f:
        d["img"] = pickle.load(f)
    return d


def project(P, eye, yaw, pitch, fov, W, H):
    Q = P - eye
    cy, sy, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    x = Q[:, 0] * cy + Q[:, 2] * sy
    z = Q[:, 0] * sy - Q[:, 2] * cy
    y, z = Q[:, 1] * cp - z * sp, Q[:, 1] * sp + z * cp
    f = H / 2 / np.tan(np.radians(fov) / 2)
    ok = z > .02
    q = np.where(ok, z, 1)
    return np.stack([W / 2 + f * x / q, H / 2 - f * y / q, np.where(ok, z, -1)], 1).astype(np.float32)


LOOK = [(y, p) for p in (-.95, -.15, .6) for y in np.radians([0, 50, -50, 100, -100, 150, -150])] + [(0, -.3)]


def visible(C, P, T, eye, spread=.07, W=1500, H=1200):
    """Triangles seen from anywhere the driver's head goes."""
    seen = np.zeros(len(T), bool)
    T = np.ascontiguousarray(T.astype(np.int32))
    for off in ((0, 0, 0), (-spread, .03, 0), (spread, .03, 0), (0, -.06, -.06), (0, .04, .08)):
        for yaw, pitch in LOOK:
            v = project(P, np.array(eye) + off, yaw, pitch, 78, W, H)
            z = np.zeros(W * H, np.float32); i = np.full(W * H, -1, np.int32)
            C.raster(fp(v), ip(T), len(T), W, H, fp(z), ip(i))
            seen[np.unique(i[i >= 0])] = True
    return seen


def components(P, T):
    _, w = np.unique(np.round(P * 2e4).astype(np.int64), axis=0, return_inverse=True)
    t = w.ravel()[T]
    n = t.max() + 1
    g = coo_matrix((np.ones(len(t) * 2), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), (n, n))
    return connected_components(g, False)[1][t[:, 0]]


def facing(P, T):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


class Mesh:
    """Triangle soup on the way to a cockpit file."""
    def __init__(self): self.p, self.n, self.uv, self.m = [], [], [], []

    def add(self, p, n, uv, m):
        self.p.append(np.asarray(p, float).reshape(-1, 3, 3)); k = len(self.p[-1])
        self.n.append(np.asarray(n, float).reshape(-1, 3, 3)); self.uv.append(np.asarray(uv, float).reshape(-1, 3, 2))
        self.m.append(np.broadcast_to(np.asarray(m), (k,)).copy())

    def get(self):
        if not self.p: return np.zeros((0, 3, 3)), np.zeros((0, 3, 3)), np.zeros((0, 3, 2)), np.zeros(0, int)
        return tuple(np.concatenate(a) for a in (self.p, self.n, self.uv, self.m))


class Extra:
    """What tools/cabin_parts.py draws with. Wheel parts come in the wheel's
    own frame: metres about the pivot, z towards the driver."""
    def __init__(self, atlas, pending, cabin, c0, phi, grip):
        self.atlas, self.pending, self.cabin, self.c0, self.swatch = atlas, pending, cabin, np.array(c0), {}
        self.R = np.array([[1, 0, 0], [0, np.cos(phi), -np.sin(phi)], [0, np.sin(phi), np.cos(phi)]])

    def __call__(self, mesh, colour, kind, wheel=False):
        if colour not in self.swatch: self.swatch[colour] = self.atlas.add(np.broadcast_to(np.array(colour, float), (8, 8, 3)))
        self.put(self.swatch[colour], *mesh, np.full((len(mesh[0]), 3, 2), .5), kind, wheel)

    def photo(self, panel, picture, kind, wheel=False): self.put(self.atlas.add(picture), *panel, kind, wheel)

    def live(self, q, n, uv, surf): self.cabin.add(q, n, uv, surf)

    def put(self, k, q, n, uv, kind, wheel):
        if wheel: q, n = q @ self.R.T + self.c0, n @ self.R.T
        self.pending.append((k, q, n, uv, np.full(len(q), kind), np.full(len(q), wheel)))


class Atlas:
    """Each material's used part of its picture, shelf-packed into one sheet."""
    def __init__(self, width=2048): self.w, self.items = width, []

    def add(self, im): self.items.append(im); return len(self.items) - 1

    def pack(self, pad=4):
        order = sorted(range(len(self.items)), key=lambda i: -self.items[i].shape[0])
        x = y = shelf = 0; at = {}
        for i in order:
            h, w = self.items[i].shape[:2]
            if x + w + 2 * pad > self.w: x, y, shelf = 0, y + shelf, 0
            at[i] = (x + pad, y + pad); x += w + 2 * pad; shelf = max(shelf, h + 2 * pad)
        H = 256
        while H < y + shelf: H *= 2
        if H > 4096:  # too much: shrink the largest pictures and try again
            for i, im in enumerate(self.items):
                if max(im.shape[:2]) > 200:
                    self.items[i] = np.asarray(Image.fromarray((im * 255).astype(np.uint8)).resize(
                        (max(1, int(im.shape[1] * .72)), max(1, int(im.shape[0] * .72))), Image.LANCZOS), float) / 255
            return self.pack(pad)
        sheet = np.full((H, self.w, 3), .1)
        for i, (x, y) in at.items():
            im = np.pad(self.items[i], ((pad, pad), (pad, pad), (0, 0)), mode="edge")
            sheet[y - pad:y - pad + im.shape[0], x - pad:x - pad + im.shape[1]] = im
        return sheet, at


def plane_patch(P, T, cand, seed, limit):
    """Flat patch of triangles through a seed point: a screen or a mirror."""
    c = P[T[cand]].mean(1)
    fn = facing(P, T[cand])
    near = np.argsort(np.linalg.norm(c - seed, axis=1))[:1]
    n0, c0 = fn[near[0]], c[near[0]]
    tri = P[T[cand]]
    flat = (np.abs((tri - c0) @ n0).max(1) < .007) & (np.abs(fn @ n0) > .97)
    if limit: flat &= (np.abs(tri - np.array(limit[0])).max(1) < np.array(limit[1])).all(1)
    idx = np.where(flat)[0]
    k = components(P, T[cand][idx])
    keep = idx[k == k[np.where(idx == near[0])[0][0]]]
    n0 = n0 * np.sign(n0[2] if abs(n0[2]) > .05 else 1)
    return cand[keep], n0


def plane_uv(Q, n):
    u = np.array([n[2], 0, -n[0]]); u /= np.linalg.norm(u)
    v = np.cross(n, u)
    a = np.stack([Q @ u, Q @ v], -1)
    lo, hi = a.reshape(-1, 2).min(0), a.reshape(-1, 2).max(0)
    return (a - lo) / (hi - lo), hi - lo


def find_wheel(cfg, d, P, T, L, solid):
    li, centre, R = cfg["wheel"]
    if isinstance(li, str): li = np.unique(L[T[solid]])  # any piece will do
    near = solid[np.linalg.norm(P[T[solid]].mean(1) - centre, axis=1) < R * 1.25]
    comp = components(P, T[near])
    best, pick = 0, None
    for k in np.unique(comp[np.isin(L[T[near][:, 0]], li)]):
        q = P[np.unique(T[near][comp == k])]
        if len(q) > best and np.ptp(q[:, 0]) > R * 1.2: best, pick = len(q), q
    if pick is None and cfg.get("pivot"): pick = np.array(centre) + R * np.array([[1., 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]])  # a rim in several pieces
    w, v = np.linalg.eigh(np.cov((pick - pick.mean(0)).T))
    axis = v[:, 0] * np.sign(v[2, 0]); axis[0] = 0; axis /= np.linalg.norm(axis)
    phi = -np.arcsin(axis[1])
    up = np.array([0, np.cos(phi), np.sin(phi)])
    h = (pick - centre) @ axis
    mid = np.array([(pick[:, 0].min() + pick[:, 0].max()) / 2, 0, 0])
    a = pick @ up
    rim = (np.ptp(pick[:, 0])) / 2
    top = max(a.max() - rim, (a.max() + a.min()) / 2) if np.ptp(a) < 2 * rim else (a.max() + a.min()) / 2
    zed = pick @ axis
    outer = np.hypot(pick[:, 0] - mid[0], a - top) > rim - .025
    c0 = mid + up * top + axis * np.median(zed[outer])
    if cfg.get("pivot"):  # measured by hand, where the rim is not a ring of its own
        c0, phi, rim = np.array(cfg["pivot"][0]), cfg["pivot"][1], cfg["pivot"][2]
        axis, up = np.array([0, -np.sin(phi), np.cos(phi)]), np.array([0, np.cos(phi), np.sin(phi)])
        pick = c0 + rim * np.array([[1., 0, 0]])
    deep = cfg.get("deep", -.2)
    reach = np.hypot(pick[:, 0] - c0[0], (pick - c0) @ up).max() + .012
    on = []
    for k in np.unique(comp):
        t = near[comp == k]; q = P[np.unique(T[t])]
        if cfg.get("still") and re.search(cfg["still"], d["labels"][L[T[t[0]][0]]]): continue  # a stalk in front of the wheel's plane
        hh = (q - c0) @ axis; r = np.hypot(q[:, 0] - c0[0], (q - c0) @ up)
        if r.max() < reach and hh.min() > deep and hh.max() < .12: on.append(t)
        elif os.environ.get("CABIN_DEBUG") and len(t) > 150: print("   left", len(t), "r", r.min().round(3), r.max().round(3), "h", hh.min().round(3), hh.max().round(3), d["labels"][L[T[t[0]][0]]][:30])
    if cfg.get("fused"):  # hub and column are one piece: part them at this depth
        m = P[T[near]].mean(1); hh = (m - c0) @ axis; r = np.hypot(m[:, 0] - c0[0], (m - c0) @ up)
        on.append(near[(hh > cfg["fused"]) & (hh < .12) & (r < reach)])
    on = np.unique(np.concatenate(on))
    grip = cfg.get("grip", (rim - .016) / .165)
    print(f"  wheel centre {c0.round(4).tolist()} phi {phi:.4f} rim {rim:.4f} grip scale {grip:.3f}, {len(on)} triangles")
    return c0, phi, grip, on


def build(name, C):
    cfg = CARS[name]
    d = dump(name)
    P, N, T, L, U = d["P"], d["N"], d["T"], d["LAB"], d["U"]
    eye = np.array(cfg["eye"])
    if cfg.get("split"):  # one mesh for many materials: each triangle gets a label of its own making
        rx, by = cfg["split"]
        hit = np.where(np.array([bool(re.search(rx, x)) for x in d["labels"]])[L[T[:, 0]]])[0]
        comp = components(P, T[hit]); q = P[T[hit]]
        lo = np.full((comp.max() + 1, 3), 9.); hi = -lo
        np.minimum.at(lo, comp, q.min(1)); np.maximum.at(hi, comp, q.max(1))
        name_, code = np.unique(by(q.mean(1), N[T[hit]].mean(1), lo[comp], hi[comp]).astype(str), return_inverse=True)
        v = T[hit].ravel(); new = len(P) + np.arange(len(v)).reshape(-1, 3)
        base = len(d["labels"]); d["labels"] = np.concatenate([d["labels"], ["cabin " + x for x in name_]]).astype(object)
        d["pictures"] = np.concatenate([d["pictures"], [""] * len(name_)])
        P, N, U, d["C"], d["TAG"] = (np.concatenate([a, a[v]]) for a in (P, N, U, d["C"], d["TAG"]))
        L = np.concatenate([L, np.repeat(base + code, 3)]); T = T.copy(); T[hit] = new
        if cfg.get("veneer"):  # a picture laid flat across every piece of one material
            k = np.where(d["labels"] == cfg["veneer"][0])[0]; d["pictures"] = d["pictures"].astype(object)
            d["pictures"][k] = "veneer"; d["img"]["veneer"] = cfg["veneer"][1]()
            v = np.isin(L, k); q = P[v][:, :2]; U = U.astype(float); U[v] = .01 + .98 * (q - q.min(0)) / np.ptp(q, 0)
    if cfg.get("twin"):  # one door is a stump in the source: use the other one's mirror image
        c = P[T].mean(1); good, bad = np.zeros(len(T), bool), np.zeros(len(T), bool)
        for l, x in enumerate(d["labels"]):
            t = np.where(L[T[:, 0]] == l)[0]; good[t], bad[t] = cfg["twin"](c[t], x.split("|")[0])
        v = T[good][:, ::-1].ravel(); flip = np.array([-1., 1, 1]); new = len(P) + np.arange(len(v)).reshape(-1, 3)
        P, N = np.concatenate([P, P[v] * flip]), np.concatenate([N, N[v] * flip])
        U, d["C"], d["TAG"], L = (np.concatenate([a, a[v]]) for a in (U, d["C"], d["TAG"], L))
        T = np.concatenate([T[~bad], new.astype(T.dtype)])
    if cfg.get("round"):  # a coarse steering wheel: round off its rim, as the car converter does
        import importlib.util
        spec = importlib.util.spec_from_file_location("convert_car", os.path.join(HERE, "convert-car.py"))
        cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)
        on = np.array([bool(re.search(cfg["round"], x)) for x in d["labels"]])[L]
        far = np.linalg.norm(P - np.array(cfg["wheel"][1]), axis=1); on &= (far > .1) & (far < .23)   # the rim: the hub carries a flat badge
        P, N, T, src, U = cc.rounded(P, N, T, 2, on, U)
        d["C"], d["TAG"], L = d["C"][src], d["TAG"][src], L[src]
    if cfg.get("drop"):
        T = T[~cfg["drop"](P[T].mean(1), L[T[:, 0]])]
    glass = d["TAG"][T[:, 0]] == 1
    if cfg.get("solid"):
        glass &= ~np.array([bool(re.search(cfg["solid"], x)) for x in d["labels"]])[L[T[:, 0]]]
    area = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-12
    solid = np.where(~glass & area)[0]
    seen = solid[visible(C, P, T[solid], eye)]
    print(f"{name}: {len(seen)} triangles in view")

    # The steering wheel: pieces that sit wholly inside its cylinder.
    if cfg.get("helm"):
        c0, phi, grip = np.array(cfg["helm"][0]), cfg["helm"][1], cfg["helm"][2]; on = np.zeros(0, int)
    else:
        c0, phi, grip, on = find_wheel(cfg, d, P, T, L, solid)
    onset = np.zeros(len(T), bool); onset[on] = True

    cabin, wheel, panes = Mesh(), Mesh(), Mesh()
    used = np.zeros(len(T), bool)
    for surf, seed, limit in cfg["screens"]:
        if seed is None:  # the flattest pane of the driver's door mirror
            c = P[T[seen]].mean(1); fn = facing(P, T[seen])
            area2 = np.linalg.norm(np.cross(P[T[seen][:, 1]] - P[T[seen][:, 0]], P[T[seen][:, 2]] - P[T[seen][:, 0]]), axis=1)
            k = np.where((c[:, 0] < -.78) & (np.abs(c[:, 2] + .4) < .5) & (c[:, 1] > 1.2) & (c[:, 1] < 1.6) & (np.abs(fn[:, 2]) > .8))[0]
            seed = c[k[np.argmax(area2[k])]]
        if len(limit or ()) == 3:  # a plain panel: width, height, tilt
            w, h, tilt = limit
            v = np.array([0, np.cos(tilt), -np.sin(tilt)]); n = np.array([0, np.sin(tilt), np.cos(tilt)])
            x = np.array([w / 2, 0, 0]); v = v * h / 2; c = np.array(seed)
            q = np.array([[c - x - v, c + x - v, c + x + v], [c - x - v, c + x + v, c - x + v]])
            cabin.add(q, np.broadcast_to(n, q.shape), [[[0, 0], [1, 0], [1, 1]], [[0, 0], [1, 1], [0, 1]]], surf)
            continue
        if limit and isinstance(limit[-1], (str, float)) or isinstance(limit, str):
            # curved glass: every triangle of that material near the seed that faces the same way
            rx, reach = limit if isinstance(limit, tuple) else (limit, .11)
            seen_, seen = seen, solid if cfg.get("whole") else seen
            q3 = P[T[seen]]; near = np.linalg.norm(q3.mean(1) - seed, axis=1) < reach
            ids = seen[near & np.array([bool(re.search(rx, x)) for x in d["labels"]])[L[T[seen][:, 0]]]]
            seen = seen_
            if isinstance(limit, tuple):
                fn = facing(P, T[ids]); fn *= np.where(fn[:, 2:] < 0, -1, 1)
                first = fn[np.argmin(np.linalg.norm(P[T[ids]].mean(1) - seed, axis=1))]
                ids = ids[fn @ first > .9]
                k = components(P, T[ids]); ids = ids[k == k[np.argmin(np.linalg.norm(P[T[ids]].mean(1) - seed, axis=1))]]
            n = np.cross(P[T[ids][:, 1]] - P[T[ids][:, 0]], P[T[ids][:, 2]] - P[T[ids][:, 0]])
            n = (n * np.where(n[:, 2:] < 0, -1, 1)).sum(0); n /= np.linalg.norm(n)
        else:
            ids, n = plane_patch(P, T, seen, np.array(seed), limit)
        Q = P[T[ids]]
        uv, size = plane_uv(Q, n)
        print(f"  surface {surf}: {len(ids)} triangles, {size[0]:.3f} x {size[1]:.3f} m, aspect {size[0] / size[1]:.2f}")
        # a display in the middle of the steering wheel turns with it
        (wheel if onset[ids].all() else cabin).add(Q, np.broadcast_to(n, Q.shape), uv, surf); used[ids] = True

    # Everything else, by material.
    atlas = Atlas(); pending = []; shared = {}
    rules = [(re.compile(r[0]), r[1], r[2] if len(r) > 2 else None) for r in cfg["rules"]]
    lum = np.array([.3, .59, .11])
    rest = np.concatenate([seen[~used[seen] & ~onset[seen]], on[~used[on]]])
    lab = L[T[rest][:, 0]]
    for l in np.unique(lab):
        ids = rest[lab == l]
        label = d["labels"][l]
        kind, tone = next((k, f) for rx, k, f in rules if rx.search(label))
        if tone == "red is paint":  # panels in the body's colour follow the paint shop
            tone = None; q = U[T[ids]].mean(1) % 1; a = np.asarray(d["img"][d["pictures"][l]].convert("RGB"), float)
            a = a[(q[:, 1] * (a.shape[0] - 1)).astype(int), (q[:, 0] * (a.shape[1] - 1)).astype(int)]
            red = (a[:, 0] > 90) & (a[:, 1] < a[:, 0] * .5)
            k = ids[red]; pending.append((None, P[T[k]], N[T[k]], None, np.full(len(k), PAINT), onset[k])); ids = ids[~red]
        tone = tone or same
        plain = isinstance(tone, tuple)
        if plain: tone = (lambda rgb: lambda c: np.broadcast_to(np.array(rgb, float), np.shape(c)))(tone)
        Q, M = P[T[ids]], N[T[ids]]
        fn = facing(P, T[ids])[:, None]
        M = np.where(np.linalg.norm(M, axis=2, keepdims=True) < .1, fn, M)
        tw = onset[ids]
        if kind in (PAINT, CARBON):
            pending.append((None, Q, M, None, np.full(len(ids), kind), tw)); continue
        pic = "" if plain else d["pictures"][l]
        uv = U[T[ids]].copy()
        uv -= np.floor(uv.min(1, keepdims=True) + 1e-4)
        inside = (uv.max((1, 2)) <= 1.002) & (pic in d["img"])
        if pic in d["img"]:
            im = np.asarray(d["img"][pic].convert("RGB"), float) / 255
            for rx, redraw in cfg.get("redraw", {}).items():
                if re.search(rx, label): im = redraw(np.asarray(d["img"][pic].convert("RGBA"), float) / 255)
        dye = 1.0
        if pic in d["img"] and cfg.get("tinted"):  # the material darkens its picture: recover by how much
            w = U[T[ids]].reshape(-1, 2) % 1; hh, ww = im.shape[:2]
            raw = (im[(w[:, 1] * (hh - 1)).astype(int), (w[:, 0] * (ww - 1)).astype(int)] ** 2.2).mean()
            dye = (d["C"][T[ids]].reshape(-1, 4)[:, :3].mean() / max(raw, 1e-4)) ** (1 / 2.2)
            dye = max(dye, .16) if dye < .7 else 1.0
            im = im * dye
        flatc = d["C"][T[ids]].reshape(-1, 4)[:, :3].mean(0)
        if cfg.get("linear"): flatc = np.maximum(flatc, .009) ** (1 / 2.2)  # plain colours without a picture are stored linear
        if (~inside).any():
            mean = im.reshape(-1, 3).mean(0) if pic in d["img"] else flatc
            k = atlas.add(np.broadcast_to(np.clip(tone(mean[None])[0], 0, 1), (8, 8, 3)))
            sel = ~inside
            pending.append((k, Q[sel], M[sel], np.full((sel.sum(), 3, 2), .5), np.full(sel.sum(), kind), tw[sel]))
        if inside.any():
            u = uv[inside]; lo, hi = np.clip(u.min((0, 1)), 0, 1), np.clip(u.max((0, 1)), 0, 1)
            h, w = im.shape[:2]
            x0, y0 = int(lo[0] * w), int(lo[1] * h)
            x1, y1 = max(x0 + 1, int(np.ceil(hi[0] * w))), max(y0 + 1, int(np.ceil(hi[1] * h)))
            crop = im[y0:y1, x0:x1]
            # about a texel a millimetre in reach, coarser outside
            q3 = Q[inside].reshape(-1, 3); far = np.linalg.norm(q3 - eye, axis=1).min()
            cap = np.clip(np.ptp(q3, 0).max() * 1300 / max(1, far * 1.6) ** 1.5, 24, 1012)
            sc = min(1, cap / max(crop.shape[:2]))
            if sc < 1:
                crop = np.asarray(Image.fromarray((crop * 255).astype(np.uint8)).resize((max(1, int(crop.shape[1] * sc)), max(1, int(crop.shape[0] * sc))), Image.LANCZOS), float) / 255
            elif max(crop.shape[:2]) < 8:
                crop = np.repeat(np.repeat(crop, 8, 0), 8, 1)
            key = (pic, x0, y0, x1, y1, crop.shape, round(float(dye), 2), id(tone) if len(rules) else 0)
            if key not in shared: shared[key] = atlas.add(np.clip(tone(crop.reshape(-1, 3)).reshape(crop.shape), 0, 1))
            k = shared[key]
            q = (u * [w, h] - [x0, y0]) / [x1 - x0, y1 - y0]
            pending.append((k, Q[inside], M[inside], q, np.full(inside.sum(), kind), tw[inside]))
    if cfg.get("extra"):
        cfg["extra"](Extra(atlas, pending, cabin, c0, phi, grip))
    if os.environ.get("CABIN_DEBUG"): print(sorted((i.shape[:2] for i in atlas.items), reverse=True)[:30], len(atlas.items))
    sheet, at = atlas.pack()
    H, W = sheet.shape[:2]
    for k, Q, M, uv, m, tw in pending:
        if k is None:
            # box-mapped in metres, for the procedural paint and carbon
            ax = np.abs(facing(Q.reshape(-1, 3), np.arange(len(Q) * 3).reshape(-1, 3))).argmax(1)
            uv = np.stack([Q[i][:, {0: [2, 1], 1: [0, 2], 2: [0, 1]}[ax[i]]] for i in range(len(Q))]) if len(Q) else np.zeros((0, 3, 2))
        else:
            h, w = atlas.items[k].shape[:2]; x, y = at[k]
            # metal only where the picture is bright; dark parts of it are plastic
            if m[0] == METAL:
                cc = (uv.mean(1) * [w - 1, h - 1]).clip(0, [w - 1, h - 1]).astype(int)
                m = np.where(atlas.items[k][cc[:, 1], cc[:, 0]] @ lum > .2, METAL, PLASTIC)
            elif cfg.get("one_sheet"):  # one picture holds hide, silver trim and black lacquer
                cc = (uv * [w - 1, h - 1]).clip(0, [w - 1, h - 1]).astype(int)
                px = np.median(atlas.items[k][cc[..., 1], cc[..., 0]], 1); l = px @ lum
                m = np.where(np.ptp(px, 1) > .07, m, np.where(l > .3, METAL, np.where(l < .12, GLOSS, PLASTIC)))
            uv = np.stack([(x + np.clip(uv[..., 0], 0, 1) * (w - 1) + .5) / W, (y + np.clip(uv[..., 1], 0, 1) * (h - 1) + .5) / H], -1)
        cabin.add(Q[~tw], M[~tw], uv[~tw], m[~tw]); wheel.add(Q[tw], M[tw], uv[tw], m[tw])

    # Glass: the innermost pane in each direction.
    gi = np.where(glass & area)[0]
    if len(gi):
        gi = gi[visible(C, P, T[gi], eye, W=900, H=700)]
        Q, fn, c = P[T[gi]], facing(P, T[gi]), P[T[gi]].mean(1)
        front = (c[:, 2] < eye[2] - .25) & (np.abs(fn[:, 2]) > np.abs(fn[:, 0]) * .9) & (np.abs(c[:, 0]) < .85) & (c[:, 2] > eye[2] - 1.7)
        near = np.linalg.norm(c - eye, axis=1) < 2.6
        for sel, surf, b in ((front, SCREEN, .035), (~front & near & (c[:, 1] > eye[1] - .45), SIDE, .16)):
            if not sel.any(): continue
            q = Q[sel]; e = q.reshape(-1, 3); lo, hi = e.min(0), e.max(0)
            ax = (0, 1) if surf == SCREEN else (2, 1)
            uv = np.stack([(q[..., ax[0]] - lo[ax[0]]) / (hi - lo)[ax[0]], (q[..., 1] - lo[1]) / (hi - lo)[1]], -1)
            n = fn[sel] * np.sign(np.sum(fn[sel] * (eye - c[sel]), 1, keepdims=True))
            panes.add(q, np.repeat(n[:, None], 3, 1), b + uv * (1 - 2 * b), surf)
    write(name, C, cfg, cabin, wheel, panes, c0, phi, grip, sheet)


def index(Q, M, uv, m, occ):
    v = np.zeros(len(Q) * 3, [("p", "<i2", 3), ("n", "i1", 3), ("m", "u1"), ("uv", "<i2", 2), ("o", "u1"), ("r", "u1")])
    v["p"] = np.clip(np.round(Q.reshape(-1, 3) * 12000), -32767, 32767)
    n = M.reshape(-1, 3); n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    v["n"] = np.round(n * 127)
    v["m"] = np.repeat(m, 3)
    v["uv"] = np.clip(np.round(uv.reshape(-1, 2) * 8192), -32767, 32767)
    v["o"] = np.clip(occ * 255, 0, 255)
    u, ix = np.unique(v.view("V16"), return_inverse=True)
    return struct.pack("<2I", len(u), len(ix)) + u.tobytes() + ix.astype("<u4").tobytes(), len(u)


def write(name, C, cfg, cabin, wheel, panes, c0, phi, grip, sheet):
    parts = [cabin.get(), wheel.get(), panes.get()]
    # Occluders: the cabin and the wheel where it sits at rest.
    B = np.concatenate([parts[0][0], parts[1][0]]).reshape(-1, 3)
    keep = np.abs(B).max(1) < 2.6
    occ = []
    tri = np.ascontiguousarray(np.arange(len(B), dtype=np.int32))
    Bf = np.ascontiguousarray(B.astype(np.float32))
    for q, n, uv, m in parts[:2]:
        V = q.reshape(-1, 3); M = n.reshape(-1, 3).copy()
        M /= np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)
        # light arrives on the side the driver sees
        M *= np.where(np.sum(M * (np.array(cfg["eye"]) - V), 1, keepdims=True) < 0, -1, 1)
        key, first, inv = np.unique(np.round(np.c_[V * 2000, M * 8]).astype(np.int64), axis=0, return_index=True, return_inverse=True)
        out = np.zeros(len(first), np.float32)
        vf, nf = np.ascontiguousarray(V[first].astype(np.float32)), np.ascontiguousarray(M[first].astype(np.float32))
        C.occlude(fp(Bf), ip(tri), len(B) // 3, fp(vf), fp(nf), len(first), ctypes.c_float(.28), ctypes.c_float(.03), 56, fp(out))
        occ.append(np.clip(.2 + .95 * out[inv.ravel()], 0, 1))
    occ.append(np.full(len(parts[2][0]) * 3, .94))
    for k in (0, 1):
        occ[k][np.isin(np.repeat(parts[k][3], 3), (DIALS, MAP, MIRROR, WING))] = 1
    # Wheel in its own frame: centre at the pivot, z along the column.
    Rx = np.array([[1, 0, 0], [0, np.cos(phi), np.sin(phi)], [0, -np.sin(phi), np.cos(phi)]])
    q, n, uv, m = parts[1]
    parts[1] = ((q - c0) @ Rx.T / grip, n @ Rx.T, uv, m)
    out = struct.pack(">I", 0x434B5034) + struct.pack("<4f", *c0, phi)
    for (q, n, uv, m), o in zip(parts, occ):
        b, nv = index(q, n, uv, m, o); out += b
        print(f"  {len(q)} triangles, {nv} vertices, surfaces {dict(zip(*[a.tolist() for a in np.unique(m, return_counts=True)]))}")
    dest = os.environ.get("CABIN_OUT", os.path.join(ROOT, "models"))
    with open(os.path.join(dest, name + "-cockpit.bin"), "wb") as f:
        f.write(gzip.compress(out, 9, mtime=0))
    Image.fromarray((sheet * 255).round().astype(np.uint8)).save(os.path.join(dest, name + "-cockpit.webp"), quality=88, method=6)
    print(f"  {os.path.getsize(os.path.join(dest, name + '-cockpit.bin')) // 1024} KB + atlas {sheet.shape[1]}x{sheet.shape[0]}, "
          f"{os.path.getsize(os.path.join(dest, name + '-cockpit.webp')) // 1024} KB")


if __name__ == "__main__":
    os.makedirs(CACHE, exist_ok=True)
    C = lib()
    for car in sys.argv[1:] or CARS:
        build(car, C)

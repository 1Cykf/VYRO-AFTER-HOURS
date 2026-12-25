"""Convert a GLB or binary FBX car model into the game's .car format.

    python3 tools/convert-car.py ram-trx            # one car from CARS below
    python3 tools/convert-car.py all

Writes models/<name>.car (full detail) and models/<name>-lite.car (traffic,
mirrors and the other player's car), plus a preview sheet in tools/previews/.

.car layout (little endian)
    u32  magic  827479123 -> positions / 12000, 827479124 -> positions / 10000
    f32  offset (half track), rear wheel radius, front wheel radius,
         rear axle z, front axle z (negative), tail
    body mesh, then one right-hand wheel mesh centred on its hub:
        u32 vertex count, u32 index count
        per vertex 8 x i16: position xyz, normal xyz (normalised),
                            material tag, occlusion 0-255
        u32 indices
Game space: x to the right, y up from the ground, the nose towards -z.
"""
import os
import re
import struct
import sys

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import decal_cut  # noqa: E402
import meshio_car  # noqa: E402
import preview_car  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get("CAR_SOURCES", os.path.join(ROOT, "tools", "sources"))

# Material tags understood by the car shader (see finishColor in the bundle).
PAINT, GLASS, GLOSS_BLACK, MATTE_BLACK, METAL, CHROME, TYRE = 0, 1, 2, 3, 4, 5, 6
RED_LENS, TAIL, BRAKE, HEADLAMP, CREAM, BLUE, AMBER = 7, 8, 9, 10, 11, 12, 13
INTERIOR, RIM, CALIPER, DISC = 14, 15, 16, 17
TRIM_GREY, TRIM_BLACK, TRIM_TAN, TRIM_NAVY = 18, 19, 20, 21
CLEAR_GLASS = 23
ORANGE = 24
SMOKED = 26   # see-through red lid of a tail lamp
HOLLOW = 27   # the dark inside of a tail lamp
STOP = 28     # a red lens that only the brakes light



def _rgb(im):
    return np.asarray(im.convert("RGB"), float).transpose(2, 0, 1) / 255


def _picture(images, p, kind="img"):
    """The part's colour picture, or with "bump" its normal map."""
    return images[p[kind]]


def ferrari_badges(images, p):
    r, g, b = _rgb(_picture(images, p))
    codes = np.full(r.shape, 99)
    codes[(r > .5) & (g > .45) & (b < .4)] = AMBER         # the yellow of the shields
    codes[(r > .55) & (g < .35)] = RED_LENS
    codes[(g > .35) & (r < .35)] = 22
    codes[(r > .7) & (b > .7)] = CREAM
    # chrome horse and lettering exist only in the normal map, left and middle
    shape = decal_cut.raised(_picture(images, p, "bump")).repeat(2, 0).repeat(2, 1)
    h, w = shape.shape
    chrome = np.zeros_like(shape); chrome[:int(h * .56), :int(w * .6)] = shape[:int(h * .56), :int(w * .6)]
    plain = np.zeros_like(shape); plain[:int(h * .56), :int(w * .625)] = True
    codes[plain & (codes == 99)] = 98
    codes[chrome] = CHROME
    return codes


def trx_badges(images, p):
    """Lettering of the RAM TRX: the clear part round it falls away."""
    im = images[p["img"]].convert("RGBA").resize((1152, 1152), Image.BICUBIC); a = np.asarray(im, float) / 255
    red = (a[..., 0] > .45) & (a[..., 1] < .3)
    clear = (a[..., 3] < .5) | (a[..., :3].min(2) > .75)
    return np.where(clear, 98, np.where(red, RED_LENS, 99))


def raptor_lamps(images, p):
    """The lamps of the Raptor R are one picture. Its glow map tells the light
    guides, which are orange there, from the projectors, which are white."""
    lit = _rgb(_picture(images, dict(p, img=30)))
    r, g, b = _rgb(images[29].convert("RGB").resize((lit[0].shape[1], lit[0].shape[0]), Image.BICUBIC)); lum = .3 * r + .59 * g + .11 * b
    glow = .3 * lit[0] + .59 * lit[1] + .11 * lit[2]; orange = (lit[0] > .45) & (lit[2] < .35); grey = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b) < .16
    codes = np.where(lum > .62, CHROME, np.where(lum > .3, METAL, GLOSS_BLACK))
    codes[grey & ndimage.binary_opening(orange, iterations=2)] = CREAM
    # the round lenses are noisy photographs: a clean disc in a chrome ring
    k = max(1, round(lit.shape[1] / 256))
    lens = ndimage.binary_opening(ndimage.binary_fill_holes(ndimage.binary_closing(grey & ~orange & (glow > .22), iterations=4 * k)), iterations=2 * k)
    codes[lens] = CHROME
    codes[ndimage.binary_erosion(lens, iterations=2 * k)] = HEADLAMP
    red = (r > .3) & (g < r * .4)
    codes[red] = np.where(r[red] > .7, TAIL, HOLLOW)
    codes[(r > .4) & (g > r * .4) & (g < r * .8) & (b < g * .6)] = AMBER
    return codes


def raptor_lens(face):
    """The square projector windows (or their frames) in the cut-up lamps."""
    def pick(P):
        V = P.reshape(-1, 3, 3); c = V.mean(1); n = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)
        x, y = np.abs(np.abs(c[:, 0]) - .77), np.minimum(np.abs(c[:, 1] - 1.036), np.abs(c[:, 1] - 1.156))
        window = (np.abs(n[:, 2]) > .93) & (np.abs(c[:, 2] + 2.646) < .012) & (x < .042) & (y < .03)
        return np.repeat(window if face else ~window & (x < .056) & (y < .036) & (c[:, 2] < -2.6), 3)
    return pick


def raptor_marks(images, p):
    """Badges and stripes, cut out along their own edges."""
    im = images[p["img"]].convert("RGBA").resize((1536, 1536), Image.BICUBIC); a = np.asarray(im, float) / 255; lum = a[..., :3].mean(2)
    codes = np.where(lum > .5, CHROME, np.where(lum > .2, TRIM_GREY, GLOSS_BLACK)); codes[(a[..., 0] > .5) & (a[..., 1] < .3)] = RED_LENS; codes[(a[..., 0] > .5) & (a[..., 2] < .3) & (a[..., 1] > .4)] = AMBER
    codes[a[..., 3] < .5] = 98
    return codes


def alpha_cut(tag):
    """Only what the picture shows stays; the clear part round it is cut away."""
    def read(images, p):
        a = images[p["img"]].convert("RGBA").getchannel("A"); a = a.resize((max(a.width, 1024), max(a.height, 1024)), Image.BICUBIC)
        return np.where(np.asarray(a) > 127, tag, 98)
    return read


def defender_tread(images, p):
    """The tyre picture is white blocks between dark grooves."""
    return np.where(np.asarray(images[p["img"]].convert("L"), float) > 185, TYRE, MATTE_BLACK)


def defender_badges(images, p):
    im = images[p["img"]].convert("RGB"); r, g, b = _rgb(im.resize((im.width * 2, im.height * 2), Image.BICUBIC))
    return np.where((g > r * 1.35) & (g > .12), 22, METAL)


def defender_plate(images, p):
    """Chequer plate on the wings: raised diamonds on black."""
    a = np.asarray(images[p["img"]].convert("L"), float)
    return np.where(a > ndimage.uniform_filter(a, 21) + 3, TRIM_BLACK, GLOSS_BLACK)


def defender_brake(images, p):
    """Discs lie in the left half of the picture, calipers in the right."""
    return np.tile(np.where(np.arange(64) < 32, DISC, CALIPER), (8, 1))


def defender_square(lo, hi):
    """Bands of the square tail lamps, measured from their centres outwards."""
    def pick(P):
        x = np.abs(np.abs(P[:, 0]) - .64); y = np.minimum(np.abs(P[:, 1] - .9615), np.abs(P[:, 1] - 1.144)); r = ((x / .058) ** 5 + (y / .060) ** 5) ** .2
        return (r >= lo) & (r < hi) & (P[:, 2] > 1)
    return pick


def dark_mesh(limit, bar=GLOSS_BLACK, hole=MATTE_BLACK):
    """A grille that only exists as a small repeating picture of its bars."""
    def read(images, p):
        im = images[p["img"]].convert("L"); im = im.resize((im.width * 4, im.height * 4), Image.BICUBIC)
        return np.where(np.asarray(im, float) > limit, bar, hole)
    return read


def within(x, y, z=(-9, 9)):
    """Points inside a box, the same on both sides of the car."""
    return lambda P: ((np.abs(P[:, 0]) >= x[0]) & (np.abs(P[:, 0]) <= x[1]) & (P[:, 1] >= y[0]) & (P[:, 1] <= y[1])
                      & (P[:, 2] >= z[0]) & (P[:, 2] <= z[1]))


def comb(across, down, bar=GLOSS_BLACK, hole=MATTE_BLACK, wall=.17):
    """Honeycomb for grilles whose mesh is only a bump map in the source: this
    many cells across and down one repeat of the picture."""
    n = 96
    y, x = np.mgrid[0:n * down, 0:n * across] / n
    best = np.full(x.shape, 9.)
    for ox, oy in ((0, 0), (.5, .5), (0, 1), (1, 0), (1, 1)):
        u, v = np.abs((x - ox + .5) % 1 - .5), np.abs((y - oy + .5) % 1 - .5) * 1.0
        best = np.minimum(best, np.maximum(u * 1.18, u * .59 + v * 1.02))
    codes = np.where(best > .5 * (1 - wall) * .86, bar, hole)
    return lambda images, p: codes


def ferrari_banner(images, p):
    r, _, _ = _rgb(_picture(images, p))
    return np.where(r > .5, CREAM, MATTE_BLACK)


def ferrari_mesh(images, p):
    r, _, _ = _rgb(_picture(images, p))
    return np.where(r > .075, TRIM_GREY, MATTE_BLACK)


def ferrari_wheel(images, p):
    r, g, b = _rgb(_picture(images, p))
    h, w = r.shape
    y, x = np.mgrid[0:h, 0:w]
    rad = np.hypot(x / w - .5, y / h - .5)
    # a piece that reaches past the rim is tyre; hubs are in source space
    q = p["pos"]; hz, hr = (.01389, .00327) if q[:, 2].mean() > 0 else (-.01381, .00339)
    reach = np.hypot(q[:, 2] - hz, q[:, 1] - hr).max()
    codes = np.full(r.shape, TYRE if reach > .0027 else RIM)
    codes[(rad > .108) & (rad < .213)] = DISC
    tyre = (rad > .25) & (rad < .4)
    codes[tyre & (r > .5) & (g > .5) & (b < .4)] = AMBER
    codes[tyre & (b > .4) & (r < .3)] = BLUE
    codes[tyre & (r > .6) & (b > .6)] = CREAM
    return codes


def tones(dark=MATTE_BLACK, grey=TRIM_GREY, light=METAL, red=RED_LENS, yellow=AMBER, cream=CREAM, blue=99, mid=.2, high=.5, clear=None, warm=.5, blur=3):
    """A painted atlas read by shade and hue, one tag for each. `clear` is the
    tag for see-through texels (98 cuts them away)."""
    def read(images, p):
        im = _picture(images, p)
        r, g, b = _rgb(im.convert("RGB").filter(ImageFilter.MedianFilter(blur)))
        lum = .3 * r + .59 * g + .11 * b
        mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
        sat = (mx - mn) / np.maximum(mx, 1e-3)
        codes = np.where(lum > high, light, np.where(lum > mid, grey, dark))
        codes[(lum > .85) & (sat < .1)] = cream
        hue = (sat > .5) & (mx > .22)
        codes[hue & (r == mx) & (g < r * warm)] = red
        codes[hue & (r == mx) & (g >= r * warm)] = yellow
        codes[hue & (b == mx)] = blue
        if clear is not None:
            codes[np.asarray(im.convert("RGBA"))[..., 3] < 128] = clear
        return codes
    return read


def f40_badges(images, p):
    """Crests and lettering, and on the lower part of the sheet a mesh grille."""
    codes = tones(dark=MATTE_BLACK, grey=TRIM_GREY, light=CHROME, clear=98)(images, p)
    h = len(codes); low = codes[int(h * .605):]
    low[low != 98] = TRIM_GREY
    return codes


def lamp_glow(images, p):
    """Bright reflectors and light strips stay lamps, their dark housings do not."""
    r, g, b = _rgb(_picture(images, p).convert("RGB").filter(ImageFilter.GaussianBlur(3)))
    return np.where(.3 * r + .59 * g + .11 * b > .4, 99, GLOSS_BLACK)


def zonda_lamps(images, p):
    """The plate that carries the round lamp units is metal, not a lamp."""
    codes = lamp_glow(images, p)
    h, w = codes.shape
    codes[int(.85 * h):, int(.85 * w):] = METAL
    return codes


def db5_lamps(images, p):
    """Ribbed lenses on a chrome sheet: clear and white ones light up."""
    im = _picture(images, p)
    r, g, b = _rgb(im.convert("RGB").filter(ImageFilter.GaussianBlur(2)))
    h, w = r.shape
    y, x = np.mgrid[0:h, 0:w]; x, y = x / w, y / h
    codes = np.full(r.shape, CHROME)
    lum = .3 * r + .59 * g + .11 * b
    codes[lum < .2] = GLOSS_BLACK
    for cx, cy, rad in ((.21, .355, .21), (.81, .42, .195)):
        codes[np.hypot(x - cx, y - cy) < rad] = 99
    codes[(r > .25) & (g < r * .3)] = TAIL
    codes[(r > .5) & (g > r * .3) & (g < r * .62) & (b < .3)] = AMBER
    codes[y < .035] = np.where(lum[y < .035] > .45, METAL, GLOSS_BLACK)
    return codes


def biarritz_lamps(images, p):
    """Sealed beams, bumper lamps and rocket tail lamps on one dark sheet."""
    im = _picture(images, p)
    r, g, b = _rgb(im.convert("RGB").filter(ImageFilter.GaussianBlur(4)))
    h, w = r.shape
    y, x = np.mgrid[0:h, 0:w]; x, y = x / w, y / h
    codes = np.where((.3 * r + .59 * g + .11 * b > .17) | ((y > .36) & (x < .895)), 99, GLOSS_BLACK)
    codes[(r > .12) & (g < r * .55)] = TAIL
    codes[(x > .895) & (y > .645)] = AMBER
    codes[(np.abs(x - .75) < .135) & (np.abs(y - .22) < .105)] = CREAM  # reversing lamp
    return codes


def whitewall(images, p):
    """A white band painted round a plain tyre whose picture runs across the tread."""
    h, w = _rgb(_picture(images, p)).shape[1:]
    v = np.broadcast_to((np.arange(h)[:, None] + .5) / h, (h, w))
    return np.where((v > .305) & (v < .39), CREAM, 99)


def gtr_headlamp(images, p):
    """R35 headlamp sheet: satin reflectors, the lightning-shaped daytime strip as the
    lit part, the indicator bowl as clear lens. The projectors are turned separately."""
    im = _picture(images, p)
    r, g, b = _rgb(im.convert("RGB").filter(ImageFilter.GaussianBlur(3)))
    lum = .3 * r + .59 * g + .11 * b; h, w = lum.shape
    codes = np.where(lum > .42, METAL, GLOSS_BLACK)
    draw = Image.new("L", (w, h)); pen = ImageDraw.Draw(draw); at = lambda pts: [(x * w, y * h) for x, y in pts]
    pen.line(at([(.632, .345), (.62, .37), (.665, .505), (.72, .585), (.845, .70), (.86, .80), (.875, .97)]), fill=1, width=int(.032 * w), joint="curve")
    pen.polygon(at([(.145, .49), (.19, .59), (.265, .845), (.205, .895), (.14, .87), (.135, .64)]), fill=2)
    mark = np.asarray(draw)
    codes[mark == 1] = HEADLAMP; codes[mark == 2] = CREAM
    return codes


def exorcist_lamps(images, p):
    """The white light bars glow; the ribbed panels behind them are only lens (97)."""
    r, g, b = _rgb(_picture(images, p).convert("RGB").filter(ImageFilter.GaussianBlur(4)))
    lum = .3 * r + .59 * g + .11 * b
    return np.where(lum > .765, 99, np.where(lum > .36, 97, GLOSS_BLACK))


def sp3_lamps(images, p):
    """Ribbed strips read as whole strips."""
    r, g, b = _rgb(_picture(images, p).convert("RGB").filter(ImageFilter.GaussianBlur(7)))
    return np.where(.3 * r + .59 * g + .11 * b > .27, 99, GLOSS_BLACK)


def gtr_lamps(images, p):
    """Lamp buckets: silver reflectors light up, red rims glow, amber bowls stay amber."""
    im = _picture(images, p)
    r, g, b = _rgb(im.convert("RGB").filter(ImageFilter.GaussianBlur(3)))
    lum = .3 * r + .59 * g + .11 * b
    codes = np.where(lum > .42, 99, GLOSS_BLACK)
    codes[(r > .4) & (g < r * .4)] = TAIL
    codes[(r > .45) & (g > r * .4) & (b < r * .5)] = AMBER
    return codes


def bronze_sheet(tyre):
    """wheel_sheet for magnesium wheels in a warm bronze."""
    sheet = wheel_sheet(tyre, RED_LENS, True)
    def read(images, p):
        codes = sheet(images, p)
        r, g, b = _rgb(_picture(images, p))
        h, w = r.shape
        y, x = np.mgrid[0:h, 0:w]
        spoke = np.hypot((x + .5) / w - .5, (y + .5) / h - .5) > tyre
        codes[spoke & (r > .4) & (r > b * 1.15)] = TRIM_TAN
        return codes
    return read


def bmw_glass(images, p):
    """One sheet for every pane: the opaque black is the roof and the borders,
    the red is the tail lamp, the rest is window."""
    im = _picture(images, p).convert("RGBA")
    r, g, b = _rgb(im.convert("RGB")); a = np.asarray(im, float)[..., 3] / 255
    codes = np.full(r.shape, 99)
    codes[(a > .9) & (.3 * r + .59 * g + .11 * b < .15)] = GLOSS_BLACK
    codes[(r > .15) & (g < r * .5)] = TAIL
    return codes


def m4_plastic(images, p):
    """The M4's small-parts sheet; the clear reversing lamp gets its own code (97)."""
    codes = tones(dark=MATTE_BLACK, grey=GLOSS_BLACK, light=CHROME, cream=CHROME, red=RED_LENS, blue=BLUE, high=.5, blur=1)(images, p)
    h, w = codes.shape
    codes[int(.045 * h):int(.082 * h), int(.182 * w):int(.348 * w)] = 97
    return codes


def wheel_sheet(tyre, stripe=99, letters=False):
    """Wheels drawn flat on one square picture: the tyre wall and the brake disc
    are rings about its middle, the spokes use what is left."""
    def read(images, p):
        r, g, b = _rgb(_picture(images, p))
        h, w = r.shape
        y, x = np.mgrid[0:h, 0:w]
        rad = np.hypot((x + .5) / w - .5, (y + .5) / h - .5)
        lum = .3 * r + .59 * g + .11 * b
        codes = np.full(r.shape, 99)
        codes[(lum > .55)] = CHROME
        codes[(r > .4) & (g < .3) & (b < .3)] = RED_LENS
        codes[(r > .5) & (g > .38) & (b < .35)] = AMBER
        codes[rad < .235] = DISC
        ring = (rad > .235) & (rad < tyre)
        codes[ring] = 99
        codes[ring & (r > .5) & (g < .3)] = stripe
        if letters:  # the maker's name on the tyre wall, and blue edges
            codes[ring & (lum > .5)] = CREAM
            codes[ring & (r > .6) & (g > .55) & (b < .35)] = AMBER
            codes[(r > .35) & (g < .16) & (b < .16)] = RED_LENS
            codes[(b > .4) & (r < .35) & (b > r * 1.8)] = BLUE
        return codes
    return read


def glow(limit):
    """lamp_glow for lamps whose strips are drawn darker."""
    def read(images, p):
        r, g, b = _rgb(_picture(images, p).convert("RGB").filter(ImageFilter.GaussianBlur(2)))
        return np.where(.3 * r + .59 * g + .11 * b > limit, 99, GLOSS_BLACK)
    return read


def amber_glow(images, p):
    """lamp_glow for a sheet that also carries an orange indicator lens."""
    codes = lamp_glow(images, p)
    r, g, b = _rgb(_picture(images, p).convert("RGB").filter(ImageFilter.GaussianBlur(3)))
    codes[(r > .4) & (g > r * .25) & (g < r * .75) & (b < r * .6)] = AMBER
    return codes


def red_bands(images, p):
    """lamp_glow for a sheet whose red light bands are drawn dark."""
    codes = lamp_glow(images, p)
    r, g, b = _rgb(_picture(images, p).convert("RGB").filter(ImageFilter.GaussianBlur(2)))
    codes[(r > .15) & (r > 2 * g) & (r > 2 * b)] = TAIL
    return codes


def flipped(read):
    """The same cut for a picture stored upside down."""
    return lambda images, p: read(images, p)[::-1]


PLATE = tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=CREAM, high=.6, blur=1)
BADGE = tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, clear=98)


def commander_lamps(images, p):
    """The top of the Grand Commander's lamp sheet is its number plate."""
    codes = tones(dark=GLOSS_BLACK, grey=99, light=99, cream=99, red=TAIL, yellow=AMBER, mid=.25)(images, p)
    h = len(codes)
    codes[:int(.34 * h)] = PLATE(images, p)[:int(.34 * h)]
    return codes


def f1_names(m):
    """The F1's materials, named the way `studio` expects them."""
    return m if m.startswith(("Glass", "Man")) and m != "GlassMtl" else "0" + {"GlassMtl": "Window", "OEMPaint": "Paint"}.get(m, m) + "_"


def s720_names(m):
    for old, new in (("SPaint_", "0Paint_"), ("SColoured_", "0Coloured_"), ("SInterior_", "0InteriorA_"), ("SLight_", "0LightA_"), ("SEngine_", "0EngineA_"),
                     ("SCarbon", "0Carbon"), ("SGrille", "0Grille"), ("SBadge_", "BadgeA_"), ("SWindow_", "0Window_")):
        if m.startswith(old):
            return m.replace(old, new)
    return m


def studio(wheel, tyre, windows=lambda P: P[:, 1] < 0, cut=(), rules=(), retag=(), **more):
    """Settings shared by the cars whose materials are named Paint, Carbon, LightA and so
    on. `tyre` is the radius of the tyre on the square wheel sheet, `windows` finds the
    window glass that only covers a lamp."""
    return dict({
        "front": "+z", "rim": 0.76, "budget": (330000, 34000),
        "cut": [*cut,
                (r"\dLightA_", lamp_glow, 5e-5),
                (r"Badge[AB]_", BADGE, 1.5e-5),
                (r"ManufacturerPlate", PLATE, 3e-6, None, 1.2e-4),
                (r"\dGrille", tones(dark=MATTE_BLACK, grey=TRIM_BLACK, light=TRIM_GREY, mid=.1, high=.4, clear=98), 5e-5),
                (wheel, wheel_sheet(tyre, RED_LENS, True), 5e-5)],
        "retag": [(r"\d(Coloured|Interior[AB]|EngineA|SeatBelt|Textured\w+)_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"\dWindow_", windows, DROP), *retag],
        "rules": [*rules,
                  (wheel, "wheel"),
                  (r"CalliperBadge", None),
                  (r"Calliper|Caliper", CALIPER),
                  (r"\dPaint_", PAINT),
                  (r"\dCarbon", INTERIOR),
                  (r"\dWindow", GLASS),
                  (r"\dLightA_", "lamp"),
                  (r"\dInterior[AB]_|Tilling", "trim"),
                  (r"SeatBelt", TRIM_BLACK),
                  (r"\d(Coloured|EngineA|Textured\w+)_", "auto"),
                  (r"Badge", CHROME),
                  (r"ManufacturerPlate", CREAM),
                  (r".", MATTE_BLACK)],
    }, **more)


DROP = -9

# Per-car settings. "rules" are tried in order against "material|node name";
# the first match decides. Special values:
#   "lamp"  front half -> headlamp, rear half -> tail lamp
#   "wheel" part of a road wheel, split into tyre and rim by radius
#   "auto"  decide from the sampled texture colour and metalness
#   "trim"  cabin parts: black, charcoal, grey or tan trim, brushed metal and
#           coloured accents, from the sampled texture colour
#   None    drop the triangles
CARS = {
    "ram-trx": {
        "src": "ram/FINAL_MODEL_L.fbx",
        "front": "+z", "wheelbase": 3.685, "rim": 0.58, "budget": (400000, 34000),
        "cut": [(r"_2021BadgeA", trx_badges, .0016), (r"_2021Grille2A", dark_mesh(22), .003), (r"_2021Grille1A", dark_mesh(60), .004)],
        "retag": [(r"InteriorA_Material", lambda P: (P[:, 1] > 1.84) & (np.abs(P[:, 0]) < 0.8) & (P[:, 2] > -1.25) & (P[:, 2] < 0.95), TRIM_GREY),
                  # clear covers over the lamps, so that what is inside shows
                  (r"Window_Material", lambda P: (P[:, 1] < 1.45) & ((P[:, 2] < -2.3) | (P[:, 2] > 2.6)), CLEAR_GLASS),
                  # headlamp: black housing, two projectors in chrome frames
                  (r"LightA", lambda P: (P[:, 2] < -2.3) & (P[:, 1] > .95), GLOSS_BLACK, (HEADLAMP,)),
                  (r"LightA", lambda P: (P[:, 1] > 1.09) & (P[:, 1] < 1.170) & (((np.abs(P[:, 0]) > .630) & (np.abs(P[:, 0]) < .760) & (P[:, 2] < -2.61)) | ((np.abs(P[:, 0]) > .778) & (np.abs(P[:, 0]) < .910) & (P[:, 2] < -2.51) & (P[:, 2] > -2.60))), CHROME),
                  (r"LightA", lambda P: (P[:, 1] > 1.106) & (P[:, 1] < 1.160) & (((np.abs(P[:, 0]) > .651) & (np.abs(P[:, 0]) < .742) & (P[:, 2] < -2.665)) | ((np.abs(P[:, 0]) > .794) & (np.abs(P[:, 0]) < .894) & (P[:, 2] < -2.535) & (P[:, 2] > -2.59))), HEADLAMP),
                  (r"LightA", lambda P: (np.abs(P[:, 0]) > .919) & (P[:, 2] < -2.36) & (P[:, 2] > -2.55) & (P[:, 1] > 1.10), AMBER),
                  # tail lamp: tools/finish-trx.py puts its lights over this dark back
                  (r"LightA", lambda P: (P[:, 2] > 2.6) & (P[:, 1] < 1.45), HOLLOW, (TAIL,))],
        "rules": [
            (r"Wheel", "wheel"),
            (r"Calliper", CALIPER),
            (r"Paint_Material", PAINT),
            (r"WindowInside|Window_Material", GLASS),
            (r"RED_GLASS", SMOKED),
            (r"ORANGE_GLASS", AMBER),
            (r"LightA_Material", "lamp"),
            (r"InteriorTilling", TRIM_GREY),
            (r"SeatBelt", TRIM_BLACK),
            (r"Interior", INTERIOR),
            (r"Engine", MATTE_BLACK),
            (r"Badge|ManufacturerPlate", CHROME),
            (r"Carbon", GLOSS_BLACK),
            (r"Grille[1-9]", GLOSS_BLACK),
            (r"Coloured|Base|Textured", MATTE_BLACK),
        ],
    },
    "raptor-r": {
        "src": "ford/2024_ford_f-150_raptor_r.glb",
        "front": "+z", "wheelbase": 3.693, "rim": 0.57, "budget": (330000, 32000),
        "cut": [(r"^Light\|", raptor_lamps, .0016), (r"^Logo(_D)?\|", raptor_marks, .0016), (r"^RaptorGrille_F\|", dark_mesh(40), .004)],
        # bumpers, arches, steps, grille and bed are black plastic, not bare metal
        "retag": [
            (r"^(?!Light)", lambda P: np.ones(len(P), bool), MATTE_BLACK, (METAL,)),
            (r"^Logo", lambda P: P[:, 1] < .8, MATTE_BLACK, (CHROME,)),
            (r"^(?!Light|Logo)", lambda P: (P[:, 1] < .65) | (P[:, 2] < -1.3), MATTE_BLACK, (CHROME,)),
            (r"^Light\|", lambda P: (P[:, 2] > 1) & (P[:, 0].__abs__() > 1.0), RED_LENS, (CREAM,)),
            (r"^Light\|", lambda P: P[:, 2] > 1, HEADLAMP, (CREAM,)),
            (r"^Light\|", raptor_lens(False), CHROME, (GLOSS_BLACK, METAL)),
            (r"^Light\|", raptor_lens(True), HEADLAMP, (GLOSS_BLACK, METAL, CHROME)),
            # clear covers over the front lamps and smoked red ones over the tail lamps
            (r"^Light_glass", lambda P: P[:, 2] < -1.9, CLEAR_GLASS, (GLASS,)),
            (r"^Light_glass", lambda P: P[:, 2] > 1.9, SMOKED, (GLASS,)),
        ],
        "rules": [
            (r"^tire\|", TYRE),
            (r"^Rim_T\||^material\|", RIM),
            (r"^Breaks\|", DISC),
            (r"^RaptorPaaint\|", PAINT),
            (r"^Window\||^Light_glass\|", GLASS),
            (r"^Light\|", "lamp"),
            (r"^Raptordummy_material", AMBER),
            (r"^Leather_Int\|", INTERIOR),
            (r"^INT_Plastic\|", TRIM_BLACK),
            (r"^RaptorINT_cloth\|", TRIM_GREY),
            (r"^Caarbon\|", GLOSS_BLACK),
            (r"^(Int_T|costuras|Metal_Int|Cabin_C|Dashb)\|", "trim"),
            (r"^mirror\|", CHROME),
            (r"^Exhaust\|", METAL),
            (r"^(RaptorENG|RaptorMETAL_ENG|Raptorcaalb)", MATTE_BLACK),
            (r"^(Logo|Logo_D)\|", "auto"),
            (r"^(RaptorGrille_F|Raptorgrid_a|Raptorgrid_B|RaptorMAT|Suspension)\|", "auto"),
            (r".", "auto"),
        ],
    },
    "aventador-svj": {
        "src": "svj/source/blancx415cc4545c svj.glb",
        "front": "-z", "wheelbase": 2.70, "rim": 0.80, "budget": (170000, 16000),
        # source-space hubs (z, y, radius): any part wholly inside one, off the centre line, is wheel
        "wheel_hubs": [(-1.24, -0.315, 0.40), (1.775, -0.26, 0.42)],
        # the forged spokes share materials with body panels: split them per triangle
        "rim_tris": [(-1.24, -0.315, 0.315), (1.775, -0.26, 0.325)],
        # the twin-turbo kit is dark in the source: keep its grey metal from
        # reading as bright alloy, and its red fittings from lighting as lamps
        "retag": [
            (r"upsvj", lambda P: np.ones(len(P), bool), TRIM_GREY, (METAL,)),
            (r"upsvj", lambda P: np.ones(len(P), bool), RED_LENS, (TAIL, BRAKE, HEADLAMP)),
        ],
        "zones": [
            # Y-shaped LED daytime lights and projectors inside each headlamp
            {"c": (0.62, 0.56, -1.93), "r": 0.2, "mirror": True,
             "mat": r"^(emc180_DASHBOARD\.003_0_(2|3|4)|tire_pirelli_pzerocorsa_d\.003_(9_18|27))\|", "tag": HEADLAMP},
        ],
        # the open-bay rear has no lamps of its own: a Y-shaped LED on each corner
        "rear_strips": [{"line": [(0.62, 0.79), (0.78, 0.79), (0.9, 0.85)], "w": 0.026},
                        {"line": [(0.78, 0.79), (0.9, 0.73)], "w": 0.026}],
        # the source has no engine cover: drop the bolt-on twin-turbo kit and close
        # the bay with a louvred deck, a slatted grille and centre exhausts
        "rear_deck": {
            "z": (0.62, 2.16), "louvre_from": 0.98,
            "edge": [(0.6, 1.08), (0.8, 1.07), (1.0, 1.06), (1.2, 1.03), (1.4, 1.0), (1.6, 0.97),
                     (1.8, 0.9), (1.9, 0.87), (2.0, 0.86), (2.1, 0.82), (2.16, 0.8)],
            "width": [(0.6, 0.64), (1.8, 0.64), (2.0, 0.76), (2.16, 0.8)],
            "tail_z": 2.17, "tail_half": 0.8, "tail_bottom": 0.5,
            "exhausts": [(0.1, 0.70, 0.048, 2.1, 2.235)],
        },
        "rules": [
            (r"/Plane\|", None),
            (r"upsvj", None),
            (r"/Object_(302|306|314|318)\|", DISC),
            (r"/Object_(304|310|316|320)\|", CALIPER),
            (r"^(Material\.010|Material\.001|Material\.011|tire_pirelli_pzerocorsa_d\.003_9_31)\|", PAINT),
            (r"^Material\.(131|012|016)\|", GLOSS_BLACK),
            (r"^Material\.(017|250)\|", RED_LENS),
            (r"^Material\.223\|", TRIM_GREY),
            (r"^tire_pirelli_pzerocorsa_d\.003_65_[012]\|", INTERIOR),
            (r".", "auto"),
        ],
    },
    "wrangler": {
        "src": "jeep/source/FIANL_MODEL.fbx",
        "front": "+z", "wheelbase": 2.946, "rim": 0.62,
        "rules": [
            (r"caliper", CALIPER),
            (r"Wheel(FL|FR|BL|BR)", "wheel"),
            (r"^CarPaaint\|", PAINT),
            (r"^C2\|", GLOSS_BLACK),
            (r"^(CP|extra|Under)\|", MATTE_BLACK),
            (r"^interior\|", TRIM_BLACK),
            (r"^glass\|", GLASS),
            (r"lights_brakes", BRAKE),
            (r"position_back", TAIL),
            (r"lights_reverse", HEADLAMP),
            (r"^glows\|", "lamp"),
            (r"^plate\|", CREAM),
            (r"^trans_Badges\|", CHROME),
            (r".", MATTE_BLACK),
        ],
    },
    "ferrari-599xx": {
        "src": "ferrari/2011_ferrari_599xx_evolution.glb",
        "front": "+z", "wheelbase": 2.75, "rim": 0.715, "budget": (330000, 30000),
        # the source is a hundredth of life size, so are these edges
        "cut": [(r"BadgeA", ferrari_badges, 2e-5), (r"TexturedA", ferrari_banner, 2e-5),
                (r"Grille[12]A", ferrari_mesh, 4.5e-5, lambda c: c[:, 2] > .018), (r"_Wheel1A_3D", ferrari_wheel, 3e-5)],
        # clear covers over the lamps and the second skin of the windows
        "retag": [(r"Window_Material", lambda P: (P[:, 2] < -1.2) | (P[:, 1] < .72), DROP),
                  (r"WindowInside", lambda P: P[:, 2] < 9, DROP),
                  # tail lamp rings round the boot's two vents; the odd lamp out beside the left diffuser lamp stays dark
                  (r"Coloured_Material", lambda P: (P[:, 2] > 1.9) & (np.abs(np.hypot(np.abs(P[:, 0]) - .683, P[:, 1] - .800) - .070) < .0125), TAIL),
                  (r"LightA_Material", lambda P: (P[:, 2] > 1.9) & (np.abs(P[:, 0]) < .53), GLOSS_BLACK)],
        "rules": [
            (r"_Wheel1A_3D", "wheel"),
            (r"Calliper", CALIPER),
            (r"Paint_Material", PAINT),
            (r"Window_Material", GLASS),
            (r"InteriorA_Material", "trim"),
            (r"SeatBelt", TRIM_GREY),
            (r"LightEmissiveA", None),
            (r"LightA_Material", "lamp"),
            (r"BadgeA", GLOSS_BLACK),
            (r"SpecularTint", METAL),
            (r"Carbon2", INTERIOR),
            (r".", MATTE_BLACK),
        ],
    },
    "koenigsegg-jesko": {
        "src": "koenigsegg_jesko_spear.glb",
        "front": "+z", "wheelbase": 2.70, "rim": 0.74, "budget": (330000, 34000), "off_centre": True,
        # the spokes, nuts and brakes are part of the body meshes
        "rim_tris": [(-3.894, 1.05, 0.9), (4.196, 1.106, 0.95)],
        "wheel_parts": r"^BRAKE_DISC|/Object_41\|",
        # lamp covers go, the door mirrors shine
        "retag": [(r"/Object_65\|", lambda P: np.abs(P[:, 0]) < .93, DROP),
                  (r"/Object_65\|", lambda P: np.abs(P[:, 0]) >= .93, CHROME)],
        "rules": [
            (r"/Object_(35|53|55|85)\|", None),          # doubled badge, blank plates, ground
            (r"^tire", TYRE),
            (r"^BRAKE_DISC", DISC),
            (r"^body|^Golden_Carbon", PAINT),
            (r"^Realistic_Carbon|^white|/Object_(29|31)\|", INTERIOR),
            (r"^HeadLight_Glass|/Object_49\|", TAIL),
            (r"^Lamp", HEADLAMP),
            (r"^Window", GLASS),
            (r"/Object_33\||^Procedural_Brushed|^Old_Green|^silver\|", CHROME),
            (r"^silver_d", METAL),
            (r"/Object_61\|", TRIM_BLACK),
            (r"^black_shiny", GLOSS_BLACK),
            (r".", MATTE_BLACK),
        ],
    },
    "viper-acr": {
        "src": "2016_dodge_viper_acr.glb",
        "front": "+z", "wheelbase": 2.51, "rim": 0.76, "budget": (330000, 30000),
        "cut": [(r"Default1\|(?!.*wheel)", tones(), 7e-5)],
        # the lamp rings and projectors light up; the middle of a tail lamp is red glass
        "retag": [(r"Default1", lambda P: (P[:, 2] < -1.35) & (np.abs(P[:, 0]) > .42) & (P[:, 1] > .5), HEADLAMP, (CREAM,)),
                  (r"Default1", lambda P: (P[:, 2] > 1.75) & (np.abs(P[:, 0]) > .3), RED_LENS, (CREAM,))],
        "wheel_parts": r"wheel(FR|FL|BR|BL)_details",
        "rules": [
            (r"wheel(FR|FL|BR|BL)_details", DISC),
            (r"^Calipers", CALIPER),
            (r"^tire", TYRE),
            (r"^rims", RIM),
            (r"^CarPaint_AO", PAINT),
            (r"^CarPaint_Black", GLOSS_BLACK),
            (r"^Car_Paint_Red|^red_stripe", RED_LENS),
            (r"^carbon", INTERIOR),
            (r"^glass_light", None),
            (r"^glass", GLASS),
            (r"thirdlight", BRAKE),
            (r"^emiss", TAIL),
            (r"^interior", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "corvette-c8": {
        "src": "2020_chevrolet_corvette_c8_stingray_convertible.glb",
        "front": "+z", "wheelbase": 2.723, "rim": 0.735, "budget": (330000, 30000), "off_centre": True,
        # the source is about 2.4 times too small
        "cut": [(r"Lights\|", lamp_glow, 1.6e-3), (r"BadgeA\|", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME), 6e-4),
                (r"Wheel2A\|", wheel_sheet(.39), 1.6e-3),
                (r"Grille[1389]A\|", tones(mid=.09, high=.3, light=TRIM_GREY), 1.6e-3)],
        "retag": [(r"GlassMtl", lambda P: (P[:, 2] < -1.15) | (P[:, 2] > 1.45), DROP),
                  (r"GlassMtl", lambda P: (np.abs(P[:, 0]) > .86) & (P[:, 1] > .8) & (np.abs(P[:, 2]) < .9), CHROME)],
        "rules": [
            (r"Wheel2A\d?\|", "wheel"),
            (r"GlassAmber", TAIL),
            (r"GlassMtl", GLASS),
            (r"Mesh41", MATTE_BLACK),
            (r"CaliperColor", CALIPER),
            (r"_Paint\|", PAINT),
            (r"Lights\|", "lamp"),
            (r"interior\||TELA|InteriorTilling|Default_Material", "trim"),
            (r"Carbon1", INTERIOR),
            (r"rojo|color1_2", RED_LENS),
            (r"engine", "auto"),
            (r"Coloured|TexturedA", GLOSS_BLACK),
            (r"BadgeA", GLOSS_BLACK),
            (r".", MATTE_BLACK),
        ],
    },
    "ferrari-f40-lm": {
        "src": "1989_ferrari_f40_lm.glb",
        "front": "+z", "wheelbase": 2.45, "rim": 0.72, "budget": (330000, 30000),
        "cut": [(r"^material\|", tones(red=PAINT, dark=GLOSS_BLACK, grey=MATTE_BLACK), 5e-5),
                (r"^badges\|", f40_badges, 4.5e-5),
                (r"^lights\|", tones(red=TAIL, grey=99, light=99, cream=99, warm=.28), 5e-5),
                (r"^misc\|", tones(red=CALIPER), 6e-5),
                (r"^wheel\|", tones(grey=METAL, light=METAL, cream=METAL), 6e-5)],
        "wheel_parts": r"^(rotor|wheel)\|",
        # engine pipes that would poke through the louvred rear window
        "retag": [(r"^misc\|", lambda P: (P[:, 2] > .3) & (P[:, 2] < 1.75) & (P[:, 1] > .72) & (np.abs(P[:, 0]) < .62), MATTE_BLACK, (METAL, CREAM, TRIM_GREY))],
        "rules": [
            (r"BONNETCAM|INTERIOR_mm_cab|HEADLIGHT_LENS", None),
            (r"^tire", TYRE),
            (r"^rotor", DISC),
            (r"^wheel", METAL),
            (r"CALIPER", CALIPER),
            (r"^material\|", PAINT),
            (r"BRAKES_", BRAKE),
            (r"^lights", "lamp"),
            (r"^glass\|", GLASS),
            (r"^glass_surr", GLOSS_BLACK),
            (r"MIRROR_GLASS", CHROME),
            (r"^carbon", INTERIOR),
            (r"^(int1|mat0\d|material_19)", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "lamborghini-veneno": {
        "src": "2014_lamborghini_veneno_roadster.glb",
        "front": "+z", "wheelbase": 2.70, "rim": 0.735, "budget": (330000, 34000),
        "cut": [(r"LightA_", lamp_glow, 5e-5),
                (r"_2014BadgeA_", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=CHROME, clear=98), 2.5e-5),
                (r"ManufacturerPlate", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, high=.66, blur=1), 1e-5),
                (r"Grille[1345]A_", tones(mid=.07, high=.3), 5e-5),
                (r"_Wheel1A_3D_3DWheel1", wheel_sheet(.39, RED_LENS), 5e-5)],
        "wheel_parts": r"/3DWheel ",
        # the red edges of the aero parts are paint, not lamps
        "retag": [(r"_2014Coloured_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"_2014InteriorA_", lambda P: P[:, 1] > -9, TRIM_BLACK, (TRIM_GREY,)),
                  (r"_2014Window_", lambda P: (P[:, 2] < -1.25) | (P[:, 2] > 1.45), DROP)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", "wheel"),
            (r"CalliperBadge", None),
            (r"Calliper", CALIPER),
            (r"_2014Paint_", PAINT),
            (r"_2014Carbon1_", INTERIOR),
            (r"_2014Window_", GLASS),
            (r"^red_glass", None),
            (r"_2014LightA_", "lamp"),
            (r"_2014InteriorA_", "trim"),
            (r"_2014Coloured_", "auto"),
            (r"ManufacturerPlate", CREAM),
            (r"^tablero", GLOSS_BLACK),
            (r".", MATTE_BLACK),
        ],
    },
    "bugatti-bolide": {
        "src": "2020_bugatti_bolide_concept.glb",
        "front": "+z", "wheelbase": 2.75, "rim": 0.72, "budget": (330000, 34000),
        "cut": [(r"LightA_", tones(red=TAIL, dark=GLOSS_BLACK, grey=99, light=99, cream=99), 5e-5),
                (r"_2024BadgeA_", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, blue=BLUE), 2.5e-5),
                (r"Grille[12]A_", tones(mid=.12, high=.3, light=TRIM_GREY), 5e-5),
                (r"_Wheel1A_3D_3DWheel1", wheel_sheet(.39, RED_LENS, True), 5e-5)],
        # red lines on the aero parts are paint, not lamps; lamp covers go
        "retag": [(r"_2024(Coloured|InteriorA)_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"_2024Window_", lambda P: P[:, 2] < -1.45, DROP)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", "wheel"),
            (r"Calliper", CALIPER),
            (r"_2024Paint_", PAINT),
            (r"_2024Carbon1M", INTERIOR),
            (r"_2024Window_", GLASS),
            (r"_2024LightA_", "lamp"),
            (r"_2024InteriorA_", "trim"),
            (r"_2024Coloured_", "auto"),
            (r".", MATTE_BLACK),
        ],
    },
    "pagani-zonda-revolucion": {
        "src": "2013_pagani_zonda_revolucion.glb",
        "front": "+z", "wheelbase": 2.785, "rim": 0.72, "budget": (330000, 34000),
        "cut": [(r"_2013LightA_", zonda_lamps, 5e-5),
                (r"_2013BadgeA_", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, clear=98), 2.5e-5),
                (r"_2013TexturedA_", tones(dark=GLOSS_BLACK, grey=CREAM, light=CREAM), 4e-5),
                (r"_2013Grille[1]A_", tones(mid=.07, high=.3, clear=98), 5e-5),
                (r"_Wheel1A_3D_3DWheel1", wheel_sheet(.39, RED_LENS, True), 5e-5)],
        "retag": [(r"_2013(Coloured|InteriorA)_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"_2013LightA_", lambda P: P[:, 2] > 1.5, RED_LENS, (METAL,)),
                  (r"ZondaG_Light", lambda P: P[:, 2] < 1.5, DROP),
                  (r"_2013Window_Material1\|", lambda P: (P[:, 2] < -1.45) | (P[:, 2] > 1.9), DROP)],
        "lite_rules": [(r"ZondaG_Light", None), (r"Zondared_glass", TAIL)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", "wheel"),
            (r"CalliperBadge|Zondared_glass", None),   # the red cover would hide the round lamps
            (r"ZondaG_Light", TAIL),
            (r"Calliper|Zondaphong4", CALIPER),
            (r"_2013Paint_", PAINT),
            (r"_2013Carbon1M_", INTERIOR),
            (r"_2013Window_", GLASS),
            (r"_2013LightA_", "lamp"),
            (r"Zondared_Interior", RED_LENS),
            (r"_2013InteriorA_", "trim"),
            (r"_2013Coloured_", "auto"),
            (r"Grille3A", MATTE_BLACK),
            (r".", MATTE_BLACK),
        ],
    },
    "ford-gt-heritage": {
        "src": "2019_ford_gt_heritage_edition.glb",
        "front": "+z", "wheelbase": 2.71, "rim": 0.75, "budget": (330000, 34000),
        "cut": [(r"_2017LightA_", lamp_glow, 5e-5),
                (r"_2017BadgeA_", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, blue=BLUE, clear=98), 2.5e-5),
                (r"ManufacturerPlate", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=CREAM, high=.6, blur=1), 1e-5),
                (r"Grille[12][AB]_", tones(mid=.09, high=.3), 5e-5),
                (r"_Wheel1A_3D_3DWheel2", wheel_sheet(.39, RED_LENS, True), 5e-5)],
        "retag": [(r"_2017(Coloured|InteriorB)_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"_2017Window_", lambda P: (P[:, 2] < -1.3) | (P[:, 2] > 1.95), DROP)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel2", "wheel"),
            (r"Calliper|SeatBelt", CALIPER),           # the source calls its orange callipers a seat belt
            (r"_2017Paint_", PAINT),
            (r"^ORANGE_PAINT", ORANGE),
            (r"_2017Carbon1_", INTERIOR),
            (r"_2017Window_", GLASS),
            (r"^RED_GLASS", TAIL),
            (r"^OREANGE_GLASS", AMBER),
            (r"_2017LightA_", "lamp"),
            (r"InteriorTilling", TRIM_BLACK),
            (r"_2017InteriorB_", "trim"),
            (r"_2017(Coloured|EngineA)_", "auto"),
            (r"ManufacturerPlate", CREAM),
            (r".", MATTE_BLACK),
        ],
    },
    "aston-db5": {
        "src": "1964_aston_martin_db5_vantage.glb",
        "front": "+z", "wheelbase": 2.489, "rim": 0.70, "budget": (330000, 60000), "lite_wheel": (900, 2200),
        "cut": [(r"DB5MI_Light1", db5_lamps, 3e-5),
                (r"DB5MI_Logo1", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, clear=98), 1.5e-5)],
        "wheel_parts": r"_(Wheel_[FB]L|Disc_Scale_[FB]R)\d*_",
        "hide": r"Engine",
        # The small domes under the headlights are the side lamps and indicators.
        "retag": [(r"DB5MI_Light1", lambda P: (P[:, 2] < -2.1) & (np.hypot(abs(P[:, 0]) - .66, P[:, 1] - .53) < .044), HEADLAMP, (CHROME,))],
        "rules": [
            (r"Classic_Tyre", TYRE),
            (r"ChangeA_Rim", CHROME),
            (r"_(Wheel_[FB]L|Disc_Scale_[FB]R)\d*_.*Change_Brake", DISC),
            (r"Change_Brake", CALIPER),
            (r"1330010001_004", PAINT),
            (r"^glass_L", None),
            (r"DB5MI_Glass1", GLASS),
            (r"DB5MI_Light1", "lamp"),
            (r"DB5MI_Mirror", CHROME),
            (r"Cabin_Leather|Cabin_Carpet|Cabin_Belt", TRIM_BLACK),
            (r"Cabin|Dashboard", "trim"),
            (r".", "auto"),
        ],
    },
    "aston-valkyrie-spider": {
        "src": "2022_aston_martin_valkyrie_spider.glb",
        "front": "+z", "wheelbase": 2.768, "rim": 0.74, "budget": (330000, 34000),
        "cut": [(r"_2022LightA_", lamp_glow, 5e-5),
                (r"_2022BadgeA_", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, clear=98), 1.5e-5),
                (r"ManufacturerPlate", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=CREAM, high=.66, blur=1), 1e-5),
                (r"_Wheel1A_3D_3DWheel1", wheel_sheet(.39, RED_LENS, True), 5e-5)],
        "retag": [(r"_2022(Coloured|InteriorA|EngineA)_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"_2022Window_", lambda P: (P[:, 2] < -1.35) | (P[:, 2] > 1.9), DROP)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", "wheel"),
            (r"CalliperBadge", None),
            (r"Calliper", CALIPER),
            (r"_2022Paint_", PAINT),
            (r"_2022(Carbon1|TexturedA|Textured2A)_", INTERIOR),
            (r"_2022Window_", GLASS),
            (r"^red_glass", TAIL),
            (r"_2022LightA_", "lamp"),
            (r"InteriorTilling", TRIM_BLACK),
            (r"_2022InteriorA_", "trim"),
            (r"_2022(Coloured|EngineA)_", "auto"),
            (r"ManufacturerPlate", CREAM),
            (r".", MATTE_BLACK),
        ],
    },
    "aston-valhalla": {
        "src": "2026_aston_martin_valhalla.glb",
        "front": "+z", "wheelbase": 2.76, "rim": 0.76, "budget": (330000, 34000),
        "cut": [(r"AMAT_Light1", lamp_glow, 5e-5),
                (r"Details_EXT1", tones(dark=GLOSS_BLACK, grey=TRIM_GREY, light=CHROME), 2.5e-5),
                (r"Details_(Grid|Add_05)|AMAT_Alpha", tones(dark=MATTE_BLACK, mid=.13), 4e-5),
                (r"_Wheel1A_3D_3DWheel1", wheel_sheet(.39, RED_LENS, True), 5e-5)],
        "wheel_parts": r"AMAT_(Hub|Disk)",
        "retag": [(r"Details_(MAT1|INT1)", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"AMAT_Glass", lambda P: (P[:, 2] < -1.35) | (P[:, 2] > 1.95), DROP),
                  (r"AMAT_Glass", lambda P: (np.abs(P[:, 0]) > .88) & (P[:, 1] > .8) & (np.abs(P[:, 2]) < .95), CHROME)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", TYRE),
            (r"AMAT_Hub", METAL),
            (r"AMAT_Disk", DISC),
            (r"AMAT_Tire_Brake", CALIPER),
            (r"Valhalla_032", PAINT),
            (r"Valhalla_Carbon", INTERIOR),
            (r"AMAT_Glass", GLASS),
            (r"AMAT_Light1", "lamp"),
            (r"^ALight_Trans|^Aglass_color", TAIL),
            (r"Details_INT1", "trim"),
            (r"Details_MAT1|Details_EXT1", "auto"),
            (r"Car_Paint3", GLOSS_BLACK),
            (r".", MATTE_BLACK),
        ],
    },
    "hennessey-venom-f5": {
        "src": "2023_hennessey_venom_f5_revolution_coupe.glb",
        "front": "+z", "wheelbase": 2.8, "rim": 0.74, "budget": (330000, 38000),
        "cut": [(r"_2023Paint_", tones(dark=99, grey=99, light=99, cream=99, blue=BLUE, clear=99), 5e-5),
                (r"_2023LightA_", lamp_glow, 5e-5),
                (r"_2023BadgeA_|^UV2", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, clear=98), 2.5e-5),
                (r"_2023Textured", tones(dark=GLOSS_BLACK, grey=CREAM, light=CREAM, blue=BLUE), 2.5e-5),
                (r"ManufacturerPlate", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=CREAM, high=.6, blur=1), 1e-5),
                (r"_2023Grille", tones(dark=MATTE_BLACK, grey=TRIM_GREY, light=TRIM_GREY, clear=98, mid=.12, high=.4), 5e-5),
                (r"_Wheel1A_3D_3DWheel1", wheel_sheet(.39, RED_LENS, True), 5e-5)],
        "retag": [(r"_2023(Coloured|InteriorA)_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"_2023Window_", lambda P: (P[:, 2] < -1.4) | (P[:, 2] > 1.9), DROP)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", "wheel"),
            (r"CalliperBadge|^glass_light", None),
            (r"Calliper|Caliper", CALIPER),
            (r"_2023Paint_", PAINT),
            (r"^UV2", CHROME),
            (r"_2023Carbon1", INTERIOR),
            (r"_2023Window_", GLASS),
            (r"^red_glass", TAIL),
            (r"_2023LightA_", "lamp"),
            (r"^INT_Color1", RED_LENS),
            (r"^Int_Color_2", TRIM_BLACK),
            (r"_2023InteriorA_", "trim"),
            (r"_2023Coloured_", "auto"),
            (r"ManufacturerPlate|_2023Textured", CREAM),
            (r".", MATTE_BLACK),
        ],
    },
    "hennessey-exorcist": {
        "src": "2018_hennessey_the_exorcist_camaro_zl1.glb", "rim_tag": GLOSS_BLACK,
        "front": "+z", "wheelbase": 2.812, "rim": 0.74, "budget": (330000, 34000), "hide": r"Engine",
        "cut": [(r"_2017Paint_", tones(dark=99, grey=99, light=99, cream=99, clear=99), 1.5e-5),
                (r"_2017LightA_", exorcist_lamps, 4e-5),
                (r"_2017BadgeB_", tones(dark=CHROME, grey=CHROME, light=CHROME, blue=BLUE, clear=98, blur=1), 6e-6),
                (r"ManufacturerPlate", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=CREAM, high=.6, blur=1), 3e-6, None, 1.2e-4),
                (r"_2017Grille[1-46]A", tones(dark=MATTE_BLACK, grey=TRIM_GREY, light=TRIM_GREY, mid=.11, high=.3), 4e-5),
                (r"_Wheel1A_3D_3DWheel1", wheel_sheet(.37, RED_LENS, True), 5e-5)],
        "retag": [(r"^phong1", lambda P: (np.abs(P[:, 0]) > .25) & (P[:, 1] > .8), DROP),  # a solid red lid over the light bars
                  (r"_2017LightA_", lambda P: P[:, 2] < 0, HEADLAMP, (97,)),
                  (r"_2017LightA_", lambda P: P[:, 2] >= 0, RED_LENS, (97,)),
                  (r"_2017(Coloured|InteriorA|EngineB)_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"_2017Window_", lambda P: (P[:, 2] < -1.45) | (P[:, 2] > 1.95), DROP)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", "wheel"),
            (r"Calliper", CALIPER),
            (r"_2017Paint_", PAINT),
            (r"_2017Carbon1_", INTERIOR),
            (r"_2017Window_", GLASS),
            (r"^phong1", TAIL),
            (r"^ORANGE_GLASS", AMBER),
            (r"_2017LightA_", "lamp"),
            (r"InteriorTilling", TRIM_BLACK),
            (r"_2017InteriorA_", "trim"),
            (r"_2017(Coloured|EngineB)_", "auto"),
            (r"ManufacturerPlate", CREAM),
            (r".", MATTE_BLACK),
        ],
    },
    "mustang-gt": {
        "src": "2018_ford_mustang_gt.glb", "rim_tag": GLOSS_BLACK,
        "front": "+z", "wheelbase": 2.72, "rim": 0.76, "budget": (330000, 34000), "hide": r"Engine",
        "wheel_parts": r"^(material|RIM_B)\|",
        "cut": [(r"_2018LightA_", lamp_glow, 5e-5),
                (r"^RIM_B", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=CHROME), 1.5e-5),
                (r"_2018BadgeA_", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, clear=98), 1.5e-5),
                (r"ManufacturerPlate", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=CREAM, high=.6, blur=1), 1e-5),
                (r"_2018Grille[1289]A", tones(dark=MATTE_BLACK, grey=TRIM_BLACK, light=TRIM_GREY, mid=.07, high=.4), 4e-5),
                (r"_Wheel1A_3D_3DWheel2", wheel_sheet(.385, RED_LENS, True), 5e-5)],
        "retag": [(r"_2018(Coloured|InteriorA|EngineA|SeatBelt)_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"_2018Window_", lambda P: (P[:, 2] < -1.45) | (P[:, 2] > 1.95), DROP),
                  # Low red strips are reflectors, the clear lamp in the diffuser is for reversing.
                  (r"^RED_GLASS", lambda P: P[:, 1] < .5, RED_LENS),
                  (r"_2018LightA_", lambda P: (P[:, 1] < .45) & (P[:, 2] > 1.7), GLOSS_BLACK),
                  (r"_2018LightA_", lambda P: (P[:, 1] < .38) & (P[:, 2] > 2.2), HEADLAMP),
                  (r"_2018LightA_", lambda P: (P[:, 1] > .6) & (P[:, 1] < .7) & (P[:, 2] > 2.2), CREAM),
                  (r"_2018LightA_", lambda P: (P[:, 1] > 1.2) & (P[:, 2] > .8), BRAKE)],
        "framed": [{"mat": r"^RED_GLASS", "test": lambda P: P[:, 1] > .6, "view": (.38, .12, .92),
                    "bar": .013, "line": .0035, "flutes": .009}],
        "rules": [
            (r"_Wheel1A_3D_3DWheel2", "wheel"),
            (r"^(material|RIM_B)\|", GLOSS_BLACK),
            (r"Calliper", CALIPER),
            (r"_2018PaintTNR_", PAINT),
            (r"_2018Window_", GLASS),
            (r"^RED_GLASS", TAIL),
            (r"_2018LightA_", "lamp"),
            (r"InteriorTilling|SeatBelt|TexturedA", TRIM_BLACK),
            (r"_2018InteriorA_", "trim"),
            (r"_2018Coloured_", GLOSS_BLACK),
            (r"_2018EngineA_", "auto"),
            (r"ManufacturerPlate", CREAM),
            (r".", MATTE_BLACK),
        ],
    },
    "mustang-gtd": {
        "src": "2025_ford_mustang_gtd.glb", "rim_tag": GLOSS_BLACK,
        "front": "+z", "wheelbase": 2.72, "rim": 0.76, "budget": (330000, 38000),
        "cut": [(r"_2025LightA_", lamp_glow, 5e-5),
                (r"_2025BadgeA_", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, clear=98), 1.5e-5),
                (r"_2025Textured2A_", tones(dark=GLOSS_BLACK, grey=TRIM_TAN, light=TRIM_TAN, mid=.25), 2e-5),
                (r"ManufacturerPlate", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=CREAM, high=.6, blur=1), 3e-6, None, 1.2e-4),
                (r"GrilleNoAlpha[456]A", tones(dark=MATTE_BLACK, grey=TRIM_GREY, light=TRIM_GREY, mid=.15, high=.4, clear=98), 4e-5),
                (r"GrilleAlpha", tones(dark=MATTE_BLACK, clear=98), 5e-5),
                (r"_Wheel1A_3D_3DWheel1", bronze_sheet(.39), 5e-5)],
        "retag": [(r"_2025LightA_", lambda P: (np.abs(P[:, 0]) > .95) & (P[:, 1] < .52) & (P[:, 2] < -1.7) & (P[:, 2] > -1.85), AMBER),
                  (r"_2025(Coloured|InteriorA)_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"_2025Window_", lambda P: (P[:, 2] < -1.45) | (P[:, 2] > 1.95), DROP)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", "wheel"),
            (r"CalliperBadge", None),
            (r"Calliper", CALIPER),
            (r"_2025Paint_", PAINT),
            (r"_2025Carbon1", INTERIOR),
            (r"_2025Window_", GLASS),
            (r"^red_glass", TAIL),
            (r"^orange_GLASS", AMBER),
            (r"_2025LightA_", "lamp"),
            (r"_2025InteriorA_", "trim"),
            (r"_2025Coloured_", "auto"),
            (r"Textured2A", TRIM_TAN),
            (r"ManufacturerPlate|TexturedA", CREAM),
            (r".", MATTE_BLACK),
        ],
    },
    "bmw-m4-gt3": {
        "src": "2025_bmw_m4_gt3_evo_g82.glb",
        "front": "+z", "wheelbase": 2.917, "rim": 0.72, "budget": (330000, 34000),
        "wheel_parts": r"MAT_Tire_(Hub|Disk)",
        "cut": [(r"MAT_Lights1", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=99, cream=99, red=TAIL, high=.3), 4e-5),
                (r"MAT_Alpha_01", tones(dark=GLOSS_BLACK, grey=METAL, light=CREAM, blue=BLUE, clear=98, blur=1), 1e-5),
                (r"MAT_Glass_004", tones(dark=GLOSS_BLACK, grey=GLASS, light=CREAM, blue=BLUE, mid=.07, high=.4), 1.5e-5),
                (r"Details_EXT1", tones(dark=GLOSS_BLACK, grey=TRIM_GREY, light=METAL, blue=BLUE, mid=.27), 2.5e-5),
                (r"Details_Grid", tones(dark=MATTE_BLACK, grey=TRIM_GREY, light=TRIM_GREY, mid=.1, high=.3), 4e-5),
                (r"Details_Add_02", tones(dark=TRIM_GREY, grey=TRIM_GREY, light=METAL, high=.8), 4e-5),
                (r"MAT_Tire_Brake", tones(dark=GLOSS_BLACK, grey=TRIM_GREY, light=METAL, blue=99), 5e-5),
                (r"MAT_Tire_Hub", tones(dark=GLOSS_BLACK, grey=TRIM_GREY, light=METAL, mid=.25), 5e-5),
                (r"_Wheel1A_3D_3DWheel1", wheel_sheet(.39, RED_LENS, True), 5e-5)],
        "retag": [(r"Details_(MAT1|INT1)", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"car_paint1\|", lambda P: (P[:, 1] > 1.08) & (P[:, 2] > 1.9), INTERIOR),  # carbon wing
                  (r"MAT_Glass_002", lambda P: (P[:, 2] < -1.5) | (P[:, 2] > 1.9), DROP)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", TYRE),
            (r"MAT_Tire_Hub", GLOSS_BLACK),
            (r"MAT_Tire_Disk", DISC),
            (r"MAT_Tire_Brake", CALIPER),
            (r"car_paint1\|", PAINT),
            (r"^carbon_1", INTERIOR),
            (r"MAT_Glass|glassMAT", GLASS),
            (r"MAT_Lights1", "lamp"),
            (r"Details_Add_06", TRIM_TAN),
            (r"Details_Add_02", TRIM_GREY),
            (r"Details_INT1", "trim"),
            (r"Details_(MAT1|EXT1)", "auto"),
            (r".", MATTE_BLACK),
        ],
    },
    "bmw-m4-competition": {
        "src": "2025_bmw_m4_competition.glb",
        "front": "+z", "wheelbase": 2.857, "rim": 0.76, "budget": (330000, 24000),
        "wheel_parts": r"^rimRim|BrakeDisc",
        "cut": [(r"^rimRim", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=METAL, cream=METAL, blue=BLUE, high=.45, blur=1), 2e-5),
                (r"m4car_glass", bmw_glass, 3e-5),
                (r"m4car_(bodykit_)?plast", m4_plastic, 2.5e-5),
                (r"m4car_grill|^phong11", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, cream=CHROME, blue=BLUE, clear=98, blur=1), 1e-5),
                (r"m4car_emissive", tones(dark=GLOSS_BLACK, grey=99, light=99, cream=99, red=TAIL, mid=.3), 4e-5)],
        "retag": [(r"m4car_glass", lambda P: P[:, 2] < 1.2, RED_LENS, (TAIL,)),
                  # The smoked lid sits a few centimetres over the hollow with its three light threads.
                  (r"m4car_glass", lambda P: (P[:, 2] > 1.7) & (P[:, 1] < .96) & (np.abs(P[:, 0]) > .25), SMOKED),
                  (r"m4car_(bodykit_)?plast", lambda P: (P[:, 2] > 1.7) & (P[:, 1] > .76) & (P[:, 1] < .96), HOLLOW, (RED_LENS,)),
                  (r"m4car_(bodykit_)?plast", lambda P: P[:, 2] > 1.7, HEADLAMP, (97,)),
                  (r"m4car_(bodykit_)?plast", lambda P: P[:, 2] <= 1.7, CHROME, (97,)),
                  (r"m4car_glass", lambda P: (P[:, 2] < -1.45) | (P[:, 2] > 1.95), DROP, (GLASS,))],
        "detail": [(lambda P: (P[:, 2] > 1.75) & (P[:, 1] > .68) & (P[:, 1] < .96), .5)],
        # The threads are 4 mm wide in the source and vanish behind a moving car. On the
        # boot lid they lie 9 mm apart, so there they keep their width and stay three.
        "bold": [{"mat": r"m4car_emissive", "test": lambda P: (P[:, 2] > 1.6) & (P[:, 1] > .78) & (np.abs(P[:, 0]) > .592), "by": .0023, "out": .002}],
        "plates": [{"text": "M4 COMP", "at": (0, .755), "size": (.44, .105)}],
        "rules": [
            (r"TireBlur", TYRE),
            (r"BrakeDisc", DISC),
            (r"^rimRim", GLOSS_BLACK),
            (r"^red_caliper", CALIPER),
            (r"m4car_(body1|bodykit1|hood1)", PAINT),
            (r"m4car_glass", GLASS),
            (r"m4car_emissive", "lamp"),
            (r"m4car_interior", "trim"),
            (r"m4car_spoiler", GLOSS_BLACK),
            (r"^phong23", None),
            (r".", MATTE_BLACK),
        ],
    },
    "cadillac-eldorado-68": {
        "src": "cadillac_eldorado_1968_mk4_fleetwood.glb",
        "front": "+z", "wheelbase": 3.048, "rim": 0.76, "budget": (400000, 38000),
        # the lamps and both ends finer; the underside and what is only seen through the windows coarser
        "detail": [(lambda P: (P[:, 2] > 2.4) & (np.abs(P[:, 0]) > .76) & (P[:, 1] > .54), .35),
                   (lambda P: (P[:, 2] < -2.5) & (P[:, 1] > .58) & (P[:, 1] < .84), .6),
                   (lambda P: (P[:, 1] < .32) & (np.abs(P[:, 2]) < 2.3) & (np.abs(P[:, 0]) < .93), 6),
                   (lambda P: (np.abs(P[:, 0]) < .84) & (np.abs(P[:, 2]) < 1.6) & (P[:, 1] < .98), 3.5)],
        # the real headlamps sit behind the outer grille; the fender-tip lens is the turn signal
        "round_lamps": [{"c": (.54, .688, -2.5743), "r": .066}, {"c": (.70, .688, -2.5743), "r": .066}],
        "wheel_parts": r"_67/|^Elastic_Rubber|^Tire_text|^Metal-Felge|^Logo1",
        "rules": [
            (r"^(Procedural_Tyre|Car_rubber|Tire_text)", TYRE),
            (r"^Elastic_Rubber", CREAM),
            (r"^Jante", RIM),
            (r"^(Metal-Felge|Logo1)", None),
            (r"^Material\.(006)", GLASS),
            (r"^Material\.016", CHROME),
            (r"^Material\.(002|014)", None),
            (r"^material\|", PAINT),
            (r"^Carlight_shingle", CREAM),
            (r"^Carlight_triangle", TAIL),
            (r"^Material\.007", AMBER),
            (r"^Material\.008", CREAM),
            (r"^Material\.009", AMBER),
            (r"^Material\.010", RED_LENS),
            (r"^Material\.011", BLUE),
            (r"^Material\.001", METAL),
            (r"^(material_1\||material_16|material_17|Material\.013|Licence_plate_metal)", CHROME),
            (r"^License_plate", CREAM),
            (r"^Scene_-_Root", TRIM_BLACK),
            (r"^Grille1A", RED_LENS),
            (r".", MATTE_BLACK),
        ],
    },
    "ferrari-daytona-sp3": {
        "src": "2022_ferrari_daytona_sp3.glb",
        "front": "+z", "wheelbase": 2.651, "rim": 0.76, "budget": (330000, 38000),
        "cut": [(r"_2022LightA_", sp3_lamps, 5e-5),
                (r"_2022BadgeA_", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, blur=1), 1.5e-5),
                (r"_2022EngineA_", tones(dark=GLOSS_BLACK, grey=TRIM_GREY, light=METAL, cream=METAL), 4e-5),
                (r"ManufacturerPlate", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=CREAM, high=.75, blur=1), 6e-6, None, 1.2e-4),
                (r"_2022Grille", tones(dark=MATTE_BLACK, grey=TRIM_GREY, light=TRIM_GREY, mid=.1, high=.4), 4.5e-5),
                (r"_Wheel1A_3D_3DWheel1", wheel_sheet(.385, RED_LENS, True), 5e-5)],
        "retag": [(r"_2022(Coloured|InteriorA)_", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"_2022Window_", lambda P: (P[:, 2] < -1.3) | (P[:, 2] > 1.9), DROP)],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", "wheel"),
            (r"LightEmissive", None),
            (r"Calliper", CALIPER),
            (r"_2022Paint_", PAINT),
            (r"_2022Carbon1", INTERIOR),
            (r"_2022Window_", GLASS),
            (r"_2022LightA_", "lamp"),
            (r"_2022InteriorA_", "trim"),
            (r"_2022Coloured_", "auto"),
            (r"SeatBelt", TRIM_GREY),
            (r"ManufacturerPlate", CREAM),
            (r".", MATTE_BLACK),
        ],
    },
    "cadillac-biarritz-59": {
        "src": "cadillac_el_dorado_biarritz__www.vecarz.com.glb",
        "front": "+z", "off_centre": True, "wheelbase": 3.302, "rim": 0.62, "budget": (400000, 30000), "round": 2,
        "calm": lambda P: (P[:, 2] < -2.15) & (P[:, 1] < .52),
        # the source's lamps are flat pictures: turned glass, bullets and collars take their place
        "retag": [(r"roofa0031", lambda P: P[:, 1] > -9, DROP),
                  (r"frontwindowa0051", lambda P: (np.abs(P[:, 0]) < .22) & (np.abs(P[:, 2]) > 2.6) & (P[:, 1] < .5), CREAM),   # plates
                  (r"basea0031", lambda P: (P[:, 2] < -2.6) & (P[:, 1] < .56), CHROME)],
        "lens_part": r"roofa0031",
        "lenses": [
            {"box": ((.59, .51, -2.80), (.75, .66, -2.70)), "z": -2.757, "face": -1, "smooth": 1, "steps": 5, "ribs": .0135, "grow": .97,
             "ring": [(0, .024, HEADLAMP), (.35, .0215, HEADLAMP), (.7, .0135, HEADLAMP), (.93, .002, HEADLAMP), (1, 0, CHROME), (1.04, -.004, CHROME)]},
            {"box": ((.81, .51, -2.80), (.97, .66, -2.70)), "z": -2.762, "face": -1, "smooth": 1, "steps": 5, "ribs": .0135, "grow": .97,
             "ring": [(0, .024, HEADLAMP), (.35, .0215, HEADLAMP), (.7, .0135, HEADLAMP), (.93, .002, HEADLAMP), (1, 0, CHROME), (1.04, -.004, CHROME)]},
            {"box": ((.60, .24, -2.83), (.745, .34, -2.75)), "flat": True, "face": -1, "smooth": 1, "steps": 4, "ribs": .012,
             "ring": [(0, .014, CREAM), (.5, .011, CREAM), (.86, .003, CREAM), (.88, .006, CHROME), (1, .001, CHROME)]},
            {"box": ((.82, .24, -2.83), (.962, .345, -2.75)), "flat": True, "face": -1, "smooth": 1, "steps": 4, "ribs": .012,
             "ring": [(0, .014, CREAM), (.5, .011, CREAM), (.86, .003, CREAM), (.88, .006, CHROME), (1, .001, CHROME)]},
            {"box": ((.768, .775, 2.71), (.843, .854, 2.86)), "z": 2.755, "face": 1, "smooth": 1, "steps": 6, "rings": .013,
             "ring": [(0, .125, TAIL), (.14, .12, TAIL), (.4, .094, TAIL), (.7, .055, TAIL), (.92, .015, TAIL), (1, 0, TAIL)]},
            {"box": ((.861, .775, 2.71), (.935, .853, 2.86)), "z": 2.755, "face": 1, "smooth": 1, "steps": 6, "rings": .013,
             "ring": [(0, .125, TAIL), (.14, .12, TAIL), (.4, .094, TAIL), (.7, .055, TAIL), (.92, .015, TAIL), (1, 0, TAIL)]},
            {"box": ((.768, .775, 2.71), (.843, .854, 2.86)), "z": 2.755, "face": 1, "steps": 2, "grow": 1.2,
             "ring": [(.82, .001, CHROME), (.86, .008, CHROME), (.95, .006, CHROME), (1, -.004, CHROME), (1.01, -.075, CHROME)]},
            {"box": ((.861, .775, 2.71), (.935, .853, 2.86)), "z": 2.755, "face": 1, "steps": 2, "grow": 1.2,
             "ring": [(.82, .001, CHROME), (.86, .008, CHROME), (.95, .006, CHROME), (1, -.004, CHROME), (1.01, -.075, CHROME)]},
            {"box": ((.75, .355, 2.81), (.955, .536, 2.82)), "z": 2.817, "face": 1, "smooth": 1, "steps": 5, "power": 2.5, "ribs": .011,
             "ring": [(0, .02, CREAM), (.55, .019, CREAM), (.56, .001, TAIL), (.75, .011, TAIL), (.98, 0, TAIL)]},
        ],
        "cut": [(r"^Tire1", whitewall, .05),
                (r"^Cap1", tones(dark=GLOSS_BLACK, grey=CHROME, light=CHROME, cream=CHROME, mid=.12), .06),
                (r"basea0071", tones(dark=GLOSS_BLACK, grey=CHROME, light=CHROME, cream=CHROME, mid=.2), .12)],
        "rules": [
            (r"basea0041|frontwindowa0061", None),   # a second skin over the chrome, and the clock's glass
            (r"^Cap1", RIM),
            (r"^Tire1", TYRE),
            (r"basea0031", PAINT),
            (r"^Meshescaddy1", TRIM_BLACK),
            (r"roofa0011", GLASS),
            (r"roofa0031", "lamp"),
            (r"roofa0071|frontwindowa0051", CHROME),
            (r"basea0071", CHROME),
            (r".", MATTE_BLACK),
        ],
    },
    "nissan-gtr-pandem": {
        "src": "2016_pandem_-_nissan_gtr_r35_v2_with_duck_tail.glb",
        "front": "+z", "wheelbase": 2.78, "rim": 0.8, "budget": (400000, 38000), "round": 2,
        "round_tags": (PAINT, CHROME, METAL, GLOSS_BLACK, INTERIOR),
        "detail": [(lambda P: (P[:, 1] < .5) & (np.abs(P[:, 0]) < .8) & (np.abs(P[:, 2]) < 2), 3)],   # engine and floor
        "wheel_parts": r"^Rim_C|^rim_Badges",
        # projectors, corner markers and the four ringed tail lamps, turned instead of flat pictures
        "lens_part": r"^(baseM_LGlass_OuterRed|pandemM_LightBucket)",
        "lenses": [
            *({"c": c, "r": r, "face": -1, "smooth": 1, "steps": 4,
               "ring": [(0, .4 * r, HEADLAMP), (.45, .34 * r, HEADLAMP), (.8, .1 * r, HEADLAMP), (.84, .12 * r, CHROME), (.94, .22 * r, CHROME), (1, .1 * r, GLOSS_BLACK), (1.06, -.1 * r, GLOSS_BLACK)]}
              for c, r in (((.633, .6115, -1.962), .0315), ((.702, .635, -1.914), .027), ((.764, .645, -1.866), .0265))),
            *({"box": ((x - .02, y - .02, -2.2), (x + .02, y + .02, -2.05)), "flat": True, "face": -1, "smooth": 1, "steps": 3,
               "ring": [(0, .005, HEADLAMP), (.6, .0035, HEADLAMP), (.84, .001, HEADLAMP), (.88, .003, METAL), (1, 0, METAL)]}
              for x, y in ((.592, .4465), (.636, .4505), (.6805, .4545), (.725, .4585), (.769, .4625))),
            {"box": ((.59, .70, 2.06), (.79, .89, 2.17)), "flat": True, "face": 1, "steps": 4, "ribs": .009, "ribbed": (AMBER,),
             "ring": [(0, -.004, AMBER), (.2, -.007, AMBER), (.42, -.016, AMBER), (.43, -.004, CHROME), (.5, 0, CHROME), (.52, -.004, TAIL), (.66, .003, TAIL), (.8, -.004, TAIL), (.82, -.006, GLOSS_BLACK), (1, -.012, GLOSS_BLACK)]},
            {"box": ((.40, .70, 2.16), (.56, .85, 2.25)), "flat": True, "face": 1, "steps": 4, "ribs": .009, "ribbed": (CHROME,),
             "ring": [(0, -.004, CHROME), (.2, -.007, CHROME), (.42, -.016, CHROME), (.43, -.004, METAL), (.5, 0, METAL), (.52, -.004, TAIL), (.66, .003, TAIL), (.8, -.004, TAIL), (.82, -.006, GLOSS_BLACK), (1, -.012, GLOSS_BLACK)]},
        ],
        "cut": [(r"^baseM_LBucket", gtr_headlamp, 2.5e-5),
                (r"^pandemM_LightBucket", gtr_lamps, 5e-5),
                (r"^(baseM_Badge|rim_Badges)", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, cream=CHROME, clear=98, blur=1), 1.5e-5),
                (r"^NNissan\w*CalliperBadge", tones(dark=CREAM, grey=CREAM, light=CREAM, clear=98, blur=1), 1.5e-5),
                (r"^pandemM_Grille", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=GLOSS_BLACK, clear=98), 4e-5),
                (r"^baseM_(Engine|Chassis)", tones(dark=MATTE_BLACK, grey=TRIM_GREY, light=METAL, cream=METAL, mid=.25), 5e-5),
                (r"^NNissan\w*_Wheel1A_3D_3DWheel1", wheel_sheet(.375, RED_LENS, True), 5e-5)],
        "retag": [(r"^baseM_LGlass_OuterClear", lambda P: P[:, 2] < 1.5, DROP),
                  (r"^baseM_Interior", lambda P: P[:, 1] > -9, TRIM_TAN, (AMBER,)),   # orange leather, not a lamp
                  # the rear lamp pictures and glasses that the turned lamps replace
                  (r"^baseM_(LGlass|LBucket)", lambda P: (np.abs(P[:, 0]) > .3) & (np.abs(P[:, 0]) < .8) & (P[:, 1] > .69) & (P[:, 2] > 1.9), DROP),
                  (r"^baseM_LGlass_OuterClear", lambda P: P[:, 2] >= 1.5, CREAM),
                  (r"^pandemM_LightBucket", lambda P: P[:, 2] < 0, DROP),
                  (r"^baseM_LBucket", lambda P: (P[:, 2] < 0) & (np.hypot(np.abs(P[:, 0]) - .7665, P[:, 1] - .7365) < .0125), AMBER),
                  (r"^baseM_Opaque_PlasticRough", lambda P: (P[:, 2] > 2.29) & (np.abs(P[:, 0]) < .155) & (P[:, 1] > .46) & (P[:, 1] < .625), CREAM)],
        "rules": [
            (r"^NNissan\w*_Wheel1A_3D_3DWheel1", TYRE),
            (r"^Rim_C1", CHROME),
            (r"^(Rim_C2|rim_Badges)", GLOSS_BLACK),
            (r"^NNissan\w*CalliperBadge", CREAM),
            (r"^NNissan\w*Callipers", AMBER),
            (r"^pandemM_CarPaint_Trim_CarbonA", INTERIOR),
            (r"^baseM_CarPaint_Trim_Plastic", GLOSS_BLACK),
            (r"^baseM_CarPaint_Max1", PAINT),
            (r"^baseM_LGlass_InnerClear", None),
            (r"^baseM_LGlass_InnerRed", TAIL),
            (r"^baseM_LGlass_OuterRed", TAIL),
            (r"^baseM_LGlass_OuterClear", GLASS),
            (r"^baseM_Glass_WindowFront", GLASS),
            (r"^baseM_(GlassOpaque_Mirror|Opaque_ChromeSmooth)", CHROME),
            (r"^baseM_Opaque_Nickel", METAL),
            (r"^(baseM_LBucket|pandemM_LightBucket)", "lamp"),
            (r"^baseM_Interior", "trim"),
            (r"^\w*(SmoothBlack|WindowSurround|AluminumSmooth)", GLOSS_BLACK),
            (r".", MATTE_BLACK),
        ],
    },
    "defender-130": {
        "src": "defender130/source/LandRover_Defender_130_Outbound_2024_owner_build_Sketchfab.glb",
        "front": "+z", "wheelbase": 3.022, "rim": 0.68, "budget": (300000, 20000), "once": r"^Red_Part",
        # tyres and rims share their materials with the tailgate spare: take the
        # road wheels by position (z, y, radius) in source space
        "wheel_tris": {"mat": r"^(Tyre|Blk_rim|wheel_rim|crome|bolt|badge)\|", "x": 0.6,
                       "hubs": [(-1.18, 0.386, 0.415), (1.84, 0.386, 0.415)]},
        "cut": [(r"^Tyre\|", defender_tread, .007), (r"^(badges|Badge)\|", defender_badges, .0014), (r"^(badge|Defender_logo)\|", alpha_cut(METAL), .0014),
                (r"^grill_hole_texture\|", alpha_cut(MATTE_BLACK), .003), (r"^23defender_VPLEP0517\|", alpha_cut(GLOSS_BLACK), .002),
                (r"^front_black_tex\|", defender_plate, .003), (r"^caliper\|", defender_brake, .006),
                (r"^(Indicator_lights|reflectors)", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=GLOSS_BLACK, red=RED_LENS, yellow=AMBER, warm=.22), .002),
                (r"^Red_Part", lambda images, p: np.full((1, 1), 99), .001, None, .0018)],
        "retag": [
            # two square lamps each side: a light ring round a light square, dark between them
            (r"^Red_Part", defender_square(0, 1.2), RED_LENS), (r"^Red_Part", defender_square(.60, .80), TAIL), (r"^Red_Part", defender_square(0, .44), TAIL),
            (r"^Red_Part", defender_square(.44, .60), HOLLOW), (r"^Red_Part", defender_square(.80, .86), HOLLOW),
            (r"^Red_Part", lambda P: np.abs(P[:, 0]) > .74, GLOSS_BLACK),
            # the small pair: indicator above, reversing lamp below
            (r"^tex\|", lambda P: (P[:, 2] > 1) & (P[:, 1] > .9695), AMBER), (r"^tex\|", lambda P: (P[:, 2] > 1) & (P[:, 1] <= .9695), HEADLAMP),
        ],
        "rules": [
            (r"^(Shadow|Top_Shadow|Defoggers|car_make_tex)\b", None),
            (r"^Tyre\|", TYRE),
            (r"^(Blk_rim|wheel_rim)\|", GLOSS_BLACK),
            (r"^crome\|", RIM),
            (r"^bolt\|", METAL),
            (r"^caliper\|", DISC),
            (r"^bodypaint", PAINT),
            (r"^interior\|", "trim"),
            (r"^outerglass\|", CLEAR_GLASS),
            (r"^(Clear_glass|Dark_glass|Roof_gls|Glass|IND_glass)\|", GLASS),
            (r"^light ", TRIM_GREY),  # the satin skid plates, not lamps
            # headlamp: a ring of light round the projector, two bright cubes beside it
            (r"^(crome_matte|side_reflectors)\|", CREAM),
            (r"^filmate\|", HEADLAMP),
            (r"^(reflector|housing)\|", CHROME),
            (r"^Red_Part", RED_LENS),
            (r"^Rear_indicator", RED_LENS),
            (r"^Break_Light", TAIL),
            (r"^(Indicator_lights|reflectors)", AMBER),
            (r"^(MR_glass|crm_frame|Key)\b", CHROME),
            (r"^(white_part|Inner_Light_tex|Crom|crom|badges|Badge|badge|Defender_logo|ridges_tex|23defender_VPLEP0434|23defender_VPLEP0447)\|", METAL),
            (r"^(gloss_blk|Blk_shiny|blk_shiny_part|Blk_part|block_part|23defender_VPLEP0435|23defender_VPLEP0517|Camera|front_black_tex)\|", GLOSS_BLACK),
            (r"^(Grille_tex_plane|Roofbar)\|", TRIM_BLACK),
            (r"^tex\|", CREAM),
            (r".", MATTE_BLACK),
        ],
    },
    "g700": {
        "src": "g700/G701.glb",
        "front": "+z", "wheelbase": 2.89, "rim": 0.66, "budget": (300000, 26000),
        "wheel_parts": r"^monoblock_m_",
        "front_red": GLOSS_BLACK,
        "retag": [(r"^plastic5_1\.", lambda P: (P[:, 1] > 1.8) & (np.abs(P[:, 0]) < 0.78) & (P[:, 2] > -0.95) & (P[:, 2] < 1.9), TRIM_GREY)],
        "badges": [{"c": (-0.007, 0.988, -2.383), "r": 0.097}],
        "zones": [
            # round Multibeam headlamps: LED ring, dark housing, projector in the middle
            {"c": (0.64, 0.985, -2.23), "r": 0.16, "mirror": True, "mat": r"^leather02_weave_18\.", "tag": HEADLAMP, "rmin": 0.083},
            {"c": (0.64, 0.985, -2.23), "r": 0.16, "mirror": True, "mat": r"^leather02_weave_18\.", "tag": GLOSS_BLACK, "rmin": 0.032, "rmax": 0.083},
            {"c": (0.64, 0.985, -2.23), "r": 0.16, "mirror": True, "mat": r"^leather02_weave_18\.", "tag": CHROME, "rmax": 0.032},
            {"c": (0.64, 0.985, -2.23), "r": 0.16, "mirror": True, "mat": r"^plastic5_10\.", "tag": GLOSS_BLACK},
            # wing-top indicator pods: clear lens, amber bulbs
            {"c": (0.72, 1.19, -2.08), "r": 0.08, "mirror": True, "mat": r"^leather02_weave_25\.", "tag": CREAM},
            # the domed lamp lens renders as a mirror ball; leave it out so the lamp internals show
            {"c": (0.64, 0.985, -2.23), "r": 0.16, "mirror": True, "mat": r"^ExtWindowsGlass(_0)?\.", "tag": "drop"},
        ],
        "rules": [
            (r"^Tire_Shader", TYRE),
            (r"^monoblock_m_black", GLOSS_BLACK),
            (r"^monoblock_m_(silver|chrome)", CHROME),
            (r"^monoblock_m_bolts", METAL),
            (r"^bodypaint", PAINT),
            # round LED headlamp rings, the Brabus roof light bar and fog lamps
            (r"^leather02_weave_(18|25|26)\.", HEADLAMP),
            (r"^plastic5_10\.", TAIL),
            (r"^plastic5_14\.", TAIL),
            (r"^right_wheel_0\.", DISC),
            (r"^m_carbon_a", GLOSS_BLACK),
            (r"^door_handles_0\.", GLOSS_BLACK),
            (r"^(ExtWindowsGlass|IntWindows)", GLASS),
            # cabin: navy leather seats, charcoal doors and console, black pillars, grey headliner
            (r"^ptn_leather_016", TRIM_NAVY),
            (r"^plastic5_(2|17)\.", INTERIOR),
            (r"^plastic5_(1|12)\.", TRIM_BLACK),
            (r".", "auto"),
        ],
    },
    "lamborghini-diablo-gt": studio(
        r"_Wheel1A_3D_3DWheel1", .376, src="2000_lamborghini_diablo_gt.glb", wheelbase=2.65,
        cut=[(r"\dLightA_", amber_glow, 5e-5), (r"GrilleAlpha", tones(dark=MATTE_BLACK, grey=MATTE_BLACK, light=TRIM_BLACK, clear=98), 5e-5)],
        rules=[(r"^Light_glass", None), (r"^Red_glass", TAIL), (r"^Orange_Glass", AMBER)],
        retag=[(r"^Red_glass", lambda P: P[:, 1] > .9, BRAKE),
               (r"\dColoured_", lambda P: (P[:, 2] > 1.9) & (np.abs(P[:, 0]) < .37) & (P[:, 1] > .62), MATTE_BLACK)]),
    "mclaren-gt": {
        "src": "2020_mclaren_gt.glb",
        "front": "+z", "wheelbase": 2.675, "rim": 0.76, "budget": (330000, 34000),
        "cut": [(r"MMAT_Lights1", tones(dark=GLOSS_BLACK, grey=99, light=99, cream=99, red=TAIL, yellow=AMBER, mid=.4), 5e-5),
                (r"MMAT_Glass1", bmw_glass, 3e-5),
                (r"Details_EXT1", BADGE, 1e-5),
                (r"Details_Grid", tones(dark=MATTE_BLACK, grey=TRIM_BLACK, light=TRIM_GREY, mid=.13, high=.4, clear=98), 4e-5),
                (r"Details_Hub", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=METAL, high=.45), 2e-5),
                (r"^wheel", wheel_sheet(.365, RED_LENS, True), 5e-5)],
        "wheel_parts": r"MMAT_(Details_Hub|Disk)",
        "retag": [(r"Details_(MAT1|INT1)", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"MMAT_Lights1", lambda P: P[:, 2] < 0, HEADLAMP, (TAIL,)),
                  (r"MMAT_Glass", lambda P: (P[:, 2] < -1.45) | (P[:, 2] > 2.0), DROP)],
        "rules": [
            (r"^wheel", TYRE),
            (r"Details_Hub", METAL),
            (r"MMAT_Disk", DISC),
            (r"MMAT_Tire_Brake", CALIPER),
            (r"MMAT_Mclaren_GT_Base\d*\|", PAINT),
            (r"MMAT_Glass", GLASS),
            (r"MMAT_Lights1", "lamp"),
            (r"Details_INT1", "trim"),
            (r"Details_MAT1", "auto"),
            (r"Details_EXT1", CHROME),
            (r".", MATTE_BLACK),
        ],
    },
    "mclaren-elva": studio(
        r"_Wheel1A_3D_3DWheel1", .365, src="2021_mclaren_elva.glb", rim_tag=GLOSS_BLACK, wheelbase=2.67,
        cut=[(r"\dLightA_", glow(.25), 5e-5)],
        rules=[(r"\dWindow_|^RED_GLASS", None), (r"^CUERO_INT", TRIM_TAN)]),
    "mclaren-speedtail": studio(
        r"_Wheel1A_3D_3DWheel1", .38, src="2020_mclaren_speedtail.glb", rim_tag=GLOSS_BLACK, wheelbase=2.725,
        windows=lambda P: (P[:, 2] < -1.6) | (P[:, 2] > 1.2),
        rules=[(r"CallipersWheel_Coloured|Carbon1_Material.*CalliperTextured", GLOSS_BLACK), (r"^METAL", METAL), (r"^BLACK_GLASS", GLOSS_BLACK), (r"^red_Glass", BRAKE)],
        retag=[(r"^red_Glass", lambda P: P[:, 2] > 2, DROP)]),
    "mclaren-senna": studio(
        r"_Wheel1A_3D_3DWheel1", .37, src="2019_mclaren_senna.glb", wheelbase=2.67,
        windows=lambda P: (P[:, 2] < -1.45) | (P[:, 2] > 1.6),
        rules=[(r"^red_glass", None), (r"^cal_2", CALIPER)],
        cut=[(r"\dLightA_", glow(.25), 5e-5), (r"\dTexturedB_", tones(dark=GLOSS_BLACK, grey=ORANGE, light=ORANGE, yellow=ORANGE, red=ORANGE, cream=CREAM), 3e-5)]),
    "mclaren-765lt": studio(
        r"_Wheel1A_3D_3DWheel1", .38, src="2022_mclaren_765lt.glb", rim_tag=GLOSS_BLACK, wheelbase=2.67,
        cut=[(r"\dLightA_", glow(.25), 5e-5)],
        windows=lambda P: (P[:, 2] < -1.4) | (P[:, 2] > 1.6)),
    "vw-id-r": studio(
        r"_Wheel1A_3D_3DWheel1", .40, src="2019_volkswagen_id._r.glb", wheelbase=2.65,
        wheel_parts=r"_Wheel1A_3DCarbon1",
        cut=[(r"\dPaintA_", tones(dark=GLOSS_BLACK, grey=TRIM_GREY, light=CREAM, blue=PAINT, red=RED_LENS), 2e-5),
             (r"\dCarbon2Details", tones(dark=INTERIOR, grey=CREAM, light=CREAM, clear=99, blur=1), 1e-5),
             (r"\dBadgeA_", tones(dark=GLOSS_BLACK, grey=METAL, light=CREAM, blue=PAINT, clear=98, blur=1), 1e-5)],
        rules=[(r"_Wheel1A_3DCarbon1", GLOSS_BLACK), (r"\dPaintA_", PAINT)],
        retag=[(r"\dGrille2A_", lambda P: (P[:, 2] > 1.2) & (np.abs(P[:, 0]) < .2), TAIL)]),  # the rain light
    "vw-golf-r": {
        "src": "2025_volkswagen_golf_r.glb",
        "front": "+z", "wheelbase": 2.628, "rim": 0.72, "budget": (330000, 34000),
        "wheel_parts": r"Rim_",
        "retag": [(r"^(atlas|Leather|leather)", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"^Glow", lambda P: P[:, 2] > 1.5, CREAM)],
        "rules": [
            (r"Plate_Text", GLOSS_BLACK),
            (r"Body_Plates", CREAM),
            (r"^tire", TYRE),
            (r"^rotor", DISC),
            (r"Brake.*Cal", CALIPER),
            (r"Rim_", "auto"),
            (r"^CarPaint", PAINT),
            (r"^windows", GLASS),
            (r"^D_glass", GLOSS_BLACK),
            (r"^(glass_light|red_glass)", None),
            (r"^red_glow", TAIL),
            (r"^red_", RED_LENS),
            (r"^(Glow|Light)\|.*Int_|SteeringWhe", CREAM),
            (r"^(Glow|Light)\|", "lamp"),
            (r"^blue", BLUE),
            (r"^(Reflector|chrome|tripes_chrom|mirror)", CHROME),
            (r"^atlas\|.*Int_", "trim"),
            (r"^atlas", "auto"),
            (r"^(leather|Leather|fabric|Carpet|seatb)", "trim"),
            (r"^Carbon", INTERIOR),
            (r".", MATTE_BLACK),
        ],
    },
    "audi-rs-etron-gt": {
        "src": "2022_audi_rs_e-tron_gt.glb",
        "front": "+z", "wheelbase": 2.9, "rim": 0.74, "budget": (330000, 34000),
        "rim_tris": [(-.897, -.5373, .27), (2.0032, -.5373, .27)],
        "cut": [(r"^HL_Texture", lamp_glow, 5e-3),
                (r"^material_12", tones(dark=GLOSS_BLACK, grey=RED_LENS, light=TAIL, cream=TAIL, red=TAIL, blur=7), 3e-3)],
        "plates": [{"text": "E-TRON", "at": (0, .70), "size": (.50, .11), "lift": .03}, {"text": "E-TRON", "at": (0, .49), "size": (.50, .11), "lift": .03, "front": True}],
        "rules": [
            (r"^Texture_Tire", TYRE),
            (r"^DISK_N", DISC),
            (r"^EXT_AO_Red", CALIPER),
            (r"^(EXT_AO_CP|CAR_PAINT|INT_AO_CP)", PAINT),
            (r"^(HL_Texture|Emiss_Light)", "lamp"),
            (r"^(RED_GLASS|gLAS_L)", None),
            (r"^(TL_Emiss|material_12)", TAIL),
            (r"^WINDOWS", GLASS),
            (r"^(Glass_surr|roof|EXT_AO_Plastic)", GLOSS_BLACK),
            (r"^Black_Chrome", TRIM_GREY),
            (r"^(EXT_AO_Chrome|EXT_AO_Metal|METAL)", METAL),
            (r"^CHROME", CHROME),
            (r"^Blue", BLUE),
            (r"^Texture_Light", "auto"),
            (r"^Plate", None),
            (r"^Carbon", INTERIOR),
            (r"^(Seat|DASH|INT_|IN_AO|DOOR|Leather|COSTURA|plastic_Grey)", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "audi-r8-green-hell": studio(
        r"^wpolySurface442SG1", .40, src="2021_audi_r8_green_hell_edition.glb", rim_tag=GLOSS_BLACK, wheelbase=2.65,
        windows=lambda P: (P[:, 2] < -1.4) | (P[:, 2] > 1.75) | (np.abs(P[:, 0]) > .85),
        rules=[(r"^wpolySurface443", DISC), (r"^wCalliper|^wpolySurface539", CALIPER), (r"^red_glass", BRAKE), (r"^color_2", GLOSS_BLACK)],
        retag=[(r"^red_glass", lambda P: P[:, 1] < 1, DROP)]),
    "audi-rs7": studio(
        r"_Wheel1A_3D_3DWheel", .385, src="2020_audi_rs7_sportback.glb", rim_tag=GLOSS_BLACK, wheelbase=2.926,
        windows=lambda P: (P[:, 2] < -1.5) | (P[:, 2] > 2.2) | (np.abs(P[:, 0]) > .88),
        rules=[(r"^phong2", DISC), (r"^red_glass", BRAKE)],
        cut=[(r"\dGrille1A", tones(dark=MATTE_BLACK, grey=TRIM_GREY, light=TRIM_GREY, mid=.05, high=.4, clear=98), 4e-5)],
        retag=[(r"^red_glass", lambda P: (P[:, 1] > .6) & (P[:, 1] < 1.2), DROP), (r"^red_glass", lambda P: P[:, 1] < .6, RED_LENS)]),
    "mercedes-maybach-s": {
        "src": "2021_mercedes-benz_s-class_maybach.glb",
        "front": "+z", "wheelbase": 3.396, "rim": 0.74, "budget": (330000, 34000),
        "wheel_parts": r"Material_212566309|Rim_?(Main|Badge)|rim_1",
        "cut": [(r"^Mphong11SG1", red_bands, 5e-5), (r"^Mphong19SG1", lamp_glow, 5e-5),
                (r"^Mphong(1|23)SG1", BADGE, 1e-5),
                (r"^Mphong17SG1", tones(dark=GLOSS_BLACK, grey=CHROME, light=CHROME, cream=CHROME, clear=98), 2e-5)],
        "retag": [(r"^Mphong2SG1", lambda P: (P[:, 2] < -1.9) | (P[:, 2] > 2.2), DROP),
                  (r"^Mphong3SG1", lambda P: P[:, 1] > .7, DROP), (r"^Mphong3SG1", lambda P: P[:, 1] <= .7, RED_LENS),
                  (r"^Mphong11SG1", lambda P: P[:, 2] > 2, RED_LENS, (GLOSS_BLACK,))],
        "plates": [{"text": "MAYBACH", "at": (0, .80), "size": (.46, .11)}],
        "rules": [
            (r"^Material_2125663091", TYRE),
            (r"^Material_2125663092", DISC),
            (r"^Material_2125663093", METAL),
            (r"^Mphong21SG1", GLOSS_BLACK),
            (r"^(Mphong22SG1|rim_1|Mphong23SG1)", CHROME),
            (r"^Mphong4SG1", PAINT),
            (r"^Mphong6SG1", CREAM),
            (r"^Mphong(7|20|1|17)SG1", CHROME),
            (r"^Mphong(11|19)SG1", "lamp"),
            (r"^Mphong3SG1", TAIL),
                        (r"^Mphong2SG1", GLASS),
            (r"^Mphong(14|18)SG1", TRIM_TAN),
            (r"^Mphong12SG1.*LicensePlate", None),
            (r"^Mphong(5|9|10|12|13|16)SG1", GLOSS_BLACK),
            (r".", MATTE_BLACK),
        ],
    },
    "gmc-yukon": {
        "src": "gmc_yukon.glb",
        "front": "+z", "wheelbase": 3.071, "rim": 0.66, "budget": (330000, 34000),
        "wheel_parts": r"^(36|37|2[01])_",
        "retag": [(r"^29_", lambda P: P[:, 2] < -1.9, HEADLAMP)],  # the light strips round the headlamps
        "plates": [{"text": "YUKON", "at": (0, 1.122), "size": (.31, .155)}],
        "rules": [
            (r"^1[01]_Tire", TYRE),
            (r"^36_", GLOSS_BLACK),
            (r"^20_", DISC),
            (r"^35_", CALIPER),
            (r"^37_", RED_LENS),
            (r"^0_vehicle", PAINT),
            (r"^32_", TAIL),
            (r"^31_", BRAKE),
            (r"^12_amber", AMBER),
            (r"^(24_|33_|1_taillight|3_emis)", None),
            (r"^27_", RED_LENS),
            (r"^5_sabreturbo", "lamp"),
            (r"^22_", HEADLAMP),
            (r"^(64_|59_)", GLASS),
            (r"^62_", GLOSS_BLACK),
            (r"^58_plate", None),
            (r"^(29|40|60)_", CHROME),
            (r"^(23|44|13)_", GLOSS_BLACK),
            (r"^(52|54|49|53|55|57|6|7|17)_", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "gmc-sierra-at4x": {
        "src": "2024_gmc_sierra_1500_at4x.glb",
        "front": "+z", "wheelbase": 3.745, "rim": 0.62, "budget": (330000, 34000),
        "wheel_parts": r"18inch|hummer_wheel",
        "cut": [(r"^plate", flipped(PLATE), 1e-3),
                (r"^GMC_RED", tones(dark=RED_LENS, grey=RED_LENS, light=CHROME, red=RED_LENS, clear=98), 1e-3),
                (r"^(Sierra_Logo|AT4X_Logo)", tones(dark=GLOSS_BLACK, grey=CHROME, light=CHROME, red=RED_LENS, clear=98), 1e-3)],
        "rules": [
            (r"^Tyre", TYRE),
            (r"^Breaks", DISC),
            (r"^CarPaint", PAINT),
            (r"^BlackPaint", GLOSS_BLACK),
            (r"^emiss", "lamp"),
            (r"^red_glass.*brakelight", BRAKE),
            (r"^red_glass", None),
            (r"chromered.*|taillights_chro", TAIL),
            (r"^glass_clear", None),
            (r"^glass\|", GLASS),
            (r"Frontlight_chromeorange", AMBER),
            (r"^GMC_RED", RED_LENS),
            (r"^plate", CREAM),
            (r"^alum_brush", TRIM_GREY),
            (r"^(chrome|Chrome|Chome)", CHROME),
            (r"Int_|^(leather|Plastic_Leather|Seatbe|Fabric)", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "gmc-hummer-ev": {
        "src": "2024_gmc_hummer_ev_suv.glb",
        "front": "+z", "wheelbase": 3.218, "rim": 0.62, "budget": (330000, 34000),
        "wheel_tris": {"mat": r"^tire\||_suv_wheel|hummer_wheel", "hubs": [(1.7627, .4481, .5), (-1.531, .4481, .5)], "x": .55},
        "plates": [{"text": "HUMMER", "at": (0, .66), "size": (.31, .155)}],
        "rules": [
            (r"^tire\|", TYRE),
            (r"^Disk_BR", DISC),
            (r"^CarPaint", PAINT),
            (r"^blackpaint1", GLOSS_BLACK),
            (r"^Light_glass1", None),
            (r"^red_glass.*boot", BRAKE),
            (r"^red_glass|chromered", TAIL),
            (r"^(orange_Glass_Light|SQ_Orange)", AMBER),
            (r"^Light_Cold", "lamp"),
            (r"^Windows1", GLASS),
            (r"^D_glass", GLOSS_BLACK),
            (r"^chaarge_light", CREAM),
            (r"^plate", None),
            (r"^(aluminium|Hev_alum|LineP_Alum)", METAL),
            (r"^(Chrome|SQ_Chrome)", CHROME),
            (r"^(Leather|Fabric|Gold_SH|Cerpet|Hev_Leather|floor)", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "lamborghini-urus-se": studio(
        r"_Wheel1A_3D_3DWh", .385, src="2025_lamborghini_urus_se.glb", rim_tag=GLOSS_BLACK, wheelbase=3.003, rim=.74,
        windows=lambda P: (P[:, 2] < -1.45) | ((P[:, 2] > 1.9) & (P[:, 1] < 1.14)) | (np.abs(P[:, 0]) > .95),
        cut=[(r"ManufacturerPlat", PLATE, 3e-6, None, 1.2e-4)],
        rules=[(r"^Red_Glass", None), (r"_a4c3078", None), (r"ManufacturerPlat", CREAM)],
        retag=[(r"\dLightA_", lambda P: (P[:, 1] > 1.3) & (P[:, 2] > 1), BRAKE)]),
    "jaguar-e-type": {
        "src": "1963_jaguar_e-type_xk-e_series_1_4.2.glb",
        "front": "+z", "wheelbase": 2.438, "rim": .62, "budget": (330000, 34000),
        "wheel_parts": r"^Jag1chrome_rim1",
        "cut": [(r"^COPmetal1", tones(dark=GLOSS_BLACK, grey=METAL, light=METAL, cream=CREAM, red=RED_LENS), 1e-5)],
        "rules": [
            (r"^tire", TYRE),
            (r"^Jag1chrome_rim1.*black", GLOSS_BLACK),
            (r"^Jag1chrome_rim1", CHROME),
            (r"^Jag1wheel_emblem1|^Int_Trans", None),
            (r"^Metal_Ext.*rotor", DISC),
            (r"^Metal_Ext.*caliper", METAL),
            (r"^Metal_Ext", CHROME),
            (r"^Jag1body1", PAINT),
            (r"^Light_Glass.*glass_red", TAIL),
            (r"^Light_Glass.*amber", AMBER),
            (r"^Light_Glass.*clear", None),
            (r"^Light\|.*(tail_light|reflector|reverse)", METAL),
            (r"^Light\|", "lamp"),
            (r"^Jag1glass1", None),
            (r"^COPwindow1", GLASS),
            (r"^COPwood1", TRIM_TAN),
            (r"^COPmirror", CHROME),
            (r"^emissive1", CREAM),
            (r"^(COPleather|COPplastic|COPmottled|leather3)", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "jaguar-f-type-r": {
        "src": "2015_jaguar_f-type_r_coupe.glb",
        "front": "+z", "wheelbase": 2.622, "rim": .78, "budget": (330000, 34000), "rim_tag": GLOSS_BLACK,
        "wheel_parts": r"^jM_Rim_",
        "cut": [(r"^jM_Light_Max1", tones(dark=GLOSS_BLACK, grey=99, light=99, cream=99, red=TAIL, yellow=AMBER, mid=.16), 3e-5),
                (r"^jM_Badge", BADGE, 1e-5),
                (r"^jM_Grille", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=GLOSS_BLACK, cream=GLOSS_BLACK, clear=98), 3e-5)],
        "retag": [(r"^jM_Interior", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"^jM_Glass_WindowFront", lambda P: (P[:, 2] < -1.25) | (P[:, 1] < .85), DROP)],
        "plates": [{"text": "F-TYPE", "at": (0, .70), "size": (.36, .15)}],
        "rules": [
            (r"CSR2wheel", TYRE),
            (r"CSR2calipers", CALIPER),
            (r"^phong6", DISC),
            (r"^jM_RimBadge", None),
            (r"^jM_Rim_Secondary", GLOSS_BLACK),
            (r"^jM_Rim_", METAL),
            (r"^jM_CarPaint_Max", PAINT),
            (r"^jM_LightGlass", None),
            (r"^jM_Light_Max1", "lamp"),
            (r"^jM_Glass_WindowFront", GLASS),
            (r"^jM_Glass_WindowSurround|PlasticSmoothBlack|^jM_Grille", GLOSS_BLACK),
            (r"ChromeSmooth|Mirror|^jM_Badge", CHROME),
            (r"AluminumRough", METAL),
            (r"^jM_Interior", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "jaguar-xj220": {
        "src": "1992_jaguar_xj220.glb",
        "front": "+z", "wheelbase": 2.642, "rim": .74, "budget": (330000, 34000),
        "wheel_parts": r"^XJ220MI_Rim1",
        "cut": [(r"^XJ220MI_Light1", tones(dark=GLOSS_BLACK, grey=99, light=99, cream=99, red=TAIL, yellow=AMBER, mid=.12), 3e-5),
                (r"^XJ220MI_Logo1", BADGE, 1e-5),
                (r"^grille", tones(dark=TRIM_BLACK, grey=TRIM_GREY, light=TRIM_GREY, clear=98), 4e-5)],
        "retag": [(r"^XJ220MI_", lambda P: P[:, 1] > -9, RED_LENS, (BRAKE,)),
                  (r"^XJ220MI_(Engine|Exhaust|Brake)", lambda P: P[:, 1] > -9, RED_LENS, (TAIL,)),
                  (r"^XJ220MI_(Engine|Exhaust|Brake)", lambda P: P[:, 1] > -9, METAL, (AMBER,)),
                  (r"^XJ220MI_Light1", lambda P: P[:, 2] < 0, AMBER, (TAIL, RED_LENS, BRAKE))],
        "rules": [
            (r"^XJ220MI_Thick_Tire1", TYRE),
            (r"^XJ220MI_Rim1", METAL),
            (r"^phong1", DISC),
            (r"^XJ220MI_1256", PAINT),
            (r"^XJ220MI_Glass_Light1", None),
            (r"^XJ220MI_Light1", "lamp"),
            (r"^XJ220MI_Glass1", GLASS),
            (r"^XJ220MI_(Cabin|Dashboard)", "trim"),
            (r"^XJ220MI_(Engine|Exhaust|Brake)", "auto"),
            (r"^XJ220MI_Mirror1", CHROME),
            (r"^XJ220MI_Logo1", CHROME),
            (r"^Color_2", TRIM_GREY),
            (r".", MATTE_BLACK),
        ],
    },
    "lexus-lfa": studio(
        r"_Wheel1A_3D_3DWheel1", .37, src="2011_lexus_lfa.glb", rim_tag=GLOSS_BLACK, wheelbase=2.605,
        windows=lambda P: (P[:, 2] < -1.25) | ((P[:, 2] > 1.2) & (P[:, 1] < .92)),
        cut=[(r"\dLightA_", amber_glow, 5e-5)],
        rules=[(r"^RED_GLASS|LicensePlateDefault", None), (r"^ORANGE_GLASS", AMBER), (r"^(CHROME|MIRROR)", CHROME)]),
    "subaru-brz": {
        "src": "2013_subaru_brz.glb",
        "front": "+z", "wheelbase": 2.57, "rim": .7, "budget": (330000, 34000),
        "wheel_parts": r"^S1M_Rim_|BrakeDisc",
        "cut": [(r"^S1M_LightBucket", tones(dark=GLOSS_BLACK, grey=99, light=99, cream=99, red=BRAKE, yellow=AMBER, mid=.3), 3e-5),
                (r"^S1M_Badge", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, blue=BLUE, clear=98), 1e-5)],
        "retag": [(r"^S1M_LightBucket", lambda P: P[:, 1] > -9, CHROME, (TAIL,)),
                  (r"^S1M_LightBucket", lambda P: P[:, 1] > -9, TAIL, (BRAKE,)),
                  (r"^S1M_Interior", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"^S1M_Glass_WindowFront", lambda P: (P[:, 2] < -1.25) | ((P[:, 2] > 1.4) & (P[:, 1] < .86)), DROP)],
        "plates": [{"text": "BRZ", "at": (0, .72), "size": (.31, .155)}],
        "rules": [
            (r"TireBlur", TYRE),
            (r"BrakeDisc|^disk", DISC),
            (r"^S1M_RimBadge", None),
            (r"^S1M_Rim_Secondary", GLOSS_BLACK),
            (r"^S1M_Rim_", METAL),
            (r"Calliper", CALIPER),
            (r"^S1M_CarPaint(Normal)?_Max", PAINT),
            (r"^S1M_LightGlass", None),
            (r"^S1M_LightBucket", "lamp"),
            (r"^S1M_Glass_WindowFront", GLASS),
            (r"^S1Glass_Surr|PlasticSmoothBlack", GLOSS_BLACK),
            (r"Chrome|Mirror|^S1M_Badge", CHROME),
            (r"Nickel", METAL),
            (r"^S1M_Interior", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "subaru-wrx-sti": studio(
        r"TNR_Rim89A", .01, src="2018_subaru_wrx_sti.glb", wheelbase=2.649, rim=.74,
        windows=lambda P: P[:, 1] < 0, wheel_parts=r"TNR_Rim89A|BrakeDisc",
        cut=[(r"TNR_Rim89A", tones(dark=99, grey=99, light=99, cream=99, red=RED_LENS), 5e-5),
             (r"BadgeA_", tones(dark=GLOSS_BLACK, grey=METAL, light=CHROME, blue=BLUE, clear=98), 1e-5),
             (r"Hood0a_Grille", tones(dark=98, grey=TRIM_BLACK, light=TRIM_BLACK, mid=.08), 5e-5),
             (r"\dLightA_", amber_glow, 5e-5)],
        rules=[(r"\dCarbon", GLOSS_BLACK), (r"TNR_Rim89A", GLOSS_BLACK), (r"TireBlur", TYRE), (r"BrakeDisc|^phong1", DISC), (r"\dPaintTNR", PAINT),
               (r"^(glass_light|red_glass)", None), (r"^orange_glass", AMBER), (r"^glass_surr", GLOSS_BLACK)]),
    "mazda-furai": studio(
        r"_Wheel1A_3D_3DWheel1", .42, src="2008_mazda_furai_concept.glb", wheelbase=2.745,
        cut=[(r"\dPaintA_", tones(dark=GLOSS_BLACK, grey=PAINT, light=TRIM_GREY, cream=CREAM, red=RED_LENS, mid=.17, high=.36), 2e-5),
             (r"^FuraiFuraiphong2", tones(dark=RED_LENS, grey=RED_LENS, light=RED_LENS, cream=RED_LENS, clear=98), 1e-5)],
        rules=[(r"^R_light", TAIL), (r"\dPaintA_", PAINT), (r"^Furaiphong1", DISC), (r"^FuraiFuraiphong2", RED_LENS), (r"^emiss", CREAM), (r"^glass_surr", GLOSS_BLACK)],
        retag=[(r"\dWindowA_", lambda P: (P[:, 2] < -1.5) | (P[:, 1] < .55) | (P[:, 2] > 1.3), DROP)]),
    "jeep-grand-commander": {
        "src": "2021_jeep_grand_commander_k8.glb",
        "front": "+z", "wheelbase": 2.8, "rim": .7, "budget": (330000, 34000),
        "wheel_parts": r"^JGC:?(Rim_Black1|rimChrome1)",
        "cut": [(r"^JGC:?emiss1", tones(dark=TAIL, grey=TAIL, light=TAIL, cream=TAIL, red=TAIL, yellow=AMBER), 2e-5),
                (r"^JGC:?Light_Map1", commander_lamps, 1e-5)],
        "retag": [(r"^JGC:?Textures1", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"^JGC:?emiss1", lambda P: P[:, 1] > 1.4, BRAKE)],
        "rules": [
            (r"^JGC:?tire1", TYRE),
            (r"^JGC:?Rim_Black1", GLOSS_BLACK),
            (r"^JGC:?rimChrome1", METAL),
            (r"^JGC:?caliper1", CALIPER),
            (r"^JGC:?CarPaint", PAINT),
            (r"^JGC:?(red1|glass_light1)", None),
            (r"^JGC:?emiss1", TAIL),
            (r"^JGC:?Light_Map1", "lamp"),
            (r"^JGC:?(windos1|glass_d1)", GLASS),
            (r"^JGC:?(AO3_Chrome1|int_Chrome1|mirror1)", CHROME),
            (r"^JGC:?(METAL_AO4|int_metal1)", METAL),
            (r"^JGC:?AO2_Plastic_S1", GLOSS_BLACK),
            (r"^JGC:?Textures1", "auto"),
            (r"^JGC:?wood1", TRIM_TAN),
            (r"^JGC:?(seats|int_|color_int|leather|plastic_Color|roof|floor|Map_Int|black_SINT)", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "jeep-gladiator": studio(
        r"_Wheel1A_3D_3DWheel1", .46, src="2020_jeep_gladiator.glb", rim_tag=GLOSS_BLACK, wheelbase=3.487, rim=.58,
        windows=lambda P: (P[:, 2] < -1.5) | (P[:, 2] > 1.5),
        rules=[(r"LightEmissive|LicensePlateDefault|^RED_GLASS", None), (r"^ORANGE_GLASS", AMBER)]),
    "rimac-nevera-r": studio(
        r"_Wheel1A_3D_3DWheel1", .385, src="2025_rimac_nevera_r.glb", rim_tag=GLOSS_BLACK, wheelbase=2.745,
        cut=[(r"\dLightA_", glow(.3), 5e-5), (r"^swaatch", BADGE, 1e-5)],
        rules=[(r"^(red_glass|light_glass)", None), (r"^nevera(motteed|grey)", "trim"), (r"^emiss_int", CREAM), (r"^swaatch", CHROME)],
        retag=[(r"\dLightA_", lambda P: P[:, 1] > .95, BRAKE, (TAIL,))]),
    "mercedes-silver-lightning": {
        "src": "2011_mercedes-benz_silver_lightning_concept.glb",
        "front": "+z", "wheelbase": 3.0, "rim": .82, "budget": (330000, 34000),
        "wheel_parts": r"_rims_",
        "cut": [(r"^LUV1:?emissive", tones(dark=GLOSS_BLACK, grey=HEADLAMP, light=HEADLAMP, cream=HEADLAMP, red=TAIL, blue=HEADLAMP), 2e-6),
                (r"^UV2:?details1", tones(dark=GLOSS_BLACK, grey=TRIM_BLACK, light=CHROME, cream=CHROME, red=RED_LENS, mid=.22), 3e-6)],
        "rules": [
            (r"_rims_LUV1:?details_normal1", TYRE),
            (r"^emiss_rim", CREAM),
            (r"^LUV1:?(rims1|details_carpaint1)", METAL),
            (r"^UV2:?carpaint", PAINT),
            (r"^glass_light|^UV2:?licenseplate", None),
            (r"^LUV1:?emissive", "lamp"),
            (r"^LUV1:?glass1", GLASS),
            (r"^glass_surr", GLOSS_BLACK),
            (r"^UV2:?details1", CHROME),
            (r"^UV2:?details_normal1", GLOSS_BLACK),
            (r"^LUV1:?details", "trim"),
            (r".", MATTE_BLACK),
        ],
    },
    "mercedes-slr": {
        "src": "2004_mercedes-benz_slr_mclaren.glb",
        "front": "+z", "wheelbase": 2.7, "rim": .76, "budget": (330000, 34000),
        "wheel_parts": r"^Rim_Metal",
        "cut": [(r"^Light\|", tones(dark=GLOSS_BLACK, grey=99, light=99, cream=99, red=TAIL, blue=99, mid=.17, warm=.4), 3e-5),
                (r"^grille", tones(dark=TRIM_BLACK, grey=TRIM_BLACK, light=TRIM_BLACK, clear=98), 5e-5),
                (r"^EXT_Lines", tones(dark=GLOSS_BLACK, grey=CHROME, light=CHROME, clear=98), 2e-5)],
        "retag": [(r"^(material|Int|INT|Engine)", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE))],
        "rules": [
            (r"_3D_3DW", TYRE),
            (r"^Rim_Metal", METAL),
            (r"^calipers.*(rotor|disc)", DISC),
            (r"^calipers", CALIPER),
            (r"^CarPaint", PAINT),
            (r"^(Lght_G|glass\|)", None),
            (r"^Light\|", "lamp"),
            (r"^Window", GLASS),
            (r"^(glass_surr|EXT_plastic|EXT\|)", GLOSS_BLACK),
            (r"^(EXT_Metal|mirror|EXT_Lines)", CHROME),
            (r"^phong6", TRIM_GREY),
            (r"^Carbon", INTERIOR),
            (r"^(Int_Leather|Int_Motted|INT_Plastic|Interior_2_Map|Int_2|cloth|Int_Metal)", "trim"),
            (r"^(Int_Emiss|Stitch)", TRIM_GREY),
            (r"^(Interior_Tr|Interior_2_Tr|Engine_Tr)", None),
            (r"^material\|", "auto"),
            (r".", MATTE_BLACK),
        ],
    },
    "mclaren-f1-lm": studio(
        r"\dWheel1A_", .37, src="1995_mclaren_f1_lm.glb", wheelbase=2.718, names=f1_names, scale=.01,
        windows=lambda P: (P[:, 2] < -1.4) | ((P[:, 2] > .9) & (P[:, 1] < .82)),
        cut=[(r"\dPaint_", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=PAINT, cream=PAINT, red=PAINT, yellow=PAINT, blue=GLOSS_BLACK), 2e-5),
             (r"\dTexturedA_", tones(dark=98, grey=CREAM, light=CREAM, cream=CREAM, clear=98), 1e-5)],
        rules=[(r"^GlassAmber", AMBER), (r"^GlassRed|CaliperBadge", None), (r"SpecularTint", TRIM_TAN), (r"InteriorColour", ORANGE)]),
    "mclaren-720s": studio(
        r"_3DWheel1A_", .385, src="2017_mclaren_720s.glb", rim_tag=METAL, wheelbase=2.67, names=s720_names,
        cut=[(r"\dLightA_", glow(.25), 5e-5)],
        rules=[(r"^SWindowInside|^SGlass_|^SNumberPlate", None), (r"^SManufacturerPlate", GLOSS_BLACK)]),
    "mclaren-x2": {
        "src": "2018_mclaren_x2.glb",
        "front": "+z", "wheelbase": 4.0, "rim": .62, "tyre_trim": 0, "budget": (330000, 34000),
        "wheel_parts": r"^wheel\|",
        "cut": [(r"^carpaint", tones(dark=GLOSS_BLACK, grey=PAINT, light=PAINT, cream=PAINT, blue=BLUE, red=RED_LENS, mid=.16), 5e-6),
                (r"^material", tones(dark=INTERIOR, grey=TRIM_GREY, light=PAINT, cream=PAINT, blue=BLUE, red=RED_LENS), 5e-6),
                (r"^details", tones(dark=GLOSS_BLACK, grey=TRIM_GREY, light=CREAM, cream=CREAM, blue=BLUE), 5e-6),
                (r"^glows\|.*brakes", tones(dark=GLOSS_BLACK, grey=TAIL, light=BRAKE, cream=BRAKE, red=TAIL, yellow=BRAKE), 3e-6),
                (r"^glows", tones(dark=GLOSS_BLACK, grey=CREAM, light=CREAM, blue=HEADLAMP), 2e-6),
                (r"tyres", tones(dark=99, grey=99, light=TRIM_TAN, cream=TRIM_TAN, red=99, yellow=TRIM_TAN, high=.45), 5e-6)],
        "rules": [
            (r"tyres", TYRE),
            (r"^wheel\|", GLOSS_BLACK),
            (r"position_back", None),
            (r"^glows", GLOSS_BLACK),
            (r"^glass", GLASS),
            (r"^carpaint", PAINT),
            (r"^material", INTERIOR),
            (r".", MATTE_BLACK),
        ],
    },
    "lincoln-continental-mark-v": {
        "src": "lincoln_continental_mark_v__www.vecarz.com.glb",
        "front": "+z", "off_centre": True, "wheelbase": 3.058, "rim": .60, "budget": (400000, 30000),
        "cut": [(r"^Wheel", tones(dark=99, grey=CHROME, light=CHROME, cream=CHROME, yellow=CHROME, mid=.28), .006),
                (r"^Badges", tones(dark=GLOSS_BLACK, grey=CHROME, light=CHROME, cream=CREAM, blue=BLUE, clear=98), .003),
                (r"^Body", tones(dark=TRIM_BLACK, grey=CHROME, light=CHROME, cream=CHROME, yellow=TRIM_TAN, warm=.4, mid=.13), .006)],
        "retag": [(r"^Glass\|", within((.79, 1.), (.3, .9), (2, 9)), TAIL), (r"^Glass\|", within((0, .79), (.3, .9), (2, 9)), DROP), (r"^Glass\|", lambda P: P[:, 2] < -2, DROP),
                  (r"^Badges", within((0, .85), (.97, 1.4), (1, 9)), DROP)],
        "rules": [
            (r"^Wheel", "wheel"),
            (r"^Paint", PAINT),
            (r"^Glass", GLASS),
            (r"^Badges", CHROME),
            (r"^Body", CHROME),
            (r".", MATTE_BLACK),
        ],
    },
    "lincoln-navigator": {
        "src": "lincoln_navigator_2023.glb",
        "front": "-z", "off_centre": True, "wheelbase": 3.111, "rim": .74, "budget": (330000, 34000), "light": 42000,
        "retag": [(r"^veh_lights", lambda P: P[:, 2] > 1.9, TAIL), (r"^veh_lights", within((.5, .75), (1.035, 1.105), (2.43, 2.495)), STOP), (r"^headlight_glass", lambda P: P[:, 2] > 0, DROP),
                  (r"^(vehicle_generic_glasswindows|glass_light)", lambda P: (P[:, 2] > 2) & (P[:, 1] < 1.22), DROP)],
        "wheel_parts": r"^(chrome\.01[0-3]|black1717171\.01[2-5]|tiretread|tiresidewall|rotor_01)",
        "rules": [
            (r"^tire(tread|sidewall)", TYRE),
            (r"^rotor_01", DISC),
            (r"^chrome\.01[0-3]", CHROME),
            (r"^black1717171\.01[2-5]", GLOSS_BLACK),
            (r"^White_Car_Paint", PAINT),
            (r"^glass_red_tail_dark", RED_LENS),
            (r"^glass_red_tail", TAIL),
            (r"^rgbab60000ff", TAIL),
            (r"^amber", AMBER),
            (r"^veh_lights\.003", None),   # the pool of light under a mirror
            (r"^headlight_glass", CLEAR_GLASS),
            (r"^veh_lights", HEADLAMP),
            (r"^glass_light", CLEAR_GLASS),
            (r"^(vehicle_generic_glasswindows|glass)", GLASS),
            (r"^(chrome|Clean_chrome|ref)", CHROME),
            (r"^rgbab6b6b6", METAL),
            (r"^(black_dark|rgba171717)", GLOSS_BLACK),
            (r"^woo", TRIM_TAN),
            (r"^(speaker|seatbelt|intdfs)", TRIM_BLACK),
            (r".", MATTE_BLACK),
        ],
    },
    "ferrari-roma": studio(
        r"_Wheel1A_3D_3DWheel2A", .385, lambda P: (P[:, 2] < -1.3) & (P[:, 1] < .95) | (P[:, 2] > 1.95),
        src="2020_ferrari_roma.glb", wheelbase=2.670, retag=[(r"LightA_", within((.54, .96), (.622, .67), (-2.2, -1.6)), CREAM, (HEADLAMP,))],
        rules=[(r"^CHROME", CHROME), (r"^RED_GLASS", TAIL)]),
    "honda-civic-type-r": studio(
        r"_Wheel1A_3D_3DWheel1A", .385, lambda P: (P[:, 2] < -1.45) & (P[:, 1] < 1.) | (P[:, 2] > 1.7) & (P[:, 1] < .99),
        cut=[(r"GrilleAlpha1A", comb(3, 3), 2e-5)],
        src="2023_honda_civic_type_r.glb", wheelbase=2.735,
        retag=[(r"LightA_", within((.65, .745), (.828, .907), (1.9, 2.03)), CREAM, (TAIL,)), (r"LightA_", within((.51, .655), (.848, .92), (1.99, 2.09)), CREAM, (TAIL,)),
               (r"LightA_", within((.815, .85), (.63, .705), (-1.9, -1.6)), CREAM, (HEADLAMP,))], rules=[(r"^RED_GLASS", TAIL), (r"LicensePlate", CREAM), (r"InteriorColourZone", "trim")]),
    "byd-yangwang-u9": {
        "src": "2024_byd_yangwang_u9.glb",
        "front": "+z", "wheelbase": 2.900, "rim": .76, "budget": (330000, 34000),
        "cut": [(r"^MAT_Lights", glow(.24), 5e-5),
                (r"Details_EXT", tones(dark=GLOSS_BLACK, grey=TRIM_GREY, light=CHROME), 2.5e-5),
                (r"Details_Grid", tones(dark=MATTE_BLACK, mid=.13), 4e-5),
                (r"_Wheel1A_3D_3DWheel1", wheel_sheet(.39, RED_LENS, True), 5e-5)],
        "wheel_parts": r"MAT_Tire_(Hub|Disk)",
        "retag": [(r"Details_(MAT|INT)", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"^MAT_Glass", lambda P: (P[:, 2] < -1.4) | (P[:, 2] > 1.95), DROP),
                  (r"^MAT_Lights", within((.665, .81), (.825, .905), (2.1, 2.3)), CREAM, (TAIL,)),
                  (r"^MAT_Lights", lambda P: (P[:, 2] < -1.7) & ((P[:, 1] < .56) | (np.abs(P[:, 0]) > .865)), CREAM, (HEADLAMP,))],
        "rules": [
            (r"_Wheel1A_3D_3DWheel1", TYRE),
            (r"MAT_Tire_Hub", METAL),
            (r"MAT_Tire_Disk", DISC),
            (r"MAT_Tire_Brake", CALIPER),
            (r"Carpaint", PAINT),
            (r"U9__Carbon", INTERIOR),
            (r"^MAT_Glass", GLASS),
            (r"^MAT_Lights", "lamp"),
            (r"Details_INT", "trim"),
            (r"Details_(MAT|EXT)", "auto"),
            (r".", MATTE_BLACK),
        ],
    },
    "mitsubishi-eclipse-95": studio(
        r"_Wheel1A_3D_3DWheel1A", .385, lambda P: (P[:, 2] < -1.3) & (P[:, 1] < .85),
        cut=[(r"\dPaint_", tones(dark=GLOSS_BLACK, grey=GLOSS_BLACK, light=PAINT, cream=CREAM, red=RED_LENS, yellow=PAINT, blue=BLUE), 8e-6)],
        src="1995_mitsubishi_eclipse_robocar_fast__furious.glb", wheelbase=2.510, wheel_parts=r"^(fake_)?disk",
        retag=[(r"LightA_", within((.68, .77), (.5, .59), (-1.85, -1.7)), CREAM, (HEADLAMP,))],
        rules=[(r"UnderLight|^emiss|1995Grille1A", None), (r"1995Grille3A", TRIM_GREY), (r"^(fake_)?disk", DISC), (r"^red_glass", TAIL)]),
    "lykan-hypersport": studio(
        r"_Wheel1A_3D_3", .385, lambda P: (P[:, 2] < -1.3) & (P[:, 1] < .8) | (P[:, 2] > 1.9),
        cut=[(r"Grille1A", comb(1, 1), 2e-5), (r"ManufacturerP_", PLATE, 3e-6, None, 1.2e-4)],
        retag=[(r"LightA_", within((.4, .65), (.39, .5), (-2.2, -1.85)), CREAM, (HEADLAMP,))],
        src="2015_w_motors_lykan_hypersport.glb", wheelbase=2.625, budget=(480000, 34000), rules=[(r"ManufacturerP_", CREAM), (r"^Red_glass", TAIL)]),
    "shelby-gt350": {
        "src": "1965_ford_mustang_shelby_gt350.glb",
        "front": "+z", "wheelbase": 2.743, "rim": .62, "budget": (330000, 34000),
        "cut": [(r"^ChassisBody0CLight", tones(dark=GLOSS_BLACK, grey=99, light=99, cream=99, mid=.25), 2e-5),
                (r"^ChassisBody0CBadge", tones(dark=GLOSS_BLACK, grey=CHROME, light=CREAM, cream=CREAM, blue=BLUE, clear=98, high=.75), 8e-6),
                (r"^ManufacturerPlate", PLATE, 3e-6, None, 1.2e-4),
                (r"^Chassis\w*Grille", tones(dark=MATTE_BLACK, grey=TRIM_BLACK, light=TRIM_GREY, mid=.1, high=.4, clear=98), 5e-5),
                (r"^Wheel2A", wheel_sheet(.40, RED_LENS, True), 5e-5)],
        "retag": [(r"^Chassis(Coloured|Interior|Engine)", lambda P: P[:, 1] > -9, RED_LENS, (TAIL, BRAKE)),
                  (r"^Windiwws|^ChassisGlassInside", lambda P: (P[:, 2] < -1.9) & (P[:, 1] < .85), DROP),
                  (r"^ChassisBody0CLight", within((.6, .8), (.3, .5), (-9, -1.9)), AMBER, (HEADLAMP,))],
        "rules": [
            (r"^Wheel2A", "wheel"),
            (r"^SpareTire", None),
            (r"^Caliper", CALIPER),
            (r"^ChassisPaint", PAINT),
            (r"^Windiwws|^ChassisGlassInside", GLASS),
            (r"^ChassisGlassSG1", TAIL),
            (r"^ChassisGlassSG3", AMBER),
            (r"^ChassisBody0CLight", "lamp"),
            (r"^ChassisBody0CBadge", CHROME),
            (r"^ManufacturerPlate", CREAM),
            (r"Interior", "trim"),
            (r"^Chassis(Coloured|Engine0BEngine)", "auto"),
            (r".", MATTE_BLACK),
        ],
    },
    "gmc-canyon-at4x": {
        "src": "2023_gmc_canyon_at4x.glb",
        "front": "+z", "wheelbase": 3.337, "rim": .58, "budget": (330000, 34000),
        "wheel_parts": r"17inch|hummer_wheel",
        "plates": [{"text": "CANYON", "at": (0, .665), "size": (.31, .13)}, {"text": "CANYON", "at": (0, .55), "size": (.31, .13), "front": True}],
        "cut": [(r"^(badges|GMC_RimLogo)", tones(dark=GLOSS_BLACK, grey=CHROME, light=CHROME, red=RED_LENS, clear=98), .002)],
        "retag": [(r"[Tt]aillights_chromered", within((.77, .84), (.91, 1.03), (2.5, 2.56)), STOP),
                  (r"[Tt]aillights_", within((.76, .875), (1.06, 1.16), (2.4, 2.56)), CREAM, (CHROME, METAL)),
                  (r"headlights_", within((.59, .91), (1.07, 1.18), (-2.6, -2.2)), CREAM, (HEADLAMP,))],
        "rules": [
            (r"^Tyre", TYRE),
            (r"^Breaks", DISC),
            (r"^CarPaint", PAINT),
            (r"17inch.*chrome", METAL),
            (r"17inch", GLOSS_BLACK),
            (r"[Tt]aillights_chromered", TAIL),
            (r"^red_glass", None),
            (r"^oraange_glass", AMBER),
            (r"^Chromeorange", AMBER),
            (r"^Glass_T.*(sunroof|[Rr]oof)", GLASS),
            (r"^Glass_(Light|T|Fog)", CLEAR_GLASS),
            (r"^windows|^[Gg]lass", GLASS),
            (r"^plate", GLOSS_BLACK),
            (r"headlights_chrome|headlights_alum", HEADLAMP),
            (r"^Red_Pls|^AlimBr_Red", RED_LENS),
            (r"^Gold", TRIM_GREY),
            (r"^alumbrush", TRIM_GREY),
            (r"^(ChromeR|Chrome_B|badges)", CHROME),
            (r"^(Leather_White|Leather_Gray)", TRIM_GREY),
            (r"^(Leather|seatpattern|Stitch|floor)", TRIM_BLACK),
            (r"^Plas_SH", GLOSS_BLACK),
            (r".", MATTE_BLACK),
        ],
    },
    "cadillac-ct5v-blackwing": studio(
        r"_Wheel1A_3D_3D", .385, lambda P: (P[:, 2] < -1.45) & (P[:, 1] < .95) | (P[:, 2] > 2.05) & (P[:, 1] < 1.),
        cut=[(r"Grille[13]A", comb(4, 3), 2e-5), (r"ManufacturerPl_", PLATE, 3e-6, None, 1.2e-4)],
        retag=[(r"LightA_", within((.69, .8), (.68, .9), (2.02, 2.24)), STOP, (TAIL,)),
               (r"LightA_", within((.74, .835), (.31, .8), (-2.2, -1.77)), CREAM, (HEADLAMP,))],
        src="2022_cadillac_ct5-v_blackwing.glb", wheelbase=2.947, budget=(420000, 34000), rules=[(r"ManufacturerPl_", CREAM), (r"InteriorTillin", "trim"), (r"_CallipersCall", CALIPER), (r"^red_glass", TAIL)]),
    "mercedes-gls": {
        "src": "mersedes-_benz_gls.glb",
        "front": "+z", "off_centre": True, "wheelbase": 3.135, "rim": .76, "budget": (330000, 34000), "light": 42000,
        "wheel_parts": r"wheel_stoc|Object_4",
        "retag": [(r"^gls_rear", within((.75, .85), (1.12, 1.165), (2.3, 2.44)), AMBER), (r"^gls_rear", within((.73, .88), (1.07, 1.106)), CREAM),
                  (r"^gls_rear", within((.47, .69), (1.11, 1.18)), STOP), (r"^RearDoor", lambda P: P[:, 1] > 0, STOP)],
        "rules": [
            (r"Object_4", TYRE),
            (r"^gls_kaki.*wheel_stoc", GLOSS_BLACK),
            (r"wheel_stoc", METAL),
            (r"caliper", CALIPER),
            (r"^amdb11_brake", DISC),
            (r"gavril|block_v8|_dvig|engine_stock|subframe|swaybar|halfshaft|strut|spring|lowerarm", None),
            (r"^gls_paint", PAINT),
            (r"^gls_stop", BRAKE),
            (r"^gls_run", TAIL),
            (r"^gls_rear", RED_LENS),
            (r"^RearDoor", CREAM),
            (r"^gls_sig[lr]", AMBER),
            (r"^lsiggls", CREAM),
            (r"^gls_(fara|svet)", HEADLAMP),
            (r"^gls_glass_1.*gls_headl", CLEAR_GLASS),
            (r"^gls_glass_1.*gls_ta", None),
            (r"^mirror", CHROME),
            (r"lightglass|taillightglass", None),
            (r"^gls_glass_1.*bumper_F", GLOSS_BLACK),
            (r"^gls_glass_1.*dash", None),
            (r"^gls_glass_1|^gls_carbonn.*sunroof", GLASS),
            (r"gls_(steer|seat|int|dash)|doorpanel|dash_|int_|^gls_(interior|leather|wood|seatbelt)", "trim"),
            (r"^(gls_black_chrome|black_chrome|amdb11_misc)", CHROME),
            (r"^gls_kaki", GLOSS_BLACK),
            (r".", MATTE_BLACK),
        ],
    },
}


def classify_trim(rgba, metal):
    """Cabin trim tag from an sRGB albedo: the shades a real interior is made of."""
    r, g, b = rgba[:, 0], rgba[:, 1], rgba[:, 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    out = np.full(len(r), TRIM_BLACK)
    out[lum >= 0.06] = INTERIOR
    out[lum >= 0.16] = TRIM_GREY
    warm = (sat > 0.18) & (r > b * 1.25) & (lum >= 0.16)
    out[warm] = TRIM_TAN
    out[(lum >= 0.35) & (sat < 0.15)] = METAL
    out[(lum >= 0.35) & (sat < 0.15) & (metal > 0.5)] = CHROME
    out[(sat > 0.45) & (r > g * 2.2) & (r > b * 2.2) & (r > 0.2)] = RED_LENS
    out[(sat > 0.45) & (r > 0.4) & (g > r * 0.35) & (g < r * 0.8) & (b < g * 0.6)] = AMBER
    out[(sat > 0.35) & (b > r * 1.4) & (b > 0.1)] = TRIM_NAVY
    return out


def classify_colour(rgba, metal, rough):
    """Material tag from an sRGB albedo, for parts without a useful name."""
    r, g, b = rgba[:, 0], rgba[:, 1], rgba[:, 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    out = np.full(len(r), MATTE_BLACK)
    out[(rough < 0.35) & (lum < 0.25)] = GLOSS_BLACK
    out[(lum >= 0.25) & (sat < 0.25)] = METAL
    out[(lum >= 0.45) & (sat < 0.2) & (metal > 0.5)] = CHROME
    red = (sat > 0.45) & (r > g * 2.2) & (r > b * 2.2) & (r > 0.25)
    amber = (sat > 0.45) & (r > 0.45) & (g > r * 0.35) & (g < r * 0.8) & (b < g * 0.6)
    blue = (sat > 0.45) & (b > r * 1.6) & (b > 0.18)
    out[red] = TAIL
    out[amber] = AMBER
    out[blue] = BLUE
    return out


class COARSE:
    """Grid cell multipliers: tyre tread, cabin trim and the underside can be
    simplified harder than paint, lamps, grille and rims."""
    regions = []   # a car's own (test on position, multiplier) pairs, for its body only

    @staticmethod
    def get_scale(tags, P, N):
        m = np.ones(len(tags))
        m[tags == TYRE] = 2.6
        m[np.isin(tags, (INTERIOR, BLUE, CREAM, TRIM_GREY, TRIM_BLACK, TRIM_TAN, TRIM_NAVY))] = 2.2
        if N is not None:
            m[(P[:, 1] < 0.42) & (N[:, 1] < -0.3)] = 3.0
        m[np.isin(tags, (HEADLAMP, TAIL, BRAKE, AMBER, CHROME, RED_LENS))] = 0.6
        for test, scale in COARSE.regions:
            m[test(P)] *= scale
        return m


def weld(P, N, T, tags, cell, nbins=3):
    """Cluster vertices on a grid, splitting by material and normal so
    creases and material edges stay sharp. Returns the simplified mesh."""
    keep, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3)   # another part's vertices must not pull on these
    P, tags = P[keep], tags[keep]; N = N[keep] if N is not None else None
    key_n = np.round((N + 1) * (nbins / 2.0)).astype(np.int64) if N is not None else np.zeros((len(P), 3), np.int64)
    q = np.floor(P / (cell * COARSE.get_scale(tags, P, N))[:, None]).astype(np.int64)
    q -= q.min(0)
    key = np.zeros(len(P), np.uint64)   # one hash per cell: sorting it beats sorting rows
    for c in (q[:, 0], q[:, 1], q[:, 2], key_n[:, 0], key_n[:, 1], key_n[:, 2], tags):
        key = (key ^ c.astype(np.uint64)) * np.uint64(0x9E3779B97F4A7C15)
        key ^= key >> np.uint64(29)
    _, inv = np.unique(key, return_inverse=True)
    inv = inv.ravel()
    n = inv.max() + 1
    cnt = np.bincount(inv, minlength=n).astype(float)[:, None]
    total = lambda v: np.stack([np.bincount(inv, v[:, k], minlength=n) for k in range(3)], 1)
    NP = total(P) / cnt
    NN = total(N) if N is not None else np.zeros((n, 3))
    NT = np.zeros(n, np.int64); NT[inv] = tags
    T2 = inv[T]
    ok = (T2[:, 0] != T2[:, 1]) & (T2[:, 1] != T2[:, 2]) & (T2[:, 0] != T2[:, 2])
    T2 = T2[ok]
    # drop exact duplicate triangles
    s = np.sort(T2, 1).astype(np.int64)
    _, first = np.unique((s[:, 0] * n + s[:, 1]) * n + s[:, 2], return_index=True) if n < 2 ** 21 else np.unique(s, axis=0, return_index=True)
    T2 = T2[np.sort(first)]
    used = np.unique(T2)
    remap = np.full(n, -1); remap[used] = np.arange(len(used))
    NP, NN, NT = NP[used], NN[used], NT[used]
    if N is None or not np.any(NN):
        NN = face_normals(NP, remap[T2])
    NN /= np.maximum(np.linalg.norm(NN, axis=1, keepdims=True), 1e-9)
    return NP, NN, remap[T2], NT


def face_normals(P, T):
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    fn = np.cross(b - a, c - a)
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, T[:, k], fn)
    return N


def rounded(P, N, T, passes=2, only=None, U=None):
    """Split curved edges and bulge them to follow the vertex normals (point-normal
    triangles), so that a coarse model gets round outlines and clean reflections.
    Creases, seams and flat parts stay as they are, and so does what "only"
    (a test per vertex) leaves out. Returns P, N, T and each
    vertex's original index, plus the texture coordinates if they are given."""
    src = np.arange(len(P))
    for _ in range(passes):
        _, at = np.unique(np.round(P * 5000).astype(np.int64), axis=0, return_inverse=True); at = at.ravel()
        E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        flip = at[E[:, 0]] > at[E[:, 1]]; E[flip] = E[flip][:, ::-1]
        _, first, key, count = np.unique(at[E[:, 0]] * (at.max() + 1) + at[E[:, 1]], return_index=True, return_inverse=True, return_counts=True); key = key.ravel()
        a, b = P[E[:, 0]], P[E[:, 1]]; na, nb = N[E[:, 0]], N[E[:, 1]]; d = b - a; length = np.linalg.norm(d, axis=1)
        turn = (na * nb).sum(1); ref = first[key]
        same = ((na * na[ref]).sum(1) > .999) & ((nb * nb[ref]).sum(1) > .999)
        good = (turn < .9986) & (turn > .3) & (length > .004) & same
        if only is not None: good &= only[src[E]].all(1)
        curved = (np.bincount(key, good) == count) & (count == 2)
        half = (a + b) / 2 + np.clip(((d * nb).sum(1) / 8), -.1 * length, .1 * length)[:, None] * nb - np.clip(((d * na).sum(1) / 8), -.1 * length, .1 * length)[:, None] * na
        bend = na + nb - (2 * (d * (na + nb)).sum(1) / np.maximum(length ** 2, 1e-12))[:, None] * d
        unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
        mid_n = unit(unit(na + nb) + unit(bend))
        n0, cut = len(P), np.where(curved[key])[0]
        new = np.full(len(E), -1); new[cut] = n0 + np.arange(len(cut))
        if U is not None: U = np.vstack([U, (U[E[cut, 0]] + U[E[cut, 1]]) / 2])
        P, N, src = np.vstack([P, half[cut]]), np.vstack([N, mid_n[cut]]), np.concatenate([src, src[E[cut, 0]]])
        m = new.reshape(3, -1).T; out = [T[(m < 0).all(1)]]; k = (m >= 0).sum(1)
        for turn_ in range(3):
            order = [turn_, (turn_ + 1) % 3, (turn_ + 2) % 3]; t, q = T[:, order], m[:, order]
            s = (k == 1) & (q[:, 0] >= 0); out += [np.c_[t[s, 0], q[s, 0], t[s, 2]], np.c_[q[s, 0], t[s, 1], t[s, 2]]]
            s = (k == 2) & (q[:, 2] < 0); out += [np.c_[q[s, 0], t[s, 1], q[s, 1]], np.c_[t[s, 0], q[s, 0], q[s, 1]], np.c_[t[s, 0], q[s, 1], t[s, 2]]]
        s = k == 3; t, q = T[s], m[s]
        T = np.vstack(out + [np.c_[t[:, 0], q[:, 0], q[:, 2]], np.c_[q[:, 0], t[:, 1], q[:, 1]], np.c_[q[:, 2], q[:, 1], t[:, 2]], q])
    return (P, N, T, src) if U is None else (P, N, T, src, U)


def calmed(P, N, T, on, rounds=8):
    """Even out lumpy normals on the chosen vertices, so chrome mirrors in clean
    sweeps. Normals further than about 50 degrees apart are an edge and stay so."""
    _, at = np.unique(np.c_[np.round(P * 5000), np.round(N * 12)].astype(np.int64), axis=0, return_inverse=True); at = at.ravel()
    n = at.max() + 1; M = np.zeros((n, 3)); np.add.at(M, at, N); M /= np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)
    free = np.bincount(at, on, n) > 0
    E = np.unique(np.concatenate([at[T[:, [0, 1]]], at[T[:, [1, 2]]], at[T[:, [2, 0]]]]), axis=0); E = np.concatenate([E, E[:, ::-1]]); E = E[free[E[:, 0]]]
    for _ in range(rounds):
        k = (M[E[:, 0]] * M[E[:, 1]]).sum(1) > .64; S = M.copy()
        for c in range(3): S[:, c] += np.bincount(E[k, 0], M[E[k, 1], c], n)
        M = S / np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-9)
    N = N.copy(); N[on] = M[at[on]]
    return N


def lens(P, spec):
    """A turned lamp in place of a flat one. "box" (low corner, high corner) holds the
    source lamp, whose centre, outline and tilt it takes; "ring" is a list of
    (fraction of the radius, height, tag) from the middle out; "ribs" is the spacing
    of the moulded flutes. Mirrored left and right by the caller."""
    if "c" in spec:   # placed by hand instead: centre and radius
        Q = np.array(spec["c"]) + np.array([[-1, 0, 0], [1, 0, 0], [0, -1, 0], [0, 1, 0]]) * spec["r"]; lo, hi = Q.min(0), Q.max(0)
        spec = dict(spec, z=spec["c"][2], box=(lo, hi)); P = Q
    lo, hi = map(np.array, spec["box"]); Q = P[((P >= lo) & (P <= hi)).all(1)]
    c = (Q.min(0) + Q.max(0)) / 2; r = (Q.max(0) - Q.min(0))[:2] / 2 * spec.get("grow", 1)
    if spec.get("flat"):   # a tilted flat lamp: height follows its plane
        slope = np.linalg.lstsq(np.c_[Q[:, 0] - c[0], Q[:, 1] - c[1], np.ones(len(Q))], Q[:, 2], rcond=None)[0]
    else:
        slope = np.array([0, 0, spec["z"]])
    face, power, seg = spec["face"], spec.get("power", 2), 80
    prof = spec["ring"]; us, hs = np.array([p[0] for p in prof]), np.array([p[1] for p in prof])
    pts, nrm, tris, tags = [], [], [], []
    a = np.arange(seg) * 2 * np.pi / seg; ca, sa = np.cos(a), np.sin(a)
    x = np.sign(ca) * np.abs(ca) ** (2 / power); y = np.sign(sa) * np.abs(sa) ** (2 / power)
    base = 0
    for i in range(len(prof) - 1):
        steep = (hs[i + 1] - hs[i]) / max(1e-6, (us[i + 1] - us[i]) * r.mean()); n = max(1, spec.get("steps", 3))
        for u, h in zip(np.linspace(us[i], us[i + 1], n + 1), np.linspace(hs[i], hs[i + 1], n + 1)):
            X, Y = x * r[0] * u, y * r[1] * u
            pts.append(np.c_[c[0] + X, c[1] + Y, slope[2] + slope[0] * X + slope[1] * Y + face * h])
            s = spec.get("smooth"); st = np.interp(u, (us[:-1] + us[1:]) / 2, np.diff(hs) / np.maximum(1e-6, np.diff(us) * r.mean())) if s and prof[i][2] == prof[max(0, i - 1)][2] else steep
            nx, ny = -st * ca, -st * sa
            if spec.get("ribs") and prof[i][2] in spec.get("ribbed", (HEADLAMP, CREAM)): nx = nx + .45 * np.sin(X / spec["ribs"] * 2 * np.pi)
            if spec.get("rings") and prof[i][2] == TAIL: w = .35 * np.sin(h / spec["rings"] * 2 * np.pi); nx, ny = nx + w * ca, ny + w * sa
            nrm.append(np.c_[nx, ny, np.full(seg, float(face))]); tags.append(np.full(seg, prof[i][2]))
        j, k = np.arange(seg), (np.arange(seg) + 1) % seg
        for q in range(base, base + n * seg, seg):
            f = np.vstack([np.c_[q + j, q + seg + j, q + seg + k], np.c_[q + j, q + seg + k, q + k]]); tris.append(f if face > 0 else f[:, ::-1])
        base += (n + 1) * seg
    pts, nrm, tris, tags = np.vstack(pts), np.vstack(nrm), np.vstack(tris), np.concatenate(tags)
    return pts, nrm / np.linalg.norm(nrm, axis=1, keepdims=True), tris, tags


def components(P, T):
    _, w = np.unique(np.round(P * 2e4).astype(np.int64), axis=0, return_inverse=True)
    t = w.ravel()[T]
    n = t.max() + 1
    g = coo_matrix((np.ones(len(t) * 2), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), (n, n))
    return connected_components(g, False)[1][t[:, 0]]


def framed(P, T, spec):
    """Plain red slabs cut into lamps with a light bar round the edge, a thin black
    line and a fluted red middle. Each loose piece is one lamp; "view" is the direction
    it is looked at from, "bar" and "line" the two widths."""
    d = np.array(spec["view"], float); d /= np.linalg.norm(d)
    U = np.cross([0, 1, 0], d); U /= np.linalg.norm(U); W = np.cross(d, U)
    comp = components(np.round(P, 4), T); pts, nrm, tags = [], [], []

    def split(poly, n, c):
        """The parts of a polygon where n.x < c and where n.x > c."""
        s = poly @ n - c; low, high = [], []
        for i in range(len(poly)):
            a, b, sa, sb = poly[i], poly[(i + 1) % len(poly)], s[i], s[(i + 1) % len(poly)]
            (low if sa <= 0 else high).append(a)
            if sa * sb < 0:
                m = a + (b - a) * sa / (sa - sb); low.append(m); high.append(m)
        return [np.array(q) if len(q) > 2 else None for q in (low, high)]

    def put(poly, n, tag):
        for i in range(1, len(poly) - 1):
            pts.extend((poly[0], poly[i], poly[i + 1])); nrm.extend([n] * 3); tags.extend([tag] * 3)

    for c in np.unique(comp):
        tri = T[comp == c]; q = P[np.unique(tri)]; flat = sorted(map(tuple, np.c_[q @ U, q @ W]))
        hull = []
        for seq in (flat, flat[::-1]):   # monotone chain, counter-clockwise
            h = []
            for a in seq:
                while len(h) > 1 and (h[-1][0] - h[-2][0]) * (a[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (a[0] - h[-2][0]) <= 1e-9: h.pop()
                h.append(a)
            hull += h[:-1]
        edges = []
        for a, b in zip(hull, hull[1:] + hull[:1]):
            e = np.subtract(b, a); L = np.hypot(*e)
            if L > 1e-4: n = (U * e[1] - W * e[0]) / L; edges.append((n, a[0] * (n @ U) + a[1] * (n @ W)))
        for t in tri:
            n = np.cross(P[t[1]] - P[t[0]], P[t[2]] - P[t[0]]); area = np.linalg.norm(n)
            if area < 1e-10: continue
            n /= area; todo = P[t]
            for width, tag in ((spec["bar"], TAIL), (spec["line"], GLOSS_BLACK)):
                inset = spec["bar"] + (0 if tag == TAIL else spec["line"])
                for m, c0 in edges:
                    if todo is None: break
                    todo, rim = split(todo, m, c0 - inset)
                    if rim is not None: put(rim, n, tag)
            pitch = spec["flutes"]; i = int(np.floor((todo @ W).min() / pitch)) if todo is not None else 0
            while todo is not None:
                i += 1; strip, todo = split(todo, W, i * pitch)
                if strip is not None: g = n + W * (.45 if i % 2 else -.25); put(strip, g / np.linalg.norm(g), RED_LENS)
    return np.array(pts), np.array(nrm), np.arange(len(pts)).reshape(-1, 3), np.array(tags)


def plate(P, T, spec):
    """A number plate with raised lettering, laid on the rear bodywork at (x, y), or
    on the nose with "front"."""
    if spec.get("front"):
        turn = np.array([-1, 1, -1]); p, n, t, g = plate(P * turn, T, dict(spec, front=False))
        return p * turn, n * turn, t, g
    from PIL import ImageFont
    (cx, cy), (w, h) = spec["at"], spec["size"]
    im = Image.new("L", (1200, int(1200 * h / w)), 255); pen = ImageDraw.Draw(im); W, H = im.size
    face = lambda k: ImageFont.truetype("/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf", int(H * k))
    font = face(.82 * min(1, .9 * W / pen.textlength(" ".join(spec["text"]), font=face(.82))))
    pen.text((W / 2, H * .55), " ".join(spec["text"]), font=font, fill=0, anchor="mm")
    codes = np.where(np.asarray(im) < 128, GLOSS_BLACK, CREAM)
    # Depth and lean of the panel behind it, from the triangles across the middle.
    def depth(y):
        A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
        d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); ok = np.abs(d) > 1e-12
        u = ((cx + .02 - A[ok, 0]) * (C[ok, 1] - A[ok, 1]) - (C[ok, 0] - A[ok, 0]) * (y - A[ok, 1])) / d[ok]
        v = ((B[ok, 0] - A[ok, 0]) * (y - A[ok, 1]) - (cx + .02 - A[ok, 0]) * (B[ok, 1] - A[ok, 1])) / d[ok]
        on = (u >= 0) & (v >= 0) & (u + v <= 1)
        return (A[ok, 2] + u * (B[ok, 2] - A[ok, 2]) + v * (C[ok, 2] - A[ok, 2]))[on].max()
    lo, hi = depth(cy - h / 2), depth(cy + h / 2)
    n = np.array([0, lo - hi, h]); n = n / np.linalg.norm(n)
    q = np.array([[cx + sx * w / 2, cy + sy * h / 2, (hi if sy > 0 else lo) + spec.get("lift", .012)] for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    p, t = decal_cut.cut({"pos": q, "nrm": np.tile(n, (4, 1)), "uv": np.array([[0, .999], [.999, .999], [.999, 0], [0, 0]]), "tri": np.array([[0, 1, 2], [0, 2, 3]])}, codes, .0012, None, .02)
    back = q - n * .01   # its thickness
    rim, ed = [], np.array([[0, 1], [1, 2], [2, 3], [3, 0]])
    for a, b in ed: rim += [q[a], back[a], back[b], q[a], back[b], q[b]]
    rim = np.array(rim); rn = np.repeat(np.cross(rim[1::3] - rim[::3], rim[2::3] - rim[::3]), 3, 0)
    pts = np.vstack([p["pos"], rim])
    return pts, np.vstack([p["nrm"], rn / np.linalg.norm(rn, axis=1, keepdims=True)]), np.arange(len(pts)).reshape(-1, 3), np.concatenate([t, np.full(len(rim), CREAM)])


def reduce_to(P, N, T, tags, target, lo=0.0005, hi=0.6, nbins=3):
    """Grid weld with the finest cell that meets the triangle budget."""
    best = weld(P, N, T, tags, lo, nbins)
    if len(best[2]) <= target:
        return best
    for _ in range(14):
        mid = (lo * hi) ** 0.5
        res = weld(P, N, T, tags, mid, nbins)
        if len(res[2]) > target:
            lo = mid
        else:
            hi, best = mid, res
    if len(best[2]) > target:
        best = weld(P, N, T, tags, hi, nbins)
    return best


def occlusion(P, N, tags):
    occ = np.full(len(P), 232.0)
    occ[tags == INTERIOR] = 196
    occ[np.isin(tags, (MATTE_BLACK, GLOSS_BLACK)) & (P[:, 1] < 0.45)] = 170
    down = N[:, 1] < -0.6
    occ[down] -= 45
    return np.clip(occ, 60, 255).astype(np.int16)


def pack(P, N, T, tags, k):
    v = np.zeros((len(P), 8), np.int16)
    v[:, :3] = np.clip(np.round(P * k), -32767, 32767)
    v[:, 3:6] = np.clip(np.round(N * 32767), -32767, 32767)
    v[:, 6] = tags
    v[:, 7] = occlusion(P, N, tags)
    return struct.pack("<2I", len(v), T.size) + v.tobytes() + T.astype(np.uint32).tobytes()


def outside(P, T):
    """Triangles that can be seen from around the car."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("bc", os.path.join(ROOT, "tools", "build-cockpit.py"))
    bc = importlib.util.module_from_spec(spec); spec.loader.exec_module(bc)
    os.makedirs(bc.CACHE, exist_ok=True)
    C, W, H = bc.lib(), 1400, 800
    t = np.ascontiguousarray(T.astype(np.int32)); seen = np.zeros(len(t), bool)
    for pitch in (-.02, -.3, -.75, -1.5):
        for yaw in np.arange(0, 2 * np.pi, np.pi / 8) if pitch > -1 else (0,):
            d = np.array([np.sin(yaw) * np.cos(pitch), np.sin(pitch), -np.cos(yaw) * np.cos(pitch)])
            v = bc.project(P, np.array([0, .6, 0]) - d * 9, yaw, pitch, 24, W, H)
            z = np.zeros(W * H, np.float32); i = np.full(W * H, -1, np.int32)
            C.raster(bc.fp(v), bc.ip(t), len(t), W, H, bc.fp(z), bc.ip(i))
            seen[np.unique(i[i >= 0])] = True
    return seen


def convert(name, cfg, outdir, lite=None):
    parts, info = meshio_car.load(os.path.join(SRC, cfg["src"]))
    P, N, T, TAG, WHEEL, LAB = [], [], [], [], [], []
    labels, colour, looks, coords, pictures = [], [], [], [], []
    base = 0
    if cfg.get("scale"):  # a model stored in metres; the cuts below expect hundredths
        parts = [dict(p, pos=p["pos"] * cfg["scale"]) for p in parts]
    if cfg.get("names"):
        parts = [dict(p, mat=cfg["names"](p["mat"])) for p in parts]
    rules = [(re.compile(rx), v) for rx, v in cfg["rules"]]
    twice = set()
    for p in parts:
        label = p["mat"] + "|" + p["name"]
        action = MATTE_BLACK
        for rx, v in rules:
            if rx.search(label):
                action = v
                break
        if action is None:
            continue
        if action == "auto" and cfg.get("wheel_hubs") and np.abs(p["pos"][:, 0]).min() > 0.55:
            q = p["pos"]
            for hz, hy, hr in cfg["wheel_hubs"]:
                if np.hypot(q[:, 2] - hz, q[:, 1] - hy).max() < hr + 0.02:
                    action = "wheel"
                    break
        used = np.unique(p["tri"])
        if len(used) < len(p["pos"]):
            remap = np.full(len(p["pos"]), -1); remap[used] = np.arange(len(used))
            p = dict(p, pos=p["pos"][used], tri=remap[p["tri"]],
                     nrm=p["nrm"][used] if p["nrm"] is not None else None,
                     rgba=p["rgba"][used] if "rgba" in p else None,
                     uv=p["uv"][used] if p.get("uv") is not None else None)
            if p["rgba"] is None:
                p.pop("rgba")
        if cfg.get("once") and re.search(cfg["once"], label):   # laid double in the source
            mark = (label.split("|")[0], np.round(p["pos"], 4).tobytes())
            if mark in twice:
                continue
            twice.add(mark)
        cutter = next((c for c in cfg.get("cut", []) if re.search(c[0], label)), None)
        coded = None
        if cutter:
            try:
                codes = cutter[1](info["images"], p)
            except KeyError:   # a plain part of a material that has pictures elsewhere
                codes = np.full((1, 1), 99)
                p = dict(p, uv=p["uv"] if p.get("uv") is not None else np.zeros((len(p["pos"]), 2)))
            p, coded = decal_cut.cut(dict(p), codes, *cutter[2:])
            p["rgba"] = np.full((len(p["pos"]), 4), 0.2)
        n = len(p["pos"])
        nrm = p["nrm"] if p["nrm"] is not None else np.zeros((n, 3))
        if action == "auto":
            rgba = p.get("rgba", np.full((n, 4), 0.2))
            if p.get("blend") and np.median(rgba[:, 3]) < 0.6:
                tags = np.full(n, GLASS)
            else:
                tags = classify_colour(rgba, p.get("metal", 0.0), p.get("rough", 0.5))
        elif action == "trim":
            tags = classify_trim(p.get("rgba", np.full((n, 4), 0.05)), p.get("metal", 0.0))
            if os.environ.get("CAR_TRIM"):
                print(f"trim {label[:44]:44s} n={n:6d} rgba={'rgba' in p} " + " ".join(f"{t}:{c}" for t, c in zip(*np.unique(tags, return_counts=True))))
        elif isinstance(action, int):
            tags = np.full(n, action)
        else:
            tags = np.full(n, -1 if action == "wheel" else -2)
        if coded is not None:  # 99 keeps the rule's own tag, 98 cuts away
            tags = np.where(coded == 99, tags, np.where(coded == 98, DROP, coded))
        P.append(p["pos"]); N.append(nrm); T.append(p["tri"] + base); TAG.append(tags)
        on_wheel = action in ("wheel",) or action in (TYRE, RIM) or bool(re.search(cfg.get("wheel_parts", "^$"), label))
        WHEEL.append(np.full(n, on_wheel))
        LAB.append(np.full(n, len(labels))); labels.append(label)
        colour.append(np.asarray(p["rgba"], float) if p.get("rgba") is not None else np.full((n, 4), 0.2))
        coords.append(p["uv"] if p.get("uv") is not None else np.zeros((n, 2)))
        pictures.append(str(p["img"]) if p.get("uv") is not None and p.get("img") is not None else "")
        looks.append((float(p.get("metal") or 0.0), float(p.get("rough") if p.get("rough") is not None else 0.5), bool(p.get("blend"))))
        base += n
    P = np.concatenate(P); N = np.concatenate(N); T = np.concatenate(T)
    TAG = np.concatenate(TAG); WHEEL = np.concatenate(WHEEL); LAB = np.concatenate(LAB)

    # FBX files can be Z-up; bring everything to Y-up.
    if info.get("upAxis") == 2:
        R = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
        P, N = P @ R.T, N @ R.T

    # Length runs along z.
    ext = P.max(0) - P.min(0)
    if ext[0] > ext[2]:
        R = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float)
        P, N = P @ R.T, N @ R.T

    if cfg["front"] == "+z":
        R = np.diag([-1.0, 1.0, -1.0])
        P, N = P @ R.T, N @ R.T

    if cfg.get("off_centre"):
        P[:, 0] -= (P[:, 0].min() + P[:, 0].max()) / 2

    # Road wheels that share a mesh with a spare: whole triangles near a hub.
    if cfg.get("wheel_tris"):
        wt_ = cfg["wheel_tris"]; rx = re.compile(wt_["mat"])
        near = np.zeros(len(P), bool)
        for hz, hy, hr in wt_["hubs"]:
            hz = -hz if cfg["front"] == "+z" else hz
            near |= np.hypot(P[:, 2] - hz, P[:, 1] - hy) < hr
        mine = np.array([bool(rx.search(l)) for l in labels])[LAB]
        WHEEL = np.where(mine, near & (np.abs(P[:, 0]) > wt_["x"]), WHEEL)

    # Rim pieces that share a material (and so a part) with the body: move each
    # triangle that lies wholly inside a rim circle, outboard of the tyre's
    # inner wall, onto the wheel. Source space, like "wheel_hubs".
    if cfg.get("rim_tris"):
        tyre0 = WHEEL & np.isin(TAG, (TYRE, -1))
        on = np.zeros(len(P), bool)
        for hz, hy, hr in cfg["rim_tris"]:
            near = tyre0 & (np.hypot(P[:, 2] - hz, P[:, 1] - hy) < hr * 1.6)
            inner = np.abs(P[near, 0]).min() - 0.015
            on |= (np.hypot(P[:, 2] - hz, P[:, 1] - hy) < hr) & (np.abs(P[:, 0]) > inner)
        cand = ~WHEEL & on & ~np.isin(TAG, (DISC, CALIPER))
        tw = np.where(cand[T].all(1))[0]
        if len(tw):
            old = T[tw].ravel()
            new = np.arange(len(P), len(P) + len(old))
            P = np.concatenate([P, P[old]]); N = np.concatenate([N, N[old]])
            LAB = np.concatenate([LAB, LAB[old]]); WHEEL = np.concatenate([WHEEL, np.ones(len(old), bool)])
            t = TAG[old].copy()
            t[np.isin(t, (PAINT, INTERIOR, CREAM))] = RIM
            TAG = np.concatenate([TAG, t])
            T = T.copy(); T[tw] = new.reshape(-1, 3)
            if os.environ.get("CAR_HUBS"):
                print("rim_tris moved", len(tw), "triangles; tags", dict(zip(*np.unique(t, return_counts=True))))

    # Wheels: split into four corners and measure each hub from its tyre.
    wv = WHEEL.copy()
    tyre = wv & np.isin(TAG, (TYRE, -1))
    quad = (P[:, 0] > 0).astype(int) * 2 + (P[:, 2] > (P[tyre, 2].min() + P[tyre, 2].max()) / 2).astype(int)
    hub = {}
    for qd in range(4):
        sel = wv & (quad == qd)
        t = P[tyre & (quad == qd)]
        trim = cfg.get("tyre_trim", 0.2)  # share of stray points; 0 where the tread itself is only a few
        lo, hi = np.percentile(t, trim, axis=0), np.percentile(t, 100 - trim, axis=0)
        hub[qd] = (lo + hi) / 2, (hi[1] - lo[1]) / 2, sel
    if os.environ.get("CAR_HUBS"):
        for q in range(4):
            print("hub", q, np.round(hub[q][0], 3), round(float(hub[q][1]), 3), int(hub[q][2].sum()))
        for li in np.unique(LAB[wv]):
            q = P[wv & (LAB == li)]
            print("  wheel part", labels[li][-40:], len(q), q.min(0).round(2), q.max(0).round(2))
    zs = sorted([hub[q][0][2] for q in range(4)])
    wb_src = (zs[2] + zs[3]) / 2 - (zs[0] + zs[1]) / 2
    if os.environ.get('CAR_DEBUG'):
        print({q: (hub[q][0].round(4), round(hub[q][1], 4), int(hub[q][2].sum())) for q in hub}, 'wb', wb_src)
    s = cfg["wheelbase"] / wb_src
    P = P * s
    hub = {q: (c * s, r * s, sel) for q, (c, r, sel) in hub.items()}
    ground = min(c[1] - r for c, r, _ in hub.values())
    P[:, 1] -= ground
    hub = {q: (c - np.array([0, ground, 0]), r, sel) for q, (c, r, sel) in hub.items()}
    body = ~wv
    bx = float(np.mean([c[0] for c, _, _ in hub.values()]))
    bz = (P[body, 2].min() + P[body, 2].max()) / 2
    P[:, 0] -= bx; P[:, 2] -= bz
    hub = {q: (c - np.array([bx, 0, bz]), r, sel) for q, (c, r, sel) in hub.items()}

    # Lamps: front half headlamps, rear half tail lamps.
    lamp = TAG == -2
    TAG[lamp & (P[:, 2] < 0)] = HEADLAMP
    TAG[lamp & (P[:, 2] >= 0)] = TAIL
    # Red pieces in the front half are reflectors or badges, not tail lamps.
    TAG[(TAG == TAIL) & (P[:, 2] < -0.5)] = RED_LENS
    if "front_red" in cfg:
        TAG[(TAG == RED_LENS) & (P[:, 2] < -1.5) & (P[:, 1] < 1.5)] = cfg["front_red"]
    if os.environ.get("CAR_DUMP"):
        # vertices added by rim_tris repeat the wheel's colour; nothing indoors uses them
        C = np.concatenate(colour); C = np.concatenate([C, np.full((len(P) - len(C), 4), 0.2)])
        U = np.concatenate(coords); U = np.concatenate([U, np.zeros((len(P) - len(U), 2))])
        import pickle
        with open(os.environ["CAR_DUMP"] + ".img", "wb") as f:
            pickle.dump({str(k): v for k, v in info.get("images", {}).items()}, f)
        np.savez(os.environ["CAR_DUMP"], U=U, pictures=np.array(pictures), P=P, N=N, T=T, TAG=TAG, LAB=LAB, WHEEL=WHEEL, C=C,
                 labels=np.array(labels), looks=np.array(looks, float))
        raise SystemExit
    if os.environ.get("CAR_PROBE"):
        x, y, z, r = map(float, os.environ["CAR_PROBE"].split(","))
        d = np.sqrt(np.sum((P - np.array([x, y, z])) ** 2, 1)); inside = d < r
        for li in np.unique(LAB[inside]):
            m = inside & (LAB == li)
            q = P[m]
            print(f"{labels[li][:48]:48s} n={m.sum():5d} tag={np.bincount(TAG[m]+2).argmax()-2:3d} "
                  f"x {q[:,0].min():.3f}..{q[:,0].max():.3f} y {q[:,1].min():.3f}..{q[:,1].max():.3f} z {q[:,2].min():.3f}..{q[:,2].max():.3f} radial {np.hypot(q[:,0]-x,q[:,1]-y).min():.3f}..{np.hypot(q[:,0]-x,q[:,1]-y).max():.3f}")
        raise SystemExit
    # Retag: one source material where a test on game-space position passes
    # (a headliner above a height, say). Runs before the zones.
    # An optional fourth item limits it to vertices that already carry one of
    # those tags.
    for rx, test, tag, *only in cfg.get("retag", []):
        rx = re.compile(rx)
        hit = np.array([bool(rx.search(l)) for l in labels])[LAB] & test(P)
        if only:
            hit &= np.isin(TAG, only[0])
        TAG[hit] = tag
    # Zones: re-tag one source material inside a sphere, optionally only within
    # a radial band around the z axis through the centre (round lamps, badges).
    for zn in cfg.get("zones", []):
        rx = re.compile(zn["mat"])
        hit = np.array([bool(rx.search(l)) for l in labels])[LAB]
        for sx in ((1, -1) if zn.get("mirror") else (1,)):
            cx, cy, cz = zn["c"]; cx *= sx
            inside = np.sum((P - np.array([cx, cy, cz])) ** 2, 1) < zn["r"] ** 2
            rad = np.hypot(P[:, 0] - cx, P[:, 1] - cy)
            band = (rad >= zn.get("rmin", 0)) & (rad < zn.get("rmax", 9))
            front = P[:, 2] < zn.get("zmax", 9)
            TAG[hit & inside & band & front] = DROP if zn["tag"] == "drop" else zn["tag"]
    if (TAG == DROP).any():
        T = T[~(TAG[T] == DROP).any(1)]
        TAG[TAG == DROP] = GLOSS_BLACK
    # A triangle whose corners carry different tags would blend through the
    # tags in between in the shader (14 -> 18 passes the caliper red), so
    # give each mixed triangle its own corners with its majority tag.
    tt = TAG[T]
    mixed = np.where((tt != tt[:, :1]).any(1))[0]
    if len(mixed):
        major = np.where(tt[mixed, 1] == tt[mixed, 2], tt[mixed, 1], tt[mixed, 0])
        old = T[mixed].ravel()
        new = np.arange(len(P), len(P) + len(old))
        P = np.concatenate([P, P[old]]); N = np.concatenate([N, N[old]])
        WHEEL = np.concatenate([WHEEL, WHEEL[old]]); LAB = np.concatenate([LAB, LAB[old]])
        TAG = np.concatenate([TAG, np.repeat(major, 3)])
        T = T.copy(); T[mixed] = new.reshape(-1, 3)
        hub = {q: (c, r, np.concatenate([sel, sel[old]])) for q, (c, r, sel) in hub.items()}
        body = np.concatenate([body, body[old]])

    # Wheel geometry: front-right wheel (x>0, z<0) becomes the template.
    fr = [q for q in hub if hub[q][0][0] > 0 and hub[q][0][2] < 0][0]
    rr = [q for q in hub if hub[q][0][0] > 0 and hub[q][0][2] > 0][0]
    fl = [q for q in hub if hub[q][0][0] < 0 and hub[q][0][2] < 0][0]
    rl = [q for q in hub if hub[q][0][0] < 0 and hub[q][0][2] > 0][0]
    c_fr, r_fr, sel_fr = hub[fr]
    r_rear = (hub[rr][1] + hub[rl][1]) / 2
    r_front = (hub[fr][1] + hub[fl][1]) / 2
    z_rear = (hub[rr][0][2] + hub[rl][0][2]) / 2
    z_front = (hub[fr][0][2] + hub[fl][0][2]) / 2
    offset = (hub[fr][0][0] - hub[fl][0][0] + hub[rr][0][0] - hub[rl][0][0]) / 4

    tri_w = sel_fr[T].all(1)
    WP = P - c_fr
    WP[:, 1:] *= r_rear / r_fr  # the game scales one mesh per axle from the rear radius
    rho = np.hypot(WP[:, 1], WP[:, 2])
    wtag = TAG.copy()
    split = wtag == -1
    wtag[split & (rho > cfg["rim"] * r_rear)] = TYRE
    wtag[split & (rho <= cfg["rim"] * r_rear)] = cfg.get("rim_tag", RIM)
    tri_b = body[T].all(1)

    k = 1e4 if np.abs(P).max() > 2.7 else 12e3
    magic = 827479124 if k == 1e4 else 827479123
    header = struct.pack("<I6f", magic, offset, r_rear, r_front, z_rear, z_front, float(P[body, 2].max()))

    # Badges the source only has as a texture: a three-pointed star in a ring, built as
    # real chrome geometry standing just proud of the badge disc.
    for bd in cfg.get("badges", []):
        cx, cy, cz = bd["c"]; ro, ri = bd["r"], bd["r"] * 0.88
        pts, tris = [], []
        def tri(a, b, c):
            n = np.cross(np.subtract(b, a), np.subtract(c, a)); n = n / (np.linalg.norm(n) + 1e-12)
            if n[2] > 0: b, c, n = c, b, -n   # face forward (-z)
            base = len(pts); pts.extend([(a, n), (b, n), (c, n)]); tris.append((base, base + 1, base + 2))
        seg = 64
        for i in range(seg):
            a0, a1 = 2 * np.pi * i / seg, 2 * np.pi * (i + 1) / seg
            q = [(cx + r * np.cos(a), cy + r * np.sin(a), cz - 0.004) for r, a in ((ri, a0), (ro, a0), (ro, a1), (ri, a1))]
            tri(q[0], q[1], q[2]); tri(q[0], q[2], q[3])
        hub_pt = (cx, cy, cz - 0.013)
        for k_ in range(3):
            th = np.pi / 2 + k_ * 2 * np.pi / 3
            tip = (cx + ri * np.cos(th), cy + ri * np.sin(th), cz - 0.004)
            l = (cx + 0.016 * np.cos(th + np.pi / 3), cy + 0.016 * np.sin(th + np.pi / 3), cz - 0.004)
            r_ = (cx + 0.016 * np.cos(th - np.pi / 3), cy + 0.016 * np.sin(th - np.pi / 3), cz - 0.004)
            tri(tip, l, hub_pt); tri(tip, hub_pt, r_)
        n0 = len(P)
        P = np.vstack([P, np.array([q for q, _ in pts])]); N = np.vstack([N, np.array([n for _, n in pts])])
        TAG = np.concatenate([TAG, np.full(len(pts), bd.get("tag", CHROME))])
        body = np.concatenate([body, np.ones(len(pts), bool)])
        WP = np.vstack([WP, np.zeros((len(pts), 3))]); wtag = np.concatenate([wtag, np.full(len(pts), GLOSS_BLACK)])
        T = np.vstack([T, np.array(tris) + n0]); tri_b = np.concatenate([tri_b, np.ones(len(tris), bool)])
        tri_w = np.concatenate([tri_w, np.zeros(len(tris), bool)])

    was = np.array([bool(re.search(cfg.get("lens_part", "^$"), l)) for l in labels])[LAB]
    lamps = [lens(P[:len(LAB)][was], s) for s in cfg.get("lenses", [])]
    for fr_ in cfg.get("framed", []):
        slab = np.zeros(len(P), bool)
        slab[:len(LAB)] = np.array([bool(re.search(fr_["mat"], l)) for l in labels])[LAB] & fr_["test"](P[:len(LAB)])
        own = slab[T].all(1)
        lamps.append(framed(P, T[own & (P[T][:, :, 0].min(1) > 0)], fr_))
        T, tri_b, tri_w = T[~own], tri_b[~own], tri_w[~own]
    singles = []
    signs = [plate(P, T[tri_b], s) for s in cfg.get("plates", [])]  # added after the reduction, which would eat the lettering
    for bl in cfg.get("bold", []):   # thin strips made wider with shifted copies
        hit = np.zeros(len(P), bool)
        hit[:len(LAB)] = np.array([bool(re.search(bl["mat"], l)) for l in labels])[LAB] & bl["test"](P[:len(LAB)])
        t = T[hit[T].all(1)]
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (0, 0)):
            out = np.array([0, 0, bl["out"]]) + np.array([np.sign(P[t.ravel(), 0]) * dx, np.full(t.size, dy), np.full(t.size, -dx * .7)]).T * bl["by"]
            singles.append((P[t.ravel()] + out, N[t.ravel()], np.arange(t.size).reshape(-1, 3), np.full(t.size, TAIL)))
    if cfg.get("round"):   # a coarse source: round off its bodywork
        P, N, T_, src = rounded(P, N, T[tri_b], cfg["round"], np.isin(TAG, cfg.get("round_tags", (CHROME,))))
        TAG, wtag, WP, body = TAG[src], wtag[src], WP[src], body[src]; LAB = LAB[src] if len(LAB) == len(WHEEL) else LAB
        if cfg.get("calm"): N = calmed(P, N, T_, (TAG == CHROME) & cfg["calm"](P))
        T = np.vstack([T_, T[tri_w]]); tri_b = np.arange(len(T)) < len(T_); tri_w = ~tri_b

    for p, n, t, g in singles + lamps + [(p * [-1, 1, 1], n * [-1, 1, 1], t[:, ::-1], g) for p, n, t, g in lamps]:
        n0 = len(P); P, N, T = np.vstack([P, p]), np.vstack([N, n]), np.vstack([T, t + n0])
        TAG, body = np.concatenate([TAG, g]), np.concatenate([body, np.ones(len(p), bool)])
        WP = np.vstack([WP, np.zeros((len(p), 3))]); wtag = np.concatenate([wtag, np.full(len(p), GLOSS_BLACK)])
        tri_b, tri_w = np.concatenate([tri_b, np.ones(len(t), bool)]), np.concatenate([tri_w, np.zeros(len(t), bool)])

    # Round headlamps the source lacks: a chrome rim and a domed lens facing forward,
    # mirrored left and right (game space).
    for hl in cfg.get("round_lamps", []):
        x, y, z = hl["c"]; r = hl["r"]; seg = 40
        rings = [(0, 0), (.45, .3), (.8, .6), (.88, .7)]
        for sx in (1, -1):
            for lo, hi, tag in ((0, 4, HEADLAMP), (4, 6, CHROME)):
                rs = (rings + [(.88, .2), (1, .9)])[lo:hi]; a = np.arange(seg) * 2 * np.pi / seg
                pts = np.vstack([np.c_[sx * x + r * u * np.cos(a), y + r * u * np.sin(a), np.full(seg, z - .0004 * (1 - u))] for u, _ in rs])
                nrm = np.vstack([np.c_[v * np.cos(a), v * np.sin(a), np.full(seg, -(1 - v * v) ** .5)] for _, v in rs])
                i, j = np.arange(seg), (np.arange(seg) + 1) % seg
                tris = np.vstack([np.vstack([np.c_[b + i, b + seg + j, b + seg + i], np.c_[b + i, b + j, b + seg + j]]) for b in range(0, seg * (len(rs) - 1), seg)])
                n0 = len(P); P = np.vstack([P, pts]); N = np.vstack([N, nrm]); own = np.ones(len(pts), bool)
                TAG = np.concatenate([TAG, np.full(len(pts), tag)]); body = np.concatenate([body, own])
                WP = np.vstack([WP, np.zeros((len(pts), 3))]); wtag = np.concatenate([wtag, np.full(len(pts), GLOSS_BLACK)])
                T = np.vstack([T, tris + n0]); tri_b = np.concatenate([tri_b, np.ones(len(tris), bool)]); tri_w = np.concatenate([tri_w, np.zeros(len(tris), bool)])

    # Lamp strips the source lacks: polylines in game space (x, y) on the rear face,
    # mirrored left and right, laid just proud of the rearmost body surface there.
    for st in cfg.get("rear_strips", []):
        hw = st["w"] / 2
        surf = body & (TAG != GLASS) & (P[:, 2] > 0.5)
        def depth(x, y):
            Q = P[:len(surf)]
            m = surf & (np.abs(Q[:, 0] - x) < 0.035) & (np.abs(Q[:, 1] - y) < 0.03)
            return float(Q[m, 2].max()) + 0.008 if m.any() else None
        for sx in (1, -1):
            pts, tris = [], []
            line = [(sx * x, y) for x, y in st["line"]]
            for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
                d = np.array([x1 - x0, y1 - y0]); n2 = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9) * hw
                corners = [(x0 - n2[0], y0 - n2[1]), (x0 + n2[0], y0 + n2[1]), (x1 + n2[0], y1 + n2[1]), (x1 - n2[0], y1 - n2[1])]
                zs = [depth(cx, cy) for cx, cy in corners]
                if None in zs:
                    continue
                b0 = len(pts)
                pts.extend([(cx, cy, cz) for (cx, cy), cz in zip(corners, zs)])
                tris.extend([(b0, b0 + 2, b0 + 1), (b0, b0 + 3, b0 + 2)] if sx * d[0] >= 0 else [(b0, b0 + 1, b0 + 2), (b0, b0 + 2, b0 + 3)])
            if not pts:
                continue
            n0 = len(P)
            P = np.vstack([P, np.array(pts)]); N = np.vstack([N, np.tile([0.0, 0.0, 1.0], (len(pts), 1))])
            TAG = np.concatenate([TAG, np.full(len(pts), st.get("tag", TAIL))])
            body = np.concatenate([body, np.ones(len(pts), bool)])
            WP = np.vstack([WP, np.zeros((len(pts), 3))]); wtag = np.concatenate([wtag, np.full(len(pts), GLOSS_BLACK)])
            T = np.vstack([T, np.array(tris) + n0]); tri_b = np.concatenate([tri_b, np.ones(len(tris), bool)])
            tri_w = np.concatenate([tri_w, np.zeros(len(tris), bool)])

    # An engine cover and rear grille for a source whose engine bay is open
    # (game space). The deck follows the fender edge heights "edge" [(z, y)],
    # between |x| < "width" [(z, x)]; body colour ahead of "louvre_from",
    # louvred black behind it; a slatted grille closes the tail at "tail_z".
    dk = cfg.get("rear_deck")
    if dk:
        pts, tris, tags = [], [], []
        def quad(a, b, c, d, tag, up=None):
            a, b, c, d = map(np.asarray, (a, b, c, d))
            n = np.cross(b - a, d - a); n = n / (np.linalg.norm(n) + 1e-12)
            if up is not None and np.dot(n, up) < 0:
                b, d = d, b; n = -n
            base = len(pts)
            for q in (a, b, c, d):
                pts.append((q, n))
            tris.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])
            tags.extend([tag, tag])
        ez, ey = np.array(dk["edge"]).T
        wz, wx = np.array(dk["width"]).T
        z0, z1, zl = dk["z"][0], dk["z"][1], dk["louvre_from"]
        def half(z): return float(np.interp(z, wz, wx))
        def deck_y(x, z):
            h = half(z)
            return float(np.interp(z, ez, ey)) - 0.012 + dk.get("crown", 0.025) * (1 - min(1.0, (x / h) ** 2))
        nx = 12
        zs = np.unique(np.r_[np.arange(z0, z1, 0.03), z1, zl])
        pitch, lw = dk.get("pitch", 0.055), dk.get("louvre_half", 0.46)
        for za, zb in zip(zs[:-1], zs[1:]):
            louvred = za >= zl - 1e-6
            slat = louvred and int((za - zl) / pitch + 1e-6) % 2 == 0
            for i in range(nx):
                ua, ub = -1 + 2 * i / nx, -1 + 2 * (i + 1) / nx
                xa0, xb0, xa1, xb1 = ua * half(za), ub * half(za), ua * half(zb), ub * half(zb)
                inner = louvred and max(abs(ua), abs(ub)) * max(half(za), half(zb)) <= lw + 1e-6
                tag = PAINT if not louvred else ((GLOSS_BLACK if slat else MATTE_BLACK) if inner else GLOSS_BLACK)
                lift = 0.006 if inner and slat else 0.0
                quad((xa0, deck_y(xa0, za) + lift, za), (xb0, deck_y(xb0, za) + lift, za),
                     (xb1, deck_y(xb1, zb) + lift, zb), (xa1, deck_y(xa1, zb) + lift, zb), tag, up=(0, 1, 0))
        # rear grille: horizontal slats from the bumper up to the deck's trailing edge
        gz, gw, gy0 = dk["tail_z"], dk["tail_half"], dk["tail_bottom"]
        top = deck_y(0, z1)
        ys = np.arange(gy0, top, 0.022)
        for j, (ya, yb) in enumerate(zip(ys[:-1], np.r_[ys[1:-1], top])):
            for i in range(nx):
                xa, xb = -gw + 2 * gw * i / nx, -gw + 2 * gw * (i + 1) / nx
                ta, tb = min(yb, deck_y(xa, z1)), min(yb, deck_y(xb, z1))
                if ta <= ya + 1e-4 and tb <= ya + 1e-4:
                    continue
                dz = 0.006 if j % 2 == 0 else 0.0
                quad((xa, ya, gz + dz), (xb, ya, gz + dz), (xb, max(tb, ya), gz + dz), (xa, max(ta, ya), gz + dz),
                     GLOSS_BLACK if j % 2 == 0 else MATTE_BLACK, up=(0, 0, 1))
        # twin centre exhausts, hexagonal like the SVJ's
        for ex in dk.get("exhausts", []):
            cx, cy, r, za, zb = ex
            for sx in (1, -1):
                for k_ in range(6):
                    a0, a1 = np.pi / 6 + k_ * np.pi / 3, np.pi / 6 + (k_ + 1) * np.pi / 3
                    p0 = (sx * cx + r * np.cos(a0), cy + r * np.sin(a0)); p1 = (sx * cx + r * np.cos(a1), cy + r * np.sin(a1))
                    quad((p0[0], p0[1], za), (p1[0], p1[1], za), (p1[0], p1[1], zb), (p0[0], p0[1], zb), CHROME)
                    # dark bore, set slightly back from the lip
                    quad((sx * cx, cy, zb - 0.03), (p0[0] * .82 + sx * cx * .18, p0[1] * .82 + cy * .18, zb - 0.03),
                         (p1[0] * .82 + sx * cx * .18, p1[1] * .82 + cy * .18, zb - 0.03), (sx * cx, cy, zb - 0.03), MATTE_BLACK, up=(0, 0, 1))
        n0 = len(P)
        P = np.vstack([P, np.array([q for q, _ in pts])]); N = np.vstack([N, np.array([n for _, n in pts])])
        vt = np.repeat(np.array(tags), 3)
        # quads give 4 vertices, 2 triangles: tag vertices by their triangle
        vtag = np.zeros(len(pts), int)
        for (a, b, c), t in zip(tris, tags):
            vtag[[a, b, c]] = t
        TAG = np.concatenate([TAG, vtag])
        body = np.concatenate([body, np.ones(len(pts), bool)])
        WP = np.vstack([WP, np.zeros((len(pts), 3))]); wtag = np.concatenate([wtag, np.full(len(pts), GLOSS_BLACK)])
        T = np.vstack([T, np.array(tris) + n0]); tri_b = np.concatenate([tri_b, np.ones(len(tris), bool)])
        tri_w = np.concatenate([tri_w, np.zeros(len(tris), bool)])

    if cfg.get("hide"):  # detail under the bodywork that nobody can see
        rx = re.compile(cfg["hide"]); mine = np.append([bool(rx.search(l)) for l in labels], False)
        lab = np.concatenate([LAB, np.full(len(P) - len(LAB), len(labels))])
        solid = np.where(tri_b & ~(TAG[T] == GLASS).all(1))[0]
        seen = np.ones(len(T), bool); seen[solid] = outside(P, T[solid])
        tri_b = tri_b & (seen | ~mine[lab[T[:, 0]]])

    # one finish to a triangle: where a border runs through one, give it vertices of its own
    for part, wheel in ((tri_b, False), (tri_w, True)):
        tag = wtag if wheel else TAG
        tris = np.where(part)[0]; t = tag[T[tris]]; mixed = tris[(t != t[:, :1]).any(1)]
        if not len(mixed): continue
        t = tag[T[mixed]]; v = T[mixed].ravel(); own = np.repeat(np.where(t[:, 1] == t[:, 2], t[:, 1], t[:, 0]), 3)
        T[mixed] = np.arange(len(P), len(P) + len(v)).reshape(-1, 3)
        P, N, WP = np.vstack([P, P[v]]), np.vstack([N, N[v]]), np.vstack([WP, WP[v]])
        body = np.concatenate([body, body[v]])
        TAG, wtag = np.concatenate([TAG, TAG[v] if wheel else own]), np.concatenate([wtag, own if wheel else wtag[v]])

    def build(budget_body, budget_wheel, nbins):
        COARSE.regions = [] if lite else cfg.get("detail", [])
        b = reduce_to(P, N, T[tri_b], TAG, budget_body, nbins=nbins)
        COARSE.regions = []
        if lite and cfg.get("lite_wheel"):  # wire spokes must not use up the tyre's share
            tw = T[tri_w]; tyre = (wtag[tw] == TYRE).all(1); a, c = cfg["lite_wheel"]
            t = reduce_to(WP, N, tw[tyre], wtag, a, nbins=nbins)
            r = reduce_to(WP, N, tw[~tyre], wtag, c, nbins=nbins)
            size = np.hypot(WP[tw[tyre]][..., 1], WP[tw[tyre]][..., 2]).max()
            t[0][:, 1:] *= size / np.hypot(t[0][:, 1], t[0][:, 2]).max()
            w = (np.vstack([t[0], r[0]]), np.vstack([t[1], r[1]]), np.vstack([t[2], r[2] + len(t[0])]), np.concatenate([t[3], r[3]]))
        else:
            w = reduce_to(WP, N, T[tri_w], wtag, budget_wheel, nbins=nbins)
        return b, w

    os.makedirs(outdir, exist_ok=True)
    stats = {}
    full_b, full_w = cfg.get("budget", (150000, 9000))
    sizes = (("", full_b, full_w, 3), ("-lite", cfg.get("light", 14000), 1800, 1))
    if lite is not None:
        sizes = sizes[1:] if lite else sizes[:1]
    if lite:
        tri_b = np.where(tri_b)[0]; tri_b = tri_b[outside(P, T[tri_b])]
    for suffix, bb, bw, nb in sizes:
        (bp, bn, bt, btag), (wp, wn, wt, wtg) = build(bb, bw, nb)
        for p, n, t, g in signs:
            bt = np.vstack([bt, t + len(bp)]); bp, bn, btag = np.vstack([bp, p]), np.vstack([bn, n]), np.concatenate([btag, g])
        data = header + pack(bp, bn, bt, btag, k) + pack(wp, wn, wt, wtg, k)
        path = os.path.join(outdir, name + suffix + ".car")
        open(path, "wb").write(data)
        stats[suffix or "full"] = (len(bt), len(wt), len(data))
    info = {
        "offset": round(offset, 3), "rearRadius": round(r_rear, 3), "frontRadius": round(r_front, 3),
        "rear": round(z_rear, 3), "front": round(z_front, 3),
        "nose": round(-float(P[body, 2].min()), 3), "tail": round(float(P[body, 2].max()), 3),
        "halfWidth": round(float(np.percentile(np.abs(P[body, 0]), 99.5)), 3),
        "height": round(float(P[body, 1].max()), 3), "stats": stats,
    }
    return info


if __name__ == "__main__":
    names = list(CARS) if sys.argv[1:] in ([], ["all"]) else sys.argv[1:]
    out = os.path.join(ROOT, "models")
    prev = os.path.join(ROOT, "tools", "previews")
    os.makedirs(prev, exist_ok=True)
    for n in names:
        if CARS[n].get("cut"):  # cut pictures for the full car, whole panels for the light one
            info = convert(n, CARS[n], out, lite=False)
            whole = dict(CARS[n], framed=[], bold=[], plates=[], cut=[(c[0], c[1], 1.0) for c in CARS[n]["cut"]],
                         rules=CARS[n].get("lite_rules", []) + CARS[n]["rules"])
            info["stats"].update(convert(n, whole, out, lite=True)["stats"])
        else:
            info = convert(n, CARS[n], out)
        print(n, info)
        hdr, meshes = preview_car.read_car(os.path.join(out, n + ".car"))
        preview_car.sheet(*preview_car.assemble(hdr, meshes), os.path.join(prev, n + ".png"))

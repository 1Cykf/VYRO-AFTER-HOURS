#!/usr/bin/env python3
"""Model the 1965 GTO's interior: models/pontiac-gto-cockpit.bin and .webp.

The car's source model only has a few dozen blocks inside. Its shell (roof,
pillars, bonnet, door mirror and glass) is taken from the first cockpit built
from it, kept in this repository's history; everything else is made here."""
import gzip
import importlib.util
import io
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cabin_parts import FONT, box, extrude, join, lathe, mirror, plate, sign, spline, surface, tube, turn  # noqa: E402

_s = importlib.util.spec_from_file_location("bc", os.path.join(HERE, "build-cockpit.py"))
bc = importlib.util.module_from_spec(_s); _s.loader.exec_module(bc)
_s = importlib.util.spec_from_file_location("fit", os.path.join(HERE, "fit-mirrors.py"))
fit = importlib.util.module_from_spec(_s); _s.loader.exec_module(fit)
PAINT, DIALS, MIRROR, WING, SCREEN = bc.PAINT, bc.DIALS, bc.MIRROR, bc.WING, bc.SCREEN
LEATHER, PLASTIC, GLOSS, METAL, FABRIC = bc.LEATHER, bc.PLASTIC, bc.GLOSS, bc.METAL, bc.FABRIC
SHELL = "a4f55ba:models/pontiac-gto-cockpit.bin"

EYE, HUB, PHI, RIM = (-.387, 1.125, -.06), (-.387, .842, -.575), -.40, .19
ASPECT = 2.4   # of the live gauge sheet, as in GAUGE[15]
FACE = -.286   # lean of the instrument panel
VINYL, PAD, DARK, CHROME, WHITE = (.15, .15, .155), (.115, .116, .12), (.06, .06, .065), (.74, .75, .76), (.9, .89, .85)
CHROME_M = 7   # polished brightwork


def shell():
    raw = gzip.decompress(subprocess.check_output(["git", "-C", bc.ROOT, "show", SHELL])); o, out = 20, []
    for _ in range(3):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8
        v = np.frombuffer(raw[o:o + 16 * nv], [("p", "<i2", 3), ("n", "i1", 3), ("m", "u1"), ("uv", "<i2", 2), ("o", "u1"), ("r", "u1")]); o += 16 * nv
        t = np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(np.int64); o += 4 * ni
        out.append((v["p"][t] / 12000., v["n"][t] / 127., v["uv"][t] / 8192., v["m"][t[:, 0]].astype(int)))
    q = out[0][0]; flat = q.reshape(-1, 3)
    comp = bc.components(flat, np.arange(len(flat)).reshape(-1, 3))
    return out[0], comp, out[2]


def walnut(w, h, seed=3, tone=(.27, .145, .078)):
    """Straight-grained veneer."""
    r = np.random.default_rng(seed)
    def noise(a, b):
        im = Image.fromarray((r.random((b, a)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        return np.asarray(im, float) / 255 - .5
    y = np.linspace(0, 1, h)[:, None] * h / 9.
    wave = noise(max(3, w // 160), 5) * 5 + noise(max(4, w // 60), 7) * 1.4
    g = .5 + .5 * np.sin((y + wave) * 2.1)
    pores = noise(max(8, w // 14), h) * .55
    v = .74 + .34 * g + pores * .32 + noise(max(3, w // 200), 3) * .35
    return np.clip(np.array(tone) * v[..., None], 0, 1)


def text(d, xy, s, size, fill=(228, 226, 214), anchor="mm"):
    for f in FONT:
        try: font = ImageFont.truetype(f, size); break
        except OSError: font = None
    d.text(xy, s, fill=fill, font=font, anchor=anchor)


def dial_picture(kind, n=360):
    """A still gauge face: petrol and coolant, or the clock."""
    im = Image.new("RGB", (n * 2, n * 2), (13, 13, 15)); d = ImageDraw.Draw(im); c = n; k = n / 180.
    P = lambda a, r: (c + np.cos(a) * r * k, c + np.sin(a) * r * k)
    if kind == "clock":
        for i in range(60):
            a = i * np.pi / 30; big = i % 5 == 0
            d.line([P(a, 136 if big else 148), P(a, 160)], fill=(228, 226, 214), width=int((7 if big else 3) * k))
        for i in range(1, 13): text(d, P(i * np.pi / 6 - np.pi / 2, 108), str(i), int(34 * k))
        for a, l, w in ((-1.0, 74, 11), (.62, 118, 7)): d.line([P(a, -18), P(a, l)], fill=(235, 232, 220), width=int(w * k))
        d.line([P(2.3, -24), P(2.3, 128)], fill=(214, 60, 36), width=int(4 * k))
    else:
        for up, lab, lo, hi, val in ((1, "FUEL", "E", "F", .68), (-1, "TEMP", "C", "H", .45)):
            a0, a1 = (np.pi * 1.16, np.pi * 1.84) if up > 0 else (np.pi * .84, np.pi * .16)
            for i in range(9):
                a = a0 + (a1 - a0) * i / 8
                d.line([P(a, 134 if i % 4 == 0 else 145), P(a, 160)], fill=(228, 226, 214) if i < 8 or up > 0 else (214, 60, 36), width=int((7 if i % 4 == 0 else 4) * k))
            text(d, P(a0 + .1 * up, 104), lo, int(28 * k)); text(d, P(a1 - .1 * up, 104), hi, int(28 * k))
            text(d, (c, c - up * 58 * k), lab, int(23 * k), (180, 178, 168))
            a = a0 + (a1 - a0) * val; d.line([P(a, 0), P(a, 140)], fill=(226, 72, 40), width=int(7 * k))
    d.ellipse([c - 17 * k, c - 17 * k, c + 17 * k, c + 17 * k], fill=(38, 38, 42))
    return np.asarray(im.resize((n, n), Image.LANCZOS), float) / 255


def crest(n=256):
    im = Image.new("RGB", (n * 2, n * 2), (24, 24, 27)); d = ImageDraw.Draw(im); c = n
    d.ellipse([c * .04, c * .04, c * 1.96, c * 1.96], outline=(196, 197, 200), width=int(c * .035))
    d.ellipse([c * .42, c * .42, c * 1.58, c * 1.58], outline=(150, 151, 155), width=int(c * .02))
    for f in FONT:
        try: font = ImageFont.truetype(f, int(c * .21)); break
        except OSError: font = None
    for word, mid, way in (("PONTIAC", -np.pi / 2, 1), ("MOTOR DIVISION", np.pi / 2, -1)):
        step = .245 if way > 0 else .165
        for i, ch in enumerate(word):
            a = mid + way * (i - (len(word) - 1) / 2) * step
            g = Image.new("L", (n // 3, n // 3), 0); ImageDraw.Draw(g).text((n // 6, n // 6), ch, fill=255, font=font if way > 0 else font.font_variant(size=int(c * .16)), anchor="mm")
            g = g.rotate(-np.degrees(a) - (90 if way > 0 else -90), Image.BICUBIC)
            im.paste((214, 214, 212), (int(c + np.cos(a) * c * .77 - n // 6), int(c + np.sin(a) * c * .77 - n // 6)), g)
    arrow = [(0, .50), (-.13, .06), (-.27, -.36), (-.09, -.26), (0, -.44), (.09, -.26), (.27, -.36), (.13, .06)]
    d.polygon([(c + x * c, c + y * c) for x, y in arrow], fill=(176, 26, 24), outline=(222, 222, 220))
    d.line([(c, c - .40 * c), (c, c + .44 * c)], fill=(222, 222, 220), width=int(c * .02))
    return np.asarray(im.resize((n, n), Image.LANCZOS), float) / 255


def disc(r, seg=48):
    a = np.linspace(0, 2 * np.pi, seg + 1); e = np.stack([r * np.cos(a), r * np.sin(a), 0 * a], 1)
    q = np.stack([np.zeros((seg, 3)), e[:-1], e[1:]], 1)
    return q, np.broadcast_to([0., 0, 1], q.shape), np.stack([.5 + q[..., 0] / r / 2, .5 - q[..., 1] / r / 2], -1)


def rounded(w, h, r, k=8):
    """Closed outline of a rounded rectangle in the xy plane."""
    out = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 1), (-w / 2 + r, -h / 2 + r, 2), (w / 2 - r, -h / 2 + r, 3)):
        a = np.linspace(0, np.pi / 2, k) + a0 * np.pi / 2
        out.append(np.stack([cx + r * np.cos(a), cy + r * np.sin(a), 0 * a], 1))
    out = np.concatenate(out)
    return np.concatenate([out, out[:1]])


def fill(line, z=0.):
    """Flat panel inside an outline, with picture coordinates."""
    e = line + [0, 0, z]; lo, hi = e.min(0), e.max(0)
    q = np.stack([np.broadcast_to([0., 0, z], (len(e) - 1, 3)), e[:-1], e[1:]], 1)
    uv = np.stack([(q[..., 0] - lo[0]) / (hi - lo)[0], (hi[1] - q[..., 1]) / (hi - lo)[1]], -1)
    return q, np.broadcast_to([0., 0, 1], q.shape), uv


def furnish(add):
    chrome = lambda m, **k: add(m, CHROME, CHROME_M, **k)

    # ---- dashboard: padded top, walnut instrument panel, painted lower rail
    top = spline([(-1.06, .950), (-.98, .974), (-.88, 1.000), (-.80, 1.006), (-.765, .998), (-.752, .982), (-.760, .967), (-.80, .960), (-.875, .957)], 7)
    add(extrude(top, -.765, .765, 26), PAD, LEATHER)
    chrome(tube([(-.76, .9615, -.7785), (.76, .9615, -.7785)], .0032, 10))
    c = np.array([-.262, .900, -.846])
    on = lambda x, y, z=0.: tuple(np.array([x, c[1] + (y - c[1]) * np.cos(FACE) - z * np.sin(FACE), c[2] + (y - c[1]) * np.sin(FACE) + z * np.cos(FACE)]))
    P = lambda m, x, y, z=0.: turn(m, on(x, y, z), FACE)
    line = rounded(.80, .112, .024)
    q, n, uv = fill(line, .003); add.photo((*P((q, n), c[0], c[1]), uv), walnut(1000, 140), GLOSS)
    chrome(P(tube(line + [0, 0, .003], .0046, 12), c[0], c[1]))
    add(P(box(.86, .16, .03, .01), c[0], c[1], -.0165), DARK, PLASTIC)

    # Four round instruments in deep chrome bezels. The two either side of
    # the column are live: speedometer and rev counter off the shared sheet.
    W = 384 * ASPECT; r = min(158, W * .2); at = max(r + 34, W / 2 - 390); R = .0445
    for x, kind in ((-.5925, "fuel"), (-.455, 0), (-.319, 1), (-.1815, "clock")):
        chrome(P(lathe([(R + .008, .002), (R + .0085, .010), (R + .006, .0145), (R + .002, .014), (R, .009)], 48), x, .900))
        add(P(lathe([(R + .001, .011), (R, .005), (R - .002, .0045)], 48), x, .900), DARK, PLASTIC)
        q, n, uv = disc(R)
        q, n = P((q, n), x, .900, .0052)
        if isinstance(kind, str): add.photo((q, n, uv), dial_picture(kind), GLOSS)
        else:
            u = (at / W, 1 - at / W)[kind]
            add.live(q, n, np.stack([u + (uv[..., 0] - .5) * 2 * r * 1.03 / W, 1 - 196 / 384 - (uv[..., 1] - .5) * 2 * r * 1.03 / 384], -1), DIALS)

    # AM radio set into the veneer
    add(P(box(.19, .056, .012, .004), -.005, .900, .006), DARK, GLOSS)
    chrome(P(tube(rounded(.19, .056, .006), .0024, 8), -.005, .900, .0115))
    im = Image.new("RGB", (720, 180), (20, 20, 22)); d = ImageDraw.Draw(im)
    for k, s in enumerate(("55", "60", "70", "80", "100", "120", "140", "160")): text(d, (60 + k * 86, 60), s, 40)
    for k in range(57): d.line([(56 + k * 10.8, 96), (56 + k * 10.8, 112 if k % 4 else 124)], fill=(200, 198, 188), width=3)
    d.line([(318, 22), (318, 150)], fill=(230, 70, 38), width=7); text(d, (360, 156), "PONTIAC", 26, (170, 170, 166))
    q, n, uv = plate(.112, .028); add.photo((*P((q, n), -.005, .911, .0125), uv), np.asarray(im, float) / 255, GLOSS)
    for k in range(5): chrome(P(box(.018, .010, .010, .002, 3), -.045 + k * .020, .8835, .015))
    knob = lathe([(.0125, 0), (.0125, .010), (.0105, .013), (.0105, .021), (.009, .0235), (0, .0235)], 28)
    for x in (-.083, .073): chrome(P(knob, x, .898, .012))

    # Lower rail with its switches, ignition and heater slides
    low = lambda m, x, y, z=0.: turn(m, (x, y, -.822 + (y - .80) * .28 + z), .27)
    add(low(box(.91, .100, .05, .016), -.262, .790, -.026), VINYL, PLASTIC)
    for x, t in ((-.655, "LIGHTS"), (-.585, "WIPERS"), (-.205, "LIGHTER"), (.165, "VENT")):
        chrome(low(lathe([(.0145, 0), (.0145, .003), (.007, .004), (.007, .014), (.0125, .016), (.0125, .026), (.010, .029), (0, .029)], 28), x, .802, .002))
        q, n, uv = plate(.040, .0085); add.photo((*low((q, n), x, .7735, .0015), uv), sign(t, 240, 52, (190, 190, 184), (39, 39, 41), .7), PLASTIC)
    chrome(low(lathe([(.019, 0), (.019, .004), (.015, .007), (.0, .007)], 32), -.262, .797, .002))
    chrome(low(box(.004, .026, .016, .0015, 3), -.262, .797, .016))
    im = Image.new("RGB", (900, 300), (24, 24, 26)); d = ImageDraw.Draw(im)
    for y, a, b in ((85, "COLD", "HOT"), (215, "OFF", "DEFROST")):
        d.rounded_rectangle([170, y - 9, 700, y + 9], 9, fill=(6, 6, 7)); text(d, (88, y), a, 34); text(d, (802, y), b, 34)
    q, n, uv = plate(.168, .056); add.photo((*low((q, n), -.005, .794, .003), uv), np.asarray(im, float) / 255, GLOSS)
    chrome(low(tube(rounded(.170, .058, .006), .0021, 8), -.005, .794, .003))
    for x, y in ((.010, .806), (-.045, .7815)): chrome(low(box(.007, .017, .014, .002, 3), x, y, .009))

    # Passenger side: vinyl pad, walnut strip, GTO script, glovebox, grab bar
    Q = lambda m, x, y, z=0.: turn(m, (x, y, -.835 + (y - .85) * -.10 + z), .1)
    add(Q(box(.60, .222, .06, .022), .467, .846, -.028), VINYL, LEATHER)
    line = rounded(.545, .058, .014)
    q, n, uv = fill(line, .0045); add.photo((*Q((q, n), .468, .914), uv), walnut(760, 84, 9), GLOSS)
    chrome(Q(tube(line + [0, 0, .0045], .0034, 10), .468, .914))
    badge = Image.new("RGB", (480, 180), (16, 16, 18)); d = ImageDraw.Draw(badge); text(d, (240, 92), "GTO", 150, (226, 226, 224))
    q, n, uv = plate(.070, .026); add.photo((*Q((q, n), .690, .914, .0062), uv), np.asarray(badge, float) / 255, GLOSS)
    chrome(Q(tube(rounded(.072, .028, .004), .0016, 8), .690, .914, .0062))
    chrome(Q(tube(spline([(-.15, 0, 0), (-.147, 0, .030), (-.125, 0, .040), (.125, 0, .040), (.147, 0, .030), (.15, 0, 0)], 8), .0072, 16), .43, .914, .004))
    add(Q(box(.40, .100, .012, .005), .44, .812, .004), PAD, PLASTIC)
    chrome(Q(tube(rounded(.402, .102, .008), .0014, 8), .44, .812, .0095))
    chrome(Q(lathe([(.013, 0), (.013, .004), (.009, .007), (0, .007)], 28), .44, .842, .010))

    for s in (-1, 1): add(turn(box(.03, .66, .34, .008), (s * .752, .64, -.98)), VINYL, PLASTIC)
    # Under the dash: trimmed knee panel, carpeted footwell, pedals, column
    add(turn(box(1.50, .06, .16, .02), (0, .728, -.90)), DARK, PLASTIC)
    add(turn(box(1.50, .46, .02, .008), (0, .52, -1.0), -.12), (.10, .10, .104), FABRIC)
    add(turn(box(1.50, .02, 1.46, .008), (0, .318, -.28)), (.105, .105, .11), FABRIC)
    for s in (-1, 1):   # ribbed rubber mats
        add(turn(box(.42, .012, .42, .005), (s * .40, .334, -.70)), DARK, PLASTIC)
        for k in range(11): add(tube([(s * .40 + (k - 5) * .036, .341, -.89), (s * .40 + (k - 5) * .036, .341, -.51)], .004, 6), (.085, .085, .09), PLASTIC)
    chrome(tube([(-.745, .335, -.86), (-.745, .335, .20)], .007, 8)); chrome(tube([(.745, .335, -.86), (.745, .335, .20)], .007, 8))
    for x, w, h, y in ((-.52, .062, .062, .50), (-.40, .075, .062, .50), (-.262, .052, .150, .44)):
        add(turn(box(w, h, .014, .005), (x, y, -.90), -.42), DARK, PLASTIC); chrome(turn(tube(rounded(w, h, .006), .0025, 8), (x, y, -.8925), -.42))
        add(tube([(x, y, -.905), (x, y + .13, -.945), (x, .72, -.95)], .007), DARK, PLASTIC)
    hub, ax = np.array(HUB), np.array([0, -np.sin(PHI), np.cos(PHI)])
    add(turn(lathe([(.030, -.012), (.036, -.020), (.040, -.075), (.040, -.085), (.033, -.095), (.031, -.33), (0, -.33)], 36), hub, PHI), PAD, PLASTIC)
    chrome(turn(lathe([(.0405, -.070), (.0418, -.073), (.0418, -.080), (.0405, -.083)], 36), hub, PHI))
    root = hub - ax * .078
    chrome(tube([root + [-.036, 0, 0], root + [-.125, .022, .018]], .0042, 12)); add(turn(lathe([(0, -.012), (.0085, -.010), (.0085, .010), (0, .012)], 20), root + [-.130, .023, .019], y=np.pi / 2), DARK, GLOSS)

    # ---- console, Hurst shifter
    add(turn(box(.196, .150, 1.10, .020), (0, .402, -.42)), VINYL, LEATHER)
    line = rounded(.150, .74, .012)
    q, n, uv = fill(line); add.photo((*turn((q, n), (0, .4785, -.46), -np.pi / 2), uv[..., ::-1]), walnut(720, 150, 5), GLOSS)
    chrome(turn(tube(line, .0038, 10), (0, .4785, -.46), -np.pi / 2))
    boot = [(.056, 0), (.052, .006), (.045, .012), (.046, .020), (.036, .027), (.037, .036), (.026, .044), (.025, .054), (.013, .062), (.010, .070)]
    chrome(turn(tube(rounded(.128, .150, .02), .0036, 10), (0, .481, -.38), -np.pi / 2))
    add(turn(lathe(boot, 36), (0, .480, -.38), -np.pi / 2), DARK, LEATHER)
    lever = spline([(0, .545, -.38), (0, .60, -.372), (-.004, .665, -.345), (-.010, .715, -.315)], 8)
    chrome(tube(lever, .0072, 16))
    ball = lathe([(.025 * np.sin(a), -.025 * np.cos(a)) for a in np.linspace(0, np.pi, 17)], 32)
    add(turn(ball, (-.012, .738, -.302)), WHITE, GLOSS)
    im = Image.new("RGB", (200, 200), (230, 228, 218)); d = ImageDraw.Draw(im)
    for x in (55, 100, 145): d.line([(x, 62), (x, 138)], fill=(20, 20, 20), width=6)
    d.line([(55, 100), (145, 100)], fill=(20, 20, 20), width=6)
    for x, y, s in ((55, 40, "1"), (55, 160, "2"), (100, 40, "3"), (100, 160, "4"), (145, 40, "R")): text(d, (x, y), s, 34, (20, 20, 20))
    q, n, uv = disc(.0125, 28); add.photo((*turn((q, n), (-.012, .7605, -.2945), -np.pi / 2 + .32), uv), np.asarray(im, float) / 255, GLOSS)
    chrome(turn(box(.10, .010, .012, .003), (0, .482, -.10)))

    # ---- bucket seats in pleated vinyl
    for s in (-1, 1):
        x = s * .361; seat = (.125, .125, .13)
        add(turn(box(.50, .19, .56, .055, 7), (x, .455, -.205), .05), seat, LEATHER)
        add(turn(box(.49, .62, .15, .055, 7), (x, .775, .165), .26), seat, LEATHER)
        for k in range(9):
            o = (k - 4) * .0385
            add(tube([(x + o, .5525, -.41), (x + o, .5535, -.20), (x + o, .5565, .03)], .0195, 12, flat=1., caps=True), (.14, .14, .146), LEATHER)
            a, b = np.array([x + o, .60, .040]), np.array([x + o, .985, .143])
            add(tube([a, (a + b) / 2, b], .0195, 12), (.14, .14, .146), LEATHER)
        for y, z, h in ((.560, -.445, 0), ):
            chrome(tube([(x - .20, y - .018, z - .012), (x + .20, y - .018, z - .012)], .0028, 8))

    # ---- doors: padded cap, pleated card, bright strips, armrest, winder
    for s in (-1, 1):
        side = lambda m, y, z, off=0.: turn(m, (s * (.752 - off), y, z), y=-s * np.pi / 2)
        add(turn(box(.075, .052, 1.06, .022), (s * .772, .930, -.34)), PAD, LEATHER)
        add(side(box(1.06, .55, .026, .010), .640, -.34), VINYL, LEATHER)
        for k in range(26): add(side(tube([(-.475 + k * .038, .785, 0), (-.475 + k * .038, .885, 0)], .0185, 10, flat=.5), 0, -.34, .010), (.135, .135, .14), LEATHER)
        for y in (.768, .902): chrome(side(tube([(-.50, y, 0), (.50, y, 0)], .0036, 10), 0, -.34, .016))
        add(turn(box(.075, .058, .34, .024), (s * .722, .672, -.16)), PAD, LEATHER)
        chrome(turn(box(.030, .016, .30, .006), (s * .735, .640, -.16)))
        for z, l, a in ((-.52, .082, .5), (-.66, .066, -.35)):   # window winder, latch
            chrome(side(lathe([(.020, 0), (.020, .008), (.012, .014), (0, .014)], 28), .705, z, .014))
            t = np.array([0, np.sin(a), np.cos(a)]); p = np.array([s * .724, .705, z])
            chrome(tube([p, p + t * l * .6 + [-s * .006, 0, 0], p + t * l + [-s * .008, 0, 0]], [.0062, .0052, .0050], 12))
            if a > 0: add(turn(lathe([(0, 0), (.0115, .002), (.0125, .012), (.0095, .024), (0, .026)], 24), p + t * l + [-s * .008, 0, 0], y=-s * np.pi / 2), DARK, GLOSS)
        chrome(side(tube([(-.52, .425, 0), (.52, .425, 0)], .005, 10), 0, -.34, .014))

    mirror(add, (0, 1.208, -.52), w=.214, h=.054, yaw=-.33, pitch=.10, stem=.088)
    for s in (-1, 1):  # sun visors
        add(turn(box(.44, .145, .016, .007), (s * .355, 1.292, -.505), np.pi / 2 - .13), (.19, .19, .195), LEATHER)

    # ---- the optional sports wheel: walnut rim, three slotted steel spokes
    w = dict(wheel=True); r = .0128; a = np.linspace(0, 2 * np.pi, 121)
    path = np.stack([RIM * np.cos(a), RIM * np.sin(a), 0 * a], 1)
    q, n = tube(path, r, 20, caps=False)
    th = np.arctan2(q[..., 1], q[..., 0]); mid = np.arctan2(q[..., 1].mean(1), q[..., 0].mean(1))[:, None]
    th = mid + (th - mid + np.pi) % (2 * np.pi) - np.pi
    u = th / (np.pi / 3); u = np.abs((u + 100) % 2 - 1)            # mirrored repeats, so the grain has no seam
    v = np.arctan2(q[..., 2], np.hypot(q[..., 0], q[..., 1]) - RIM); v = np.abs(v) / np.pi
    add.photo((q, n, np.stack([u, v], -1)), walnut(620, 90, 12, (.31, .155, .078)), GLOSS, **w)
    for zz in (-1, 1):                                              # bright band let into the rim
        chrome(tube(path * (RIM - r * .62) / RIM + [0, 0, zz * r * .80], .0011, 8, caps=False), **w)
    for ang in (.10, np.pi - .10, -np.pi / 2):
        d_ = np.array([np.cos(ang), np.sin(ang), 0]); lift = np.linspace(.004, -.001, 2)
        L = RIM - r * .7 - .040; m = d_ * (.040 + L / 2)
        add(turn(box(L, .036, .0042, .0018, 3), m + [0, 0, .002], z=ang), (.70, .71, .72), METAL, **w)
        for k in range(3):
            slot = rounded(.030, .013, .006)
            q, n, _ = fill(slot); o = d_ * (.074 + k * .037) + [0, 0, .0044]
            add(turn((q, n), o, z=ang), (.03, .03, .032), PLASTIC, **w)
            chrome(turn(tube(slot, .0011, 6), o, z=ang), **w)
    add(lathe([(.036, -.020), (.050, -.014), (.052, .002), (.050, .009), (.046, .012)], 48), (.70, .71, .72), METAL, **w)
    add(lathe([(.046, .012), (.044, .019), (.036, .024), (.031, .0245)], 48), DARK, PLASTIC, **w)
    q, n, uv = disc(.0315); add.photo((q + [0, 0, .0247], n, uv), crest(), GLOSS, **w)


def main():
    os.makedirs(bc.CACHE, exist_ok=True); C = bc.lib()
    atlas, pending, cabin, wheel, panes = bc.Atlas(), [], bc.Mesh(), bc.Mesh(), bc.Mesh()
    grip = (RIM - .015) / .165
    add = bc.Extra(atlas, pending, cabin, HUB, PHI, grip)

    (q, n, uv, m), comp, glass = shell()
    lo = np.array([q[comp == k].reshape(-1, 3).min(0) for k in range(comp.max() + 1)])
    # The live door mirror goes on the round glass the car was modelled with.
    left = ~fit.strip(q, m); q, n, uv, m, comp = q[left], n[left], uv[left], m[left], comp[left]
    pane, face = fit.glass(q, np.array([-.883, .963, -.562]), *(lambda w: (fit.edges(w), w))(fit.weld(q)))
    door = q[pane], np.broadcast_to(face, q[pane].shape), fit.pane_uv(q[pane], face); m = m.copy(); m[pane] = 0
    c = q.mean(1); body = comp == 0;
    # Keep the body, the exterior trim and the door mirror; drop the engine
    # bay, the old dashboard, seats, wheel and the added panels.
    trim = np.isin(m, (3, 5, 7, PAINT, WING)) & (lo[comp][:, 1] > .8)
    old = (np.abs(c[:, 0]) < .77) & (c[:, 1] < 1.03) & (c[:, 2] > -1.05) & (m >= 90)
    keep = (body & ~old & ~((m >= 90) & (c[:, 2] < -1.06))) | (~body & trim & (c[:, 2] < -.50) & ~((np.abs(c[:, 0]) < .77) & (c[:, 2] > -.95)))
    keep &= (m != DIALS) & (m != 0)
    q, n, uv, m, c = q[keep], n[keep], uv[keep], m[keep], c[keep]
    wiper = (m == 7) & (np.abs(c[:, 0]) < .64) & (c[:, 2] < -.95) & (c[:, 1] > .90)
    trimmed = (m >= 90) & ~wiper
    roof = trimmed & (c[:, 1] > 1.2)
    cabin.add(*door, WING)
    cabin.add(q[~trimmed & ~wiper], n[~trimmed & ~wiper], uv[~trimmed & ~wiper], m[~trimmed & ~wiper])
    add((q[wiper], n[wiper]), (.20, .20, .205), METAL)
    add((q[roof], n[roof]), (.21, .208, .202), FABRIC)
    add((q[trimmed & ~roof], n[trimmed & ~roof]), VINYL, PLASTIC)
    panes.add(*glass)
    furnish(add)

    sheet, at = atlas.pack(); H, W = sheet.shape[:2]
    for k, Q, M, t, kind, tw in pending:
        h, w = atlas.items[k].shape[:2]; x, y = at[k]
        t = np.stack([(x + np.clip(t[..., 0], 0, 1) * (w - 1) + .5) / W, (y + np.clip(t[..., 1], 0, 1) * (h - 1) + .5) / H], -1)
        cabin.add(Q[~tw], M[~tw], t[~tw], kind[~tw]); wheel.add(Q[tw], M[tw], t[tw], kind[tw])
    print("pontiac-gto")
    bc.write("pontiac-gto", C, {"eye": EYE}, cabin, wheel, panes, np.array(HUB), PHI, grip, sheet)


if __name__ == "__main__":
    main()

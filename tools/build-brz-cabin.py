#!/usr/bin/env python3
"""Rebuild the Subaru BRZ's cabin: models/subaru-brz-cockpit.bin and .webp.

The source cabin is a few hundred flat facets with blurred pictures for its dials and knobs. The roof, pillars, rear seats
and door mirrors stay; everything the driver looks at or touches is modelled here after photographs of the 2013 car: the
cowl with its three dials, the silver panel with the navigation screen under the eye-shaped vents, the three climate knobs
between silver struts, the six-speed lever in its ring, the handbrake, the seats, the doors and the wheel, all with red
stitching. The cabin it starts from comes from this repository's history.

  python3 tools/build-brz-cabin.py
"""
import gzip
import importlib.util
import io
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from cabin_parts import disc, extrude, lathe, plate, spline, stitches, surface, tube, turn  # noqa: E402
from car_ends import LETTERS  # noqa: E402


def load(name, path):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


bc, ft = load("batur", "build-batur-cabin.py"), load("ftype", "build-f-type-cabin.py")
box, font, picture, rounded, skin, sweep, pad = ft.box, ft.font, ft.picture, ft.rounded, ft.skin, ft.sweep, ft.pad
NAME, SOURCE, VERTEX = "subaru-brz", "72a9eef", bc.VERTEX
HIDE, PLASTIC, GLOSS, METAL, CLOTH, DIALS, MAP, MIRROR, WING = 90, 91, 92, 93, 94, 20, 21, 24, 25
COLOUR = {"hide": (37, 37, 39), "suede": (27, 27, 29), "carpet": (23, 23, 25), "gloss": (11, 11, 13), "plastic": (30, 30, 32), "soft": (44, 44, 47), "silver": (150, 152, 156), "alloy": (166, 168, 172),
          "dark": (74, 76, 80), "chrome": (222, 224, 227), "void": (5, 5, 6), "thread": (188, 30, 30), "red": (170, 18, 18), "seam": (12, 12, 13)}
FINISH = {"hide": HIDE, "suede": CLOTH, "carpet": CLOTH, "gloss": GLOSS, "plastic": PLASTIC, "soft": PLASTIC, "silver": METAL, "alloy": METAL, "dark": METAL, "chrome": METAL, "void": PLASTIC, "thread": PLASTIC, "red": GLOSS, "seam": PLASTIC}
WX, WY, WZ = -.3401, .7696, -.1954                                                  # the wheel's hub
MAP_ASPECT = 1.93
TILT = .11; NAV = lambda x, y, up=0.: np.array([x, y + up * np.sin(TILT), -.3330 - (y - .758) * np.tan(TILT) + up * np.cos(TILT)])
LEAN = np.arctan2(.074, .180); STACK = lambda x, y, up=0.: np.array([x, y + up * np.sin(LEAN), -.3330 + (.700 - y) * np.tan(LEAN) + up * np.cos(LEAN)])
FLOOR = lambda z: np.interp(z, [-.28, -.24, .02, .28, .40], [.520, .519, .500, .492, .496]); FLAT = -np.pi / 2


def main():
    git = lambda f: subprocess.check_output(["git", "-C", ROOT, "show", f"{SOURCE}:models/{f}"]); raw = gzip.decompress(git(NAME + "-cockpit.bin")); old = np.array(Image.open(io.BytesIO(git(NAME + "-cockpit.webp"))).convert("RGB")); o, P = 20, []
    while o < len(raw):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8; v = np.frombuffer(raw[o:o + 16 * nv], VERTEX); o += 16 * nv; P.append(bc.Part(v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(int), old)); o += 4 * ni
    im = np.zeros((2048, 2048, 3), np.uint8); im[:1024] = old; sheet = bc.Sheet(im); sheet.y = 1034
    for p in P: live = np.isin(p.m, (DIALS, MAP, MIRROR, WING)); p.v["uv"][~live, :, 1] = np.round(p.v["uv"][~live, :, 1] * .5)
    c, w, panes = P; tile = {n: sheet.put(np.full((14, 14, 3), t, np.uint8)) for n, t in COLOUR.items()}

    def give(s, name): s = s & c.keep; c.v["uv"][s] = np.round(sheet.uv(tile[name], .5, .5) * 8192); c.v["m"][s] = FINISH[name]
    def corners(p, q, n, kind, uv, shade):
        g = np.zeros(q.shape[:2], VERTEX); g["p"] = np.round(q * 12000); g["n"] = np.round(np.clip(n, -1, 1) * 127); g["m"] = kind; g["uv"] = np.round(uv * 8192); g["o"] = shade(q) if callable(shade) else shade; p.extra.append(g)
    def add(p, mesh, name, shade=235): corners(p, mesh[0], mesh[1], FINISH[name], sheet.uv(tile[name], .5, .5), shade)
    def panel(p, mesh, at, kind): corners(p, mesh[0], mesh[1], kind, sheet.uv(at, mesh[2][..., 0], mesh[2][..., 1]) if at else mesh[2], 240)
    def show(p, size, at, pic, kind=GLOSS, **k): m = plate(*size); panel(p, turn(m[:2], at, **k) + (m[2],), sheet.put(pic), kind)
    def screen(p, size, at, kind, **k): q, n, uv = plate(*size); panel(p, turn((q, n), at, **k) + (np.stack([uv[..., 0], 1 - uv[..., 1]], -1),), None, kind)
    def text(p, size, at, t, bg="gloss", ink=(228, 229, 230), scale=.62, **k): px = max(24, int(size[0] * 4200)), max(20, int(size[1] * 4200)); show(p, size, at, picture(*px, COLOUR[bg], lambda d, u: d.text((px[0] * u / 2, px[1] * u / 2), t, fill=ink, font=font(px[1] * u * scale), anchor="mm")), FINISH[bg], **k)
    def sew(path, up, name="thread"): add(c, stitches(path, up, .0032, .0066), name)
    X, y, z = np.abs(c.c[:, 0]), c.c[:, 1], c.c[:, 2]

    # ------------------------------------------------ what goes
    body = np.isin(c.m, (HIDE, PLASTIC, CLOTH, DIALS, MAP, GLOSS, METAL, 18))
    c.keep &= ~(body & (X < .765) & (y > .20) & (y < .872) & (z > -.73) & (z < np.where(X > .60, .50, .60))); c.keep &= ~(body & (X < .60) & (y > .20) & (y < .915) & (z > -.73) & (z < .60)); c.keep &= ~c.of(58, 61, 62, 64, 73, 84, 89, 101, 134, 139, 141, 143, 155); c.keep &= ~(body & (X < .50) & (y > .20) & (y < 1.075) & (z > .20) & (z < .640)); c.keep &= ~c.of(113, 114, 53, 153, 18, 195)
    give(body & (z > .60) & (y < .99) & (X < .74), "hide")

    # ------------------------------------------------ dash
    def section(x):
        u = (x / .62) ** 2; ends = -.03 * np.clip((abs(x) - .60) / .12, 0, 1) ** 2; g = np.clip((.232 - abs(x - WX)) / .04, 0, 1); g = g * g * (3 - 2 * g); low = lambda a, b: a + (b - a) * g
        return spline([(.878 - .020 * u, -.855 + .11 * u), (.870 - .012 * u, -.700 + .02 * u), (low(.858 - .006 * u, .800), -.555), (low(.846, .752), low(-.440, -.525)), (low(.828, .738), low(-.372 + ends, -.455)), (low(.800, .724), low(-.348 + ends, -.375)), (.712, -.338 + ends), (.672, -.343 + ends), (.640, -.368 + ends), (.560, -.385), (.500, -.420), (.470, -.560)], 7)
    xs = np.linspace(-.728, .728, 85); D = np.array([section(x) for x in xs]); q = np.concatenate([np.broadcast_to(xs[:, None, None], D.shape[:2] + (1,)), D], -1); add(c, skin(q, (0, .67, -.64)), "hide", lambda p: np.round(np.clip(130 + (p[..., 1] - .55) * 420, 105, 240)).astype(int))
    def face(x, yy, out=0.): d = section(x)[24:66]; i = np.argsort(d[:, 0]); return np.array([x, yy, np.interp(yy, d[i, 0], d[i, 1]) + out])
    top = lambda x, zz, out=0.: np.array([x, np.interp(zz, *section(x)[:30, ::-1].T) + out, zz])
    # the silver panel across the passenger's side, edged and stitched
    a = np.linspace(.128, .668, 44); hi, lo = np.interp(a, [.128, .40, .668], [.8080, .8060, .7960]), np.interp(a, [.128, .40, .668], [.7030, .7040, .7140]); v = np.linspace(0, 1, 11)
    q = np.array([[face(x, l + (h - l) * t, .0065 - .0060 * abs(2 * t - 1) ** 8) for t in v] for x, l, h in zip(a, lo, hi)]); add(c, skin(q, (.4, .755, -.6)), "silver")
    for e, dy in ((hi, .0010), (lo, -.0010)): add(c, tube([face(x, h + dy, .0010) for x, h in zip(a, e)], .0020, 8), "seam")
    sew([face(x, .6905, .0010) for x in np.linspace(.15, .66, 60)], (0, 0, 1)); add(c, tube([face(x, .6860, .0002) for x in np.linspace(.15, .66, 40)], .0013, 6), "seam")
    glove = [face(x, .655, .0006) for x in np.linspace(.19, .60, 24)] + [face(.60, h, .0006) for h in np.linspace(.655, .565, 9)] + [face(x, .565, .0006) for x in np.linspace(.60, .19, 24)] + [face(.19, h, .0006) for h in np.linspace(.565, .655, 9)]; add(c, tube(glove, .0014, 6), "void"); add(c, sweep([face(x, .640, .003) for x in np.linspace(.36, .44, 10)], .0080, .0040, (0, 0, 1))[0], "gloss")

    # ------------------------------------------------ round outer vents
    for s in (-1, 1):
        at = face(s * .628, .762, .010); k = dict(x=-.10, y=-s * .25); R = lambda x, yy, up: turn((np.array([[[x, yy, up]] * 3]), np.zeros((1, 3, 3))), at, **k)[0][0, 0]
        add(c, turn(lathe([(.0560, -.030), (.0560, .004), (.0540, .0090), (.0500, .0105), (.0455, .0085), (.0435, .002), (.0430, -.014)], 72), at, **k), "silver"); add(c, turn(lathe([(.0440, -.006), (.0001, -.006)], 48), at, **k), "void")
        for i in range(5): h = -.0290 + i * .0145; add(c, turn(turn(box(2 * np.sqrt(.0425 ** 2 - h * h), .0026, .015, .0012, 3), (0, 0, 0), -.35), R(0, h, .001), **k), "plastic")
        add(c, turn(box(.0050, .078, .006, .0020, 3), R(0, 0, .0055), **k), "plastic"); add(c, turn(box(.0110, .0150, .007, .0025, 3), R(0, 0, .0105), **k), "silver")

    # ------------------------------------------------ the driver's cowl and its three dials
    cx, base = WX, .7490; arch = np.linspace(-.12, np.pi + .12, 57)
    ring = lambda wide, tall, zz: np.stack([cx + wide * np.sign(np.cos(arch)) * np.abs(np.cos(arch)) ** .78, base + tall * np.sign(np.sin(arch)) * np.abs(np.sin(arch)) ** .66, np.full(57, zz) + .035 * np.clip(np.sin(arch), 0, 1) - .035], -1)
    rows = [ring(.222, .100, -.757), ring(.219, .122, -.657), ring(.214, .140, -.557), ring(.209, .1490, -.457), ring(.205, .1520, -.392), ring(.2015, .1515, -.383), ring(.1965, .1470, -.380), ring(.1910, .1410, -.386), ring(.1850, .1350, -.427), ring(.1780, .1290, -.512)]
    add(c, skin(rows[:7], (cx, .77, -.60)), "hide"); m = skin(rows[6:], (cx, .77, -.60)); add(c, (m[0], -m[1]), "plastic", 130); sew(ring(.2095, .1500, -.433)[6:-6] + [0, .0006, 0], (0, 1, 0))
    T0 = .13; dial = lambda x, yy, up=0.: np.array([x, yy + up * np.sin(T0), -.487 - (yy - .805) * np.tan(T0) + up * np.cos(T0)]); add(c, turn(box(.366, .150, .010, .004), dial(cx, .800, -.010), -T0), "void", 160); add(c, turn(box(.352, .03, .10, .010), (cx, .7290, -.482), .05), "hide", 160)
    W = 384 * 2.41; r0 = min(158, W * .2); off = max(r0 + 34, W / 2 - 390)
    for x, yy, r, up, u0 in ((-.1020, .7980, .0465, 0., off), (.1020, .7980, .0465, 0., None), (0, .8060, .0600, .0075, W - off)):
        at = dial(cx + x, yy, up); q, n, uv = disc(at, r, r, T0)
        if u0 is not None: uv = np.stack([u0 + (uv[..., 0] - .5) * 2 * r0 * 1.03, 196 + (uv[..., 1] - .5) * 2 * r0 * 1.03], -1) / [W, 384]; panel(c, (q, n, np.clip(np.stack([uv[..., 0], 1 - uv[..., 1]], -1), .002, .998)), None, DIALS)
        else:                                                                       # fuel above, water below
            def small(d, u):
                f = lambda s: font(s * u); white, red = (236, 237, 238), (226, 54, 36)
                for cy, names, turnto in ((74, ("E", "F"), 40), (146, ("C", "H"), 0)):
                    d.arc([(100 - 52) * u, (cy - 40) * u, (100 + 52) * u, (cy + 40) * u], 200, 340, fill=white, width=2 * u)
                    for g in np.radians(np.linspace(200, 340, 9)): d.line([((100 + 44 * np.cos(g)) * u, (cy + 33 * np.sin(g)) * u), ((100 + 52 * np.cos(g)) * u, (cy + 40 * np.sin(g)) * u)], fill=white, width=2 * u)
                    d.text((42 * u, (cy + 4) * u), names[0], fill=red if cy < 100 else white, font=f(17), anchor="mm"); d.text((158 * u, (cy + 4) * u), names[1], fill=white if cy < 100 else red, font=f(17), anchor="mm"); g = np.radians(270 + turnto); d.line([(100 * u, (cy + 4) * u), ((100 + 42 * np.cos(g)) * u, (cy + 33 * np.sin(g)) * u)], fill=red, width=4 * u); d.ellipse([93 * u, (cy - 3) * u, 107 * u, (cy + 11) * u], fill=(34, 35, 38))
            panel(c, (q, n, uv), sheet.put(picture(200, 200, (9, 9, 11), small)), GLOSS)
        f = r / .0600; add(c, turn(lathe([(r + .0060, -.010), (r + .0060, .0050), (r + .0042, .0085), (r + .0020, .0085), (r + .0004, .0055), (r - .0006, .0008)], 72), at, -T0), "chrome" if x == 0 else "silver")

    # ------------------------------------------------ steering column and stalks
    ax = np.array([0, np.sin(.27), np.cos(.27)]); hub = np.array([WX, WY, WZ]); add(c, turn(lathe([(.044, -.030), (.052, -.040), (.056, -.110), (.062, -.26)], 40), hub, -.27), "plastic")
    for s in (-1, 1): a = hub - ax * .062 + [s * .040, .012, 0]; p = spline([a, a + [s * .045, .010, .012], a + [s * .105, .022, .030]], 8); add(c, tube(p, np.interp(np.linspace(0, 1, len(p)), [0, .45, .55, 1], [.0055, .0065, .0100, .0095]), 18, .8), "plastic"); add(c, tube([p[-4], p[-3]], .0104, 18, .82), "dark")
    for i in range(3): at = face(-.560 + i * .034, .672, .003); add(c, turn(box(.0300, .0210, .0070, .0025), at, .05), "gloss"); text(c, (.0240, .0120), at + [0, 0, .0038], ("DIM", "MIR", "TPMS")[i], scale=.58, x=.05)

    # ------------------------------------------------ the eye-shaped vents over the screen
    t = np.linspace(0, 2 * np.pi, 97); eye = lambda f, zz, dy=0., g=1.: np.stack([.182 * f * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .92, .8500 + dy + np.where(np.sin(t) > 0, .0400, .0230) * f * g * np.sin(t), zz - .10 * (.182 * f * np.cos(t)) ** 2 / .182], -1)
    add(c, skin([eye(.70, -.640, -.004, .75), eye(.88, -.520, -.001, .9), eye(.99, -.410), eye(1.015, -.352), eye(1.0, -.336), eye(.955, -.332), eye(.915, -.338)], (0, .850, -.50)), "hide"); m = skin([eye(.915, -.338), eye(.890, -.362), eye(.86, -.395)], (0, .850, -.42)); add(c, (m[0], -m[1]), "gloss"); add(c, skin([eye(f, -.394) for f in (.88, .5, .01)], (0, .85, -.6)), "void")
    add(c, tube(eye(.955, -.3315), .0019, 8), "gloss"); half = lambda yy: .182 * .885 * np.sqrt(max(0, 1 - ((yy - .850) / (.0400 if yy > .85 else .0230) / .885) ** 2))
    for yy in (.8365, .8490, .8615, .8740):
        h = half(yy)
        for s in (-1, 1): add(c, sweep([(s * x, yy, -.350 - .10 * x * x / .182) for x in np.linspace(.014, h, 14)], .0090, .0014, (0, 1, .25), 14)[0], "plastic")
    add(c, turn(box(.026, .058, .030, .006), (0, .8570, -.352)), "gloss")
    for s in (-1, 1): add(c, turn(box(.0420, .0060, .0080, .0025, 3), (s * .082, .8490, -.3435)), "silver")

    # ------------------------------------------------ the navigation unit in the middle of the silver panel
    k = dict(x=-TILT); add(c, turn(box(.2620, .1150, .012, .008), NAV(0, .7560, .000), **k), "silver"); add(c, turn(box(.2460, .1040, .010, .005), NAV(0, .7560, .0040), **k), "gloss"); add(c, turn(tube(rounded(.2450, .1030, .006), .0012, 8), NAV(0, .7560, .0090), **k), "dark")
    sw = .1740; screen(c, (sw, sw / MAP_ASPECT), NAV(.0080, .7560, .0094), MAP, **k); add(c, turn(tube(rounded(sw + .003, sw / MAP_ASPECT + .003, .003), .0011, 6), NAV(.0080, .7560, .0093), **k), "void")
    for i, t_ in enumerate(("MAP", "DEST", "AUDIO", "INFO")): text(c, (.0250, .0125), NAV(-.1000, .7920 - i * .0155, .0096), t_, "soft", scale=.60, **k)
    at = NAV(-.1000, .7210, .008); add(c, turn(lathe([(.0110, -.002), (.0106, .0100), (.0094, .0116), (0, .0116)], 40), at, **k), "alloy")
    for i, t_ in enumerate(("\u25B2", "\u25BC", "+", "-", "\u25CE")): text(c, (.0140, .0140), NAV(.1090, .7920 - i * .0180, .0096), t_, "soft", scale=.70, **k)

    # ------------------------------------------------ climate knobs and switches between the silver struts
    k = dict(x=-LEAN); add(c, extrude([(-.55, .706), (-.345, .704), (-.262, .520), (-.262, .30), (-.55, .30)], -.122, .122, 8), "plastic", 215); add(c, turn(box(.2200, .1900, .008, .005), STACK(0, .6050, .001), **k), "plastic")
    show(c, (.1500, .0140), STACK(0, .6830, .0056), picture(630, 58, COLOUR["gloss"], lambda d, u: (d.text((110 * u, 29 * u), "12:45", fill=(255, 92, 40), font=font(38 * u), anchor="mm"), d.text((520 * u, 29 * u), "PASS AIRBAG OFF", fill=(196, 198, 200), font=font(19 * u), anchor="mm"))), **k)
    show(c, (.0260, .0190), STACK(0, .6830, .0070), picture(110, 80, (30, 30, 32), lambda d, u: (d.line([(55 * u, 14 * u), (87 * u, 66 * u), (23 * u, 66 * u), (55 * u, 14 * u)], fill=(232, 42, 30), width=5 * u, joint="curve"), d.line([(55 * u, 34 * u), (68 * u, 56 * u), (42 * u, 56 * u), (55 * u, 34 * u)], fill=(232, 42, 30), width=3 * u))), PLASTIC, **k)
    for x, t_, l, r in ((-.0700, "21", "18", "32"), (0, "FAN", "0", "7"), (.0700, "MODE", "", "")):
        at = STACK(x, .6420, .004); add(c, turn(lathe([(.0280, -.004), (.0280, .0030), (.0262, .0046), (.0225, .0040)], 64), at, **k), "gloss"); add(c, turn(lathe([(.0222, .002), (.0216, .0170), (.0204, .0190), (.0180, .0192), (.0172, .0182)], 64), at, **k), "alloy")
        for g in np.arange(0, 2 * np.pi, np.pi / 15): add(c, turn(turn(box(.0010, .0010, .0130, .0004, 2), (.0220 * np.cos(g), .0220 * np.sin(g), .0100)), at, **k), "dark")
        q, n, uv = disc((0, 0, .0184), .0174, .0174); panel(c, turn((q, n), at, **k) + (uv,), sheet.put(picture(110, 110, (12, 12, 14), lambda d, u: (d.text((55 * u, 58 * u), t_, fill=(238, 239, 241), font=font((34 if len(t_) < 3 else 24) * u), anchor="mm"), d.line([(55 * u, 8 * u), (55 * u, 26 * u)], fill=(232, 58, 40), width=5 * u)))), GLOSS)
    for i, t_ in enumerate(("OFF", "A/C", "REC", "FRONT", "REAR")): x = -.0840 + i * .0420; add(c, turn(box(.0340, .0110, .0160, .0040), STACK(x, .5960, .006), **k), "alloy"); text(c, (.0330, .0100), STACK(x, .5810, .0056), t_, "plastic", scale=.72, **k)
    add(c, turn(box(.1240, .0300, .006, .004), STACK(-.0380, .5500, .0030), **k), "void"); at = STACK(.0700, .5500, .004); add(c, turn(lathe([(.0190, -.004), (.0190, .0040), (.0172, .0062), (.0156, .0050)], 56), at, **k), "alloy"); q, n, uv = disc((0, 0, .0052), .0158, .0158)
    panel(c, turn((q, n), at, **k) + (uv,), sheet.put(picture(110, 110, (14, 14, 16), lambda d, u: [d.text((55 * u, h * u), t_, fill=(236, 66, 48), font=font(s * u), anchor="mm") for t_, h, s in (("ENGINE", 34, 17), ("START", 57, 22), ("STOP", 80, 17))])), GLOSS)
    for s in (-1, 1): p = spline([(s * .1290, .7080, -.3260), (s * .1300, .6600, -.3050), (s * .1330, .5900, -.2720), (s * .1290, .5200, -.2380), (s * .1240, .4700, -.2150)], 8); add(c, sweep(p, .0085, np.interp(np.linspace(0, 1, len(p)), [0, .3, 1], [.0120, .0170, .0200]), (0, .4, .9), 26, 3.6)[0], "silver")

    # ------------------------------------------------ console: the gear lever in its ring, switches, cup holders, handbrake
    zs = np.linspace(-.262, .40, 12); add(c, extrude([(-.262, FLOOR(-.262))] + [(v, FLOOR(v)) for v in zs[1:]] + [(.41, .28), (-.262, .28)], -.120, .120, 10), "plastic", 220)
    for s in (-1, 1): add(c, tube([(s * .1200, FLOOR(v) - .0010, v) for v in zs[1:]], .0060, 14), "hide")
    g0 = np.array([0, FLOOR(-.150) + .001, -.150]); add(c, turn(lathe([(.0940, -.006), (.0940, .0050), (.0905, .0088), (.0800, .0098), (.0715, .0080), (.0690, .0020), (.0680, -.004)], 88), g0, FLAT + .07), "silver"); add(c, turn(lathe([(.0700, .0010), (.0001, .0010)], 64), g0, FLAT + .07), "void")
    t = np.linspace(0, 2 * np.pi, 73); rows = []                                    # the boot: four soft folds, narrowing to the lever
    for f in np.linspace(0, 1, 15): r = np.interp(f, [0, .15, .5, .85, 1], [.0680, .0600, .0390, .0190, .0135]); r = r * (1 + .07 * np.sin(np.pi * f) * np.cos(4 * t)); rows.append(np.stack([r * np.cos(t), np.full(73, g0[1] + .003 + .080 * f + .004 * np.sin(f * 9)), g0[2] - .018 * f + r * np.sin(t)], -1))
    add(c, skin(rows, (0, g0[1], -.150), True), "hide")
    for g in (9, 27, 45, 63): e = np.array([r[g] for r in rows]); d = np.array([np.cos(t[g]), .6, np.sin(t[g])]); sew(e[1:-1] + d * .0010, d)
    knob = g0 + [0, .0800, -.0180]; add(c, turn(lathe([(.0110, -.004), (.0125, .0060), (.0110, .0140), (.0135, .0240), (.0200, .0370)], 48), knob, FLAT - .10), "gloss"); add(c, turn(lathe([(.0200, .0368), (.0235, .0480), (.0240, .0580), (.0215, .0680), (.0170, .0725), (.0150, .0735)], 48), knob, FLAT - .10), "alloy"); q, n, uv = disc((0, 0, .0736), .0152, .0152)
    panel(c, turn((q, n), knob, FLAT - .10) + (uv,), sheet.put(picture(110, 110, (13, 13, 15), lambda d, u: ([d.line([(x * u, 34 * u), (x * u, 76 * u)], fill=(232, 233, 235), width=4 * u) for x in (28, 46, 64, 82)], d.line([(28 * u, 55 * u), (82 * u, 55 * u)], fill=(232, 233, 235), width=4 * u), [d.text((x * u, yy * u), t_, fill=(236, 60, 44) if t_ == "R" else (240, 240, 240), font=font(18 * u), anchor="mm") for x, yy, t_ in ((28, 22, "R"), (46, 22, "1"), (64, 22, "3"), (82, 22, "5"), (46, 90, "2"), (64, 90, "4"), (82, 90, "6"))]))), GLOSS)
    k = dict(x=FLAT + .06); add(c, turn(box(.1500, .0480, .0080, .0036), (.0200, FLOOR(-.018) + .002, -.018), **k), "silver")
    for i, t_ in enumerate(("TRC OFF", "SPORT", "VSC OFF")): p = np.array([-.0260 + i * .0460, FLOOR(-.018) + .0062, -.018]); add(c, turn(box(.0400, .0300, .0060, .0026), p, **k), "soft"); text(c, (.0340, .0130), p + [0, .0034, 0], t_, "soft", scale=.56, **k)
    for zz in (.120, .215): at = (.0350, FLOOR(zz) + .0006, zz); add(c, turn(lathe([(.0460, 0), (.0460, .0040), (.0425, .0056), (.0405, .0030), (.0400, .0012)], 56), at, FLAT), "dark"); add(c, turn(lathe([(.0402, .0016), (0, .0016)], 48), at, FLAT), "void")
    p = spline([(-.0780, .4960, .1900), (-.0780, .5150, .1200), (-.0780, .5480, .0100), (-.0780, .5760, -.0750)], 9); f = np.linspace(0, 1, len(p)); add(c, sweep(p, np.interp(f, [0, .3, .55, 1], [.0190, .0150, .0135, .0150]), np.interp(f, [0, .3, .55, 1], [.0230, .0170, .0140, .0160]), (0, 1, .3), 28, 2.4)[0], "hide"); d = (p[-1] - p[-3]) / np.linalg.norm(p[-1] - p[-3])
    add(c, tube([p[-1] - d * .002, p[-1] + d * .006], .0150, 24), "alloy"); add(c, tube([p[-1] + d * .004, p[-1] + d * .015], .0078, 20), "chrome"); sew((p + np.array([0, .96, .28]) * np.interp(f, [0, .3, .55, 1], [.0232, .0172, .0142, .0162])[:, None])[3:-1], (0, 1, .3))
    add(c, turn(box(.2360, .260, .34, .012), (0, .365, .560)), "hide", 190)

    # ------------------------------------------------ seats: black hide bolsters, suede middles, red stitching
    n, m = 34, 53; grid = np.stack([*np.meshgrid(np.arange(m), np.arange(n)), np.zeros((n, m))], -1).astype(float); col = surface(grid, np.zeros_like(grid) + [0, 0, 1.])[0][..., 0].mean(1); col = np.floor(col) + .5; a = np.interp(col, np.arange(m), np.linspace(0, 2 * np.pi, m)); mid = (np.abs(np.abs(np.cos(a)) ** .42) < .62) & (np.sin(a) > 0)
    soft = lambda p: np.round(np.clip(125 + (p[..., 1] - .28) * 520, 115, 240)).astype(int)
    for x in (-.3560, .3560):
        go = np.array([x, 0, 0]); put = lambda m_, name, s=235: add(c, (m_[0] + go, m_[1]), name, s)
        for j, (way, across, high, dip, roll) in enumerate((([(.290, -.135), (.340, -.065), (.333, .135), (.317, .395)], [(0, .186), (.3, .218), (1, .224)], .062, .022, .60), ([(.340, .375), (.505, .465), (.705, .530), (.900, .577)], [(0, .216), (.45, .232), (.80, .224), (1, .160)], .052, .024, .60), ([(.820, .560), (.945, .587), (1.065, .599)], [(0, .140), (.5, .130), (1, .104)], .044, .004, .80))):
            q, line, up = pad(way, across, high, 1, 0, dip, n, roll, .022)
            if j < 2 and len(mid) != len(q[0]): print('   seat', len(mid), len(q[0]))
            if j < 2 and len(mid) == len(q[0]): put((q[0][~mid], q[1][~mid]), "hide", soft); put((q[0][mid], q[1][mid]), "suede", soft)
            else: put(q, "hide", soft)
            for g in (-.62, .62): put(tube(line(g, .0006)[3:-3], .0021, 7), "seam"); put(stitches(line(g * 1.06, .0014)[3:-3], np.abs(up).mean(0) * [0, 1, -1], .0032, .0066), "thread", 255)
            if j == 1:                                                              # BRZ, sewn in red under the shoulders
                rowat = lambda g, i: np.array([np.interp(i, np.arange(n), line(g, .0032)[:, a_]) for a_ in range(3)])
                for h, ch in enumerate("BRZ"):
                    for stroke in {**LETTERS, "Z": [[(0, 1), (1, 1), (0, 0), (1, 0)]]}[ch]: s_ = np.array(stroke, float); put(tube(np.array([rowat((.052 - h * .036 - b * .026) / .225, 21.6 + e * 2.0) for b, e in s_]), .0019, 7), "thread", 255)
        for s in (-1, 1): put(tube([(s * .045, .890, .588), (s * .045, .960, .600)], .0060, 12), "chrome"); put(turn(box(.020, .035, .44, .008), (s * .170, .222, .145)), "dark", 140)
        put(turn(box(.33, .46, .030, .014), (0, .545, .603), -.30), "plastic", 170); put(turn(box(.40, .060, .46, .020), (0, .262, .145)), "plastic", 120); s = -np.sign(x); put(turn(box(.024, .055, .030, .006), (s * .232, .385, .375), .3), "gloss"); put(turn(box(.018, .016, .006, .002, 3), (s * .232, .4110, .3870), .3 + FLAT), "red")

    # ------------------------------------------------ doors
    prof = spline([(.882, .772), (.876, .748), (.852, .731), (.812, .7235), (.752, .7200), (.687, .7180), (.652, .7140), (.592, .7110), (.512, .7140), (.392, .7010), (.292, .6890), (.200, .6680)], 6); zs = np.linspace(-.572, .545, 25)
    for s in (-1, 1):
        high = np.interp(zs, [-.567, -.197, .103, .403, .545], [-.020, -.008, -.002, .004, .010]); inn = np.interp(zs, [-.572, -.447, -.197, .545], [-.030, -.016, 0, .010]); lift = np.clip((prof[:, 0] - .65) / .2, 0, 1)
        q = np.stack([np.stack([s * (prof[:, 1] + i), prof[:, 0] + h * lift, np.full(len(prof), zz)], -1) for zz, h, i in zip(zs, high, inn)]); add(c, skin(q, (s * 1.5, .55, 0)), "hide", lambda p: np.round(np.clip(120 + (p[..., 1] - .35) * 260, 108, 238)).astype(int))
        on = lambda zz, yy, out=0.: np.array([s * (np.interp(-yy, -prof[:, 0], prof[:, 1]) + np.interp(zz, zs, inn) - out), yy, zz]); side = -s * np.pi / 2; row = lambda yy, a_, b_, out, n_=40: np.array([on(zz, yy(zz) if callable(yy) else yy, out) for zz in np.linspace(a_, b_, n_)])
        sew(row(.838, -.52, .50, .0012, 90), (-s, .3, 0)); add(c, tube(row(.833, -.53, .51, -.0002, 60), .0013, 6), "seam")
        add(c, sweep(row(.762, -.470, .400, .000, 40), np.interp(np.linspace(0, 1, 40), [0, .1, .9, 1], [.020, .046, .050, .034]), .0060, (-s, 0, 0), 24, 4)[0], "suede"); [sew(row(.762 + g, -.44, .37, .0050, 80), (-s, 0, 0)) for g in (-.040, .041)]
        m_ = np.array([on(-.215 + p[0], .7680 + p[1], .0078) for p in rounded(.125, .044, .018, 9)]); add(c, tube(m_, .0036, 10), "silver"); add(c, skin(np.array([m_.mean(0) + (m_ - m_.mean(0)) * f for f in (1, .5, .01)]), m_.mean(0) + [s, 0, 0]), "void"); add(c, sweep(row(.770, -.265, -.165, .0125, 14), np.interp(np.linspace(0, 1, 14), [0, .6, 1], [.0060, .0115, .0080]), .0040, (-s, 0, 0), 18)[0], "chrome")
        grab = spline([(-.330, .745), (-.300, .690), (-.240, .645), (-.150, .622), (-.090, .618)], 9); p = np.array([on(a_, b_, .0340 * np.sin(np.pi * np.clip(i / (len(grab) - 1), .02, .98)) ** .5 + .006) for i, (a_, b_) in enumerate(grab)]); add(c, sweep(p, .0125, .0085, (-s, .2, 0), 24, 3)[0], "silver")
        arm = spline([(-.180, .6000), (-.080, .6040), (.080, .6060), (.260, .6100), (.360, .6240)], 9); p = np.array([on(a_, b_, .0190) for a_, b_ in arm]); f = np.linspace(0, 1, len(p)); add(c, sweep(p, np.interp(f, [0, .2, .9, 1], [.020, .034, .038, .020]), np.interp(f, [0, .2, .85, 1], [.014, .032, .034, .012]), (-s, .25, 0), 30)[0], "hide"); sew(np.array([on(a_, b_ + .033, .0) for a_, b_ in arm])[6:-6] - [s * .044, 0, 0], (-s * .7, .7, 0))
        add(c, turn(box(.150, .020, .016, .006), on(-.090, .6200, .054), 0, side), "gloss"); [add(c, turn(turn(box(.026, .008, .014, .003, 4), (0, 0, 0), .25), on(g, .6320, .055), 0, side), "dark") for g in (-.135, -.095)]
        add(c, sweep(row(.362, -.487, .273, .010, 24), .050, .012, (-s, 0, 0), 24, 5)[0], "plastic", 190); at = on(-.390, .500, .004); add(c, turn(lathe([(.0800, -.006), (.0800, .0030), (.0770, .0055), (.0730, .0040)], 64), at, 0, side), "dark"); q, n_, uv = disc((0, 0, .0036), .0730, .0730)
        if s < 0: mesh = sheet.put(picture(180, 180, (32, 32, 34), lambda d, u: [d.ellipse([(i * 6 + 1.6 + 3 * (j % 2)) * u, (j * 5.2 + 1.4) * u, (i * 6 + 4.6 + 3 * (j % 2)) * u, (j * 5.2 + 4.4) * u], fill=(6, 6, 7)) for i in range(30) for j in range(35)]))
        panel(c, turn((q, n_), at, 0, side) + (uv,), mesh, PLASTIC)

    for s in (-1, 1):                                                               # the walls ahead of the doors and beside the rear seats
        q = np.array([[(s * (.722 + .03 * np.clip((h - .5) / .38, 0, 1)), h, zz) for h in np.linspace(.18, .872, 9)] for zz in np.linspace(.500, 1.120, 9)]); add(c, skin(q, (s * 1.5, .5, .8)), "hide", 165)
        q = np.array([[(s * .700, h, zz) for h in np.linspace(.18, .820, 7)] for zz in np.linspace(-.90, -.545, 5)]); add(c, skin(q, (s * 1.5, .5, -.7)), "carpet", 120)

    # ------------------------------------------------ floor, mats and drilled pedals
    add(c, turn(box(1.42, .006, 1.90, .002, 2), (0, .200, .12)), "carpet", 150); add(c, turn(box(1.40, .44, .008, .002, 2), (0, .37, -.80), -.35), "carpet", 120)
    for x in (WX, -WX): add(c, turn(box(.40, .010, .56, .004), (x, .207, -.42)), "suede", 190); add(c, tube(np.array([(x + p[0], .213, -.42 + p[1]) for p in rounded(.392, .552, .03)]), .0032, 7), "thread", 200)
    for x, ww, hh in ((WX - .105, .058, .064), (WX - .015, .066, .064), (WX + .080, .048, .125), (WX - .200, .060, .150)):
        add(c, turn(box(ww, hh, .009, .004), (x, .335, -.592), -.55), "alloy")
        for i in np.linspace(-.32, .32, 3 if hh < .1 else 5):
            for h in (-.24, .24): add(c, turn(turn(lathe([(.0062, .0010), (0, .0010)], 16), (h * ww, i * hh, .0046)), (x, .335, -.592), -.55), "void")
        add(c, tube([(x, .350, -.602), (x, .510, -.700)], .0065, 10), "plastic", 140)

    # ------------------------------------------------ inside mirror
    at = np.array([0, 1.108, -.166]); screen(c, (.2360, .0580), at + [0, .0002, .0150], MIRROR, x=.02); add(c, turn(box(.2480, .0700, .0260, .0125), at, .02), "gloss"); add(c, turn(tube(rounded(.2390, .0610, .016), .0024, 8), at + [0, 0, .0140], .02), "plastic"); add(c, tube(spline([at + [0, .01, -.012], at + [0, .040, -.050], at + [0, .056, -.090]], 8), .0085, 14), "plastic")

    # ------------------------------------------------ the wheel
    w.keep[:] = False; R0, r = .1670, .0162; a = np.linspace(0, 2 * np.pi, 161); loop = np.c_[np.sin(a) * R0, np.cos(a) * R0, np.full(161, .010)]
    thick = r + .0024 * np.exp(-((np.abs(np.angle(np.exp(1j * a))) - 1.12) / .26) ** 2); add(w, tube(loop, thick, 26), "hide"); inner = loop * [1 - r * .97 / R0, 1 - r * .97 / R0, 1]
    for i in range(0, 160, 5): n_ = -loop[i + 2] * [1, 1, 0]; add(w, stitches(inner[i:i + 6] + [0, 0, .003], n_ / np.linalg.norm(n_), .0030, .0058), "thread")
    for t0 in (.95, 2.45, -.95, -2.45): j = ((np.arange(3) - 1) * .012 + t0) % (2 * np.pi) / (2 * np.pi) * 160; add(w, tube(np.stack([np.interp(j, np.arange(161), loop[:, i]) for i in range(3)], -1), r + .0011, 24), "seam")
    f = np.linspace(0, 1, 18)
    for s in (-1, 1):
        line = np.c_[s * (.040 + .114 * f), .014 - .004 * f, .010 + 0 * f]; add(w, sweep(line, .0300 - .0100 * np.sin(f * np.pi / 2) + .004 * f ** 4, .0090, (0, 0, 1), 28, 4)[0], "hide"); add(w, sweep(np.c_[s * (.062 + .086 * f), .0310 - .012 * f, .0165 - .001 * f], .0050, .0048, (0, 0, 1), 18, 3)[0], "silver"); at = np.array([s * .1030, .0020, .0170])
        add(w, turn(lathe([(.0200, -.004), (.0196, .0030), (.0180, .0042), (.0090, .0044)], 48), at), "gloss"); add(w, turn(lathe([(.0092, .0030), (.0088, .0062), (0, .0066)], 40), at), "soft")
        for g, t_ in zip((np.pi / 2, -np.pi / 2, np.pi, 0), ("+", "-", "\u25C4", "\u25BA")): text(w, (.0080, .0080), at + [.0142 * np.cos(g), .0142 * np.sin(g), .0047], t_, scale=.95)
        e = np.interp(f, [0, .55, 1], [.0330, .0250, .0270]); add(w, sweep(np.c_[s * e, -.048 - .106 * f, .0105 + .003 * np.sin(f * np.pi)], .0125, .0085, (0, 0, 1), 22, 4)[0], "silver")
    add(w, turn(box(.034, .100, .008, .003), (0, -.098, .0070)), "gloss")
    t = np.linspace(0, 2 * np.pi, 73); pad_ = lambda f_, zz: np.stack([.0700 * f_ * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .86, -.0040 + np.where(np.sin(t) > 0, .0560, .0680) * f_ * np.sin(t), np.full(73, zz)], -1); add(w, skin([pad_(.80, -.060), pad_(.94, -.020), pad_(1.0, .002), pad_(1.0, .0140), pad_(.95, .0225), pad_(.84, .0275), pad_(.6, .0310), pad_(.3, .0325), pad_(.01, .0330)], (0, 0, -.02), True), "hide")
    b = .90; e = pad_(b, .0262); add(w, tube(e, .0011, 6), "seam")
    star = lambda d, u, x, yy, r_: d.polygon([((x + r_ * k_ * np.cos(g)) * u, (yy + .62 * r_ * k_ * np.sin(g)) * u) for g, k_ in ((i * np.pi / 4, 1 if i % 2 == 0 else .17) for i in range(8))], fill=(232, 234, 238))
    def badge(d, u): d.rectangle([0, 0, 260 * u, 150 * u], fill=(18, 42, 122)); star(d, u, 82, 62, 52); [star(d, u, *p_, 24) for p_ in ((150, 44), (204, 66), (190, 96), (142, 104), (112, 84))]
    q, n_, uv = disc((0, .0030, .0342), .0250, .0140); panel(w, (q, n_, uv), sheet.put(picture(260, 150, (18, 42, 122), badge)), GLOSS); add(w, tube(np.c_[.0256 * np.cos(t), .0030 + .0145 * np.sin(t), np.full(73, .0338)], .0018, 10), "chrome")

    out = [raw[:20]]
    for p in P:
        v = np.concatenate([p.v[p.keep]] + list(p.extra)).reshape(-1); v, i = np.unique(v.view(np.dtype((np.void, 16))), return_inverse=True); v = v.view(VERTEX); t = i.reshape(-1, 3).astype("<u4"); out += [struct.pack("<2I", len(v), t.size), v.tobytes(), t.tobytes()]; print("  ", len(v), "corners", len(t), "triangles")
    with open(os.path.join(ROOT, "models", NAME + "-cockpit.bin"), "wb") as f: f.write(gzip.compress(b"".join(out), 9, mtime=0))
    Image.fromarray(sheet.im).save(os.path.join(ROOT, "models", NAME + "-cockpit.webp"), quality=93, method=6); print("   sheet used to", sheet.y + sheet.row)


if __name__ == "__main__": main()

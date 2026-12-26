#!/usr/bin/env python3
"""Finish the 1965 Shelby GT350's cabin: a whole wood-rimmed steering wheel that turns, a strip speedometer that works, a slim radio with a map in its slot, black carpet with mats,
and closed gaps beside the tunnel and under the seats.

  python3 tools/build-shelby-gt350-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, MAP, METAL, MIRROR, PLASTIC, WING, Cabin, box, disc, font, picture, plate, turn
from cabin_parts import tube

HUB, GRIP = -.0256, 1.164  # GRIP: this car's `grip` in the game's TRUCK_HELM table
SOURCE = "9c38d03"
COLOUR = {"hide": (41, 41, 43), "chrome": (206, 208, 212), "gloss": (8, 9, 11), "dark": (17, 17, 19), "plastic": (24, 24, 26), "carpet": (30, 30, 33), "piping": (62, 62, 66), "blue": (32, 62, 122), "wood": (104, 52, 22), "alloy": (158, 160, 164), "brass": (168, 146, 96)}
FINISH = {"hide": HIDE, "chrome": METAL, "gloss": GLOSS, "dark": PLASTIC, "plastic": PLASTIC, "carpet": CLOTH, "piping": PLASTIC, "blue": PLASTIC, "wood": GLOSS, "alloy": METAL, "brass": METAL}


def main():
    K = Cabin("shelby-gt350", SOURCE, COLOUR, FINISH, room=2); c, w = K.c, K.w; lo, hi = c.lo, c.hi; live = np.isin(c.m, (DIALS, MAP, MIRROR, WING)); k = c.k
    # ------------------------------------------------ steering wheel: rim, spokes and hub were part of the dash and stood still
    rim = np.isin(k, (236, 239, 246, 286, 320, 365, 367, 412, 426, 455, 459, 460, 464, 522, 524, 526)); metal = np.isin(k, (235, 273)); hub = np.isin(k, (402, 405, 409)); stalk = np.isin(w.k, (0, 3, 6)); rivets = [(w.lo[i] + w.hi[i]) / 2 for i in range(len(w.lo)) if i not in (0, 3, 6)]
    K.give(rim, "wood"); K.give(metal | (k == 402), "alloy"); K.give(k == 405, "gloss"); c.keep &= k != 409; K.move(rim | metal | (hub & (k != 409)), grip=GRIP); w.keep &= stalk; K.move(stalk, out=True, grip=GRIP)
    for q in rivets: K.add(turn(disc((0, 0, 0), .0036, .0036, 0.)[:2], q + [0, 0, .0006]), "brass", 235, w)
    def emblem(d, u):
        ring = lambda r, f: d.ellipse([(100 - r) * u, (100 - r) * u, (100 + r) * u, (100 + r) * u], fill=f); ring(100, (10, 10, 12)); ring(96, (206, 208, 212)); ring(90, (22, 44, 104)); ring(66, (206, 208, 212)); ring(62, (176, 22, 28))
        d.polygon([(x * u, y * u) for x, y in ((100, 44), (112, 50), (114, 62), (126, 78), (124, 100), (112, 118), (118, 140), (134, 146), (120, 154), (100, 150), (80, 154), (66, 146), (82, 140), (88, 118), (76, 100), (74, 78), (86, 62), (88, 50))], fill=(240, 240, 238)); d.rectangle([40 * u, 88 * u, 160 * u, 114 * u], fill=(22, 44, 104)); d.text((100 * u, 101 * u), "COBRA", fill=(244, 244, 242), font=font(28 * u), anchor="mm")
    K.face((0, .0008, HUB), .0185, picture(200, 200, COLOUR["gloss"], emblem), to=w)
    # ------------------------------------------------ strip speedometer: its own corner of the gauge picture (index-CobbB2bV.js draws it at 10..528, 100..228)
    t = np.arctan2(.014, .061); n = np.array([0, -np.sin(t), np.cos(t)]); q, m, uv = plate(.2440, .0605); W = 384 * 2.4; uv = np.stack([(10 + 518 * uv[..., 0]) / W, 1 - (100 + 128 * uv[..., 1]) / 384], -1)
    K.panel(turn((q, m), np.array([-.3775, .8645, -.5750]) + n * .0020, x=t) + (uv,), None, DIALS)
    # ------------------------------------------------ radio with a map; the smeared sticker goes
    slot = np.isin(k, [i for i in range(len(lo)) if lo[i, 0] > -.104 and hi[i, 0] < .104 and lo[i, 1] > .811 and hi[i, 1] < .877 and lo[i, 2] > -.58]) & ~live; print("   radio", int(slot.sum()), np.unique(k[slot])); c.keep &= ~slot; c.keep &= ~np.isin(k, [i for i in range(len(lo)) if lo[i, 0] > .090 and hi[i, 0] < .216 and lo[i, 1] > .69 and hi[i, 1] < .762 and lo[i, 2] > -.62])
    at = np.array([0, .8440, -.5610]); K.add(turn(box(.2080, .0680, .0140, .004, 3), at), "gloss", 220); e = np.array([(-.1035, -.0335), (.1035, -.0335), (.1035, .0335), (-.1035, .0335), (-.1035, -.0335)]); K.add(tube(np.c_[e + at[:2], 0 * e[:, 0] + at[2] + .0070], .0014, 8), "chrome", 215); K.screen((.1450, .0500), at + [0, 0, .0078], MAP)
    for s in (-1, 1):
        for r, z, name in ((.0120, -.5532, "chrome"), (.0085, -.5526, "gloss")): K.add(turn(disc((0, 0, 0), r, r, 0.)[:2], (s * .0880, .8440, z)), name, 230)
    # ------------------------------------------------ carpet, mats and what lies under the seats
    floor = np.isin(k, [78]) & ~live; K.give(floor, "carpet"); K.add(turn(box(1.36, .012, 1.640, .003, 2), (0, .2760, -.200)), "carpet", 170)
    for s, z in ((-1, 0.), (1, .080)):
        K.add(turn(box(.075, .200, .900, .006, 2), (s * .1050, .3500, .060)), "carpet", 160); K.add(turn(box(.480, .150, .400, .010, 3), (s * .3760, .3520, .030 + z)), "dark", 150)
        K.add(turn(box(.360, .010, .400, .004, 3), (s * .4150, .3010, -.480)), "plastic", 235); m = np.array([(-.18, -.2), (.18, -.2), (.18, .2), (-.18, .2), (-.18, -.2)]); K.add(tube(np.c_[m[:, 0] + s * .4150, 0 * m[:, 0] + .3065, m[:, 1] - .480], .0030, 8), "blue")
    K.save(trim=True)


if __name__ == "__main__": main()

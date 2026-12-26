#!/usr/bin/env python3
"""Finish the Ferrari Roma's cabin after Ferrari's own photographs of the car.

The source left the rim, spokes and badge of the steering wheel in the fixed cabin, so only some buttons turned: all of it is
one wheel now, with the metal spoke and tan stitching. The driver gets the car's wide curved display with a live map, the
passenger a strip display, the gear selector its metal plate, and there are whole seats in black and tan leather.

  python3 tools/build-ferrari-roma-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, MAP, METAL, MIRROR, PLASTIC, WING, Cabin, box, font, picture, surface, turn
from cabin_parts import tube

SOURCE = "9feaab7"
COLOUR = {"hide": (33, 33, 35), "suede": (120, 68, 30), "tan": (134, 77, 36), "thread": (168, 104, 54), "seam": (20, 20, 21), "alloy": (150, 152, 156), "chrome": (208, 210, 214), "gloss": (8, 9, 11), "dark": (19, 19, 21), "plastic": (24, 24, 26), "carpet": (22, 22, 24), "mesh": (28, 28, 30), "red": (150, 16, 14)}
FINISH = {"hide": HIDE, "suede": HIDE, "tan": HIDE, "thread": PLASTIC, "seam": PLASTIC, "alloy": METAL, "chrome": METAL, "gloss": GLOSS, "dark": PLASTIC, "plastic": PLASTIC, "carpet": CLOTH, "mesh": PLASTIC, "red": GLOSS}
INK, RED, EYE = (230, 231, 233), (236, 54, 40), np.array([-.3773, 1.02, .52])
HELM, PHI = np.array([-.3751, .8241, .0112]), -.2316   # the wheel's middle and lean, as in the game's TRUCK_HELM


def main():
    K = Cabin("ferrari-roma", SOURCE, COLOUR, FINISH, room=8); c, w = K.c, K.w; lo, hi = c.lo, c.hi; count = np.bincount(c.k, minlength=len(lo)); live = np.isin(c.m, (DIALS, MAP, MIRROR, WING))
    def paint(p, s, name): p.v["uv"][s] = np.round(K.sheet.uv(K.tile[name], .5, .5) * 8192); p.v["m"][s] = FINISH[name]
    def out(name, s): s = s & c.keep; print("  ", name, int(s.sum())); c.keep &= ~s
    for p in (c, w):
        tone = p.base.max(1); flat = np.ptp(p.base, axis=1) < 6; paint(p, (p.m == HIDE) & flat & (tone > 40) & (tone < 90), "hide"); paint(p, (p.m == HIDE) & flat & (tone > 145) & (tone < 180), "alloy")

    # ------------------------------------------------ the whole steering wheel turns
    co, si = np.cos(PHI), np.sin(PHI); R = np.array([[1, 0, 0], [0, co, -si], [0, si, co]]); q = (c.v["p"].astype(float) / 12000 - HELM) @ R; far = np.zeros(len(lo)); np.maximum.at(far, c.k, np.hypot(q[..., 0], q[..., 1]).max(1)); a, b = np.full(len(lo), 9.), np.full(len(lo), -9.); np.minimum.at(a, c.k, q[..., 2].min(1)); np.maximum.at(b, c.k, q[..., 2].max(1))
    ours = ((far < .205) & (a > -.09) & (b < .09) & (count > 0))[c.k]; spoke = np.isin(c.k, np.where((far < .1625) & (lo[:, 0] > HELM[0] - .031) & (hi[:, 0] < HELM[0] + .031) & (hi[:, 1] < .7300))[0]) & ours; seam = np.isin(c.k, (1494, 1508, 1586)); rim = np.isin(c.k, (1506, 1507, 1532, 1568)); paint(c, spoke, "chrome"); paint(c, seam, "thread"); paint(c, rim, "hide"); paint(w, np.isin(w.k, (7, 18, 73)), "thread")
    g = c.v[ours].copy(); g["p"] = np.round(q[ours] * 12000); g["n"] = np.round(np.clip(g["n"].astype(float) @ R, -127, 127)); w.extra.append(g); c.keep &= ~ours; print("   wheel", int(ours.sum()), "triangles, spoke", int(spoke.sum())); body = q[ours]
    def front(x, y):
        """The face of the wheel towards the driver at (x, y)."""
        A, B, C = body[:, 0], body[:, 1], body[:, 2]; d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); d = np.where(np.abs(d) < 1e-12, 1e-12, d); u = ((x - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (y - A[:, 1])) / d; v = ((B[:, 0] - A[:, 0]) * (y - A[:, 1]) - (x - A[:, 0]) * (B[:, 1] - A[:, 1])) / d; k = (u >= 0) & (v >= 0) & (u + v <= 1); z = A[k, 2] + u[k] * (B[k, 2] - A[k, 2]) + v[k] * (C[k, 2] - A[k, 2]); return z.max() if len(z) else np.nan
    def key(x, y, a, b, t, ink=INK, scale=.62, bg="gloss"):
        e = .004; z = front(x, y); sx, sy = (front(x + e, y) - front(x - e, y)) / (2 * e), (front(x, y + e) - front(x, y - e)) / (2 * e); n = np.array([-sx, -sy, 1]); n /= np.linalg.norm(n); print("    ", t, round(float(z), 4), n.round(2)); K.text((a, b), np.array([x, y, z]) + n * .0016, t, bg=bg, ink=ink, scale=scale, to=w, x=-np.arcsin(n[1]), y=np.arctan2(n[0], n[2]))
    w.keep &= ~np.isin(w.k, (23, 24, 30, 33, 42, 43, 57, 61, 62, 78))
    for x, y, t in ((-.1150, -.0080, "VOICE"), (-.0930, -.0080, "PHONE"), (-.1150, -.0230, "CRUISE"), (-.0930, -.0230, "RES"), (.0930, -.0080, "HOME"), (.1150, -.0080, "VIEW"), (.0930, -.0230, "OK"), (.1150, -.0230, "MAX")): key(x, y, .0205, .0125, t, scale=.44)
    def start(d, u): d.text((75 * u, 26 * u), "START", fill=INK, font=font(30 * u), anchor="mm"); d.line([(28 * u, 46 * u), (122 * u, 46 * u)], fill=INK, width=int(3 * u)); d.text((75 * u, 67 * u), "STOP", fill=RED, font=font(30 * u), anchor="mm")
    K.show((.0360, .0221), (0, -.0880, front(0, -.0905) + .0020), picture(150, 92, COLOUR["gloss"], start), GLOSS, w)

    # ------------------------------------------------ driver's display: one curved sheet of glass, with the map at its right
    out("old display", live & (c.m == DIALS)); depth = lambda x, y: -.2530 - .177 * (y - .824) + .67 * (x + .3765) ** 2
    def glass(x0, x1, y0, y1, lift, uv, kind):
        u, v = np.meshgrid(np.linspace(0, 1, 25), np.linspace(0, 1, 7)); x, y = x0 + (x1 - x0) * u, y1 + (y0 - y1) * v; n = np.stack([-1.34 * (x + .3765), 0 * x + .177, 0 * x + 1], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); q, m = surface(np.stack([x, y, depth(x, y) + lift], -1), n); t = surface(np.stack([u, v, 0 * u], -1), np.zeros(u.shape + (3,)) + [0, 0, 1.])[0][..., :2]
        if m.reshape(-1, 3)[:, 2].mean() * np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])[:, 2].mean() < 0: q, m, t = q[:, ::-1], m[:, ::-1], t[:, ::-1]
        K.corners(c, q, m, kind, uv(t) if uv else np.broadcast_to(K.sheet.uv(K.tile["gloss"], .5, .5), t.shape), 240)
    X = -.3765; glass(X - .176, X + .176, .7870, .9150, .0030, None, GLOSS); glass(X - .165, X + .165, .7940, .9080, .0050, lambda t: np.stack([t[..., 0], 1 - t[..., 1]], -1), DIALS)
    H = 512 / .68; glass(X + .064, X + .152, .8110, .8910, .0062, lambda t: np.stack([.46 + .54 * t[..., 0], 1 - (36 + 252 * t[..., 1]) / H], -1), MAP)

    # ------------------------------------------------ centre console: whole on both sides, tan edges, metal gear plate
    p = c.v["p"].astype(float).mean(1) / 12000; side = (np.abs(p[:, 0]) > .060) & (np.abs(p[:, 0]) < .165) & (p[:, 2] > -.100) & (p[:, 2] < .62) & (p[:, 1] < .86) & ~live; take = side & (p[:, 0] < 0) & c.keep & (lo[c.k][:, 0] > -.30); print("   console side: ", int((side & (p[:, 0] > 0)).sum()), "torn out,", int(take.sum()), "in"); m = c.v[take].reshape(-1, 3)[:, ::-1].copy(); m["p"][..., 0] *= -1; m["n"][..., 0] *= -1; c.extra.append(m); c.keep &= ~(side & (p[:, 0] > 0))
    line = np.array([(-.095, .8330), (-.080, .8210), (-.040, .7815), (.000, .7535), (.040, .7170), (.080, .6850), (.120, .6575), (.160, .6285), (.200, .6005), (.240, .5725), (.280, .5445), (.320, .5165), (.360, .4905)])
    for s in (-1, 1): K.add(tube(np.c_[0 * line[:, 0] + s * .0745, line[:, 1] + .0012, line[:, 0]], .0046, 12), "tan"); K.add(turn(box(.0230, .0060, .0150, .002, 3), (s * .0745, .7090, .0550), .70), "chrome")
    paint(c, (c.k == 1992) | (c.k == 2075) & (c.m == HIDE) & (c.base.max(1) < 90), "chrome"); letters = (c.m == HIDE) & (c.base.min(1) > 160) & (np.abs(p[:, 0]) < .035) & (p[:, 2] > .070) & (p[:, 2] < .150) & (count[c.k] < 12); paint(c, letters, "dark"); print("   gate letters", int(letters.sum()))
    K.add(tube([(-.0420, .6800, .0960), (.0420, .6800, .0960)], .0032, 14), "chrome")
    x, z = np.meshgrid(np.linspace(-.086, .086, 15), np.linspace(-.275, -.112, 12)); h = K.hit(-np.abs(x).ravel(), z.ravel(), 1, 1)[:, 1].reshape(x.shape); h = np.where(h < .78, np.nan, h)
    for _ in range(12): pad = np.pad(h, 1, constant_values=np.nan); near = np.nanmean(np.stack([pad[1 + i:pad.shape[0] - 1 + i or None, 1 + j:pad.shape[1] - 1 + j or None] for i in (-1, 0, 1) for j in (-1, 0, 1)]), 0); h = np.where(np.isnan(h), near, h)
    K.add(surface(np.stack([x, h - .0025, z], -1), np.zeros(x.shape + (3,)) + [0, .94, .34]), "mesh")
    K.label([2021], (lo[2021] + hi[2021]) / 2, "FERRARI", EYE, bg="gloss")

    # ------------------------------------------------ passenger's strip display, name and tan lip
    def strip(d, u):
        for k, t in enumerate(("RACING", "AUDIO", "INFO", "DRIVE")): x = 300 + k * 150; d.rounded_rectangle([(x - 62) * u, 34 * u, (x + 62) * u, 150 * u], 12 * u, outline=(62, 66, 74), width=int(2 * u)); d.text((x * u, 116 * u), t, fill=INK, font=font(22 * u), anchor="mm"); d.ellipse([(x - 15) * u, 52 * u, (x + 15) * u, 82 * u], outline=RED if k == 0 else (170, 174, 182), width=int(4 * u))
        d.text((110 * u, 70 * u), "72°", fill=INK, font=font(48 * u), anchor="mm"); d.text((110 * u, 122 * u), "CLIMATE", fill=(150, 154, 160), font=font(18 * u), anchor="mm"); d.text((890 * u, 74 * u), "ROMA", fill=RED, font=font(34 * u), anchor="mm"); d.text((890 * u, 120 * u), "620 CV", fill=(150, 154, 160), font=font(20 * u), anchor="mm")
    K.add(turn(box(.2360, .0450, .0060, .002), (.3960, .8130, -.1650), 0), "gloss"); K.show((.2280, .0400), (.3960, .8130, -.1612), picture(1000, 175, COLOUR["gloss"], strip), GLOSS); K.label([2554], (lo[2554] + hi[2554]) / 2, "Roma", EYE, bg="hide", ink=(214, 216, 220), grow=1.2)
    x = np.linspace(.200, .640, 23); edge = K.hit(x, 0 * x + .8570, 2, 1); ok = ~np.isnan(edge[:, 2]) & (np.abs(edge[:, 2] + .158) < .03); K.add(tube(edge[ok] + [0, 0, .0016], .0034, 10), "tan"); K.sew(edge[ok] + [0, .0085, -.0035], (0, .6, .8))

    # ------------------------------------------------ dash top closed under its torn edges
    top = np.isin(c.k, (65, 875, 1070, 1071, 1078, 1173, 1232, 1428, 1487, 1546, 1547, 1566, 1569, 1573, 1575, 1595)) & (p[:, 1] > .865); whole = c.keep.copy(); c.keep &= top; x, z = np.meshgrid(np.linspace(-.655, -.10, 56), np.linspace(-.580, -.250, 34)); h = K.hit(x.ravel(), z.ravel(), 1, 1)[:, 1].reshape(x.shape); c.keep[:] = whole
    gap = np.isnan(h); print("   dash holes", int(gap.sum()), "of", h.size); known = h.copy(); h = np.where(gap, np.nanmean(h), h)
    for _ in range(3000): e = np.pad(h, 1, mode="edge"); h = np.where(gap, (e[:-2, 1:-1] + e[2:, 1:-1] + e[1:-1, :-2] + e[1:-1, 2:]) / 4, known)
    for _ in range(10): e = np.pad(h, 1, mode="edge"); h = (e[:-2, 1:-1] + e[2:, 1:-1] + e[1:-1, :-2] + e[1:-1, 2:]) / 4
    h = np.where(gap, h, np.minimum(h, known))
    gz, gx = np.gradient(h, z[:, 0], x[0]); n = np.stack([-gx, 0 * h + 1, -gz], -1); K.add(surface(np.stack([x, h - .0050, z], -1), n / np.linalg.norm(n, axis=-1, keepdims=True)), "hide")

    # ------------------------------------------------ leather behind the torn edges round the centre screen and under the gauges
    def wall(x0, x1, y0, y1, z0, z1):
        u, v = np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 5)); t = np.clip(u * 2, 0, 1); K.add(surface(np.stack([x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, z0 + (z1 - z0) * t * t * (3 - 2 * t)], -1), np.zeros(u.shape + (3,)) + [0, 0, 1.]), "hide")
    wall(.084, .270, .190, .795, -.125, -.197); wall(-.084, -.270, .190, .795, -.180, -.268); K.add(turn(box(.360, .008, .190, .003, 3), (-.3765, .7480, -.1750), .10), "hide")

    # ------------------------------------------------ seats, floor and what the gaps showed
    wide = np.maximum(np.abs(lo[:, 0]), np.abs(hi[:, 0])); near = np.minimum(np.abs(lo[:, 0]), np.abs(hi[:, 0])); one = lo[:, 0] * hi[:, 0] > 0; old = one & (near > .110) & (wide < .665) & (lo[:, 1] > .255) & (hi[:, 1] < 1.125) & (lo[:, 2] > -.075) & (hi[:, 2] < .870); out("old seats", old[c.k] & np.isin(c.m, (HIDE, CLOTH, PLASTIC)))
    for s in (-1, 1):
        K.seat(s * .375, dy=.070, dz=.125, word="", middle="suede", edge="hide", slim=1.02)
        K.add(turn(box(.390, .120, .360, .040, 6), (s * .330, .500, 1.010), -.06), "suede"); K.add(turn(box(.390, .420, .100, .040, 6), (s * .330, .730, 1.215), -.24), "suede")
        K.add(turn(box(.560, .010, 1.200, .003, 2), (s * .390, .186, .020)), "carpet", 200); K.add(turn(box(.400, .010, .440, .004, 3), (s * .385, .2060, -.230)), "carpet", 235); m = np.array([(-.2, -.22), (.2, -.22), (.2, .22), (-.2, .22), (-.2, -.22)]); K.add(tube(np.c_[m[:, 0] + s * .385, 0 * m[:, 0] + .2120, m[:, 1] - .230], .0036, 8), "tan")
    K.add(turn(box(.160, .340, .960, .02, 3), (0, .290, .300)), "dark", 140); K.add(turn(box(1.30, .420, .012, .003, 2), (0, .360, -.640)), "dark", 120)
    K.save(trim=True)


if __name__ == "__main__": main()

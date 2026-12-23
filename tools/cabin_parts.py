"""Hand-modelled cabin parts for tools/build-cockpit.py: shapes as triangle
soups (positions and smooth normals, n x 3 x 3), and the Wrangler's dashboard,
whose source model only has a few dozen blocks inside."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

LEATHER, PLASTIC, GLOSS, METAL, FABRIC = 90, 91, 92, 93, 94
DIALS, MAP, MIRROR = 20, 21, 24
FONT = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def surface(p, n, flip=False):
    """Grid of points and normals to triangles."""
    a, b, c, d = (np.s_[:-1, :-1], np.s_[1:, :-1], np.s_[1:, 1:], np.s_[:-1, 1:])
    f = lambda g: np.concatenate([np.stack([g[a], g[b], g[c]], 2).reshape(-1, 3, 3), np.stack([g[a], g[c], g[d]], 2).reshape(-1, 3, 3)])
    q, m = f(p), f(n)
    ok = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) > 1e-11
    return q[ok], m[ok]


def join(*parts): return tuple(np.concatenate(x) for x in zip(*parts))


def turn(mesh, at=(0, 0, 0), x=0, y=0, z=0):
    cx, sx, cy, sy, cz, sz = np.cos(x), np.sin(x), np.cos(y), np.sin(y), np.cos(z), np.sin(z)
    R = (np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
         @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]))
    return mesh[0] @ R.T + np.array(at), mesh[1] @ R.T


def box(w, h, d, r, k=5):
    """Box with rounded edges, centred."""
    half = np.array([w, h, d]) / 2; r = min(r, half.min() * .999); out = []
    for ax in range(3):
        u, v = [i for i in range(3) if i != ax]
        line = lambda H: np.unique(np.concatenate([-H + r - r * np.sin(np.linspace(0, np.pi / 2, k)), [0], H - r + r * np.sin(np.linspace(0, np.pi / 2, k))]))
        a, b = np.meshgrid(line(half[u]), line(half[v]), indexing="ij")
        for s in (-1, 1):
            q = np.zeros(a.shape + (3,)); q[..., u] = a; q[..., v] = b; q[..., ax] = s * half[ax]
            inner = np.clip(q, -(half - r), half - r); e = q - inner
            n = e / np.maximum(np.linalg.norm(e, axis=-1, keepdims=True), 1e-9)
            out.append(surface(inner + n * r, n))
    return join(*out)


def lathe(profile, seg=40, axis="z"):
    """Turn (radius, height) pairs about z. Repeat a point for a hard edge."""
    pr = np.array(profile, float); out = []; a = np.linspace(0, 2 * np.pi, seg + 1)
    for (r0, z0), (r1, z1) in zip(pr[:-1], pr[1:]):
        t = np.array([z1 - z0, r0 - r1]); l = np.hypot(*t)
        if l < 1e-9: continue
        t /= l
        p = np.stack([np.stack([r * np.cos(a), r * np.sin(a), np.full_like(a, z)], -1) for r, z in ((r0, z0), (r1, z1))])
        n = np.broadcast_to(np.stack([np.cos(a) * t[0], np.sin(a) * t[0], np.full_like(a, t[1])], -1), p.shape)
        out.append(surface(p, n))
    return join(*out)


def spline(pts, n=10, closed=False):
    p = np.array(pts, float); k = len(p); out = []
    for i in range(k if closed else k - 1):
        g = lambda j: p[j % k] if closed else p[min(max(j, 0), k - 1)]
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2); t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.concatenate(out + ([p[:1]] if closed else [p[-1:]]))


def tube(path, r, seg=14, flat=1.0, caps=True):
    """Round bar along a path; `r` may vary along it."""
    p = np.array(path, float); t = np.gradient(p, axis=0)
    if np.allclose(p[0], p[-1]): t[0] = t[-1] = p[1] - p[-2]
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    ref = np.array([0, 0, 1.]) if abs(t[0, 2]) < .9 else np.array([0, 1., 0]); u = []
    for k in range(len(p)):
        ref = ref - t[k] * (ref @ t[k]); ref /= np.linalg.norm(ref); u.append(ref)
    u = np.array(u); v = np.cross(t, u); a = np.linspace(0, 2 * np.pi, seg + 1)[None, :, None]
    n = u[:, None] * np.cos(a) + v[:, None] * np.sin(a)
    rr = np.broadcast_to(np.asarray(r, float), (len(p),))[:, None, None]
    out = [surface(p[:, None] + rr * (u[:, None] * np.cos(a) * flat + v[:, None] * np.sin(a)), n)]
    if caps and not np.allclose(p[0], p[-1]):
        for k, s in ((0, -1), (-1, 1)):
            for f0, f1 in ((1, .8), (.8, 0)):
                ring = lambda f, o: p[k] + rr[k] * f * n[k] + s * t[k] * rr[k] * o
                out.append(surface(np.stack([ring(f0, 0 if f0 == 1 else .25), ring(f1, .25)]), np.broadcast_to(s * t[k], (2, seg + 1, 3))))
    return join(*out)


def extrude(profile, x0, x1, steps=2):
    """Smooth (z, y) outline carried across x, with flat ends."""
    q = np.array(profile, float); t = np.gradient(q, axis=0); n = np.stack([-t[:, 1], t[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True)
    xs = np.linspace(x0, x1, steps)
    p = np.stack([np.stack([np.full(len(q), x), q[:, 1], q[:, 0]], -1) for x in xs]); m = np.zeros_like(p); m[..., 1] = n[:, 1]; m[..., 2] = n[:, 0]
    out = [surface(p, m)]; c = q.mean(0)
    for x, s in ((x0, -1), (x1, 1)):
        e = np.stack([np.stack([np.full(len(q), x), q[:, 1], q[:, 0]], -1), np.broadcast_to([x, c[1], c[0]], (len(q), 3))])
        out.append(surface(e, np.broadcast_to([s, 0., 0.], e.shape)))
    return join(*out)


def stitches(path, up, size=.0034, gap=.0072):
    """A row of short raised threads along a path."""
    p = np.array(path, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    at = np.arange(gap, s[-1], gap); up = np.array(up, float); tri, nrm = [], []
    c = np.stack([np.interp(at, s, p[:, k]) for k in range(3)], 1); e = np.stack([np.interp(at + 1e-3, s, p[:, k]) for k in range(3)], 1)
    for a, b in zip(c, e):
        t = b - a; t /= max(np.linalg.norm(t), 1e-9); n = up if up.ndim == 1 else up; w = np.cross(n, t); w /= max(np.linalg.norm(w), 1e-9)
        o = a + n * .0007; t = t * size / 2 * 1.35; w = w * .00075
        tri += [[o - t - w, o + t - w, o + t + w], [o - t - w, o + t + w, o - t + w]]; nrm += [[n] * 3] * 2
    return np.array(tri), np.array(nrm, float)


def plate(w, h, at=(0, 0, 0), **k):
    """Flat panel facing +z, with picture coordinates (v down)."""
    q = np.array([[[-w, -h, 0], [w, -h, 0], [w, h, 0]], [[-w, -h, 0], [w, h, 0], [-w, h, 0]]]) / 2
    uv = np.array([[[0, 1], [1, 1], [1, 0]], [[0, 1], [1, 0], [0, 0]]], float)
    m = turn((q, np.broadcast_to([0., 0, 1], q.shape)), at, **k)
    return m[0], m[1], uv


def sign(text, w, h, fg=(235, 235, 230), bg=(18, 19, 21), size=.62, draw=None):
    im = Image.new("RGB", (w, h), bg); d = ImageDraw.Draw(im)
    if text:
        for f in FONT:
            try: font = ImageFont.truetype(f, int(h * size)); break
            except OSError: font = None
        d.text((w / 2, h / 2), text, fill=fg, font=font, anchor="mm")
    if draw: draw(d, w, h)
    return np.asarray(im, float) / 255


def mirror(add, at, w=.235, h=.062, yaw=.3, pitch=.07, stem=.07):
    """Inside mirror: shell, live glass and stalk."""
    add(turn(box(w + .016, h + .014, .03, .012), at, pitch, yaw), (.055, .057, .06), PLASTIC)
    q, n, uv = plate(w, h, (0, 0, .0158)); uv = np.stack([uv[..., 0], 1 - uv[..., 1]], -1)
    q, n = turn((q, n), at, pitch, yaw); add.live(q, n, uv, MIRROR)
    a = np.array(at); add(tube([a + [0, .01, -.01], a + [0, stem * .6, -.035], a + [0, stem, -.06]], .009), (.05, .052, .055), PLASTIC)


def vent(add, at, r=.047, tilt=0., yaw=0.):
    """Round air vent with a bright ring, vanes and a centre tab."""
    put = lambda m, c, k: add(turn(m, at, tilt, yaw), c, k)
    put(lathe([(r * 1.16, -.012), (r * 1.16, .002), (r * 1.1, .008), (r * 1.03, .008), (r, .002), (r * .97, -.02)]), (.62, .63, .64), METAL)
    put(lathe([(r * .98, -.02), (r * .96, -.035), (0, -.035)]), (.02, .021, .023), PLASTIC)
    for k in range(-3, 4):
        y = k * r * .25; w = 2 * np.sqrt(max((r * .95) ** 2 - y * y, 1e-5))
        put(turn(box(w, .0024, .022, .001, 2), (0, y, -.012), -.35), (.075, .078, .083), PLASTIC)
    put(box(.004, r * 1.85, .012, .0015, 2), (.06, .062, .066), PLASTIC)
    put(turn(box(.017, .012, .014, .003, 3), (0, 0, .002)), (.11, .113, .118), GLOSS)


def wrangler(add):
    ink, soft, dark, silver, red = (.1, .102, .106), (.135, .136, .14), (.05, .052, .055), (.6, .61, .62), (.62, .07, .05)
    top = spline([(-.93, 1.385), (-.80, 1.425), (-.66, 1.448), (-.565, 1.452), (-.515, 1.438), (-.498, 1.405), (-.505, 1.33), (-.525, 1.22), (-.56, 1.12), (-.63, 1.05), (-.78, 1.0)], 7)
    add(extrude(top, -.80, .80, 24), soft, LEATHER)
    for dz, y in ((-.556, 1.4531), (-.566, 1.4533)):
        add(stitches([(-.79, y, dz), (-.63, y, dz)], (0, 1, .05)), red, PLASTIC); add(stitches([(-.17, y, dz), (.79, y, dz)], (0, 1, .05)), red, PLASTIC)

    # Gauge pod
    c = np.array([-.404, 1.448, -.575]); arch = np.linspace(0, np.pi, 33)
    ring = lambda w, h, z, drop=0: np.stack([c[0] + w * np.cos(arch), c[1] - .05 + h * np.sin(arch) ** .62 + drop, np.full(33, c[2] + z)], 1)
    rows = [ring(.198, .112, -.14, -.01), ring(.203, .126, -.02), ring(.204, .131, .062), ring(.199, .131, .078), ring(.19, .124, .08), ring(.184, .118, .062), ring(.18, .113, -.03)]
    P = np.stack(rows); N = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    add(surface(P, N), ink, LEATHER)
    add(stitches(ring(.2025, .1325, .05), (0, .9, .43)), red, PLASTIC)
    add(turn(box(.375, .15, .02, .008), c + [0, -.012, -.045], -.16), dark, PLASTIC)
    add(turn(box(.4, .052, .12, .02), c + [0, -.083, .005], .1), ink, LEATHER)
    q, n, uv = plate(.335, .134, c + [0, -.004, -.032], x=-.16); add.live(q, n, np.stack([uv[..., 0], 1 - uv[..., 1]], -1), DIALS)

    # Centre stack
    sx, tilt = .0, -.13
    at = lambda x, y, z=0.: np.array([sx + x, 1.262 + y * np.cos(tilt) - z * np.sin(tilt), -.49 + y * np.sin(tilt) + z * np.cos(tilt)])
    add(turn(box(.292, .40, .11, .022), at(0, .0, -.045), tilt), ink, PLASTIC)
    add(turn(box(.262, .372, .02, .012), at(0, .0, .004), tilt), dark, GLOSS)
    for x in (-.068, .068): vent(add, at(x, .13, .018), .043, tilt)
    add(turn(box(.05, .018, .012, .004), at(0, .172, .014), tilt), red, GLOSS)
    q = plate(.03, .012, at(0, .172, .0205), x=tilt); add.photo(q, sign("\u25b2", 60, 24, (255, 255, 255), (150, 22, 14)), GLOSS)
    add(turn(box(.232, .142, .012, .006), at(0, .005, .013), tilt), (.035, .036, .038), GLOSS)
    q, n, uv = plate(.168, .112, at(0, .008, .0196), x=tilt); add.live(q, n, np.stack([uv[..., 0], 1 - uv[..., 1]], -1), MAP)
    for k, (a, b) in enumerate((("RADIO", "PHONE"), ("MEDIA", "MORE"), ("NAV", "APPS"))):
        for x, t in ((-.1005, a), (.1005, b)): add.photo(plate(.026, .024, at(x, .045 - k * .036, .0198), x=tilt), sign(t, 104, 96, size=.2, bg=(26, 27, 30)), GLOSS)
    knob = lathe([(.0235, 0), (.0235, .004), (.0205, .006), (.0195, .024), (.0175, .027), (.0, .027)], 36)
    grip = [turn(box(.0022, .004, .019, .0008, 2), (.0203 * np.cos(a), .0203 * np.sin(a), .014), z=a) for a in np.linspace(0, 2 * np.pi, 22, endpoint=False)]
    for x, t in ((-.08, "FAN"), (0, "TEMP"), (.08, "MODE")):
        add(turn(lathe([(.031, -.002), (.031, .003), (.028, .005), (.0235, .005)], 36), at(x, -.112, .012), tilt), silver, METAL)
        add(turn(knob, at(x, -.112, .013), tilt), (.085, .087, .092), PLASTIC); add(turn(join(*grip), at(x, -.112, .013), tilt), (.12, .122, .127), PLASTIC)
        add(turn(box(.0028, .013, .002, .0007, 2), at(x, -.102, .0405), tilt), (.9, .9, .88), PLASTIC)
        add.photo(plate(.04, .011, at(x, -.151, .0146), x=tilt), sign(t, 160, 44, size=.6, bg=(13, 13, 14)), GLOSS)
    for k, t in enumerate(("ESC", "TOW", "SWAY", "AXLE", "AUX")):
        x = -.096 + k * .048; add(turn(box(.043, .019, .012, .003, 3), at(x, -.172, .014), tilt), (.1, .102, .107), PLASTIC)
        add.photo(plate(.034, .011, at(x, -.172, .0204), x=tilt), sign(t, 136, 44, size=.62, bg=(27, 28, 30)), PLASTIC)

    # Outer vents, passenger panel and grab handle
    vent(add, (-.672, 1.372, -.492), .046, -.05, .12); vent(add, (.672, 1.372, -.492), .046, -.05, -.12)
    add(turn(box(.40, .112, .02, .012), (.385, 1.352, -.5), -.06), dark, GLOSS)
    bar = spline([(.215, 1.352, -.49), (.222, 1.352, -.452), (.255, 1.352, -.437), (.385, 1.352, -.434), (.515, 1.352, -.437), (.548, 1.352, -.452), (.555, 1.352, -.49)], 8)
    add(tube(bar, .0145, 18), ink, LEATHER)
    for s in (-1, 1): add(stitches(bar[8:-8] + [0, .0146 * s * .5, .0128], (0, .5 * s, .86)), red, PLASTIC)
    for x in (.215, .555): add(turn(lathe([(.021, 0), (.021, .006), (.018, .009), (.0, .009)]), (x, 1.352, -.49)), silver, METAL)
    add.photo(plate(.1, .026, (.385, 1.387, -.4884), x=-.06), sign("RUBICON", 400, 104, (200, 34, 24), (13, 13, 14), .6), GLOSS)
    add(turn(box(.44, .16, .05, .02), (.385, 1.2, -.515), -.19), soft, LEATHER)
    add(turn(box(.075, .018, .014, .005), (.385, 1.262, -.48), -.19), silver, METAL)
    # under the column
    add(turn(box(.46, .19, .06, .025), (-.42, 1.19, -.53), -.17), soft, LEATHER)
    for k, t in enumerate(("\u2600", "\u2195")): add.photo(plate(.036, .03, (-.64 + k * .045, 1.262, -.486), x=-.17), sign(t, 72, 60, bg=(24, 25, 27)), GLOSS)

    # Tunnel: shifter, transfer case lever, parking brake
    add(turn(box(.2, .06, .62, .02), (0, .94, -.12)), ink, PLASTIC)
    add(turn(box(.145, .012, .3, .005), (0, .972, -.2)), (.2, .203, .208), METAL)
    boot = lambda x, z, r, h: lathe([(r * 1.15, 0), (r, .012), (r * .72, h * .45), (r * .38, h), (0, h)], 28)
    for x, z, h, w, txt in ((.02, -.2, .2, .052, "P R N D"), (-.052, -.23, .15, .04, "4H 4L")):
        add(turn(boot(0, 0, .042, .07), (x, .975, z), -np.pi / 2), dark, LEATHER)
        add(tube([(x, .98, z), (x, .98 + h * .6, z + .01), (x, .98 + h, z + .016)], .0075), silver, METAL)
        add(turn(box(w, .07, .046, .017), (x, 1.0 + h, z + .018), .12), ink, LEATHER)
        add.photo(plate(w * .7, .014, (x, 1.037 + h, z + .02), x=-np.pi / 2 + .12), sign(txt, 160, 48, size=.6, bg=(24, 25, 27)), GLOSS)
    for z in (.02, .12): add(turn(lathe([(.044, 0), (.044, .004), (.039, .005), (.037, -.03), (0, -.03)]), (.0, .975, z), -np.pi / 2), (.07, .072, .076), GLOSS)

    # Doors: padded top, armrest, pull, speaker
    for s in (-1, 1):
        x = s * .735
        add(turn(box(.05, .075, .62, .02), (x, 1.40, -.12)), soft, LEATHER)
        add(stitches([(s * .712, 1.436, -.42), (s * .712, 1.436, .18)], (-s * .5, .86, 0)), red, PLASTIC)
        add(turn(box(.075, .05, .36, .02), (s * .705, 1.19, -.02)), ink, LEATHER)
        add(stitches([(s * .672, 1.21, -.18), (s * .672, 1.21, .14)], (-s * .6, .8, 0)), red, PLASTIC)
        add(tube(spline([(s * .722, 1.29, -.34), (s * .70, 1.30, -.335), (s * .694, 1.30, -.27), (s * .70, 1.30, -.205), (s * .722, 1.29, -.2)], 6), .009), silver, METAL)
        add(turn(lathe([(.074, 0), (.074, .006), (.066, .01), (.064, .004), (0, .009)], 40), (s * .742, 1.06, -.33), y=-s * np.pi / 2), dark, PLASTIC)
        # A-pillar grab handle
        add(tube(spline([(s * .70, 1.50, -.63), (s * .675, 1.515, -.6), (s * .665, 1.60, -.565), (s * .668, 1.685, -.53), (s * .69, 1.71, -.53)], 7), .0125, 16), ink, LEATHER)
    mirror(add, (.03, 1.775, -.44), stem=.09)

    # Steering wheel, in its own plane about the pivot
    R, r = .186, .0155; a = np.linspace(0, 2 * np.pi, 97); w = dict(wheel=True)
    grips = r * (1 + .13 * np.exp(-((np.abs(np.sin(a + .0)) - .35) / .18) ** 2))
    add(tube(np.stack([R * np.cos(a), R * np.sin(a), 0 * a], 1), grips, 20, caps=False), ink, LEATHER, **w)
    for lo, hi in ((.35, 2.79), (3.6, 5.82)):
        b = np.linspace(lo, hi, 60); path = np.stack([(R - r - .0006) * np.cos(b), (R - r - .0006) * np.sin(b), 0 * b + .004], 1)
        for p0, p1 in zip(path[:-1], path[1:]): add(stitches([p0, p1], tuple(-p0 / np.linalg.norm(p0) * .95 + np.array([0, 0, .3])), gap=.0046), red, PLASTIC, **w)
    for ang in (0.04, np.pi - .04):
        d = np.array([np.cos(ang), np.sin(ang), 0]); m = d * .118 + [0, 0, -.002]
        add(turn(box(.132, .05, .016, .007), m, z=ang), ink, PLASTIC, **w); add(turn(box(.07, .041, .006, .003), d * .112 + [0, 0, .0075], z=ang), silver, METAL, **w)
        s = np.sign(d[0]); labels = ("VOL+", "VOL-", "\u25c4\u25ba", "OK") if s < 0 else ("RES", "SET", "CAN", "\u25c8")
        for k, t in enumerate(labels): add.photo(plate(.025, .0155, d * .112 + [(-.0145 if k % 2 else .0145), (.0095 if k < 2 else -.0095), .0112]), sign(t, 100, 62, size=.36, bg=(22, 23, 25)), PLASTIC, **w)
    for x in (-.034, .034):
        add(tube(spline([(x * .9, -.05, -.002), (x * 1.15, -.115, -.004), (x * 1.5, -.178, 0)], 8), [.0125] * 17, 14, flat=.55), silver, METAL, **w)
    add(turn(lathe([(.001, .03), (.05, .0285), (.066, .023), (.072, .012), (.072, -.02), (.0, -.03)], 56), (0, -.004, 0)), soft, LEATHER, **w)
    b = np.linspace(0, 2 * np.pi, 90); add(stitches(np.stack([.0635 * np.cos(b), .0635 * np.sin(b) - .004, 0 * b + .0243], 1), (0, 0, 1.)), red, PLASTIC, **w)
    add.photo(plate(.062, .024, (0, -.004, .0302)), sign("Jeep", 248, 96, (205, 207, 210), (34, 35, 36), .82), LEATHER, **w)
    # column and stalks
    cR = np.array([-.404, 1.415, -.365]); ax = np.array([0, np.sin(.39), np.cos(.39)])
    add(turn(lathe([(.045, -.02), (.052, -.03), (.055, -.15), (.05, -.22)], 32), cR, -.39), dark, PLASTIC)
    for s in (-1, 1):
        root = cR - ax * .07; tip = root + np.array([s * .15, .035, .02])
        add(tube([root, root + (tip - root) * .6, tip], [.007, .008, .0115]), dark, GLOSS)


def defender(add):
    mirror(add, (.02, 1.615, -.735), yaw=.3, stem=.085)


def db5(add, aspect=2.4):
    """Live speedometer and rev counter in the two big chrome bezels. The
    game draws both on one sheet, so each face is a disc cut from it."""
    W = 384 * aspect; r = min(158, W * .2); at = max(r + 34, W / 2 - 390)
    a = np.linspace(0, 2 * np.pi, 49); n = np.array([0, -.055, 1.]) / np.hypot(1, .055)
    for cx, u in ((.2473, at / W), (.425, 1 - at / W)):
        ring = np.stack([np.cos(a), np.sin(a), np.zeros(49)], 1)
        p = np.array([cx, .8772, -.4862]) + .0455 * ring + np.outer(.0455 * ring[:, 1] * .055, [0, 0, 1])
        c = np.broadcast_to([cx, .8772, -.4862], (48, 3))
        uv = np.stack([u + np.cos(a) * r * 1.03 / W, 1 - 196 / 384 + np.sin(a) * r * 1.03 / 384], 1)
        q = np.stack([c, p[:-1], p[1:]], 1)
        add.live(q, np.broadcast_to(n, q.shape), np.stack([np.broadcast_to([u, 1 - 196 / 384], (48, 2)), uv[:-1], uv[1:]], 1), DIALS)


def jesko(add):
    """The rear-view mirror that the source leaves out."""
    mirror(add, (-.0, .985, -.40), w=.2, h=.05, yaw=.3, pitch=.1, stem=.05)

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


def mirror(add, at, w=.235, h=.062, yaw=-.3, pitch=.07, stem=.07):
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
    mirror(add, (.02, 1.615, -.735), stem=.085)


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


def disc(at, rx, ry, tilt=0., n=48):
    """Oval face towards +z, with picture coordinates (v down)."""
    a = np.linspace(0, 2 * np.pi, n + 1); e = np.stack([np.cos(a), np.sin(a)], 1); m = np.array([0, np.sin(tilt), np.cos(tilt)])
    p = np.array(at) + np.stack([e[:, 0] * rx, e[:, 1] * ry * np.cos(tilt), -e[:, 1] * ry * np.sin(tilt)], 1); w = .5 + e * [.5, -.5]
    q = np.stack([np.broadcast_to(np.array(at, float), (n, 3)), p[:-1], p[1:]], 1)
    return q, np.broadcast_to(m, q.shape), np.stack([np.full((n, 2), .5), w[:-1], w[1:]], 1)


def gauges(*faces, mirror_at=None, aspect=2.4):
    """Live speedometer (or rev counter) over the dials a car already has: each
    face is (which, centre, radii, tilt), cut from the sheet the game draws. "arc" is the
    single large dial of the cars whose sheet has one in the middle."""
    def draw(add):
        W = 384 * aspect; r = min(158, W * .2); at = max(r + 34, W / 2 - 390)
        for which, centre, (rx, ry), tilt in faces:
            u, v0, r0 = (W / 2, 206, 180) if which == "arc" else (at if which == "left" else W - at, 196, r)
            q, n, uv = disc(centre, rx, ry, tilt)
            uv = np.stack([u + (uv[..., 0] - .5) * 2 * r0 * 1.03, v0 + (uv[..., 1] - .5) * 2 * r0 * 1.03], -1) / [W, 384]
            add.live(q, n, np.clip(np.stack([uv[..., 0], 1 - uv[..., 1]], -1), .002, .998), DIALS)
        if mirror_at: mirror(add, **mirror_at)
    return draw


def eldorado(add, aspect=2.4):
    """What the 1968 Eldorado's source leaves out: instruments, floor, pedals,
    inside mirror, roof lining and door furniture."""
    chrome, wine, carpet, black = (.74, .75, .76), (.40, .085, .07), (.21, .045, .042), (.03, .031, .033)
    W = 384 * aspect; r = min(158, W * .2); at = max(r + 34, W / 2 - 390)
    for cx, u in ((-.5595, at), (-.3385, W - at)):  # live speedometer and rev counter
        q, n, uv = disc((cx, .8645, -.5488), .0605, .0425, .12)
        uv = np.stack([u + (uv[..., 0] - .5) * 2 * r * 1.03 * .0605 / .0425, 196 + (uv[..., 1] - .5) * 2 * r * 1.03], -1) / [W, 384]
        add.live(q, n, np.clip(np.stack([uv[..., 0], 1 - uv[..., 1]], -1), .002, .998), DIALS)
    def small(name, lo, hi, a0):
        def draw(d, w, h):
            f = ImageFont.truetype(next(x for x in FONT if __import__("os").path.exists(x)), 34)
            for k in range(9):
                a = np.radians(210 + k * 15); c, s_ = np.cos(a), np.sin(a); r0 = .36 if k % 4 else .31
                d.line([(w * (.5 + r0 * c), h * (.72 + r0 * 1.3 * s_)), (w * (.5 + .41 * c), h * (.72 + .41 * 1.3 * s_))], fill=(236, 232, 220), width=7 if k % 4 == 0 else 3)
            a = np.radians(a0); d.line([(w * .5, h * .72), (w * (.5 + .36 * np.cos(a)), h * (.72 + .36 * 1.3 * np.sin(a)))], fill=(226, 84, 34), width=8)
            d.ellipse([w * .46, h * .66, w * .54, h * .78], fill=(180, 182, 184))
            for t, x, y in ((lo, .13, .72), (hi, .87, .72), (name, .5, .9)): d.text((w * x, h * y), t, fill=(236, 232, 220), font=f, anchor="mm")
        return sign("", 360, 252, bg=(12, 12, 13), draw=draw)
    for x, t in ((-.6635, ("FUEL", "E", "F", 308)), (-.449, ("TEMP", "C", "H", 262)), (-.235, ("AMP", "D", "C", 274))):
        add.photo(disc((x, .9235, -.5948), .0345, .0242), small(*t), GLOSS)
        a = np.linspace(0, 2 * np.pi, 49); add(tube(np.stack([x + .0352 * np.cos(a), .9235 + .0249 * np.sin(a), np.full(49, -.5945)], 1), .0022, 8), chrome, METAL)
    for x in (-.5595, -.3385):
        a = np.linspace(0, 2 * np.pi, 65); add(tube(np.stack([x + .0625 * np.cos(a), .8645 + .0445 * np.sin(a), -.5455 - .0445 * np.sin(a) * .12], 1), .0028, 8), chrome, METAL)
    # Floor: carpet with a tunnel and ribbed mats
    add(turn(box(1.72, .03, 2.3, .004), (0, .305, .38)), carpet, FABRIC)
    t = np.linspace(0, np.pi, 13); add(extrude_z(np.stack([.19 * np.cos(t), .32 + .085 * np.sin(t) ** .8], 1), -.74, .62), carpet, FABRIC)
    for x in (-.45, .45):
        add(turn(box(.44, .012, .5, .005), (x, .325, -.42)), (.10, .028, .027), PLASTIC)
        for k in range(9): add(turn(box(.38, .006, .012, .003, 3), (x, .333, -.6 + k * .045)), (.15, .04, .038), PLASTIC)
    # Pedals
    for x, w, h, y, z in ((-.47, .15, .07, .46, -.63), (-.25, .06, .2, .43, -.66)):
        add(turn(box(w + .01, h + .01, .012, .005), (x, y, z), -.6), chrome, METAL)
        add(turn(box(w, h, .016, .005), (x, y + .002, z + .003), -.6), black, PLASTIC)
        for k in range(-2, 3): add(turn(box(w * .86, .005, .004, .002, 3), (x, y + .006 + k * h * .15, z + .012 - k * h * .1), -.6), (.08, .08, .085), PLASTIC)
    add(tube([(-.47, .47, -.645), (-.47, .62, -.72)], .011), black, PLASTIC)
    # Inside mirror in a chrome shell, hung from the header rail
    o = np.array([0, 1.225, -.27]); add(turn(box(.25, .066, .026, .012), o, .07, -.3), chrome, METAL)
    q, n, uv = plate(.232, .05, (0, 0, .0138)); q, n = turn((q, n), o, .07, -.3); add.live(q, n, np.stack([uv[..., 0], 1 - uv[..., 1]], -1), MIRROR)
    add(tube([o + [0, .01, -.008], o + [0, .045, -.012], o + [0, .09, .0]], .007), chrome, METAL)
    # Sun visors
    for x in (-.40, .40): add(turn(box(.44, .13, .014, .006), (x, 1.338, -.13), -1.5), (.80, .76, .68), FABRIC)
    # Door furniture: bright strip, armrest, winder and handle
    for s in (-1, 1):
        for y, h in ((.80, .012), (.585, .02)): add(turn(box(.012, h, 1.08, .004, 3), (s * .684, y, .02)), chrome, METAL)
        add(turn(box(.075, .055, .5, .022), (s * .655, .69, .1)), wine, LEATHER)
        add(turn(box(.079, .012, .46, .005), (s * .655, .665, .1)), chrome, METAL)
        add(tube([(s * .69, .74, -.33), (s * .652, .74, -.33), (s * .645, .735, -.23)], .008), chrome, METAL)
        add(turn(lathe([(0, 0), (.018, 0), (.018, .02), (.013, .026), (0, .026)], 24), (s * .645, .735, -.23), 0, -s * np.pi / 2), black, GLOSS)
        add(tube([(s * .688, .755, -.06), (s * .66, .755, -.06), (s * .66, .755, .07), (s * .688, .755, .07)], .007), chrome, METAL)


def extrude_z(outline, z0, z1):
    """Smooth (x, y) outline carried along z."""
    q = np.array(outline, float); t = np.gradient(q, axis=0); n = np.stack([t[:, 1], -t[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True)
    p = np.stack([np.concatenate([q, np.full((len(q), 1), z)], 1) for z in np.linspace(z0, z1, 6)])
    return surface(p, np.broadcast_to(np.concatenate([n, np.zeros((len(q), 1))], 1), p.shape))


def jesko(add):
    """What the source leaves blank: the rear-view mirror, vent vanes, the dash
    clock, the wheel's badge, touch pads and stitching, seams and the console."""
    ink, dark, silver, tan, thread = (.05, .052, .055), (.02, .021, .023), (.62, .63, .65), (.42, .27, .12), (.78, .52, .25)
    mirror(add, (-.0, .985, -.40), w=.2, h=.05, yaw=-.3, pitch=.1, stem=.05)
    tris = lambda wheel: np.concatenate([q[tw == wheel] for _, q, _, _, _, tw in add.pending if (tw == wheel).any()])
    cabin, helm = tris(False), (tris(True) - add.c0) @ add.R

    def cast(z, o, d):
        """First hit of a ray: the point and the normal facing back along it."""
        o, d = np.array(o, float), np.array(d, float); d /= np.linalg.norm(d)
        a, b = z[:, 1] - z[:, 0], z[:, 2] - z[:, 0]; h = np.cross(d, b); k = (a * h).sum(1); k = np.where(np.abs(k) < 1e-13, np.nan, k)
        s = o - z[:, 0]; u = (s * h).sum(1) / k; c = np.cross(s, a); v = (c @ d) / k; t = (b * c).sum(1) / k
        ok = np.where((u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4))[0]
        if not len(ok): return None
        i = ok[t[ok].argmin()]; n = np.cross(a[i], b[i]); n /= np.linalg.norm(n)
        return o + d * t[i], n * -np.sign(n @ d)

    def seam(z, starts, d, colour=thread, **kw):
        """Thread laid on whatever the rays meet; it breaks where the surface steps."""
        last = None
        for o in starts:
            hit = cast(z, o, d)
            if hit and last and np.linalg.norm(hit[0] - last[0]) < 2.2 * np.linalg.norm(np.array(o) - was):
                n = hit[1] + last[1]; add(stitches([last[0], hit[0]], n / np.linalg.norm(n), gap=.0065), colour, PLASTIC, **kw)
            last, was = hit, np.array(o, float)

    # Dash: a double seam along its brow, vanes in the vents, the clock on top
    for z in (-.712, -.718): seam(cabin, [(x, .9, z) for x in np.arange(-.64, .641, .02)], (0, -1, 0))
    for x in (-.079, .072):
        for k in range(5): add(turn(box(.092, .0026, .016, .001, 2), (x, .669 + k * .0085, -.6835), -.3), (.12, .122, .128), PLASTIC)
        add(turn(box(.004, .04, .01, .0015, 2), (x, .686, -.679), -.3), silver, METAL)
    for s, y in ((-1, .07), (1, -.07)):
        at = np.array([s * .612, .677, -.7125]); put = lambda m, c, k: add(turn(m, at, -.36, y), c, k)
        put(box(.092, .046, .012, .005), dark, PLASTIC)
        for k in range(-2, 3): put(turn(box(.086, .0026, .012, .001, 2), (0, k * .0088, .005), -.35), (.12, .122, .128), PLASTIC)
        put(turn(box(.012, .012, .008, .002, 3), (0, 0, .011)), silver, METAL)
    def clock(d, w, h):
        for k in range(60):
            a = np.pi * 2 * k / 60; r0 = .37 if k % 5 else .32; f = (235, 235, 230) if k % 5 == 0 else (120, 122, 126)
            d.line([(w * (.5 + r0 * np.sin(a)), h * (.5 - r0 * np.cos(a))), (w * (.5 + .42 * np.sin(a)), h * (.5 - .42 * np.cos(a)))], fill=f, width=3 if k % 5 == 0 else 1)
        for a, r, f, t in ((5.28, .2, (240, 240, 236), 7), (1.05, .3, (240, 240, 236), 5), (3.4, .33, (226, 96, 30), 2)):
            d.line([(w / 2, h / 2), (w * (.5 + r * np.sin(a)), h * (.5 - r * np.cos(a)))], fill=f, width=t)
        d.ellipse([w * .47, h * .47, w * .53, h * .53], fill=(226, 96, 30))
    add(turn(lathe([(.0245, -.004), (.0245, .002), (.0225, .003), (.0215, 0), (0, 0)], 48), (-.004, .7725, -.7325)), silver, METAL)
    add(turn(lathe([(.0212, .0006), (0, .0006)], 48), (-.004, .7725, -.7325)), dark, GLOSS)
    add.photo(plate(.0292, .0292, (-.004, .7725, -.7314)), sign("", 256, 256, bg=(9, 9, 10), draw=clock), GLOSS)

    # Doors: seams on the pads and a speaker behind a metal ring
    for s in (-1, 1):
        for y in (.655, .56): seam(cabin, [(s * .5, y, z) for z in np.arange(-.36, .16, .02)], (s, 0, 0))
        hit = cast(cabin, (s * .5, .46, -.52), (s, 0, 0))
        if hit:
            p, n = hit; put = lambda m, c, k: add(turn(m, p + n * .002, 0, s * -np.pi / 2), c, k)
            put(lathe([(.062, 0), (.062, .005), (.055, .008), (.053, .003), (0, .006)], 48), silver, METAL)
            put(lathe([(.0525, .0036), (0, .0076)], 40), dark, FABRIC)
    # Roof lining: two seams running back from the screen
    for x in (-.2, .2):
        for e in (0, .006): seam(cabin, [(x + e, .9, z) for z in np.arange(-.34, .3, .025)], (0, 1, 0), (.34, .33, .32))

    # Console: selector pad, start button and the switches under the screen
    top = lambda x, z: (cast(cabin, (x, .5, z), (0, -1, 0)) or [np.array([x, .3, z])])[0]
    c = top(0, -.44); add(turn(box(.108, .012, .2, .005), c + [0, .003, 0]), silver, METAL); add(turn(box(.1, .012, .192, .004), c + [0, .0045, 0]), dark, GLOSS)
    for k, t in enumerate("RND"): add.photo(plate(.024, .024, c + [-.03 + k * .03, .0112, .055], x=-np.pi / 2), sign(t, 96, 96, bg=(24, 25, 27)), GLOSS)
    add(turn(lathe([(.024, 0), (.024, .007), (.0215, .009), (.0205, .006), (0, .006)], 48), c + [0, .0105, -.03], -np.pi / 2), silver, METAL)
    add(turn(lathe([(.02, .0066), (.0, .0075)], 40), c + [0, .0105, -.03], -np.pi / 2), (.5, .05, .03), GLOSS)
    add.photo(plate(.026, .013, c + [0, .0186, -.03], x=-np.pi / 2), sign("START", 128, 64, bg=(128, 14, 9), size=.4), GLOSS)

    # Steering wheel: thread round the rim, badge, and the two touch pads on the spokes
    w = dict(wheel=True)
    a = np.linspace(0, 2 * np.pi, 121)
    for lo, hi in ((.42, 2.72), (3.62, 4.42), (5.0, 5.82)):
        last = None
        for b in np.arange(lo, hi, .05):
            d = np.array([np.cos(b), np.sin(b), 0]); hit = cast(helm, d * .148 + [0, 0, .004], d)
            if hit and np.linalg.norm(hit[0][:2]) < .186:
                n = hit[1]
                if last is not None: add(stitches([last, hit[0]], n, gap=.0056), thread, PLASTIC, **w)
                last = hit[0]
            else: last = None
    z = (cast(helm, (.002, .001, .2), (0, 0, -1)) or [[0, 0, .02]])[0][2]
    def badge(d, W, H):
        d.polygon([(W * .2, H * .1), (W * .8, H * .1), (W * .8, H * .52), (W * .5, H * .93), (W * .2, H * .52)], fill=(212, 168, 74))
        q = [(W * .25, H * .15), (W * .75, H * .15), (W * .75, H * .5), (W * .5, H * .85), (W * .25, H * .5)]; d.polygon(q, fill=(188, 38, 22))
        for k in range(4):
            x = W * (.31 + k * .125)
            if k % 2 == 0: d.polygon([(x - W * .06, H * .32), (x, H * .17), (x + W * .065, H * .32), (x, H * .47)], fill=(236, 184, 52))
        d.polygon([(W * .435, H * .6), (W * .5, H * .45), (W * .565, H * .6), (W * .5, H * .76)], fill=(236, 184, 52))
    add(turn(lathe([(.031, -.004), (.031, .002), (.029, .0035), (.0275, .001), (0, .001)], 56), (0, 0, z + .001)), silver, METAL, **w)
    add(turn(lathe([(.027, .0016), (0, .0016)], 48), (0, 0, z + .001)), dark, GLOSS, **w)
    add.photo(plate(.037, .037, (0, 0, z + .0032)), sign("", 256, 256, bg=(9, 9, 10), draw=badge), GLOSS, **w)
    for s, rows in ((-1, ("TEL", "VOL", "MODE")), (1, ("ABS", "ESP", "LAUNCH"))):
        hit = cast(helm, (s * .108, .012, .2), (0, 0, -1))
        if not hit: continue
        p, n = hit; tilt = dict(x=-np.arctan2(n[1], n[2]), y=np.arctan2(n[0], n[2]))
        def pad(d, W, H, rows=rows):
            from PIL import ImageFont as F
            f = next((F.truetype(x, int(H * .23)) for x in FONT if __import__("os").path.exists(x)), None)
            for k, t in enumerate(rows):
                y = H * (.2 + k * .3); d.text((W * .1, y), t, fill=(232, 233, 235), font=f, anchor="lm"); d.rounded_rectangle([W * .68, y - H * .07, W * .92, y + H * .07], H * .07, fill=(226, 120, 36) if k == 0 else (70, 74, 82))
        add(turn(box(.05, .032, .006, .003), p + n * .001, **tilt), silver, METAL, **w)
        add.photo(plate(.046, .028, p + n * .0045, **tilt), sign("", 256, 156, bg=(10, 12, 15), draw=pad), GLOSS, **w)


def x2(put):
    """The McLaren X2's single seat: the source has the tub and the wheel. The
    screen, switch panels, belts, pedals and mirrors are added here."""
    # Laid out at four fifths of full size, then grown to fit the car
    class Grown:
        def __call__(self, mesh, *a, **k): put((mesh[0] * 1.25, *mesh[1:]), *a, **k)
        def photo(self, panel, *a, **k): put.photo((panel[0] * 1.25, *panel[1:]), *a, **k)
        def live(self, q, *a): put.live(q * 1.25, *a)
    add = Grown()
    ink, dark, silver, orange = (.06, .062, .066), (.022, .023, .025), (.6, .61, .62), (.86, .33, .05)
    for s in (-1, 1):
        # Switch panel ahead of the elbow
        at = np.array([s * .158, .512, -.40]); yaw = -s * 1.2
        add(turn(box(.12, .062, .012, .004), at, -.45, yaw), ink, GLOSS)
        for k, t in enumerate(("BOOST", "MAP", "DIFF") if s < 0 else ("IGN", "START", "PIT")):
            o = turn((np.array([[[-.038 + k * .038, .006, .006]] * 3]), np.zeros((1, 3, 3))), at, -.45, yaw)[0][0, 0]
            add(turn(lathe([(.0095, 0), (.0095, .006), (.008, .008), (0, .008)], 24), o, -.45, yaw), orange if t in ("START", "BOOST") else silver, METAL)
            o = turn((np.array([[[-.038 + k * .038, -.02, .0068]] * 3]), np.zeros((1, 3, 3))), at, -.45, yaw)[0][0, 0]
            add.photo(plate(.03, .010, o, x=-.45, y=yaw), sign(t, 150, 50, size=.62, bg=(13, 13, 14)), GLOSS)
        # Mirror pods on the cockpit rim
        o = np.array([s * .262, .572, -.66]); yaw = -s * .42
        add(turn(box(.098, .046, .03, .012), o, .02, yaw), (.8, .81, .82), GLOSS)
        q, n, uv = plate(.086, .036, (0, 0, .0158)); q, n = turn((q, n), o, .02, yaw)
        add.live(q, n, np.stack([uv[..., 0], 1 - uv[..., 1]], -1), 25)
        add(tube([o + [-s * .02, -.018, 0], o + [-s * .035, -.05, .01]], .006), dark, PLASTIC)
        # Shoulder and lap belts
        add(turn(box(.045, .006, .3, .002), (s * .062, .372, -.18), -.5, s * .1), orange, FABRIC)
        add(turn(box(.026, .012, .02, .003), (s * .05, .33, -.27), -.5), silver, METAL)
        add(turn(box(.05, .075, .008, .003), (s * .055, .235, -.93), -.35), silver, METAL)
        for k in range(-2, 3): add(turn(box(.044, .004, .004, .001, 2), (s * .055, .235 + k * .013, -.924 + k * .0045), -.35), dark, PLASTIC)
    # Race display in a hooded pod over the wheel
    o = np.array([0, .592, -.60])
    add(turn(box(.176, .062, .022, .008), o, -.12), ink, PLASTIC); add(turn(box(.186, .007, .05, .003), o + [0, .033, .012], -.05), dark, LEATHER)
    q, n, uv = plate(.162, .05, (0, -.002, .0117)); q, n = turn((q, n), o, -.12); add.live(q, n, np.stack([uv[..., 0], 1 - uv[..., 1]], -1), DIALS)


def silver(add):
    """Light strips along the Silver Lightning's dash and doors, over its own dial."""
    gauges(("left", (0, .744, .174), (.045, .045), .22))(add)
    for s in (-1, 1): add(tube([(s * .16, .702, .10), (s * .32, .716, .02), (s * .48, .708, .05), (s * .60, .690, .20), (s * .64, .676, .45)], .0035), (.35, .82, 1.), GLOSS)


def grain(w, h, seed=5):
    """Dark walnut veneer, grain along the width."""
    r = np.random.default_rng(seed); y, x = np.mgrid[0:h, 0:w]; v = np.zeros((h, w))
    for f, a in ((3, 1.), (8, .6), (21, .35), (55, .2)):
        n = r.random((f + 3, 9)); u = y / h * f + .35 * np.sin(x / w * 6.3 * r.uniform(.6, 1.6) + r.uniform(0, 6)); i = np.clip(u.astype(int), 0, f + 1); t = u - i; k = x / w * 7; j = k.astype(int); q = k - j
        at = lambda a_, b_: n[a_, b_]; v += a * ((at(i, j) * (1 - q) + at(i, j + 1) * q) * (1 - t) + (at(i + 1, j) * (1 - q) + at(i + 1, j + 1) * q) * t)
    v = (v - v.min()) / np.ptp(v); line = .5 + .5 * np.sin(v * 46)
    return np.array([.17, .075, .03]) + (.62 * v + .38 * line)[..., None] * np.array([.27, .145, .065])


def mark_v(add, aspect=2.4):
    """Cabin of the 1977 Continental Mark V. Its source has door cards, glass and roof only."""
    camel, tan, carpet, brown, black, chrome = (.50, .345, .20), (.56, .40, .245), (.20, .125, .075), (.105, .068, .045), (.032, .031, .032), (.74, .75, .76)
    # Dash: padded top with a hood, a full-width veneer panel under it, knee pad
    pad = spline([(-.96, .895), (-.80, .952), (-.62, .992), (-.50, 1.004), (-.452, .998), (-.434, .980), (-.440, .962), (-.468, .955), (-.500, .950)], 8)
    add(extrude(pad, -.80, .80, 20), brown, LEATHER); add(stitches([(-.78, .9985, -.462), (.78, .9985, -.462)], (0, .9, .4)), (.62, .47, .30), PLASTIC)
    knee = spline([(-.505, .800), (-.462, .800), (-.436, .786), (-.432, .752), (-.452, .700), (-.52, .640), (-.64, .600)], 8); add(extrude(knee, -.80, .80, 20), camel, LEATHER)
    for x0, x1 in ((-.79, -.0), (.0, .79)): add.photo(plate(x1 - x0, .158, ((x0 + x1) / 2, .874, -.497)), grain(900, 180, 5 + int(x1 > .1)), GLOSS)
    for y in (.7985, .9515): add(turn(box(1.58, .0055, .008, .002, 3), (0, y, -.493)), chrome, METAL)
    W = 384 * aspect; r = min(158, W * .2); at = max(r + 34, W / 2 - 390)

    def bezel(x, y, w, h):
        for a, b, c, d in ((0, h / 2, w + .012, .008), (0, -h / 2, w + .012, .008), (-w / 2, 0, .008, h), (w / 2, 0, .008, h)): add(turn(box(c, d, .016, .003, 4), (x + a, y + b, -.488)), chrome, METAL)
        add(turn(box(w, h, .006, .002, 2), (x, y, -.4935)), (.02, .02, .021), PLASTIC)
    for x, u in ((-.508, at), (-.308, W - at)):   # live speedometer and rev counter
        bezel(x, .874, .134, .128); q, n, uv = plate(.128, .122, (x, .874, -.4895))
        uv = np.stack([u + (uv[..., 0] - .5) * 2 * r * 1.08, 196 + (uv[..., 1] - .5) * 2 * r * 1.03], -1) / [W, 384]; add.live(q, n, np.clip(np.stack([uv[..., 0], 1 - uv[..., 1]], -1), .002, .998), DIALS)

    def face(kind):
        def draw(d, w, h):
            ink = (34, 28, 22) if kind == "clock" else (236, 230, 214); font = lambda z: ImageFont.truetype(next(x for x in FONT if __import__("os").path.exists(x)), z); m = lambda a, b: (w / 2 + a * w, h / 2 + b * h)
            if kind == "clock":
                d.rectangle([w * .06, h * .06, w * .94, h * .94], outline=(150, 122, 66), width=5)
                for k, t in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
                    a = np.radians(k * 30 - 90); f = .36 / max(abs(np.cos(a)), abs(np.sin(a))); d.text(m(f * np.cos(a), f * np.sin(a)), t, fill=ink, font=font(27), anchor="mm")
                for a, l, z in ((305, .19, 11), (60, .29, 7)): t = np.radians(a - 90); d.line([m(0, 0), m(l * np.cos(t), l * np.sin(t))], fill=(24, 40, 92), width=z)
                d.ellipse([*m(-.03, -.03), *m(.03, .03)], fill=(24, 40, 92)); d.text(m(0, .15), "Continental", fill=ink, font=font(19), anchor="mm")
            else:
                name, lo, hi, a0 = kind
                for k in range(9):
                    a = np.radians(215 + k * 13.75); r0 = .52 if k % 4 else .46; d.line([(w * .5 + r0 * h * np.cos(a), h * .86 + r0 * h * np.sin(a)), (w * .5 + .6 * h * np.cos(a), h * .86 + .6 * h * np.sin(a))], fill=ink, width=6 if k % 4 == 0 else 3)
                a = np.radians(a0); d.line([(w * .5, h * .86), (w * .5 + .56 * h * np.cos(a), h * .86 + .56 * h * np.sin(a))], fill=(228, 88, 30), width=6)
                for t, x, y in ((lo, .12, .62), (hi, .88, .62), (name, .5, .94)): d.text((w * x, h * y), t, fill=ink, font=font(28), anchor="mm")
        return draw
    for y, k in ((.9075, ("FUEL", "E", "F", 300)), (.8405, ("TEMP", "C", "H", 268))):
        bezel(-.674, y, .112, .055); add.photo(plate(.106, .049, (-.674, y, -.4892)), sign("", 320, 148, bg=(13, 13, 14), draw=face(k)), GLOSS)
    bezel(-.146, .874, .112, .128); add.photo(plate(.106, .122, (-.146, .874, -.4892)), sign("", 320, 368, bg=(232, 224, 200), draw=face("clock")), GLOSS)

    # Radio, climate slide and vents
    add(turn(box(.262, .128, .012, .004), (.070, .874, -.492)), chrome, METAL); add(turn(box(.250, .116, .014, .003), (.070, .874, -.4905)), black, GLOSS)
    def radio(d, w, h):
        f = ImageFont.truetype(next(x for x in FONT if __import__("os").path.exists(x)), 30)
        for k, t in enumerate((55, 60, 70, 80, 100, 120, 140, 160)): d.text((w * (.08 + k * .12), h * .35), str(t), fill=(120, 226, 196), font=f, anchor="mm")
        d.line([(w * .04, h * .68), (w * .96, h * .68)], fill=(120, 226, 196), width=3); d.line([(w * .56, h * .12), (w * .56, h * .9)], fill=(238, 80, 30), width=6)
    add.photo(plate(.140, .030, (.070, .910, -.4832)), sign("", 560, 120, bg=(8, 16, 15), draw=radio), GLOSS)
    knob = lathe([(.0150, 0), (.0150, .012), (.0132, .0145), (0, .0145)], 32)
    for x in (-.024, .164): add(turn(knob, (x, .905, -.4835)), chrome, METAL)
    for k in range(5): add(turn(box(.022, .010, .010, .002, 3), (.018 + k * .026, .884, -.4825)), chrome, METAL)
    add.photo(plate(.220, .022, (.070, .852, -.4832)), sign("OFF    LO    A/C    VENT    HEAT    DEF", 880, 88, (236, 230, 214), (13, 13, 14), .42), GLOSS); add(turn(box(.200, .003, .004, .001, 2), (.070, .834, -.482)), chrome, METAL); add(turn(box(.010, .020, .016, .003, 3), (.028, .834, -.478)), chrome, METAL)
    def grille(x, w):
        add(turn(box(w, .056, .012, .004), (x, .905, -.491)), chrome, METAL); add(turn(box(w - .012, .044, .014, .002), (x, .905, -.4900)), (.02, .02, .021), PLASTIC)
        for k in range(-2, 3): add(turn(box(w - .014, .0022, .014, .001, 2), (x, .905 + k * .009, -.482), -.3), (.42, .42, .43), METAL)
    for x in (.300, .655): grille(x, .150)
    add.photo(plate(.150, .024, (.478, .902, -.4952)), sign("Continental", 600, 96, (226, 214, 180), (40, 22, 12), .74), GLOSS)
    add(turn(box(.44, .005, .008, .002, 3), (.478, .846, -.492)), chrome, METAL); add(turn(box(.036, .020, .012, .004), (.478, .825, -.490)), chrome, METAL)

    # Two-spoke wheel with a padded bar, in its own plane about the pivot
    w = dict(wheel=True); R = .196; a = np.linspace(0, 2 * np.pi, 97); add(tube(np.stack([R * np.cos(a), R * np.sin(a), 0 * a], 1), .0118 * (1 + .10 * np.abs(np.cos(a * 14)) ** 6), 18, caps=False), brown, LEATHER, **w)
    for s in (-1, 1):
        add(tube(spline([(s * .06, -.012, .004), (s * .12, -.016, .004), (s * .190, -.022, .0)], 8), .0185, 16, flat=.6), camel, LEATHER, **w)
        add(tube(spline([(s * .055, -.030, .013), (s * .12, -.034, .0125), (s * .176, -.039, .006)], 8), .0030, 10), chrome, METAL, **w)
    add(turn(box(.176, .096, .044, .020), (0, -.012, .006)), camel, LEATHER, **w); add(stitches([(-.074, .026, .0275), (.074, .026, .0275)], (0, .2, .98)), (.78, .62, .42), PLASTIC, **w)
    add(turn(box(.030, .046, .004, .002, 3), (0, -.010, .0292)), chrome, METAL, **w)
    for q in (box(.0028, .040, .003, .0008, 2), box(.024, .0028, .003, .0008, 2)): add(turn(q, (0, -.010, .0318)), black, GLOSS, **w)
    c = np.array([-.408, .834, -.282]); ax = np.array([0, np.sin(.30), np.cos(.30)])
    add(turn(lathe([(.040, -.02), (.047, -.03), (.050, -.13), (.050, -.26)], 32), c, -.30), brown, PLASTIC)
    for s, l in ((-1, .15), (1, .16)):
        root = c - ax * .06; tip = root + np.array([s * l, .045, .02]); add(tube([root, root + (tip - root) * .6, tip], [.0055, .0055, .0055]), chrome, METAL); add(turn(lathe([(0, -.012), (.010, -.008), (.010, .012), (0, .016)], 20), tip, 0, s * 1.3), brown, GLOSS)

    # Carpet, tunnel, mats, pedals
    add(turn(box(1.70, .03, 2.7, .004), (0, .30, .45)), carpet, FABRIC); add(turn(box(1.66, .34, .03, .004), (0, .46, -.86), -.5), carpet, FABRIC)
    t = np.linspace(0, np.pi, 13); add(extrude_z(np.stack([.17 * np.cos(t), .31 + .10 * np.sin(t) ** .8], 1), -.86, .1), carpet, FABRIC)
    for x in (-.45, .45): add(turn(box(.46, .014, .50, .006), (x, .322, -.42)), (.27, .175, .105), FABRIC)
    for x, w_, h, y, z in ((-.46, .16, .065, .46, -.66), (-.24, .06, .19, .43, -.70)):
        add(turn(box(w_ + .01, h + .01, .012, .005), (x, y, z), -.6), chrome, METAL); add(turn(box(w_, h, .016, .005), (x, y + .002, z + .003), -.6), black, PLASTIC)
        for k in range(-2, 3): add(turn(box(w_ * .86, .005, .004, .002, 3), (x, y + .006 + k * h * .15, z + .012 - k * h * .1), -.6), (.08, .08, .085), PLASTIC)

    # Pillow seats with buttons, centre armrest, rear bench
    def pillow(x, y, z, w_, h, tilt, tag=camel):
        add(turn(box(w_, h, .085, .036, 6), (x, y, z), tilt), tag, LEATHER); n = np.array([0, np.sin(-tilt), np.cos(tilt)])
    for s in (-1, 1):
        add(turn(box(.60, .17, .60, .06), (s * .385, .575, .28)), camel, LEATHER); add(turn(box(.60, .62, .15, .06), (s * .385, .85, .655), .22), camel, LEATHER)
        for k in range(3):
            add(turn(box(.186, .056, .50, .026, 6), (s * .385 + (k - 1) * .186, .668, .265)), tan, LEATHER)
            for z in (.13, .28, .42): add(turn(lathe([(0, .006), (.008, .004), (.010, 0)], 14), (s * .385 + (k - 1) * .186, .694, z), -np.pi / 2), brown, LEATHER)
        for y, z in ((.78, .575), (.93, .605), (1.06, .636)): add(turn(box(.55, .135, .06, .028, 6), (s * .385, y, z), .22), tan, LEATHER)
        add(turn(box(.27, .16, .09, .04), (s * .385, 1.20, .70), .1), camel, LEATHER)
    add(turn(box(.15, .11, .36, .035), (0, .665, .34)), camel, LEATHER); add(turn(box(1.34, .20, .56, .06), (0, .56, 1.02)), camel, LEATHER); add(turn(box(1.34, .56, .16, .06), (0, .84, 1.33), .3), camel, LEATHER)

    # Door furniture: veneer strip, armrest with switches, pull handle
    for s in (-1, 1):
        x = s * .800; q, n, uv = plate(.98, .050, (0, 0, 0)); q, n = turn((q, n), (s * .7985, .800, .06), 0, -s * np.pi / 2); add.photo((q, n, uv), grain(700, 60, 9), GLOSS)
        for y in (.772, .828): add(turn(box(.008, .005, 1.0, .002, 3), (s * .7975, y, .06)), chrome, METAL)
        add(turn(box(.095, .065, .56, .026), (s * .765, .700, .13)), camel, LEATHER); add(turn(box(.060, .010, .15, .004), (s * .757, .735, -.03)), chrome, METAL)
        for k in range(3): add(turn(box(.018, .010, .024, .003, 3), (s * .757, .741, -.075 + k * .042)), black, GLOSS)
        add(tube(spline([(s * .795, .865, -.36), (s * .770, .868, -.35), (s * .768, .868, -.26), (s * .795, .865, -.25)], 7), .0070), chrome, METAL)
    mirror(add, (-.01, 1.178, -.365), stem=.085)


def flying_b(span, thick=.0022, feathers=8):
    """Bentley's winged badge facing +z: (bright metal mesh, black disc panel, B picture)."""
    parts = []; k = span / .080
    for s in (-1, 1):
        for i in range(feathers):
            f = i / (feathers - 1); L = (.036 - .017 * f ** 1.25) * k; a = .16 - .62 * f; o = np.array([.0052, .0022 - .0062 * f]) * k
            t = np.linspace(0, 1, 9); r = o + np.stack([np.cos(a + .30 * t * (1 - f)), np.sin(a + .30 * t * (1 - f) - .10 * t)], 1) * (L * t)[:, None]
            w = .00205 * k * np.sqrt(np.clip(1.02 - t ** 4, 0, 1)) * (.8 + .5 * t)
            parts.append(tube(np.c_[r[:, 0] * s, r[:, 1], np.linspace(.6, .25, 9) * thick * k], w, 8, caps=False, flat=1.0))
    R = .0072 * k
    parts.append(lathe([(R * .82, .0012 * k), (R * .86, .0026 * k), (R * .96, .0028 * k), (R, .0018 * k), (R, 0)], 32))
    parts.append(tube([(0, -.0062 * k, .001 * k), (0, -.0118 * k, .0008 * k)], [.0034 * k, .0008 * k], 10))
    a = np.linspace(0, 2 * np.pi, 33); e = np.stack([R * .84 * np.cos(a), R * .84 * np.sin(a), np.full(33, .0016 * k)], 1)
    q = np.stack([np.broadcast_to([0, 0, .0020 * k], (32, 3)), e[:-1], e[1:]], 1)
    uv = np.stack([.5 + q[..., 0] / R / 1.68, .5 - q[..., 1] / R / 1.68], -1)
    im = Image.new("RGB", (256, 256), (9, 10, 12)); d = ImageDraw.Draw(im)
    for f in ["/System/Library/Fonts/Supplemental/Rockwell.ttc"] + FONT:
        try: font = ImageFont.truetype(f, 190); break
        except OSError: font = None
    d.text((128, 130), "B", fill=(238, 239, 240), font=font, anchor="mm", stroke_width=5, stroke_fill=(238, 239, 240))
    return join(*parts), (q, np.broadcast_to([0., 0, 1], q.shape), uv), np.asarray(im, float) / 255

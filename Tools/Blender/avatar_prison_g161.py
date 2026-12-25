"""
G-161: what prisoners wear on the body: tops, trousers, shoes. Kit and rules: avatar_kit_g161.py (read its head first).
  blender -b --factory-startup -P Tools/Blender/avatar_prison_g161.py -- <names or all> [clay] [paint] [tex=512]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avatar_kit_g161 import *  # noqa: E402,F403

LT, DK, THR = hexc("#EFECE6"), SEAM_, THREAD_                                                       # tinted cloth: lights, seams, thread
METAL = (hexc("#8A6A3E"), hexc("#3E2C16"), hexc("#D9B878"))                                          # bronze of zips and buckles


class Sleeve:
    """The loose short sleeve's own coordinates: r from its middle, angle, y, z."""
    def __call__(self, P):
        x = X(P)
        y = P[:, 1] - np.interp(x, base.SLV[:, 0], base.SLV[:, 1]).astype(F)
        z = P[:, 2] - np.interp(x, base.SLV[:, 0], base.SLV[:, 2]).astype(F)
        return np.hypot(y, z), np.arctan2(y, z), y, z


s_ax = Sleeve()


def rolled(P, x0=.459, r0=.0765):
    """A thick roll at the end of a short sleeve."""
    r, a, y, z = s_ax(P)
    x = X(P) - F(x0) + .04 * z
    w = .0045 * (vnoise(P, 24, 5) - .5)
    o = smax(np.abs(r - r0 - w) - .0100, np.abs(x) - .0335, .015)
    return smin(o, smax(np.abs(r - r0 + .002 - w) - .0080, np.abs(x + .034) - .014, .010), .003)


def clear(P, gap=.0045):
    """Cloth is always at least `gap` outside of this (skin of the trunk, the arms, the legs)."""
    return np.minimum(np.minimum(base.skin(P), base.legs(P) + F(.010)), base.arm(P)) - F(gap)


# ================================================================================================ the belt (part of the trousers)
def belt_items(leather_c=(hexc("#2E2320"), hexc("#7D6350")), metal_c=(hexc("#8A6A3E"), hexc("#3E2C16"), hexc("#D9B878")), seed=3):
    bz = base.belt_z
    belt = sheet(base.under, lambda P: np.abs(P[:, 2] - bz) - .031, .0075, .0070, .006)
    BK, BN = front(base.under, 0, bz)
    BB = basis(BN)

    def buckle(P):
        q = (P - BK - BN * F(.0125)) @ BB
        d = np.maximum(box(q, (0, 0, 0), (.048, .0080, .042), .008), -box(q, (0, 0, 0), (.032, .05, .027), .005))
        return np.minimum(d, cone(q, (-.036, .008, 0), (.034, .011, 0), .0062, .0050))
    keep = sheet(base.under, lambda Q: np.maximum(np.minimum(np.abs(Q[:, 0] - .112), np.abs(Q[:, 0] + .118)) - .0095, np.maximum(np.abs(Q[:, 2] - bz) - .035, Q[:, 1])), .0150, .0035, .003)
    tongue = sheet(base.under, lambda Q: np.maximum(np.maximum(np.abs(Q[:, 2] - bz) - .0245, Q[:, 0] - .172 + .5 * np.abs(Q[:, 2] - bz)), np.maximum(.03 - Q[:, 0], Q[:, 1])), .0125, .0040, .003)

    def paint(c):
        P = c.P
        h = np.minimum(np.hypot((P[:, 0] + .100) % .030 - .015, P[:, 2] - bz), 9)
        on = step(.0052, .0040, h) * (P[:, 1] < -.03) * (((P[:, 0] > .060) & (P[:, 0] < .160)) | ((P[:, 0] < -.060) & (P[:, 0] > -.112)))
        lc = mix(T.leather(c, *leather_c, seed), leather_c[0] * (.8 + .4 * fbm(P, 24, 3, 6))[:, None], .5)
        lc = mix(lc, hexc("#B59A6E"), stitches(np.abs(P[:, 2] - bz) - .0255, np.arctan2(P[:, 0], -(P[:, 1] - .06)) * .25, .0105, .0013) * .7)
        return dict(col=mix(lc, hexc("#0C0807"), on), rough=.5)
    return [(belt, paint), (tongue, paint), (keep, paint), (buckle, lambda c: T.metal(c, *metal_c, 4, .38))]


def add_belt(av, tris=1500, **kw):
    T.many(av, "belt", belt_items(**kw), ((-.33, -.23, .60), (.33, .34, .75)), tris, None, .0040, smooth=5, uv=1.0)


# ================================================================================================ jumpsuit
def top_jumpsuit():
    """Zargana's suit from the belt up: zip open on a striped shirt, rolled sleeves, collar, pocket, number card. A: cloth. B: light stripes of the shirt."""
    av = Avatar("Top_Jumpsuit", 2048)
    av.title, av.colours = "Mahkûm Tulumu", ("#C2601F", "#E8DDC4")

    def solid(P):
        z, x = P[:, 2], X(P)
        d = smin(smin(base.torso(P), base.sleeve(P), .040), base.legs(P), .035)
        d = d - crumple(P, .0085, bell(z, .775, .055) * step(.03, .10, x) * (x < .32), (6, 6, 20), 3, rotm(0, 14, 0))                   # bunched over the belt
        d = d - crumple(P, .0055, step(.12, .20, x) * step(.88, .96, z) * step(.27, .21, x), (7, 7, 15), 9, rotm(0, 38, 0))
        return d - crumple(P, .0060, step(.24, .29, x) * step(.43, .38, x) * (z > .85), (18, 8, 8), 15)
    edge = lambda z: np.interp(z, [.60, .925, .98, 1.04, 1.10, 1.20], [0, 0, .020, .044, .064, .092]).astype(F)

    def suit(P):
        x, z = X(P), P[:, 2]
        d = smax(solid(P), -np.maximum(x - edge(z), P[:, 1] - .03), .007)
        d = smax(d, -cone(P, (0, .090, 1.14), (0, .03, 1.44), .098, .170), .008)
        d = smax(smax(d, x - .459, .006), .668 - z, .008)
        return smin(np.maximum(d, -clear(P)), rolled(P), .004)
    SEAM = Seams(line_x(0, lambda P: (P[:, 1] > .1) & (P[:, 2] < 1.14)),
                 lambda P: (np.where((X(P) > .16) & (X(P) < .32) & (P[:, 2] > .69) & (P[:, 2] < .95), P[:, 1] - .070, 9).astype(F), P[:, 2]),
                 lambda P: (np.where((P[:, 1] < .02) & (P[:, 2] > .70), X(P) - edge(P[:, 2]) - .020, 9).astype(F), P[:, 2]),
                 lambda P: (np.where((P[:, 2] > .93) & (X(P) > .16), X(P) - .232 - .16 * (P[:, 2] - 1.04), 9).astype(F), P[:, 1] + P[:, 2]),
                 lambda P: (np.where((P[:, 1] > .1) & (X(P) < .20), P[:, 2] - 1.030, 9).astype(F), P[:, 0]))

    def paint(c):
        P = c.P
        col, d = wool(c, 5)
        col = SEAM.paint(col, c, DK, THR)
        r, a, y, z = s_ax(P)
        x = X(P)
        on = (rolled(P) < .004) * (P[:, 2] > .93)
        col = mix(col, LT, on * .22 * fbm(P, 40, 2, 3))
        col = mix(col, THR, stitches(np.abs(x - .459) - .021, a * .08, .0092, .0011) * on * .8)
        sw = bell(np.hypot(P[:, 0], P[:, 2] - .98), 0, .09) * (P[:, 1] > .1) * .22 + bell(np.hypot(x - .23, P[:, 2] - .95), 0, .05) * .32
        return tinted(col * (1 - .42 * np.clip(sw, 0, 1))[:, None], 1 - d, rough=.87)
    det = lambda P: twill(P) + SEAM.detail(P)

    neck_z = lambda P: 1.112 - .020 * bell(P[:, 0], 0, .08) - P[:, 2]

    def shirt(P):
        d = base.skin(P) - F(.0065) - .003 * bell(neck_z(P), .010, .008) - crumple(P, .0040, bell(P[:, 2], 1.0, .07), (8, 8, 20), 21) * step(.0, .02, neck_z(P))
        return np.maximum(np.maximum(smax(d, -neck_z(P), .004), X(P) - .15), np.maximum(P[:, 1] - .16, .86 - P[:, 2]))

    def shirt_paint(c):
        P = c.P
        s = step(-.12, .12, np.sin((P[:, 2] - 1.047 + .003 * vnoise(P, 18, 2)) * TAU / .064))
        a, d = wool(c, 4, .14)
        w = mix(a, T.cloth(c, hexc("#3A3739"), hexc("#5A5658"), hexc("#151314"), 6), s)
        w = mix(w, hexc("#8E8167"), stitches(neck_z(P) - .017, P[:, 0], .008, .0012) * .7)
        return tinted(w, 0, (1 - s) * (1 - d), rough=.9)
    av.add(Part("suit", suit, ((-.52, -.24, .65), (.52, .34, 1.22)), paint, 5200, det, None, .0050, smooth=4, uv=1.1))
    av.add(Part("shirt", shirt, ((-.17, -.20, .85), (.17, .18, 1.17)), shirt_paint, 1100, lambda P: twill(P, .7), None, .0045, smooth=4))
    clb = lambda P: smin(base.torso(P), base.sleeve(P), .04)
    col0 = collar(clb, (.112, .122), ((.076, 1.206), (.128, 1.196), (.166, 1.128), (.138, 1.024), (.062, 1.098), (.068, 1.160)), 1.176, .028, by=.05, lift=.0100, half=.0066)
    coll = lambda P: smax(col0(P), np.where(P[:, 1] > .05, X(P) - .165, -1).astype(F), .012)

    def coll_paint(c):
        col, d = wool(c, 5)
        return tinted(col, 1 - d, rough=.87)
    av.add(Part("collar", coll, ((-.24, -.20, .98), (.24, .30, 1.26)), coll_paint, 950, lambda P: twill(P), None, .0042, smooth=4, uv=1.1))
    zf, zp = zipper(solid, lambda z: np.maximum(edge(z), .0025), .712, 1.10)
    P0, PN = front(solid, 0, .930)
    PB = basis(PN)
    pull = lambda P: (lambda q: np.minimum(box(q, (0, .003, .004), (.0125, .0075, .0135), .005), np.maximum(box(q, (.002, .007, -.033), (.0110, .0030, .0250), .004), .0055 - np.hypot(q[:, 0] - .002, q[:, 2] + .047))))((P - P0 - PN * F(.004)) @ PB)
    T.many(av, "zipper", [(zf, zp), (pull, lambda c: T.metal(c, *METAL, 2, .4))], ((-.13, -.24, .69), (.13, .02, 1.11)), 700, None, .0028, uv=1.0, hide=False, cast=False)
    PK = [(-.186, .968), (-.082, .964), (-.080, .892), (-.096, .872), (-.168, .876), (-.184, .896)]
    PF = [(-.189, .984), (-.079, .980), (-.081, .950), (-.133, .930), (-.187, .954)]
    T.many(av, "pocket", tinted_pocket(solid, PK, PF, bulge=.006, seed=5), ((-.22, -.24, .85), (-.05, .0, 1.01)), 700, None, .0032, cast=False, uv=1.3)
    av.put_card(solid)
    return av


def hem_at(P, d, zc, r0=.0775, lift=0.):
    """A turned-up hem round each ankle at height zc."""
    q = mx(P) - A(.147, .097, zc)
    r, w = np.hypot(q[:, 0], q[:, 1]), .0045 * (vnoise(P, 24, 3) - .5)
    o = smax(np.abs(r - r0 - w) - .0100, np.abs(q[:, 2]) - .031, .014)
    o = smin(o, smax(np.abs(r - r0 + .003 - w) - .0080, np.abs(q[:, 2] - .032) - .014, .010), .003)
    return smin(d - lift, o, .004)


def pants_jumpsuit():
    """Work trousers with turned-up hems, knee patches and a leather belt. A: cloth. B: patches."""
    av = Avatar("Pants_Jumpsuit", 2048)
    av.title, av.colours = "Tulum Pantolonu", ("#C2601F", "#B5552A")
    ZC = .198
    sq = lambda w, h: [(-w, -h), (w * .97, -h * 1.03), (w * 1.02, h), (-w * .98, h * .97)]
    KN = [((-.147, .362), sq(.043, .050)), ((.157, .362), sq(.043, .050))]
    PT = Patches([(at, pts, GREY, -1, THR) for at, pts in KN])

    def pants(P):
        z = P[:, 2]
        d = base.under(P) + F(.006) * step(.625, .650, z)
        d = d - crumple(P, .0062, bell(z, .40, .050), (6, 6, 19), 7) - crumple(P, .0050, bell(z, .275, .022), (6, 6, 22), 2)
        d = d - crumple(P, .0050, bell(z, .565, .04) * step(.26, .06, X(P)), (9, 9, 16), 11, rotm(0, 35, 0))
        d = smax(smax(d, .185 - z, .006), z - .715, .006)
        return hem_at(P, d - PT.lift(P), ZC)
    SEAM = Seams(side_seam(.24, .64), lambda P: (np.where((P[:, 2] < .64) & (X(P) < .05) & (np.abs(P[:, 1] - .07) > .06), P[:, 0], 9).astype(F), P[:, 2]),
                 path_xz([(.120, .640), (.205, .560)], -1, True))

    def paint(c):
        P, z = c.P, c.P[:, 2]
        col, d = wool(c, 2, .13)
        col = SEAM.paint(col, c, DK, THR)
        h = z - ZC
        on = step(.036, .032, np.abs(h))
        col = mix(col, LT, on * .22 * fbm(P, 40, 2, 5))
        col = mix(col, THR, stitches(h - .019, np.arctan2(P[:, 1] - .097, X(P) - .147) * .085, .0092, .0011) * .8)
        col = mix(col, LT, bell(z, .36, .06) * step(-.0, -.03, P[:, 1]) * .20)
        col = mix(col, hexc("#6E5B42"), step(.36, .20, z) * .20 * fbm(P, 12, 3, 8))
        on = np.maximum.reduce([step(.0015, -.0015, polygon(np.stack([P[:, 0] - at[0], P[:, 2] - at[1]], 1), pts)) for at, pts in KN]) * (P[:, 1] < .07)
        return tinted(PT.paint(col, c, DK), (1 - d) * (1 - on), (1 - d) * on, rough=.9)
    av.add(Part("pants", pants, ((-.30, -.21, .14), (.30, .33, .73)), paint, 3800, lambda P: twill(P) + SEAM.detail(P) + PT.detail(P), None, .0052, smooth=4, uv=.95))
    add_belt(av)
    return av


def shoes_workboot():
    """High laced work boots. A: leather."""
    av = Avatar("Shoes_WorkBoot", 1024)
    av.title, av.colours = "İş Botu", ("#3A3231",)
    f = work_boot(hexc("#B9B3AC"), hexc("#E6E0D8"), hexc("#A9A39C"), clean=.45, lace=hexc("#3E3936"), stitch=hexc("#D8D0C2"), l=SHOE["l"])

    def paint(c):
        r = f(c)
        l_ = r["col"] @ A(.3, .5, .2)
        return dict(r, M=np.stack([step(.10, .30, l_), 0 * l_, 0 * l_], 1))
    boot_part(av, paint, tris=2300, **SHOE)
    return av


# ================================================================================================ cut and folds shared by the other tops
# outside of a top that hangs over the belt: base.torso, but straight down from the belly and clear of belt and buckle
HANG = [(.48, .262, -.132, .270), (.54, .276, -.154, .285), (.60, .289, -.175, .300), (.66, .297, -.187, .309), (.71, .297, -.188, .311), (.75, .290, -.177, .307), (.79, .280, -.160, .299)] + [r for r in TORSO if r[0] > .80]
# the same with a ribbed band that holds it under the belt
BLOUSON = [(.54, .254, -.112, .250), (.58, .260, -.122, .262), (.61, .264, -.136, .270), (.63, .276, -.158, .285), (.65, .290, -.180, .302), (.68, .300, -.190, .312), (.72, .300, -.190, .313), (.76, .291, -.176, .307), (.80, .278, -.157, .297)] + [r for r in TORSO if r[0] > .81]
_hang, _blouson = oval(HANG), oval(BLOUSON)
hang = lambda P: smax(_hang(P), P[:, 2] - 1.20, .03)
blouson = lambda P: smax(_blouson(P), P[:, 2] - 1.20, .03)


def over_body(P, d, gap=.0085):
    """Shoulders and arms never show through: cloth lies at least `gap` over the body's skin."""
    s = smin(base.skin(P), np.where(X(P) > .06, base.arm(P), 9).astype(F), .030) - F(gap)
    return np.where(P[:, 2] > .88, smin(d, s, .008), d)


def fabric(c, seed=0, dirt=.06, tone=1.0, spots=0., wear=1.0):
    """Tintable cloth without the work suit's rust: washed pale on top, darker in the folds, a visible thread, dust near the ground."""
    P, z = c.P, c.P[:, 2]
    b, dk = GREY * F(tone), hexc("#77726B") * F(tone)
    lt = np.minimum(LT * F(min(tone, 1.04)), 1)
    col = T.cloth(c, b, lt, dk, seed, 1.2 * wear)
    col = mix(col, lt, step(.52, .78, fbm(P, 5.5, 3, seed + 12)) * .34 * wear * (.5 + .5 * np.clip(c.up + .4, 0, 1)))
    col = mix(col, dk, step(.46, .26, fbm(P, 11, 3, seed + 14)) * .22)
    th = vnoise(P, (760, 760, 130), seed + 1) + vnoise(P, (170, 170, 760), seed + 2) - 1
    col = col * (1 + .11 * th)[:, None]
    col = mix(col, lt, step(.66, .84, vnoise(P @ rotm(25, 40, 10), (40, 40, 210), seed + 4)) * step(.52, .70, fbm(P, 10, 2, seed + 6)) * .40 * wear)
    if spots:
        col = mix(col, dk * .55, step(.82, .90, vnoise(P, 26, seed + 17)) * step(.5, .65, vnoise(P, 6, seed + 18)) * .5 * spots)
    return T.grime(col, c, np.clip(dirt + .50 * step(.32, .13, z), 0, 1), hexc("#6A5037"), 22)


def nk(P, r0=.093, r1=.124, dy=0.):
    """Distance from a neckline: < 0 inside the round hole for the neck, lower in front."""
    return cone(P, (0, .086 + dy, 1.070), (0, .062 + dy, 1.40), r0, r1)


def at_neck(P, d, hole, near=.085):
    """Cloth sinks from the jumpsuit's thickness onto the skin round a neckline."""
    w = step(near, .012, hole)
    return mix(d, np.maximum(base.skin(P) - F(.0085), d), w * (P[:, 2] > .90) * step(.235, .19, X(P)))


def hollow(P, d, where, t=.0075, k=.003):
    """Opens a garment at its ends: what lies deeper than the cloth's thickness t goes, where(P) < 0."""
    return smax(d, -np.maximum(d + F(t), where), k)


def arm_uv(P):
    """(angle round the arm: 0 on top, + to the front; metres from its axis; |x|)."""
    q = base.axes(P)
    return np.arctan2(q[:, 1], q[:, 2]), np.hypot(q[:, 1], q[:, 2]), X(P)


def armhole(P):
    """> 0 on the sleeve's side of the shoulder seam."""
    x = X(P)
    return np.minimum(x - .232 - .16 * (P[:, 2] - 1.04), (P[:, 2] - .985 + .55 * (x - .232)) * .8)


def cut(P):
    """(across, along, on the sleeve): the cloth's own coordinates for stripes and checks: along runs down the body and along the sleeve."""
    a, _, x = arm_uv(P)
    on = armhole(P) > 0
    front_ = P[:, 1] < .075
    fl = np.sign(P[:, 0]) * np.arctan2(X(P), np.where(front_, .075 - P[:, 1], P[:, 1] - .075) + .03) * F(.26)
    return np.where(on, a * F(.082), fl).astype(F), np.where(on, x, P[:, 2]).astype(F), on


def sleeve_long(P, more=0., end=.650, amp=1.0, seed=0, cuff=0., cw=.042):
    """A long loose sleeve: folds fan out of the crook of the arm and lie on the wrist; left and right differ. more: thicker cloth; cuff: height of a band over the skin."""
    q, x = base.axes(P), X(P)
    w = step(.25, .42, x)                                                                           # from the axis of the shoulder's cloth to the bones
    oy, oz = P[:, 1] + q[:, 1], P[:, 2] - q[:, 2]
    y = P[:, 1] - mix(np.interp(x, base.SLV[:, 0], base.SLV[:, 1]).astype(F), oy, w)
    z = P[:, 2] - mix(np.interp(x, base.SLV[:, 0], base.SLV[:, 2]).astype(F), oz, w)
    R = np.interp(x, [.14, .24, .33, .42, .4645, .52, .57, .60, .64], [.096, .0815, .0760, .0765, .0775, .0765, .0740, .0705, .0665]).astype(F) + F(more)      # wide at the elbow: the arm bends inside it
    a, h = np.arctan2(-y, z), np.zeros(len(P), F)
    for s in (1, -1):
        m = (P[:, 0] * s > .20) & (P[:, 2] > .86)
        if m.any():
            k, i = .5 + .5 * s, math.pi / 2
            it = [(.468 - .004 * k, .020, i, .0095, .0100), (.441, -.050, i - .2, .0085, .0105), (.497, .060 - .012 * k, i + .1, .0090, .0105), (.408 + .006 * k, -.075, i + .3, .0070, .0110),
                  (.340, .050, -2.2 + .5 * k, .0070, .0125), (.375 - .012 * k, -.040, -.5 - .4 * k, .0060, .0125), (.545, -.030, -1.8 + k, .0055, .0110),
                  (end - cw - .040, .022, -1.2 + 1.6 * k, .0070, .0100), (end - cw - .016, -.016, 1.9 - 1.2 * k, .0080, .0085)]
            h[m] = T.wraps(P[m], a[m], x[m], it, seed + (3 if s > 0 else 11)) * F(amp) * step(.22, .30, x[m])
    fr = np.clip(np.cos(a - F(1.25)), 0, 1)                                                         # the crook side: close to the skin at the joint, or the cloth folds into the arm; more air along the forearm
    c = fr * bell(x, .466, .034)
    d = np.where(x > .12, np.hypot(y, z) - R, 9).astype(F) - h * (1 - .7 * c) + F(.0150) * c - F(.0040) * fr * step(.49, .53, x)
    d = np.where(x > .36, smin(d, base.arm(P) - F(.0065) - F(.0110) * step(.48, .56, x) - F(more), .004), d)
    if cuff:                                                                                        # the band at the wrist
        d = mix(d, base.arm(P) - F(cuff), step(end - cw - .006, end - cw + .004, x))
    return smax(d, x - end, .005)


def top_seams(front_=True, yoke=1.030, armh=True, extra=()):
    L = [lambda P: (np.where((X(P) > .16) & (P[:, 2] < .95) & (armhole(P) < 0), P[:, 1] - .070, 9).astype(F), P[:, 2]),
         lambda P: (np.where((P[:, 2] > .90) & (X(P) > .13) & (X(P) < .34), armhole(P), 9).astype(F), P[:, 1] + P[:, 2]),
         lambda P: (np.where((X(P) > .30) & (P[:, 2] < 1.05), P[:, 1] - .095, 9).astype(F), X(P))]
    if yoke:
        L.append(lambda P: (np.where((P[:, 1] > .1) & (X(P) < .20), P[:, 2] - yoke, 9).astype(F), P[:, 0]))
    return Seams(*L, *extra)


def sweat(P):
    """0..1 where cloth is dark with sweat: spine and armpits."""
    return np.clip(bell(np.hypot(P[:, 0], P[:, 2] - .98), 0, .09) * (P[:, 1] > .1) * .7 + bell(np.hypot(X(P) - .24, P[:, 2] - .95), 0, .05), 0, 1)


def stained(col, P, seed=0, k=1.0, tint="#7E5B34"):
    """Old spots with a darker rim."""
    v = vnoise(P, 11, seed + 60) + .25 * (vnoise(P, 60, seed + 61) - .5)
    s = step(.70, .76, v)
    col = mix(col, col * mix(A(1, 1, 1), hexc(tint) * 1.5, F(.65)), s * .55 * k)
    return mix(col, col * hexc(tint) * 1.5, bell(v, .715, .012) * .45 * k)


def rib(P, u, pitch=.0088):
    """Relief 0..1 of ribbed knitting."""
    return np.abs(np.sin(u * F(math.pi / pitch)))


def hem_line(P, z0, amp=.006, seed=0):
    """A hem that hangs a little unevenly."""
    return z0 + F(amp) * (2 * vnoise(P, (7, 7, .1), seed + 70) - 1) - F(.010) * step(.10, .24, P[:, 1])


def buttons(solid, zs, x=0., r=.0095, lift=.004, col="#4A3828", light="#8A7358", tilt=0.):
    """[(sdf, paint)] of four-hole buttons down the front."""
    o = []
    for i, z in enumerate(zs):
        p, n = front(solid, x + .0015 * math.sin(i * 7), z)
        o.append((lambda P, p=p, n=n: T.sewn_button(P, p + n * F(lift), n, r),
                  lambda c, i=i: dict(col=mix(hexc(col), hexc(light), step(.45, .8, fbm(c.P, 60, 2, 5 + i)) * .6 + c.edge * .5), rough=.42)))
    return o


FOLD_F = [([(.205, .985), (.150, .930), (.085, .895)], .0100, .0075), ([(-.205, .975), (-.150, .905), (-.095, .850)], .0105, .0080), ([(.215, .945), (.180, .880), (.120, .815)], .0110, .0070), ([(-.225, .930), (-.200, .840), (-.150, .760)], .0115, .0075),
          ([(.030, .745), (.110, .725), (.215, .745)], .0115, .0080), ([(-.020, .720), (-.100, .690), (-.210, .700)], .0110, .0080), ([(.235, .690), (.150, .660), (.060, .650)], .0110, .0070), ([(-.245, .645), (-.170, .625), (-.080, .640)], .0110, .0065)]
FOLD_B = [([(.200, .985), (.130, .940), (.040, .925)], .0110, .0080), ([(-.205, .990), (-.140, .925), (-.050, .890)], .0110, .0085), ([(.215, .900), (.130, .850), (.020, .840)], .0120, .0080), ([(-.220, .880), (-.150, .815), (-.030, .790)], .0120, .0080),
          ([(.235, .770), (.130, .740), (.010, .752)], .0115, .0085), ([(-.235, .735), (-.140, .700), (-.020, .690)], .0115, .0085), ([(.240, .660), (.140, .640), (.050, .655)], .0110, .0065)]


def room(P, k=1.0):
    """More air over the chest: the lower edge of the body's skin (z .90) swings out up to 2 cm when he sits or swims."""
    fr, x = step(.10, .04, P[:, 1]), X(P)
    return F(k) * bell(P[:, 2], .918, .052) * (F(.0110) * fr * step(.26, .16, x) + F(.0120) * (1 - fr) * step(.02, .14, x) * step(.31, .25, x))


def trunk_folds(P, belt=1.0, chest=1.0, seed=0, flip=1, flutes=0.):
    """Long folds from armpits and shoulder blades over belly and back, fine creases at the sides. flip = -1: mirrored. flutes: waves of a hanging hem."""
    x, z = X(P), P[:, 2]
    Q = P * A(flip, 1, 1)
    k = (chest * step(.76, .84, z) + belt * step(.84, .76, z)).astype(F) * step(1.0, .96, armhole(P) * 40)
    f = (T.pulls(Q, FOLD_F) + T.pulls(Q, FOLD_B, True)) * k
    f = f + crumple(P, .0060, step(.10, .19, x) * step(.86, .95, z) * step(.29, .22, x) * chest, (7, 7, 15), 9 + seed, rotm(0, 38, 0))
    f = f + crumple(P, .0070, belt * bell(z, .70, .09) * step(.12, .22, x), (7, 7, 15), 3 + seed, rotm(0, 24, 0))

    if flutes:
        a = np.arctan2(P[:, 0], -(P[:, 1] - .07))
        f = f + F(flutes) * step(.70, .55, z) * np.sin(a * 7 + 5 * vnoise(P, (5, 5, 2), 4 + seed) + 2 * seed)
    return f


# ================================================================================================ striped shirt
def top_stripedshirt():
    """The old prison shirt: broad stripes, buttoned, hangs over the belt. A: light stripes. B: dark stripes."""
    av = Avatar("Top_StripedShirt", 2048)
    av.title, av.colours = "Çizgili Gömlek", ("#D8CFB8", "#3B3A40")
    END, PER = .650, .064
    edge = lambda z: np.interp(z, [.50, .985, 1.02, 1.06, 1.10, 1.20], [0, 0, .016, .036, .054, .080]).astype(F)
    hz = lambda P: hem_line(P, .556, .008, 1) + .040 * bell(P[:, 1], .070, .035) * (X(P) > .1)       # side slits

    def solid(P):
        return over_body(P, smin(hang(P), sleeve_long(P, .0025, END, cuff=.0195), .042) - trunk_folds(P, flutes=.0045) - room(P))
    plk = lambda P: np.maximum(np.abs(P[:, 0] + .004) - .021, np.maximum(P[:, 1] - .02, P[:, 2] - 1.03))    # the button strip

    def shirt(P):
        x, z = X(P), P[:, 2]
        d = solid(P) - .0028 * step(.0015, -.0015, plk(P))
        d = smax(smax(d, hz(P) - z, .005), -np.maximum(x - edge(z), P[:, 1] - .03), .005)
        d = smax(d, -cone(P, (0, .090, 1.14), (0, .03, 1.44), .098, .170), .006)
        return hollow(P, hollow(P, d, z - hz(P) - .060), END - .050 - x)
    SEAM = top_seams(extra=(lambda P: (np.where(P[:, 2] < .75, P[:, 2] - hz(P) - .016, 9).astype(F), P[:, 0] + P[:, 1]), lambda P: (np.where(X(P) > .5, X(P) - END + .042, 9).astype(F), arm_uv(P)[0] * .06)))

    def stripes(P, u, v):
        return step(-.10, .10, np.sin((v + .0045 * (vnoise(P, 14, 2) - .5)) * F(TAU / PER) + .9))

    def dyed(c, seed, u, v, s=None):
        """Printed stripes: the dark ones washed out, the light ones greyed."""
        P = c.P
        s = stripes(P, u, v) if s is None else s
        a = fabric(c, seed, .10)
        b = a * (.93 + .14 * fbm(P, (60, 60, 14), 3, seed + 3))[:, None]
        return stained(mix(a, b, s), P, seed, .5), s

    def paint(c):
        P = c.P
        u, v, on = cut(P)
        col, s = dyed(c, 4, u, v)
        col = SEAM.paint(col, c, DK, THR)
        col = mix(col, DK, bell(plk(P), .001, .0018) * .6)
        col = mix(col, THR, stitches(plk(P) + .006, P[:, 2], .0092, .0011) * .7)
        a, r, x = arm_uv(P)
        col = mix(col, LT, bell(x, END - .004, .004) * .5 + bell(P[:, 2], hz(P) + .003, .004) * .5)
        col = col * (1 - .22 * sweat(P))[:, None]
        return tinted(col, 1 - s, s, rough=.9)
    det = lambda P: twill(P) + SEAM.detail(P)
    av.add(Part("shirt", shirt, ((-.68, -.27, .52), (.68, .36, 1.22)), paint, 5900, det, None, .0052, smooth=4, uv=1.1))
    clb = lambda P: smin(smin(base.torso(P), base.sleeve(P), .04), hang(P), .01)
    col0 = collar(clb, (.112, .122), ((.070, 1.204), (.122, 1.196), (.152, 1.120), (.118, 1.040), (.052, 1.086), (.062, 1.150)), 1.176, .027, by=.05, lift=.0100, half=.0062)
    coll = lambda P: smax(col0(P), np.where(P[:, 1] > .05, X(P) - .165, -1).astype(F), .012)

    def coll_paint(c):
        P = c.P
        e = col0(P)
        col, s = dyed(c, 5, 0, P[:, 0], step(-.10, .10, np.sin((P[:, 2] + .55 * X(P)) * F(TAU / PER) + 1.3)))
        return tinted(col, 1 - s, s, rough=.9)
    av.add(Part("collar", coll, ((-.24, -.20, .98), (.24, .30, 1.26)), coll_paint, 900, lambda P: twill(P), None, .0042, smooth=4, uv=1.1))
    PK = [(-.178, .968), (-.080, .964), (-.080, .880), (-.100, .862), (-.160, .866), (-.177, .884)]
    rg = poly_xz_(PK)

    def pk_paint(c):
        P = c.P
        d = rg(P)
        col, s = dyed(c, 6, P[:, 0], P[:, 2] + .012)
        for o in (.0055, .0105):
            col = mix(col, THREAD_, stitches(d + F(o), P[:, 0] + P[:, 2], .0092, .0011) * .8)
        col = mix(col, THREAD_, stitches(P[:, 2] - .950, P[:, 0], .0092, .0011) * .8)
        return tinted(mix(col, DK, bell(d, .001, .0015) * .5), 1 - s, s, rough=.9)
    pk = pocket(solid, PK, None, .0045, .006)[0][0]
    front_ = lambda P: solid(P) - F(.0028)
    T.many(av, "bits", [(pk, pk_paint)] + buttons(front_, (.975, .890, .800, .705, .610), -.004), ((-.22, -.26, .58), (.03, .0, 1.01)), 800, None, .0030, cast=False, uv=1.3, hide=False)
    av.put_card(solid)
    return av


# ================================================================================================ T-shirt
def tee_parts(av, tuck=False, tris=4300, ringer=True, end=.418, seed=0):
    """A worn cotton T-shirt. Returns its outside. A: cloth. B: the ribs at neck and sleeves."""
    hz = (lambda P: np.full(len(P), .668, F)) if tuck else (lambda P: hem_line(P, .566, .009, 2 + seed))

    def solid(P):
        x = X(P)
        d = at_neck(P, (base.torso if tuck else hang)(P), nk(P), .10)
        if tuck:
            d = smin(d, base.legs(P), .035) - crumple(P, .0085, bell(P[:, 2], .775, .055) * step(.03, .10, x), (6, 6, 20), 3 + seed, rotm(0, 14, 0))
        s = base.sleeve(P, 1.02) - F(.004) * step(.30, .42, x)
        d = smin(d, s, .042) - crumple(P, .0060, step(.24, .29, x) * step(.42, .36, x) * (P[:, 2] > .85), (16, 8, 8), 15 + seed)
        return over_body(P, d - trunk_folds(P, .5 if tuck else 1.1, 1.0, 5 + seed, -1, 0 if tuck else .0055) - room(P))

    def shirt(P):
        x, z = X(P), P[:, 2]
        d = smax(smax(solid(P), hz(P) - z, .004), x - end - .10 * (P[:, 2] - 1.05), .004)
        d = smax(d, -nk(P), .003)
        d = hollow(P, d, end - .050 - x, .0065)
        return d if tuck else hollow(P, d, z - hz(P) - .060, .0065)
    SEAM = top_seams(yoke=0, extra=((lambda P: (np.where(P[:, 2] < .66, P[:, 2] - hz(P) - .016, 9).astype(F), P[:, 0] + P[:, 1])),))
    cf = lambda P: end + .10 * (P[:, 2] - 1.05) - X(P)

    def paint(c):
        P = c.P
        col = fabric(c, 11 + seed, .03, 1.03)
        col = mix(col, SEAM.paint(col, c, DK, THR), .65)
        col = mix(col, THR, stitches(cf(P) - .014, arm_uv(P)[0] * .08, .0085, .0010) * (P[:, 2] > .9) * .7)
        col = stained(col, P, 3 + seed, .35) * (1 - .30 * sweat(P))[:, None]
        return tinted(col, 1, rough=.92)
    av.add(Part("tee", shirt, ((-.47, -.25, .50), (.47, .36, 1.22)), paint, tris, lambda P: twill(P, .8) + SEAM.detail(P), None, .0050, smooth=4, uv=1.1))
    band = sheet(lambda P: base.skin(P) - F(.0015), lambda P: np.maximum(np.abs(nk(P) - .010) - .0135, .95 - P[:, 2]), .0090, .0060, .005)

    def band_paint(c):
        P = c.P
        a = np.arctan2(P[:, 0], -(P[:, 1] - .08))
        col = fabric(c, 8, .04)
        col = mix(col * .80, col * 1.05, rib(P, a * .11, .0062))
        col = mix(col, DK, bell(nk(P), .0235, .0020) * .6)
        return tinted(col, 0 if ringer else 1, 1 if ringer else 0, rough=.92)
    av.add(Part("neckband", band, ((-.19, -.12, .98), (.19, .26, 1.24)), band_paint, 700, lambda P: .0011 * rib(P, np.arctan2(P[:, 0], -(P[:, 1] - .08)) * .11, .0062), None, .0036, smooth=4, uv=1.2, hide=False))
    return solid


def top_teeshirt():
    """A plain T-shirt that has seen many washes. A: cloth. B: rib at the neck."""
    av = Avatar("Top_TeeShirt", 2048)
    av.title, av.colours = "Tişört", ("#8C9AA0", "#5C6A72")
    av.put_card(tee_parts(av))
    return av


# ================================================================================================ tank top
def top_tanktop():
    """Ribbed vest, tucked in, with yesterday's soup on it. A: cloth. B: the bound edges."""
    av = Avatar("Top_TankTop", 2048)
    av.title, av.colours = "Atlet", ("#E9E3D4", "#E9E3D4")

    def hole(P):
        """Distance to the edge, > 0 on the cloth: armholes and neckline drawn in (x, z)."""
        x, z = X(P), P[:, 2]
        bk = step(.02, .12, P[:, 1])
        arm = polyline(np.stack([x, z], 1), [(.300, .925), (.232, .932), (.196, .965), (.176, 1.015), (.163, 1.070), (.158, 1.200)])[0]
        ins = x < np.interp(z, [.925, .932, .965, 1.015, 1.070, 1.200], [.300, .232, .196, .176, .163, .158])
        arm = np.where(ins | (z < .925), arm, -arm)
        zz = 1.030 + .055 * bk + 3.6 * np.maximum(x - .02, 0) ** 1.75
        return np.minimum(arm, np.where(x < .13, (zz - z) * .62, 9)).astype(F)

    def solid(P):
        x, z = X(P), P[:, 2]
        d = mix(base.skin(P) - F(.0062), smin(base.torso(P) + F(.003), base.legs(P), .035), step(1.02, .90, z))
        d = d - crumple(P, .0080, bell(z, .765, .050) * step(.02, .09, x), (6, 6, 20), 23, rotm(0, 14, 0))
        return d - .55 * trunk_folds(P, 1, 1, 2) - room(P, 1.1)
    def tank(P):
        h = hole(P)
        d = solid(P) - .0030 * step(.0135, .0115, h)                                                # bound edges
        return smax(smax(d, -h, .003), .668 - P[:, 2], .006)
    uu = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - .07)) * F(.235)

    def paint(c):
        P = c.P
        col = fabric(c, 21, .05, 1.06)
        h = hole(P)
        on = step(.0125, .0110, h)
        col = mix(col, col * (.86 + .16 * rib(P, uu(P)))[:, None], 1 - on)
        col = stained(col, P, 9, .6, "#8A5A2E")
        d = np.hypot(P[:, 0] - .045, (P[:, 2] - .835) * .8) + .012 * (vnoise(P, 40, 5) - .5)       # soup
        dr = np.maximum(np.abs(P[:, 0] - .052 - .004 * np.sin(P[:, 2] * 90)) - .0045 - .05 * np.clip(P[:, 2] - .80, 0, .03), np.maximum(P[:, 2] - .83, .762 - P[:, 2]))
        sp = np.maximum(step(.024, .021, d), step(.0015, -.0015, dr)) * (P[:, 1] < .0)
        col = mix(col, col * A(.78, .50, .27), sp * .75)
        col = col * (1 - .30 * bell(P[:, 2], .97, .08) * (P[:, 1] > .1) * bell(P[:, 0], 0, .08) - .22 * step(.045, .0, hole(P)) * step(.13, .17, X(P)) * (P[:, 2] < 1.0))[:, None]
        col = mix(col, DK, bell(h, .0125, .0016) * .7)
        col = mix(col, THR, stitches(h - .0065, P[:, 2] + P[:, 0], .0080, .0010) * .7)
        return tinted(col, 1 - on, on, rough=.92)
    det = lambda P: twill(P, .6) + .0014 * rib(P, uu(P)) * step(.011, .0125, hole(P))
    av.add(Part("tank", tank, ((-.32, -.24, .65), (.32, .34, 1.20)), paint, 6200, det, None, .0046, smooth=4, uv=1.1))
    av.put_card(solid, lift=.0125)
    return av


# ================================================================================================ Koca's vest
def top_vest():
    """Koca's suit from the belt up: sleeves torn off, zip open over a grey undershirt, chain with a padlock. A: suit. B: undershirt."""
    av = Avatar("Top_Vest", 2048)
    av.title, av.colours = "Kolsuz Tulum", ("#C2601F", "#B9B2A2")
    skin_ = base.skin
    neck_z = lambda P: 1.050 - .050 * bell(P[:, 0], 0, .085) - P[:, 2]                             # > 0 below the undershirt's neckline
    edge = lambda z: np.interp(z, [.64, .69, .76, .86, .96, 1.06, 1.12, 1.20], [0, .006, .034, .074, .100, .108, .106, .100]).astype(F)

    def solid(P):
        z, x = P[:, 2], X(P)
        d = smin(smin(base.torso(P) - F(.003), base.sleeve(P, 1.06), .040), base.legs(P), .035)
        d = d - crumple(P, .0110, bell(z, .775, .060) * step(.05, .12, x), (5, 5, 20), 3, rotm(0, 14, 0))                              # pushed up by the belt
        d = d - crumple(P, .0080, step(.12, .20, x) * step(.88, .96, z) * step(.28, .22, x), (7, 7, 15), 9, rotm(0, 38, 0))
        return d - .6 * trunk_folds(P, .5, 1, 3) - room(P)
    AY, AZ = .106, 1.040
    ah = lambda P: np.arctan2(P[:, 1] - AY, P[:, 2] - AZ)

    def torn(P):
        """> 0 on the cloth: a ragged edge round each arm."""
        a = ah(P)
        jag = .022 * (ridged(np.stack([a * .17, np.sign(P[:, 0]) * .1, 0 * a], 1), 26, 6) - .5) + .012 * (vnoise(P, 75, 4) - .5)
        return .266 + jag - X(P)

    def suit(P):
        x, z = X(P), P[:, 2]
        d = smax(solid(P), -np.maximum(x - edge(z), P[:, 1] - .03), .008)
        d = smax(d, -cone(P, (0, .090, 1.14), (0, .03, 1.44), .104, .176), .008)
        d = smax(smax(d, np.where(z > .90, -torn(P), -9).astype(F), .004), .668 - z, .008)
        return hollow(P, np.maximum(d, -(np.minimum(skin_(P), base.legs(P) + F(.010)) - F(.0105))), np.maximum(.205 - x, .90 - z), .0085)
    SEAM = Seams(line_x(0, lambda P: (P[:, 1] > .1) & (P[:, 2] < 1.03)), path_xz([(0, 1.030), (.29, 1.030)], 1, True), path_xz([(.300, 1.010), (.205, 1.005), (.120, 1.020)], -1, True),
                 lambda P: (np.where((X(P) > .16) & (P[:, 2] > .69) & (P[:, 2] < .94), P[:, 1] - .070, 9).astype(F), P[:, 2]),
                 lambda P: (np.where((P[:, 1] < .02) & (P[:, 2] > .70), X(P) - edge(P[:, 2]) - .024, 9).astype(F), P[:, 2]))

    def paint(c):
        P = c.P
        col, d = wool(c, 1)
        col = SEAM.paint(col, c, DK, THR)
        on = P[:, 2] > .90
        tr = step(.013, .001, torn(P)) * on
        w = tr * step(.35, .65, vnoise(P, (300, 60, 60), 3)) * .8                                  # torn: pale threads
        col = mix(col, LT, tr * .6)
        col = mix(col, hexc("#EADFC8"), w)
        col = col * (1 - .42 * sweat(P))[:, None]
        return tinted(col, 1 - w, rough=.87)
    det = lambda P: twill(P) + SEAM.detail(P)

    def vest(P):
        """The undershirt; over its neckline it is skin with hair on it, a hair's breadth over the body's own skin."""
        on, z = step(-.003, .004, neck_z(P)), P[:, 2]
        d = skin_(P) - (F(.0080) + room(P, .7)) * on - (1 - on) * np.interp(z, [1.00, 1.13, 1.165, 1.18], [.0030, .0030, -.0010, -.0030]).astype(F)
        d = d - crumple(P, .0045, bell(z, .86, .09), (7, 7, 22), 21) * step(.0, .02, neck_z(P))
        lo = np.where(P[:, 1] > .06, .885, .70).astype(F)
        return np.maximum(np.maximum(d, X(P) - np.interp(z, [.90, .95, 1.02, 1.06], [.262, .252, .200, .150])), np.maximum(np.maximum(lo - z, z - 1.172), P[:, 1] - .235))

    def vest_paint(c):
        P = c.P
        on = step(-.002, .002, neck_z(P))
        w = fabric(c, 4, .10)
        w = w * (.84 + .18 * rib(P, P[:, 0]))[:, None]
        w = stained(w, P, 12, .8, "#8A5A2E")
        w = mix(w, hexc("#8E8167"), stitches(neck_z(P) - .014, P[:, 0], .008, .0012) * .7)
        hr = step(.74, .92, ridged(P + .02 * (vnoise(P, 30, 5)[:, None] - .5), (150, 60, 90), 18)) * bell(P[:, 0], 0, .075) * step(1.150, 1.090, P[:, 2]) * (P[:, 1] < .06)
        s = mix(T.skin(c, SK, 3), hexc("#3A2A20"), hr * .60)
        c.skin = c.skin * (1 - on)
        return tinted(mix(s, w, on), 0, on, rough=mix(F(.52), F(.9), on))
    vdet = lambda P: step(-.002, .002, neck_z(P)) * (.0011 * rib(P, P[:, 0]) + .0020 * step(.017, .014, neck_z(P)))
    lay = lambda P: np.minimum(vest(P), skin_(P))
    NK = [(.106, 1.180), (.098, 1.120), (.078, 1.060), (.046, 1.004), (.012, .980)]
    path = curve(on_front(lay, NK + [(-x, z) for x, z in NK[::-1]], .0095), 10)
    s_ = np.concatenate([[0], np.cumsum(norm(np.diff(path, axis=0)))])
    nL = int(s_[-1] / .0165)
    LK = [np.array([np.interp((i + .5) / nL * s_[-1], s_, path[:, k]) for k in range(3)], F) for i in range(nL)]
    FR = []
    for i, k in enumerate(LK):
        n = grad(lay, k[None], .01)[0]
        b_ = basis(n, LK[min(i + 1, nL - 1)] - LK[max(i - 1, 0)])
        FR.append(np.stack([b_[:, 1], -b_[:, 0], b_[:, 2]], 1) if i % 2 else b_)

    def links(P):
        d = np.full(len(P), 9, F)
        for k, b_ in zip(LK, FR):
            m = np.where(norm(P - k) < .030)[0]
            if len(m):
                q = (P[m] - k) @ b_
                q = np.stack([q[:, 0], np.clip(np.abs(q[:, 2]) - .0045, 0, None) * np.sign(q[:, 2]), q[:, 1]], 1)
                d[m] = np.minimum(d[m], np.hypot(np.hypot(q[:, 0], q[:, 1]) - F(.0074), q[:, 2]) - F(.0031))
        return d
    KC, KN = front(lay, 0, .934)
    KB = basis(KN) @ rotm(0, 7, 0)
    kq = lambda P: (P - KC - KN * F(.018)) @ KB

    def padlock(P):
        q = kq(P)
        d = box(q, (0, 0, 0), (.030, .0125, .026), .007)
        return np.minimum(d, np.maximum(torus(np.stack([q[:, 0], np.where(q[:, 2] > .034, q[:, 2] - .034, 0), q[:, 1]], 1), (0, 0, 0), .0185, .0050), .010 - q[:, 2]))

    def lock_paint(c):
        q = kq(c.P)
        m = T.metal(c, hexc("#B58A3E"), hexc("#5A3F18"), hexc("#EBCB82"), 5, .34)
        k = np.minimum(np.hypot(q[:, 0], q[:, 2] - .003) - .0050, np.maximum(np.abs(q[:, 0]) - .0022, np.abs(q[:, 2] + .006) - .0085))
        col = mix(m["col"], hexc("#17110B"), step(.0008, -.0005, k) * (q[:, 1] > 0))
        col = mix(col, hexc("#5A3F18"), bell(np.maximum(np.abs(q[:, 0]) - .024, np.abs(q[:, 2]) - .020), 0, .0014) * .6)
        s = T.metal(c, **T.STEEL)
        return dict(col=np.where((q[:, 2] > .0265)[:, None], s["col"], col), rough=m["rough"], metal=.85)

    def ring_(s):
        def g(t):
            a = TAU * t
            i = np.linspace(-.05, .05, 60)
            v = np.stack([np.full(60, s * .262), AY + (.082 + i) * math.sin(a), AZ + (.082 + i) * math.cos(a)], 1).astype(F)
            j = np.where(solid(v) > 0)[0]
            return v[j[0] if len(j) else -1], (s, .3 * math.sin(a), .3 * math.cos(a))
        return g
    TH = [threads(ring_(s), 17, 4 + s, (.010, .034), .0014) for s in (1, -1)]
    av.add(Part("vest", vest, ((-.28, -.20, .69), (.28, .25, 1.19)), vest_paint, 1500, vdet, None, .0050, smooth=4))
    av.add(Part("suit", suit, ((-.32, -.24, .65), (.32, .34, 1.22)), paint, 3500, det, None, .0048, smooth=4, uv=1.1))
    clb = lambda P: smin(base.torso(P) - F(.003), base.sleeve(P, 1.06), .04)
    col0 = collar(clb, (.116, .126), ((.092, 1.204), (.138, 1.194), (.206, 1.090), (.172, 1.010), (.110, 1.052), (.092, 1.120)), 1.178, .032, by=.05, lift=.0110, half=.0066, tip=.05)

    def coll_paint(c):
        col, d = wool(c, 5)
        return tinted(col, 1, rough=.87)
    av.add(Part("collar", lambda P: smax(col0(P), np.where(P[:, 1] > .05, X(P) - .175, -1).astype(F), .012), ((-.26, -.20, .97), (.26, .30, 1.26)), coll_paint, 750, lambda P: twill(P), None, .0042, smooth=4, uv=1.1))
    zf, zp = zipper(solid, edge, .70, 1.06)
    PK = [(-.196, .930), (-.112, .926), (-.110, .862), (-.128, .846), (-.176, .850), (-.194, .866)]
    PF = [(-.200, .944), (-.108, .939), (-.110, .912), (-.154, .896), (-.198, .916)]
    P0, PN = front(solid, -.142, .945)
    SB = basis(PN, (.10, 0, 1))

    def spoon(P):
        q = (P - P0 - PN * F(.0085)) @ SB
        d = smax(ell(q, (0, .004, .042), (.0175, .0085, .025)), -ell(q, (0, .012, .042), (.0140, .0085, .020)), .002)
        return smin(d, cone(q, (0, .001, .022), (0, 0, -.045), .0042, .0050), .006)
    T.many(av, "pocket", tinted_pocket(solid, PK, PF, bulge=.006, seed=5) + [(spoon, lambda c: T.metal(c, **T.STEEL))], ((-.23, -.26, .82), (-.08, .0, 1.03)), 700, None, .0032, cast=False, uv=1.3)
    T.many(av, "chain", [(links, lambda c: T.metal(c, **T.STEEL)), (padlock, lock_paint), (zf, zp)], ((-.14, -.26, .69), (.14, .06, 1.20)), 1250, None, .0026, cast=False, hide=False, uv=1.0)
    T.many(av, "threads", [(TH[i], lambda c: tinted(hexc("#E4D9C2") * (.8 + .3 * vnoise(c.P, 60, 3))[:, None], .4, rough=.9)) for i in (0, 1)], ((-.33, -.05, .90), (.33, .26, 1.18)), 420, None, .0024, cast=False, hide=False)
    av.put_card(solid, .165, .945, roll=-3)
    return av


# ================================================================================================ hoodie
def top_hoodie():
    """Thick hooded sweatshirt with a pouch, the hood lies on the shoulders. A: cloth. B: ribs, cords and the inside of the hood."""
    av = Avatar("Top_Hoodie", 2048)
    av.title, av.colours = "Kapüşonlu", ("#6F7F6A", "#4C5648")
    END, HEM, CW = .650, .562, .046

    def trunk_(P):
        return smin(blouson(P) - F(.004) * step(.66, .74, P[:, 2]), sleeve_long(P, .0060, END, 1.15, 5, .0215, CW), .050)

    def solid(P):
        z = P[:, 2]
        d = trunk_(P) - trunk_folds(P, 1.15, 1.15, 8, -1) * step(.625, .66, z) - room(P, .7)
        return over_body(P, d - crumple(P, .0085, bell(z, .672, .030), (13, 13, 9), 19), .0125)
    ring = curve([(0, -.050, 1.098, .0170), (.052, -.040, 1.122, .0200), (.100, .000, 1.160, .0235), (.128, .070, 1.186, .0280), (.112, .150, 1.192, .0330), (.060, .206, 1.182, .0360), (0, .222, 1.176, .0370)], 5)

    def hood(P):
        """A thick roll round the neck and the empty bag of it on the back."""
        q = mx(P)
        d = chain(q, ring[:, :3], ring[:, 3], .010)
        bag = smin(ell(P, (0, .222, 1.112), (.128, .066, .086)), ell(P, (0, .268, 1.030), (.074, .036, .070)), .05)
        d = smin(d, smax(bag, -ell(P, (0, .150, 1.235), (.105, .070, .072)), .012), .022)
        d = d - .0060 * T.fold(q[:, 0] - .050 - .35 * (P[:, 2] - 1.08) + .010 * (vnoise(P, 14, 3) - .5), .011) * step(.17, .22, P[:, 1]) - crumple(P, .0060, step(.12, .18, P[:, 1]), (8, 8, 15), 4, rotm(0, 20, 0))
        d = smax(d, -(np.minimum(base.neck(P), base.skin(P)) - F(.0060)), .004)
        return d

    def body_(P):
        x, z = X(P), P[:, 2]
        d = smax(smax(solid(P), HEM - z, .006), -nk(P, .090, .120), .004)
        return hollow(P, hollow(P, d, z - HEM - .050, .012), END - .045 - x, .0105)
    ang = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - .07)) * F(.262)
    HB = .624
    on_rib = lambda P: np.where(P[:, 2] < .70, HB - P[:, 2], X(P) - (END - CW)).astype(F)          # > 0 on hem and cuffs
    SEAM = top_seams(yoke=0, extra=(lambda P: (np.where((P[:, 2] < .70) | (X(P) > .5), on_rib(P), 9).astype(F), ang(P) + arm_uv(P)[0] * .06),))

    def ribs(P):
        return rib(P, np.where(P[:, 2] < .70, ang(P), arm_uv(P)[0] * F(.060)), .0092)

    def paint(c):
        P = c.P
        col = fabric(c, 31, .03, 1.0)
        pill = step(.80, .92, vnoise(P, 210, 7)) * step(.45, .7, fbm(P, 9, 2, 8))                  # pilling
        col = mix(col, LT, pill * .30)
        col = mix(col, SEAM.paint(col, c, DK, THR), .8)
        r = step(-.001, .001, on_rib(P))
        col = mix(col, col * (.74 + .34 * ribs(P))[:, None], r)
        col = stained(col, P, 21, .35) * (1 - .20 * sweat(P))[:, None]
        return tinted(col, 1 - r, r, rough=.95)
    det = lambda P: .0011 * (fbm(P, (90, 90, 90), 3, 5) - .5) + .0020 * (fbm(P, (26, 26, 40), 3, 5) - .5) + SEAM.detail(P) + .0022 * ribs(P) * step(-.001, .001, on_rib(P))
    av.add(Part("body", body_, ((-.68, -.28, .54), (.68, .36, 1.22)), paint, 5000, det, None, .0054, smooth=4, uv=1.1))
    line = lambda P: ell(P, (0, .118, 1.250), (.122, .112, .088))                                    # < 0: the lining

    def hood_paint(c):
        P = c.P
        col = fabric(c, 33, .03)
        col = mix(col, LT, step(.80, .92, vnoise(P, 210, 7)) * step(.45, .7, fbm(P, 9, 2, 8)) * .30)
        i = step(.004, -.004, line(P))
        sm = np.where((P[:, 1] > .2) & (i < .5), P[:, 0], 9).astype(F)
        col = mix(col, DK, bell(sm, 0, .0018) * .7)
        col = mix(col, THR, stitches(np.abs(sm) - .0062, P[:, 2], .0092, .0011) * .5)
        col = mix(col, THR, stitches(line(P) - .013, P[:, 0] + P[:, 1], .0092, .0011) * .6)
        return tinted(mix(col, col * .86, i), 1 - i, i, rough=.95)
    av.add(Part("hood", hood, ((-.19, -.09, .93), (.19, .33, 1.24)), hood_paint, 1500, lambda P: .0011 * (fbm(P, 90, 3, 5) - .5) + .0018 * (fbm(P, 26, 3, 6) - .5), None, .0046, smooth=6, uv=1.1))
    PCH = [(-.112, .812), (.112, .812), (.168, .706), (.166, .650), (-.166, .650), (-.168, .706)]
    rg = poly_xz_(PCH)
    puffy = lambda P: solid(P) - F(.012) * bell(P[:, 0], 0, .11) * bell(P[:, 2], .715, .055)
    pouch = sheet(puffy, rg, .0070, .0065, .005)

    def pouch_paint(c):
        P = c.P
        d = rg(P)
        col = mix(fabric(c, 35, .05), LT, step(.80, .92, vnoise(P, 210, 7)) * .2)
        o = np.minimum(np.abs(X(P) * .885 + P[:, 2] * .465 - .4767), 9)                            # the slanted openings
        slant = (P[:, 2] > .706)
        col = mix(col, THR, stitches(d + .0060, P[:, 0] + P[:, 2], .0092, .0011) * .8 + stitches(d + .0125, P[:, 0] + P[:, 2], .0092, .0011) * .6)
        col = mix(col, DK * .8, bell(d, .0005, .0020) * .75 + bell(o, 0, .003) * slant * .3)
        return tinted(stained(col, P, 27, .5), 1, rough=.95)
    CD = []
    for s in (1, -1):                                                                               # two cords with knots
        pts = on_front(lambda P: np.minimum(solid(P), hood(P)), [(s * .034, 1.094), (s * .042, 1.040), (s * .040 + .004, .985), (s * .046, .935 - .012 * s)], .0050)
        CD.append(pts)
    cords = lambda P: np.minimum.reduce([np.minimum(chain(P, curve(p, 5), [.0046] * len(curve(p, 5))), ell(P, p[-1], (.0085, .0080, .0120))) for p in CD])

    def cord_paint(c):
        col = GREY * (.80 + .35 * np.abs(np.sin((c.P[:, 2] + c.P[:, 0]) * F(TAU / .011))))[:, None]
        return tinted(col, 0, 1, rough=.9)
    T.many(av, "pouch", [(pouch, pouch_paint), (cords, cord_paint)], ((-.19, -.28, .62), (.19, .0, 1.12)), 1000, None, .0036, cast=False, uv=1.2, hide=False)
    av.put_card(solid, lift=.0125)
    return av


# ================================================================================================ checked work shirt
def checks(P, u, v, p=.070):
    """Woven check in two tones: (weight of the dark one 0..1, light threads 0..1)."""
    tw = .5 + .5 * np.sin((u + v) * F(TAU / .0046))
    fu, fv = (u / F(p)) % 1, (v / F(p)) % 1
    bu, bv = (step(.255, .235, np.abs(f_ - .5)) for f_ in (fu, fv))
    s = np.clip(bu * (.40 + .24 * tw) + bv * (.40 + .24 * (1 - tw)), 0, 1)
    ln = 0
    for f_, t in ((fu, tw), (fv, 1 - tw)):
        ln = np.maximum(ln, step(.030, .020, np.abs((f_ + .5) % 1 - .5)) * (.55 + .45 * t))
    return s, ln


def top_workshirt():
    """Checked flannel shirt, sleeves rolled up, open over a white undershirt, tucked in. A: ground. B: dark bands."""
    av = Avatar("Top_WorkShirt", 2048)
    av.title, av.colours = "Ekose Gömlek", ("#A8382C", "#3A2A2C")
    edge = lambda z: np.interp(z, [.60, .930, .975, 1.03, 1.10, 1.20], [0, 0, .018, .042, .064, .092]).astype(F)

    def solid(P):
        z, x = P[:, 2], X(P)
        d = smin(smin(base.torso(P), base.sleeve(P), .040), base.legs(P), .035)
        d = d - crumple(P, .0095, bell(z, .772, .050) * step(.02, .08, x), (6, 6, 20), 43, rotm(0, 14, 0))
        d = d - crumple(P, .0060, step(.24, .29, x) * step(.43, .38, x) * (z > .85), (18, 8, 8), 45)
        return over_body(P, d - trunk_folds(P, .55, 1.1, 14, -1) - room(P))
    plk = lambda P: np.maximum(np.abs(P[:, 0] + .004) - .020, np.maximum(P[:, 1] - .02, P[:, 2] - .965))

    def flannel(c, seed, u, v):
        P = c.P
        a = fabric(c, seed, .05)
        s, ln = checks(P, u, v)
        a = a * (1 + .10 * (vnoise(P, 260, 3) - .5))[:, None]                                       # nap
        return a, s * (1 - ln), ln * .85

    def cloth_(c, seed, u, v, draw=None):
        col, s, ln = flannel(c, seed, u, v)
        col = mix(col, hexc("#E4D8BE"), ln)
        if draw is not None:
            col = draw(col)
        return tinted(col, 1 - ln, s, rough=.93)                                                    # the bands darken the ground

    def shirt(P):
        x, z = X(P), P[:, 2]
        d = solid(P) - .0028 * step(.0015, -.0015, plk(P))
        d = smax(d, -np.maximum(x - edge(z), P[:, 1] - .03), .005)
        d = smax(d, -cone(P, (0, .090, 1.14), (0, .03, 1.44), .098, .170), .008)
        d = smax(smax(d, x - .459, .006), .668 - z, .008)
        inside = np.minimum(np.maximum(base.skin(P), np.maximum(x - .17, .90 - z)), np.maximum(base.arm(P), .40 - x)) - F(.0045)          # only what an opening shows
        return smin(np.maximum(d, -inside), rolled(P), .004)
    SEAM = top_seams(extra=())

    def paint(c):
        P = c.P
        u, v, _ = cut(P)
        r, a, y, z = s_ax(P)
        x = X(P)
        on = (rolled(P) < .004) * (P[:, 2] > .93)

        def draw(col):
            col = mix(col, SEAM.paint(col, c, DK, THR), .8)
            col = mix(col, DK, bell(plk(P), .001, .0018) * .6)
            col = mix(col, THR, stitches(plk(P) + .006, P[:, 2], .0092, .0011) * .7)
            col = mix(col, LT, on * .25 * fbm(P, 40, 2, 3))                                         # the pale wrong side of the cloth
            col = mix(col, THR, stitches(np.abs(x - .459) - .021, a * .08, .0092, .0011) * on * .8)
            return stained(col, P, 33, .4) * (1 - .30 * sweat(P))[:, None]
        return cloth_(c, 41, u, np.where(on, v + .021, v), draw)
    av.add(Part("shirt", shirt, ((-.52, -.24, .65), (.52, .34, 1.22)), paint, 5000, lambda P: twill(P) + SEAM.detail(P), None, .0050, smooth=4, uv=1.1))
    neck_z = lambda P: 1.100 - .030 * bell(P[:, 0], 0, .08) - P[:, 2]

    def under(P):
        d = base.skin(P) - F(.0062) - .003 * bell(neck_z(P), .008, .007) - crumple(P, .0040, bell(P[:, 2], 1.0, .07), (8, 8, 20), 21) * step(.0, .02, neck_z(P))
        return np.maximum(np.maximum(smax(d, -neck_z(P), .004), X(P) - .15), np.maximum(P[:, 1] - .16, .86 - P[:, 2]))

    def under_paint(c):
        P = c.P
        w = fabric(c, 4, .04, 1.0) * A(1.04, 1.01, .94)
        w = w * (.88 + .13 * rib(P, P[:, 0], .0070))[:, None]
        return dict(col=mix(w, hexc("#8E8167"), stitches(neck_z(P) - .015, P[:, 0], .008, .0012) * .7), rough=.92, M=np.zeros((len(P), 3), F))
    av.add(Part("under", under, ((-.17, -.20, .85), (.17, .18, 1.17)), under_paint, 800, lambda P: twill(P, .6) + .0010 * rib(P, P[:, 0], .0070), None, .0045, smooth=4))
    clb = lambda P: smin(base.torso(P), base.sleeve(P), .04)
    col0 = collar(clb, (.112, .122), ((.074, 1.206), (.128, 1.196), (.164, 1.120), (.128, 1.030), (.060, 1.090), (.066, 1.156)), 1.176, .028, by=.05, lift=.0100, half=.0062)

    def coll_paint(c):
        P = c.P
        return cloth_(c, 44, P[:, 0] + .02, P[:, 2] + .5 * P[:, 1])
    av.add(Part("collar", lambda P: smax(col0(P), np.where(P[:, 1] > .05, X(P) - .165, -1).astype(F), .012), ((-.24, -.20, .98), (.24, .30, 1.26)), coll_paint, 850, lambda P: twill(P), None, .0042, smooth=4, uv=1.1))
    PK = [(-.182, .962), (-.082, .958), (-.080, .884), (-.096, .866), (-.166, .870), (-.180, .888)]
    PF = [(-.186, .980), (-.078, .976), (-.080, .946), (-.131, .928), (-.184, .950)]
    it = []
    for i, ((sd, _), o) in enumerate(zip(pocket(solid, PK, PF, bulge=.007), (PK, PF, None))):
        if o is None:
            it.append((sd, lambda c: dict(col=mix(hexc("#D8CDB4"), hexc("#8A7E66"), step(.5, .2, c.edge) * .4), rough=.4)))
            continue
        rg = poly_xz_(o)

        def pk_paint(c, rg=rg, i=i):
            P = c.P
            d = rg(P)
            return cloth_(c, 46 + i, P[:, 0] + .011 + .02 * i, P[:, 2] + .017, lambda col: mix(mix(col, THREAD_, stitches(d + .0055, P[:, 0] + P[:, 2], .0092, .0011) * .8), DK, bell(d, .001, .0015) * .5))
        it.append((sd, pk_paint))
    front_ = lambda P: solid(P) - F(.0028)
    T.many(av, "bits", it + buttons(front_, (.915, .840, .762), -.004, col="#CFC4AC", light="#F0E8D6"), ((-.22, -.25, .73), (.03, .0, 1.01)), 900, None, .0030, cast=False, uv=1.3, hide=False)
    av.put_card(solid)
    return av


# ================================================================================================ quilted vest
def top_puffer():
    """Quilted sleeveless jacket, half zipped, over a long-sleeved shirt. A: jacket. B: shirt."""
    av = Avatar("Top_Puffer", 2048)
    av.title, av.colours = "Şişme Yelek", ("#4E6151", "#8E4A34")
    END, HEM, PT = .650, .572, .0590
    edge = lambda z: np.interp(z, [.50, .900, .95, 1.02, 1.10, 1.24], [.001, .001, .016, .036, .052, .062]).astype(F)
    tube = lambda P: np.abs(np.sin((P[:, 2] - HEM + .004 * (vnoise(P, 9, 6) - .5)) * F(math.pi / PT)))      # 0 in a seam, 1 on top of a pad
    lay = lambda P: np.minimum(hang(P) + .004, base.torso(P) - .004)

    def plain(P):
        d = smin(lay(P), base.sleeve(P, 1.10), .045)
        d = smax(d, lay(P) - F(.020) - F(.10) * step(.95, 1.04, P[:, 2]), .012)                     # nothing sticks out under the arms
        return over_body(P, d, .018) - F(.008)

    def solid(P):
        t = tube(P) * step(.004, -.030, armhole(P))
        ang = np.arctan2(P[:, 0], -(P[:, 1] - .07))
        puck = .0040 * (vnoise(np.stack([ang * .25, 0 * ang, P[:, 2] * .35], 1), (58, 1, 30), 4) - .5) * (1 - t) - .0045 * (vnoise(P, (16, 16, 24), 9) - .5) * t      # the thread gathers the cloth
        return plain(P) - F(.0165) * t ** .62 + puck

    def neck_(P):
        return cone(P, (0, .094, 1.06), (0, .068, 1.30), .112, .121)

    def coll(P):
        """Standing collar of two pads."""
        z = P[:, 2] - .10 * np.clip(P[:, 1] - .08, -.08, .2)
        t = np.abs(np.sin((z - 1.190) * F(math.pi / .046)))
        d = smax(np.abs(neck_(P) - .003) - .0085 - .0075 * t ** .6, z - 1.190, .012)
        return np.maximum(d, 1.075 - z)

    def jacket(P):
        x, z = X(P), P[:, 2]
        d = smax(solid(P), armhole(P) + .002, .016)
        d = smax(d, -(neck_(P) - .006), .010)
        d = smin(d, coll(P), .010)
        d = smax(d, -np.maximum(x - edge(z), P[:, 1] - .03), .012)
        d = smax(d, HEM - z, .008)
        return hollow(P, d, z - HEM - .055, .014)

    def paint(c):
        P = c.P
        col = fabric(c, 51, .03, 1.02, wear=.7)
        t = tube(P)
        up = (neck_(P) < .030) * (P[:, 2] > 1.10)
        sm = np.where(up > 0, 9, np.arcsin(np.clip(t, 0, 1)) * F(PT / math.pi)).astype(F)
        ang = np.arctan2(P[:, 0], -(P[:, 1] - .07)) * F(.27)
        col = mix(col, DK, bell(sm, 0, .0030) * .70)
        col = mix(col, THR, stitches(sm, ang, .0085, .0010) * .7)
        col = mix(col, LT, step(.80, 1.0, t) * .16 * step(.35, .7, vnoise(P, 30, 8)))
        z0 = np.where((P[:, 1] < .03) & (P[:, 2] > .55), X(P) - edge(P[:, 2]) - .017, 9).astype(F)
        col = mix(col, DK, bell(z0, 0, .0016) * .6)
        col = mix(col, THR, stitches(z0 - .004, P[:, 2], .0085, .0010) * .7)
        ah = np.where(P[:, 2] > .90, armhole(P) + .016, 9).astype(F)
        col = mix(col, DK, bell(ah, 0, .0016) * .6 * (up < 1))
        # a cut mended with tape
        q = np.stack([(P[:, 0] + .150) * .94 + (P[:, 2] - .742) * .34, (P[:, 2] - .742) * .94 - (P[:, 0] + .150) * .34], 1)
        tp = np.maximum(np.maximum(np.abs(q[:, 0]) - .036, np.abs(q[:, 1]) - .0135) + .0012 * (vnoise(P, 220, 3) - .5), P[:, 1])
        on = step(.0008, -.0008, tp)
        col = mix(col, DK, bell(tp, .001, .002) * .6)
        tc = mix(hexc("#A9A8A2"), hexc("#7C7A74"), fbm(P, (60, 60, 20), 3, 6)) * (1 + .08 * np.sin(q[:, 0] * 2400))[:, None]
        return tinted(mix(col, tc, on), 1 - on, rough=mix(F(.50), F(.42), on))

    def rel(P):
        t = tube(P)
        a = np.arctan2(P[:, 0], -(P[:, 1] - .07)) * F(.27)
        cr = ridged(np.stack([a, 0 * a, P[:, 2]], 1), (75, 1, 26), 7) ** 3 * (1 - t) ** .5                 # small puckers running into each seam
        return .0012 * (fbm(P, (34, 34, 34), 3, 5) - .5) + .0016 * cr
    av.add(Part("jacket", jacket, ((-.36, -.28, .55), (.36, .37, 1.25)), paint, 4700, rel, None, .0050, smooth=4, uv=1.05))
    zf, zp = zipper(plain, edge, .585, 1.155)
    P0, PN = front(solid, 0, .915)
    PB = basis(PN)
    pull = lambda P: (lambda q: np.minimum(box(q, (0, .001, .004), (.0125, .0085, .0135), .005), np.maximum(box(q, (.002, .007, -.030), (.0100, .0030, .0230), .004), .0050 - np.hypot(q[:, 0] - .002, q[:, 2] + .043))))((P - P0 - PN * F(.002)) @ PB)
    zf2 = lambda P: np.maximum(np.maximum(np.abs(X(P) - edge(P[:, 2]) - .0010) - .0060, np.abs(plain(P) + .006) - .0060), np.maximum(P[:, 1] + .02, np.maximum(P[:, 2] - 1.10, .580 - P[:, 2])))
    T.many(av, "zipper", [(zf2, zp), (pull, lambda c: T.metal(c, *METAL, 2, .4))], ((-.09, -.27, .57), (.09, .02, 1.16)), 420, None, .0030, uv=1.0, hide=False, cast=False)
    PK = []
    for s in (1, -1):                                                                               # welted pockets
        a, b = np.array([s * .125, .735]), np.array([s * .165, .660])
        p2 = on_front(solid, [tuple(a + (b - a) * t) for t in (0, .33, .67, 1.)], .0010)
        PK.append(lambda P, p2=p2: chain(P, p2, [.0085] * 4, .004))
    T.many(av, "welts", [(f, lambda c: tinted(fabric(c, 53, .03, .82, wear=.6), 1, rough=.55)) for f in PK], ((-.20, -.26, .62), (.20, .0, .77)), 260, None, .0036, cast=False, hide=False)

    def shirt_solid(P):
        d = at_neck(P, base.torso(P), nk(P), .10)
        return over_body(P, smin(d, sleeve_long(P, .0045, END, 1.1, 13, .0195), .042) - .6 * trunk_folds(P, 1, 1, 7))

    def shirt(P):
        x, z = X(P), P[:, 2]
        d = smax(smax(shirt_solid(P), -nk(P), .003), .86 - z, .004)
        return hollow(P, d, END - .050 - x, .0065)

    def shirt_paint(c):
        P = c.P
        col = fabric(c, 55, .05)
        a, r, x = arm_uv(P)
        col = mix(col, THR, stitches(x - END + .042, a * .06, .0085, .0010) * .7)
        col = mix(col, DK, bell(x, END - .042 - .004, .0020) * .5)
        b = step(.0225, .0215, nk(P)) * (P[:, 2] > .95)
        a2 = np.arctan2(P[:, 0], -(P[:, 1] - .08))
        col = mix(col, col * (.80 + .28 * rib(P, a2 * .11, .0062))[:, None], b)
        col = mix(col, DK, bell(nk(P), .0225, .0018) * .6)
        # leather patches on the elbows
        q = base.axes(P) - A(.004, 0, 0)
        e = np.hypot(q[:, 0] / 1.35, np.arctan2(q[:, 1], -q[:, 2] - .35 * np.abs(q[:, 1])) * .055 + .012) - .034
        e = np.where((x > .38) & (x < .55), e, 9).astype(F)
        on = step(.0008, -.0008, e)
        lc = leather(c, hexc("#4A3222"), hexc("#8A6442"), 5)
        lc = mix(lc, hexc("#D8C09A"), stitches(e + .0050, np.arctan2(q[:, 0], q[:, 1]) * .04, .0085, .0011) * .85)
        col = mix(mix(col, DK, bell(e, .001, .002) * .6), lc, on)
        return tinted(stained(col, P, 23, .3), 0, 1 - on, rough=mix(F(.92), F(.6), on))
    av.add(Part("shirt", shirt, ((-.68, -.16, .85), (.68, .30, 1.22)), shirt_paint, 2700, lambda P: twill(P, .9), None, .0050, smooth=4, uv=1.15))
    av.put_card(plain, lift=.026)
    return av


# ================================================================================================ denim
RUST = hexc("#C68A40")                                                                              # the orange thread of jeans


def denim(c, seed=0, tone=1.0, worn=0.):
    """Tintable denim: pale weft between dark warp, bleached where it is rubbed (worn: 0..1 per point)."""
    P = c.P
    col = fabric(c, seed, .03, .98 * tone, wear=.8)
    w = vnoise(P @ rotm(0, 32, 45), (620, 620, 95), seed + 21) - .5 + .6 * (vnoise(P, (900, 900, 240), seed + 22) - .5)
    col = col * (1 + .30 * w)[:, None]
    col = mix(col, LT, np.clip(worn, 0, 1) * (.45 + .5 * step(.3, .7, vnoise(P, (300, 300, 90), seed + 23))))
    return mix(col, LT, np.clip(c.edge, 0, 1) * .35)


def top_overalls():
    """Denim bib with crossed straps over a T-shirt; its waist hangs over any trousers, meant for the jeans. A: denim. B: T-shirt."""
    av = Avatar("Top_Overalls", 2048)
    av.title, av.colours = "Salopet Üstü", ("#4A6A92", "#D9CDB2")
    tee = tee_parts(av, True, 2700, False, .418, 4)
    for p in av.parts:                                                                             # the T-shirt takes the second colour here
        p.paint = (lambda f: lambda c: (lambda r: dict(r, M=r["M"][:, [1, 0, 2]]))(f(c)))(p.paint)
    HEM = .578
    FR = [(-.3, 1.004), (.106, 1.004), (.114, .960), (.124, .895), (.152, .830), (.200, .790), (.260, .775), (.42, .770), (.42, .3), (-.3, .3)]
    BK = [(-.3, .872), (.050, .868), (.110, .830), (.180, .790), (.260, .775), (.42, .770), (.42, .3), (-.3, .3)]
    lay = lambda P: np.minimum(hang(P) + .002, base.torso(P) - F(.0125)) - F(.0030) * bell(P[:, 2], .60, .02)

    def reg(P):
        U = np.stack([X(P), P[:, 2]], 1)
        f, b = polygon(U, FR), polygon(U, BK)
        return np.where(P[:, 1] < .07, f, b).astype(F)

    def solid(P):
        d = lay(P) - .8 * trunk_folds(P, 1.1, .5, 17, 1, .0045) - room(P)
        return np.minimum(d, tee(P) - .0045 * step(.95, .85, P[:, 2]) - .0065)

    def bib(P):
        d = smax(solid(P), reg(P), .006)
        d = smax(d, HEM - P[:, 2], .005)
        return hollow(P, d, P[:, 2] - HEM - .050, .009)
    both = lambda P: np.minimum(tee(P), np.maximum(solid(P), reg(P)))
    seam = Seams(lambda P: (np.where(X(P) > .2, P[:, 1] - .070, 9).astype(F), P[:, 2]), line_x(0, lambda P: (P[:, 1] > .1)),
                 lambda P: (np.where((P[:, 1] < .07) & (P[:, 2] < .85) & (P[:, 2] > .70), P[:, 2] - .775, 9).astype(F), P[:, 0]), line_x(0, lambda P: (P[:, 1] < .0) & (P[:, 2] < .775)))

    def paint(c):
        P = c.P
        d = np.maximum(reg(P), HEM - P[:, 2])
        col = denim(c, 61, worn=.55 * bell(d, 0, .006) + .22 * bell(P[:, 2], .80, .07) * (P[:, 1] < 0))
        col = seam.paint(col, c, DK, RUST)
        t = 0
        for o in (.0065, .0125):
            t = np.maximum(t, stitches(d + F(o), P[:, 0] + P[:, 2], .0092, .0011))
        return tinted(mix(stained(col, P, 63, .4), RUST, t * .85), 1 - t * .85, rough=.88)
    av.add(Part("bib", bib, ((-.36, -.27, .55), (.36, .36, 1.03)), paint, 3000, lambda P: twill(P) + seam.detail(P), None, .0050, smooth=4, uv=1.05))
    # straps over the shoulders, crossed on the back
    PTH = [(.086, 9), (.092, 32), (.097, 60), (.095, 92), (.080, 120), (.046, 146), (.010, 168), (-.036, 190), (-.056, 200)]
    ST = []
    for s in (1, -1):
        pts = [T.ray(both, A(s * x, .085, .945), A(0, -math.cos(math.radians(a)), math.sin(math.radians(a)))) for x, a in PTH]
        ST.append(curve(np.array(pts, F), 5))

    def strap(i):
        C = ST[i]

        def f(P):
            d, _, u, v = T.tube3(P, C)
            up = .0045 * i * step(.10, .04, X(P)) * step(.15, .2, P[:, 1])
            return smax(np.abs(both(P) - F(.0060) - up) - F(.0045), d - F(.0190), .004)

        def g(c):
            d, al, u, v = T.tube3(c.P, C)
            col = denim(c, 64 + i, worn=.5 * bell(d, .019, .004))
            t = stitches(d - .0130, al, .0092, .0011)
            return tinted(mix(col, RUST, t * .85), 1 - t * .85, rough=.88)
        return f, g
    HW = []
    BRASS = (hexc("#B08A48"), hexc("#5A421E"), hexc("#EBCF96"))
    for s in (1, -1):
        p, n = front(both, s * .087, .972)
        Bf = basis(n)

        def buckle(P, p=p, n=n, Bf=Bf):
            q = (P - p - n * F(.0125)) @ Bf
            d = np.maximum(box(q, (0, 0, .016), (.0275, .0034, .0165), .005), -box(q, (0, 0, .018), (.0205, .02, .0095), .003))
            r = np.abs(np.hypot(q[:, 0], q[:, 2] + .014) - .0165) - .0040
            d = np.minimum(d, np.maximum(np.maximum(r, np.abs(q[:, 1]) - .0034), q[:, 2] - .004))
            return np.minimum(d, np.maximum(np.hypot(q[:, 0], q[:, 2] + .012) - .0115, np.abs(q[:, 1] + .003) - .0065))
        HW.append((buckle, lambda c: T.metal(c, *BRASS, 4, .36)))
    PK = [(-.064, .884), (.064, .884), (.066, .806), (.050, .790), (-.050, .790), (-.066, .806)]
    rg = poly_xz_(PK)
    puffy = lambda P: solid(P) - F(.006) * bell(np.hypot(P[:, 0], P[:, 2] - .830), 0, .045)
    pk = sheet(puffy, rg, .0045, .0050, .004)

    def pk_paint(c):
        P = c.P
        d = rg(P)
        col = denim(c, 67, worn=.6 * bell(d, 0, .005))
        t = np.maximum(np.maximum(stitches(d + .0055, P[:, 0] + P[:, 2], .0092, .0011), stitches(d + .0110, P[:, 0] + P[:, 2], .0092, .0011)), stitches(P[:, 0] - .022, P[:, 2], .0092, .0011) * (d < 0))
        return tinted(mix(mix(col, DK, bell(d, .001, .0015) * .5), RUST, t * .85), 1 - t * .85, rough=.88)
    pen = lambda P: np.minimum(cone(P, PEN[0], PEN[1], .0052, .0052), cone(P, PEN[1], PEN[1] + (PEN[1] - PEN[0]) * .16, .0050, .0012))
    p0, n0 = front(puffy, .046, .862)
    p1, n1 = front(puffy, .051, .898)
    PEN = (p1 + n1 * F(.0100), p0 + n0 * F(.0095))

    def pen_paint(c):
        t = (c.P - PEN[0]) @ (PEN[1] - PEN[0]) / F(((PEN[1] - PEN[0]) ** 2).sum())
        return dict(col=mix(mix(hexc("#B8862E"), hexc("#D9A848"), vnoise(c.P, 200, 2)), hexc("#B0705E"), step(.16, .12, t)), rough=.6)
    T.many(av, "straps", [strap(0), strap(1), (pk, pk_paint), (pen, pen_paint)] + HW, ((-.14, -.24, .79), (.14, .34, 1.17)), 1250, None, .0032, cast=False, hide=False, uv=1.15)
    av.put_card(both, 0, .945, lift=.0140)
    return av


# ================================================================================================ trousers
LEGS = np.array([(.10, .150, .102), (.14, .150, .102), (.20, .147, .092), (.30, .144, .076), (.42, .142, .064), (.56, .137, .070)], F)


def leg_uv(P):
    """Angle round the leg (0 in front, + outside) and metres from its axis."""
    x, y = X(P) - np.interp(P[:, 2], LEGS[:, 0], LEGS[:, 1]).astype(F), P[:, 1] - np.interp(P[:, 2], LEGS[:, 0], LEGS[:, 2]).astype(F)
    return np.arctan2(x, -y), np.hypot(x, y)


def legs_cloth(P, hem=.185, wide=0., amp=1.0, seed=0, knee=.372, waist=.715, stack=1.0, boot=0., cut=0.):
    """Trousers up to the belt. wide: how much looser the legs are than the jumpsuit's; stack: cloth lying on the shoe; boot: more room at the outer back of the hem, where the work boot's shaft is widest."""
    z = P[:, 2]
    a, _ = leg_uv(P)
    d = base.under(P) + F(.006) * step(.625, .650, z) - F(wide) * step(.55, .43, z) - F(boot) * bell(a, 2.40, .70) * bell(z, hem + .006, .030)
    h, H = np.zeros(len(P), F), hem
    for s in (1, -1):
        m = (P[:, 0] * s > 0) & (z < .56)
        if m.any():
            k = .5 + .5 * s
            it = [(H + .026, .020 - .038 * k, .3, .0085 * stack, .0095), (H + .056, -.026 + .050 * k, 2.4 - 4.6 * k, .0080 * stack, .0105), (H + .090, .034 - .060 * k, -.9 + 1.8 * k, .0055 * stack, .0120),
                  (knee + .010 * k, .038 - .070 * k, .1, .0065, .0125), (knee + .036, -.034 + .064 * k, 3.0, .0070, .0115), (knee - .042, -.048 + .090 * k, .8 - 1.6 * k, .0045, .0125), (knee + .078, .052 - .100 * k, -.6 + 1.3 * k, .0050, .0130)]
            h[m] = T.wraps(P[m], a[m], z[m], it, seed + (5 if s > 0 else 0))
    h = h * step(.54, .47, z) * F(amp) * 1.05
    Q = P * A(1 if seed % 2 else -1, 1, 1)
    h = h + (T.pulls(Q, HIP_F) + T.pulls(Q, HIP_B, True)) * F(.62) * step(.625, .600, z)
    return smax(smax(d - h, hem - cut - z, .005), z - waist, .006)


def in_boot(P, d):
    """Keeps folds over the ankle inside the rubber boot's shaft (shoes_rubber)."""
    z = P[:, 2]
    c = cone(mx(P), (.150, .098, .190), (.1465, .086, .300), .0915, .0865) - F(.03) * (step(.285, .315, z) + step(.204, .192, z))
    return np.where((z > .191) & (z < .316), smax(d, c, .006), d).astype(F)


HIP_F = [([(.016, .560), (.080, .545), (.150, .505)], .0110, .0075), ([(-.016, .556), (-.075, .532), (-.140, .485)], .0110, .0075), ([(.020, .590), (.090, .590), (.165, .570)], .0100, .0055), ([(-.020, .592), (-.085, .598), (-.170, .590)], .0100, .0055)]
HIP_B = [([(.020, .550), (.080, .525), (.160, .530)], .0120, .0070), ([(-.020, .550), (-.085, .520), (-.165, .515)], .0120, .0070), ([(.110, .420), (.160, .412), (.205, .430)], .0110, .0050), ([(-.110, .400), (-.160, .410), (-.205, .400)], .0110, .0050)]
fly = lambda P: (np.where((P[:, 2] < .64) & (X(P) < .05) & (np.abs(P[:, 1] - .07) > .06), P[:, 0], 9).astype(F), P[:, 2])          # middle seam, front and back


def inout_seam(z0=.20, z1=.64):
    """The seams down the outside and the inside of each leg."""
    def f(P):
        a, r = leg_uv(P)
        z = P[:, 2]
        d = np.where(z < .54, np.where(np.abs(a) < 1.9, (np.abs(a) - 1.5) * r, 9), np.where(X(P) > .12, P[:, 1] - .072, 9))
        return np.where((z > z0) & (z < z1), d, 9).astype(F), z
    return f


def elastic(av, ch=0, cord=1, tris=900, seed=0):
    """A gathered elastic waist with a cord, in the place of the belt."""
    bz = base.belt_z
    a_ = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - .07))

    def ga(P):
        q = np.stack([a_(P) * .26, 0 * P[:, 0], (P[:, 2] - bz) * .10], 1)
        return vnoise(q, (95, 1, 40), 7 + seed)

    def band(P):
        z = np.abs(P[:, 2] - bz)
        d = np.abs(base.under(P) - F(.0060)) - F(.0066) + F(.0055) * step(.012, .031, z) - F(.0036) * ga(P) * step(.030, .018, z)
        return smax(d, z - .0310, .008)

    def paint(c):
        P = c.P
        col = fabric(c, 71 + seed, .05, .96)
        col = mix(col, DK, step(.42, .18, ga(P)) * .45 * step(.030, .020, np.abs(P[:, 2] - bz)))
        for o in (-.0115, 0, .0115):
            col = mix(col, THR, stitches(P[:, 2] - bz - F(o), a_(P) * .26, .0070, .0009) * .55)
        M = np.zeros((len(P), 3), F)
        M[:, ch] = 1
        return dict(col=col, rough=.9, M=M)
    srf = lambda P: base.under(P) - F(.0140)
    C = []
    for s in (1, -1):
        C.append(on_front(srf, [(s * .003, bz - .004), (s * .014, bz - .012), (s * .023, bz - .021 - .003 * s), (s * .024, bz - .030 - .004 * s)], .0030))
    lp = on_front(srf, [(.002, bz - .003), (.020, bz + .010), (.038, bz + .004), (.034, bz - .010), (.004, bz - .006)], .0040)
    lp2 = lp * A(-1, 1, 1)
    knot = front(srf, 0, bz - .004)[0]

    def cords(P):
        d = ell(P, knot + A(0, -.003, 0), (.0085, .0070, .0075))
        for p in C:
            q = curve(p, 5)
            d = np.minimum(d, np.minimum(chain(P, q, [.0036] * len(q)), cone(P, p[-1], p[-1] - A(0, 0, .010), .0045, .0042)))
        for p in (lp, lp2):
            q = curve(p, 5)
            d = np.minimum(d, chain(P, q, [.0034] * len(q)))
        return d

    def cord_paint(c):
        col = GREY * (.84 + .32 * np.abs(np.sin((c.P[:, 2] + c.P[:, 0]) * F(TAU / .010))))[:, None]
        M = np.zeros((len(col), 3), F)
        M[:, cord] = 1
        return dict(col=col, rough=.9, M=M)
    T.many(av, "elastic", [(band, paint), (cords, cord_paint)], ((-.33, -.23, .56), (.33, .34, .75)), tris, None, .0040, smooth=5, uv=1.0, hide=False,
           detail=lambda P: .0026 * (ga(P) - .5) * step(.030, .020, np.abs(P[:, 2] - bz)))


def pants_striped():
    """Trousers of the old prison suit. A: light stripes. B: dark stripes."""
    av = Avatar("Pants_Striped", 2048)
    av.title, av.colours = "Çizgili Pantolon", ("#D8CFB8", "#3B3A40")
    PER, HEM = .064, .185
    PT = Patches([((.150, .360), [(-.042, -.046), (.040, -.050), (.043, .046), (-.040, .049)], GREY, -1, THR), ((-.205, .520), [(-.030, -.032), (.032, -.028), (.028, .034), (-.033, .030)], GREY, 1, THR)])

    def pants(P):
        d = legs_cloth(P, HEM, .006, 1.0, 81, boot=.0105) - PT.lift(P)
        return d - F(.0040) * step(HEM + .034, HEM + .032, P[:, 2])
    SEAM = Seams(inout_seam(.22, .64), fly)

    def paint(c):
        P, z = c.P, c.P[:, 2]
        col = fabric(c, 82, .10)
        pd = PT.eval(P)[0]
        v = np.where(pd < 0, P[:, 0] * 1.0 + .02, z + .0045 * (vnoise(P, 14, 2) - .5))                # the patch was cut across the stripes
        s = step(-.10, .10, np.sin(v * F(TAU / PER) + .9))
        col = SEAM.paint(col, c, DK, THR)
        col = mix(col, THR, stitches(z - HEM - .028, leg_uv(P)[0] * .07, .0092, .0011) * .8)
        col = mix(col, DK, bell(z, HEM + .0335, .0018) * .5)
        col = mix(col, LT, bell(z, .36, .06) * step(-.0, -.03, P[:, 1]) * .25)
        col = mix(col, DK, bell(pd, .0015, .0025) * .7)
        col = mix(col, THR, stitches(pd + .007, PT.eval(P)[1], .0125, .0016, .5) * .95)
        col = stained(col, P, 83, .5)
        return tinted(col, 1 - s, s, rough=.9)
    av.add(Part("pants", pants, ((-.31, -.21, .14), (.31, .33, .73)), paint, 3900, lambda P: twill(P) + SEAM.detail(P) + PT.detail(P), None, .0052, smooth=4, uv=.95))
    add_belt(av)
    return av


def back_pocket(P, x=.108, z=.560, w=.044, h=.050):
    """Outline of a jeans' back pocket, < 0 inside."""
    U = np.stack([X(P) - x - .10 * (P[:, 2] - z), P[:, 2] - z], 1)
    return np.maximum(polygon(U, [(-w, h), (w, h * 1.04), (w * .92, -h * .62), (0, -h * 1.06), (-w * .92, -h * .66)]), .16 - P[:, 1])


def pants_jeans():
    """Worn blue jeans, turned up, leather belt. A: denim."""
    av = Avatar("Pants_Jeans", 2048)
    av.title, av.colours = "Kot Pantolon", ("#4A6A92", "#4A6A92")
    ZC, YK = .196, .612
    bk = lambda P: back_pocket(P)

    def pants(P):
        d = legs_cloth(P, .185, .001, .95, 90, stack=1.05, boot=.0070)
        d = d - .0042 * step(.0012, -.0012, bk(P))
        return hem_at(P, d, ZC, F(.0785) + F(.0075) * bell(leg_uv(P)[0], 2.20, .80))                # wider over the work boot's shaft
    curved = path_xz([(.118, .642), (.140, .604), (.182, .586), (.232, .590)], -1, True)
    SEAM = Seams(inout_seam(.235, .64), fly, curved, lambda P: (np.where((P[:, 1] > .08), P[:, 2] - YK - .16 * X(P), 9).astype(F), P[:, 0]))
    flyd = lambda P: polyline(np.stack([P[:, 0], P[:, 2]], 1), [(.034, .650), (.034, .585), (.022, .560), (.002, .548)])
    KN = lambda P: np.hypot((X(P) - .150) * 1.15, (P[:, 2] - .362) * .85)
    rip = lambda P: np.where((P[:, 0] < 0) & (P[:, 1] < .05), np.hypot((P[:, 0] + .150) / .034, (P[:, 2] - .366 - .003 * np.sin(P[:, 0] * 160)) / .0125) - 1 - .5 * (vnoise(P, 150, 4) - .5), 9).astype(F)

    def paint(c):
        P, z = c.P, c.P[:, 2]
        a, r = leg_uv(P)
        fr = step(.4, -.2, P[:, 1] * 12)
        thigh = bell(a, 0, .75) * step(.22, .34, z) * step(.58, .47, z)
        h = z - ZC
        on = step(.036, .032, np.abs(h)) * (z < .24)
        whisk = np.zeros(len(P), F)                                                                 # pale creases fanning out of the crotch
        for i, k in enumerate((.10, .32, .55)):
            whisk = np.maximum(whisk, bell(z - .545 + .030 * i + k * np.abs(X(P) - .03) + .006 * (vnoise(P, 30, i) - .5), 0, .0045) * step(.02, .06, X(P)) * step(.19, .12, X(P)) * fr)
        worn = .62 * thigh + .75 * bell(KN(P), 0, .055) * fr + .5 * whisk + .35 * bell(np.hypot(X(P) - .10, z - .56), 0, .07) * (P[:, 1] > .1) + .5 * bell(bk(P), 0, .005)
        col = denim(c, 91, worn=worn * (1 - on))
        col = SEAM.paint(col, c, DK, RUST)
        f, al = flyd(P)
        t = np.zeros(len(P), F)
        for o in (0, .006):
            t = np.maximum(t, stitches(np.where(P[:, 1] < .02, f - o, 9), al, .0092, .0011))
        b = bk(P)
        for o in (.0055, .0110):
            t = np.maximum(t, stitches(b + F(o), P[:, 0] + z, .0092, .0011))
        w = np.abs(z - .568 + .016 * np.cos((X(P) - .108) * 70))                                    # the bow stitched on a back pocket
        t = np.maximum(t, stitches(np.where(b < -.012, w, 9), P[:, 0], .0092, .0011))
        t = np.maximum(t, stitches(h - .019, a * .085, .0092, .0011))
        col = mix(col, DK, bell(b, .0012, .0018) * .6)
        col = mix(col, LT, on * (.42 + .3 * fbm(P, (200, 200, 60), 2, 5)))                          # the pale inside of the turned-up hem
        t = t * (1 - .9 * (on > .5) * (np.abs(h - .019) > .004))
        # torn knee: pale threads across a dark hole
        e = rip(P)
        ho = step(.10, -.10, e)
        th = np.abs(np.sin(z * F(TAU / .0042) + 2 * vnoise(P, 60, 8)))
        col = mix(col, LT, bell(e, .1, .45) * .7)
        col = mix(col, mix(SK * A(.55, .45, .42), hexc("#E9E4DA"), step(.35, .65, th)), ho)
        col = mix(col, RUST, t * .85 * (1 - ho))
        rv = np.where(P[:, 1] < .06, np.minimum(np.hypot(X(P) - .126, z - .628), np.hypot(X(P) - .222, z - .596)), 9)      # rivets
        cu = step(.0052, .0044, rv)
        col = mix(col, mix(hexc("#9A5A34"), hexc("#E2A878"), step(.003, .001, rv)), cu)
        return tinted(stained(col, P, 92, .3), (1 - t * .85) * (1 - ho) * (1 - cu), rough=.88 - .4 * cu, metal=.8 * cu)
    av.add(Part("pants", pants, ((-.31, -.21, .14), (.31, .33, .73)), paint, 4000, lambda P: twill(P) + SEAM.detail(P) - .0016 * step(.1, -.1, rip(P)), None, .0052, smooth=4, uv=.95))
    add_belt(av, leather_c=(hexc("#4A2E1C"), hexc("#A8784A")), metal_c=(hexc("#9A9A98"), hexc("#4D4A46"), hexc("#E4E2DC")), seed=9)
    return av


def pants_cargo():
    """Work trousers with big side pockets, gathered at the ankle, webbing belt. A: cloth. B: knee pads."""
    av = Avatar("Pants_Cargo", 2048)
    av.title, av.colours = "Kargo Pantolon", ("#75734F", "#5E5C40")
    HEM = .183
    KNEE = [(-.050, -.052), (.048, -.054), (.052, .046), (.034, .058), (-.034, .058), (-.052, .046)]
    KN = lambda P: np.where(P[:, 1] < .075, polygon(np.stack([X(P) - .148, P[:, 2] - .362], 1), KNEE), 9).astype(F)

    def solid(P):
        z = P[:, 2]
        d = legs_cloth(P, HEM, .012, 1.05, 101, stack=1.1, boot=.0070, cut=.02)
        a, r = leg_uv(P)
        cf = step(HEM + .030, HEM + .018, z) * (1 - bell(a, 2.40, .85))                             # drawn in at the ankle, but not over the boot's shaft
        d = d + F(.008) * cf - F(.0020) * cf * np.sin(a * 11 + 3 * vnoise(P, 20, 3)) - F(.0045) * bell(z, HEM + .040, .012)
        return smax(in_boot(P, d - .0034 * step(.0015, -.0015, KN(P))), HEM - z, .005)
    SEAM = Seams(inout_seam(.23, .64), fly, path_xz([(.118, .640), (.205, .560)], -1, True), lambda P: (np.where(P[:, 1] > .08, P[:, 2] - .612, 9).astype(F), P[:, 0]))

    def paint(c):
        P, z = c.P, c.P[:, 2]
        a, _ = leg_uv(P)
        col = fabric(c, 102, .07, spots=.6)
        col = SEAM.paint(col, c, DK, THR)
        k = KN(P)
        on = step(.0012, -.0012, k)
        kc = col * (.90 + .16 * np.abs(np.sin(P[:, 0] * F(math.pi / .012))) * np.abs(np.sin(z * F(math.pi / .012))))[:, None]
        col = mix(mix(col, DK, bell(k, .001, .002) * .7), kc, on)
        col = mix(col, LT, bell(np.hypot(X(P) - .148, z - .362), 0, .040) * (P[:, 1] < .06) * .35)
        for o in (.0060, .0115):
            col = mix(col, THR, stitches(k + F(o), P[:, 0] + z, .0092, .0011) * .8)
        col = mix(col, THR, stitches(z - HEM - .026, a * .07, .0085, .0011) * .7)
        return tinted(stained(col, P, 103, .4), 1 - on, on, rough=.9)
    av.add(Part("pants", solid, ((-.31, -.21, .14), (.31, .33, .73)), paint, 3250, lambda P: twill(P) + SEAM.detail(P) - .0010 * bell(KN(P), -.006, .002), None, .0052, smooth=4, uv=.95))
    side = lambda pts: (lambda P: np.maximum(polygon(np.stack([P[:, 1], P[:, 2]], 1), pts), .165 - X(P)))
    BAG = [(.004, .492), (.142, .492), (.146, .392), (.132, .376), (.014, .376), (.001, .392)]
    FL = [(-.002, .506), (.148, .506), (.149, .470), (.110, .462), (.073, .446), (.036, .462), (-.002, .470)]
    bag_, fl_ = side(BAG), side(FL)
    lay = lambda P: legs_cloth(P, HEM, .012, .5, 101)
    blown = lambda P: lay(P) - F(.0130) * step(.004, -.016, bag_(P)) - F(.0060) * bell(np.hypot(P[:, 1] - .073, P[:, 2] - .425), 0, .045) + .0055 * bell(P[:, 1] - .073, 0, .007) * step(.47, .45, P[:, 2])
    bag = lambda P: smax(np.maximum(blown(P), -(lay(P) + F(.006))), bag_(P), .006)
    flap = sheet(blown, fl_, .0045, .0042, .004)
    BT = []
    for s in (1, -1):
        for y in (.073,):
            p = T.ray(blown, A(s * .150, y, .462), A(s, 0, 0))
            n = grad(blown, p[None], .004)[0]
            BT.append((lambda P, p=p, n=n: button(P, p + n * F(.0105), n, .0095, .0036), lambda c: T.metal(c, hexc("#6E6A5C"), hexc("#35322A"), hexc("#B9B4A2"), 3, .45)))

    def bag_paint(rg, two, seed):
        def f(c):
            P = c.P
            d = rg(P)
            col = fabric(c, seed, .06)
            col = mix(col, LT, np.clip(c.edge, 0, 1) * .25)
            col = mix(col, THR, stitches(d + .0055, P[:, 1] + P[:, 2], .0092, .0011) * .8)
            if two:
                col = mix(col, THR, stitches(d + .0110, P[:, 1] + P[:, 2], .0092, .0011) * .6)
                col = mix(col, DK, bell(P[:, 1] - .073, 0, .0030) * step(.47, .455, P[:, 2]) * .6)
            return tinted(mix(col, DK, bell(d, .001, .0016) * .5), 1, rough=.9)
        return f
    T.many(av, "bags", [(bag, bag_paint(bag_, True, 104)), (flap, bag_paint(fl_, False, 105))] + BT, ((-.29, -.05, .35), (.29, .19, .53)), 900, None, .0036, cast=False, uv=1.0)
    # cords at the ankle
    CR = []
    for s in (1, -1):
        for o in (-1, 1):
            p0 = T.ray(solid, A(s * .150, .098 + .010 * o, HEM + .024), A(s, 0, 0)) + A(s * .002, 0, 0)
            CR.append(curve([p0, p0 + A(s * .008, .004 * o, -.010), p0 + A(s * .008, .009 * o, -.026 - .005 * o)], 4))
    cords = lambda P: np.minimum.reduce([np.minimum(chain(P, q, [.0028] * len(q)), sphere(P, q[-1], .0048)) for q in CR])
    av.add(Part("cords", cords, ((-.27, .04, .15), (.27, .16, .23)), lambda c: dict(col=hexc("#2E2B26") * (.8 + .5 * np.abs(np.sin(c.P[:, 2] * 700)))[:, None], rough=.8, M=np.zeros((len(c.P), 3), F)), 160, None, None, .0026, hide=False, cast=False))
    web = (hexc("#3E3D2E"), hexc("#8A876A"))
    add_belt(av, leather_c=web, metal_c=(hexc("#5C5A52"), hexc("#26241F"), hexc("#A8A496")), seed=12)
    return av


def pants_sweat():
    """Baggy tracksuit trousers with two stripes, elastic waist and ankles. A: cloth. B: stripes and cord."""
    av = Avatar("Pants_Sweat", 2048)
    av.title, av.colours = "Eşofman Altı", ("#39465A", "#E4DDCB")
    HEM, CF = .186, .028

    def pants(P):
        z = P[:, 2]
        d = legs_cloth(P, HEM, .013, 1.25, 111, stack=1.3)
        d = d - F(.0075) * bell(z, .352, .040) * step(.06, -.02, P[:, 1])                          # worn-out knees
        d = in_boot(P, d - F(.0100) * bell(z, HEM + CF + .020, .020))
        cuff = smax(base.legs(P) - F(.0060) - F(.0150) * bell(leg_uv(P)[0], 2.12, .75), HEM - z, .004)      # wider at the outer back: the work boot's shaft
        return mix(d, cuff, step(HEM + CF + .004, HEM + CF - .004, z))
    st = lambda P: np.where(P[:, 2] > HEM + CF, np.where(P[:, 2] < .54, (leg_uv(P)[0] - 1.42) * .075, np.where(X(P) > .12, -(P[:, 1] - .060), 9)), 9).astype(F)
    SEAM = Seams(fly, lambda P: (np.where(P[:, 2] < .30, P[:, 2] - HEM - CF, 9).astype(F), leg_uv(P)[0] * .07))

    def paint(c):
        P, z = c.P, c.P[:, 2]
        a, _ = leg_uv(P)
        col = fabric(c, 112, .05)
        col = mix(col, LT, step(.80, .92, vnoise(P, 210, 7)) * step(.45, .7, fbm(P, 9, 2, 8)) * .3)
        col = SEAM.paint(col, c, DK, THR * .9)
        r = step(HEM + CF + .001, HEM + CF - .001, z)
        col = mix(col, col * (.74 + .34 * rib(P, a * .062, .0080))[:, None], r)
        col = mix(col, LT, bell(np.hypot(X(P) - .148, z - .355), 0, .040) * (P[:, 1] < .05) * .35)
        q = np.abs(st(P)) - .0115
        s = step(.0065, .0055, np.abs(q))
        col = mix(col, DK, bell(np.abs(q) - .0065, 0, .0012) * .5)
        return tinted(stained(col, P, 113, .4), 1 - s, s, rough=.92)
    av.add(Part("pants", pants, ((-.31, -.21, .14), (.31, .33, .73)), paint, 4300,
                lambda P: .7 * twill(P) + .0010 * (fbm(P, 70, 3, 5) - .5) + .7 * SEAM.detail(P) + .0016 * rib(P, leg_uv(P)[0] * .062, .0080) * step(HEM + CF + .001, HEM + CF - .001, P[:, 2]), None, .0052, smooth=4, uv=.95))
    elastic(av)
    return av


def leg_skin(P):
    """The bare leg inside trousers: the base's leg with a knee, a calf and an ankle."""
    q, z = mx(P), P[:, 2]
    d = base.legs(P) + F(.0120)
    d = smin(d, ell(q, (.152, .112, .292), (.046, .042, .076)), .030)                               # calf
    d = smin(d, ell(q, (.143, .030, .378), (.034, .024, .034)), .024)                               # kneecap
    d = d + .0055 * bell(z, .205, .030) + .0024 * bell(np.hypot(q[:, 0] - .143, z - .340), 0, .016) * (P[:, 1] < .04)
    return smax(d, np.abs(z - .270) - .165, .004)


def pants_shorts():
    """Long shorts, hairy shins and tennis socks. A: shorts. B: cord, piping and the rings of the socks."""
    av = Avatar("Pants_Shorts", 2048)
    av.title, av.colours = "Şort", ("#8A4438", "#E4DDCB")
    HEM, TOP = .392, .262

    def solid(P):
        z = P[:, 2]
        a, _ = leg_uv(P)
        d = legs_cloth(P, .10, .024, .4, 121, knee=.47, stack=0.)
        return d - F(.0042) * step(.50, .42, z) * np.sin(a * 5 + 4 * vnoise(P, 12, 3) + np.sign(P[:, 0]))

    def shorts(P):
        a, _ = leg_uv(P)
        e = HEM + .010 * np.cos(a) - P[:, 2]
        d = smax(solid(P), e, .004)
        return hollow(P, d, -e - .055, .0075)
    ed = lambda P: P[:, 2] - HEM - .010 * np.cos(leg_uv(P)[0])
    SEAM = Seams(fly, path_xz([(.118, .640), (.205, .560)], -1, True), inout_seam(.41, .64))

    def paint(c):
        P, z = c.P, c.P[:, 2]
        a, _ = leg_uv(P)
        col = fabric(c, 122, .05)
        col = SEAM.paint(col, c, DK, THR)
        e = ed(P)
        s = step(.0130, .0120, e)                                                                   # piping at the hem
        col = mix(col, DK, bell(e, .0130, .0014) * .6)
        col = mix(col, THR, stitches(e - .0065, a * .09, .0085, .0010) * .6)
        return tinted(stained(col, P, 123, .5), 1 - s, s, rough=.92)
    av.add(Part("shorts", shorts, ((-.32, -.21, .37), (.32, .33, .73)), paint, 2500, lambda P: twill(P) + SEAM.detail(P), None, .0052, smooth=4, uv=.95))

    def shin_paint(c):
        P = c.P
        a, r = leg_uv(P)
        kn = np.hypot(X(P) - .143, P[:, 2] - .378)
        col = T.skin(c, SK, 3, bell(kn, 0, .030) * (P[:, 1] < .06) * .22, hexc("#C0523A"))
        hr = P54.hairs(-P[:, 2] + .5 + 2 * (P[:, 0] > 0), a * F(.060), 7, (.0078, .0034), .0125, .00036) * step(.375, .33, P[:, 2]) * (.5 + .5 * step(.3, .6, vnoise(P, 40, 31)))
        col = mix(col, hexc("#3A2A20"), hr * .60)
        q = np.abs(np.stack([P[:, 0] - .150, P[:, 2] - .318], 1) @ np.array([[.80, -.60], [.60, .80]], F))
        pl = np.where(P[:, 1] < .06, np.maximum(q[:, 0] - .023, q[:, 1] - .0085), 9).astype(F)     # a plaster on the left shin
        on = step(.0006, -.0006, pl)
        pc = mix(hexc("#D9A77C"), hexc("#EBC49C"), fbm(P, 60, 2, 3)) * (1 - .12 * step(.0085, .0075, q[:, 0]))[:, None]
        col = mix(mix(col, SK * .5, bell(pl, .001, .0016) * .5), pc, on)
        c.skin = c.skin * (1 - on)
        return dict(col=T.grime(col, c, np.full(len(P), .05, F), SK * .5, 30), rough=.54, M=np.zeros((len(P), 3), F))
    av.add(Part("shins", leg_skin, ((-.22, -.03, .10), (.22, .18, .45)), shin_paint, 700, lambda P: .0007 * (fbm(P, 60, 3, 4) - .5), None, .0046, smooth=4, uv=1.0, hide=False))

    def sock(P):
        z = P[:, 2]
        a, r = leg_uv(P)
        d = leg_skin(P) - F(.0052) - .0032 * step(TOP - .040, TOP - .036, z)
        d = d - .0042 * T.fold(z - .176 - .008 * np.cos(a + 1), .008) - .0036 * T.fold(z - .203 + .010 * np.cos(a - .6), .008)
        return smax(smax(d, z - TOP, .004), .118 - z, .003)

    def sock_paint(c):
        P, z = c.P, c.P[:, 2]
        col = fabric(c, 125, .10, 1.05) * A(1.04, 1.02, .97)
        col = col * (.80 + .24 * rib(P, leg_uv(P)[0] * .056, .0066))[:, None]
        s = np.maximum(step(.0052, .0044, np.abs(z - TOP + .030)), step(.0052, .0044, np.abs(z - TOP + .014)))
        return tinted(np.minimum(col, 1), 0, s, rough=.95)
    av.add(Part("socks", sock, ((-.23, .0, .11), (.23, .18, .28)), sock_paint, 620, lambda P: .0013 * rib(P, leg_uv(P)[0] * .056, .0066), None, .0044, smooth=4, uv=1.0, hide=False))
    elastic(av, seed=3)
    return av


# ================================================================================================ shoes
FC, FL_, FW = A(SHOE["c"][0], SHOE["c"][1], 0), SHOE["l"], SHOE["w"]                                # middle of the foot, half length, half width


def foot_out(q, w=FW, l=FL_, grow=0.):
    """Outline of a sole seen from above (the work boot's), < 0 inside."""
    wy = (w + .006 + grow) * (1 - .16 * bell(q[:, 1], .02, .06) - .10 * step(.02, l, q[:, 1]))
    ry = np.clip(np.abs(q[:, 1]) - (l + .004 + grow - wy), 0, None)
    return np.sqrt(q[:, 0] ** 2 + ry * ry) - wy


def upper(q, w=FW, l=FL_, toe=.056, top=.15, shaft=.070, high=.055):
    """The leather of a shoe without its sole: toe box, instep and the shaft round the ankle."""
    d = ell(q, (0, -l * .50, .046), (w * .96, l * .50, toe))
    d = smin(d, cone(q, (0, -l * .34, high), (0, l * .50, .062), w * .78, w * .86), .04)
    d = smin(d, cone(q, (0, l * .50, .06), (-.014, l * .49, top), w * .86, shaft), .05)
    return np.maximum(d, .016 - q[:, 2])


def ankle(P, lift=.0035, top=.222):
    """A sock round the ankle up into the trousers."""
    return smax(smax(base.legs(P) - F(lift), P[:, 2] - top, .004), .060 - P[:, 2], .004)


def sock_paint(ch, seed=0, tone=1.0, col_=None):
    def f(c):
        P = c.P
        a, _ = leg_uv(P)
        col = fabric(c, seed, .05, tone)
        col = np.clip(col * (.78 + .26 * rib(P, a * .056, .0066))[:, None], 0, 1)
        if ch is None:
            return dict(col=col * hexc(col_), rough=.95, M=np.zeros((len(P), 3), F))
        M = np.zeros((len(P), 3), F)
        M[:, ch] = 1
        return dict(col=col, rough=.95, M=M)
    return f


def shoe_part(av, items, tris, top=.23, det=None, vox=.0042, uv=.9):
    """items: [(sdf, paint)] of both shoes as one Part that moves with the foot."""
    av.add(Part("shoes", lambda P: np.minimum.reduce([f(P) for f, _ in items]), ((-.28, -.21, -.01), (.28, .24, top + .01)), lambda c: T.by_part(c, items), tris, det, None, vox, smooth=2, carry=False, uv=uv))


def mud(col, c, k=1.0, z1=.075):
    return T.grime(col, c, np.clip(step(z1, .0, c.P[:, 2]) * .55 * k + .05 * k, 0, 1), hexc("#6E563B"), 26)


def shoes_sneakers():
    """High basketball shoes of canvas with a rubber toe. A: canvas. B: stripe, ankle patch and heel."""
    av = Avatar("Shoes_Sneakers", 1024)
    av.title, av.colours = "Spor Ayakkabı", ("#8C2F2A", "#2F3645")
    TOP = .158
    f_ = lambda P: mx(P) - FC

    def up(P):
        q = f_(P)
        d = upper(q, FW * .97, FL_, .052, TOP + .01, .069)
        d = smax(d, q[:, 2] - TOP - .22 * np.clip(.06 - q[:, 1], -.02, .05), .004)
        d = smin(d, torus(q, (-.013, FL_ * .49, TOP + .001), .0575, .0115, rotm(-9, 0, 0)), .008)    # padded collar
        ln = laces(q, FL_)
        tongue = np.maximum(np.abs(q[:, 0]) - .030, np.maximum(np.abs(.69 * q[:, 1] - .72 * q[:, 2] + .092) - .0085, q[:, 2] - .188))
        d = smin(d, np.maximum(tongue, .10 - q[:, 2]), .006)
        d = np.minimum(d, smax(d - .0062, ln, .003))
        cap = np.maximum(q[:, 1] + .098 + 2.2 * q[:, 0] ** 2, q[:, 2] - .082)
        return smin(d, smax(d - .0040, cap, .004), .002)

    def sole(P):
        q = f_(P)
        o = foot_out(q, FW - .002)
        d = smax(o, np.abs(q[:, 2] - .0215) - .0215, .007)
        d = np.minimum(d, smax(o - .0032, np.abs(q[:, 2] - .040) - .0045, .003))                     # the welt round the canvas
        gr = np.minimum(np.abs(((q[:, 1] + .6 * np.abs(q[:, 0])) / .020) % 1 - .5) * .020 - .003, 9)
        return np.maximum(d, -(np.maximum(gr, q[:, 2] - .0045)))
    seam = lambda q: polyline(np.stack([q[:, 1], q[:, 2]], 1), [(-.040, .148), (-.046, .112), (-.024, .078), (.010, .045)])
    eye = lambda q: np.where((np.abs(.72 * q[:, 1] + .69 * q[:, 2] - .30 * np.abs(q[:, 0]) - .064) < .043) & (q[:, 2] > .085) & (q[:, 1] < .05),
                             np.hypot(((((.72 * q[:, 1] + .69 * q[:, 2] - .30 * np.abs(q[:, 0])) / .0215) % 1) - .5) * .0215, np.abs(q[:, 0]) - .0425), 9)
    patch_ = lambda P, q: np.where(X(P) > FC[0] + .02, np.hypot(q[:, 1] - .078, q[:, 2] - .118), 9)

    def up_paint(c):
        P = c.P
        q = f_(P)
        z = q[:, 2]
        col = fabric(c, 131, .05, 1.0)
        wv = vnoise(P, (520, 520, 520), 3) - .5
        col = col * (1 + .14 * wv)[:, None]
        cr = bell(((q[:, 1] + .055 + .012 * (vnoise(P, 30, 2) - .5)) / .014) % 1, .5, .14) * bell(q[:, 1], -.058, .024) * (z > .05)
        col = mix(col, DK, cr * .45)
        sd, sa = seam(q)
        sd = np.where(np.abs(q[:, 0]) > .036, sd, 9)
        ln = laces(q, FL_)
        lw = step(.0012, -.0012, ln)
        cap = np.maximum(q[:, 1] + .098 + 2.2 * q[:, 0] ** 2, z - .082)
        rub = step(.0010, -.0010, cap)
        r = patch_(P, q)
        hs = np.maximum(np.abs(q[:, 0]) - .0125, .10 - q[:, 1])                                      # strip up the heel
        b = np.maximum(step(.0225, .0215, r), step(.0010, -.0010, hs))
        col = mix(col, DK, bell(sd, 0, .0014) * .6 * (rub < .5))
        col = mix(col, THR, np.maximum(stitches(sd - .0045, sa, .0070, .0010), stitches(sd - .0085, sa, .0070, .0010)) * (rub < .5) * .85)
        col = mix(col, DK, (bell(r, .0230, .0012) + bell(hs, .001, .0012)) * .7)
        col = mix(col, THR, stitches(r - .0180, np.arctan2(q[:, 1] - .078, z - .118) * .018, .0070, .0009) * .8)
        lin = step(.150, .154, z - .22 * np.clip(.06 - q[:, 1], -.02, .05)) * (lw < .5)             # the collar's lining
        white = mix(hexc("#D9D4C6"), hexc("#F0ECE0"), fbm(P, 60, 2, 3))
        rc = mix(white, hexc("#9A8F7A"), step(.55, .75, vnoise(P, (60, 60, 160), 8)) * .35)
        rc = mix(rc, hexc("#8E8574"), bell(cap, -.0045, .0012) * .6)
        col = mix(col, rc, rub)
        lc = white * (.80 + .22 * np.abs(np.sin((q[:, 0] + q[:, 1]) * F(TAU / .0060))))[:, None]
        col = mix(col, hexc("#23201D"), step(.0060, .0040, eye(q)) * (lw < .5) * .9)
        col = mix(col, lc, lw)
        w = np.maximum(rub, lw)
        return tinted(mud(col, c, .8), (1 - w) * (1 - b) * (1 - .5 * lin), b * (1 - w), rough=mix(F(.9), F(.55), rub))

    def sole_paint(c):
        P = c.P
        q = f_(P)
        z = q[:, 2]
        white = mix(hexc("#CFC9B8"), hexc("#EDE8DA"), fbm(P, 40, 3, 3))
        st = step(.0042, .0034, np.abs(z - .0245)) * (z > .006)                                     # the coloured line round the sole
        col = mix(white, hexc("#A79C86"), bell(z, .0355, .0012) * .7)
        col = mix(col, GREY, st)
        col = mix(col, hexc("#6E6250"), step(.60, .80, vnoise(P, (70, 70, 200), 5)) * .45)         # scuffs
        return tinted(mud(col, c, 1.0, .045), 0, st, rough=.6)

    def det(P):
        q = f_(P)
        sd, sa = seam(q)
        return .0005 * fbm(P, 130, 2, 1) - .0014 * bell(((q[:, 1] + .055 + .012 * (vnoise(P, 30, 2) - .5)) / .014) % 1, .5, .14) * bell(q[:, 1], -.058, .024) * step(.045, .055, q[:, 2]) - .0010 * bell(np.where(np.abs(q[:, 0]) > .036, sd, 9), 0, .0014) \
            + .0010 * step(.0225, .0215, patch_(P, q))
    shoe_part(av, [(up, up_paint), (sole, sole_paint), (lambda P: ankle(P, -.0010), sock_paint(None, 133, 1.05, "#F2EEE2"))], 2500, det=det)
    return av


def shoes_slippers():
    """Plastic bath slippers with thick knitted socks. A: slippers. B: socks."""
    av = Avatar("Shoes_Slippers", 1024)
    av.title, av.colours = "Terlik ve Çorap", ("#3F6A8C", "#B9AE98")
    f_ = lambda P: mx(P) - FC

    def sock(P):
        q = f_(P)
        d = ell(q, (0, -FL_ * .42, .068), (FW * .80, FL_ * .50, .0400))
        d = smin(d, cone(q, (0, -FL_ * .30, .074), (-.004, FL_ * .52, .080), .046, .054), .05)
        leg = cone(q, (-.010, FL_ * .47, .080), (-.020, FL_ * .46, .150), .058, .0585)
        d = smin(d, leg, .03)
        d = smin(d, base.legs(P) - F(.0010) - .0022 * step(.16, .15, P[:, 2]), .012)
        a, _ = leg_uv(P)
        for z0, t, ph in ((.112, .020, 0.), (.134, -.016, 1.2), (.154, .012, 2.6)):                  # slipped down in folds
            d = d - .0060 * T.fold(P[:, 2] - z0 - t * np.cos(a - ph), .0085) * step(.09, .10, P[:, 2])
        return smax(smax(d, P[:, 2] - .196, .004), .030 - q[:, 2], .006)

    def bed(P):
        """Foot bed with a raised rim and a wedge under the heel."""
        q = f_(P)
        o = foot_out(q, FW - .004)
        h = .037 + .010 * step(-.02, .10, q[:, 1]) + .005 * step(-.10, -.15, q[:, 1])
        d = smax(o, np.maximum(q[:, 2] - h, -q[:, 2]), .008)
        d = smax(d, -np.maximum(o + .010, .031 + .010 * step(-.02, .10, q[:, 1]) - q[:, 2]), .004)
        gr = np.abs((q[:, 1] / .022) % 1 - .5) * .022 - .0035
        return np.maximum(d, -np.maximum(gr, q[:, 2] - .0050))

    across = lambda q: q[:, 1] + .066 - .10 * np.abs(q[:, 0])

    def strap(P):
        """One wide band over the instep, grown out of the sole."""
        q = f_(P)
        y = across(q)
        foot = smin(ell(q, (0, -FL_ * .42, .068), (FW * .80, FL_ * .50, .0400)), cone(q, (0, -FL_ * .30, .074), (-.004, FL_ * .52, .080), .046, .054), .05)
        foot = smin(foot, smax(foot_out(q, FW - .012), q[:, 2] - .052, .02), .035)
        d = smax(np.abs(foot - .0085) - .0056, np.abs(y) - .046, .006)
        d = smin(d, smax(np.abs(foot - .0110) - .0056, np.abs(np.abs(y) - .041) - .0046, .004), .003)      # thicker rims
        return np.maximum(d, .022 - q[:, 2])

    def plastic(c, seed, k=1.0):
        P = c.P
        col = GREY * (.98 + .10 * (fbm(P, 30, 3, seed) - .5))[:, None] * F(k)
        col = mix(col, LT, np.clip(c.edge, 0, 1) * .35 + step(.62, .82, vnoise(P @ rotm(20, 30, 10), (40, 40, 260), seed + 2)) * .25)
        return col

    def strap_paint(c):
        q = f_(c.P)
        y = across(q)
        col = plastic(c, 141)
        g = np.minimum(np.abs(np.abs(y) - .013), np.abs(np.abs(y) - .0045))
        col = mix(col, LT, step(.0030, .0022, g) * .75)                                            # pale lines moulded into it
        return tinted(mud(col, c, .5), 1, rough=.38)

    def bed_paint(c):
        P = c.P
        q = f_(P)
        col = plastic(c, 143, .92)
        inn = step(.006, .009, -foot_out(q, FW - .004)) * step(.028, .033, q[:, 2])
        nb = np.hypot((q[:, 0] / .011 + .5 * (np.floor(q[:, 1] / .0095) % 2)) % 1 - .5, (q[:, 1] / .0095) % 1 - .5)
        col = mix(col, mix(DK, LT, step(.36, .22, nb)), inn * .55)
        col = mix(col, DK, bell(q[:, 2], .0170, .0016) * .6)
        return tinted(mud(col, c, 1.0, .04), 1, rough=.45)

    def s_paint(c):
        P = c.P
        q = f_(P)
        a, _ = leg_uv(P)
        z = P[:, 2]
        leg = z > .100
        u = np.where(leg, a * .060, np.arctan2(q[:, 0], q[:, 2] - .055) * .045)
        v = np.where(leg, z, q[:, 1])
        yn = T.yarn(P, u, v, F(.0098))
        col = fabric(c, 145, .10, 1.0)
        col = np.clip(col * (.66 + .46 * yn)[:, None], 0, 1)
        hl = np.maximum(step(-.108, -.114, q[:, 1]), step(.098, .104, q[:, 1]) * (z < .098))       # darned toe and heel in another wool
        t = step(.0058, .0050, np.abs(np.abs(z - .1745) - .0085))
        M = np.maximum(hl, t)
        col = mix(col, col * hexc("#A2523F") * 1.25, M)
        return tinted(T.grime(col, c, np.clip(step(.05, .03, z) * .5 + .06, 0, 1), hexc("#6E563B"), 26), 0, 1 - M, rough=.96)

    def det(P):
        q = f_(P)
        a, _ = leg_uv(P)
        z = P[:, 2]
        leg = z > .100
        d = np.stack([sock(P), strap(P), bed(P)], 1).argmin(1)
        u = np.where(leg, a * .060, np.arctan2(q[:, 0], q[:, 2] - .055) * .045)
        y = across(q)
        g = np.minimum(np.abs(np.abs(y) - .013), np.abs(np.abs(y) - .0045))
        nb = np.hypot((q[:, 0] / .011 + .5 * (np.floor(q[:, 1] / .0095) % 2)) % 1 - .5, (q[:, 1] / .0095) % 1 - .5)
        return np.where(d == 0, .0019 * T.yarn(P, u, np.where(leg, z, q[:, 1]), F(.0098)), np.where(d == 1, .0010 * step(.0030, .0022, g), .0016 * step(.40, .20, nb) * (foot_out(q, FW - .004) < -.010) * (z > .028))).astype(F)
    shoe_part(av, [(sock, s_paint), (strap, strap_paint), (bed, bed_paint)], 2550, .20, det)
    return av


def shoes_rubber():
    """Rubber boots; the trousers' hems disappear inside. A: rubber. B: sole, toe cap and rim."""
    av = Avatar("Shoes_Rubber", 1024)
    av.title, av.colours = "Lastik Çizme", ("#4F5B3A", "#2E2D29")
    TOP = .276
    f_ = lambda P: mx(P) - FC

    def shaft(P, r=0.):
        p = mx(P)
        d = cone(p, (.160, .104, .085), (.150, .098, .190), .083 - r, .1035 - r)
        return smin(d, cone(p, (.150, .098, .190), (.1465, .086, .300), .1035 - r, .0985 - r), .02)

    def boot_(P):
        q = f_(P)
        z = q[:, 2]
        d = upper(q, FW * .97, FL_, .058, .12, .080)
        d = smin(d, shaft(P), .030)
        a, _ = leg_uv(P)
        d = d + .0045 * T.fold(z - .118 - .010 * np.cos(a), .008) * step(.25, -.35, np.cos(a) * -1) + .0040 * T.fold(z - .142 + .010 * np.cos(a - .4), .008) * step(.3, -.3, -np.cos(a))      # it gives at the ankle
        d = smin(d, smax(np.abs(shaft(P)) - .0052, np.abs(z - TOP + .012) - .0115, .004), .003)      # rim
        d = smax(d, z - TOP - .012 * np.cos(a), .003)
        d = smax(d, -np.maximum(shaft(P, .0075), .150 - z), .003)
        cap = np.maximum(q[:, 1] + .095 + 1.8 * q[:, 0] ** 2, z - .080)
        heel = np.maximum(.112 - q[:, 1], z - .105 + .3 * np.abs(q[:, 0]))
        d = smin(d, smax(d - .0036, np.minimum(cap, heel), .003), .002)
        loop = np.where(X(P) > .15, np.maximum(np.abs(q[:, 1] - .075) - .011, np.abs(shaft(P) - .0060) - .0030), 9)
        return np.minimum(d, np.maximum(loop, np.abs(z - TOP + .040) - .020)).astype(F)

    def sole(P):
        q = f_(P)
        o = foot_out(q, FW - .001)
        d = smax(o, np.abs(q[:, 2] - .021) - .021, .006)
        gr = np.maximum(np.abs((q[:, 1] / .034) % 1 - .5) * .034 - .0055, q[:, 2] - .013)
        hl = np.maximum(np.abs(q[:, 1] - .035) - .020, q[:, 2] - .011)                               # the arch in front of the heel
        return np.maximum(d, -np.minimum(gr, hl))

    def paint(c):
        P = c.P
        q = f_(P)
        z = q[:, 2]
        a, _ = leg_uv(P)
        inn = step(.004, .0065, -shaft(P)) * (z > .145)
        col = GREY * F(.95) * (1 + .16 * (fbm(P, 22, 3, 151) - .5))[:, None]
        col = mix(col, LT, np.clip(c.edge, 0, 1) * .40 + step(.62, .82, vnoise(P @ rotm(20, 30, 10), (44, 44, 260), 153)) * step(.4, .6, fbm(P, 12, 2, 4)) * .40)
        cap = np.maximum(q[:, 1] + .095 + 1.8 * q[:, 0] ** 2, z - .080)
        heel = np.maximum(.112 - q[:, 1], z - .105 + .3 * np.abs(q[:, 0]))
        rm = np.abs(z - TOP + .012 - .006 * np.cos(a)) - .0125
        k = np.minimum(np.minimum(cap, heel), rm)
        b = step(.0010, -.0010, k)
        col = mix(col, DK * .8, bell(k, .001, .0016) * .7)
        sp = step(.48, .86, .55 * vnoise(P, 60, 9) + .25 * vnoise(P, 150, 10) + .75 * step(.095, .035, z) - .12)
        sp = np.maximum(sp, step(.80, .84, vnoise(P, 85, 11)) * step(.17, .08, z) * .8)             # and single splashes
        col = mix(col, hexc("#6E563B") * (.85 + .3 * fbm(P, 50, 3, 12))[:, None], sp * .75)
        col = mix(col, DK * .35, inn)
        return tinted(mud(col, c, 1.1, .12), (1 - b) * (1 - sp * .75) * (1 - inn), b * (1 - sp * .75) * (1 - inn), rough=np.clip(.30 + .55 * sp + .5 * inn, 0, .95))

    def sole_paint(c):
        z = c.P[:, 2]
        col = mix(GREY * F(.9), LT, np.clip(c.edge, 0, 1) * .4)
        col = mix(col, DK, bell(z, .0320, .0016) * .7)
        return tinted(mud(col, c, 1.5, .06), 0, .85, rough=.75)
    shoe_part(av, [(boot_, paint), (sole, sole_paint)], 2550, .30, lambda P: .0006 * (fbm(P, 60, 2, 3) - .5), .0044, .85)
    return av


def shoes_oxford():
    """Scuffed leather shoes with a toe cap and laces, thin socks. A: leather. B: socks."""
    av = Avatar("Shoes_Oxford", 1024)
    av.title, av.colours = "Eski Kundura", ("#5A3520", "#3C4148")
    f_ = lambda P: mx(P) - FC
    rim = lambda q: q[:, 2] - .108 - .34 * np.clip(.045 - q[:, 1], 0, .06) * step(.050, .030, np.abs(q[:, 0])) - .13 * np.clip(q[:, 1] - .05, 0, .10)      # the opening: low at the ankles, higher at tongue and heel

    def up(P):
        q = f_(P)
        d = upper(q, FW * .93, FL_ * 1.0, .049, .15, .066, .050)
        d = smax(d, rim(q), .005)
        d = smax(d, -np.maximum(ankle(P, .0030, .3), .085 - q[:, 2]), .003)
        ln = laces(q, FL_)
        d = np.minimum(d, np.maximum(smax(d - .0052, ln, .003), rim(q) + .004))
        cap = q[:, 1] + .092 + .008 * np.cos(np.arctan2(q[:, 0], q[:, 2] - .03) * 2)
        d = smin(d, smax(d - .0018, cap, .002), .001)
        return d

    def sole(P):
        q = f_(P)
        o = foot_out(q, FW - .008)
        d = smax(o, np.abs(q[:, 2] - .0205) - .0205, .004)
        arch = np.maximum(np.abs(q[:, 1] - .028) - .040, q[:, 2] - .013 + 8 * (q[:, 1] - .028) ** 2)  # a real heel
        return np.maximum(d, -arch)

    def lines(P):
        q = f_(P)
        a = np.arctan2(q[:, 0], q[:, 2] - .03)
        cap = q[:, 1] + .092 + .008 * np.cos(a * 2)
        yz = np.stack([q[:, 1], q[:, 2]], 1)
        qu = polyline(yz, [(-.036, .130), (-.044, .098), (-.018, .070), (.012, .040)])
        he = polyline(yz, [(.106, .160), (.090, .105), (.098, .070), (.116, .040)])
        s = .72 * q[:, 1] + .69 * q[:, 2] - .30 * np.abs(q[:, 0])
        ey = np.where((np.abs(s - .064) < .043) & (q[:, 2] > .085) & (q[:, 1] < .05), np.hypot(((s / .0215) % 1 - .5) * .0215, np.abs(q[:, 0]) - .0415), 9)
        out = np.abs(q[:, 0]) > .036
        return q, a, cap, (np.where(out, qu[0], 9), qu[1]), (np.where(out, he[0], 9), he[1]), ey, laces(q, FL_)

    def marks(P):
        q, a, cap, qu, he, ey, lc = lines(P)
        st, ho = np.zeros(len(q), F), np.full(len(q), 9, F)
        for d, al in ((cap, a * .055), qu, he):
            st = np.maximum(st, np.maximum(stitches(d - .0020, al, .0064, .0010), stitches(d - .0052, al + .003, .0064, .0010)))
            ho = np.minimum(ho, np.hypot(d - .0125, ((al / .0092) % 1 - .5) * .0092))
        on = (lc > .001) * (q[:, 2] > .046)
        return q, a, cap, qu, he, ey, lc, st * on, np.where(on > 0, ho, 9)

    def det(P):
        q, a, cap, qu, he, ey, lc, st, ho = marks(P)
        u = step(.044, .048, q[:, 2])
        h = .0005 * fbm(P, 130, 3, 4) * u + .0005 * st - .0011 * step(.0021, .0012, ho)
        for i, (y0, k) in enumerate(((-.074, .10), (-.062, -.08), (-.052, .05))):                     # the vamp breaks when he walks
            h = h - .0015 * bell(q[:, 1] - y0 - k * a * .05 + .006 * (vnoise(P, 60, i) - .5), 0, .0022) * step(1.25, .7, np.abs(a)) * u * (lc > .001)
        h = h + .0012 * bell(ey, .0042, .0012) - .0009 * bell(qu[0], 0, .0014) * u - .0009 * bell(he[0], 0, .0014) * u
        return (h - .0010 * bell(q[:, 2], .031, .0016)).astype(F)

    def paint(c):
        P = c.P
        q, a, cap, qu, he, ey, lc, st, ho = marks(P)
        z = q[:, 2]
        col = T.hide(c, hexc("#A8A29B"), hexc("#E6E0D8"), 161, .75)
        col = mix(col, hexc("#E6E0D8"), step(-.118, -.150, q[:, 1]) * step(.35, .65, vnoise(P, (50, 50, 90), 3)) * .55)      # scraped toe
        for d in (cap, np.abs(qu[0]), np.abs(he[0])):
            col = mix(col, hexc("#4A4540"), bell(d, .0008, .0014) * .75 * (lc > .001))
        for i, y0 in enumerate((-.074, -.062, -.052)):
            col = mix(col, hexc("#5A544E"), bell(q[:, 1] - y0 + .006 * (vnoise(P, 60, i) - .5), 0, .0024) * step(1.25, .7, np.abs(a)) * .45)
        col = mix(col, hexc("#CDBB98"), st * .65)
        col = mix(col, hexc("#2A2622"), step(.0021, .0012, ho) * .9)
        ring = step(.0060, .0052, ey) * step(.0022, .0030, ey)
        lw = step(.0010, -.0010, lc)
        col = mix(col, hexc("#1C1916"), step(.0026, .0018, ey) * (lw < .5))
        col = mix(col, hexc("#B08A48"), ring * (lw < .5))
        col = mix(col, hexc("#3A2E24") * (.8 + .5 * np.abs(np.sin((q[:, 0] + q[:, 1]) * F(TAU / .0052))))[:, None], lw)
        w = np.maximum(np.maximum(lw, ring), st * .65)
        dust = np.clip(step(.10, .03, z) * .35 + .05, 0, 1)
        return tinted(T.grime(col, c, dust, hexc("#7A6448"), 26), 1 - w, rough=np.clip(.52 + .3 * lw + .15 * dust + .3 * step(-.010, .0, rim(q)), 0, 1), metal=.8 * ring * (lw < .5))

    def sole_paint(c):
        P = c.P
        q = f_(P)
        z = q[:, 2]
        al = np.arctan2(q[:, 0], q[:, 1]) * .10
        so = mix(hexc("#2A211B"), hexc("#6A5442"), np.clip(c.edge, 0, 1) * .6 + .2 * vnoise(P, 50, 6))
        so = mix(so, hexc("#D8C09A"), stitches(np.where(c.S[:, 2] > .4, foot_out(q, FW - .008) + .0045, 9), al, .0075, .0011) * .9)
        return dict(col=mud(so, c, .9, .05), rough=.75, M=np.zeros((len(P), 3), F))
    shoe_part(av, [(up, paint), (sole, sole_paint), (lambda P: ankle(P, -.0015), sock_paint(1, 163, .95))], 2500, .23, det)
    return av


ITEMS = dict(Top_Jumpsuit=top_jumpsuit, Pants_Jumpsuit=pants_jumpsuit, Shoes_WorkBoot=shoes_workboot, Top_StripedShirt=top_stripedshirt, Top_TeeShirt=top_teeshirt, Top_TankTop=top_tanktop, Top_Vest=top_vest, Top_Hoodie=top_hoodie, Top_WorkShirt=top_workshirt, Top_Puffer=top_puffer, Top_Overalls=top_overalls, Pants_Striped=pants_striped, Pants_Jeans=pants_jeans, Pants_Cargo=pants_cargo, Pants_Sweat=pants_sweat, Pants_Shorts=pants_shorts, Shoes_Sneakers=shoes_sneakers, Shoes_Slippers=shoes_slippers, Shoes_Rubber=shoes_rubber, Shoes_Oxford=shoes_oxford)

if __name__ == "__main__":
    run(ITEMS)

"""
G-100: the uncle who takes over the show on the dancer ship, on the prisoner V3 skeleton (65 bones). Method: character_kit_g50.py,
helpers: build_traders_g50.py, build_traders_b_g50.py, build_guards_g54.py (all only imported).

  blender -b --factory-startup -P Tools/Blender/build_dayi_g100.py -- clay        shape only, grey (tile=500)
  ... -- mesh tex=1024                mesh and textures           ... -- paint     keep shape and UVs, paint again
  ... -- anim                         the four clips              ... -- sheet     pictures out of the exported files

Writes SourceArt/Art/Characters/G50/SK_Club_Dayi.fbx, Textures/T_Club_Dayi_BC/N/ORM.png, Anim_Club_Dayi_Dance/Walk/Thanks/Bow.fbx.
Pictures and the UV cache go to G50_PREVIEW (default Saved/G50/char).

The handkerchief hangs on two end bones of V3 that move nothing else (RightHandIndex4: all of it, RightHandMiddle4: its lower half),
so it can swing on its own while the hand holds it. Both turn only, they never move.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_traders_g50 as T  # noqa: E402
from build_traders_g50 import *  # noqa: E402,F403
from build_traders_b_g50 import front_hit_r, wisps  # noqa: E402
from build_guards_g54 import Mane, brow_locks, lid_corners, rumple, scalp, stubble, tash, unfold  # noqa: E402

NAME = "Club_Dayi"
SK = hexc("#DDA27C")
HAIR, HAIR_LT = hexc("#33261F"), hexc("#7D6552")
TASH, TASH_LT = hexc("#2C1F19"), hexc("#80604A")
WHITE, WHITE_LT, WHITE_DK = hexc("#E6E0D0"), hexc("#FFFDF3"), hexc("#A59C88")
PJ, PJ_LT, PJ_DK, PJ_A, PJ_B = hexc("#D3E0EA"), hexc("#F6FBFF"), hexc("#8296AC"), hexc("#3F68A8"), hexc("#B8404A")
SCARF, SCARF_LT, SCARF_DK = hexc("#C2236C"), hexc("#F0609C"), hexc("#6A0F40")
SLIP, SLIP_LT = hexc("#1F6E86"), hexc("#6FC0CE")
KC = (0, .06)                                                            # axis of the belly, for things that go round it


def ray_in(sdf, o, d, r1=.45, r0=.02, n=430):
    """First point on sdf coming from outside along o + d * r."""
    t = np.linspace(r1, r0, n)
    P = (A(*o)[None] + A(*d)[None] * t[:, None]).astype(F)
    return P[np.argmax(sdf(P) < 0)]


def drawn_hairs(u, v, pitch, length, width, seed=0, lean=0., wild=.5):
    """Mask 0..1 of short single hairs on a surface: one per cell of a jittered grid. u, v in metres; lean: their direction in radians from +v."""
    iu, iv = np.floor(u / F(pitch)).astype(np.int64), np.floor(v / F(pitch)).astype(np.int64)
    out = np.zeros(len(u), F)
    n = F(1 << 30)
    for a in (-1, 0, 1):
        for b_ in (-1, 0, 1):
            h = ((iu + a) * 73856093 ^ (iv + b_) * 19349663 ^ (seed * 83492791)) & 0x7fffffff
            r = [(((h * k) >> 7) & 0xffff).astype(F) / F(65536) for k in (1103, 7919, 15485, 32452)]
            x, y = u - (iu + a + r[0]) * F(pitch), v - (iv + b_ + r[1]) * F(pitch)
            an = lean + (r[2] - F(.5)) * F(2 * wild * math.pi)
            t = np.clip((x * np.sin(an) + y * np.cos(an)) / F(length) + F(.5), 0, 1)
            s = (t - F(.5)) * F(length)
            bend = F(.22 * length) * (r[3] - F(.5)) * (1 - (2 * t - 1) ** 2)
            d = np.hypot(x - s * np.sin(an) - bend * np.cos(an), y - s * np.cos(an) + bend * np.sin(an))
            w = F(width) * (F(1.) - F(.65) * t)
            out = np.maximum(out, step(1.25, .55, d / w))
    return out


def dayi():
    ch = Character(NAME)
    J = ch.J
    b = body(ch, belly=((0, -.036, .800), (.262, .246, .240)), chest=((0, .084, 1.010), (.204, .144, .170)), hips=((0, .088, .660), (.218, .176, .140)),
             sh=(.080, .074), slope=(.086, .070), neck=.102, leg=(.114, .092, .080), seat=.112, pec=.045)
    BARE = (.080, .080, .074, .066, .076, .069, .046)

    # ================================================================ skin of the body: shoulders, arms to the wrist, what the vest leaves free
    NAV = front(b.torso, 0, .838)[0]

    def skin_(P):
        d = smin(smin(b.torso(P), b.neck(P), .05), b.arms(P, BARE), .045)
        d = smax(d, -ell(P, NAV + A(0, .004, 0), (.013, .022, .010)), .012)                                          # belly button
        d = d + .0060 * bell(P[:, 2] - .955 + 2.2 * np.abs(np.abs(P[:, 0]) - .075) ** 2, 0, .007) * step(.15, .10, np.abs(P[:, 0])) * (P[:, 1] < 0)      # under the chest
        return d

    def hairs(P):
        x, z = np.abs(P[:, 0]), P[:, 2]
        fr = step(.06, -.02, P[:, 1])
        m = bell(P[:, 0], 0, .085) * step(.93, 1.02, z) * step(1.19, 1.12, z) * fr                                   # chest
        m = np.maximum(m, (bell(P[:, 0], 0, .018) + .7 * bell(np.hypot(P[:, 0], z - .838), 0, .05)) * step(.95, .90, z) * fr)      # down to the navel
        m = np.maximum(m, .55 * step(.30, .42, x) * (z > .9))                                                         # arms
        m = np.maximum(m, .60 * step(.12, .20, P[:, 1]) * step(1.02, 1.09, z) * step(.30, .20, x))                    # and the back
        back = P[:, 1] > .10
        body_ = np.maximum(drawn_hairs(P[:, 0], z, .0092, .017, .00085, 3, 0, .9), drawn_hairs(P[:, 0] + z * .3, z, .0125, .021, .00095, 5 + 0, 0, .7))
        return np.where(x > .30, arm_hairs(P), body_ * np.where(back, .8, 1)) * step(.04, .30, m) * np.clip(.45 + m, 0, 1)

    def arm_hairs(P):
        u = np.arctan2(P[:, 1] - .095, P[:, 2] - 1.055) * F(.066)
        v = np.abs(P[:, 0])
        sd = np.where(P[:, 0] > 0, F(1.3), F(0))
        return np.maximum(drawn_hairs(u + sd, v, .0098, .0175, .00075, 11, .55, .20), .8 * drawn_hairs(u + sd, v, .0135, .0140, .00070, 12, .25, .30))

    def skin_paint(c):
        P, z = c.P, c.P[:, 2]
        blush = .16 * bell(z, 1.17, .04) + .20 * step(.93, .98, np.abs(P[:, 2] * 0 + 1)) * bell(np.hypot(P[:, 0], z - .838), .02, .018)
        blush = blush + .22 * bell(np.abs(P[:, 0]), .405, .035) * step(.12, .18, P[:, 1])
        col = T.skin(c, SK, 5, blush)
        col = mix(col, hexc("#3A241A"), hairs(P) * .80)
        col = mix(col, SK * A(.62, .42, .36), step(.004, -.004, ell(P, NAV + A(0, .004, 0), (.013, .022, .010))) * .8)
        tan = step(.335, .350, np.abs(P[:, 0]) + .006 * vnoise(P, 30, 2)) * (P[:, 2] > .9)                              # farmer's tan: the T-shirt line
        col = mix(col, col * A(.90, .80, .72), tan * .8)
        return dict(col=grime(col, c, np.full(len(P), .08, F), SK * .5, 30), rough=.50)

    # ================================================================ undershirt
    HEM = lambda P: .800 + (.090 * np.exp(-(P[:, 0] / .115) ** 4) + .010 * np.sin(P[:, 0] * 45)) * (P[:, 1] < 0)        # rides up over the belly
    VF = [(-.01, 1.030), (.030, 1.034), (.068, 1.058), (.098, 1.108), (.112, 1.30), (.164, 1.30), (.168, 1.115), (.186, 1.035), (.232, .955), (.45, .930), (.45, .60), (-.01, .60)]
    VB = [(-.01, 1.085), (.040, 1.092), (.084, 1.130), (.112, 1.30), (.164, 1.30), (.166, 1.115), (.180, 1.045), (.232, .955), (.45, .930), (.45, .60), (-.01, .60)]

    def vest_cut(P):
        U = np.stack([np.abs(P[:, 0]), P[:, 2]], 1)
        t = step(.03, .13, P[:, 1])
        return (polygon(U, VF) * (1 - t) + polygon(U, VB) * t).astype(F)

    def vest_body(P):
        x, z = np.abs(P[:, 0]), P[:, 2]
        fr = step(.05, -.05, P[:, 1])
        r = .0060 * rumple(P @ rotm(0, 34, 0), (20, 8, 7), 5) * bell(x, .19, .05) * bell(z, .945, .05)                    # pulled from the arm holes
        r = r + .0055 * rumple(P, (6, 6, 26), 9) * bell(z, HEM(P) + .012, .020) * fr                                     # rolled up at the hem
        r = r + .0055 * rumple(P, (7, 7, 20), 12) * step(.10, .18, P[:, 1]) * bell(z, .88, .07)
        # taut between the two sides of the chest: no shirt falls into a crease
        d = smin(b.torso(P), ell(P, (0, -.012, .960), (.135, .100, .085)), .06)
        return d - F(.0112) - r

    def vest(P):
        d = vest_body(P)
        cut, h = vest_cut(P), HEM(P) - P[:, 2]
        band = step(-.0105, -.0085, np.maximum(cut, h))
        d = d - .0016 * band
        return smax(smax(d, cut, .005), h, .005)
    rib_u = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - KC[1])) * .235

    def vest_d(P):
        e = np.maximum(vest_cut(P), HEM(P) - P[:, 2])
        on = step(-.0085, -.0105, e)
        rib = .5 + .5 * np.cos(rib_u(P) * F(TAU / .0062))
        h = .0009 * rib * on + .0005 * np.sin(e * F(TAU / .0030)) * (1 - on)
        return h - .0010 * bell(e, -.0095, .0010) + .0007 * (fbm(P, 30, 3, 5) - .5)

    def vest_paint(c):
        P, z = c.P, c.P[:, 2]
        x = np.abs(P[:, 0])
        e = np.maximum(vest_cut(P), HEM(P) - z)
        col = cloth(c, WHITE, WHITE_LT, WHITE_DK, 2, .8)
        col = col * (.90 + .12 * (.5 + .5 * np.cos(rib_u(P) * F(TAU / .0062))) * step(-.0085, -.0105, e))[:, None]
        col = mix(col, WHITE_DK, bell(e, -.0095, .0012) * .55)
        fr = P[:, 1] < .0
        sw = np.maximum(bell(np.hypot(x - .215, z - .945), 0, .055), bell(P[:, 0], 0, .05) * bell(z, 1.0, .06) * .8 * fr)    # sweat: armpits, chest
        sw = np.maximum(sw, bell(P[:, 0], 0, .055) * bell(z, 1.02, .13) * (P[:, 1] > .1))
        swn = sw * (.35 + 1.15 * fbm(P, 11, 4, 7)) + .05 * (fbm(P, 60, 2, 8) - .5)
        s_ = step(.18, .52, swn)
        col = mix(col, hexc("#CDBE86"), s_ * .50)
        col = mix(col, hexc("#A98F4A"), (bell(swn, .27, .028) + .6 * bell(swn, .40, .025)) * .26)

        def blot(x0, z0, r, seed, k=.35):
            U = np.stack([P[:, 0] - x0, z - z0], 1)
            a = np.arctan2(U[:, 1], U[:, 0])
            w = vnoise(np.stack([np.cos(a) * 1.6, np.sin(a) * 1.6, a * 0 + seed], 1), 1., seed)
            return np.where(fr, np.hypot(U[:, 0], U[:, 1]) - r * (1 - k + 2 * k * w), F(9))
        tom = np.minimum.reduce([blot(.078, .955, .019, 1, .5), blot(.108, .932, .0075, 2), blot(.052, .925, .0060, 3), blot(.099, .985, .0045, 4), blot(.070, .905, .0085, 6), blot(.120, .965, .0035, 7)])
        run = np.where(fr, np.maximum(np.abs(P[:, 0] - .071 - .003 * np.sin(z * 90)) - .0032, np.abs(z - .925) - .024), 9)
        tom = np.minimum(tom, run)
        col = mix(col, hexc("#C23A1E"), step(.0012, -.0012, tom) * .80)
        col = mix(col, hexc("#7E1E10"), bell(tom, .0, .0016) * .45)
        col = mix(col, hexc("#E08A4A"), step(.010, .0, tom) * step(-.001, .001, tom) * .35)                              # oil round it
        tea = blot(-.092, .925, .034, 9, .3)
        col = mix(col, hexc("#A87A3E"), step(.001, -.002, tea) * .30 + bell(tea, 0, .0020) * .55)
        tea2 = blot(-.128, .965, .013, 11, .3)
        col = mix(col, hexc("#A87A3E"), step(.001, -.002, tea2) * .30 + bell(tea2, 0, .0016) * .5)
        hole = np.minimum(blot(-.030, .985, .0052, 13, .2), blot(-.040, .974, .0030, 14, .2))                             # moth
        col = mix(col, SK * .72, step(.0005, -.0008, hole))
        col = mix(col, WHITE_DK * .8, bell(hole, .0006, .0009) * .7)
        gr = .05 + .18 * bell(z, HEM(P), .03)
        return dict(col=grime(col, c, gr.astype(F), hexc("#7E705A")), rough=.86 - .12 * s_)

    # ================================================================ pyjama trousers, pulled up high
    waist = lambda P: .782 + .085 * step(-.12, .24, P[:, 1]) + .006 * np.sin(P[:, 0] * 14)
    ang = lambda q: np.arctan2(q[:, 0] - .158, -(q[:, 1] - .080))
    HEMP = .168
    legs_ = lambda P: smin(b.torso(P), b.legs(P), .055)
    WR = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - KC[1]))

    def pants(P):
        q, z = mx(P), P[:, 2]
        a, s_ = ang(q), (P[:, 0] > 0) * 7.
        lo = step(.36, .22, z)
        r = .0120 * lo * (.5 + .5 * np.sin(TAU * (z / .060 + .5 * np.sin(a + .8 + s_) + 1.3 * vnoise(P, 9, 3) + s_))) ** 1.3 * (.3 + .95 * vnoise(P, 14, 8))
        r = r + .0110 * rumple(q @ rotm(0, 14, 0), (6, 6, 18), 14) * bell(z, .41, .07)
        r = r + .0080 * rumple(q @ rotm(0, 38, 0), (22, 8, 7), 4) * bell(q[:, 0], .120, .055) * bell(z, .575, .055) * step(.04, -.05, q[:, 1])
        r = r + .0060 * rumple(q, (5, 5, 12), 31) * step(.10, .16, q[:, 1]) * step(.45, .55, z)
        w = waist(P)
        g = np.cos(WR(P) * 62 + 2.2 * np.sin(WR(P) * 7)) * .5 + .5
        r = r + .0060 * g * bell(z, w - .052, .030) * (.4 + .9 * vnoise(P, 12, 2)) + .0026 * g * step(w - .036, w - .030, z)            # gathered on the string
        band = .0050 * step(w - .034, w - .029, z)
        d = legs_(P) - F(.0195) - .010 * lo - r - band + .0050 * bell(z, w - .034, .0045)
        h = HEMP - .014 * step(.06, .15, q[:, 1]) + .005 * np.sin(a * 2 + s_)
        d = smax(smax(d, h - z, .006), z - w, .006)
        return np.maximum(d, -np.maximum(legs_(P) - F(.012) - .010 * lo, z - h - .035))                                # open at the ankles

    def stripes(c):
        P, n = c.P, np.abs(c.S)
        q = mx(P)
        side = n[:, 0] > n[:, 1] * 1.25
        return np.where(side, P[:, 1] + .006 * np.sin(P[:, 2] * 9), P[:, 0] + .010 * np.sin(P[:, 2] * 7 + (P[:, 0] > 0)))

    def pants_paint(c):
        P, z = c.P, c.P[:, 2]
        q, w = mx(P), waist(P)
        col = cloth(c, PJ, PJ_LT, PJ_DK, 4, 1.1)
        u = (stripes(c) / .0300) % 1
        wv = (.80 + .20 * np.sin(P[:, 2] * 1500))
        col = mix(col, PJ_A, step(.170, .145, np.abs(u - .30)) * .90 * wv)
        col = mix(col, PJ_LT, step(.030, .016, np.abs(u - .30)) * .75)
        col = mix(col, PJ_B, step(.045, .028, np.abs(u - .78)) * .90 * wv)
        col = mix(col, PJ_DK, step(.0045, .0010, np.abs(z - w + .034)) * .7)
        for k in (.012, .024):
            col = mix(col, PJ_LT, stitches(z - w + k, WR(P) * .24, .0085, .0010) * .7)
        col = mix(col, PJ_LT, stitches(z - HEMP - .022 - .005 * np.sin(ang(q) * 2 + (P[:, 0] > 0) * 7.), ang(q) * .09, .0095, .0011) * .6)
        fl = np.where((P[:, 1] < .06) & (z > .56), np.abs(P[:, 0] - .030 * step(.57, .62, z)), 9)
        col = mix(col, PJ_DK, step(.0050, .001, fl) * .7)
        # a patch on the knee, sewn by himself
        pd = np.where(P[:, 1] < .08, np.maximum(np.abs((P[:, 0] - .148) + .12 * (z - .395)) - .036, np.abs(z - .395 - .10 * (P[:, 0] - .148)) - .034), 9)
        chk = (np.floor((P[:, 0] + .2 * z) / .012) + np.floor((z - .2 * P[:, 0]) / .012)) % 2
        pc = mix(hexc("#D9A83C"), hexc("#9A5A24"), chk) * (.88 + .2 * vnoise(P, 200, 2))[:, None]
        col = mix(col, pc, step(.0010, -.0010, pd))
        col = mix(col, PJ_DK * .6, bell(pd, .0010, .0014) * .6)
        cr = np.maximum(step(.0011, .0005, np.abs(pd + .0005)) * 0, stitches(pd + .0005, P[:, 0] + z, .0125, .0042, .22))
        col = mix(col, hexc("#7A1F2A"), cr * .95)
        gr = .04 + .26 * step(HEMP + .10, HEMP, z)
        ins = c.S[:, 2] < -.75
        col = np.where(ins[:, None] & (z < .22)[:, None], col * .45, col)
        return dict(col=grime(col, c, gr, hexc("#6E6252")), rough=.86)

    def pants_d(P):
        z, w = P[:, 2], waist(P)
        q = mx(P)
        pd = np.where(P[:, 1] < .08, np.maximum(np.abs((P[:, 0] - .148) + .12 * (z - .395)) - .036, np.abs(z - .395 - .10 * (P[:, 0] - .148)) - .034), 9)
        h = .0004 * cloth_weave(P, 1300) + .0012 * (fbm(P, 26, 3, 5) - .5) + .0012 * rumple(P, (9, 9, 28), 34, 4)
        h = h + .0009 * stitches(z - HEMP - .022 - .005 * np.sin(ang(q) * 2 + (P[:, 0] > 0) * 7.), ang(q) * .09, .0095)
        for k in (.012, .024):
            h = h + .0007 * stitches(z - w + k, WR(P) * .24, .0085)
        return h + .0018 * step(.0015, -.0015, pd) + .0012 * stitches(pd + .0005, P[:, 0] + z, .0125, .0042, .22)

    # the string: a bow in front
    B0, BN = front(pants, 0, .766)
    BB = basis(BN)
    bq = lambda P: (P - B0 - BN * F(.007)) @ BB

    def bow(P):
        q = bq(P)
        m = mx(q)
        d = chain(m, curve([(.004, 0, 0), (.030, .008, .020), (.058, .010, .008), (.052, .004, -.016), (.026, .004, -.014), (.004, 0, 0)], 4), [.0052] * 21, .002)
        d = np.minimum(d, ell(q, (0, .004, 0), (.0105, .0100, .0095)))
        for s, L in ((1, .100), (-1, .128)):
            t = curve([(0, .002, -.004), (.014 * s, .008, -.030), (.022 * s, .005, -.066), (.020 * s + .006, .002, -L)], 4)
            d = np.minimum(d, chain(q, t, [.0046] * 13))
            d = np.minimum(d, cone(q, tuple(t[-1]), tuple(t[-1] - A(-.002 * s, 0, .014)), .0066, .0078))
        return d

    # ================================================================ the dancer's coin scarf, tied anyhow
    SB = lambda P: smin(smin(b.torso(P), b.legs(P), .10), ell(P, (0, .03, .640), (.190, .180, .100)), .05) - F(.0300)
    A0 = .62                                                              # where the point of the cloth hangs: his left thigh
    top = lambda a: .672 + .042 * np.sin(a + .10) + .006 * np.sin(a * 5 + 1)
    wrap = lambda a: (a + math.pi) % TAU - math.pi
    low = lambda a: top(a) - .062 - .092 * np.exp(-np.abs(wrap(a - A0) / .62) ** 1.6) - .030 * np.exp(-(wrap(a - 2.9) / .7) ** 2)

    def scarf(P):
        a, z = WR(P), P[:, 2]
        t, l = top(a).astype(F), low(a).astype(F)
        f = .0080 * rumple(P @ rotm(0, 20, 0), (9, 9, 26), 17) + .0040 * np.sin(a * 26 + 3 * vnoise(P, 9, 4)) * step(t - .02, l, z)
        pull = np.exp(-(wrap(a + .74) / .35) ** 2)
        f = f + pull * .0060 * (.5 + .5 * np.sin((z - t) * 330))
        d = np.abs(SB(P) - F(.0010) - f) - F(.0050)
        rol = np.hypot(SB(P) - f - F(.003), z - t + .004) - .0095                                                       # rolled at the top
        return smin(smax(d, np.maximum(z - t, l - z), .004), rol, .006)

    aa = np.linspace(-math.pi, math.pi, 721)
    W0 = np.array([ray_in(SB, (0, KC[1], float(low(x))), (math.sin(x), -math.cos(x), 0)) for x in aa], F)
    al = np.concatenate([[0], np.cumsum(np.sqrt((np.diff(W0, axis=0) ** 2).sum(1)))])
    n_c = int(al[-1] / .0262)
    CO = []
    for i in range(n_c):
        k = int(np.argmin(np.abs(al - (i + .5) * al[-1] / n_c)))
        p, n = W0[k], grad(SB, W0[k][None], .01)[0]
        n = n - A(0, 0, .75) * n[2]
        CO.append((p + n * F(.0085 + .0035 * (i % 2)) - A(0, 0, .0085), n))
    CP, CN = np.array([c[0] for c in CO], F), np.array([c[1] / np.sqrt((c[1] ** 2).sum()) for c in CO], F)

    def near_coin(P):
        d = ((P[:, None] - CP[None]) ** 2).sum(2)
        return d.argmin(1)

    def coins(P):
        d = np.full(len(P), 9, F)
        D2 = np.sqrt(((P[:, None] - CP[None]) ** 2).sum(2))
        order = np.argsort(D2, 1)[:, :3]
        for j in range(3):
            i = order[:, j]
            q = P - CP[i]
            h = (q * CN[i]).sum(1)
            r = np.sqrt(np.maximum((q * q).sum(1) - h * h, 0))
            e = np.maximum(r - .0135, np.abs(h) - .0021)
            d = np.minimum(d, e)
        return d

    def coin_paint(c):
        i = near_coin(c.P)
        q = c.P - CP[i]
        h = (q * CN[i]).sum(1)
        r = np.sqrt(np.maximum((q * q).sum(1) - h * h, 0))
        m = metal(c, hexc("#EFA624"), GOLD_DK, hexc("#FFDC78"), 3, .24)
        col = mix(m["col"], GOLD_DK, bell(r, .0102, .0012) * .7)
        col = mix(col, hexc("#FFE08A"), bell(r, .0125, .0011) * .5 + bell(r, 0, .0042) * .25)
        return dict(col=col, rough=m["rough"], metal=.72)

    def sew(P):
        """Small coins sewn on in rows: distance to the nearest one's edge."""
        a, z = WR(P), P[:, 2]
        u = np.interp(a, aa, al).astype(F)
        l = low(a).astype(F)
        d = np.full(len(P), 9, F)
        for k, (h, r, pit) in enumerate(((.020, .0074, .0200), (.041, .0060, .0200), (.062, .0060, .0200), (.083, .0060, .0200), (.104, .0060, .0200))):
            v = z - l - h
            on = l + h + .012 < top(a)
            x = ((u / pit + .5 * (k % 2)) % 1 - .5) * pit
            d = np.where(on, np.minimum(d, np.hypot(x, v) - r), d)
        return d.astype(F)

    def scarf_paint(c):
        P, a = c.P, WR(c.P)
        z = P[:, 2]
        t, l = top(a).astype(F), low(a).astype(F)
        col = cloth(c, SCARF, SCARF_LT, SCARF_DK, 6, 1.3)
        col = col * (.86 + .22 * vnoise(np.stack([a * 90, z * 12, a * 0], 1), 1., 5))[:, None]
        u = np.interp(a, aa, al).astype(F)
        zz = np.abs(((u / .020) % 1) - .5) * .020
        tr = np.abs(z - l - .0065 - zz * .35) - .0014
        col = mix(col, GOLD, step(.0006, -.0006, tr) * .9)
        d = sew(P)
        g = step(.0006, -.0006, d)
        m = metal(c, hexc("#EFA624"), GOLD_DK, hexc("#FFD868"), 5, .26)
        col = mix(col, mix(m["col"], hexc("#FFE08A"), bell(d, -.0045, .0018) * .5), g)
        col = mix(col, SCARF_DK * .7, bell(d, .0012, .0012) * .6)
        gt = np.maximum(g, step(.0006, -.0006, tr))
        return dict(col=col, rough=np.where(gt > .5, .26, .55).astype(F), metal=gt * .70)
    scarf_d = lambda P: .0004 * vnoise(P, 800, 2) + .0014 * step(.0010, -.0008, sew(P)) + .0008 * (fbm(P, 40, 2, 3) - .5)
    AK = -.74
    K0 = ray_in(SB, (0, KC[1], float(top(np.array([AK]))[0]) - .026), (math.sin(AK), -math.cos(AK), 0))
    KB = basis(A(math.sin(AK), -math.cos(AK), 0))
    kq = lambda P: (P - K0) @ KB

    def knot(P):
        q = kq(P)
        d = ell(q, (0, .020, 0), (.030, .024, .024)) - .004 * np.sin(q[:, 0] * 160 + q[:, 2] * 190)
        d = smin(d, torus(q, (0, .020, 0), .021, .0095, rotm(18, 74, 0), (1.05, .9)), .004)
        for i, (x1, L, w, y1) in enumerate(((-.034, .150, .030, .022), (.026, .105, .026, .030), (.030, -.050, .020, .034))):
            s = np.clip(-q[:, 2] / F(L), 0, 1) if L > 0 else np.clip(q[:, 2] / F(-L), 0, 1)
            cx, cy = x1 * s ** .8, .018 + y1 * np.sin(s * 2.4) * .8
            hw = .010 + w * s
            e = np.maximum(np.abs(q[:, 0] - cx) - hw, np.abs(q[:, 1] - cy - .0080 * np.sin((q[:, 0] - cx) * 150 + i) * s) - .0048)
            zc = np.abs(q[:, 2] + L * .5) - abs(L) * .5 - .012 * np.sin((q[:, 0] - cx) / hw * 1.2 + i)
            d = smin(d, smax(e, zc, .004), .005)
        return d
    kn_coin = [K0 + KB @ A(x, y, z) for x, y, z in ((-.062, .036, -.160), (-.030, .038, -.166), (.004, .044, -.112), (.046, .044, -.112))]

    # ================================================================ socks in plastic slippers
    SO = A(.163, .018, 0)

    def foot(P):
        q, z = mx(P), P[:, 2]
        d = ell(q, (.164, -.064, .062), (.057, .094, .038))
        d = smin(d, chain(q, [(.162, -.02, .070), (.160, .070, .074), (.160, .122, .066)], [.046, .046, .044]), .04)
        d = smin(d, cone(q, (.160, .104, .08), (.163, .094, .27), .048, .054), .04)
        return d - .0080 * step(.11, .15, z) * (.5 + .5 * np.sin(TAU * (z / .030 + .35 * np.sin(np.arctan2(q[:, 0] - .162, q[:, 1] - .09) + (P[:, 0] > 0) * 2) + .6 * vnoise(P, 11, 2))))
    TOE = A(.134, -.140, .056)

    def sock(P):
        q = mx(P)
        d = smax(foot(P), P[:, 2] - .255, .004)
        hole = np.where(P[:, 0] > 0, sphere(P, TOE + A(-.004, -.020, .002), .026), 9)
        return smin(d, np.where(P[:, 0] > 0, torus(P, TOE + A(-.001, -.004, 0), .0215, .0042, rotm(90, 0, -12)), 9).astype(F), .003) if hole is None else smin(d, np.where(P[:, 0] > 0, torus(P, TOE + A(-.001, -.004, 0), .0205, .0046, rotm(90, 0, -12)), 9).astype(F), .004)
    toe = lambda P: smin(ell(P, TOE + A(-.002, -.018, .001), (.0200, .030, .0185)), ell(P, TOE + A(0, .01, 0), (.018, .03, .016)), .008)

    def sole(P):
        q = mx(P) - SO
        w, l = .0640, .168
        wy = (w + .008) * (1 - .14 * bell(q[:, 1], .02, .06) - .08 * step(.02, l, q[:, 1]))
        ry = np.clip(np.abs(q[:, 1]) - (l + .006 - wy), 0, None)
        out = np.sqrt(q[:, 0] ** 2 + ry * ry) - wy
        th = .024 + .008 * step(-.02, .12, q[:, 1])
        d = smax(out, np.abs(q[:, 2] - th / 2) - th / 2, .006)
        lip_ = np.maximum(np.abs(out + .004) - .0045, np.abs(q[:, 2] - th) - .0045)
        d = smin(d, lip_, .004)
        return np.maximum(d, -np.maximum(np.abs(out + .0) - .0022, np.abs(q[:, 2] - th * .5) - .0022))

    def strap(P):
        q = mx(P)
        y = P[:, 1]
        y0, y1 = -.112 + 2.2 * (q[:, 0] - .164) ** 2 * 3, -.006 - 14 * np.clip(np.abs(q[:, 0] - .164) - .02, 0, 1) ** 2
        reg = np.maximum(np.maximum(y0 - y, y - y1), .012 - P[:, 2])
        hull = smin(foot(P), box(q, (.163, -.055, .020), (.060, .10, .012), .01), .03)
        d = smax(np.abs(hull - F(.0085)) - F(.0050), reg, .005)
        rim = np.maximum(np.abs(hull - F(.0095)) - .0068, np.maximum(np.minimum(np.abs(y - y0 - .004), np.abs(y - y1 + .004)) - .0045, .012 - P[:, 2]))
        return smin(d, smax(rim, reg - .003, .003), .003)

    def sock_paint(c):
        P, z = c.P, c.P[:, 2]
        col = cloth(c, hexc("#DCD6C6"), hexc("#F6F1E4"), hexc("#A79D88"), 7)
        col = mix(col, PJ_B * .95, step(.0060, .0045, np.abs(z - .150)))
        col = mix(col, PJ_A * .9, step(.0060, .0045, np.abs(z - .170)))
        q = mx(P)
        col = mix(col, hexc("#8E836E"), step(.062, .036, z) * .55 + .5 * step(.115, .150, P[:, 1]) * step(.12, .07, z))
        return dict(col=grime(col, c, .12 + .10 * step(.09, .04, z), hexc("#6A5C46")), rough=.93)

    def toe_paint(c):
        P = c.P
        col = T.skin(c, SK, 4, np.full(len(P), .35, F))
        q = P - TOE - A(-.002, -.036, .014)
        e = np.hypot(q[:, 0] / .0110, q[:, 1] / .0110)
        on = c.S[:, 2] > .05
        col = mix(col, hexc("#E9CFA0"), step(1.05, .95, e) * on)
        col = mix(col, hexc("#7A4630"), bell(e, 1.12, .10) * on * .8)
        return dict(col=col, rough=.45)

    def slip_paint(c):
        P = c.P
        q = mx(P) - SO
        v = fbm(P, 30, 3, 2)
        col = mix(SLIP, SLIP * 1.25, step(.4, .7, v) * .5)
        col = mix(col, SLIP_LT, np.clip(c.edge * 1.2, 0, 1) * .45)
        scr = step(.80, .92, vnoise(P @ rotm(20, 10, 35), (300, 30, 60), 6)) * step(.5, .7, v)
        col = mix(col, SLIP_LT, scr * .4)
        low_ = P[:, 2] < .010
        col = np.where(low_[:, None], col * .55, col)
        return dict(col=grime(col, c, .10 + .35 * step(.035, .0, P[:, 2]), hexc("#6A5A44")), rough=.30 + .30 * step(.03, .0, P[:, 2]))

    def slip_d(P):
        q = mx(P) - SO
        top_ = step(.035, .050, P[:, 2])
        dots = np.hypot(((q[:, 0] / .012) % 1 - .5) * .012, ((q[:, 1] / .012 + .5 * (np.floor(q[:, 0] / .012) % 2)) % 1 - .5) * .012)
        rb = .5 + .5 * np.cos(q[:, 0] * F(TAU / .0090))
        return .0012 * rb * top_ + .0007 * step(.0040, .0030, dots) * (1 - top_)

    # ================================================================ head
    E = (.0650, -.1500, 1.500)
    KW = dict(skull=((0, .020, 1.572), (.170, .186, .186)), jaw=((0, -.010, 1.408), (.172, .158, .134)), chin=((0, -.128, 1.300), (.046, .042, .034)),
              nape=((0, .112, 1.385), (.122, .084, .088)), ridge=.037, cheek=((.106, -.122, 1.436), (.062, .058, .050)), eye=E, er=.0420,
              lid=(.0160, -.10), low=.0185, bag=2.7, ear=1.30, ear_out=.014, folds=1.6, jowl=1.35,
              nose=big_nose(-.004, 1.25, ((0, -.254, 1.450), (.056, .054, .050)), .048, top=1.548, r=(.021, .028, .040)),
              mouth=NS(z=1.318, w=.066, c=.62, skew=.02, open=.034, up=.0060, lo=.0115))
    CORNER = lid_corners(E, .0420, .0160, -.10, .0185, .032, False)
    f0 = face(**KW)
    MO, MO2 = [p + n * F(.0035) for p, n in (front(f0.head, .112, 1.428), front(f0.head, -.052, 1.642))]

    def more(P, q, d):
        d = CORNER(q, d)
        d = smin(d, ell(P, (0, .004, 1.272), (.122, .124, .076)), .05)                                               # fat under the jaw
        d = smin(d, sphere(P, MO, .0098), .004)                                                                     # wart
        d = smin(d, sphere(P, MO2, .0060), .006)
        nb = .0030 * (vnoise(P, 60, 4) - .5) * bell(norm(P - A(0, -.27, 1.45)), 0, .055)                              # pitted nose
        d = d + nb
        return d - .0040 * bell(P[:, 2] - 1.272 + 1.2 * P[:, 0] ** 2, 0, .007) * step(-.02, -.08, P[:, 1])              # one more chin
    f = face(**KW, extra=more)

    def head_more(c, r):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        col = r["col"]
        cheek_ = step(-.012, .006, big_nose(-.004, 1.25, ((0, -.254, 1.450), (.056, .054, .050)), .048, top=1.548, r=(.021, .028, .040))(P, q) - F(.006))      # not on the nose
        bagm = np.exp(-(((q[:, 0] - E[0]) / .036) ** 2 + ((z - E[2] + .040 - 3 * (q[:, 0] - E[0]) ** 2) / .012) ** 2)) * fr * cheek_
        col = mix(col, hexc("#7E5064"), bagm * .46)
        col = mix(col, SK * A(.62, .42, .42), bell(z - E[2] + .058 - 6 * (q[:, 0] - E[0]) ** 2, 0, .0032) * step(.046, .026, np.abs(q[:, 0] - E[0])) * fr * cheek_ * .55)
        vein = step(.86, .96, ridged(P + .01 * vnoise(P, 60, 2)[:, None], (120, 120, 160), 7)) * step(.062, .03, norm(P - A(0, -.27, 1.45)))
        col = mix(col, hexc("#A63030"), vein * .5)
        bald = step(1.600, 1.660, z - .10 * np.clip(P[:, 1] - .05, 0, 1))
        col = mix(col, mix(col, hexc("#F2B892"), .45), bald * bell(P[:, 0], .0, .12))
        spots = step(.70, .80, vnoise(P, 46, 12)) * bald
        col = mix(col, hexc("#A86C48"), spots * .40)
        for m, k in ((MO, .0098), (MO2, .0060)):
            col = mix(col, hexc("#7A4630"), step(k + .0030, k, norm(P - m)) * .8)
        stub = step(1.452, 1.40, z + .12 * step(.12, .18, q[:, 0])) * step(.07, -.02, P[:, 1]) * step(1.24, 1.27, z) * cheek_
        col = mix(col, hexc("#504C50"), stub * (.34 + .16 * fbm(P, 14, 2, 4)))
        col = mix(col, hexc("#2E2826"), stub * drawn_hairs(P[:, 0] + P[:, 1] * .8, z, .0056, .0052, .00068, 21, 0, .35) * .75)
        rough = r["rough"] * (1 - .62 * bald * (.75 + .25 * vnoise(P, 30, 5)))
        return dict(col=col, rough=np.clip(rough, .12, 1))

    # ---- moustache: thick under the nose, over the cheeks, tips up
    C_ = [tuple(p) for p in on_front(f.core, [(.006, 1.384), (.054, 1.380), (.102, 1.366), (.140, 1.356)], .020)] + [(.186, -.124, 1.362), (.216, -.112, 1.392), (.214, -.122, 1.424)]
    MC = curve(C_, 4)
    MR = curve([(.026,), (.040,), (.038,), (.031,), (.021,), (.013,), (.004,)], 4)[:, 0]
    TM = Mane(tash(MC, MR, 11, ((.0, .74, 8), (.18, .74, 8), (.46, .56, 5)), droop=40, flare=.014), 1.15, 340, 4, .0010)
    moustache = lambda P: np.minimum(TM.sdf(P), chain(mx(P), MC, MR * F(.70), .010))
    both = lambda *a: tuple(a) + tuple(-x for x in a)

    # ---- the hair that is left: a woolly ring round the back, and some of it combed right over the top
    HM = Mane(scalp(f.base, ((both(104, 114, 124, 134, 144, 154, 164, 174), 1.500, .100, 9, .0165, .014), (both(98, 109, 120, 131, 142, 153, 164, 175), 1.545, .100, 11, .0180, .018),
                             (both(94, 105, 116, 127, 138, 149, 160, 171), 1.590, .085, 12, .0165, .016), (both(88, 99, 111, 122, 133, 144, 156, 168), 1.622, .070, 14, .0125, .010), (both(112, 131, 150, 169), 1.425, .055, 10, .0095, .008)), 8), 1.6, 320, 6)

    def hair(P):
        y, z = P[:, 1], P[:, 2]
        a = np.arctan2(P[:, 0], -y)
        rag = lambda f_, k: vnoise(np.stack([a * f_, z * f_ * .25, a * 0], 1), 1., k) - F(.5)
        top_ = 1.612 + .030 * rag(9, 3) + .022 * rag(34, 5)
        fr = -.022 - y - .35 * np.clip(z - 1.50, 0, 1) - .9 * np.clip(1.47 - z, 0, 1) + .020 * (vnoise(np.stack([z * 55, z * 0, a * 0], 1), 1., 6) - F(.5)) + .012 * (vnoise(np.stack([z * 160, z * 0, a * 0], 1), 1., 9) - F(.5))
        low_ = 1.428 + .072 * step(.06, .0, y) + .018 * rag(8, 4) + .012 * rag(30, 7)
        reg = np.maximum(np.maximum(fr, z - top_), low_ - z)
        cap_ = np.maximum(f.base(P) - F(.0070) * step(.0, -.030, reg), reg)
        return smax(np.minimum(HM.sdf(P), cap_), -f.base(P) - .006, .002)
    C0 = A(0, .020, 1.560)

    def on_scalp(phi, psi, lift):
        p_, s_ = math.radians(phi), math.radians(psi)
        ds = A(math.sin(p_) * math.cos(s_), -math.sin(s_), math.cos(p_) * math.cos(s_))
        return ray_in(f.base, C0, ds, .34, .08, 520) + ds * F(lift), ds
    rnd, CB = random.Random(5), []
    for i, psi in enumerate((49, 35, 21, 6, -11, -29)):
        pts, w = [], rnd.uniform(-5, 5)
        end = -66 + rnd.uniform(-9, 14)
        for k, t in enumerate(np.linspace(0, 1, 8)):
            phi = 97 + (end - 97) * t
            ps = psi * (.62 + .38 * math.sin(math.pi * min(t * 1.25, 1) * .5)) + w * math.sin(t * 5 + i) - 14 * (1 - t) ** 3 + 5 * t * t
            p, ds = on_scalp(phi, ps, .0030 + .0015 * (i % 2) + .012 * t ** 6)
            pts.append(tuple(float(v) for v in p))
            if k == 4:
                out = tuple(float(v) for v in ds)
        CB.append((pts, rnd.uniform(.0150, .0190), out))
    # one lock has had enough and stands up
    a0 = [on_scalp(92, 14, .002)[0], on_scalp(62, 24, .005)[0], on_scalp(40, 30, .012)[0], on_scalp(20, 33, .044)[0], on_scalp(2, 38, .070)[0], on_scalp(-13, 45, .066)[0], on_scalp(-20, 51, .046)[0]]
    CB.append(([tuple(float(v) for v in p) for p in a0], .0165, (0, -.4, 1)))
    CM = Mane(CB, 3.4, 300, 12, .0008)
    MW = []
    for x, z, dx, dz in ((.034, 1.350, .008, -.030), (-.060, 1.346, -.016, -.026), (-.112, 1.340, -.022, -.018), (.090, 1.338, .020, -.024), (.150, 1.390, .004, .022), (-.140, 1.392, -.008, .024)):      # out of the moustache
        p, n = front(moustache, x, z)
        MW.append([tuple(p - n * F(.003)), tuple(p + n * F(.010) + A(dx * .4, 0, dz * .4)), tuple(p + n * F(.012) + A(dx, 0, dz))])
    for x, dx in ((.052, .003), (.040, -.003), (.061, .009), (-.050, -.004), (-.060, -.010)):                       # out of the nose
        z0 = 1.450 - .038
        MW.append([(x, -.236, z0 + .006), (x + dx * .5, -.244, z0 - .012), (x + dx, -.246, z0 - .028)])
    m1 = MO + grad(f0.head, MO[None], .004)[0] * F(.008)
    MW += [[tuple(m1), tuple(m1 + A(.010, -.014, .004)), tuple(m1 + A(.024, -.016, -.006))], [tuple(m1), tuple(m1 + A(-.002, -.016, .010)), tuple(m1 + A(.004, -.024, .022))]]
    for s in (1, -1):                                                                                               # out of the ears
        for dx, dy, dz in ((.030, -.022, .010), (.034, -.008, -.004), (.026, -.026, -.008), (.034, -.016, .018)):
            e0 = A(s * .206, .006, 1.482)
            MW.append([tuple(e0), tuple(e0 + A(s * dx * .55, dy * .6, dz * .3)), tuple(e0 + A(s * dx, dy, dz - .008))])
    for i, a in enumerate((100, 122, 146, 168, 190, 212, 236, 258)):
        a_, z0 = math.radians(a), (1.415, 1.385, 1.37)[i % 3]
        ds = A(math.sin(a_), -math.cos(a_), 0)
        p0 = ds * F(float(front_hit_r(f.base, ds, z0 + .02)) + .004) + A(0, 0, z0 + .02)
        MW.append([tuple(p0), tuple(p0 + ds * F(.012) - A(0, 0, .016)), tuple(p0 + ds * F(.026) - A(0, 0, .018) + A(.006 * (-1) ** i, 0, .002))])

    # ---- chest hair that comes out over the vest
    HC = []
    for i in range(22):
        x, z = rnd.uniform(-.066, .066), 1.052 + rnd.uniform(-.008, .085)
        if abs(x) > .030 + (z - 1.04) * .55:
            x *= .5
        p, n = front(skin_, x, z)
        s, u = rnd.choice((-1, 1)), rnd.uniform(.010, .017)
        HC.append([tuple(p), tuple(p + n * F(u) + A(s * .006, 0, -.004)), tuple(p + n * F(u * .9) + A(s * .016, 0, -.012)), tuple(p + n * F(u * .35) + A(s * .013, 0, -.022))])
    for x, z in ((.012, .878), (-.014, .872), (.004, .862), (-.020, .820), (.022, .822)):
        p, n = front(skin_, x, z)
        HC.append([tuple(p), tuple(p + n * F(.008) + A(x * .3, 0, -.006)), tuple(p + n * F(.006) + A(x * .7, 0, -.014))])

    # ---- gold chain
    cz = lambda a: 1.198 - .128 * max(math.cos(a), 0) ** 2.0
    lay = skin_                                                                                                    # goes under the straps
    CH = np.array([ray_in(lay, (0, .090, cz(a)), (math.sin(a), -math.cos(a), 0), .30) + A(math.sin(a), -math.cos(a), 0) * F(.0030) for a in np.linspace(-math.pi, math.pi, 97)], F)
    PD, PN = front(lay, 0, float(CH[48][2]) - .016)
    PD = PD + PN * F(.005)

    def pend(P):
        q = (P - PD) @ basis(PN)
        r = np.hypot(q[:, 0], q[:, 2])
        return np.minimum(smax(r - .0125, np.abs(q[:, 1]) - .0024 - .0010 * bell(r, .0105, .0020), .001), torus(P, PD + A(0, 0, .0150), .0042, .0013, basis(A(1, 0, 0))))

    # ---- handkerchief: held by one corner between finger and thumb
    H0, H1 = J["RightHandIndex4"], J["RightHandMiddle4"]
    HL = .30
    hq = lambda P: P - H0

    def hank_r(P):
        q = hq(P)
        s = np.clip(-q[:, 2] / F(HL), 0, 1.2)
        a = np.arctan2(q[:, 1], q[:, 0])
        w = np.sin(a * 3 + .8 + 2.2 * s) * .55 + np.sin(a * 7 + 2 - 1.6 * s) * .30 * step(.15, .6, s)
        R = .0065 + .068 * s ** .85 * (1 + .55 * w)
        return q, a, s, np.hypot(q[:, 0], q[:, 1] * 1.25) - R

    def hank_low(a):
        return HL * (.70 + .30 * np.abs(np.cos(a * 1.0 + .5)) ** 1.6)

    def hank(P):
        q, a, s, d = hank_r(P)
        d = d * .62
        lo = hank_low(a)
        d = np.maximum(d, -np.maximum(d + F(.0062), -q[:, 2] * -1 + .05))
        d = smax(d, np.maximum(-q[:, 2] - lo, q[:, 2] - .004), .002)
        tuft = smax(cone(q, (0, 0, -.006), (.006, -.004, .034), .0070, .0165) + .0040 * np.sin(np.arctan2(q[:, 1], q[:, 0]) * 5), q[:, 2] - .032 - .008 * np.sin(np.arctan2(q[:, 1], q[:, 0]) * 2), .002)
        return smin(d, tuft, .004)

    def hank_paint(c):
        q, a, s, _ = hank_r(c.P)
        col = cloth(c, hexc("#F4F0E6"), hexc("#FFFFFF"), hexc("#B9B2A2"), 3)
        e = hank_low(a) + q[:, 2]
        col = mix(col, PJ_B, np.maximum(step(.0040, .0030, np.abs(e - .020)), step(.0015, .0009, np.abs(e - .030))) * .9)
        col = mix(col, hexc("#C9BC92"), step(.55, .70, fbm(c.P, 18, 2, 6)) * .35)
        return dict(col=col, rough=.92)

    def hank_w(V, W, ix):
        t = step(.05, .22, H0[2] - V[:, 2])
        W = np.zeros_like(W)
        W[:, ix["RightHandIndex4"]], W[:, ix["RightHandMiddle4"]] = 1 - t, t
        return W

    def on_foot(z0, z1):
        def fn(V, W, ix):
            t = step(z0, z1, V[:, 2])
            W = np.zeros_like(W)
            for s, n in ((1, "Left"), (-1, "Right")):
                m = V[:, 0] * s > 0
                W[m, ix[n + "Foot"]], W[m, ix[n + "Leg"]] = 1 - t[m], t[m]
            return W
        return fn

    # ================================================================ parts
    def belly_w(V, W, ix):
        """The belly rides on the lowest spine bone alone: a nod of that bone makes it bounce."""
        g = step(.02, -.10, V[:, 1]) * step(.60, .69, V[:, 2]) * step(1.00, .88, V[:, 2]) * step(.34, .26, np.abs(V[:, 0])) * F(.88)
        W = W * (1 - g)[:, None]
        W[:, ix["Spine"]] += g
        return W
    car = lambda P: smin(smin(b.torso(P), b.neck(P), .05), smin(b.legs(P), b.arms(P, BARE), .001), .05)
    ch.carrier(car, ((-.66, -.34, .10), (.66, .36, 1.38)), 9, bone_mix=belly_w)
    BW, BWP = brow_locks(f, [(.000, 1.562, .0125), (.030, 1.567, .0150), (.066, 1.582, .0165), (.108, 1.572, .0140), (.152, 1.536, .0045)], .022, 3, .014, n=15)
    f.parts(ch, f.paint(SK, nred=.62, nc=(0, -.262, 1.448), blush=.55, shadow=0, lid_col=hexc("#A8664E"), lid_a=.55, extra=head_more), hexc("#6A4A26"),
            BW, BWP(HAIR * 1.05, HAIR_LT, .66, .45), (.07, -1, -.05), veins=1.0, pupil=10.5, teeth_p=f.teeth_paint(hexc("#E8D9A8"), gold=(-1,), gone=(2,)))
    ch.add(Part("moustache", moustache, ((-.245, -.33, 1.27), (.245, -.06, 1.47)), TM.paint(TASH * 1.15, TASH_LT, .55, .55), 1900, TM.relief, "Head", .0024, uv=1.35, shade=.7))
    ch.add(Part("hair", hair, ((-.27, -.08, 1.31), (.27, .27, 1.66)), HM.paint(HAIR * 1.15, HAIR_LT, .64, .55, lambda P: .75 * step(1.56, 1.45, P[:, 2])), 3300, HM.relief, "Head", .0032, uv=1.1))
    ch.add(Part("comb", CM.sdf, ((-.25, -.22, 1.52), (.25, .23, 1.90)), CM.paint(HAIR * 1.1, HAIR_LT, .50, .55), 1200, CM.relief, "Head", .0022, uv=1.2, shade=.8, cast=False, hide=False))
    ch.add(Part("wisps", lambda P: wisps(P, MW, .0024), ((-.27, -.32, 1.27), (.27, .27, 1.52)), hair_paint(HAIR, HAIR_LT, 5, .7), 480, None, "Head", .0018, uv=.7, shade=.3, cast=False, hide=False))
    ch.add(Part("chesthair", lambda P: wisps(P, HC, .0024), ((-.10, -.34, .76), (.10, .0, 1.18)), hair_paint(HAIR * 1.1, HAIR_LT, 6, .7), 420, None, None, .0018, uv=.6, shade=.3, cast=False, hide=False))
    ch.add(Part("skin", lambda P: smax(smax(skin_(P), np.abs(P[:, 0]) - .535, .003), np.maximum(.72 - P[:, 2], P[:, 2] - 1.345), .003), ((-.545, -.34, .71), (.545, .36, 1.355)), skin_paint, 4100,
                lambda P: .0003 * vnoise(P, 260, 1) , None, .0050, smooth=4, uv=1.0))
    ch.add(Part("vest", vest, ((-.33, -.34, .76), (.33, .34, 1.32)), vest_paint, 3000, vest_d, None, .0044, smooth=4, uv=1.15))
    ch.add(Part("pants", pants, ((-.34, -.34, .13), (.34, .36, .92)), pants_paint, 3250, pants_d, None, .0054, smooth=4, uv=1.0))
    many(ch, "bow", [(bow, lambda c: dict(col=mix(hexc("#EFE9DA"), hexc("#B8AE98"), step(.3, .7, .5 + .5 * np.sin((c.P[:, 0] + c.P[:, 2]) * 1500)) * .5), rough=.85))],
         (B0 - A(.075, .035, .160), B0 + A(.075, .05, .045)), 620, None, .0024, cast=False, hide=False, uv=1.0)
    ch.add(Part("scarf", scarf, ((-.36, -.36, .42), (.36, .36, .77)), scarf_paint, 2000, scarf_d, None, .0040, smooth=4, uv=1.15, hide=False))
    many(ch, "knot", [(knot, lambda c: dict(col=cloth(c, SCARF, SCARF_LT, SCARF_DK, 6, 1.6), rough=.55)), (lambda P: beads(P, kn_coin, .0085), metal)], (K0 - A(.10, .10, .185), K0 + A(.10, .10, .075)), 900, None, .0032, cast=False, hide=False, uv=1.0)
    ch.add(Part("coins", coins, (CP.min(0) - .02, CP.max(0) + .02), coin_paint, 1600, None, None, .0022, smooth=0, uv=.9, cast=False, hide=False))
    ch.add(Part("socks", sock, ((-.24, -.18, .015), (.24, .20, .262)), sock_paint, 1500, lambda P: .0008 * np.sin(np.arctan2(mx(P)[:, 0] - .162, P[:, 1] - .09) * 46) * step(.10, .13, P[:, 2]) + .0004 * vnoise(P, 500, 3), None, .0042, carry=False, uv=.8, bone_mix=on_foot(.105, .165)))
    ch.add(Part("toe", toe, (TOE - A(.03, .055, .03), TOE + A(.03, .04, .03)), toe_paint, 150, None, "LeftFoot", .0030, carry=False, hide=False, cast=False, uv=1.2))
    many(ch, "slippers", [(sole, slip_paint), (strap, slip_paint)], ((-.25, -.18, -.006), (.25, .21, .14)), 1500, None, .0036, carry=False, uv=.9, detail=slip_d, bone_mix=on_foot(.50, .60))
    many(ch, "chain", [(lambda P: cord(P, CH, .0026, .0080), lambda c: metal(c, GOLD, GOLD_DK, GOLD_LT, 2, .2)), (pend, metal)], ((-.20, -.30, 1.0), (.20, .32, 1.24)), 640, None, .0018, cast=False, hide=False, uv=.8, smooth=0)
    ch.add(Part("hankie", hank, (H0 - A(.12, .11, HL + .012), H0 + A(.12, .11, .045)), hank_paint, 1000, lambda P: .0004 * cloth_weave(P, 1400) + .0008 * (fbm(P, 60, 2, 3) - .5), None, .0030,
                carry=False, bone_mix=hank_w, cast=False, hide=False, uv=.9, shade=.8))
    
    def hairy_(c, r):
        P, x = c.P, np.abs(c.P[:, 0])
        m = np.maximum(step(.66, .60, x), .75 * step(.745, .725, x) * step(.665, .685, x)) * step(-.35, .25, c.S[:, 2])            # forearm, backs of the hands
        for s in ("Left", "Right"):
            for n in FINGERS:                                                                                     # and a tuft on every finger
                m = np.maximum(m, .9 * step(.011, .006, norm(P - (J[s + "Hand" + n + "1"] + J[s + "Hand" + n + "2"]) * F(.5) - A(0, 0, .010))) * (c.S[:, 2] > .3))
        r["col"] = mix(r["col"], hexc("#3A241A"), arm_hairs(P) * m * .80)
        tan = hexc("#C98A62")
        r["col"] = mix(r["col"], r["col"] * A(.90, .80, .72), np.full(len(P), .8, F))
        return r
    hands(ch, SK, extra=hairy_, puff=.0030, tris=3000, root=.465, red=.34)
    ch.arms["sdf"] = lambda P: b.arms(P, BARE)
    unfold(ch)
    if "clay" in ARGS:
        for s in (1, -1):                                                                                           # does V3's arm stay inside the new one at the cut?
            m = np.abs(ch.v3_co[:, 0] - s * .505) < .008
            print("[DAYI] V3 against the new arm at the cut: %.4f .. %.4f" % ((lambda d: (d.min(), d.max()))(b.arms(ch.v3_co[m], BARE))), flush=True)
    return ch


# ================================================================================================ pictures
def shots(name, tex, tile, clay, views, out):
    path = os.path.join(PREV, out)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=os.path.join(PREV if clay else OUT, "SK_%s.fbx" % name))
    ob = next(o for o in sc.objects if o.type == "MESH")
    textured(ob.data.materials[0], None if clay else tex)
    studio(sc)
    sc.cycles.samples = 48
    sc.render.resolution_x = sc.render.resolution_y = tile
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.lens, im = cam, 70, []
    with heavy():
        for i, (d, tg, h) in enumerate(views):
            d = Vector(d).normalized()
            cam.location = Vector(tg) + Vector((CX, 0, 0)) + d * h * 70 / 36
            cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(PREV, "_dayi_%d.png" % i)
            bpy.ops.render.render(write_still=True)
            im.append(load_png(sc.render.filepath))
            os.remove(sc.render.filepath)
    n = 3 if len(im) % 3 == 0 else len(im)
    save_png(np.concatenate([np.concatenate(im[i:i + n], 1) for i in range(0, len(im), n)][::-1], 0), path)
    print("[DAYI] picture", path, flush=True)


VIEWS = [((.0, -1, .06), (0, 0, .90), 2.0), ((-1, -.12, .06), (0, 0, .90), 2.0), ((.25, 1, .15), (0, 0, .90), 2.0),
         ((.12, -1, .02), (0, -.05, 1.49), .60), ((.85, -.8, .10), (0, -.05, 1.49), .60), ((.35, -1, .10), (0, -.10, .82), .80)]


# ================================================================================================ clips
BEAT = 15                                                                  # frames; 120 BPM at 30 fps
PIV = Vector((CX, .070, 0))
FWD = Vector((0, -1, 0))
ANK = dict(Left=(.1705, .107, .083), Right=(-.1685, .107, .083))          # rest ankles, sculpt space
s01 = lambda x: (lambda v: v * v * (3 - 2 * v))(min(max(x, 0.), 1.))
sn, cs = (lambda x: math.sin(TAU * x)), (lambda x: math.cos(TAU * x))


def turn(p, y, r):
    return Matrix.Rotation(math.radians(y), 3, "Z") @ Matrix.Rotation(math.radians(r), 3, "Y") @ Matrix.Rotation(math.radians(p), 3, "X")


def window(b, a0, a1, r=.35, n=32):
    """1 between the beats a0 and a1 of a loop of n beats, ramps of 2 r round both ends."""
    out = 0
    for k in (-n, 0, n):
        x = b + k
        out = max(out, s01((x - a0 + r) / (2 * r)) * s01((a1 + r - x) / (2 * r)))
    return out


def blend(items):
    """Weighted mean of nested numbers: [(weight, value)]."""
    items = [(w, v) for w, v in items if w > 1e-4]
    W = sum(w for w, _ in items)
    v0 = items[0][1]
    if isinstance(v0, dict):
        return {k: blend([(w, v[k]) for w, v in items]) for k in v0}
    if hasattr(v0, "__len__"):
        return tuple(blend([(w, v[i]) for w, v in items]) for i in range(len(v0)))
    return sum(w * v for w, v in items) / W


def grip(Index=22, Middle=24, Ring=28, Pinky=30, thumb=(12, 6), spread=0.):
    e = lambda v: tuple(v) if hasattr(v, "__len__") else (v, v, v)
    return dict(Index=e(Index), Middle=e(Middle), Ring=e(Ring), Pinky=e(Pinky), thumb=tuple(thumb), spread=float(spread))


PINCH = grip((46, 48, 30), (42, 46, 32), (30, 34, 26), (24, 30, 24), (30, 34))
OPEN = grip(8, 10, 12, 14, (4, -4), 9)


def hold(w, e, pt, pm, g, on="Spine2"):
    """Wrist, elbow hint, fingers, palm: in rest-pose sculpt space, carried along by a bone."""
    return dict(w=w, e=e, pt=pt, pm=pm, g=g, on=on)


TIP = {}                                                                   # wrist -> pinching finger tips, hand at rest


def measure(arm):
    for side in ("Left", "Right"):
        reset(arm)
        g = dict(PINCH)
        fingers(arm, side, thumb=g.pop("thumb"), spread=g.pop("spread"), **g)
        h = bone(arm, side + "Hand")
        TIP[side] = (bone(arm, side + "HandIndex4").head - h.head, bone(arm, side + "HandMiddle1").bone.head_local - h.bone.head_local)
    reset(arm)


def touch(side, tip, e, pt, pm, on="Head"):
    """hold() by the place where the pinching finger tips are."""
    off, mid = TIP[side]
    R = base.frame(Vector(pt), Vector(pm)) @ base.frame(mid, Vector((0, 0, -1))).transposed()
    return hold(tuple(Vector(tip) - R @ off), e, pt, pm, PINCH, on)


class Feet:
    """Steps: (beat off, beat on, x, y, yaw, lift, forward kick, sideways, toes up). Between two steps a foot stands."""
    def __init__(self, start, steps, n):
        self.s0, self.steps, self.n = start, sorted(steps), n

    def at(self, b):
        cur = self.s0
        for b0, b1, x, y, yaw, lift, kick, side, toes in self.steps:
            if b >= b1:
                cur = (x, y, yaw)
            elif b > b0:
                u = (b - b0) / (b1 - b0)
                k, h = s01(u), math.sin(math.pi * u)
                q = tuple(a + (c - a) * k for a, c in zip(cur, (x, y, yaw)))
                return dict(x=q[0] + side * h, y=q[1] - kick * h ** 1.4, yaw=q[2], z=lift * h ** .8, pitch=-toes * h)
        return dict(x=cur[0], y=cur[1], yaw=cur[2], z=0., pitch=0.)


def set_feet(arm, F_, yaw):
    """Feet given on the ground of the world while the body is turned by yaw. pitch > 0: heel up, < 0: toes up."""
    back = Matrix.Rotation(-math.radians(yaw), 3, "Z")
    for side in ("Left", "Right"):
        f = F_[side]
        foot = bone(arm, side + "Foot")
        rest = foot.bone.matrix_local.to_3x3().normalized()
        a = Vector(ANK[side]) + Vector((CX, 0, 0))
        ry = Matrix.Rotation(math.radians(f["yaw"]), 3, "Z")
        rp = Matrix.Rotation(math.radians(f["pitch"]), 3, "X")
        hinge = Vector((a.x, -.150, 0)) if f["pitch"] > 0 else Vector((a.x, .188, 0))
        p = hinge + rp @ (a - hinge)                                       # rolls over the ball or the heel
        p = PIV + ry @ (p + Vector((f["x"], f["y"], 0)) - PIV) + Vector((0, 0, f["z"]))
        t = PIV + back @ (p - PIV)
        R = back @ ry @ rp
        solve_limb(arm, side + "UpLeg", side + "Leg", side + "Foot", t, (back @ ry @ FWD + Vector((.22 if side == "Left" else -.22, 0, 0))).normalized(), -FWD)
        set_world_rot(arm, foot, R @ rest)


def posture(arm, p):
    """One frame. p: hips (x, y, z), hip/spine/mid/chest/head (pitch, yaw, roll), clav (left up, right up, left forward, right forward),
    yaw of the whole body, feet, arms {side: [(weight, hold)]}."""
    reset(arm)
    move_hips(arm, p["hips"])
    for n, v in (("Hips", p["hip"]), ("Spine", p["spine"]), ("Spine1", p["mid"]), ("Spine2", p["chest"]), ("Neck", tuple(.35 * v for v in p["head"])), ("Head", tuple(.65 * v for v in p["head"]))):
        pb = bone(arm, n)
        set_world_rot(arm, pb, turn(*v) @ pb.matrix.to_3x3().normalized())
    up, fw = p["clav"][:2], p["clav"][2:]
    for i, (n, s) in enumerate((("LeftShoulder", 1), ("RightShoulder", -1))):
        pb = bone(arm, n)
        set_world_rot(arm, pb, turn(0, -s * fw[i], -s * up[i]) @ pb.matrix.to_3x3().normalized())
    set_feet(arm, p["feet"], p["yaw"])
    for side in ("Left", "Right"):
        items = []
        for w, h in p["arms"][side]:
            if w > 1e-4:
                pb = bone(arm, h["on"])
                M = (pb.matrix @ pb.bone.matrix_local.inverted())
                R = M.to_3x3()
                items.append((w, dict(w=tuple(M @ (Vector(h["w"]) + Vector((CX, 0, 0))) - Vector((CX, 0, 0))), e=tuple(R @ Vector(h["e"])), pt=tuple((R @ Vector(h["pt"])).normalized()),
                                      pm=tuple((R @ Vector(h["pm"])).normalized()), g=h["g"])))
        a = blend(items)
        g = dict(a["g"])
        reach(arm, side, a["w"], a["e"], a["pt"], a["pm"], thumb=g.pop("thumb"), spread=g.pop("spread"), **g)
    if p["yaw"]:
        pb = bone(arm, "Hips")
        R = Matrix.Rotation(math.radians(p["yaw"]), 4, "Z")
        pb.matrix = Matrix.Translation(PIV) @ R @ Matrix.Translation(-PIV) @ pb.matrix
        bpy.context.view_layer.update()


def arms_of(b, snap=1.):
    """The holds he uses; b in beats."""
    B = .5 + .5 * cs(b)
    u = b % 1
    click = max(0, 1 - u / .16) if u < .5 else -s01((u - .55) / .3)         # + just snapped, - pressing finger on thumb
    k, q = max(click, 0), max(-click, 0)
    sg = grip(12 + 6 * q, (24 + 42 * k + 24 * q, 28 + 48 * k + 26 * q, 20 + 30 * k + 14 * q), 34 + 22 * k, 38 + 20 * k, (12 + 18 * q, 8 + 24 * q))
    w2 = sn(b / 2)
    return dict(
        snapL=hold((.500 + .020 * w2, -.050, 1.205 + .055 * (1 - B) - .040 * w2), (.75, .45, -.60), (.30, -.22, .93), (-.50, -.80, .05), sg),
        wideR=hold((-.505 + .020 * w2, -.060, 1.205 + .055 * (1 - B) + .040 * w2), (-.75, .45, -.60), (-.34, -.42, .84), (.42, -.86, -.20), PINCH),
        halayL=hold((.560, .000, 1.130 + .050 * (1 - B)), (.35, .55, -.75), (.88, -.25, .40), (.05, -.45, -.89), grip(16, 18, 20, 24, (10, 0), 5)),
        halayR=hold((-.440 + .050 * w2, -.050, 1.310 + .020 * (1 - B)), (-.90, .35, -.20), (-.12 + .36 * w2, -.30, .92), (.30, -.92, -.20), PINCH),
        shakeL=hold((.560, -.050, 1.060 + .02 * sn(2 * b)), (.25, .60, -.75), (.90, -.34, .22), (-.20, -.55, .80), OPEN),
        shakeR=hold((-.560, -.050, 1.060 - .02 * sn(2 * b)), (-.25, .60, -.75), (-.86, -.46, .20), (.20, -.62, .76), PINCH),
        twirl=hold((-.385 + .045 * cs(2 * b), .010 + .055 * sn(2 * b), 1.440), (-.95, .20, -.10), (-.36 + .36 * cs(2 * b), -.08 + .40 * sn(2 * b), .88), (.55, -.80, -.10), PINCH),
        slap=hold((.372 + .050 * (1 - B), -.190 - .040 * (1 - B), .935), (.95, .25, -.30), (-.58, -.76, -.26), (-.50, .62, -.60), grip(12, 12, 14, 16, (6, 0), 4), "Spine"),
        wingL=hold((.580, .010, 1.070), (.3, .5, -.8), (.96, -.20, .10), (0, -.20, -.98), OPEN),
        millL=hold((.500, -.030 + .170 * sn(b * 1.25), 1.120 + .190 * cs(b * 1.25)), (.55, .75, -.35), (.80, .35 * sn(b * 1.25) - .2, .50 * cs(b * 1.25)), (.0, -.6, -.8), OPEN),
        millR=hold((-.500, -.030 - .170 * sn(b * 1.25), 1.120 - .190 * cs(b * 1.25)), (-.55, .75, -.35), (-.80, -.35 * sn(b * 1.25) - .2, -.50 * cs(b * 1.25)), (.0, -.6, -.8), PINCH),
        brow=touch("Right", (-.150 + .022 * sn(b * 2), -.180 - .022 * sn(b * 2), 1.520), (-.95, .10, -.35), (.70, -.02, .71), (.50, .70, -.50)),
        kiss=touch("Left", (.020, -.292, 1.330), (.90, .25, -.55), (-.62, -.02, .78), (-.42, .90, .05)),
        fore=touch("Left", (.150, -.185, 1.525), (.95, .10, -.35), (-.70, -.02, .71), (-.50, .70, -.50)),
        heart=touch("Right", (.000, -.205, 1.050), (-.95, .10, -.45), (.90, .10, .42), (-.05, .97, -.20), "Spine2"),
        back=hold((.338, .318, .850), (.90, .60, .10), (-.90, .16, -.35), (-.16, -.98, .10), grip(10, 12, 14, 16, (8, 0), 5), "Spine"),
        sweep=hold((-.365, -.220, .900), (-.95, .10, -.30), (.28, -.90, -.32), (.50, .05, -.86), PINCH),
        flyL=hold((.560, .110, 1.150), (.30, .60, -.70), (.92, .15, .35), (.10, -.85, -.50), OPEN),
        lowL=hold((.500, .060, .790), (.90, .45, .10), (.18, -.22, -.95), (-.75, .55, -.25), grip(20, 24, 28, 32, (10, 4))),
        lowR=hold((-.505, .040, .800), (-.90, .45, .10), (-.18, -.22, -.95), (.75, .55, -.25), PINCH))


def base_pose(**kw):
    d = dict(hips=(0, 0, -.04), hip=(0, 0, 0), spine=(0, 0, 0), mid=(0, 0, 0), chest=(0, 0, 0), head=(0, 0, 0), clav=(0, 0, 0, 0), yaw=0.)
    d.update(kw)
    return d


HX = .028                                                                  # how much wider than at rest he stands
STEPS = dict(
    Left=Feet((HX, 0, 6), [(4.0, 4.5, .105, 0, 8, .05, 0, 0, 0), (7.0, 7.5, HX, 0, 6, .05, 0, 0, 0),
                           (10.45, 11.55, HX, 0, 6, .165, .350, .02, 42), (14.45, 15.55, HX, 0, 6, .165, .350, .02, 42),
                           (15.7, 16.2, .070, -.02, 10, .05, 0, 0, 0), (23.55, 24.1, HX, 0, 6, .05, 0, 0, 0),
                           (24.75, 25.2, HX, 0, 136, .07, 0, 0, 0), (25.75, 26.2, HX, 0, 262, .07, 0, 0, 0), (26.75, 27.2, HX, 0, 360, .07, 0, 0, 0),
                           (27.75, 28.75, .060, -.03, 368, .200, .08, .17, -10), (29.45, 29.85, .090, -.05, 372, .08, 0, 0, 0), (31.05, 31.5, HX, 0, 366, .05, 0, 0, 0)], 32),
    Right=Feet((-HX, 0, -6), [(5.0, 5.5, .045, 0, -4, .05, 0, 0, 0), (6.0, 6.5, -HX, 0, -6, .05, 0, 0, 0),
                              (8.45, 9.55, -HX, 0, -6, .165, .350, -.02, 42), (12.45, 13.55, -HX, 0, -6, .165, .350, -.02, 42),
                              (16.2, 16.7, -.070, -.02, -10, .05, 0, 0, 0), (23.0, 23.5, -HX, 0, -6, .05, 0, 0, 0),
                              (24.25, 24.7, -HX, 0, 70, .07, 0, 0, 0), (25.25, 25.7, -HX, 0, 198, .07, 0, 0, 0), (26.25, 26.7, -HX, 0, 322, .07, 0, 0, 0), (27.25, 27.65, -.050, 0, 352, .06, 0, 0, 0),
                              (28.85, 29.45, -.080, -.075, 350, .160, .05, -.14, -8), (30.55, 31.0, -HX, 0, 354, .05, 0, 0, 0)], 32))


def dance(b):
    """b: beats, 0..32."""
    B = .5 + .5 * cs(b)                                                     # down on every beat
    w2 = sn(b / 2)                                                          # side to side over two beats
    H = arms_of(b)
    nod = 7.5 * cs(b - .20)                                                 # the belly comes a little later than the knees
    W = dict(A=window(b, 0, 8), B=window(b, 8, 16), C=window(b, 16, 20), D=window(b, 20, 24), E=window(b, 24, 27.5), F=window(b, 27.5, 30.4), G=window(b, 30.4, 32))
    sec = {}
    side = .095 * (s01((b - 4.1) / .7) - s01((b - 6.3) / .8)) * .8
    sec["A"] = base_pose(hips=(-.040 * w2 * (1 if b < 4 or b > 7.5 else .4) + side, .004, -.046 - .032 * B), hip=(0, 5 * w2, -2.5 * w2), spine=(nod, -3 * w2, 1.5 * w2), mid=(-.9 * nod - 2, 0, 2.5 * w2),
                         chest=(-2, -6 * w2, 4 * w2), head=(4 * B - 3, 5 * w2, -7 * w2), clav=(9 * (1 - B), 9 * (1 - B), 0, 0))
    k = sn((b - 8) / 4 + .0)                                                # + while the right leg is kicking
    kick = window(b, 8.8, 9.2, .3) + window(b, 10.8, 11.2, .3) + window(b, 12.8, 13.2, .3) + window(b, 14.8, 15.2, .3)
    sec["B"] = base_pose(hips=(.052 * k, .024 * kick, -.040 - .036 * B * (1 - .6 * kick)), hip=(-7 * kick, 5 * k, 3 * k), spine=(nod - 4 * kick, 0, -1.5 * k), mid=(-.9 * nod, 0, -2 * k),
                         chest=(-4 - 3 * kick, 3 * k, -2 * k), head=(3 * B - 1 + 9 * kick, -10 * k, 4 * k), clav=(8 * (1 - B), 18, 0, 0))
    sh = sn(2 * b) * s01((18.2 - b) / .5) + sn(3 * b) * s01((b - 17.7) / .5)
    fwd = 1 - 1.65 * s01((b - 17.6) / .9)                                      # first over the audience, then far back
    sec["C"] = base_pose(hips=(0, .075 * fwd + .01, -.076 - .014 * B), hip=(14 * fwd + 1, 0, 0), spine=(7 * fwd + .4 * nod, 0, 0), mid=(7 * fwd - .4 * nod, 0, 0), chest=(8 * fwd, 10 * sh, 2 * sh),
                         head=(-27 * fwd + 2, -6 * sh, 7 * sn(b / 2)), clav=(4, 4, 17 * sh, -17 * sh))
    c, s = cs((b - 20) / 2), sn((b - 20) / 2)
    sec["D"] = base_pose(hips=(.048 * c, .034 * s, -.052 - .018 * B), hip=(5 * s, 3 * c, -4 * c), spine=(nod * .9, -2 * c, 2.5 * c), mid=(-.8 * nod - 2 * s, 0, 2 * c), chest=(-3, 4, 0),
                         head=(-9 + 3 * B, -13, 5 * s + 5), clav=(4, 30, 0, 0))
    q = s01((b - 24.15) / .4) * s01((27.7 - b) / .5)
    sec["E"] = base_pose(hips=(.022 * sn(b - .1), 0, -.046 - .020 * (.5 + .5 * cs(2 * b))), hip=(0, 0, 3 * sn(b - .1)), spine=(.6 * nod, 0, 0), mid=(-.6 * nod - 2, 0, 0), chest=(-3, 5 * q, 2),
                         head=(-4, 16 * q, 4 * sn(b)), clav=(4, 24, 0, 0))
    # one way (one foot in the air), the other way, stamped down
    t1, t2, t3 = window(b, 27.95, 28.45, .30), window(b, 28.95, 29.35, .28), window(b, 29.72, 29.95, .16)
    dz = 4 * sn(b * 1.1)
    sec["F"] = base_pose(hips=(-.110 * t1 + .100 * t2, .040 * t1 - .045 * t2 + .01 * t3, -.050 - .022 * t2 - .085 * t3), hip=(-8 * t1 + 10 * t2 + 4 * t3, 0, -14 * t1 + 11 * t2), spine=(nod * .3 - 5 * t1 + 7 * t2 + 10 * t3, 0, -6 * t1 + 6 * t2),
                         mid=(-4 * t1 + 4 * t2 - 8 * t3, 0, -8 * t1 + 8 * t2), chest=(-4 * t1 + 7 * t2, 0, -8 * t1 + 8 * t2), head=(-6 * t1 - 2 * t2 + 6 * t3 + dz * .5, 8 * sn(b * 1.1 + .25), 20 * t1 - 18 * t2 + dz), clav=(12, 12, 0, 0))
    sec["G"] = base_pose(hips=(0, .004, -.040 - .024 * B), hip=(-2, 0, 0), spine=(-3 + .8 * nod, 0, 0), mid=(-3 - .7 * nod, 0, 0), chest=(-6, 0, 0), head=(1, 6, -9), clav=(3, 26, 0, 0))
    p = blend([(W[n], sec[n]) for n in sec])
    p["yaw"] = 360 * s01((b - 24.2) / 3.3) if b > 24 else 0.
    p["feet"] = {n: STEPS[n].at(b) for n in STEPS}
    if b >= 27.65:                                                          # a full turn is no turn
        p["yaw"] -= 360
        for f in p["feet"].values():
            f["yaw"] -= 360
    # heels go up while the weight is on the other side
    h = W["A"] * (1 if b < 3.9 or b > 7.6 else 0)
    p["feet"]["Left"]["pitch"] += 20 * h * max(-w2, 0) ** 2 * 0 + 20 * h * max(w2, 0) ** 2
    p["feet"]["Right"]["pitch"] += 20 * h * max(-w2, 0) ** 2
    wipe = window(b, 30.65, 31.30, .28)
    p["arms"] = dict(Left=[(W["A"], H["snapL"]), (W["B"], H["halayL"]), (W["C"], H["shakeL"]), (W["D"], H["slap"]), (W["E"], H["wingL"]), (W["F"], H["millL"]), (W["G"], H["wingL"])],
                     Right=[(W["A"], H["wideR"]), (W["B"], H["halayR"]), (W["C"], H["shakeR"]), (W["D"] + W["E"], H["twirl"]), (W["F"], H["millR"]), (W["G"] * (1 - wipe), H["wideR"]), (W["G"] * wipe, H["brow"])])
    return p


def with_dance(p, t, last, r=.16):
    """A one-shot that starts and ends on the dance's first frame. t: 0..1."""
    w = s01(t / r) * s01((1 - t) / r)
    d = dance(0)
    out = blend([(1 - w, {k: v for k, v in d.items() if k != "arms"}), (w, {k: v for k, v in p.items() if k != "arms"})])
    out["arms"] = {s: [(1 - w, d["arms"][s][0][1])] + [(w * a, h) for a, h in p["arms"][s]] for s in ("Left", "Right")}
    return out


def stay():
    return {n: STEPS[n].at(0) for n in STEPS}


def thanks(t):
    """2 s: kisses the note, salutes with it at the temple, hand on his heart."""
    s = t * 2
    H = arms_of(0)
    a, f, o = bump(s, .10, .92, .28), bump(s, .80, 1.52, .22), bump(s, 1.42, 2.2, .30)
    n = a + f + o + 1e-3
    sm = math.exp(-((s - .66) / .10) ** 2)                                  # the smack
    tap = math.exp(-((s - 1.08) / .09) ** 2) + math.exp(-((s - 1.34) / .09) ** 2)
    p = base_pose(hips=(.012 * sn(s / 2), .006, -.052 - .014 * (.5 + .5 * cs(2 * s))), hip=(1 + 3 * f, 0, 0), spine=(4 * cs(2 * s - .2) + 3 * f, 0, 0), mid=(-3 * cs(2 * s - .2) - 1, 0, 0), chest=(1 + 5 * f, -5 * a, 0),
                  head=(4 * a - 7 * sm + 9 * f + 6 * tap, -6 * a - 4 * f, 6 * a + 9 * f), clav=(10 + 18 * f, 2, 6 * f, 0))
    kiss = dict(H["kiss"], w=tuple(x + y * sm for x, y in zip(H["kiss"]["w"], (.0, .012, .0))))
    fore = dict(H["fore"], w=tuple(x + y for x, y in zip(H["fore"]["w"], (.022 * (1 - tap), -.010 * (1 - tap), .004 * (1 - tap)))))
    p["feet"] = stay()
    p["arms"] = dict(Left=[(a / n, kiss), (f / n, fore), (o / n, H["wingL"])], Right=[(a / n, H["wideR"]), ((f + o + 1e-3) / n, H["heart"])])
    return with_dance(p, t, 60)


def bow_(t):
    """2 s: arms open, down with a sweep, up again with one hand on his back."""
    s = t * 2
    H = arms_of(0)
    o, d, u = bump(s, -.3, .38, .22), bump(s, .34, 1.12, .30), bump(s, 1.02, 1.80, .24)
    dn = s01((s - .30) / .42) * (1 - s01((s - 1.02) / .62))
    ouch = bump(s, 1.10, 1.62, .16)
    jit = math.sin(s * 60) * ouch
    p = base_pose(hips=(0, .105 * dn + .012 * ouch, -.045 - .030 * dn - .012 * ouch), hip=(36 * dn + 3 * ouch - 4 * o, 0, 2 * ouch), spine=(12 * dn + 2 * ouch - 2 * o, 0, 2 * ouch), mid=(9 * dn - 3 * o, 0, 0),
                  chest=(10 * dn - 4 * o - 5 * ouch, -6 * ouch, 5 * ouch), head=(6 * dn - 10 * o - 12 * ouch, 4 * jit, 12 * ouch), clav=(8 * o + 6 * ouch, 6 * o, 0, 0))
    n = o + d + u + 1e-3
    p["feet"] = stay()
    p["arms"] = dict(Left=[(o / n, H["flyL"]), (d / n, H["flyL"]), (u / n, H["back"])], Right=[(o / n, H["wideR"]), (d / n, H["sweep"]), (u / n, H["heart"])])
    return with_dance(p, t, 60, .11)


def walk(t):
    """1 s, 85 cm/s: 42.5 cm a step, slippers never far from the floor, belly first."""
    ST, L = .57, .85
    H = arms_of(0)
    feet = {}
    for n, ph, s in (("Left", 0., 1), ("Right", .5, -1)):
        u = (t + ph) % 1
        y0 = PIV.y - ANK[n][1]
        if u < ST:                                                          # on the floor: back at 85 cm/s
            v = u / ST
            y, z = y0 + L * (u - ST / 2), 0.
            pitch = -15 * (1 - s01(v / .14)) + 26 * s01((v - .66) / .34) ** 1.5
        else:
            v = (u - ST) / (1 - ST)
            h = L * ST / 2
            m0, m1 = L * (1 - ST), L * (1 - ST)                             # leaves and lands with the floor's speed
            a = v * v * (3 - 2 * v)
            y = y0 + h + (-2 * h) * a + (v ** 3 - 2 * v * v + v) * m0 + (v ** 3 - v * v) * m1
            z = .034 * math.sin(math.pi * v) ** 1.2
            pitch = 26 * (1 - s01(v / .45)) - 15 * s01((v - .5) / .5)
        feet[n] = dict(x=-.012 * s, y=y, yaw=9. * s, z=z, pitch=pitch)
    st = sn(t - ST / 2 + .25)                                               # + : weight on the left foot
    bob = cs(2 * (t - .06))                                                 # + : both feet down, low
    nod = 5.5 * cs(2 * (t - .06) - .22)
    sw = cs(t)                                                              # + : left foot in front
    p = base_pose(hips=(.036 * st, .012, -.064 - .012 * bob), hip=(-3, -9 * sw, 3.5 * st), spine=(nod - 1, 2 * sw, -1 * st), mid=(-.8 * nod - 3, 4 * sw, -2 * st), chest=(-3, 6 * sw, -2.5 * st),
                  head=(6 + 1.5 * bob, -3 * sw, 2.5 * st), clav=(0, 0, 0, 0))
    p["feet"] = feet
    lift = lambda h, y, z: dict(h, w=(h["w"][0], h["w"][1] + y, h["w"][2] + z))
    p["arms"] = dict(Left=[(1., lift(H["lowL"], .105 * sw - .02, .012 * abs(sw)))], Right=[(1., lift(H["lowR"], -.075 * sw - .02, .012 * abs(sw)))])
    return p


# ---- the handkerchief follows
ROUND = (("Spine", (0, -.036, .800), (.285, .270, .262)), ("Spine2", (0, .070, 1.020), (.235, .190, .190)), ("Head", (0, -.030, 1.470), (.195, .215, .270)), ("Hips", (0, .060, .590), (.290, .270, .200)))


def swing(pts, mats, loop_, l0=.15, l1=.13, sub=10):
    """Two weights on a string behind the pinching fingers, kept outside the body. pts: one point per frame, mats: the bones of ROUND.
    -> positions of both."""
    n, dt = len(pts), 1 / FPS / sub
    seq = (pts * 3 if loop_ else [pts[0]] * 60 + pts)
    mts = (mats * 3 if loop_ else [mats[0]] * 60 + mats)
    a, c = seq[0] - Vector((0, 0, l0)), seq[0] - Vector((0, 0, l0 + l1))
    va, vc, out = Vector(), Vector(), []
    for i, p in enumerate(seq):
        nx = seq[min(i + 1, len(seq) - 1)] if not loop_ or i + 1 < len(seq) else seq[0]
        for k in range(sub):
            q = p.lerp(nx, k / sub)
            for m, (x, v, o, l) in enumerate(((a, va, q, l0), (c, vc, None, l1))):
                o = a if o is None else o
                v += (Vector((0, 0, -9.8)) - v * ((3.2 if loop_ else 4.2) + 1.4 * v.length)) * dt
                y = x + v * dt
                d = y - o
                y = o + d * (l / max(d.length, 1e-6))
                for (_, c_, r_), (M, I) in zip(ROUND, mts[i]):
                    z = I @ y - Vector((CX, 0, 0)) - Vector(c_)
                    g = .030 + .028 * m
                    e = Vector([z[k_] / (r_[k_] + g) for k_ in range(3)])
                    if e.length < 1:
                        e = e / max(e.length, 1e-4)
                        y = M @ (Vector([e[k_] * (r_[k_] + g) + c_[k_] for k_ in range(3)]) + Vector((CX, 0, 0)))
                v[:] = (y - x) / dt
                x[:] = y
            if va.length > 9 or vc.length > 9:
                va *= .5
                vc *= .5
        out.append((a.copy(), c.copy()))
    return out[n:2 * n] if loop_ else out[60:]


def make(name, pose, last, loop_):
    arm = load_armature()
    measure(arm)
    snaps, pin, yaw, mats = [], [], [], []
    for f in range(last if loop_ else last + 1):
        p = pose(f)
        posture(arm, p)
        snaps.append(snapshot(arm))
        pin.append(bone(arm, "RightHandIndex4").head.copy())
        yaw.append(p["yaw"])
        ms = [bone(arm, n).matrix @ bone(arm, n).bone.matrix_local.inverted() for n, _, _ in ROUND]
        mats.append([(m, m.inverted()) for m in ms])
    at = swing(pin, mats, loop_)
    ends = (("RightHandIndex4", Vector((0, 0, -.15)), 0), ("RightHandMiddle4", Vector((0, -.053, -.27)), 1))
    for f, sn_ in enumerate(snaps):
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix.Translation(sn_[pb.name][1]) @ sn_[pb.name][0].to_matrix().to_4x4()
        bpy.context.view_layer.update()
        Y = Matrix.Rotation(math.radians(yaw[f]), 3, "Z")
        for n, u0, k in ends:
            pb = bone(arm, n)
            u, v = Y @ u0, at[f][k] - pb.head
            set_world_rot(arm, pb, u.rotation_difference(v).to_matrix() @ Y @ pb.bone.matrix_local.to_3x3().normalized())
        snaps[f] = snapshot(arm)
    reset(arm)
    for f, s in enumerate(snaps + (snaps[:1] if loop_ else [])):
        key_pose(arm, s, f)
    base.RIG_DIR = OUT
    base.export(arm, "Anim_%s_%s" % (NAME, name), last)
    print("[DAYI] clip %s, %d frames" % (name, last), flush=True)


CLIPS = dict(Dance=(lambda f: dance(f / BEAT), 480, True), Walk=(lambda f: walk(f / 30), 30, True), Thanks=(lambda f: thanks(f / 60), 60, False), Bow=(lambda f: bow_(f / 60), 60, False))


VIEW2 = dict(front=(.45, -1, .10), side=(-1, -.12, .06), back=(.4, 1, .1))


def clip_sheet(name, tex, frames, out, tile=300, cols=8, view=(.45, -1, .10), h=2.1, tg=(0, 0, .92), samples=12):
    """Frames of one clip on the finished mesh, and numbers: loop, feet, floor."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "SK_%s.fbx" % NAME))
    arm = next(o for o in sc.objects if o.type == "ARMATURE")
    ob = next(o for o in sc.objects if o.type == "MESH")
    textured(ob.data.materials[0], tex)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "Anim_%s_%s.fbx" % (NAME, name)))
    src = next(o for o in sc.objects if o.type == "ARMATURE" and o is not arm)
    sc.render.fps = 30
    f0, f1 = src.animation_data.action.frame_range
    studio(sc)
    sc.cycles.samples = samples
    sc.render.resolution_x = sc.render.resolution_y = tile
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.lens = cam, 70
    d = Vector(view).normalized()
    cam.location = Vector(tg) + Vector((CX, 0, 0)) + d * h * 70 / 36
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"

    def at(f):
        sc.frame_set(int(round(f0 + f)))
        bpy.context.view_layer.update()
        want = {pb.name: src.matrix_world @ pb.matrix for pb in src.pose.bones}
        for pb in arm.pose.bones:
            pb.matrix = want[pb.name]
            bpy.context.view_layer.update()
        return want
    a, z = at(0), at(f1 - f0)
    print("[DAYI] %s: %d frames, first to last %.4f m" % (name, f1 - f0, max((a[n].translation - z[n].translation).length for n in a)), flush=True)
    im, low_, far = [], 9, 0
    with heavy():
        for f in frames:
            w = at(f)
            me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            co = np.empty(len(me.vertices) * 3, F)
            me.vertices.foreach_get("co", co)
            low_ = min(low_, float(co.reshape(-1, 3)[:, 2].min()))
            far = max(far, *[math.hypot(w[PRE + s + "Foot"].translation.x - CX, w[PRE + s + "Foot"].translation.y - .07) for s in ("Left", "Right")])
            sc.render.filepath = os.path.join(PREV, "_dayi_f.png")
            bpy.ops.render.render(write_still=True)
            im.append(load_png(sc.render.filepath))
    os.remove(sc.render.filepath)
    while len(im) % cols:
        im.append(np.zeros_like(im[0]))
    save_png(np.concatenate([np.concatenate(im[i:i + cols], 1) for i in range(0, len(im), cols)][::-1], 0), os.path.join(PREV, out))
    print("[DAYI] %s: lowest point %.4f m, feet up to %.2f m from the middle, picture %s" % (name, low_, far, out), flush=True)


def main():
    opt = {a.split("=")[0]: a.split("=")[1] for a in ARGS if "=" in a}
    tile = int(opt.get("tile", 620))
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    os.makedirs(PREV, exist_ok=True)
    tex = {k: os.path.join(TEX, "T_%s_%s.png" % (NAME, k)) for k in ("BC", "N", "ORM")}
    clay = "clay" in ARGS
    if clay or "mesh" in ARGS or "paint" in ARGS:
        ch = dayi()
        ch.build(tex=int(opt.get("tex", 4096)), clay=clay, reuse="paint" in ARGS)
        print("[DAYI] %d tris" % ch.tris, flush=True)
    if clay or "sheet" in ARGS:
        shots(NAME, tex, tile, clay, VIEWS, "dayi_clay.png" if clay else "dayi_sheet.png")
    who = [k for k in CLIPS if k.lower() in ARGS] or list(CLIPS)
    if "anim" in ARGS:
        for k in who:
            make(k, *CLIPS[k])
    if "strip" in ARGS:
        for k in who:
            n = CLIPS[k][1]
            clip_sheet(k, tex, np.linspace(0, n, 60, endpoint=False).round() if k == "Dance" else np.linspace(0, n, 16, endpoint=k in ("Thanks", "Bow")).round(), "strip_%s.png" % k, int(opt.get("tile", 240)), 10 if k == "Dance" else 8, VIEW2[opt.get("view", "front")])
    if "final" in ARGS:                                                    # the pictures to show
        clip_sheet("Dance", tex, [5], "dayi_front.png", 1200, 1, (.22, -1, .08), 1.95, (0, 0, .92), 64)
        shots(NAME, tex, 1000, False, VIEWS[3:5], "dayi_face.png")
        clip_sheet("Dance", tex, [5, 22, 97, 135, 142, 202, 247, 262, 277, 305, 318, 332, 357, 372, 387, 417, 425, 432, 437, 443, 449, 456, 466, 476], "dayi_dance.png", 360, 8, (.3, -1, .10))


if __name__ == "__main__":
    main()

"""
G-274: the uncle of the club ship on the shared body: his clothes, his hair and what he waves (NPC only, painted in their final colours; hair and moustache are tinted).

  blender -b --factory-startup -P Tools/Blender/avatar_dayi_g274.py -- <Top_Dayi ... or all> [clay] [paint] [tex=512]
  ... -- sheet [clay]          him from four sides with the shapes of his preset (Saved/G161/dayi.png)

The ideas come from build_dayi_g100.py (G-100): the vest that ends over the belly, tomato and tea on it, pyjamas with a patch he sewed on himself, the dancer's coin scarf,
the hair combed over from the side with one lock standing up. The preset Club_Dayi in Tools/UE5/avatar_g161.json puts it all together.
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hand_g55 as H  # noqa: E402
from avatar_kit_g161 import *  # noqa: E402,F403
from avatar_prison_g161 import at_neck, crumple, elastic, inout_seam, legs_cloth, leg_uv, room, trunk_folds, twill, Seams, fly  # noqa: E402
from avatar_hair_g161 import AX, Tress, comb, haircut, horseshoe, mane_paint, moustache, region, roots, seat, visage  # noqa: E402
import avatar_traders_g161 as TR  # noqa: E402
from avatar_staff_g161 import stiff  # noqa: E402
from build_dayi_g100 import PJ, PJ_A, PJ_B, PJ_DK, PJ_LT, SCARF, SCARF_DK, SCARF_LT, WHITE, WHITE_DK, WHITE_LT, drawn_hairs, ray_in  # noqa: E402
from build_traders_b_g50 import wisps  # noqa: E402



class Worn(TR.Worn):
    """G-167 gave _seams a fourth number (flat parts); the traders' version does not know it."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._seams = lambda me, nf, pid, flat=None: T.CutCharacter._seams(me, nf, pid)


HAIRC = hexc("#33241C")
KY = .07                                                                                            # axis of the trunk
WR = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - KY))
wrap = lambda a: (a + math.pi) % TAU - math.pi


# ================================================================================================ vest, belly, chest hair, chain
def top_dayi():
    av = Worn("Top_Dayi", "Lekeli Atlet")
    HEM = lambda P: .748 + (.088 * np.exp(-(P[:, 0] / .150) ** 4) + .006 * np.sin(P[:, 0] * 45)) * step(.06, -.04, P[:, 1]) + .004 * np.sin(WR(P) * 5)      # rides up over the belly
    NAV = front(lambda P: base.torso(P) + F(.0125), 0, .778)[0]
    navel = lambda P: ell(P, NAV + A(0, .002, 0), (.0135, .017, .0105))

    def belly(P):
        """What the vest leaves free, and a hand's breadth further up and down."""
        d = base.torso(P) + F(.0125)
        d = smax(d, -navel(P), .010)
        return smax(smax(d, P[:, 2] - .900, .004), .662 - P[:, 2], .004)

    def hole(P):
        """Distance to the edge, > 0 on the cloth: armholes and a neckline worn wide."""
        x, z = X(P), P[:, 2]
        bk = step(.02, .12, P[:, 1])
        L = [(.300, .925), (.232, .932), (.196, .965), (.176, 1.015), (.163, 1.070), (.158, 1.200)]
        arm = polyline(np.stack([x, z], 1), L)[0]
        ins = x < np.interp(z, [q[1] for q in L], [q[0] for q in L])
        arm = np.where(ins | (z < .925), arm, -arm)
        zz = 1.004 + .078 * bk + 3.9 * np.maximum(x - .02, 0) ** 1.75
        return np.minimum(np.minimum(arm, np.where(x < .13, (zz - z) * .62, 9)), (z - HEM(P)) * .95).astype(F)

    def solid(P):
        x, z = X(P), P[:, 2]
        d = mix(base.skin(P) - F(.0062), base.torso(P) + F(.0030), step(1.02, .90, z))
        d = d - crumple(P, .0085, step(.05, -.02, P[:, 1]) * bell(z, HEM(P) + .016, .024), (6, 6, 30), 9)                 # rolled up at the hem
        d = d - .50 * trunk_folds(P, .55, 1, 4) - room(P, 1.1)
        return d

    def vest(P):
        h = hole(P)
        d = solid(P) - .0030 * step(.0135, .0115, h)
        return smax(d, -h, .003)
    uu = lambda P: WR(P) * F(.235)

    def paint(c):
        P, x, z = c.P, X(c.P), c.P[:, 2]
        h = hole(P)
        on = step(.0125, .0110, h)
        col = T.cloth(c, WHITE * F(.93), WHITE_LT * F(.97), WHITE_DK * F(.92), 2, 1.1)
        col = col * (.87 + .15 * np.abs(np.sin(uu(P) * F(math.pi / .0085))) * (1 - on))[:, None]
        col = mix(col, WHITE_DK * F(.8), bell(h, .0125, .0016) * .7)
        fr = P[:, 1] < .0
        sw = np.maximum(bell(np.hypot(x - .215, z - .945), 0, .060), bell(P[:, 0], 0, .055) * bell(z, .985, .06) * .8 * fr)                        # sweat: armpits, chest, spine
        sw = np.maximum(sw, bell(P[:, 0], 0, .060) * bell(z, 1.0, .13) * (P[:, 1] > .1))
        swn = sw * (.35 + 1.15 * fbm(P, 11, 4, 7)) + .05 * (fbm(P, 60, 2, 8) - .5)
        s_ = step(.18, .52, swn)
        col = mix(col, hexc("#C4B277"), s_ * .55)
        col = mix(col, hexc("#A98F4A"), (bell(swn, .27, .028) + .6 * bell(swn, .40, .025)) * .30)

        def blot(x0, z0, r, seed, k=.35):
            U = np.stack([P[:, 0] - x0, z - z0], 1)
            a = np.arctan2(U[:, 1], U[:, 0])
            w = vnoise(np.stack([np.cos(a) * 1.6, np.sin(a) * 1.6, a * 0 + seed], 1), 1., seed)
            return np.where(fr, np.hypot(U[:, 0], U[:, 1] * 1.25) - r * (1 - k + 2 * k * w), F(9))
        tom = np.minimum.reduce([blot(.070, .915, .023, 1, .5), blot(.106, .892, .0090, 2), blot(.040, .884, .0070, 3), blot(.098, .950, .0055, 4), blot(.124, .925, .0040, 7)])
        tom = np.minimum(tom, np.where(fr, np.maximum(np.abs(P[:, 0] - .064 - .003 * np.sin(z * 90)) - .0036, np.abs(z - .885) - .024), 9))
        col = mix(col, hexc("#B8391F"), step(.0012, -.0012, tom) * .80)
        col = mix(col, hexc("#7E1E10"), bell(tom, .0, .0016) * .45)
        col = mix(col, hexc("#E08A4A"), step(.011, .0, tom) * step(-.001, .001, tom) * .35)                                                       # oil round it
        for q in (blot(-.096, .880, .038, 9, .3), blot(-.140, .925, .015, 11, .3)):                                                              # tea
            col = mix(col, hexc("#A87A3E"), step(.001, -.002, q) * .32 + bell(q, 0, .0022) * .55)
        moth = np.minimum(blot(-.030, .950, .0060, 13, .2), blot(-.043, .938, .0036, 14, .2))
        mo = step(.0005, -.0008, moth)
        col = mix(col, WHITE_DK * .7, bell(moth, .0006, .0012) * .7)
        col = mix(col, SK * .72, mo)
        c.skin = mo.astype(F)
        gr = .06 + .22 * bell(z, HEM(P), .03)
        return dict(col=T.grime(col, c, gr.astype(F), hexc("#7E705A")), rough=.88 - .12 * s_)

    def hairs(P):
        x, z = P[:, 0], P[:, 2]
        fr = step(.02, -.05, P[:, 1])
        m = fr * np.maximum(bell(x, 0, .030) * step(.70, .73, z), .8 * bell(np.hypot(x, z - .790), 0, .060))                                       # the line down to the string
        m = np.maximum(m, .55 * step(.14, .20, P[:, 1]) * bell(x, 0, .09) * step(.76, .70, z))                                                    # small of the back
        return np.maximum(drawn_hairs(x, z, .0088, .018, .00095, 3, 0, .8), drawn_hairs(x + z * .3, z, .0115, .021, .00100, 5, 0, .7)) * step(.05, .35, m)

    def skin_paint(c):
        P = c.P
        col = T.skin(c, SK, 5, .22 * bell(np.hypot(P[:, 0], P[:, 2] - .778), .022, .020) * (P[:, 1] < 0) + .10 * bell(P[:, 2], .715, .012))        # red where the string presses
        col = mix(col, SK * A(.62, .42, .36), step(.004, -.004, navel(P)) * .8)
        col = mix(col, hexc("#3A241A"), hairs(P) * .78)
        return dict(col=T.grime(col, c, np.full(len(P), .06, F), SK * .5, 30), rough=.52)
    av.add(Part("belly", belly, ((-.32, -.24, .65), (.32, .34, .91)), skin_paint, 1500, lambda P: .0003 * vnoise(P, 260, 1), None, .0048, smooth=4, uv=1.0))
    av.add(Part("vest", vest, ((-.32, -.24, .72), (.32, .34, 1.20)), paint, 4200, lambda P: twill(P, .5) + .0013 * np.abs(np.sin(uu(P) * F(math.pi / .0085))) * step(.011, .0125, hole(P)), None, .0046, smooth=4, uv=1.1))

    # chest hair over the neckline
    rnd, HC = random.Random(7), []
    for i in range(34):
        x, z = rnd.uniform(-.075, .075), rnd.uniform(1.000, 1.088)
        if abs(x) > .026 + (z - .995) * .75:
            x *= .45
        p, n = front(base.skin, x, z)
        s, u = rnd.choice((-1, 1)), rnd.uniform(.010, .018)
        HC.append([tuple(p - n * F(.004)), tuple(p + n * F(u) + A(s * .006, 0, -.002)), tuple(p + n * F(u * .95) + A(s * .017, 0, -.012)), tuple(p + n * F(u * .35) + A(s * .014, 0, -.024))])
    av.add(Part("chesthair", lambda P: wisps(P, HC, .0031), ((-.11, -.16, .95), (.11, .06, 1.13)), lambda c: dict(col=mix(HAIRC * F(.9), hexc("#6E5544"), step(.45, .85, vnoise(c.P, 210, 3)) * .6), rough=.62), 760, None, None, .0020,
                uv=.6, shade=.3, cast=False, hide=False))

    # thin gold chain
    lay = lambda P: np.minimum(base.skin(P) - F(.0010), np.where(hole(P) > -.004, solid(P) - F(.0030), 9))
    cz = lambda a: 1.128 - .118 * max(math.cos(a), 0) ** 2.0
    CH = np.array([ray_in(lay, (0, .080, cz(a)), (math.sin(a), -math.cos(a), 0), .30) + A(math.sin(a), -math.cos(a), 0) * F(.0034) for a in np.linspace(-math.pi, math.pi, 97)], F)
    PD, PN = front(lay, 0, float(CH[48][2]) - .019)
    PD = PD + PN * F(.006)

    def pend(P):
        q = (P - PD) @ T.basis(PN)
        r = np.hypot(q[:, 0], q[:, 2])
        return np.minimum(smax(r - .0155, np.abs(q[:, 1]) - .0030 - .0012 * bell(r, .0130, .0022), .001), torus(P, PD + A(0, 0, .0180), .0050, .0017, T.basis(A(1, 0, 0))))
    T.many(av, "chain", [(lambda P: cord(P, CH, .0034, .0096), lambda c: T.metal(c, seed=2, rough=.24)), (pend, T.metal)], ((-.20, -.24, .96), (.20, .30, 1.20)), 700, None, .0021, cast=False, hide=False, uv=.8, smooth=0)
    return av


# ================================================================================================ pyjama trousers and the dancer's scarf
def pants_dayi():
    av = Worn("Pants_Dayi", "Pijama ve Pullu Şal")
    HEM = .178
    knee = lambda P: np.where(P[:, 1] < .07, np.maximum(np.abs((P[:, 0] - .146) + .12 * (P[:, 2] - .372)) - .042, np.abs(P[:, 2] - .372 - .10 * (P[:, 0] - .146)) - .040), 9).astype(F)
    SEAM = Seams(inout_seam(.22, .64), fly)

    def pants(P):
        d = legs_cloth(P, HEM, .010, 1.15, 81, boot=.006)
        d = d - .0018 * step(.0015, -.0015, knee(P))
        return d - F(.0036) * step(HEM + .030, HEM + .028, P[:, 2])

    def stripe(c):
        P, n = c.P, np.abs(c.S)
        side = n[:, 0] > n[:, 1] * 1.25
        return np.where(side, P[:, 1] + .006 * np.sin(P[:, 2] * 9), P[:, 0] + .008 * np.sin(P[:, 2] * 7 + (P[:, 0] > 0)))

    def paint(c):
        P, z = c.P, c.P[:, 2]
        col = T.cloth(c, PJ * F(.92), PJ_LT * F(.95), PJ_DK * F(.9), 4, 1.2)
        u = (stripe(c) / .0360) % 1
        wv = .84 + .16 * vnoise(P, (300, 300, 700), 6)
        col = mix(col, PJ_A * F(.92), step(.185, .160, np.abs(u - .30)) * .90 * wv)
        col = mix(col, PJ_LT, step(.032, .018, np.abs(u - .30)) * .75)
        col = mix(col, PJ_B * F(.92), step(.050, .032, np.abs(u - .78)) * .90 * wv)
        col = SEAM.paint(col, c, PJ_DK, PJ_LT)
        col = mix(col, PJ_LT, T.stitches(z - HEM - .024, leg_uv(P)[0] * .07, .0095, .0012) * .7)
        col = mix(col, PJ_DK * .8, bell(z, HEM + .0292, .0016) * .5)
        pd = knee(P)                                                                                # sewn by himself
        chk = (np.floor((P[:, 0] + .2 * z) / .0145) + np.floor((z - .2 * P[:, 0]) / .0145)) % 2
        pc = mix(hexc("#CF9E38"), hexc("#925523"), chk) * (.86 + .22 * vnoise(P, 200, 2))[:, None]
        col = mix(col, pc, step(.0010, -.0010, pd))
        col = mix(col, PJ_DK * .55, bell(pd, .0012, .0018) * .6)
        col = mix(col, hexc("#7A1F2A"), T.stitches(pd + .0005, P[:, 0] + z, .0150, .0050, .24) * .95)
        return dict(col=T.grime(col, c, .05 + .34 * step(HEM + .13, HEM, z), hexc("#6A5037"), 22), rough=.88)
    det = lambda P: twill(P, .7) + SEAM.detail(P) + .0012 * T.stitches(knee(P) + .0005, P[:, 0] + P[:, 2], .0150, .0050, .24)
    av.add(Part("pants", pants, ((-.31, -.21, .14), (.31, .33, .73)), paint, 2800, det, None, .0052, smooth=4, uv=.95))

    elastic(av, 0, 1, 900, 4)                                                                       # gathered on a string: the tinted waist of the prison trousers, coloured here
    p = av.parts[-1]
    p.paint = lambda c, f=p.paint: (lambda r: dict(col=np.clip(r["col"] * (r["M"][:, :1] * PJ * F(1.12) + r["M"][:, 1:2] * hexc("#EFE6D2") * F(1.2)), 0, 1), rough=.9))(f(c))

    # ---------------------------------------------------------------- the coin scarf
    SB = lambda P: smin(base.under(P), ell(P, (0, .072, .520), (.226, .138, .150)), .06) - F(.0235)
    A0 = .62                                                                                        # where the point of the cloth hangs: his left thigh
    top = lambda a: .650 + .018 * np.sin(a + .10) + .004 * np.sin(a * 5 + 1)
    low = lambda a: top(a) - .098 - .088 * np.exp(-np.abs(wrap(a - A0) / .75) ** 1.6) - .034 * np.exp(-(wrap(a - 2.9) / .7) ** 2)

    def fold(P, a, t, l):
        z = P[:, 2]
        f = .0035 * np.sin(a * 26 + 3 * vnoise(P, 9, 4)) * step(t - .02, l, z) + .0060 * (vnoise(P @ rotm(0, 20, 0), (9, 9, 30), 17) - .5)
        return f + np.exp(-(wrap(a + .74) / .35) ** 2) * .0055 * (.5 + .5 * np.sin((z - t) * 330))

    def scarf(P):
        a, z = WR(P), P[:, 2]
        t, l = top(a).astype(F), low(a).astype(F)
        g = SB(P) - fold(P, a, t, l)
        return smin(smax(np.abs(g - F(.0010)) - F(.0050), np.maximum(z - t, l - z), .004), np.hypot(g - F(.002), z - t + .004) - .0100, .006)       # rolled at the top
    aa = np.linspace(-math.pi, math.pi, 721)
    W0 = np.array([ray_in(SB, (0, KY, float(low(x))), (math.sin(x), -math.cos(x), 0)) for x in aa], F)
    al = np.concatenate([[0], np.cumsum(np.sqrt((np.diff(W0, axis=0) ** 2).sum(1)))])
    n_c = int(al[-1] / .0330)
    CP, CN = [], []
    for i in range(n_c):
        k = int(np.argmin(np.abs(al - (i + .5) * al[-1] / n_c)))
        n = grad(SB, W0[k][None], .01)[0]
        n = n - A(0, 0, .75) * n[2]
        CP.append(W0[k] + n * F(.0085 + .0035 * (i % 2)) - A(0, 0, .0105))
        CN.append(n / np.sqrt((n ** 2).sum()))
    CP, CN = np.array(CP, F), np.array(CN, F)

    def coin(P):
        """(edge distance, distance from its middle) of the nearest coin."""
        q = P[:, None] - CP[None]
        h = np.einsum("nij,ij->ni", q, CN)
        r = np.sqrt(np.maximum((q * q).sum(2) - h * h, 0))
        e = np.maximum(r - .0165, np.abs(h) - .0027)
        i = e.argmin(1)
        k = np.arange(len(P))
        return e[k, i].astype(F), r[k, i].astype(F)

    def coin_paint(c):
        r = coin(c.P)[1]
        m = T.metal(c, hexc("#E09A22"), T.GOLD_DK, hexc("#FFD468"), 3, .30)
        col = mix(m["col"], T.GOLD_DK, bell(r, .0125, .0015) * .7 + .5 * step(.62, .8, vnoise(c.P, 90, 4)))
        return dict(col=mix(col, hexc("#FFE08A"), bell(r, 0, .0050) * .25), rough=m["rough"], metal=.72)

    def sew(P):
        """Small coins sewn on in rows: distance to the nearest one's edge."""
        a, z = WR(P), P[:, 2]
        u, l, d = np.interp(a, aa, al).astype(F), low(a).astype(F), np.full(len(P), 9, F)
        for k, (h, r) in enumerate(((.022, .0082), (.045, .0068), (.068, .0068), (.091, .0068), (.114, .0068))):
            x = ((u / .0235 + .5 * (k % 2)) % 1 - .5) * .0235
            d = np.where(l + h + .013 < top(a), np.minimum(d, np.hypot(x, z - l - h) - r), d)
        return d.astype(F)

    def scarf_paint(c):
        P, a, z = c.P, WR(c.P), c.P[:, 2]
        l = low(a).astype(F)
        col = T.cloth(c, SCARF * F(.88), SCARF_LT * F(.88), SCARF_DK, 6, 1.3)
        col = col * (.84 + .24 * vnoise(np.stack([a * 90, z * 12, a * 0], 1), 1., 5))[:, None]
        zz = np.abs(((np.interp(a, aa, al).astype(F) / .0235) % 1) - .5) * .0235
        tr = np.abs(z - l - .0070 - zz * .35) - .0017
        col = mix(col, T.GOLD, step(.0006, -.0006, tr) * .9)
        d = sew(P)
        g = step(.0006, -.0006, d)
        m = T.metal(c, hexc("#E09A22"), T.GOLD_DK, hexc("#FFCF60"), 5, .30)
        col = mix(col, m["col"], g)
        col = mix(col, SCARF_DK * .7, bell(d, .0012, .0014) * .6)
        gt = np.maximum(g, step(.0006, -.0006, tr))
        col = T.grime(col, c, np.full(len(P), .08, F), hexc("#5A3A34"), 24)
        return dict(col=col, rough=np.where(gt > .5, .32, .66).astype(F), metal=gt * .70)
    av.add(Part("scarf", scarf, ((-.34, -.27, .39), (.34, .37, .70)), scarf_paint, 1450, lambda P: .0004 * vnoise(P, 800, 2) + .0015 * step(.0010, -.0008, sew(P)), None, .0042, smooth=4, uv=1.15, hide=False))
    av.add(Part("coins", lambda P: coin(P)[0], (CP.min(0) - .024, CP.max(0) + .024), coin_paint, 1000, None, None, .0026, smooth=0, uv=.9, cast=False, hide=False))

    AK = -.74
    K0 = ray_in(SB, (0, KY, float(top(np.array([AK]))[0]) - .022), (math.sin(AK), -math.cos(AK), 0))
    KB = T.basis(A(math.sin(AK), -math.cos(AK), 0))

    def knot(P):
        q = (P - K0) @ KB
        d = ell(q, (0, .016, 0), (.028, .021, .023)) - .003 * np.sin(q[:, 0] * 160 + q[:, 2] * 190)
        d = smin(d, torus(q, (0, .016, 0), .020, .0090, rotm(18, 74, 0), (1.05, .9)), .004)
        for i, (x1, L, w, y1) in enumerate(((-.030, .125, .026, .016), (.024, .088, .023, .022), (.028, -.030, .018, .026))):
            s = np.clip(-q[:, 2] / F(L), 0, 1) if L > 0 else np.clip(q[:, 2] / F(-L), 0, 1)
            cx, cy = x1 * s ** .8, .013 + y1 * np.sin(s * 2.4) * .8
            hw = .010 + w * s
            e = np.maximum(np.abs(q[:, 0] - cx) - hw, np.abs(q[:, 1] - cy - .0070 * np.sin((q[:, 0] - cx) * 150 + i) * s) - .0050)
            d = smin(d, smax(e, np.abs(q[:, 2] + L * .5) - abs(L) * .5 - .010 * np.sin((q[:, 0] - cx) / hw * 1.2 + i), .004), .005)
        return d
    kc = [K0 + KB @ A(x, y, z) for x, y, z in ((-.052, .030, -.134), (-.026, .031, -.138), (.010, .034, -.096), (.042, .034, -.094))]
    def calm(V, W, ix):
        """Half of what the thigh does with the knot the hips do: a high kick would push its coins through the belly."""
        for s_ in ("LeftUpLeg", "RightUpLeg"):
            m = W[:, ix[s_]] * .5
            W[:, ix[s_]] -= m
            W[:, ix["Hips"]] += m
        return W
    T.many(av, "knot", [(knot, lambda c: dict(col=T.cloth(c, SCARF * F(.88), SCARF_LT * F(.88), SCARF_DK, 6, 1.6), rough=.66)), (lambda P: T.beads(P, kc, .0095), T.metal)], (K0 - A(.09, .09, .155), K0 + A(.09, .09, .055)), 520, None, .0034,
           cast=False, hide=False, uv=1.0, bone_mix=calm)
    return av


# ================================================================================================ head
def hair_dayi():
    """Bald, a woolly ring round the back, and half a dozen locks combed right over the top. One of them has had enough and stands up."""
    rg = region([(72, 1.500), (75, 1.430), (92, 1.424), (95, 1.462), (106, 1.470), (114, 1.440), (120, 1.368), (130, 1.326), (145, 1.306), (200, 1.300), (200, 1.590), (150, 1.592), (115, 1.582), (90, 1.566), (77, 1.538)])
    env = lambda P: base.skull(P) - F(.0095) * step(.004, -.026, rg(P))

    def flow(P, t):
        x = P[:, 0]
        return np.stack([-1.2 * x * step(.10, .25, P[:, 1]), .75 * step(.20, .05, P[:, 1]), np.full(len(P), -.85, F)], 1).astype(F)
    M = Tress(comb(env, roots(env, lambda P: rg(P) + .004, .0215, 6), flow, .084, .0170, lambda t: .0005 + .0085 * np.sin(math.pi * np.minimum(t * .9, 1)), 4, wave=.30, tuck=.010), 1.6, 330, 4, .0016)
    av = haircut("Dayi", "Yandan Taranmış", "#8C8378", M, lambda P: smax(env(P) - F(.0012), rg(P), .004), 3300, box_=((-.29, -.10, 1.24), (.29, .33, 1.66)))
    av.npc = True
    C0 = A(0, .045, 1.500)

    def on(phi, psi, lift):
        a, b = math.radians(phi), math.radians(psi)
        d = A(math.sin(a) * math.cos(b), -math.sin(b), math.cos(a) * math.cos(b))
        return ray_in(base.skull, C0, d, .36, .08, 520) + d * F(lift), d
    rnd, CB = random.Random(5), []
    for i, psi in enumerate((46, 33, 20, 6, -10, -27)):
        pts, w, end = [], rnd.uniform(-5, 5), -66 + rnd.uniform(-9, 14)
        for k, t in enumerate(np.linspace(0, 1, 8)):
            ps = psi * (.62 + .38 * math.sin(math.pi * min(t * 1.25, 1) * .5)) + w * math.sin(t * 5 + i) - 14 * (1 - t) ** 3 + 5 * t * t
            p, d = on(82 + (end - 82) * t, ps, .0036 + .0016 * (i % 2) + .012 * t ** 6)
            pts.append(tuple(float(v) for v in p))
            if k == 4:
                out = tuple(float(v) for v in d)
        CB.append((pts, rnd.uniform(.0270, .0330), out))
    CB.append(([tuple(float(v) for v in on(a, b, h)[0]) for a, b, h in ((78, 12, .002), (56, 20, .006), (36, 26, .016), (18, 29, .050), (1, 34, .080), (-14, 41, .076), (-22, 47, .054))], .0240, (0, -.4, 1)))
    CM = Tress(CB, 3.2, 300, 12, .0010)
    lo, hi = np.min([np.min(q[0], 0) for q in CB], 0) - .03, np.max([np.max(q[0], 0) for q in CB], 0) + .03
    av.add(Part("comb", lambda P: smax(CM.sdf(P), -base.skull(P) - F(.004), .002), (tuple(lo), tuple(hi)), mane_paint(CM, .50), 1500, CM.relief, "Head", .0026, uv=1.2, shade=.8, cast=False, hide=False))
    return av


def moustache_dayi():
    av = moustache("Dayi", "Koca Burma Bıyık", "#4A2F1F", [(.005, 1.336), (.052, 1.337), (.102, 1.320), (.148, 1.310, -.008), (.186, 1.334, -.022), (.198, 1.376, -.034), (.178, 1.404, -.040)],
                   [.024, .038, .036, .0285, .0195, .0120, .0040], ((.0, .55, 7), (.18, .55, 7), (.40, .58, 5)), 11, .018, 1900, droop=40, flare=.016)
    av.npc = True
    return av


# ================================================================================================ the handkerchief
def extra_dayi_prop():
    """Held by one corner in the right hand. It hangs on two end bones that move nothing else (all of it on RightHandIndex4, its lower half on RightHandMiddle4): his clips swing it."""
    av = Worn("Extra_DayiProp", "Mendil", 1024)
    for sd in H.sides(av.J):
        H.set_bones(av.arm, sd, av.cx)                                                              # finger bones where the body has them
    pb = av.arm.data.bones
    H0 = np.array(pb[K.PRE + "RightHandIndex4"].head_local, F) - A(av.cx, 0, 0)
    HL = .30

    def shape(P):
        q = P - H0
        s, a = np.clip(-q[:, 2] / F(HL), 0, 1.2), np.arctan2(q[:, 1], q[:, 0])
        w = np.sin(a * 3 + .8 + 2.2 * s) * .55 + np.sin(a * 7 + 2 - 1.6 * s) * .30 * step(.15, .6, s)
        return q, a, s, np.hypot(q[:, 0], q[:, 1] * 1.25) - (.0065 + .068 * s ** .85 * (1 + .55 * w))
    low = lambda a: HL * (.70 + .30 * np.abs(np.cos(a + .5)) ** 1.6)

    def hank(P):
        q, a, s, d = shape(P)
        d = d * .62
        d = np.maximum(d, -np.maximum(d + F(.0062), q[:, 2] + .05))
        d = smax(d, np.maximum(-q[:, 2] - low(a), q[:, 2] - .004), .002)
        tuft = smax(cone(q, (0, 0, -.006), (.006, -.004, .034), .0070, .0165) + .0040 * np.sin(a * 5), q[:, 2] - .032 - .008 * np.sin(a * 2), .002)
        return smin(d, tuft, .004)

    def paint(c):
        q, a, s, _ = shape(c.P)
        col = T.cloth(c, hexc("#E9E3D4"), hexc("#FBF7EC"), hexc("#AEA694"), 3)
        e = low(a) + q[:, 2]
        col = mix(col, PJ_B * F(.92), np.maximum(step(.0050, .0038, np.abs(e - .024)), step(.0018, .0011, np.abs(e - .036))) * .9)
        return dict(col=mix(col, hexc("#C0AE7C"), step(.55, .70, fbm(c.P, 18, 2, 6)) * .40), rough=.92)

    def weights(V, W, ix):
        t = step(.05, .22, H0[2] - V[:, 2])
        W = np.zeros_like(W)
        W[:, ix["RightHandIndex4"]], W[:, ix["RightHandMiddle4"]] = 1 - t, t
        return W
    av.add(Part("hankie", hank, (tuple(H0 - A(.12, .11, HL + .012)), tuple(H0 + A(.12, .11, .045))), paint, 1000, lambda P: .0008 * (fbm(P, 60, 2, 3) - .5), None, .0030, bone_mix=weights, cast=False, hide=False, uv=.9, shade=.8))
    stiff(av, hankie=H0)
    return av


ITEMS = dict(Top_Dayi=top_dayi, Pants_Dayi=pants_dayi, Hair_Dayi=hair_dayi, Moustache_Dayi=moustache_dayi, Extra_DayiProp=extra_dayi_prop)


def looks():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "UE5", "avatar_g161.json"), encoding="utf8") as f:
        d = json.load(f)
    p = d["presets"]["Club_Dayi"]
    s = dict(p["shapes"])
    w = s.pop("Weight", 0)
    s.pop("Height", 0)
    s["Fat" if w > 0 else "Thin"] = abs(w)
    return p, s


if __name__ == "__main__":
    run(ITEMS)
    if "sheet" in T.ARGS:
        p, s = looks()
        tint = dict(Shoes=("#2F6E88", "#CFC5AE"), Brows=("#2A1C15",) * 2, Hair=("#2A1C15",) * 2, Moustache=("#2A1C15",) * 2)
        parts = [(n, tint.get(n.split("_")[0], ("#FFFFFF", "#FFFFFF"))) for n in p["parts"]]
        picture(parts, "dayi.png", views=("straight", "front", "side", "back", "face", "faceside"), looks=[dict(shapes=s)], cols=3, tile=640, clay="clay" in T.ARGS, wear={})

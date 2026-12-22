"""
G-50: the traders of Casino, Club and GuardShip. Tools and method: build_traders_g50.py and character_kit_g50.py (both only imported).

  blender -b --factory-startup -P Tools/Blender/build_traders_b_g50.py -- casino|club|guardship [clay|paint|anim] [nosheet] [tex=1024] [tile=400]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_traders_g50 as T  # noqa: E402
from build_traders_g50 import *  # noqa: E402,F403


# ================================================================================================ 5 CASINO
def casino():
    ch = Character("Trader_Casino")
    J = ch.J
    SK = hexc("#C58A62")
    WINE, WINE_LT = hexc("#7C1730"), hexc("#B8405A")
    HAIR, HAIR_LT = hexc("#221416"), hexc("#7A3A36")
    b = body(ch, belly=((0, .058, .850), (.134, .108, .190)), chest=((0, .088, 1.005), (.160, .118, .165)), hips=((0, .082, .670), (.182, .140, .130)),
             sh=(.062, .056), slope=(.058, .048), neck=.057, leg=(.100, .078, .070), pec=.05)
    SR = (.068, .078, .078, .068, .074, .070, .058)

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .04)

    def solid(P):
        z = P[:, 2]
        d = smin(skin_(P) - F(.010), b.arms(P, SR, None, .0075, 2), .045)
        x = np.abs(P[:, 0])
        d = d + .012 * bell(x, .335, .012) * step(.24, .28, x)                          # pulled in by the garter
        return d - .003 * (.5 + .5 * np.sin(np.arctan2(P[:, 1] - .1, z - 1.06) * 11 + 3 * vnoise(P, 9, 2))) * step(.24, .28, x)

    def shirt(P):
        z = P[:, 2]
        d = smax(solid(P), -cone(P, (0, .09, 1.18), (0, .045, 1.42), .064, .11), .006)
        d = np.maximum(smax(d, np.abs(P[:, 0]) - .540, .006), .72 - z)
        d = np.maximum(d, -skin_(P) - F(.004))
        cl = sheet(lambda p: b.neck(p) - F(.002), lambda p: polygon(np.stack([np.abs(p[:, 0]), p[:, 2]], 1), [(.004, 1.215), (.040, 1.258), (.15, 1.268), (.15, 1.17), (.058, 1.158)]), .009, .0050)
        return np.minimum(d, cl(P))

    VZ = .965
    vedge = lambda z: np.interp(z, [.70, VZ, 1.06, 1.16, 1.22], [-.02, .0, .055, .088, .092]).astype(F)

    def vest_region(P):
        q, z = mx(P), P[:, 2]
        hem = .735 - .040 * bell(q[:, 0], .060, .035) * step(.05, .0, P[:, 1])
        r = np.where(P[:, 1] < .07, vedge(z) - q[:, 0], -.05)
        r = np.maximum(r, np.where(q[:, 0] > .125, .086 - np.hypot(P[:, 1] - .110, z - 1.075), -.05))
        return np.maximum(np.maximum(r, hem - z), np.maximum(z - 1.180, q[:, 0] - .19))
    vest = sheet(solid, vest_region, .0070, .0065)

    def vest_paint(c):
        P = c.P
        r = vest_region(P)
        a = np.arctan2(P[:, 0], -(P[:, 1] - .07)) * .15
        dm = np.abs((a / .030 + P[:, 2] / .042) % 1 - .5) + np.abs((a / .030 - P[:, 2] / .042) % 1 - .5)       # brocade
        col = mix(cloth(c, WINE, WINE_LT, hexc("#3A0816"), 3), WINE_LT, step(.30, .18, dm) * .45)
        back = P[:, 1] > .10
        col = np.where(back[:, None], cloth(c, hexc("#2A2226"), hexc("#5A4C52"), hexc("#141013"), 5), col)
        tr = step(-.0085, -.0070, r)
        col = mix(col, GOLD, tr * .9)
        col = mix(col, hexc("#3A0816"), step(.0022, .0008, np.abs(P[:, 0] - .002)) * (P[:, 2] < VZ) * (P[:, 1] < .05) * .8)
        pk = np.where(P[:, 1] < .05, polygon(np.stack([np.abs(P[:, 0]) - .092, P[:, 2] - .800], 1), [(-.034, -.006), (.034, .004), (.034, .012), (-.034, .002)]), 9)
        col = mix(col, GOLD, step(.0005, -.0010, pk) * .9)
        return dict(col=col, rough=.5 - .1 * tr, metal=tr * .6)

    f = face(skull=((0, .018, 1.565), (.172, .184, .182)), jaw=((0, -.014, 1.420), (.140, .148, .124)), chin=((0, -.134, 1.338), (.036, .036, .032)), cheek=((.092, -.122, 1.442), (.048, .046, .040)),
             eye=(.0670, -.1430, 1.500), er=.0420, lid=(.0210, .12), low=.0190, bag=0, ear=.86, ridge=.018, folds=.12, nose=big_nose(.012, .62, ((0, -.226, 1.452), (.023, .025, .021)), .018, r=(.011, .013, .017)),
             mouth=NS(z=1.370, w=.054, c=1.5, skew=.08, open=.012, up=.0068, lo=.0094))
    E = f.E

    def lashes(P):
        q = mx(P)
        t = np.linspace(-.036, .040, 9)
        z = np.minimum(.0210 + .12 * t - 3.0 * t * t, .034)
        R = f.ER + .0085
        c = np.stack([E[0] + t, E[1] - np.sqrt(np.clip(R * R - t * t - z * z, 1e-6, 1)), E[2] + z], 1)
        c = np.concatenate([c, [c[-1] + A(.012, .004, .010)]])
        return chain(q, c, [.0014, .0022, .0028, .0032, .0034, .0036, .0038, .0040, .0040, .0008])

    # ---- sharp bob, longer toward the cheeks
    def hair(P):
        q = mx(P)
        a = np.arctan2(P[:, 0], -P[:, 1])
        d = ell(q, (0, .026, 1.572), (.205, .212, .204))
        d = smin(d, ell(q, (0, .040, 1.450), (.226, .196, .190)), .07)
        d = d - .007 * locks(a * .20, P[:, 2] * .5, .030, 4)
        d = smax(d, 1.352 + .30 * P[:, 1] - P[:, 2], .006)                                 # cut line
        face_ = np.maximum(np.maximum(q[:, 0] - .150 - .10 * np.clip(1.50 - P[:, 2], 0, 1) * 0, P[:, 1] + .045), P[:, 2] - 1.592 - .02 * np.cos(P[:, 0] * 14))
        d = smax(d, -face_, .012)
        return smax(d, -(ell(q, (0, .018, 1.40), (.165, .150, .20))), .010)
    hair_d = lambda P: .0020 * strands(np.arctan2(P[:, 0], -P[:, 1]) * .20, P[:, 2], 4, 170, .10)

    def hair_p(c):
        r = hair_paint(HAIR, HAIR_LT, 2, .38)(c)
        sh = bell(c.P[:, 2] + .02 * np.cos(np.arctan2(c.P[:, 0], -c.P[:, 1]) * 3), 1.605, .020) + .6 * bell(c.P[:, 2], 1.45, .015)
        return dict(col=mix(r["col"], hexc("#B0605A"), sh * .35), rough=.36)

    # ---- green dealer's visor
    VR = rotm(-8, 0, 0)
    vl = lambda P: (P - A(0, .022, 1.640)) @ VR
    vband = lambda P: smax(np.abs(np.hypot(vl(P)[:, 0] / .965, vl(P)[:, 1]) - .2105) - .0075, np.abs(vl(P)[:, 2]) - .021, .005)

    rim_ = lambda q: (np.sqrt((q[:, 0] / .211) ** 2 + ((q[:, 1] + .030) / .300) ** 2) - 1) * .23          # leaves the band without a corner

    def brim(P):
        q = vl(P)
        zs = -.010 - .34 * np.clip(-q[:, 1] - .19, 0, 1) - 1.7 * q[:, 0] ** 2 * np.clip((np.hypot(q[:, 0] / .965, q[:, 1]) - .214) / .05, 0, 1)
        return smax(np.maximum(np.abs(q[:, 2] - zs) - .0042, q[:, 1] + .030), rim_(q), .005)

    def brim_paint(c):
        q = vl(c.P)
        r = .262 + rim_(q)
        col = mix(hexc("#0E5A36"), hexc("#3FC47A"), step(.16, .26, r) * .8)
        s = q[:, 0] + .4 * q[:, 1]
        col = mix(col, hexc("#C8FFD8"), (bell(s, -.150, .012) + .5 * bell(s, -.118, .005)) * .6 * step(0, .3, c.up))
        return dict(col=mix(col, hexc("#0A3A22"), step(.250, .254, r) * .8), rough=.12)

    # ---- bow tie, dice earrings
    KC, KN = front(lambda P: b.neck(P) - F(.012), 0, 1.198)
    KB = basis(KN)

    def bow(P):
        q = (P - KC - KN * .012) @ KB
        m = mx(q)
        a = np.clip(m[:, 0] / .062, 0, 1)
        w = ell(m, (.036, 0, 0), (.036, .014, .027)) - .0025 * np.sin(m[:, 2] * 260 / (1 + 2 * a)) * step(.055, .02, m[:, 0])
        w = smax(w, m[:, 0] - .060, .006)
        return np.minimum(w, ell(q, (0, .004, 0), (.013, .014, .015)))
    EC = (.176, -.012, 1.318)
    ERt = rotm(20, 25, 10)
    dice = lambda P: box(mx(P), EC, (.0135, .0135, .0135), .004, ERt)

    def dice_paint(c):
        q = (mx(c.P) - A(*EC)) @ ERt / F(.0135)
        ax = np.abs(q).argmax(1)
        i = np.arange(len(q))
        u, v = q[i, (ax + 1) % 3], q[i, (ax + 2) % 3]
        pip = np.minimum.reduce([np.hypot(u - x, v - y) for x, y in ((0, 0), (.5, .5), (-.5, -.5), (.5, -.5), (-.5, .5))])
        return dict(col=mix(hexc("#C81E30"), hexc("#FFF6E8"), step(.24, .16, pip)), rough=.25)
    hook = lambda P: cone(mx(P), (.176, -.012, 1.330), (.186, -.006, 1.392), .0024, .0024)

    # ---- cards: the pack in the left hand, a packet in the right
    LD, RD = A(.782, .064, .980), A(-.800, .060, .974)
    LH, RH = (.064, .046, .0150), (.064, .046, .0085)
    pack = lambda c0, h: (lambda P: box(P, c0, h, .0030) + .0006 * np.sin(P[:, 2] * 2400))

    def cards_paint(c0, h):
        def f_(c):
            q = (c.P - c0) / A(*h)
            top = np.abs(q[:, 2]) > .80
            e = np.maximum(np.abs(q[:, 0]) - .0, np.abs(q[:, 1]))
            bd = np.maximum((np.abs(q[:, 0]) - 1) * h[0], (np.abs(q[:, 1]) - 1) * h[1])       # metres from the rim, < 0
            u, v = q[:, 0] * h[0] / .0085, q[:, 1] * h[1] / .0085
            dm = np.abs((u + v) % 1 - .5) + np.abs((u - v) % 1 - .5)
            back = mix(hexc("#B01C2E"), hexc("#F6E4D8"), step(.62, .74, dm) * .8)
            back = mix(back, hexc("#FBF7EC"), step(-.0068, -.0056, bd))
            side = mix(hexc("#F4EFE2"), hexc("#A89F8C"), step(.2, .9, np.sin(c.P[:, 2] * 2400) * .5 + .5) * .55)
            return dict(col=np.where(top[:, None], back, side) + 0 * e[:, None], rough=.45)
        return f_

    ch.carrier(b.solid, ((-.66, -.26, .10), (.66, .36, 1.38)), 8)
    def shadow_(c, r):  # eye shadow above the eye only
        q = mx(c.P)
        e = np.hypot((q[:, 0] - .070) / 1.25, q[:, 2] - 1.508)
        r["col"] = mix(r["col"], hexc("#5A3A78"), step(.055, .030, e) * step(1.496, 1.512, q[:, 2]) * (c.P[:, 1] < -.05) * .72)
        return r
    f.parts(ch, f.paint(SK, nred=.18, nc=(0, -.225, 1.452), blush=.42, red=hexc("#D0584A"), lip=hexc("#B81F36"), lid_a=.10, extra=shadow_), hexc("#4A7A3E"),
            f.brows([(.028, 1.572, .0048), (.060, 1.588, .0064), (.096, 1.588, .0050), (.128, 1.566, .0015)], .007, .006, lift=.004), hair_paint(HAIR, HAIR_LT, 3), (.02, -1, .0), veins=.05)
    ch.add(Part("lashes", lashes, ((-.13, -.22, 1.48), (.13, -.09, 1.56)), flat(hexc("#120C0E"), .5), 420, None, "Head", .0018, uv=.8, cast=False, hide=False))
    ch.add(Part("hair", hair, ((-.26, -.23, 1.27), (.26, .27, 1.80)), hair_p, 3600, hair_d, "Head", .0046, uv=1.1, shade=.7))
    many(ch, "visor", [(vband, lambda c: dict(col=mix(cloth(c, hexc("#1C1A1E"), hexc("#4A464E")), GOLD, step(.0040, .0030, np.abs(np.abs(vl(c.P)[:, 2]) - .013)) * .8), rough=.6)), (brim, brim_paint)],
         ((-.29, -.36, 1.48), (.29, .27, 1.72)), 2000, "Head", .0042, cast=False, hide=False)
    many(ch, "earrings", [(dice, dice_paint), (hook, metal)], ((-.24, -.04, 1.29), (.24, .03, 1.40)), 500, "Head", .0022, cast=False, hide=False, uv=1.5)
    neck_part(ch, b, SK, z=(1.12, 1.34))
    white = lambda c: dict(col=grime(cloth(c, hexc("#EDE9E0"), hexc("#FFFEF8"), hexc("#BDB6AC"), 4), c, np.full(len(c.P), .03, F), hexc("#9A8A6A")), rough=.75)
    pleat = lambda P: .0014 * np.abs(np.sin(P[:, 0] / .011 * math.pi)) * (np.abs(P[:, 0]) < .075) * (P[:, 1] < .05) + .0003 * cloth_weave(P, 1500)
    ch.add(Part("shirt", shirt, ((-.56, -.16, .70), (.56, .32, 1.29)), white, 5000, pleat, None, .0052, smooth=4))
    ch.add(Part("vest", vest, ((-.20, -.17, .67), (.20, .30, 1.20)), vest_paint, 2600, lambda P: .0004 * cloth_weave(P, 1300), None, .0042, smooth=4))
    sat = lambda k: (lambda c: dict(col=cloth(c, k, k * 2.6 + F(.05), k * .4, 3), rough=.30))
    bt = [front(solid, .0, z) for z in (.925, .875, .825, .775)]
    GR = (.074, .083, .083, .074, .078, .074, .062)
    small = [(bow, sat(hexc("#1B181D")))] + [(lambda P, p=p, n=n: button(P, p + n * .015, n, .0095, .0045), metal) for p, n in bt]
    many(ch, "bow", small, ((-.09, -.19, .75), (.09, .02, 1.26)), 1100, vox=.0026, cast=False, hide=False, uv=1.2)
    band_ = lambda P: np.maximum(smax(solid(P) - F(.0055), np.abs(np.abs(P[:, 0]) - .335) - .0125, .004), .23 - np.abs(P[:, 0]))
    cuff = lambda P: smax(b.arms(P, tuple(r + .004 for r in SR)), np.abs(np.abs(P[:, 0]) - .553) - .021, .006)
    link = lambda P: beads(P, [(s * .556, .025, 1.040) for s in (1, -1)], .0085)
    many(ch, "sleeves", [(band_, sat(hexc("#1B181D"))), (cuff, white), (link, metal)], ((-.60, -.02, .94), (.60, .22, 1.18)), 1500, vox=.0042, cast=False)
    ch.add(Part("trousers", trousers(b, .010, .140, .76, .005), ((-.28, -.18, .12), (.28, .30, .78)), lambda c: dict(col=cloth(c, hexc("#1F1C22"), hexc("#4C4852"), hexc("#0E0D10"), 4), rough=.8),
                1100, lambda P: .0004 * cloth_weave(P, 1300), None, .0065, smooth=4, uv=.7))
    shoes(ch, shoe_paint(hexc("#1A1416"), hexc("#6A5A5C"), clean=.95), w=.062, l=.150)
    ch.add(Part("deck", pack(LD, LH), (LD - .085, LD + .085), cards_paint(LD, LH), 200, None, "LeftHand", .0030, uv=1.8, shade=.5, cast=False, hide=False))
    ch.add(Part("packet", pack(RD, RH), (RD - .085, RD + .085), cards_paint(RD, RH), 200, None, "RightHand", .0030, uv=1.8, shade=.5, cast=False, hide=False))
    hands(ch, SK, nail=hexc("#B81F36"), red=.18, puff=-.0030, tris=3400)

    def pose(arm, t):
        br = loop(t, 2)
        sh = bump(t, .04, .50, .05)                                                # overhand shuffle
        dl = bump(t, .56, .94, .06)                                                # deals to both sides
        chop = (.5 - .5 * math.cos(TAU * 16 * t)) * sh
        k = max(0., math.sin(TAU * (t - .56) / .38 * 2)) if dl > 0 else 0.           # two throws
        who = 1 if t < .75 else -1
        stand(arm, (.006 * loop(t), .004, -.004), spine=(-1 + .6 * br, 0, 0), chest=(1 + br, 0, .8 * loop(t)),
              head=(5 * sh - 3 * dl * k + 2, 11 * dl * k * who, 3 * loop(t, 1, .2)))
        d = (.045, -.270, 1.085 + .004 * br + .008 * chop)
        grasp(arm, "Left", d, tuple(LD), point=(-.86, -.42, .05), palm=(-.05, -.42, .90), elbow=(.9, .1, -.9), curl=(16, 30, 26), thumb=(24, 20))
        # the packet stands behind the pack, backs to the customer, and drops into it; the hand stays behind the cards
        up = (d[0] - .012, d[1] + .030, d[2] + .058 + .050 * chop)
        far_ = (-.085 * who - .07, -.355, 1.150)
        w = dl * k
        grasp(arm, "Right", lerp3(up, far_, w), tuple(RD), point=lerp3((.86, -.22, .20), (.45, -.88, .10 + .30 * k), w), palm=lerp3((.10, -.90, .05), (.20, -.30, -.92), w), elbow=(-1, .1, -.45), curl=lerp3((14, 24, 20), (6, 10, 8), w), thumb=(18, 18))
    return ch, pose, 8.0


# ================================================================================================ 6 CLUB: the DJ behind the bar
def star(U, r=.03, k=.42, n=5):
    """Signed distance of a five-pointed star round the origin."""
    return polygon(U, [((r if i % 2 == 0 else r * k) * math.sin(math.pi * i / n), (r if i % 2 == 0 else r * k) * math.cos(math.pi * i / n)) for i in range(2 * n)])


def club():
    ch = Character("Trader_Club")
    J = ch.J
    SK = hexc("#7E5034")
    PINK, PINK_LT, PINK_DK = hexc("#E0287C"), hexc("#FF7FB4"), hexc("#7E0F48")
    TEAL, TEAL_LT, TEAL_DK = hexc("#0FA3A8"), hexc("#6CE4DE"), hexc("#07525A")
    YEL, INK = hexc("#FFC72E"), hexc("#17151C")
    HAIR = hexc("#1C1416")
    b = body(ch, belly=((0, .058, .840), (.146, .110, .195)), chest=((0, .092, 1.005), (.190, .128, .175)), hips=((0, .085, .665), (.176, .134, .126)),
             sh=(.078, .070), slope=(.074, .060), neck=.070, leg=(.100, .082, .076))
    SR = (.096, .098, .094, .088, .092, .086, .068)

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .04)

    def solid(P):
        q, z = mx(P), P[:, 2]
        d = smin(skin_(P) - F(.026) - F(.014) * bell(z, .82, .07), b.arms(P, SR, None, .0115, 5), .05)
        dr = (.5 + .5 * np.sin((z + .5 * q[:, 0]) * TAU / .085 + 5 * vnoise(P, 7, 8))) ** 2.2
        return d - .0065 * dr * step(1.10, 1.0, z) * step(.74, .80, z)

    edge = lambda z: np.interp(z, [.66, .80, 1.0, 1.12, 1.20], [.042, .062, .088, .108, .110]).astype(F)

    def jacket(P):
        q, z = mx(P), P[:, 2]
        d = smax(solid(P), -np.maximum(q[:, 0] - edge(z), P[:, 1] - .05), .010)
        d = smax(d, -cone(P, (0, .09, 1.16), (0, .04, 1.42), .100, .145), .008)
        d = smax(smax(d, .715 - z, .008), q[:, 0] - .528, .008)
        return np.maximum(d, -skin_(P) - F(.0085))

    def jacket_paint(c):
        P, z = c.P, c.P[:, 2]
        x = np.abs(P[:, 0])
        slv = step(-.004, .004, np.where(z > .90, x - .222 - .10 * (z - 1.08), -1))
        body_ = cloth(c, PINK, PINK_LT, PINK_DK, 1, 1.2)
        sleeve = cloth(c, TEAL, TEAL_LT, TEAL_DK, 2, 1.2)
        col = mix(body_, sleeve, slv)
        st = np.maximum(step(.0088, .0072, np.abs(x - .300)), step(.0088, .0072, np.abs(x - .330))) * slv
        col = mix(col, hexc("#FFF4DE"), st)
        col = mix(col, INK, bell(np.where(z > .90, x - .222 - .10 * (z - 1.08), 1), 0, .0025) * .8)
        fr = P[:, 1] < .05
        zp = x - edge(z)
        teeth = step(.3, .6, np.abs((z / .0075) % 1 - .5) * 2)
        col = mix(col, mix(GOLD_DK, GOLD_LT, teeth), step(.0085, .0065, zp) * fr * (z < 1.13))
        s = star(np.stack([P[:, 0] - .150, z - .985], 1), .034)
        col = mix(col, INK, step(.0050, .0036, s) * fr)
        col = mix(col, YEL, step(.0008, -.0008, s) * fr)
        # a record on the back
        r = np.hypot(P[:, 0], z - .960)
        bk = P[:, 1] > .10
        rec = mix(INK, hexc("#4A4654"), step(.6, 1, np.abs(np.sin(r * 620))) * .5 + .5 * bell(np.sin(2 * np.arctan2(P[:, 0], z - .96) + .6), 1, .12))
        col = mix(col, YEL, step(.114, .112, r) * bk)
        col = mix(col, rec, step(.105, .103, r) * bk)
        col = mix(col, TEAL_LT, step(.040, .038, r) * bk)
        col = mix(col, PINK, step(.0008, -.0008, star(np.stack([P[:, 0], z - .960], 1), .030)) * bk)
        rb = step(1.186, 1.190, z) * (x < .19)                                          # ribbed stand-up collar
        cl = cloth(c, INK, hexc("#4A4654"), hexc("#08070A"), 3) * (.72 + .4 * np.abs(np.sin(np.arctan2(P[:, 0], -(P[:, 1] - .08)) * 40)))[:, None]
        cl = mix(cl, YEL, np.maximum(step(.0052, .0038, np.abs(z - 1.204)), step(.0052, .0038, np.abs(z - 1.224))))
        return dict(col=mix(col, cl, rb), rough=.42 - .10 * step(.4, .7, fbm(P, 9, 2, 3)) + .45 * rb)

    jacket_d = lambda P: .0012 * (fbm(P, 24, 3, 5) - .5) + .0016 * step(.0085, .0065, np.abs(P[:, 0]) - edge(P[:, 2])) * (P[:, 1] < .05)
    tee = lambda P: np.maximum(np.maximum(skin_(P) - F(.0055), np.maximum(.66 - P[:, 2], P[:, 1] - .10)),
                               np.maximum(np.maximum(np.abs(P[:, 0]) - .155, P[:, 2] - 1.19), .085 - np.hypot(P[:, 0], (P[:, 2] - 1.235) * .75)))

    def tee_paint(c):
        P = c.P
        col = cloth(c, INK, hexc("#3E3A48"), hexc("#08070A"), 4)
        w = .0165
        k = np.floor(P[:, 0] / w)
        top = .860 + .115 * np.abs(np.sin(k * 1.9 + .8)) * bell(k + .5, 0, 5.5) + .012
        on = (np.abs((P[:, 0] / w) % 1 - .5) < .38) & (np.abs((P[:, 2] / .0115) % 1 - .5) < .36) & (P[:, 2] < top) & (P[:, 2] > .845) & (np.abs(k + .5) < 6)
        h = (P[:, 2] - .845) / .125
        lv = np.where((h < .45)[:, None], hexc("#3CF08A"), np.where((h < .75)[:, None], YEL, hexc("#FF3C78")))
        return dict(col=np.where(on[:, None], lv, col), rough=.85)

    # ---- ribbed collar, cuffs and hem
    hem = lambda P: np.maximum(smax(np.maximum(solid(P) + F(.004), -skin_(P) - F(.007)), np.abs(P[:, 2] - .700) - .028, .010), np.where(P[:, 1] < .05, edge(P[:, 2]) - np.abs(P[:, 0]), -1))
    cuffs = lambda P: smax(b.arms(P, tuple(r - .010 for r in SR)), np.abs(np.abs(P[:, 0]) - .548) - .026, .010)

    def rib(along, k):
        def f_(c):
            a = along(c.P)
            col = cloth(c, INK, hexc("#4A4654"), hexc("#08070A"), 3)
            col = mix(col, YEL, step(.0048, .0034, np.abs(np.abs(a) - .010)))
            return dict(col=col * (.72 + .4 * np.abs(np.sin(k(c.P))))[:, None], rough=.92)
        return f_
    ribs = [(hem, rib(lambda P: P[:, 2] - .700, lambda P: np.arctan2(P[:, 0], -(P[:, 1] - .07)) * 55)),
            (cuffs, rib(lambda P: np.abs(P[:, 0]) - .548, lambda P: np.arctan2(P[:, 1] - .09, P[:, 2] - 1.05) * 18))]

    # ---- head: long, square chin, big grin
    f = face(skull=((0, .020, 1.565), (.166, .184, .188)), jaw=((0, -.012, 1.402), (.146, .150, .134)), chin=((0, -.134, 1.316), (.058, .040, .040)), cheek=((.094, -.122, 1.440), (.050, .046, .040)),
             lid=(.0125, .06), low=.0190, bag=0, ear=1.0, ridge=.028, folds=.6, nose=big_nose(.004, 1.25, ((0, -.226, 1.446), (.036, .032, .030)), .036, r=(.016, .020, .026)),
             mouth=NS(z=1.352, w=.068, c=.95, skew=.10, open=.021, up=.0075, lo=.0115))

    def hair(P):  # flat-top
        q = P - A(0, .022, 1.700)
        k = 1 - .55 * np.clip(q[:, 2], -.12, .2)
        d = box(np.stack([q[:, 0] * k, q[:, 1] * k, q[:, 2]], 1), (0, 0, 0), (.158, .168, .118), .042)
        d = d - .0075 * (fbm(P, 75, 2, 3) - .5) * 2
        d = smax(d, -np.maximum(P[:, 2] - 1.622 + .35 * np.clip(np.abs(P[:, 0]) - .09, 0, 1), P[:, 1] + .02), .008)       # brow line
        d = smax(d, 1.585 - P[:, 2], .02)
        return smax(d, -f.base(P) - .008, .002)

    def hair_p(c):
        z = c.P[:, 2]
        v = np.clip(c.h / .0030, 0, 1)
        col = mix(HAIR * .7, HAIR * 2.2 + F(.02), v)
        tip = step(1.745, 1.795, z + .012 * (vnoise(c.P, 60, 4) - .5) * 2)
        col = mix(col, mix(hexc("#C98A1E"), hexc("#FFD65C"), v), tip)
        return dict(col=mix(col, col * 1.4, c.edge * .3), rough=.88)
    curls = lambda P: .0030 * np.abs(np.sin(vnoise(P, 95, 4) * 9)) * (.6 + .4 * vnoise(P, 210, 5))

    def fade(c, r):  # shaved sides, a line cut in
        P, z = c.P, c.P[:, 2]
        x = np.abs(P[:, 0])
        side = step(-.105, -.030, P[:, 1] - .10 * (z - 1.55)) * step(1.395, 1.60, z) * step(.40, .60, z - 1.0) * (norm((mx(P) - A(.190, .020, 1.485)) * A(1, 1, .8)) > .050)
        dots = .55 + .45 * step(.35, .65, vnoise(P, 480, 3))
        line = bell(z - 1.565 - .25 * (P[:, 1] + .02), 0, .0035) * step(.12, .15, x)
        r["col"] = mix(r["col"], HAIR * .9, side * dots * .92 * (1 - line))
        r["col"] = mix(r["col"], HAIR, bell(np.hypot(P[:, 0], (z - 1.300) * .9), 0, .017) * dots * .85 * (P[:, 1] < -.10))        # soul patch
        r["rough"] = np.where(side > .3, .75, r["rough"]).astype(F)
        return r

    # ---- mirrored sunglasses
    GC, GR = (.066, -.214, 1.500), rotm(-5, 0, 13)
    gl = lambda P: (mx(P) - A(*GC)) @ GR

    def lshape(g):
        U = np.abs(np.stack([g[:, 0], g[:, 2] + .10 * g[:, 0]], 1)) - A(.052 - .020, .036 - .020)
        return np.sqrt((np.maximum(U, 0) ** 2).sum(1)) + np.minimum(U.max(1), 0) - F(.020)

    def frame_(P):
        q, g = mx(P), gl(P)
        d = smax(np.abs(lshape(g)) - .0052, np.abs(g[:, 1]) - .0060, .003)
        d = np.minimum(d, chain(q, [(0, -.228, 1.512), (.014, -.227, 1.511), (.022, -.223, 1.508)], [.0050] * 3))
        return np.minimum(d, chain(q, [(.116, -.200, 1.512), (.160, -.150, 1.516), (.185, -.060, 1.516), (.192, .020, 1.512)], [.0070, .0066, .0058, .0050]))
    lens = lambda P: (lambda g: np.maximum(np.abs(g[:, 1] + .008 * (1 - (g[:, 0] / .055) ** 2)) - .0022, lshape(g)))(gl(P))

    def lens_paint(c):
        g = gl(c.P)
        col = mix(hexc("#FF8A1E"), hexc("#D0207A"), step(-.030, .010, g[:, 2]))
        col = mix(col, hexc("#3A1E8C"), step(.008, .036, g[:, 2]))
        s = g[:, 0] * .75 + g[:, 2] * .65
        return dict(col=mix(col, hexc("#FFF2E0"), (bell(s, .018, .0060) + .6 * bell(s, .032, .0026)) * .85), rough=.05)

    # ---- headphones round the neck
    HP, HN = front(solid, .134, 1.112)
    HB = basis(HN)
    HC = HP + HN * .020

    def cup(P):
        q = (mx(P) - HC) @ HB
        r = np.hypot(q[:, 0], q[:, 2])
        return smax(r - .058 + .012 * step(.0, .022, q[:, 1]), np.abs(q[:, 1] - .004) - .022, .008)

    def cushion_(P):
        q = (mx(P) - HC) @ HB
        return np.sqrt((np.hypot(q[:, 0], q[:, 2]) - .044) ** 2 + (q[:, 1] + .014) ** 2) - .0180
    BAND = curve([tuple(HC + HN * .010), (.176, -.010, 1.205), (.172, .095, 1.256), (.122, .212, 1.252), (0, .256, 1.238)], 5)
    band = lambda P: chain(mx(P), BAND, [.0105] * len(BAND)) + .0
    padb = lambda P: smax(chain(mx(P), BAND, [.0165] * len(BAND)), .165 - P[:, 1], .006)

    def cup_paint(c):
        q = (mx(c.P) - HC) @ HB
        r = np.hypot(q[:, 0], q[:, 2])
        col = mix(hexc("#F4F1EA"), hexc("#B8B2A8"), step(.6, .3, fbm(c.P, 40, 2, 3)) * .4)
        col = mix(col, YEL, step(.0340, .0325, r) * (q[:, 1] > .005))
        col = mix(col, INK, step(.0008, -.0008, star(q[:, [0, 2]], .025)) * (q[:, 1] > .005))
        return dict(col=mix(col, PINK, bell(r, .0460, .0026) * (q[:, 1] > 0)), rough=.28)

    # ---- chain
    lay = lambda P: skin_(P) - F(.0055)
    NK = [(.082, 1.130), (.074, 1.090), (.056, 1.050), (.030, 1.022), (.0, 1.012)]
    B1 = curve(on_front(lay, NK + [(-x, z) for x, z in NK[-2::-1]], .008), 3)
    PC, PN = front(lay, 0, .982)
    PB = basis(PN)
    pend = lambda P: (lambda q: smax(star(q[:, [0, 2]], .027, .45), np.abs(q[:, 1]) - .0050, .003))((P - PC - PN * .010) @ PB)

    # ---- glass in the left hand (open end on the thumb side), towel in the right palm
    M = (float(J["LeftHandMiddle1"][0]) + .008, -.006, .954)
    gq = lambda P: P - A(*M)

    def glass(P):
        q = gq(P)
        r = np.hypot(q[:, 0], q[:, 2])
        a = np.arctan2(q[:, 0], q[:, 2])
        R = .046 - .075 * np.clip(q[:, 1], -.12, .12)
        fac = .0022 * np.abs(np.sin(a * 5)) * step(-.030, -.010, q[:, 1])
        d = smax(r - R + fac, np.abs(q[:, 1]) - .108, .004)
        return np.maximum(d, -np.maximum(r - R + .0062, q[:, 1] - .086))

    def glass_paint(c):
        q = gq(c.P)
        a = np.arctan2(q[:, 0], q[:, 2])
        col = mix(hexc("#A9D4DC"), hexc("#EAFBFC"), step(.2, .8, np.abs(np.sin(a * 5))) * .6 + .4 * c.edge)
        col = mix(col, hexc("#FFFFFF"), bell(np.sin(a * 2 + .5), 1, .05) * .9)
        return dict(col=mix(col, hexc("#5E9AA8"), step(.070, .095, q[:, 1]) * .5), rough=.06)
    TC = A(-.782, .060, .944)

    def towel(P):
        q = P - TC
        a = np.arctan2(q[:, 1], q[:, 0])
        w = .010 * np.sin(a * 6 + 1) * np.clip(-q[:, 2] / .05, 0, 1) + .005 * np.sin(a * 11)
        d = ell(q, (0, 0, -.045), (.112, .124, .105)) - 1.5 * w
        d = np.maximum(d, -(d + F(.0095)))
        return smax(d, -.105 + .016 * np.sin(a * 3 + 2) - q[:, 2], .003)

    def towel_paint(c):
        q = c.P - TC
        col = cloth(c, hexc("#EFEBDD"), hexc("#FFFFFA"), hexc("#B4AC9A"), 3)
        a = np.arctan2(q[:, 1], q[:, 0]) * .07
        s = np.maximum(step(.0042, .0030, np.abs((a / .030) % 1 - .5) * .030), step(.0040, .0030, np.abs(q[:, 2] + .078)))
        return dict(col=mix(col, TEAL, s * .85), rough=.95)

    ch.carrier(b.solid, ((-.66, -.26, .10), (.66, .36, 1.38)), 8)
    f.parts(ch, f.paint(SK, nred=.12, nc=(0, -.226, 1.446), blush=.14, red=hexc("#8E3A2A"), lip=hexc("#8E4A40"), lid_a=.3, extra=fade), hexc("#3A2416"),
            f.brows([(.024, 1.572, .0065), (.060, 1.590, .0088), (.102, 1.584, .0070), (.134, 1.558, .0020)], .008, .007, lift=.012), hair_paint(HAIR, hexc("#4A3630"), 3), (.0, -1, 0), veins=.1,
            teeth_p=f.teeth_paint(hexc("#FFF9EA"), gold=(1,)))
    ch.add(Part("hair", hair, ((-.24, -.24, 1.55), (.24, .28, 1.86)), hair_p, 2300, curls, "Head", .0046, uv=1.0))
    many(ch, "sunglasses", [(frame_, lambda c: dict(col=mix(INK, hexc("#5A5668"), c.edge * .7), rough=.22)), (lens, lens_paint)], ((-.21, -.25, 1.44), (.21, .04, 1.56)), 1500, "Head", .0026, cast=False, hide=False, uv=1.4)
    neck_part(ch, b, SK, z=(1.08, 1.34))
    ch.add(Part("chest", skin_, ((-.13, -.14, 1.05), (.13, .10, 1.20)), lambda c: dict(col=skin(c, SK, 3), rough=.55), 260, None, None, .0065))
    ch.add(Part("tee", tee, ((-.16, -.16, .65), (.16, .11, 1.20)), tee_paint, 1100, lambda P: .0004 * cloth_weave(P, 1400), None, .0055))
    ch.add(Part("jacket", jacket, ((-.55, -.22, .69), (.55, .34, 1.26)), jacket_paint, 5600, jacket_d, None, .0056, smooth=4))
    many(ch, "ribs", ribs, ((-.60, -.20, .65), (.60, .34, 1.27)), 2100, vox=.0046, cast=False,
         detail=lambda P: .0016 * np.abs(np.sin(np.where(np.abs(P[:, 0]) > .45, np.arctan2(P[:, 1] - .09, P[:, 2] - 1.05) * 18, np.where(P[:, 2] > 1, np.arctan2(P[:, 0], -(P[:, 1] - .08)) * 40, np.arctan2(P[:, 0], -(P[:, 1] - .07)) * 55)))))
    many(ch, "phones", [(cup, cup_paint), (cushion_, lambda c: dict(col=leather(c, INK, hexc("#5A5664")), rough=.6)), (band, lambda c: metal(c, hexc("#C8C6C2"), hexc("#6A6764"), hexc("#FFFFFF"), 3, .25)),
                        (padb, lambda c: dict(col=leather(c, PINK, PINK_LT), rough=.5))], ((-.24, -.20, 1.04), (.24, .29, 1.29)), 2300, "Spine2", .0032, cast=False, hide=False, uv=1.2)
    many(ch, "chain", [(lambda P: beads(P, B1, .0066), metal), (pend, metal)], ((-.10, -.18, .94), (.10, .06, 1.15)), 900, vox=.0022, cast=False, hide=False)
    ch.add(Part("trousers", trousers(b, .016, .118, .72), ((-.29, -.21, .09), (.29, .31, .74)),
                lambda c: dict(col=mix(cloth(c, hexc("#26242E"), hexc("#565264"), hexc("#0E0D12"), 4), hexc("#F4F1EA"), step(.0075, .0055, np.abs(c.P[:, 1] - .080)) * (np.abs(c.P[:, 0]) > .16) * (c.P[:, 2] < .66)), rough=.8),
                1000, lambda P: .0004 * cloth_weave(P, 1300), None, .0065, smooth=4, uv=.7))
    shoes(ch, shoe_paint(hexc("#EDEAE2"), hexc("#FFFFFF"), sole=hexc("#E0287C"), toe=hexc("#0FA3A8"), clean=.95))
    ch.add(Part("glass", glass, ((M[0] - .07, M[1] - .125, M[2] - .07), (M[0] + .07, M[1] + .125, M[2] + .07)), glass_paint, 900, None, "LeftHand", .0026, uv=1.2, shade=.35, cast=False, hide=False))
    ch.add(Part("towel", towel, (TC - A(.15, .16, .145), TC + A(.15, .16, .085)), towel_paint, 1000, lambda P: .0008 * vnoise(P, 420, 2), "RightHand", .0032, cast=False, hide=False))
    ring_c = J["RightHandRing2"]
    many(ch, "ring", [(lambda P: torus(P, ring_c, .0225, .0048, rotm(0, 90, 0)), metal)], (ring_c - .04, ring_c + .04), 200, "RightHandRing2", .0020, cast=False, hide=False, uv=1.3)
    hands(ch, SK, nail=hexc("#C99A80"), red=.12, puff=.0010, tris=3400)

    BEATS = 12

    def pose(arm, t):
        beat = (.5 - .5 * math.cos(TAU * BEATS * t)) ** 1.4                             # down on every beat
        side = loop(t, BEATS // 2, .25)
        look = bump(t, .60, .90, .08)                                                   # holds the glass up to the light
        wipe = 1 - look
        stand(arm, (.016 * side, .004, -.004 - .016 * beat), hips=(0, 4 * side), spine=(1 + 1.5 * beat, -2 * side, 2.0 * side), chest=(1 + 1.5 * beat, 3 * side, -3.0 * side),
              head=(1 + 8 * beat - 11 * look, 7 * loop(t, 1, .1) * wipe + 13 * look, 4 * side + 5 * look))
        rim = (M[0], M[1] - .104, M[2])
        g = lerp3((.035, -.295, 1.140 - .012 * beat), (.165, -.300, 1.400 - .010 * beat), look)
        top = lerp3((-.28, -.18, .94), (-.30, -.12, .94), look)
        grasp(arm, "Left", g, rim, top=top, point=lerp3((-.25, -.95, -.10), (-.10, -.98, 0), look), elbow=(.9, .1, -.9), curl=(26, 38, 32), thumb=(12, 30))
        w = TAU * BEATS * t
        u = Vector(top).normalized()
        at_ = Vector(g) + u * (.004 + .008 * math.sin(w * 2)) + Vector((.014 * math.cos(w), .010 * math.sin(w), 0))
        at_ = lerp3(tuple(at_), (-.150, -.270, 1.110 - .010 * beat), look)
        rest = tuple(TC + A(0, 0, .010))
        ax = lerp3(tuple(-u), (.55, .10, -.75), look)
        grasp(arm, "Right", at_, rest, point=lerp3((.55 + .22 * math.sin(w), -.70, .28), (.55, -.80, .15), look), palm=ax, elbow=(-.95, .1, -.55), curl=(8, 14, 10), thumb=(14, 10))
    return ch, pose, 7.2


# ================================================================================================ 7 GUARD SHIP: the quartermaster
def guardship():
    ch = Character("Trader_GuardShip")
    J = ch.J
    SK = hexc("#E2B090")
    BLUE, BLUE_LT, BLUE_DK = hexc("#8FA6B8"), hexc("#C6D6E0"), hexc("#50667A")
    NAVY, NAVY_LT, NAVY_DK = hexc("#1F2C46"), hexc("#4A5E84"), hexc("#0D1422")
    HAIR, HAIR_LT = hexc("#6E655C"), hexc("#D6CEC2")
    b = body(ch, belly=((0, .002, .805), (.214, .196, .215)), chest=((0, .088, 1.0), (.184, .134, .172)), hips=((0, .085, .665), (.204, .165, .138)),
             sh=(.068, .062), slope=(.074, .060), neck=.082, leg=(.112, .090, .080), seat=.09)
    SR = (.082, .087, .088, .088, .080, .070, .060)
    BARE = (.060, .060, .056, .056, .062, .052, .041)

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .05)

    def solid(P):
        q, z = mx(P), P[:, 2]
        d = smin(skin_(P) - F(.012), b.arms(P, SR, None, .0085, 6), .045)
        dr = (.5 + .5 * np.sin((z + .45 * q[:, 0]) * TAU / .10 + 5 * vnoise(P, 6, 8))) ** 2.4
        d = d - .0060 * dr * bell(z, .86, .09) * step(.05, .13, q[:, 0])
        return d + .0050 * bell(z, .855, .012) * bell(P[:, 0], 0, .05) * (P[:, 1] < 0)                       # tight round the buttons
    END = .392

    def shirt(P):
        z = P[:, 2]
        d = smax(solid(P), -cone(P, (0, .085, 1.17), (0, .035, 1.42), .084, .125), .006)
        d = np.maximum(smax(d, np.abs(P[:, 0]) - END, .008), .66 - z)
        d = np.maximum(d, -skin_(P) - F(.004))
        cl = sheet(lambda p: b.neck(p) - F(.003), lambda p: polygon(np.stack([np.abs(p[:, 0]), p[:, 2]], 1), [(.006, 1.222), (.046, 1.262), (.18, 1.272), (.18, 1.18), (.082, 1.140)]), .010, .0052)
        return np.minimum(d, cl(P))
    roll = lambda P: np.maximum(smax(b.arms(P, tuple(r + .011 for r in SR)), np.abs(np.abs(P[:, 0]) - .376) - .027, .012), -(b.arms(P, BARE) - F(.004)))
    roll2 = lambda P: smax(b.arms(P, tuple(r + .017 for r in SR)), np.abs(np.abs(P[:, 0]) - .366) - .011, .010)

    TIE = [(-.018, 1.215), (.018, 1.215), (.014, 1.180), (.037, .900), (0, .855), (-.037, .900), (-.014, 1.180)]
    tie = sheet(solid, poly_xz(TIE, .05, False), .007, .008, .010)
    kp, kn = front(solid, 0, 1.195)
    knot = lambda P: smin(tie(P), ell(P, kp + kn * .008, (.024, .016, .021)), .006)
    PKT = [(.066, .925), (.152, .930), (.150, 1.015), (.068, 1.010)]                                       # breast pockets
    FLP = [(.064, .985), (.108, .972), (.154, .990), (.152, 1.022), (.066, 1.017)]
    pk, fl = poly_xz(PKT, .05), poly_xz(FLP, .05)

    def shirt_paint(c):
        P, z = c.P, c.P[:, 2]
        col = cloth(c, BLUE, BLUE_LT, BLUE_DK, 1, 1.1)
        for r in (pk(P), fl(P)):
            col = mix(col, BLUE_DK * .7, bell(r, .001, .0026) * .9)
            col = mix(col, BLUE_LT, stitches(r + .007, P[:, 0] + z, .009, .0011) * .6)
        fr = (P[:, 1] < .05) & (z < 1.19)
        col = mix(col, BLUE_DK * .8, bell(np.abs(P[:, 0]), .019, .0018) * fr * .7)
        d = np.hypot(np.arctan2(P[:, 1] - .11, z - 1.07) * .085 + .02, np.abs(P[:, 0]) - .292)              # round patch on the upper arm
        on = z > .95
        col = mix(col, hexc("#E2601C"), step(.034, .032, d) * on)
        col = mix(col, NAVY, step(.028, .026, d) * on)
        col = mix(col, GOLD, step(.0015, -.0005, np.minimum(np.abs(d - .014) - .0022, np.hypot(d, 0) - .006)) * on)
        sw = bell(np.hypot(np.abs(P[:, 0]) - .235, z - .985), 0, .045) * .35                              # sweat under the arm
        col = mix(col, BLUE_DK, sw)
        ink = step(.0062, .0048, np.hypot(P[:, 0] - .108, (z - .945) * .8) - .004 * vnoise(P, 200, 2)) * fr        # the pen leaked
        col = mix(col, hexc("#22307A"), ink * .85)
        return dict(col=grime(col, c, np.full(len(P), .06, F), hexc("#6E6658")), rough=.82)

    shirt_d = lambda P: .0004 * cloth_weave(P, 1300) + .0010 * (fbm(P, 26, 3, 5) - .5) + .0022 * step(.0015, -.0015, pk(P)) + .0026 * step(.0015, -.0015, fl(P))
    tie_paint = lambda c: dict(col=mix(cloth(c, NAVY, NAVY_LT, NAVY_DK, 6), hexc("#C8912E"), step(.10, .06, np.abs(((c.P[:, 2] - .8 * c.P[:, 0]) / .046) % 1 - .5)) * .8), rough=.5)
    epaul = sheet(solid, lambda P: np.maximum(np.maximum(np.abs(P[:, 1] - .112) - .030, 1.05 - P[:, 2]), np.maximum(.098 - np.abs(P[:, 0]), np.abs(P[:, 0]) - .222)), .008, .0065)

    def epaul_paint(c):
        x = np.abs(c.P[:, 0])
        col = cloth(c, NAVY, NAVY_LT, NAVY_DK, 3)
        g = np.maximum(step(.0045, .0032, np.abs(x - .205)), step(.0045, .0032, np.abs(x - .190)))
        g = np.maximum(g, step(.0008, -.0008, star(np.stack([x - .150, c.P[:, 1] - .112], 1), .019)))
        return dict(col=mix(col, GOLD, g), rough=.7 - .35 * g, metal=g * .7)

    # ---- head: long, jug ears, heavy cheeks, hooked nose, eyes over the glasses
    f = face(skull=((0, .018, 1.560), (.164, .182, .184)), jaw=((0, -.010, 1.398), (.160, .152, .134)), chin=((0, -.130, 1.318), (.044, .040, .036)), cheek=((.098, -.120, 1.424), (.056, .052, .052)), jowl=1.2,
             lid=(.0105, -.10), low=.0185, bag=1.7, ear=1.22, ear_out=.010, ridge=.030, folds=1.45,
             nose=big_nose(-.002, .95, ((0, -.246, 1.430), (.033, .042, .042)), .033, top=1.552, r=(.018, .026, .032)),
             mouth=NS(z=1.346, w=.046, c=.2, skew=.0, open=0., up=.006, lo=.0110))

    def moustache(P):
        q = mx(P)
        C = curve([(.006, -.226, 1.388), (.050, -.226, 1.380), (.094, -.200, 1.358), (.120, -.160, 1.326), (.126, -.130, 1.294)], 4)
        R = curve([(.023,), (.036,), (.032,), (.022,), (.008,)], 4)[:, 0]
        d = chain(q, C, R, .010)
        u = q[:, 2] * .9 + .40 * q[:, 0]
        return d - .010 * (locks(u, q[:, 0] + np.sign(P[:, 0]), .017, 3) - .7) - .003 * (locks(u, q[:, 0], .008, 4) - .7)

    def hair(P):
        d = f.base(P) - F(.010) - .004 * locks(np.arctan2(P[:, 0], -P[:, 1]) * .18, P[:, 2], .016, 9)
        side = np.maximum(-.040 - P[:, 1], 1.435 - .10 * step(.02, .10, P[:, 1]) - P[:, 2])
        return smax(smax(d, side, .008), -f.base(P) - .006, .002)
    strand = lambda P: .0018 * strands(np.arctan2(P[:, 0], -P[:, 1]) * .18, P[:, 2], 4, 170, .10)

    # ---- service cap
    HR = rotm(-3, 3, 0)
    hl = lambda P: (P - A(0, .016, 1.640)) @ HR

    def cap_(P):
        q = hl(P)
        r = np.hypot(q[:, 0] / .92, q[:, 1])
        bnd = smax(r - .203, np.abs(q[:, 2] - .016) - .036, .006)
        c0 = .094 - .26 * q[:, 1] * (q[:, 1] < 0) * .8
        top = ell(np.stack([q[:, 0], q[:, 1], q[:, 2] - c0 + .094], 1), (0, .004, .092), (.238, .252, .046)) - .004 * vnoise(P, 18, 3)
        neck__ = smax(r - (.196 + .30 * np.clip(q[:, 2] - .04, 0, .06)), np.abs(q[:, 2] - .07) - .040, .01)
        return smin(smin(bnd, top, .010), neck__, .010)

    def cap_paint(c):
        q = hl(c.P)
        col = cloth(c, NAVY, NAVY_LT, NAVY_DK, 5, 1.2)
        on = step(.054, .050, q[:, 2])
        col = mix(col, hexc("#11131A"), on * .75)
        pip = np.maximum(step(.0042, .0030, np.abs(q[:, 2] - .052)), step(.0040, .0028, np.abs(q[:, 2] + .014)))
        col = mix(col, hexc("#E2601C"), pip)
        return dict(col=grime(col, c, np.full(len(c.P), .05, F), hexc("#7A7060")), rough=.85)

    def peak(P):
        q = hl(P)
        x, y = q[:, 0], q[:, 1] + .080
        r = (np.sqrt((x / .186) ** 2 + (y / .205) ** 2) - 1) * .19
        zs = -.016 - .50 * np.clip(-q[:, 1] - .17, -.03, 1) - 1.3 * x ** 2
        return smax(np.maximum(np.abs(q[:, 2] - zs) - .0055, q[:, 1] + .095), r, .006)
    BD = (0, -.2045, .032)

    def badge(P):
        q = hl(P) - A(*BD)
        U = q[:, [0, 2]]
        r = np.hypot(U[:, 0], U[:, 1] * .92)
        d = smax(r - .031 - .0022 * np.cos(np.arctan2(U[:, 0], U[:, 1]) * 12), np.abs(q[:, 1]) - .0050, .003)
        d = np.minimum(d, smax(np.abs(r - .020) - .0022, np.abs(q[:, 1]) - .0085, .002))
        return np.minimum(d, smax(star(U, .016, .45), np.abs(q[:, 1]) - .0090, .002))
    cord = lambda P: (lambda q: smax(np.abs(np.hypot(q[:, 0] / .92, q[:, 1]) - .206) + np.abs(q[:, 2] + .002) - .0085, q[:, 1] + .06, .002))(hl(P))

    # ---- half-moon reading glasses low on the nose
    GC, GR = (.068, -.236, 1.446), rotm(-12, 0, 9)
    gl = lambda P: (mx(P) - A(*GC)) @ GR
    hm = lambda g: smax(np.hypot(g[:, 0], g[:, 2] * 1.15) - .0375, g[:, 2] - .013, .008)

    def frame_(P):
        q, g = mx(P), gl(P)
        d = smax(np.abs(hm(g)) - .0038, np.abs(g[:, 1]) - .0048, .002)
        d = np.minimum(d, chain(q, [(.0, -.272, 1.462), (.016, -.268, 1.462), (.034, -.246, 1.456)], [.0040] * 3))
        return np.minimum(d, chain(q, [(.103, -.226, 1.455), (.150, -.176, 1.480), (.186, -.060, 1.505), (.204, .020, 1.518)], [.0042, .0040, .0038, .0036]))
    lens = lambda P: (lambda g: np.maximum(np.abs(g[:, 1]) - .0016, hm(g)))(gl(P))
    string = lambda P: chain(mx(P), curve([(.206, .022, 1.514), (.224, -.010, 1.440), (.226, .020, 1.360), (.186, .100, 1.300), (.110, .165, 1.285), (0, .188, 1.282)], 4), [.0030] * 21)

    def lens_paint(c):
        g = gl(c.P)
        s = g[:, 0] * .7 + g[:, 2] * .7
        col = mix(hexc("#BFD8DA"), hexc("#8FB4BC"), step(.02, -.03, g[:, 2]))
        return dict(col=mix(col, hexc("#FFFFFF"), (bell(s, .004, .0050) + .6 * bell(s, .016, .0022)) * .8), rough=.07)

    # ---- clipboard on the left palm, pencil in the right hand
    BC = A(.812, .062, .9835)
    BH = (.130, .098, .0045)
    board = lambda P: box(P, BC, BH, .004)
    pages = lambda P: box(P, BC - A(.008, 0, .0072), (.116, .089, .0030), .0012) + .0008 * np.sin(P[:, 2] * 3200)
    clip = lambda P: np.minimum(box(P, BC + A(.116, 0, -.0115), (.013, .040, .0065), .003), cone(P, tuple(BC + A(.124, -.026, -.020)), tuple(BC + A(.124, .026, -.020)), .0065, .0065))

    def board_paint(c):
        q = c.P - BC
        col = wood(c, hexc("#8A5A34"), 0, 3)
        s = np.maximum(np.abs(q[:, 0] + .025) - .040, np.abs(q[:, 1]) - .040)                              # sticker on the back
        bk = q[:, 2] > .002
        col = mix(col, hexc("#F0E8D4"), step(.001, -.001, s) * bk)
        U = np.stack([-q[:, 1], q[:, 0] + .025], 1)
        col = mix(col, NAVY, step(.001, -.001, np.abs(np.hypot(U[:, 0], U[:, 1]) - .030) - .003) * bk)
        col = mix(col, hexc("#E2601C"), step(.0008, -.0008, star(U, .021)) * bk)
        return dict(col=col, rough=.6)

    def page_paint(c):
        q = c.P - BC
        u, v = q[:, 0], q[:, 1]                                                                       # u: up the page, v: across
        face_ = c.S[:, 2] < -.6
        col = mix(hexc("#F6F0DE"), hexc("#D9CDB0"), step(.55, .8, fbm(c.P, 30, 3, 4)) * .6)
        k = (u / .0170) % 1
        n = np.floor(u / .0170)
        row = (u < .072) & (u > -.098)
        line = bell(k, .10, .05) * row
        txt = (np.abs(k - .50) < .16) * (v < .050) * (v > -.050 + .03 * vnoise(np.stack([n, n * 0, n * 0], 1), 1.0, 5)) * step(.42, .55, vnoise(np.stack([u * 60, v, v * 0], 1), (1, 330, 1), 6)) * row
        bx = np.maximum(np.abs(v - .062) - .0062, np.abs(k - .50) * .0170 - .0058)
        bxl = step(.0012, .0004, np.abs(bx)) * row
        tk = np.stack([(v - .062), (k - .5) * .0170], 1)
        chk = polyline(tk, [(-.006, .000), (-.001, -.005), (.009, .010)])[0]
        done = n > -1
        col = mix(col, hexc("#6A7A90"), np.clip(line * .5 + txt * .85 + bxl * .8, 0, 1) * face_)
        col = mix(col, hexc("#C8282E"), step(.0022, .0012, chk) * row * done * face_)
        col = mix(col, NAVY, ((np.abs(u - .083) < .006) & (np.abs(v) < .045)) * step(.3, .5, vnoise(c.P, (1, 260, 1), 8)) * face_)
        side = np.abs(c.S[:, 2]) < .6
        return dict(col=mix(col, hexc("#B8AE98"), side * (.5 + .5 * np.sin(c.P[:, 2] * 3200)) * .5), rough=.85)
    PA, PZ_ = A(-.866, -.030, .918), A(-.718, -.032, 1.063)          # a short one: a long one reaches the moustache
    pd_ = (PZ_ - PA) / np.sqrt(((PZ_ - PA) ** 2).sum())
    pal = lambda P: (P - PA) @ pd_
    pencil = lambda P: np.minimum(cone(P, PA + pd_ * .026, PZ_, .0074, .0074), cone(P, PA, PA + pd_ * .026, .0008, .0074))

    def pencil_paint(c):
        s = pal(c.P)
        L = float(np.sqrt(((PZ_ - PA) ** 2).sum()))
        col = mix(hexc("#E8A81E"), hexc("#FFD868"), np.clip(c.edge, 0, 1) * .4)
        col = np.where((s < .028)[:, None], hexc("#E6C295"), col)
        col = np.where((s < .008)[:, None], hexc("#26242A"), col)
        col = np.where((s > L - .024)[:, None], hexc("#B9B6B0"), col)
        col = np.where((s > L - .010)[:, None], hexc("#D8706E"), col)
        return dict(col=col, rough=.45)

    ch.carrier(b.solid, ((-.66, -.30, .10), (.66, .36, 1.38)), 10)
    f.parts(ch, f.paint(SK, nred=.55, nc=(0, -.250, 1.430), blush=.50, shadow=.30, beard_line=1.42, lid_col=hexc("#B07460"), lid_a=.5), hexc("#5A7F98"),
            f.brows([(.022, 1.556, .0100), (.058, 1.572, .0145), (.100, 1.566, .0125), (.138, 1.540, .0040)], .014, lift=.006), hair_paint(HAIR, HAIR_LT, 3, .75), (.05, -1, -.10), veins=.8, pupil=10.5)
    ch.add(Part("moustache", moustache, ((-.19, -.29, 1.25), (.19, -.07, 1.46)), hair_paint(HAIR, HAIR_LT, 2, .7), 1700,
                lambda P: .0018 * strands(mx(P)[:, 2] * .9 + .40 * mx(P)[:, 0], mx(P)[:, 0], 4, 190, .10), "Head", .0030, uv=1.2, shade=.7))
    ch.add(Part("hair", hair, ((-.24, -.08, 1.31), (.24, .25, 1.66)), hair_paint(HAIR, HAIR_LT, 4, .75), 1200, strand, "Head", .0044))
    ch.add(Part("cap", cap_, ((-.28, -.30, 1.56), (.28, .30, 1.86)), cap_paint, 1900, lambda P: .0007 * cloth_weave(P, 900), "Head", .0050))
    many(ch, "peak", [(peak, lambda c: dict(col=mix(hexc("#121216"), hexc("#7A7884"), np.clip(c.edge, 0, 1) * .5 + .25 * step(.7, .9, vnoise(c.P, (200, 30, 30), 3))), rough=.14)), (badge, metal), (cord, metal)],
         ((-.23, -.32, 1.54), (.23, -.03, 1.74)), 1500, "Head", .0030, cast=False, hide=False)
    many(ch, "glasses", [(frame_, lambda c: dict(col=mix(hexc("#5A2E1C"), hexc("#B87A3E"), step(.45, .7, vnoise(c.P, 90, 3))), rough=.25)), (lens, lens_paint), (string, flat(hexc("#2A2428"), .8))],
         ((-.24, -.29, 1.27), (.24, .20, 1.53)), 1700, "Head", .0024, cast=False, hide=False, uv=1.3)
    neck_part(ch, b, SK, z=(1.12, 1.34))
    ch.add(Part("shirt", shirt, ((-.41, -.24, .65), (.41, .34, 1.29)), shirt_paint, 4300, shirt_d, None, .0055, smooth=4))
    ch.add(Part("tie", knot, ((-.05, -.24, .84), (.05, .02, 1.24)), tie_paint, 520, lambda P: .0004 * np.sin((P[:, 0] - P[:, 2]) * 1500), None, .0034, cast=False, uv=1.1))
    many(ch, "rolls", [(roll, lambda c: dict(col=cloth(c, BLUE * 1.06, BLUE_LT, BLUE_DK, 2), rough=.85)), (roll2, lambda c: dict(col=cloth(c, BLUE, BLUE_LT, BLUE_DK, 7), rough=.85)), (epaul, epaul_paint)],
         ((-.42, -.03, .94), (.42, .23, 1.20)), 1700, vox=.0042, cast=False)
    bt = [front(lambda P: solid(P) - F(.004), s * .109, .985) for s in (1, -1)]
    pins = [(lambda P, p=p, n=n: button(P, p + n * .004, n, .0085, .0040), metal) for p, n in bt]
    np_, nn = front(solid, -.108, 1.048)
    NB = basis(nn)
    plate = lambda P: box(P, np_ + nn * .006, (.036, .0040, .011), .002, NB)
    pins.append((plate, lambda c: (lambda q: dict(col=mix(hexc("#D9D6CE"), NAVY, (np.abs(q[:, 2]) < .0045) * (np.abs(q[:, 0]) < .028) * step(.35, .5, vnoise(q, (330, 1, 1), 4))), rough=.3))((c.P - np_) @ NB)))
    p0, n0 = front(solid, .098, 1.000)
    for i, k in enumerate(("#22307A", "#B8282E", "#2A2A2E")):                                             # pens in the pocket
        pins.append((lambda P, x=.082 + i * .016, i=i: cone(P, front(solid, .082 + i * .016, 1.005)[0] + A(0, -.008, 0), front(solid, .082 + i * .016, 1.045)[0] + A(0, -.012, .004 * (i % 2)), .0056, .0056), flat(hexc(k), .3)))
    many(ch, "pins", [(lambda P, g=g: g(P), p) for g, p in pins], ((-.16, -.20, .96), (.16, -.0, 1.07)), 900, vox=.0024, cast=False, hide=False, uv=1.4)
    trs = trousers(b, .016, .150, .745, .004)
    ch.add(Part("trousers", trs, ((-.31, -.24, .12), (.31, .34, .76)),
                lambda c: dict(col=mix(cloth(c, NAVY, NAVY_LT, NAVY_DK, 4), leather(c, hexc("#2A1C14"), hexc("#7A5A40")), step(.700, .704, c.P[:, 2])), rough=.82), 1300, lambda P: .0004 * cloth_weave(P, 1300), None, .0062, smooth=4, uv=.7))
    bc, bn = front(trs, 0, .722)
    many(ch, "buckle", [(lambda P: np.maximum(box(P, bc + bn * .004, (.032, .006, .023), .004, basis(bn)), -box(P, bc + bn * .004, (.021, .02, .013), .002, basis(bn))), metal)], ((-.05, -.26, .68), (.05, -.08, .76)), 200, "rigid", .0034, cast=False, hide=False)
    shoes(ch, shoe_paint(hexc("#17151A"), hexc("#6A6670"), clean=.85))
    many(ch, "clipboard", [(board, board_paint), (pages, page_paint), (clip, lambda c: metal(c, **STEEL))], (BC - A(.145, .115, .04), BC + A(.145, .115, .02)), 700, "LeftHand", .0026, cast=False, hide=False, uv=1.6)
    ch.add(Part("pencil", pencil, (np.minimum(PA, PZ_) - .012, np.maximum(PA, PZ_) + .012), pencil_paint, 260, None, "RightHand", .0022, uv=1.4, shade=.5, cast=False, hide=False))

    def arm_hair(c, r):
        P, x = c.P, np.abs(c.P[:, 0])
        hr = step(.80, .95, ridged(P + .02 * (vnoise(P, 25, 5)[:, None] - .5), (60, 330, 330), 18)) * step(.66, .60, x)
        r["col"] = mix(r["col"], hexc("#8A7A68"), hr * .40)
        w = step(.0125, .0110, np.abs(P[:, 0] - .585))                                                   # wrist watch
        cc = np.hypot(P[:, 0] - .585, P[:, 1] - .088)
        up = P[:, 2] > 1.05
        r["col"] = mix(r["col"], leather(c, hexc("#4A2E1C")), w)
        r["col"] = mix(r["col"], GOLD, step(.0225, .0212, cc) * up)
        r["col"] = mix(r["col"], hexc("#F6F1E2"), step(.0180, .0168, cc) * up)
        r["col"] = mix(r["col"], INKY, np.maximum(step(.0016, .0009, polyline(np.stack([P[:, 0] - .585, P[:, 1] - .088], 1), [(.002, -.011), (0, 0), (.008, .004)])[0]), 0) * up)
        return r
    INKY = hexc("#1A1820")
    hands(ch, SK, extra=arm_hair, root=.34, red=.34, puff=.0028, tris=4300)
    ch.arms["sdf"] = lambda P: b.arms(P, BARE)

    def pose(arm, t):
        br = loop(t, 3)
        tick = bump(t, .02, .48, .05)
        neck = bump(t, .56, .82, .07)                                                                  # scratches his neck
        over = bump(t, .42, .58, .05) + bump(t, .84, 1.0, .06)                                          # looks at the customer over the glasses
        line_ = min(max(t / .45, 0), 1) * 3
        k = min(int(line_), 2)
        u = line_ - k
        go = bump(u, .30, .72, .12) if t < .45 else 0
        down = (k + (u * u * (3 - 2 * u) if u > .7 else 0)) * .017 if t < .45 else .034 * bump(t, .3, .62, .15)
        stand(arm, (.008 * loop(t), .004, -.004), spine=(1 + .6 * br, 1.5 * loop(t), 0), chest=(2 + br, -2 * neck, 1.5 * neck),
              head=(11 - 10 * over + 2 * go * math.sin(TAU * 2 * u) - 6 * neck, 5 - 5 * over - 9 * neck, 2 * loop(t) + 9 * neck))
        c = (.085, -.292 + .006 * neck, 1.066 + .004 * br - .010 * neck)
        P_, N_ = Vector((-.42, -.86, .22)), Vector((-.05, .28, .95))
        grasp(arm, "Left", c, tuple(BC), point=P_, palm=N_, elbow=(.9, .1, -.9), curl=(8, 16, 14), thumb=(30, 16))
        # the board in this frame
        L_ = lambda p: tuple(carried(arm, "LeftHand", tuple(BC + A(*p))))
        tip_ = Vector(L_((.030 - down, .062, -.0105)))
        up_ = (Vector(L_((0, 0, -.05))) - Vector(L_((0, 0, 0)))).normalized()
        sw = math.sin(TAU * 3 * u) * go
        w1 = tip_ + up_ * (.030 * (1 - go)) + Vector((.007 * sw, .003 * sw, 0))
        if neck > 0:
            jig = math.sin(TAU * 26 * t) * .010 * neck
            nk = carried(arm, "Neck", (-.150, -.005, 1.235))
            w1 = w1.lerp(Vector((nk.x - .035, nk.y - .035, nk.z + .075 + jig)), neck)
        pt = lerp3((.42, -.72, -.45), (.38, .42, .82), neck)
        pm = lerp3((.50, .30, -.72), (.80, .30, -.38), neck)
        rest = lerp3(tuple(PA), (-.840, .045, .985), neck)
        grasp(arm, "Right", tuple(w1), rest, point=pt, palm=pm, elbow=lerp3((-.95, .1, -.7), (-1, -.15, -.55), neck), Index=(34, 40, 26), Middle=(40, 48, 34), Ring=(48, 56, 40), Pinky=(52, 58, 42), thumb=(26, 26))
    return ch, pose, 9.0


T.WHO.update(casino=casino, club=club, guardship=guardship)

TIMES = dict(Trader_Club=(.05, .3, .5, .75), Trader_GuardShip=(.05, .27, .52, .69), Trader_Casino=(.05, .3, .55, .8))
_sheet = T.sheet_picture
T.sheet_picture = lambda name, *a, **k: _sheet(name, *a, times=TIMES[name], **k)

if __name__ == "__main__":
    T.main()

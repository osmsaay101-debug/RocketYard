"""
G-355: the croupiers of the casino ship, made anew for the shared body (the old ones were the G-50 woman pressed onto it). White shirt with sleeve garters, burgundy waistcoat with gold piping,
black bow tie, pressed black trousers, patent shoes. Faces: the presets Trader_Casino, _2 and _3 in Tools/UE5/avatar_g161.json. Kit and rules: avatar_kit_g161.py.
  blender -b --factory-startup -P Tools/Blender/avatar_dealer_g355.py -- <names, all or sheet> [clay] [paint] [tex=512]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avatar_staff_g161 import *  # noqa: E402,F403
from avatar_staff_g161 import SHOE, T, base, calmer, sane  # noqa: E402
from avatar_kit_g161 import Avatar, Part, picture, run  # noqa: E402

WHITE, WHITE_LT, WHITE_DK = hexc("#9F9A8E"), hexc("#B8B3A7"), hexc("#66625C")                             # darker than they look: the lamps over the tables are strong
WINE, WINE_LT, WINE_DK = hexc("#4E0E1B"), hexc("#7A2632"), hexc("#26050C")
BLACK, BLACK_LT, BLACK_DK = hexc("#131217"), hexc("#2B2A32"), hexc("#070709")
PIPE = (hexc("#9A691C"), hexc("#CFA550"), hexc("#53360C"))
GARTER, CUFF, CUFF_H = .345, .637, .0165                                                            # |x| of the band round the upper arm, the cuff's middle and half its width


def top_dealer():
    av = Avatar("Top_Dealer", 2048)
    av.title, av.npc = "Krupiye Yeleği", True
    calmer(av)
    sane(av)
    calm = lambda P: smin(smin(base.torso(P), base.long_sleeve(P, .0150, 9.), .040), base.legs(P), .035)

    # ---- shirt
    def folds(P):
        x = X(P)
        a = arm_a(P)
        up = step(.98, 1.0, P[:, 2]) * step(.25, .29, x) * step(.47, .42, x)                         # the sleeve hangs over the band and is gathered by it
        g = (.5 + .5 * np.sin(a * 9 + 4 * vnoise(P, 12, 4))) ** 1.4
        f = up * (.0120 * bell(x, GARTER + .034, .018) + .0050 * bell(x, GARTER - .032, .016) - .0075 * bell(x, GARTER, .010) + .0060 * g * (bell(x, GARTER + .024, .016) + bell(x, GARTER - .024, .014)))
        wr = step(.90, .95, P[:, 2]) * bell(x, CUFF - .040, .020)                                     # and over the cuff
        return shirt_folds(P, 160, .6) + sleeve_folds(P, 1.05, 61, CUFF - .015) + f + wr * (.0060 + .0045 * g)
    cuff = lambda P: np.maximum(smax(base.arm(P) - F(.0120), np.abs(X(P) - CUFF) - CUFF_H, .004), -(base.arm(P) - F(.0045)))
    shirt = tucked(calm, folds, cuff, CUFF - .006)
    SEAM = shirt_seams(.019, .085, 1.030)

    def shirt_p(c):
        P, x = c.P, X(c.P)
        col = SEAM.paint(cloth(c, WHITE, WHITE_LT, WHITE_DK, 1, .8), c, WHITE_DK, WHITE_LT)
        tuck = np.abs(((x - .026) / .0115) % 1 - .5) * .0115                                          # pin tucks beside the button strip
        col = mix(col, WHITE_DK, step(.0018, .0006, tuck) * (P[:, 1] < .0) * (x > .026) * (x < .085) * (P[:, 2] > .8) * .45)
        w = (cuff(P) < .003) * (P[:, 2] > .90)
        e = np.abs(x - CUFF) - CUFF_H
        col = mix(col, WHITE_DK, w * stitches(e + .0050, arm_a(P) * F(.052), .0075, .0010) * .7)
        col = mix(col, WHITE_DK, bell(x, CUFF - CUFF_H, .0022) * (P[:, 2] > .90) * .55)
        return dict(col=grime(col, c, np.full(len(P), .02, F), hexc("#8A8274")), rough=.80)
    av.add(Part("shirt", shirt, ((-.68, -.25, .65), (.68, .34, 1.20)), shirt_p, 3300, lambda P: twill(P, .7) + SEAM.detail(P), None, .0048, smooth=4, uv=1.05))
    colr, dc = shirt_collar(calm, [(.010, 1.128), (.024, 1.168), (.064, 1.198), (.120, 1.198), (.146, 1.134), (.104, 1.066), (.050, 1.086)], lift=.0195, half=.0058)
    av.add(Part("collar", colr, ((-.20, -.16, 1.00), (.20, .30, 1.24)), pad_paint((WHITE_LT * .97, WHITE_LT, WHITE_DK, WHITE_DK), dc), 800, lambda P: twill(P, .5), None, .0038, uv=1.1))

    # ---- waistcoat
    V0 = .872                                                                                        # lowest point of the opening
    vw = lambda z: np.interp(z, [V0, .94, 1.02, 1.09, 1.20], [.0, .040, .074, .092, .104]).astype(F)

    def hem(P):
        x = X(P)
        fr = np.interp(x, [0, .006, .050, .110, .190, .300], [.640, .634, .592, .622, .648, .652]).astype(F)
        return mix1(fr, .650 + .010 * np.cos(P[:, 0] * 9), step(.02, .10, P[:, 1]))
    mix1 = lambda a, b, w: a + (b - a) * w

    def reg(P):
        """< 0 where the waistcoat is."""
        x, z = X(P), P[:, 2]
        arm_ = smax(.176 - .012 * bell(z, .985, .045) - x, .908 - z, .070)                           # inside the armhole
        d = np.maximum(-arm_, hem(P) - z)
        v = np.where(P[:, 1] < .05, (x - vw(z)) * F(.92), 9.)
        d = np.maximum(d, np.where(z > V0 - .02, np.where(P[:, 1] < .05, -v, -9.), -9.))
        return np.maximum(d, -nk(P, .107, .138)).astype(F)

    def drape(P):
        """The waistcoat's outside: smooth over the shirt, a few pulls at the buttons."""
        a = np.abs(((P[:, 2] - .665) / .056) % 1 - .5) * 2
        pull = .0032 * a * bell(X(P), .055, .040) * (P[:, 1] < .02) * step(.63, .67, P[:, 2]) * step(V0 + .02, V0 - .02, P[:, 2])
        return calm(P) - F(.0065) - pull + .0050 * (rumple(P, (6, 6, 14), 41) - .5) * bell(P[:, 2], .755, .06)
    vest = lambda P: smax(np.maximum(drape(P) - F(.0085), -(drape(P) + F(.0060))), reg(P), .006)
    over = lambda P: P[:, 0] + F(.017)                                                               # the left front lies on top; its edge
    pock = T.poly_xz([(.092, .716), (.168, .728), (.168, .748), (.092, .736)], .05)

    def vest_p(c):
        P, z = c.P, c.P[:, 2]
        back = step(.10, .13, P[:, 1])
        u = np.where(P[:, 1] < .11, P[:, 0], np.arctan2(P[:, 0], P[:, 1] - .05) * F(.2))
        dia = np.abs((u / .026 + z / .040) % 1 - .5) + np.abs((u / .026 - z / .040) % 1 - .5)          # woven diamonds, tone on tone
        col = cloth(c, WINE, WINE_LT, WINE_DK, 3, .9)
        col = mix(col, WINE_LT, step(.17, .10, np.abs(dia - .5)) * .20 * (1 - back) + step(.93, .99, dia) * .35 * (1 - back))
        col = mix(col, BLACK * 1.15, back * .92)                                                       # black satin behind
        fr = (P[:, 1] < 0) * (z < V0 + .004)
        col = mix(col, WINE_DK * .7, bell(over(P), -.0015, .0022) * fr * .9)
        col = mix(col, WINE_LT, stitches(over(P) - .007, z, .0070, .0009) * fr * .6)
        col = mix(col, WINE_DK, bell(np.abs(X(P) - .128 - .10 * (z - .80)), 0, .0018) * (P[:, 1] < 0) * (z < .93) * (z > .75) * .8)      # darts
        side = np.where((z < .92) & (X(P) > .16), P[:, 1] - .100, 9)
        col = mix(col, WINE_DK * .6, bell(side, 0, .0025) * .8)
        return dict(col=grime(col, c, np.full(len(P), .02, F), hexc("#58504A")), rough=.62 - .22 * back)

    def vest_d(P):
        fr = (P[:, 1] < 0) * (P[:, 2] < V0 + .004)
        return twill(P, .6) + fr * .0030 * step(-.0016, .0022, over(P)) * step(.25, .02, over(P))
    av.add(Part("vest", vest, ((-.33, -.26, .57), (.33, .34, 1.20)), vest_p, 2700, vest_d, None, .0044, smooth=3, uv=1.1))
    rib = lambda c: dict(col=mix(mix(PIPE[0], PIPE[2], step(.35, .5, np.abs(((c.P[:, 0] + c.P[:, 1] + c.P[:, 2]) / .0075) % 1 - .5) * 1.0) * .55), PIPE[1], np.clip(c.edge, 0, 1) * .5), rough=.42, metal=.35)
    pipe = lambda P: np.maximum(np.sqrt(np.square(reg(P) + F(.0010)) + np.square(drape(P) - F(.0072))) - F(.0046), nk(P, .107, .138) * -1 - .02)
    av.add(Part("piping", pipe, ((-.33, -.27, .57), (.33, .35, 1.20)), rib, 900, None, None, .0032, cast=False, uv=1.0))
    pw = lambda P: np.where(P[:, 1] < .05, pock(P), 9).astype(F)
    welt = sheet(drape, pw, .0105, .0052, .0025)
    T.many(av, "welts", [(welt, pad_paint((WINE * 1.12, WINE_LT, WINE_DK, WINE_LT), pw, .0045, .6))],
           ((-.21, -.26, .69), (.21, .06, .78)), 200, None, .0032, cast=False, uv=1.2)

    # ---- bow tie
    bp, bn = on(calm, 0, 1.108)
    BB = T.basis(bn)
    bq = lambda P: (P - bp - bn * F(.016)) @ BB

    def lobes(P):
        q = bq(P)
        x, z = np.abs(q[:, 0]), q[:, 2]
        h = np.interp(x, [.0, .012, .046, .074, .080], [.0085, .0110, .0265, .0315, .0290]).astype(F)
        pleat = .0030 * np.cos(z / np.maximum(h, .004) * 5.2) * step(.070, .012, x)
        th = np.interp(x, [0, .012, .045, .080], [.0075, .0090, .0125, .0070]).astype(F)
        return smax(np.sqrt(np.square(np.maximum(np.abs(q[:, 1] + .10 * x) - th - pleat + .004, 0)) + np.square(np.maximum(np.abs(z) - h + .004, 0))) - .004, x - .078 - .006 * np.cos(z * 60), .005) * F(.85)
    knot = lambda P: (lambda q: smax(ell(q, (0, .003, 0), (.0170, .0165, .0195)), np.abs(q[:, 2]) - .0150, .004))(bq(P))

    def satin(c):
        q = bq(c.P)
        col = mix(BLACK * .9, BLACK_LT * 1.2, np.clip(c.edge, 0, 1) * .55 + .16 * step(.4, .8, vnoise(c.P, (30, 30, 160), 5)))
        return dict(col=mix(col, BLACK_DK, step(.022, .013, np.abs(q[:, 0])) * step(.010, .016, np.abs(q[:, 0])) * .7), rough=.34)
    T.many(av, "bow", [(lobes, satin), (knot, satin)], (tuple(bp - A(.10, .07, .05)), tuple(bp + A(.10, .05, .05))), 620, None, .0024, cast=False, uv=1.3)

    # ---- garters, buttons, links, the spade pin
    gd = lambda P: np.where(P[:, 2] > .90, np.abs(X(P) - GARTER) - .0115, 9).astype(F)
    garter = lambda P: smax(np.abs(calm(P) - folds(P) * F(.35) - F(.0010)) - F(.0060), gd(P), .003)
    T.many(av, "garters", [(garter, lambda c: dict(col=mix(cloth(c, WINE, WINE_LT, WINE_DK, 8, .8), PIPE[0], step(.0040, .0028, np.abs(np.abs(X(c.P) - GARTER) - .0072)) * .95), rough=.5))], ((-.38, -.02, .92), (.38, .23, 1.17)), 420, None, .0036, cast=False, uv=1.2)
    bt = [on(drape, .0, z) for z in (.665, .721, .777, .833)]
    small = [(lambda P: np.minimum.reduce([T.crest_button(P, p + n * F(.0100), n, .0108) for p, n in bt]), metal)]
    pts = [p for p, n in bt]
    pn = on(drape, .128, .930)
    PB = T.basis(pn[1])

    def spade(P):
        q = (P - pn[0] - pn[1] * F(.0095)) @ PB
        x, z = np.abs(q[:, 0]), q[:, 2]
        s = np.minimum(np.minimum(np.hypot(x - .0070, z + .0035) - .0078, polygon(np.stack([x, z], 1), [(-.001, .0185), (.0050, .0105), (.0140, -.0005), (.0085, -.0040), (-.001, -.004)])), polygon(np.stack([x, z], 1), [(-.001, .0), (.0018, .0), (.0060, -.0165), (-.001, -.0165)]))
        return smax(s, np.abs(q[:, 1]) - .0040, .002)
    small.append((spade, metal))
    pts += [pn[0] - .015, pn[0] + .015]
    pins(av, "gold", small, 520, .0024, pts=pts, uv=1.4)
    lk = [T.ray(cuff, *((lambda c_, d_: (c_, d_))(A(s * CUFF, float(T.arm_c(AX_, np.array([CUFF]))[0][0]), 1.050), A(0, -.86, -.50))), .02) for s in (1, -1)]
    T.many(av, "links", [(lambda P: np.minimum(*[T.crest_button(P, p, (0, -.86, -.5), .0082) for p in lk]), metal)], ((-.66, -.02, .95), (.66, .17, 1.12)), 130, None, .0030, cast=False, hide=False, uv=1.2)
    return av


from avatar_staff_g161 import AX as AX_  # noqa: E402  (the arm's axis)


def pants_dealer():
    """Pressed black trousers with a satin stripe down the side. No belt: the waistcoat covers the waist."""
    av = Avatar("Pants_Dealer", 1024)
    av.title, av.npc = "Krupiye Pantolonu", True
    calmer(av)
    sdf, low, ang = trousers((.112, .074), folds=.60, crease=.0070, seed=9)
    S = trouser_seams(low, ang)
    stripe = lambda c, d, r: dict(r, col=mix(r["col"], WINE * 1.05, step(.0120, .0105, d)), rough=np.where(d < .0112, .40, r["rough"]).astype(F))
    trousers_part(av, sdf, trouser_paint((BLACK, BLACK_LT, BLACK_DK, hexc("#5A5866")), S, low, ang, stripe, 6, dust=hexc("#5A5048"), crease=True, knees=.10), S, low, ang, 2800)
    return av


def shoes_dealer():
    """Black patent shoes."""
    av = Avatar("Shoes_Dealer", 1024)
    av.title, av.npc = "Rugan Ayakkabı", True
    T.fine_shoes(av, hexc("#17151A"), hexc("#6A6670"), lace=hexc("#2A262C"), wear=.12, brogue=False, tris=2300, **dict({k: v for k, v in SHOE.items() if k != "toe"}, top=.158))
    return av


ITEMS = {"Top_Dealer": top_dealer, "Pants_Dealer": pants_dealer, "Shoes_Dealer": shoes_dealer}

if __name__ == "__main__":
    if "sheet" in T.ARGS:
        W = dict(Hair=("Hair_Slick", ("#241A16",)), Brows=("Brows_Straight", ("#241A16", "#241A16")), Moustache=("Moustache_Pencil", ("#241A16",)))
        picture(["Top_Dealer", "Pants_Dealer", "Shoes_Dealer"], next((a[4:] for a in T.ARGS if a.startswith("out=")), "dealer.png"), views=("front", "back", "chest", "side"), looks=({}, dict(clip=("Idle", .1))), clay="clay" in T.ARGS, wear=W, samples=16)
    else:
        run(ITEMS)

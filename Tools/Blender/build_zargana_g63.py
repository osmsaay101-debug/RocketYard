"""G-63: Zargana, a new version of the old prisoner (SK_Prisoner_V3_Clean): his own shape and clothes, with the detail and materials of Koca's line ("X").
  blender -b --factory-startup -P Tools/Blender/build_zargana_g63.py -- [game] [fp] [tex=4096] [clay] [paint] [only=cap,head]
game: SourceArt/Art/Characters/G50/SK_Zargana.fbx, Textures/T_Zargana_*.png and Saved/G63/look.json (his row for Tools/UE5/looks_g50.json); without it everything goes to Saved/G63.
fp: SK_Zargana_FPArms, both arms with their sleeves alone, for the owner's camera. Pictures: view_zargana_g63.py. Check against the old model: compare_zargana_g63.py.
Every shape table below was measured on the old mesh (metres, sculpt space, front = -y). Keep the proportions: the first concept was rejected for changing them.
"""
import json
import os
import sys

HERE_ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE_)
SAVE = os.path.join(os.path.dirname(os.path.dirname(HERE_)), "Saved", "G63")
os.makedirs(SAVE, exist_ok=True)
os.environ["G50_PREVIEW"] = SAVE
import character_kit_g50 as K  # noqa: E402
from build_prisoners_g54 import *  # noqa: E402,F403
import build_traders_g50 as T  # noqa: E402

GAME, FP = "game" in T.ARGS, "fp" in T.ARGS
if not GAME:
    K.OUT = K.TEX = SAVE                                                                           # never over the game's files by accident
if FP:
    ARM_OPT.update(tris=6600, vox=.0019, root=.285)
CREAM, COAL = hexc("#DDD5C4"), hexc("#2A292D")
BRONZE = (hexc("#8A6A3E"), hexc("#3E2C16"), hexc("#D9B878"))

# height, half width, front y, back y
TORSO = [(.50, .200, -.020, .160), (.54, .226, -.055, .187), (.58, .235, -.093, .235), (.62, .246, -.120, .254), (.66, .257, -.147, .270), (.70, .264, -.152, .276), (.74, .271, -.151, .285), (.78, .276, -.151, .293),
         (.82, .268, -.143, .289), (.86, .258, -.133, .282), (.90, .251, -.126, .279), (.94, .243, -.118, .275), (.98, .231, -.100, .270), (1.02, .216, -.080, .262), (1.06, .197, -.060, .252), (1.10, .172, -.036, .236),
         (1.14, .140, -.010, .214), (1.18, .108, .010, .190), (1.22, .085, .020, .165)]
HEAD = [(1.17, .060, -.040, .120), (1.20, .112, -.112, .140), (1.23, .152, -.147, .158), (1.26, .182, -.163, .182), (1.30, .208, -.176, .212), (1.34, .224, -.183, .238), (1.38, .233, -.188, .258), (1.42, .237, -.191, .269),
        (1.46, .2375, -.192, .272), (1.50, .235, -.189, .270), (1.54, .226, -.181, .263), (1.58, .211, -.168, .248), (1.62, .190, -.148, .226), (1.66, .160, -.118, .192), (1.70, .115, -.070, .145), (1.73, .06, -.01, .09)]


def oval(rows):
    """loft() through a measured table, smoothed between the rows."""
    c = curve(rows, 6)
    z, rx, a, b = c.T
    return lambda P: loft(P, z, rx, (b - a) / 2, (a + b) / 2)


def zargana():
    ch = LongArms("Zargana_FPArms" if FP else "Zargana")
    J = ch.J
    SK = hexc("#D2A17F")
    HC, HC_LT = hexc("#40291E"), hexc("#80604A")
    b = body(ch)
    X = lambda P: np.abs(P[:, 0])
    tl, hl = oval(TORSO), oval(HEAD)
    b.torso = lambda P: smax(smax(tl(P), .515 - P[:, 2], .05), P[:, 2] - 1.20, .03)
    b.neck = lambda P: cone(P, (0, .098, 1.08), (0, .062, 1.32), .078, .076)
    b.legs = lambda P: chain(mx(P), [(.137, .070, .56), (.142, .064, .42), (.144, .076, .30), (.147, .092, .20), (.150, .102, .14)], (.089, .068, .061, .063, .062), .05)
    skin_ = lambda P: smin(smax(b.torso(P) + F(.017), P[:, 2] - 1.105, .05), b.neck(P), .045)

    # ---- arms: soft forearm, a real elbow and wrist, Koca's hands
    def axes(P):
        x, y, z, e = X(P), np.zeros(len(P), F), np.zeros(len(P), F), np.zeros(len(P), F)
        for s, n in ((1, "Left"), (-1, "Right")):
            m = P[:, 0] * s > 0
            j = [J[n + k] for k in ("Arm", "ForeArm", "Hand")]
            xs = [q[0] * s for q in j]
            y[m], z[m], e[m] = np.interp(x[m], xs, [q[1] for q in j]), np.interp(x[m], xs, [q[2] for q in j]), xs[1]
        return np.stack([x - e, y - P[:, 1], P[:, 2] - z], 1).astype(F)

    def arm(P):
        q = axes(P)
        d = b.arms(P, (.056, .053, .050, .047, .052, .0500, .0500))
        d = smin(d, ell(q, (.085, .010, .010), (.080, .043, .042)), .025)
        d = smin(d, ell(q, (.002, -.036, -.006), (.026, .024, .024)), .018)
        return d + .0035 * bell(q[:, 0], .006, .014) * step(.010, .044, q[:, 1])

    # ---- the suit: sleeves down to the elbow with a thick roll, as on the old model
    SLV = np.array([(.14, .108, 1.028, .098), (.24, .106, 1.040, .0815), (.33, .103, 1.044, .0730), (.42, .098, 1.050, .0735), (.52, .094, 1.052, .0735)], F)

    def sleeve(P):
        d = np.full(len(P), 9, F)
        m = X(P) > .05
        d[m] = chain(mx(P[m]), SLV[:, :3], SLV[:, 3])
        return d

    def s_ax(P):
        x = X(P)
        y, z = P[:, 1] - np.interp(x, SLV[:, 0], SLV[:, 1]).astype(F), P[:, 2] - np.interp(x, SLV[:, 0], SLV[:, 2]).astype(F)
        return np.hypot(y, z), np.arctan2(y, z), y, z

    def solid0(P):
        d = smin(sleeve(P), np.where(X(P) > .10, arm(P) - F(.0125), 9).astype(F), .012)                  # the cloth always clears the arm
        return smin(smin(b.torso(P), d, .040), b.legs(P), .035)

    def solid(P):
        z, x = P[:, 2], X(P)
        d = solid0(P)
        d = d - crumple(P, .0085, bell(z, .765, .055) * step(.03, .10, x) * (x < .32), (6, 6, 20), 3, rotm(0, 14, 0))                    # bunched over the belt
        d = d - crumple(P, .0055, step(.12, .20, x) * step(.88, .96, z) * step(.27, .21, x), (7, 7, 15), 9, rotm(0, 38, 0))
        return d - crumple(P, .0060, step(.24, .29, x) * step(.43, .38, x) * (z > .85), (18, 8, 8), 15)
    RX_ = lambda P: np.where(P[:, 0] > 0, .462, .456).astype(F)

    def roll(P):
        r, a, y, z = s_ax(P)
        x = X(P) - RX_(P) + .04 * z
        w = .0045 * (vnoise(P, 24, 5) - .5)
        o = smax(np.abs(r - .0765 - w) - .0100, np.abs(x) - .0335, .015)
        return smin(o, smax(np.abs(r - .0745 - w) - .0080, np.abs(x + .034) - .014, .010), .003)                                         # the turn under the roll

    edge = lambda z: np.interp(z, [.60, .925, .98, 1.04, 1.10, 1.20], [0, 0, .020, .044, .064, .092]).astype(F)
    sq = lambda w, h: [(-w, -h), (w * .97, -h * 1.03), (w * 1.02, h), (-w * .98, h * .97)]
    PT = Patches([((-.147, .362), sq(.043, .050), hexc("#C4642A"), -1, hexc("#E6B06C")), ((9., 9.), sq(.01, .01), hexc("#C4642A"), -1, hexc("#E6B06C")), ((.157, .362), sq(.043, .050), hexc("#C4642A"), -1, hexc("#E6B06C"))])

    def suit(P):
        x, z = X(P), P[:, 2]
        d = smax(solid(P), -np.maximum(x - edge(z), P[:, 1] - .03), .007)
        d = smax(d, -cone(P, (0, .090, 1.14), (0, .03, 1.44), .098, .170), .008)
        d = smax(smax(d, x - RX_(P), .006), .668 - z, .008)
        d = np.maximum(d, -(np.minimum(np.minimum(skin_(P), b.legs(P) + F(.010)), arm(P)) - F(.0045)))
        return smin(d, roll(P), .004)
    ZC = lambda P: np.where(P[:, 0] > 0, .200, .196).astype(F)

    def hem(P, d):
        q = mx(P) - np.stack([np.full(len(P), .147, F), np.full(len(P), .097, F), ZC(P)], 1)
        r, w = np.hypot(q[:, 0], q[:, 1]), .0045 * (vnoise(P, 24, 3) - .5)
        o = smax(np.abs(r - .0775 - w) - .0100, np.abs(q[:, 2]) - .031, .014)
        o = smin(o, smax(np.abs(r - .0745 - w) - .0080, np.abs(q[:, 2] - .032) - .014, .010), .003)
        return smin(d - PT.lift(P), o, .004)

    def pants(P):
        z = P[:, 2]
        d = smin(b.torso(P), b.legs(P), .035)
        d = d - crumple(P, .0062, bell(z, .40, .050), (6, 6, 19), 7) - crumple(P, .0050, bell(z, .275, .022), (6, 6, 22), 2)
        d = d - crumple(P, .0050, bell(z, .575, .05) * step(.26, .06, X(P)), (9, 9, 16), 11, rotm(0, 35, 0))
        return hem(P, smax(smax(d, .185 - z, .006), z - .70, .006))
    BZ = lambda P: np.full(len(P), .676, F)
    under = lambda P: smin(b.torso(P), b.legs(P), .035)
    belt = sheet(under, lambda P: np.abs(P[:, 2] - BZ(P)) - .031, .0060, .0070, .006)
    BK, BN = front(under, 0, .676)
    BB = basis(BN)
    bq = lambda P: (P - BK - BN * F(.014)) @ BB

    def buckle(P):
        q = bq(P)
        d = np.maximum(box(q, (0, 0, 0), (.048, .0080, .042), .008), -box(q, (0, 0, 0), (.032, .05, .027), .005))
        return np.minimum(d, cone(q, (-.036, .008, 0), (.034, .011, 0), .0062, .0050))
    keep = lambda P: sheet(under, lambda Q: np.maximum(np.minimum(np.abs(Q[:, 0] - .112), np.abs(Q[:, 0] + .118)) - .0095, np.maximum(np.abs(Q[:, 2] - .676) - .035, Q[:, 1])), .0150, .0035, .003)(P)
    tongue = lambda P: sheet(under, lambda Q: np.maximum(np.maximum(np.abs(Q[:, 2] - .676) - .0245, Q[:, 0] - .172 + .5 * np.abs(Q[:, 2] - .676)), np.maximum(.03 - Q[:, 0], Q[:, 1])), .0125, .0040, .003)(P)

    SEAM = Seams(line_x(0, lambda P: (P[:, 1] > .1) & (P[:, 2] < 1.14)),
                 lambda P: (np.where((X(P) > .16) & (X(P) < .32) & (P[:, 2] > .69) & (P[:, 2] < .95), P[:, 1] - .070, 9).astype(F), P[:, 2]),
                 path_xz([(.172, .845), (.222, .752)], -1, True), side_seam(.24, .64), lambda P: (np.where((P[:, 1] < .02) & (P[:, 2] > .70), X(P) - edge(P[:, 2]) - .020, 9).astype(F), P[:, 2]),
                 lambda P: (np.where((P[:, 2] > .93) & (X(P) > .16), X(P) - .232 - .16 * (P[:, 2] - 1.04), 9).astype(F), P[:, 1] + P[:, 2]),
                 lambda P: (np.where((P[:, 2] < .64) & (X(P) < .05) & (np.abs(P[:, 1] - .07) > .06), P[:, 0], 9).astype(F), P[:, 2]))

    def suit_paint(c):
        P = c.P
        col = SEAM.paint(orange(c, 5, .07), c)
        r, a, y, z = s_ax(P)
        x = X(P)
        on = (roll(P) < .004) * (P[:, 2] > .93)
        col = mix(col, mix(FADE, OR_LT, fbm(P, 40, 2, 3)), on * .30)
        col = mix(col, THREAD, stitches(np.abs(x - RX_(P)) - .021, a * .08, .0092, .0011) * on * .8)
        sw = bell(np.hypot(P[:, 0], P[:, 2] - .98), 0, .09) * (P[:, 1] > .1) * .22 + bell(np.hypot(x - .23, P[:, 2] - .95), 0, .05) * .32
        return dict(col=mix(col, OR_DK * .9, np.clip(sw, 0, 1)), rough=.87)
    suit_det = lambda P: twill(P) + SEAM.detail(P)

    def pants_paint(c):
        z = c.P[:, 2]
        col = SEAM.paint(orange(c, 2, .10), c)
        h = z - ZC(c.P)
        on = step(.036, .032, np.abs(h))
        col = mix(col, mix(FADE, OR_LT, fbm(c.P, 40, 2, 5)), on * .28)
        col = mix(col, THREAD, stitches(h - .019, np.arctan2(c.P[:, 1] - .097, X(c.P) - .147) * .085, .0092, .0011) * .8)
        col = mix(col, FADE, bell(z, .36, .06) * step(-.0, -.03, c.P[:, 1]) * .22)
        return dict(col=PT.paint(col, c), rough=.9)
    pants_det = lambda P: twill(P) + SEAM.detail(P) + PT.detail(P)

    # ---- striped shirt
    neck_z = lambda P: 1.112 - .020 * bell(P[:, 0], 0, .08) - P[:, 2]

    def vest(P):
        d = skin_(P) - F(.0065) * step(-.003, .004, neck_z(P)) - .003 * bell(neck_z(P), .010, .008)
        d = d - crumple(P, .0040, bell(P[:, 2], 1.0, .07), (8, 8, 20), 21) * step(.0, .02, neck_z(P))
        return np.maximum(np.maximum(d, X(P) - .15), np.maximum(P[:, 1] - .16, np.maximum(.86 - P[:, 2], P[:, 2] - 1.15)))

    def vest_paint(c):
        P = c.P
        on = step(-.002, .002, neck_z(P))
        s = step(-.12, .12, np.sin((P[:, 2] - 1.047 + .003 * vnoise(P, 18, 2)) * TAU / .064))
        w = mix(cloth(c, CREAM, hexc("#F1E8D2"), hexc("#96886A"), 4), cloth(c, COAL * 1.25, hexc("#5A5658"), hexc("#151314"), 6), s)
        w = mix(w, hexc("#8E8167"), stitches(neck_z(P) - .017, P[:, 0], .008, .0012) * .7)
        w = grime(w, c, np.full(len(P), .12, F), hexc("#7A6A4A"))
        sk = T.skin(c, SK, 3)
        c.skin = c.skin * (1 - on)
        return dict(col=mix(sk, w, on), rough=mix(F(.52), F(.9), on))

    # ================================================================ head: the old egg, ball nose, half shut eyes under straight brows
    base = lambda P: smax(smax(hl(P), P[:, 2] - 1.715, .02), 1.183 - P[:, 2], .035)
    E, ER = (.104, -.1385, 1.440), .0600
    NC, NR = (-.004, -.227, 1.393), (.0695, .0690, .0605)
    MW, MZ = .083, lambda x: 1.2945 - 2.55 * (x + .005) ** 2
    mx_ = np.linspace(-MW - .005, MW - .005, 13)
    ML_ = on_front(base, [(float(x), float(MZ(x))) for x in mx_])
    ES, ER_ = (.2600, .0900, 1.4020), rotm(0, 0, -35) @ rotm(8, 0, 0)

    def ear(q):
        p = (q - A(*ES)) @ ER_
        d = ell(p, (0, 0, .004), (.0165, .0470, .0640))
        d = smin(d, ell(p, (.001, -.014, -.046), (.0150, .0230, .0220)), .014)                      # lobe
        rim = torus(p, (.007, .002, .004), .0445, .0095, rotm(0, 90, 0), (1.32, .98))
        d = smax(smin(d, rim, .010), -ell(p, (.022, -.004, .002), (.0190, .0265, .0400)), .010)
        d = smin(d, ell(p, (.004, .010, .010), (.0085, .0075, .0270)), .010)                        # inner fold
        return smin(d, ell(p, (.007, -.028, -.004), (.0100, .0085, .0130)), .008)

    def lids(q):
        p = q - A(*E)
        t = p[:, 0]
        o = np.maximum(p[:, 2] - .0265 - .10 * t, -.0415 + 3.4 * t * t - p[:, 2])
        return np.maximum(np.maximum(sphere(q, E, ER + .0072), -sphere(q, E, ER - .002)), -np.maximum(o, p[:, 1] + .002 + 24 * (p[:, 2] - .008) ** 2))      # the outer corner is round, as on the old one

    def nose(P):
        d = smin(ell(P, NC, NR), chain(P, [(-.001, -.168, 1.512), (-.002, -.186, 1.472), (-.003, -.205, 1.435)], (.012, .017, .028), .02), .016)
        return smax(d, -ell(mx(P), (.0270, -.220, 1.3335), (.0125, .0170, .0090)), .007)
    fold_ = [(.078, 1.375), (.100, 1.335), (.108, 1.290), (.104, 1.268)]

    def head(P):
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        d = smax(base(P), -ell(q, (E[0], E[1] - .048, E[2] + .002), (.069, .040, .050)), .020)
        d = smin(d, lids(q), .009)
        d = smin(d, chain(q, [(.060, -.180, 1.396), (.084, -.183, 1.382), (.116, -.176, 1.380), (.150, -.150, 1.398)], (.003, .0070, .0070, .003), .02), .022)      # bags
        d = smin(d, ell(q, (.120, -.112, 1.345), (.070, .040, .044)), .060)                         # cheek
        d = smin(d, nose(P), .014)
        d = smin(d, ear(q), .014)
        lo = ML_.copy()
        lo[:, 2] -= .0115
        lo[:, 1] += .0040
        d = smin(d, chain(P, lo, .0062 * (.25 + .75 * np.sqrt(np.clip(1 - ((mx_ + .005) / (MW * 1.05)) ** 2, 0, 1))), .004), .018)                                 # lower lip
        z = P[:, 2] - MZ(P[:, 0])
        x = np.abs(P[:, 0] + .005)
        d = d + (.0085 * bell(z, 0, .0032) * step(MW, MW * .85, x) + .0040 * bell(np.hypot(x - MW, z), 0, .010)) * fr
        d = d + .0040 * bell(P[:, 2] - 1.258 + 1.6 * x * x, 0, .0065) * step(.060, .035, x) * fr                    # under the lip
        f, _ = polyline(q[:, [0, 2]], fold_)
        d = d + .0042 * bell(f, 0, .0060) * fr
        d = d + .0052 * bell(np.abs(P[:, 0]) - .0125 - .16 * (P[:, 2] - 1.505), 0, .0040) * bell(P[:, 2], 1.512, .020) * fr            # frown
        w = P[:, 2] - .10 * q[:, 0] ** 2 * 10
        return d + .0026 * (bell(w, 1.546, .0042) + bell(w, 1.566, .0040)) * step(.12, .07, q[:, 0]) * fr

    def head_det(P):
        q = mx(P)
        h = .00045 * vnoise(P, 240, 1)
        a = np.degrees(np.arctan2(P[:, 2] - 1.437, q[:, 0] - .150))
        r = np.hypot(P[:, 2] - 1.437, q[:, 0] - .150)
        h = h - .0014 * (.5 + .5 * np.cos(a * math.pi / 14)) ** 6 * step(.010, .02, r) * step(.045, .028, r) * (np.abs(a) < 45) * (P[:, 1] < 0)       # crow's feet
        n = step(.076, .066, norm((P - A(*NC)) / A(1, 1, .88)))
        return h - .0007 * n * step(.70, .88, vnoise(P, 330, 14))                                   # big pores on the nose

    def head_paint(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        ns = step(.084, .066, norm((P - A(*NC)) / A(1, 1, .88)))
        er = step(.012, -.004, ear(q))
        bl = ns * .36 + bell(np.hypot(q[:, 0] - .135, z - 1.352), 0, .040) * fr * .24 + er * .30
        col = T.skin(c, SK, 7, bl, hexc("#C0523A"))
        v = step(.86, .95, ridged(P + .01 * (vnoise(P, 50, 5)[:, None] - .5), (80, 80, 80), 18)) * ns
        col = mix(col, hexc("#A8463A"), v * .22)
        jaw = step(1.375, 1.315, z + .16 * step(.10, .20, q[:, 0])) * step(.10, .0, P[:, 1]) * step(1.19, 1.215, z)
        col = mix(col, hexc("#5E4A42"), jaw * .34 * (.45 + .55 * step(.35, .75, vnoise(P, 420, 3))))                                   # five o'clock shadow
        e = np.hypot((q[:, 0] - E[0]) / 1.3, z - E[2])
        col = mix(col, hexc("#9A604E"), step(.074, .036, e) * fr * .42)
        f, _ = polyline(q[:, [0, 2]], fold_)
        dark = SK * A(.52, .34, .28)
        col = mix(col, dark, bell(f, 0, .0050) * fr * .45)
        x, m = np.abs(P[:, 0] + .005), z - MZ(P[:, 0])
        col = mix(col, SK * A(.86, .62, .55), bell(m, -.0115, .0085) * step(MW, MW * .7, x) * fr * .60)
        col = mix(col, SK * A(.28, .15, .13), bell(m, 0, .0030) * step(MW * 1.03, MW * .9, x) * fr * .92)
        p = (q - A(*ES)) @ ER_
        col = mix(col, SK * A(.58, .36, .30), step(.004, -.004, ell(p, (.022, -.004, .002), (.020, .0275, .041))) * .50)
        fk = step(.82, .90, vnoise(P, 150, 41)) * bell(np.hypot(q[:, 0] - .135, z - 1.37), 0, .035) * fr
        col = mix(col, SK * A(.62, .44, .36), fk * .40)
        return dict(col=grime(col, c, np.full(len(P), .03, F), SK * .6, 31), rough=np.clip(.50 - .14 * ns, .2, 1))

    # ---- close-cropped hair with the old hairline, sideburns and nape
    YF = ([1.40, 1.475, 1.500, 1.528, 1.565, 1.600, 1.66], [-.017, -.018, -.034, -.046, -.030, -.019, -.012])
    ZL = ([-.05, .036, .046, .108, .122, .150, .200, .30], [1.421, 1.421, 1.452, 1.452, 1.372, 1.330, 1.312, 1.308])

    def hreg(P):
        n = .0050 * (vnoise(P, (60, 60, 40), 4) - .5) + .0020 * (vnoise(P, (160, 160, 60), 6) - .5)
        return np.maximum(np.interp(P[:, 2], *YF).astype(F) - P[:, 1], np.interp(P[:, 1], *ZL).astype(F) - P[:, 2]) + n
    huv = lambda P: ((np.arctan2(P[:, 0], -(P[:, 1] - .04)) * F(.235) + F(.35) * (P[:, 2] - 1.5) * np.tanh(P[:, 0] / .10)).astype(F), P[:, 2])

    def hair0(P):
        u, v = huv(P)
        return smax(base(P) - .0085 - .0034 * (locks(u, v, .017, 5) - .55), hreg(P), .006)
    hair_det = lambda P: .0015 * strands(*huv(P), 6, 190, .07)

    def hair_col(c):
        r = hair_paint(HC, HC_LT, 3, .66)(c)
        return dict(col=mix(r["col"], SK * A(.62, .47, .40), step(-.007, .002, hreg(c.P)) * .55), rough=np.clip(r["rough"] + .16, 0, .92))

    def brow(P):
        q = mx(P)
        lf = np.where(P[:, 0] > 0, .006, 0).astype(F)
        U = np.stack([q[:, 0], P[:, 2] - lf * step(.05, .12, q[:, 0])], 1)
        reg = polygon(U, [(.034, 1.482), (.034, 1.503), (.090, 1.531), (.155, 1.549), (.160, 1.513), (.100, 1.494)]) - .0060
        lk = locks(U[:, 1] - .42 * U[:, 0], U[:, 0], .0165, 3)
        return smax(np.maximum(patch(base, P, reg - .0015 * lk, .0255 + .0030 * lk, .015), P[:, 1] + .03), -.02 - base(P), .002)
    brow_det = lambda P: .0010 * strands(P[:, 2] - .42 * X(P), X(P), 6, 190, .07)

    # ---- the striped cap, pushed to one side
    CC, CR = A(0, .037, 1.612), rotm(-1.5, -6.5, 0)
    cq = lambda P: (P - CC) @ CR
    TOP = .148

    def cap(P):
        q = cq(P)
        x = q[:, 0] + .018 * np.clip(q[:, 2] / TOP, 0, 1)                                            # the crown leans to his right
        r, z = np.hypot(x, q[:, 1]), q[:, 2]
        d = r - np.interp(z, [-.02, .03, .10, TOP], [.2090, .2080, .1960, .1830]).astype(F)
        t = TOP - .0060 * bell(np.hypot(x - .03, q[:, 1] - .02), 0, .11) + .0035 * bell(r, .170, .010)
        d = smax(d, z - t, .016) - crumple(P, .0055, bell(z, .085, .04), (7, 7, 22), 31)
        d = smin(d, smax(np.abs(r - .2085) - .0055, np.abs(z - .012) - .021, .006), .003)            # band
        w = .082 * np.sqrt(np.clip(step(-.02, -.19, q[:, 1]), 0, 1))
        vz = z - .006 + .56 * (r - .208) + 1.6 * np.clip(r - .208, 0, 1) ** 2
        v = smax(smax(np.abs(vz) - .0085, r - .207 - w, .012), np.maximum(np.maximum(q[:, 1] + .01, .180 - r), np.abs(q[:, 0]) - .2125), .006)
        return smin(smax(d, -.012 - z, .006), v, .008)

    def under_cap(d, P):
        q = cq(P)
        r = np.hypot(q[:, 0], q[:, 1])
        return smax(d, np.minimum(q[:, 2] + .006 + .56 * np.clip(r - .208, 0, 1) * (q[:, 1] < 0), r - .195), .006)
    hair = lambda P: under_cap(hair0(P), P)
    brow_ = lambda P: under_cap(brow(P), P)
    SN = [front(cap, x, z) for x, z in ((-.158, 1.686), (.150, 1.722))]
    snaps = lambda P: np.minimum.reduce([button(P, c + n * F(.001), n, .0095, .0038) for c, n in SN])

    def cap_paint(c):
        P = c.P
        q = cq(P)
        x = q[:, 0] + .018 * np.clip(q[:, 2] / TOP, 0, 1)
        r, u = np.hypot(x, q[:, 1]), np.arctan2(x, -q[:, 1]) * F(.20)
        z = q[:, 2] + .003 * (vnoise(P, 20, 4) - .5)
        lt = ((z > .036) & (z < .086)) | (z > .124)
        rt = step(.166, .162, r) * (z > .11)                                                        # on top: light ring, dark ring, light, dark middle
        lt = np.where(rt > .5, np.sin((np.hypot(x / 1.35, q[:, 1]) + .006) * TAU / .074) > .1, lt).astype(F)
        a, d = cloth(c, CREAM, hexc("#F2E9D4"), hexc("#8F8062"), 7, 1.2), cloth(c, COAL, hexc("#5B575A"), hexc("#131112"), 8, 1.2)
        th = vnoise(P, (760, 760, 130), 1) + vnoise(P, (170, 170, 760), 2) - 1
        col = mix(d, a, lt) * (1 + .12 * th)[:, None]
        for e in (.036, .086, .124):
            col = mix(col, COAL * .5, bell(z - e, 0, .0012) * .5 * (1 - rt))
            col = mix(col, hexc("#B7A888"), stitches(np.abs(z - e) - .0050, u, .0092, .0011) * .55 * (1 - rt))
        sm = np.where(q[:, 1] > 0, np.abs(x), 9)                                                    # seam at the back
        col = mix(col, COAL * .4, bell(sm, 0, .0016) * .7 * (1 - rt))
        w = .082 * np.sqrt(np.clip(step(-.02, -.19, q[:, 1]), 0, 1))
        vis = step(.2145, .2175, r) * (z < .02)
        lc = mix(hexc("#2B2A2E") * (.75 + .5 * fbm(P, 22, 3, 5))[:, None], hexc("#77706C"), np.clip(c.edge * .8, 0, 1))
        lc = mix(lc, hexc("#A59A84"), stitches(np.abs(np.maximum(r - .207 - w, np.abs(q[:, 0]) - .2125) + .013) - .0004, u, .0092, .0012) * .8)
        col = mix(col, lc, vis)
        st = step(.50, .68, fbm(P, 13, 3, 17)) + step(.80, .88, vnoise(P, 34, 23)) * .8
        col = mix(col, hexc("#7A5A36"), np.clip(st, 0, 1) * .28)
        return dict(col=grime(col, c, np.full(len(P), .10, F), hexc("#5E4A34"), 20), rough=mix(F(.9), F(.72), vis))

    def cap_det(P):                                                                                 # cloth, but the visor is smooth: threads glitter there in the sun
        q = cq(P)
        return twill(P) * (1 - .85 * step(.206, .2145, np.hypot(q[:, 0], q[:, 1])) * (q[:, 1] < 0) * step(.030, .020, q[:, 2]))

    # ================================================================ parts
    PK = [(-.186, .968), (-.082, .964), (-.080, .892), (-.096, .872), (-.168, .876), (-.184, .896)]
    PF = [(-.189, .984), (-.079, .980), (-.081, .950), (-.133, .930), (-.187, .954)]
    CARD = Card(ch, solid, .128, .930, .0125, roll=2)
    ch.carrier(lambda P: smin(smin(b.torso(P), b.neck(P), .05), smin(b.legs(P), b.arms(P, (.070, .070, .064, .056, .056, .050, .042)), .05), .04), ((-.66, -.40, .10), (.66, .40, 1.38)), 12, bone_mix=follow_card(CARD.C))
    ch.add(Part("head", head, ((-.33, -.33, 1.15), (.33, .30, 1.76)), head_paint, 5200, head_det, "Head", .0040, uv=1.35, shade=.85))
    ch.add(Part("eyes", lambda P: sphere(mx(P), E, ER), ((-.17, -.21, 1.37), (.17, -.07, 1.51)), T.paint_eye(hexc("#3B2417"), E, ER, (-.06, -1, .24), veins=.30, pupil=10.5), 700, None, "Head", .0044, uv=1.7, shade=.35, brush=.2, cast=False))
    ch.add(Part("brows", brow_, ((-.20, -.25, 1.45), (.20, -.05, 1.58)), hair_paint(HC * .72, HC_LT * .52, 3), 1200, brow_det, "Head", .0030, uv=1.1, shade=.5, cast=False))
    ch.add(Part("hair", hair, ((-.27, -.08, 1.28), (.27, .31, 1.68)), hair_col, 3000, hair_det, "Head", .0042, uv=1.1, shade=.6))
    ch.add(Part("cap", cap, ((-.27, -.31, 1.52), (.27, .29, 1.81)), cap_paint, 2800, cap_det, "Head", .0044, smooth=2, uv=1.1))
    many(ch, "snaps", [(snaps, lambda c: T.metal(c, hexc("#6A6660"), hexc("#26241F"), hexc("#B8B2A4"), 2, .4))], ((-.22, -.22, 1.64), (.22, .0, 1.76)), 160, "Head", .0022, cast=False, hide=False, uv=1.2)
    ch.add(Part("neck", lambda P: smax(skin_(P) - F(.0008), np.abs(P[:, 2] - 1.215) - .105, .003), ((-.16, -.12, 1.09), (.16, .22, 1.34)), lambda c: dict(col=T.skin(c, SK, 3), rough=.52), 700, None, None, .0045, smooth=3, shade=.35, hide=False))
    ch.add(Part("vest", vest, ((-.17, -.20, .85), (.17, .18, 1.27)), vest_paint, 1300, lambda P: twill(P, .7), None, .0045, smooth=4))
    ch.add(Part("suit", suit, ((-.52, -.24, .65), (.52, .34, 1.22)), suit_paint, 6000, suit_det, None, .0050, smooth=4, uv=1.1))
    clb = lambda P: smin(b.torso(P), sleeve(P), .04)
    col0 = collar(clb, (.112, .122), ((.076, 1.206), (.128, 1.196), (.166, 1.128), (.138, 1.024), (.062, 1.098), (.068, 1.160)), 1.176, .028, by=.05, lift=.0100, half=.0066)
    coll = lambda P: smax(col0(P), np.where(P[:, 1] > .05, X(P) - .165, -1).astype(F), .012)
    ch.add(Part("collar", coll, ((-.24, -.20, .98), (.24, .30, 1.26)), lambda c: dict(col=orange(c, 5, .07), rough=.87), 950, lambda P: twill(P), None, .0042, smooth=4, uv=1.1))
    ze = lambda z: np.maximum(edge(z), .0025)
    zf, zp = zipper(solid, ze, .712, 1.10)
    P0, PN = front(solid, 0, .930)
    PB = basis(PN)
    pull = lambda P: (lambda q: np.minimum(box(q, (0, .003, .004), (.0125, .0075, .0135), .005), np.maximum(box(q, (.002, .007, -.033), (.0110, .0030, .0250), .004), .0055 - np.hypot(q[:, 0] - .002, q[:, 2] + .047))))((P - P0 - PN * F(.004)) @ PB)
    many(ch, "zipper", [(zf, zp), (pull, lambda c: T.metal(c, *BRONZE, 2, .4))], ((-.13, -.24, .69), (.13, .02, 1.11)), 700, None, .0028, uv=1.0, hide=False, cast=False)
    many(ch, "pocket", pocket(solid, PK, PF, bulge=.006, seed=5), ((-.22, -.24, .85), (-.05, .0, 1.01)), 700, None, .0032, cast=False, uv=1.3)

    def belt_p(c):
        P = c.P
        h = np.minimum(np.hypot((P[:, 0] + .100) % .030 - .015, P[:, 2] - .676), 9)
        on = step(.0052, .0040, h) * (P[:, 1] < -.03) * (((P[:, 0] > .060) & (P[:, 0] < .160)) | ((P[:, 0] < -.060) & (P[:, 0] > -.112)))
        lc = mix(leather(c, hexc("#2E2320"), hexc("#7D6350"), 3), hexc("#322724") * (.8 + .4 * fbm(P, 24, 3, 6))[:, None], .5)
        lc = mix(lc, hexc("#B59A6E"), stitches(np.abs(P[:, 2] - .676) - .0255, np.arctan2(P[:, 0], -(P[:, 1] - .06)) * .25, .0105, .0013) * .7)
        return dict(col=mix(lc, hexc("#0C0807"), on), rough=.5)
    many(ch, "belt", [(belt, belt_p), (tongue, belt_p), (keep, belt_p), (buckle, lambda c: T.metal(c, *BRONZE, 4, .38))], ((-.31, -.21, .60), (.31, .32, .75)), 1700, None, .0040, smooth=5, uv=1.0)
    ch.add(Part("pants", pants, ((-.29, -.20, .14), (.29, .31, .71)), pants_paint, 4000, pants_det, None, .0052, smooth=4, uv=.95))
    boot_part(ch, work_boot(hexc("#2B2829"), hexc("#5E5751"), hexc("#322E2F"), clean=.35, lace=hexc("#3E3936"), stitch=hexc("#8C8374"), l=.166), c=(.169, .018), w=.086, l=.166, shaft=.078, top=.175, toe=1.12, tris=2300)
    real_arms(ch, b, SK, None, lambda c: dict(col=np.zeros((len(c.P), 3), F), rough=F(.8), metal=F(0)), lambda c, r: r, lambda P: 0 * P[:, 0], lambda P: 0 * P[:, 0], lambda P: 0 * P[:, 0],
              xc=-1., x0=-2., shape=arm, dx=(.133, .078), hairy=.14, **ARM_OPT)
    if FP:                                                                                          # the sleeve he sees himself: the suit's own, cut where the arm is cut
        def on_arm(P, W, ix):
            W = W.copy()
            for s, n in ((1, "Left"), (-1, "Right")):
                m = P[:, 0] * s > 0
                away = [i for k, i in ix.items() if k not in (n + "Arm", n + "ForeArm")]
                W[m, ix[n + "Arm"]] += W[np.ix_(m, away)].sum(1)
                W[np.ix_(m, away)] = 0
            return W
        for n, s in (("sleeveL", 1), ("sleeveR", -1)):
            ch.add(Part(n, lambda P, s=s: smax(suit(P), ARM_OPT["root"] - P[:, 0] * s, .003), ((.27, -.02, .92), (.52, .22, 1.16)) if s > 0 else ((-.52, -.02, .92), (-.27, .22, 1.16)), suit_paint, 1500, suit_det, None,
                        .0034, smooth=6, carry=False, bone_mix=on_arm, uv=1.1))
        ch.parts, ch._car = [p for p in ch.parts if p.name[:3] in ("arm", "sle")], None
        return ch, None, None
    x, y, z = ch.v3_lamp()[0]                                                                       # with this and headlamp_scale the strap clears the cap all around (seen in the engine)
    return finish(ch, CARD, (x + .047, y + .035, z + .014), 2, "Zargana", .86)


if __name__ == "__main__":
    opt = {a.split("=")[0]: a.split("=")[1] for a in T.ARGS if "=" in a}
    ch, info, lamp = zargana()
    ch.build(tex=int(opt.get("tex", 4096 if GAME else 1024)), clay="clay" in T.ARGS, reuse="paint" in T.ARGS, only=opt["only"].split(",") if "only" in opt else None)
    if info and GAME:
        info.update(tris=ch.tris, headlamp_scale=1.11, arm_material="/Game/Art/Characters/Rigged/M_ArmW_Skin", fp_arms="Zargana_FPArms")
        json.dump({info.pop("row"): info}, open(os.path.join(SAVE, "look.json"), "w", encoding="utf8"), indent=1)
    print("[G63] tris", ch.tris, json.dumps(info))

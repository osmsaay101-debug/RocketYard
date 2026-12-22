"""G-63: Zargana, the old prisoner (SK_Prisoner_V3_Clean) redrawn in Koca's line ("X"). A rough 3D concept, not a game model.
  blender -b --factory-startup -P Tools/Blender/sketch_zargana_g63.py -- [tex=1024] [clay] [only=cap,head]
Writes only into Saved/G63 (SK_Zargana.fbx, T_Zargana_*.png). Pictures: sketch_zargana_sheet_g63.py. Helpers: build_prisoners_g54.py, build_traders_g50.py.
Same skeleton, arm lengths and hands as Koca, so his clips and tool grips would fit.
"""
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

K.OUT = K.TEX = K.PREV = SAVE                                                                       # never over the game's files
CREAM, COAL = hexc("#D8CCB0"), hexc("#2C2A2D")
RED_ = hexc("#A8382A")


def zargana():
    ch = LongArms("Zargana")
    J = ch.J
    SK = hexc("#CE9470")
    HB_, HB_LT = hexc("#38241A"), hexc("#7E5A40")
    b = body(ch, belly=((0, .040, .800), (.156, .152, .160)), chest=((0, .090, 1.000), (.166, .128, .168)), hips=((0, .085, .665), (.164, .138, .125)),
             sh=(.074, .070), slope=(.070, .058), neck=.064, leg=(.086, .070, .063))
    nk = b.neck
    b.neck = lambda P: smin(nk(P), ell(P, (0, .012, 1.222), (.015, .022, .022)), .014)               # adam's apple
    skin_ = lambda P: smin(b.torso(P), b.neck(P), .05)
    X = lambda P: np.abs(P[:, 0])

    def axes(P):
        """|x| from the elbow, towards the front, up: from the arm's axis."""
        x, y, z, e = X(P), np.zeros(len(P), F), np.zeros(len(P), F), np.zeros(len(P), F)
        for s, n in ((1, "Left"), (-1, "Right")):
            m = P[:, 0] * s > 0
            j = [J[n + k] for k in ("Arm", "ForeArm", "Hand")]
            xs = [q[0] * s for q in j]
            y[m], z[m], e[m] = np.interp(x[m], xs, [q[1] for q in j]), np.interp(x[m], xs, [q[2] for q in j]), xs[1]
        return np.stack([x - e, y - P[:, 1], P[:, 2] - z], 1).astype(F)

    # ---- arms: thin and stringy, bony elbow, broad wrist and Koca's hands
    def arm(P):
        q = axes(P)
        d = b.arms(P, (.078, .073, .062, .0535, .064, .057, .0525))
        d = smin(d, ell(q, (-.120, .030, .016), (.080, .040, .042)), .025)
        d = smin(d, ell(q, (.075, .020, .018), (.080, .044, .044)), .025)
        d = smin(d, ell(q, (.080, -.022, -.004), (.085, .044, .048)), .025)
        d = smin(d, ell(q, (-.002, -.050, -.010), (.026, .029, .024)), .016)
        d = smin(d, ell(q, (-.008, -.002, .040), (.023, .027, .022)), .018)
        d = smin(d, ell(q, (-.008, -.002, -.042), (.023, .027, .022)), .018)
        fr = step(.010, .044, q[:, 1])
        return d + .0055 * bell(q[:, 0], -.002, .015) * fr

    # ---- suit
    edge = lambda z: np.interp(z, [.60, .985, 1.04, 1.12, 1.20], [0, 0, .030, .058, .080]).astype(F)
    PT = Patches([((-.152, .418), [(-.046, -.048), (.044, -.050), (.048, .046), (-.042, .050)], hexc("#C9762F"), -1, hexc("#F0D9A8")),
                  ((.154, .405), [(-.044, -.046), (.048, -.042), (.044, .050), (-.048, .044)], hexc("#5D6A72"), -1, hexc("#E6D9B8")),
                  ((-.085, .800), [(-.032, -.026), (.030, -.030), (.034, .028), (-.030, .030)], hexc("#7E3A1C"), 1, hexc("#E9C58A"))])

    def solid(P):
        q, z, x = mx(P), P[:, 2], X(P)
        d = smin(smin(skin_(P), b.arms(P, (.092, .090, .087, .084, .082, .07, .06)), .045), b.legs(P), .055) - F(.013) - F(.013) * bell(z, .765, .055) * step(1.0, .9, z)
        d = d - crumple(P, .0125, step(.05, .13, x) * bell(z, .765, .075) * (x < .30), (6, 6, 21), 3, rotm(0, 14, 0))      # bunched over the belt
        d = d - crumple(P, .0085, step(.10, .17, x) * step(.88, .97, z) * step(.30, .22, x), (7, 7, 15), 9, rotm(0, 38, 0))
        return d - crumple(P, .0110, step(.24, .30, x) * (z > .85), (23, 8, 8), 15)

    RX_ = lambda P: np.where(P[:, 0] > 0, .398, .384)                                                # the two sleeves are not rolled up alike

    def roll(P):
        q = axes(P)
        r, x = np.hypot(q[:, 1], q[:, 2]), X(P) - RX_(P) + .06 * (q[:, 2] - .02) * np.where(P[:, 0] > 0, 1, -.6)
        w = .006 * (vnoise(P, 26, 5) - .5)
        o = smax(np.abs(r - .098 - w) - .0105, np.abs(x) - .025, .014)
        return smin(o, smax(np.abs(r - .095 - w) - .0085, np.abs(x + .026) - .016, .010), .003)

    def suit(P):
        x, z = X(P), P[:, 2]
        d = smax(solid(P), -np.maximum(x - edge(z), P[:, 1] - .03), .007)
        d = smax(d, -cone(P, (0, .085, 1.17), (0, .03, 1.44), .094, .135), .008)
        d = smax(smax(d, x - RX_(P), .006), .655 - z, .008)
        d = np.maximum(d, -(np.minimum(smin(skin_(P), b.legs(P), .05), arm(P)) - F(.0045)))
        return smin(d, roll(P), .004)

    def hem(P, d):
        s = np.sign(P[:, 0])
        zc = np.where(s > 0, .236, .216).astype(F)
        q = mx(P) - np.stack([np.full(len(P), .163, F), np.full(len(P), .092, F), zc], 1)
        q = q @ rotm(3, 0, 0)
        r, w = np.hypot(q[:, 0], q[:, 1]), .008 * (vnoise(P, 24, 3) - .5)
        o = smax(np.abs(r - .086 - w) - .0110, np.abs(q[:, 2]) - .026, .014)
        d = np.maximum(d, zc + .015 - P[:, 2])
        return smin(d - PT.lift(P), o, .005)
    pants = slacks(b, b.torso, .012, .19, .70, 1, .7, .8, extra=hem)
    BZ = lambda P: .672 + .05 * np.clip((P[:, 1] + .12) / .36, -.25, 1)
    under = lambda P: smin(b.torso(P), b.legs(P), .055) - F(.016)
    belt = sheet(under, lambda P: np.abs(P[:, 2] - BZ(P)) - .027, .0065, .0065, .006)
    yb = np.linspace(-.40, .0, 400)
    sb = under(np.stack([0 * yb, yb, BZ(np.stack([0 * yb, yb, 0 * yb], 1))], 1).astype(F))
    BK = A(0, yb[np.where(sb < 0)[0][0]], 0)
    BK[2] = BZ(BK[None])[0]
    BB = basis(grad(under, BK[None], .02)[0])
    bq = lambda P: (P - BK - BB[:, 1] * F(.013)) @ BB

    def buckle(P):
        q = bq(P)
        d = np.maximum(box(q, (0, 0, 0), (.045, .0070, .040), .010), -box(q, (0, 0, 0), (.029, .05, .024), .006))
        return np.minimum(d, cone(q, (.036, .006, 0), (-.034, .010, 0), .0058, .0048))
    loops = lambda P: sheet(under, lambda Q: np.maximum(np.abs(np.abs(Q[:, 0]) - .118) - .010, np.maximum(np.abs(Q[:, 2] - BZ(Q)) - .036, Q[:, 1])), .0145, .0035, .003)(P)

    SEAM = Seams(path_xz([(.205, 1.052), (.155, 1.046), (.090, 1.066)], -1, True), path_xz([(0, 1.030), (.25, 1.030)], 1, True), line_x(0, lambda P: (P[:, 1] > .1) & (P[:, 2] < 1.03)),
                 lambda P: (np.where((X(P) > .13) & (X(P) < .24) & (P[:, 2] > .64) & (P[:, 2] < .94), P[:, 1] - .075, 9).astype(F), P[:, 2]),
                 path_xz([(.168, .850), (.128, .770)], -1, True), side_seam(.22, .62), lambda P: (np.where((P[:, 1] < .02) & (P[:, 2] > .66), X(P) - edge(P[:, 2]) - .020, 9).astype(F), P[:, 2]),
                 lambda P: (np.where((P[:, 2] > .93) & (X(P) > .18), X(P) - .222 - .10 * (P[:, 2] - 1.06), 9).astype(F), P[:, 1] + P[:, 2]))
    BN_ = back_number("0236", .935, .066)

    def suit_paint(c):
        P = c.P
        col = BN_(SEAM.paint(orange(c, 5), c), c)
        q = axes(P)
        r, x = np.hypot(q[:, 1], q[:, 2]), X(P)
        on = (roll(P) < .004) * (P[:, 2] > .93)
        col = mix(col, mix(FADE, OR_LT, fbm(P, 40, 2, 3)), on * .42)                                 # the pale inside of the cloth
        al = np.arctan2(q[:, 1], q[:, 2]) * .1
        col = mix(col, THREAD, stitches(np.abs(x - RX_(P)) - .016, al, .0092, .0011) * on * .8)
        sw = bell(np.hypot(P[:, 0], P[:, 2] - .95), 0, .08) * (P[:, 1] > .1) * .28 + bell(np.hypot(x - .20, P[:, 2] - .97), 0, .05) * .35
        return dict(col=mix(col, OR_DK * .9, np.clip(sw, 0, 1)), rough=.87)
    suit_det = lambda P: twill(P) + SEAM.detail(P)

    def pants_paint(c):
        z = c.P[:, 2]
        col = SEAM.paint(orange(c, 2, .13), c)
        zc = np.where(c.P[:, 0] > 0, .236, .216)
        on = step(.032, .028, np.abs(z - zc))
        col = mix(col, mix(FADE, OR_LT, fbm(c.P, 40, 2, 5)), on * .38)
        col = mix(col, THREAD, stitches(z - zc - .015, np.arctan2(c.P[:, 1] - .09, X(c.P) - .163) * .1, .0092, .0011) * .8)
        col = mix(col, FADE, bell(z, .41, .05) * step(-.01, -.06, c.P[:, 1]) * .3)
        return dict(col=PT.paint(col, c), rough=.9)
    pants_det = lambda P: twill(P) + SEAM.detail(P) + PT.detail(P)

    # ---- striped shirt
    neck_z = lambda P: 1.140 - .030 * bell(P[:, 0], 0, .08) - P[:, 2]

    def vest(P):
        d = skin_(P) - F(.006) * step(-.003, .004, neck_z(P)) - .003 * bell(neck_z(P), .010, .008)
        d = d - crumple(P, .0045, bell(P[:, 2], 1.02, .08), (8, 8, 20), 21) * step(.0, .02, neck_z(P))
        return np.maximum(np.maximum(d, X(P) - .16), np.maximum(P[:, 1] - .16, np.maximum(.90 - P[:, 2], P[:, 2] - 1.20)))

    def vest_paint(c):
        P = c.P
        on = step(-.002, .002, neck_z(P))
        s = step(-.12, .12, np.sin((P[:, 2] + .004 * vnoise(P, 18, 2)) * TAU / .056))
        w = mix(cloth(c, CREAM, hexc("#F1E8D2"), hexc("#96886A"), 4), cloth(c, COAL * 1.2, hexc("#5A5658"), hexc("#151314"), 6), s)
        w = mix(w, hexc("#8E8167"), stitches(neck_z(P) - .017, P[:, 0], .008, .0012) * .7)
        w = grime(w, c, np.full(len(P), .16, F), hexc("#7A6A4A"))
        c.skin = c.skin * (1 - on) if hasattr(c, "skin") and c.skin is not None else (1 - on)
        return dict(col=mix(T.skin(c, SK, 3), w, on), rough=mix(F(.52), F(.9), on))

    # ================================================================ head: egg-shaped, long nose with the old red ball at its end, cross eyes under heavy brows
    NT = A(.004, -.292, 1.446)

    def nose(P, q):
        d = chain(P, [(0, -.166, 1.548), (.004, -.206, 1.516), (.000, -.244, 1.484), (.002, -.272, 1.462)], (.018, .0225, .024, .027), .012)
        d = smin(d, ell(P, (.010, -.212, 1.522), (.013, .013, .012)), .010)                         # broken once
        d = smin(d, ell(P, tuple(NT), (.047, .044, .042)), .012)
        d = smin(d, ell(q, (.036, -.256, 1.438), (.021, .028, .020)), .012)
        return smax(d, -ell(q, (.018, -.262, 1.408), (.010, .015, .012)), .007)

    f = face(skull=((0, .022, 1.556), (.170, .190, .184)), jaw=((0, -.010, 1.392), (.146, .150, .144)), chin=((0, -.130, 1.294), (.050, .044, .040)), cheek=((.086, -.118, 1.432), (.052, .044, .038)),
             nape=((0, .112, 1.385), (.118, .080, .088)), eye=(.0660, -.1500, 1.504), er=.0430, lid=(.0185, .30), low=.0215, bag=1.5, ear=1.20, ear_out=.006, ridge=.034, nose=nose, folds=1.3,
             mouth=NS(z=1.356, w=.056, c=-1.05, skew=.12, open=0., up=.0062, lo=.0120), jowl=0,
             extra=lambda P, q, d: d + .0030 * bell(X(P) - .012 - .12 * (P[:, 2] - 1.555), 0, .0038) * bell(P[:, 2], 1.572, .020) * (P[:, 1] < -.05)
             + .0035 * bell(P[:, 2] + 1.2 * P[:, 0] ** 2, 1.329, .0050) * step(.055, .035, X(P)) * (P[:, 1] < -.05))

    def head_extra(c, r):
        P, z = c.P, c.P[:, 2]
        col = r["col"]
        n = norm(P - NT)
        v = step(.80, .93, ridged(P + .01 * (vnoise(P, 50, 5)[:, None] - .5), (90, 90, 90), 18)) * step(.062, .044, n)
        col = mix(col, hexc("#8E2B26"), v * .45)                                                    # little veins on the ball
        fr = step(.80, .88, vnoise(P, 150, 41)) * bell(np.hypot(X(P) - .085, z - 1.45), 0, .035) * (P[:, 1] < -.05)
        col = mix(col, SK * A(.62, .44, .36), fr * .6)                                              # freckles
        d, a = polyline(P[:, [0, 2]], [(.118, 1.418), (.092, 1.392), (.084, 1.362)])
        d = np.where(P[:, 1] < -.04, d, 9)
        col = mix(col, hexc("#E9B79C"), step(.0030, .0012, d) * .9)                                 # a cut on the cheek
        return dict(col=mix(col, hexc("#8E4532"), bell(d, .0045, .0018) * .45), rough=r["rough"])

    # ---- hair: short, uncombed, comes out from under the cap
    def surf(a, z, lift=0., ref=None):
        a = math.radians(a)
        n = A(math.sin(a), -math.cos(a), 0)
        return ray(ref or f.base, A(0, .02, z), n, .05, .30) + n * F(lift)
    ZL = ([-.085, -.050, -.034, -.020, .060, .080, .16], [1.492, 1.484, 1.486, 1.560, 1.560, 1.476, 1.446])
    huv = lambda P: (np.arctan2(P[:, 0], -(P[:, 1] - .02)) * F(.19), P[:, 2])

    def hmass(P):
        u, z_ = huv(P)
        lk = locks(u, z_, .022, 5)
        rg = np.maximum(np.interp(P[:, 1], *ZL).astype(F) - P[:, 2] - .012 * lk, -.082 - .30 * (P[:, 2] - 1.55) - P[:, 1])
        return smax(np.maximum(f.base(P) - .011 - .008 * (lk - .5), P[:, 2] - 1.68), rg, .010)
    rnd, IT = random.Random(8), []
    for row, (n, z0, r0) in enumerate(((15, 1.545, .0165), (12, 1.505, .0150))):
        for i in range(n):
            a = 112 + 136 * (i + .5) / n + rnd.uniform(-4, 4)
            l, w, o = rnd.uniform(.80, 1.20), rnd.uniform(-7, 7), rnd.uniform(.012, .030)
            IT.append(([surf(a, z0, .004), surf(a + w * .4, z0 - .034 * l, .012), surf(a + w, z0 - .062 * l, .010), surf(a + w * 1.6, z0 - .082 * l, o)], [r0 * .6, r0, r0 * .75, .0014]))
    for s in (1, -1):                                                                                # temples, swept back over the ears
        for i in range(5):
            a, z0, l = 52 + 12 * i, 1.592 + .004 * i, rnd.uniform(.85, 1.15)
            IT.append(([surf(s * a, z0, .002), surf(s * (a + 9 * l), z0 - .022, .013), surf(s * (a + 19 * l), z0 - .036, .015), surf(s * (a + 29 * l), z0 - .040, .026)], [.008, .0135, .011, .0014]))
        for i in range(3):
            IT.append(([surf(s * (66 - 5 * i), 1.555, .002), surf(s * (68 - 5 * i), 1.520, .010), surf(s * (66 - 6 * i), 1.488 - .006 * i, .009), surf(s * (62 - 6 * i), 1.462 - .008 * i, .006)], [.008, .012, .010, .0014]))
    HL = Locks(IT, 4, (0, .02, 1.52), k=.004)
    BR = f.brows([(.012, 1.543, .0120), (.050, 1.559, .0185), (.096, 1.580, .0180), (.136, 1.584, .0065)], .018, wd=.0100, lift=.007)

    # ---- the striped cap, worn crooked
    CC, CR = A(0, .010, 1.654), rotm(5, -5, 7)
    cq = lambda P: (P - CC) @ CR
    rr = lambda q: np.hypot(q[:, 0], q[:, 1] * .925)

    def cap(P):
        q = cq(P)
        r, z = rr(q), q[:, 2]
        t = .128 - .10 * q[:, 1] - .022 * bell(np.hypot(q[:, 0] - .03, q[:, 1] - .02), 0, .085)
        d = r - np.interp(z, [-.02, .035, .13], [.1770, .1755, .1620]).astype(F)
        d = smax(d, z - t, .014) - crumple(P, .0060, bell(z, .072, .035), (8, 8, 24), 31) - .0026 * bell(r - .160 + .0 * z, 0, .010) * bell(z - t, 0, .012)
        d = smin(d, smax(np.abs(r - .1770) - .0055, np.abs(z - .010) - .020, .006), .003)             # band
        w = .070 * np.sqrt(np.clip(step(.02, -.15, q[:, 1]), 0, 1))
        vz = z + .008 + .34 * (r - .177) + .9 * q[:, 0] ** 2
        v = smax(smax(np.abs(vz) - .0055, r - .176 - w, .008), np.maximum(q[:, 1], .150 - r), .004)
        return smin(smax(d, -.016 - z, .005), v, .006)

    def under_cap(d, P):
        """Hair and brows stay inside the cap and below its peak."""
        q = cq(P)
        r = rr(q)
        return smax(d, np.minimum(q[:, 2] + .011 + .020 * step(.03, -.04, q[:, 1]) + .30 * np.clip(r - .177, 0, 1) * (q[:, 1] < 0), r - .162), .008)
    hair = lambda P: under_cap(smin(hmass(P), HL(P), .006), P)
    brow = lambda P: under_cap(BR[0](P), P)

    CB = [(A(s * .1745, -.030, .010), A(s, -.17, 0)) for s in (1, -1)]
    studs_ = lambda P: np.minimum.reduce([button(cq(P), c + n / np.sqrt((n ** 2).sum()) * F(.007), n, .0110, .0040) for c, n in CB])

    def cap_uv(P):
        q = cq(P)
        return q, np.arctan2(q[:, 0], -q[:, 1]) * F(.175)

    def capnum(P):
        q, u = cap_uv(P)
        U = np.stack([u - .004, q[:, 2] - .068 - .07 * u], 1)
        return U, np.where(q[:, 1] < 0, np.maximum(np.abs(U[:, 0]) - .042, np.abs(U[:, 1]) - .0190) - .0012 * (vnoise(P, 160, 3) - .5), 9).astype(F)

    def cap_paint(c):
        P = c.P
        q, u = cap_uv(P)
        z = q[:, 2] + .003 * (vnoise(P, 20, 4) - .5)
        r = rr(q)
        top = .128 - .10 * q[:, 1]
        k = z / np.maximum(top, .05)
        side = ((k > .24) & (k < .48)) | (k > .74)
        on_top = step(.150, .146, r) * (z > .085)
        lt = np.where(on_top > .5, np.sin((q[:, 0] + .012) * TAU / .078) > 0, side).astype(F)
        a, d = cloth(c, CREAM, hexc("#F2E9D4"), hexc("#8F8062"), 7, 1.2), cloth(c, COAL, hexc("#5B575A"), hexc("#131112"), 8, 1.2)
        col = mix(d, a, lt)
        th = vnoise(P, (760, 760, 130), 1) + vnoise(P, (170, 170, 760), 2) - 1
        col = col * (1 + .12 * th)[:, None]
        for e in (.24, .48, .74):
            ds = (k - e) * .125
            col = mix(col, COAL * .5, bell(ds, 0, .0012) * .5 * (1 - on_top))
            col = mix(col, hexc("#B7A888"), stitches(np.abs(ds) - .0045, u, .0092, .0011) * .55 * (1 - on_top))
        vis = step(.180, .184, r) * (z < .02)
        lc = mix(leather(c, hexc("#262122"), hexc("#7D6A58"), 5), hexc("#3A3231") * (.75 + .5 * fbm(P, 22, 3, 5))[:, None], .72)
        lc = mix(lc, hexc("#7D6A58"), np.clip(c.edge * .7, 0, 1))
        col = mix(col, mix(lc, hexc("#B59B72"), stitches(np.abs(r - .176 - .070 * np.sqrt(np.clip(step(.02, -.15, q[:, 1]), 0, 1)) + .011) - .0004, u, .0092, .0012) * .8), vis)
        U, d = capnum(P)
        pc = hexc("#C9BC9C") * (.86 + .22 * fbm(P, 40, 3, 8))[:, None]
        pc = mix(pc, hexc("#241F1D"), step(.0004, -.0006, digits(U, "0236", .0230, .0042)) * (.80 + .15 * vnoise(P, 60, 6)))
        pc = mix(pc, hexc("#9A3A2A"), stitches(d + .0036, U[:, 0] + U[:, 1], .0066, .0009) * .85)
        col = mix(mix(col, COAL * .4, bell(d, .0018, .0026) * .8), pc, step(.0008, -.0008, d))
        st = step(.48, .66, fbm(P, 13, 3, 17))
        col = mix(col, hexc("#7A5A36"), st * .32)
        return dict(col=grime(col, c, np.full(len(P), .14, F), hexc("#5E4A34"), 20), rough=mix(F(.9), F(.6), vis))
    cap_det = lambda P: twill(P) + .0015 * step(.0010, -.0010, capnum(P)[1])

    # ---- lure stuck in the cap: hook, red thread, feathers
    LP_ = A(.147, -.108, .052)
    LB = basis(A(.80, -.60, .05), (.28, 0, 1))
    lq = lambda P: (cq(P) - LP_ - LB[:, 1] * F(.008)) @ LB

    def hook(P):
        q = lq(P)
        d = cone(q, (0, 0, .012), (0, 0, -.018), .0024, .0024)
        d = np.minimum(d, np.maximum(torus(np.stack([q[:, 0] - .011, q[:, 2] + .018, q[:, 1]], 1), (0, 0, 0), .011, .0024), q[:, 2] + .018))
        return np.minimum(d, np.minimum(cone(q, (.022, 0, -.018), (.022, 0, -.004), .0024, .0007), cone(q, (.022, 0, -.006), (.017, 0, -.011), .0015, .0006)))
    fth = lambda P, x, a, l, w: (lambda q: smax(np.abs(q[:, 1] - 1.6 * q[:, 2] ** 2) - .0016, np.abs(q[:, 0]) - w * np.sqrt(np.clip(1 - ((q[:, 2] - l * .5) / (l * .5)) ** 2, 0, 1)) * (.8 + .3 * vnoise(q, (30, 1, 260), 3)), .002))(
        (lq(P) - A(x, .001, .010)) @ rotm(0, a, 0))
    LURE = [(hook, lambda c: T.metal(c, **STEEL)), (lambda P: ell(lq(P), (0, 0, .010), (.0052, .0052, .0085)), flat(hexc("#A8281E"), .6)),
            (lambda P: fth(P, 0, -16, .066, .010), flat(hexc("#C9552E"), .8)), (lambda P: fth(P, .001, 6, .076, .011), flat(hexc("#2F5F66"), .8)), (lambda P: fth(P, .002, 28, .058, .009), flat(hexc("#E4D9BC"), .8))]

    # ---- fish bone in the corner of the mouth
    M0 = front(f.head, .040, float(f.MZ(.040)))[0]
    e1 = A(.50, -.84, -.20) / math.sqrt(.50 ** 2 + .84 ** 2 + .20 ** 2)
    e2 = A(0, 0, 1) - e1 * F(e1[2])
    e2 = e2 / np.sqrt((e2 ** 2).sum())
    MB = np.stack([e1, e2, np.cross(e1, e2)], 1)

    def bone(P):
        q = (P - M0 + e1 * F(.012)) @ MB
        d = cone(q, (0, 0, 0), (.098, .006, 0), .0030, .0024)
        for i in range(5):
            x, l = .030 + .013 * i, .021 - .0028 * i
            for s in (1, -1):
                d = np.minimum(d, cone(q, (x, .0005 * i, 0), (x + .008, s * l + .0005 * i, 0), .0021, .0012))
        tl = polygon(q[:, :2], [(.094, .006), (.122, .026), (.114, .006), (.120, -.014)])
        return np.minimum(d, smax(tl, np.abs(q[:, 2]) - .0022, .0015))
    bone_p = lambda c: dict(col=mix(hexc("#E9DFC4"), hexc("#A08A62"), step(.45, .75, fbm(c.P, 60, 2, 4))), rough=.55)

    # ---- a garfish in the chest pocket
    PK = [(-.156, .952), (-.062, .947), (-.060, .877), (-.084, .860), (-.132, .864), (-.154, .884)]
    PF = [(-.160, .961), (-.058, .956), (-.060, .934), (-.109, .919), (-.158, .939)]
    G0, GN = front(solid, -.104, .950)
    GB = basis(GN, (-.14, 0, 1))

    def gq(P):
        q = (P - G0 - GN * F(.0010)) @ GB
        q[:, 1] -= .20 * np.clip(q[:, 2], 0, None)                                                 # leans out of the pocket, clear of the chest
        return q

    def gar(P):
        q = gq(P)
        z = q[:, 2]
        w = np.interp(z, [-.05, .02, .050, .066, .076], [.0155, .0165, .0150, .0095, .0060]).astype(F)
        d = (np.hypot(q[:, 0] / w, q[:, 1] / (w * .72)) - 1) * w * .72
        d = smax(np.maximum(d, -.022 - z), z - .078, .004)
        d = smin(d, cone(q, (-.0030, 0, .070), (-.0045, 0, .126), .0052, .0012), .004)
        d = smin(d, cone(q, (.0035, 0, .068), (.0095, 0, .116), .0048, .0012), .004)
        return np.minimum(d, sphere(q, (.0005, .0085, .0560), .0066))

    def gar_paint(c):
        q = gq(c.P)
        s = q[:, 0] / .0155
        col = mix(hexc("#D3D8D2"), hexc("#3F7A78"), step(.25, -.35, s + .3 * (vnoise(c.P, 120, 3) - .5)))
        col = mix(col, hexc("#1F3E48"), step(-.45, -.9, s))
        col = mix(col, hexc("#7FB3A6"), bell(s, .05, .10) * .7)
        col = mix(col, hexc("#24484C"), bell(np.hypot(q[:, 0] - .016, q[:, 2] - .040), .017, .0014) * .8 * (q[:, 1] > 0))      # gill
        col = mix(col, col * .55, step(.55, .8, np.abs(np.sin(q[:, 2] * 900)) * np.abs(np.sin(q[:, 0] * 900 + 1))) * (q[:, 2] < .04) * .5)
        e = np.hypot(q[:, 0] - .0005, q[:, 2] - .0560)
        on = (np.abs(norm(q - A(.0005, .0085, .0560)) - .0066) < .002) & (q[:, 1] > .006)
        ec = np.where((e < .0030)[:, None], hexc("#0E0E10"), hexc("#D9B545"))
        ec = np.where((np.hypot(q[:, 0] + .001, q[:, 2] - .0578) < .0011)[:, None], hexc("#FFFFFF"), ec)
        return dict(col=np.where(on[:, None], ec, col), rough=np.where(on, .12, .28).astype(F), metal=np.where(on, 0, .25).astype(F))

    # ---- on the belt: a float on a line, a coil of rope
    B1, N1 = front(under, -.128, .640)
    O1 = B1 + N1 * F(.030) + A(0, 0, -.070)
    line = curve([B1 + N1 * F(.020) + A(.004, 0, .035), B1 + N1 * F(.026) + A(-.004, 0, -.005), O1 + A(0, 0, .036)], 5)
    flt = lambda P: np.minimum(ell(P, tuple(O1), (.0245, .0245, .0270)), np.minimum(cone(P, tuple(O1 + A(0, 0, -.040)), tuple(O1 + A(0, 0, .036)), .0042, .0042), np.minimum.reduce([cone(P, tuple(u), tuple(v), .0017, .0017) for u, v in zip(line, line[1:])])))

    def flt_paint(c):
        q = c.P - O1
        r = norm(q)
        col = np.where((q[:, 2] > .001)[:, None], RED_, hexc("#E3DAC4")) * (.85 + .25 * fbm(c.P, 60, 2, 3))[:, None]
        col = np.where((np.abs(q[:, 2] - .001) < .0022)[:, None], COAL, col)
        col = np.where(((r > .0285))[:, None], hexc("#8A6A44"), col)
        return dict(col=mix(col, hexc("#6A5037"), step(.55, .75, vnoise(c.P, 90, 7)) * .5), rough=.38)
    B2, N2 = front(under, .150, .632)
    RQ = basis(N2)
    rp = []
    for i, (dx, dz, w, h) in enumerate(((0, 0, .034, .052), (.006, -.004, .040, .058), (-.005, -.002, .029, .050))):
        rp.append(np.array([B2 + N2 * F(.018 + .0075 * i) + RQ @ A(dx + w * math.sin(t), 0, -.030 + dz + h * math.cos(t)) for t in np.linspace(0, TAU, 26)], F))
    wrap = np.array([B2 + N2 * F(.024) + RQ @ A(.034 * math.sin(t) * 1.02, .017 * math.cos(t), -.012 + .0055 * t / TAU * 2 - .004) for t in np.linspace(0, TAU * 2.6, 44)], F)
    rope_ = lambda P: np.minimum.reduce([T.cord(P, C, .0062, .017, 3) for C in rp] + [T.cord(P, wrap, .0052, .017, 3)])
    rope_p = lambda c: dict(col=mix(hexc("#7A6238"), hexc("#D9C08C"), np.clip(c.h * 0 + fbm(c.P, (120, 120, 120), 2, 4), 0, 1)), rough=.92)

    # ---- tattoos: a garfish along the left forearm, a hook on the right; a rag tied round the left wrist
    def arm_uv(P, s):
        n = "Left" if s > 0 else "Right"
        a, e, w = J[n + "Arm"], J[n + "ForeArm"], J[n + "Hand"]
        x = P[:, 0] * s
        xs = [a[0] * s, e[0] * s, w[0] * s]
        return x, np.arctan2(P[:, 1] - np.interp(x, xs, [a[1], e[1], w[1]]), P[:, 2] - np.interp(x, xs, [a[2], e[2], w[2]]))

    def needle(U):
        x, y = U[:, 0], U[:, 1] - .004 * np.sin(U[:, 0] * 40)
        w = np.interp(x, [-.070, -.050, .010, .034, .046], [.003, .0075, .0105, .0085, .003]).astype(F)
        bd = np.where((x > -.070) & (x < .046), np.abs(y) - w, 9)
        o = np.abs(np.minimum(bd, polygon(np.stack([x, y], 1), [(-.066, 0), (-.090, .016), (-.082, 0), (-.090, -.016)]))) - .0013
        for s in (1, -1):
            o = np.minimum(o, polyline(np.stack([x, y], 1), [(.044, s * .0022), (.082, s * .0062)])[0] - .0012)
        o = np.minimum(o, np.hypot(x - .034, y - .002) - .0024)
        o = np.minimum(o, np.where((bd < 0) & (x < .022), np.maximum(np.abs((x / .0075) % 1 - .5) * .0075 - .0007, y), 9))
        return np.minimum(o, polygon(np.stack([x, y], 1), [(-.044, .008), (-.030, .010), (-.046, .020)]))

    def hookt(U):
        x, y = U[:, 0], U[:, 1]
        o = np.maximum(np.abs(np.hypot(x - .020, y) - .016) - .0024, .020 - x)
        o = np.minimum(o, np.maximum(np.abs(y - .016) - .0024, np.abs(x + .010) - .030))
        o = np.minimum(o, np.maximum(np.abs(y + .016) - .0022, np.abs(x - .012) - .008))
        o = np.minimum(o, polygon(U, [(.004, -.018), (-.004, -.016), (.010, -.008)]))
        return np.minimum(o, np.abs(np.hypot(x + .045, y - .016) - .005) - .0019)

    def ink(P):
        i = np.zeros(len(P), F)
        for s, fn, x0, v0 in ((1, needle, .600, -.022), (-1, hookt, .600, -.020)):
            m = np.where((P[:, 0] * s > .43) & (X(P) < .73))[0]
            if len(m):
                x, a = arm_uv(P[m], s)
                i[m] = step(.0008, -.0008, fn(np.stack([x - x0, a * .055 - v0], 1).astype(F)))
        return i
    WX, WW = .7080, .0230

    def rag(P):
        d, u = tape(P, WX, WW, 1, 2)
        return d + .0015 * (vnoise(P, 60, 4) - .5), u

    def skin_extra(c, r):
        P = c.P
        col = mix(r["col"], INK, ink(P) * (.74 + .24 * vnoise(P, 90, 6)) * .78)
        q = axes(P)
        tip = bell(norm(q - A(-.002, -.066, -.010)), 0, .034)
        col = mix(col, col * A(1.04, .78, .72), tip * .5)
        d, u = rag(P)
        on = step(.0010, -.0010, d)
        x = X(P) - WX
        lay = np.abs(((x + .20 * u) / .0150) % 1 - .5)
        w = cloth(c, hexc("#CDBE9E"), hexc("#EFE5CB"), hexc("#7E6E4E"), 9)
        w = mix(w, hexc("#5E4E36"), step(.40, .49, lay) * .75)
        w = mix(w, hexc("#8E2F22"), step(.55, .75, fbm(P, 34, 3, 21)) * .35)
        col = mix(col, SK * A(.50, .36, .30), bell(d, .003, .003) * .6)
        c.skin = c.skin * (1 - on)
        return dict(col=mix(col, w, on), rough=mix(np.broadcast_to(r["rough"], (len(P),)), F(.9), on))
    rag_h = lambda P: .0024 * step(.5, .0, np.abs(((X(P) - WX + .20 * rag(P)[1]) / .0150) % 1 - .5)) * step(.0010, -.0010, rag(P)[0])

    col0 = collar(solid, (.102, .112), ((.046, 1.216), (.104, 1.202), (.152, 1.122), (.112, 1.074), (.078, 1.094), (.056, 1.135)), 1.184, .042, tip=-.05)
    coll = lambda P: smax(col0(P), np.where(P[:, 1] > .06, X(P) - .132 - .45 * (1.170 - P[:, 2]), -1).astype(F), .010)
    # ================================================================ parts
    CARD = Card(ch, solid, .106, .930, .0125, roll=5)
    ch.carrier(lambda P: b.solid(P), ((-.66, -.40, .10), (.66, .40, 1.38)), 12, bone_mix=follow_card(CARD.C))
    f.parts(ch, f.paint(SK, nred=.85, nc=tuple(NT + A(0, -.028, 0)), blush=.34, shadow=.42, beard_line=1.43, lid_col=hexc("#8E5648"), lid_a=.5, extra=head_extra, red=hexc("#BE4632")), hexc("#5A3A22"),
            (brow, BR[1]), hair_paint(HB_ * .8, HB_LT * .8, 3), (.0, -1, .0), veins=.6, tris=4600)
    for p in ch.parts:
        if p.name == "head":
            p.box = ((-.30, -.36, 1.22), (.30, .27, 1.80))
    ch.add(Part("hair", hair, ((-.25, -.16, 1.36), (.25, .29, 1.70)), HL.paint(HB_, HB_LT, 1, .60), 3200, HL.detail(hmass, huv), "Head", .0034, uv=1.1, shade=.7))
    ch.add(Part("cap", cap, ((-.24, -.30, 1.55), (.24, .24, 1.83)), cap_paint, 2600, cap_det, "Head", .0036, smooth=2, uv=1.2))
    many(ch, "lure", LURE + [(studs_, lambda c: T.metal(c, hexc("#A98A55"), hexc("#4E3A1E"), hexc("#E9D3A0"), 2, .4))], ((-.24, -.24, 1.58), (.30, .06, 1.80)), 1100, "Head", .0021, cast=False, hide=False, uv=1.4)
    many(ch, "bone", [(bone, bone_p)], (tuple(M0 - .15), tuple(M0 + .15)), 700, "Head", .0019, cast=False, hide=False, uv=1.4)
    neck_part(ch, b, SK, 600, z=(1.10, 1.36))
    ch.add(Part("vest", vest, ((-.18, -.20, .89), (.18, .18, 1.21)), vest_paint, 1100, lambda P: twill(P, .7), None, .0045, smooth=4))
    ch.add(Part("suit", suit, ((-.45, -.26, .64), (.45, .30, 1.27)), suit_paint, 5200, suit_det, None, .0046, smooth=4, uv=1.1))
    ch.add(Part("collar", coll, ((-.24, -.24, .98), (.24, .28, 1.28)),
                lambda c: dict(col=mix(suit_paint(c)["col"], OR_DK * .9, 0), rough=.87), 850, lambda P: twill(P), None, .0040, smooth=4, uv=1.1))
    ze = lambda z: np.maximum(edge(z), .0025)
    zf, zp = zipper(solid, ze, .70, 1.10)
    P0, PN = front(solid, 0, .990)
    PB = basis(PN)
    pull = lambda P: (lambda q: np.minimum(box(q, (0, .002, .004), (.0095, .0060, .0110), .004), np.maximum(box(q, (.002, .006, -.026), (.0080, .0024, .0200), .003), .0045 - np.hypot(q[:, 0] - .002, q[:, 2] + .038))))((P - P0 - PN * F(.004)) @ PB)
    many(ch, "zipper", [(zf, zp), (pull, lambda c: T.metal(c, hexc("#A98A55"), hexc("#4E3A1E"), hexc("#E9D3A0"), 2, .4))], ((-.12, -.30, .69), (.12, .02, 1.11)), 620, None, .0026, uv=1.0, hide=False, cast=False)
    many(ch, "pocket", pocket(solid, PK, PF, bulge=.008, seed=5), ((-.20, -.28, .84), (-.04, .0, .99)), 650, None, .0030, cast=False, uv=1.3)
    many(ch, "fish", [(gar, gar_paint)], (tuple(G0 - A(.07, .08, .08)), tuple(G0 + A(.07, .05, .18))), 650, "Spine1", .0020, cast=False, hide=False, uv=1.5)
    belt_p = lambda c: dict(col=mix(mix(leather(c, hexc("#33221A"), hexc("#8A6442"), 3), hexc("#C9A66B"), stitches(np.abs(c.P[:, 2] - BZ(c.P)) - .021, np.arctan2(c.P[:, 0], -c.P[:, 1]) * .2, .0105, .0014) * .8),
                                    hexc("#0E0906"), step(.0050, .0038, np.hypot((X(c.P) - .070) % .024 - .012, c.P[:, 2] - BZ(c.P))) * (c.P[:, 1] < -.03) * (X(c.P) < .166) * (X(c.P) > .070)), rough=.5)
    many(ch, "belt", [(belt, belt_p), (buckle, metal), (loops, suit_paint)], ((-.26, -.26, .59), (.26, .30, .78)), 1300, None, .0036, smooth=5, uv=1.0)
    many(ch, "beltbits", [(flt, flt_paint), (rope_, rope_p)], ((-.26, -.30, .46), (.27, .06, .72)), 1900, "Hips", .0024, cast=False, hide=False, uv=1.2)
    ch.add(Part("pants", pants, ((-.29, -.22, .15), (.29, .28, .71)), pants_paint, 2700, pants_det, None, .0050, smooth=4, uv=.95))
    sock = lambda P: smax(np.hypot(X(P) - .163, P[:, 1] - .094) - .062 - .0025 * np.sin(P[:, 2] * 420) - crumple(P, .004, 1, (8, 8, 30), 6), np.abs(P[:, 2] - .165) - .050, .006)
    ch.add(Part("sock", sock, ((-.26, .0, .10), (.26, .19, .22)), lambda c: dict(col=grime(mix(cloth(c, hexc("#C9BD9F"), hexc("#E9DFC6"), hexc("#7E7156"), 3), hexc("#8E3328"), step(-.1, .1, np.sin(c.P[:, 2] * TAU / .030))), c, np.full(len(c.P), .3, F)), rough=.92),
                500, None, None, .0045, carry=False, uv=.8))
    boot_part(ch, work_boot(hexc("#2D2725"), hexc("#83705C"), hexc("#3B322B"), clean=.12, lace=hexc("#B9A47C")), w=.072, l=.170, shaft=.084, top=.160)
    real_arms(ch, b, SK, None, lambda c: dict(col=np.zeros((len(c.P), 3), F), rough=F(.8), metal=F(0)), skin_extra,
              lambda P: rag_h(P) - .0009 * bell(norm(axes(P) - A(-.002, -.066, -.010)), 0, .034) * np.abs(np.sin(axes(P)[:, 0] / .0062 * math.pi)) ** 6, lambda P: 0 * P[:, 0],
              lambda P: .0045 * step(.003, -.002, rag(P)[0]), xc=-1., x0=-2., shape=arm, dx=(.133, .078), hairy=.30)
    flatten_collapsed(ch)
    return ch


if __name__ == "__main__":
    opt = {a.split("=")[0]: a.split("=")[1] for a in T.ARGS if "=" in a}
    ch = zargana()
    ch.build(tex=int(opt.get("tex", 1024)), clay="clay" in T.ARGS, reuse="paint" in T.ARGS, only=opt["only"].split(",") if "only" in opt else None)
    print("[G63] tris", ch.tris)

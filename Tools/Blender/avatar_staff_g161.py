"""
G-161: what guards and traders wear on the body (they are never offered to players: npc = True), in their own colours. Designs: the approved G-50/G-54/G-125 people;
kit and rules: avatar_kit_g161.py (read its head first).
  blender -b --factory-startup -P Tools/Blender/avatar_staff_g161.py -- <names or all> [clay] [paint] [tex=512]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avatar_kit_g161 import *  # noqa: E402,F403
from avatar_prison_g161 import belt_items, rolled, s_ax  # noqa: E402
from build_traders_b_g50 import star  # noqa: E402
import build_keeper_g125 as B125  # noqa: E402
from build_guards_g54 import Frame, STITCH, baton_items, board_items, boots_p, cuff_items, fan, key_items, pouch_items, radio_items, rumple, stitched_leather, tint  # noqa: E402

stick = B125.stick
cloth, grime, metal, leather, sheet = T.cloth, T.grime, T.metal, T.leather, T.sheet
STEEL_ = T.STEEL
ELB = .463                                                                                          # |x| of the elbow


def sane(av):
    """Now and then Blender unwraps one chart into something metres long, and everything else on the sheet is pressed to nothing. A chart much longer on the sheet than on the body is laid flat anew,
    seen from its own front."""
    old_uv, old = av._uv, av._pack

    def uv(ob, *a, **k):
        av._ob = ob
        return old_uv(ob, *a, **k)

    def pack(out, *a, **k):
        me = av._ob.data
        co, fv = np.empty(len(me.vertices) * 3, F), np.empty(len(me.loops), np.int32)
        me.vertices.foreach_get("co", co)
        me.loops.foreach_get("vertex_index", fv)
        co, fv = co.reshape(-1, 3), fv.reshape(-1, 3)
        for t, q in out:
            p = co[fv[t]].reshape(-1, 3)
            e, e3 = float(np.ptp(q.reshape(-1, 2), 0).max()), float(norm(np.ptp(p, 0)[None])[0])
            if e > 2.6 * e3 + .01:
                p = p - p.mean(0)
                ax = np.linalg.svd(p.T @ p)[0].astype(F)
                w = (p @ ax).reshape(-1, 3, 3)
                back = np.cross(w[:, 1] - w[:, 0], w[:, 2] - w[:, 0])[:, 2] < 0
                w[back, :, 0] = w[..., 0].max() * 2 + .006 - w[back, :, 0]                          # its other side lies beside it, not under it
                q[:] = w[..., :2]
                print("[G161] chart of %d triangles: %.2f m on the sheet, %.2f m on the body, laid flat anew" % (len(t), e, e3), flush=True)
        return old(out, *a, **k)
    av._uv, av._pack = uv, pack


def calmer(av, lo=.045):
    """Bones that hardly count at a point let go of it. Without this a trace of the arm at the side of the belly, kept at one vertex and
    dropped at the next (four bones per vertex), tears small slits in the cloth when the arms hang."""
    old = av._weights

    def f(p, V, T_):
        W = old(p, V, T_)
        if p.name in ("a", "carrier"):
            return W
        W = np.maximum(W - F(lo), 0)
        return W / W.sum(1, keepdims=True)
    av._weights = f


# ================================================================================================ shared: the arm, sleeves
def arm_a(P):
    """Angle round the arm: 0 on top, + towards the back."""
    q = base.axes(P)
    return np.arctan2(-q[:, 1], q[:, 2])


def sleeve_folds(P, amp=1.0, seed=0, end=.655):
    """Creases out of the inner elbow, hanging ones on the upper arm, cloth pushed together over the wrist or the roll; both arms differ."""
    h, x = np.zeros(len(P), F), X(P)
    for s in (1, -1):
        m = (P[:, 0] * s > .24) & (P[:, 2] > .90)
        if not m.any():
            continue
        k, i = .5 + .5 * s, -math.pi / 2
        items = [(ELB - .004 * k, .020, i, .0085, .0100), (ELB - .027, -.050, i + .2, .0075, .0105), (ELB + .028, .060 - .012 * k, i - .1, .0070, .0100), (ELB - .058 + .006 * k, -.075, i - .3, .0055, .0110),
                 (.300, .050, 2.2 - .5 * k, .0060, .0125), (.352 - .012 * k, -.040, .5 + .4 * k, .0050, .0125), (end - .066, .022, 1.2 - 1.6 * k, .0050, .0095), (end - .036, -.016, -1.9 + 1.2 * k, .0055, .0080)]
        h[m] = T.wraps(P[m], arm_a(P[m]), x[m], items, seed + (3 if s > 0 else 11)) * step(.25, .30, x[m])
    return h * F(amp)


def cuffed(P, xc, half=.034, lift=.0215):
    """A long sleeve rolled up over the forearm: two thick turns round |x| = xc."""
    a, x = base.arm(P), X(P) - F(xc) + .02 * P[:, 1]
    w = .005 * (vnoise(P, 22, 5) - .5)
    o = smax(np.abs(a - lift - w) - .0110, np.abs(x + .006 * (vnoise(P, 9, 6) - .5)) - half, .014)
    return smin(o, smax(np.abs(a - lift - .0075 - w) - .0090, np.abs(x + half * .42) - half * .48, .009), .003)


def shirt_folds(P, seed=0, waist=1.0):
    """Folds every tucked shirt has: bloused over the belt, armpits, back."""
    x, z = X(P), P[:, 2]
    f = crumple(P, .0110 * waist, bell(z, .762, .045) * (x < .34), (6, 6, 20), 3 + seed, rotm(0, 12, 0))
    f = f + crumple(P, .0055, step(.13, .20, x) * step(.88, .96, z) * step(.27, .21, x), (7, 7, 15), 9 + seed, rotm(0, 38, 0))
    f = f + .0060 * fan(mx(P), (.262, .10, .945), (0, 2), 8, .075, 9 + seed) * (x < .30)
    return f + .0060 * rumple(P, (5, 5, 11), 21 + seed) * step(.10, .18, P[:, 1]) * step(.72, .80, z) * (x < .26)


def tucked(calm, folds, roll, xc, open_=None):
    """A shirt out of its smooth volume: folds, sleeves up to |x| = xc ending in `roll`, a hole for the neck; hollow only where one can look in."""
    def f(P):
        z, x = P[:, 2], X(P)
        d = calm(P) - F(.003) - folds(P)
        d = smax(smax(d, x - xc, .006), .668 - z, .006)
        d = np.maximum(d, -np.maximum(base.arm(P) - F(.0045), xc - .045 - x))
        d = smax(d, -np.maximum(base.neck(P) - F(.0085), 1.105 - z), .003)
        if open_ is not None:
            d = open_(P, d)
        return smin(d, roll(P), .004)
    return f


def shirt_seams(placket=.019, creases=.085, yoke=1.030, hole=.232):
    return Seams(lambda P: (np.where((X(P) > .16) & (X(P) < .32) & (P[:, 2] > .69) & (P[:, 2] < .95), P[:, 1] - .070, 9).astype(F), P[:, 2]),
                 lambda P: (np.where((P[:, 1] < .02) & (P[:, 2] > .69) & (P[:, 2] < 1.10), X(P) - placket, 9).astype(F), P[:, 2]),
                 lambda P: (np.where((P[:, 2] > np.where(P[:, 1] < .10, 1.030, .985)) & (X(P) > .16), X(P) - hole - .16 * (P[:, 2] - 1.04), 9).astype(F), P[:, 1] + P[:, 2]),
                 lambda P: (np.where((P[:, 1] > .1) & (X(P) < .22), P[:, 2] - yoke - .010 * np.cos(P[:, 0] * 14), 9).astype(F), P[:, 0]),
                 lambda P: (np.where((P[:, 1] > .1) & (P[:, 2] < yoke) & (P[:, 2] > .69), X(P) - creases, 9).astype(F), P[:, 2]))


def pad_paint(cols, d_, off=.0065, rough=.84):
    """Sewn-on pieces: a stitch line inside the edge, dark at the edge. cols: cloth, light, dark, thread."""
    B, LT, DK, TH = cols

    def f(c):
        P, d = c.P, d_(c.P)
        col = cloth(c, B * 1.03, LT, DK, 5, 1.6)
        col = mix(col, TH, stitches(d + off, P[:, 0] + P[:, 2], .0092, .0012) * .85)
        return dict(col=grime(mix(col, DK, step(-.0026, -.0004, d) * .45), c, np.full(len(P), .06, F)), rough=rough)
    return f


def shirt_collar(calm, pts, r=(.091, .097), zc=1.172, hw=.029, lift=.0095, half=.0062):
    """Turned-down collar round a closed neck. -> (sdf, its outline)"""
    f = collar(calm, r, pts, zc, hw, by=.05, lift=lift, half=half)
    s = lambda P: smax(f(P), np.where(P[:, 1] > .05, X(P) - .165, -1).astype(F), .012)

    def d(P):
        return np.where(P[:, 1] < .05, polygon(mx(P)[:, [0, 2]], pts), np.maximum(np.abs(P[:, 2] - zc) - hw, X(P) - .165)).astype(F)
    return s, d


def nk(P, r0=.093, r1=.124):
    """< 0 inside the round hole for the neck, lower in front."""
    return cone(P, (0, .086, 1.070), (0, .062, 1.40), r0, r1)


def tie_on(calm, z0, z1, w=(.005, .040, .033, .019, .024), th=.0150, skew=0.):
    """A tie from the collar (z1) to its tip (z0) with its knot."""
    Z = [z0, z0 + .040, z0 + .19, z1 - .030, z1 + .014]
    wd = lambda z: np.interp(z, Z, w).astype(F)
    t = lambda P: smax(calm(P) - F(th) - .0045 * bell(P[:, 0], 0, .014), np.maximum(np.maximum(np.abs(P[:, 0] - skew * step(z1, z0, P[:, 2])) - wd(P[:, 2]), np.maximum(P[:, 2] - z1, z0 - P[:, 2])), P[:, 1]), .006)
    kp, kn = front(calm, 0, z1 - .004)
    knot = lambda P: smin(t(P), smax(ell(P, kp + kn * F(.010), (.030, .021, .027)), np.abs(P[:, 0]) - .009 - .55 * np.clip(P[:, 2] - kp[2] + .028, 0, 1), .008), .005)
    return knot


def striped_tie(b, lt, dk, st, pitch=.040, w=(.30, .22), a=.75, seed=5):
    def p(c):
        s = np.abs(((c.P[:, 2] + c.P[:, 0] * .8) / pitch) % 1 - .5)
        return dict(col=mix(cloth(c, b, lt, dk, seed), st, step(w[0], w[1], s) * a), rough=.52)
    return p


def on(sdf, x, z):
    """Point and normal on the front of a volume."""
    return front(sdf, x, z, -.6, .06)


def pins(av, name, items, tris, vox=.0023, **kw):
    """Buttons and other small metal lying on the cloth: [(sdf, paint)], box round all of them given by the points."""
    pts = kw.pop("pts")
    lo, hi = np.min(pts, 0) - .03, np.max(pts, 0) + .03
    T.many(av, name, items, (tuple(lo), tuple(hi)), tris, kw.pop("bone", None), vox, **dict(dict(cast=False, hide=False, uv=1.3), **kw))


def scaled(items, k):
    """The same small things, k times as big, in their frame."""
    return [((lambda q, f=f: f(q / F(k)) * F(k)), (lambda c, q, g=g: g(c, q / F(k)))) for f, g in items]


def gear(av, name, items, at, lo, hi, tris, k=.86, lift=.0145, **kw):
    """Something that hangs on the belt. at: (x, y) of the place; it rides on the hips as one piece."""
    fr = Frame(lambda P: base.under(P) - F(lift), at[0], at[1], base.belt_z, True)
    fr.hang(av, name, scaled(items, k), tuple(v * k for v in lo), tuple(v * k for v in hi), tris, **kw)
    return fr


# ================================================================================================ shared: trousers
def trousers(hem=(.128, .080), folds=1.0, crease=0., seed=0, wide=(.066, .074, .089, .092), knee=1.0, turn=0.):
    """Long trousers that fall over the boots. hem: its height in front and behind."""
    TUBE = [(.146, .074, .36), (.152, .092, .25), (.164, .104, .165), (.167, .106, .08)]
    tube = lambda q, r=0.: chain(q, TUBE, [w + r for w in wide], .02)
    ang = lambda P: np.arctan2(X(P) - .158, -(P[:, 1] - .095))

    def low(P):
        return hem[1] + (hem[0] - hem[1]) * step(.12, .02, P[:, 1]) + .005 * np.sin(ang(P) * 2 + P[:, 0] * 6)

    def f(P):
        q, z = mx(P), P[:, 2]
        a, s_ = ang(P), (P[:, 0] > 0) * 7.
        d = smin(base.under(P) + F(.006) * step(.625, .650, z), smax(tube(q), z - .40, .05), .030)
        lo = step(.300, .190, z) * step(hem[1] + turn, hem[1] + turn + .05, z)
        h = .0115 * lo * (.5 + .5 * np.sin(TAU * (z / .056 + .55 * np.sin(a + .8 + s_) + 1.3 * vnoise(P, 9, 3 + seed) + s_))) ** 1.3 * (.35 + .9 * vnoise(P, 14, 8 + seed))
        h = h + .0080 * lo * rumple(q, (9, 9, 19), 27 + seed, 2.)
        h = h * F(folds) + crumple(P, .0095 * knee, bell(z, .400, .060), (7, 7, 21), 7 + seed) + crumple(P, .0070, bell(z, .545, .045) * step(.27, .06, X(P)), (9, 9, 16), 11 + seed, rotm(0, 35, 0))
        cr = crease * bell(X(P), .146, .0065) * step(.60, .52, z) * step(.06, 0, P[:, 1]) * step(.17, .24, z)
        d = smax(smax(d - h - cr, low(P) - z, .007), z - .715, .006)
        if turn:                                                                                    # turned up
            d = smin(d, smax(tube(q, .0085) - .005 * (vnoise(q, 17, 3) - .5), np.abs(z - low(P) - turn * .5) - turn * .5, .010), .003)
        return np.maximum(d, -np.maximum(tube(q, -.0085), z - .185))
    return f, low, ang


def trouser_seams(low, ang, z1=.64):
    """Outer and inner seam, crotch, slanted pockets, hem."""
    return Seams(side_seam(.16, z1), lambda P: (np.where((P[:, 2] < .64) & (X(P) < .05) & (np.abs(P[:, 1] - .07) > .06), P[:, 0], 9).astype(F), P[:, 2]),
                 path_xz([(.118, .640), (.212, .545)], -1, True),
                 lambda P: (np.where((P[:, 1] > .10) & (P[:, 2] > .54), np.maximum(np.abs(X(P) - .105) - .040, np.abs(P[:, 2] - .605) - .0040), 9).astype(F), P[:, 0]))


def trouser_paint(cols, seams, low, ang, side=None, seed=4, thread=.85, dust=hexc("#7A6038"), knees=.30, crease=False, rough=.86, more=None, turn=0., base_col=None):
    B, LT, DK, TH = cols

    def p(c):
        P, z, x = c.P, c.P[:, 2], X(c.P)
        col = seams.paint(base_col(c) if base_col else cloth(c, B, LT, DK, seed, 1.2), c, DK, TH)
        col = mix(col, TH, stitches(z - low(P) - .020, ang(P) * .09, .0095, .0011) * .6 * thread)
        if turn:
            t = z - low(P) - turn
            col = mix(col, LT, step(.002, -.002, t) * .28)
            col = mix(mix(col, DK, bell(t, .0015, .0022) * .7), TH, stitches(t + .008, ang(P) * .09, .0095, .0012) * .7 * thread)
        if crease:
            col = mix(col, LT, bell(x, .146, .0040) * step(.0, -.02, P[:, 1]) * step(.60, .52, z) * step(.17, .24, z) * .45)
        col = mix(col, LT, bell(np.hypot(x - .145, (z - .375) * .8), 0, .045) * step(.05, .0, P[:, 1]) * step(.3, .6, vnoise(P, 60, 3)) * knees)
        r = dict(col=col, rough=np.full(len(P), rough, F))
        if side:
            r = side(c, np.where((x > .17) & (z < .66), np.abs(P[:, 1] - .075 - .02 * np.sin(z * 9)), 9).astype(F), r)
        if more:
            r = more(c, r)
        g = step(.26, .08, z) * .45 + .05 + .20 * step(.62, .84, vnoise(P, 8, 31)) * step(.55, .30, z)
        return dict(r, col=grime(r["col"], c, g, dust))
    return p


def trousers_part(av, sdf, paint, seams, low, ang, tris=2700, det=None):
    d = lambda P: twill(P) + seams.detail(P) + .0009 * stitches(P[:, 2] - low(P) - .020, ang(P) * .09, .0095) + (det(P) if det else 0)
    av.add(Part("pants", sdf, ((-.31, -.21, .05), (.31, .33, .73)), paint, tris, d, None, .0050, smooth=4, uv=.95))


def belt(av, tris=900, **kw):
    T.many(av, "belt", belt_items(**kw), ((-.33, -.23, .60), (.33, .34, .75)), tris, None, .0040, smooth=5, uv=1.0)


GOLD_C = (hexc("#C9962F"), hexc("#6B4712"), hexc("#FFE79A"))


# ================================================================================================ guard 1: the sergeant
KH, KH_LT, KH_DK = hexc("#A88C50"), hexc("#D2B878"), hexc("#5E4A26")
OL, OL_LT, OL_DK = hexc("#4B5230"), hexc("#7D8656"), hexc("#262A17")


def shoulder_straps(calm, x0=.112, x1=.236, w=.027, lift=.0085, half=.0062):
    """Epaulettes: outline and sheet."""
    reg = lambda P: np.maximum(np.maximum(np.abs(P[:, 1] - .108) - w + .010 * step(x0 + .030, x0, X(P)), 1.06 - P[:, 2]), np.maximum(x0 - X(P), X(P) - x1)).astype(F)
    return sheet(calm, reg, lift, half, .005), reg


def up_on(sdf, x, y, z0=1.02, z1=1.24):
    """Point and normal on the top of a volume."""
    p = np.stack([np.full(400, x), np.full(400, y), np.linspace(z1, z0, 400)], 1).astype(F)
    i = np.where(sdf(p) < 0)[0][0]
    return p[i], grad(sdf, p[i][None], .004)[0]


def breast_pockets(calm, cx, cz, w=.049, h=.056):
    """[pocket, pleat, flap] and their outlines, mirrored."""
    PK_ = [(-w, h * .70), (w, h * .70), (w * .97, -h * .80), (w * .68, -h), (-w * .68, -h), (-w * .97, -h * .80)]
    FL = [(-w - .005, h * .86), (w + .005, h * .86), (w + .005, h * .30), (0, -h * .10), (-w - .005, h * .30)]
    U = lambda P: np.stack([X(P) - cx, P[:, 2] - cz], 1)
    dp, df = (lambda P: polygon(U(P), PK_).astype(F)), (lambda P: polygon(U(P), FL).astype(F))
    fr = lambda P, d: np.maximum(d, P[:, 1] - .05)
    pk = sheet(calm, lambda P: fr(P, dp(P)), .0070, .0055, .004)
    pl_d = lambda P: np.maximum(np.abs(U(P)[:, 0]) - .011, np.maximum(U(P)[:, 1] - h * .5, -h * .97 - U(P)[:, 1])).astype(F)
    pl = sheet(calm, lambda P: fr(P, pl_d(P)), .0112, .0030, .003)
    fl = lambda P: smax(np.abs(calm(P) - F(.0142) - .005 * step(.02, -.01, U(P)[:, 1])) - F(.0040), fr(P, df(P)), .004)
    return (pk, pl, fl), (dp, pl_d, df)


def chevrons(P):
    """< 0 on the three stripes of each upper arm (its outside, which is up in this pose)."""
    q = base.axes(P)
    t = q[:, 0] + ELB - .300 - .60 * np.abs(q[:, 1])
    st = np.maximum(np.maximum(np.abs((t / .0205) % 1 - .5) * .0205 - .0066, np.maximum(-t, t - .0615)), np.abs(q[:, 1]) - .040)
    return np.where((q[:, 2] > .02) & (X(P) > .26), st, 9).astype(F)


def star_badge(q):
    r, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
    d = smax((r - .036 * (1 + .20 * np.cos(a * 6))) * .8, np.abs(q[:, 1]) - .0062 + .06 * r, .002)
    d = np.minimum(d, np.minimum.reduce([sphere(q, (.0425 * math.sin(i * TAU / 6), 0, .0425 * math.cos(i * TAU / 6)), .0052) for i in range(6)]))
    d = np.minimum(d, smax(np.abs(r - .0185) - .0016, np.abs(q[:, 1]) - .0078, .001))
    return np.minimum(d, ell(q, (0, .004, 0), (.0150, .0062, .0150)))


def star_paint(c, q):
    m = metal(c, GOLD, GOLD_DK, GOLD_LT, 4)
    r, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
    en = step(.0160, .0150, r) * (q[:, 1] > .003)
    s_ = step(.0008, -.0004, r - .0085 * (1 + .42 * np.cos(a * 5))) * en
    return dict(col=mix(mix(m["col"], hexc("#20407A"), en), hexc("#FFF3C4"), s_), rough=m["rough"], metal=.9 * (1 - en))


RIB = [("#8E2A26", "#F0E6CC", "#8E2A26"), ("#20407A", "#E5AE3A", "#20407A"), ("#2E5A34", "#F0E6CC", "#B8322A")]


def ribbon_paint(c, q):
    i = np.clip(np.floor((q[:, 0] + .0405) / .027), 0, 2).astype(int)
    u = ((q[:, 0] + .0405) / .027) % 1
    C = np.array([[hexc(k) for k in r] for r in RIB])
    col = C[i, np.where(np.abs(u - .5) < .14, 1, np.where(u < .5, 0, 2))].astype(F) * (.86 + .14 * np.sin(q[:, 2] * 2600))[:, None]
    return dict(col=mix(col, hexc("#1A1410"), step(.44, .48, np.abs(u - .5))), rough=.8)


def plate_paint(c, q):
    """A name plate with two engraved squiggles, no letters."""
    m = metal(c, GOLD, GOLD_DK, GOLD_LT, 4)
    in_ = (np.abs(q[:, 0]) < .0365) & (np.abs(q[:, 2]) < .0085) & (q[:, 1] > .002)
    sc = np.minimum(np.abs(q[:, 2] - .0030 - .0016 * np.sin(q[:, 0] * 520) * np.sin(q[:, 0] * 190 + 1)), np.abs(q[:, 2] + .0035 - .0010 * np.sin(q[:, 0] * 430 + 2)) + 9 * (q[:, 0] > .012))
    col = mix(hexc("#1E1C1B"), hexc("#F4EBCB"), step(.0012, .0006, sc) * (np.abs(q[:, 0]) < .031))
    return dict(col=np.where(in_[:, None], col, m["col"]), rough=.35, metal=np.where(in_, 0, .85).astype(F))


def top_guardranger():
    """Khaki shirt with rolled sleeves, a sergeant's stripes, tie, star badge, ribbons, whistle on a cord."""
    av = Avatar("Top_GuardRanger", 2048)
    av.title, av.npc = "Çavuş Gömleği", True
    calmer(av)
    CK = (KH, KH_LT, KH_DK, STITCH)
    XC = .520
    calm = lambda P: smin(smin(base.torso(P), base.long_sleeve(P, .0125, 9.), .040), base.legs(P), .035)
    roll = lambda P: cuffed(P, XC)

    def folds(P):
        return shirt_folds(P) + sleeve_folds(P, 1.5, 3, XC - .02) + F(.0022) * step(.0195, .0175, X(P)) * (P[:, 1] < 0)
    shirt = tucked(calm, folds, roll, XC)
    SEAM = shirt_seams()

    def paint(c):
        P, z = c.P, c.P[:, 2]
        q, x = mx(P), X(P)
        col = SEAM.paint(cloth(c, KH, KH_LT, KH_DK, 3, 1.2), c, KH_DK, STITCH)
        cv = chevrons(P)
        col = mix(col, OL_DK, step(.0045, .0030, cv))
        col = mix(col, mix(hexc("#D9A62E"), hexc("#F6D469"), step(.3, .7, .5 + .5 * np.sin((P[:, 0] + P[:, 1]) * 1400))), step(.0008, -.0008, cv))
        w = (roll(P) < .003) * (z > .93)
        col = mix(col, KH_LT, w * .28)
        col = mix(col, STITCH, stitches(np.abs(x - XC + .02 * P[:, 1]) - .024, arm_a(P) * .075, .0095, .0012) * w * .8)
        sw = bell(norm(q - A(.235, .10, .945)), 0, .060) * .9 + bell(P[:, 0], 0, .060) * bell(z, .95, .12) * (P[:, 1] > .1) * .8
        col = mix(col, KH_DK, np.clip(sw * step(.20, .45, fbm(P, 18, 3, 7) + .12), 0, 1) * .55)
        return dict(col=grime(col, c, .05 + .20 * step(.62, .84, vnoise(P, 7, 31))), rough=.84)

    def det(P):
        cv = chevrons(P)
        return twill(P) + SEAM.detail(P) + .0012 * step(.0045, .0030, cv) + .0012 * step(.0008, -.0008, cv)
    av.add(Part("shirt", shirt, ((-.57, -.25, .65), (.57, .34, 1.20)), paint, 4300, det, None, .0048, smooth=4, uv=1.1))

    (pk, pl, fl), (dp, dl, df) = breast_pockets(calm, .124, .915)
    ep, de = shoulder_straps(calm)
    colr, dc = shirt_collar(calm, [(.008, 1.122), (.024, 1.166), (.064, 1.196), (.120, 1.196), (.156, 1.130), (.126, 1.020), (.046, 1.066)])
    T.many(av, "pads", [(pk, pad_paint(CK, dp)), (pl, pad_paint(CK, dl)), (fl, pad_paint(CK, df)), (ep, pad_paint(CK, de))], ((-.25, -.22, .84), (.25, .16, 1.19)), 1250, None, .0036, cast=False, uv=1.2,
           detail=lambda P: twill(P, .7))
    av.add(Part("collar", colr, ((-.20, -.16, .99), (.20, .30, 1.24)), pad_paint(CK, dc), 800, lambda P: twill(P, .7) + .0008 * stitches(dc(P) + .0065, P[:, 0] + P[:, 2], .0092), None, .0038, uv=1.1))
    tie = tie_on(calm, .742, 1.104)
    av.add(Part("tie", tie, ((-.06, -.26, .72), (.06, .02, 1.15)), striped_tie(hexc("#2E3520"), hexc("#5D6A40"), hexc("#14180D"), hexc("#8A3220")), 420, lambda P: .0005 * np.sin((P[:, 0] - P[:, 2]) * 1500) + .0012 * rumple(P, (30, 30, 10), 3),
                None, .0036, cast=False, uv=1.2))
    small, pts = [], []
    for s in (1, -1):
        for (p, n), r in ((on(fl, s * .124, .921), .0090), (on(colr, s * .116, 1.050), .0105), (up_on(ep, s * .130, .108), .0090)):
            small.append((lambda P, p=p, n=n, r=r: T.button(P, p + n * F(.001), n, r, .0042), metal))
            pts.append(p)
    tc, tn = on(tie, 0, .905)
    TB = T.basis(tn)
    small.append((lambda P: box(P, tc + tn * F(.001), (.040, .0042, .0058), .002, TB), metal))
    pins(av, "brass", small, 460, pts=pts + [tc - A(.02, 0, 0), tc + A(.02, 0, 0)])
    Frame(calm, .126, -.14, .998, False, .03, .008).hang(av, "badge", scaled([(star_badge, star_paint)], .92), (-.050, -.012, -.050), (.050, .022, .050), 420, bone=None, vox=.0021, uv=1.5)
    Frame(calm, -.126, -.14, .990, False, .03, .006).hang(av, "plate", [(lambda q: box(q, (0, .002, -.002), (.041, .0045, .0125), .002), plate_paint), (lambda q: box(q, (0, .002, .023), (.0405, .0045, .0085), .001), ribbon_paint)],
                                                          (-.05, -.01, -.02), (.05, .015, .038), 170, bone=None, vox=.0023, uv=1.6)
    # whistle on a plaited cord
    CP = [on(calm, x, z)[0] + A(0, -.010 - .012 * (x < .05), 0) for x, z in ((.098, 1.070), (.092, 1.020), (.076, .965), (.054, .910), (.030, .868))]
    WH = on(tie, -.004, .842)[0] + A(0, -.012, 0)
    WC = curve([*[tuple(p) for p in CP], tuple(WH + A(.004, .004, .022))], 4)
    cw = lambda P: chain(mx(P), WC, [.0046] * len(WC)) - .0008 * np.sin((P[:, 2] + X(P) * .6) * 900)

    def whistle(P):
        w = (P - WH) @ rotm(0, 24, 0)
        b = np.maximum(np.hypot(w[:, 0], w[:, 2]) - .0185, np.abs(w[:, 1]) - .0115)
        b = smin(b, box(w, (.024, 0, .010), (.024, .0100, .0078), .002), .003)
        return np.minimum(np.maximum(b, -box(w, (.012, 0, .021), (.0060, .0080, .0070), .001)), torus(w, (0, 0, .027), .0075, .0022, rotm(90, 0, 0)))
    pins(av, "whistle", [(cw, lambda c: dict(col=mix(hexc("#A89C80"), hexc("#F7F2E2"), .5 + .5 * np.sin((c.P[:, 2] + X(c.P) * .6) * 900)), rough=.85)), (whistle, lambda c: metal(c, **STEEL_))], 620, .0024,
         pts=[WH, WH + A(.04, 0, 0)] + list(CP) + [p * A(-1, 1, 1) for p in CP], uv=1.2)
    return av


def pants_guardranger():
    """Olive service trousers, belt with a brass buckle, radio, keys, handcuffs, stick and clipboard close to the hips."""
    av = Avatar("Pants_GuardRanger", 2048)
    av.title, av.npc = "Çavuş Pantolonu", True
    calmer(av)
    sdf, low, ang = trousers(crease=.0050)
    S = trouser_seams(low, ang)

    def side(c, d, r):
        col = mix(r["col"], hexc("#22261A"), step(.0125, .0110, d) * .85)
        return dict(r, col=mix(col, hexc("#8E9462"), bell(d, .0130, .0012) * .7))
    trousers_part(av, sdf, trouser_paint((OL * .84, OL_LT * .84, OL_DK * .9, hexc("#A9AA74")), S, low, ang, side, 6, crease=True), S, low, ang, tris=2560)
    belt(av, leather_c=(hexc("#33241B"), hexc("#94704E")), metal_c=GOLD_C)
    gear(av, "radio", radio_items(), (.225, .150), (-.055, -.02, -.12), (.055, .075, .185), 620, .84, vox=.0034, uv=1.15)
    gear(av, "keys", key_items(4), (.170, -.085), (-.075, -.01, -.180), (.075, .040, .030), 520, .84, vox=.0025)
    gear(av, "stick", baton_items(), (-.185, .200), (-.035, -.01, -.22), (.035, .065, .115), 320, .90, vox=.0032, uv=1.1)
    gear(av, "handcuffs", cuff_items(), (.105, .26), (-.055, -.01, -.105), (.058, .045, .038), 400, .90, vox=.0027)
    gear(av, "clip", board_items(), (-.055, .27), (-.075, -.02, -.19), (.085, .045, .042), 340, .86, vox=.0032)
    return av


# ================================================================================================ guard 2: the fat one in blue
BLUE, BLUE_LT, BLUE_DK, BLUE_TH = hexc("#34689F"), hexc("#6F9FCC"), hexc("#173558"), hexc("#A9C8E4")
NAVY, NAVY_LT, NAVY_DK = hexc("#263C60"), hexc("#54719C"), hexc("#111C30")
SHIELD = [(0, .046), (.016, .038), (.034, .040), (.034, .004), (.022, -.024), (0, -.042), (-.022, -.024), (-.034, .004), (-.034, .040), (-.016, .038)]


def shield_badge(q):
    U = q[:, [0, 2]]
    g, r = polygon(U, SHIELD), np.hypot(U[:, 0], U[:, 1] - .004)
    d = smax(g, np.abs(q[:, 1]) - .0055, .003)
    d = np.minimum(d, smax(np.minimum(np.abs(g + .0045) - .0017, np.abs(r - .0170) - .0018), np.abs(q[:, 1]) - .0088, .0015))
    rays = np.maximum(np.maximum(np.abs(np.sin(np.arctan2(U[:, 0], U[:, 1] - .004) * 8)) * .004 - .0014, r - .031), np.maximum(.019 - r, g + .006))
    d = np.minimum(d, np.maximum(rays, np.abs(q[:, 1]) - .0072))
    return np.minimum(d, smax(star(U - A(0, .004), .0135, .45), np.abs(q[:, 1]) - .0095, .0015))


def notebook_items():
    pen = lambda k, t, z: lambda c, q: dict(col=np.where((q[:, 2] > z)[:, None], hexc(k), hexc(t)), rough=.4)
    return [(lambda q: box(q, (.010, .006, .000), (.034, .0070, .046), .003, rotm(0, 5, 0)), lambda c, q: dict(col=mix(hexc("#8E2A26"), hexc("#C85A4A"), c.edge * .8 + .3 * vnoise(c.P, 60, 2)), rough=.6)),
            (lambda q: box(q, (.011, .006, .000), (.0325, .0050, .0485), .001, rotm(0, 5, 0)), lambda c, q: dict(col=mix(hexc("#F2EBD6"), hexc("#A89F8C"), .5 + .5 * np.sin(q[:, 1] * 4200)), rough=.85)),
            (lambda q: np.minimum(cone(q, (-.038, .008, -.05), (-.036, .008, .040), .0060, .0060), box(q, (-.036, .0150, .026), (.0024, .0018, .018), .001)), pen("#22307A", "#D8D4CC", .020)),
            (lambda q: cone(q, (-.052, .007, -.05), (-.054, .007, .030), .0058, .0058), pen("#D8706E", "#E8A81E", .022))]


def doughnut_items():
    def icing(q):
        a = np.arctan2(q[:, 2], q[:, 0])
        return smax(torus(q, (0, .0, 0), .029, .0190, rotm(90, 0, 0)), .001 - q[:, 1] - .005 * np.sin(a * 7), .004)

    def ic_p(c, q):
        col = mix(hexc("#E8709C"), hexc("#FFB4D0"), step(.5, .8, fbm(c.P, 40, 2, 3)) * .5 + c.edge * .3)
        for i, k in enumerate(("#FFF4DE", "#4FC0E8", "#FFD23A", "#7AD04A")):                         # sprinkles
            for j in range(5):
                a, r = i * .8 + j * 1.31, .021 + .015 * ((i * 3 + j * 5) % 4) / 3
                s, t = math.sin(a * 5), math.cos(a * 5)
                x, z = q[:, 0] - r * math.cos(a), q[:, 2] - r * math.sin(a)
                col = mix(col, hexc(k), step(.0004, -.0004, np.hypot(np.maximum(np.abs(x * s + z * t) - .0030, 0), x * t - z * s) - .0016) * (q[:, 1] > .006))
        return dict(col=col, rough=.22)
    return [(lambda q: torus(q, (0, .0, 0), .029, .0172, rotm(90, 0, 0)), lambda c, q: dict(col=mix(hexc("#B8743A"), hexc("#E8B06A"), fbm(c.P, 60, 2, 3)), rough=.8)), (icing, ic_p)]


def top_guardblue():
    """Bright blue shirt that is too tight: button strip forced open over the belly, short tie, doughnut in the pocket, coffee on the belly."""
    av = Avatar("Top_GuardBlue", 2048)
    av.title, av.npc = "Gardiyan Gömleği", True
    calmer(av)
    CK = (BLUE, BLUE_LT, BLUE_DK, BLUE_TH)
    XC = .505
    calm = lambda P: smin(smin(base.torso(P), base.long_sleeve(P, .0125, 9.), .040), base.legs(P), .035)
    BT = [.858, .796, .738]
    by = [on(calm, 0, z)[0] for z in BT]
    roll = lambda P: cuffed(P, XC, .031)

    def folds(P):
        f = shirt_folds(P, 40, .8) + sleeve_folds(P, 1.4, 23, XC - .02)
        for i, p in enumerate(by):
            f = f + .0065 * fan(P, p, (0, 2), 6, .070, i) * step(.05, -.02, P[:, 1])
        return f

    def gap(P):
        """> 0 where the button strip is forced open between two buttons."""
        g = np.full(len(P), -1, F)
        for a, b, w in ((BT[0], BT[1], .0105), (BT[1], BT[2], .0145)):
            t = (P[:, 2] - (a + b) / 2) / ((a - b) / 2 * .80)
            g = np.maximum(g, w * np.sqrt(np.clip(1 - t * t, 0, 1)) - np.abs(P[:, 0] - .003) - .0005)
        return np.where(P[:, 1] < 0, g, -1)

    def forced(P, d):
        g = gap(P)
        return d + .0095 * step(-.0015, .0015, g) - .0035 * bell(np.abs(P[:, 0] - .003), .016, .010) * step(-.02, .0, g) * (P[:, 1] < 0)
    shirt = tucked(calm, folds, roll, XC, forced)
    SEAM = shirt_seams(.021)

    def paint(c):
        P, z = c.P, c.P[:, 2]
        q, x = mx(P), X(P)
        fr = P[:, 1] < 0
        col = SEAM.paint(cloth(c, BLUE, BLUE_LT, BLUE_DK, 3, 1.2), c, BLUE_DK, BLUE_TH)
        g = gap(P)
        col = mix(col, hexc("#EDE7DA") * (.86 + .14 * np.sin(P[:, 0] * 1300))[:, None], step(-.0002, .0010, g))     # the ribbed vest under it
        col = mix(col, BLUE_DK * .7, bell(g, -.0014, .0014) * .9)
        w = (roll(P) < .003) * (z > .93)
        col = mix(col, BLUE_LT, w * .30)
        col = mix(col, BLUE_TH, stitches(np.abs(x - XC + .02 * P[:, 1]) - .021, arm_a(P) * .075, .0095, .0012) * w * .8)
        cf = np.hypot(P[:, 0] + .118, (z - .800) * .85) - .037 - .014 * (fbm(P, 28, 3, 3) - .5) * 2                 # coffee with a run
        cf = np.where(fr, np.minimum(cf, np.maximum(np.abs(P[:, 0] + .124 + .004 * np.sin(z * 60)) - .0062, np.abs(z - .750) - .030)), 9)
        col = mix(col, hexc("#5E3A1E"), np.clip(step(.002, -.003, cf) * (.58 + .25 * fbm(P, 30, 2, 8)) + bell(cf, -.001, .0032) * .5, 0, .92))
        ic = np.where(fr, np.hypot((P[:, 0] - .078) * .9, z - .812) - .011 - .006 * (vnoise(P, 90, 3) - .5) * 2, 9)
        col = mix(col, hexc("#F08CB0"), step(.001, -.001, ic) * .95)
        cr = fr * step(.94, .965, vnoise(P, 230, 6)) * bell(z, .835, .030) * bell(P[:, 0], .115, .05)               # crumbs
        col = mix(col, hexc("#E0A868"), cr)
        sw = bell(norm(q - A(.235, .10, .945)), 0, .065) * .9 + bell(P[:, 0], 0, .075) * bell(z, .95, .12) * (P[:, 1] > .1) * .8
        col = mix(col, BLUE_DK, np.clip(sw * step(.20, .45, fbm(P, 16, 3, 7) + .12), 0, 1) * .55)
        return dict(col=grime(col, c, .05 + .16 * step(.62, .84, vnoise(P, 7, 31))), rough=np.clip(.84 - .22 * step(.002, -.002, ic), 0, 1))
    av.add(Part("shirt", shirt, ((-.56, -.25, .65), (.56, .34, 1.20)), paint, 4300, lambda P: twill(P) + SEAM.detail(P), None, .0048, smooth=4, uv=1.1))

    (pk, pl, fl), (dp, dl, df) = breast_pockets(calm, .126, .905, .050, .055)
    ep, de = shoulder_straps(calm)
    colr, dc = shirt_collar(calm, [(.010, 1.122), (.028, 1.168), (.066, 1.196), (.120, 1.196), (.152, 1.140), (.118, 1.042), (.050, 1.076)])
    T.many(av, "pads", [(pk, pad_paint(CK, dp)), (pl, pad_paint(CK, dl)), (fl, pad_paint(CK, df)), (ep, pad_paint(CK, de))], ((-.25, -.22, .83), (.25, .16, 1.19)), 1150, None, .0036, cast=False, uv=1.2,
           detail=lambda P: twill(P, .7))
    av.add(Part("collar", colr, ((-.20, -.16, 1.01), (.20, .30, 1.24)), pad_paint(CK, dc), 760, lambda P: twill(P, .7) + .0008 * stitches(dc(P) + .0065, P[:, 0] + P[:, 2], .0092), None, .0038, uv=1.1))
    tie = tie_on(calm, .878, 1.104, (.004, .046, .042, .021, .026), skew=.010)
    av.add(Part("tie", tie, ((-.07, -.26, .86), (.07, .02, 1.15)), striped_tie(hexc("#1E2130"), hexc("#4A4F66"), hexc("#0D0F18"), hexc("#5A6284"), .034, (.12, .06), .55, 6), 400,
                lambda P: .0005 * np.sin((P[:, 0] - P[:, 2]) * 1500) + .0014 * rumple(P, (30, 30, 10), 3), None, .0036, cast=False, uv=1.2))
    small, pts = [], []
    but = lambda c: dict(col=mix(hexc("#C9D2DC"), hexc("#7E8A98"), step(.4, .7, vnoise(c.P, 90, 2)) * .5), rough=.3)
    for i, z in enumerate(BT[1:] + [.715]):
        p, n = on(lambda P: forced(P, calm(P) - F(.003) - folds(P)), .003, z)
        small.append((lambda P, p=p, n=n, t=(.35 if i == 1 else 0): T.button(P, p + n * F(.002), n + A(t, 0, -t), .0098, .0040), but))
        pts.append(p)
    for s in (1, -1):
        for (p, n), r in ((on(fl, s * .126, .911), .0090), (on(colr, s * .110, 1.068), .0100), (up_on(ep, s * .130, .108), .0090)):
            small.append((lambda P, p=p, n=n, r=r: T.button(P, p + n * F(.001), n, r, .0042), metal))
            pts.append(p)
    tc, tn = on(tie, .004, .985)
    TB = T.basis(tn)
    small.append((lambda P: np.minimum(box(P, tc + tn * F(.001), (.044, .0042, .0060), .002, TB), sphere(P, tc + tn * F(.006) + TB[:, 0] * F(.026), .0055)), metal))
    pins(av, "brass", small, 520, pts=pts)
    Frame(calm, .150, -.12, 1.012, False, .03, .008).hang(av, "badge", scaled([(shield_badge, tint(metal))], .86), (-.042, -.012, -.042), (.042, .022, .044), 380, bone=None, vox=.0019, uv=1.6)
    Frame(calm, -.126, -.14, .972, False, .03, .006).hang(av, "note", scaled(notebook_items(), .92), (-.065, -.012, -.055), (.055, .030, .058), 330, bone=None, vox=.0024, uv=1.4)
    Frame(calm, .128, -.14, .958, False, .03, .013).hang(av, "doughnut", doughnut_items(), (-.055, -.026, -.055), (.055, .026, .055), 330, bone=None, vox=.0026, uv=1.5)
    # shoulder microphone, its coiled cord goes to the radio on the belt
    MF = Frame(calm, -.172, -.08, 1.045, False, .03, .006)
    mic = [(lambda q: smin(box(q, (0, .013, 0), (.023, .0125, .031), .007), box(q, (0, .012, -.036), (.012, .009, .012), .004), .006),
            lambda c, q: dict(col=mix(mix(hexc("#26282D"), hexc("#74777E"), c.edge * .8), hexc("#08080A"), step(.30, .20, np.abs((q[:, 2] / .0062) % 1 - .5)) * (np.abs(q[:, 0]) < .015) * (q[:, 1] > .022) * (q[:, 2] > -.012)), rough=.5))]
    MF.hang(av, "mic", scaled(mic, .85), (-.030, -.01, -.052), (.030, .035, .036), 150, bone=None, vox=.0028)
    path = [tuple(MF.out((0, .010, -.036)))]
    for x, y, z in ((-.196, -.075, .945), (-.236, -.045, .860), (-.262, .010, .780), (-.262, .065, .716), (-.250, .090, .680)):
        path.append(tuple(stick(calm, (x, y, z), .010 if z > .7 else .004)))
    W = curve(path, 6)
    al = np.concatenate([[0], np.cumsum(np.sqrt((np.diff(np.array(W), axis=0) ** 2).sum(1)))])

    def cord(P):
        d = chain(P, W, [.0052] * len(W))
        s = polyline(P[:, [1, 2]], [(w[1], w[2]) for w in W])[1]
        return d - .0013 * np.sin(s * F(TAU / .0105))
    lo, hi = np.min(W, 0) - .015, np.max(W, 0) + .015
    av.add(Part("cord", cord, (tuple(lo), tuple(hi)), lambda c: dict(col=mix(hexc("#17181D"), hexc("#5A5D66"), np.clip(c.edge, 0, 1) * .8), rough=.45), 260, None, None, .0022, uv=.7, shade=.5, cast=False, hide=False))
    return av


def pants_guardblue():
    """Navy trousers with a gold stripe and turn-ups, belt with radio, stun gun pouch, keys and handcuffs."""
    av = Avatar("Pants_GuardBlue", 2048)
    av.title, av.npc = "Gardiyan Pantolonu", True
    calmer(av)
    sdf, low, ang = trousers((.108, .074), folds=.9, seed=3, wide=(.068, .077, .091, .094), turn=.050)
    S = trouser_seams(low, ang)

    def side(c, d, r):
        col = mix(r["col"], hexc("#C99A3A"), step(.0108, .0094, d) * .85)
        return dict(r, col=mix(col, NAVY_DK, bell(d, .0122, .0018) * .8))
    trousers_part(av, sdf, trouser_paint((NAVY * .74, NAVY_LT * .80, NAVY_DK * .8, hexc("#7E9AC4")), S, low, ang, side, 6, turn=.050), S, low, ang)
    belt(av, leather_c=(hexc("#30231C"), hexc("#8E6A4C")), metal_c=GOLD_C)
    gear(av, "radio", radio_items(), (-.215, .165), (-.055, -.02, -.12), (.055, .075, .185), 620, .84, vox=.0034, uv=1.15)
    gear(av, "pouch", pouch_items(), (.195, -.080), (-.055, -.02, -.135), (.055, .085, .085), 520, .78, vox=.0032, uv=1.15)
    gear(av, "keys", key_items(5), (.215, .180), (-.075, -.01, -.185), (.075, .040, .030), 520, .84, vox=.0025)
    gear(av, "handcuffs", cuff_items(), (-.085, .27), (-.055, -.01, -.105), (.058, .045, .038), 400, .90, vox=.0027)
    return av


def shoes_guard():
    """Service boots of both guards, dark brown gone dull."""
    av = Avatar("Shoes_Guard", 1024)
    av.title, av.npc = "Gardiyan Botu", True
    f = boots_p((SHOE["c"][0], SHOE["c"][1]), SHOE["l"], hexc("#2B211C"), hexc("#76614F"))
    boot_part(av, f, tris=2300, **SHOE)
    return av


# ================================================================================================ the officer of the guard ship
OB, OB_LT, OB_DK = hexc("#8FA6B8"), hexc("#C6D6E0"), hexc("#50667A")
ON, ON_LT, ON_DK, ORA = hexc("#1F2C46"), hexc("#4A5E84"), hexc("#0D1422"), hexc("#E2601C")


def round_patch(P):
    """(distance from the middle, coordinates) of the round patch on each upper arm."""
    U = np.stack([arm_a(P) * .070, X(P) - .318], 1)
    return np.where((X(P) > .24) & (P[:, 2] > .98), np.hypot(U[:, 0], U[:, 1]), 9).astype(F), U


def top_officer():
    """Light blue shirt with short rolled sleeves, navy tie, shoulder boards, pens in the pocket."""
    av = Avatar("Top_Officer", 2048)
    av.title, av.npc = "Subay Gömleği", True
    calmer(av)
    CK = (OB * .95, OB * 1.12, OB_DK, OB_LT)
    XC = .459
    calm = lambda P: smin(smin(base.torso(P), base.sleeve(P, 0), .045), base.legs(P), .035)

    def folds(P):
        x = X(P)
        f = shirt_folds(P, 80) + crumple(P, .0075, bell(x, .415, .030) * (P[:, 2] > .9), (18, 9, 9), 86, rotm(0, 0, 16)) + crumple(P, .0060, bell(x, .300, .040) * (P[:, 2] > .9), (14, 8, 8), 87, rotm(0, 20, 0))
        return f + .0045 * fan(P, on(calm, 0, .800)[0], (0, 2), 6, .060, 3) * (P[:, 1] < 0)
    shirt = tucked(calm, folds, rolled, XC)
    SEAM = shirt_seams(.020, .020, 1.040)

    def paint(c):
        P, z = c.P, c.P[:, 2]
        q, x = mx(P), X(P)
        col = SEAM.paint(cloth(c, OB, OB_LT, OB_DK, 1, 1.1), c, OB_DK * .85, OB_LT)
        w = (rolled(P) < .003) * (z > .90)
        col = mix(col, OB_LT, w * .30)
        d, U = round_patch(P)
        sat = (.85 + .15 * np.sin(np.arctan2(U[:, 1], U[:, 0]) * 130))[:, None]
        col = mix(col, ORA * sat, step(.0360, .0345, d))
        col = mix(col, ON, step(.0295, .0280, d))
        V = np.stack([U[:, 0], -U[:, 1]], 1)                                                         # anchor, ring towards the shoulder
        an = np.minimum(np.abs(np.hypot(V[:, 0], V[:, 1] + .001) - .0135) + 9 * (V[:, 1] > -.003), np.minimum(np.maximum(np.abs(V[:, 0]) - .0016, np.abs(V[:, 1]) - .015), np.minimum(np.maximum(np.abs(V[:, 1] - .008) - .0014, np.abs(V[:, 0]) - .007), np.abs(np.hypot(V[:, 0], V[:, 1] - .0175) - .0032))))
        col = mix(col, GOLD_LT * sat, step(.0018, .0008, np.where(d < .03, an, 9)))
        sw = bell(norm(q - A(.235, .10, .945)), 0, .055) * .9 + bell(P[:, 0], 0, .065) * bell(z, .95, .12) * (P[:, 1] > .1) * .7
        col = mix(col, OB_DK, np.clip(sw * step(.22, .45, fbm(P, 16, 3, 7) + .10), 0, 1) * .45)
        gr = np.hypot((P[:, 0] + .098) * .9, z - .800) - .018 - .010 * vnoise(P, 40, 3)
        col = mix(col, hexc("#6E4620"), np.where(P[:, 1] < 0, step(.003, -.003, gr) * .52 + bell(gr, 0, .0022) * .35, 0))       # gravy
        return dict(col=grime(col, c, np.full(len(P), .05, F), hexc("#6E6658")), rough=.82)
    av.add(Part("shirt", shirt, ((-.51, -.25, .65), (.51, .34, 1.20)), paint, 4500, lambda P: twill(P) + SEAM.detail(P) + .0018 * step(.0370, .0345, round_patch(P)[0]), None, .0048, smooth=4, uv=1.1))

    (pk, pl, fl), (dp, dl, df) = breast_pockets(calm, .122, .920, .046, .053)
    ep, de = shoulder_straps(calm, .110, .238, .030, .0095, .0075)
    colr, dc = shirt_collar(calm, [(.008, 1.122), (.024, 1.166), (.064, 1.196), (.120, 1.196), (.150, 1.132), (.112, 1.030), (.044, 1.070)])

    def board(c):
        x, y = X(c.P), c.P[:, 1] - .108
        col = cloth(c, ON, ON_LT, ON_DK, 5, 1.)
        g = np.minimum(np.minimum(np.abs(x - .216) - .0045, np.abs(x - .199) - .0045), star(np.stack([y, x - .166], 1), .0135))
        g = np.where(np.abs(y) < .024, g, 9)
        col = mix(col, GOLD_LT * (.80 + .20 * np.sin((x + y) * 1500))[:, None], step(.0006, -.0006, g))
        return dict(col=mix(col, hexc("#C8912E"), bell(de(c.P), -.0040, .0014) * .9), rough=.7)

    def pocket_p(c):
        r = pad_paint(CK, dp)(c)
        ink = step(.0062, .0048, np.hypot(c.P[:, 0] - .118, (c.P[:, 2] - .893) * .8) - .004 * vnoise(c.P, 200, 2)) * (c.P[:, 0] > 0)      # the pen leaked
        return dict(r, col=mix(r["col"], hexc("#22307A"), ink * .85))
    T.many(av, "pads", [(pk, pocket_p), (fl, pad_paint(CK, df)), (ep, board)], ((-.26, -.22, .85), (.26, .16, 1.19)), 1150, None, .0036, cast=False, uv=1.3, detail=lambda P: twill(P, .7))
    av.add(Part("collar", colr, ((-.20, -.16, 1.00), (.20, .30, 1.24)), pad_paint(CK, dc), 800, lambda P: twill(P, .7) + .0008 * stitches(dc(P) + .0065, P[:, 0] + P[:, 2], .0092), None, .0038, uv=1.1))
    tie = tie_on(calm, .735, 1.104, (.005, .037, .031, .018, .024))
    av.add(Part("tie", tie, ((-.06, -.26, .71), (.06, .02, 1.15)), striped_tie(ON, ON_LT, ON_DK, hexc("#C8912E"), .046, (.10, .06), .8, 6), 440, lambda P: .0004 * np.sin((P[:, 0] - P[:, 2]) * 1500), None, .0036, cast=False, uv=1.2))
    small, pts = [], []
    for s in (1, -1):
        for (p, n), r in ((on(fl, s * .122, .926), .0086), (up_on(ep, s * .127, .108), .0086)):
            small.append((lambda P, p=p, n=n, r=r: T.button(P, p + n * F(.001), n, r, .0042), metal))
            pts.append(p)
    np_, nn = on(calm, -.122, .992)
    NB = T.basis(nn)
    small.append((lambda P: box(P, np_ + nn * F(.005), (.036, .0040, .0115), .002, NB),
                  lambda c: (lambda q: dict(col=mix(hexc("#D9D6CE"), ON, step(.0013, .0006, np.abs(q[:, 2] - .0016 * np.sin(q[:, 0] * 520) * np.sin(q[:, 0] * 190 + 1))) * (np.abs(q[:, 0]) < .028)), rough=.3))((c.P - np_) @ NB)))
    pts += [np_ - A(.02, 0, 0), np_ + A(.02, 0, 0)]
    for i, k in enumerate(("#22307A", "#B8282E", "#2A2A2E")):                                         # pens
        a, b = on(calm, .100 + i * .016, .955)[0] + A(0, -.010, 0), on(calm, .100 + i * .016, 1.002 + .006 * (i % 2))[0] + A(0, -.013, 0)
        small.append((lambda P, a=a, b=b: np.minimum(cone(P, a, b, .0060, .0060), cone(P, b + A(0, -.0065, -.002), b + A(0, -.0065, -.026), .0020, .0020)), (lambda k: lambda c: dict(col=mix(hexc(k), A(1, 1, 1), np.clip(c.edge, 0, 1) * .25), rough=.3))(k)))
        pts += [a, b]
    pins(av, "pins", small, 620, .0024, pts=pts)
    return av


def pants_officer():
    """Pressed navy trousers with a thin orange stripe; old belt with keys, rubber stamp and torch."""
    av = Avatar("Pants_Officer", 2048)
    av.title, av.npc = "Subay Pantolonu", True
    calmer(av)
    sdf, low, ang = trousers((.120, .078), folds=.62, crease=.0065, seed=5)
    S = trouser_seams(low, ang)
    trousers_part(av, sdf, trouser_paint((ON * 1.1, ON_LT, ON_DK, hexc("#6A80AC")), S, low, ang, lambda c, d, r: dict(r, col=mix(r["col"], ORA * .92, step(.0072, .0060, d))), 5, crease=True, knees=.2), S, low, ang)
    belt(av, leather_c=(hexc("#3A2418"), hexc("#A87A52")), metal_c=GOLD_C)

    def stamp(q):
        return np.minimum(np.minimum(ell(q, (0, .026, .040), (.0165, .0165, .0190)), cone(q, (0, .026, -.030), (0, .026, .030), .0090, .0070)), np.minimum(box(q, (0, .026, -.042), (.0215, .0150, .0100), .003), box(q, (0, .026, -.055), (.0195, .0135, .0045), .001)))
    st_p = lambda c, q: dict(col=np.where((q[:, 2] < -.0505)[:, None], hexc("#B8282E"), np.where((np.abs(q[:, 2] + .032) < .003)[:, None], GOLD, T.wood(c, hexc("#7A3E22"), 2, 3))), rough=.4)
    lp = lambda q: np.minimum(smax(np.abs(np.hypot(q[:, 0], q[:, 1] - .026) - .0125) - .0028, np.abs(q[:, 2] + .006) - .0090, .002), box(q, (0, .007, -.002), (.012, .006, .022), .003))

    def torch(q):
        r = np.hypot(q[:, 0], q[:, 1] - .028)
        R_ = np.interp(q[:, 2], [-.155, -.150, -.02, .0, .022, .050, .054], [.0135, .0155, .0155, .0165, .0235, .0245, .0225]).astype(F)
        return smax(r - R_, np.maximum(-.155 - q[:, 2], q[:, 2] - .054), .003) * .85

    def torch_p(c, q):
        a = np.arctan2(q[:, 0], q[:, 1] - .028)
        kn = step(.3, .7, np.abs(np.sin(a * 14 + q[:, 2] * 420)) * np.abs(np.sin(a * 14 - q[:, 2] * 420))) * (q[:, 2] < -.035) * (q[:, 2] > -.125)
        col = mix(hexc("#24262C"), hexc("#8A8E98"), c.edge * .8 + kn * .35)
        col = mix(col, ORA, step(.0030, .0020, np.abs(q[:, 2] + .022)))
        gl = (q[:, 2] > .0515) & (np.hypot(q[:, 0], q[:, 1] - .028) < .0195)
        return dict(col=np.where(gl[:, None], hexc("#FFF0B4"), col), rough=np.where(gl, .1, .42).astype(F))
    hol = lambda q: np.minimum(smax(np.abs(np.hypot(q[:, 0], q[:, 1] - .028) - .0190) - .0026, np.abs(q[:, 2] + .020) - .0125, .002), box(q, (0, .006, -.010), (.015, .006, .028), .003))
    gear(av, "keys", key_items(5), (-.175, -.075), (-.075, -.01, -.185), (.075, .045, .030), 560, .84, vox=.0025)
    gear(av, "stamp", [(stamp, st_p), (lp, stitched_leather())], (.165, -.100), (-.03, -.008, -.066), (.03, .05, .066), 330, .95, vox=.0026, uv=1.4)
    gear(av, "torch", [(torch, torch_p), (hol, stitched_leather())], (.225, .140), (-.035, -.008, -.165), (.035, .06, .064), 420, .92, vox=.0030, uv=1.25)
    return av


# ================================================================================================ the mafia trader
SUIT, SUIT_LT, SUIT_DK, STRIPE, BURG = hexc("#2C2E3A"), hexc("#474B5E"), hexc("#12131A"), hexc("#A9A7A4"), hexc("#7E1E2A")
SUIT_TH = hexc("#6A6E82")
AX = NS(pts=[None, np.array([(0, .122, 1.070), (.214, .122, 1.070), (.463, .102, 1.070), (.725, .077, 1.041)], F)])        # the arm's axis for T.garment
# outside of the jacket: over the belt it hangs straight down from the belly
JACK = [(.50, .292, -.174, .302), (.54, .296, -.182, .307), (.60, .300, -.189, .312), (.66, .302, -.193, .314), (.71, .301, -.193, .314), (.75, .298, -.187, .312), (.80, .287, -.168, .304)] + [
    (r[0], r[1] + .014, r[2] - .014, r[3] + .012) for r in TORSO if r[0] > .83]
_jack = oval(JACK)


def pinstripe(c, u, al, stripe=1.0):
    """Dark wool with a chalk stripe. u: across the stripes, al: along them (metres)."""
    P = c.P
    col = SUIT * (1 + .16 * (fbm(P, (9, 9, 6), 2, 1) - .5) + .30 * (vnoise(P, 520, 4) - .5) + .10 * T.twill(u, al))[:, None]
    col = mix(col, SUIT_LT, np.clip(c.edge * 1.2, 0, 1) * .45)
    st = step(.0023, .0011, np.abs((u / .0240) % 1 - .5) * .0240) * (.80 + .20 * T.twill(u, al, .0040))
    return mix(col, STRIPE, st * .62 * stripe)


def top_mafia():
    """Double-breasted pin-striped jacket over a white shirt and a burgundy tie; watch chain, carnation, silk handkerchief, money in the pocket."""
    av = Avatar("Top_Mafia", 2048)
    av.title, av.npc = "Çizgili Kruvaze Ceket", True
    calmer(av)
    sane(av)
    V0, END = .885, .612                                                                             # lowest point of the opening, end of the sleeves
    vw = lambda z: np.interp(z, [V0, .97, 1.06, 1.15, 1.20], [-.004, .046, .078, .096, .104]).astype(F)
    G = T.garment(AX, hole=(.232, .16, 1.04, .950), front_r=[(.55, .262), (.66, .267), (.75, .260), (.80, .242), (.86, .222), (.94, .208), (1.02, .170), (1.06, .150)])
    calm = lambda P: smin(smax(_jack(P), P[:, 2] - 1.20, .03), base.long_sleeve(P, .0175, 9.), .045)
    PULL_F = [([(.080, .776), (.150, .790), (.225, .826)], .013, .0070), ([(.078, .760), (.140, .742), (.205, .732)], .012, .0060), ([(-.105, .768), (-.165, .790), (-.240, .836)], .014, .0070),
              ([(-.100, .690), (-.160, .702), (-.225, .728)], .012, .0055), ([(.076, .690), (.135, .690), (.200, .668)], .012, .0055), ([(.085, .848), (.150, .872), (.215, .910)], .014, .0060),
              ([(-.110, .846), (-.170, .862), (-.235, .895)], .013, .0055), ([(.246, .938), (.215, .968), (.190, 1.010)], .012, .0080), ([(-.246, .936), (-.214, .960), (-.180, .990)], .013, .0085)]
    PULL_B = [([(.245, .930), (.195, .955), (.120, .945)], .014, .0085), ([(-.245, .928), (-.185, .945), (-.110, .920)], .015, .0090), ([(.245, .955), (.200, 1.000), (.140, 1.025)], .012, .0065),
              ([(-.245, .955), (-.205, 1.010), (-.150, 1.045)], .012, .0060), ([(.215, .800), (.120, .770), (.030, .775)], .014, .0075), ([(-.215, .765), (-.130, .742), (-.045, .752)], .013, .0075),
              ([(.200, .690), (.110, .672), (.050, .690)], .012, .0055)]
    hole = lambda P: nk(P, .108, .139)                                                               # < 0 in the neck opening

    def solid(P):
        return calm(P) - T.pulls(P, PULL_F) - T.pulls(P, PULL_B, True) - sleeve_folds(P, .95, 31, END) - F(.0035) * bell(G.hole(P), -.010, .010) * step(.98, 1.05, P[:, 2])
    HEM = lambda P: .552 - .022 * bell(P[:, 0], -.05, .06) + .008 * vnoise(P, 9, 4) + .010 * step(.05, .22, P[:, 1])

    def jacket(P):
        x, z = X(P), P[:, 2]
        d = smax(solid(P), -np.maximum(np.maximum(x - vw(z), P[:, 1] - .05), V0 - .01 - z), .006)
        d = smax(smax(smax(d, -hole(P), .008), HEM(P) - z, .005), x - END, .006)
        d = np.maximum(d, -np.maximum(base.arm(P) - F(.0095), END - .030 - x))
        return np.maximum(d, -np.maximum(calm(P) + F(.013), z - .610))
    EDGE = [(-.004, V0 + .004), (-.050, .873), (-.088, .852), (-.100, .825), (-.101, .630), (-.090, .585), (-.050, .530)]       # his left front lies on top

    def over(P):
        return np.interp(P[:, 2], [p[1] for p in EDGE[::-1]], [p[0] for p in EDGE[::-1]]).astype(F) - P[:, 0]
    LAP = [(.002, V0 - .014), (.094, 1.138), (.100, 1.160), (.138, 1.124), (.124, 1.090), (.204, 1.098), (.164, 1.004), (.080, .922)]
    lap_d = T.poly_xz(LAP, .06)
    lapel = sheet(solid, lambda P: lap_d(P), .0098, .0050, .0025)

    def colr_d(P):
        x, z = X(P), P[:, 2]
        d = smax(hole(P) - .050, (1.112 + .008 * step(.12, .02, x) - z) * .9, .030)
        ends = np.maximum((1.156 - .62 * (x - .096) - z) * .85, vw(z) + F(.002) - x)                 # slanted end: the notch over the lapel
        return smax(d, np.where(P[:, 1] < .045, ends, -.03), .004)
    colr = sheet(lambda P: calm(P) - F(.010) * bell(hole(P), .002, .018), lambda P: np.maximum(np.maximum(colr_d(P), -hole(P) - .002), 1.00 - P[:, 2]), .0125, .0055, .003)

    def lines(P):
        u, al, armd, sl = G.uv(P)
        return u, al, (P[:, 2] < V0 + .006) & (P[:, 1] < 0), over(P)

    def paint(c):
        P, z = c.P, c.P[:, 2]
        u, al, on_, o = lines(P)
        col = pinstripe(c, u, al)
        col = mix(col, SUIT_DK, bell(G.seams(P)[0], 0, .0016) * .85)
        col = mix(col, SUIT_DK * .8, bell(o, .0022, .0026) * on_ * .9)
        col = mix(col, SUIT_TH, stitches(o + .007, z, .0068, .0009) * on_ * .75)
        for zc in (.845, .765, .685):                                                                # worked buttonholes at the edge
            bh = np.maximum(np.abs(P[:, 0] + .070) - .015, np.abs(z - zc) - .0018)
            col = mix(col, SUIT_DK * .6, step(.0022, .0008, bh) * (P[:, 1] < 0) * .9)
        ash = step(.60, .84, vnoise(P, 55, 7)) * bell(np.hypot(P[:, 0] + .02, z - .870), 0, .055) * step(.1, -.1, P[:, 1])
        col = mix(col, hexc("#B9B2A8"), ash * .50)                                                   # cigar ash on the belly
        return dict(col=grime(col, c, step(.64, .55, z) * .10 + .05, hexc("#58504A"), 30), rough=.80 - .12 * step(.4, .7, fbm(P, 12, 2, 9)))

    def det(P):
        u, al, on_, o = lines(P)
        h = .00022 * T.twill(u, al) + .0010 * (fbm(P, 24, 3, 5) - .5) + T.seam_h(*G.seams(P))
        return h + on_ * (.0036 * step(.0022, -.0016, o) * step(-.25, -.02, o) + .0006 * stitches(o + .007, P[:, 2], .0068, .0010))
    av.add(Part("jacket", jacket, ((-.65, -.27, .50), (.65, .36, 1.22)), paint, 4300, det, None, .0050, smooth=4, uv=1.05))

    def lap_paint(c):
        P = c.P
        x, z = X(P), P[:, 2]
        col = pinstripe(c, (x - .004) * .938 - (z - (V0 - .012)) * .346, z * .938 + x * .346)       # the stripes follow the front edge
        return dict(col=mix(col, SUIT_TH, stitches(lap_d(P) + .0055, z + .4 * x, .0068, .0009) * .8), rough=.72)

    def col_paint(c):
        a = np.arctan2(c.P[:, 0], c.P[:, 1] - .03)
        return dict(col=mix(pinstripe(c, a * F(.150), hole(c.P)), SUIT_TH, stitches(colr_d(c.P) + .0055, a * .16, .0068, .0009) * .8), rough=.78)
    av.add(Part("lapels", lapel, ((-.23, -.24, .85), (.23, .10, 1.19)), lap_paint, 560, lambda P: .0007 * stitches(lap_d(P) + .0055, P[:, 2] + .4 * X(P), .0068, .0010) + .0008 * (fbm(P, 20, 2, 5) - .5), None, .0034, cast=False, uv=1.2))
    av.add(Part("collar", colr, ((-.22, -.10, 1.02), (.22, .30, 1.26)), col_paint, 440, None, None, .0038, uv=1.1))
    FLP = [(.134, .748), (.232, .760), (.238, .716), (.230, .706), (.146, .694), (.136, .700)]
    fl_d = T.poly_xz(FLP, .05)
    av.add(Part("flaps", sheet(calm, lambda P: fl_d(P), .0125, .0060, .0025), ((-.26, -.24, .67), (.26, .06, .79)),
                lambda c: dict(col=mix(pinstripe(c, G.uv(c.P)[0] + F(.006), c.P[:, 2]), SUIT_TH, stitches(fl_d(c.P) + .0050, c.P[:, 0], .0068, .0009) * (c.P[:, 2] < .74) * .8), rough=.8), 200, None, None, .0032, cast=False, uv=1.2))

    # ---- shirt and tie
    sb = lambda P: base.torso(P) - F(.0030)
    SCOL = [(.006, 1.124), (.022, 1.168), (.062, 1.198), (.120, 1.198), (.128, 1.140), (.080, 1.062)]
    scol, scol_d = shirt_collar(sb, SCOL, (.089, .095), lift=.0085, half=.0052)

    def white(c):
        P = c.P
        hb = np.abs(((P[:, 0] + np.abs(((P[:, 2] / .016) % 1) - .5) * .008) / .0052) % 1 - .5) * 2     # herringbone in the weave
        col = hexc("#E6E1D5") * (1 - .055 * step(.35, .65, hb) + .05 * (fbm(P, 12, 2, 4) - .5))[:, None]
        col = mix(col, hexc("#B9B2A4"), stitches(scol_d(P) + .0052, P[:, 0] + P[:, 2], .0062, .0008) * (P[:, 2] > 1.05) * .7)
        return dict(col=grime(col, c, np.full(len(P), .05, F), hexc("#9A8A6A")), rough=.78)
    front_ = lambda P: smax(np.abs(sb(P) + F(.006)) - F(.006), np.maximum(np.maximum(X(P) - vw(P[:, 2]) - .028, P[:, 1] - .04), np.maximum(V0 - .025 - P[:, 2], P[:, 2] - 1.150)), .003)
    av.add(Part("shirt", lambda P: np.maximum(front_(P), -base.neck(P) + F(.006)), ((-.16, -.17, .85), (.16, .10, 1.17)), white, 230, None, None, .0036, uv=1.1))
    av.add(Part("shirtcollar", scol, ((-.15, -.17, 1.02), (.15, .24, 1.23)), white, 400, None, None, .0036, uv=1.1))                    # of its own: in one piece with the front it does not unwrap
    tie = tie_on(sb, V0 - .007, 1.108, (.026, .034, .030, .017, .024), th=.0125)

    def tie_paint(c):
        P = c.P
        k = P[:, 2] > 1.078
        s, v = np.where(k, P[:, 2] - .9 * P[:, 0], P[:, 2] + P[:, 0]) / F(.030), np.where(k, P[:, 2] + P[:, 0], P[:, 2] - P[:, 0])
        f_ = np.abs(s % 1 - .5)
        rib = .5 + .5 * np.sin(v * TAU / .0030)
        col = BURG * (.92 + .16 * rib + .18 * (vnoise(P, 40, 6) - .5))[:, None]
        dia = np.abs((s + .5) % 1 - .5) * .030 + np.abs(((v / .012) % 1) - .5) * .012                # woven diamonds between the stripes
        col = mix(col, hexc("#E8B65A"), step(.0036, .0026, dia) * .9)
        col = mix(col, hexc("#D9A441") * (.9 + .2 * rib)[:, None], step(.165, .135, np.abs(f_ - .30)) * step(.055, .035, np.abs(f_ - .30)))
        return dict(col=mix(col, hexc("#3E0C14"), step(.30, .42, 1 - c.ao) * .3), rough=.36 + .10 * rib)
    av.add(Part("tie", tie, ((-.06, -.20, .84), (.06, .04, 1.15)), tie_paint, 330, None, None, .0034, cast=False, uv=1.5))

    # ---- gold and small things
    bt = [on(solid, x, z) for z in (.845, .765, .685) for x in (-.070, .072)]
    pc, pn = on(sb, 0, 1.000)
    gold = [(lambda P, p=p, n=n: T.crest_button(P, p + n * F(.004), n, .0140), metal) for p, n in bt]
    gold += [(lambda P: box(P, pc + pn * F(.0165), (.026, .0032, .0036), .0015, T.basis(pn)), metal), (lambda P: sphere(P, pc + pn * F(.020), .0060), T.flat(hexc("#D8E6EE"), .1))]
    pins(av, "gold", gold, 460, .0026, pts=[p for p, n in bt] + [pc], uv=1.5)
    sbt = [(T.ray(solid, *T.arm_axis(AX, s * x, 118), .02), T.arm_axis(AX, s * x, 118)[1]) for s in (1, -1) for x in (.540, .564, .588)]
    T.many(av, "sleevebuttons", [(lambda P: np.minimum.reduce([T.crest_button(P, p + n * F(.002), n, .0088) for p, n in sbt]), metal)], ((-.62, .02, .92), (.62, .24, 1.16)), 170, None, .0030, cast=False, hide=False, uv=1.3)
    W = np.array(curve([tuple(p + n * F(.0085)) for p, n in (on(solid, x, z) for x, z in ((.074, .760), (.086, .730), (.106, .712), (.126, .716), (.146, .730), (.158, .742)))], 4), F)
    ci = int(np.argmin(W[:, 2]))
    fob = W[ci] + A(0, -.004, -.022)
    T.many(av, "chain", [(lambda P: T.rope(P, W, .0044), metal), (lambda P: np.minimum(smax(norm((P - fob)[:, [0, 2]]) - .0130, np.abs(P[:, 1] - fob[1]) - .0036, .001), torus(P, fob + A(0, 0, .016), .0040, .0016, rotm(90, 0, 0))), metal)],
           (tuple(W.min(0) - .045), tuple(W.max(0) + .012)), 230, None, .0024, cast=False, hide=False, uv=1.5)
    nt = on(calm, -.186, .764)                                                                       # banknotes out of the right pocket
    NB = T.basis(nt[1])
    notes = [(nt[0] + nt[1] * F(.003 + .0036 * i) + A(dx, 0, dz), NB @ rotm(0, a_, 0)) for i, (dx, dz, a_) in enumerate(((-.012, .008, 12), (.004, .015, -5), (.016, .004, -16)))]

    def note_p(c, p, R):
        q = (c.P - p) @ R
        e = np.maximum(np.abs(q[:, 0]) - .021, np.abs(q[:, 2]) - .036)
        col = hexc("#9DB08A") * (.95 + .12 * np.sin(q[:, 0] * 1500) * np.sin(q[:, 2] * 1500))[:, None]
        col = mix(col, hexc("#3F6A4C"), step(.0011, .0005, np.abs(e + .0050)))
        r = np.hypot(q[:, 0] / .010, (q[:, 2] - .006) / .013)
        col = mix(col, hexc("#3F6A4C"), step(.10, .05, np.abs(r - 1)) + step(.9, .5, r) * .35)
        return dict(col=mix(col, hexc("#E9E2C6"), step(-.0022, -.0012, e)), rough=.8)
    T.many(av, "notes", [(lambda P, p=p, R=R: (lambda q: smax(np.abs(q[:, 1] - .0012 * np.sin(q[:, 0] * 90)) - .0020, np.maximum(np.abs(q[:, 0]) - .021, np.abs(q[:, 2]) - .036), .0006))((P - p) @ R),
                          lambda c, p=p, R=R: note_p(c, p, R)) for p, R in notes], (tuple(nt[0] - .070), tuple(nt[0] + .070)), 160, None, .0026, cast=False, uv=1.4)
    pk = on(solid, .182, .985)
    PB = T.basis(pk[1])
    SQ = [(-.034, -.014), (.030, -.014), (.032, .014), (.022, .034), (.010, .016), (-.004, .042), (-.016, .015), (-.030, .028)]
    sq = lambda P: polygon(((P - pk[0]) @ PB)[:, [0, 2]], SQ)
    square = lambda P: (lambda q: smax(np.abs(q[:, 1] - .004 - .003 * np.sin(q[:, 0] * 190)) - .0042, sq(P), .002))((P - pk[0]) @ PB)
    welt = sheet(solid, T.poly_xz([(.146, .961), (.220, .969), (.220, .987), (.146, .979)], .05), .0048, .0050, .002)
    fl = on(solid, -.152, 1.048)
    FB = T.basis(fl[1] + A(-.1, 0, .25))
    fq = lambda P: (P - fl[0] - fl[1] * F(.016)) @ FB

    def flower(P):                                                                                   # a carnation: frilled layers
        q = fq(P)
        a, r = np.arctan2(q[:, 2], q[:, 0]), np.hypot(q[:, 0], q[:, 2])
        d = ell(q, (0, .006, 0), (.012, .010, .012))
        for i, (R, h, cup) in enumerate(((.031, .000, 6.), (.025, .007, 9.), (.016, .013, 14.))):
            e = R * (.86 + .14 * np.abs(np.sin(a * 4.5 + i * 1.1)))
            d = np.minimum(d, smax(np.abs(q[:, 1] - h - cup * r * r + .0034 * np.sin(a * 9 + i * 2) * r / R) - .0020, r - e, .001))
        return d
    leaf = lambda P: (lambda q: smax(np.abs(q[:, 1] + .010 + 4 * q[:, 0] ** 2) - .0020, np.hypot(np.abs(q[:, 0]) + .020, q[:, 2] + .038) - .032, .001))(fq(P))
    petal = lambda c: dict(col=mix(mix(hexc("#6A0C16"), hexc("#D22C38"), step(.006, .028, np.hypot(fq(c.P)[:, 0], fq(c.P)[:, 2]))), hexc("#F06A66"), np.clip(c.edge, 0, 1) * .5) * (.85 + .3 * vnoise(c.P, 420, 2))[:, None], rough=.75)
    T.many(av, "trim", [(square, lambda c: dict(col=mix(hexc("#EDE7DA"), BURG, bell(sq(c.P), -.0035, .0012) * .9), rough=.42)),
                        (lambda P: np.where(P[:, 0] > 0, welt(P), 9), lambda c: dict(col=pinstripe(c, G.uv(c.P)[0], c.P[:, 2]), rough=.8)), (flower, petal),
                        (leaf, lambda c: dict(col=mix(hexc("#3E6B34"), hexc("#8FB266"), step(.0014, .0006, np.abs(fq(c.P)[:, 0]))), rough=.6))], ((-.21, -.22, .94), (.24, .0, 1.11)), 560, None, .0024, cast=False, uv=1.35)
    lk = [A(s * .622, float(T.arm_c(AX, np.array([.622]))[0][0]) - .062, 1.046) for s in (1, -1)]
    cuff = lambda P: np.maximum(smax(base.arm(P) - F(.0080), np.abs(X(P) - .608) - .024, .003), -(base.arm(P) - F(.0015)))
    T.many(av, "cuffs", [(cuff, lambda c: dict(col=mix(white(c)["col"], hexc("#B9B2A4"), stitches(X(c.P) - .6265, arm_a(c.P) * .06, .0062, .0009) * .8), rough=.78)),
                         (lambda P: np.minimum(*[T.crest_button(P, p, (0, -1, -.1), .0095) for p in lk]), metal)], ((-.645, -.0, .96), (.645, .17, 1.13)), 260, None, .0036, uv=1.1)
    return av


def pants_mafia():
    """Trousers of the suit: pin-striped, pressed, with turn-ups. No belt: the jacket covers the waist."""
    av = Avatar("Pants_Mafia", 1024)
    av.title, av.npc = "Çizgili Pantolon", True
    calmer(av)
    sdf, low, ang = trousers((.112, .074), folds=.62, crease=.0070, seed=7, turn=.046)
    S = trouser_seams(low, ang)
    base_col = lambda c: pinstripe(c, ang(c.P) * F(.024 * 22 / TAU), c.P[:, 2])
    trousers_part(av, sdf, trouser_paint((SUIT, SUIT_LT, SUIT_DK, SUIT_TH), S, low, ang, None, 6, turn=.046, dust=hexc("#6A5A48"), crease=True, knees=.10, base_col=base_col), S, low, ang, 3000)
    return av


def shoes_mafia():
    """Two-tone brogues."""
    av = Avatar("Shoes_Mafia", 1024)
    av.title, av.npc = "İki Renkli Ayakkabı", True
    T.fine_shoes(av, hexc("#1B1613"), hexc("#6A5A4E"), toe=hexc("#D6CEBC"), lace=hexc("#4A3A30"), wear=.35, brogue=True, tris=2450, **dict({k: v for k, v in SHOE.items() if k != "toe"}, top=.158))
    return av


# ================================================================================================ the canteen keeper
RED, RED_LT, RED_DK, CREAM = B125.RED, B125.RED_LT, B125.RED_DK, B125.CREAM
CAN, CAN_LT, CAN_DK, TOW = B125.CAN, B125.CAN_LT, B125.CAN_DK, B125.STR
tartan, blot = B125.tartan, B125.blot
YC = .070                                                                                            # axis of the belly


def top_keeper():
    """Red checked shirt with rolled sleeves and an open collar, a stained canvas apron to the knees, a kitchen cloth on the left shoulder."""
    av = Avatar("Top_Keeper", 2048)
    av.title, av.npc = "Kantinci Gömleği", True
    calmer(av)
    XC = .505
    calm = lambda P: smin(smin(base.torso(P), base.long_sleeve(P, .0125, 9.), .040), base.legs(P), .035)
    G = T.garment(AX, hole=(.232, .16, 1.04, .950), front_r=[(.6, .235), (.80, .240), (.95, .205), (1.05, .150), (1.2, .150)])
    turn_ = lambda P, r, x0, h: smax(base.arm(P) - F(r) - .0055 * vnoise(P, (30, 14, 14), 3), np.abs(X(P) - x0 + .02 * P[:, 1] - .010 * (vnoise(P, 9, 6) - .5)) - h, .010)
    roll = lambda P: np.maximum(np.minimum(np.minimum(turn_(P, .0220, XC + .006, .034), turn_(P, .0290, XC - .004, .026)), turn_(P, .0350, XC - .014, .015)), -(base.arm(P) - F(.0045)))
    VC = [(-.001, 1.058), (.024, 1.105), (.052, 1.165), (.075, 1.26), (-.001, 1.26)]                 # the open collar

    def opened(P, d):
        return smax(d, -np.maximum(polygon(mx(P)[:, [0, 2]], VC), P[:, 1] - .05), .003)
    folds = lambda P: shirt_folds(P, 120) + sleeve_folds(P, 1.5, 43, XC - .02)
    shirt = tucked(calm, folds, roll, XC, opened)

    def shirt_paint(c):
        P = c.P
        u, v, *_ = G.uv(P)
        w = (roll(P) < .003) * (P[:, 2] > .93)
        x, z = X(P), P[:, 2]
        col = np.where((w > 0)[:, None], tartan(cloth(c, RED * 1.05, RED_LT, RED_DK, 6, 1.4), arm_a(P) * F(.075) + F(.02), x + .018, P), tartan(cloth(c, RED, RED_LT, RED_DK, 3, 1.1), u, v, P))
        d, al = G.seams(P)
        col = mix(col, RED_DK, step(.0050, .001, np.abs(d)) * .65 * (1 - w))
        col = mix(col, CREAM, stitches(np.abs(d) - .0062, al, .0090, .0010) * .45 * (1 - w))
        col = mix(col, RED_LT * A(1.02, .95, .9), w * (.10 + step(.30, .55, vnoise(P, (90, 5, 5), 8)) * .25))                  # the pale wrong side of the cloth
        col = mix(col, CREAM, stitches(x - XC + .02 * P[:, 1] - .030, arm_a(P) * F(.075), .0085, .0010) * .55 * w)
        sw = bell(np.hypot(x - .235, z - .945), 0, .050) * .9 + bell(P[:, 0], 0, .075) * bell(z, .97, .11) * (P[:, 1] > .1) * .7
        col = mix(col, RED_DK, np.clip(sw * step(.22, .45, fbm(P, 16, 3, 7) + .10), 0, 1) * .45)
        return dict(col=grime(col, c, np.full(len(P), .05, F), hexc("#6E5C50")), rough=.84)

    def shirt_d(P):
        d, al = G.seams(P)
        return twill(P) - .0014 * step(.0042, .001, np.abs(d)) + .0008 * stitches(np.abs(d) - .0062, al, .0090)
    av.add(Part("shirt", shirt, ((-.57, -.25, .65), (.57, .34, 1.20)), shirt_paint, 3150, shirt_d, None, .0048, smooth=4, uv=1.05))
    CP = [(.026, 1.098), (.046, 1.160), (.074, 1.198), (.120, 1.198), (.154, 1.130), (.118, 1.036), (.074, 1.030)]
    colr, cold = shirt_collar(calm, CP, (.093, .099), lift=.0105)

    def collar_paint(c):
        P, d = c.P, cold(c.P)
        col = tartan(cloth(c, RED * 1.04, RED_LT, RED_DK, 5, 1.6), P[:, 0] + .02, P[:, 2] + .5 * P[:, 1], P)
        col = mix(col, CREAM, stitches(d + .0068, P[:, 2] * .5 + X(P) * .86, .0085, .0010) * .6)
        return dict(col=grime(mix(col, RED_DK, step(-.0026, -.0004, d) * .45), c, np.full(len(P), .06, F)), rough=.84)
    av.add(Part("collar", colr, ((-.20, -.16, 1.00), (.20, .30, 1.24)), collar_paint, 640, lambda P: twill(P, .7), None, .0040, uv=1.1))
    vest_e = lambda P: P[:, 2] - 1.092 - 1.8 * P[:, 0] ** 2                                          # the undershirt in the open collar

    def vest_p(c):
        col = cloth(c, B125.LINEN, B125.LINEN_LT, B125.LINEN_DK, 2) * (.90 + .12 * (.5 + .5 * np.cos(c.P[:, 0] * F(TAU / .0052))))[:, None]
        return dict(col=mix(col, B125.LINEN_DK, bell(vest_e(c.P), -.010, .0014) * .6), rough=.85)
    av.add(Part("vest", lambda P: smax(np.abs(base.skin(P) - F(.003)) - F(.0045), np.maximum(np.maximum(vest_e(P), 1.030 - P[:, 2]), np.maximum(X(P) - .080, P[:, 1] - .05)), .003), ((-.10, -.09, 1.01), (.10, .07, 1.12)), vest_p, 110, None, None, .0040,
                cast=False, uv=1.0))

    # ================ apron: a bib, and a skirt that falls straight from the belly
    WR = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - YC)).astype(F)
    DZ = [.28, .50, .66, .76, .84, .93]
    drop = lambda P: loft(P, DZ, [.284, .292, .297, .294, .276, .245], [.238, .248, .255, .252, .232, .205], [YC] * 6)
    hull = lambda P: smin(calm(P), smax(drop(P), P[:, 2] - .790, .10), .05)
    ZT = .872                                                                                        # the band round the waist

    def skirt_folds(P):
        a, z = WR(P), P[:, 2]
        k = step(.82, .46, z)
        w = np.cos(a * 8.5 + 3.0 * vnoise(np.stack([a * 1.3, z * 1.6, a * 0], 1), 1., 4)) * .5 + .5
        h = k * (.0340 * w ** 1.6 * (.45 + .8 * vnoise(P, 6, 2)) * np.maximum(step(.18, .70, np.abs(a)), .85 * step(.59, .47, z)) + .0070 * w)
        h = h + .0065 * rumple(P @ rotm(0, 24, 0), (6, 6, 13), 15) * bell(z, ZT + .01, .045) * step(.55, 1.2, np.abs(a))        # drawn in by the strings
        h = h + .0050 * rumple(P, (5, 5, 22), 19) * bell(z, .915, .030) * step(.9, .3, np.abs(a))                               # breaks over the top of the belly
        u_ = F(.44) - np.abs(a) * F(.27)
        h = h + .0085 * (.5 + .5 * np.cos(np.arctan2(z - ZT, u_) * 8 + 4 * vnoise(P, 9, 12))) ** 2.5 * bell(np.hypot(u_, z - ZT), .085, .055)       # pulled towards the knots
        return h + .0050 * rumple(np.stack([P[:, 0], P[:, 1], z + 2.2 * P[:, 0] ** 2], 1), (5, 5, 20), 14) * step(1.05, 1.01, z) * step(.92, .96, z)    # the bib sags between the straps
    BIB = [(-.01, 1.044), (.100, 1.040), (.108, 1.032), (.116, .994), (.142, .945), (.194, .908), (.262, .884), (.36, .876), (.36, .70), (-.01, .70)]
    HEM = lambda P: .352 + .006 * np.sin(WR(P) * 3 + .6) - .010 * np.abs(WR(P))

    def ap_reg(P):
        z, a = P[:, 2], np.abs(WR(P))
        bib = np.maximum(polygon(mx(P)[:, [0, 2]], BIB), P[:, 1] - .055)
        low = HEM(P) - z
        w = (a - 1.86 - .10 * step(.9, .4, z)) * .27
        cor = np.hypot(np.maximum(w + .030, 0), np.maximum(low + .030, 0)) - .030                    # round corners
        return np.minimum(bib, np.maximum(cor, np.maximum(np.maximum(w, low), z - .884))).astype(F)
    AL = F(.0110)                                                                                    # how far the canvas lies off the shirt
    out_ = lambda P: hull(P) - AL - skirt_folds(P)

    def apron(P):
        r = ap_reg(P)
        return smax(np.abs(out_(P)) - F(.0040) - F(.0014) * step(-.0165, -.0145, r), r, .003)
    ap_top = lambda P: out_(P) - F(.0040)                                                            # its outside, without edges
    au = lambda P: np.where(P[:, 2] > .905, P[:, 0], WR(P) * F(.27)).astype(F)                       # metres across the cloth
    PT = [((.150, .455), [(-.036, .034), (.034, .037), (.038, -.034), (-.034, -.037)], "#3E5670", "#6F8AA6", "plain")]      # a patch near the hem
    PK = (.128, .545, .695)                                                                          # the big pocket: half width, bottom, top

    def pk_reg(P):
        u, z = au(P), P[:, 2]
        x, y = np.abs(u) - PK[0], np.maximum(PK[1] - z, z - PK[2] - .010 * np.cos(u / PK[0] * 4.71))
        cor = np.hypot(np.maximum(x + .026, 0), np.maximum(PK[1] - z + .026, 0)) - .026
        return np.maximum(np.maximum(np.maximum(x, y), cor), P[:, 1] - .02).astype(F)
    pocket = lambda P: smax(np.abs(ap_top(P) - F(.0050) - .0060 * step(.58, .69, P[:, 2]) * bell(np.abs(au(P)), .064, .045)) - F(.0036), pk_reg(P), .003)
    BP = [(-.104, .922), (-.104, .998), (-.022, 1.002), (-.020, .924), (-.062, .912)]                # small one on the bib
    bp_reg = lambda P: np.maximum(polygon(P[:, [0, 2]], BP), P[:, 1]).astype(F)
    bpocket = lambda P: smax(np.abs(ap_top(P) - F(.0050) - .0055 * step(.95, 1.0, P[:, 2]) * bell(P[:, 0], -.063, .030)) - F(.0034), bp_reg(P), .003)

    def stains(col, P, rough):
        u, z = au(P), P[:, 2] + .045 * step(.80, .90, P[:, 2])
        U = np.stack([u, z], 1)
        fr = P[:, 1] < .05
        on_ = lambda d: np.where(fr, d, F(9))
        col = mix(col, hexc("#C7AC74"), step(.50, .78, fbm(P, (5, 5, 4), 3, 12)) * .42)              # years of washing
        for x0, z0, r, s in ((.062, .905, .042, 3), (-.120, .800, .050, 5), (.020, .655, .060, 7), (-.060, .440, .055, 8), (.165, .620, .040, 9)):       # grease: darker, smoother
            d = on_(blot(U, x0, z0, r, s, .45))
            col = mix(col, col * A(.80, .74, .60), step(.003, -.010, d) * .70 + bell(d, 0, .0024) * .25)
            rough = rough - .20 * step(.004, -.004, d)
        tea = on_(blot(U, .058, 1.012, .021, 9, .22))
        col = mix(col, hexc("#8E5C2C"), step(.001, -.002, tea) * .24 + bell(tea, 0, .0018) * .62)
        run_ = np.maximum(np.abs(u - .055 - .003 * np.sin(z * 80)) - .0030 * step(.925, .96, z) - .0006, np.abs(z - .958) - .036)
        col = mix(col, hexc("#8E5C2C"), step(.0012, -.0012, on_(run_)) * .42)
        tom = np.minimum.reduce([blot(U, *b_) for b_ in ((-.012, .968, .0145, 21, .5), (.016, .945, .0062, 22), (-.034, .945, .0050, 23), (.004, .995, .0042, 24), (.030, .972, .0034, 25), (-.022, .928, .0070, 26), (.090, .742, .0120, 27, .5),
                                                         (.112, .728, .0060, 28), (.076, .722, .0040, 29))])
        col = mix(col, hexc("#B83A1C"), step(.0012, -.0012, on_(tom)) * .74)
        col = mix(col, hexc("#7A2412"), bell(on_(tom), 0, .0015) * .40)
        for sd in (1, -1):                                                                           # where he wipes his fingers
            q = (U - A(.205 * sd, .790)) @ np.array([[math.cos(.5 * sd), -math.sin(.5 * sd)], [math.sin(.5 * sd), math.cos(.5 * sd)]], F)
            k = np.floor(q[:, 0] / .0195)
            ln = .058 - .008 * np.abs(k + .5) + .012 * vnoise(np.stack([k, k * 0, k * 0], 1).astype(F), 1., 4)
            m = step(.0085, .0045, np.abs((q[:, 0] / .0195) % 1 - .5) * .0195) * step(ln, ln * .5, np.abs(q[:, 1])) * (np.abs(k + .5) < 2.4) * step(.30, .60, vnoise(np.stack([q[:, 0], q[:, 1], q[:, 0] * 0], 1), (300, 26, 1), 6 + sd))
            col = mix(col, hexc("#6B4526") if sd > 0 else hexc("#7C3A20"), m * .55 * (P[:, 1] < .12))
        return col, rough

    def apron_paint(c):
        P, z = c.P, c.P[:, 2]
        u, r = au(P), ap_reg(P)
        col = cloth(c, CAN, CAN_LT, CAN_DK, 2, 1.0)
        col = col * (.89 + .12 * (vnoise(np.stack([u, z, u * 0], 1), (330, 34, 1), 5) + vnoise(np.stack([u, z, u * 0], 1), (34, 330, 1), 6)))[:, None]       # uneven yarn
        for d in (np.where(z < .87, np.abs(u), 9), np.abs(z - .690), np.abs(z - .905)):              # creases of the folded canvas
            col = mix(mix(col, CAN_LT, bell(d, 0, .0016) * .45), CAN_DK, bell(d, .0045, .0022) * .22)
        h = z - HEM(P)
        for a_, w in ((.040, .0062), (.056, .0026)):
            col = mix(col, RED * 1.02, step(w, w - .0012, np.abs(h - a_)) * (z < .60) * (.74 + .16 * np.sin(u * 1500)))
        col = mix(col, RED * 1.02, step(.0024, .0014, np.abs(polygon(mx(P)[:, [0, 2]], BIB) + .0235)) * (z > .918) * (P[:, 1] < .05) * .78)      # one line follows the bib
        col, rough = stains(col, P, np.full(len(P), .88, F))
        col = mix(col, CAN_LT, stitches(r + .0135, u + z, .0088, .0012) * .9)
        col = mix(col, CAN_DK, bell(r, -.0168, .0012) * .55 + step(-.0026, -.0004, r) * .35)
        col = T.patch_over(P, col, np.where((P[:, 1] < .15)[:, None], np.stack([u, z], 1), F(9)), PT, CREAM, CAN_DK * .6)
        ins = np.einsum("ij,ij->i", c.S, grad(hull, P, .004)) < 0                                    # the inside of the canvas
        col = np.where(ins[:, None], col * A(.80, .78, .74), col)
        return dict(col=grime(col, c, .05 + .24 * step(.50, .35, z), hexc("#6E604C")), rough=np.clip(rough, .3, 1))

    def apron_d(P):
        u, z, r = au(P), P[:, 2], ap_reg(P)
        h = .00045 * np.sin(u * F(TAU / .0046)) * np.sin(z * F(TAU / .0046)) + .0012 * (fbm(P, 24, 3, 5) - .5) + .0012 * rumple(P, (9, 9, 24), 31, 4)
        h = h - .0010 * bell(r, -.0168, .0011) + .0007 * stitches(r + .0135, u + z, .0088)
        return h + T.patch_h(np.where((P[:, 1] < .15)[:, None], np.stack([u, z], 1), F(9)), PT, .0020)

    def pocket_paint(reg):
        def f(c):
            P, z = c.P, c.P[:, 2]
            r, u = reg(P), au(P)
            col, rough = stains(cloth(c, CAN * .97, CAN_LT, CAN_DK, 5, 1.4), P, np.full(len(P), .88, F))
            col = mix(mix(col, CAN_LT, stitches(r + .0070, u + z, .0088, .0012) * .9), CAN_DK, step(-.0026, -.0004, r) * .5)
            if reg is pk_reg:
                col = mix(col, CAN_LT, (stitches(u - .010, z, .0088, .0012) + stitches(u - .016, z + .004, .0088, .0012)) * .9)
                col = mix(col, RED, step(.0052, .0040, np.abs(z - PK[2] - .010 * np.cos(u / PK[0] * 4.71) + .0165)) * .74)
            return dict(col=grime(col, c, np.full(len(P), .10, F), hexc("#6E604C")), rough=np.clip(rough, .3, 1))
        return f
    tmp = Part("tmp", None, None, None)

    def apron_w(V, W, ix):
        """Above the belly like the shirt; the skirt hangs from the hips and is pushed by both thighs, softly mixed, so it never tears between the legs."""
        W0 = av._weights(tmp, V, None)
        k, l = step(.68, .40, V[:, 2]) * F(.76), step(-.11, .11, V[:, 0])
        S_ = np.zeros_like(W0)
        S_[:, ix["Hips"]], S_[:, ix["LeftUpLeg"]], S_[:, ix["RightUpLeg"]] = 1 - k, k * l, k * (1 - l)
        t = step(.78, .65, V[:, 2])[:, None]
        return W0 * (1 - t) + S_ * t
    AW = dict(carry=False, bone_mix=apron_w)
    av.add(Part("apron", apron, ((-.37, -.27, .31), (.37, .26, 1.07)), apron_paint, 2500, apron_d, None, .0046, uv=1.0, hide=False, **AW))
    T.many(av, "pockets", [(pocket, pocket_paint(pk_reg)), (bpocket, pocket_paint(bp_reg))], ((-.17, -.27, .52), (.17, .0, 1.02)), 420, None, .0040, cast=False, uv=1.1,
           detail=lambda P: .0005 * cloth_weave(P, 1000) + .0008 * stitches(np.minimum(np.abs(pk_reg(P) + .0070), np.abs(bp_reg(P) + .0070)), au(P) + P[:, 2], .0088), **AW)

    # ---- tapes round the neck and the waist, tied behind
    NC = np.array([stick(calm, p, .008) for p in curve([(.092, -.070, 1.034), (.098, -.030, 1.075), (.106, .030, 1.115), (.108, .100, 1.135), (.080, .185, 1.135), (0, .215, 1.128)], 4)], F)
    strap = lambda P: (lambda q: smax(np.abs(calm(q) - F(.0080)) - F(.0034), T.tube3(q, NC)[0] - F(.0115), .002))(mx(P))
    band = lambda P: np.maximum(smax(np.abs(calm(P) - folds(P) - F(.0050)) - F(.0036), np.abs(P[:, 2] - ZT + .004 * np.cos(WR(P) * 5)) - .0105, .002), 1.72 - np.abs(WR(P)))
    BK = B125.ray_in(lambda P: calm(P) - folds(P), (0, YC, ZT), (0, 1, 0))

    def bow(P):
        """Two loops and two ends, flat tape."""
        q = P - BK - A(0, .010, 0)
        d = ell(q, (0, .004, 0), (.0135, .0120, .0125))
        for s, dz, L in ((1, .0, .100), (-1, -.004, .128)):
            lp = curve([(.004 * s, .006, 0), (.032 * s, .016, .024 + dz), (.066 * s, .017, .012 + dz), (.064 * s, .012, -.014 + dz), (.034 * s, .006, -.012), (.004 * s, .004, 0)], 3)
            for i in range(len(lp) - 1):
                d = np.minimum(d, cone(q * A(1, .55, 1), tuple(lp[i] * A(1, .55, 1)), tuple(lp[i + 1] * A(1, .55, 1)), .0034, .0034))
            tl = curve([(.004 * s, .006, -.004), (.022 * s, .012, -.040), (.030 * s, .010, -.080), (.026 * s + .008, .012, -L)], 4)
            cx, cy = np.interp(-q[:, 2], -tl[:, 2], tl[:, 0]).astype(F), np.interp(-q[:, 2], -tl[:, 2], tl[:, 1]).astype(F)
            d = np.minimum(d, np.maximum(np.maximum(np.abs(q[:, 0] - cx) - .0105, np.abs(q[:, 1] - cy - .003 * np.sin(q[:, 2] * 70 + s)) - .0032), np.maximum(-q[:, 2] - L, q[:, 2] + .006)))
        return d

    def tape_paint(c):
        P = c.P
        k = .5 + .5 * np.sin((P[:, 0] + P[:, 2]) * F(TAU / .0042)) * np.sin((P[:, 1] - P[:, 2]) * F(TAU / .0042))
        return dict(col=grime(cloth(c, CAN * 1.02, CAN_LT, CAN_DK, 8, 1.6) * (.88 + .16 * k)[:, None], c, np.full(len(P), .10, F), hexc("#6E604C")), rough=.88)
    T.many(av, "tapes", [(strap, tape_paint), (band, tape_paint), (bow, tape_paint)], ((-.32, -.14, .72), (.32, .37, 1.17)), 620, None, .0036, cast=False, hide=False, uv=.8)

    # ---- the cloth on his left shoulder
    cu = lambda P: (P[:, 0] - .150 - .010 * np.sin(P[:, 2] * 22 + 1) * step(1.08, .98, P[:, 2]) - .014 * step(.06, .16, P[:, 1])).astype(F)
    lay = lambda P: smin(calm(P), np.maximum(hull(P) - AL, P[:, 1]), .004)
    cl_end = lambda P: np.where(P[:, 1] < .10, .872 + .10 * cu(P) - P[:, 2], .945 - .12 * cu(P) - P[:, 2]).astype(F)     # metres to its lower end, front and back

    def cl_lift(P):
        u = cu(P)
        f_ = .0070 * np.cos(u * F(TAU / .046) + 1.2 * np.sin(P[:, 2] * 17) + .6) + .0035 * np.cos(u * F(TAU / .021) + 2 * vnoise(P, 14, 5))      # gathered lengthwise
        return F(.0205) + f_ * step(.0, .03, -np.abs(u) + .060) + .0050 * bell(P[:, 2], 1.07, .05) * (P[:, 1] < 0)

    def towel(P):
        u = cu(P)
        e = cl_end(P) - .0130 * step(.30, .65, np.abs((u / .0110) % 1 - .5) * 2)                     # the fringe
        return smax(np.abs(lay(P) - cl_lift(P)) - F(.0066), np.maximum(np.maximum(np.abs(u) - .0530 - .006 * np.sin(P[:, 2] * 40 + P[:, 1] * 30), e), .78 - P[:, 2]), .004)

    def towel_paint(c):
        P = c.P
        u, v = cu(P), -cl_end(P)
        col = cloth(c, B125.LINEN, B125.LINEN_LT, B125.LINEN_DK, 4, 1.2)
        ya = .90 + .10 * np.sin(u * 1400) * np.sin(v * 1400)
        for w, rows in ((np.abs(u), ((.0400, .0050), (.0290, .0020), (.0200, .0011))), (np.abs(v), ((.0300, .0060), (.0440, .0022), (.0540, .0012)))):
            for a_, t in rows:
                col = mix(col, TOW, step(t, t - .0011, np.abs(w - a_)) * .84 * ya)
        col = mix(col, hexc("#BFA36A"), step(.55, .80, fbm(P, 13, 3, 4)) * .35)
        d = blot(P[:, [0, 2]], .165, .950, .016, 5, .4)
        col = mix(col, hexc("#A8562A"), np.where(P[:, 1] < 0, step(.002, -.003, d) * .42 + bell(d, 0, .0018) * .30, 0))
        return dict(col=grime(col, c, np.full(len(P), .05, F), hexc("#6E604C")), rough=.92)
    av.add(Part("towel", towel, ((.06, -.24, .83), (.25, .32, 1.21)), towel_paint, 860, lambda P: .0007 * np.sin(cu(P) * F(TAU / .0044)) * np.sin(P[:, 2] * F(TAU / .0044)) + .0008 * (fbm(P, 40, 2, 3) - .5), None, .0040, uv=1.05, hide=False))

    # ---- order pad and pen in the bib pocket, bottle opener on a string, buttons
    p_, n_ = on(ap_top, -.066, .978)
    NB = T.basis(n_ * A(1, 1, .3))
    nq = lambda P: (P - p_) @ NB
    TL = rotm(0, -7, 0)

    def pad_p(c):
        q = (nq(c.P) - A(.006, 0, .026)) @ TL
        col = mix(hexc("#2E6A62"), hexc("#7FB3A4"), np.clip(c.edge, 0, 1) * .7 + .25 * vnoise(c.P, 60, 2))
        return dict(col=mix(col, CREAM, step(.0010, -.0010, np.maximum(np.abs(q[:, 0]) - .016, np.abs(q[:, 2] - .022) - .010)) * .9), rough=.6)
    things = [(lambda P: box(nq(P), (.006, .0035, .026), (.027, .0046, .044), .002, TL), pad_p), (lambda P: box(nq(P), (.006, .0035, .026), (.0255, .0030, .0458), .001, TL), lambda c: dict(col=hexc("#E4DBC4"), rough=.85)),
              (lambda P: cone(nq(P), (-.029, .003, -.03), (-.034, .003, .058), .0054, .0054), lambda c: dict(col=np.where((nq(c.P)[:, 2] > .030)[:, None], hexc("#8E1F1C"), hexc("#DAD6CC")), rough=.3))]
    T.many(av, "pad", things, (tuple(p_ - A(.065, .05, .05)), tuple(p_ + A(.065, .05, .09))), 170, "rigid", .0024, cast=False, hide=False, uv=1.35)
    H0 = stick(ap_top, (-.200, -.135, .838), .004)
    H1 = stick(ap_top, (-.212, -.142, .690), .004)                                                   # it lies along the canvas
    hz = (H0 - H1) / norm((H0 - H1)[None])[0]
    hy = grad(ap_top, ((H0 + H1) / 2)[None], .03)[0]
    hy = hy - hz * (hy @ hz)
    hy = hy / norm(hy[None])[0]
    HB = np.stack([np.cross(hy, hz), hy, hz], 1).astype(F)
    ln = np.stack([H0 - hz * F(t) + np.cross(hy, hz) * F(w) for t in np.linspace(.0, .17, 18) for w in (-.018, 0, .018)])
    H0 = H0 + hy * F(max(0., float((-ap_top(ln)).max())))                                            # clear of the folds under it
    oq = lambda P: (P - H0) @ HB

    def opener(P):
        q = oq(P) - A(0, .006, -.098)
        U = q[:, [0, 2]]
        hd = np.maximum(np.hypot(U[:, 0], (U[:, 1] + .052) * .82) - .0205, -(np.hypot(U[:, 0], (U[:, 1] + .054) * .85) - .0110))
        d = np.minimum(hd, np.maximum(np.abs(U[:, 0]) - .0072 - .0030 * bell(U[:, 1], .032, .016), np.abs(U[:, 1] - .002) - .046))
        return smax(d, np.abs(q[:, 1]) - .0034, .0012)
    string = lambda P: np.minimum(chain(oq(P), curve([(0, .002, .026), (.004, .006, .0), (-.002, .007, -.030), (0, .006, -.060)], 3), [.0024] * 10), ell(oq(P), (.0, .004, .026), (.0060, .0050, .0052)))
    T.many(av, "opener", [(opener, lambda c: metal(c, **STEEL_)), (string, T.flat(hexc("#C9B98E"), .9))], (tuple(H0 - A(.06, .06, .19)), tuple(H0 + A(.06, .06, .045))), 190, None, .0024, cast=False, hide=False, uv=1.2, **AW)
    btn, pts = [], []
    for s in (1, -1):
        p, n = on(ap_top, s * .090, 1.018)
        btn.append((lambda P, p=p, n=n: T.button(P, p + n * F(.003), n, .0110, .0044), metal))
        pts.append(p)
    pins(av, "buttons", btn, 60, pts=pts)
    return av


def pants_keeper():
    """Brown corduroys with flour on them, a plain belt."""
    av = Avatar("Pants_Keeper", 1024)
    av.title, av.npc = "Kantinci Pantolonu", True
    calmer(av)
    sdf, low, ang = trousers((.116, .078), folds=.85, seed=9)
    S = trouser_seams(low, ang)
    rib = lambda P: np.abs(np.sin(np.where(P[:, 2] < .56, ang(P) * F(.092), np.arctan2(P[:, 0], -(P[:, 1] - .08)) * F(.22)) * F(math.pi / .0074)))

    def more(c, r):
        P = c.P
        flour = step(.55, .75, fbm(P, 22, 3, 8)) * step(.45, .30, P[:, 2]) * step(.06, -.02, P[:, 1])
        return dict(r, col=mix(r["col"] * (.80 + .28 * rib(P))[:, None], hexc("#CFC3A8"), flour * .28 + .20 * bell(np.hypot(X(P) - .150, P[:, 2] - .345), 0, .03) * (P[:, 1] < .05)))
    trousers_part(av, sdf, trouser_paint(B125.TRO, S, low, ang, None, 5, more=more), S, low, ang, 2900, lambda P: .0008 * rib(P))
    belt(av, 800, leather_c=(hexc("#3A281C"), hexc("#94704E")), metal_c=(hexc("#A8A294"), hexc("#4E4A42"), hexc("#E8E4D8")))
    return av


# ================================================================================================ what they hold (parts of their own, npc only)
def grip(av, p, tris, d=(0, 0, 0), bone=None):
    """An old trader's part on a hand bone, moved by d metres."""
    from avatar_traders_g161 import like
    d = A(*d)
    av.add(Part(p.name, lambda P: p.sdf(P - d), (tuple(A(*p.box[0]) + d), tuple(A(*p.box[1]) + d)), lambda c: p.paint(like(c, c.P - d)), tris, p.detail and (lambda P: p.detail(P - d)),
                bone or p.bone, p.vox, p.uv, p.shade, p.brush, p.smooth, p.hide, p.cast))


def stiff(av, **at):
    """at: part name -> the point where the hand holds it. The body's shapes move such a part as one piece with that point; vertex by vertex a cigar would bend."""
    old = av._shapes

    def f(V, pid, parts):
        out = old(V, pid, parts)
        for n, d in out.items():
            for i, p in enumerate(parts):
                if p.name in at:
                    d[pid == i] = WARPS[n][0](np.asarray(at[p.name], F).reshape(1, 3))[0]
        return {n: d for n, d in out.items() if np.abs(d).max() > 2e-4}
    av._shapes = f


def extra_mafia_prop():
    """The cigar between two fingers of the right hand and his four rings. The old code measures the fingers to fit the rings: here it gets the shared body's hands."""
    import hand_g55 as H
    from avatar_traders_g161 import Old, Worn
    av = Worn("Extra_MafiaProp", "Puro ve Yüzükler", 1024)
    m = os.path.join(SAVE, "_Av_Body.npz")
    assert os.path.exists(m), "build the body first: avatar_body_g161.py"
    m = np.load(m)
    sd = dict(zip(("Left", "Right"), H.sides(av.J)))
    J, fake = av.J, dict(av.J)
    WORN = (("Right", "Ring"), ("Left", "Ring"), ("Left", "Index"), ("Right", "Pinky"))             # in the old order
    for s, f in WORN:                                                                               # a ring sits between the knuckle and the middle joint
        a, b = sd[s].joint(f, 0), sd[s].joint(f, 1)
        d = (b - a) / np.linalg.norm(b - a)
        j = a + (b - a) * .64 - d * (.016 if s == "Left" else .046)                                 # the old code goes so far past the joint it is given
        fake[s + "Hand" + f + "3"], fake[s + "Hand" + f + "2"] = j.astype(F), (j - d * .02).astype(F)

    class Boss(Old):
        arms = {}

        def _arm_mesh(self):
            return m["V"].astype(F), m["T"]
    av.J = fake
    try:
        o = Boss(av, "mafia")
    finally:
        av.J = J
    for q in sd.values():
        H.set_bones(av.arm, q, av.cx)                                                               # finger bones where the body has them, or the rings slide off
    two = lambda g: (g("Index") + g("Middle")) / 2
    at = two(lambda f: sd["Right"].joint(f, 0) * .26 + sd["Right"].joint(f, 1) * .74)               # near the middle joint, on the finger: it stays there when the hand curls
    old = two(lambda f: J["RightHand%s2" % f]) + A(.004, -.002, 0)
    grip(av, o["cigar"], 300, (at[0] - old[0], at[1] - old[1], at[2] - 1.036), "RightHandMiddle1")
    stiff(av, cigar=at)
    for i, (s, f) in enumerate(WORN):
        grip(av, o["ring%d" % i], 170, bone="%sHand%s1" % (s, f))
    return av


def extra_officer_prop():
    """Clipboard on the left palm, pencil in the right hand."""
    from avatar_traders_g161 import LEFT, RIGHT, Old, Worn
    av = Worn("Extra_OfficerProp", "Pano ve Kalem", 1024)

    class Clerk(Old):
        arms = {}
    o = Clerk(av, "guardship")
    up = A(*LEFT) - A(0, 0, .0130)                                                                  # clear of the fingertips, which are thicker than the old ones
    grip(av, o["clipboard"], 460, up)
    grip(av, o["pencil"], 170, RIGHT)
    stiff(av, clipboard=av.J["LeftHandMiddle1"], pencil=av.J["RightHandIndex2"])
    return av


ITEMS = dict(Top_GuardRanger=top_guardranger, Pants_GuardRanger=pants_guardranger, Top_GuardBlue=top_guardblue, Pants_GuardBlue=pants_guardblue, Shoes_Guard=shoes_guard, Top_Officer=top_officer, Pants_Officer=pants_officer,
             Top_Mafia=top_mafia, Pants_Mafia=pants_mafia, Shoes_Mafia=shoes_mafia, Top_Keeper=top_keeper, Pants_Keeper=pants_keeper,
             Extra_MafiaProp=extra_mafia_prop, Extra_OfficerProp=extra_officer_prop)

if __name__ == "__main__":
    run(ITEMS)

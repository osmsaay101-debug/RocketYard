"""
G-50: the seven ship traders on the prisoner V3 skeleton, each with a looping idle. Method: character_kit_g50.py, bones: build_reaction_anims.py.

  blender -b --factory-startup -P Tools/Blender/build_traders_g50.py -- mafia          mesh, textures, idle, contact sheet
  ... -- mafia clay      shape only, grey     ... -- mafia paint    keep shape and UVs     ... -- mafia anim    idle and sheet only
  (mafia stoner drunkard blackmarket; tex=1024, tile=400, nosheet; the other three: build_traders_b_g50.py)

Writes SourceArt/Art/Characters/G50/SK_Trader_<Ship>.fbx, Anim_Trader_<Ship>_Idle.fbx, Textures/T_Trader_<Ship>_BC/N/ORM.png,
Saved/G50/char/Trader_<Ship>.png. A trader is a function that returns (Character, pose(arm, t)); t runs 0..1 over one loop.
Things in a hand are modelled at the T-pose hand (palm down, fingers outward) and weigh 100 % on the hand bone.
"""
import math
import os
import random
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from character_kit_g50 import *  # noqa: E402,F403
import build_prisoner_v3_carry_shove as base  # noqa: E402
from build_prisoner_v3_carry_shove import aim, bone, hand_up, key_pose, lean, load_armature, move_hips, plant_feet, pose_hand, reset, set_world_rot, snapshot, solve_limb  # noqa: E402
from mathutils import Quaternion  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
TAU = 2 * math.pi
CX = .0325
FPS = 30
DIRT = hexc("#6A4A30")
GOLD, GOLD_DK, GOLD_LT = hexc("#E5AE3A"), hexc("#7E5314"), hexc("#FFE79A")
FINGERS = ("Index", "Middle", "Ring", "Pinky")


# ================================================================================================ paint
def paint_eye(iris, centre, r, look=(0, -1, 0), white=hexc("#EFE8DA"), veins=.5, pupil=11.5):
    L = A(*look) / math.sqrt(sum(v * v for v in look))

    def paint(c):
        d = (mx(c.P) - A(*centre)) / F(r)
        d = d / norm(d)[:, None]
        a = np.degrees(np.arccos(np.clip(d @ L, -1, 1)))
        side = np.sign(c.P[:, 0])
        rx = np.arctan2(d[:, 2] - L[2], d[:, 0] - L[0])
        col = mix(white, hexc("#D9B7A2"), step(30, 62, a))
        col = mix(col, hexc("#B4503C"), step(.80, .95, ridged(c.P, 260, 4)) * step(28, 55, a) * veins)
        ir = mix(iris * 1.25, iris * .5, step(6, 24, a) * .5 + .5 * vnoise(np.stack([rx * 6, a * .02, side], 1), 1.0, 2))
        fib = vnoise(np.stack([np.cos(rx) * 16, np.sin(rx) * 16, a * .10 + side * 9], 1), 1.0, 12)
        ir = mix(ir, iris * 1.9 + F(.06), step(.55, .92, fib) * step(pupil, pupil + 4, a) * .55)
        ir = mix(ir, iris * 1.9 + F(.05), step(.1, .9, -np.cos(rx - 2.0)) * step(23, 15, a) * .40)
        col = mix(col, ir, step(25.5, 23.5, a))
        col = mix(col, hexc("#1A100C"), np.maximum(step(pupil + 1, pupil - .5, a), bell(a, 24.5, 1.6) * .8))
        col = col * (1 - .45 * step(.10, .55, d[:, 2]))[:, None]
        q = c.P.copy()
        q[:, 0] -= side * centre[0]
        q = (q - A(0, centre[1], centre[2])) / F(r)
        q = q / norm(q)[:, None]
        g = np.degrees(np.arccos(np.clip(q @ (A(-.20, -.94, .26) / F(.995)), -1, 1)))
        return dict(col=mix(col, A(1, 1, 1), step(7, 5.6, g)), rough=.09)
    return paint


def cloth(c, b, light=None, dark=None, seed=0, wear=1.0):
    light, dark = b * 1.35 + F(.03) if light is None else light, b * .55 if dark is None else dark
    v = fbm(c.P, (7, 7, 5), 3, seed)
    col = mix(b, light, step(.52, .75, v) * .45)
    col = mix(col, dark, step(.46, .28, v) * .40)
    col = mix(col, light, np.clip(c.edge * 1.2, 0, 1) * .55 * wear)
    return col * (1 + .05 * (cloth_weave(c.P) - .5))[:, None]


def grime(col, c, amount, tint=DIRT, f=20, seed=9):
    n = fbm(c.P, f, 3, seed)
    t = np.clip(amount * (.35 + 1.0 * step(.35, .75, n)) + amount * (1 - c.ao) * .6, 0, .78)
    return mix(col, tint, t)


def skin(c, b, seed=0, blush=None, red=hexc("#C2583A")):
    c.skin = np.ones(len(c.P), F)
    v = fbm(c.P, 16, 3, seed + 21)
    b = b * (1 + .07 * (vnoise(c.P, 95, seed + 31) - .5) + .10 * (vnoise(c.P, 700, seed + 32) - .5))[:, None]      # mottling, pores
    col = mix(b, b * A(1.08, 1.05, 1.0), step(.5, .75, v) * .7)
    col = mix(col, b * A(.90, .78, .70), step(.48, .25, v) * .5)
    if blush is not None:
        col = mix(col, red, np.clip(blush, 0, 1))
    return col * (1 - .06 * step(.72, .9, vnoise(c.P, 330, seed + 5)))[:, None]


def leather(c, b=hexc("#4B3222"), light=hexc("#8A6442"), seed=0):
    v = fbm(c.P, 24, 3, seed)
    col = mix(b, b * 1.35, step(.45, .75, v))
    col = mix(col, light, np.clip(c.edge * 1.3 * (.4 + v), 0, 1) * .8)
    col = mix(col, light, step(.70, .86, vnoise(c.P @ rotm(20, 35, 15), (260, 26, 40), seed + 2)) * step(.45, .65, v) * .45)
    return mix(col, b * .4, step(.86, .98, ridged(c.P, (16, 16, 110), 3)) * .4)


def metal(c, b=GOLD, dark=GOLD_DK, light=GOLD_LT, seed=0, rough=.26):
    v = fbm(c.P, 60, 3, seed)
    col = mix(b, dark, step(.50, .30, v) * .6)
    col = mix(col, light, np.clip(c.edge * 1.4, 0, 1) * .8)
    return dict(col=col, rough=rough + .22 * step(.5, .3, v), metal=.85)


STEEL = dict(b=hexc("#9A9A98"), dark=hexc("#4D4A46"), light=hexc("#E4E2DC"))


def wood(c, b=hexc("#9A6638"), axis=1, seed=0):
    f = [90, 90, 90]
    f[axis] = 7
    g = vnoise(c.P, f, seed)
    col = mix(b * .62, b * 1.22, step(.25, .75, g))
    return mix(col, b * 1.6, np.clip(c.edge, 0, 1) * .4)


def hair_paint(b, light, seed=0, rough=.60, grey=None):
    def f(c):
        s = np.clip(c.h / .0021, 0, 1)
        v = fbm(c.P, (18, 18, 9), 2, seed)
        col = mix(b * .70, b * 1.40, s)
        col = mix(col, light, step(.45, .95, s) * step(.35, .70, v) * .75)
        if grey is not None:
            col = mix(col, hexc("#A9A29A"), grey(c.P) * (.35 + .65 * s))
        return dict(col=mix(col, light, c.edge * .35), rough=rough - .12 * s)
    return f


def by_part(c, items, blend=.0015):
    """items: [(sdf, paint)]. Every point takes the paint of the volume it lies on: many small things in one Part."""
    D = np.stack([f(c.P) for f, _ in items], 1)
    k = D.argmin(1)
    col, ro, me, sk = np.zeros((len(k), 3), F), np.zeros(len(k), F), np.zeros(len(k), F), np.zeros(len(k), F)
    for i in np.unique(k):
        m = k == i
        s = Ctx()
        s.skin = None
        for a in ("P", "N", "S", "h", "ao", "edge", "up"):
            setattr(s, a, getattr(c, a)[m])
        r = items[i][1](s)
        sk[m] = 0 if s.skin is None else s.skin
        col[m], ro[m], me[m] = np.broadcast_to(r["col"], (m.sum(), 3)), r.get("rough", .7), r.get("metal", 0.)
    c.skin = sk
    return dict(col=col, rough=ro, metal=me)


def many(ch, name, items, box, tris, bone=None, vox=.0028, **kw):
    """One Part out of [(sdf, paint)]."""
    ch.add(Part(name, lambda P: np.minimum.reduce([f(P) for f, _ in items]), box, lambda c: by_part(c, items), tris, kw.pop("detail", None), bone, vox, **kw))


flat = lambda col, rough=.7, metal_=0.: (lambda c: dict(col=np.broadcast_to(col, (len(c.P), 3)) * (.92 + .16 * vnoise(c.P, 60, 2))[:, None], rough=rough, metal=metal_))


# ================================================================================================ shape helpers
def front(sdf, x, z, lo=-.6, hi=.1):
    """y of the surface seen from the front at (x, z), and its normal."""
    p = np.stack([np.full(500, x), np.linspace(lo, hi, 500), np.full(500, z)], 1).astype(F)
    i = np.where(np.diff(np.sign(sdf(p))))[0]
    p = p[i[0]] if len(i) else p[-1]
    return p, grad(sdf, p[None], .004)[0]


def on_front(sdf, pts, lift=0.):
    return np.array([(lambda r: r[0] + r[1] * F(lift))(front(sdf, x, z)) for x, z in pts], F)


def basis(n, up=(0, 0, 1)):
    """Columns: right, outward normal, up."""
    n = A(*n) / math.sqrt(sum(float(v) ** 2 for v in n))
    u = A(*up) - n * float(A(*up) @ n)
    u = u / np.sqrt((u ** 2).sum())
    return np.stack([np.cross(u, n), n, u], 1)


def beads(P, pts, r):
    return np.minimum.reduce([sphere(P, p, r) for p in pts])


def button(P, c, n, r=.012, h=.004):
    q = (P - A(*c)) @ basis(n)
    d = np.maximum(np.hypot(q[:, 0], q[:, 2]) - r, np.abs(q[:, 1]) - h)
    return np.maximum(d, -(np.maximum(np.hypot(q[:, 0], q[:, 2]) - r * .68, h * .35 - q[:, 1])))


def body(ch, belly=((0, .055, .82), (.165, .130, .20)), chest=((0, .095, 1.0), (.190, .135, .175)), hips=((0, .085, .665), (.190, .145, .130)),
         sh=(.080, .074), slope=(.075, .062), neck=.070, leg=(.108, .088, .078), seat=.0, k=.08, pec=0.):
    """Naked volumes under the clothes: torso, neck, legs, and tubes along the arms."""
    J = ch.J

    def torso(P):
        q = mx(P)
        d = smin(ell(q, *belly), ell(q, *chest), k)
        d = smin(d, cone(q, (.06, .112, 1.082), (.212, .118, 1.070), *sh), .06)
        d = smin(d, cone(q, (0, .100, 1.215), (.165, .115, 1.125), *slope), .05)
        d = smin(d, ell(q, *hips), k)
        if pec:
            d = smin(d, ell(q, (.075, .02, 1.03), (.085, .10, .065)), pec)
        if seat:
            d = smin(d, ell(q, (.085, .16, .655), (.105, seat, .105)), .05)
        return d

    def neck_(P):
        return cone(P, (0, .105, 1.10), (0, .055, 1.34), neck * 1.06, neck)

    def legs(P):
        return chain(mx(P), [(.130, .075, .635), (.150, .062, .400), (.163, .094, .150)], leg, .05)

    pts = {}
    for s, n in ((1, "Left"), (-1, "Right")):
        a, b, c = J[n + "Arm"], J[n + "ForeArm"], J[n + "Hand"]
        m = lambda t, u, v: tuple(u + (v - u) * t)
        pts[s] = np.array([tuple(a), m(.38, a, b), m(.72, a, b), tuple(b), m(.30, b, c), m(.62, b, c), tuple(c)], F)

    def arms(P, rad, end=None, folds=.0, seed=0):
        d = np.full(len(P), 9, F)
        for s in (1, -1):
            m = P[:, 0] * s > .02
            if m.any():
                C = curve(np.concatenate([pts[s], np.array(rad, F)[:, None]], 1), 3)
                d[m] = chain(P[m], C[:, :3], C[:, 3])
        x = np.abs(P[:, 0])
        if folds:
            d = d - ring_folds(P, x, folds, .046, bell(x, .40, .055) + .8 * step((end or .58) - .10, (end or .58) - .03, x), seed, .25 * np.sin(np.arctan2(P[:, 1] - .10, P[:, 2] - 1.06)))
        return d if end is None else smax(d, x - end, .010)

    r0 = (.070, .070, .064, .056, .056, .050, .042)
    solid = lambda P: smin(smin(smin(torso(P), neck_(P), .05), legs(P), .055), arms(P, r0), .05)
    return NS(torso=torso, neck=neck_, legs=legs, arms=arms, solid=solid, pts=pts)


def trousers(b, puff=.010, hem=.150, waist=.74, crease=.0, seed=0, cuff=.0):
    def f(P):
        q, z = mx(P), P[:, 2]
        d = smin(b.torso(P), b.legs(P), .055) - F(puff)
        ang = np.arctan2(q[:, 0] - .155, -(P[:, 1] - .075))
        d = d - ring_folds(q, z, .0095, .050, step(.33, .22, z), 2 + seed, .12 * np.sin(ang * 2)) - ring_folds(q, z, .0065, .058, bell(z, .42, .05), 5 + seed)
        d = d - crease * bell(q[:, 0], .152, .010) * step(.60, .50, z) * step(.08, .0, P[:, 1])
        d = smax(smax(d, hem - z, .006), z - waist, .006)
        if cuff:
            d = smin(d, torus(q, (.163, .094, hem + .012), .082, cuff), .008)
        return d
    return f


def shoe_paint(b, light, sole=hexc("#1C1815"), toe=None, seed=4, clean=.5):
    def f(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        col = leather(c, b, light, seed)
        if toe is not None:
            col = mix(col, leather(c, toe, light, seed + 1), step(-.075, -.090, P[:, 1]) * step(.045, .055, z))
            col = mix(col, b * .3, bell(P[:, 1], -.082, .0025) * step(.045, .055, z))
        lc = laces(q - A(.163, .018, 0), .165)
        col = mix(col, light * .9, step(.0015, -.0010, lc) * .9)
        s = step(.047, .042, z)
        col = mix(col, mix(sole, sole * 2.6, c.edge * .8), s)
        col = grime(col, c, np.clip(step(.10, .0, z) * .8 * (1 - clean) + .08, 0, 1), hexc("#6A5238"), 26)
        return dict(col=col, rough=mix(F(.55 - .25 * clean), F(.88), s))
    return f


def shoes(ch, paint, **kw):
    kw = dict(dict(c=(.163, .018), w=.070, l=.165, shaft=.088, top=.150), **kw)
    ch.add(Part("shoes", lambda P: boot(mx(P), 1, **kw)[0], ((-.27, -.20, -.01), (.27, .23, kw["top"] + .03)), paint, 1300, None, None, .0045, smooth=2, carry=False, uv=.75))


def hands(ch, base_col, seed=5, nail=hexc("#E3B79A"), extra=None, root=.52, hairy=.0, red=.30, puff=.0, tris=3600, glove=None):
    """V3's hands from the wrist on. extra(c, col) paints on top."""
    J = ch.J
    tips = {}

    def tip(s, f):
        if (s, f) not in tips:
            j = J["%sHand%s3" % (s, f)]
            d = j - J["%sHand%s2" % (s, f)]
            d = d / np.sqrt((d ** 2).sum())
            own = [i for i, n in enumerate(ch.bones) if n.startswith(PRE + "%sHand%s" % (s, f))]
            q = ch.v3_co[ch.v3_w[:, own].sum(1) > .6]
            al = (q - j) @ d
            tips[s, f] = q[al > al.max() - .010].mean(0) + d * .004
        return tips[s, f]

    def paint(c):
        P, x = c.P, np.abs(c.P[:, 0])
        col, gloss = skin(c, base_col, seed), np.zeros(len(c.P), F)
        for s in ("Left", "Right"):
            for f in ("Thumb",) + FINGERS:
                for i in (1, 2, 3):
                    col = mix(col, hexc("#B5583C"), step(.030, .006, norm(P - J["%sHand%s%d" % (s, f, i)])) * red)
                t = tip(s, f)
                col = mix(col, hexc("#C0634A"), step(.035, .005, norm(P - t)) * red * 1.1)
                dv = t - J["%sHand%s3" % (s, f)]
                dv = dv / np.sqrt((dv ** 2).sum())
                up = A(0, 0, 1) if f != "Thumb" else A(0, -.45, .9)
                sd = np.cross(dv, up)
                sd /= np.sqrt((sd ** 2).sum())
                q = P - (t - dv * .010)
                e = np.hypot((q @ dv) / .0095, (q @ sd) / .0085)
                on = (q @ up > .002) & (norm(q) < .03)
                in_ = step(1.03, .97, e) * on
                along = (q @ dv) / F(.0095)
                nc_ = mix(nail, nail * F(1.12) + F(.05), np.maximum(bell(along, -.95, .30), step(.72, .84, along)) * .75)      # the moon, the free edge
                col = mix(col, nc_, in_ * .95)
                gloss = np.maximum(gloss, in_)
                col = mix(col, base_col * .45, bell(e, 1.12, .10) * on * .8)
        if hairy:
            hr = step(.80, .95, ridged(P + .02 * (vnoise(P, 25, 5)[:, None] - .5), (70, 330, 330), 18)) * step(.70, .64, x)
            col = mix(col, hexc("#3A241A"), hr * hairy)
        r = dict(col=grime(col, c, np.full(len(P), .08, F), base_col * .5, 30), rough=.52 - .27 * gloss)
        return extra(c, r) if extra else r

    def detail(P):
        h = .0003 * vnoise(P, 260, 1)
        for i in (1, 2, 3):
            for f in FINGERS:
                for s in ("Left", "Right"):
                    j = J["%sHand%s%d" % (s, f, i)]
                    r = np.abs(P[:, 0] - j[0])
                    m = (np.abs(P[:, 1] - j[1]) < .02) & (P[:, 2] > j[2]) & (r < .016)
                    for k, w in ((0, 1.), (.0042, .7), (-.0042, .7)):         # three uneven creases, not a ripple
                        y = (P[:, 1] - j[1]) / F(.013)
                        h = h - m * F(.00042 * w) * bell(P[:, 0] - j[0] - k * (1 + .5 * y * y) + .0012 * (vnoise(P, 170, 7) - .5), 0, .0007) * step(1.25, .6, np.abs(y))
        for s in ("Left", "Right"):
            w0 = J[s + "Hand"]
            for f in FINGERS:                                                 # tendons
                a_, b_ = w0 + (J["%sHand%s1" % (s, f)] - w0) * F(.35), J["%sHand%s1" % (s, f)]
                ba, pa = (b_ - a_)[:2], P[:, :2] - a_[:2]
                t = np.clip(pa @ ba / F(ba @ ba), 0, 1)
                h = h + .0011 * bell(norm(pa - t[:, None] * ba), 0, .0042) * step(0, .35, t) * step(1.0, .7, t) * (P[:, 2] > w0[2])
            for f in ("Thumb",) + FINGERS:                                    # nails
                t = tip(s, f)
                dv = t - J["%sHand%s3" % (s, f)]
                dv = dv / np.sqrt((dv ** 2).sum())
                up = A(0, 0, 1) if f != "Thumb" else A(0, -.45, .9)
                sd = np.cross(dv, up)
                sd /= np.sqrt((sd ** 2).sum())
                q = P - (t - dv * .010)
                e = np.hypot((q @ dv) / .0095, (q @ sd) / .0085)
                on = (q @ up > .002) & (norm(q) < .03)
                h = h + on * (.0007 * step(1.04, .94, e) - .0009 * bell(e, 1.12, .09))
        return h
    ch.add_v3_arms(paint, None, detail, root=root, puff=puff, tris=tris)


# ================================================================================================ head
def face(skull=((0, .018, 1.565), (.180, .192, .186)), jaw=((0, -.012, 1.420), (.160, .155, .130)), chin=((0, -.130, 1.338), (.055, .045, .038)),
         nape=((0, .110, 1.385), (.115, .080, .085)), ridge=.032, cheek=((.095, -.122, 1.432), (.056, .050, .044)), eye=(.0680, -.1480, 1.503), er=.0400,
         lid=(.0150, .22), low=.0200, bag=1.0, nose=None, ear=1.0, ear_out=0., mouth=NS(z=1.366, w=.056, c=.10, skew=0., open=0., up=.0065, lo=.0095),
         folds=1.0, jowl=0., extra=None):
    """Sculpted head: returns the functions and places the character needs. Numbers in sculpt space, one side."""
    E, m = eye, mouth
    ES = (.190 + ear_out, .020, 1.485)
    ER_ = rotm(0, 0, 24 + ear_out * 600) @ rotm(0, 10, 0)

    def base_(P):
        q = mx(P)
        d = smin(ell(q, *skull), ell(q, *jaw), .085)
        d = smin(d, ell(q, *nape), .05)
        return smin(d, cone(q, (.0, -.168, 1.552), (.108, -.118, 1.560), ridge, ridge * .88), .035)

    def lids(q):
        p = q - A(*E)
        shl = np.maximum(sphere(q, E, er + .0062), -sphere(q, E, er - .002))
        t = p[:, 0]
        top = p[:, 2] - (lid[0] + lid[1] * t - 3.0 * t * t)
        bot = -low - .04 * t + 3.0 * t * t - p[:, 2]
        return np.maximum(shl, -np.maximum(np.maximum(top, bot), p[:, 1] + .004))

    def ear_(q):
        p = (q - A(*ES)) @ ER_ / F(ear)
        d = ell(p, (0, 0, 0), (.018, .042, .056))
        d = smin(d, ell(p, (.002, -.010, -.042), (.015, .021, .021)), .012)
        rim = np.maximum(torus(p, (.010, .004, .006), .039, .0090, rotm(0, 90, 0), (1.22, 1)), -(p[:, 1] + .034))
        d = smax(smin(d, rim, .008), -ell(p, (.021, -.006, .000), (.015, .020, .028)), .008)
        return smin(d, ell(p, (.006, -.016, -.004), (.012, .008, .012)), .006) * F(ear)

    MZ = lambda x: m.z + m.c * 6 * x * x + m.skew * x
    MH = lambda x: np.sqrt(np.clip(1 - (x / (m.w * 1.02)) ** 2, 0, 1))

    def core(P):
        q = mx(P)
        d = smin(base_(P), ell(q, *chin), .035)
        d = smin(d, ell(q, *cheek), .035)
        if jowl:
            d = smin(d, ell(q, (.105, -.085, 1.355), (.060, .062, .048 + jowl * .01)), .035)
            d = smin(d, ell(q, (0, -.075, 1.300), (.120, .085, .048)), .03) if jowl > 1 else d
        return d
    xs = np.linspace(-m.w, m.w, 11)
    LP = on_front(core, [(x, float(MZ(x))) for x in xs])

    def lips(P, s):
        t = MH(xs)
        off = s * (m.open * .5 * t + (m.up if s > 0 else m.lo) * .72)
        r = (m.up if s > 0 else m.lo) * (.35 + .65 * t)
        c = LP.copy()
        c[:, 2] += off * (.3 + .7 * t)
        c[:, 1] += .002
        if s > 0:
            c[:, 2] -= .0025 * bell(xs, 0, .010)
        return chain(P, c, r, .003)

    def hole(P):
        z = P[:, 2] - MZ(P[:, 0])
        return np.maximum(np.maximum(np.abs(z) - m.open * .5 * np.sqrt(np.clip(1 - (P[:, 0] / m.w) ** 2, 0, 1)), np.abs(P[:, 0]) - m.w * .97), P[:, 1] + .110)

    def head(P):
        q = mx(P)
        d = smax(core(P), -ell(q, (E[0] - .001, E[1] - .044, E[2] + .002), (.052, .040, .038)), .022)
        d = smin(d, lids(q), .0085)
        if bag:
            d = smin(d, chain(q, [(E[0] - .036, -.178, E[2] - .029), (E[0] - .002, -.185, E[2] - .039), (E[0] + .032, -.160, E[2] - .029)], [.006 * bag, .009 * bag, .005 * bag], .006), .013)
        if nose:
            d = smin(d, nose(P, q), .018)
        if ear:
            d = smin(d, ear_(q), .012)
        d = smin(smin(d, lips(P, 1), .006), lips(P, -1), .006)
        if m.open:
            d = smax(d, -hole(P), .004)
        else:
            d = d + .0065 * bell(P[:, 2] - MZ(P[:, 0]), 0, .0030) * step(m.w, m.w * .8, q[:, 0]) * step(-.05, -.09, P[:, 1])
        w = P[:, 2] + .010 * np.cos(P[:, 0] * 20) - .08 * q[:, 0]
        d = d + folds * (.0024 * bell(w, 1.601, .0042) + .0020 * bell(w, 1.622, .0038)) * step(.09, .05, q[:, 0]) * step(0, -.05, P[:, 1])
        return extra(P, q, d) if extra else d

    smile = [(E[0] - .012, E[2] - .050), (m.w + .024, m.z + .055), (m.w + .034, m.z + .018)]

    def detail(P):
        q = mx(P)
        h = .00045 * vnoise(P, 240, 1) + .0004 * ridged(P, (50, 50, 90), 2) * step(1.50, 1.60, P[:, 2])
        a = np.degrees(np.arctan2(P[:, 2] - E[2], q[:, 0] - E[0] - .030))
        r = np.hypot(P[:, 2] - E[2], q[:, 0] - E[0] - .030)
        h = h - .0016 * folds * (.5 + .5 * np.cos(a * math.pi / 13)) ** 6 * step(.012, .02, r) * step(.055, .035, r) * (np.abs(a) < 48) * (P[:, 1] < 0)
        d, _ = polyline(q[:, [0, 2]], smile)
        return h - .0024 * folds * bell(d, 0, .0045) * (P[:, 1] < 0)

    def paint(SK, seed=7, nred=.35, nc=(0, -.235, 1.450), blush=.30, shadow=0., lip=None, lid_col=None, lid_a=.40, extra=None, red=hexc("#C2583A"), beard_line=1.44):
        lip = SK * A(.84, .60, .53) if lip is None else lip
        lid_col = SK * A(.70, .50, .42) if lid_col is None else lid_col

        def f(c):
            P, z = c.P, c.P[:, 2]
            q = mx(P)
            fr = step(.02, -.05, P[:, 1])
            ns = step(.050, .020, norm(P - A(*nc)))
            b = ns * nred + bell(np.hypot(q[:, 0] - cheek[0][0] - .008, z - cheek[0][2] - .006), 0, .036) * fr * blush + step(.188, .203, q[:, 0]) * .40
            col = skin(c, SK, seed, b, red)
            if shadow:
                sh = step(beard_line, beard_line - .05, z + .10 * step(.10, .17, q[:, 0])) * step(.05, -.04, P[:, 1])
                col = mix(col, hexc("#5E4A42"), sh * shadow * (.45 + .55 * step(.35, .75, vnoise(P, 420, 3))))
            e = np.hypot((q[:, 0] - E[0]) / 1.25, z - E[2])
            col = mix(col, lid_col, step(.055, .022, e) * fr * lid_a)
            col = mix(col, SK * A(1.14, 1.12, 1.08), bell(np.hypot(P[:, 0], (z - 1.655) * .8), 0, .06) * .30)
            d, _ = polyline(q[:, [0, 2]], smile)
            col = mix(col, SK * A(.55, .38, .32), bell(d, 0, .005) * fr * .40 * folds)
            lp = np.minimum(lips(P, 1), lips(P, -1))
            col = mix(col, lip, step(.0035, .0008, lp) * fr * .9)
            if m.open:
                h = hole(P)
                col = mix(col, hexc("#260C0A"), step(.002, -.002, h))
            else:
                col = mix(col, SK * A(.32, .18, .16), bell(z - MZ(P[:, 0]), 0, .0024) * step(m.w * 1.02, m.w * .85, q[:, 0]) * fr * .9)
            er_ = ell((q - A(*ES)) @ ER_ / F(ear or 1), (.021, -.006, 0), (.016, .021, .029))
            col = mix(col, SK * A(.60, .38, .32), step(.004, -.003, er_) * .60)
            r = dict(col=grime(col, c, np.full(len(P), .06, F), SK * .5, 24), rough=np.clip(.50 - .12 * ns, .2, 1))
            return extra(c, r) if extra else r
        return f

    TW = .0165

    def teeth(P):
        r = np.hypot(P[:, 0], (P[:, 1] + .105) * .9)
        y0 = -(LP[5][1] + .105) * .9 - .010          # just behind the lips
        u = np.arctan2(P[:, 0], -(P[:, 1] + .105)) * y0
        z = P[:, 2] - MZ(P[:, 0])
        d = np.maximum(np.abs(r - y0) - .006, np.abs(z - m.open * .30) - m.open * .42)
        d = smax(d, np.abs((u / TW) % 1 - .5) * TW - TW * .5 + .0014, .004)
        return np.maximum(d, P[:, 1] + .115)

    def teeth_paint(col=hexc("#EFE8D2"), gold=(), gone=()):
        def f(c):
            y0 = -(LP[5][1] + .105) * .9 - .010
            u = np.arctan2(c.P[:, 0], -(c.P[:, 1] + .105)) * y0 / TW
            k, gap = np.floor(u), np.abs(u % 1 - .5) * 2
            o = mix(col, col * A(.8, .68, .45), step(.80, 1.0, gap) * .7)
            g, x = np.isin(k, gold), np.isin(k, gone)
            o = np.where(g[:, None], mix(GOLD, GOLD_LT, bell(gap, .25, .25) * .7), o)
            o = np.where(x[:, None], hexc("#1E0A08"), o)
            return dict(col=o, rough=np.where(g, .16, .28).astype(F), metal=np.where(g, .9, 0).astype(F))
        return f

    def brows(pts, thick=.012, wd=.0085, lift=0., seed=3):
        """pts: (x, z, half height) from the nose outward; lift raises the left one."""
        R = curve(pts, 5)

        def f(P):
            q = mx(P)
            q[:, 2] = q[:, 2] - np.where(P[:, 0] > 0, lift, 0).astype(F) * step(.03, .10, q[:, 0])
            U = q[:, [0, 2]]
            reg = np.full(len(U), 9, F)
            for i in range(len(R) - 1):
                ba, pa = R[i + 1, :2] - R[i, :2], U - R[i, :2]
                h = np.clip(pa @ ba / F(ba @ ba), 0, 1)
                reg = np.minimum(reg, norm(pa - h[:, None] * ba) - (R[i, 2] + h * (R[i + 1, 2] - R[i, 2])))
            lk = locks(q[:, 2] - .55 * q[:, 0], q[:, 0], wd, seed)
            return smax(np.maximum(patch(base_, P, reg - .003 * lk, thick * (1 + .4 * lk), .010), P[:, 1] + .05), -.02 - base_(P), .002)
        return f, lambda P: .0016 * strands(mx(P)[:, 2] - .55 * mx(P)[:, 0], mx(P)[:, 0], 6, 200, .12)

    HB = ((-.30, -.32, 1.24), (.30, .27, 1.80))

    def parts(ch, p_head, iris, brow=None, brow_paint=None, look=(.03, -1, 0), tris=4800, veins=.5, teeth_p=None, pupil=11.5):
        ch.add(Part("head", head, HB, p_head, tris, detail, "Head", .0036, uv=1.45, shade=.95))
        ch.add(Part("eyes", lambda P: sphere(mx(P), E, er), ((-.13, -.21, 1.44), (.13, -.09, 1.57)), paint_eye(iris, E, er, look, veins=veins, pupil=pupil), 520,
                    None, "Head", .004, uv=1.9, shade=.35, brush=.2, cast=False))
        if brow:
            ch.add(Part("brows", brow[0], ((-.17, -.25, 1.49), (.17, -.08, 1.64)), brow_paint, 700, brow[1], "Head", .0026, uv=1.1, shade=.5, cast=False))
        if m.open:
            ch.add(Part("teeth", teeth, ((-.09, -.24, m.z - .04), (.09, -.09, m.z + .06)), teeth_p or teeth_paint(), 380, None, "Head", .0022, uv=1.6, shade=.5, brush=.3, cast=False))
    return NS(base=base_, core=core, head=head, detail=detail, paint=paint, brows=brows, parts=parts, teeth_paint=teeth_paint, MZ=MZ, LP=LP, E=E, ER=er)


def big_nose(y=0., w=1.0, tip=((0, -.232, 1.450), (.042, .040, .036)), wing=.040, top=1.545, r=(.019, .021, .028)):
    def f(P, q):
        d = chain(P, [(0, -.160 + y, top), (0, -.190 + y, 1.505), (0, -.215 + y, tip[0][2] + .012)], r, .02)
        d = smin(d, ell(P, (tip[0][0], tip[0][1] + y, tip[0][2]), tip[1]), .02)
        d = smin(d, ell(q, (wing, tip[0][1] + y + .028, tip[0][2] - .010), (.024 * w, .029, .022)), .013)
        return smax(d, -ell(q, (.019 * w, tip[0][1] + y + .006, tip[0][2] - .038), (.010, .016, .012)), .007)
    return f


# ================================================================================================ clothes
def neck_part(ch, b, SK, tris=500, z=(1.12, 1.36), extra=None):
    f = lambda P: np.maximum(np.maximum(b.neck(P), z[0] - P[:, 2]), P[:, 2] - z[1])
    p = lambda c: dict(col=skin(c, SK, 3, bell(c.P[:, 2], 1.20, .05) * .15), rough=.55)
    ch.add(Part("neck", f, ((-.18, -.12, z[0] - .01), (.18, .26, z[1] + .01)), (lambda c: extra(c, p(c))) if extra else p, tris,
                lambda P: .0004 * vnoise(P, 240, 1) - .0016 * bell((P[:, 2] / .022) % 1, .5, .12) * step(.10, -.02, P[:, 1]), None, .006, hide=False))


def sheet(base_, region, lift=.0075, half=.0055, k=.006):
    """Cloth lying `lift` over another surface, cut out by region(P) < 0: lapels, collars, flaps."""
    return lambda P: smax(np.abs(base_(P) - F(lift)) - F(half), region(P), k)


def poly_xz(pts, y=.10, mirror=True):
    return lambda P: np.maximum(polygon(np.stack([np.abs(P[:, 0]) if mirror else P[:, 0], P[:, 2]], 1), pts), P[:, 1] - y)


def suit_uv(b, P):
    """(metres round, along) for stripes and seams on body, sleeve or leg."""
    x, z = np.abs(P[:, 0]), P[:, 2]
    arm = (x > .235) & (z > .93)
    leg = (z < .60) & ~arm
    u = np.arctan2(P[:, 0], -(P[:, 1] - .06)) * .235
    u = np.where(arm, np.arctan2(P[:, 1] - .10, z - 1.06) * .082, u)
    u = np.where(leg, np.arctan2(x - .155, -(P[:, 1] - .08)) * .105, u)
    return u.astype(F), np.where(arm, x, z).astype(F)


# ================================================================================================ idle
def loop(t, n=1, ph=0.):
    return math.sin(TAU * (n * t + ph))


def bump(t, a, b, r):
    """0 outside a..b of the loop, 1 inside, with smooth ramps of length r."""
    s = lambda v: (lambda x: x * x * (3 - 2 * x))(min(max(v, 0), 1))
    return s((t - a) / r) * s((b - t) / r)


def lerp3(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def fingers(arm, side, curl=20, thumb=(10, 0), spread=0, **each):
    """Degrees per joint: one number, or Index=.. (a number or three). thumb: (to the palm, across to the fingers)."""
    palm = -hand_up(arm, side)
    if spread:
        for f, k in (("Index", 1.), ("Middle", -.6)):
            pb = bone(arm, "%sHand%s1" % (side, f))
            set_world_rot(arm, pb, Quaternion(palm, math.radians(spread * k * (1 if side == "Left" else -1))).to_matrix() @ pb.matrix.to_3x3().normalized())
    for f in FINGERS:
        v = each.get(f, curl)
        v = v if hasattr(v, "__len__") else (v, v, v)
        for i in (1, 2, 3):
            pb = bone(arm, "%sHand%s%d" % (side, f, i))
            ax = pb.matrix.to_3x3().normalized().col[1].cross(palm)
            if ax.length > 1e-4 and v[i - 1]:
                set_world_rot(arm, pb, Quaternion(ax.normalized(), math.radians(v[i - 1])).to_matrix() @ pb.matrix.to_3x3().normalized())
            palm = -hand_up(arm, side)
    out = bone(arm, side + "HandMiddle1").head - bone(arm, side + "Hand").head
    for i in (1, 2, 3):
        pb = bone(arm, "%sHandThumb%d" % (side, i))
        for goal, deg in ((palm, thumb[0]), (out, thumb[1])):
            ax = pb.matrix.to_3x3().normalized().col[1].cross(goal)
            if ax.length > 1e-4 and deg:
                set_world_rot(arm, pb, Quaternion(ax.normalized(), math.radians(deg)).to_matrix() @ pb.matrix.to_3x3().normalized())


def reach(arm, side, wrist, elbow, point, palm, **grip):
    """Wrist, elbow hint, finger direction and palm direction in sculpt space."""
    solve_limb(arm, side + "Arm", side + "ForeArm", side + "Hand", Vector(wrist) + Vector((CX, 0, 0)), Vector(elbow), Vector((0, -1, 0)))
    pose_hand(arm, side, Vector(point), Vector(palm))
    fingers(arm, side, **grip)


def grasp(arm, side, at, rest, point, palm=None, top=None, elbow=(1, 0, -1), **grip):
    """Hand placed so that the held thing's rest-pose point `rest` comes to `at`. Give palm, or top = where the thumb side points."""
    f = Vector(point).normalized()
    if palm is None:
        t = Vector(top).normalized()
        f = (f - t * f.dot(t)).normalized()
        palm = t.cross(f) if side == "Right" else f.cross(t)
    h, m = bone(arm, side + "Hand").bone.head_local, bone(arm, side + "HandMiddle1").bone.head_local
    R = base.frame(f, Vector(palm)) @ base.frame(m - h, Vector((0, 0, -1))).transposed()
    w = Vector(at) - R @ (Vector(rest) + Vector((CX, 0, 0)) - h)
    reach(arm, side, w, elbow, f, palm, **grip)


def stand(arm, sway=(0, 0, 0), hips=(0, 0), spine=(0, 0, 0), chest=(0, 0, 0), head=(0, 0, 0)):
    """Body for one frame: sway moves the hips (feet stay), then (pitch, yaw, roll) in degrees; + pitch = forward, + yaw = to his left, + roll = head to his left."""
    reset(arm)
    move_hips(arm, sway)
    for n, (p, y, r) in (("Hips", (hips[0], hips[1], 0)), ("Spine", spine), ("Spine2", chest), ("Neck", tuple(v * .35 for v in head)), ("Head", tuple(v * .65 for v in head))):
        pb = bone(arm, n)
        d = (Matrix.Rotation(math.radians(y), 3, "Z") @ Matrix.Rotation(math.radians(r), 3, "Y") @ Matrix.Rotation(math.radians(p), 3, "X"))
        set_world_rot(arm, pb, d @ pb.matrix.to_3x3().normalized())
    plant_feet(arm)


def carried(arm, b, p):
    """Where a rest-pose point p (sculpt space) of bone b is in this frame, sculpt space again."""
    pb = bone(arm, b)
    return pb.matrix @ pb.bone.matrix_local.inverted() @ (Vector(p) + Vector((CX, 0, 0))) - Vector((CX, 0, 0))


def animate(name, pose, secs):
    arm = load_armature()
    last = int(secs * FPS)
    poses = []
    for f in range(0, last, 2):
        pose(arm, f / last)
        poses.append(snapshot(arm))
    reset(arm)
    for i, p in enumerate(poses + poses[:1]):
        key_pose(arm, p, i * 2)
    base.RIG_DIR = OUT
    base.export(arm, "Anim_%s_Idle" % name, last)


# ================================================================================================ contact sheet
COUNTER = (.43, .97)  # back edge in front of the feet, top


def sheet_picture(name, tex, tile=620, clay=False, face_at=(0, -.05, 1.49), times=(.05, .3, .55, .8), idle=True):
    """front, back, face, profile, and the idle at four moments behind a counter; everything read back from the exported files."""
    path = os.path.join(PREV, name + ".png")
    fbx = os.path.join(PREV if clay else OUT, "SK_%s.fbx" % name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=fbx)
    arm = next(o for o in sc.objects if o.type == "ARMATURE")
    ob = next(o for o in sc.objects if o.type == "MESH")
    textured(ob.data.materials[0], None if clay else tex)
    studio(sc)
    sc.cycles.samples = 40
    sc.render.resolution_x = sc.render.resolution_y = tile
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.lens, shots = cam, 70, []

    def shot(d, tg, h):
        d = Vector(d).normalized()
        cam.location = Vector(tg) + Vector((CX, 0, 0)) + d * h * 70 / 36
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(PREV, "_%s_t%d.png" % (name, len(shots)))
        bpy.ops.render.render(write_still=True)
        shots.append(load_png(sc.render.filepath))
        os.remove(sc.render.filepath)
    if idle:
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "Anim_%s_Idle.fbx" % name))
        src = next(o for o in sc.objects if o.type == "ARMATURE" and o is not arm)
        f0, f1 = src.animation_data.action.frame_range
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"

        def at(t):
            sc.frame_set(int(round(f0 + (f1 - f0) * t)))
            bpy.context.view_layer.update()
            want = {pb.name: src.matrix_world @ pb.matrix for pb in src.pose.bones}
            for pb in arm.pose.bones:
                pb.matrix = want[pb.name]
                bpy.context.view_layer.update()
            return want
        # numbers: loop closed, feet still, nothing in the counter
        a, z = at(0), at(1)
        gap = max((a[n].translation - z[n].translation).length for n in a)
        hit, foot, far = 0, 0, 0
        for i in range(12):
            w = at(i / 12)
            foot = max(foot, *[(w[PRE + s + "Foot"].translation - a[PRE + s + "Foot"].translation).length for s in ("Left", "Right")])
            me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            co = np.empty(len(me.vertices) * 3, F)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            hit = max(hit, int(((co[:, 1] < -COUNTER[0]) & (co[:, 2] < COUNTER[1])).sum()))
            far = min(far, float(co[co[:, 2] > .9][:, 1].min()))
        print("[TRADER] %s idle %.1f s, loop gap %.4f m, feet move %.4f m, vertices in the counter %d, farthest forward %.2f m" % (name, (f1 - f0) / FPS, gap, foot, hit, -far), flush=True)
    with heavy():
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        shot((.45, -1, .12), (0, 0, .93), 2.02)
        shot((-.6, 1, .22), (0, 0, .93), 2.02)
        shot((.42, -1, .02), face_at, .66)
        shot((-1, -.25, .05), face_at, .66)
        if idle:
            bpy.ops.mesh.primitive_cube_add(size=1, location=(CX, -COUNTER[0] - .3, COUNTER[1] / 2), scale=(1.8, .6, COUNTER[1]))
            m = bpy.data.materials.new("counter")
            m.use_nodes = True
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.16, .09, .05, 1)
            bpy.context.object.data.materials.append(m)
            for i, t in enumerate(times):
                at(t)
                shot(((.35, -1, .30), (-.35, -1, .30))[i % 2], (0, -.12, 1.30), 1.02)
    save_png(np.concatenate([np.concatenate(shots[i:i + 4], 1) for i in range(0, len(shots), 4)][::-1], 0), path)
    print("[TRADER] sheet", path, flush=True)


# ================================================================================================ 1 MAFIA
def mafia():
    ch = Character("Trader_Mafia")
    SK = hexc("#CF9A72")
    SUIT, STRIPE, BURG = hexc("#2C2E3A"), hexc("#A9A7A4"), hexc("#7E1E2A")
    b = body(ch, belly=((0, -.030, .810), (.300, .290, .265)), chest=((0, .080, 1.00), (.250, .180, .185)), hips=((0, .085, .660), (.245, .200, .155)),
             sh=(.098, .092), slope=(.100, .080), neck=.118, leg=(.138, .112, .098), seat=.12, k=.10)
    V0 = .905                                                                    # lowest point of the opening
    vw = lambda z: np.interp(z, [V0, 1.00, 1.10, 1.19, 1.24], [-.004, .050, .088, .104, .110]).astype(F)
    SR = (.104, .103, .094, .083, .084, .076, .068)

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .05)

    def solid(P):
        q, z = mx(P), P[:, 2]
        d = smin(smin(skin_(P), b.legs(P), .06), b.arms(P, SR, None, .0075, 3), .045) - F(.014)
        dr = (.5 + .5 * np.sin((z + .55 * q[:, 0]) * TAU / .105 + 5 * vnoise(P, 6, 8))) ** 2.4      # the cloth pulls to the buttons
        return d - .0060 * dr * bell(z, .80, .10) * step(.09, .16, q[:, 0]) * step(.10, -.02, P[:, 1])

    def jacket(P):
        q, z = mx(P), P[:, 2]
        d = smax(solid(P), -np.maximum(np.maximum(q[:, 0] - vw(z), P[:, 1] - .05), V0 - .01 - z), .006)
        d = smax(d, -cone(P, (0, .085, 1.16), (0, .03, 1.42), .122, .160), .008)
        d = smax(smax(d, .575 - .03 * bell(P[:, 0], .06, .05) - z, .008), q[:, 0] - .555, .010)
        d = np.maximum(d, -skin_(P) - F(.0005))
        return np.maximum(d, -(np.abs(P[:, 0]) * 0 + b.legs(P) + F(.002)) * step(.60, .59, z) - 9 * step(.59, .60, z))

    over = lambda P: np.where(P[:, 2] < V0, P[:, 0] - .072 * step(V0, V0 - .05, P[:, 2]), 9)       # edge of the double-breasted front
    LAP = [(.004, V0 - .012), (.108, 1.175), (.118, 1.205), (.158, 1.160), (.140, 1.118), (.214, 1.128), (.176, 1.035), (.085, .945)]
    lapel = sheet(solid, poly_xz(LAP, .06), .0085, .0060)
    colr = sheet(lambda P: smin(solid(P), cone(P, (0, .10, 1.10), (0, .060, 1.28), .150, .152), .03),
                 lambda P: smax(np.maximum(np.abs(P[:, 2] - 1.188 + .8 * P[:, 0] ** 2) - .036, .045 - P[:, 1]), np.abs(P[:, 0]) - .165, .03), .009, .0065)

    def shirt(P):
        d = skin_(P) - F(.0045)
        d = smax(d, np.maximum(mx(P)[:, 0] - .15, P[:, 1] - .06), .004)
        cl = sheet(lambda p: b.neck(p) - F(.004), lambda p: np.maximum(polygon(np.stack([np.abs(p[:, 0]), p[:, 2]], 1), [(.006, 1.232), (.050, 1.265), (.20, 1.275), (.20, 1.19), (.074, 1.150)]), -9), .008, .0050)
        return np.minimum(np.maximum(np.maximum(d, P[:, 2] - 1.20), V0 - .03 - P[:, 2]), cl(P))

    TIE = [(-.018, 1.222), (.018, 1.222), (.015, 1.185), (.036, .98), (0, V0 - .02), (-.036, .98), (-.015, 1.185)]
    tb = lambda P: skin_(P) - F(.004)
    tie = sheet(tb, poly_xz(TIE, .05, False), .009, .008, .010)
    kp, kn = front(tb, 0, 1.205)
    knot = lambda P: smin(tie(P), ell(P, kp + kn * .010, (.026, .018, .023)), .006)
    pin_c, pin_n = front(tb, 0, 1.075)
    bt = [front(solid, x, z) for z in (.865, .775, .685) for x in (-.070, .072)]
    pk = front(solid, .165, 1.02)
    PB = basis(pk[1])

    def square(P):  # three points of a white handkerchief
        q = (P - pk[0]) @ PB
        U = q[:, [0, 2]]
        d = polygon(U, [(-.034, -.008), (.034, -.008), (.036, .010), (.022, .034), (.010, .016), (-.004, .040), (-.016, .015), (-.030, .028)])
        return smax(np.abs(q[:, 1] - .004) - .0055, d, .004)

    fl = front(solid, -.150, 1.105)
    FB = basis(fl[1])

    def flower(P):  # red carnation
        q = (P - fl[0] - fl[1] * .018) @ FB
        a = np.arctan2(q[:, 2], q[:, 0])
        r = norm(q)
        return (r - .026 - .004 * np.sin(a * 9 + r * 260) - .003 * np.sin(a * 5 - q[:, 1] * 300)) * .6

    def jacket_paint(c):
        P, z = c.P, c.P[:, 2]
        u, al = suit_uv(b, P)
        col = cloth(c, SUIT, hexc("#4C4F60"), hexc("#15161D"), 1, .8)
        st = step(.0026, .0012, np.abs((u / .024) % 1 - .5) * .024) * (.55 + .45 * step(.35, .65, vnoise(P, 60, 3)))
        col = mix(col, STRIPE, st * .62)
        on = (over(P) < 8) & (P[:, 1] < 0)
        col = mix(col, hexc("#0E0F14"), bell(over(P), 0, .0028) * on * .9)
        col = mix(col, STRIPE * .8, stitches(over(P) + .008, z, .009, .0010) * on * .35)
        pf = poly_xz([(.135, .800), (.235, .812), (.232, .772), (.137, .760)], .0)(P)                # pocket flaps
        col = mix(col, hexc("#0E0F14"), bell(pf, .001, .0030) * .9)
        ash = step(.62, .82, vnoise(P, 40, 7)) * bell(np.hypot(P[:, 0] + .06, z - .93), 0, .07) * step(.1, -.1, P[:, 1])
        col = mix(col, hexc("#A9A298"), ash * .45)
        return dict(col=grime(col, c, np.full(len(P), .05, F), hexc("#58504A")), rough=.78)

    def jacket_detail(P):
        h = .00035 * cloth_weave(P, 1500) + .0008 * (fbm(P, 26, 3, 5) - .5)
        on = (over(P) < 8) & (P[:, 1] < 0)
        h = h + .0040 * step(.0015, -.0015, over(P)) * on * step(-.2, -.02, over(P))
        pf = poly_xz([(.135, .800), (.235, .812), (.232, .772), (.137, .760)], .0)(P)
        return h + .0035 * step(.0015, -.0015, pf) - .0016 * step(.0045, .001, np.abs(P[:, 0])) * (P[:, 1] > .1)

    lap_paint = lambda c: (lambda r: dict(col=mix(r["col"], STRIPE, stitches(poly_xz(LAP, .06)(c.P) + .006, c.P[:, 2], .009, .0010) * .4), rough=.62))(jacket_paint(c))
    white = lambda c: dict(col=grime(cloth(c, hexc("#E9E4D8"), hexc("#FFFDF4"), hexc("#B9B2A4"), 4), c, np.full(len(c.P), .05, F), hexc("#9A8A6A")), rough=.8)

    def tie_paint(c):
        s = (c.P[:, 2] + c.P[:, 0]) / .030
        col = mix(cloth(c, BURG, hexc("#B23A44"), hexc("#3E0C14"), 6), hexc("#D9A441"), step(.16, .10, np.abs(s % 1 - .5)) * .85)
        return dict(col=mix(col, hexc("#3E0C14"), step(.24, .20, np.abs(s % 1 - .5)) * step(.14, .18, np.abs(s % 1 - .5)) * .7), rough=.42)

    # ---- head: broad jaw, two chins, heavy lids, pencil moustache
    f = face(jaw=((0, -.012, 1.405), (.188, .166, .138)), chin=((0, -.135, 1.340), (.052, .044, .036)), cheek=((.104, -.118, 1.425), (.066, .056, .052)), jowl=1.6,
             lid=(.0125, .20), low=.0190, bag=1.35, ear=1.05, nose=big_nose(0, 1.1, ((0, -.236, 1.452), (.041, .044, .036)), .040), ridge=.034,
             mouth=NS(z=1.372, w=.052, c=.05, skew=.10, open=0., up=.0062, lo=.0105))

    def whiskers(P):  # pencil moustache
        q = mx(P)
        c = on_front(f.core, [(x, z) for x, z in ((.005, 1.397), (.024, 1.399), (.044, 1.394), (.058, 1.383))], .004)
        return chain(q, c, [.0042, .0062, .0050, .0018], .003) - .0010 * locks(q[:, 0] * .8 + q[:, 2], q[:, 2], .006, 3)

    def hair(P):  # slicked back, grey at the temples
        d = f.base(P) - F(.0085)
        d = d - .004 * locks(P[:, 2] + .12 * P[:, 1], P[:, 1], .016, 5)
        line = 1.498 + .075 * step(-.02, -.10, P[:, 1]) - .14 * step(.03, .12, P[:, 1])
        side = np.maximum(-.050 - P[:, 1] - .3 * (P[:, 2] - 1.50), line - P[:, 2])
        return smax(smax(d, side, .006), -f.base(P) - .006, .002)

    HT = rotm(-7, -7, 0)                                                         # fedora, tipped to one side
    HC = (0, .012, 1.640)
    loc = lambda P: (P - A(*HC)) @ HT

    def fedora(P):
        q = loc(P)
        r = np.hypot(q[:, 0] / .93, q[:, 1])
        a = np.arctan2(q[:, 0], -q[:, 1])
        bz = .024 * np.cos(2 * a + math.pi) * step(.18, .30, r) + .010 * step(.27, .305, r) - .020 * step(.2, .3, r) * np.cos(a) ** 3 * (np.cos(a) > 0)
        brim = smax(np.abs(q[:, 2] - bz) - .0055, r - .302, .008)
        crown = smax(np.hypot(q[:, 0] / .90, q[:, 1]) - (.206 - .16 * np.clip(q[:, 2], 0, .3)), q[:, 2] - .205 - .10 * q[:, 1], .075)
        crown = smax(crown, -(q[:, 2] - .005), .01)
        crown = smax(crown, -ell(q, (0, .01, .235), (.040, .165, .085)), .045)                       # crease on the top
        crown = smax(crown, -ell(mx(q), (.148, -.135, .165), (.058, .075, .075)), .040)               # pinches
        d = smin(brim, crown, .018)
        return smax(d, -ell(q, (0, 0, -.012), (.176, .194, .155)), .004)

    def band(P):
        q = loc(P)
        d = smax(np.hypot(q[:, 0] / .90, q[:, 1]) - (.2115 - .16 * np.clip(q[:, 2], 0, .3)), np.abs(q[:, 2] - .036) - .022, .004)
        bow = ell(q, (.186, .0, .036), (.012, .034, .025))
        return smin(d, smax(bow, -ell(q, (.198, 0, .036), (.006, .004, .03)), .003), .004)

    felt = lambda c: dict(col=mix(cloth(c, hexc("#2A2B35"), hexc("#50525F"), hexc("#14151B"), 8), hexc("#6A6A72"), step(.55, .8, fbm(c.P, 30, 3, 2)) * .25), rough=.92)

    # ---- cigar between two fingers of the right hand, rings on both
    JR = ch.J
    g = (JR["RightHandIndex2"] + JR["RightHandMiddle2"]) / 2
    cg = (float(g[0]) + .004, float(g[1]) - .002)
    C0, C1 = 1.000, 1.158
    cigar = lambda P: smin(cone(P, (cg[0], cg[1], C0), (cg[0], cg[1], C1), .0105, .0135), sphere(P, (cg[0], cg[1], C0 + .004), .008), .004)

    def cigar_paint(c):
        z = c.P[:, 2]
        a = np.arctan2(c.P[:, 1] - cg[1], c.P[:, 0] - cg[0])
        col = mix(hexc("#5A3620"), hexc("#7E5230"), step(.3, .7, vnoise(np.stack([a * .02 + z * .4, z, a * .01], 1), (220, 60, 220), 3)))
        col = mix(col, hexc("#3A2012"), step(.8, 1, np.abs(((z * 26 + a / TAU) % 1) - .5) * 2) * .6)
        bnd = step(.0085, .0070, np.abs(z - (C0 + .045)))
        col = mix(col, mix(BURG, GOLD, step(.0045, .0055, np.abs(z - (C0 + .045)))), bnd)
        t = z - C1 + .004
        col = mix(col, mix(hexc("#D8D4CC"), hexc("#7E7A76"), step(.4, .7, vnoise(c.P, 220, 4))), step(-.014, -.010, t))
        return dict(col=mix(col, hexc("#FF6A1C"), bell(t, -.014, .0030) * .95), rough=.8)

    def ringer(side, f, up=1.0):
        i, j = JR["%sHand%s2" % (side, f)], JR["%sHand%s3" % (side, f)]
        c = i + (j - i) * .25
        d = (j - i) / np.sqrt(((j - i) ** 2).sum())
        R = np.stack([np.cross(A(0, 1, 0), d), np.cross(d, np.cross(A(0, 1, 0), d)), d], 1)
        R = R / np.sqrt((R ** 2).sum(0))
        gem = c + A(0, 0, .0290)
        return (lambda P: np.minimum(torus(P, c + A(0, 0, .001), .0235, .0050, R), ell(P, gem - A(0, 0, .003), (.0120, .0120, .0065)))), (lambda P: ell(P, gem, (.0092, .0092, .0085)))

    # ---- parts
    ch.carrier(b.solid, ((-.66, -.40, .10), (.66, .36, 1.38)), 10)
    f.parts(ch, f.paint(SK, nred=.30, blush=.32, shadow=.42, beard_line=1.43, lid_col=hexc("#7A4534"), lid_a=.5), hexc("#5B4128"),
            f.brows([(.020, 1.543, .0085), (.055, 1.553, .0125), (.098, 1.562, .0105), (.132, 1.546, .0035)], .011, lift=.007), hair_paint(hexc("#1D1817"), hexc("#5A504A"), 3), (.0, -1, .02))
    ch.add(Part("moustache", whiskers, ((-.09, -.26, 1.36), (.09, -.12, 1.42)), hair_paint(hexc("#17120F"), hexc("#4A3C32"), 2), 420, None, "Head", .0020, uv=1.3, shade=.4, cast=False))
    temple = lambda P: step(.05, -.06, P[:, 1]) * step(1.60, 1.52, P[:, 2]) * .9
    ch.add(Part("hair", hair, ((-.24, -.20, 1.33), (.24, .25, 1.66)), hair_paint(hexc("#1D1817"), hexc("#5A504A"), 5, .40, temple), 1500,
                lambda P: .0018 * strands(P[:, 2] + .12 * P[:, 1], P[:, 1], 4, 180, .10), "Head", .0042))
    ch.add(Part("fedora", fedora, ((-.33, -.35, 1.54), (.33, .36, 1.90)), felt, 2500, lambda P: .0006 * fbm(P, 90, 3, 4), "Head", .0050, uv=1.0))
    ch.add(Part("band", band, ((-.24, -.25, 1.58), (.24, .27, 1.75)), lambda c: dict(col=cloth(c, BURG, hexc("#B23A44"), hexc("#3E0C14"), 3), rough=.45), 700,
                lambda P: .0006 * np.sin(loc(P)[:, 2] * 900), "Head", .0035, cast=False))
    neck_part(ch, b, SK, z=(1.14, 1.34))
    ch.add(Part("shirt", shirt, ((-.21, -.36, .86), (.21, .24, 1.30)), white, 1500, lambda P: .0004 * cloth_weave(P, 1400) + .0016 * step(.013, .011, np.abs(P[:, 0])) * (P[:, 2] < 1.2), None, .0042))
    ch.add(Part("tie", knot, ((-.06, -.40, .86), (.06, .02, 1.25)), tie_paint, 560, lambda P: .0004 * np.sin((P[:, 0] - P[:, 2]) * 1500), None, .0032, cast=False, uv=1.2))
    ch.add(Part("jacket", jacket, ((-.60, -.40, .54), (.60, .36, 1.26)), jacket_paint, 6700, jacket_detail, None, .0058, smooth=4))
    ch.add(Part("lapels", lapel, ((-.25, -.40, .87), (.25, .10, 1.23)), lap_paint, 1100, jacket_detail, None, .0036, cast=False))
    ch.add(Part("collar", colr, ((-.22, .0, 1.12), (.22, .32, 1.25)), lap_paint, 500, jacket_detail, None, .0042))
    ch.add(Part("trousers", trousers(b, .012, .150, .66, .006, cuff=.012), ((-.33, -.33, .12), (.33, .36, .68)), jacket_paint, 1500, lambda P: .00035 * cloth_weave(P, 1500), None, .0065, smooth=4, uv=.75))
    many(ch, "gold", [(lambda P, p=p, n=n: button(P, p + n * .004, n, .0135, .0045), metal) for p, n in bt]
         + [(lambda P: box(P, pin_c + pin_n * .020, (.030, .0035, .0035), .002, basis(pin_n)), metal), (lambda P: sphere(P, pin_c + pin_n * .024, .0065), flat(hexc("#D8E6EE"), .1))],
         ((-.10, -.40, .66), (.10, -.05, 1.12)), 900, vox=.0024, cast=False, hide=False)
    many(ch, "trim", [(square, white), (flower, lambda c: dict(col=mix(hexc("#7E0F18"), hexc("#D8303A"), step(-.1, .8, c.edge) * .8 + .2 * vnoise(c.P, 90, 2)), rough=.8))],
         ((-.21, -.36, .97), (.23, -.0, 1.16)), 900, vox=.0024, cast=False)
    cuffs = [(lambda P: np.maximum(b.arms(P, tuple(r - .012 for r in SR)), np.abs(np.abs(P[:, 0]) - .558) - .022), white),
             (lambda P: beads(P, [(s * .566, .020 + .004, 1.045) for s in (1, -1)], .008), metal)]
    many(ch, "cuffs", cuffs, ((-.60, -.02, .94), (.60, .20, 1.15)), 700, vox=.0040)
    shoes(ch, shoe_paint(hexc("#191512"), hexc("#7A6A5C"), toe=hexc("#D9D2C2"), clean=.9))
    ch.add(Part("cigar", cigar, ((cg[0] - .03, cg[1] - .03, C0 - .02), (cg[0] + .03, cg[1] + .03, C1 + .02)), cigar_paint, 300, None, "RightHand", .0022, uv=1.5, cast=False, hide=False))
    for i, (s, fg, col) in enumerate((("Right", "Ring", "#B01C30"), ("Left", "Ring", "#1C7A4A"), ("Left", "Index", "#2A4FA8"), ("Right", "Pinky", "#D8E6EE"))):
        r, gm = ringer(s, fg)
        c = JR["%sHand%s2" % (s, fg)]
        many(ch, "ring%d" % i, [(r, metal), (gm, flat(hexc(col), .08))], (c - .045, c + .055), 280, "%sHand%s2" % (s, fg), .0020, cast=False, hide=False, uv=1.4)
    hands(ch, SK, hairy=.25, puff=.0035)

    def pose(arm, t):
        br = loop(t, 3)
        tie_ = bump(t, .10, .38, .07)
        tap = bump(t, .52, .74, .06)
        ash = tap * max(0, loop(t, 24)) * .5 * bump(t, .58, .70, .02)
        nod = bump(t, .84, .98, .05)
        stand(arm, (.010 * loop(t), .004, -.006), spine=(-3 - .8 * br, 2 * loop(t), 0), chest=(-2 + 1.2 * br, 2 * loop(t), 0),
              head=(4 + 5 * tap + 4 * nod - 4 * tie_, -8 * tap + 7 * tie_ + 3 * loop(t), 4 * loop(t, 1, .2) + 5 * tie_))
        # right: cigar beside the shoulder, comes down to tap the ash
        w = lerp3((-.330, -.130, 1.190 + .006 * br), (-.235, -.215, 1.110 - .012 * ash), tap)
        reach(arm, "Right", w, (-.8, .25, -1), lerp3((-.05, -.45, 1), (.15, -1, .15), tap), lerp3((.85, -.45, 0), (.75, .15, -.55), tap), curl=30,
              Index=(12, 26 + 10 * ash, 16), Middle=(16, 30, 18), thumb=(14, 12))
        # left: thumb behind the lapel, goes up to straighten the tie
        jig = tie_ * .008 * loop(t, 14)
        p = carried(arm, "Spine2", (.0, -.150, 1.19))
        w = lerp3((.205, -.215, 1.065 + .006 * br), (p.x + .135 + jig, p.y - .100, p.z - .020), tie_)
        reach(arm, "Left", w, (.9, .2, -.9), lerp3((-.75, -.40, .30), (-.95, .10, .30 + jig * 8), tie_), lerp3((-.25, .8, -.35), (.05, .95, -.2), tie_), curl=26 + 14 * tie_, thumb=(16, 10 + 10 * tie_))
    return ch, pose, 9.0


# ================================================================================================ 2 STONER
def palette(cols, h):
    """Soft loop through colours, h in turns."""
    C = np.stack([hexc(c) for c in cols] + [hexc(cols[0])])
    x = (h % 1) * len(cols)
    i = np.minimum(x.astype(int), len(cols) - 1)
    return mix(C[i], C[i + 1], step(0, 1, x - i))


def stoner():
    ch = Character("Trader_Stoner")
    J = ch.J
    SK = hexc("#D9A27C")
    HAIR, HAIR_LT = hexc("#5E3F24"), hexc("#B98A52")
    DYE = ("#E8467C", "#F28A2E", "#F4D03A", "#4FB35A", "#2AA6B8", "#7A4FB8")
    b = body(ch, belly=((0, .045, .83), (.158, .120, .20)), chest=((0, .092, 1.0), (.178, .118, .170)), hips=((0, .085, .665), (.178, .132, .125)),
             sh=(.066, .060), slope=(.064, .052), neck=.064, leg=(.096, .078, .074))
    SR = (.070, .070, .066, .066, .076, .090, .104)                                 # bell sleeves

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .04)

    def solid(P):
        q, z = mx(P), P[:, 2]
        d = smin(skin_(P) - F(.020), b.arms(P, SR, None, .0085, 4), .05)
        ang = np.arctan2(P[:, 0], -(P[:, 1] - .07))
        d = d - .014 * step(.90, .66, z) * (.5 + .5 * np.sin(ang * 9 + 3 * vnoise(P, 5, 2))) - F(.012) * step(.95, .70, z)
        dr = (.5 + .5 * np.sin((z - .8 * q[:, 0]) * TAU / .095 + 5 * vnoise(P, 6, 8))) ** 2.2
        return d - .0060 * dr * step(1.10, 1.0, z) * step(.80, .92, z)

    def shirt(P):
        z = P[:, 2]
        d = smax(solid(P), -np.maximum(np.hypot(P[:, 0], (z - 1.225) * .62) - .092, P[:, 1] - .03), .010)          # wide neck
        d = smax(d, -cone(P, (0, .09, 1.16), (0, .04, 1.42), .074, .12), .008)
        d = smax(smax(d, .610 + .010 * np.sin(np.arctan2(P[:, 0], -P[:, 1]) * 7) - z, .006), np.abs(P[:, 0]) - .535, .006)
        # hollow bell at the wrist
        d = smax(d, -np.maximum(b.arms(P, tuple(r - .010 for r in SR)), .455 - np.abs(P[:, 0])), .004)
        d = np.maximum(d, -skin_(P) - F(.001))
        return np.maximum(d, np.where(z < .70, -(smin(b.torso(P), b.legs(P), .05) - F(.012)), -9))

    edge = lambda z: np.interp(z, [.70, .85, 1.0, 1.12, 1.20], [.120, .105, .100, .112, .100]).astype(F)

    def vest_region(P):
        q, z = mx(P), P[:, 2]
        a = np.arctan2(P[:, 0], -(P[:, 1] - .07))
        hem = .735 + .030 * step(.25, .75, np.abs((a * 26) % 2 - 1))                                       # fringe
        r = np.where(P[:, 1] < .06, edge(z) - q[:, 0], -.05)
        arm = np.hypot(P[:, 1] - .112, z - 1.055) - .098
        r = np.maximum(r, np.where(q[:, 0] > .17, -arm * 1.0, -.05))
        return np.maximum(np.maximum(r, hem - z), np.maximum(z - 1.185, q[:, 0] - .235))
    vest = sheet(solid, vest_region, .0095, .0060)

    def dye(P):
        x, z = P[:, 0], P[:, 2]
        arm = np.abs(x) > .225
        w = .05 * (fbm(P, 14, 3, 4) - .5)
        r, a = np.hypot(x - .02, z - .96), np.arctan2(z - .96, x - .02)
        h = np.where(arm, np.abs(x) * 4.4, np.where(P[:, 1] < .09, r * 3.6 + a / TAU, r * 3.6 - a / TAU)) + w * 4
        return h, .5 + .5 * np.cos(h * TAU * 6)

    def shirt_paint(c):
        h, s = dye(c.P)
        col = palette(DYE, h)
        col = mix(col, hexc("#F3E7CF"), step(.80, 1.0, s) * step(.35, .6, fbm(c.P, 40, 3, 6)) * .75)                 # undyed veins
        col = mix(col, col * .70, step(.2, .0, s) * .5)
        col = mix(col, col * 1.2 + F(.05), np.clip(c.edge, 0, 1) * .4)
        return dict(col=grime(col, c, np.full(len(c.P), .08, F), hexc("#7A5A44")), rough=.88)

    def vest_paint(c):
        P = c.P
        col = cloth(c, hexc("#80502C"), hexc("#B98550"), hexc("#4A2A16"), 3, 1.3)
        r = vest_region(P)
        col = mix(col, hexc("#E8C98A"), stitches(r + .012, P[:, 2] + P[:, 0], .012, .0016) * .85)
        for cx, cz, tint in ((.150, .955, "#F2EDE0"), (-.158, .850, "#F0C23A"), (-.150, 1.075, "#E8507E")):          # sewn-on flowers
            a, rr = np.arctan2(P[:, 2] - cz, P[:, 0] - cx), np.hypot(P[:, 0] - cx, P[:, 2] - cz)
            pet = rr - .017 - .011 * np.abs(np.cos(a * 3))
            on = P[:, 1] < .05
            col = mix(col, hexc("#3A2114"), bell(pet, .001, .0022) * on * .7)
            col = mix(col, hexc(tint), step(.0012, -.0012, pet) * on)
            col = mix(col, hexc("#E08A1E"), step(.0085, .0070, rr) * on)
        return dict(col=grime(col, c, step(.80, .72, P[:, 2]) * .4 + .05, hexc("#4A2E1C")), rough=.9)

    # ---- head
    f = face(skull=((0, .018, 1.565), (.172, .186, .186)), jaw=((0, -.012, 1.405), (.136, .146, .140)), chin=((0, -.132, 1.318), (.046, .042, .044)),
             cheek=((.088, -.122, 1.440), (.048, .046, .038)), lid=(.0115, .10), low=.0195, bag=1.1, ear=1.05, ridge=.024, folds=.7,
             nose=big_nose(0, .8, ((0, -.246, 1.446), (.030, .042, .031)), .028, r=(.015, .017, .024)),
             mouth=NS(z=1.362, w=.060, c=1.0, skew=.06, open=.015, up=.0060, lo=.0085))

    def goatee(P):
        q = mx(P)
        d = chain(P, [(0, -.158, 1.322), (.004, -.176, 1.276), (-.004, -.176, 1.225), (.006, -.170, 1.185)], [.024, .026, .019, .005], .02)
        d = smin(d, ell(q, (.020, -.160, 1.312), (.024, .018, .016)), .012)
        d = d - .006 * (locks(P[:, 0] * 1.2, P[:, 2], .012, 3) - .6)
        c = on_front(f.core, [(.010, 1.395), (.034, 1.392), (.058, 1.378), (.068, 1.350)], .0045)
        m = chain(q, c, [.0062, .0080, .0066, .0028], .004) - .0016 * locks(q[:, 0] + q[:, 2] * .8, q[:, 0], .007, 6)
        return np.minimum(d, m)

    # ---- knitted hat, low at the back
    HR = rotm(9, 5, 0)
    hl = lambda P: (P - A(0, .025, 1.628)) @ HR

    def hat(P):
        q = hl(P)
        d = ell(q, (0, .020, .030), (.204, .222, .135))
        d = smin(d, ell(q, (.03, .125, .018), (.160, .150, .110)), .07)
        d = smax(d, -.030 - q[:, 2], .010)
        d = d - .006 * bell(np.abs(q[:, 1] * .3 + q[:, 2] - .11 + .02 * np.sin(q[:, 0] * 20)), 0, .02)
        return smin(d, torus(q, (0, .004, -.022), .186, .021, None, (.96, 1.04)), .008)

    def hat_h(P):
        q = hl(P)
        a = np.arctan2(q[:, 0], -q[:, 1]) * .19
        rib = q[:, 2] < -.002
        k = np.abs(np.sin((q[:, 2] / .0165 + .32 * np.abs(((a / .0165) % 1) - .5) * 2) * math.pi)) * np.abs(np.sin(a / .0165 * math.pi)) ** .5
        return np.where(rib, .0035 * np.abs(np.sin(a / .013 * math.pi)), .0030 * k)

    def hat_paint(c):
        q = hl(c.P)
        s = (q[:, 2] - .3 * q[:, 1] * 0 + .006 * np.sin(q[:, 0] * 40)) / .036
        cols = [hexc(x) for x in ("#2E8C5A", "#F0C23A", "#D9482E", "#2B6E8C", "#F0C23A", "#7A4FB8", "#E8842E", "#2E8C5A")]
        i = np.clip(np.floor(s), -1, 6).astype(int)
        col = np.where((q[:, 2] < -.002)[:, None], hexc("#8A3A24"), np.stack(cols)[i])
        col = mix(col * .50, col * 1.12, step(.0002, .0026, c.h))
        return dict(col=grime(col, c, np.full(len(c.P), .05, F)), rough=.95)

    # ---- dreadlocks
    rnd = random.Random(5)
    DR = []
    for i in range(19):
        a = math.radians(48 + i * (264 / 18.))                                     # 0 = front, round the back
        x, y = math.sin(a), -math.cos(a)
        ln = rnd.uniform(1.10, 1.24) - (.03 if abs(x) > .8 else 0)
        s = 1 if x > 0 else -1
        out = .035 * rnd.random()
        fr = max(0, -y)
        pts = [(x * .160, .02 + y * .165, 1.625), (x * (.196 + out * .4), .02 + y * (.200 + out * .4), 1.480), (x * (.205 + out), .02 + y * (.212 + out) - .02 * fr, 1.380),
               (x * (.190 + out) + rnd.uniform(-.02, .02), .02 + y * (.205 + out) - .05 * fr, 1.280), (x * (.185 + out) + rnd.uniform(-.03, .03), .02 + y * (.21 + out) - .07 * fr, ln)]
        r0 = rnd.uniform(.0155, .0205)
        DR.append((curve(pts, 4), curve([(r0,), (r0 * 1.05,), (r0,), (r0 * .92,), (r0 * .62,)], 4)[:, 0], rnd.choice((None, None, "#F0C23A", "#2AA6B8", "#D9482E")), rnd.uniform(.45, .8)))

    def dreads(P):
        d = np.full(len(P), 9, F)
        for C, R, _, _ in DR:
            lo, hi = C.min(0) - .05, C.max(0) + .05
            m = ((P > lo) & (P < hi)).all(1)
            if m.any():
                d[m] = np.minimum(d[m], chain(P[m], C, R))
        return d - .0035 * (vnoise(P, (70, 70, 55), 3) - .4)

    def cuffs_(P):
        d = np.full(len(P), 9, F)
        for C, R, col, t in DR:
            if col:
                i = int(t * (len(C) - 2))
                d = np.minimum(d, cone(P, C[i], C[i] + (C[i + 1] - C[i]) * .55, R[i] + .0045, R[i] + .0045))
        return d

    def dread_paint(c):
        s = np.clip(c.h / .0030, 0, 1)
        col = mix(HAIR * .7, HAIR * 1.5, s)
        col = mix(col, HAIR_LT, step(.35, .75, vnoise(c.P, (9, 9, 5), 4)) * (.25 + .5 * s))
        col = mix(col, hexc("#D9B070"), step(1.24, 1.12, c.P[:, 2]) * .45)
        return dict(col=mix(col, HAIR_LT, c.edge * .3), rough=.88)

    def cuff_paint(c):
        best, col = np.full(len(c.P), 9, F), np.zeros((len(c.P), 3), F)
        for C, R, k, t in DR:
            if k:
                r = norm(c.P - C[int(t * (len(C) - 2))])
                m = r < best
                best[m], col[m] = r[m], hexc(k)
        return dict(col=mix(col, col * .5, step(.4, .2, vnoise(c.P, 200, 3))), rough=.4)

    # ---- round purple glasses, slipped down the nose
    GC, GR = (.059, -.238, 1.452), rotm(-10, 0, 7)
    gl = lambda P: (mx(P) - A(*GC)) @ GR

    def frame_(P):
        q, g_ = mx(P), gl(P)
        d = torus(g_[:, [0, 2, 1]], (0, 0, 0), .0425, .0040)
        d = np.minimum(d, chain(q, [(.0, -.254, 1.476), (.010, -.252, 1.474), (.018, -.244, 1.464)], [.0036, .0036, .0036]))
        return np.minimum(d, chain(q, [(.099, -.226, 1.460), (.150, -.190, 1.488), (.190, -.060, 1.508), (.200, .015, 1.520)], [.0036] * 4))

    def lens(P):
        g_ = gl(P)
        r = np.hypot(g_[:, 0], g_[:, 2])
        return np.maximum(np.abs(g_[:, 1] + .010 * (1 - (r / .045) ** 2)) - .0018, r - .0415)

    def lens_paint(c):
        g_ = gl(c.P)
        col = mix(hexc("#5A2A9A"), hexc("#D85AA8"), step(.03, -.04, g_[:, 2]))
        s = g_[:, 0] * .7 + g_[:, 2] * .7
        col = mix(col, hexc("#F6E8FF"), (bell(s, .016, .0055) + .6 * bell(s, .029, .0025)) * .8)
        return dict(col=col, rough=.06)

    # ---- beads and pendant
    lay = lambda P: np.minimum(solid(P), skin_(P))
    NK = [(.098, 1.170), (.094, 1.125), (.078, 1.075), (.052, 1.030), (.020, 1.004)]
    path = on_front(lay, [(x, z) for x, z in NK] + [(-x, z) for x, z in NK[::-1]], .012)
    B1 = curve(path, 3)
    path2 = on_front(lay, [(x * .80, 1.170 - (1.17 - z) * .45) for x, z in NK] + [(-x * .80, 1.170 - (1.17 - z) * .45) for x, z in NK[::-1]], .010)
    B2 = curve(path2, 3)
    PC, PN = front(lay, 0, .972)
    PB = basis(PN)

    def pendant(P):
        q = (P - PC - PN * .010) @ PB
        U = q[:, [0, 2]]
        r = np.hypot(U[:, 0], U[:, 1])
        d = np.abs(r - .026) - .0042
        for a in ((0, -.026), (.0184, -.0184), (-.0184, -.0184)):
            d = np.minimum(d, polyline(U, [(0, 0), a])[0] - .0032)
        d = np.minimum(d, polyline(U, [(0, 0), (0, .034)])[0] - .0032)
        return smax(d, np.abs(q[:, 1]) - .0045, .002)

    # ---- daisy in the right hand (stem across the palm, head on the thumb side)
    g = (J["RightHandIndex1"] + J["RightHandMiddle1"]) / 2
    gx, gz = float(g[0]) - .012, .996
    ST = curve([(gx, .150, gz + .004), (gx, .060, gz), (gx - .004, -.050, gz), (gx + .006, -.150, gz + .006)], 5)
    FC = A(gx + .007, -.165, gz + .008)
    FB = basis((-.72, -.62, -.15), (0, 0, 1))
    fq = lambda P: (P - FC) @ FB
    stem = lambda P: np.minimum(chain(P, ST, [.0052] * len(ST)), ell(P, (gx + .022, -.085, gz), (.024, .010, .004), rotm(0, 0, 30)))

    def petals(P):
        q = fq(P)
        a, r = np.arctan2(q[:, 2], q[:, 0]), np.hypot(q[:, 0], q[:, 2])
        k = np.abs(((a / TAU * 11) % 1) - .5) * 2                                   # 0 in the middle of a petal
        ro = .056 * np.sqrt(np.clip(1 - .55 * k ** 2, 0, 1)) + .003 * np.sin(np.floor(a / TAU * 11) * 2.1)
        d = np.maximum(r - ro, (k - .86) * r * .25)
        return smax(d, np.abs(q[:, 1] - .010 * (r / .05) ** 2 + .003 * k) - .0034, .002)
    heart = lambda P: ell(fq(P), (0, .003, 0), (.0195, .011, .0195)) - .0015 * vnoise(P, 260, 3)

    ch.carrier(b.solid, ((-.66, -.30, .10), (.66, .36, 1.38)), 8)
    f.parts(ch, f.paint(SK, nred=.42, nc=(0, -.245, 1.446), blush=.45, lid_col=hexc("#B0604A"), lid_a=.6, shadow=.22, beard_line=1.42), hexc("#5E8A52"),
            f.brows([(.026, 1.576, .0055), (.060, 1.584, .0085), (.098, 1.576, .0070), (.128, 1.552, .0025)], .009, lift=.006), hair_paint(HAIR, HAIR_LT, 3), (.03, -1, -.06), veins=1.0,
            teeth_p=f.teeth_paint(hexc("#F0E8CC")), pupil=13.5)
    ch.add(Part("goatee", goatee, ((-.09, -.26, 1.16), (.09, -.10, 1.42)), hair_paint(HAIR, HAIR_LT, 2), 1000, lambda P: .0018 * strands(P[:, 0], P[:, 2], 4, 180, .10), "Head", .0026, uv=1.2, shade=.6, cast=False, hide=False))
    ch.add(Part("hat", hat, ((-.26, -.24, 1.50), (.26, .38, 1.88)), hat_paint, 2000, hat_h, "Head", .0050, uv=1.25))
    ch.add(Part("dreads", dreads, ((-.30, -.24, 1.05), (.30, .32, 1.62)), dread_paint, 4300, lambda P: .0030 * vnoise(P + .01 * np.sin(P[:, [2, 2, 2]] * 120), (150, 150, 95), 7), "Head", .0046, uv=.8))
    ch.add(Part("dreadcuffs", cuffs_, ((-.30, -.24, 1.05), (.30, .32, 1.62)), cuff_paint, 460, None, "Head", .0034, cast=False, hide=False))
    many(ch, "glasses", [(frame_, metal), (lens, lens_paint)], ((-.23, -.27, 1.40), (.23, .04, 1.54)), 1500, "Head", .0024, cast=False, hide=False, uv=1.3)
    neck_part(ch, b, SK, z=(1.08, 1.34))
    ch.add(Part("chest", skin_, ((-.13, -.14, 1.02), (.13, .10, 1.20)), lambda c: dict(col=skin(c, SK, 3, bell(c.P[:, 2], 1.12, .05) * .25), rough=.55), 300, None, None, .0065))
    ch.add(Part("shirt", shirt, ((-.56, -.22, .58), (.56, .34, 1.26)), shirt_paint, 4200, lambda P: .0004 * cloth_weave(P, 1300) + .0010 * (fbm(P, 26, 3, 5) - .5), None, .0056, smooth=4))
    ch.add(Part("vest", vest, ((-.25, -.22, .71), (.25, .34, 1.21)), vest_paint, 1800, lambda P: .0009 * fbm(P, 130, 3, 5), None, .0042, smooth=4))
    ch.add(Part("trousers", trousers(b, .012, .120, .70), ((-.28, -.20, .10), (.28, .30, .72)),
                lambda c: dict(col=grime(cloth(c, hexc("#5B4A86"), hexc("#8E7CB8"), hexc("#2E2348"), 4), c, step(.30, .14, c.P[:, 2]) * .5 + .08), rough=.9), 1000,
                lambda P: .0010 * np.abs(np.sin(suit_uv(b, P)[0] / .0065 * math.pi)), None, .0065, smooth=4, uv=.7))
    bead = lambda c: dict(col=palette(("#8A4B22", "#E8C04A", "#2AA6B8", "#8A4B22", "#D9482E"), np.floor(np.arctan2(c.P[:, 0], c.P[:, 2] - 1.2) * 9) / 5 + .1), rough=.35)
    many(ch, "beads", [(lambda P: beads(P, B1, .0088), bead), (lambda P: beads(P, B2, .0064), lambda c: dict(col=mix(hexc("#F0E6D0"), hexc("#B99A70"), vnoise(c.P, 200, 2)), rough=.4)),
                       (pendant, metal)], ((-.13, -.24, .93), (.13, .06, 1.20)), 1600, vox=.0024, cast=False, hide=False)
    wr = [(lambda P, x=x, r=r: np.minimum.reduce([torus(P, (s * x, .089, 1.046), r, .0075, rotm(0, 90, 0), (1, 1.18)) for s in (1, -1)]), flat(hexc(k), .8)) for x, r, k in ((.556, .0470, "#D9482E"), (.572, .0465, "#F0C23A"), (.588, .0465, "#2E8C5A"))]
    many(ch, "bracelets", wr, ((-.62, .02, .98), (.62, .16, 1.11)), 900, "", .0030, cast=False, hide=False)
    ch.parts[-1].bone, ch.parts[-1].carry = None, False
    shoes(ch, shoe_paint(hexc("#7A5230"), hexc("#C9A06A"), clean=.3))
    many(ch, "daisy", [(stem, flat(hexc("#4E8A3A"), .7)), (petals, lambda c: dict(col=mix(hexc("#FFFDF2"), hexc("#D9CDB8"), step(.03, .008, norm(c.P - FC)) * .7), rough=.7)),
                       (heart, lambda c: dict(col=mix(hexc("#F2B21E"), hexc("#A8641A"), step(.5, .2, vnoise(c.P, 260, 3))), rough=.8))],
         ((gx - .08, -.25, gz - .08), (gx + .08, .17, gz + .08)), 1300, "RightHand", .0024, cast=False, hide=False, uv=1.2)
    hands(ch, SK, root=.44, tris=3400)

    def pose(arm, t):
        br = loop(t, 2)
        sw = loop(t, 1)
        nod = .5 - .5 * math.cos(TAU * 4 * t)
        pc = bump(t, .52, .92, .10)                                                  # peace
        sn = bump(t, .08, .42, .10)                                                  # smells the flower
        stand(arm, (.028 * sw, .004, -.010 - .004 * br), hips=(0, 3 * sw), spine=(-3 + br, 2 * sw, 3.5 * sw), chest=(1 + br, 0, 3 * sw),
              head=(-2 + 5 * nod * (1 - sn) + 7 * sn, 6 * loop(t, 1, .15) * (1 - sn), -6 * sw + 8 * pc * (1 - .5 * sw)))
        w = lerp3((-.165 + .012 * sw, -.235, 1.105 + .006 * br), (-.115, -.235, 1.200 + .006 * br), sn)
        reach(arm, "Right", w, (-.9, .1, -.9), lerp3((.55, -.85, .12), (.80, -.45, .12), sn), lerp3((.80, .52, 0), (.45, .85, .0), sn), curl=(48, 58, 40), thumb=(24, 34))
        w = lerp3((.225 + .012 * sw, -.215, 1.085 + .006 * br), (.300 + .02 * loop(t, 6), -.170, 1.225), pc)
        reach(arm, "Left", w, (.9, .15, -.9), lerp3((-.38, -.90, .12), (.08 + .16 * loop(t, 6), -.25, 1), pc), lerp3((-.2, -.05, -1), (-.10, -1, -.15), pc),
              Index=26 * (1 - pc) + 1, Middle=30 * (1 - pc) + 1, Ring=32 + 44 * pc, Pinky=34 + 44 * pc, thumb=(16 + 26 * pc, 12 + 36 * pc), spread=11 * pc)
    return ch, pose, 8.0


# ================================================================================================ 3 DRUNKARD
def drunkard():
    ch = Character("Trader_Drunkard")
    J = ch.J
    SK = hexc("#D6946C")
    NAVY, WHITE = hexc("#26364E"), hexc("#E9E2D2")
    BEARD, BEARD_LT = hexc("#B9B1A2"), hexc("#F6F1E4")
    b = body(ch, belly=((0, -.012, .815), (.236, .218, .238)), chest=((0, .085, 1.0), (.212, .148, .178)), hips=((0, .085, .665), (.212, .170, .140)),
             sh=(.082, .076), slope=(.080, .066), neck=.092, leg=(.118, .096, .088), seat=.10)
    SR = (.092, .091, .083, .076, .080, .076, .070)

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .05)

    def solid(P):
        q, z = mx(P), P[:, 2]
        d = smin(smin(skin_(P), b.legs(P), .07) - F(.024), b.arms(P, SR, None, .0095, 6), .05)
        dr = (.5 + .5 * np.sin((z + .4 * q[:, 0]) * TAU / .11 + 6 * vnoise(P, 6, 8))) ** 2.2
        return d - .0075 * dr * step(1.08, .98, z) * step(.56, .66, z) - .010 * step(.75, .58, z)

    edge = lambda z: np.interp(z, [.56, .75, .90, 1.05, 1.15, 1.22], [.130, .150, .140, .118, .112, .110]).astype(F)

    def jacket(P):
        q, z = mx(P), P[:, 2]
        d = smax(solid(P), -np.maximum(q[:, 0] - edge(z), P[:, 1] - .05), .010)
        d = smax(d, -cone(P, (0, .09, 1.16), (0, .04, 1.42), .105, .150), .008)
        d = smax(smax(d, .555 + .008 * vnoise(P, 30, 2) - z, .008), q[:, 0] - .545, .010)
        d = smax(d, -np.maximum(b.arms(P, tuple(r - .013 for r in SR)), .500 - q[:, 0]), .003)             # hollow cuff
        return np.maximum(d, -(smin(skin_(P), b.legs(P), .07) - F(.008)))

    LAP = [(.108, 1.190), (.150, 1.160), (.240, 1.080), (.205, .985), (.150, .930), (.128, .975), (.120, 1.08)]
    lapel = sheet(solid, poly_xz(LAP, .07), .0100, .0075)
    colr = sheet(lambda P: smin(solid(P), cone(P, (0, .10, 1.10), (0, .055, 1.30), .128, .138), .03),
                 lambda P: smax(np.maximum(np.abs(P[:, 2] - 1.200 + .6 * P[:, 0] ** 2) - .052, .04 - P[:, 1]), np.abs(P[:, 0]) - .148, .03), .010, .0080)

    PATCH = [((.205, .800), [(-.045, -.040), (.042, -.048), (.050, .040), (-.038, .046)], "#7A4A32", 1), ((-.190, .860), [(-.040, -.042), (.044, -.034), (.036, .044), (-.046, .036)], "#4E6B5A", 1),
             ((-.165, .665), [(-.034, -.030), (.036, -.034), (.032, .034), (-.036, .030)], "#8E7A3C", 1)]

    def patches(P):
        """(signed distance, length along the edge, colour index) of the sewn-on patches: body front, and both elbows."""
        best, al, k = np.full(len(P), 9, F), np.zeros(len(P), F), np.zeros(len(P), int)
        for i, ((cx, cz), pts, _, _) in enumerate(PATCH):
            U = np.stack([P[:, 0] - cx, P[:, 2] - cz], 1)
            d, a = np.where(P[:, 1] < .03, polygon(U, pts), 9), polyline(U, pts, True)[1]
            m = d < best
            best[m], al[m], k[m] = d[m], a[m], i
        x = np.abs(P[:, 0])
        U = np.stack([x - .415, np.arctan2(-(P[:, 1] - .10), P[:, 2] - 1.06) * .080 - .030], 1)
        pts = [(-.048, -.040), (.044, -.044), (.050, .038), (-.042, .044)]
        d, a = polygon(U, pts), polyline(U, pts, True)[1]
        m = d < best
        best[m], al[m], k[m] = d[m], a[m], 3
        return best, al, k

    def jacket_paint(c):
        P, z = c.P, c.P[:, 2]
        col = cloth(c, NAVY, hexc("#5A6E8C"), hexc("#121B2A"), 1, 1.2)
        col = mix(col, hexc("#54688A"), step(.55, .8, fbm(P, 9, 3, 12)) * .35)                      # salt-bleached
        d, al, k = patches(P)
        pc = np.stack([hexc(p[2]) for p in PATCH] + [hexc("#6A4A34")])[k]
        w = .5 + .5 * np.sin(P[:, 0] * 700) * np.sin(P[:, 2] * 700)
        pc = pc * (.85 + .3 * fbm(P, 25, 3, 7) + .10 * w)[:, None]
        on = step(.0015, -.0015, d)
        col = mix(col, pc, on)
        col = mix(col, hexc("#0E1420"), bell(d, .003, .0035) * .8)
        col = mix(col, hexc("#E6D9B8"), stitches(d + .007, al, .015, .0019, .5) * .95)
        x = np.abs(P[:, 0])
        cf = step(.0035, .0020, np.abs(np.abs(x - .505) - .008)) * (z > .9)                             # captain's rings on the cuff
        col = mix(col, GOLD * .85, cf * step(.25, .5, fbm(P, 40, 3, 3)))
        g = step(.68, .56, z) * .5 + .12 + step(.66, .84, vnoise(P, 6, 31)) * .3
        return dict(col=grime(col, c, g, hexc("#6E6250")), rough=.88 - .3 * cf, metal=cf * .5)

    def jacket_detail(P):
        d, al, _ = patches(P)
        h = .0006 * cloth_weave(P, 1100) + .0012 * (fbm(P, 60, 3, 5) - .5)
        return h + .0030 * step(.002, -.002, d) + .0012 * stitches(d + .007, al, .015, .0019, .5)

    neck_z = lambda P: 1.155 - .045 * bell(P[:, 0], 0, .08) - P[:, 2]                                  # > 0 under the neckline

    def jersey(P):
        d = np.maximum(skin_(P) - F(.0065) * step(-.004, .004, neck_z(P)), np.abs(P[:, 0]) - .20)
        return np.maximum(np.maximum(d, P[:, 1] - .10), np.maximum(.60 - P[:, 2], P[:, 2] - 1.20))

    def jersey_paint(c):
        P = c.P
        on = step(-.001, .002, neck_z(P))
        w = P[:, 2] + .004 * np.sin(P[:, 0] * 30) + .10 * P[:, 0] ** 2
        s = step(.46, .54, np.abs((w / .058) % 1 - .5) * 2)
        col = mix(cloth(c, WHITE, hexc("#FBF7EA"), hexc("#B4AA94"), 4), cloth(c, hexc("#2F5C86"), hexc("#5C8AB2"), hexc("#17324E"), 5), s)
        st = step(.55, .75, vnoise(P, 14, 17)) * bell(P[:, 2], .98, .09)
        col = mix(col, hexc("#A8702E"), st * .45)                                                     # rum
        r = dict(col=mix(skin(c, SK, 3, bell(P[:, 2], 1.16, .06) * .35), grime(col, c, np.full(len(P), .12, F)), on), rough=.85)
        return r

    f = face(skull=((0, .018, 1.565), (.178, .190, .186)), jaw=((0, -.012, 1.415), (.164, .156, .130)), cheek=((.100, -.126, 1.440), (.060, .054, .046)), jowl=.4,
             lid=(.0105, .02), low=.0170, bag=1.6, ear=1.12, ridge=.030, folds=1.3,
             nose=big_nose(-.004, 1.15, ((.003, -.244, 1.452), (.050, .048, .045)), .042, r=(.019, .023, .034)),
             mouth=NS(z=1.350, w=.046, c=.5, skew=.0, open=.016, up=.005, lo=.0095))

    def beard(P):
        q = mx(P)
        d = chain(q, [(.184, .004, 1.500), (.180, -.036, 1.425), (.146, -.095, 1.345), (.070, -.145, 1.300)], [.012, .030, .050, .056], .05)
        d = smin(d, ell(q, (0, -.150, 1.275), (.112, .078, .070)), .05)
        for i, (x, z) in enumerate(((-.085, 1.200), (-.045, 1.168), (0, 1.152), (.045, 1.172), (.085, 1.205))):
            d = smin(d, chain(P, [(x * .9, -.150, 1.270), (x + .010 * math.sin(i * 2.3), -.168, (1.27 + z) / 2), (x * 1.05, -.160, z)], [.036, .028, .005], .02), .018)
        a = np.arctan2(P[:, 0], -(P[:, 1] - .02)) * .17
        d = d - .016 * (locks(a, P[:, 2], .030, 5) - .75) - .005 * (locks(a, P[:, 2], .012, 6) - .7)
        c = np.maximum(np.abs(P[:, 0]) - .050, np.abs(P[:, 2] - 1.346) - .022 + .3 * np.abs(P[:, 0]))
        return smax(d, -np.maximum(c, P[:, 1] + .10), .010)

    def moustache(P):
        q = mx(P)
        d = chain(q, curve([(.006, -.222, 1.396), (.046, -.222, 1.388), (.092, -.202, 1.374), (.134, -.174, 1.388), (.154, -.160, 1.412)], 3), curve([(.020,), (.029,), (.027,), (.019,), (.010,)], 3)[:, 0], .012)
        u = q[:, 2] * .9 + .45 * q[:, 0]
        return d - .010 * (locks(u, q[:, 0] + np.sign(P[:, 0]), .018, 3) - .7) - .003 * (locks(u, q[:, 0], .008, 4) - .7)

    def hair(P):
        d = f.base(P) - F(.016) - .008 * locks(np.arctan2(P[:, 0], -P[:, 1]) * .18, P[:, 2], .024, 9)
        cut = np.maximum(-.045 - P[:, 1], 1.36 + .02 * vnoise(P, 40, 2) - P[:, 2])
        d = smax(d, -ell(mx(P), (.205, .010, 1.480), (.045, .050, .066)), .006)                          # free ear
        return smax(smax(d, cut, .008), -f.base(P) - .006, .002)

    def booze(c, r):  # the nose has seen a lot of rum
        k = step(.082, .046, norm(c.P - A(.003, -.250, 1.452)))
        v = step(.80, .95, ridged(c.P + .01 * (vnoise(c.P, 40, 5)[:, None] - .5), 60, 7))
        col = mix(r["col"], hexc("#D2382C"), k * .78)
        return dict(col=mix(col, hexc("#8E1A22"), k * v * .26), rough=r["rough"] - .16 * k)

    # ---- captain's hat, far over one ear
    HR = rotm(-5, -15, 4)
    hl = lambda P: (P - A(.018, .014, 1.640)) @ HR

    def cap(P):
        q = hl(P)
        r = np.hypot(q[:, 0] / .94, q[:, 1])
        bnd = smax(r - .200, np.abs(q[:, 2] - .016) - .034, .008)
        a = np.arctan2(q[:, 0], -q[:, 1])
        top = ell(q, (0, .012, .080), (.232, .246, .058)) - .004 * np.sin(a * 5 + 1) * step(.10, .2, r) - .006 * vnoise(P, 22, 3)
        return smin(bnd, top, .014)

    def peak(P):
        q = hl(P)
        r = np.hypot(q[:, 0] / 1.05, q[:, 1] + .055)
        zs = -.012 - .42 * np.clip(-q[:, 1] - .16, -.05, 1) + 1.2 * q[:, 0] ** 2 * 0 - .9 * np.clip(np.abs(q[:, 0]) - .05, 0, 1) ** 2 * 1.5
        return smax(np.maximum(np.abs(q[:, 2] - zs) - .0055, q[:, 1] + .115), r - .222, .006)

    def anchor(P):
        q = hl(P) - A(0, -.206, .028)
        U = q[:, [0, 2]]
        r = np.hypot(U[:, 0], U[:, 1])
        d = np.minimum(np.maximum(np.abs(U[:, 0]) - .0042, np.abs(U[:, 1] + .001) - .027), np.abs(np.hypot(U[:, 0], U[:, 1] - .034) - .0072) - .0030)
        d = np.minimum(d, np.maximum(np.abs(U[:, 1] - .016) - .0036, np.abs(U[:, 0]) - .016))
        d = np.minimum(d, np.maximum(np.abs(r - .026) - .0045, U[:, 1] + .006))
        return smax(d, np.abs(q[:, 1]) - .0065, .002)

    def cap_paint(c):
        q = hl(c.P)
        w = grime(cloth(c, hexc("#E7E0CE"), hexc("#FFFBEF"), hexc("#A89E88"), 4), c, .16 + .5 * step(.55, .8, vnoise(c.P, 15, 3)), hexc("#8A7650"))
        n = cloth(c, hexc("#1E2A40"), hexc("#42557A"), hexc("#0E1522"), 5)
        on = step(.048, .044, q[:, 2])
        br = step(.0070, .0055, np.abs(q[:, 2] + .004)) * on
        col = mix(mix(w, n, on), GOLD * (.75 + .5 * np.abs(np.sin(np.arctan2(q[:, 0], q[:, 1]) * 90 + q[:, 2] * 700)))[:, None], br)
        return dict(col=col, rough=.85 - .4 * br, metal=br * .7)

    # ---- tankard: the hand goes round it, open end on the thumb side (-y)
    HX = -float(J["LeftHandMiddle1"][0]) - .008                                # the handle runs through the fist
    M = (HX - .108, .070, .975)
    MR = .054
    mq = lambda P: P - A(*M)

    def tank(P):
        q = mq(P)
        r = np.hypot(q[:, 0], q[:, 2])
        a = np.arctan2(q[:, 0], q[:, 2])
        R = MR + .006 * np.clip(q[:, 1] / .08, -1, 1) - .0015 * step(.80, 1, np.abs((a / TAU * 12) % 1 - .5) * 2)
        d = smax(r - R, np.abs(q[:, 1]) - .080, .004)
        return np.maximum(d, -np.maximum(r - .040, q[:, 1] + .045))
    hoops = lambda P: np.minimum.reduce([smax(np.hypot(mq(P)[:, 0], mq(P)[:, 2]) - (MR + .0030 + .006 * y / .08), np.abs(mq(P)[:, 1] - y) - .0085, .002) for y in (-.060, .062)])
    grip_ = lambda P: chain(P, curve([(M[0] + .040, M[1] - .056, M[2]), (M[0] + .088, M[1] - .062, M[2] + .010), (HX, M[1], .990), (M[0] + .088, M[1] + .062, M[2] + .010), (M[0] + .040, M[1] + .056, M[2])], 4), [.0095] * 17, .004)

    def foam(P):
        q = mq(P)
        d = ell(q, (0, -.078, 0), (.046, .020, .046))
        for i in range(7):
            w = i * 2.4
            d = smin(d, sphere(q, (.030 * math.cos(w), -.086 - .006 * (i % 3), .030 * math.sin(w)), .016 + .004 * (i % 2)), .008)
        return smin(d, chain(q, [(-.030, -.080, -.042), (-.032, -.055, -.050), (-.031, -.022, -.050)], [.014, .012, .009], .004), .006)

    ch.carrier(b.solid, ((-.66, -.34, .10), (.66, .36, 1.38)), 10)
    f.parts(ch, f.paint(SK, nred=.95, nc=(.003, -.250, 1.452), blush=.72, lid_col=hexc("#A8503C"), lid_a=.6, red=hexc("#C8392C"), extra=booze), hexc("#5C8CA8"),
            f.brows([(.022, 1.568, .0110), (.060, 1.582, .0160), (.104, 1.570, .0140), (.142, 1.536, .0050)], .015, lift=.012), hair_paint(BEARD, BEARD_LT, 3), (.05, -1, -.02), veins=1.2,
            teeth_p=f.teeth_paint(hexc("#E3D3A4"), gold=(1,), gone=(-2,)), pupil=10)
    white_hair = lambda s: hair_paint(BEARD, BEARD_LT, s, .75)
    ch.add(Part("beard", beard, ((-.24, -.27, 1.12), (.24, .06, 1.54)), white_hair(1), 3400, lambda P: .0020 * strands(np.arctan2(P[:, 0], -(P[:, 1] - .02)) * .17, P[:, 2], 3, 170, .10), "Head", .0040, uv=1.0, shade=.8,
                keep=lambda V: V[:, 1] < -.10))
    ch.add(Part("moustache", moustache, ((-.19, -.27, 1.32), (.19, -.10, 1.46)), white_hair(2), 1300, lambda P: .0018 * strands(mx(P)[:, 2] * .9 + .45 * mx(P)[:, 0], mx(P)[:, 0], 4, 190, .10), "Head", .0030, uv=1.1, shade=.7))
    ch.add(Part("hair", hair, ((-.25, -.10, 1.33), (.25, .27, 1.66)), white_hair(4), 1400, lambda P: .0018 * strands(np.arctan2(P[:, 0], -P[:, 1]) * .18, P[:, 2], 4, 170, .10), "Head", .0044))
    ch.add(Part("cap", cap, ((-.30, -.29, 1.52), (.31, .31, 1.84)), cap_paint, 2000, lambda P: .0008 * cloth_weave(P, 900), "Head", .0050))
    many(ch, "peak", [(peak, lambda c: dict(col=mix(hexc("#14120F"), hexc("#6A6258"), np.clip(c.edge, 0, 1) * .5 + .3 * step(.7, .9, vnoise(c.P, (200, 30, 30), 3))), rough=.22)), (anchor, metal)],
         ((-.26, -.32, 1.50), (.29, -.05, 1.78)), 1000, "Head", .0032, cast=False, hide=False)
    ch.add(Part("jersey", jersey, ((-.21, -.26, .59), (.21, .11, 1.21)), jersey_paint, 1900,
                lambda P: step(0, .003, neck_z(P)) * (.0007 * np.abs(np.sin(P[:, 0] * 520)) + .0028 * step(.020, .017, neck_z(P))), None, .0060))
    neck_part(ch, b, SK, z=(1.14, 1.34))
    ch.add(Part("jacket", jacket, ((-.60, -.32, .53), (.60, .36, 1.27)), jacket_paint, 6000, jacket_detail, None, .0060, smooth=4))
    ch.add(Part("lapels", lapel, ((-.27, -.32, .91), (.27, .10, 1.24)), jacket_paint, 900, jacket_detail, None, .0042, cast=False))
    ch.add(Part("collar", colr, ((-.23, -.0, 1.10), (.23, .32, 1.28)), jacket_paint, 600, jacket_detail, None, .0046))
    bt = [front(solid, s * (float(edge(z)) + .022), z) for z in (.895, .800, .700) for s in (1, -1)]
    many(ch, "buttons", [(lambda P, p=p, n=n: button(P, p + n * .004, n, .0150, .0050), metal) for p, n in bt], ((-.21, -.32, .66), (.21, .0, .94)), 700, vox=.0028, cast=False, hide=False, uv=1.2)
    ch.add(Part("trousers", trousers(b, .010, .150, .64), ((-.31, -.26, .12), (.31, .34, .66)), lambda c: dict(col=grime(cloth(c, hexc("#6E6248"), hexc("#A2946E"), hexc("#3C3424"), 4), c, .15 + .5 * step(.35, .15, c.P[:, 2])), rough=.9),
                1100, lambda P: .0004 * cloth_weave(P, 1300), None, .0065, smooth=4, uv=.7))
    shoes(ch, shoe_paint(hexc("#3A2A20"), hexc("#A07E58"), clean=.0))
    many(ch, "tankard", [(tank, lambda c: dict(col=mix(wood(c, hexc("#8A5A30"), 1, 3), hexc("#2A170C"), step(.84, 1, np.abs((np.arctan2(mq(c.P)[:, 0], mq(c.P)[:, 2]) / TAU * 12) % 1 - .5) * 2) * .7), rough=.6)),
                         (hoops, lambda c: metal(c, hexc("#B08A45"), hexc("#53401C"), hexc("#E8CB84"), 3, .36)), (grip_, lambda c: dict(col=wood(c, hexc("#70451F"), 1, 5), rough=.6)),
                         (foam, lambda c: dict(col=mix(hexc("#FFF8E4"), hexc("#E2C88E"), step(.55, .25, vnoise(c.P, 160, 3)) * .6), rough=.55))],
         ((M[0] - .075, M[1] - .12, M[2] - .080), (M[0] + .135, M[1] + .09, M[2] + .075)), 1900, "RightHand", .0030, cast=False, hide=False, uv=1.2)
    hands(ch, SK, hairy=.10, puff=.0030, tris=3400, root=.507)

    def pose(arm, t):
        br = loop(t, 3)
        sip = bump(t, .26, .52, .08)
        hic = bump(t, .690, .735, .018) + .6 * bump(t, .775, .81, .015)
        cat = bump(t, .62, .92, .10)                                                 # nearly falls over, catches himself
        sw = loop(t, 1) * .75 + .45 * loop(t, 2, .15)
        stand(arm, (.034 * sw, .012 * loop(t, 1, .3) - .02 * sip, -.010), hips=(0, 4 * sw), spine=(-2 - 5 * sip + 3 * cat, 3 * sw, 5 * sw), chest=(1 + br - 5 * hic - 5 * sip, 2 * loop(t, 2), 3 * sw),
              head=(3 - 13 * sip - 9 * hic + 5 * cat, 7 * loop(t, 1, .1) * (1 - sip), -8 * sw * (1 - sip) + 9 * loop(t, 1, .35) * (1 - sip)))
        rim = (M[0], M[1] - .083, M[2])
        lip = carried(arm, "Head", (0, -.262, 1.342))
        rest = (-.060 + .02 * sw, -.320, 1.215 + .006 * br + .02 * cat)
        top = lerp3((.10 * sw, -.05, 1), (.10, .92, .62), sip)
        grasp(arm, "Right", lerp3(rest, tuple(lip), sip), rim, top=top, point=lerp3((.80, -.60, 0), (.95, -.25, .10), sip), elbow=(-.95, .1, -.75), curl=(62, 70, 46), thumb=(20, 34))
        h = carried(arm, "Spine2", (.150, -.190, 1.055))
        w = lerp3(tuple(h), (.420, -.080, 1.150 + .02 * loop(t, 5)), cat)
        reach(arm, "Left", w, (.9, .2, -.8), lerp3((-.80, -.55, -.10), (.80, -.60, .25), cat), lerp3((-.25, .75, -.45), (.05, -.2, -1), cat), curl=22 - 14 * cat, thumb=(10, 8))
    return ch, pose, 10.0


# ================================================================================================ 4 BLACK MARKET
def blackmarket():
    ch = Character("Trader_BlackMarket")
    J = ch.J
    SK = hexc("#C08A66")
    COAT, COAT_LT, COAT_DK = hexc("#75602F"), hexc("#AD9354"), hexc("#3A2D14")
    LINING, SCARF, HAT = hexc("#74203A"), hexc("#A8322C"), hexc("#3A4634")
    b = body(ch, belly=((0, .045, .830), (.160, .125, .190)), chest=((0, .090, 1.0), (.180, .128, .170)), hips=((0, .085, .665), (.186, .142, .130)),
             sh=(.080, .074), slope=(.080, .064), neck=.066, leg=(.104, .084, .076))
    SR = (.090, .090, .083, .075, .079, .075, .069)

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .05)

    def solid(P):
        """Closed coat, widening to the hem."""
        q, z = mx(P), P[:, 2]
        k = .085 * step(.72, .34, z)
        skirt = smax(np.hypot(q[:, 0] / 1.12, (P[:, 1] - .075) / .92) - (.186 + k + .010 * np.sin(np.arctan2(P[:, 0], P[:, 1] - .07) * 9 + 1.5 * vnoise(P, 6, 4)) * step(.75, .45, z)), z - .80, .06)
        d = smin(smin(skin_(P) - F(.022), skirt, .06), smax(b.legs(P) - F(.026), .54 - z, .06), .06)       # room for the trousers
        d = smin(d, b.arms(P, SR, None, .0085, 9) - F(.004), .045)
        return d + .011 * bell(z, .800, .022) * step(.26, .20, q[:, 0])                           # belt line

    # ---- the left front stands open: hinge line near the side seam, lining to the middle
    S, E_ = A(.176, -.040), A(.300, -.190)
    UD = (E_ - S) / F(math.hypot(*(E_ - S)))
    UN = A(-UD[1] * -1, -UD[0])                                                                   # to the lining side (x-, y-)
    UN = UN if UN[0] < 0 else -UN
    UL = float(math.hypot(*(E_ - S)))

    def flap_uv(P):
        q = P[:, :2] - S
        u, w = q @ UD, q @ UN
        return u, w - .020 * np.sin(np.clip(u / UL, 0, 1) * math.pi) + .006 * np.sin(u * 60 + 5 * P[:, 2]) * step(1.0, .7, P[:, 2])

    ztop = lambda u: 1.150 - .10 * np.clip(u / UL, 0, 1.2) ** 1.5

    def flap(P):
        u, w = flap_uv(P)
        d = smax(np.abs(w) - .0068, np.maximum(u - UL, -.035 - u), .006)
        return smax(d, np.maximum(P[:, 2] - ztop(u), .36 + .01 * np.sin(u * 40) - P[:, 2]), .008)

    def coat(P):
        x, z = P[:, 0], P[:, 2]
        d = solid(P)
        cut = np.maximum(np.maximum(-.030 - .055 * step(1.02, 1.20, z) - x, x - .178), P[:, 1] - .030)      # the open front
        d = smax(d, -cut, .006)
        d = smax(d, -cone(P, (0, .09, 1.15), (0, .04, 1.42), .092, .135), .008)
        d = smax(smax(d, .345 - z, .008), mx(P)[:, 0] - .550, .010)
        d = smax(d, -np.maximum(b.arms(P, tuple(r - .012 for r in SR)), .505 - mx(P)[:, 0]), .003)
        inner = np.maximum(smin(skin_(P), b.legs(P), .06) - F(.010), .75 - z)
        return np.maximum(np.maximum(d, -inner), -np.where(z < .76, solid(P) + F(.012), 9))

    LAP = [(-.020, .860), (-.030, 1.00), (-.085, 1.175), (-.112, 1.205), (-.182, 1.170), (-.160, 1.120), (-.222, 1.105), (-.165, .985), (-.075, .880)]
    lapel = sheet(solid, lambda P: np.maximum(polygon(P[:, [0, 2]], LAP), P[:, 1] - .05), .0095, .0070)

    def collar(P):  # turned up behind the neck
        q = P - A(0, .075, 1.195)
        r = np.hypot(q[:, 0] / 1.02, q[:, 1])
        d = np.abs(r - .128 - .34 * np.clip(q[:, 2], -.05, .12)) - .0072
        return smax(smax(d, np.abs(q[:, 2] - .020) - .058 + .55 * step(.0, -.12, q[:, 1]) * .06, .008), -q[:, 1] - .035, .008)

    BELT = lambda P: np.maximum(smax(solid(P) - F(.0095), np.abs(P[:, 2] - .800) - .021, .004), np.minimum(.172 - P[:, 0], P[:, 0] + .028) * 0 + np.where((P[:, 1] < .03) & (P[:, 0] > -.026) & (P[:, 0] < .172), .02, -9))
    bk = front(solid, -.075, .800)
    BB = basis(bk[1])

    def buckle(P):
        q = (P - bk[0] - bk[1] * .013) @ BB
        o = np.maximum(np.maximum(np.abs(q[:, 0]) - .026, np.abs(q[:, 2]) - .030), np.abs(q[:, 1]) - .005)
        return np.maximum(o, -np.maximum(np.abs(q[:, 0]) - .017, np.abs(q[:, 2]) - .021))

    def coat_paint(c):
        P, z = c.P, c.P[:, 2]
        col = cloth(c, COAT, COAT_LT, COAT_DK, 1, 1.15)
        col = mix(col, COAT_DK, step(.55, .8, fbm(P, 7, 3, 21)) * .45)
        sm = np.minimum(np.abs(P[:, 0]) + (P[:, 1] < .1) * 9, np.abs(mx(P)[:, 0] - .222) + (z < .9) * 9)
        col = mix(col, COAT_LT, stitches(np.abs(sm) - .008, z, .012, .0014) * .6)
        pf = np.where(P[:, 1] < .05, polygon(P[:, [0, 2]], [(-.215, .700), (-.105, .690), (-.103, .655), (-.215, .665)]), 9)
        col = mix(col, COAT_DK * .5, bell(pf, .001, .0030) * .85)
        mud = step(.52, .36, z) * (.4 + .8 * vnoise(P, 22, 6))
        return dict(col=grime(col, c, .14 + mud, hexc("#5A4630")), rough=.9)

    def coat_detail(P):
        pf = np.where(P[:, 1] < .05, polygon(P[:, [0, 2]], [(-.215, .700), (-.105, .690), (-.103, .655), (-.215, .665)]), 9)
        return .0006 * cloth_weave(P, 1000) + .0012 * (fbm(P, 40, 3, 5) - .5) + .0035 * step(.0015, -.0015, pf) - .0016 * step(.004, .001, np.abs(P[:, 0])) * (P[:, 1] > .1)

    def flap_paint(c):
        u, w = flap_uv(c.P)
        z = c.P[:, 2]
        out = coat_paint(c)
        a, d_ = (u / .030 + z / .038) % 1 - .5, (u / .030 - z / .038) % 1 - .5
        lin = mix(cloth(c, LINING, hexc("#B0455E"), hexc("#360C1A"), 3, .8), hexc("#D08A4A"), step(.20, .10, np.hypot(a, d_)) * .55)
        rim = np.maximum(np.maximum(u - UL, z - ztop(u)), .36 - z)
        lin = mix(lin, COAT * .9, step(-.018, -.016, rim))
        lin = mix(lin, COAT_LT, stitches(rim + .020, z + u, .010, .0013) * .7)
        inn = step(-.001, .002, w)
        return dict(col=mix(out["col"], lin, inn), rough=.9 - .35 * inn)

    def hinge(V, W, idx):
        k = step(.0, .055, flap_uv(V)[0])[:, None]
        T = np.zeros_like(W)
        T[:, idx["LeftShoulder"]] = 1
        return W * (1 - k) + T * k

    # ---- goods on the lining: wrist watches, pocket watches, spoons
    goods, NRM = [], A(UN[0], UN[1], 0)
    at = lambda u, z: A(S[0] + UD[0] * u + UN[0] * (.0095 + .020 * math.sin(min(max(u / UL, 0), 1) * math.pi)), S[1] + UD[1] * u + UN[1] * (.0095 + .020 * math.sin(min(max(u / UL, 0), 1) * math.pi)), z)
    WB = basis(NRM)
    HANDS = random.Random(4)

    def dial_paint(c0, B, r, case, face_):
        h1, h2 = HANDS.uniform(0, TAU), HANDS.uniform(0, TAU)

        def f_(c):
            q = (c.P - c0) @ B
            rr, a = np.hypot(q[:, 0], q[:, 2]) / r, np.arctan2(q[:, 0], q[:, 2])
            col = np.broadcast_to(face_, (len(q), 3)) * 1.
            col = mix(col, hexc("#1A1614"), step(.60, .66, rr) * step(.80, .76, rr) * step(.36, .44, np.abs((a / TAU * 12) % 1 - .5)))
            for h, l in ((h1, .42), (h2, .66)):
                t = q[:, 0] * math.sin(h) + q[:, 2] * math.cos(h)
                n = q[:, 0] * math.cos(h) - q[:, 2] * math.sin(h)
                col = mix(col, hexc("#1A1614"), step(.075, .045, np.abs(n) / r) * (t > -.1 * r) * (t < l * r))
            m = step(.80, .84, rr)
            mt = metal(c, *case)
            return dict(col=mix(col, mt["col"], m), rough=.12 + .16 * m, metal=m * .9)
        return f_
    gold, silver = (GOLD, GOLD_DK, GOLD_LT), (hexc("#A9B0B6"), hexc("#4E555C"), hexc("#EEF3F6"))
    faces = [hexc(x) for x in ("#F4EEDC", "#1E3A5C", "#F4EEDC", "#1F5A42", "#E8D8B0", "#7A1E28", "#F4EEDC")]
    n = 0
    for zc, us in ((1.070, (.045, .100)), (.985, (.060, .115, .168)), (.895, (.040, .095, .150)), (.805, (.065, .120, .170)), (.715, (.090, .145))):
        for u in us:
            c0, cs = at(u, zc), (gold, silver)[(n * 3 + n // 2) % 2]
            r = .0185 + .0025 * (n % 3 == 0)
            st = hexc(("#4A2A18", "#1C1A1C", "#7A4A24", "#5A1A20")[n % 4])
            goods.append((lambda P, c0=c0, r=r: (lambda q: smax(np.hypot(q[:, 0], q[:, 2]) - r, np.abs(q[:, 1]) - .0062, .0025))((P - c0) @ WB), dial_paint(c0, WB, r, cs, faces[n % 7])))
            goods.append((lambda P, c0=c0, r=r: box(P, c0 - NRM * .0025, (r * .55, .0030, .038), .002, WB), (lambda c, cs=cs: metal(c, *cs)) if n % 3 == 1 else (lambda c, st=st: dict(col=leather(c, st, st * 2.4, 3), rough=.6))))
            goods.append((lambda P, c0=c0, r=r: sphere(P, c0 + A(*(WB @ A(r + .003, 0, 0))), .0042), lambda c, cs=cs: metal(c, *cs)))
            n += 1

    # ---- waistcoat and shirt under the coat
    ub = lambda P: skin_(P) - F(.007)
    vest = lambda P: smax(np.maximum(np.maximum(ub(P), P[:, 1] - .07), np.maximum(.60 - P[:, 2], P[:, 2] - 1.13)), -cone(P, (0, -.2, 1.19), (0, .1, 1.19), .095, .095), .004)
    bt = [front(ub, .035, z) for z in (1.045, .985, .925, .865, .805)]

    def vest_p(c):
        P = c.P
        ck = np.maximum(step(.07, .04, np.abs((P[:, 0] / .030) % 1 - .5)), step(.07, .04, np.abs((P[:, 2] / .030) % 1 - .5)))
        col = mix(cloth(c, hexc("#4A4038"), hexc("#7E7060"), hexc("#231C17"), 5), hexc("#C8963C"), ck * .5)
        return dict(col=mix(col, hexc("#17120E"), step(.0028, .0010, np.abs(P[:, 0] - .016)) * .8), rough=.85)

    # ---- head: narrow, long nose under the scarf, one brow up, eyes to the side
    f = face(skull=((0, .018, 1.565), (.170, .186, .186)), jaw=((0, -.014, 1.410), (.146, .148, .128)), cheek=((.096, -.124, 1.450), (.048, .046, .040)), eye=(.0670, -.1455, 1.512), er=.0420,
             lid=(.0165, .16), low=.0205, bag=1.5, ear=1.1, ear_out=.004, ridge=.030, folds=1.1, nose=big_nose(-.004, 1.0, ((0, -.246, 1.446), (.036, .046, .034)), .034))

    def scarf(P):  # over mouth and nose, knotted behind
        d = smin(f.core(P), ell(P, (0, -.232, 1.450), (.040, .058, .040)), .05)
        d = smin(d, ell(mx(P), (.036, -.216, 1.438), (.030, .036, .028)), .02) - F(.013)
        d = smin(d, cone(P, (0, .02, 1.40), (0, .060, 1.29), .165, .128), .05)
        a = np.arctan2(P[:, 0], -(P[:, 1] - .03))
        top = 1.462 + .054 * bell(P[:, 0], 0, .040) - .012 * step(.05, .10, np.abs(P[:, 0])) - .020 * step(.8, 2.2, np.abs(a)) + .004 * vnoise(P, 25, 3)
        w = P[:, 2] + .030 * np.cos(a) + .012 * vnoise(P, (9, 9, 5), 8)
        d = d - .0085 * (.5 + .5 * np.sin(w * TAU / .040 + 1.2 * np.sin(a * 2))) ** 2 * step(1.462, 1.430, P[:, 2]) * step(.03, .075, np.abs(P[:, 0]) + .6 * np.abs(P[:, 2] - 1.45)) - .005 * bell(P[:, 2], top - .008, .008)
        return smax(smax(d, np.maximum(P[:, 2] - top, 1.250 - P[:, 2]), .007), -f.base(P) - .004, .003)

    def roll(P):
        q = P - A(0, .058, 1.232)
        a = np.arctan2(q[:, 0], -q[:, 1])
        r = np.hypot(q[:, 0], q[:, 1] / 1.05)
        zz = q[:, 2] - .014 * np.cos(a) * -1
        d = np.hypot(r - .112, zz * .80) - .034
        return d - .006 * (.5 + .5 * np.sin(np.arctan2(zz, r - .112) * 4 + a * 3 + 2 * vnoise(P, 12, 5)))
    ends = lambda P: np.minimum(*[smax(np.abs(P[:, 1] - .206 - .15 * (1.23 - P[:, 2]) * (P[:, 2] > 1.1) - .012 * i) - .0085 - .002 * np.sin(P[:, 0] * 160),
                                       polygon(P[:, [0, 2]], [(x - .018, 1.260), (x + .018, 1.260), (x + .042 + i * .02, 1.01 + .05 * i), (x - .030 + i * .02, 1.00 + .05 * i)]), .005) for i, x in ((0, -.030), (1, .030))])

    def scarf_paint(c):
        P = c.P
        a = np.arctan2(P[:, 0], -(P[:, 1] - .03))
        col = cloth(c, SCARF, hexc("#DE6A4C"), hexc("#4E1212"), 2, 1.1)
        u, v = a * .16 / .034, P[:, 2] / .034
        o = np.floor(v) % 2 * .5
        r = np.hypot((u + o) % 1 - .5, v % 1 - .5)
        col = mix(col, hexc("#F0DDB6"), step(.20, .15, r) * .9)                                     # dots
        return dict(col=grime(col, c, np.full(len(P), .15, F), hexc("#3A2418")), rough=.92)

    def hair(P):
        a = np.arctan2(P[:, 0], -P[:, 1])
        k = step(1.415, 1.465, P[:, 2])                                                       # thin where it goes under the scarf
        d = f.base(P) - F(.004) - k * (.014 + .012 * (locks(a * .18, P[:, 2] * .6, .030, 6) - .5))
        cut = np.maximum(-.050 - P[:, 1], 1.385 + .025 * vnoise(np.stack([a * 6, a * 0, a * 0], 1), 3, 3) - P[:, 2])
        return smax(smax(d, cut, .008), -f.base(P) - .006, .002)

    HR = rotm(-9, 6, 0)
    HC = (0, .010, 1.632)
    loc = lambda P: (P - A(*HC)) @ HR

    def hat(P):  # wide slouch hat, brim down in front
        q = loc(P)
        r = np.hypot(q[:, 0] / .96, q[:, 1])
        a = np.arctan2(q[:, 0], -q[:, 1])
        bz = -.075 * step(.17, .36, r) * (.55 + .45 * np.cos(a)) + .020 * np.sin(a * 3 + .8) * step(.2, .36, r) + .012 * step(.2, .36, r) * np.sin(2 * a)
        brim = smax(np.abs(q[:, 2] - bz) - .0062, r - .342 - .008 * np.sin(a * 5), .008)
        crown = smax(np.hypot(q[:, 0] / .93, q[:, 1]) - (.204 - .22 * np.clip(q[:, 2], 0, .3)), q[:, 2] - .172 - .12 * q[:, 1], .060)
        crown = smax(crown, -q[:, 2], .01)
        crown = smax(crown, -ell(q, (.02, -.01, .225), (.060, .130, .075)), .05) - .004 * vnoise(P, 14, 6)
        return smax(smin(brim, crown, .022), -ell(q, (0, 0, -.012), (.174, .190, .125)), .004)

    def hband(P):
        q = loc(P)
        return smax(np.hypot(q[:, 0] / .93, q[:, 1]) - (.2110 - .22 * np.clip(q[:, 2], 0, .3)), np.abs(q[:, 2] - .034) - .019, .004)
    TG = basis((.93, -.35, .1))                                                                    # price tag in the band
    tag = lambda P: smax(box(loc(P), (.172, -.087, .056), (.021, .0022, .032), .002, TG @ rotm(0, 14, 0)), -np.hypot(((loc(P) - A(.172, -.087, .056)) @ TG)[:, 0], ((loc(P) - A(.172, -.087, .056)) @ TG)[:, 2] - .022) + .004, .001)

    def hat_paint(c):
        col = cloth(c, HAT, hexc("#76866A"), hexc("#1A2018"), 7, 1.1)
        r = np.hypot(loc(c.P)[:, 0] / .96, loc(c.P)[:, 1])
        col = mix(col, hexc("#8A8F78"), step(.60, .85, vnoise(c.P, 16, 9)) * .22)
        return dict(col=grime(mix(col, hexc("#1A2018"), bell(r, .328, .0022) * .7), c, np.full(len(c.P), .12, F)), rough=.95)

    def tag_paint(c):
        q = (loc(c.P) - A(.172, -.087, .056)) @ (TG @ rotm(0, 14, 0))
        ln = step(.0022, .0014, np.abs(q[:, 2] - .004)) + step(.0022, .0014, np.abs(q[:, 2] + .006)) + step(.0022, .0014, np.abs(q[:, 2] + .016))
        return dict(col=mix(hexc("#E9D7A6"), hexc("#A8322C"), np.clip(ln, 0, 1) * step(.016, .014, np.abs(q[:, 0])) * .85), rough=.85)

    # ---- pocket watch on a chain, hanging out of the right fist; three watches up the left sleeve
    MX, MY = -float(J["LeftHandMiddle1"][0]) - .004, .060
    chn = [(MX, MY, .990 - .0125 * i) for i in range(10)]
    links = lambda P: np.minimum.reduce([torus(P, p, .0068, .0021, rotm(90, 0, 90 * (i % 2)), (1, 1.35)) for i, p in enumerate(chn)])
    PW = A(MX, MY, .826)
    PB = basis((-.6, .8, 0))
    pocket = lambda P: np.minimum((lambda q: smax(np.hypot(q[:, 0], q[:, 2]) - .034, np.abs(q[:, 1]) - .0095, .005))((P - PW) @ PB), torus(P, PW + A(0, 0, .040), .0085, .0026, PB @ rotm(90, 0, 0)))
    SW = [(.452, gold, 0), (.487, silver, 1), (.522, gold, 3)]
    sleeve_w = []
    for x, cs, i in SW:
        c0 = A(x, .098, 1.052)
        rr = float(-b.arms(A(x, .098, 1.052)[None], tuple(r + .0045 for r in SR))[0])
        top_ = c0 + A(0, -.30, .954) * F(rr + .0075)
        BB2 = basis((0, -.30, .954), (1, 0, 0))
        sleeve_w.append((lambda P, x=x: smax(b.arms(P, tuple(r + .0105 for r in SR)), np.abs(P[:, 0] - x) - .0085, .003), lambda c, i=i: dict(col=leather(c, hexc(("#4A2A18", "#1C1A1C", "", "#5A1A20")[i]), hexc("#9A7A5A"), 3), rough=.6)))
        sleeve_w.append((lambda P, t=top_, B=BB2: (lambda q: smax(np.hypot(q[:, 0], q[:, 2]) - .0205, np.abs(q[:, 1]) - .0075, .0025))((P - t) @ B), dial_paint(top_, BB2, .0205, cs, faces[i])))

    # ---- parts
    ch.carrier(b.solid if hasattr(b, "solid") else solid, ((-.66, -.30, .10), (.66, .40, 1.38)), 10)
    f.parts(ch, f.paint(SK, nred=.25, blush=.20, shadow=.2, lid_col=hexc("#5A3A44"), lid_a=.6), hexc("#8A8A2E"),
            f.brows([(.022, 1.556, .0080), (.058, 1.574, .0125), (.100, 1.580, .0100), (.134, 1.560, .0030)], .011, lift=.007), hair_paint(hexc("#2A1E18"), hexc("#6A5444"), 3), (.30, -1, .0), veins=.9, pupil=12)
    ch.add(Part("hair", hair, ((-.25, -.12, 1.38), (.25, .28, 1.68)), hair_paint(hexc("#2A1E18"), hexc("#6A5444"), 4), 1300, lambda P: .0020 * strands(np.arctan2(P[:, 0], -P[:, 1]) * .18, P[:, 2], 4, 170, .10), "Head", .0044, hide=False))
    ch.add(Part("scarf", scarf, ((-.22, -.32, 1.23), (.22, .24, 1.50)), scarf_paint, 2200, lambda P: .0007 * cloth_weave(P, 800), "Head", .0042, uv=1.1))
    many(ch, "roll", [(roll, scarf_paint), (ends, scarf_paint)], ((-.20, -.15, .98), (.20, .29, 1.30)), 1500, vox=.0046, detail=lambda P: .0007 * cloth_weave(P, 800))
    neck_part(ch, b, SK, tris=300, z=(1.14, 1.34))
    ch.add(Part("hat", hat, ((-.38, -.40, 1.44), (.38, .40, 1.86)), hat_paint, 2100, lambda P: .0008 * fbm(P, 90, 3, 4) + .0008 * bell(np.hypot(loc(P)[:, 0] / .96, loc(P)[:, 1]), .328, .003), "Head", .0052))
    many(ch, "band", [(hband, lambda c: dict(col=leather(c, hexc("#5A3420"), hexc("#A87C50"), 2), rough=.6)), (tag, tag_paint)], ((-.25, -.27, 1.56), (.26, .27, 1.76)), 800, "Head", .0032, cast=False, hide=False)
    shirt = lambda P: np.maximum(np.maximum(skin_(P) - F(.0035), np.maximum(1.05 - P[:, 2], P[:, 2] - 1.23)), np.maximum(np.abs(P[:, 0]) - .19, P[:, 1] - .10))
    ch.add(Part("shirt", shirt, ((-.20, -.12, 1.04), (.20, .11, 1.24)), lambda c: dict(col=grime(cloth(c, hexc("#B9AE94"), hexc("#E2D9C2"), hexc("#6E654F"), 4), c, np.full(len(c.P), .2, F)), rough=.85), 350, None, None, .0056))
    many(ch, "vest", [(vest, vest_p)] + [(lambda P, p=p, k=k: button(P, p + k * .004, k, .0095, .0040), metal) for p, k in bt], ((-.20, -.20, .59), (.21, .09, 1.15)), 1700, vox=.0042)
    ch.add(Part("coat", coat, ((-.60, -.30, .33), (.60, .40, 1.27)), coat_paint, 5400, coat_detail, None, .0062, smooth=4))
    ch.add(Part("flap", flap, ((.13, -.25, .33), (.36, .02, 1.18)), flap_paint, 1300, lambda P: .0005 * cloth_weave(P, 1100), None, .0048, smooth=3, hide=False, bone_mix=hinge))
    lo, hi = A(.12, -.25, .65), A(.34, .0, 1.13)
    many(ch, "goods", goods, (lo, hi), 2400, vox=.0026, cast=False, hide=False, uv=1.35, bone_mix=hinge)
    ch.add(Part("lapel", lapel, ((-.25, -.22, .84), (.0, .10, 1.24)), coat_paint, 500, coat_detail, None, .0044, cast=False))
    ch.add(Part("collar", collar, ((-.23, -.0, 1.12), (.23, .29, 1.30)), coat_paint, 900, coat_detail, None, .0046, hide=False))
    many(ch, "belt", [(BELT, lambda c: coat_paint(c)), (buckle, metal)], ((-.26, -.22, .76), (.26, .32, .84)), 900, vox=.0042, cast=False)
    ch.add(Part("trousers", trousers(b, .008, .145, .62), ((-.29, -.20, .12), (.29, .30, .64)), lambda c: dict(col=grime(cloth(c, hexc("#3C3A40"), hexc("#6E6A70"), hexc("#1C1B1F"), 4), c, .2 + .4 * step(.35, .15, c.P[:, 2])), rough=.9),
                800, lambda P: .0004 * cloth_weave(P, 1300), None, .0070, smooth=4, uv=.6))
    shoes(ch, shoe_paint(hexc("#2E211A"), hexc("#8A6A4C"), clean=.2))
    many(ch, "chain", [(links, metal), (pocket, dial_paint(PW, PB, .034, gold, faces[0]))], (PW - .05, A(MX + .05, MY + .05, 1.01)), 1100, "RightHand", .0024, cast=False, hide=False, uv=1.4)
    many(ch, "sleevewatch", sleeve_w, ((.43, -.02, .94), (.55, .22, 1.18)), 900, vox=.0030, cast=False, uv=1.3)
    hands(ch, SK, hairy=.12, puff=.0005, tris=3300, root=.507)

    def pose(arm, t):
        br = loop(t, 3)
        lk = bump(t, .06, .30, .04) - bump(t, .34, .56, .04)                               # his left, then his right
        op = .15 + .85 * bump(t, .60, .92, .06)                                            # opens the coat
        psst = bump(t, .60, .92, .07)
        jig = .02 * loop(t, 12) * psst
        stand(arm, (.010 * lk, .004, -.008), spine=(2 + br * .6 + 3 * psst, 5 * lk, 0), chest=(2 + br + 3 * psst, 7 * lk - 5 * psst, 2 * loop(t)),
              head=(2 + 5 * psst, 30 * lk + 6 * psst, -4 * lk + 7 * psst))
        sh = bone(arm, "LeftShoulder")
        set_world_rot(arm, sh, Matrix.Rotation(math.radians(-22 + 66 * op + 60 * jig), 3, "Z") @ sh.matrix.to_3x3().normalized())
        g = carried(arm, "LeftShoulder", (float(E_[0]) + .004, float(E_[1]) - .004, 1.030))
        d = Vector((g.x, g.y, 0)) - carried(arm, "LeftShoulder", (float(S[0]), float(S[1]), 1.030)) * 1.
        d.z = 0
        d.normalize()                                                                      # from the seam to the edge
        n = Vector((d.y, -d.x, 0))                                                         # lining side: fingers behind the cloth, thumb in front
        reach(arm, "Left", tuple(g + d * .078 - n * .066 + Vector((0, 0, -.045))), (1, .5, -.7), tuple(-d + Vector((0, 0, .55))), tuple(n), curl=(2, 8, 6), thumb=(16, 22))
        # right: the pocket watch hangs from the fist, goes forward as an offer
        w = lerp3((-.265, -.190, 1.265 + .005 * br), (-.255, -.215, 1.225), psst)
        reach(arm, "Right", w, (-.9, .2, -.8), (.80, -.60, .06 * loop(t, 4)), (.08 * loop(t, 4), .06, -1), curl=(66, 78, 52), thumb=(26, 36))
    return ch, pose, 9.0


WHO = dict(mafia=mafia, stoner=stoner, drunkard=drunkard, blackmarket=blackmarket)


def main():
    opt = {a.split("=")[0]: a.split("=")[1] for a in ARGS if "=" in a}
    for who in [a for a in ARGS if a in WHO]:
        clay = "clay" in ARGS
        ch, pose, secs = WHO[who]()
        name = ch.name
        tex = {k: os.path.join(TEX, "T_%s_%s.png" % (name, k)) for k in ("BC", "N", "ORM")}
        if "anim" not in ARGS:
            ch.build(tex=int(opt.get("tex", 4096)), clay=clay, reuse="paint" in ARGS)
            print("[TRADER] %s %d tris" % (name, ch.tris), flush=True)
        if "noanim" not in ARGS and "paint" not in ARGS:
            animate(name, pose, secs)
        if "nosheet" not in ARGS:
            sheet_picture(name, tex, int(opt.get("tile", 620)), clay)


if __name__ == "__main__":
    main()

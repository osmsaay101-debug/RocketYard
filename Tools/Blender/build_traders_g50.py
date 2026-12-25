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
    more = {}                                                                                       # G-161: tint sheets ("M") of the volumes that have one
    for i in np.unique(k):
        m = k == i
        s = Ctx()
        s.skin = None
        for a in ("P", "N", "S", "h", "ao", "edge", "up"):
            setattr(s, a, getattr(c, a)[m])
        r = items[i][1](s)
        sk[m] = 0 if s.skin is None else s.skin
        col[m], ro[m], me[m] = np.broadcast_to(r["col"], (m.sum(), 3)), r.get("rough", .7), r.get("metal", 0.)
        for n in r:
            if n not in ("col", "rough", "metal"):
                more.setdefault(n, np.zeros((len(k), 3), F))[m] = np.broadcast_to(r[n], (m.sum(), 3))
    c.skin = sk
    return dict(more, col=col, rough=ro, metal=me)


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
    ch = CutCharacter("Trader_Mafia")
    J = ch.J
    SK = hexc("#CF9A72")
    SUIT, STRIPE, BURG = hexc("#2C2E3A"), hexc("#A9A7A4"), hexc("#7E1E2A")
    SUIT_LT, SUIT_DK = hexc("#474B5E"), hexc("#12131A")
    b = body(ch, belly=((0, -.030, .810), (.300, .290, .265)), chest=((0, .080, 1.00), (.250, .180, .185)), hips=((0, .085, .660), (.245, .200, .155)),
             sh=(.098, .092), slope=(.100, .080), neck=.118, leg=(.138, .112, .098), seat=.12, k=.10)
    V0 = .905                                                                    # lowest point of the opening
    vw = lambda z: np.interp(z, [V0, 1.00, 1.10, 1.19, 1.24], [-.004, .050, .088, .104, .110]).astype(F)
    SR = (.104, .103, .094, .083, .084, .076, .068)
    G = garment(b, hole=(.222, .30, 1.10, .960), front_r=[(z, float(.075 - front(lambda P: smin(b.torso(P), b.legs(P), .06) - F(.014), 0, z)[0][1])) for z in (.58, .66, .74, .82, .90, .98, 1.06)])

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .05)

    # cloth pulled from the buttons, from the armpits, and hanging folds on the back: (points in x, z), width, height
    PULL_F = [([(.080, .776), (.150, .790), (.225, .826)], .013, .0065), ([(.078, .770), (.140, .752), (.205, .742)], .012, .0055), ([(-.105, .778), (-.165, .800), (-.240, .846)], .014, .0065),
              ([(-.100, .690), (-.160, .702), (-.215, .728)], .012, .0050), ([(.076, .690), (.135, .690), (.190, .668)], .012, .0050), ([(.085, .868), (.150, .892), (.215, .930)], .014, .0055),
              ([(-.110, .866), (-.170, .882), (-.235, .915)], .013, .0050), ([(.262, .968), (.225, 1.000), (.195, 1.050)], .012, .0075), ([(-.262, .966), (-.228, .990), (-.190, 1.020)], .013, .0080),
              ([(.268, .990), (.240, 1.040), (.228, 1.090)], .011, .0060), ([(-.270, .992), (-.244, 1.050), (-.236, 1.098)], .010, .0055)]
    PULL_B = [([(.255, .960), (.200, .985), (.120, .975)], .014, .0080), ([(-.255, .958), (-.190, .975), (-.110, .950)], .015, .0085), ([(.262, .985), (.215, 1.035), (.150, 1.060)], .012, .0065),
              ([(-.262, .985), (-.220, 1.045), (-.165, 1.085)], .012, .0060), ([(.205, .800), (.120, .770), (.030, .775)], .014, .0070), ([(-.210, .765), (-.130, .742), (-.045, .752)], .013, .0070),
              ([(.190, .690), (.110, .672), (.050, .690)], .012, .0050)]

    def solid(P):
        d = smin(smin(skin_(P), b.legs(P), .06), b.arms(P, SR), .045) - F(.014)
        d = d - pulls(P, PULL_F) - pulls(P, PULL_B, True)
        return d - sleeve_folds(b, P, 1.0, 3) - F(.0035) * bell(G.hole(P), -.010, .010) * step(1.00, 1.08, P[:, 2])     # roped sleeve head

    def jacket(P):
        q, z = mx(P), P[:, 2]
        d = smax(solid(P), -np.maximum(np.maximum(q[:, 0] - vw(z), P[:, 1] - .05), V0 - .01 - z), .006)
        d = smax(d, -cone(P, (0, .085, 1.16), (0, .03, 1.42), .122, .160), .008)
        d = smax(smax(d, .575 - .03 * bell(P[:, 0], -.05, .06) + .010 * vnoise(P, 9, 4) - z, .005), q[:, 0] - .555, .006)
        d = np.maximum(d, -skin_(P) - F(.0005))
        return np.maximum(d, -(np.abs(P[:, 0]) * 0 + b.legs(P) + F(.002)) * step(.60, .59, z) - 9 * step(.59, .60, z))

    EDGE = [(-.004, V0 + .004), (-.050, .893), (-.088, .872), (-.100, .845), (-.101, .640), (-.090, .598), (-.050, .560)]        # his left front lies on top
    LAP = [(.002, V0 - .014), (.106, 1.175), (.112, 1.196), (.150, 1.158), (.136, 1.122), (.216, 1.134), (.176, 1.035), (.085, .945)]
    lap_d = poly_xz(LAP, .06)
    lapel = sheet(solid, lambda P: lap_d(P), .0098, .0050, .0025)
    cr = lambda P: cone(P, (0, .085, 1.16), (0, .03, 1.42), .122, .160)                                 # metres from the neck opening

    def colr_d(P):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        d = smax(cr(P) - .062, (1.146 + .010 * step(.12, .02, x) - z) * .9, .030)
        ends = np.maximum((1.194 - .62 * (x - .106) - z) * .85, vw(z) + F(.002) - x)                      # slanted end: the notch over the lapel
        return smax(d, np.where(y < .055, ends, -.03), .004)
    colr = sheet(lambda P: solid(P) - F(.010) * bell(cr(P), .002, .018), lambda P: np.maximum(np.maximum(colr_d(P), -cr(P) - .002), 1.02 - P[:, 2]), .0125, .0055, .003)

    def shirt(P):
        d = skin_(P) - F(.0045)
        d = smax(d, np.maximum(mx(P)[:, 0] - .15, P[:, 1] - .06), .004)
        return np.minimum(np.maximum(np.maximum(d, P[:, 2] - 1.20), V0 - .03 - P[:, 2]), scol(P))
    SCOL = [(.006, 1.232), (.050, 1.265), (.20, 1.275), (.20, 1.19), (.080, 1.142)]
    scol_d = lambda P: polygon(np.stack([np.abs(P[:, 0]), P[:, 2]], 1), SCOL)
    scol = sheet(lambda p: b.neck(p) - F(.004), scol_d, .008, .0045, .003)

    TIE = [(-.018, 1.222), (.018, 1.222), (.015, 1.185), (.036, .98), (0, V0 - .02), (-.036, .98), (-.015, 1.185)]
    tb = lambda P: skin_(P) - F(.004)
    tie_d = poly_xz(TIE, .05, False)
    tie = lambda P: sheet(tb, tie_d, .009, .007, .008)(P) + .0035 * bell(P[:, 0], .002, .006) * step(1.10, 1.17, P[:, 2]) * step(1.19, 1.17, P[:, 2])       # dimple
    kp, kn = front(tb, 0, 1.205)
    knot = lambda P: smin(tie(P), ell(P, kp + kn * .010, (.026, .018, .023)) + .0012 * bell(P[:, 2] - .5 * P[:, 0], 1.208, .003), .004)
    pin_c, pin_n = front(tb, 0, 1.075)
    bt = [front(solid, x, z) for z in (.865, .775, .685) for x in (-.070, .072)]
    pk = front(solid, .186, 1.020)
    PB = basis(pk[1])

    def square(P):  # three points of a silk handkerchief
        q = (P - pk[0]) @ PB
        U = q[:, [0, 2]]
        d = polygon(U, [(-.034, -.014), (.030, -.014), (.032, .014), (.022, .034), (.010, .016), (-.004, .042), (-.016, .015), (-.030, .028)])
        return smax(np.abs(q[:, 1] - .004 - .003 * np.sin(q[:, 0] * 190)) - .0040, d, .002)
    welt = sheet(solid, poly_xz([(.148, .996), (.222, 1.004), (.222, 1.022), (.148, 1.014)], .05), .0048, .0050, .002)
    welt_l = lambda P: np.where(P[:, 0] > 0, welt(P), 9)
    FLP = [(.134, .812), (.238, .826), (.243, .780), (.234, .769), (.146, .757), (.136, .764)]
    fl_d = poly_xz(FLP, .03)
    calm = lambda P: smin(skin_(P), b.legs(P), .06) - F(.0165)
    pflap = sheet(calm, lambda P: fl_d(P), .0070, .0050, .0025)

    fl = front(solid, -.158, 1.098)
    FB = basis(fl[1] + A(-.1, 0, .25))
    fq = lambda P: (P - fl[0] - fl[1] * F(.016)) @ FB

    def flower(P):  # carnation: four frilled layers
        q = fq(P)
        a, r = np.arctan2(q[:, 2], q[:, 0]), np.hypot(q[:, 0], q[:, 2])
        d = ell(q, (0, .006, 0), (.012, .010, .012))
        for i, (R, h, cup) in enumerate(((.031, .000, 6.), (.026, .006, 9.), (.019, .011, 14.), (.011, .015, 20.))):
            e = R * (.86 + .14 * np.abs(np.sin(a * 4.5 + i * 1.1))) + .0016 * np.sin(a * 31 + i)
            d = np.minimum(d, smax(np.abs(q[:, 1] - h - cup * r * r + .0034 * np.sin(a * 9 + i * 2) * r / R) - .0017, r - e, .001))
        return d
    leaf = lambda P: (lambda q: smax(np.abs(q[:, 1] + .010 + 4 * q[:, 0] ** 2) - .0018, np.hypot(np.abs(q[:, 0]) + .020, q[:, 2] + .038) - .032, .001))(fq(P))

    def lines(P):
        """Where the seams are: [(distance, length along)]."""
        u, al, armd, sleeve = G.uv(P)
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        return u, al, armd, sleeve, polyline(P[:, [0, 2]], EDGE)[0] * np.where(y < 0, 1, 9)

    def over(P):                                                                                 # < 0 on the flap that lies on top
        e = np.interp(P[:, 2], [p[1] for p in EDGE[::-1]], [p[0] for p in EDGE[::-1]]).astype(F)
        return e - P[:, 0]

    def wool(c, u, al, stripe=1.0):
        P = c.P
        col = SUIT * (1 + .16 * (fbm(P, (9, 9, 6), 2, 1) - .5) + .30 * (vnoise(P, 520, 4) - .5) + .10 * twill(u, al))[:, None]
        col = mix(col, SUIT_LT, np.clip(c.edge * 1.2, 0, 1) * .45)
        st = step(.0021, .0010, np.abs((u / .0240) % 1 - .5) * .0240) * (.80 + .20 * twill(u, al, .0040))
        return mix(col, STRIPE, st * .60 * stripe)

    def jacket_paint(c):
        P, z = c.P, c.P[:, 2]
        u, al, armd, sleeve, e = lines(P)
        col = wool(c, u, al)
        sd, sal = G.seams(P)
        col = mix(col, SUIT_DK, bell(sd, 0, .0016) * .85)
        on = (z < V0 + .006) & (P[:, 1] < 0)
        o = over(P)
        col = mix(col, SUIT_DK * .8, bell(o, .0022, .0026) * on * .9)
        col = mix(col, hexc("#6A6E82"), stitches(o + .007, z, .0068, .0009) * on * .75)
        x = np.abs(P[:, 0])
        col = mix(col, SUIT_DK, bell(x, .543, .0014) * (z > .9) * .5)
        for zc in (.865, .775, .685):                                                              # worked buttonholes on the flap's edge
            bh = np.maximum(np.abs(P[:, 0] + .070) - .015, np.abs(z - zc) - .0018)
            col = mix(col, SUIT_DK * .6, step(.0022, .0008, bh) * (P[:, 1] < 0) * .9)
        sb = sleeve_buttonholes(b, P)
        col = mix(col, SUIT_DK * .6, step(.0018, .0006, sb) * .9)
        ash = step(.60, .84, vnoise(P, 55, 7)) * bell(np.hypot(P[:, 0] + .02, z - .905), 0, .055) * step(.1, -.1, P[:, 1])
        col = mix(col, hexc("#B9B2A8"), ash * .50)                                                 # cigar ash on the belly
        dust = step(.66, .56, z) * .10 + .05
        return dict(col=grime(col, c, dust * np.ones(len(P), F), hexc("#58504A"), 30), rough=.80 - .12 * step(.4, .7, fbm(P, 12, 2, 9)))

    def jacket_detail(P):
        u, al, armd, sleeve, e = lines(P)
        sd, sal = G.seams(P)
        h = .00022 * twill(u, al) + .0010 * (fbm(P, 24, 3, 5) - .5) + seam_h(sd, sal)
        on = (P[:, 2] < V0 + .006) & (P[:, 1] < 0)
        o = over(P)
        h = h + on * (.0036 * step(.0022, -.0016, o) * step(-.25, -.02, o) + .0006 * stitches(o + .007, P[:, 2], .0068, .0010) - .0006 * bell(o, -.007, .0022))
        return h - .0010 * bell(np.abs(P[:, 0]), .543, .0014) * (P[:, 2] > .9)

    def lap_paint(c):
        P = c.P
        x, z = np.abs(P[:, 0]), P[:, 2]
        u = (x - .004) * .938 - (z - (V0 - .012)) * .346                                           # the stripes follow the front edge
        col = wool(c, u, z * .938 + x * .346)
        d = lap_d(P)
        col = mix(col, hexc("#6A6E82"), stitches(d + .0055, z + .4 * x, .0068, .0009) * .8)
        k = np.maximum(np.abs((P[:, 0] - .176) * .5 + (z - 1.118) * .85) - .0016, np.abs((P[:, 0] - .176) * .85 - (z - 1.118) * .5) - .013)
        col = mix(col, mix(SUIT_DK * .5, hexc("#7A7E92"), step(.0, .0014, k)), step(.0030, .0018, k))            # buttonhole
        return dict(col=col, rough=.72)

    def lap_detail(P):
        x, z = np.abs(P[:, 0]), P[:, 2]
        d = lap_d(P)
        return .00022 * twill((x - .004) * .938 - z * .346, z * .938 + x * .346) - .0007 * bell(d, -.0055, .0022) + .0007 * stitches(d + .0055, z + .4 * x, .0068, .0010) + .0008 * (fbm(P, 20, 2, 5) - .5)

    def col_paint(c):
        P = c.P
        a = np.arctan2(P[:, 0], P[:, 1] - .03)
        col = wool(c, a * .158, cr(P))
        d = colr_d(P)
        col = mix(col, SUIT_DK, bell(P[:, 0], 0, .0014) * (P[:, 1] > .1) * .6)
        return dict(col=mix(col, hexc("#6A6E82"), stitches(d + .0055, a * .17, .0068, .0009) * .8), rough=.78)
    col_detail = lambda P: (lambda d, a: .00022 * twill(a * .158, cr(P)) - .0007 * bell(d, -.0055, .0022) + .0007 * stitches(d + .0055, a * .17, .0068, .0010))(colr_d(P), np.arctan2(P[:, 0], P[:, 1] - .03))

    def flap_paint(c):
        P = c.P
        u, al, *_ = G.uv(P)
        col = wool(c, u + .006, al)
        d = np.minimum(fl_d(P), 9)
        return dict(col=mix(col, hexc("#6A6E82"), stitches(d + .0050, P[:, 0], .0068, .0009) * (P[:, 2] < .806) * .8), rough=.8)

    # ---- shirt, tie
    def white(c):
        P = c.P
        hb = np.abs(((P[:, 0] + np.abs(((P[:, 2] / .016) % 1) - .5) * .008) / .0052) % 1 - .5) * 2         # herringbone in the weave
        col = hexc("#E6E1D5") * (1 - .055 * step(.35, .65, hb) + .05 * (fbm(P, 12, 2, 4) - .5))[:, None]
        col = mix(col, hexc("#B9B2A4"), stitches(scol_d(P) + .0052, P[:, 0] + P[:, 2], .0062, .0008) * (P[:, 2] > 1.14) * .7)
        col = mix(col, hexc("#CFC8B8"), bell(P[:, 2], 1.262, .006) * .4)
        return dict(col=grime(col, c, np.full(len(P), .05, F), hexc("#9A8A6A")), rough=.78)

    def tie_uv(P):
        kn_ = P[:, 2] > 1.186
        return np.where(kn_, P[:, 2] - .9 * P[:, 0], P[:, 2] + P[:, 0]) / F(.030), np.where(kn_, P[:, 2] + P[:, 0], P[:, 2] - P[:, 0])

    def tie_paint(c):
        s, v = tie_uv(c.P)
        f_ = np.abs(s % 1 - .5)
        rib = .5 + .5 * np.sin(v * TAU / .0030)
        col = BURG * (.92 + .16 * rib + .18 * (vnoise(c.P, 40, 6) - .5))[:, None]
        dia = np.abs((s * 1.0 + .5) % 1 - .5) * .030 + np.abs(((v / .012) % 1) - .5) * .012             # woven diamonds between the stripes
        col = mix(col, hexc("#E8B65A"), step(.0036, .0026, dia) * .9)
        col = mix(col, hexc("#D9A441") * (.9 + .2 * rib)[:, None], step(.165, .135, np.abs(f_ - .30)) * step(.055, .035, np.abs(f_ - .30)))
        return dict(col=mix(col, hexc("#3E0C14"), step(.30, .42, 1 - c.ao) * .3), rough=.36 + .10 * rib)

    # ---- head: broad jaw, two chins, heavy lids, pencil moustache
    def head_extra(P, q, d):
        mz = P[:, 2] - f.MZ(P[:, 0])
        fr = step(-.05, -.09, P[:, 1])
        d = d - .0046 * bell(mz, 0, .0030) * step(.052, .040, q[:, 0]) * fr                         # lips closed, only a line between them
        d = d + .0022 * bell(np.hypot(q[:, 0] - .057, mz * .8), 0, .0050) * fr                      # corners pulled in
        d = d - .0016 * bell(np.hypot((q[:, 0] - .064) * 1.4, mz + .002), 0, .009) * fr
        d = d - .0030 * bell(P[:, 2] - .10 * q[:, 0] ** 2, 1.337, .006) * step(.09, .05, q[:, 0]) * step(-.08, -.12, P[:, 1]) * 0
        e = np.hypot((q[:, 0] - .068) / 1.30, P[:, 2] - 1.500)                                      # fold above the heavy lid
        d = d + .0026 * bell(e, .0400, .0030) * step(1.505, 1.520, P[:, 2]) * step(0, -.08, P[:, 1])
        for i, (x0, x1, z0) in enumerate(((.040, .098, 1.462), (.052, .108, 1.451))):               # bags under the eyes
            m_ = (q[:, 0] - x0) / (x1 - x0)
            d = d + .0015 * bell(P[:, 2], z0 - .012 * np.sin(np.clip(m_, 0, 1) * math.pi), .0020) * step(-.05, .25, m_) * step(1.05, .75, m_) * step(0, -.08, P[:, 1])
        s_, _ = polyline(P[:, [0, 2]], [(.118, 1.470), (.128, 1.440), (.124, 1.408)])                # an old scar on the left cheek
        return d + (.0020 * bell(s_, 0, .0022) - .0010 * bell(s_, .0045, .0022)) * step(0, -.05, P[:, 1])

    f = face(jaw=((0, -.012, 1.405), (.188, .166, .138)), chin=((0, -.135, 1.340), (.052, .044, .036)), cheek=((.104, -.118, 1.425), (.066, .056, .052)), jowl=1.6,
             lid=(.0125, .20), low=.0190, bag=1.35, ear=1.05, nose=big_nose(0, 1.1, ((0, -.236, 1.452), (.041, .044, .036)), .040), ridge=.034,
             mouth=NS(z=1.372, w=.052, c=.05, skew=.10, open=0., up=.0062, lo=.0105), extra=head_extra)

    def head_paint(c, r):
        P = c.P
        q, fr = mx(P), step(0, -.06, P[:, 1])
        col, mz = r["col"], P[:, 2] - f.MZ(P[:, 0])
        col = mix(col, SK * A(.86, .66, .58), step(.034, .058, q[:, 0]) * step(.070, .062, q[:, 0]) * bell(mz, 0, .012) * fr * .75)       # lips fade into the skin
        col = mix(col, SK * A(.66, .40, .34), step(.62, .85, vnoise(P @ rotm(0, 0, 0), (420, 200, 90), 6)) * step(.050, .040, q[:, 0]) * bell(mz, 0, .010) * fr * .30)
        e = np.hypot((q[:, 0] - f.E[0]), P[:, 2] - f.E[2])
        lid = np.abs(norm(q - A(*f.E)) - f.ER - .003)
        s_, _ = polyline(P[:, [0, 2]], [(.118, 1.470), (.128, 1.440), (.124, 1.408)])
        col = mix(col, SK * A(1.16, 1.02, .98), bell(s_, 0, .0026) * fr * .7)
        for x, z_ in ((-.098, 1.398), (.030, 1.612), (-.140, 1.470)):                              # moles
            col = mix(col, hexc("#4A2A1C"), step(.0042, .0026, np.hypot(P[:, 0] - x, P[:, 2] - z_)) * fr * .85)
        shine = bell(np.hypot(P[:, 0] + .02, (P[:, 2] - 1.625) * 1.5), 0, .06) * fr
        return dict(col=col, rough=np.clip(r["rough"] - .10 * shine, .2, 1))

    def whiskers(P):  # pencil moustache
        q = mx(P)
        c = on_front(f.core, [(x, z) for x, z in ((.004, 1.396), (.024, 1.399), (.044, 1.394), (.060, 1.381))], .004)
        return chain(q, c, [.0040, .0062, .0050, .0012], .003) - .0014 * locks(q[:, 0] * .8 + q[:, 2], q[:, 2], .0055, 3)
    hdir = lambda P: P[:, 2] + .12 * P[:, 1] + .030 * step(.02, .20, P[:, 1]) * np.abs(P[:, 0]) / .2

    def hair(P):  # slicked back, grey at the temples, ducktail in the neck
        d = f.base(P) - F(.0085)
        u = hdir(P)
        d = d - .0045 * locks(u, P[:, 1], .021, 5, .9) - .0018 * locks(u, P[:, 1], .0085, 8, 1.1)
        line = 1.498 + .075 * step(-.02, -.10, P[:, 1]) - .14 * step(.03, .12, P[:, 1])
        line = line + .012 * (vnoise(np.stack([P[:, 0] * 55, P[:, 1] * 55, P[:, 0] * 0], 1), 1., 3) - .5) - .018 * bell(P[:, 0], 0, .05) * step(.05, .15, P[:, 1])
        d = smax(d, -ell(mx(P), (.200, .016, 1.482), (.042, .050, .068)), .006)                           # free ear
        side = np.maximum(-.050 - P[:, 1] - .3 * (P[:, 2] - 1.50) + .010 * (locks(u, P[:, 1], .012, 9) - .6), line - P[:, 2])
        return smax(smax(d, side, .005), -f.base(P) - .006, .002)

    HT = rotm(-7, -7, 0)                                                         # fedora, tipped to one side
    HC = (0, .012, 1.640)
    loc = lambda P: (P - A(*HC)) @ HT
    rim = lambda q: np.hypot(q[:, 0] / .93, q[:, 1])

    def fedora(P):
        q = loc(P)
        r = rim(q)
        a = np.arctan2(q[:, 0], -q[:, 1])
        bz = .024 * np.cos(2 * a + math.pi) * step(.18, .30, r) + .010 * step(.27, .305, r) - .020 * step(.2, .3, r) * np.cos(a) ** 3 * (np.cos(a) > 0)
        brim = smax(np.abs(q[:, 2] - bz) - .0048 - .0016 * step(.2885, .2905, r), r - .302, .004)      # bound edge
        crown = smax(np.hypot(q[:, 0] / .90, q[:, 1]) - (.206 - .16 * np.clip(q[:, 2], 0, .3)), q[:, 2] - .205 - .10 * q[:, 1], .070)
        crown = smax(crown, -(q[:, 2] - .005), .01)
        crown = smax(crown, -ell(q, (0, .01, .235), (.040, .165, .085)), .040)                       # crease on the top
        crown = smax(crown, -ell(mx(q), (.148, -.135, .165), (.058, .075, .075)), .036)               # pinches
        crown = crown + .0045 * bell(q[:, 2] + .4 * q[:, 0], .115, .010) * bell(a, -1.3, .5) - .003 * vnoise(P, 16, 5)          # a dent, soft felt
        d = smin(brim, crown, .014)
        return smax(d, -ell(q, (0, 0, -.012), (.176, .194, .155)), .004)

    def band(P):
        q = loc(P)
        d = smax(np.hypot(q[:, 0] / .90, q[:, 1]) - (.2115 - .16 * np.clip(q[:, 2], 0, .3)), np.abs(q[:, 2] - .036) - .023, .002)
        a = np.arctan2(q[:, 1] + .03, q[:, 0]) * .195                                                 # flat bow on his left
        w = np.abs(a)
        loops = smax(np.abs(np.hypot(q[:, 0] / .90, q[:, 1]) - (.2195 - .16 * np.clip(q[:, 2], 0, .3)) - .004 * np.sin(np.clip(w / .046, 0, 1) * math.pi)) - .0034, np.maximum(w - .046 - .006 * np.cos((q[:, 2] - .036) * 180), np.abs(q[:, 2] - .036) - .019 - .06 * w), .002)
        loops = np.where(q[:, 0] > 0, loops, 9)
        kn_ = np.where(q[:, 0] > 0, smax(np.hypot(q[:, 0] / .90, q[:, 1]) - (.2285 - .16 * np.clip(q[:, 2], 0, .3)), np.maximum(w - .0085, np.abs(q[:, 2] - .036) - .025), .004), 9)
        return np.minimum(np.minimum(d, loops), kn_)
    band_h = lambda P: .0004 * np.sin(np.arctan2(loc(P)[:, 1], loc(P)[:, 0]) * .2 * TAU / .0036) - .0010 * bell(np.abs(loc(P)[:, 2] - .036), .0195, .0010)
    band_p = lambda c: dict(col=mix(BURG * (.90 + .25 * np.clip(c.h / .0004, -1, 1) * .5 + .2 * (fbm(c.P, 20, 2, 3) - .5))[:, None], hexc("#C2525A"), np.clip(c.edge, 0, 1) * .4), rough=.45)

    # a small feather tucked under the ribbon
    FC0, FC1 = HT @ A(.160, -.128, .038) + A(*HC), HT @ A(.176, .000, .150) + A(*HC)
    fdir = (FC1 - FC0) / norm((FC1 - FC0)[None])[0]
    fnm = HT @ A(.87, -.42, .25)
    fnm = fnm - fdir * (fnm @ fdir)
    fnm = fnm / norm(fnm[None])[0]
    fsd = np.cross(fnm, fdir)
    FL = float(norm((FC1 - FC0)[None])[0])
    fe = lambda P: (lambda p: (p @ fdir, p @ fsd, p @ fnm))(P - FC0)

    def feather(P):
        t, s, n = fe(P)
        w = .0165 * np.sqrt(np.clip(np.sin(np.clip(t / FL, 0, 1) ** .7 * 3.14159), 0, 1)) + .0012
        w = w - .004 * step(.70, .95, np.sin((t + np.abs(s) * .9) * 210))                           # splits in the vane
        d = np.maximum(np.maximum(np.abs(s) - w, np.abs(n - .012 * np.sin(np.clip(t / FL, 0, 1) * math.pi) - .15 * np.abs(s)) - .0016), np.maximum(-t, t - FL))
        return np.minimum(d, np.maximum(np.hypot(s, n - .012 * np.sin(np.clip(t / FL, 0, 1) * math.pi)) - .0019, np.maximum(-t - .02, t - FL * .97)))

    def feather_p(c):
        t, s, n = fe(c.P)
        bar = step(.35, .60, np.sin((t - np.abs(s) * .8) * 260))
        col = mix(hexc("#C9B79A"), hexc("#5A3A28"), bar * step(.10, .3, t / FL))
        col = mix(col, hexc("#2F5F6A"), step(.72, .9, t / FL) * .8)
        col = col * (.85 + .3 * step(.3, .7, np.sin((t + np.abs(s) * 1.1) * 1500) * .5 + .5))[:, None]
        return dict(col=mix(col, hexc("#EFE6D2"), step(.0022, .0012, np.abs(s))), rough=.6)

    def felt(c):
        q = loc(c.P)
        r = rim(q)
        P = c.P
        col = hexc("#2D2F3B") * (1 + .22 * (fbm(P, (30, 30, 12), 3, 8) - .5) + .34 * (vnoise(P, 480, 2) - .5))[:, None]
        col = mix(col, hexc("#5E616F"), np.clip(c.edge * 1.2, 0, 1) * .35)
        col = mix(col, hexc("#8A8A8C"), step(.74, .90, fbm(P, (70, 70, 25), 3, 12)) * step(-.1, .6, c.up) * .35)     # dust
        bd = step(.2875, .2895, r)
        col = mix(col, hexc("#3A1A22") * (.9 + .3 * step(.4, .6, .5 + .5 * np.sin(np.arctan2(q[:, 0], q[:, 1]) * 520)))[:, None], bd)
        return dict(col=mix(col, hexc("#8E8F9A"), stitches(r - .2850, np.arctan2(q[:, 0], q[:, 1]) * .29, .0085, .0009) * .5), rough=.95 - .4 * bd)
    felt_h = lambda P: .0007 * fbm(P, 90, 3, 4) + .00035 * vnoise(P, 520, 6)

    # ---- cigar between two fingers of the right hand, rings on both
    JR = J
    g = (JR["RightHandIndex2"] + JR["RightHandMiddle2"]) / 2
    cg = (float(g[0]) + .004, float(g[1]) - .002)
    C0, C1 = 1.000, 1.158
    cigar = lambda P: smin(cone(P, (cg[0], cg[1], C0), (cg[0], cg[1], C1), .0105, .0135), sphere(P, (cg[0], cg[1], C0 + .004), .008), .004) - .0009 * step(C1 - .020, C1 - .012, P[:, 2]) * vnoise(P, 260, 4)

    def cigar_paint(c):
        z = c.P[:, 2]
        a = np.arctan2(c.P[:, 1] - cg[1], c.P[:, 0] - cg[0])
        col = mix(hexc("#5A3620"), hexc("#7E5230"), step(.3, .7, vnoise(np.stack([a * .02 + z * .4, z, a * .01], 1), (220, 60, 220), 3)))
        col = mix(col, hexc("#3A2012"), step(.8, 1, np.abs(((z * 26 + a / TAU) % 1) - .5) * 2) * .6)
        bz = np.abs(z - (C0 + .045))
        bnd = step(.0105, .0092, bz)
        orn = mix(BURG, GOLD, np.clip(step(.0066, .0074, bz) + step(.0042, .0032, np.hypot((((a / TAU * 9) % 1) - .5) * .0085, z - C0 - .045)), 0, 1))
        col = mix(col, orn, bnd)
        t = z - C1 + .004
        col = mix(col, mix(hexc("#D8D4CC"), hexc("#6E6A66"), step(.35, .7, vnoise(c.P, 240, 4))), step(-.014, -.010, t))
        col = mix(col, hexc("#2A1810"), bell(t, -.0185, .0025) * .8)
        return dict(col=mix(col, hexc("#FF6A1C"), bell(t, -.0135, .0026) * .95), rough=.8 - .45 * bnd, metal=bnd * .3)

    def ringer(side, f, arm, out):
        """a ring that fits: the band follows the measured section of the finger, `out` metres past its middle joint"""
        i, j = JR["%sHand%s2" % (side, f)], JR["%sHand%s3" % (side, f)]
        d = (j - i) / np.sqrt(((j - i) ** 2).sum())
        ez = A(0, 0, 1) - d * d[2]
        ez = ez / np.sqrt((ez ** 2).sum())
        R = np.stack([np.cross(ez, d), ez, d], 1)
        tr = arm[0][arm[1]].astype(np.float64)
        e1, e2 = tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0]
        c, ang = j + d * F(out), np.arange(36) * TAU / 36

        def section(c):
            r = np.full(36, .016)
            for k, a in enumerate(ang):
                v = (R[:, 0] * math.cos(a) + R[:, 1] * math.sin(a)).astype(np.float64)
                h, s = np.cross(v, e2), c.astype(np.float64) - tr[:, 0]
                det = (e1 * h).sum(1)
                det[np.abs(det) < 1e-12] = 1e-12
                q = np.cross(s, e1)
                u, w, t = (s * h).sum(1) / det, q @ v / det, (e2 * q).sum(1) / det
                t = t[(u >= 0) & (w >= 0) & (u + w <= 1) & (t > 1e-4)]
                if len(t):
                    r[k] = t.min()
            return r
        for _ in range(4):                                                                           # to the middle of the finger
            r = np.minimum(section(c), .034)
            c = c + (R[:, 0] * F((r * np.cos(ang)).mean()) + R[:, 1] * F((r * np.sin(ang)).mean()))
        r = np.minimum(section(c), np.median(r) * 1.25)
        r = np.maximum(r, (np.roll(r, 1) + np.roll(r, -1)) / 2)
        print("[G50] ring %s %s: finger %.1f-%.1f mm" % (side, f, r.min() * 1000, r.max() * 1000))
        top = float(np.interp(TAU / 4, ang, r))
        gem = c + R[:, 1] * F(top + .0070)

        def band(P):
            q = (P - c) @ R
            a = np.arctan2(q[:, 1], q[:, 0]) % TAU
            rr = np.interp(a, np.append(ang, TAU), np.append(r, r[0])).astype(F) + F(.0012)
            wide = .0032 + .0016 * np.clip(np.sin(a), 0, 1)
            return (np.hypot((np.hypot(q[:, 0], q[:, 1]) - rr) / F(.0024), q[:, 2] / wide) - 1) * F(.0024)

        def cut(P):                                                                                  # faceted stone
            q = P - gem
            a = np.arctan2(q[:, 1], q[:, 0])
            return (np.hypot(q[:, 0], q[:, 1]) * np.cos((a % (TAU / 8)) - TAU / 16) + .75 * np.maximum(q[:, 2] + .002, 0) - .0098) * .8 + 9 * (q[:, 2] > .0075) * 0
        claws = lambda P: np.minimum.reduce([sphere(P, gem + A(.0098 * math.cos(k * TAU / 6), .0098 * math.sin(k * TAU / 6), .0006), .0021) for k in range(6)])
        return (lambda P: np.minimum(np.minimum(band(P), ell(P, gem - A(0, 0, .004), (.0112, .0112, .0052))), claws(P))), \
            (lambda P: smax(smax(cut(P), P[:, 2] - gem[2] - .0062, .0006), gem[2] - .006 - P[:, 2], .001)), c

    # ---- parts
    ch.carrier(b.solid, ((-.66, -.40, .10), (.66, .36, 1.38)), 10)
    f.parts(ch, f.paint(SK, nred=.30, blush=.32, shadow=.42, beard_line=1.43, lid_col=hexc("#7A4534"), lid_a=.5, extra=head_paint), hexc("#5B4128"),
            f.brows([(.020, 1.543, .0085), (.055, 1.553, .0125), (.098, 1.562, .0105), (.132, 1.546, .0035)], .011, lift=.007), hair_paint(hexc("#1D1817"), hexc("#5A504A"), 3), (.0, -1, .02), tris=5000)
    ch.add(Part("moustache", whiskers, ((-.09, -.26, 1.36), (.09, -.12, 1.42)), hair_paint(hexc("#17120F"), hexc("#4A3C32"), 2), 420, lambda P: .0010 * strands(mx(P)[:, 0] * .8 + P[:, 2], P[:, 2], 6, 330, .12), "Head", .0020, uv=1.5, shade=.4, cast=False))
    temple = lambda P: step(.05, -.06, P[:, 1]) * step(1.60, 1.52, P[:, 2]) * .9
    ch.add(Part("hair", hair, ((-.24, -.20, 1.33), (.24, .25, 1.66)), hair_paint(hexc("#1D1817"), hexc("#5A504A"), 5, .40, temple), 1700,
                lambda P: .0015 * strands(hdir(P), P[:, 1], 4, 260, .10), "Head", .0042, uv=1.15))
    ch.add(Part("fedora", fedora, ((-.33, -.35, 1.54), (.33, .36, 1.90)), felt, 2600, felt_h, "Head", .0050, uv=1.0))
    ch.add(Part("band", band, ((-.24, -.25, 1.58), (.26, .27, 1.75)), band_p, 900, band_h, "Head", .0034, cast=False, uv=1.1))
    lo, hi = np.minimum(FC0, FC1) - .035, np.maximum(FC0, FC1) + .035
    ch.add(Part("feather", feather, (lo, hi), feather_p, 260, lambda P: (lambda f3: .0004 * np.sin((f3[0] + np.abs(f3[1]) * 1.1) * 1500))(fe(P)), "Head", .0022, uv=1.4, cast=False, hide=False))
    neck_part(ch, b, SK, z=(1.14, 1.34))
    ch.add(Part("shirt", shirt, ((-.21, -.36, .86), (.21, .24, 1.30)), white, 1500, lambda P: .00025 * twill(P[:, 0], P[:, 2], .004) + .0016 * step(.013, .011, np.abs(P[:, 0])) * (P[:, 2] < 1.2)
                - .0006 * bell(scol_d(P), -.0052, .0018) * (P[:, 2] > 1.14) + .0016 * (fbm(P, (16, 16, 30), 2, 3) - .5) * (P[:, 2] < 1.16), None, .0040, uv=1.1))
    ch.add(Part("tie", knot, ((-.06, -.40, .86), (.06, .02, 1.25)), tie_paint, 600, lambda P: .00025 * np.sin(tie_uv(P)[1] * TAU / .0030) - .0008 * bell(np.abs(tie_d(P)), .004, .0012), None, .0030, cast=False, uv=1.5))
    ch.add(Part("jacket", jacket, ((-.60, -.40, .54), (.60, .36, 1.26)), jacket_paint, 7300, jacket_detail, None, .0054, smooth=4, uv=1.05))
    ch.add(Part("lapels", lapel, ((-.25, -.40, .87), (.25, .10, 1.23)), lap_paint, 1000, lap_detail, None, .0030, cast=False, uv=1.2))
    ch.add(Part("collar", colr, ((-.23, -.10, 1.05), (.23, .32, 1.29)), col_paint, 800, col_detail, None, .0034, uv=1.1))
    ch.add(Part("flaps", pflap, ((-.27, -.36, .735), (.27, .0, .85)), flap_paint, 330, lambda P: .00022 * twill(P[:, 0], P[:, 2]) - .0007 * bell(fl_d(P), -.0050, .0020), None, .0030, cast=False, uv=1.2))
    ch.add(Part("trousers", slacks(b, .013, .148, .66, 1, crease=.006, cuff=.0055), ((-.33, -.33, .12), (.33, .36, .68)), slacks_paint(b, lambda c, u, al: wool(c, u, al), SUIT_DK), 1700,
                lambda P: slacks_detail(b, P, 1) + .00022 * twill(P[:, 0], P[:, 2]), None, .0058, smooth=4, uv=.85))
    sbt = [(ray(solid, *arm_axis(b, s * x, 118), .02), arm_axis(b, s * x, 118)[1]) for s in (1, -1) for x in (.478, .500, .522, .544)]
    many(ch, "gold", [(lambda P, p=p, n=n: crest_button(P, p + n * .004, n, .0140), metal) for p, n in bt] + [(lambda P, p=p, n=n: crest_button(P, p + n * .002, n, .0078), metal) for p, n in sbt[:0]]
         + [(lambda P: box(P, pin_c + pin_n * .020, (.030, .0032, .0036), .0015, basis(pin_n)) - .0004 * np.sin(P[:, 0] * 900), metal), (lambda P: sphere(P, pin_c + pin_n * .024, .0065), flat(hexc("#D8E6EE"), .1))],
         ((-.10, -.40, .66), (.10, -.05, 1.12)), 850, vox=.0024, cast=False, hide=False, uv=1.5)
    many(ch, "sleevebuttons", [(lambda P: np.minimum.reduce([crest_button(P, p + n * .002, n, .0085) for p, n in sbt]), metal)], ((-.57, .02, .93), (.57, .24, 1.16)), 420, vox=.0026, cast=False, hide=False, uv=1.3)
    # watch chain across the belly, into the left pocket, with a charm
    W = curve(on_front(solid, [(.074, .770), (.092, .742), (.122, .722), (.156, .728), (.180, .752), (.190, .775)], .0085), 4)
    ci = int(np.argmin(W[:, 2]))
    fob = W[ci] + A(0, -.004, -.022)
    many(ch, "chain", [(lambda P: rope(P, W, .0042), metal), (lambda P: np.minimum(smax(norm((P - fob)[:, [0, 2]]) - .0145, np.abs(P[:, 1] - fob[1]) - .0036, .001) - .0010 * np.cos(np.arctan2(P[:, 0] - fob[0], P[:, 2] - fob[2]) * 8), torus(P, fob + A(0, 0, .016), .0040, .0014, rotm(90, 0, 0))), metal)],
         (W.min(0) - .045, W.max(0) + .012), 420, vox=.0024, cast=False, hide=False, uv=1.5)
    # banknotes sticking out of the right pocket
    nt = front(solid, -.190, .826)
    NB = basis(nt[1])
    notes = [(nt[0] + nt[1] * F(.003 + .0036 * i) + A(dx, 0, dz), NB @ rotm(0, a_, 0)) for i, (dx, dz, a_) in enumerate(((-.012, .008, 12), (.004, .015, -5), (.016, .004, -16)))]
    note_ = lambda P, p, R: (lambda q: smax(np.abs(q[:, 1] - .0012 * np.sin(q[:, 0] * 90)) - .0018, np.maximum(np.abs(q[:, 0]) - .021, np.abs(q[:, 2]) - .036), .0006))((P - p) @ R)

    def note_p(c, p, R):
        q = (c.P - p) @ R
        e = np.maximum(np.abs(q[:, 0]) - .021, np.abs(q[:, 2]) - .036)
        col = hexc("#9DB08A") * (.95 + .12 * np.sin(q[:, 0] * 1500) * np.sin(q[:, 2] * 1500))[:, None]
        col = mix(col, hexc("#3F6A4C"), step(.0009, .0004, np.abs(e + .0040)) + step(.0009, .0004, np.abs(e + .0062)) * .8)
        r = np.hypot(q[:, 0] / .010, (q[:, 2] - .006) / .013)
        col = mix(col, hexc("#3F6A4C"), step(.10, .05, np.abs(r - 1)) + step(.9, .5, r) * .35)
        return dict(col=mix(col, hexc("#E9E2C6"), step(-.0022, -.0012, e)), rough=.8)
    many(ch, "notes", [(lambda P, p=p, R=R: note_(P, p, R), lambda c, p=p, R=R: note_p(c, p, R)) for p, R in notes], (nt[0] - .075, nt[0] + .075), 330, vox=.0024, cast=False, uv=1.4)
    silk = lambda c: dict(col=mix(hexc("#EDE7DA"), BURG, bell(polygon(((c.P - pk[0]) @ PB)[:, [0, 2]], [(-.034, -.014), (.030, -.014), (.032, .014), (.022, .034), (.010, .016), (-.004, .042), (-.016, .015), (-.030, .028)]), -.0035, .0012) * .9), rough=.42)
    petal = lambda c: dict(col=mix(mix(hexc("#6A0C16"), hexc("#D22C38"), step(.006, .028, np.hypot(fq(c.P)[:, 0], fq(c.P)[:, 2]))), hexc("#F06A66"), np.clip(c.edge, 0, 1) * .5) * (.85 + .3 * vnoise(c.P, 420, 2))[:, None], rough=.75)
    many(ch, "trim", [(square, silk), (welt_l, lambda c: dict(col=wool(c, G.uv(c.P)[0], c.P[:, 2]), rough=.8)), (flower, petal), (leaf, lambda c: dict(col=mix(hexc("#3E6B34"), hexc("#8FB266"), step(.0014, .0006, np.abs(fq(c.P)[:, 0]))), rough=.6))],
         ((-.21, -.36, .97), (.24, -.0, 1.16)), 1150, vox=.0021, cast=False, uv=1.35)
    lk = [A(s * .572, .024, 1.047) for s in (1, -1)]
    cuffs = [(lambda P: smax(b.arms(P, tuple(r - .012 for r in SR)), np.abs(np.abs(P[:, 0]) - .558) - .022, .003), lambda c: dict(col=mix(white(c)["col"], hexc("#B9B2A4"), stitches(np.abs(c.P[:, 0]) - .5745, np.arctan2(c.P[:, 1] - .1, c.P[:, 2] - 1.05) * .06, .0062, .0009) * .8), rough=.78)),
             (lambda P: np.minimum(*[crest_button(P, p, (0, -1, -.1), .0095) for p in lk]), metal)]
    many(ch, "cuffs", cuffs, ((-.60, -.02, .94), (.60, .20, 1.15)), 640, vox=.0036, uv=1.1)
    # gold watch on the left wrist
    wc = A(.603, .089, 1.0985)
    WBs = basis((0, -.12, 1), (1, 0, 0))
    many(ch, "wristwatch", [(lambda P: torus(P, (.603, .089, 1.049), .0475, .0050, rotm(0, 90, 0), (1, 1.14)) - .0010 * np.sin(np.arctan2(P[:, 1] - .089, P[:, 2] - 1.049) * 34), metal),
                            (lambda P: (lambda q: smax(np.hypot(q[:, 0], q[:, 2]) - .0200, np.abs(q[:, 1]) - .0062, .0025))((P - wc) @ WBs), dial(wc, WBs, .0200, (GOLD, GOLD_DK, GOLD_LT), hexc("#1E2A3C"), 1.0, 5.2, hexc("#F2E6C0")))],
         ((.58, .02, .98), (.63, .16, 1.115)), 480, None, .0028, cast=False, hide=False, uv=1.4)
    ch.parts[-1].carry = False
    fine_shoes(ch, hexc("#1B1613"), hexc("#6A5A4E"), toe=hexc("#D6CEBC"), lace=hexc("#4A3A30"), wear=.35, brogue=True)
    ch.add(Part("cigar", cigar, ((cg[0] - .03, cg[1] - .03, C0 - .02), (cg[0] + .03, cg[1] + .03, C1 + .02)), cigar_paint, 300, None, "RightHand", .0022, uv=1.7, cast=False, hide=False))
    hands(ch, SK, hairy=.25, puff=.0035)
    arm = ch._arm_mesh()[:2]
    for i, (s, fg, col) in enumerate((("Right", "Ring", "#B01C30"), ("Left", "Ring", "#1C7A4A"), ("Left", "Index", "#2A4FA8"), ("Right", "Pinky", "#D8E6EE"))):
        r, gm, c = ringer(s, fg, arm, .016 if s == "Left" else .046)
        many(ch, "ring%d" % i, [(r, metal), (gm, lambda c, col=col: dict(col=mix(hexc(col), hexc(col) * 1.7 + F(.12), step(.45, .75, vnoise(c.N * F(1.5), 1.6, 3)) * .6), rough=.06))], (c - .045, c + .055), 270, "%sHand%s3" % (s, fg), .0020, cast=False, hide=False, uv=1.6)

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


# ================================================================================================ tailoring (G-54): seams, folds, small hardware
def fold(t, w):
    """Ridge of pushed-up cloth with a hollow on both sides."""
    return bell(t, 0, w) - .40 * bell(np.abs(t), 1.9 * w, 1.0 * w)


def pulls(P, segs, back=False):
    """Folds that run from a point of tension and fade out. segs: (points in (x, z), half width, height); front or back of the body."""
    d = np.zeros(len(P), F)
    on = P[:, 1] > .08 if back else P[:, 1] <= .12
    if not on.any():
        return d
    U, w0 = P[on][:, [0, 2]], step(.08, .13, P[on][:, 1]) if back else step(.12, .04, P[on][:, 1])
    h = np.zeros(len(U), F)
    for pts, w, amp in segs:
        lo, hi = np.min(pts, 0) - 4 * w, np.max(pts, 0) + 4 * w
        m = ((U > lo) & (U < hi)).all(1)
        if m.any():
            C = curve(pts, 4)
            L = float(np.sqrt((np.diff(C, axis=0) ** 2).sum(1)).sum())
            r, al = polyline(U[m], C)
            t = np.clip(al / L, 0, 1)
            h[m] += F(amp) * fold(r, w * (.75 + .6 * t)) * np.abs(np.sin((t * .92 + .08) * math.pi)) ** .6
    d[on] = h * w0
    return d


def wraps(P, a, s, items, seed=0):
    """Folds lying round a limb. a: angle round it, s: metres along it; items: (s at angle ph, how far the far side runs off, ph, height, half width)."""
    h = np.zeros(len(P), F)
    for i, (s0, tilt, ph, amp, w) in enumerate(items):
        off = s - s0 - tilt * (1 - np.cos(a - ph)) * .5 + .016 * (vnoise(P, 11, seed + i) - .5)
        m = np.abs(off) < 4 * w
        if m.any():
            h[m] += F(amp) * (.06 + .94 * (.5 + .5 * np.cos(a[m] - ph)) ** 2.4) * fold(off[m], w)
    return h


def arm_c(b, x):
    """Axis of the sleeve at |x|: y, z."""
    p = b.pts[1]
    return np.interp(x, p[:, 0], p[:, 1]).astype(F), np.interp(x, p[:, 0], p[:, 2]).astype(F)


def arm_a(b, P):
    y, z = arm_c(b, np.abs(P[:, 0]))
    return np.arctan2(P[:, 1] - y, P[:, 2] - z)


def arm_axis(b, x, deg):
    """A point on the arm's axis and the direction out of it: 0 = up, 90 = to the back."""
    y, z = arm_c(b, np.array([abs(x)]))
    a = math.radians(deg)
    return A(x, float(y[0]), float(z[0])), A(0, math.sin(a), math.cos(a))


def ray(sdf, o, n, t0=0., t1=.2):
    """Where a ray leaves the volume."""
    t = np.linspace(t0, t1, 400).astype(F)
    i = np.where(np.diff(np.sign(sdf(o + n * t[:, None]))) > 0)[0]
    return o + n * t[i[-1] if len(i) else 0]


def sleeve_folds(b, P, amp=1.0, seed=0, end=.55):
    """Fan of folds out of the inner elbow, a few hanging ones on the upper arm, cloth resting on the wrist; both arms differ."""
    h = np.zeros(len(P), F)
    x = np.abs(P[:, 0])
    for s in (1, -1):
        m = (P[:, 0] * s > .22) & (P[:, 2] > .88)
        if not m.any():
            continue
        Q, a, k = P[m], arm_a(b, P[m]), .5 + .5 * s
        i = -math.pi / 2
        items = [(.402 - .004 * k, .020, i, .0085, .0095), (.378, -.050, i + .2, .0075, .0100), (.430, .062 - .012 * k, i - .1, .0080, .0100), (.350 + .006 * k, -.075, i - .3, .0050, .0105),
                 (.300, .050, 2.2 - .5 * k, .0055, .0120), (.330 - .012 * k, -.040, .5 + .4 * k, .0045, .0120), (end - .062, .022, 1.2 - 1.6 * k, .0055, .0095), (end - .036, -.016, -1.9 + 1.2 * k, .0060, .0080)]
        h[m] = wraps(Q, a, x[m], items, seed + (3 if s > 0 else 11)) * F(amp) * step(.235, .275, x[m])
    return h


SBX = (.478, .500, .522, .544)      # buttons on a sleeve


def sleeve_buttonholes(b, P, deg=62):
    x, a = np.abs(P[:, 0]), arm_a(b, P) - math.radians(deg - 9)
    d = np.min([np.abs(x - v) for v in SBX], 0) - .0003
    return np.where(P[:, 2] > .9, np.maximum(d, (np.abs(a) - .10) * .08), 9)


def twill(u, v, pitch=.0036):
    return np.sin((u + v) * F(TAU / pitch))


def seam_h(d, al, depth=.0013):
    """Relief of a sewn seam: a sunk line, puckered cloth on both sides."""
    return -depth * bell(d, 0, .0013) + .45 * depth * bell(d, .0055, .0035) * (.55 + .45 * np.sin(al * F(TAU / .016) + 2.5 * np.sin(al * 90)))


class garment:
    """How a coat is cut: panels, armholes, two-piece sleeves. hole = (x, slope, z it is measured at, lowest z)."""
    CY = .075

    def __init__(s, b, hole=(.215, .28, 1.10, .960), front_r=None, side=(52, 126), yoke=None, back=True):
        s.b, s.h, s.r, s.side, s.yoke, s.back = b, hole, front_r or [(.6, .2), (1.1, .2)], side, yoke, back

    def hole(s, P):
        x0, k, zt, zb = s.h
        return np.maximum(x0 + k * (zt - P[:, 2]) - np.abs(P[:, 0]), zb - P[:, 2])

    def uv(s, P):
        """(across, along the stripes, distance to the armhole < 0 on the sleeve, sleeve?)"""
        x, z, y = P[:, 0], P[:, 2], P[:, 1] - F(s.CY)
        armd = s.hole(P)
        sl = armd < 0
        az = np.arctan2(np.abs(x), -y)
        R = np.interp(z, [r[0] for r in s.r], [r[1] for r in s.r]).astype(F)
        a0, a1 = (math.radians(v) for v in s.side)
        k = step(1.00, 1.08, z)
        fr = mix(R * az, np.abs(x), k) * np.sign(x)
        bk = mix(F(.215) * (math.pi - az), np.abs(x), k) * np.sign(x) + F(.012)
        u = np.where(az < a0, fr, np.where(az < a1, F(.27) * (az - a0) + F(.006), bk))
        u = np.where((k > 0) & (az >= a0) & (az < a1) & (z > s.h[3]), np.abs(x), u)
        u = np.where(sl, arm_a(s.b, P) * F(.024 * 22 / TAU), u)
        return u.astype(F), np.where(sl, np.abs(x), z).astype(F), armd, sl

    def seams(s, P):
        """Distance to the nearest seam and the length along it."""
        x, z, y = np.abs(P[:, 0]), P[:, 2], P[:, 1] - F(s.CY)
        armd = s.hole(P)
        r, az = np.hypot(x, y), np.arctan2(x, -y)
        body = armd > .001
        L = [(np.where((z > s.h[3] - .012) & (x < .36), np.abs(armd), 9), z + P[:, 1]),
             (np.where(armd < 0, np.abs(arm_a(s.b, P) - 2.55) * .08, 9), x),
             (np.where(body & (z < s.h[3] + .02), np.abs(az - math.radians(s.side[0])) * r, 9), z), (np.where(body & (z < s.h[3] + .02), np.abs(az - math.radians(s.side[1])) * r, 9), z),
             (np.where(body & (z > 1.06) & (x > .10), np.abs(P[:, 1] - .116), 9), x)]
        if s.back:
            L.append((np.where(P[:, 1] > .1, x, 9), z))
        if s.yoke:
            L.append((np.where(body & ((P[:, 1] > .1) | (s.yoke < 0)), np.abs(z - abs(s.yoke) - .10 * x), 9), P[:, 0]))
        D = np.stack([l[0] for l in L], 1)
        k = D.argmin(1)
        i = np.arange(len(P))
        return D[i, k].astype(F), np.stack([l[1] for l in L], 1)[i, k].astype(F)


# ---- trousers with real folds
LEG = ((.150, .163, .094), (.400, .150, .062), (.635, .130, .075))


def leg_a(P):
    """Angle round the leg (0 = front, + = outside) and the distance from its axis."""
    z = P[:, 2]
    cx, cy = (np.interp(z, [l[0] for l in LEG], [l[i] for l in LEG]).astype(F) for i in (1, 2))
    x, y = np.abs(P[:, 0]) - cx, P[:, 1] - cy
    return np.arctan2(x, -y), np.hypot(x, y)


def slacks(b, puff=.010, hem=.150, waist=.74, seed=0, crease=.0, cuff=.0, amp=1.0, ragged=.0):
    H = hem
    SIDE = {1: [(H + .020, .020, .2, .0100, .0100), (H + .052, -.026, 2.5, .0095, .0115), (H + .088, .034, -.9, .0070, .0120), (.392, .040, .1, .0060, .0125), (.425, -.034, 3.0, .0065, .0115), (.345, -.050, .9, .0045, .0130), (.470, .055, -.6, .0050, .0130)],
            -1: [(H + .026, -.018, .4, .0095, .0100), (H + .060, .030, -2.4, .0095, .0110), (H + .100, -.030, 1.1, .0065, .0125), (.402, -.036, -.3, .0060, .0120), (.440, .040, 2.8, .0060, .0120), (.360, .046, -1.0, .0050, .0125), (.485, -.050, .7, .0050, .0130)]}
    FR = [([(.016, .575), (.080, .560), (.150, .520)], .011, .0065), ([(-.016, .572), (-.075, .548), (-.140, .498)], .011, .0065), ([(.020, .598), (.090, .598), (.165, .580)], .010, .0050), ([(-.020, .600), (-.085, .606), (-.170, .600)], .010, .0050)]
    BK = [([(.020, .560), (.080, .535), (.160, .540)], .012, .0065), ([(-.020, .560), (-.085, .530), (-.165, .525)], .012, .0065), ([(.110, .420), (.160, .412), (.205, .430)], .011, .0050), ([(-.110, .400), (-.160, .410), (-.205, .400)], .011, .0050)]

    def f(P):
        z = P[:, 2]
        d = smin(b.torso(P), b.legs(P), .055) - F(puff)
        a, r = leg_a(P)
        h = np.zeros(len(P), F)
        for s in (1, -1):
            m = (P[:, 0] * s > 0) & (z < .56)
            if m.any():
                h[m] = wraps(P[m], a[m], z[m], SIDE[s], 30 + seed + (5 if s > 0 else 0)) * step(.56, .48, z[m])
        h = h + pulls(P, FR) + pulls(P, BK, True)
        d = d - h * F(amp)
        if crease:
            d = d - crease * (bell(a, 0, .075) + .6 * bell(np.abs(a), math.pi, .075)) * step(.60, .50, z)
        e = hem + .008 * np.cos(a) * -1
        if ragged:
            e = e + ragged * (vnoise(P, (55, 55, 20), seed) - .5)
        if cuff:
            d = d - F(cuff) * step(hem + .036, hem + .034, z + .008 * np.cos(a))
        return smax(smax(d, e - z, .004), z - waist, .006)
    return f


def slacks_seams(P):
    a, r = leg_a(P)
    d = np.minimum(np.abs(np.abs(a) - math.pi / 2) * r, np.where((P[:, 1] < .08) & (P[:, 2] > .55), np.abs(P[:, 0]), 9))
    return d.astype(F), a


def slacks_detail(b, P, seed=0, rough=.0010):
    d, a = slacks_seams(P)
    return seam_h(d, P[:, 2]) + rough * (fbm(P, (30, 30, 18), 3, seed + 5) - .5)


def slacks_paint(b, cloth_, dark, hem=.148, thread=None, dust=hexc("#6A5A48"), mud=.25, patches=None):
    """cloth_(c, u, along) -> colour."""
    def f(c):
        P, z = c.P, c.P[:, 2]
        d, a = slacks_seams(P)
        front_ = np.abs(a) < math.pi / 2
        u = np.where(front_, a * F(.024 * 14 / math.pi), (np.abs(a) - math.pi) * np.sign(a) * F(.024 * 14 / math.pi) + .012) * 1.
        col = mix(cloth_(c, u, z), dark, bell(d, 0, .0015) * .8)
        if thread is not None:
            col = mix(col, thread, (stitches(d - .0055, z, .0085, .0011) + stitches(z - hem - .016 + .008 * np.cos(a), a * .1, .0085, .0011)) * .8)
        col = col * (1 + .10 * bell(np.hypot(a * .10, (z - .41) * .8), 0, .05))[:, None]                          # rubbed knees
        return dict(col=grime(col, c, np.clip(step(.30, .13, z) * mud + .04, 0, 1), dust, 26), rough=.86)
    return f


# ---- hardware
def crest_button(P, c, n, r=.014):
    """Cast button: raised rim, a star in the middle."""
    q = (P - A(*c)) @ basis(n)
    rr, a = np.hypot(q[:, 0], q[:, 2]) / F(r), np.arctan2(q[:, 0], q[:, 2])
    h = .0026 + .0016 * step(.76, .84, rr) + .0014 * step(.03, -.03, rr - .36 - .17 * np.cos(a * 5))
    return smax((rr - 1) * F(r), np.abs(q[:, 1]) - h * F(r / .014), .0012)


def anchor2(x, z):
    """2D anchor in a unit circle, < 0 on it."""
    an = np.minimum(np.maximum(np.abs(x) - .07, np.abs(z) - .50), np.maximum(np.abs(z - .24) - .06, np.abs(x) - .28))
    an = np.minimum(an, np.maximum(np.abs(np.hypot(x, z - .02) - .46) - .08, z + .12))
    an = np.minimum(an, np.maximum(np.hypot(np.abs(x) - .47, z + .10) - .11, z + .02))
    return np.minimum(an, np.abs(np.hypot(x, z - .58) - .11) - .05)


def anchor_button(P, c, n, r=.015):
    """The same with an anchor and a rope edge."""
    q = (P - A(*c)) @ basis(n)
    x, z = q[:, 0] / F(r), q[:, 2] / F(r)
    rr, a = np.hypot(x, z), np.arctan2(x, z)
    an = anchor2(x, z)
    h = .0026 + (.0013 + .0005 * np.sin(a * 22 + rr * 9)) * step(.76, .84, rr) + .0015 * step(.05, -.04, an)
    return smax((rr - 1) * F(r), np.abs(q[:, 1]) - h * F(r / .015), .0012)


def sewn_button(P, c, n, r=.011):
    """Four holes, thread across them."""
    q = (P - A(*c)) @ basis(n)
    x, z = q[:, 0] / F(r), q[:, 2] / F(r)
    rr = np.hypot(x, z)
    ho = np.hypot(np.abs(x) - .22, np.abs(z) - .22)
    h = .0024 + .0014 * step(.68, .80, rr) - .0016 * step(.16, .10, ho) + .0012 * step(.10, .05, np.abs(np.abs(x) - .22)) * step(.26, .20, np.abs(z))
    return smax((rr - 1) * F(r), np.abs(q[:, 1]) - h * F(r / .011), .0010)


def tube3(P, C):
    """Distance from a 3D line, length along it, and the offsets sideways and upwards."""
    best, al = np.full(len(P), 9, F), np.zeros(len(P), F)
    o1, o2 = np.zeros(len(P), F), np.zeros(len(P), F)
    run = 0.
    for p, e in zip(C[:-1], C[1:]):
        ba = e - p
        L = float(np.sqrt((ba ** 2).sum()))
        t = ba / F(max(L, 1e-6))
        pa = P - p
        h = np.clip(pa @ t, 0, L)
        off = pa - h[:, None] * t
        d = norm(off)
        m = d < best
        sd = np.cross(t, A(0, 0, 1) if abs(t[2]) < .9 else A(0, 1, 0))
        sd = sd / np.sqrt((sd ** 2).sum())
        best[m], al[m], o1[m], o2[m] = d[m], (run + h)[m], (off @ sd)[m], (off @ np.cross(sd, t))[m]
        run += L
    return best, al, o1, o2


def rope(P, C, r=.004, pitch=.0082):
    """A chain, cheap in triangles: links lying and standing by turns."""
    d, al, u, v = tube3(P, C)
    k = np.cos(al * F(TAU / pitch))
    w1, w2 = r * (.80 + .34 * k), r * (.80 - .34 * k)
    return np.maximum((np.hypot(u / w1, v / w2) - 1) * F(r) * .55, d - F(r) * 1.2)                                    # d also counts past the ends


def cord(P, C, r=.004, pitch=.010, n=2):
    """Twisted rope or yarn."""
    d, al, u, v = tube3(P, C)
    return d - r * (.86 + .16 * np.abs(np.sin(np.arctan2(v, u) * n / 2 + al * F(TAU / pitch))))


def dial(c0, B, r, case, face_, h1=1., h2=4., ink=hexc("#1A1614"), sub=False):
    """Paint of a watch: case ring, twelve marks, minute dots, two hands, a small seconds dial."""
    def f_(c):
        q = (c.P - c0) @ B
        rr, a = np.hypot(q[:, 0], q[:, 2]) / r, np.arctan2(q[:, 0], q[:, 2])
        col = np.broadcast_to(face_, (len(q), 3)) * (1.04 - .16 * rr)[:, None]
        tw = np.abs((a / TAU * 12 + .5) % 1 - .5)
        big = (np.floor(a / TAU * 12 + .5) % 3) == 0
        col = mix(col, ink, step(.54, .59, rr) * step(.76, .72, rr) * step(np.where(big, .12, .08), np.where(big, .07, .04), tw))
        if sub:
            s = np.hypot(q[:, 0], q[:, 2] + .30 * r) / r
            col = mix(col, ink, np.clip(step(.05, .02, np.abs(s - .20)) + step(.04, .02, np.abs(q[:, 0] / r)) * (s < .16) * (q[:, 2] > -.32 * r), 0, 1) * .8)
        for h, l, w in ((h1, .42, .075), (h2, .66, .055)):
            t = q[:, 0] * math.sin(h) + q[:, 2] * math.cos(h)
            n = q[:, 0] * math.cos(h) - q[:, 2] * math.sin(h)
            col = mix(col, ink, step(w, w * .6, np.abs(n) / r) * (t > -.12 * r) * (t < l * r))
        col = mix(col, A(1, 1, 1), bell((q[:, 0] - q[:, 2]) / r, .75, .16) * .35 * (rr < .8))             # light on the glass
        m = step(.80, .84, rr)
        mt = metal(c, *case)
        return dict(col=mix(col, mt["col"], m), rough=.10 + .16 * m, metal=m * .9)
    return f_


# ---- shoes
def hide(c, b, light, seed=0, wear=.5):
    """Smooth leather: grain, darker creases, rubbed edges, long scuffs."""
    P = c.P
    v = fbm(P, 26, 3, seed)
    col = b * (.90 + .26 * v + .10 * (vnoise(P, 420, seed + 1) - .5))[:, None]
    col = mix(col, light, np.clip(c.edge * (.6 + v), 0, 1) * (.25 + .5 * wear))
    s = step(.70, .84, vnoise(P @ rotm(25, 30, 20), (300, 28, 60), seed + 2)) * step(.48, .66, fbm(P, 18, 2, seed + 4))
    return mix(col, light, s * wear * .8)


def fine_shoes(ch, b, light, toe=None, lace=hexc("#3A2A20"), sole=hexc("#1C1815"), wear=.5, brogue=False, thread=None, mud=.0, eyelet=GOLD, bow=True, tris=1500, seed=4, extra=None, **kw):
    kw = dict(dict(c=(.163, .018), w=.070, l=.165, shaft=.088, top=.150), **kw)
    cx, cy = kw["c"]
    l = kw["l"]
    thread = light if thread is None else thread
    base_ = lambda P: boot(mx(P), 1, **kw)[0]
    K, _ = front(base_, cx, .127, -.30, .10)
    K = K + A(0, -.004, 0)
    loop_ = curve([K, K + A(.014, -.010, .008), K + A(.034, -.012, .004), K + A(.036, -.012, -.008), K + A(.016, -.009, -.006), K], 3)
    end_ = curve([K, K + A(.010, -.010, -.010), K + A(.019, -.010, -.026), K + A(.022, -.008, -.036)], 3)

    def sdf(P):
        d = np.minimum(base_(P), ell(mx(P), (cx, cy - l + .012, .016), (.034, .020, .0145)))
        if not bow:
            return d
        q = mx(P)
        q[:, 0] = np.abs(q[:, 0] - cx) + cx
        m = (np.abs(q - K) < .06).all(1)
        if m.any():
            Q = q[m]
            d[m] = np.minimum(d[m], np.minimum(np.minimum(chain(Q, loop_, [.0034] * len(loop_)), chain(Q, end_, [.0032] * len(end_))), ell(Q, K, (.0075, .0065, .0065))))
        return d

    def bow_d(P):
        q = mx(P)
        q[:, 0] = np.abs(q[:, 0] - cx) + cx
        return np.minimum(np.minimum(chain(q, loop_, [.0034] * len(loop_)), chain(q, end_, [.0032] * len(end_))), ell(q, K, (.0075, .0065, .0065))) if bow else np.full(len(P), 9, F)

    def lines(P):
        q = mx(P) - A(cx, cy, 0)
        a = np.arctan2(q[:, 0], q[:, 2] - .03)
        cap = q[:, 1] + .100 + .012 * np.abs(a) * 0 + (.010 * np.cos(a * 2) if brogue else 0)
        yz = np.stack([q[:, 1], q[:, 2]], 1)
        quarter, qa = polyline(yz, [(-.045, .135), (-.052, .100), (-.020, .070), (.010, .040)])
        heel, ha = polyline(yz, [(.112, .160), (.092, .110), (.100, .070), (.118, .040)])
        s = .72 * q[:, 1] + .69 * q[:, 2] - .30 * np.abs(q[:, 0])
        ey = np.where((np.abs(s - .064) < .043) & (q[:, 2] > .085) & (q[:, 1] < .05), np.hypot(((s / .0215) % 1 - .5) * .0215, np.abs(q[:, 0]) - .0425), 9)
        return q, a, cap, (np.where(np.abs(q[:, 0]) > .040, quarter, 9), qa), (heel, ha), ey, laces(q, l)

    def rows(q, a, cap, qu, he):
        """Double rows of stitching and, on brogues, the punched holes between them."""
        up = q[:, 2] > .046
        st = np.zeros(len(q), F)
        for d, al in ((cap, a * .055), (qu[0] - .003, qu[1]), (he[0] - .003, he[1])):
            st = np.maximum(st, np.maximum(stitches(d - .0015, al, .0058, .0009), stitches(d + .0015 if d is cap else d - .0045, al + .003, .0058, .0009)) * up)
        ho = np.full(len(q), 9, F)
        if brogue:
            for d, al, pt in ((cap + .0085, a * .055, .0085), (qu[0] - .012, qu[1], .0085), (he[0] - .012, he[1], .0085)):
                ho = np.minimum(ho, np.where(up, np.hypot(d, ((al / pt) % 1 - .5) * pt), 9))
            r = np.hypot(a * .055, (q[:, 1] + .138))                                                            # rosette on the toe
            t = np.arctan2(a * .055, q[:, 1] + .138)
            ho = np.minimum(ho, np.where(up, np.minimum(r, np.hypot(r - .010, ((t / TAU * 7) % 1 - .5) * TAU / 7 * .010)), 9))
        return st, ho

    def detail(P):
        q, a, cap, qu, he, ey, lc = lines(P)
        st, ho = rows(q, a, cap, qu, he)
        up = step(.044, .048, q[:, 2])
        off = (lc > .001) * 1.
        h = .0005 * fbm(P, 130, 3, seed) * up + .0011 * step(.0012, -.0012, cap) * up * off + .0005 * st * off - .0011 * step(.0018, .0010, ho) * off
        h = h + up * off * (.0011 * step(-.0012, .0012, np.where(q[:, 1] > .02, .02, he[0] * 0 - .0) + 0) * 0)
        for i, (y0, k) in enumerate(((-.082, .10), (-.070, -.08), (-.060, .05))):                               # the vamp breaks when he walks
            h = h - .0014 * bell(q[:, 1] - y0 - k * a * .05 + .006 * (vnoise(P, 60, i) - .5), 0, .0022) * step(1.25, .7, np.abs(a)) * up * off * (cap > .004)
        h = h + .0012 * bell(ey, .0042, .0012) - .0012 * step(.0026, .0014, ey)
        h = h + step(.001, -.001, lc) * .0006 * np.sin((q[:, 0] + q[:, 1]) * F(TAU / .0052))                     # woven laces
        z = q[:, 2]
        al = np.arctan2(q[:, 0], q[:, 1]) * .10
        return h - .0010 * bell(z, .031, .0016) + .0007 * stitches(z - .0365, al, .0075, .0012) + (z < .028) * .0008 * fbm(P, 60, 2, 9)

    def paint(c):
        P = c.P
        q, a, cap, qu, he, ey, lc = lines(P)
        st, ho = rows(q, a, cap, qu, he)
        z = q[:, 2]
        up = step(.045, .048, z)
        col = hide(c, b, light, seed, wear)
        rough = np.full(len(P), .46 + .25 * wear, F)
        if toe is not None:
            col = mix(col, hide(c, toe, toe * A(.72, .66, .58), seed + 1, wear), step(.0012, -.0012, cap))
        col = mix(col, b * .45, bell(cap, .0015, .0014) * up * .8)
        col = mix(col, thread, st * (lc > .001) * .75)
        col = mix(col, b * .35, step(.0020, .0012, ho))
        dk = np.minimum(np.where(qu[0] < 8, np.abs(qu[0]), 9), np.abs(he[0]))
        col = mix(col, b * .40, bell(dk, 0, .0014) * up * (lc > .001) * .8)
        lw = np.maximum(step(.001, -.001, lc), step(.0012, .0004, bow_d(P)))
        lace_ = lace(P) if callable(lace) else lace
        col = mix(col, lace_ * (.85 + .3 * step(.3, .7, .5 + .5 * np.sin((P[:, 0] + P[:, 1] + P[:, 2]) * F(TAU / .0052))))[:, None], lw)
        if extra is not None:
            col = extra(P, q, col, up * (lc > .001))
        ring = step(.0060, .0052, ey) * step(.0022, .0030, ey) * (lw < .5)
        mt = metal(c, eyelet, eyelet * .5, np.minimum(eyelet * 1.4, 1))
        col = mix(mix(col, mt["col"], ring), F(.04), step(.0026, .0018, ey) * (lw < .5) * .9)
        s_ = step(.044, .041, z)
        so = mix(sole * (.85 + .4 * fbm(P, 50, 2, 6))[:, None], sole * 2.4 + F(.03), np.clip(c.edge, 0, 1) * .7)
        al = np.arctan2(q[:, 0], q[:, 1]) * .10
        so = mix(so, mix(sole * 2.0, thread, .6), stitches(z - .0365, al, .0075, .0011) * .9)
        col = mix(col, so, s_)
        dust = np.clip(step(.11, .0, z) * mud + .05 + .25 * mud * step(.5, .8, vnoise(P, 45, 3)), 0, 1)
        col = grime(col, c, dust, hexc("#7A6448"), 26)
        return dict(col=col, rough=np.clip(mix(rough, F(.88), np.maximum(s_, lw)) - .15 * ring + .2 * dust, .1, 1), metal=ring * .85)
    ch.add(Part("shoes", sdf, ((-.27, -.21, -.01), (.27, .23, kw["top"] + .03)), paint, tris, detail, None, .0042, smooth=2, carry=False, uv=1.0))


# ---- sewn-on patches: items are ((middle), [corners], colour, second colour, kind)
def patch_at(U, items):
    """(signed distance, length along the edge, index, local x, local z) of the nearest patch; U: 2D cloth coordinates."""
    best, al, k, lx, lz = np.full(len(U), 9, F), np.zeros(len(U), F), np.zeros(len(U), int), np.zeros(len(U), F), np.zeros(len(U), F)
    for i, it in enumerate(items):
        V = U - A(*it[0])
        d, a = polygon(V, it[1]), polyline(V, it[1], True)[1]
        m = d < best
        best[m], al[m], k[m], lx[m], lz[m] = d[m], a[m], i, V[m, 0], V[m, 1]
    return best, al, k, lx, lz


def patch_col(P, k, lx, lz, items):
    col = np.stack([hexc(it[2]) for it in items])[k]
    two = np.stack([hexc(it[3]) for it in items])[k]
    kind = np.array([it[4] for it in items])[k]
    fr = lambda v, s: np.abs((v / s) % 1 - .5)
    chk = .5 * (fr(lx, .014) > .25) + .5 * (fr(lz, .014) > .25)
    dot = step(.24, .18, np.hypot((lx / .012 + .5 * (np.floor(lz / .012) % 2)) % 1 - .5, (lz / .012) % 1 - .5))
    stp = step(.12, .08, fr(lx + .4 * lz, .011))
    q = np.stack([(lx / .020) % 1 - .5, (lz / .020) % 1 - .5], 1)
    flo = step(.03, -.03, np.hypot(q[:, 0], q[:, 1]) - .20 - .14 * np.abs(np.cos(2.5 * np.arctan2(q[:, 1], q[:, 0]))))
    t = np.select([kind == "check", kind == "dots", kind == "stripe", kind == "flower"], [chk, dot, stp, flo], 0.).astype(F)
    col = mix(col, two, t * .9)
    col = col * (.86 + .28 * fbm(P, 28, 3, 7) + .08 * np.sin(lx * 1900) * np.sin(lz * 1900))[:, None]
    return mix(col, hexc("#E8A92C"), step(.12, .08, np.hypot(q[:, 0], q[:, 1])) * (kind == "flower"))


def patch_over(P, col, U, items, thread, dark):
    """Paints the patches over a cloth."""
    d, al, k, lx, lz = patch_at(U, items)
    col = mix(col, patch_col(P, k, lx, lz, items), step(.0012, -.0012, d))
    col = mix(col, dark, bell(d, .0024, .0026) * .75)
    whip = step(.0062, .0050, np.abs(d + .0010)) * step(.30, .20, np.abs((al / .0125) % 1 - .5))      # overcast stitches across the edge
    return mix(col, thread, whip * .95)


def patch_h(U, items, thick=.0026):
    d, al, *_ = patch_at(U, items)
    whip = step(.0062, .0045, np.abs(d + .0010)) * step(.32, .18, np.abs((al / .0125) % 1 - .5))
    return thick * step(.0018, -.0018, d) + .0009 * whip - .0006 * bell(d, -.009, .003)


class quill:
    """A small feather from p0 to p1, flat side towards n."""
    def __init__(s, p0, p1, n, w=.011, cols=("#E9DEC6", "#5A3A28", "#2F6E7A")):
        s.p, s.w, s.c = A(*p0), w, [hexc(c) for c in cols]
        d = A(*p1) - s.p
        s.L = float(np.sqrt((d ** 2).sum()))
        s.d = d / F(s.L)
        n = A(*n)
        n = n - s.d * (n @ s.d)
        s.n = n / np.sqrt((n ** 2).sum())
        s.s = np.cross(s.n, s.d)

    def loc(s, P):
        q = P - s.p
        t = q @ s.d
        return t, q @ s.s, q @ s.n - .10 * s.L * np.sin(np.clip(t / s.L, 0, 1) * math.pi)

    def sdf(s, P):
        t, u, n = s.loc(P)
        w = s.w * np.sqrt(np.clip(np.sin(np.clip(t / s.L, 0, 1) ** .8 * 3.14159), 0, 1)) + .001
        w = w - .25 * s.w * step(.70, .95, np.sin((t + np.abs(u) * .9) * 230))
        d = np.maximum(np.maximum(np.abs(u) - w, np.abs(n) - .0016), np.maximum(-t, t - s.L))
        return np.minimum(d, np.maximum(np.hypot(u, n) - .0018, np.maximum(-t - .012, t - s.L * .95)))

    def paint(s, c):
        t, u, n = s.loc(c.P)
        col = mix(s.c[0], s.c[1], step(.3, .6, np.sin((t - np.abs(u) * .8) * 240)) * step(.1, .3, t / s.L))
        col = mix(col, s.c[2], step(.62, .82, t / s.L) * .85)
        col = col * (.84 + .3 * step(.3, .7, np.sin((t + np.abs(u) * 1.1) * 1500) * .5 + .5))[:, None]
        return dict(col=mix(col, hexc("#F2E8D2"), step(.0022, .0012, np.abs(u))), rough=.65)


def badge(P, c, n, r=.016):
    """Pin badge: domed disc."""
    q = (P - A(*c)) @ basis(n)
    rr = np.hypot(q[:, 0], q[:, 2])
    return smax(rr - r, np.abs(q[:, 1] - .10 * r + 2.6 * rr * rr) - .0028, .0014)


def badge_paint(c0, n, r, draw):
    """draw(x, z, rho, angle) -> colour, all in radii."""
    B = basis(n)

    def f(c):
        q = (c.P - A(*c0)) @ B / F(r)
        rr = np.hypot(q[:, 0], q[:, 2])
        col = draw(q[:, 0], q[:, 2], rr, np.arctan2(q[:, 0], q[:, 2]))
        return dict(col=mix(col, col * .45, step(.93, .98, rr)), rough=.22)
    return f


def yarn(P, u, v, pitch):
    """Knitted V stitches: relief 0..1. u across, v up."""
    a = np.abs(((u / pitch) % 1) - .5) * 2
    leg = np.abs(np.sin((v / pitch + .55 * a) * math.pi))
    side = np.sin(np.clip(a, 0, 1) * math.pi) ** .5 if False else np.abs(np.sin(a * 3.14159)) ** .6
    tw = .5 + .5 * np.sin((v * 1.0 + a * pitch * 1.2) * F(TAU / (pitch * .30)))
    return leg ** .7 * side * (.86 + .14 * tw)


def palette(cols, h):
    """Soft loop through colours, h in turns."""
    C = np.stack([hexc(c) for c in cols] + [hexc(cols[0])])
    x = (h % 1) * len(cols)
    i = np.minimum(x.astype(int), len(cols) - 1)
    return mix(C[i], C[i + 1], step(0, 1, x - i))


class CutCharacter(Character):
    """The kit merges UV charts smaller than 4.5 % of a Part. In a Part made of many loose pieces (dreadlocks, beads, chain) that left
    closed tubes the unwrapper cannot open, so they got no texels. Here every loose piece counts as a Part of its own."""
    bulbs = ()

    @staticmethod
    def _seams(me, nf, pid):
        fv = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", fv)
        T = fv.reshape(-1, 3)[:nf]
        lab = np.arange(len(me.vertices))
        while True:
            m = lab[T].min(1)
            new = lab.copy()
            for i in range(3):
                np.minimum.at(new, T[:, i], m)
            new = new[new]
            if (new == lab).all():
                break
            lab = new
        own = np.unique(lab[T[:, 0]], return_inverse=True)[1]
        Character._seams(me, nf, np.concatenate([own, np.full(len(pid) - nf, own.max() + 1)]))
        # charts that still close on themselves (thin tubes, coins, feathers) are cut into two halves
        co = np.empty(len(me.vertices) * 3, F)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        nv = len(co)
        ev, seam = np.empty(len(me.edges) * 2, np.int32), np.empty(len(me.edges), bool)
        me.edges.foreach_get("vertices", ev)
        me.edges.foreach_get("use_seam", seam)
        ek = np.sort(ev.reshape(-1, 2), 1).astype(np.int64) @ np.array([nv, 1])
        eo = np.argsort(ek)
        fk = np.sort(np.stack([T, np.roll(T, -1, 1)], 2), 2).astype(np.int64) @ np.array([nv, 1])
        fe = eo[np.searchsorted(ek[eo], fk)]                                         # edges of every face
        first = np.full((len(ek), 2), -1)
        ff, fc = fe.ravel(), np.repeat(np.arange(nf), 3)
        o = np.argsort(ff, kind="stable")
        ff, fc = ff[o], fc[o]
        two = np.append(False, ff[1:] == ff[:-1])
        first[ff[~two], 0], first[ff[two], 1] = fc[~two], fc[two]
        seam |= np.bincount(fe.ravel(), minlength=len(ek)) > 2                                                   # three faces on one edge: locks that touch
        ok = first[(first >= 0).all(1) & ~seam]
        lab = np.arange(nf)
        while True:
            m = np.minimum(lab[ok[:, 0]], lab[ok[:, 1]])
            new = lab.copy()
            np.minimum.at(new, ok[:, 0], m)
            np.minimum.at(new, ok[:, 1], m)
            new = new[new]
            if (new == lab).all():
                break
            lab = new
        n = np.cross(co[T[:, 1]] - co[T[:, 0]], co[T[:, 2]] - co[T[:, 0]])
        ar, side, cut = norm(n), np.zeros(nf, int), 0
        for ce, ra in CutCharacter.bulbs:                                                # a bulb on a stalk (nose) gets charts of its own
            lab = lab + nf * (norm(co[T].mean(1) - A(*ce)) < ra)
            side = side + (lab >= nf) * 1
            lab = np.unique(lab, return_inverse=True)[1]
        n = n / (ar[:, None] + F(1e-12))
        todo = [np.where(lab == c)[0] for c in np.unique(lab)]
        while todo:
            f = todo.pop()
            w = ar[f] / (ar[f].sum() + F(1e-12))
            mean = (n[f] * w[:, None]).sum(0)
            if len(f) < 4 or np.linalg.norm(mean) > .62:                                 # nearly flat, or an open half
                continue
            q = n[f] - mean
            up = np.linalg.eigh((q * w[:, None]).T @ q)[1][:, 2] @ q.T > 0
            if up.all() or not up.any():
                continue
            cut += 1
            side[f[up]] = side.max() + 1
            todo += [f[up], f[~up]]
        w = (first >= 0).all(1)

        base_, cen = seam.copy(), co[T].mean(1)

        def comps():
            seam[:] = base_
            seam[w] |= side[first[w, 0]] != side[first[w, 1]]
            me.edges.foreach_set("use_seam", seam)
            e, lab = first[w & ~seam], np.arange(nf)
            while True:
                m = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
                new = lab.copy()
                np.minimum.at(new, e[:, 0], m)
                np.minimum.at(new, e[:, 1], m)
                new = new[new]
                if (new == lab).all():
                    return lab
                lab = new
        # a trial run: charts whose unwrapped faces lie on top of each other show each other's paint; cut them until they do not
        clean, folded = set(), 0
        for turn in range(6):
            lab = comps()
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
            bpy.ops.object.mode_set(mode="OBJECT")
            U = np.empty(len(me.loops) * 2, F)
            me.uv_layers["UVMap"].data.foreach_get("uv", U)
            U = U.reshape(-1, 3, 2)[:nf].astype(np.float64)
            todo = []
            for c in np.unique(lab):
                f = np.where(lab == c)[0]
                if len(f) < 6 or (c, len(f)) in clean:
                    continue
                q = U[f] - U[f].reshape(-1, 2).min(0)
                a2 = np.abs((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])).sum() / 2
                q = q * math.sqrt(ar[f].sum() / 2 / max(a2, 1e-12)) * 700.                                        # pixels, 700 a metre
                n_ = np.minimum(np.ceil(q.reshape(-1, 2).max(0)).astype(int) + 1, 1600)
                own_, hit = np.zeros((n_[1], n_[0]), bool), 0
                for a, b_, d in q:
                    lo, hi = np.floor(np.minimum(np.minimum(a, b_), d)).astype(int), np.ceil(np.maximum(np.maximum(a, b_), d)).astype(int)
                    D_ = (b_[0] - a[0]) * (d[1] - a[1]) - (b_[1] - a[1]) * (d[0] - a[0])
                    if abs(D_) < 1e-6:
                        continue
                    y, x = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]] + .5
                    s = ((x - a[0]) * (d[1] - a[1]) - (y - a[1]) * (d[0] - a[0])) / D_
                    t = ((b_[0] - a[0]) * (y - a[1]) - (b_[1] - a[1]) * (x - a[0])) / D_
                    v = own_[lo[1]:hi[1], lo[0]:hi[0]]
                    m = ((s > .02) & (t > .02) & (s + t < .98))[:v.shape[0], :v.shape[1]]
                    hit += int((v & m).sum())
                    v |= m

                if hit > max(6, .006 * own_.sum()):
                    todo.append(f)
                else:
                    clean.add((c, len(f)))
            if not todo or turn == 5:
                break
            folded += len(todo)
            for f in todo:
                q = cen[f] - np.average(cen[f], 0, ar[f])
                h = f[q @ np.linalg.eigh((q * ar[f][:, None]).T @ q)[1][:, 2] > 0]
                side[h] = side.max() + 1
        print("[G50] %d closed charts halved, %d folded ones cut, %d left" % (cut, folded, len(todo)))


# ================================================================================================ 2 STONER
def stoner():
    ch = CutCharacter("Trader_Stoner")
    J = ch.J
    SK = hexc("#D9A27C")
    HAIR, HAIR_LT = hexc("#5E3F24"), hexc("#B98A52")
    DYE = ("#C21F5C", "#DB6A1C", "#DFAE1C", "#3A9A48", "#17839C", "#5F35A0")
    b = body(ch, belly=((0, .045, .83), (.158, .120, .20)), chest=((0, .092, 1.0), (.178, .118, .170)), hips=((0, .085, .665), (.178, .132, .125)),
             sh=(.066, .060), slope=(.064, .052), neck=.064, leg=(.096, .078, .074))
    SR = (.070, .070, .066, .066, .076, .090, .104)                                 # bell sleeves
    G = garment(b, hole=(.205, .22, 1.10, .985), front_r=[(.6, .20), (1.1, .19)], side=(90, 90), back=False)

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .04)
    PULL_F = [([(.030, 1.110), (.075, 1.060), (.150, 1.030)], .012, .0045), ([(-.030, 1.105), (-.085, 1.050), (-.155, 1.010)], .012, .0045), ([(.205, .990), (.150, .960), (.070, .930)], .013, .0065),
              ([(-.205, .990), (-.160, .950), (-.090, .905)], .013, .0065), ([(.060, .880), (-.010, .850), (-.090, .850)], .013, .0050), ([(-.050, .930), (.010, .905), (.080, .915)], .012, .0045),
              ([(.110, .760), (.045, .735), (-.030, .745)], .012, .0055), ([(-.120, .780), (-.060, .760), (-.010, .780)], .012, .0050)]
    PULL_B = [([(.200, .985), (.120, .960), (.030, .980)], .013, .0065), ([(-.200, .985), (-.130, .950), (-.040, .940)], .013, .0065)]

    def solid0(P):
        z = P[:, 2]
        d = smin(skin_(P) - F(.020), b.arms(P, SR), .05)
        ang = np.arctan2(P[:, 0], -(P[:, 1] - .07))
        return d - .016 * step(.88, .64, z) * (.5 + .5 * np.sin(ang * 8 + 4 * vnoise(P, 5, 2))) ** 1.5 - F(.012) * step(.95, .70, z)

    def solid(P):
        return solid0(P) - pulls(P, PULL_F) - pulls(P, PULL_B, True) - sleeve_folds(b, P, .85, 6, .530)
    neck_d = lambda P: np.maximum(np.hypot(P[:, 0], (P[:, 2] - 1.225) * .62) - .092, P[:, 1] - .03)

    def shirt(P):
        z = P[:, 2]
        d = smax(solid(P) - .0022 * step(.016, .013, neck_d(P)), -neck_d(P), .006)                                # wide neck, ribbed edge
        d = smax(d, -cone(P, (0, .09, 1.16), (0, .04, 1.42), .074, .12), .006)
        ha = np.arctan2(P[:, 0], -P[:, 1])
        d = smax(smax(d, .606 + .010 * np.sin(ha * 7) + .010 * (vnoise(np.stack([ha * 14, ha * 0, ha * 0], 1), 1., 5) - .5) - z, .004), np.abs(P[:, 0]) - .535 - .003 * np.sin(arm_a(b, P) * 9), .004)
        # hollow bell at the wrist
        d = smax(d, -np.maximum(b.arms(P, tuple(r - .010 for r in SR)), .455 - np.abs(P[:, 0])), .003)
        d = np.maximum(d, -skin_(P) - F(.001))
        return np.maximum(d, np.where(z < .70, -(smin(b.torso(P), b.legs(P), .05) - F(.012)), -9))

    # ---- suede waistcoat with fringes
    edge = lambda z: np.interp(z, [.70, .85, 1.0, 1.12, 1.20], [.120, .105, .100, .112, .100]).astype(F)
    NF = 58
    STRIP = np.random.default_rng(3).random(NF * 2 + 4).astype(F)
    va = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - .07))

    def strip(P, n=NF):
        """(0 in the middle of a fringe strip .. 1 in the gap, length 0..1 of that strip)."""
        x = va(P) / TAU * n + n / 2
        return np.abs(x % 1 - .5) * 2, STRIP[np.clip(np.floor(x).astype(int), 0, len(STRIP) - 1)]

    def vest_edge(P):
        """Signed distance to the waistcoat's bound edges (without the hem)."""
        q, z = mx(P), P[:, 2]
        r = np.where(P[:, 1] < .06, edge(z) - q[:, 0], -.05)
        arm = np.hypot(P[:, 1] - .112, z - 1.055) - .098
        return np.maximum(np.maximum(r, np.where(q[:, 0] > .17, -arm * 1.0, -.05)), np.maximum(z - 1.185, q[:, 0] - .235))

    def whip_at(P):
        """The edges that are laced: front opening and armholes. (signed distance, length along)."""
        x, z = np.abs(P[:, 0]), P[:, 2]
        fr = np.where(P[:, 1] < .06, edge(z) - x, -9)
        ar = np.where(x > .197, .098 - np.hypot(P[:, 1] - .112, z - 1.055), -9)
        return np.maximum(fr, ar), np.where(fr > ar, z, np.arctan2(P[:, 1] - .112, z - 1.055) * .1)

    def vest_region(P):
        g, ln = strip(P)
        return np.maximum(vest_edge(P), .716 + .030 * ln + .010 * step(.55, 1., g) - P[:, 2])
    vest = sheet(solid, vest_region, .0095, .0060, .004)
    YZ = 1.012                                                                                                  # second fringe across chest and back

    def yoke(P):
        g, ln = strip(P)
        r = np.maximum(np.maximum(vest_edge(P) + .004, YZ - .058 + .020 * ln + .008 * step(.55, 1., g) - P[:, 2]), P[:, 2] - YZ)
        return smax(np.abs(solid(P) - .0185 - .10 * np.clip(YZ - P[:, 2], 0, .06)) - .0034, r, .0025)

    def dye(P):
        x, z = P[:, 0], P[:, 2]
        arm = np.abs(x) > .225
        w = .05 * (fbm(P, 14, 3, 4) - .5) + .012 * (fbm(P, 90, 2, 6) - .5)
        r, a = np.hypot(x - .02, z - .96), np.arctan2(z - .96, x - .02)
        h = np.where(arm, np.abs(x) * 4.4, np.where(P[:, 1] < .09, r * 3.6 + a / TAU, r * 3.6 - a / TAU)) + w * 4
        return h, .5 + .5 * np.cos(h * TAU * 6), a, arm

    def shirt_paint(c):
        P = c.P
        h, s, a, arm = dye(P)
        col = palette(DYE, h)
        col = col * (1.16 - .42 * step(.45, .0, s) * (.6 + .8 * fbm(P, 60, 2, 8)))[:, None]                          # dye pools at the edge of each band
        ray_ = np.where(arm, arm_a(b, P) * 7, a * 11)                                                              # where the string was tied: pale rays
        v = step(.80, .97, ridged(np.stack([ray_, h * 3, h * 0], 1), 1., 6)) * step(.40, .75, fbm(P, 24, 2, 9))
        col = mix(col, hexc("#F0DFC0"), v * .75)
        sd, sal = G.seams(P)
        col = mix(col, col * .45, bell(sd, 0, .0015) * .8)
        nd = neck_d(P)
        nb = step(.0150, .0135, nd) * (P[:, 1] < .05)
        col = mix(col, hexc("#5B2F8E") * (.8 + .35 * step(.3, .7, .5 + .5 * np.sin(np.arctan2(P[:, 0], P[:, 2] - 1.24) * 150)))[:, None], nb)
        hem = P[:, 2] - .625 - .010 * np.sin(np.arctan2(P[:, 0], -P[:, 1]) * 7)
        cu = .520 - np.abs(P[:, 0])
        col = mix(col, hexc("#F4E6C8"), np.maximum(stitches(hem, va(P) * .16, .0072, .0009) * ~arm, stitches(cu, arm_a(b, P) * .1, .0072, .0009) * arm) * .8)
        col = mix(col, col * 1.2 + F(.04), np.clip(c.edge, 0, 1) * .35)
        return dict(col=grime(col, c, np.full(len(P), .06, F), hexc("#7A5A44")), rough=.88)

    def shirt_detail(P):
        sd, sal = G.seams(P)
        nd = neck_d(P)
        nb = step(.0150, .0135, nd) * (P[:, 1] < .05)
        hem = P[:, 2] - .625 - .010 * np.sin(np.arctan2(P[:, 0], -P[:, 1]) * 7)
        h = .00022 * np.sin(np.where(np.abs(P[:, 0]) > .23, arm_a(b, P) * .08, va(P) * .17) * F(TAU / .0034)) + .0011 * (fbm(P, 26, 3, 5) - .5) + seam_h(sd, sal)
        return h + nb * .0008 * np.sin(np.arctan2(P[:, 0], P[:, 2] - 1.24) * 150) - .0009 * bell(hem, 0, .002) - .0009 * bell(.520 - np.abs(P[:, 0]), 0, .002)

    FLOW = ((.158, .915, "#F0E6D2", .024, 5), (-.160, .830, "#E8B52E", .026, 6), (-.150, 1.082, "#DB3E74", .020, 5), (.170, .775, "#3E9AAE", .018, 5))

    def flowers(P):
        """Embroidered flowers: (distance to the petals, distance to the heart, angle, radius, index)."""
        best, r_, a_, k = np.full(len(P), 9, F), np.full(len(P), 9, F), np.zeros(len(P), F), np.zeros(len(P), int)
        for i, (cx, cz, _, R, n) in enumerate(FLOW):
            a, rr = np.arctan2(P[:, 2] - cz, P[:, 0] - cx), np.hypot(P[:, 0] - cx, P[:, 2] - cz)
            d = np.where(P[:, 1] < .05, rr - R * (.52 + .48 * np.abs(np.cos(a * n / 2)) ** .6), 9)
            m = d < best
            best[m], r_[m], a_[m], k[m] = d[m], rr[m], a[m], i
        return best, r_, a_, k

    def vest_paint(c, low=.785):
        P = c.P
        v = fbm(P, 16, 3, 3)
        nap = vnoise(P, (260, 260, 90), 5)
        col = hexc("#7E4E2A") * (.80 + .34 * v + .16 * nap)[:, None]
        col = mix(col, hexc("#B98550"), np.clip(c.edge, 0, 1) * .35 + step(.62, .82, v) * .30)
        g, ln = strip(P)
        fz = step(low, low - .003, P[:, 2])
        col = mix(col, hexc("#2E180C"), step(.66, .84, g) * fz * .9)
        col = mix(col, hexc("#C49460"), step(.35, .0, g) * fz * .25)
        r = vest_edge(P)
        r, wa = whip_at(P)
        whip = step(.0070, .0058, np.abs(r + .0058)) * step(.22, .12, np.abs(((wa + .5 * r) / .0125) % 1 - .5))
        col = mix(col, hexc("#E9CC92"), whip * .95)
        rs = stitches(P[:, 2] - low - .004, va(P) * .17, .0085, .0011)
        col = mix(col, hexc("#E9CC92"), rs * .85)
        d, rr, a, k = flowers(P)
        tint = np.stack([hexc(f_[2]) for f_ in FLOW])[k]
        col = mix(col, hexc("#3A2114"), bell(d, .0010, .0020) * .8)
        col = mix(col, tint * (.80 + .30 * step(.3, .7, .5 + .5 * np.sin(rr * 2600 + a * 3)))[:, None], step(.0010, -.0010, d))
        col = mix(col, hexc("#D97F1C") * (.8 + .5 * vnoise(P, 420, 3))[:, None], step(.0082, .0070, rr))
        cb = np.where(P[:, 1] > .1, np.abs(P[:, 0]), 9)
        col = mix(col, hexc("#3A2114"), bell(cb, 0, .0016) * .8)
        return dict(col=grime(col, c, step(.80, .72, P[:, 2]) * .25 + .05, hexc("#4A2E1C")), rough=.93)

    def vest_detail(P, low=.785):
        g, ln = strip(P)
        fz = step(low, low - .003, P[:, 2])
        r = vest_edge(P)
        r, wa = whip_at(P)
        whip = step(.0072, .0050, np.abs(r + .0058)) * step(.24, .10, np.abs(((wa + .5 * r) / .0125) % 1 - .5))
        d, rr, a, k = flowers(P)
        h = .0009 * fbm(P, 130, 3, 5) + .0008 * fbm(P, 30, 2, 2) - .0034 * step(.60, .90, g) * fz + .0011 * whip - .0010 * bell(r, -.0125, .0022)
        h = h + .0016 * step(.0012, -.0012, d) * (1 + .12 * np.sin(rr * 2600 + a * 3)) + .0012 * step(.0084, .0066, rr)
        return h - .0014 * bell(np.where(P[:, 1] > .1, np.abs(P[:, 0]), 9), 0, .0015)

    # patch pocket with a mouth organ, pin badges
    PKT = [(.128, .872), (.212, .880), (.210, .826), (.198, .812), (.142, .806), (.130, .818)]
    pk_d = poly_xz(PKT, .03, False)
    pocket = sheet(solid, pk_d, .0185, .0045, .003)
    hp = front(solid, .172, .882)
    HB = basis(hp[1]) @ rotm(0, 14, 0)
    hq = lambda P: (P - hp[0] - hp[1] * F(.0165)) @ HB

    def organ(P):
        q = hq(P)
        d = box(q, (0, 0, 0), (.020, .0085, .036), .003)
        ho = np.maximum(np.maximum(np.abs(((q[:, 2] / .0085) % 1 - .5) * .0085) - .0028, np.abs(q[:, 0] - .014) * 0 + np.abs(q[:, 1]) - .0030), .016 - q[:, 0])
        return smax(d, -ho, .0008)

    def organ_paint(c):
        q = hq(c.P)
        comb = step(.0046, .0036, np.abs(q[:, 1]))
        m = metal(c, *STEEL.values())
        eng = step(.0010, .0005, np.abs(np.abs(q[:, 0]) - .014)) + step(.0010, .0005, np.abs(np.hypot(q[:, 0], q[:, 2] - .010) - .0075))
        return dict(col=mix(mix(m["col"], hexc("#5A5854"), np.clip(eng, 0, 1) * .8), hexc("#9A2F2A"), comb), rough=.42 + .2 * comb, metal=.45 * (1 - comb))

    def peace(x, z, r, a):
        d = np.minimum(np.abs(x) + 9 * (r > .8), np.where(z < 0, np.abs(np.abs(x) - np.abs(z)) * .71, 9))
        ink = np.clip(step(.13, .08, d) * (r < .74) + step(.13, .08, np.abs(r - .72)), 0, 1)
        return mix(hexc("#F0C22E"), hexc("#241A14"), ink)

    def shroom(x, z, r, a):
        cap = np.maximum(np.hypot(x / .62, (z - .02) / .55) - 1, .02 - z)
        stem_ = np.maximum(np.abs(x) - .17 - .05 * np.abs(z), np.abs(z + .24) - .34)
        col = mix(np.broadcast_to(hexc("#3E9AAE"), (len(x), 3)), hexc("#F2E6CC"), step(.03, -.03, stem_))
        col = mix(col, hexc("#C6302C"), step(.03, -.03, cap))
        return mix(col, hexc("#F7EFDC"), np.clip(step(.16, .12, np.hypot(x + .22, z - .22)) + step(.13, .09, np.hypot(x - .20, z - .16)) + step(.12, .08, np.hypot(x, z - .42)), 0, 1))

    def smile_(x, z, r, a):
        ink = step(.12, .08, np.abs(np.hypot(x, z) - .52)) * (z < -.12) + step(.13, .10, np.hypot((np.abs(x) - .24) * 1.3, (z - .22) * .8))
        return mix(np.broadcast_to(hexc("#EE7A2A"), (len(x), 3)), hexc("#2A160C"), np.clip(ink, 0, 1))
    pins = [(front(solid, x, z), r, dr) for x, z, r, dr in ((.150, 1.082, .0185, peace), (-.142, .905, .0165, shroom), (.176, 1.046, .0135, smile_))]
    pins = [(p + n * F(.0195), n, r, dr) for (p, n), r, dr in pins]

    # ---- head
    def head_extra(P, q, d):
        e = np.hypot((q[:, 0] - .068) / 1.30, P[:, 2] - 1.498)
        d = d + .0022 * bell(e, .0400, .0030) * step(1.505, 1.520, P[:, 2]) * step(0, -.08, P[:, 1])
        for x0, x1, z0 in ((.036, .094, 1.462), (.046, .102, 1.450)):                                        # sleepy bags
            m_ = (q[:, 0] - x0) / (x1 - x0)
            d = d + .0014 * bell(P[:, 2], z0 - .012 * np.sin(np.clip(m_, 0, 1) * math.pi), .0020) * step(-.05, .25, m_) * step(1.05, .75, m_) * step(0, -.08, P[:, 1])
        return d

    def head_paint(c, r):
        P = c.P
        q, fr = mx(P), step(0, -.06, P[:, 1])
        n = vnoise(P, 270, 12)
        fz = bell(np.hypot(P[:, 0] * .55, P[:, 2] - 1.450), 0, .045) * fr
        col = mix(r["col"], hexc("#A5623C"), step(.72, .82, n) * fz * .50)                                     # freckles
        return dict(col=col, rough=r["rough"])
    f = face(skull=((0, .018, 1.565), (.172, .186, .186)), jaw=((0, -.012, 1.405), (.136, .146, .140)), chin=((0, -.132, 1.318), (.046, .042, .044)),
             cheek=((.088, -.122, 1.440), (.048, .046, .038)), lid=(.0115, .10), low=.0195, bag=1.1, ear=1.05, ridge=.024, folds=.7,
             nose=big_nose(0, .8, ((0, -.246, 1.446), (.030, .042, .031)), .028, r=(.015, .017, .024)),
             mouth=NS(z=1.362, w=.060, c=1.0, skew=.06, open=.015, up=.0060, lo=.0085), extra=head_extra)

    def goatee(P):
        q = mx(P)
        d = chain(P, [(0, -.158, 1.322), (.004, -.176, 1.276), (-.004, -.176, 1.225), (.006, -.170, 1.185)], [.024, .026, .019, .005], .02)
        d = smin(d, ell(q, (.020, -.160, 1.312), (.024, .018, .016)), .012)
        d = d - .0065 * (locks(P[:, 0] * 1.2, P[:, 2], .013, 3) - .6) - .0025 * (locks(P[:, 0] * 1.2 + .1 * P[:, 2], P[:, 2], .006, 8) - .6)
        d = d + .0055 * bell(P[:, 2], 1.222, .009)                                                                # tied off by the bead
        c = on_front(f.core, [(.010, 1.395), (.034, 1.392), (.058, 1.378), (.070, 1.346)], .0045)
        m = chain(q, c, [.0062, .0082, .0068, .0022], .004) - .0022 * locks(q[:, 0] + q[:, 2] * .8, q[:, 0], .0065, 6)
        return np.minimum(d, m)

    # ---- knitted hat, low at the back
    HR = rotm(9, 5, 0)
    HO = A(0, .025, 1.628)
    hl = lambda P: (P - HO) @ HR
    KN = .0168

    def hat_uv(q):
        a = np.arctan2(q[:, 0], -q[:, 1])
        return a * .19, a

    def hat(P):
        q = hl(P)
        u, a = hat_uv(q)
        d = ell(q, (0, .020, .030), (.204, .222, .135))
        d = smin(d, ell(q, (.03, .125, .018), (.160, .150, .110)), .07)
        d = smax(d, -.030 - q[:, 2], .010)
        d = d - .007 * bell(np.abs(q[:, 1] * .3 + q[:, 2] - .11 + .02 * np.sin(q[:, 0] * 20)), 0, .02) + .006 * bell(q[:, 2] - .25 * q[:, 0], .065, .012) * bell(a, 1.0, .5)
        rolls = .0032 * np.abs(np.sin(q[:, 2] / .036 * math.pi)) ** .5 * step(-.002, .01, q[:, 2])                      # every colour ring bulges a little
        return smin(d - rolls, torus(q, (0, .004, -.022), .186, .0215, None, (.96, 1.04)) - .0022 * np.abs(np.sin(u / .013 * math.pi)), .006)

    def hat_h(P):
        q = hl(P)
        u, a = hat_uv(q)
        rib = q[:, 2] < -.002
        fuzz = .0005 * vnoise(P, 480, 3)
        tw = .0005 * np.sin((u + q[:, 2]) * F(TAU / .0046))
        return np.where(rib, .0030 * np.abs(np.sin(u / .013 * math.pi)) + tw, .0044 * yarn(P, u, q[:, 2] + .0016 * np.sin(a * 9), KN)) + fuzz

    def hat_paint(c):
        q = hl(c.P)
        u, a = hat_uv(q)
        row = np.floor(q[:, 2] / KN + .55 * np.abs((u / KN) % 1 - .5) * 2)                                              # whole stitches change colour
        s = (row + .5) * KN / .0336
        cols = [hexc(x) for x in ("#22774A", "#DDAA22", "#C43A22", "#1F5F80", "#DDAA22", "#6B3FA8", "#D6701E", "#22774A")]
        i = np.clip(np.floor(s), -1, 6).astype(int)
        col = np.where((q[:, 2] < -.002)[:, None], hexc("#8A3420"), np.stack(cols)[i])
        two = ((np.floor(u / KN) + row) % 4 == 0) & (i % 2 == 1) & (q[:, 2] > -.002)                       # jacquard dots in every other ring
        col = np.where(two[:, None], mix(col, hexc("#F1E2C0"), .75), col)
        col = mix(col * .34, col * 1.10, step(.0002, .0030, c.h)) * (.88 + .24 * vnoise(c.P, 500, 4))[:, None]
        return dict(col=grime(col, c, np.full(len(c.P), .05, F)), rough=.95)

    hpn = HO + HR @ A(.118, -.160, -.020)                                                                      # safety pin with charms in the brim
    HPB = HR @ basis((.60, -.80, .05))
    hpq = lambda P: (P - hpn) @ HPB

    def safety(P):
        q = hpq(P) - A(0, .012, 0)
        d = np.minimum(chain(q, [(-.026, 0, .006), (.022, 0, .006)], [.0018, .0018]), chain(q, [(-.026, 0, -.006), (.022, 0, -.006)], [.0018, .0018]))
        d = np.minimum(d, torus(q, (-.026, 0, 0), .0060, .0018, rotm(90, 0, 0)) + 9 * (q[:, 0] > -.024))
        return np.minimum(d, ell(q, (.024, 0, 0), (.007, .0035, .0095)))
    charm = lambda P: (lambda q: np.minimum(cone(q, (-.006, .001, -.006), (-.006, .001, -.022), .0012, .0012), smax(np.hypot(np.abs(q[:, 0] + .006) - .0042, q[:, 2] + .026) - .0062 + 0 * q[:, 1], np.abs(q[:, 1] - .001) - .003, .001)))(hpq(P) - A(0, .012, 0))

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
    KIND = [("wrap", "coil", "bead", "bead", "wrap", "bead", None)[(i * 5 + 2) % 7] for i in range(19)]
    TONE = ["#D9A02A", "#1C8FA3", "#C8402A", "#6B3FA8", "#3A9A48", "#D0567E"]

    def nearest(P, want_uv=False):
        d, al, ang, k = np.full(len(P), 9, F), np.zeros(len(P), F), np.zeros(len(P), F), np.zeros(len(P), int)
        for i, (C, R, _, _) in enumerate(DR):
            lo, hi = C.min(0) - .05, C.max(0) + .05
            m = np.where(((P > lo) & (P < hi)).all(1))[0]
            if not len(m):
                continue
            if not want_uv:
                d[m] = np.minimum(d[m], chain(P[m], C, R))
                continue
            e, l_, u, v = tube3(P[m], C)
            e = e - R.mean()
            w = m[e < d[m]]
            s_ = e < d[m]
            d[w], al[w], ang[w], k[w] = e[s_], l_[s_], np.arctan2(v, u)[s_], i
        return (d, al, ang, k) if want_uv else d

    def dreads(P):
        return nearest(P) - .0045 * (vnoise(P, (60, 60, 46), 3) - .4) - .0022 * (vnoise(P, (150, 150, 120), 5) - .5)

    def dread_h(P):
        d, al, ang, k = nearest(P, True)
        tw = np.abs(np.sin(ang * 1. + al * F(TAU / .034) + k + 1.6 * vnoise(P, 45, 4)))                                 # matted hair, twisted
        fib = vnoise(np.stack([ang * 3.2 + al * 60, al * 38, k * 7.], 1), 1., 5)
        return .0026 * tw ** .7 + .0018 * fib + .0010 * vnoise(P, 260, 8)

    def dread_paint(c):
        d, al, ang, k = nearest(c.P, True)
        s = np.clip((c.h - .0008) / .0036, 0, 1)
        tone = STRIP[k]
        col = mix(HAIR * .42, HAIR * 1.45, s) * (.82 + .40 * tone)[:, None]
        fl = step(.62, .80, vnoise(np.stack([ang * 4.5 + al * 90, al * 26, k * 5.], 1), 1., 2))
        col = mix(col, HAIR_LT, fl * (.35 + .35 * s))
        col = mix(col, hexc("#C9995A"), step(1.26, 1.12, c.P[:, 2]) * .45 + (k % 5 == 2) * .30)
        return dict(col=mix(col, HAIR_LT, c.edge * .25), rough=.88)

    CF = []
    for i, ((C, R, _, t), kd) in enumerate(zip(DR, KIND)):
        if kd:
            L_ = dict(wrap=3.0, coil=1.1, bead=.55)[kd]
            j = min(int(t * (len(C) - 2)), len(C) - 5)
            p0, d_ = C[j], C[j + 1] - C[j]
            seg = np.concatenate([[p0], C[j + 1:j + 1 + max(1, int(L_))]]) if kd == "wrap" else np.stack([p0, p0 + d_ * F(L_)])
            CF.append((np.asarray(seg, F), float(R[j]) + dict(wrap=.0022, coil=.0030, bead=.0052)[kd], kd, hexc(TONE[i % 6]), hexc(TONE[(i + 2) % 6])))
    CF.append((A((.002, -.177, 1.231), (.000, -.177, 1.213)).reshape(2, 3) if False else np.array([(.002, -.176, 1.230), (.001, -.176, 1.214)], F), .0165, "bead", hexc("#1C8FA3"), hexc("#D9A02A")))

    def cuffs_(P):
        d = np.full(len(P), 9, F)
        for C, r, kd, _, _ in CF:
            m = np.where((np.abs(P - C.mean(0)) < .07).all(1))[0]
            if len(m):
                e, al, u, v = tube3(P[m], C)
                L_ = float(np.sqrt((np.diff(C, axis=0) ** 2).sum(1)).sum())
                if kd == "bead":
                    e = e - r + .0030 * step(.3, .5, np.abs(al / L_ - .5))
                else:
                    e = e - r - (.0010 if kd == "wrap" else .0016) * np.abs(np.sin(al * F(math.pi / (.0042 if kd == "wrap" else .0052))))
                d[m] = np.minimum(d[m], e)
        return d

    def cuff_paint(c):
        P = c.P
        best, col, me = np.full(len(P), 9, F), np.zeros((len(P), 3), F), np.zeros(len(P), F)
        mt = metal(c, hexc("#C98A3A"), hexc("#5E3A14"), hexc("#F2CE8C"))["col"]
        for C, r, kd, c1, c2 in CF:
            e, al, u, v = tube3(P, C)
            m = e < best
            best[m] = e[m]
            an = np.arctan2(v, u)
            if kd == "wrap":
                o = np.where((((al / .0042) % 6) < 3)[:, None], c1, c2) * (.65 + .45 * np.abs(np.sin(al * F(math.pi / .0042))))[:, None]
            elif kd == "coil":
                o = mt
            else:
                L_ = float(np.sqrt(((C[1] - C[0]) ** 2).sum()))
                o = mix(np.broadcast_to(c1, (len(P), 3)), c2, step(.10, .06, np.abs(np.abs((an / TAU * 5) % 1 - .5) * .7 + np.abs(al / L_ - .5) - .22)))
                o = mix(o, c1 * .5, step(.35, .5, np.abs(al / L_ - .5)))
            col[m], me[m] = o[m], .85 * (kd == "coil")
        return dict(col=col * (.9 + .2 * vnoise(P, 200, 3))[:, None], rough=.42 - .1 * me, metal=me)

    # ---- round purple glasses, slipped down the nose; one hinge is held by tape
    GC, GR = (.059, -.238, 1.452), rotm(-10, 0, 7)
    gl = lambda P: (mx(P) - A(*GC)) @ GR

    def frame_(P):
        q, g_ = mx(P), gl(P)
        d = torus(g_[:, [0, 2, 1]], (0, 0, 0), .0425, .0040)
        d = np.minimum(d, chain(q, [(.0, -.254, 1.476), (.010, -.252, 1.474), (.018, -.244, 1.464)], [.0036, .0036, .0036]))
        d = np.minimum(d, ell(q, (.103, -.224, 1.461), (.0060, .0060, .0062)))
        return np.minimum(d, chain(q, [(.099, -.226, 1.460), (.150, -.190, 1.488), (.190, -.060, 1.508), (.200, .015, 1.520)], [.0036] * 4))
    tape = lambda P: cone(P, (-.106, -.221, 1.463), (-.126, -.207, 1.4745), .0070, .0066) - .0007 * np.sin(P[:, 0] * 900 + P[:, 2] * 300)

    def lens(P):
        g_ = gl(P)
        r = np.hypot(g_[:, 0], g_[:, 2])
        return np.maximum(np.abs(g_[:, 1] + .010 * (1 - (r / .045) ** 2)) - .0018, r - .0415)

    def lens_paint(c):
        g_ = gl(c.P)
        col = mix(hexc("#5A2A9A"), hexc("#D85AA8"), step(.03, -.04, g_[:, 2]))
        s = g_[:, 0] * .7 + g_[:, 2] * .7
        col = mix(col, hexc("#F6E8FF"), (bell(s, .016, .0055) + .6 * bell(s, .029, .0025)) * .8)
        col = mix(col, hexc("#F0D8F4"), step(.80, .90, vnoise(c.P @ rotm(0, 40, 0), (700, 60, 40), 3)) * step(.5, .7, vnoise(c.P, 60, 4)) * .35)      # scratches
        col = mix(col, hexc("#2C1450"), step(.0365, .0405, np.hypot(g_[:, 0], g_[:, 2])) * .6)
        return dict(col=col, rough=.06)

    # ---- beads, pendant, two feathers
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
        return smax(d, np.abs(q[:, 1]) - .0045 - .0006 * np.sin(np.arctan2(U[:, 0], U[:, 1]) * 26), .0015)
    BR1 = [.0100 if i % 4 == 0 else .0078 for i in range(len(B1))]

    def beads1(P):
        d = np.minimum.reduce([sphere(P, p, r) for p, r in zip(B1, BR1)])
        return np.minimum(d, chain(P, B1, [.0022] * len(B1)))

    def bead1_paint(c):
        D = np.stack([norm(c.P - p) for p in B1], 1)
        k = D.argmin(1)
        q = c.P - B1[k]
        t = np.gradient(B1, axis=0)
        t = t / norm(t)[:, None]
        w = np.einsum("ij,ij->i", q, t[k].astype(F)) / np.array(BR1, F)[k]
        cols = np.stack([hexc(x) for x in ("#1C8FA3", "#8A4B22", "#D9A02A", "#7A2E1C")])[k % 4]
        col = mix(cols, hexc("#F3E6C6"), step(.24, .16, np.abs(np.abs(w) - .38)) * (k % 4 == 0) * .9)
        col = mix(col, hexc("#3A1E10"), step(.2, .12, np.abs(w)) * (k % 4 == 1) * .7)
        return dict(col=col * (.86 + .28 * vnoise(c.P, 240, 2))[:, None], rough=.30)
    shell = lambda c: dict(col=mix(hexc("#EFE3CB"), hexc("#A98558"), step(.35, .75, vnoise(c.P, 260, 2)) * .7), rough=.4)
    qa, qb = PC + PN * .012 + A(.012, 0, -.026), PC + PN * .012 + A(-.012, 0, -.026)
    Q1 = quill(qa, qa + A(.022, -.004, -.074), PN, .0135, ("#F4EAD4", "#8A5A34", "#1C8FA3"))
    Q2 = quill(qb, qb + A(-.026, -.004, -.062), PN, .0120, ("#F0C860", "#A8482A", "#5F35A0"))

    # ---- leather pouch on the right hip
    pu = front(solid, -.108, .690)
    UB = basis(pu[1])
    uq = lambda P: (P - pu[0] - pu[1] * F(.018)) @ UB

    def pouch(P):
        q = uq(P)
        a = np.arctan2(q[:, 0], -q[:, 1])
        w = 1 - .42 * bell(q[:, 2], .032, .009)                                                              # drawn together by the string
        d = ell(q * A(1, 1, 1), (0, 0, -.006), (.036, .021, .040))
        d = smin(d, cone(q, (0, 0, .026), (0, 0, .044), .014, .021) + .006 * step(.034, .046, q[:, 2]) * np.sin(a * 6) ** 2, .010)
        return smax(d - .0016 * np.sin(a * 11) * step(-.004, .026, q[:, 2]) + 0 * w, q[:, 2] - .044, .002)

    def pouch_paint(c):
        q = uq(c.P)
        col = hide(c, hexc("#7A3420"), hexc("#B9684A"), 5, .7)
        s = np.hypot(q[:, 0], q[:, 2] + .010)
        a = np.arctan2(q[:, 0], q[:, 2] + .010)
        sun = np.clip(step(.0014, .0007, np.abs(s - .0085)) + step(.0014, .0007, np.abs(s - .0190)) + step(.10, .06, np.abs(((a / TAU * 10) % 1) - .5)) * (s > .0105) * (s < .0170), 0, 1)
        return dict(col=mix(col, hexc("#E2B25E"), sun * (q[:, 1] > -.004) * .85), rough=.65)
    string = [curve([pu[0] + UB @ A(x, y, z) for x, y, z in pts], 3) for pts in
              ([(-.016, .040, .030), (0, .043, .030), (.016, .040, .030)], [(0, .043, .030), (.012, .046, .006), (.010, .044, -.018)], [(0, .043, .030), (-.010, .046, .010), (-.013, .044, -.008)])]
    strings = lambda P: np.minimum(np.minimum.reduce([cord(P, C, .0028, .007) for C in string]), beads(P, [string[1][-1], string[2][-1]], .0062))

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
        i = np.floor(a / TAU * 13)
        k = np.abs(((a / TAU * 13) % 1) - .5) * 2                                   # 0 in the middle of a petal
        ro = .056 * np.sqrt(np.clip(1 - .55 * k ** 2, 0, 1)) + .004 * np.sin(i * 2.1) - .0015 * np.cos(k * 9)
        d = np.maximum(r - ro, (k - .88) * r * .25)
        return smax(d, np.abs(q[:, 1] - (.010 + .006 * np.sin(i * 1.7)) * (r / .05) ** 2 + .003 * k - .0008 * np.cos(k * 10)) - .0030, .0015)
    heart = lambda P: ell(fq(P), (0, .003, 0), (.0195, .011, .0195)) - .0024 * vnoise(P, 360, 3)

    def petal_paint(c):
        q = fq(c.P)
        r = np.hypot(q[:, 0], q[:, 2])
        k = ((np.arctan2(q[:, 2], q[:, 0]) / TAU * 13) % 1 - .5) * 2
        col = mix(hexc("#FBF6E6"), hexc("#CFC49A"), step(.03, .008, r) * .8 + step(.7, 1., np.abs(k)) * .35)
        return dict(col=mix(col, hexc("#D9CFC0"), step(.35, .0, np.abs(np.sin(k * 9))) * .35), rough=.7)

    # ---- trousers: purple corduroy, much mended
    PT = [((.012, .415), [(-.042, -.045), (.044, -.040), (.040, .046), (-.046, .040)], "#D77A2A", "#F6E3B8", "flower"), ((-.135, .505), [(-.034, -.030), (.030, -.038), (.038, .030), (-.028, .036)], "#2F7F6A", "#E8D9A8", "check")]
    PT += [((-.110, .262), [(-.030, -.034), (.034, -.028), (.028, .034), (-.032, .028)], "#B83A58", "#F0D9C0", "dots"), ((.128, .235), [(-.028, -.026), (.030, -.030), (.026, .030), (-.030, .026)], "#3A6EA0", "#E9D9A0", "stripe")]

    def pants_u(P):
        a, r = leg_a(P)
        s = np.sign(P[:, 0])
        return np.stack([np.where(np.abs(a) < 1.6, (P[:, 0] - s * .150) + s * np.where(s > 0, .012 + .10, -.0 + .10) * 0 + s * .12, 9), P[:, 2]], 1).astype(F), a

    def pants_wale(P, a):
        return np.abs(np.sin(a * F(.100 / .0058 * math.pi)))

    def cord_cloth(c, u, al):
        a, _ = leg_a(c.P)
        w = pants_wale(c.P, a)
        v = fbm(c.P, (14, 14, 7), 3, 4)
        col = hexc("#56419A") * (.62 + .50 * w ** .7)[:, None] * (.86 + .28 * v)[:, None]
        return mix(col, hexc("#9A86CC"), np.clip(c.edge, 0, 1) * .3 + step(.60, .80, v) * w * .30)
    base_p = slacks_paint(b, cord_cloth, hexc("#22163E"), .120, hexc("#D9B45A"), hexc("#7A5E48"), .45)

    def daisies(P, a):
        u, v = a * .100 / .040, (P[:, 2] - .178) / .040
        i = np.floor(u)
        x, z = u % 1 - .5, v + .12 * np.sin(i * 2.3)
        r, t = np.hypot(x, z), np.arctan2(z, x)
        return (r - .20 - .14 * np.abs(np.cos(t * 3))) * .040, r * .040, z

    def pants_paint(c):
        o = base_p(c)
        U, a = pants_u(c.P)
        dd, rr, _ = daisies(c.P, a)                                                                         # daisies stitched round the hem
        col = mix(o["col"], hexc("#F3E8CF"), step(.0010, -.0010, dd) * .92)
        col = mix(col, hexc("#E0A028"), step(.0048, .0038, rr))
        z_ = np.abs(c.P[:, 2] - .178 + .0045 * np.sin(a * .1 * TAU / .040))
        col = mix(col, hexc("#3E8A48"), step(.0016, .0009, z_) * (dd > .001) * .9)
        col = patch_over(c.P, col, U, PT, hexc("#F0D9A0"), hexc("#22163E"))
        return dict(col=grime(col, c, np.full(len(c.P), .04, F)), rough=.92)

    def pants_detail(P):
        U, a = pants_u(P)
        d = patch_at(U, PT)[0]
        dd, rr, _ = daisies(P, a)
        return slacks_detail(b, P, 3) + .0011 * pants_wale(P, a) * step(-.001, .002, d) * step(-.001, .001, dd) + patch_h(U, PT) + .0012 * step(.001, -.001, dd) + .0010 * step(.0050, .0036, rr)

    ch.carrier(b.solid, ((-.66, -.30, .10), (.66, .36, 1.38)), 8)
    f.parts(ch, f.paint(SK, nred=.42, nc=(0, -.245, 1.446), blush=.45, lid_col=hexc("#B0604A"), lid_a=.6, shadow=.22, beard_line=1.42, extra=head_paint), hexc("#5E8A52"),
            f.brows([(.026, 1.576, .0055), (.060, 1.584, .0085), (.098, 1.576, .0070), (.128, 1.552, .0025)], .009, lift=.006), hair_paint(HAIR, HAIR_LT, 3), (.03, -1, -.06), veins=1.0,
            teeth_p=f.teeth_paint(hexc("#F0E8CC"), gold=(2,)), pupil=13.5, tris=4500)
    ch.add(Part("goatee", goatee, ((-.09, -.26, 1.16), (.09, -.10, 1.42)), hair_paint(HAIR, HAIR_LT, 2), 1000, lambda P: .0015 * strands(P[:, 0], P[:, 2], 4, 300, .10), "Head", .0026, uv=1.4, shade=.6, cast=False, hide=False))
    ch.add(Part("hat", hat, ((-.26, -.24, 1.50), (.26, .38, 1.88)), hat_paint, 2500, hat_h, "Head", .0046, uv=1.25))
    many(ch, "hatpin", [(safety, lambda c: metal(c, *STEEL.values())), (charm, flat(hexc("#C8322E"), .3))], ((-.17, -.24, 1.54), (.18, .12, 1.70)), 200, "Head", .0024, cast=False, hide=False, uv=1.2)
    ch.add(Part("dreads", dreads, ((-.30, -.24, 1.05), (.30, .32, 1.62)), dread_paint, 4000, dread_h, "Head", .0046, uv=.85))
    ch.add(Part("dreadcuffs", cuffs_, ((-.30, -.24, 1.05), (.30, .32, 1.62)), cuff_paint, 900, None, "Head", .0032, cast=False, hide=False, uv=1.1))
    many(ch, "glasses", [(frame_, metal), (lens, lens_paint), (tape, lambda c: dict(col=mix(hexc("#E8E0CC"), hexc("#B0A488"), step(.3, .7, vnoise(c.P, 300, 3)) * .6), rough=.8))], ((-.23, -.27, 1.40), (.23, .04, 1.54)), 1300, "Head", .0024, cast=False, hide=False, uv=1.4)
    pl_c, pl_n = front(f.core, -.112, 1.416)                                                              # plaster with a flower on the cheek
    pr = lambda P: ((P[:, 0] + .112) * .90 - (P[:, 2] - 1.416) * .44, (P[:, 0] + .112) * .44 + (P[:, 2] - 1.416) * .90)

    def plaster(P):
        u, v = pr(P)
        r = np.hypot(np.maximum(np.abs(u) - .020, 0), v) - .0105
        return smax(np.maximum(patch(f.core, P, r, .0032 + .0012 * step(.012, .009, np.abs(u)), .002), P[:, 1] + .02), -f.core(P) - .004, .001)

    def plaster_paint(c):
        u, v = pr(c.P)
        col = hexc("#E3A77E") * (.92 + .12 * fbm(c.P, 60, 2, 3))[:, None]
        col = mix(col, hexc("#A86848"), step(.0011, .0006, np.hypot(((u / .0048) % 1 - .5) * .0048, ((v / .0048) % 1 - .5) * .0048)) * (np.abs(u) > .013) * .8)
        r, t = np.hypot(u, v), np.arctan2(v, u)
        col = mix(col, hexc("#D0407A"), step(.0005, -.0005, r - .0068 * (.55 + .45 * np.abs(np.cos(t * 2.5)))))
        return dict(col=mix(col, hexc("#F3C23A"), step(.0022, .0016, r)), rough=.6)
    ch.add(Part("plaster", plaster, ((-.16, -.22, 1.37), (-.06, -.04, 1.46)), plaster_paint, 130, None, "Head", .0022, uv=1.5, cast=False, hide=False))
    neck_part(ch, b, SK, z=(1.08, 1.34))
    ch.add(Part("chest", skin_, ((-.13, -.14, 1.02), (.13, .10, 1.20)), lambda c: dict(col=mix(skin(c, SK, 3, bell(c.P[:, 2], 1.12, .05) * .25), hexc("#4A2E1C"), step(.84, .95, ridged(c.P + .02 * (vnoise(c.P, 30, 5)[:, None] - .5), (300, 60, 110), 18)) * bell(np.hypot(c.P[:, 0], c.P[:, 2] - 1.09), 0, .04) * .55), rough=.55), 300, None, None, .0065))
    ch.add(Part("shirt", shirt, ((-.56, -.22, .57), (.56, .34, 1.26)), shirt_paint, 4300, shirt_detail, None, .0054, smooth=4))
    ch.add(Part("vest", vest, ((-.25, -.22, .70), (.25, .34, 1.21)), vest_paint, 2000, vest_detail, None, .0040, smooth=4, uv=1.05))
    ch.add(Part("yoke", yoke, ((-.25, -.24, .94), (.25, .34, 1.03)), lambda c: vest_paint(c, YZ - .010), 800, lambda P: vest_detail(P, YZ - .010), None, .0036, smooth=4, cast=False))
    many(ch, "pocket", [(pocket, lambda c: dict(col=mix(vest_paint(c, 0)["col"] * A(1.12, 1.05, .95), hexc("#E9CC92"), stitches(pk_d(c.P) + .005, c.P[:, 0] + c.P[:, 2], .0078, .0011) * .9), rough=.92)), (organ, organ_paint)],
         ((.115, -.24, .79), (.23, .02, .935)), 520, vox=.0028, cast=False, uv=1.3)
    many(ch, "pins", [(lambda P, p=p, n=n, r=r: badge(P, p, n, r), badge_paint(p, n, r, dr)) for p, n, r, dr in pins], ((-.17, -.24, .88), (.20, .0, 1.11)), 260, vox=.0024, cast=False, hide=False, uv=1.7)
    ch.add(Part("trousers", slacks(b, .012, .120, .70, 3, ragged=.016), ((-.28, -.20, .10), (.28, .30, .72)), pants_paint, 1500, pants_detail, None, .0058, smooth=4, uv=.9))
    many(ch, "beads", [(beads1, bead1_paint), (lambda P: np.minimum(beads(P, B2, .0064), chain(P, B2, [.0018] * len(B2))), shell), (pendant, metal), (Q1.sdf, Q1.paint), (Q2.sdf, Q2.paint)], ((-.13, -.24, .87), (.13, .06, 1.20)), 1600, vox=.0024, cast=False, hide=False, uv=1.25)
    many(ch, "pouch", [(pouch, pouch_paint), (strings, flat(hexc("#D9B470"), .8))], (pu[0] - .075, pu[0] + .070), 420, vox=.0032, cast=False, uv=1.2)

    def braid(c1, c2):
        def p(c):
            an = np.arctan2(c.P[:, 1] - .089, c.P[:, 2] - 1.046) * .05
            x = np.abs(c.P[:, 0])
            t = step(.03, -.03, np.abs(((an + np.abs(((x / .0140) % 1) - .5) * .012) / .0150) % 1 - .5) - .25)
            return dict(col=mix(hexc(c1), hexc(c2), t) * (.8 + .3 * vnoise(c.P, 420, 3))[:, None], rough=.85)
        return p
    ring_ = lambda x, r, th: (lambda P: np.minimum.reduce([torus(P, (s * x, .089, 1.046), r, th, rotm(0, 90, 0), (1, 1.18)) - .0009 * np.sin(np.arctan2(P[:, 1] - .089, P[:, 2] - 1.046) * 46 + P[:, 0] * 500) for s in (1, -1)]))
    many(ch, "bracelets", [(ring_(.556, .0470, .0072), braid("#C8402A", "#F1D9A0")), (ring_(.572, .0465, .0066), braid("#D9A02A", "#5F35A0")), (ring_(.588, .0465, .0072), braid("#22774A", "#E9C24A"))], ((-.62, .02, .98), (.62, .16, 1.11)), 900, "", .0030, cast=False, hide=False, uv=1.2)
    ch.parts[-1].bone, ch.parts[-1].carry = None, False

    def toe_flower(P, q, col, on):
        s = np.where(P[:, 0] > 0, 1., 0.)
        x, y = q[:, 0] - .004, q[:, 1] + .122
        r, t = np.hypot(x, y), np.arctan2(y, x)
        col = mix(col, hexc("#E9DFC8"), step(.001, -.001, r - .021 * (.55 + .45 * np.abs(np.cos(t * 2.5)))) * on * s * (q[:, 2] > .06) * .9)
        return mix(col, hexc("#D98A1E"), step(.0066, .0054, r) * on * s * (q[:, 2] > .06))
    fine_shoes(ch, hexc("#7E5631"), hexc("#C79E68"), lace=lambda P: np.where((P[:, 0] > 0)[:, None], hexc("#C8407A"), hexc("#3E9A5A")), wear=.8, mud=.35, thread=hexc("#E2C48A"), sole=hexc("#3A2A1E"), seed=6, extra=toe_flower)
    many(ch, "daisy", [(stem, lambda c: dict(col=hexc("#4E8A3A") * (.8 + .4 * vnoise(c.P, (500, 60, 500), 3))[:, None], rough=.7)), (petals, petal_paint),
                       (heart, lambda c: dict(col=mix(hexc("#F2B21E"), hexc("#9A5414"), step(.55, .2, vnoise(c.P, 360, 3))), rough=.8))],
         ((gx - .08, -.25, gz - .08), (gx + .08, .17, gz + .08)), 1300, "RightHand", .0024, cast=False, hide=False, uv=1.3)
    hands(ch, SK, root=.44, tris=3300)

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
    ch = CutCharacter("Trader_Drunkard")
    CutCharacter.bulbs = [((.003, -.262, 1.450), .056)]
    J = ch.J
    SK = hexc("#D6946C")
    NAVY, NAVY_LT, NAVY_DK, WHITE = hexc("#26364E"), hexc("#4F6484"), hexc("#0F1724"), hexc("#E4DCCA")
    BEARD, BEARD_LT = hexc("#ABA292"), hexc("#F1EBDC")
    b = body(ch, belly=((0, -.012, .815), (.236, .218, .238)), chest=((0, .085, 1.0), (.212, .148, .178)), hips=((0, .085, .665), (.212, .170, .140)),
             sh=(.082, .076), slope=(.080, .066), neck=.092, leg=(.118, .096, .088), seat=.10)
    SR = (.092, .091, .083, .076, .080, .076, .070)
    G = garment(b, hole=(.212, .26, 1.10, .970), front_r=[(.6, .2), (1.1, .2)], side=(74, 126))

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .05)
    PULL_F = [([(.168, .800), (.215, .815), (.255, .850)], .012, .0055), ([(-.172, .802), (-.215, .820), (-.255, .858)], .012, .0060), ([(.245, .975), (.205, 1.000), (.170, 1.045)], .012, .0075),
              ([(-.245, .975), (-.208, .995), (-.165, 1.020)], .013, .0080), ([(.250, .955), (.215, .930), (.175, .930)], .012, .0060), ([(-.250, .950), (-.210, .920), (-.170, .915)], .012, .0065),
              ([(.225, .640), (.200, .690), (.196, .745)], .012, .0065), ([(-.232, .620), (-.205, .680), (-.200, .740)], .012, .0065)]
    PULL_B = [([(.240, .965), (.180, .985), (.100, .970)], .014, .0085), ([(-.240, .965), (-.170, .975), (-.090, .950)], .014, .0085), ([(.245, .990), (.200, 1.040), (.140, 1.065)], .012, .0065), ([(-.245, .990), (-.205, 1.045), (-.150, 1.085)], .012, .0060),
              ([(.200, .820), (.115, .790), (.030, .800)], .014, .0080), ([(-.200, .790), (-.120, .765), (-.040, .775)], .014, .0080), ([(.190, .700), (.120, .680), (.050, .700)], .013, .0065)]

    def solid0(P):
        return smin(smin(skin_(P), b.legs(P), .07) - F(.024), b.arms(P, SR), .05) - .010 * step(.75, .58, P[:, 2])

    def solid(P):
        ang = np.arctan2(P[:, 0], -(P[:, 1] - .07))
        return solid0(P) - pulls(P, PULL_F) - pulls(P, PULL_B, True) - sleeve_folds(b, P, 1.05, 21, .540) - .010 * step(.74, .56, P[:, 2]) * (.5 + .5 * np.sin(ang * 7 + 4 * vnoise(P, 5, 2))) ** 1.6

    edge = lambda z: np.interp(z, [.56, .75, .90, 1.05, 1.15, 1.22], [.130, .150, .140, .118, .112, .110]).astype(F)
    WIDE = 1.0

    def hem_z(P):
        a = np.arctan2(P[:, 0], -P[:, 1])
        n = vnoise(np.stack([a * 9, a * 0, a * 0], 1), 1., 5)
        return .553 + .012 * n + .034 * bell(a, -1.05, .035) + .020 * bell(a, 2.2, .05)                       # worn hem with two tears

    def cuff_x(P):
        a = arm_a(b, P)
        s = np.sign(P[:, 0])
        n = vnoise(np.stack([a * 3 + s * 7, a * 0, a * 0], 1), 1., 7)
        return .545 - .010 * n - .030 * bell(a, -.6 + .5 * s, .10) - .018 * bell(a, 1.5 - .4 * s, .08)                         # torn cuffs

    def jacket(P):
        q, z = mx(P), P[:, 2]
        d = smax(solid(P), -np.maximum(q[:, 0] - edge(z), P[:, 1] - .05), .006)
        d = smax(d, -cone(P, (0, .09, 1.16), (0, .04, 1.42), .105, .150), .008)
        d = smax(smax(d, hem_z(P) - z, .005), np.where(z > .88, q[:, 0] - cuff_x(P), -1), .005)
        d = smax(d, -np.maximum(b.arms(P, tuple(r - .013 for r in SR)), .490 - q[:, 0]), .003)             # hollow cuff
        return np.maximum(d, -(smin(skin_(P), b.legs(P), .07) - F(.008)))

    LAP = [(.108, 1.190), (.150, 1.160), (.240, 1.080), (.205, .985), (.150, .930), (.128, .975), (.120, 1.08)]
    lap_d = poly_xz(LAP, .07)
    lapel = sheet(solid, lap_d, .0115, .0070, .003)
    cr = lambda P: cone(P, (0, .09, 1.16), (0, .04, 1.42), .105, .150)

    def colr_d(P):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        d = smax(cr(P) - .072, (1.122 + .014 * step(.13, .02, x) - z) * .9, .025)
        ends = np.maximum((1.172 - .50 * (x - .108) - z) * .9, edge(z) - .004 - x)
        return smax(d, np.where(y < .055, ends, -.03), .004)
    colr = sheet(lambda P: solid(P) - F(.012) * bell(cr(P), .002, .020), lambda P: np.maximum(np.maximum(colr_d(P), -cr(P) - .002), 1.02 - P[:, 2]), .0165, .0070, .003)

    PF = [((.205, .800), [(-.045, -.040), (.042, -.048), (.050, .040), (-.038, .046)], "#7A4A32", "#B98A5A", "check"), ((-.190, .860), [(-.040, -.042), (.044, -.034), (.036, .044), (-.046, .036)], "#4E6B5A", "#C9C19A", "dots"),
          ((-.165, .665), [(-.034, -.030), (.036, -.034), (.032, .034), (-.036, .030)], "#8E7A3C", "#5E3A28", "stripe")]
    PE = [((0, 0), [(-.048, -.040), (.044, -.044), (.050, .038), (-.042, .044)], "#6A4A34", "#8A6A4C", "plain")]
    uf = lambda P: np.where(((P[:, 1] < .12) & (np.abs(P[:, 0]) < .30))[:, None], np.stack([np.arctan2(P[:, 0], -(P[:, 1] - .07)) * F(.235), P[:, 2]], 1), F(9))      # measured round the belly
    ue = lambda P: np.stack([np.abs(P[:, 0]) - .415, np.where(P[:, 2] > .9, (((arm_a(b, P) - 2.0) + math.pi) % TAU - math.pi) * .080, 9)], 1).astype(F)
    THREAD = hexc("#E2D3AC")

    def braid(P):
        """Captain's rings: distance to the gold braid on the cuffs."""
        x, a = np.abs(P[:, 0]), arm_a(b, P)
        v = (((a - .75) + math.pi) % TAU - math.pi) * .075                                                     # 0 on top of the cuff, seen when he holds his mug
        d = np.minimum(np.abs(x - .512) - .0032, np.abs(x - .497) - .0032)
        d = np.minimum(d, np.abs(np.hypot(x - .482, v) - .0125) - .0030)                                         # with the loop
        return np.where(P[:, 2] > .9, d, 9)

    def salt(P):
        """Tide marks left by the sea: 0..1."""
        n = fbm(P, (11, 11, 8), 3, 12)
        z = P[:, 2]
        low = step(.80, .60, z) * (z < .9) + step(.44, .53, np.abs(P[:, 0]))
        w = n + .22 * low
        w = w + .035 * (vnoise(P, 90, 6) - .5)
        return np.clip(.35 * bell(w, .675, .012) + .34 * step(.67, .84, w) * (.5 + vnoise(P, 160, 8)), 0, 1) * step(.30, .62, vnoise(P, 34, 4))

    def seams(P):
        d, al = G.seams(P)
        return d, al

    def coat_cloth(c):
        P = c.P
        nap = vnoise(P, 420, 5)
        col = NAVY * (.80 + .30 * fbm(P, (9, 9, 6), 3, 1) + .20 * nap)[:, None]
        col = mix(col, NAVY_LT, np.clip(c.edge * 1.3, 0, 1) * .60 + step(.60, .85, fbm(P, 9, 3, 12)) * .25)
        return mix(col, hexc("#8E8878"), step(.80, .90, vnoise(P, (190, 190, 260), 9)) * step(.5, .7, fbm(P, 20, 2, 8)) * .35)         # lint

    def jacket_paint(c):
        P, z = c.P, c.P[:, 2]
        col = coat_cloth(c)
        d, al = seams(P)
        col = mix(col, NAVY_DK, bell(d, 0, .0018) * .9)
        col = mix(col, hexc("#7C8CA4"), stitches(d - .0065, al, .0090, .0011) * .55)
        ed = np.where((P[:, 1] < .05) & (z < .97), np.abs(P[:, 0]) - edge(z), 9)
        col = mix(col, hexc("#7C8CA4"), stitches(ed - .010, z, .0090, .0011) * .8)
        for zc in (.895, .800, .700):
            k = np.maximum(np.abs(np.abs(P[:, 0]) - edge(z) - .018) - .012, np.abs(z - zc) - .0016)
            col = mix(col, NAVY_DK * .6, step(.0022, .0006, k) * (P[:, 1] < .05) * (P[:, 0] < 0))
        x = np.abs(P[:, 0])
        cd = np.where(z > .88, cuff_x(P) - x, 9)
        hd = np.where(z < .75, z - hem_z(P), 9)
        fray = step(.012, .001, np.minimum(cd, hd)) * step(.35, .65, np.sin(np.where(z > .88, arm_a(b, P) * .075, np.arctan2(P[:, 0], P[:, 1]) * .2) * F(TAU / .0034)) * .5 + .5)
        col = mix(col, hexc("#93A0B4"), fray * .75)
        br = braid(P)
        worn = step(.30, .48, fbm(P, 45, 3, 3))
        cf = step(.0004, -.0006, br)
        tw = .5 + .5 * np.sin((P[:, 1] * 1.0 + P[:, 2] + P[:, 0]) * F(TAU / .0050))
        col = mix(col, NAVY_DK, bell(br, .0012, .0016) * .7)
        col = mix(col, mix(hexc("#8A6A28"), GOLD * (.62 + .42 * tw)[:, None], worn), cf)
        col = patch_over(P, col, uf(P), PF, THREAD, NAVY_DK)
        col = patch_over(P, col, ue(P), PE, THREAD, NAVY_DK)
        col = mix(col, hexc("#C9CCC6"), salt(P) * .55 * (1 - cf))
        g = step(.68, .56, z) * .30 + .08
        return dict(col=grime(col, c, g, hexc("#6E6250")), rough=.90 - .42 * cf, metal=cf * .55 * worn)

    def jacket_detail(P):
        d, al = seams(P)
        z = P[:, 2]
        h = .0007 * fbm(P, 200, 2, 4) + .0012 * (fbm(P, 60, 3, 5) - .5) + seam_h(d, al, .0017)
        ed = np.where((P[:, 1] < .05) & (z < .97), np.abs(P[:, 0]) - edge(z), 9)
        h = h - .0009 * bell(ed, .010, .0024) + .0006 * stitches(ed - .010, z, .0090, .0012)
        br = braid(P)
        h = h + step(.0004, -.0010, br) * (.0018 + .0004 * np.sin((P[:, 1] + P[:, 2] + P[:, 0]) * F(TAU / .0050)))
        return h + patch_h(uf(P), PF) + patch_h(ue(P), PE)

    def lap_paint(c):
        P = c.P
        col = coat_cloth(c)
        d = lap_d(P)
        col = mix(col, hexc("#7C8CA4"), stitches(d + .0085, P[:, 2] + .5 * np.abs(P[:, 0]), .0090, .0011) * .85)
        k = np.maximum(np.abs((P[:, 0] + .196) * .6 - (P[:, 2] - 1.075) * .8) - .0018, np.abs((P[:, 0] + .196) * .8 + (P[:, 2] - 1.075) * .6) - .013)
        col = mix(col, mix(NAVY_DK, hexc("#8A98AE"), step(0, .0014, k)), step(.0032, .0020, k))
        return dict(col=mix(col, hexc("#C9CCC6"), salt(P) * .4), rough=.9)
    lap_detail = lambda P: .0007 * fbm(P, 200, 2, 4) + .0010 * (fbm(P, 40, 2, 5) - .5) - .0010 * bell(lap_d(P), -.0085, .0026)

    def col_paint(c):
        P = c.P
        a = np.arctan2(P[:, 0], P[:, 1] - .03)
        col = coat_cloth(c)
        d = colr_d(P)
        col = mix(col, hexc("#7C8CA4"), stitches(d + .0085, a * .17, .0090, .0011) * .85)
        col = mix(col, GOLD * .8, step(.0017, .0010, np.abs(d + .0165)) * step(.3, .5, fbm(P, 40, 3, 3)) * .9)               # last of the gold piping
        return dict(col=mix(col, hexc("#C9CCC6"), salt(P) * .4), rough=.9)
    col_detail = lambda P: .0007 * fbm(P, 200, 2, 4) - .0010 * bell(colr_d(P), -.0085, .0026) + .0009 * bell(colr_d(P), -.0165, .0018)

    # ---- striped jersey, stretched over the belly
    neck_z = lambda P: 1.155 - .045 * bell(P[:, 0], 0, .08) - P[:, 2]                                  # > 0 under the neckline
    PULL_J = [([(-.100, .780), (0, .752), (.110, .775)], .011, .0040), ([(-.120, .880), (-.030, .868), (.050, .885)], .012, .0035), ([(-.110, .700), (.010, .672), (.120, .690)], .012, .0050), ([(.110, 1.020), (.060, .985), (-.010, .980)], .011, .0040)]

    def jersey(P):
        d = np.maximum(skin_(P) - F(.0070) * step(-.004, .004, neck_z(P)) - pulls(P, PULL_J), np.abs(P[:, 0]) - .178)
        return np.maximum(np.maximum(d, P[:, 1] - .10 * step(.98, 1.08, P[:, 2])), np.maximum(.60 - P[:, 2], P[:, 2] - 1.20))

    def jersey_paint(c):
        P = c.P
        on = step(-.001, .002, neck_z(P))
        kn = .5 + .5 * np.sin(P[:, 0] * F(TAU / .0044))
        w = P[:, 2] + .004 * np.sin(P[:, 0] * 30) + .10 * P[:, 0] ** 2 + .0012 * np.sign(np.sin(P[:, 0] * F(TAU / .0088)))                # the stripe steps from stitch to stitch
        s = step(.47, .53, np.abs((w / .058) % 1 - .5) * 2)
        col = mix(WHITE * (.88 + .12 * kn)[:, None], hexc("#2C587F") * (.80 + .30 * kn)[:, None], s) * (.92 + .16 * fbm(P, 22, 3, 5))[:, None]
        st = step(.50, .72, vnoise(P, 14, 17)) * bell(P[:, 2], .98, .09)
        dr = step(.62, .78, vnoise(P * A(1, 1, .16), 60, 8)) * step(.80, 1.02, P[:, 2])                                                  # rum ran down
        col = mix(col, hexc("#A06A2C"), np.clip(st * .42 + dr * .30, 0, .6))
        q_ = P - A(-.055, 0, .845)                                                                                                    # a hole pulled together with a cross of thread
        rr = np.hypot(q_[:, 0], q_[:, 2])
        col = mix(col, hexc("#3A2A22"), step(.0055, .0035, rr) * .9)
        dn = np.minimum(np.abs(q_[:, 0] - q_[:, 2]), np.abs(q_[:, 0] + q_[:, 2])) * .71
        dn = np.minimum(dn, np.minimum(np.abs(q_[:, 0]), np.abs(q_[:, 2])))
        col = mix(col, hexc("#D8A23A"), step(.0014, .0008, dn) * step(.0165, .0150, rr))
        nb = np.abs(neck_z(P) - .0095)
        col = mix(col, hexc("#2C587F") * (.8 + .35 * kn)[:, None], step(.0095, .0085, nb))
        hair_ = step(.84, .95, ridged(P + .02 * (vnoise(P, 30, 5)[:, None] - .5), (300, 60, 110), 18)) * bell(P[:, 0], 0, .05) * .6
        return dict(col=mix(mix(skin(c, SK, 3, bell(P[:, 2], 1.16, .06) * .35), hexc("#D9D2C4"), hair_), grime(col, c, np.full(len(P), .10, F)), on), rough=.85)

    # ---- head
    def head_extra(P, q, d):
        e = np.hypot((q[:, 0] - .068) / 1.30, P[:, 2] - 1.498)
        d = d + .0026 * bell(e, .0400, .0032) * step(1.505, 1.520, P[:, 2]) * step(0, -.08, P[:, 1])
        for x0, x1, z0 in ((.036, .100, 1.461), (.046, .108, 1.448), (.060, .112, 1.437)):
            m_ = (q[:, 0] - x0) / (x1 - x0)
            d = d + .0018 * bell(P[:, 2], z0 - .012 * np.sin(np.clip(m_, 0, 1) * math.pi), .0022) * step(-.05, .25, m_) * step(1.05, .75, m_) * step(0, -.08, P[:, 1])
        n = norm(P - A(.003, -.248, 1.452))
        return d - .0014 * (vnoise(P, 75, 6) - .5) * step(.075, .045, n)                                       # lumpy nose
    f = face(skull=((0, .018, 1.565), (.178, .190, .186)), jaw=((0, -.012, 1.415), (.164, .156, .130)), cheek=((.100, -.126, 1.440), (.060, .054, .046)), jowl=.4,
             lid=(.0105, .02), low=.0170, bag=1.6, ear=1.12, ridge=.030, folds=1.3,
             nose=big_nose(-.004, 1.15, ((.003, -.244, 1.452), (.050, .048, .045)), .042, r=(.019, .023, .034)),
             mouth=NS(z=1.350, w=.046, c=.5, skew=.0, open=.016, up=.005, lo=.0095), extra=head_extra)

    def beard(P):
        q = mx(P)
        d = chain(q, [(.184, .004, 1.500), (.180, -.036, 1.425), (.146, -.095, 1.345), (.070, -.145, 1.300)], [.012, .030, .048, .052], .05)
        d = smin(d, ell(q, (0, -.150, 1.275), (.108, .074, .066)), .05)
        a = np.arctan2(P[:, 0], -(P[:, 1] - .02)) * .17
        wob = .010 * np.sin(P[:, 2] * 42 + 3 * vnoise(P, 14, 6))
        d = d - .017 * (locks(a + wob, P[:, 2], .031, 5) - .75) - .0060 * (locks(a + wob, P[:, 2], .0125, 6) - .7)
        # every lock ends in its own tip, some curl out
        for i, (x, z, cu, r) in enumerate(((-.128, 1.250, -.014, .024), (-.098, 1.205, -.012, .029), (-.062, 1.172, .012, .031), (-.026, 1.142, -.010, .031), (.016, 1.156, .014, .030), (.052, 1.166, -.008, .030), (.088, 1.196, .016, .029), (.122, 1.244, .015, .024))):
            y = -.150 + .30 * abs(x) ** 1.3
            t_ = curve([(x * .82, y, 1.285), (x * .95 - cu * .4, y - .020, (1.285 + z) / 2), (x + cu * .3, y - .016, z + .012), (x + cu * 1.5, y - .010 - abs(cu) * .6, z - .004)], 3)
            u = np.arctan2(P[:, 0] - x, -(P[:, 1] - y)) * r
            m = (np.abs(P - A(x, y - .01, (1.285 + z) / 2)) < (.075, .075, .11)).all(1)
            if m.any():
                d[m] = smin(d[m], chain(P[m], t_, np.interp(np.linspace(0, 1, len(t_)), [0, .5, .85, 1], [r, r * .82, r * .40, .003]), .010) - .0030 * (locks(u[m] + .3 * (P[m, 2] - z), P[m, 2], .0095, 11 + i) - .6), .007)
        c = np.maximum(np.abs(P[:, 0]) - .050, np.abs(P[:, 2] - 1.346) - .022 + .3 * np.abs(P[:, 0]))
        return smax(d, -np.maximum(c, P[:, 1] + .10), .008)

    def moustache(P):
        q = mx(P)
        d = chain(q, curve([(.006, -.222, 1.396), (.046, -.222, 1.388), (.092, -.202, 1.372), (.136, -.176, 1.386), (.160, -.166, 1.416), (.152, -.170, 1.432)], 3), curve([(.020,), (.029,), (.027,), (.018,), (.009,), (.003,)], 3)[:, 0], .010)
        u = q[:, 2] * .9 + .45 * q[:, 0]
        return d - .011 * (locks(u, q[:, 0] + np.sign(P[:, 0]), .0175, 3) - .7) - .0040 * (locks(u, q[:, 0], .0072, 4) - .7)

    def hair(P):
        a = np.arctan2(P[:, 0], -P[:, 1])
        d = f.base(P) - F(.016) - .009 * locks(a * .18, P[:, 2], .024, 9) - .0032 * locks(a * .18, P[:, 2], .010, 13)
        cut = np.maximum(-.045 - P[:, 1] + .008 * locks(P[:, 2], P[:, 1], .012, 4), 1.352 + .034 * (1 - locks(a * .18, P[:, 2], .024, 9)) + .012 * vnoise(P, 40, 2) - P[:, 2])
        d = smax(d, -ell(mx(P), (.205, .010, 1.480), (.045, .050, .066)), .006)                          # free ear
        return smax(smax(d, cut, .005), -f.base(P) - .006, .002)

    def booze(c, r):  # the nose has seen a lot of rum
        k = step(.082, .046, norm(c.P - A(.003, -.250, 1.452)))
        n = c.P + .012 * (vnoise(c.P, 40, 5)[:, None] - .5)
        v = step(.84, .96, ridged(n, 60, 7))
        v2 = step(.88, .98, ridged(n, 95, 17)) * bell(np.hypot(np.abs(c.P[:, 0]) - .112, c.P[:, 2] - 1.436), 0, .034) * step(0, -.05, c.P[:, 1])
        col = mix(r["col"], hexc("#CC3528"), k * .74)
        col = mix(col, hexc("#8E1A22"), np.clip(k * v * .34 + v2 * .55, 0, 1))
        return dict(col=mix(col, hexc("#F08A70"), k * step(.66, .8, vnoise(c.P, 130, 9)) * .22), rough=r["rough"] - .18 * k)

    def beard_paint(seed):
        p = hair_paint(BEARD, BEARD_LT, seed, .72)

        def g_(c):
            o = p(c)
            P = c.P
            m = bell(np.hypot(P[:, 0], (P[:, 2] - 1.352) * 1.2), 0, .050) * step(-.12, -.18, P[:, 1])
            col = mix(o["col"], hexc("#B98A4A"), m * .42)                                                            # yellowed round the mouth
            col = mix(col, hexc("#7E766A"), step(.60, .78, vnoise(P, (26, 26, 6), 7)) * .38)                      # darker strands
            return dict(col=mix(col, hexc("#6E6455"), step(.70, .35, c.ao) * .35), rough=o["rough"])
        return g_

    # ---- captain's hat, far over one ear
    HR = rotm(-5, -15, 4)
    HO = A(.018, .014, 1.640)
    hl = lambda P: (P - HO) @ HR
    hw = lambda v: HO + HR @ A(*v)

    def cap(P):
        q = hl(P)
        r = np.hypot(q[:, 0] / .94, q[:, 1])
        bnd = smax(r - .200, np.abs(q[:, 2] - .016) - .034, .006)
        a = np.arctan2(q[:, 0], -q[:, 1])
        top = ell(q, (0, .012, .080), (.232, .246, .058)) - .004 * np.sin(a * 5 + 1) * step(.10, .2, r) - .006 * vnoise(P, 22, 3)
        top = top - .0050 * wedge(a, r)                                                                              # pulled pleats at the band
        return smin(bnd, top, .010) - .0028 * bell(np.abs(q[:, 2] - .083 + .02 * np.sin(a)), 0, .0030) * step(.21, .225, r)              # piping

    def wedge(a, r):
        w = np.zeros(len(a), F)
        for a0, wd in ((-2.4, .10), (-1.5, .08), (-.6, .09), (.35, .07), (1.1, .10), (2.0, .09), (2.8, .08)):
            w = w + bell(a, a0, wd)
        return w * step(.12, .19, r)

    def peak(P):
        q = hl(P)
        r = np.hypot(q[:, 0] / 1.05, q[:, 1] + .055)
        zs = -.012 - .42 * np.clip(-q[:, 1] - .16, -.05, 1) - .9 * np.clip(np.abs(q[:, 0]) - .05, 0, 1) ** 2 * 1.5
        return smax(np.maximum(np.abs(q[:, 2] - zs) - .0046 - .0018 * step(.212, .2145, r), q[:, 1] + .115), r - .222, .003)

    def anchor(P):
        q = hl(P) - A(0, -.207, .025)
        x, z = q[:, 0] / .042, q[:, 2] / .042
        r, t = np.hypot(x, z), np.arctan2(x, -z)
        an = anchor2(x / .66, z / .66) * .66
        fr = (t * 22 / TAU * 1.0) % 1 - .5                                                                       # wreath of leaves round it
        lf = np.hypot((r - .84) / .17, (fr - .5 * (r - .84)) / .40) - 1
        h = .0038 + .0026 * step(.04, -.05, an) + .0020 * step(.15, -.25, lf) * (r > .66) + .0008 * bell(r, .665, .02)
        return smax((r - .99 - .035 * np.cos(t * 22)) * .042, np.abs(q[:, 1]) - h, .0014)

    def anchor_p(c):
        q = hl(c.P) - A(0, -.207, .025)
        x, z = q[:, 0] / .042, q[:, 2] / .042
        r, t = np.hypot(x, z), np.arctan2(x, -z)
        m = metal(c)
        up = np.maximum(step(.05, -.02, anchor2(x / .66, z / .66) * .66), step(.62, .68, r))
        return dict(m, col=mix(hexc("#1E2A40"), m["col"], up), metal=m["metal"] * up)
    GC = [hw((.196 * math.sin(a), -.196 * math.cos(a) - .010 * math.cos(a), .000 + .004 * math.cos(a * 2))) for a in np.linspace(-1.35, 1.35, 13)]
    gcord = lambda P: cord(P, np.array(GC, F), .0052, .0135, 2)
    side_b = [(hw((s * .186, -.050, .004)), HR @ A(s * .95, -.30, 0)) for s in (1, -1)]
    pad_ = lambda P: smax(np.abs(np.hypot(hl(P)[:, 0] / .94, hl(P)[:, 1]) - .2005) - .0030, np.maximum(np.hypot(hl(P)[:, 0] / 1.15, hl(P)[:, 2] - .031) - .041, hl(P)[:, 1]), .001)

    def cap_paint(c):
        q = hl(c.P)
        P = c.P
        a = np.arctan2(q[:, 0], -q[:, 1])
        r = np.hypot(q[:, 0] / .94, q[:, 1])
        st = step(.55, .8, vnoise(P, 15, 3))
        w = hexc("#DDD5C2") * (.87 + .06 * vnoise(P, 460, 2) + .14 * (fbm(P, 20, 3, 4) - .5))[:, None]
        w = grime(w, c, .12 + .42 * st, hexc("#8A7650"))
        w = mix(w, hexc("#94804E"), bell(vnoise(P, 15, 3) + .05 * (vnoise(P, 80, 5) - .5), .56, .018) * step(.35, .65, vnoise(P, 28, 9)) * .30)                                            # sweat line
        w = mix(w, hexc("#8E8676"), stitches(np.minimum(np.abs(q[:, 0]) - .003, 9), q[:, 1], .0080, .0010) * (q[:, 2] > .09) * .7)
        n = hexc("#1E2A40") * (.75 + .5 * step(.3, .7, .5 + .5 * np.sin(a * 200 * F(math.pi / 3))))[:, None]
        on = step(.048, .044, q[:, 2])
        col = mix(w, n, on)
        col = mix(col, hexc("#C9A245") * (.8 + .3 * np.abs(np.sin(a * 90)))[:, None], step(.0030, .0022, np.abs(q[:, 2] - .083 + .02 * np.sin(a))) * step(.215, .225, r) * .9)
        return dict(col=col, rough=.86)
    fl0 = hw((.150, -.128, .030))                                                                                    # a fishing fly in the band
    FQ = quill(fl0 + HR @ A(0, 0, .004), fl0 + HR @ A(.030, .010, .052), HR @ A(.76, -.64, 0), .0085, ("#C83A2A", "#7A1E1A", "#E8B53A"))
    hook = curve([fl0 + HR @ A(0, -.004, .006), fl0 + HR @ A(.002, -.006, -.020), fl0 + HR @ A(.010, -.004, -.026), fl0 + HR @ A(.015, .000, -.016)], 3)

    # ---- tankard: the hand goes round it, open end on the thumb side (-y)
    HX = -float(J["LeftHandMiddle1"][0]) - .008                                # the handle runs through the fist
    M = (HX - .108, .070, .975)
    MR = .054
    mq = lambda P: P - A(*M)
    NS_ = 13

    def staves(q):
        a = np.arctan2(q[:, 0], q[:, 2])
        x = a / TAU * NS_
        return a, np.abs(x % 1 - .5) * 2, np.floor(x)

    def tank(P):
        q = mq(P)
        r = np.hypot(q[:, 0], q[:, 2])
        a, g_, i = staves(q)
        R = MR + .006 * np.clip(q[:, 1] / .08, -1, 1) - .0028 * step(.84, .97, g_) + .0012 * np.sin(i * 2.4)
        d = smax(r - R, np.abs(q[:, 1]) - .080 - .0016 * np.sin(i * 1.7), .003)
        d = np.maximum(d, -np.maximum(r - .040, q[:, 1] + .045))
        return smax(d, -np.maximum(np.maximum(np.abs(q[:, 1] - .078) - .010, r - .046), -9), .002)

    def hoops(P):
        q = mq(P)
        r, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
        d = np.minimum.reduce([smax(r - (MR + .0034 + .006 * y / .08), np.abs(q[:, 1] - y - .0012 * np.sin(a * 2)) - .0088, .0012) for y in (-.060, .062)])
        for y in (-.060, .062):
            for a0 in (.5, .82, 3.6):
                R = MR + .0034 + .006 * y / .08
                d = np.minimum(d, sphere(q, (R * math.sin(a0), y, R * math.cos(a0)), .0034))
        return d
    grip_ = lambda P: chain(P, curve([(M[0] + .040, M[1] - .056, M[2]), (M[0] + .088, M[1] - .062, M[2] + .010), (HX, M[1], .990), (M[0] + .088, M[1] + .062, M[2] + .010), (M[0] + .040, M[1] + .056, M[2])], 4), [.0095] * 17, .004)

    def foam(P):
        q = mq(P)
        d = ell(q, (0, -.078, 0), (.046, .020, .046))
        for i in range(9):
            w = i * 2.4
            d = smin(d, sphere(q, ((.018 + .014 * (i % 2)) * math.cos(w), -.086 - .006 * (i % 3), (.018 + .014 * (i % 2)) * math.sin(w)), .014 + .005 * (i % 2)), .006)
        d = smin(d, chain(q, [(-.030, -.080, -.042), (-.032, -.055, -.050), (-.031, -.022, -.050)], [.014, .012, .009], .004), .006)
        d = smin(d, chain(q, [(-.046, -.078, .024), (-.054, -.052, .026), (-.054, -.036, .026)], [.011, .008, .006], .004), .005)
        return d - .0014 * (1 - 2 * np.abs(vnoise(P, 190, 5) - .5))

    def tank_paint(c):
        q = mq(c.P)
        a, g_, i = staves(q)
        t = .72 + .5 * np.abs(np.sin(i * 3.7))
        col = wood(c, hexc("#855528"), 1, 3) * t[:, None]
        kn = np.hypot(((a / TAU * NS_) % 1 - .5) * .026, q[:, 1] - .02 * np.sin(i * 5.1)) / (.004 + .002 * np.sin(i))
        col = mix(col, hexc("#3E2410"), step(1.2, .7, np.abs(kn)) * (np.sin(i * 7.3) > .3) * .7)
        col = mix(col, hexc("#1E0F07"), step(.86, .96, g_) * .85)
        col = mix(col, hexc("#3A2210"), step(-.040, -.062, q[:, 1]) * .35 + step(.62, .8, vnoise(c.P, (40, 9, 40), 6)) * .3)                  # wet with beer
        an = anchor2(q[:, 0] / .034, (q[:, 1] * -1) / .034)
        col = mix(col, hexc("#241208"), step(.03, -.03, an) * (q[:, 2] < 0) * .85 + step(.03, -.03, an) * (q[:, 2] > 0) * .85)                      # branded anchor
        return dict(col=col, rough=np.where(q[:, 1] < -.03, .38, .62).astype(F))

    def foam_paint(c):
        n = vnoise(c.P, 260, 3)
        col = mix(hexc("#F6ECD2"), hexc("#D9B877"), step(.60, .25, n) * .55 + step(.8, .4, c.ao) * .3)
        return dict(col=mix(col, hexc("#C79C54"), bell(vnoise(c.P, 330, 8), .5, .05) * .35), rough=.40)

    # ---- parts
    ch.carrier(b.solid, ((-.66, -.34, .10), (.66, .36, 1.38)), 10)
    f.parts(ch, f.paint(SK, nred=.95, nc=(.003, -.250, 1.452), blush=.72, lid_col=hexc("#A8503C"), lid_a=.6, red=hexc("#C8392C"), extra=booze), hexc("#5C8CA8"),
            f.brows([(.022, 1.568, .0110), (.060, 1.582, .0160), (.104, 1.570, .0140), (.146, 1.532, .0050)], .015, lift=.012), hair_paint(BEARD, BEARD_LT, 3), (.05, -1, -.02), veins=1.2,
            teeth_p=f.teeth_paint(hexc("#E3D3A4"), gold=(1,), gone=(-2,)), pupil=10, tris=4500)
    ch.add(Part("beard", beard, ((-.24, -.27, 1.10), (.24, .06, 1.54)), beard_paint(1), 4000, lambda P: .0017 * strands(np.arctan2(P[:, 0], -(P[:, 1] - .02)) * .17 + .010 * np.sin(P[:, 2] * 42 + 3 * vnoise(P, 14, 6)), P[:, 2], 3, 270, .10), "Head", .0037, uv=1.15, shade=.8,
                keep=lambda V: V[:, 1] < -.10))
    ch.add(Part("moustache", moustache, ((-.19, -.27, 1.32), (.19, -.10, 1.46)), beard_paint(2), 1300, lambda P: .0016 * strands(mx(P)[:, 2] * .9 + .45 * mx(P)[:, 0], mx(P)[:, 0], 4, 290, .10), "Head", .0028, uv=1.3, shade=.7))
    ch.add(Part("hair", hair, ((-.25, -.10, 1.33), (.25, .27, 1.66)), beard_paint(4), 1500, lambda P: .0016 * strands(np.arctan2(P[:, 0], -P[:, 1]) * .18, P[:, 2], 4, 260, .10), "Head", .0042, uv=1.05))
    ch.add(Part("cap", cap, ((-.30, -.29, 1.52), (.31, .31, 1.84)), cap_paint, 2000, lambda P: .0005 * vnoise(P, 460, 2) + .0010 * (fbm(P, 30, 3, 5) - .5), "Head", .0048, uv=1.05))

    def peak_paint(c):
        q = hl(c.P)
        r = np.hypot(q[:, 0] / 1.05, q[:, 1] + .055)
        col = hexc("#1C1916") * (.8 + .5 * fbm(c.P, 25, 3, 3))[:, None]
        col = mix(col, hexc("#7A7266"), np.clip(c.edge, 0, 1) * .25 + .55 * step(.74, .86, vnoise(c.P @ rotm(0, 0, 30), (260, 26, 60), 3)))
        col = mix(col, hexc("#A9862E"), stitches(r - .2095, np.arctan2(q[:, 0], q[:, 1]) * .2, .0080, .0010) * .8)
        cr_ = step(.90, .97, ridged(c.P, (60, 90, 60), 9)) * step(.5, .7, vnoise(c.P, 25, 2))
        return dict(col=mix(col, hexc("#0A0807"), cr_ * .8), rough=.24 + .4 * cr_)
    many(ch, "peak", [(peak, peak_paint), (pad_, lambda c: dict(col=hexc("#1B2740") * (.7 + .5 * vnoise(c.P, 300, 2))[:, None], rough=.9)), (anchor, anchor_p), (gcord, lambda c: metal(c, hexc("#CF9C34"), hexc("#6E4A14"), hexc("#F6DC8E"), 2, .38)),
                      (lambda P: np.minimum(*[anchor_button(P, p + n * F(.004), n, .0115) for p, n in side_b]), metal), (FQ.sdf, FQ.paint), (lambda P: chain(P, hook, [.0016] * len(hook)), lambda c: metal(c, *STEEL.values()))],
         ((-.26, -.32, 1.50), (.29, .02, 1.78)), 1500, "Head", .0030, cast=False, hide=False, uv=1.25)
    ear_ring = A(.206, -.006, 1.420)
    many(ch, "earring", [(lambda P: torus(P, ear_ring, .0135, .0026, rotm(0, 90, 0) @ rotm(20, 0, 0)), metal)], (ear_ring - .024, ear_ring + .024), 110, "Head", .0020, cast=False, hide=False, uv=1.4)
    ch.add(Part("jersey", jersey, ((-.21, -.26, .59), (.21, .11, 1.21)), jersey_paint, 1900,
                lambda P: step(0, .003, neck_z(P)) * (.0006 * np.sin(P[:, 0] * F(TAU / .0044)) + .0009 * step(.0205, .0185, neck_z(P)) + .0006 * (fbm(P, 40, 2, 3) - .5)), None, .0056, uv=1.1))
    neck_part(ch, b, SK, z=(1.14, 1.34))
    ch.add(Part("jacket", jacket, ((-.60, -.32, .53), (.60, .36, 1.27)), jacket_paint, 6300, jacket_detail, None, .0056, smooth=4))
    ch.add(Part("lapels", lapel, ((-.27, -.32, .91), (.27, .10, 1.24)), lap_paint, 850, lap_detail, None, .0036, cast=False, uv=1.1))
    ch.add(Part("collar", colr, ((-.24, -.12, 1.05), (.24, .32, 1.30)), col_paint, 800, col_detail, None, .0040))
    bt = [front(solid, s * (float(edge(z)) + .022), z) for z in (.895, .800, .700) for s in (1, -1)]
    loose = bt[3][0] + A(.002, -.013, -.024)                                                                       # one hangs on its thread
    pairs = [(p + n * F(.004), n) for i, (p, n) in enumerate(bt) if i != 3] + [(loose, bt[3][1] + A(.25, 0, .15))]
    many(ch, "buttons", [(lambda P: np.minimum.reduce([anchor_button(P, p, n, .0160) for p, n in pairs]), metal), (lambda P: cone(P, bt[3][0], loose + A(0, .002, .004), .0013, .0013), flat(THREAD, .9))], ((-.21, -.32, .66), (.21, .0, .94)), 760, vox=.0026, cast=False, hide=False, uv=1.5)

    # ---- pocket with a flask, medal, badge, bosun's whistle
    PKT = [(.186, .706), (.258, .712), (.258, .628), (.248, .616), (.196, .612), (.187, .622)]
    pk_d = poly_xz(PKT, .04, False)
    pocket = sheet(solid0, pk_d, .0150, .0050, .003)
    fk = front(solid0, .220, .715)
    KB = basis(fk[1]) @ rotm(0, -9, 0)
    kq = lambda P: (P - fk[0] - fk[1] * F(.007)) @ KB

    def flask(P):
        q = kq(P)
        d = smax(box(q, (0, -.002, -.010), (.027, .012, .038), .010), -ell(q, (0, -.034, -.010), (.05, .028, .08)), .004)
        d = smin(d, cone(q, (0, -.002, .026), (0, -.002, .036), .0085, .0085), .004)
        d = np.maximum(d, .701 - P[:, 2])                                                                        # the rest is inside the pocket
        return np.minimum(d, smax(np.hypot(q[:, 0], q[:, 1] + .002) - .0108 - .0006 * np.sin(np.arctan2(q[:, 0], q[:, 1] + .002) * 16), np.abs(q[:, 2] - .0415) - .0062, .0015))

    def flask_paint(c):
        q = kq(c.P)
        m = metal(c, *STEEL.values(), rough=.30)
        e = np.abs(anchor2(q[:, 0] / .017, (q[:, 2] - .010) / .017))
        col = mix(m["col"], hexc("#4A4844"), step(.09, .03, e) * (q[:, 1] > 0) * .8)
        return dict(col=mix(col, hexc("#C9A05A"), step(.034, .036, q[:, 2]) * .8), rough=m["rough"], metal=.9)
    mdp, mdn = front(solid0, .183, .905)
    MB = basis(mdn) @ rotm(0, 5, 0)
    md = lambda P: (P - mdp - mdn * F(.010)) @ MB
    ribbon = lambda P: (lambda q: smax(np.maximum(np.abs(q[:, 0]) - .0125, np.abs(q[:, 2] - .014) - .0135 + .3 * np.abs(q[:, 0]) * (q[:, 2] < .014)), np.abs(q[:, 1]) - .0022, .0008))(md(P))

    def medal(P):
        q = md(P) - A(0, 0, -.018)
        r, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
        d = smax(r - .0135 - .0035 * np.abs(np.cos(a * 4)) ** 3, np.abs(q[:, 1]) - .0030 - .0010 * step(.0075, .0065, r), .0008)
        return np.minimum(d, box(md(P), (0, -.001, .029), (.0150, .0030, .0032), .001))
    rib_p = lambda c: dict(col=np.select([(np.abs(md(c.P)[:, 0]) < .0035)[:, None], (np.abs(md(c.P)[:, 0]) < .0085)[:, None]], [np.broadcast_to(hexc("#E9DCC0"), (len(c.P), 3)), np.broadcast_to(hexc("#B8322C"), (len(c.P), 3))], hexc("#2F6E8A")), rough=.7)
    bdp, bdn = front(solid0, -.215, .985)

    def whale(x, z, r, a):
        bd = np.minimum(np.hypot((x + .10) / .55, (z + .06) / .34) - 1, 9)
        bd = np.maximum(bd, -(z + .26))
        tl = np.minimum(np.hypot((x - .50) / .10, (z - .10) / .26) - 1, np.hypot((np.abs(x - .52) - .13) / .16, (z - .36) / .09) - 1)
        sp = np.maximum(np.abs(np.hypot(np.abs(x + .22) - .10, z - .38) - .10) - .035, .36 - z)
        col = mix(np.broadcast_to(hexc("#E6D9B4"), (len(x), 3)), hexc("#2C587F"), step(.05, -.05, np.minimum(bd, tl)))
        col = mix(col, hexc("#3F8CB0"), step(.02, -.02, sp))
        col = mix(col, hexc("#F6EFD9"), step(.09, .05, np.hypot(x + .38, z + .02)))
        return mix(col, hexc("#3F8CB0"), step(.06, .02, np.abs(z + .48 - .05 * np.sin(x * 16))) * (r < .85))
    many(ch, "pocket", [(pocket, lambda c: dict(col=mix(jacket_paint(c)["col"], hexc("#7C8CA4"), stitches(pk_d(c.P) + .006, c.P[:, 0] + c.P[:, 2], .0090, .0011) * .9), rough=.9)), (flask, flask_paint), (ribbon, rib_p), (medal, metal),
                        (lambda P: badge(P, bdp + bdn * F(.004), bdn, .0190), badge_paint(bdp, bdn, .0190, whale))], ((-.245, -.32, .60), (.262, .05, 1.02)), 760, vox=.0028, cast=False, uv=1.3)
    lay = lambda P: jersey(P)
    LN = [(.090, 1.135), (.066, 1.070), (.040, 1.010), (.014, .965)]
    lan = curve(on_front(lay, LN + [(-x + .006, z) for x, z in LN[::-1]], .006), 3)
    wp = lan[int(np.argmin(lan[:, 2]))] + A(0, -.006, -.012)
    whistle = lambda P: (lambda q: np.minimum(np.minimum(cone(q, (-.030, 0, .004), (.012, 0, -.002), .0036, .0044), sphere(q, (.018, 0, -.008), .0092)), box(q, (-.004, 0, -.008), (.016, .0014, .0065), .0010)))(P - wp)
    many(ch, "whistle", [(lambda P: cord(P, lan, .0036, .0085), lambda c: dict(col=hexc("#CDBE98") * (.7 + .4 * vnoise(c.P, 420, 2))[:, None], rough=.9)), (whistle, lambda c: metal(c, hexc("#B98F45"), hexc("#5A4018"), hexc("#EBD08C"), 4, .3))],
         ((-.11, -.28, .925), (.11, -.02, 1.15)), 620, vox=.0026, cast=False, hide=False, uv=1.2)

    # ---- trousers and boots
    PT = [((.145, .395), [(-.040, -.040), (.044, -.036), (.036, .044), (-.044, .038)], "#4C6078", "#D9CFA8", "plain"), ((-.150, .300), [(-.030, -.032), (.034, -.026), (.030, .032), (-.034, .028)], "#7A3A2A", "#D9B98A", "stripe")]
    canvas = lambda c, u, al: mix(hexc("#6C6046") * (.78 + .34 * fbm(c.P, (12, 12, 7), 3, 4) + .10 * twill(u, al, .0046))[:, None], hexc("#A89A74"), np.clip(c.edge, 0, 1) * .4)
    tp = slacks_paint(b, canvas, hexc("#2E2718"), .150, hexc("#C2B48A"), hexc("#5E4A32"), .55)

    def pants_paint(c):
        o = tp(c)
        P = c.P
        col = patch_over(P, o["col"], np.where((P[:, 1] < .08)[:, None], P[:, [0, 2]], F(9)), PT, THREAD, hexc("#2E2718"))
        sp = step(.64, .72, vnoise(P, 26, 14)) * step(.58, .30, P[:, 2])
        return dict(col=mix(mix(col, hexc("#4A3A24"), sp * .45), hexc("#C9C4AE"), salt(P) * .35), rough=.9)
    ch.add(Part("trousers", slacks(b, .010, .150, .64, 9, ragged=.018), ((-.31, -.26, .12), (.31, .34, .66)), pants_paint, 1400,
                lambda P: slacks_detail(b, P, 4) + .0003 * twill(P[:, 0], P[:, 2], .0046) + patch_h(np.where((P[:, 1] < .08)[:, None], P[:, [0, 2]], F(9)), PT), None, .0060, smooth=4, uv=.85))
    fine_shoes(ch, hexc("#3E2C20"), hexc("#A07E58"), lace=lambda P: np.where((P[:, 0] > 0)[:, None], hexc("#B39A6A"), hexc("#7A2E24")), wear=1.0, mud=.45, thread=hexc("#B08E5E"), seed=8,
               extra=lambda P, q, col, on: mix(col, hexc("#C9C2AE"), on * np.clip(bell(q[:, 2] + .02 * vnoise(P, 30, 3), .086, .0035) + bell(q[:, 2] + .02 * vnoise(P, 30, 3), .072, .0025) * .6, 0, 1) * step(.35, .65, vnoise(P, 24, 6)) * .42))
    many(ch, "tankard", [(tank, tank_paint), (hoops, lambda c: (lambda m: dict(col=mix(m["col"], hexc("#7A4A26"), step(.55, .75, fbm(c.P, 60, 3, 7)) * .6), rough=m["rough"], metal=m["metal"]))(metal(c, hexc("#A07C3C"), hexc("#4A3818"), hexc("#E8CB84"), 3, .36))),
                         (grip_, lambda c: dict(col=wood(c, hexc("#70451F"), 1, 5), rough=.5)), (foam, foam_paint)],
         ((M[0] - .075, M[1] - .12, M[2] - .080), (M[0] + .135, M[1] + .09, M[2] + .075)), 2000, "RightHand", .0028, cast=False, hide=False, uv=1.4)
    w0, m1 = J["LeftHand"], J["LeftHandMiddle1"]

    def tattoo(c, r):  # a faded anchor on the back of the left hand
        P = c.P
        x, z = (P[:, 0] - float(w0[0] + (m1[0] - w0[0]) * .52)) / .030, -(P[:, 1] - float((w0[1] + m1[1]) / 2)) / .030
        on = (P[:, 0] > 0) * step(.2, .5, c.S[:, 2])
        d = anchor2(x, z)
        rope_ = np.abs(x - .20 * np.sin(z * 6.5)) - .035 + 9 * (np.abs(z) > .62)
        ink = np.maximum(step(.05, -.03, d), step(.03, -.01, rope_) * .7) * (.55 + .35 * vnoise(P, 420, 3))
        col = mix(r["col"], hexc("#2C4A5C"), ink * on * .85)
        sc_ = np.hypot(P[:, 0] + float(w0[0]) + .055, (P[:, 1] - .085) * .4)
        return dict(col=mix(col, SK * A(1.12, .98, .94), step(.0024, .0012, sc_) * (P[:, 0] < 0) * step(.2, .5, c.S[:, 2]) * .6), rough=r["rough"])
    hands(ch, SK, hairy=.10, puff=.0030, tris=3300, root=.465, extra=tattoo)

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
    ch = CutCharacter("Trader_BlackMarket")
    CutCharacter.bulbs = []
    J = ch.J
    SK = hexc("#C08A66")
    COAT, COAT_LT, COAT_DK = hexc("#7A6432"), hexc("#B59B5C"), hexc("#3A2D14")
    LINING, SCARF, HAT, THREAD = hexc("#74203A"), hexc("#A8322C"), hexc("#3A4634"), hexc("#D3BC82")
    gold, silver, copper = (GOLD, GOLD_DK, GOLD_LT), (hexc("#A9B0B6"), hexc("#4E555C"), hexc("#EEF3F6")), (hexc("#B4683E"), hexc("#5A2C18"), hexc("#EBA87C"))
    b = body(ch, belly=((0, .045, .830), (.160, .125, .190)), chest=((0, .090, 1.0), (.180, .128, .170)), hips=((0, .085, .665), (.186, .142, .130)),
             sh=(.080, .074), slope=(.080, .064), neck=.066, leg=(.104, .084, .076))
    SR = (.090, .090, .083, .075, .079, .075, .069)
    G = garment(b, hole=(.205, .28, 1.10, .955), front_r=[(.6, .2), (1.1, .2)], side=(72, 126))

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .05)
    PULL_F = [([(-.235, .960), (-.200, .990), (-.165, 1.040)], .012, .0070), ([(-.240, .945), (-.205, .925), (-.160, .915)], .012, .0060), ([(-.075, .775), (-.130, .750), (-.190, .690)], .013, .0065),
              ([(-.060, .772), (-.085, .700), (-.100, .610)], .012, .0060), ([(-.090, .828), (-.140, .860), (-.200, .875)], .012, .0055), ([(-.110, .826), (-.150, .905), (-.165, .960)], .011, .0045)]
    PULL_B = [([(.225, .960), (.170, .985), (.090, .970)], .013, .0085), ([(-.225, .955), (-.160, .970), (-.080, .950)], .013, .0085), ([(.200, .830), (.120, .850), (.030, .835)], .012, .0070), ([(-.200, .835), (-.110, .862), (-.040, .850)], .012, .0065),
              ([(.030, .775), (.070, .700), (.085, .600)], .013, .0070), ([(-.040, .775), (-.075, .690), (-.100, .590)], .013, .0070), ([(.130, .775), (.160, .690), (.180, .620)], .012, .0060), ([(-.140, .775), (-.165, .700), (-.175, .610)], .012, .0060)]

    def solid0(P):
        """Closed coat, widening to the hem."""
        q, z = mx(P), P[:, 2]
        k = .085 * step(.72, .34, z)
        an = np.arctan2(P[:, 0], P[:, 1] - .07)
        skirt = smax(np.hypot(q[:, 0] / 1.12, (P[:, 1] - .075) / .92) - (.186 + k + .012 * np.sin(an * 9 + 1.5 * vnoise(P, 6, 4)) * step(.75, .45, z)), z - .80, .06)
        d = smin(smin(skin_(P) - F(.022), skirt, .06), smax(b.legs(P) - F(.026), .54 - z, .06), .06)       # room for the trousers
        d = smin(d, b.arms(P, SR, None, .0060, 9) - F(.004), .045)
        return d + .011 * bell(z, .800, .022) * step(.26, .20, q[:, 0])                           # belt line

    def solid(P):
        free = step(.450, .428, np.where(P[:, 0] > 0, P[:, 0], 0))                                 # the left forearm is full of watches
        return solid0(P) - pulls(P, PULL_F) - pulls(P, PULL_B, True) - sleeve_folds(b, P, 1.05, 41, .545) * free

    # ---- the left front stands open: hinge line near the side seam, lining to the middle
    S, E_ = A(.176, -.040), A(.300, -.190)
    UD = (E_ - S) / F(math.hypot(*(E_ - S)))
    UN = A(-UD[1] * -1, -UD[0])                                                                   # to the lining side (x-, y-)
    UN = UN if UN[0] < 0 else -UN
    UL = float(math.hypot(*(E_ - S)))

    def flap_uv(P):
        q = P[:, :2] - S
        u, w = q @ UD, q @ UN
        return u, w - .020 * np.sin(np.clip(u / UL, 0, 1) * math.pi) + .0035 * np.sin(u * 60 + 5 * P[:, 2]) * step(1.0, .7, P[:, 2])

    ztop = lambda u: 1.150 - .10 * np.clip(u / UL, 0, 1.2) ** 1.5
    zbot = lambda u: .36 + .01 * np.sin(u * 40)

    def flap(P):
        u, w = flap_uv(P)
        d = smax(np.abs(w) - .0068, np.maximum(u - UL, -.035 - u), .006)
        return smax(d, np.maximum(P[:, 2] - ztop(u), zbot(u) - P[:, 2]), .008)

    def surf(u, z, h=.0068):
        """A point on the flap: h > 0 above the lining, h < 0 outside."""
        w = h + .020 * math.sin(min(max(u / UL, 0), 1) * math.pi) - .0035 * math.sin(u * 60 + 5 * z) * float(step(1.0, .7, np.array([z], F))[0])
        return A(S[0] + UD[0] * u + UN[0] * w, S[1] + UD[1] * u + UN[1] * w, z)

    def fbase(u, z, side=1, deg=0):
        t = surf(u + .012, z) - surf(u - .012, z)
        n = A(t[1], -t[0], 0)
        n = n if n[0] * UN[0] + n[1] * UN[1] > 0 else -n
        return basis(n * F(side)) @ rotm(0, deg, 0)

    edge_x = lambda z: -.030 - .055 * step(1.02, 1.20, z)

    def hem_z(P):
        a = np.arctan2(P[:, 0], -(P[:, 1] - .07))
        return .345 + .010 * (vnoise(np.stack([a * 8, a * 0, a * 0], 1), 1., 5) - .5) + .026 * bell(a, -2.3, .05) + .018 * bell(a, -.75, .04)

    def coat(P):
        x, z = P[:, 0], P[:, 2]
        d = solid(P)
        cut = np.maximum(np.maximum(edge_x(z) - x, x - .178), P[:, 1] - .030)      # the open front
        d = smax(d, -cut, .006)
        d = smax(d, -cone(P, (0, .09, 1.15), (0, .04, 1.42), .092, .135), .008)
        d = smax(smax(d, hem_z(P) - z, .006), mx(P)[:, 0] - .550, .008)
        d = smax(d, -np.maximum(b.arms(P, tuple(r - .012 for r in SR)), .505 - mx(P)[:, 0]), .003)
        inner = np.maximum(smin(skin_(P), b.legs(P), .06) - F(.010), .75 - z)
        return np.maximum(np.maximum(d, -inner), -np.where(z < .76, solid0(P) + F(.012), 9))

    LAP = [(-.020, .860), (-.030, 1.00), (-.085, 1.175), (-.112, 1.205), (-.182, 1.170), (-.160, 1.120), (-.222, 1.105), (-.165, .985), (-.075, .880)]
    lap_d = lambda P: np.maximum(polygon(P[:, [0, 2]], LAP), P[:, 1] - .05)
    lapel = sheet(solid, lap_d, .0125, .0070)

    def colr_e(P):
        q = P - A(0, .075, 1.195)
        return smax(np.abs(q[:, 2] - .020) - .058 + .55 * step(.0, -.12, q[:, 1]) * .06, -q[:, 1] - .035, .008)

    def collar(P):  # turned up behind the neck
        q = P - A(0, .075, 1.195)
        r = np.hypot(q[:, 0] / 1.02, q[:, 1])
        a = np.arctan2(q[:, 0], q[:, 1])
        d = np.abs(r - .128 - .34 * np.clip(q[:, 2], -.05, .12) - .004 * np.sin(a * 4 + .8) * step(0, .06, q[:, 2])) - .0072
        return smax(d, colr_e(P), .006)

    # ---- cut of a trench coat: storm flap, cape on the back, shoulder straps, pocket flap, belt with loops and a loose end
    ST = [(-.095, 1.150), (-.215, 1.150), (-.246, 1.060), (-.236, .985), (-.196, .962), (-.130, .985), (-.090, 1.02)]
    st_d = lambda P: np.maximum(polygon(P[:, [0, 2]], ST), P[:, 1] - .07)
    cape_d = lambda P: np.maximum(np.maximum(.985 + .022 * np.cos(P[:, 0] * 30) - P[:, 2], np.abs(P[:, 0]) - .212 + .20 * (P[:, 2] - 1.0)), np.maximum(.125 - P[:, 1], P[:, 2] - 1.155))
    PFL = [(-.232, .716), (-.122, .704), (-.120, .660), (-.172, .642), (-.232, .668)]
    pf_d = lambda P: np.maximum(polygon(P[:, [0, 2]], PFL), P[:, 1] - .06)

    def ep_d(P):
        x, y = np.abs(P[:, 0]), P[:, 1] - .092
        return np.maximum(np.maximum(np.maximum(np.abs(y) - .0215, x - .232), np.maximum((.118 - x), (.118 + .5 * np.abs(y) - x) * .9)), 1.06 - P[:, 2])
    flaps = [(sheet(solid, st_d, .0065, .0050, .003), st_d), (sheet(solid, cape_d, .0095, .0055, .004), cape_d), (sheet(solid, pf_d, .0080, .0052, .003), pf_d), (sheet(solid, ep_d, .0085, .0050, .003), ep_d)]
    ang = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - .075))
    gap = lambda P: np.where((P[:, 1] < .03) & (P[:, 0] > -.026) & (P[:, 0] < .172), .02, -9)
    belt = lambda P: np.maximum(smax(np.abs(solid(P) - F(.0065)) - F(.0060), np.abs(P[:, 2] - .800 + .004 * np.sin(ang(P) * 3)) - .0215, .003), gap(P))
    TAIL = [(-.104, .790), (-.066, .790), (-.072, .660), (-.091, .632), (-.112, .660)]
    tail_d = lambda P: np.maximum(polygon(P[:, [0, 2]], TAIL), P[:, 1] - .02)
    tail = sheet(solid0, tail_d, .0235, .0042, .003)
    LO = (-1.25, -2.05, 1.75, 2.45, -2.75)
    loops_d = lambda P: np.maximum(np.min([np.abs(((ang(P) - a + math.pi) % TAU) - math.pi) for a in LO], 0) * .20 - .0085, np.abs(P[:, 2] - .800) - .034)
    bloops = sheet(solid, loops_d, .0170, .0042, .003)
    bk = front(solid, -.085, .800)
    BB = basis(bk[1])
    bq = lambda P: (P - bk[0] - bk[1] * F(.0165)) @ BB

    def buckle(P):
        q = bq(P)
        fr = smax(box(q, (0, 0, 0), (.0265, .0052, .0320), .005), -box(q, (0, 0, 0), (.0165, .02, .0215), .003), .002)
        return np.minimum(fr, cone(q, (.019, -.001, 0), (-.022, .0055, 0), .0036, .0028))
    eyes = [(-.150, .800), (-.176, .800), (-.202, .800), (-.090, .735), (-.091, .705), (-.091, .675)]

    def big_button(P, c, n, r=.0155):
        """Horn button with a leather shank."""
        q = (P - A(*c)) @ basis(n)
        rr = np.hypot(q[:, 0], q[:, 2]) / F(r)
        ho = np.hypot(np.abs(q[:, 0]) / r - .24, np.abs(q[:, 2]) / r - .24)
        th = step(.11, .06, np.abs(np.abs(q[:, 0]) / r - np.abs(q[:, 2]) / r)) * step(.44, .36, rr)
        return smax((rr - 1) * F(r), np.abs(q[:, 1]) - .0034 - .0014 * step(.62, .80, rr) + .0016 * step(.15, .10, ho) - .0012 * th, .0014)

    def horn(c):
        col = mix(hexc("#4A3220"), hexc("#A87B48"), step(.35, .75, fbm(c.P, (60, 60, 26), 3, 4)))
        return dict(col=mix(col, hexc("#D9B582"), np.clip(c.edge, 0, 1) * .35), rough=.32)

    def coat_cloth(c, seed=1):
        P = c.P
        gab = np.sin((P[:, 0] + P[:, 1] + P[:, 2] * 1.7) * F(TAU / .0052))                          # gabardine, steep twill
        col = cloth(c, COAT, COAT_LT, COAT_DK, seed, 1.0) * (1 + .05 * gab)[:, None]
        col = mix(col, COAT_DK, step(.55, .8, fbm(P, 7, 3, 21)) * .34)
        return mix(col, COAT_LT, np.clip(c.edge, 0, 1) * .30)

    def finish(c, col, more=0.):
        P, z = c.P, c.P[:, 2]
        mud = step(.54, .36, z) * (.35 + .8 * vnoise(P, 22, 6)) * (z < .9)
        sp = step(.80, .87, vnoise(P, 75, 16)) * step(.66, .40, z)                                   # splashed
        col = mix(col, hexc("#4A3824"), sp * .55)
        oil = step(.66, .72, vnoise(P, 13, 27)) * .22                                                   # old stains
        return grime(mix(col, COAT_DK, oil), c, .11 + mud + more, hexc("#5A4630"))

    ub_ = lambda P: np.stack([ang(P) * F(.235), P[:, 2]], 1)
    uf = lambda P: np.where(((P[:, 1] < .10) & (P[:, 0] < .0) & (P[:, 0] > -.32) & (P[:, 2] < .95))[:, None], ub_(P), F(9))
    PF = [((-.225, .515), [(-.042, -.044), (.044, -.036), (.038, .046), (-.046, .038)], "#5A6A4A", "#C9B98A", "check")]
    ur = lambda P: np.where(((P[:, 1] > .10) & (np.abs(P[:, 0]) < .3) & (P[:, 2] < .95))[:, None], np.stack([P[:, 0], P[:, 2]], 1), F(9))
    PR = [((.100, .560), [(-.044, -.040), (.040, -.048), (.048, .040), (-.038, .046)], "#7A3A2C", "#D9A860", "dots"), ((-.120, .450), [(-.034, -.034), (.038, -.030), (.032, .036), (-.038, .030)], "#4C5E70", "#B9B08A", "stripe")]
    ue = lambda P: np.stack([np.abs(P[:, 0] + .400), np.where((P[:, 2] > .9) & (P[:, 0] < -.3), (((arm_a(b, P) - 2.0) + math.pi) % TAU - math.pi) * .080, 9)], 1).astype(F)
    PE = [((0, 0), [(-.046, -.038), (.042, -.042), (.046, .038), (-.040, .042)], "#5A3E24", "#8A6A4C", "plain")]

    def edges(P):
        """Distance to the hems that get a row of stitching: front edge, hem, cuffs."""
        x, z = P[:, 0], P[:, 2]
        fe = np.where((P[:, 1] < .03) & (z < 1.0) & (x < 0), edge_x(z) - x, 9)
        he = np.where(z < .5, z - hem_z(P), 9)
        cu = np.where((z > .9) & (np.abs(x) > .4), .550 - np.abs(x), 9)
        k = np.argmin(np.stack([fe, he, cu], 1), 1)
        i = np.arange(len(P))
        return np.stack([fe, he, cu], 1)[i, k], np.stack([z, ang(P) * .24, arm_a(b, P) * .08], 1)[i, k]

    def coat_paint(c):
        P, z = c.P, c.P[:, 2]
        col = coat_cloth(c)
        ins = step(-.004, -.007, solid(P)) * (z < .78)                                                      # inside of the skirt: plain lining
        d, al = G.seams(P)
        col = mix(col, COAT_DK * .8, bell(d, 0, .0017) * .9)
        col = mix(col, THREAD, stitches(d - .0060, al, .0090, .0011) * .8)
        e, ea = edges(P)
        col = mix(col, THREAD, np.maximum(stitches(e - .011, ea, .0090, .0011), stitches(e - .017, ea + .004, .0090, .0011) * (e < .03)) * .8)
        vt = np.where((P[:, 1] > .1) & (z < .600), np.abs(P[:, 0]), 9)
        col = mix(col, COAT_DK * .5, bell(vt, 0, .0028) * .9)                                            # back vent
        bx = np.abs(np.maximum(np.abs(P[:, 0]), np.abs(z - .612)) - .014)
        col = mix(col, THREAD, step(.0016, .0009, np.where((P[:, 1] > .1), bx, 9)) * .8)
        fray = step(.009, .001, e) * step(.40, .65, .5 + .5 * np.sin(ea * F(TAU / .0036))) * (z < .5)
        col = mix(col, COAT_LT * 1.15, fray * .7)
        for u_, it in ((uf(P), PF), (ur(P), PR), (ue(P), PE)):
            col = patch_over(P, col, u_, it, hexc("#E6D6A8"), COAT_DK)
        col = mix(col, LINING * (.62 + .3 * fbm(P, (20, 20, 8), 3, 6))[:, None], ins)
        return dict(col=finish(c, col), rough=.9 - .3 * ins)

    def coat_relief(P):
        return .0005 * np.sin((P[:, 0] + P[:, 1] + P[:, 2] * 1.7) * F(TAU / .0052)) + .0010 * (fbm(P, 45, 3, 5) - .5)

    def coat_detail(P):
        d, al = G.seams(P)
        e, ea = edges(P)
        h = coat_relief(P) + seam_h(d, al, .0017) - .0010 * bell(e, .014, .0045) + .0008 * bell(e, .004, .004)
        h = h - .0030 * bell(np.where((P[:, 1] > .1) & (P[:, 2] < .600), P[:, 0], 9), 0, .0022) + .0016 * ((P[:, 1] > .1) & (P[:, 2] < .600)) * step(-.001, .001, P[:, 0]) * step(.05, .0, P[:, 0])
        return h + patch_h(uf(P), PF) + patch_h(ur(P), PR) + patch_h(ue(P), PE)

    def flap_edge_paint(region, along=None, two=False):
        def f_(c):
            P = c.P
            d = region(P)
            al = P[:, 0] + P[:, 2] * .8 + P[:, 1] * .3 if along is None else along(P)
            col = mix(coat_cloth(c, 3), THREAD, np.maximum(stitches(d + .0062, al, .0088, .0011), stitches(d + .0120, al + .004, .0088, .0011) * two) * .85)
            return dict(col=finish(c, col), rough=.9)
        return f_

    def flaps_relief(P):
        return coat_relief(P) - .0010 * bell(np.min([d(P) for _, d in flaps], 0), -.0062, .0024)

    def lap_paint(c):
        P = c.P
        o = flap_edge_paint(lap_d, two=True)(c)
        k = np.maximum(np.abs((P[:, 0] + .172) * .5 - (P[:, 2] - 1.085) * .87) - .0018, np.abs((P[:, 0] + .172) * .87 + (P[:, 2] - 1.085) * .5) - .012)
        return dict(col=mix(o["col"], mix(COAT_DK * .5, THREAD, step(0, .0014, k)), step(.0034, .0020, k)), rough=.9)

    def col_paint(c):
        P = c.P
        q = P - A(0, .075, 1.195)
        a = np.arctan2(q[:, 0], q[:, 1])
        col = coat_cloth(c, 4)
        d = colr_e(P)
        for i in range(3):
            col = mix(col, THREAD, stitches(d + .0065 + .0075 * i, a * .14 + .003 * i, .0088, .0011) * .8)
        return dict(col=finish(c, col, .05), rough=.9)

    # ---- the open side: quilted lining, facing, buttons and pocket outside
    def rim_(P, u):
        return np.maximum(np.maximum(u - UL, P[:, 2] - ztop(u)), zbot(u) - P[:, 2])

    def quilt(u, z):
        a, d_ = (u / .034 + z / .042) % 1 - .5, (u / .034 - z / .042) % 1 - .5
        return a, d_, np.minimum(.5 - np.abs(a), .5 - np.abs(d_))

    def flap_paint(c):
        P = c.P
        u, w = flap_uv(P)
        z = P[:, 2]
        rim = rim_(P, u)
        out = mix(coat_cloth(c), THREAD, np.maximum(stitches(rim + .011, z + u, .0090, .0011), stitches(rim + .017, z + u + .004, .0090, .0011)) * .8)
        out = finish(c, out)
        a, d_, ql = quilt(u, z)
        sheen = .82 + .36 * step(.2, .8, vnoise(P, (30, 30, 10), 4))
        lin = mix(LINING, hexc("#B0455E"), step(.10, .42, ql) * .55) * sheen[:, None]
        lin = mix(lin, hexc("#2E0A16"), bell(ql, 0, .035) * .8)
        r = np.hypot(a, d_)
        t = np.arctan2(a, d_)
        lin = mix(lin, hexc("#E0A860"), step(.03, -.02, r - .10 - .07 * np.abs(np.cos(2 * t))) * .75)                      # small woven flowers
        lin = mix(lin, hexc("#C98A4A"), stitches(np.minimum(np.abs(ql), 9) * .026, z + u, .0070, .0008) * .5)
        fac = step(-.022, -.020, rim)
        lin = mix(lin, mix(coat_cloth(c, 6), COAT_DK, .12), fac)
        lin = mix(lin, COAT_DK, bell(rim, -.0215, .0016) * .8)
        lin = mix(lin, THREAD, np.maximum(stitches(rim + .0175, z + u, .0090, .0011), stitches(rim + .009, z + u, .0090, .0011)) * .8)
        inn = step(-.001, .002, w)
        return dict(col=mix(out, lin, inn), rough=np.where(w > 0, .90 - .42 * (1 - fac), .9).astype(F))

    def flap_detail(P):
        u, w = flap_uv(P)
        rim = rim_(P, u)
        _, _, ql = quilt(u, P[:, 2])
        fac = step(-.022, -.020, rim)
        inn = .0026 * np.sqrt(np.clip(ql * 2, 0, 1)) * (1 - fac) + fac * (.0016 + coat_relief(P) - .0010 * bell(rim, -.0175, .0024))
        return np.where(w > 0, inn, coat_relief(P) - .0010 * bell(rim, -.014, .0045)).astype(F)

    def hinge(V, W, idx):
        k = step(.0, .055, flap_uv(V)[0])[:, None]
        T = np.zeros_like(W)
        T[:, idx["LeftShoulder"]] = 1
        return W * (1 - k) + T * k

    # ---- goods on the lining, all different, held by tapes, pins and strings; some with a price tag
    goods = []
    HANDS = random.Random(4)
    ext = lambda d2, y, h, k=.0010: smax(d2, np.abs(y) - h, k)
    plain = lambda cs: (lambda c: metal(c, *cs))

    def at(u, z, deg=0, h=.0):
        c0, B = surf(u, z, .0068 + h), fbase(u, z, 1, deg)
        return c0, B, (lambda P: (P - c0) @ B)

    def wrist(u, z, r, cs, face_, strap, deg=0, square=False, lift=.0105):
        c0, B, L = at(u, z, deg, lift)
        h1, h2 = HANDS.uniform(0, TAU), HANDS.uniform(0, TAU)

        def case(P):
            q = L(P)
            rr = np.hypot(q[:, 0], q[:, 2])
            d = smax((np.maximum(np.abs(q[:, 0]), np.abs(q[:, 2]) * .92) - r * .90) if square else rr - r, np.abs(q[:, 1]) - .0056 - .0014 * step(.80, .86, rr / r) + .0010 * (rr < .8 * r), .0018)
            lug = box(np.stack([np.abs(q[:, 0]) - r * .52, q[:, 1] + .001, np.abs(q[:, 2]) - r * .98], 1), (0, 0, 0), (.0026, .0036, .0055), .0015)
            return np.minimum(np.minimum(d, lug), cone(q, (r - .001, 0, 0), (r + .0055, 0, 0), .0034, .0034))

        def band(P):
            q = L(P)
            t = np.abs(q[:, 2]) / .043
            w = r * (.60 - .10 * np.clip(t, 0, 1))
            if strap is None:                                                        # bracelet of links
                g = np.abs(((q[:, 2] / .0066) % 1) - .5) * 2
                return np.maximum(smax(np.abs(q[:, 0]) - w + .0010 * step(.72, .92, g), np.abs(q[:, 1] + .0048) - .0032 + .0014 * step(.72, .92, g), .001), np.abs(q[:, 2]) - .043)
            return smax(smax(np.abs(q[:, 0]) - w, np.abs(q[:, 1] + .0052) - .0028, .001), np.where(q[:, 2] < 0, -q[:, 2] - .046 + .35 * np.abs(q[:, 0]), q[:, 2] - .040), .001)

        def band_p(c):
            if strap is None:
                q = L(c.P)
                m = metal(c, *cs)
                return dict(m, col=mix(m["col"], cs[1] * .6, step(.72, .92, np.abs(((q[:, 2] / .0066) % 1) - .5) * 2) * .8 + step(.0012, .0004, np.abs(np.abs(q[:, 0]) - r * .22)) * .7))
            q = L(c.P)
            s = hexc(strap)
            col = mix(leather(c, s, np.minimum(s * 2.4, 1), 3), hexc("#E8D3A0"), stitches(np.abs(q[:, 0]) - r * .44, q[:, 2], .0048, .0007) * .9)
            ho = np.where(q[:, 2] < -r, np.hypot(q[:, 0], ((q[:, 2] / .0062) % 1 - .5) * .0062), 9)
            return dict(col=mix(col, F(.02), step(.0014, .0009, ho)), rough=.55)

        goods.append((case, dial(c0, B, r, cs, face_, h1, h2, sub=r > .0195)))
        goods.append((band, band_p))

    def pocket_w(u, z, r, cs, face_, deg=0):
        c0, B, L = at(u, z, deg, .0095)

        def f_(P):
            q = L(P)
            rr = np.hypot(q[:, 0], q[:, 2])
            a = np.arctan2(q[:, 0], q[:, 2])
            d = smax(rr - r - .0005 * np.sin(a * 40), np.abs(q[:, 1]) - .0060 - .0016 * step(.80, .86, rr / r), .0022)
            d = np.minimum(d, cone(q, (0, 0, r), (0, 0, r + .008), .0040, .0046))
            return np.minimum(d, np.maximum(np.abs(np.hypot(q[:, 0], q[:, 2] - r - .0135) - .0082) - .0018, np.abs(q[:, 1]) - .0020))
        goods.append((f_, dial(c0, B, r, cs, face_, HANDS.uniform(0, TAU), HANDS.uniform(0, TAU), sub=True)))
        pin = surf(u - .012, z + r + .038, .0095)
        C = curve([pin, surf(u + .030, z + r + .016, .0105), surf(u + .012, z + r + .002, .0115), c0 + A(*(B @ A(0, .002, r + .0215)))], 4)
        goods.append((lambda P: rope(P, C, .0026, .0062), plain(cs)))
        goods.append((lambda P: sphere(P, pin, .0042), plain(cs)))

    def keys(u, z):
        c0, B, L = at(u, z, 0, .0055)
        goods.append((lambda P: (lambda q: np.hypot(np.hypot(q[:, 0], q[:, 2]) - .0125, q[:, 1]) - .0019)(L(P)), plain(silver)))
        for i, (deg, ln, cs) in enumerate(((-26, .040, gold), (2, .048, copper), (30, .038, silver))):
            R = rotm(0, deg, 0)

            def key(P, R=R, ln=ln, i=i):
                q = (L(P) - A(0, 0, -.0125)) @ R - A(0, .0010 + .0022 * (i - 1), 0)
                x, y_, zz = q[:, 0], q[:, 1], -q[:, 2]
                if i == 1:
                    bow = np.maximum(np.min([np.hypot(x - dx, zz - dz) - .0062 for dx, dz in ((-.0058, .006), (.0058, .006), (0, .0135))], 0), -np.min([np.hypot(x - dx, zz - dz) - .0030 for dx, dz in ((-.0058, .006), (.0058, .006), (0, .0135))], 0))
                else:
                    bow = np.abs(np.hypot(x, (zz - .0075) * (1.0 if i else 1.25)) - .0078) - .0024
                sh = np.maximum(np.abs(x) - .0021, np.abs(zz - ln / 2 - .008) - ln / 2 + .007)
                bit = np.maximum(np.maximum(np.abs(x - .0052) - .0045, np.abs(zz - ln + .0055) - .0060), -np.maximum(np.abs(zz - ln + .0055) - .0014, .0050 - x))
                return ext(np.minimum(np.minimum(bow, sh), bit), y_, .0017, .0008)
            goods.append((key, plain(cs)))

    def cutlery(u, z):
        c0, B, L = at(u, z, 0, .0050)

        def spoon(P):
            q = L(P) @ rotm(0, 9, 0) - A(-.010, 0, 0)
            x, zz = q[:, 0], q[:, 2]
            bowl = (np.hypot(x / .0095, (zz - .026) / .0145) - 1) * .0095
            hd = np.maximum(np.abs(x) - .0020 - .0022 * step(-.010, -.036, zz), np.abs(zz + .010) - .030)
            return np.minimum(ext(bowl, q[:, 1] + .0020 * step(.0, -.006, bowl) - .001, .0018), ext(hd, q[:, 1], .0017))

        def fork(P):
            q = L(P) @ rotm(0, -9, 0) - A(.011, .0036, 0)
            x, zz = q[:, 0], q[:, 2]
            hd = np.maximum(np.abs(x) - .0082 * step(.008, .015, zz) - .0020 - .0020 * step(-.012, -.036, zz), np.abs(zz + .001) - .040)
            sl = np.maximum(np.abs(np.abs(x) - .0036) - .0015, .0185 - zz)
            return ext(np.maximum(hd, -sl), q[:, 1], .0016)
        goods.append((spoon, plain(silver)))
        goods.append((fork, plain(gold)))

    def shades(u, z):
        c0, B, L = at(u, z, -6, .0085)

        def fr(P):
            q = L(P)
            x, zz = np.abs(q[:, 0]) - .0170, q[:, 2]
            le = np.maximum(np.abs(x) - .0125 - .10 * zz, np.abs(zz + .10 * x) - .0100) - .0018
            d = ext(le, q[:, 1] + .0014 * step(-.0024, -.0040, le), .0028)
            d = np.minimum(d, box(q, (0, 0, .0050), (.0060, .0022, .0020), .001))
            return np.minimum(d, box(np.stack([np.abs(q[:, 0]) - .0345, q[:, 1], zz - .0065], 1), (0, 0, 0), (.0040, .0030, .0030), .001))

        def p(c):
            q = L(c.P)
            x, zz = np.abs(q[:, 0]) - .0170, q[:, 2]
            le = np.maximum(np.abs(x) - .0125 - .10 * zz, np.abs(zz + .10 * x) - .0100) - .0018
            ln = step(-.0024, -.0036, le)
            gl = mix(hexc("#1B2B4A"), hexc("#5FA6C9"), step(.010, -.012, zz + .3 * q[:, 0]) * .8)
            gl = mix(gl, A(1, 1, 1), bell(q[:, 0] * .8 - zz - .006 * np.sign(q[:, 0]), .006, .0022) * .55)
            return dict(col=mix(hexc("#C8762C") * (.8 + .5 * vnoise(c.P, 160, 3))[:, None], gl, ln), rough=.14)
        goods.append((fr, p))

    def jewels(u, z):
        c0, B, L = at(u, z, 0, .0045)
        card = lambda P: box(L(P), (0, 0, 0), (.0290, .0035, .0125), .0020)
        goods.append((card, lambda c: (lambda q: dict(col=mix(hexc("#2E2A5C") * (.8 + .4 * vnoise(c.P, 500, 2))[:, None], hexc("#E0B04A"), step(.0012, .0006, np.abs(np.maximum(np.abs(q[:, 0]) - .0262, np.abs(q[:, 2]) - .0098))) * .9), rough=.9))(L(c.P))))
        for i, g in enumerate(("#D8203A", "#1FA864", "#2F7FE0")):
            x = (i - 1) * .0175
            goods.append((lambda P, x=x: (lambda q: np.hypot(np.hypot(q[:, 0] - x, q[:, 2] + .0015) - .0060, q[:, 1] - .0045) - .0016)(L(P)), plain(gold if i != 1 else silver)))

            def gem(P, x=x):
                q = np.abs(L(P) - A(x, .0052, .0068))
                return np.maximum(np.maximum(q.max(1) - .0044, (q[:, 0] + q[:, 2]) * .71 - .0046), (q[:, 1] + np.maximum(q[:, 0], q[:, 2])) * .71 - .0046)
            goods.append((gem, lambda c, g=hexc(g): dict(col=mix(g, np.minimum(g * 1.8 + .25, 1), np.clip(c.edge, 0, 1) * .8 + step(.3, .9, c.S[:, 2]) * .3), rough=.10)))

    def pearls(z):
        C = curve([surf(.050, z, .0105), surf(.075, z - .034, .0110), surf(.106, z - .046, .0110), surf(.138, z - .034, .0110), surf(.156, z, .0105)], 5)
        s = np.concatenate([[0], np.cumsum(np.sqrt((np.diff(C, axis=0) ** 2).sum(1)))])
        k = np.arange(0, s[-1], .0098)
        B_ = [A(*[np.interp(v, s, C[:, j]) for j in range(3)]) for v in k]
        mid = (len(B_) - 1) / 2
        goods.append((lambda P: np.minimum.reduce([sphere(P, p, .0054 - .0016 * abs(i - mid) / mid) for i, p in enumerate(B_)]), lambda c: dict(col=mix(hexc("#D8CDBE"), hexc("#F6E8E0"), step(-.3, .7, c.S[:, 2])), rough=.16)))
        for u in (.050, .156):
            p = surf(u, z + .001, .0095)
            goods.append((lambda P, p=p: sphere(P, p, .0050), plain(gold)))

    def compass(u, z):
        c0, B, L = at(u, z, 0, .0075)
        r = .0205

        def p(c):
            q = L(c.P)
            x, zz = q[:, 0] / r, q[:, 2] / r
            rr, a = np.hypot(x, zz), np.arctan2(x, zz)
            m = metal(c, *copper)
            col = np.broadcast_to(hexc("#EFE3C2"), (len(q), 3)) * 1.
            st = rr - .62 * np.maximum(np.abs(np.cos(2 * a)) ** 6, .55 * np.abs(np.sin(2 * a)) ** 6)
            col = mix(col, hexc("#4C6A7C"), step(.03, -.03, st) * .9)
            col = mix(col, hexc("#2A241C"), step(.035, .02, np.abs(rr - .70)))
            t, n = x * math.sin(.6) + zz * math.cos(.6), x * math.cos(.6) - zz * math.sin(.6)
            nd = np.abs(n) - .11 * np.clip(1 - np.abs(t) / .62, 0, 1)
            col = mix(col, np.where((t > 0)[:, None], hexc("#D02A22"), hexc("#20242C")), step(.02, -.01, nd) * (np.abs(t) < .62))
            k = step(.78, .84, rr)
            return dict(col=mix(col, m["col"], k), rough=.12 + .2 * k, metal=k * .9)

        def f_(P):
            q = L(P)
            rr = np.hypot(q[:, 0], q[:, 2])
            d = smax(rr - r, np.abs(q[:, 1]) - .0062 - .0016 * step(.80, .86, rr / r), .0018)
            return np.minimum(d, np.maximum(np.abs(np.hypot(q[:, 0], q[:, 2] - r - .0060) - .0064) - .0017, np.abs(q[:, 1]) - .0019))
        goods.append((f_, p))

    def harmonica(u, z):
        c0, B, L = at(u, z, 5, .0080)
        f_ = lambda P: (lambda q: np.minimum(smax(box(q, (0, 0, 0), (.0290, .0060, .0100), .0028), -np.maximum(np.maximum(np.abs(((q[:, 0] / .0066) % 1) - .5) * .0066 - .0022, np.abs(np.abs(q[:, 2]) - .0028) - .0019), .0042 - q[:, 1]), .0006), box(q, (0, -.001, 0), (.0305, .0036, .0060), .001)))(L(P))

        def p(c):
            q = L(c.P)
            m = metal(c, *silver)
            hole = np.maximum(np.abs(((q[:, 0] / .0066) % 1) - .5) * .0066 - .0022, np.abs(np.abs(q[:, 2]) - .0028) - .0019)
            red = step(.0060, .0054, np.abs(q[:, 2])) * step(.0275, .0268, np.abs(q[:, 0]))
            col = mix(mix(m["col"], hexc("#B3262A"), red), F(.02), step(.0004, -.0004, hole) * (q[:, 1] > 0) * red)
            return dict(col=col, rough=.28, metal=.85 * (1 - red))
        goods.append((f_, p))

    def tag_on(u, z, deg, scr):
        c0, B, L = at(u, z, deg, .0145)
        f_ = lambda P: (lambda q: np.maximum(ext(np.maximum(np.maximum(np.abs(q[:, 0]) - .0092, np.abs(q[:, 2]) - .0130), (np.abs(q[:, 0]) + q[:, 2]) * .71 - .0118), q[:, 1], .0012, .0004), -np.hypot(q[:, 0], q[:, 2] - .0088) + .0016))(L(P))

        def p(c):
            q = L(c.P)
            x, zz = q[:, 0], q[:, 2]
            col = np.broadcast_to(hexc("#EAD9AC"), (len(q), 3)) * (.9 + .15 * vnoise(c.P, 90, 3))[:, None]
            if scr:                                                                        # crossed-out strokes, a cheaper offer below
                ln = np.where((np.abs(x) < .0058), np.minimum(np.abs(zz - .0010 + .0010 * np.sin(x * 1500)), np.abs(zz - .0010 - .5 * x)), 9)
                l2 = np.where((np.abs(x) < .0050), np.abs(zz + .0065 + .0014 * np.sin(x * 1200)), 9)
                col = mix(mix(col, hexc("#2A2430"), step(.0010, .0005, ln)), hexc("#B8281E"), step(.0011, .0006, l2))
            else:
                st = np.hypot(x, zz + .0025) - .0040 - .0017 * np.cos(5 * np.arctan2(x, zz + .0025))
                col = mix(col, hexc("#B8281E"), step(.0003, -.0003, st))
            return dict(col=col, rough=.85)
        goods.append((f_, p))
        k = c0 + A(*(B @ A(0, 0, .0088)))
        goods.append((lambda P: chain(P, [k, surf(u, z + .024, .0110), surf(u + .003, z + .032, .0080)], [.0009, .0009, .0009]), flat(hexc("#D9CBA2"), .9)))

    face_c = [hexc(x) for x in ("#F4EEDC", "#1E3A5C", "#1F5A42", "#E8D8B0", "#7A1E28")]
    wrist(.045, 1.062, .0185, gold, face_c[0], "#5A1A20", 4)
    wrist(.103, 1.052, .0200, silver, face_c[1], None, -4)
    pocket_w(.150, .985, .0205, gold, face_c[0], 6)
    keys(.050, .998)
    cutlery(.107, .950)
    jewels(.052, .900)
    shades(.128, .876)
    pearls(.838)
    wrist(.040, .800, .0180, silver, face_c[4], "#1C1A1C", -5, True)
    compass(.106, .822)
    wrist(.154, .765, .0185, gold, face_c[2], "#7A4A24", 5, lift=.0165)
    harmonica(.092, .730)
    tag_on(.075, 1.018, 10, True)
    tag_on(.160, .912, -12, False)
    tag_on(.052, .858, 8, True)

    def tapes(P):  # ribbons sewn to the lining
        u, w = flap_uv(P)
        d = np.full(len(P), 9, F)
        for zc, u0, u1 in ((1.086, .020, .121), (.948, .084, .130), (.826, .014, .066), (.791, .134, .175), (.774, .014, .066)):
            d = np.minimum(d, np.maximum(np.abs(P[:, 2] - zc) - .0050, np.abs(u - (u0 + u1) / 2) - (u1 - u0) / 2))
        lift = .0068 + .0078 * step(.0, .010, -(np.minimum(np.abs(u - .045), np.minimum(np.abs(u - .103), np.minimum(np.abs(u - .154), np.abs(u - .040)))) - .020))
        return smax(d, np.abs(w - lift) - .0024, .0008)

    def tape_p(c):
        u, w = flap_uv(c.P)
        rb = .85 + .25 * np.abs(np.sin(u * F(math.pi / .0030)))
        return dict(col=hexc("#D9A441") * rb[:, None], rough=.7)
    goods.append((tapes, tape_p))

    # a patch pocket low on the lining: a rolled map, a pen and a rubber duck look out
    LP = [(.040, .590), (.168, .600), (.164, .480), (.148, .462), (.060, .456), (.044, .470)]

    def lpocket(P):
        u, w = flap_uv(P)
        return smax(polygon(np.stack([u, P[:, 2]], 1), LP), np.abs(w - .0068 - .0050 - .008 * step(.45, .60, P[:, 2]) * np.sin(np.clip((u - .04) / .128, 0, 1) * math.pi)) - .0034, .002)

    def lpocket_p(c):
        u, w = flap_uv(c.P)
        d = polygon(np.stack([u, c.P[:, 2]], 1), LP)
        col = mix(coat_cloth(c, 8), THREAD, np.maximum(stitches(d + .0055, u + c.P[:, 2], .0085, .0011), stitches(d + .0110, u + c.P[:, 2] + .004, .0085, .0011)) * .9)
        return dict(col=mix(col, COAT_DK, bell(c.P[:, 2] - .575, 0, .0016) * .7), rough=.9)
    D0, DB, DL = at(.132, .612, 0, .0130)
    duck = lambda P: (lambda q: smin(sphere(q, (0, 0, .014), .0165), ell(q, (.002, 0, -.018), (.022, .013, .018)), .006))(DL(P))
    duck_b = lambda P: (lambda q: np.minimum(ell(q, (0, .0165, .0115), (.0085, .0085, .0026)), ell(q, (0, .0155, .0082), (.0065, .0070, .0022))))(DL(P))

    def duck_p(c):
        q = DL(c.P)
        ey = np.hypot(np.abs(q[:, 0]) - .0066, q[:, 2] - .0200)
        col = mix(hexc("#F2BE22") * (.92 + .12 * vnoise(c.P, 60, 3))[:, None], F(.02), step(.0032, .0026, ey) * (q[:, 1] > 0))
        return dict(col=mix(col, A(1, 1, 1), step(.0013, .0008, np.hypot(np.abs(q[:, 0]) - .0060, q[:, 2] - .0212)) * (q[:, 1] > 0)), rough=.28)
    M0, MB_, ML = at(.074, .610, -9, .0105)

    def roll_map(P):
        q = ML(P)
        r, a = np.hypot(q[:, 0], q[:, 1]), np.arctan2(q[:, 1], q[:, 0])
        d = smax(r - .0118 - .0012 * a / math.pi, np.abs(q[:, 2]) - .044 + .001 * np.sin(a * 5), .001)
        return np.maximum(d, -np.maximum(r - .0070, .030 - q[:, 2]))

    def map_p(c):
        q = ML(c.P)
        r = np.hypot(q[:, 0], q[:, 1])
        col = mix(hexc("#E3CC94"), hexc("#A9834A"), step(.45, .8, fbm(c.P, 50, 3, 2)) * .6 + step(.036, .044, q[:, 2]) * .4)
        col = mix(col, hexc("#B8281E"), step(.0042, .0034, np.abs(q[:, 2] - .016)))                                                  # red ribbon
        dsh = np.where(q[:, 1] > 0, np.abs(q[:, 2] - .029 - .003 * np.sin(q[:, 0] * 500)), 9)
        return dict(col=mix(mix(col, hexc("#5A3A20"), step(.0011, .0006, dsh) * (np.sin(q[:, 0] * 1800) > -.2)), hexc("#5A4020"), step(.0085, .0070, r) * .8), rough=.85)
    N0, NB, NL = at(.100, .612, 6, .0095)
    pen = lambda P: (lambda q: np.minimum(cone(q, (0, 0, -.03), (0, 0, .028), .0048, .0044), box(q, (0, .0050, .014), (.0014, .0012, .014), .0005)))(NL(P))
    pen_p = lambda c: (lambda q, m: dict(col=mix(hexc("#1E3A5C"), m["col"], np.maximum(step(.0010, .0004, np.abs(np.abs(q[:, 2] - .010) - .016) - .0014), step(.0034, .0040, q[:, 1]) * step(.0020, .0014, np.abs(q[:, 0])))), rough=.22, metal=0.))(NL(c.P), metal(c))
    lgoods = [(lpocket, lpocket_p), (lambda P: np.maximum(duck(P), .585 - P[:, 2]), duck_p), (duck_b, flat(hexc("#E0641C"), .3)), (lambda P: np.maximum(roll_map(P), .583 - P[:, 2]), map_p), (lambda P: np.maximum(pen(P), .585 - P[:, 2]), pen_p)]

    # outside of the open front: row of buttons, pocket flap
    OP = [(.030, .722), (.142, .712), (.142, .666), (.088, .648), (.030, .670)]
    op_d = lambda P: (lambda u: polygon(np.stack([u, P[:, 2]], 1), OP))(flap_uv(P)[0])
    oflap = lambda P: smax(op_d(P), np.abs(flap_uv(P)[1] + .0105) - .0048, .003)
    obt = [(surf(UL - .026, z, -.0068 - .0035), fbase(UL - .026, z, -1)[:, 1]) for z in (.955, .840, .600, .480)] + [(surf(.088, .668, -.0068 - .0120), fbase(.088, .668, -1)[:, 1])]

    # ---- waistcoat and shirt under the coat
    PULL_V = [([(.030, .925), (.080, .935), (.130, .960)], .010, .0040), ([(.030, .865), (.085, .852), (.140, .850)], .010, .0040), ([(.030, .805), (.080, .780), (.130, .770)], .011, .0045)]
    ub = lambda P: skin_(P) - F(.007) - pulls(P, PULL_V)
    vest = lambda P: smax(np.maximum(np.maximum(ub(P), P[:, 1] - .07), np.maximum(.60 - P[:, 2], P[:, 2] - 1.13)), -cone(P, (0, -.2, 1.19), (0, .1, 1.19), .095, .095), .004)
    bt = [(front(ub, .035, z)[0] + A(0, -.0025, 0), front(lambda P: skin_(P) - F(.007), .035, z)[1]) for z in (1.045, .985, .925, .865, .805, .745)]
    WP = [(.078, .905), (.142, .915), (.143, .899), (.079, .889)]
    wp_d = poly_xz(WP, .05, False)
    welt = sheet(ub, wp_d, .0085, .0060, .002)
    vk = front(ub, .108, .912)
    VB = basis(vk[1])
    cards = [((-.012, .0070, .012), 14, 0), ((.010, .0102, .010), -10, 1)]
    card_q = lambda P, k: ((P - vk[0]) @ VB - A(*cards[k][0])) @ rotm(0, cards[k][1], 0)
    card = lambda P, k: np.maximum(box(card_q(P, k), (0, 0, 0), (.0165, .0019, .0240), .0010), .902 - P[:, 2])

    def card_p(k):
        def f_(c):
            q = card_q(c.P, k)
            x, z = q[:, 0], q[:, 2] - .006
            hrt = np.minimum(np.hypot(np.abs(x) - .0032, z - .0020) - .0036, np.maximum((np.abs(x) + np.abs(z - .0010)) * .71 - .0053, z - .002))
            spd = np.minimum(np.minimum(np.hypot(np.abs(x) - .0032, z + .0012) - .0034, np.maximum((np.abs(x) + np.abs(z)) * .71 - .0050, -z - .001)), np.maximum(np.abs(x) - .0010, np.abs(z + .0050) - .0028))
            col = mix(hexc("#EFE6D0"), hexc("#C0262A") if k else hexc("#1C1A1E"), step(.0003, -.0003, hrt if k else spd))
            s_ = np.hypot(np.abs(x) - .0118, z - .0125) - .0018
            return dict(col=mix(col, hexc("#C0262A") if k else hexc("#1C1A1E"), step(.0003, -.0003, s_)), rough=.5)
        return f_

    def vest_p(c):
        P = c.P
        ck = np.maximum(step(.07, .04, np.abs((P[:, 0] / .030) % 1 - .5)), step(.07, .04, np.abs((P[:, 2] / .030) % 1 - .5)))
        c2 = np.maximum(step(.05, .03, np.abs((P[:, 0] / .030 + .28) % 1 - .5)), step(.05, .03, np.abs((P[:, 2] / .030 + .28) % 1 - .5)))
        tw = twill(P[:, 0], P[:, 2], .0044)
        col = cloth(c, hexc("#4E443B"), hexc("#7E7060"), hexc("#231C17"), 5) * (1 + .12 * tw)[:, None]
        col = mix(mix(col, hexc("#C8963C"), ck * (.42 + .16 * tw)), hexc("#8A3A2C"), c2 * .45)
        col = mix(col, hexc("#17120E"), step(.0028, .0010, np.abs(P[:, 0] - .016)) * .85)
        col = mix(col, hexc("#C9B48A"), stitches(P[:, 0] - .022, P[:, 2], .0080, .0010) * .8)
        for p, _ in bt:
            col = mix(col, hexc("#17120E"), step(.0020, .0008, np.maximum(np.abs(P[:, 0] - .024) - .011, np.abs(P[:, 2] - float(p[2])) - .0010)) * .8)
        return dict(col=grime(col, c, np.full(len(P), .06, F)), rough=.85)

    # ---- head: narrow, long nose under the scarf, one brow up, eyes to the side
    def head_extra(P, q, d):
        for x0, x1, z0, h in ((.012, .120, 1.608, .0024), (.020, .105, 1.626, .0020)):                         # raised brow, lined forehead
            m_ = (q[:, 0] - x0) / (x1 - x0)
            d = d - h * bell(P[:, 2], z0 + .006 * np.sin(np.clip(m_, 0, 1) * math.pi) + .003 * np.sin(P[:, 0] * 60), .0030) * step(-.1, .2, m_) * step(1.1, .8, m_) * step(0, -.08, P[:, 1])
        for i, a in enumerate((-14, 6, 26)):                                                                    # crow's feet
            t = math.radians(a)
            u = (q[:, 0] - .118) * math.cos(t) + (P[:, 2] - 1.508) * math.sin(t)
            v = -(q[:, 0] - .118) * math.sin(t) + (P[:, 2] - 1.508) * math.cos(t)
            d = d + .0016 * bell(v, 0, .0018) * step(0, .008, u) * step(.036, .020, u)
        return d
    f = face(skull=((0, .018, 1.565), (.170, .186, .186)), jaw=((0, -.014, 1.410), (.146, .148, .128)), cheek=((.096, -.124, 1.450), (.048, .046, .040)), eye=(.0670, -.1455, 1.512), er=.0420,
             lid=(.0165, .16), low=.0205, bag=1.5, ear=1.1, ear_out=.004, ridge=.030, folds=1.1, nose=big_nose(-.004, 1.0, ((0, -.246, 1.446), (.036, .046, .034)), .034), extra=head_extra)

    def scarf_top(P, a):
        return 1.462 + .054 * bell(P[:, 0], 0, .040) - .012 * step(.05, .10, np.abs(P[:, 0])) - .020 * step(.8, 2.2, np.abs(a)) + .004 * vnoise(P, 25, 3)

    def scarf(P):  # over mouth and nose, knotted behind
        d = smin(f.core(P), ell(P, (0, -.232, 1.450), (.040, .058, .040)), .05)
        d = smin(d, ell(mx(P), (.036, -.216, 1.438), (.030, .036, .028)), .02) - F(.013)
        d = smin(d, cone(P, (0, .02, 1.40), (0, .060, 1.29), .165, .128), .05)
        a = np.arctan2(P[:, 0], -(P[:, 1] - .03))
        top = scarf_top(P, a)
        w = P[:, 2] + .030 * np.cos(a) + .012 * vnoise(P, (9, 9, 5), 8)
        fr = step(1.462, 1.430, P[:, 2]) * step(.03, .075, np.abs(P[:, 0]) + .6 * np.abs(P[:, 2] - 1.45))
        d = d - .0085 * (.5 + .5 * np.sin(w * TAU / .040 + 1.2 * np.sin(a * 2))) ** 2 * fr - .0035 * np.abs(np.sin(w * 118 + 2.5 * np.sin(a * 3 + 1))) ** 2 * fr
        for s in (1, -1):                                                                        # pulled from the nose to the knot
            t = P[:, 2] - 1.440 + .045 * np.abs(a) + s * .004
            d = d - .0055 * fold(t + .020 * (s > 0), .0075) * step(.25, .5, s * a) * step(2.6, 1.6, s * a)
        d = d - .005 * bell(P[:, 2], top - .008, .008)
        return smax(smax(d, np.maximum(P[:, 2] - top, 1.250 - P[:, 2]), .007), -f.base(P) - .004, .003)

    def roll(P):
        q = P - A(0, .058, 1.232)
        a = np.arctan2(q[:, 0], -q[:, 1])
        r = np.hypot(q[:, 0], q[:, 1] / 1.05)
        zz = q[:, 2] - .014 * np.cos(a) * -1
        d = np.hypot(r - .112, zz * .80) - .034
        t = np.arctan2(zz, r - .112)
        return d - .0075 * np.abs(np.sin(t * 2 + a * 1.5 + 1.2 * vnoise(P, 10, 5))) ** 1.4 - .002 * np.sin(t * 9 + a * 4)
    ENDS = [(0, -.030), (1, .030)]

    def end_poly(i, x):
        return [(x - .018, 1.260), (x + .018, 1.260), (x + .042 + i * .02, 1.01 + .05 * i), (x - .030 + i * .02, 1.00 + .05 * i)]
    end_d = lambda P, i, x: polygon(P[:, [0, 2]], end_poly(i, x))

    def ends(P):
        o = []
        for i, x in ENDS:
            t = np.clip((1.26 - P[:, 2]) / .25, 0, 1)
            fr = step(.030, .020, P[:, 2] - 1.00 - .05 * i) * (np.abs(((P[:, 0] / .0075) % 1) - .5) > .30) * .02                                          # fringe
            sh = np.abs(P[:, 1] - .206 - .033 * step(1.20, 1.14, P[:, 2]) - .15 * (1.23 - P[:, 2]) * (P[:, 2] > 1.1) - .0195 * (P[:, 2] <= 1.1) - .012 * i - .0045 * t * np.sin((P[:, 0] - x) * 130 / (1 + t) + i)) - .0068
            o.append(smax(sh, end_d(P, i, x) + fr, .004))
        return np.minimum(*o)

    def scarf_cloth(c, u, v):
        P = c.P
        wv = np.sin(u * F(TAU / .0048)) * np.sin(v * F(TAU / .0048))
        col = cloth(c, SCARF, hexc("#D8583E"), hexc("#4E1212"), 2, 1.0) * (1 + .13 * wv)[:, None]
        s = .036
        uu, vv = u / s, v / s
        o = np.floor(vv) % 2 * .5
        x, y = (uu + o) % 1 - .5, vv % 1 - .5
        r, t = np.hypot(x, y), np.arctan2(x, y)
        col = mix(col, hexc("#F0DDB6"), np.maximum(step(.155, .125, r), step(.036, .018, np.abs(r - .235 - .018 * np.cos(t * 8)))) * (.85 + .1 * wv))                    # dots in a ring
        x2, y2 = (uu + o) % 1, (vv + .5) % 1 - .5
        col = mix(col, hexc("#E0A03C"), step(.060, .035, np.hypot(np.minimum(x2, 1 - x2), y2)) * .9)
        return col

    def scarf_paint(c):
        P = c.P
        a = np.arctan2(P[:, 0], -(P[:, 1] - .03))
        col = scarf_cloth(c, a * .16, P[:, 2])
        d = scarf_top(P, a) - P[:, 2]
        hem = step(.012, .010, d) * (P[:, 2] > 1.36)
        col = mix(col, hexc("#7A1E1C"), hem * .55)
        col = mix(col, hexc("#F0DDB6"), stitches(d - .0125, a * .16, .0085, .0012) * (P[:, 2] > 1.36) * .9)
        return dict(col=grime(col, c, np.full(len(P), .12, F), hexc("#3A2418")), rough=.92)

    def ends_paint(c):
        P = c.P
        d = np.minimum(end_d(P, *ENDS[0]), end_d(P, *ENDS[1]))
        col = scarf_cloth(c, P[:, 0], P[:, 2])
        lo = np.minimum(np.abs(P[:, 2] - 1.037), np.abs(P[:, 2] - 1.087))
        col = mix(col, hexc("#F0DDB6"), np.maximum(step(.0030, .0020, lo), stitches(d + .006, P[:, 2], .0085, .0011)) * .85)
        return dict(col=grime(col, c, np.full(len(P), .15, F), hexc("#3A2418")), rough=.92)

    def scarf_detail(P):
        a = np.arctan2(P[:, 0], -(P[:, 1] - .03))
        d = np.where(P[:, 2] > 1.36, scarf_top(P, a) - P[:, 2], 9)
        return .0007 * np.sin(a * .16 * F(TAU / .0048)) * np.sin(P[:, 2] * F(TAU / .0048)) + .0008 * (fbm(P, 60, 2, 4) - .5) - .0012 * bell(d, .0125, .0025)

    HAIR, HAIR_LT = hexc("#2A1E18"), hexc("#7A6250")

    def hair(P):
        a = np.arctan2(P[:, 0], -P[:, 1])
        k = step(1.415, 1.465, P[:, 2])                                                       # thin where it goes under the scarf
        d = f.base(P) - F(.004) - k * (.014 + .012 * (locks(a * .18, P[:, 2] * .6, .030, 6) - .5) + .0035 * locks(a * .18, P[:, 2], .011, 8))
        cut = np.maximum(-.050 - P[:, 1] + .008 * locks(P[:, 2], P[:, 1], .012, 4), 1.385 + .025 * vnoise(np.stack([a * 6, a * 0, a * 0], 1), 3, 3) - P[:, 2])
        d = smax(d, -ell(mx(P), (.200, .010, 1.485), (.040, .044, .058)), .006)                          # free ear
        d = np.maximum(d, loc(P)[:, 2] - .002)                                               # the rest is under the hat
        return smax(smax(d, cut, .006), -f.base(P) - .006, .002)

    HR = rotm(-9, 6, 0)
    HC = (0, .010, 1.632)
    loc = lambda P: (P - A(*HC)) @ HR
    hw = lambda v: A(*HC) + HR @ A(*v)

    def hat(P):  # wide slouch hat, brim down in front
        q = loc(P)
        r = np.hypot(q[:, 0] / .96, q[:, 1])
        a = np.arctan2(q[:, 0], -q[:, 1])
        bz = -.075 * step(.17, .36, r) * (.55 + .45 * np.cos(a)) + .020 * np.sin(a * 3 + .8) * step(.2, .36, r) + .012 * step(.2, .36, r) * np.sin(2 * a) + .003 * np.sin(a * 11 + 2) * step(.26, .35, r)
        R = .342 + .008 * np.sin(a * 5) - .024 * bell(a, 1.05, .035)                                      # a nick in the brim
        brim = smax(np.abs(q[:, 2] - bz) - .0056 - .0018 * step(R - .012, R - .010, r), r - R, .004)
        crown = smax(np.hypot(q[:, 0] / .93, q[:, 1]) - (.204 - .22 * np.clip(q[:, 2], 0, .3)), q[:, 2] - .172 - .12 * q[:, 1], .060)
        crown = smax(crown, -q[:, 2], .01)
        crown = smax(crown, -ell(q, (.02, -.01, .225), (.060, .130, .075)), .05) - .004 * vnoise(P, 14, 6)
        crown = smax(crown, -ell(mx(q), (.158, -.125, .125), (.045, .050, .050)), .035)                          # pinched in front
        crown = crown - .0045 * fold(q[:, 2] - .080 - .020 * np.sin(a * 2 + .6), .008) * step(.12, .16, r)       # sagging felt
        return smax(smin(brim, crown, .022), -ell(q, (0, 0, -.012), (.174, .190, .125)), .004)

    def hband(P):
        q = loc(P)
        return smax(np.hypot(q[:, 0] / .93, q[:, 1]) - (.2115 - .22 * np.clip(q[:, 2], 0, .3)), np.abs(q[:, 2] - .034) - .0185, .003)
    TG = basis((.93, -.35, .1)) @ rotm(0, 14, 0)                                                                    # price tag in the band
    TC = A(.176, -.092, .046)
    tq = lambda P: (loc(P) - TC) @ TG
    tag = lambda P: (lambda q: np.maximum(ext(np.maximum(np.maximum(np.abs(q[:, 0]) - .0215, np.abs(q[:, 2]) - .0320), (np.abs(q[:, 0]) + q[:, 2]) * .71 - .0290), q[:, 1] - 4 * q[:, 0] * np.abs(q[:, 0]), .0020, .0008), -np.hypot(q[:, 0], q[:, 2] - .0225) + .0038))(tq(P))
    tstr = curve([hw(TC + TG @ A(0, .003, .0225)), hw(TC + TG @ A(-.012, .010, .036)), hw(TC + TG @ A(-.026, .006, .030)), hw(TC + TG @ A(-.036, -.004, .014))], 4)
    HB = basis((-.62, -.78, .12))
    hbk = lambda P: (loc(P) - A(-.127, -.150, .036)) @ HB

    def hbuckle(P):
        q = hbk(P)
        d = smax(box(q, (0, 0, 0), (.0195, .0038, .0225), .003), -box(q, (0, 0, 0), (.0118, .02, .0145), .002), .001)
        return np.minimum(d, cone(q, (.013, 0, 0), (-.015, .0030, 0), .0026, .0020))

    def hat_paint(c):
        q = loc(c.P)
        P = c.P
        felt = vnoise(P, 480, 3)
        col = cloth(c, HAT, hexc("#76866A"), hexc("#1E2620"), 7, 1.0) * (.88 + .24 * felt)[:, None]
        r, a = np.hypot(q[:, 0] / .96, q[:, 1]), np.arctan2(q[:, 0], -q[:, 1])
        R = .342 + .008 * np.sin(a * 5) - .024 * bell(a, 1.05, .035)
        col = mix(col, hexc("#8A8F78"), step(.60, .85, vnoise(P, 16, 9)) * .20)
        bd = step(R - .0125, R - .0115, r)
        col = mix(col, hexc("#232A20") * (.85 + .3 * np.abs(np.sin(a * 260)))[:, None], bd * .9)
        for k in (.0175, .0220):
            col = mix(col, hexc("#98A084"), stitches(r - R + k, a * .33, .0090, .0011) * .75)
        t = np.abs(a + .85) * r                                                                               # a cut, sewn with big stitches
        ln = (r > .235) * (r < .300)
        col = mix(col, hexc("#141A12"), step(.0016, .0008, np.abs(a + .85 + .02 * np.sin(r * 90)) * r) * ln)
        xs = np.abs(((r / .0125) % 1) - .5) * .0125
        col = mix(col, hexc("#D8C288"), step(.0016, .0010, np.abs(xs - .42 * t)) * (t < .0085) * ln)
        ring = bell(q[:, 2] + .006 * np.sin(a * 6), .060, .006) * (r < .22) * step(.35, .7, vnoise(P, 30, 5)) * .30                                # sweat above the band
        return dict(col=grime(mix(col, hexc("#A89F82"), ring), c, np.full(len(P), .10, F)), rough=.95)

    def hat_detail(P):
        q = loc(P)
        r, a = np.hypot(q[:, 0] / .96, q[:, 1]), np.arctan2(q[:, 0], -q[:, 1])
        R = .342 + .008 * np.sin(a * 5) - .024 * bell(a, 1.05, .035)
        return .0010 * fbm(P, 210, 3, 4) + .0014 * (fbm(P, 40, 2, 6) - .5) - .0009 * bell(r, R - .0198, .0035) - .0020 * bell(np.abs(a + .85) * r, 0, .002) * (r > .235) * (r < .300)

    def tag_paint(c):
        q = tq(c.P)
        x, z = q[:, 0], q[:, 2]
        col = hexc("#E9D7A6") * (.90 + .14 * fbm(c.P, 60, 3, 2))[:, None]
        col = mix(col, hexc("#A9854E"), bell(vnoise(c.P, 26, 4), .55, .03) * .35)
        ln = np.where(np.abs(x) < .0145, np.minimum(np.abs(z - .006 + .0016 * np.sin(x * 700)), np.abs(z - .006 - .35 * x)), 9)
        l2 = np.where(np.abs(x) < .0130, np.abs(z + .010 + .0026 * np.sin(x * 560)), 9)
        l3 = np.where(np.abs(x) < .0140, np.abs(z + .0195 - .06 * x), 9)
        col = mix(col, hexc("#2A2430"), step(.0014, .0008, ln) * .9)
        col = mix(col, hexc("#B8281E"), step(.0019, .0012, np.minimum(l2, l3)))
        col = mix(col, hexc("#B8281E"), step(.0014, .0008, np.abs(np.hypot(x, z - .0225) - .0060)) * .9)
        return dict(col=col, rough=.85)

    def band_paint(c):
        q = loc(c.P)
        a = np.arctan2(q[:, 0], -q[:, 1])
        col = leather(c, hexc("#5A3420"), hexc("#A87C50"), 2)
        col = mix(col, hexc("#D9B071"), stitches(np.abs(q[:, 2] - .034) - .0140, a * .2, .0080, .0011) * .9)
        x = (a * .2 / .022) % 1 - .5
        dm = np.abs(x) + np.abs(q[:, 2] - .034) / .022
        col = mix(col, hexc("#2C160C"), step(.05, .02, np.abs(dm - .38)) * .8 + step(.12, .08, dm) * .8)                  # tooled diamonds
        return dict(col=col, rough=.55)

    def band_detail(P):
        q = loc(P)
        a = np.arctan2(q[:, 0], -q[:, 1])
        dm = np.abs((a * .2 / .022) % 1 - .5) + np.abs(q[:, 2] - .034) / .022
        on = step(.0015, -.0005, hband(P)) * step(.02, .04, tag(P))
        return on * (-.0011 * step(.06, .02, np.abs(dm - .38)) - .0010 * step(.13, .08, dm))

    # ---- pocket watch on a chain, hanging out of the right fist; three watches up the left sleeve
    MX, MY = -float(J["LeftHandMiddle1"][0]) - .004, .060
    chn = [(MX, MY, .990 - .0125 * i) for i in range(10)]
    links = lambda P: np.minimum.reduce([torus(P, p, .0068, .0021, rotm(90, 0, 90 * (i % 2)), (1, 1.35)) for i, p in enumerate(chn)])
    PW = A(MX, MY, .826)
    PB = basis((-.6, .8, 0))

    def pocket(P):
        q = (P - PW) @ PB
        rr, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
        back = q[:, 1] < 0
        eng = .0010 * step(.3, .7, .5 + .5 * np.sin(rr * 900 + a * 6)) * (rr < .027) * back                                    # engraved back
        d = smax(rr - .034 - .0006 * np.sin(a * 60), np.abs(q[:, 1]) - .0090 - .0022 * step(.0270, .0290, rr) + eng, .0030)
        d = np.minimum(d, cone(q, (0, 0, .034), (0, 0, .0425), .0052, .0062))
        return np.minimum(d, torus(P, PW + A(0, 0, .044), .0085, .0026, PB @ rotm(90, 0, 0)))
    SW = [(.452, gold, 0), (.487, silver, 1), (.522, gold, 3)]
    sleeve_w = []
    for x, cs, i in SW:
        c0 = A(x, .098, 1.052)
        top_ = ray(lambda P: b.arms(P, tuple(r + .0110 for r in SR)), c0, A(0, -.30, .954)) + A(0, -.30, .954) * F(.0035)
        BB2 = basis((0, -.30, .954), (1, 0, 0))

        def sband(P, x=x, i=i):
            g = np.abs(((arm_a(b, P) * .085 / .0085) % 1) - .5) * 2 if i == 1 else np.zeros(len(P), F)
            return smax(b.arms(P, tuple(r + .0110 for r in SR)) + .0014 * step(.70, .92, g), np.abs(P[:, 0] - x) - .0092 + .0010 * step(.70, .92, g), .002)

        def sband_p(c, i=i, x=x, cs=cs):
            if i == 1:
                m = metal(c, *cs)
                return dict(m, col=mix(m["col"], cs[1] * .6, step(.70, .92, np.abs(((arm_a(b, c.P) * .085 / .0085) % 1) - .5) * 2) * .8))
            s = hexc(("#4A2A18", "", "", "#5A1A20")[i])
            return dict(col=mix(leather(c, s, hexc("#9A7A5A"), 3), hexc("#E2C68C"), stitches(np.abs(c.P[:, 0] - x) - .0068, arm_a(b, c.P) * .085, .0060, .0008) * .9), rough=.55)

        def scase(P, t=top_, B=BB2):
            q = (P - t) @ B
            rr = np.hypot(q[:, 0], q[:, 2])
            d = smax(rr - .0190, np.abs(q[:, 1]) - .0068 - .0018 * step(.0150, .0162, rr), .0022)
            d = np.minimum(d, box(np.stack([np.abs(q[:, 2]) - .0060, q[:, 1] + .003, np.abs(q[:, 0]) - .0190], 1), (0, 0, 0), (.0022, .0036, .0045), .001))
            return np.minimum(d, sphere(q, (0, .001, .0200), .0032))
        sleeve_w.append((sband, sband_p))
        sleeve_w.append((scase, dial(top_, BB2, .0190, cs, face_c[(0, 1, 0, 3)[i]], .9 + 2.1 * i, 3.4 + 1.3 * i, sub=i == 1)))

    # ---- parts
    ch.carrier(b.solid, ((-.66, -.30, .10), (.66, .40, 1.38)), 10)
    f.parts(ch, f.paint(SK, nred=.25, blush=.20, shadow=.2, lid_col=hexc("#5A3A44"), lid_a=.6), hexc("#8A8A2E"),
            f.brows([(.022, 1.556, .0080), (.058, 1.574, .0125), (.100, 1.580, .0100), (.134, 1.560, .0030)], .011, lift=.007), hair_paint(HAIR, HAIR_LT, 3), (.30, -1, .0), veins=.9, pupil=12, tris=3600)
    ch.add(Part("hair", hair, ((-.25, -.12, 1.38), (.25, .28, 1.68)), hair_paint(HAIR, HAIR_LT, 4), 1200, lambda P: .0017 * strands(np.arctan2(P[:, 0], -P[:, 1]) * .18, P[:, 2], 4, 260, .10), "Head", .0044, hide=False))
    ch.add(Part("scarf", scarf, ((-.22, -.32, 1.23), (.22, .24, 1.50)), scarf_paint, 2100, scarf_detail, "Head", .0042, uv=1.1))
    many(ch, "roll", [(roll, scarf_paint), (ends, ends_paint)], ((-.20, -.15, .98), (.20, .29, 1.30)), 1400, vox=.0044, detail=scarf_detail)
    neck_part(ch, b, SK, tris=250, z=(1.14, 1.34))
    ch.add(Part("hat", hat, ((-.38, -.40, 1.44), (.38, .40, 1.86)), hat_paint, 2000, hat_detail, "Head", .0050, uv=1.05))
    many(ch, "band", [(hband, band_paint), (tag, tag_paint), (lambda P: cord(P, tstr, .0022, .0060), flat(hexc("#D9CBA2"), .9)), (hbuckle, metal)], ((-.25, -.27, 1.54), (.26, .27, 1.76)), 900, "Head", .0030, cast=False, hide=False, detail=band_detail, uv=1.15)
    shirt = lambda P: np.maximum(np.maximum(skin_(P) - F(.0035), np.maximum(1.084 - P[:, 2], P[:, 2] - 1.23)), np.maximum(np.abs(P[:, 0]) - .19, P[:, 1] - .10))
    ch.add(Part("shirt", shirt, ((-.20, -.12, 1.04), (.20, .11, 1.24)), lambda c: dict(col=grime(cloth(c, hexc("#B9AE94"), hexc("#E2D9C2"), hexc("#6E654F"), 4), c, np.full(len(c.P), .2, F)), rough=.85), 300, None, None, .0056))
    many(ch, "vest", [(vest, vest_p), (welt, lambda c: dict(col=mix(vest_p(c)["col"], hexc("#C9B48A"), stitches(wp_d(c.P) + .0035, c.P[:, 0], .0075, .0009) * .9), rough=.85)),], ((-.20, -.20, .59), (.21, .09, 1.15)), 1380, vox=.0036)
    ch.add(Part("coat", coat, ((-.60, -.30, .33), (.60, .40, 1.27)), coat_paint, 4840, coat_detail, None, .0060, smooth=4))
    ch.add(Part("flap", flap, ((.13, -.25, .33), (.36, .02, 1.18)), flap_paint, 1100, flap_detail, None, .0048, smooth=3, hide=False, bone_mix=hinge, uv=1.15))
    many(ch, "goods", goods, (A(.12, -.25, .69), A(.34, .0, 1.14)), 3500, vox=.0024, cast=False, hide=False, uv=1.45, bone_mix=hinge)
    many(ch, "pocketgoods", lgoods, (A(.12, -.25, .44), A(.34, .0, .67)), 800, vox=.0028, cast=False, hide=False, uv=1.3, bone_mix=hinge)
    many(ch, "outside", [(oflap, flap_edge_paint(op_d, two=True)), (lambda P: np.minimum.reduce([big_button(P, p, n) for p, n in obt]), horn)], ((.16, -.25, .44), (.36, .0, .99)), 420, vox=.0034, cast=False, hide=False, bone_mix=hinge)
    ch.add(Part("lapel", lapel, ((-.25, -.22, .84), (.0, .10, 1.24)), lap_paint, 420, lambda P: coat_relief(P) - .0010 * bell(lap_d(P), -.0090, .0045), None, .0040, cast=False))
    ch.add(Part("collar", collar, ((-.23, -.0, 1.12), (.23, .29, 1.30)), col_paint, 650, lambda P: coat_relief(P) - .0009 * bell(colr_e(P), -.014, .006), None, .0044, hide=False))
    many(ch, "storm", [(s, flap_edge_paint(d, two=True)) for s, d in flaps], ((-.27, -.26, .62), (.27, .34, 1.22)), 1250, vox=.0040, cast=False, detail=flaps_relief)

    def belt_p(c):
        P = c.P
        col = coat_cloth(c, 5)
        e = np.abs(P[:, 2] - .800 + .004 * np.sin(ang(P) * 3))
        for k in (.0165, .0095, .0030):
            col = mix(col, THREAD, stitches(e - k, ang(P) * .2, .0085, .0010) * .75)
        return dict(col=finish(c, eyelets(P, col, c)), rough=.9)

    def eyelets(P, col, c):
        for x, z in eyes:
            r = np.where(P[:, 1] < .04, np.hypot(P[:, 0] - x, P[:, 2] - z), 9)
            col = mix(mix(col, GOLD * .8, step(.0056, .0050, r)), F(.03), step(.0030, .0024, r))
        return col
    btn = [(lambda r: r[0] + r[1] * F(.0035))(front(solid, -.056, z)) for z in (.585, .490, .405)]
    btnn = [front(solid, -.056, z)[1] for z in (.585, .490, .405)]
    pfb = front(solid, -.174, .664)
    stb = front(solid, -.200, .985)
    epb = [(ray(solid, *arm_axis(b, s * .140, -8)) , arm_axis(b, s * .140, -8)[1]) for s in (1, -1)]
    bts = list(zip(btn, btnn)) + [(pfb[0] + pfb[1] * F(.0150), pfb[1]), (stb[0] + stb[1] * F(.0135), stb[1])] + [(p + n * F(.0150), n) for p, n in epb]
    many(ch, "belt", [(belt, belt_p), (bloops, flap_edge_paint(loops_d)), (tail, lambda c: dict(col=finish(c, eyelets(c.P, mix(coat_cloth(c, 5), THREAD, np.maximum(stitches(tail_d(c.P) + .0050, c.P[:, 2], .0085, .0010), stitches(tail_d(c.P) + .0110, c.P[:, 2], .0085, .0010)) * .75), c)), rough=.9))],
         ((-.27, -.24, .62), (.27, .33, .85)), 1050, vox=.0036, cast=False, detail=lambda P: coat_relief(P))
    CX = -.505
    cs0, csn = arm_axis(b, CX, -40)
    csp = ray(lambda P: b.arms(P, tuple(r + .0095 for r in SR)), cs0, csn) + csn * F(.0030)
    CB = basis(csn, (0, csn[2], -csn[1]))
    cstrap = lambda P: smax(b.arms(P, tuple(r + .0105 for r in SR)), np.abs(P[:, 0] - CX) - .0125, .002)
    cbk = lambda P: (lambda q: np.minimum(smax(box(q, (0, 0, 0), (.0175, .0036, .0150), .003), -box(q, (0, 0, 0), (.0110, .02, .0085), .002), .001), cone(q, (0, 0, -.011), (0, .0028, .013), .0022, .0018)))((P - csp) @ CB)
    many(ch, "buttons", [(lambda P: np.minimum.reduce([big_button(P, p, n, .0135 if i > 2 else .0155) for i, (p, n) in enumerate(bts)]), horn), (buckle, metal), (lambda P: card(P, 0), card_p(0)), (lambda P: card(P, 1), card_p(1)),
                         (lambda P: np.minimum.reduce([sewn_button(P, p + k * F(.0035), k, .0105) for p, k in bt]), lambda c: metal(c, hexc("#B98F45"), hexc("#5A4018"), hexc("#EBD08C"), 2, .34))], ((-.27, -.32, .37), (.27, .16, 1.24)), 850, vox=.0024, cast=False, hide=False, uv=1.4)
    many(ch, "cuffstrap", [(cstrap, lambda c: dict(col=finish(c, mix(coat_cloth(c, 5), THREAD, stitches(np.abs(c.P[:, 0] - CX) - .0090, arm_a(b, c.P) * .085, .0085, .0010) * .8)), rough=.9)), (cbk, metal)], ((-.53, -.02, .94), (-.48, .22, 1.18)), 330, vox=.0032, cast=False, uv=1.1)
    wool = lambda c, u, al: mix(hexc("#454349") * (.80 + .30 * fbm(c.P, (14, 14, 9), 3, 4) + .10 * twill(u, al, .0050))[:, None], hexc("#8A8790"), np.clip(c.edge, 0, 1) * .3 + step(.09, .05, np.abs((u / .024) % 1 - .5)) * .30)
    ch.add(Part("trousers", slacks(b, .008, .145, .62, 19, amp=.85), ((-.29, -.21, .12), (.29, .31, .64)), slacks_paint(b, wool, hexc("#1C1B1F"), .145, None, hexc("#5E4A32"), .6), 1100,
                lambda P: slacks_detail(b, P, 14) + .0003 * twill(P[:, 0], P[:, 2], .0050), None, .0062, smooth=4, uv=.8))
    fine_shoes(ch, hexc("#3A271C"), hexc("#A07E58"), lace=hexc("#C9B48A"), wear=.8, mud=.35, thread=hexc("#B08E5E"), brogue=True, seed=14)
    many(ch, "chain", [(links, metal), (pocket, dial(PW, PB, .034, gold, face_c[0], .9, 4.6, sub=True))], (PW - .05, A(MX + .05, MY + .05, 1.01)), 1100, "RightHand", .0024, cast=False, hide=False, uv=1.4)
    many(ch, "sleevewatch", sleeve_w, ((.43, -.02, .94), (.55, .22, 1.18)), 1000, vox=.0028, cast=False, uv=1.35)
    hands(ch, SK, hairy=.12, puff=.0005, tris=3300, root=.500)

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
        # the arm lies along the outside of the coat, the fingers go round its edge
        reach(arm, "Left", tuple(g - d * .110 - n * .040 + Vector((0, 0, -.030))), (1, .5, -.7), tuple(d + Vector((0, 0, .30))), tuple(n), curl=(46, 62, 34), thumb=(16, 22))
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

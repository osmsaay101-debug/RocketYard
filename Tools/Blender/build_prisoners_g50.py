"""
G-50: the four prisoners (and later the guard) as new sculpted characters. See character_kit_g50.py for the method.

  blender -b --factory-startup -P Tools/Blender/build_prisoners_g50.py -- koca            full build + contact sheet
  ... -- koca clay            shape only (seconds)        ... -- koca tex=1024         quick texture
  ... -- koca paint           keep the last shape and UVs, paint again
"""
import copy
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from character_kit_g50 import *  # noqa: E402,F403

LOOKS = os.path.join(ROOT, "Tools", "UE5", "looks_g50.json")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["koca"]

# shared prison colours (sRGB)
ORANGE, ORANGE_LT, ORANGE_DK = hexc("#C9601F"), hexc("#E58A3C"), hexc("#7E3413")
DIRT, LEATHER, STEEL, BRASS, GOLD = hexc("#6A4A30"), hexc("#4B3222"), hexc("#A7A6A2"), hexc("#B98B3A"), hexc("#F0B93A")
CARD_W = hexc("#F3F0E6")
CARD_BONE = "Spine1"  # ACH_Prisoner hangs the number on this bone


# ------------------------------------------------------------------------------------------------ shared paint
def paint_eye(iris, centre, r, look=(0, -1, 0)):
    """Eyeball: warm white, veins at the rim, striped iris, pupil, painted highlight."""
    def paint(c):
        P = mx(c.P)
        d = (P - A(*centre)) / F(r)
        d = d / norm(d)[:, None]
        L = A(*look)
        L = L / np.sqrt((L ** 2).sum())
        a = np.degrees(np.arccos(np.clip(d @ L, -1, 1)))
        side = np.sign(c.P[:, 0])
        rx = np.arctan2(d[:, 2] - L[2], d[:, 0] - L[0])
        col = mix(hexc("#EFE8DA"), hexc("#D9B7A2"), step(30, 62, a))
        col = mix(col, hexc("#B4503C"), step(.80, .95, ridged(c.P, 260, 4)) * step(28, 55, a) * .5)
        ir = mix(iris * 1.25, iris * .5, step(6, 24, a) * .5 + .5 * vnoise(np.stack([rx * 6, a * .02, side], 1), 1.0, 2))
        col = mix(col, ir, step(25.5, 23.5, a))
        col = mix(col, hexc("#1A100C"), np.maximum(step(12.5, 11, a), bell(a, 24.5, 1.6) * .8))
        up = step(.10, .55, d[:, 2])  # shadow of the upper lid
        col = col * (1 - .45 * up)[:, None]
        hl = A(-.20, -.94, .26) * A(1, 1, 1)
        q = c.P.copy()
        q[:, 0] -= side * centre[0]
        q = (q - A(0, centre[1], centre[2])) / F(r)
        q = q / norm(q)[:, None]
        g = np.degrees(np.arccos(np.clip(q @ (hl / np.sqrt((hl ** 2).sum())), -1, 1)))
        col = mix(col, A(1, 1, 1), step(7, 5, g))
        return dict(col=col, rough=.18)
    return paint


def cloth(c, base, light, dark, fold=1.0, seed=0, wear=1.0):
    """Hand-painted canvas: light on the folds, deep warm valleys, faded patches, threadbare edges."""
    v = fbm(c.P, (7, 7, 5), 3, seed)
    col = mix(base, light, step(.52, .75, v) * .45)
    col = mix(col, dark, step(.46, .28, v) * .40)
    col = mix(col, light, np.clip(c.edge * 1.2, 0, 1) * .55 * wear)
    w = cloth_weave(c.P)
    return col * (1 + .05 * (w - .5))[:, None]


def grime(col, c, amount, tint=DIRT, f=20, seed=9):
    """amount 0..1 per texel, broken up by noise and settled in the hollows."""
    n = fbm(c.P, f, 3, seed)
    t = np.clip(amount * (.35 + 1.0 * step(.35, .75, n)) + amount * (1 - c.ao) * .6, 0, .78)
    return mix(col, tint, t)


def skin(c, base, seed=0, blush=None, red=hexc("#C2583A"), freckle=0.0):
    """Mottled skin with warm shadows. blush: 0..1 mask of ruddy places."""
    v = fbm(c.P, 16, 3, seed + 21)
    col = mix(base, base * A(1.08, 1.05, 1.0), step(.5, .75, v) * .7)
    col = mix(col, base * A(.90, .78, .70), step(.48, .25, v) * .5)
    if blush is not None:
        col = mix(col, red, np.clip(blush, 0, 1))
    pores = step(.72, .9, vnoise(c.P, 330, seed + 5))
    return col * (1 - .06 * pores)[:, None]


def leather_paint(c, base=LEATHER, light=hexc("#8A6442"), seed=0):
    v = fbm(c.P, 24, 3, seed)
    col = mix(base, base * 1.35, step(.45, .75, v))
    col = mix(col, light, np.clip(c.edge * 1.3 * (.4 + v), 0, 1) * .8)
    col = mix(col, light, step(.70, .86, vnoise(c.P @ rotm(20, 35, 15), (260, 26, 40), seed + 2)) * step(.45, .65, v) * .45)
    return mix(col, base * .45, step(.86, .98, ridged(c.P, (16, 16, 110), 3)) * .4)


def metal_paint(c, base=BRASS, dark=hexc("#5A3E17"), light=hexc("#F1CF7E"), seed=0, rough=.34):
    v = fbm(c.P, 60, 3, seed)
    col = mix(base, dark, step(.50, .30, v) * .7)
    col = mix(col, light, np.clip(c.edge * 1.4, 0, 1) * .8)
    return dict(col=col, rough=rough + .25 * step(.5, .3, v), metal=.85)


STEEL_KW = dict(base=hexc("#9A9489"), dark=hexc("#4D473F"), light=hexc("#DDD8CC"), seed=2, rough=.38)


def hair_paint(base, light, seed=0, top=.0021, grey=None):
    """Strands by their relief (Part.detail must be the hair relief, `top` its height)."""
    def f(c):
        s = np.clip(c.h / top, 0, 1)
        v = fbm(c.P, (18, 18, 9), 2, seed)
        col = mix(base * .62, base * 1.18, s)
        col = mix(col, light, step(.45, .95, s) * step(.35, .70, v) * .75)
        if grey is not None:
            col = mix(col, grey, step(.55, .75, vnoise(c.P * A(1, 1, .25), 60, seed + 9)) * s * .5)
        col = mix(col, light, c.edge * .35)
        return dict(col=col, rough=.66 - .12 * s)
    return f


class Card:
    """The white number card lying on a garment at (x, z)."""
    def __init__(self, ch, sdf, x, z, lift=.010, soft=.03):
        self.C = front_hit(sdf, x, z)
        self.N = grad(sdf, self.C[None], soft)[0]
        self.U = A(0, 0, 1) - self.N * self.N[2]
        self.U /= np.sqrt((self.U ** 2).sum())
        self.R = np.stack([np.cross(self.U, self.N), self.N, self.U], 1)
        self.C = self.C + self.N * lift
        self.face = (self.C + self.N * .0042, self.N, self.U)
        ch.add(Part("card", self.sdf, (self.C - .085, self.C + .085), self.paint, 460, None, CARD_BONE, .0024, uv=1.5, shade=.5, brush=.4, cast=False, hide=False))

    def loc(self, P):
        return (P - self.C) @ self.R

    def sdf(self, P):
        q = self.loc(P)
        d = box(q, (0, 0, 0), (.049, .0042, .0315), .003)
        d = np.minimum(d, np.maximum(box(q, (0, .003, 0), (.049, .003, .0315), .002), -box(q, (0, .004, 0), (.0445, .02, .027), .002)))
        return np.minimum(d, box(q, (0, .001, .039), (.010, .0045, .012), .003))

    def paint(self, c):
        q = self.loc(c.P)
        p = ((np.abs(q[:, 0]) < .0440) & (np.abs(q[:, 2]) < .0265) & (q[:, 1] > 0)).astype(F)
        rim = metal_paint(c, hexc("#8E8A82"), hexc("#4A443C"), hexc("#D6D2C8"), 3, .4)
        w = CARD_W * (1 - .05 * vnoise(c.P, 60, 2))[:, None]
        w = mix(w, hexc("#B9AA88"), step(.5, 1.0, np.maximum(np.abs(q[:, 0]) / .0440, np.abs(q[:, 2]) / .0265)) ** 2 * .30)
        return dict(col=mix(rim["col"], w, p), rough=mix(rim["rough"], F(.7), p), metal=.8 * (1 - p))


FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")


def finger_tips(ch):
    """{(side, finger): (tip, direction)} measured on the V3 hand."""
    out = {}
    for s in ("Left", "Right"):
        for f in FINGERS:
            j = ch.J["%sHand%s3" % (s, f)]
            d = j - ch.J["%sHand%s2" % (s, f)]
            d = d / np.sqrt((d ** 2).sum())
            own = [i for i, n in enumerate(ch.bones) if n.startswith(PRE + "%sHand%s" % (s, f))]
            q = ch.v3_co[ch.v3_w[:, own].sum(1) > .6]
            al = (q - j) @ d
            out[s, f] = (q[al > al.max() - .010].mean(0) + d * .004, d)
    return out


def hand_paint(ch, tips, P, col, red, nail, rim, back=None, dirt=0.0):
    """Redder knuckles and finger ends, nails on the back of the tips. back(side): direction out of the back of the hand."""
    for (s, f), (t, d) in tips.items():
        near = np.where(norm(P - t) < .20)[0]
        if not len(near):
            continue
        q, k = P[near], col[near]
        for i in (1, 2, 3):
            k = mix(k, red, step(.030, .006, norm(q - ch.J["%sHand%s%d" % (s, f, i)])) * .30)
        k = mix(k, red, step(.035, .005, norm(q - t)) * .35)
        up = back(s, f) if back else (A(0, 0, 1) if f != "Thumb" else A(0, -.45, .9))
        sd = np.cross(d, up)
        sd = sd / np.sqrt((sd ** 2).sum())
        r = q - (t - d * .010)
        e = np.hypot((r @ d) / .0095, (r @ sd) / .0085)
        on = (r @ up > .002) & (norm(r) < .03)
        k = mix(k, nail, step(1.05, .85, e) * on * .9)
        k = mix(k, rim, bell(e, 1.12, .16 + dirt) * on * .7)
        col[near] = k
    return col


def d_hand(ch, P):
    """Knuckle wrinkles on top of a T-posed hand."""
    h = np.zeros(len(P), F)
    for i in (1, 2, 3):
        for f in FINGERS[1:]:
            for s in ("Left", "Right"):
                j = ch.J["%sHand%s%d" % (s, f, i)]
                r = np.abs(P[:, 0] - j[0])
                m = (np.abs(P[:, 1] - j[1]) < .02) & (P[:, 2] > j[2]) & (r < .016)
                h = h - m * .0007 * (.5 + .5 * np.cos(r / .0052 * 2 * math.pi)) * step(.016, .008, r)
    return h


def boots_paint(c, foot, l, base, toe, light, toe_light, lace=hexc("#C9B184"), seed=4, sole=(hexc("#1C1815"), hexc("#574A3D")), mud=1.0, stitch=hexc("#C9A66B")):
    """For boot(). foot: its c=(x, y)."""
    P, z = c.P, c.P[:, 2]
    q = mx(P) - A(foot[0], foot[1], 0)
    b = leather_paint(c, base, light, seed)
    cap = step(-l * .50, -l * .585, q[:, 1]) * step(.045, .055, z)
    b = mix(b, leather_paint(c, toe, toe_light, seed + 1), cap * .85)
    b = mix(b, base * .35, bell(q[:, 1], -l * .54, .0025) * step(.045, .055, z))
    lc = laces(q, l)
    b = mix(b, base * .4, bell(lc, .003, .003) * .7)
    b = mix(b, lace, step(.0015, -.0010, lc) * .9)
    s = mix(sole[0], sole[1], c.edge * .8)
    so = step(.047, .042, z)
    col = mix(b, s, so)
    col = mix(col, stitch, stitches(z - .049, np.arctan2(q[:, 0], q[:, 1]) * .13, .010, .0013) * .7)
    col = grime(col, c, np.clip(step(.10, .0, z) * .8 + .12, 0, 1) * mud, hexc("#6A5238"), 26)
    return dict(col=col, rough=mix(F(.55), F(.88), np.clip(so + step(.08, .02, z), 0, 1)))


def lids(q, E, r, top, bot, th=.0062):
    """Eyelid shell round an eyeball at E (mirrored space). top(t), bot(t): height of the lid edges over E, t = x - E.x."""
    p = q - A(*E)
    sh = np.maximum(sphere(q, E, r + th), -sphere(q, E, r - .002))
    t = p[:, 0]
    return np.maximum(sh, -np.maximum(np.maximum(p[:, 2] - top(t), bot(t) - p[:, 2]), p[:, 1] + .004))


def ear(q, c, size=1.0, out=24, tilt=10, lobe=1.0, bowl=1.0):
    """Ear in mirrored space; out: degrees it stands off the head."""
    p = ((q - A(*c)) @ (rotm(0, 0, out) @ rotm(0, tilt, 0))) / F(size)
    d = ell(p, (0, 0, 0), (.016, .040, .056))
    d = smin(d, ell(p, (.002, -.010, -.046 * lobe), (.013, .020, .022)), .012)
    rim = np.maximum(torus(p, (.011, .004, .008), .037, .0085, rotm(0, 90, 0), (1.25, 1)), -(p[:, 1] + .034))
    d = smin(d, rim, .007)
    d = smax(d, -ell(p, (.022, -.006, .002), (.016, .021, .029)), .007)
    d = smin(d, cone(p, (.004, .012, -.022), (.006, .012, .026), .005, .006), .008)   # inner fold
    d = smin(d, ell(p, (.008, -.026, -.006), (.007, .008, .010)), .006)                # little flap in front
    return d * F(size)


def ear_bowl(q, c, size=1.0, out=24, tilt=10):
    p = ((q - A(*c)) @ (rotm(0, 0, out) @ rotm(0, tilt, 0))) / F(size)
    return ell(p, (.021, -.006, .002), (.016, .021, .029)) * F(size)


def flat_curve(U, pts, n=5):
    """Signed distance of 2D points to a tapering stroke; pts: (x, y, radius)."""
    R = curve(pts, n)
    d = np.full(len(U), 9, F)
    for a, b in zip(R, R[1:]):
        ba, pa = b[:2] - a[:2], U - a[:2]
        h = np.clip(pa @ ba / F(ba @ ba + 1e-12), 0, 1)
        d = np.minimum(d, norm(pa - h[:, None] * ba) - (a[2] + h * (b[2] - a[2])))
    return d


def arm_curve(ch, s, xs, rad, n=3):
    """Points and radii down one arm. xs: 0 shoulder, 1 elbow, 2 wrist."""
    k = "Left" if s > 0 else "Right"
    a, b, c = ch.J[k + "Arm"], ch.J[k + "ForeArm"], ch.J[k + "Hand"]
    pts = [a + (b - a) * t if t <= 1 else b + (c - b) * (t - 1) for t in xs]
    return curve(np.concatenate([np.array(pts), np.array(rad)[:, None]], 1), n)


def both_arms(P, fn):
    """fn(q, s, name) for each side of the body, only where it is needed."""
    d = np.full(len(P), 9, F)
    for s, k in ((1, "Left"), (-1, "Right")):
        m = P[:, 0] * s > .02
        if m.any():
            d[m] = fn(P[m], s, k)
    return d


def garment_seam(col, d, al, dark, thread, off=.007):
    col = mix(col, dark, step(.006, .001, np.abs(d)) * .75)
    return mix(col, thread, stitches(np.abs(d) - off, al) * .8)


def creases(P, seed=14, amp=.0013):
    cr = ridged(P + .03 * (vnoise(P, 9, 3)[:, None] - .5), (8, 8, 44), seed)
    return amp * step(.78, .98, cr) * step(.42, .62, fbm(P, 6, 2, seed + 2))


# ================================================================================================ 1 KOCA
def koca():
    ch = Character("Prisoner_G50_1", rig="prisoner")
    J = ch.J
    SKIN = hexc("#C98A62")
    HAIR, HAIR_LT = hexc("#1C1512"), hexc("#54402F")

    # ------------------------------------------------------------ body volumes
    def torso(P):
        q = mx(P)
        d = ell(q, (0, -.050, .800), (.318, .325, .275))                       # belly
        d = smin(d, ell(q, (0, .075, 1.00), (.262, .185, .185)), .10)          # chest and back
        d = smin(d, ell(q, (.090, -.085, 1.015), (.118, .085, .085)), .045)     # pecs resting on the belly
        d = smin(d, cone(q, (.08, .115, 1.085), (.225, .118, 1.070), .098, .092), .07)  # shoulders
        d = smin(d, cone(q, (.0, .100, 1.235), (.180, .115, 1.125), .100, .078), .06)   # neck slope
        d = smin(d, ell(q, (0, .085, .660), (.250, .205, .155)), .09)           # hips
        d = smin(d, ell(q, (.092, .185, .655), (.135, .125, .130)), .05)        # seat
        return d

    def neck(P):
        return cone(P, (0, .10, 1.10), (0, .055, 1.33), .138, .134)

    def inner(P):  # what shows in the open front: vest over chest and belly, bare throat
        d = smin(torso(P), neck(P), .05)
        vest = step(-.010, .010, vneck(P))
        return d - F(.004) * vest

    def vneck(P):  # > 0 below the vest's round neckline
        return 1.075 - .055 * bell(P[:, 0], 0, .075) - P[:, 2]

    def open_w(z):  # half width of the open front of the overall
        return np.interp(z, [.655, .70, .78, .88, 1.00, 1.10, 1.17], [-.03, .012, .062, .098, .108, .098, .085]).astype(F)

    def legs(P):
        q = mx(P)
        d = chain(q, [(.140, .075, .640), (.150, .060, .400), (.160, .092, .205)], [.142, .118, .106], .05)
        return d

    def suit_solid(P):
        q = mx(P)
        d = smin(smin(torso(P), neck(P), .05), legs(P), .055)
        z = P[:, 2]
        ang = np.arctan2(P[:, 0], -P[:, 1])
        # cloth gathered over the boots, behind the knees, pulled in under the belt
        f = ring_folds(q, z, .0105, .052, step(.38, .28, z) * step(.19, .22, z), 2, .10 * np.sin(ang * 2))
        f = f + ring_folds(q, z, .0085, .060, bell(z, .43, .055), 5, .14 * np.sin(ang))
        pl = (.5 + .5 * np.sin(ang * 21 + 4 * vnoise(P, 7, 3))) ** 2
        f = f + .0065 * pl * (bell(z, .56, .055) + .8 * bell(z, .735 + .03 * np.cos(ang), .040))
        # belly pulls the cloth: long soft drapes from the opening round the sides
        dr = (.5 + .5 * np.sin((z * 1.0 + .35 * np.abs(P[:, 0])) * 2 * math.pi / .085 + 5 * vnoise(P, 6, 8))) ** 2.2
        f = f + .0060 * dr * step(.10, .20, q[:, 0]) * step(.70, .78, z) * step(1.06, .98, z)
        return d - F(.012) - f

    def armhole(P):  # the torn edge: < 0 where the arm comes out
        q = mx(P)
        a = np.arctan2(q[:, 1] - .118, q[:, 2] - 1.07)
        jag = .016 * (ridged(np.stack([a * .16, np.sign(P[:, 0]) * .1, 0 * a], 1), 30, 6) - .5) + .010 * (vnoise(P, 60, 4) - .5)
        r = np.hypot(q[:, 1] - .118, q[:, 2] - 1.062)
        return np.maximum(.262 + jag - q[:, 0], r - .150)

    def suit(P):
        q = mx(P)
        d = suit_solid(P)
        d = smin(d, cone(q, (.18, .118, 1.072), (.30, .118, 1.070), .108, .105), .03)
        z = P[:, 2]
        # neck hole and open front
        front = np.maximum(q[:, 0] - open_w(z), P[:, 1] - .02)
        d = smax(d, -front, .010)
        d = smax(d, -cone(P, (0, .070, 1.17), (0, .03, 1.42), .128, .165), .010)
        d = smax(d, -armhole(P) , .006)
        d = smax(d, .176 - z, .006)
        # hollow: only a cloth skin over the body
        d = np.maximum(d, -(d_in(P)))
        # rolled cuffs
        roll = torus(q, (.160, .090, .203), .104, .024, rotm(4, 0, 0))
        roll = roll - .003 * (.5 + .5 * np.sin(z * 520)) - .004 * vnoise(P, 40, 3)
        return smin(d, roll, .006)

    def d_in(P):
        return smin(inner(P), legs(P), .05) - F(.0005) - F(.020) * step(.24, .30, np.abs(P[:, 0])) * step(1.0, 1.05, P[:, 2]) * 0

    # belt: hangs under the belly, higher at the back
    BZ = lambda P: .672 + .115 * np.clip((P[:, 1] + .18) / .42, -.25, 1)

    def belt(P):
        d = smin(torso(P), legs(P), .055) - F(.0215)
        b = np.abs(P[:, 2] - BZ(P)) - F(.033)
        return np.maximum(smax(d, b, .008), -d - F(.013))

    def bucklept():
        P = np.stack([np.zeros(200), np.linspace(-.45, -.10, 200), np.zeros(200)], 1).astype(F)
        P[:, 2] = BZ(P)
        i = np.where(np.diff(np.sign(smin(torso(P), legs(P), .055) - F(.0215))))[0][0]
        return P[i]
    BK = bucklept()
    g = grad(lambda p: torso(p), BK[None])[0]
    BR = rotm(math.degrees(math.atan2(-g[2], -g[1])) * -1, 0, 0)

    def buckle(P):
        q = (P - (BK + A(0, -.004, 0))) @ BR
        fr = box(q, (0, 0, 0), (.058, .0085, .048), .008)
        fr = np.maximum(fr, -box(q, (0, 0, 0), (.038, .05, .030), .006))
        pin = cone(q, (.049, -.006, 0), (-.047, -.010, 0), .0066, .0056)
        return np.minimum(fr, pin)

    def zipper(P):  # metal teeth along the open edges, the slider and its tag
        z = P[:, 2]
        e = np.abs(P[:, 0]) - open_w(z)
        s = suit_solid(P)
        rail = np.maximum(smax(np.abs(e - .001) - .0072, np.abs(s - .0018) - .0048, .003), P[:, 1] + .02)
        rail = np.maximum(rail, np.maximum(z - 1.09, .70 - z))
        return rail
    ZP = A(0, 0, .690)
    _q = np.stack([np.zeros(300), np.linspace(-.5, -.05, 300), np.full(300, .690)], 1).astype(F)
    ZP[1] = _q[np.where(np.diff(np.sign(suit_solid(_q))))[0][0], 1]

    def slider(P):
        d = box(P, (0, ZP[1] - .004, ZP[2] + .004), (.012, .009, .016), .005)
        return np.minimum(d, box(P, (.004, ZP[1] - .013, ZP[2] - .028), (.0075, .0028, .021), .0025, rotm(-14, 8, 0)))

    # number card on the left chest
    CU = lambda P: None
    CC = A(.166, -.2, .945)
    _q = np.stack([np.full(400, CC[0]), np.linspace(-.5, .05, 400), np.full(400, CC[2])], 1).astype(F)
    CC[1] = _q[np.where(np.diff(np.sign(suit_solid(_q))))[0][0], 1]
    CN = grad(lambda p: torso(p), CC[None], .02)[0]
    CUP = A(0, 0, 1) - CN * CN[2]
    CUP /= np.sqrt((CUP ** 2).sum())
    CX_ = np.cross(CUP, CN)
    CRT = np.stack([CX_, CN, CUP], 1)       # local x: along the card, y: out, z: up
    CC = CC + CN * .012
    card_l = lambda P: (P - CC) @ CRT

    def card(P):
        q = card_l(P)
        d = box(q, (0, 0, 0), (.049, .0042, .0315), .003)
        rim = np.maximum(box(q, (0, .003, 0), (.049, .003, .0315), .002), -box(q, (0, .004, 0), (.0445, .02, .027), .002))
        d = np.minimum(d, rim)
        clip = box(q, (0, .001, .039), (.010, .0045, .012), .003)
        return np.minimum(d, clip)

    def collar(P):  # wide limp collar
        q = mx(P)
        s = smin(suit_solid(P), cone(P, (0, .10, 1.10), (0, .060, 1.28), .150, .160), .03)
        t = np.abs(s - .0075) - .0065
        U = q[:, [0, 2]]
        fl = polygon(U, [(.060, 1.225), (.128, 1.205), (.215, 1.075), (.180, 1.020), (.112, 1.062), (.093, 1.130)])
        fl = np.maximum(fl, P[:, 1] - .10)
        bk = np.maximum(np.abs(P[:, 2] - 1.180 - .02 * bell(P[:, 0], 0, .1)) - .052, .06 - P[:, 1])
        return smax(t, np.minimum(fl, bk), .006)

    def boots(P):
        q = mx(P)
        return boot(q, 1, c=(.166, .018), w=.078, l=.178, shaft=.104, top=.180)[0]

    # ------------------------------------------------------------ arms
    def arm_pts(s):
        n = "Left" if s > 0 else "Right"
        a, b, c = J[n + "Arm"], J[n + "ForeArm"], J[n + "Hand"]
        m = lambda t, u, v: tuple(u + (v - u) * t)
        return [tuple(a), m(.38, a, b), m(.72, a, b), tuple(b), m(.30, b, c), m(.62, b, c), tuple(c)]
    ARAD = [.092, .096, .088, .071, .083, .071, .052]
    AL, AR = [curve(np.concatenate([np.array(arm_pts(s)), np.array(ARAD)[:, None]], 1), 3) for s in (1, -1)]

    def band_x(P):  # leather cuff below the elbow: sits where the first-person arm has its sleeve roll
        return np.abs(np.abs(P[:, 0]) - .455) - .043

    def arms(P):
        d = np.full(len(P), 9, F)
        for s, C in ((1, AL), (-1, AR)):
            m = P[:, 0] * s > .02
            if m.any():
                q = P[m]
                e = chain(q, C[:, :3], C[:, 3])
                el = J["LeftForeArm" if s > 0 else "RightForeArm"]
                e = smin(e, ell(q, el + A(0, .040, 0), (.050, .040, .042)), .03)            # elbow
                e = smin(e, ell(q, el + A(-s * .085, -.028, -.010), (.075, .062, .066)), .04)  # biceps
                e = smin(e, ell(q, el + A(-s * .085, .040, .0), (.080, .058, .068)), .04)      # triceps
                d[m] = e
        return d - F(.0055) * step(.004, -.003, band_x(P))

    # ------------------------------------------------------------ head
    EYE, ER = (.0680, -.1480, 1.503), .0400

    def lids(q):
        p = q - A(*EYE)
        sh = np.maximum(sphere(q, EYE, ER + .0062), -sphere(q, EYE, ER - .002))
        t = p[:, 0]
        top = p[:, 2] - (.0150 + .22 * t - 3.0 * t * t)      # heavy upper lid, low at the nose
        bot = -.0200 - .04 * t + 3.0 * t * t - p[:, 2]
        return np.maximum(sh, -np.maximum(np.maximum(top, bot), p[:, 1] + .004))

    def ear(q, s):
        """Cauliflower ear; q is mirrored space, s the sign of the real side."""
        R = rotm(0, 0, 24) @ rotm(0, 10, 0)
        c = (.196, .020, 1.485)
        p = (q - A(*c)) @ R
        d = ell(p, (0, 0, 0), (.019, .042, .056))
        d = smin(d, ell(p, (.002, -.010, -.042), (.016, .022, .022)), .012)                # lobe
        rim = torus(p, (.010, .004, .006), .039, .0095, rotm(0, 90, 0), (1.22, 1))
        rim = np.maximum(rim, -(p[:, 1] + .034))
        d = smin(d, rim, .008)
        d = smax(d, -ell(p, (.021, -.006, .000), (.015, .020, .026)), .008)                # bowl
        d = smin(d, ell(p, (.006, -.004, .018), (.016, .008, .018)), .008)                 # lump of an old fight
        return d

    def head0(P):  # skull without the fine features, for what lies on it
        q = mx(P)
        d = ell(q, (0, .018, 1.565), (.184, .196, .188))
        d = smin(d, ell(q, (0, -.012, 1.415), (.187, .166, .140)), .085)                    # broad jaw
        d = smin(d, ell(q, (0, .115, 1.375), (.135, .085, .085)), .05)                      # nape
        d = smin(d, cone(q, (.0, -.170, 1.552), (.112, -.118, 1.560), .034, .030), .035)    # brow ridge
        return d

    def head(P):
        q = mx(P)
        d = head0(P)
        d = smin(d, ell(q, (.100, -.122, 1.432), (.066, .056, .050)), .035)                 # cheeks
        d = smax(d, -ell(q, (.067, -.192, 1.505), (.054, .040, .040)), .022)                # sockets
        d = smin(d, lids(q), .0085)
        d = smin(d, chain(q, [(.032, -.178, 1.474), (.066, -.185, 1.464), (.100, -.160, 1.474)], [.007, .010, .006]), .013)  # bags
        # boxer's nose: broad, bent to one side
        b = P - A(.007, 0, 0) * bell(P[:, 2], 1.485, .03)[:, None]
        n = chain(b, [(0, -.165, 1.545), (0, -.193, 1.505), (0, -.222, 1.462)], [.021, .023, .032], .02)
        n = smin(n, ell(P, (0, -.237, 1.447), (.047, .042, .037)), .02)
        m = q
        n = smin(n, ell(m, (.043, -.208, 1.437), (.027, .031, .024)), .013)
        n = smax(n, -ell(m, (.022, -.232, 1.408), (.0115, .017, .012)), .007)
        n = n - .0045 * bell(P[:, 2], 1.500, .012) * bell(P[:, 0], .006, .02)
        d = smin(d, n, .020)
        d = smin(d, ear(q, 1), .012)
        # mouth: a lopsided grin cut into the beard
        d = smax(d, -mouth_hole(P), .006)
        # skin rolls at the back of the skull
        r = P[:, 2] - 1.395 + .012 * np.cos(P[:, 0] * 12)
        d = d + (.0075 * bell(r, 0, .008) + .0065 * bell(r, .044, .0075)) * step(.07, .13, P[:, 1]) * step(.15, .09, q[:, 0])
        # forehead creases, and a dent
        w = P[:, 2] + .010 * np.cos(P[:, 0] * 20) - .08 * np.abs(P[:, 0])
        d = d + (.0030 * bell(w, 1.601, .0042) + .0026 * bell(w, 1.622, .0038)) * step(.09, .05, q[:, 0]) * step(0, -.05, P[:, 1])
        d = d + .0045 * bell(P[:, 0], .010, .0045) * bell(P[:, 2], 1.555, .013) * step(0, -.05, P[:, 1])     # frown line
        return d

    MZ = lambda x: 1.356 + .16 * np.clip(x, -.02, .06) + 1.2 * (x * x) * (x > 0) - .4 * x * x * (x < 0)

    def mouth_hole(P):
        z = P[:, 2] - MZ(P[:, 0])
        hh = .0175 + .10 * np.clip(P[:, 0], -.04, .05) * .9
        return np.maximum(np.maximum(np.abs(z) - hh * np.sqrt(np.clip(1 - (P[:, 0] / .062) ** 2, 0, 1)), np.abs(P[:, 0]) - .060), P[:, 1] + .135)

    def lip(P):
        x = np.linspace(-.056, .060, 9)
        hh = .0175 + .10 * np.clip(x, -.04, .05) * .9
        z = MZ(x) - hh * np.sqrt(np.clip(1 - (x / .0625) ** 2, 0, 1)) - .006
        y = -.190 + 1.6 * x * x
        d = chain(P, np.stack([x, y, z], 1), [.004, .006, .008, .009, .0095, .009, .008, .006, .004], .004)
        return d

    TW = .0175

    def teeth(P):
        r = np.hypot(P[:, 0], (P[:, 1] + .105) * .9)
        u = np.arctan2(P[:, 0], -(P[:, 1] + .105)) * .070
        z = P[:, 2] - MZ(P[:, 0])
        d = np.maximum(np.abs(r - .071) - .007, np.abs(z - .006) - .019)
        gap = np.abs((u / TW) % 1 - .5) * TW
        d = smax(d, gap - TW * .5 + .0016, .004)
        return np.maximum(d, P[:, 1] + .115)

    # beard: thick clumps running down from the ears and the lip to the chest
    def beard_uv(P):
        a = np.arctan2(P[:, 0], -(P[:, 1] - .02))
        w = .035 * (vnoise(P, (6, 6, 9), 13) - .5)
        r = np.hypot(P[:, 0], P[:, 1] - .02)
        fan = 1 + .55 * np.clip(1.30 - P[:, 2], 0, .3)
        return (a * .17 / fan + w), P[:, 2] + .25 * r

    TIPS = [(-.112, -.105, 1.170, .032), (-.080, -.150, 1.128, .036), (-.040, -.178, 1.100, .036), (.004, -.188, 1.076, .038),
            (.046, -.176, 1.106, .036), (.086, -.146, 1.134, .036), (.116, -.100, 1.176, .032)]

    def beard(P):
        q = mx(P)
        u, v = beard_uv(P)
        d = chain(q, [(.187, -.018, 1.478), (.183, -.040, 1.410), (.150, -.085, 1.330), (.080, -.135, 1.270)], [.018, .036, .062, .080], .05)
        d = smin(d, ell(q, (0, -.128, 1.290), (.140, .098, .092)), .05)
        d = smin(d, ell(q, (0, -.140, 1.200), (.118, .080, .088)), .05)
        for i, (x, y, z, r) in enumerate(TIPS):  # tapering locks, each bent its own way
            b = .018 * math.sin(i * 2.3)
            d = smin(d, chain(P, [(x * .92, y * .95, 1.235), (x + b, y - .006, (1.235 + z) / 2), (x + b * .2, y + .010, z)], [r * 1.15, r * .85, .005], .02), .016)
        d = d - .020 * (locks(u, v, .034, 5) - .75) - .006 * (locks(u, v, .013, 6) - .7)
        # clear of the lower lip and the open mouth
        c = np.maximum(np.abs(P[:, 0] - .002) - .064, np.abs(P[:, 2] - 1.346) - .037 + .35 * np.abs(P[:, 0]))
        d = smax(d, -np.maximum(c, P[:, 1] + .10), .012)
        return d

    def moustache(P):
        q = mx(P)
        q[:, 2] = q[:, 2] - .012 * np.clip(P[:, 0] / .06, -1, 1)
        d = chain(q, [(.004, -.226, 1.402), (.040, -.216, 1.392), (.082, -.186, 1.372), (.118, -.146, 1.338), (.126, -.128, 1.300)],
                  [.0165, .023, .021, .016, .006], .012)
        u = q[:, 2] * .9 + .55 * q[:, 0]
        v = q[:, 0]
        return d - .009 * (locks(u, v + np.sign(P[:, 0]), .017, 3) - .7) - .003 * (locks(u, v, .007, 4) - .7)

    def brows(P):
        q = mx(P)
        lift = np.where(P[:, 0] > 0, .009, 0).astype(F) * step(.03, .10, q[:, 0])   # one brow cocked
        q[:, 2] = q[:, 2] - lift
        R = curve([(.016, 1.538, .0105), (.050, 1.552, .0175), (.094, 1.570, .0165), (.140, 1.556, .0040)], 5)
        U = q[:, [0, 2]]
        reg = np.full(len(U), 9, F)
        for i in range(len(R) - 1):
            ba, pa = R[i + 1, :2] - R[i, :2], U - R[i, :2]
            h = np.clip(pa @ ba / F(ba @ ba), 0, 1)
            reg = np.minimum(reg, norm(pa - h[:, None] * ba) - (R[i, 2] + h * (R[i + 1, 2] - R[i, 2])))
        lk = locks(q[:, 2] - .55 * q[:, 0], q[:, 0], .0085, 3)
        d = smax(np.maximum(patch(lambda p: head0(p), P, reg - .004 * lk, .012 + .005 * lk, .012), P[:, 1] + .05), -.02 - head0(P), .002)
        # old scar splits the right brow
        return np.maximum(d, np.where(P[:, 0] < 0, .0045 - np.abs(q[:, 0] - .092 - .35 * (q[:, 2] - 1.57)), -9))

    def ring(P):
        return torus(P, (.206, .004, 1.425), .0145, .0036, rotm(0, 90, 70))

    # ------------------------------------------------------------ relief (normal map only)
    def d_suit(P):
        h = .00035 * cloth_weave(P, 1500) + .0010 * (fbm(P, 26, 3, 5) - .5) * 2
        cr = ridged(P + .03 * (vnoise(P, 9, 3)[:, None] - .5), (8, 8, 44), 14)
        h = h + .0013 * step(.78, .98, cr) * step(.42, .62, fbm(P, 6, 2, 2))   # hard little creases
        for d, al in suit_seams(P):
            h = h - .0016 * step(.0045, .001, np.abs(d)) + .0009 * stitches(np.abs(d) - .007, al)
        d, al = knee(P)
        h = h + .0022 * step(.002, -.002, d) + .0010 * stitches(d + .007, al)
        d, al = pocket(P)
        h = h + .0022 * step(.0015, -.0015, d) + .0010 * stitches(d + .007, al)
        return h

    def suit_seams(P):
        q = mx(P)
        z = P[:, 2]
        yield np.where(z < .60, P[:, 1] - .078, 9), z                                       # outer leg
        yield np.where((P[:, 1] > .05) & (z > .75), P[:, 0], 9), z                           # middle of the back
        yield np.where((P[:, 1] > .05), z - 1.035 - .02 * np.cos(P[:, 0] * 14), 9), P[:, 0]  # yoke
        yield np.where((P[:, 1] < .05) & (q[:, 0] > open_w(z) + .004), z - 1.030, 9), P[:, 0]
        yield np.where((P[:, 1] < .06) & (z > .68), np.abs(P[:, 0]) - open_w(z) - .020, 9), z   # zip placket

    def knee(P):  # square patch on the left knee
        m = (P[:, 0] > 0) & (P[:, 1] < .06) & (P[:, 2] < .55)
        U = np.stack([P[:, 0] - .152 + .06 * (P[:, 2] - .4), P[:, 2] - .405], 1)
        d, al = polyline(U, [(-.052, -.052), (.050, -.058), (.055, .050), (-.048, .056)], True)
        ins = polygon(U, [(-.052, -.052), (.050, -.058), (.055, .050), (-.048, .056)])
        return np.where(m, ins, 9), al

    def pocket(P):  # breast pocket on the right side
        m = (P[:, 0] < 0) & (P[:, 1] < .0)
        U = np.stack([-P[:, 0] - .180, P[:, 2] - .925], 1)
        pts = [(-.045, .045), (.045, .045), (.043, -.038), (0, -.052), (-.043, -.038)]
        _, al = polyline(U, pts, True)
        return np.where(m, polygon(U, pts), 9), al

    def d_vest(P):
        rib = np.sin(np.arctan2(P[:, 0], -P[:, 1] + .02) * 190)
        v = step(-.002, .004, vneck(P))
        nk = vneck(P)
        h = v * (.00055 * rib + .0035 * (fbm(P, (9, 9, 14), 2, 3) - .5))
        h = h + .0030 * step(-.001, .003, nk) * step(.016, .013, nk)
        h = h - .0045 * bell(np.hypot(P[:, 0], P[:, 2] - .800), 0, .012) * step(0, -.1, P[:, 1])       # navel
        return h + (1 - v) * .0006 * vnoise(P, 120, 3)

    def d_belt(P):
        e = P[:, 2] - BZ(P)
        a = np.arctan2(P[:, 0], -P[:, 1])
        h = -.0012 * step(.0022, .0008, np.abs(np.abs(e) - .025)) + .0009 * fbm(P, 60, 3, 2)
        hole = np.hypot(((a * .30 + .012) % .042) - .021, e)
        h = h - .004 * step(.0062, .0035, hole) * ((P[:, 1] < 0) & (np.abs(a) > .24) & (np.abs(a) < 1.0))
        return h - .0012 * step(.86, .98, ridged(P, (16, 16, 110), 3))

    def d_skin(P):
        return .00035 * vnoise(P, 260, 1) + .00055 * ridged(P, (60, 60, 90), 2)

    def d_arm(P):
        x = np.abs(P[:, 0])
        h = .0004 * vnoise(P, 260, 1)
        v = ridged(P + .02 * (vnoise(P, 18, 4)[:, None] - .5), (7, 24, 24), 9)     # veins
        h = h + .0016 * step(.93, .99, v) * step(.50, .54, x) * step(.70, .64, x)
        for i in (1, 2, 3):                                                          # knuckles
            for f in ("Index", "Middle", "Ring", "Pinky"):
                for s in ("Left", "Right"):
                    j = J["%sHand%s%d" % (s, f, i)]
                    r = np.abs(P[:, 0] - j[0])
                    m = (np.abs(P[:, 1] - j[1]) < .02) & (P[:, 2] > j[2]) & (r < .016)
                    h = h - m * .0009 * (.5 + .5 * np.cos(r / .0045 * 2 * math.pi)) * step(.016, .008, r)
        b = band_x(P)
        h = h + step(.002, -.001, b) * (.0010 * fbm(P, 70, 3, 6) - .0016 * step(.0022, .0010, np.abs(b + .008)))
        return h

    def d_head(P):
        q = mx(P)
        h = .00045 * vnoise(P, 240, 1) + .0005 * ridged(P, (50, 50, 90), 2) * step(1.50, 1.60, P[:, 2])
        a = np.degrees(np.arctan2(P[:, 2] - 1.500, q[:, 0] - .098))
        r = np.hypot(P[:, 2] - 1.500, q[:, 0] - .098)
        crow = (.5 + .5 * np.cos(a * math.pi / 13)) ** 6
        h = h - .0016 * crow * step(.012, .02, r) * step(.055, .035, r) * (np.abs(a) < 48) * (P[:, 1] < 0)
        # smile fold from the nose
        d, _ = polyline(q[:, [0, 2]], [(.056, 1.452), (.082, 1.425), (.098, 1.392)])
        h = h - .0026 * bell(d, 0, .0045) * (P[:, 1] < 0)
        h = h + .0022 * bell(scar(P), 0, .0028)
        return h

    def scar(P):  # through the right brow down to the cheek
        d, _ = polyline(P[:, [0, 2]], [(-.080, 1.600), (-.093, 1.560), (-.104, 1.520), (-.112, 1.470)])
        return np.where(P[:, 1] < 0, d, 9)

    def d_beard(P):
        u, v = beard_uv(P)
        return .0022 * strands(u, v, 3, 170, .10)

    def d_mous(P):
        q = mx(P)
        return .0018 * strands(q[:, 2] * .9 + .55 * q[:, 0], q[:, 0] + .3 * np.sign(P[:, 0]), 4, 190, .10)

    def d_brow(P):
        q = mx(P)
        return .0018 * strands(q[:, 2] - .55 * q[:, 0], q[:, 0], 6, 200, .12)

    # ------------------------------------------------------------ paint
    def p_suit(c):
        P, z = c.P, c.P[:, 2]
        col = cloth(c, ORANGE, ORANGE_LT, ORANGE_DK, seed=1)
        col = mix(col, ORANGE_LT * A(1, .96, .9), step(.0005, .0022, c.h) * .30)
        fade = step(.62, .95, np.clip(c.up, 0, 1)) * .35 + .25 * step(-.05, -.30, P[:, 1]) * bell(z, .82, .12)
        col = mix(col, hexc("#DE8C4C"), fade * step(.3, .6, vnoise(P, 11, 6)))
        for d, al in suit_seams(P):
            col = mix(col, ORANGE_DK, step(.006, .001, np.abs(d)) * .75)
            col = mix(col, hexc("#F2B878"), stitches(np.abs(d) - .007, al) * .8)
        d, al = knee(P)
        pt = step(.0015, -.0015, d)
        col = mix(col, cloth(c, hexc("#A9551F"), hexc("#C77A3C"), ORANGE_DK, seed=8), pt)
        col = mix(col, ORANGE_DK * .8, bell(d, .002, .003) * .8)
        col = mix(col, hexc("#EBD9B0"), stitches(d + .007, al, .013, .0017) * .95)
        d, al = pocket(P)
        col = mix(col, ORANGE_DK, bell(d, .002, .0028) * .8)
        col = mix(col, hexc("#F2B878"), stitches(d + .007, al) * .8)
        col = mix(col, ORANGE_DK, (step(.0022, .0008, np.abs(P[:, 2] - .945)) * (d < 0)) * .7)
        # broad arrow stencilled on the back, half washed out
        ar = np.minimum(np.maximum(np.abs(P[:, 0]) - .0085, np.abs(z - .905) - .072),
                        np.maximum(np.abs((.975 - z) - np.abs(P[:, 0]) * .95) - .0125, np.abs(P[:, 0]) - .058))
        paint = step(.0015, -.0015, ar) * (P[:, 1] > .05) * step(.30, .52, fbm(P, 45, 3, 12)) * step(-.0006, .0004, c.h)
        col = mix(col, hexc("#2E2420"), paint * .72)
        # torn armholes: bleached, stringy rim
        a = armhole(P)
        fr = step(.030, .004, a) * (np.abs(P[:, 0]) > .2)
        col = mix(col, hexc("#E9B27C"), fr * (.35 + .6 * ridged(P, (20, 160, 160), 7)))
        # dirt: hems, knees, seat, under the arms, grease on the belly sides
        g = step(.32, .17, z) * .70 + bell(z, .40, .05) * step(.02, -.04, P[:, 1]) * .50
        g = g + bell(z, .63, .07) * step(.16, .26, P[:, 1]) * .30 + step(.66, .84, vnoise(P, 6, 31)) * .35 + .06
        col = grime(col, c, np.clip(g, 0, 1))
        sweat = bell(np.hypot(mx(P)[:, 0] - .262, z - .985), 0, .05) * .5
        col = mix(col, ORANGE_DK, sweat)
        return dict(col=col, rough=.82 - .10 * c.edge)

    def p_inner(c):
        P, z = c.P, c.P[:, 2]
        nk = vneck(P)
        v = step(-.001, .002, nk)
        s = skin(c, SKIN, 3, bell(z, 1.12, .05) * .25)
        w8 = P + .020 * (np.stack([vnoise(P, 45, k) for k in (5, 6, 7)], 1) - .5)
        hair = step(.62, .74, vnoise(w8, (210, 210, 48), 8)) * step(.35, .55, fbm(P, 30, 2, 4)) * bell(P[:, 0], 0, .075) * step(1.16, 1.09, z) * step(0, -.05, P[:, 1])
        s = mix(s, HAIR, hair * .75)
        w = mix(hexc("#DAD3C1"), hexc("#F0EADB"), step(.4, .7, fbm(P, 9, 3, 2)))
        w = w * (1 + .07 * np.sin(np.arctan2(P[:, 0], -P[:, 1] + .02) * 190))[:, None]
        w = mix(w, hexc("#B7AB92"), step(.0025, .0008, np.abs(nk - .0145)) * .8)
        st = step(.60, .74, vnoise(P, 13, 17)) * bell(z, .88, .10)                                 # gravy and sweat
        w = mix(w, hexc("#A98A55"), st * .55)
        w = mix(w, hexc("#8E7440"), bell(np.hypot(P[:, 0] + .035, (z - .93) * .8), 0, .022) * .55)
        w = mix(w, hexc("#8A7C64"), bell(np.hypot(P[:, 0], z - .800), 0, .014) * .7 * (P[:, 1] < 0))
        w = grime(w, c, np.clip(.10 + .35 * step(.80, .70, z), 0, 1), hexc("#7A684C"), 18)
        return dict(col=mix(s, w, v), rough=mix(F(.55), F(.88), v))

    def leather(c, base=LEATHER, light=hexc("#8A6442"), seed=0):
        v = fbm(c.P, 24, 3, seed)
        col = mix(base, base * 1.35, step(.45, .75, v))
        col = mix(col, light, np.clip(c.edge * 1.3 * (.4 + v), 0, 1) * .8)
        col = mix(col, light, step(.70, .86, vnoise(c.P @ rotm(20, 35, 15), (260, 26, 40), seed + 2)) * step(.45, .65, v) * .45)   # scratches
        return mix(col, hexc("#1F1510"), step(.86, .98, ridged(c.P, (16, 16, 110), 3)) * .4)

    def p_belt(c):
        e = c.P[:, 2] - BZ(c.P)
        col = leather(c, hexc("#3E2A1E"))
        col = mix(col, hexc("#C9A66B"), stitches(np.abs(e) - .025, np.arctan2(c.P[:, 0], -c.P[:, 1]) * .3, .010, .0013) * .75)
        col = mix(col, hexc("#120C09"), step(-.001, -.003, c.h))
        return dict(col=col, rough=.52)

    def metal(c, base=BRASS, dark=hexc("#5A3E17"), light=hexc("#F1CF7E"), seed=0, rough=.34):
        v = fbm(c.P, 60, 3, seed)
        col = mix(base, dark, step(.50, .30, v) * .7)
        col = mix(col, light, np.clip(c.edge * 1.4, 0, 1) * .8)
        return dict(col=col, rough=rough + .25 * step(.5, .3, v), metal=.85)

    p_buckle = lambda c: metal(c)
    p_slide = lambda c: metal(c, hexc("#9A9489"), hexc("#4D473F"), hexc("#DDD8CC"), 2, .38)

    def d_zip(P):
        e = np.abs(P[:, 0]) - open_w(P[:, 2])
        return .0022 * step(.30, .22, np.abs((P[:, 2] / .0090 + .5 * (P[:, 0] > 0)) % 1 - .5)) * step(.0066, .0054, np.abs(e))

    def p_zip(c):
        m, t = p_slide(c), step(.0006, .0016, c.h)
        return dict(col=mix(hexc("#3A2A20"), m["col"], t), rough=mix(F(.85), m["rough"], t), metal=.85 * t)

    def p_card(c):
        q = card_l(c.P)
        paper = (np.abs(q[:, 0]) < .0440) & (np.abs(q[:, 2]) < .0265) & (q[:, 1] > 0)
        rim = metal(c, hexc("#8E8A82"), hexc("#4A443C"), hexc("#D6D2C8"), 3, .4)
        w = CARD_W * (1 - .05 * vnoise(c.P, 60, 2))[:, None]
        w = mix(w, hexc("#B9AA88"), step(.5, 1.0, np.maximum(np.abs(q[:, 0]) / .0440, np.abs(q[:, 2]) / .0265)) ** 2 * .30)
        p = paper.astype(F)
        return dict(col=mix(rim["col"], w, p), rough=mix(rim["rough"], F(.7), p), metal=.8 * (1 - p))

    def p_boots(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        b = leather(c, hexc("#43342A"), hexc("#94765A"), 4)
        toe = step(-.075, -.090, P[:, 1]) * step(.045, .055, z)
        b = mix(b, leather(c, hexc("#5E4631"), hexc("#B8956C"), 5), toe * .8)                         # scuffed toe cap
        b = mix(b, hexc("#15100C"), bell(P[:, 1], -.082, .0025) * step(.045, .055, z))
        lc = laces(q - A(.166, .018, 0), .178)
        b = mix(b, hexc("#1A130E"), bell(lc, .003, .003) * .7)
        b = mix(b, hexc("#C9B184"), step(.0015, -.0010, lc) * .9)
        s = mix(hexc("#1C1815"), hexc("#574A3D"), c.edge * .8)
        sole = step(.047, .042, z)
        col = mix(b, s, sole)
        col = mix(col, hexc("#C9A66B"), stitches(z - .049, np.arctan2(q[:, 0] - .166, P[:, 1]) * .13, .010, .0013) * .7)
        col = grime(col, c, np.clip(step(.10, .0, z) * .8 + .12, 0, 1), hexc("#6A5238"), 26)
        return dict(col=col, rough=mix(F(.55), F(.88), np.clip(sole + step(.08, .02, z), 0, 1)))

    # -- tattoos: drawn on the top of the forearm (u along the arm toward the hand, v across, metres)
    INK = hexc("#1F3A4A")

    def anchor(U):
        x, y = U[:, 0], U[:, 1]              # y up
        d = np.abs(np.hypot(x, y - .034) - .0075) - .0026
        d = np.minimum(d, np.maximum(np.abs(x) - .0032, np.abs(y + .003) - .031))
        d = np.minimum(d, np.maximum(np.abs(y - .017) - .0030, np.abs(x) - .0165))
        r = np.hypot(x, y + .008)
        arc = np.maximum(np.abs(r - .0265) - .0034, y + .012)
        d = np.minimum(d, arc)
        for s in (1, -1):
            d = np.minimum(d, polygon(np.stack([x * s, y], 1), [(.0165, -.012), (.0355, -.014), (.0290, .004)]))
        rope = np.abs(x - .011 * np.sin(y * 150)) - .0014
        return d, np.maximum(rope, np.abs(y + .004) - .030)

    def tattoo(P):
        ink, red = np.zeros(len(P), F), np.zeros(len(P), F)
        for s in (1, -1):
            n = "Left" if s > 0 else "Right"
            m = np.where((P[:, 0] * s > .20) & (np.abs(P[:, 0]) < .66))[0]
            if not len(m):
                continue
            q = P[m]
            a, b, w = J[n + "Arm"], J[n + "ForeArm"], J[n + "Hand"]
            up = q[:, 2] - np.interp(q[:, 0] * s, [a[0] * s, b[0] * s, w[0] * s], [a[2], b[2], w[2]])
            yy = q[:, 1] - np.interp(q[:, 0] * s, [a[0] * s, b[0] * s, w[0] * s], [a[1], b[1], w[1]])
            v = np.arctan2(yy, up) * .064    # round the arm, 0 = top, - = front
            x = q[:, 0] * s
            i, r = np.zeros(len(q), F), np.zeros(len(q), F)
            aa = lambda d, e=.0011: step(e, -e, d)
            if s < 0:                                      # right forearm: anchor, points to the hand
                d, rp = anchor(np.stack([v + .006, -(x - .558)], 1) / 1.30)
                i, r = aa(d), aa(rp) * .8 * (1 - aa(d))
            else:                                          # left forearm: a tally of years, behind bars
                k = np.floor((x - .508) / .0088)
                t = (x - .508) / .0088 % 1 - .5
                bar = np.maximum(np.abs(t * .0088 + .0009 * np.sin(v * 300 + k)) - .0017, np.abs(v + .010) - .019 - .002 * np.sin(k * 5))
                grp = (k >= 0) & (k <= 10) & (k % 6 < 5)
                i = aa(np.where(grp, bar, 9))
                for g in (0, 1):
                    c0 = .508 + (g * 6 + 2.5) * .0088
                    sl = np.abs((v + .010) * .75 + (x - c0) * .75) - .0018
                    i = np.maximum(i, aa(np.maximum(sl, np.abs(x - c0) - .024)))
            # upper arm: heart with a ribbon (left), five-point star (right)
            xu = x - .325
            if s > 0:
                hx, hy = np.abs(v + .012), -(xu)
                hd = np.where(hy > .004, np.hypot(hx - .0125, hy - .004) - .0135, (hx * .78 + (-hy + .004) * .62) - .0205)
                r = np.maximum(r, aa(hd + .003))
                i = np.maximum(i, aa(np.abs(hd) - .0017))
                rb = np.abs(-(xu) - .004 - .003 * np.sin((v + .012) * 90)) - .0062
                rb = np.maximum(rb, np.abs(v + .012) - .037)
                r = r * (1 - aa(rb))
                i = np.maximum(i * (1 - aa(rb + .001)), aa(np.abs(rb) - .0013))
                let = (np.abs(((v + .012) / .0085) % 1 - .5) < .22) & (rb < -.0032) & (np.abs(v + .012) < .026)
                i = np.maximum(i, let * .9)
            else:
                an = np.arctan2(v + .012, -xu)
                rr = np.hypot(v + .012, xu)
                k5 = np.abs(((an / (2 * math.pi) * 5) % 1) - .5) * 2
                sd = rr - (.013 + .021 * k5 ** 1.3)
                i = np.maximum(i, np.maximum(aa(np.abs(sd) - .0018), 0))
                r = np.maximum(r, aa(sd + .004) * .9)
            ink[m], red[m] = i, r
        return ink, red

    def p_arm(c):
        P, x = c.P, np.abs(c.P[:, 0])
        elbow = bell(x, .40, .03) * step(.02, .06, P[:, 1] - .09) * .5
        col = skin(c, SKIN, 5, elbow + .10 * step(.24, .30, x))
        # knuckles, finger tips and palms are redder, the back of the hand is tanned
        for s in ("Left", "Right"):
            for f in ("Thumb", "Index", "Middle", "Ring", "Pinky"):
                for i in (1, 2, 3):
                    j = J["%sHand%s%d" % (s, f, i)]
                    r = norm(P - j)
                    col = mix(col, hexc("#B5583C"), step(.030, .006, r) * .30)
                t = J_tip(s, f)
                r = norm(P - t)
                col = mix(col, hexc("#C0634A"), step(.035, .005, r) * .35)
                # finger nail on the back of the tip
                dv = t - J["%sHand%s3" % (s, f)]
                dv = dv / np.sqrt((dv ** 2).sum())
                up = A(0, 0, 1) if f != "Thumb" else A(0, -.45, .9)
                sd = np.cross(dv, up)
                sd /= np.sqrt((sd ** 2).sum())
                q = P - (t - dv * .010)
                e = np.hypot((q @ dv) / .0095, (q @ sd) / .0085)
                on = (q @ up > .002) & (norm(q) < .03)
                col = mix(col, hexc("#E3B79A"), step(1.05, .85, e) * on * .9)
                col = mix(col, hexc("#5A3322"), bell(e, 1.12, .16) * on * .7)
        # arm hair
        hr = step(.80, .95, ridged(P + .02 * (vnoise(P, 25, 5)[:, None] - .5), (70, 330, 330), 18)) * step(.30, .36, x) * step(.66, .60, x)
        col = mix(col, hexc("#4A2F22"), hr * .16)
        ink, red = tattoo(P)
        old = .72 + .28 * vnoise(P, 90, 6)
        col = mix(col, hexc("#A63A2C"), red * .72 * old)
        col = mix(col, INK, ink * .84 * old)
        # leather wrist guard under the elbow, two rows of stitches and studs
        b = band_x(P)
        on = step(.0015, -.0015, b)
        L = leather(c, hexc("#4A3020"), hexc("#94683F"), 7)
        a = np.arctan2(P[:, 1] - .10, P[:, 2] - 1.062)
        L = mix(L, hexc("#D8B67C"), stitches(b + .008, a * .08, .010, .0014) * .8)
        st = np.hypot(((a * .08) % .032) - .016, x - .455)
        L = mix(L, hexc("#171009"), step(.0100, .0085, st) * .8)
        L = mix(L, hexc("#D9B45C"), step(.0078, .0062, st))
        L = mix(L, hexc("#FFF0BE"), step(.0040, .0015, np.hypot(((a * .08) % .032) - .018, x - .453)) * .8)
        col = mix(col, SKIN * A(.62, .5, .45), bell(b, .004, .005) * .7)
        col = mix(col, L, on)
        col = grime(col, c, np.clip(.10 + .15 * step(.70, .80, x), 0, 1) * (1 - on), hexc("#6B432C"), 30)
        stud = step(.0078, .0062, st) * on
        return dict(col=col, rough=mix(F(.56), F(.5), on), metal=stud * .8)

    def J_tip(s, f):
        """Finger tip: the farthest V3 vertex along the last bone."""
        k = (s, f)
        if k not in tips:
            j = J["%sHand%s3" % (s, f)]
            d = j - J["%sHand%s2" % (s, f)]
            d = d / np.sqrt((d ** 2).sum())
            own = [i for i, n in enumerate(ch.bones) if n.startswith(PRE + "%sHand%s" % (s, f))]
            q = ch.v3_co[ch.v3_w[:, own].sum(1) > .6]
            al = (q - j) @ d
            tips[k] = q[al > al.max() - .010].mean(0) + d * .004
        return tips[k]
    tips = {}

    def p_head(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        nose = step(.050, .020, norm((P - A(0, -.245, 1.447)) / A(1.1, 1, 1)))
        blush = nose * .62 + bell(np.hypot(q[:, 0] - .108, z - 1.440), 0, .036) * fr * .42
        blush = blush + step(.190, .205, q[:, 0]) * .45 + .16 * bell(z, 1.70, .05)
        col = skin(c, SKIN, 7, blush)
        # stubble shadow of the shaved skull and round the beard
        hl = z - 1.555 - .055 * np.cos(np.clip(P[:, 1] * 9, -3, 3)) + .20 * np.clip(-P[:, 1] - .02, 0, 1)
        sh = step(-.09, .02, hl + .05) * step(-.10, .03, P[:, 1]) * .40
        sh = np.maximum(sh, step(.20, .13, q[:, 0]) * 0)
        jaw = step(1.445, 1.395, z) * fr * .75
        dots = .45 + .55 * step(.35, .75, vnoise(P, 420, 3))
        col = mix(col, hexc("#5E4A42"), np.maximum(sh, jaw) * dots)
        # darker lids and tired sockets, lighter forehead and nose bridge
        eye = np.hypot((q[:, 0] - .066) / 1.25, z - 1.500)
        col = mix(col, hexc("#8A4B35"), step(.055, .022, eye) * fr * .42)
        col = mix(col, SKIN * A(1.16, 1.14, 1.10), bell(np.hypot(P[:, 0], (z - 1.665) * .8), 0, .06) * .35)
        col = mix(col, hexc("#4E2A1C"), step(-.0008, -.0022, c.h) * .35)
        d, _ = polyline(q[:, [0, 2]], [(.056, 1.452), (.082, 1.425), (.098, 1.392)])
        col = mix(col, hexc("#7A3D28"), bell(d, 0, .005) * fr * .45)
        # nostrils, mouth cavity, scar
        nos = ell(q, (.022, -.236, 1.408), (.0125, .017, .012))
        col = mix(col, hexc("#33150E"), step(.0035, -.001, nos))
        m = mouth_hole(P)
        col = mix(col, hexc("#7E3328"), step(.012, .002, m) * .7)
        col = mix(col, hexc("#260C0A"), step(.002, -.002, m))
        s = scar(P)
        col = mix(col, hexc("#E7B196"), step(.0042, .0018, s) * .85)
        col = mix(col, hexc("#9A4A36"), bell(s, .0058, .0020) * .6)
        # ear bowl
        e = ell((q - A(.196, .020, 1.485)) @ (rotm(0, 0, 24) @ rotm(0, 10, 0)), (.021, -.006, 0), (.016, .021, .027))
        col = mix(col, hexc("#7C3A28"), step(.004, -.003, e) * .65)
        col = grime(col, c, .10 * np.ones(len(P), F), hexc("#7A4A30"), 24)
        return dict(col=col, rough=np.clip(.50 - .12 * nose - .10 * step(1.62, 1.72, z), .2, 1))

    def p_hair(base, light, seed=0):
        def f(c):
            s = np.clip(c.h / .0021, 0, 1)
            v = fbm(c.P, (18, 18, 9), 2, seed)
            col = mix(base * .75, base * 1.5, s)
            col = mix(col, light, step(.55, .95, s) * step(.40, .70, v) * .75)
            grey = step(.55, .80, vnoise(c.P * A(1, 1, .25), 60, seed + 9)) * bell(c.P[:, 0], 0, .05) * step(1.34, 1.25, c.P[:, 2]) * step(1.05, 1.12, c.P[:, 2])
            col = mix(col, hexc("#8C8279"), grey * s * .55)
            col = mix(col, light, c.edge * .35)
            return dict(col=col, rough=.62 - .12 * s)
        return f

    def p_lip(c):
        v = ridged(c.P, (330, 60, 60), 3)
        col = mix(hexc("#95503C"), hexc("#B8705A"), step(.3, .9, c.up * .5 + .5))
        return dict(col=mix(col, hexc("#6E2C24"), step(.75, .95, v) * .5), rough=.38)

    def p_teeth(c):
        u = np.arctan2(c.P[:, 0], -(c.P[:, 1] + .105)) * .070
        k = np.floor(u / TW)
        gap = np.abs((u / TW) % 1 - .5) * 2
        gold = k == 1
        col = mix(hexc("#E7DCBB"), hexc("#CDB57F"), _RNDK(k) * .6)
        col = mix(col, hexc("#8A6A3E"), step(.80, 1.0, gap) * .8)
        z = c.P[:, 2] - MZ(c.P[:, 0])
        col = mix(col, hexc("#A2553F"), step(.016, .022, z) * .8)
        g = mix(GOLD, hexc("#FFE79A"), bell(gap, .25, .25) * .7)
        g = mix(g, hexc("#8A5A14"), step(.80, 1.0, gap) * .8)
        col = mix(col, g, gold.astype(F))
        return dict(col=col, rough=np.where(gold, .16, .30).astype(F), metal=np.where(gold, .9, 0).astype(F))

    def _RNDK(k):
        return (np.sin(k * 12.9898) * 43758.5453 % 1).astype(F)

    # ------------------------------------------------------------ parts
    HB = ((-.30, -.32, 1.24), (.30, .27, 1.80))
    ch.add(Part("head", head, HB, p_head, 5400, d_head, "Head", .0036, uv=1.35, shade=.95))
    ch.add(Part("beard", beard, ((-.26, -.30, 1.05), (.26, .08, 1.53)), p_hair(HAIR, HAIR_LT, 1), 4200, d_beard, "Head", .0036, uv=1.0, shade=.8,
                keep=lambda V: V[:, 1] < -.10))
    ch.add(Part("moustache", moustache, ((-.16, -.27, 1.27), (.16, -.08, 1.44)), p_hair(HAIR, HAIR_LT, 2), 1300, d_mous, "Head", .0028, uv=1.1, shade=.7))
    ch.add(Part("brows", brows, ((-.16, -.25, 1.50), (.16, -.10, 1.61)), p_hair(HAIR, HAIR_LT, 3), 800, d_brow, "Head", .0026, uv=1.1, shade=.5, cast=False))
    ch.add(Part("eyes", lambda P: sphere(mx(P), EYE, ER), ((-.12, -.20, 1.45), (.12, -.09, 1.56)), paint_eye(hexc("#6E4A26"), EYE, ER, (.04, -1, .0)), 560,
                None, "Head", .004, uv=1.9, shade=.35, brush=.2, cast=False))
    ch.add(Part("teeth", teeth, ((-.09, -.21, 1.33), (.09, -.09, 1.41)), p_teeth, 420, None, "Head", .0022, uv=1.6, shade=.5, brush=.3, cast=False))
    ch.add(Part("lip", lip, ((-.08, -.23, 1.31), (.08, -.14, 1.39)), p_lip, 360, None, "Head", .0026, uv=1.4, shade=.5, cast=False))
    ch.add(Part("earring", ring, ((.17, -.03, 1.40), (.24, .04, 1.45)), lambda c: metal(c, GOLD, hexc("#8A5A14"), hexc("#FFE79A"), 1, .22), 260, None, "Head", .0018,
                uv=1.0, shade=.3, cast=False))
    def body_mix(V, W, ix):
        # the belly hangs on hips and spine only and bends softly; the cloth round the card follows the card's bone
        b = step(.60, .68, V[:, 2]) * step(1.02, .94, V[:, 2])
        z = V[:, 2]
        t = [step(.86, .66, z), None, step(.80, .98, z) * step(1.12, .98, z), step(.94, 1.08, z)]
        t[1] = np.clip(1 - t[0] - t[2] - t[3], 0, 1)
        G = np.zeros_like(W)
        for k, n in enumerate(("Hips", "Spine", "Spine1", "Spine2")):
            G[:, ix[n]] = t[k]
        G /= G.sum(1, keepdims=True)
        W = W + (G - W) * b[:, None]
        c = step(.13, .05, norm(V - CC))
        C = np.zeros_like(W)
        C[:, ix[CARD_BONE]] = 1
        return W + (C - W) * c[:, None]
    ch.carrier(lambda P: smin(smin(torso(P), neck(P), .05), legs(P), .055), ((-.36, -.42, .10), (.36, .36, 1.34)), 14, bone_mix=body_mix)
    ch.add(Part("inner", inner, ((-.33, -.40, .60), (.33, .30, 1.34)), p_inner, 2200, d_vest, None, .0065, smooth=4))
    ch.add(Part("suit", suit, ((-.36, -.42, .13), (.36, .36, 1.27)), p_suit, 7600, d_suit, None, .0056, smooth=4))
    ch.add(Part("collar", collar, ((-.26, -.30, .98), (.26, .32, 1.28)), p_suit, 900, d_suit, None, .0045, smooth=4))
    ch.add(Part("belt", belt, ((-.36, -.42, .55), (.36, .36, .86)), p_belt, 1100, d_belt, None, .0050, smooth=6))
    ch.add(Part("buckle", buckle, (BK - .08, BK + .08), p_buckle, 420, None, "rigid", .0026, uv=1.3, cast=False))
    ch.add(Part("zipper", zipper, ((-.15, -.42, .66), (.15, .0, 1.12)), p_zip, 520, d_zip, None, .0030, uv=.8, smooth=4, hide=False, cast=False))
    ch.add(Part("slider", slider, (ZP - .07, ZP + .04), p_slide, 240, None, "rigid", .0024, cast=False, hide=False))
    ch.add(Part("card", card, (CC - .075, CC + .075), p_card, 460, None, CARD_BONE, .0024, uv=1.5, shade=.5, brush=.4, cast=False, hide=False))
    ch.add(Part("boots", boots, ((-.28, -.21, -.01), (.28, .24, .22)), p_boots, 2600, lambda P: .0008 * fbm(P, 70, 3, 1), None, .0042, smooth=2, carry=False))
    ch.add_v3_arms(p_arm, arms, d_arm, puff=.0022)

    LAMP = (0, .030, 1.640)
    info = dict(row="Prisoner_1", **ch.look(card=(CC + CN * .0042, CN, CUP), lamp=LAMP, name="Koca"))
    return ch, info, LAMP


# ================================================================================================ 2 SIRIK
def sirik():
    ch = Character("Prisoner_G50_2", rig="prisoner")
    J, TIPS = ch.J, finger_tips(ch)
    SKIN = hexc("#E3B08E")
    RED, GINGER, GINGER_LT = hexc("#C8604A"), hexc("#A33E14"), hexc("#EE8A3C")
    INKY, CREAM = hexc("#2C2A30"), hexc("#E2D8C0")

    # ------------------------------------------------------------ body volumes: a coat rack
    Z_ = [.54, .62, .74, .86, .96, 1.05, 1.12]

    def shirt0(P):
        q = mx(P)
        d = loft(P, Z_, [.176, .166, .150, .152, .166, .150, .075], [.134, .124, .108, .108, .116, .098, .060], [.070, .070, .074, .078, .082, .094, .105])
        d = smax(d, P[:, 2] - 1.105, .05)
        d = smin(d, smax(legs(P) - F(.012), P[:, 2] - .74, .03), .04)              # hangs over the hips
        d = smin(d, cone(q, (.05, .105, 1.075), (.215, .120, 1.066), .058, .050), .05)
        return d

    def neck(P):
        q = mx(P)
        d = chain(P, curve([(0, .105, 1.02, .070), (0, .098, 1.10, .060), (0, .078, 1.19, .053), (0, .048, 1.33, .056)], 4)[:, :3],
                  curve([(0, .105, 1.02, .070), (0, .098, 1.10, .060), (0, .078, 1.19, .053), (0, .048, 1.33, .056)], 4)[:, 3])
        d = smin(d, ell(P, (0, .026, 1.196), (.013, .017, .020)), .018)                        # adam's apple
        d = smin(d, cone(q, (.016, .012, 1.094), (.150, .070, 1.112), .010, .010), .022)        # collar bones
        return smin(d, cone(q, (.040, .060, 1.235), (.014, .022, 1.105), .011, .008), .016)     # neck cords

    def neckline(P):  # > 0 where there is shirt: a worn out, sagging collar
        return 1.088 - .062 * bell(P[:, 0], .012, .062) * (P[:, 1] < .10) - P[:, 2]

    def drape(P, amp=1.0, seed=0):
        """Cloth hanging from the shoulders of someone too thin for it."""
        a = np.arctan2(P[:, 0], -(P[:, 1] - .08))
        z = P[:, 2]
        w = (.5 + .5 * np.sin(a * 9 + 5 * vnoise(P, (5, 5, 2.2), seed))) ** 1.7
        f = .011 * w * step(.98, .70, z)
        f = f + ring_folds(P, z, .008, .070, bell(z, .77, .07), seed + 3, .35 * np.sin(a + 1))
        return f * amp

    def shirt(P):
        d = shirt0(P) - F(.004) - drape(P, 1.0, 21)
        hem = .578 + .016 * np.cos(np.arctan2(P[:, 0], -P[:, 1]) * 2) + .008 * vnoise(P, 14, 4)
        d = smax(d, hem - P[:, 2], .006)
        return smax(d, -neckline(P), .006)

    def inner(P):
        return np.minimum(shirt(P), smin(neck(P), shirt0(P) + .004, .03) if True else 0)

    def legs(P):
        q = mx(P)
        d = chain(q, curve([(.106, .074, .660, .082), (.134, .066, .520, .078), (.152, .062, .380, .070), (.162, .092, .230, .073), (.165, .104, .150, .080)], 4)[:, :3],
                  curve([(.106, .074, .660, .082), (.134, .066, .520, .078), (.152, .062, .380, .070), (.162, .092, .230, .073), (.165, .104, .150, .080)], 4)[:, 3])
        d = smin(d, ell(P, (0, .078, .680), (.158, .112, .110)), .04)
        return smin(d, ell(q, (.062, .135, .655), (.075, .062, .075)), .04)

    def pants(P):
        q = mx(P)
        z = P[:, 2]
        a = np.arctan2(q[:, 0] - .155, -(q[:, 1] - .07))
        f = ring_folds(q, z, .013, .046, step(.34, .24, z) * step(.13, .17, z), 2, .14 * np.sin(a * 2))      # too long, piled on the boots
        f = f + ring_folds(q, z, .009, .055, bell(z, .40, .06), 5, .16 * np.sin(a))
        f = f + .006 * (.5 + .5 * np.sin(a * 5 + 4 * vnoise(P, 6, 8))) ** 2 * bell(z, .54, .08)
        d = legs(P) - F(.004) - f
        d = smax(d, .118 - z + .010 * vnoise(P, 22, 6), .006)
        return smax(d, z - .72, .01)

    def open_w(z):
        return np.interp(z, [.62, .74, .88, 1.00, 1.08, 1.14], [.104, .088, .066, .052, .058, .075]).astype(F)

    def coat0(P):
        q = mx(P)
        d = shirt0(P) - F(.020) - F(.016) * step(.84, .64, P[:, 2])
        return smin(d, cone(q, (.12, .114, 1.072), (.286, .121, 1.068), .078, .069), .035)

    def coat_solid(P):
        q = mx(P)
        x = q[:, 0]
        f = drape(P * A(1, 1, 1), .9, 5) * step(.05, .10, x)
        f = f + ring_folds(q, x, .0065, .036, step(.17, .21, x), 9, .4 * vnoise(P, 8, 2)) * step(1.12, 1.05, P[:, 2])  # armpit
        return coat0(P) - f

    def coat(P):
        q = mx(P)
        z = P[:, 2]
        d = coat_solid(P)
        d = smax(d, -np.maximum(q[:, 0] - open_w(z), P[:, 1] - .05), .008)
        d = smax(d, -cone(P, (0, .088, 1.10), (0, .02, 1.36), .082, .150), .010)
        d = smax(d, .652 - .012 * np.cos(np.arctan2(P[:, 0], -P[:, 1]) * 3) - z, .007)
        d = smax(d, q[:, 0] - .272, .008)
        band = np.abs(z - .672) - .020                                            # hem band
        d = np.minimum(d, smax(smax(coat_solid(P) - .004, band, .005), -np.maximum(q[:, 0] - open_w(z), P[:, 1] - .05), .006))
        lim = np.minimum(shirt(P), smin(neck(P), shirt0(P) + .004, .03)) - F(.0015)
        return np.maximum(d, -lim)

    def collar(P):  # big pointed collar, one side turned up
        q = mx(P)
        s = smin(coat0(P), cone(P, (0, .100, 1.07), (0, .070, 1.24), .098, .108), .03)
        t = np.abs(s - .0085) - .0060
        U = q[:, [0, 2]]
        fl = polygon(U, [(.040, 1.180), (.095, 1.185), (.165, 1.055), (.128, 1.000), (.070, 1.045), (.056, 1.110)])
        fl = np.maximum(fl, P[:, 1] - .085)
        bk = np.maximum(np.abs(P[:, 2] - 1.142 - .02 * step(-.07, .07, P[:, 0])) - .040, .05 - P[:, 1])
        return smax(t, np.minimum(fl, bk), .006)

    FOOT = (.166, .020)

    def boots(P):
        return boot(mx(P), 1, c=FOOT, w=.066, l=.180, shaft=.074, top=.150, toe=1.05)[0]

    # ------------------------------------------------------------ arms: coat sleeves pushed up, bony forearms
    CUFF0, CUFF1 = .408, .500
    SL = {s: arm_curve(ch, s, [0, .30, .62, 1, 1.25, 1.55], [.064, .064, .060, .060, .062, .062]) for s in (1, -1)}
    FA = {s: arm_curve(ch, s, [.8, 1, 1.35, 1.70, 2.0], [.040, .042, .046, .039, .038]) for s in (1, -1)}

    def arms(P):
        def f(q, s, k):
            x = q[:, 0] * s
            sl = chain(q, SL[s][:, :3], SL[s][:, 3])
            sl = sl - ring_folds(q, x, .0085, .034, step(.24, .30, x) * step(.41, .39, x), 3 + s, .5 * vnoise(q, 9, 2))
            cf = chain(q, SL[s][:, :3], SL[s][:, 3] + .009) - .0035 * vnoise(q, 26, 5)
            cf = smax(cf, np.abs(x - (CUFF0 + CUFF1) / 2) - (CUFF1 - CUFF0) / 2, .012)
            sl = smin(smax(sl, x - CUFF1 + .01, .006), cf, .006)
            fa = chain(q, FA[s][:, :3], FA[s][:, 3])
            w = J[k + "Hand"]
            fa = smin(fa, ell(q, w + A(-s * .020, .030, .012), (.014, .012, .011)), .014)      # wrist bone
            return np.minimum(sl, fa)
        return both_arms(P, f)

    # ------------------------------------------------------------ head: long, soft, sleepy
    E, ER = (.0560, -.1130, 1.492), .0400
    EARC = (.146, .020, 1.470)
    LEAN = lambda P: P

    def head0(P):
        q = mx(P)
        d = ell(q, (0, .022, 1.545), (.140, .165, .152))
        d = smin(d, ell(q, (0, -.018, 1.405), (.104, .118, .118)), .075)
        d = smin(d, ell(q, (0, -.100, 1.318), (.040, .038, .032)), .045)                 # chin
        d = smin(d, cone(q, (0, -.122, 1.540), (.085, -.098, 1.546), .026, .022), .03)
        return d

    MZ = lambda x: 1.3500 + .13 * x + 2.2 * x * x
    HH = lambda x: .0085 * np.sqrt(np.clip(1 - (x / .046) ** 2, 0, 1))

    def mouth_hole(P):
        return np.maximum(np.maximum(np.abs(P[:, 2] - MZ(P[:, 0])) - HH(P[:, 0]), np.abs(P[:, 0]) - .046), P[:, 1] + .090)

    def head(P):
        q = mx(P)
        d = head0(P)
        d = smin(d, ell(q, (.080, -.085, 1.440), (.034, .036, .024)), .035)                # cheek bones
        d = smax(d, -ell(q, (.112, -.080, 1.378), (.028, .050, .040)), .045)               # hollow cheeks
        d = smax(d, -ell(q, (.056, -.156, 1.494), (.046, .034, .040)), .020)
        d = smin(d, lids(q, E, ER, lambda t: .0040 - .06 * t - 2.0 * t * t, lambda t: -.0215 - .04 * t + 5.0 * t * t, .0068), .008)
        for i, (z, y) in enumerate(((1.4500, -.137), (1.4330, -.128))):                    # two storeys of bags
            d = smin(d, chain(q, [(.028, y + .004, z + .006), (.056, y - .004, z - .004), (.088, y + .020, z + .006)], [.004, .0095 - .002 * i, .004]), .008)
        # nose: long, with a drip shaped end
        n = chain(P, curve([(0, -.118, 1.530, .014), (.002, -.146, 1.495, .017), (.004, -.186, 1.452, .022), (.003, -.216, 1.418, .029)], 4)[:, :3],
                  curve([(0, -.118, 1.530, .014), (.002, -.146, 1.495, .017), (.004, -.186, 1.452, .022), (.003, -.216, 1.418, .029)], 4)[:, 3])
        n = smin(n, ell(P, (.003, -.222, 1.408), (.036, .035, .037)), .018)
        n = smin(n, ell(q, (.031, -.186, 1.412), (.018, .025, .019)), .012)
        n = smax(n, -ell(q, (.015, -.200, 1.379), (.0085, .014, .010)), .006)
        d = smin(d, n, .020)
        # muzzle and lips
        d = smin(d, ell(P, (0, -.108, 1.362), (.050, .040, .034)), .03)
        x = np.linspace(-.044, .044, 9)
        yl = -.139 + 5.0 * x * x
        d = smin(d, chain(P, np.stack([x, yl - .002, MZ(x) + HH(x) + .0055], 1), [.003, .005, .0065, .0075, .0065, .0075, .0065, .005, .003]), .007)
        d = smin(d, chain(P, np.stack([x, yl - .001, MZ(x) - HH(x) - .0065], 1), [.003, .006, .008, .0095, .010, .0095, .008, .006, .003]), .007)
        d = smax(d, -mouth_hole(P), .004)
        d = smin(d, ear(q, EARC, 1.22, 42, 6, 1.05), .012)
        w = P[:, 2] - .10 * np.abs(P[:, 0]) + .006 * np.sin(P[:, 0] * 40)                    # worried forehead
        d = d + (.0024 * bell(w, 1.572, .0040) + .0020 * bell(w, 1.590, .0036)) * step(.075, .045, q[:, 0]) * step(0, -.05, P[:, 1])
        return d

    def teeth(P):  # two big front teeth, a gap between them
        d = None
        for x, z, r in ((-.0098, 1.3440, 4), (.0102, 1.3455, -3)):
            e = box(P, (x, -.134, z), (.0088, .0050, .0135), .0036, rotm(-6, r, 0))
            d = e if d is None else np.minimum(d, e)
        return d

    rng = np.random.default_rng(12)
    SP = []
    for i in range(30):
        a = i * 2.39996
        r = .115 * math.sqrt((i + .5) / 30)
        b = np.array([r * math.cos(a) * 1.05, .030 + r * math.sin(a) * 1.15, 1.655 + .035 * (1 - (r / .115) ** 2)])
        out = np.array([math.cos(a), math.sin(a), 0]) * (.030 + .75 * r) + np.array([.030, .012, 0])      # everything leans to his left
        h = (.200 - .85 * r) * rng.uniform(.70, 1.12)
        tip = b + out * rng.uniform(.6, 1.35) + np.array([0, 0, h])
        mid = (b + tip) / 2 + np.array([rng.uniform(-.022, .022), rng.uniform(-.022, .022), .012])
        SP.append(curve([(*b, .040), (*mid, .026), (*tip, .003)], 3))
    for a, dz in ((-2.2, 0), (-1.0, .01), (.2, 0), (2.9, 0), (1.6, -.01), (-1.55, .015)):                    # tufts over the ears, nape and brow
        b = np.array([.128 * math.cos(a), .030 + .150 * math.sin(a), 1.600 + dz])
        tip = b + np.array([.055 * math.cos(a) + .012, .050 * math.sin(a), rng.uniform(.0, .045)])
        SP.append(curve([(*b, .034), (*((b + tip) / 2 + np.array([0, 0, .012])), .022), (*tip, .003)], 3))

    HL = lambda y: np.interp(y, [-.16, -.10, -.03, .02, .06, .19], [1.612, 1.600, 1.548, 1.500, 1.480, 1.400]).astype(F)

    def hair(P):
        d = ell(P, (0, .034, 1.565), (.153, .172, .150))
        d = smin(d, ell(P, (0, .030, 1.630), (.150, .158, .085)), .04)
        d = smax(d, HL(P[:, 1]) + .010 * np.sin(P[:, 0] * 90) - P[:, 2], .012)
        for C in SP:
            d = smin(d, chain(P, C[:, :3], C[:, 3]), .018)
        u, v = hair_uv(P)
        return d - .009 * (locks(u, v, .024, 5) - .7) - .004 * (locks(u, v, .010, 6) - .7)

    def hair_uv(P):
        a = np.arctan2(P[:, 0], P[:, 1] - .03)
        return a * .150 + .05 * (vnoise(P, 9, 13) - .5), P[:, 2]

    def hair_top(P):  # 1 on the crown, where strands by angle would shrink to dots
        return step(.105, .075, np.hypot(P[:, 0], P[:, 1] - .03)) * step(1.62, 1.66, P[:, 2])

    def brows(P):
        q = mx(P)
        reg = flat_curve(q[:, [0, 2]] - A(0, 1) * np.where(P[:, 0] > 0, .006, 0).astype(F)[:, None], [(.022, 1.563, .0065), (.050, 1.562, .0085), (.080, 1.552, .0075), (.108, 1.532, .0025)])
        lk = locks(q[:, 2] + .5 * q[:, 0], q[:, 0], .0070, 3)
        return smax(np.maximum(patch(head0, P, reg - .003 * lk, .008 + .004 * lk, .008), P[:, 1] + .03), -.02 - head0(P), .002)

    def tuft(P):  # a few hairs that want to be a beard
        d = chain(P, curve([(.002, -.128, 1.306, .012), (.004, -.142, 1.284, .009), (-.002, -.140, 1.256, .002)], 3)[:, :3],
                  curve([(.002, -.128, 1.306, .012), (.004, -.142, 1.284, .009), (-.002, -.140, 1.256, .002)], 3)[:, 3])
        return d - .003 * (locks(P[:, 0], P[:, 2], .0065, 3) - .7)

    # ------------------------------------------------------------ relief
    def coat_seams(P):
        q = mx(P)
        z = P[:, 2]
        yield np.where(z > .70, P[:, 1] - .085 + 9 * (q[:, 0] < .10), 9), z                          # side
        yield np.where((P[:, 1] > .08), z - 1.030 - .015 * np.cos(P[:, 0] * 18), 9), P[:, 0]        # yoke
        yield np.where((P[:, 1] < .08) & (q[:, 0] > open_w(z) + .004), z - 1.042, 9), P[:, 0]
        yield np.where((P[:, 1] < .07) & (z > .69), q[:, 0] - open_w(z) - .020, 9), z               # facing
        yield np.where(z > .95, q[:, 0] - .222 - .02 * (P[:, 1] - .1), 9), P[:, 1] + P[:, 2]         # sleeve head
        yield z - .694, np.arctan2(P[:, 0], -P[:, 1]) * .16

    POCK = [(-.040, .034), (.040, .040), (.040, -.044), (-.036, -.050)]

    def pocket(P):
        U = np.stack([np.abs(P[:, 0]) - .150, P[:, 2] - .790], 1)
        _, al = polyline(U, POCK, True)
        return np.where(P[:, 1] < .06, polygon(U, POCK), 9), al

    def d_coat(P):
        h = .00035 * cloth_weave(P, 1500) + .0010 * (fbm(P, 26, 3, 5) - .5) * 2 + creases(P)
        for d, al in coat_seams(P):
            h = h - .0016 * step(.0045, .001, np.abs(d)) + .0009 * stitches(np.abs(d) - .007, al)
        d, al = pocket(P)
        h = h + .0024 * step(.0015, -.0015, d) + .0010 * stitches(d + .007, al)
        return h

    def d_inner(P):
        n = neckline(P)
        s = step(-.001, .002, n)
        h = s * (.00030 * cloth_weave(P, 1700) + creases(P, 31, .0011))
        h = h - .0014 * step(.0022, .0008, np.abs(n - .017)) * s
        return h + (1 - s) * .0005 * vnoise(P, 150, 3)

    def d_pants(P):
        q = mx(P)
        h = .00035 * cloth_weave(P, 1500) + creases(P, 40)
        d, al = np.where(P[:, 2] < .62, P[:, 1] - .078, 9), P[:, 2]
        h = h - .0016 * step(.0045, .001, np.abs(d)) + .0009 * stitches(np.abs(d) - .007, al)
        kd, al = knee(P)
        return h + .0024 * step(.002, -.002, kd) + .0011 * stitches(kd + .007, al)

    KN = [(-.044, -.050), (.040, -.046), (.046, .046), (-.040, .054)]

    def knee(P):
        U = np.stack([P[:, 0] + .148, P[:, 2] - .395], 1)
        _, al = polyline(U, KN, True)
        return np.where((P[:, 0] < 0) & (P[:, 1] < .05), polygon(U, KN), 9), al

    def d_arm(P):
        x = np.abs(P[:, 0])
        s = step(CUFF1 + .003, CUFF1 - .003, x)
        h = s * (.00035 * cloth_weave(P[:, [1, 0, 2]], 1500) + .0008 * (fbm(P, 30, 3, 5) - .5))
        for e in (CUFF0 + .012, CUFF1 - .012):
            h = h + s * .0009 * stitches(x - e, np.arctan2(P[:, 1] - .1, P[:, 2] - 1.06) * .065)
        v = ridged(P + .02 * (vnoise(P, 18, 4)[:, None] - .5), (7, 26, 26), 9)
        h = h + (1 - s) * (.0004 * vnoise(P, 260, 1) + .0016 * step(.92, .99, v) * step(.70, .62, x))
        return h + d_hand(ch, P)

    def d_head(P):
        q = mx(P)
        h = .0004 * vnoise(P, 240, 1)
        r = np.hypot(P[:, 2] - E[2], q[:, 0] - .088)
        a = np.degrees(np.arctan2(P[:, 2] - E[2], q[:, 0] - .088))
        h = h - .0011 * (.5 + .5 * np.cos(a * math.pi / 13)) ** 6 * step(.010, .018, r) * step(.042, .028, r) * (np.abs(a) < 46) * (P[:, 1] < 0)
        d, _ = polyline(q[:, [0, 2]], [(.038, 1.424), (.058, 1.392), (.064, 1.352), (.056, 1.330)])
        h = h - .0022 * bell(d, 0, .0042) * (P[:, 1] < 0)
        return h - .0010 * step(.6, .9, ridged(P, (300, 50, 50), 3)) * step(.012, .008, np.abs(P[:, 2] - MZ(P[:, 0]))) * (P[:, 1] < -.08)

    def d_hair(P):
        u, v = hair_uv(P)
        t = hair_top(P)
        return .0020 * (strands(u, v, 3, 170, .12) * (1 - t) + strands(P[:, 0] + .4 * P[:, 1], v, 3, 130, .12) * t)

    # ------------------------------------------------------------ paint
    def coat_paint(c, extra=0.0):
        P, z = c.P, c.P[:, 2]
        col = cloth(c, hexc("#D06A22"), hexc("#EE9A4A"), hexc("#86390F"), seed=3)
        col = mix(col, hexc("#E8A05C"), step(.55, .95, c.up) * .35 * step(.3, .6, vnoise(P, 11, 6)))
        return col

    def p_coat(c):
        P, z = c.P, c.P[:, 2]
        col = coat_paint(c)
        for d, al in coat_seams(P):
            col = garment_seam(col, d, al, ORANGE_DK, hexc("#F6C48A"))
        d, al = pocket(P)
        col = mix(col, ORANGE_DK, bell(d, .002, .003) * .8)
        col = mix(col, hexc("#F6C48A"), stitches(d + .007, al) * .85)
        # felt pen tally on the back: days without sleep
        t = P[:, 0] / .017
        k = np.floor(t)
        bar = np.maximum(np.abs((t - k - .5) * .017 + .0015 * np.sin(z * 60 + k)) - .0022, np.abs(z - .905) - .030 - .004 * np.sin(k * 3))
        sl = np.maximum(np.abs((z - .905) - .55 * ((P[:, 0] + .1275) % .102 - .060)) - .0024, np.abs((P[:, 0] + .1275) % .102 - .055) - .047)
        on = np.maximum(step(.001, -.001, np.where((k + 7.5) % 6 < 5, bar, 9)), step(.001, -.001, sl)) * (P[:, 1] > .1) * (np.abs(P[:, 0]) < .10)
        col = mix(col, hexc("#33241E"), on * step(.25, .5, fbm(P, 60, 2, 3)) * .8)
        g = step(.74, .66, z) * .45 + step(.62, .82, vnoise(P, 7, 31)) * .35 + .08
        col = grime(col, c, np.clip(g, 0, 1))
        return dict(col=col, rough=.82 - .10 * c.edge)

    def p_inner(c):
        P, z = c.P, c.P[:, 2]
        n = neckline(P)
        s = step(-.001, .002, n)
        sk = skin(c, SKIN, 3, bell(np.hypot(P[:, 0], z - 1.198), 0, .022) * .30 + .12 * bell(z, 1.10, .03))
        t = (z + .010 * np.sin(P[:, 0] * 14 + 2) + .006 * vnoise(P, 14, 2)) / .072
        st = step(.055, .025, np.abs(t % 1 - .5) - .22)
        w = mix(CREAM, hexc("#F2EBD8"), step(.4, .7, fbm(P, 9, 3, 2)))
        k = mix(INKY, hexc("#55525C"), step(.45, .75, fbm(P, 12, 3, 6)) * .7 + c.edge * .3)          # washed out black
        w = mix(w, k, st)
        w = mix(w, hexc("#24222A"), step(.017, .014, n) * .85)                                        # rib collar
        w = mix(w, hexc("#8F7340"), step(.66, .78, vnoise(P, 15, 17)) * bell(z, .86, .10) * .45)
        w = grime(w, c, np.clip(.08 + .45 * step(.66, .58, z), 0, 1), hexc("#7A684C"), 18)
        w = mix(w, hexc("#17151A"), step(-.55, -.85, c.up) * step(.66, .62, z) * .9)               # dark inside of the hem
        return dict(col=mix(sk, w, s), rough=mix(F(.55), F(.88), s))

    def p_pants(c):
        P, z = c.P, c.P[:, 2]
        col = cloth(c, hexc("#B9561C"), hexc("#D98440"), hexc("#74300F"), seed=6)
        col = garment_seam(col, np.where(z < .62, P[:, 1] - .078, 9), z, ORANGE_DK, hexc("#EDB478"))
        d, al = knee(P)
        pt = step(.0015, -.0015, d)
        chk = (np.floor(P[:, 0] / .014) + np.floor(z / .014)) % 2
        col = mix(col, mix(hexc("#5F6B78"), hexc("#8A95A0"), chk * .6 + .3 * vnoise(P, 40, 2)), pt)      # checked patch
        col = mix(col, ORANGE_DK * .8, bell(d, .002, .003) * .8)
        col = mix(col, hexc("#F0E2BC"), stitches(d + .007, al, .013, .0017) * .95)
        g = step(.30, .14, z) * .85 + bell(z, .385, .045) * step(.02, -.02, P[:, 1]) * .40 + step(.66, .84, vnoise(P, 6, 31)) * .3 + .08
        return dict(col=grime(col, c, np.clip(g, 0, 1)), rough=.84)

    def p_arm(c):
        P, x = c.P, np.abs(c.P[:, 0])
        s = step(CUFF1 + .0012, CUFF1 - .0012, x)
        sl = coat_paint(c)
        for e in (CUFF0 + .012, CUFF1 - .012):
            sl = mix(sl, hexc("#F6C48A"), stitches(x - e, np.arctan2(P[:, 1] - .1, P[:, 2] - 1.06) * .065) * .85)
        sl = mix(sl, ORANGE_DK, bell(x, CUFF0 - .002, .0035) * .7)
        sl = mix(sl, hexc("#E79A55"), step(CUFF0, CUFF0 + .004, x) * .30)                                # paler inside of the turned cuff
        sl = grime(sl, c, .12 + .25 * step(.6, .8, vnoise(P, 9, 8)))
        col = skin(c, SKIN, 5, bell(x, .40, .03) * .4)
        fr = step(.74, .82, vnoise(P, 165, 9)) * step(.35, .60, vnoise(P, 14, 4))
        col = mix(col, hexc("#B06A40"), fr * .55 * (P[:, 2] > 1.02))                                     # freckles
        hr = step(.80, .95, ridged(P + .02 * (vnoise(P, 25, 5)[:, None] - .5), (70, 330, 330), 18)) * step(.66, .60, x)
        col = mix(col, GINGER, hr * .16)
        col = hand_paint(ch, TIPS, P, col, RED, hexc("#F0CDB4"), hexc("#6A3E2C"), dirt=.06)
        # knotted string round the left wrist
        b = np.abs(x - .588 - .002 * np.sin(np.arctan2(P[:, 1] - .087, P[:, 2] - 1.046) * 3)) - .0055
        on = step(.001, -.001, b) * (P[:, 0] > 0)
        tw = .5 + .5 * np.sin(np.arctan2(P[:, 1] - .087, P[:, 2] - 1.046) * 26 + x * 900)
        col = mix(col, mix(hexc("#2F6F78"), hexc("#D8C24A"), step(.4, .6, tw)), on)
        col = mix(col, SKIN * A(.7, .55, .5), bell(b, .003, .003) * (P[:, 0] > 0) * .6)
        col = grime(col, c, .08 * np.ones(len(P), F), hexc("#7A4A30"), 30)
        col = mix(col, hexc("#6A3A28"), step(CUFF1 + .016, CUFF1, x) * .45)                              # shadow under the cuff
        return dict(col=mix(col, sl, s), rough=mix(F(.56), F(.83), s))

    def p_head(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        nose = step(.056, .020, norm(P - A(.003, -.226, 1.408)))
        blush = nose * .55 + bell(np.hypot(q[:, 0] - .082, z - 1.425), 0, .028) * fr * .35 + step(.140, .170, q[:, 0]) * .50
        col = skin(c, SKIN, 7, blush, RED)
        # violet rings under and round the eyes: nobody slept here
        eye = np.hypot((q[:, 0] - .056) / 1.15, (z - 1.470) / .9)
        col = mix(col, hexc("#8A5A68"), step(.050, .020, eye) * fr * .55)
        for zb in (1.4430, 1.4270):
            col = mix(col, hexc("#7A4650"), bell(z - .15 * np.abs(q[:, 0] - .056), zb, .0028) * step(.040, .026, np.abs(q[:, 0] - .056)) * fr * .55)
        lid = step(ER + .012, ER + .005, norm(q - A(*E))) * step(1.494, 1.500, z)
        col = mix(col, hexc("#C98C7C"), lid * fr * .55)
        fk = step(.73, .81, vnoise(P, 170, 9)) * bell(z, 1.440, .035) * fr
        col = mix(col, hexc("#A85F36"), fk * .75)
        jaw = step(1.385, 1.335, z) * fr
        col = mix(col, hexc("#B07A5A"), jaw * step(.60, .80, vnoise(P, 420, 3)) * .5)                     # ginger stubble
        d, _ = polyline(q[:, [0, 2]], [(.038, 1.424), (.058, 1.392), (.064, 1.352), (.056, 1.330)])
        col = mix(col, hexc("#A05C46"), bell(d, 0, .005) * fr * .45)
        lp = np.abs(z - MZ(P[:, 0]))
        col = mix(col, hexc("#C06C5C"), step(.0205, .0145, lp) * step(.047, .036, q[:, 0]) * step(-.10, -.115, P[:, 1]) * .75)
        col = mix(col, hexc("#3A1512"), step(.002, -.0015, mouth_hole(P)))
        col = mix(col, hexc("#4A231A"), step(.0035, -.001, ell(q, (.015, -.203, 1.379), (.0095, .014, .010))))
        col = mix(col, hexc("#9A4A38"), step(.004, -.003, ear_bowl(q, EARC, 1.22, 42, 6)) * .65)
        # plaster across the nose
        b = polygon(np.stack([P[:, 0] - .004, z - 1.4640], 1) @ rotm(0, 0, 12)[:2, :2], [(-.034, -.0085), (.034, -.0085), (.034, .0085), (-.034, .0085)])
        on = step(.0010, -.0010, b) * step(-.12, -.14, P[:, 1])
        pl = hexc("#E9C99A") * (1 - .10 * step(.3, .6, np.abs((P[:, 0] / .005) % 1 - .5) * 2) * (np.abs(P[:, 0]) > .012))[:, None]
        col = mix(col, hexc("#8A5A40"), bell(b, .002, .002) * step(-.12, -.14, P[:, 1]) * .6)
        col = mix(col, pl, on * .95)
        col = grime(col, c, .08 * np.ones(len(P), F), hexc("#8A5A40"), 24)
        return dict(col=col, rough=np.clip(.52 - .12 * nose, .2, 1))

    def p_teeth(c):
        z = c.P[:, 2]
        col = mix(hexc("#EFE6CB"), hexc("#D2BC88"), step(1.348, 1.356, z) * .8)
        return dict(col=mix(col, hexc("#8A6A3E"), step(.0022, .0006, np.abs(c.P[:, 0] - .0002)) * .7), rough=.28)

    HB = ((-.26, -.28, 1.26), (.26, .23, 1.72))
    ch.add(Part("head", head, HB, p_head, 5600, d_head, "Head", .0034, uv=1.35, shade=.95))
    ch.add(Part("hair", hair, ((-.30, -.22, 1.37), (.32, .30, 1.97)), hair_paint(GINGER, GINGER_LT, 1, .0020), 4600, d_hair, "Head", .0042, uv=.95, shade=.85))
    ch.add(Part("brows", brows, ((-.13, -.18, 1.51), (.13, -.05, 1.60)), hair_paint(GINGER * .8, GINGER_LT * .85, 3, .0014), 420,
                lambda P: .0014 * strands(P[:, 2] + .5 * np.abs(P[:, 0]), P[:, 0], 6, 200, .12), "Head", .0024, uv=1.1, shade=.5, cast=False))
    ch.add(Part("tuft", tuft, ((-.03, -.17, 1.24), (.03, -.09, 1.33)), hair_paint(GINGER, GINGER_LT, 3, .0014), 220, lambda P: .0014 * strands(P[:, 0], P[:, 2], 6, 200, .12),
                "Head", .0022, shade=.5, cast=False))
    ch.add(Part("eyes", lambda P: sphere(mx(P), E, ER), ((-.11, -.17, 1.44), (.11, -.06, 1.55)), paint_eye(hexc("#5C8A7A"), E, ER, (0, -1, -.16)), 560, None, "Head", .004,
                uv=1.9, shade=.35, brush=.2, cast=False))
    ch.add(Part("teeth", teeth, ((-.03, -.155, 1.32), (.03, -.11, 1.37)), p_teeth, 220, None, "Head", .0018, uv=1.6, shade=.35, brush=.3, cast=False, hide=False))
    solid = lambda P: smin(smin(shirt0(P), neck(P), .04), legs(P), .05)

    def mixw(V, W, ix):
        c = step(.12, .05, norm(V - CARD.C))
        C = np.zeros_like(W)
        C[:, ix[CARD_BONE]] = 1
        return W + (C - W) * c[:, None]
    CARD = Card(ch, coat0, .122, .960, .013)
    ch.carrier(solid, ((-.32, -.12, .08), (.32, .30, 1.36)), 8, bone_mix=mixw)
    ch.add(Part("inner", inner, ((-.26, -.12, .54), (.26, .26, 1.36)), p_inner, 3000, d_inner, None, .0050))
    ch.add(Part("pants", pants, ((-.29, -.10, .09), (.29, .28, .74)), p_pants, 4000, d_pants, None, .0048))
    ch.add(Part("coat", coat, ((-.30, -.14, .62), (.30, .30, 1.20)), p_coat, 5000, d_coat, None, .0046))
    ch.add(Part("collar", collar, ((-.22, -.14, .97), (.22, .28, 1.24)), p_coat, 800, d_coat, None, .0042))
    ch.add(Part("boots", boots, ((-.27, -.21, -.01), (.27, .24, .20)),
                lambda c: boots_paint(c, FOOT, .180, hexc("#3A3633"), hexc("#2E2B2A"), hexc("#7C746C"), hexc("#8A8078"), hexc("#B8483A")), 2400,
                lambda P: .0007 * fbm(P, 70, 3, 1), None, .0042, smooth=2, carry=False))
    ch.add_v3_arms(p_arm, arms, d_arm, wrist=(.575, .650), puff=-.0015, tris=5000)
    LAMP = (0, .030, 1.640)
    return ch, dict(row="Prisoner_2", **ch.look(card=CARD.face, lamp=LAMP, name="Sirik")), LAMP


# >>> dede
def knit(u, v, w=.0135):
    """Knitted stitches 0..1: columns of little V's. u across, v along the columns, w: column width."""
    t = (u / w) % 1 - .5
    s = (v / (w * .85) + np.abs(t) * 1.3) % 1
    return np.sqrt(np.clip(1 - (np.abs(t) * 2) ** 4, 0, 1)) * np.sin(math.pi * np.clip(np.abs(t) * 2.4 + .25, 0, 1)) * (.45 + .55 * np.sin(math.pi * s))


def soft_strands(u, v, seed=0, f=120., stretch=.12):
    """Like strands() with round valleys: for light hair, where thin dark grooves break up into dots."""
    return .6 * locks(u, v * stretch * 6, 2.2 / f, seed, .9) ** 2 + .4 * locks(u, v * stretch * 6, 1. / f, seed + 2, 1.2) ** 4


# ================================================================================================ 3 DEDE
def dede():
    ch = Character("Prisoner_G50_3", rig="prisoner")
    J, TIPS = ch.J, finger_tips(ch)
    SKIN, RED = hexc("#DDA283"), hexc("#C65A45")
    WHITE, WHITE_LT = hexc("#CFC9BC"), hexc("#FBF8EF")
    WOOL, WOOL_LT, WOOL_DK = hexc("#C4581B"), hexc("#EE9242"), hexc("#6E2C0E")
    GREY, GREY_LT, GREY_DK = hexc("#6D7076"), hexc("#A2A5A8"), hexc("#3A3C42")
    LINEN = hexc("#D9CFB4")

    # ------------------------------------------------------------ body: sloping shoulders, round back, small pot belly
    Z_ = [.52, .60, .70, .80, .90, .99, 1.06, 1.13]

    def shirt0(P):
        q = mx(P)
        d = loft(P, Z_, [.200, .200, .198, .196, .186, .172, .148, .080], [.150, .154, .164, .168, .158, .146, .126, .070], [.070, .062, .042, .038, .056, .084, .112, .120])
        d = smax(d, P[:, 2] - 1.115, .06)
        d = smin(d, ell(P, (0, .180, 1.055), (.152, .096, .125)), .07)            # hump
        return smin(d, cone(q, (.05, .115, 1.055), (.215, .118, 1.052), .074, .058), .06)

    def neck(P):
        d = chain(P, [(0, .125, 1.04), (0, .070, 1.17), (0, .010, 1.29)], [.088, .082, .076])
        return d

    def shirt(P):
        a = np.arctan2(P[:, 0], -(P[:, 1] - .05))
        f = .006 * (.5 + .5 * np.sin(a * 11 + 5 * vnoise(P, (5, 5, 2.5), 3))) ** 2 * step(.98, .66, P[:, 2])
        return smax(smax(shirt0(P) - F(.003) - f, P[:, 2] - 1.12, .006), .566 - P[:, 2] + .008 * np.cos(a * 2), .006)

    def inner(P):
        return np.minimum(shirt(P), neck(P))

    def legs(P):
        q = mx(P)
        C = curve([(.108, .070, .650, .098), (.136, .064, .510, .088), (.152, .062, .370, .078), (.162, .086, .220, .078), (.165, .100, .140, .080)], 4)
        d = chain(q, C[:, :3], C[:, 3])
        d = smin(d, ell(P, (0, .066, .660), (.178, .134, .115)), .04)
        return smin(d, ell(q, (.066, .130, .640), (.084, .068, .080)), .04)

    def pants(P):
        q = mx(P)
        z = P[:, 2]
        a = np.arctan2(q[:, 0] - .155, -(q[:, 1] - .07))
        f = ring_folds(q, z, .013, .054, step(.34, .22, z) * step(.12, .16, z), 12, .16 * np.sin(a * 2))
        f = f + ring_folds(q, z, .012, .060, bell(z, .40, .07), 15, .2 * np.sin(a + 1))          # baggy knees
        f = f + .007 * (.5 + .5 * np.sin(a * 5 + 4 * vnoise(P, 6, 18))) ** 2 * bell(z, .54, .08)
        d = legs(P) - F(.005) - f
        d = smax(d, .112 - z + .008 * vnoise(P, 22, 6), .006)
        return smax(d, z - .70, .01)

    def open_w(z):
        return np.interp(z, [.58, .70, .84, .96, 1.05, 1.12], [.118, .104, .092, .066, .060, .070]).astype(F)

    def coat0(P):
        q = mx(P)
        d = shirt0(P) - F(.022) - F(.010) * step(.80, .62, P[:, 2])
        d = smin(d, smax(legs(P) - F(.030), P[:, 2] - .72, .03), .04)
        return smin(d, cone(q, (.12, .116, 1.052), (.286, .121, 1.064), .086, .076), .045)

    def coat_solid(P):
        q = mx(P)
        a = np.arctan2(P[:, 0], -(P[:, 1] - .06))
        z = P[:, 2]
        w = (.5 + .5 * np.sin(a * 7 + 5 * vnoise(P, (4, 4, 2), 7))) ** 1.6
        f = .012 * w * step(.95, .66, z) + ring_folds(P, z, .008, .085, bell(z, .76, .06), 9, .4 * np.sin(a + 2))
        f = f + ring_folds(q, q[:, 0], .008, .042, step(.17, .21, q[:, 0]), 11, .4 * vnoise(P, 8, 2)) * step(1.10, 1.04, z)
        return coat0(P) - f

    HEM = .592

    def coat(P):
        q = mx(P)
        z = P[:, 2]
        front = np.maximum(q[:, 0] - open_w(z), P[:, 1] - .05)
        d = smax(coat_solid(P), -front, .010)
        d = smax(d, -cone(P, (0, .100, 1.09), (0, .02, 1.36), .084, .150), .010)
        d = smax(d, HEM - z, .008)
        d = smax(d, q[:, 0] - .272, .008)
        rib = smax(smax(coat_solid(P) - .008, np.abs(z - HEM - .026) - .028, .008), -front, .008)       # ribbed hem
        edge = smax(smax(coat0(P) - .014 - .006 * bell(z, .8, .2), np.abs(q[:, 0] - open_w(z) - .015) - .017, .008), np.maximum(P[:, 1] - .05, np.maximum(HEM - z, z - 1.10)), .008)
        d = np.minimum(d, smin(rib, edge, .006))
        lim = np.minimum(shirt(P), neck(P)) - F(.0015)
        return np.maximum(d, -lim)

    def collar(P):  # thick knitted roll round the neck running into the front bands
        pts = [(.062, -.030, 1.035, .020), (.085, .010, 1.090, .025), (.106, .080, 1.150, .030), (.074, .165, 1.182, .032), (0, .192, 1.190, .032)]
        C = curve(pts, 5)
        return chain(mx(P), C[:, :3], C[:, 3], .006)

    BUT = [front_hit(coat, -open_w(z) - .016, z) + A(0, -.002, 0) for z in (.665, .755, .845, .935)]

    def buttons(P):  # leather football buttons, the second one lost
        d = None
        for i, c in enumerate(BUT):
            if i == 1:
                continue
            e = ell(P, c, (.0145, .0080, .0145))
            d = e if d is None else np.minimum(d, e)
        return d

    def strap_x(z):
        return np.interp(z, [.60, .80, 1.0, 1.10], [.082, .068, .056, .066]).astype(F)

    def straps(P):  # suspenders with a brass clip
        q = mx(P)
        s = shirt0(P)
        reg = np.maximum(np.abs(q[:, 0] - strap_x(P[:, 2])) - .0155, np.maximum(P[:, 1] - .04, .60 - P[:, 2]))
        d = smax(s - .0165, np.maximum(reg, P[:, 2] - 1.10), .004)
        clip = smax(s - .0220, np.maximum(np.abs(q[:, 0] - strap_x(P[:, 2])) - .0190, np.maximum(np.abs(P[:, 2] - .715) - .0145, P[:, 1])), .004)
        clip = np.maximum(clip, -np.maximum(np.maximum(np.abs(q[:, 0] - strap_x(P[:, 2])) - .0125, np.abs(P[:, 2] - .715) - .0075), -(s - .0185)))
        return np.minimum(d, clip)

    FOOT = (.166, .018)

    def boots(P):
        return boot(mx(P), 1, c=FOOT, w=.074, l=.168, shaft=.074, top=.140, toe=1.0)[0]

    # ------------------------------------------------------------ arms
    CUFF0, CUFF1 = .405, .500
    SL = {s: arm_curve(ch, s, [0, .30, .62, 1, 1.25, 1.55], [.070, .072, .068, .070, .066, .064]) for s in (1, -1)}
    FA = {s: arm_curve(ch, s, [.8, 1, 1.35, 1.70, 2.0], [.042, .044, .047, .041, .040]) for s in (1, -1)}

    def arms(P):
        def f(q, s, k):
            x = q[:, 0] * s
            sl = chain(q, SL[s][:, :3], SL[s][:, 3])
            sl = sl - ring_folds(q, x, .012, .042, step(.24, .30, x) * step(.42, .39, x), 13 + s, .5 * vnoise(q, 9, 2))
            cf = smax(chain(q, SL[s][:, :3], SL[s][:, 3] + .010), np.abs(x - (CUFF0 + CUFF1) / 2) - (CUFF1 - CUFF0) / 2, .016)
            sl = smin(smax(sl, x - CUFF1 + .01, .006), cf, .006)
            fa = chain(q, FA[s][:, :3], FA[s][:, 3])
            fa = smin(fa, ell(q, J[k + "Hand"] + A(-s * .020, .030, .012), (.014, .012, .011)), .014)
            return np.minimum(sl, fa)
        return both_arms(P, f)

    # ------------------------------------------------------------ head: carried low and forward
    E, ER = (.0570, -.1480, 1.440), .0370
    EARC = (.160, -.005, 1.415)

    def head0(P):
        q = mx(P)
        d = ell(q, (0, -.005, 1.500), (.152, .168, .148))
        d = smin(d, ell(q, (0, -.040, 1.375), (.128, .126, .100)), .07)
        d = smin(d, cone(q, (0, -.160, 1.487), (.085, -.134, 1.492), .024, .022), .03)
        return smin(d, ell(q, (.072, -.128, 1.375), (.046, .040, .036)), .03)              # apple cheeks

    def head(P):
        q = mx(P)
        d = head0(P)
        d = smax(d, -ell(q, (.057, -.190, 1.442), (.044, .034, .036)), .020)
        d = smin(d, lids(q, E, ER, lambda t: .0105 - 3.2 * (t + .004) ** 2 - .10 * np.maximum(t, 0), lambda t: -.0125 + 4.5 * t * t, .0068), .008)
        d = smin(d, chain(q, [(.030, -.178, 1.412), (.058, -.180, 1.402), (.088, -.158, 1.412)], [.004, .0085, .004]), .009)     # bags
        C = curve([(0, -.156, 1.478, .015), (0, -.180, 1.448, .019), (.001, -.212, 1.415, .027), (.001, -.232, 1.392, .036)], 4)
        n = chain(P, C[:, :3], C[:, 3])
        n = smin(n, ell(P, (.001, -.236, 1.388), (.044, .037, .041)), .016)                                 # potato nose
        n = smin(n, ell(q, (.036, -.200, 1.388), (.023, .029, .023)), .012)
        n = smax(n, -ell(q, (.017, -.212, 1.350), (.0095, .015, .010)), .006)
        d = smin(d, n, .020)
        d = smin(d, ell(q, (.026, -.162, 1.424), (.016, .022, .024)), .014)
        d = smin(d, ell(P, (0, -.165, 1.338), (.062, .042, .030)), .025)
        d = smin(d, ear(q, EARC, 1.12, 34, 8, 1.15), .012)
        for zc, w in ((1.4960, .070), (1.5130, .062)):
            d = d + .0026 * bell(P[:, 2] - .12 * q[:, 0] - .004 * np.sin(P[:, 0] * 45 + zc * 90), zc, .0038) * step(w + .02, w - .01, q[:, 0]) * step(0, -.05, P[:, 1])
        return d

    def lip(P):
        x = np.linspace(-.036, .036, 7)
        return chain(P, np.stack([x, -.187 + 7 * x * x, 1.2985 + 5.5 * x * x], 1), [.004, .007, .0095, .0105, .0095, .007, .004], .003)

    def beard_uv(P):
        a = np.arctan2(P[:, 0], -(P[:, 1] + .01))
        fan = 1 + .7 * np.clip(1.28 - P[:, 2], 0, .4)
        return a * .165 / fan + .03 * (vnoise(P, (6, 6, 9), 33) - .5), P[:, 2] + .25 * np.hypot(P[:, 0], P[:, 1] + .01)

    LOCK = [(-.094, -.130, 1.120, .030), (-.066, -.164, 1.040, .036), (-.030, -.186, .985, .036), (.006, -.192, .945, .036),
            (.038, -.184, .992, .036), (.072, -.160, 1.050, .034), (.100, -.126, 1.130, .030)]

    def beard(P):
        q = mx(P)
        u, v = beard_uv(P)
        d = chain(q, [(.156, -.040, 1.425), (.152, -.060, 1.365), (.128, -.105, 1.295), (.066, -.150, 1.235)], [.017, .034, .056, .074], .05)
        d = smin(d, ell(q, (0, -.148, 1.235), (.120, .082, .080)), .05)
        d = smin(d, ell(q, (0, -.158, 1.120), (.098, .062, .110)), .05)
        for i, (x, y, z, r) in enumerate(LOCK):
            b = .016 * math.sin(i * 2.7 + 1)
            C = curve([(x * .95, y * .96, 1.16, r * 1.1), (x + b, y - .004, (1.16 + z) / 2, r * .85), (x + b * 1.6, y + .008, z, .004)], 3)
            d = smin(d, chain(P, C[:, :3], C[:, 3]), .016)
        d = d - .018 * (locks(u, v, .032, 15) - .75) - .006 * (locks(u, v, .013, 16) - .7)
        c = np.maximum(np.abs(P[:, 0]) - .050, np.abs(P[:, 2] - 1.312) - .026 + .30 * np.abs(P[:, 0]))
        return smax(d, -np.maximum(c, P[:, 1] + .12), .012)

    def moustache(P):  # long walrus ends hanging into the beard
        q = mx(P)
        C = curve([(.004, -.226, 1.346, .0170), (.040, -.222, 1.336, .0245), (.084, -.198, 1.306, .0230), (.112, -.172, 1.252, .0170), (.118, -.162, 1.196, .004)], 4)
        d = chain(q, C[:, :3], C[:, 3], .010)
        u, v = mous_uv(P)
        return d - .009 * (locks(u, v, .017, 23) - .7) - .003 * (locks(u, v, .007, 24) - .7)

    def mous_uv(P):
        q = mx(P)
        t = step(.06, .115, q[:, 0])
        return (q[:, 2] * .9 + .45 * q[:, 0]) * (1 - t) + (q[:, 0] * .95 + 1.2) * t, q[:, 0] - q[:, 2] + .4 * np.sign(P[:, 0])

    def brows(P):  # overgrown
        q = mx(P)
        reg = flat_curve(q[:, [0, 2]], [(.018, 1.497, .011), (.052, 1.512, .0165), (.092, 1.506, .0150), (.128, 1.474, .0035)])
        lk = locks(q[:, 2] * .8 + .75 * q[:, 0], q[:, 0], .0095, 3)
        return smax(np.maximum(patch(head0, P, reg - .006 * lk, .020 + .007 * lk, .014), P[:, 1] + .04), -.02 - head0(P), .002)

    def hair(P):  # white tufts round the ears and the nape, below the hat
        q = mx(P)
        d = ell(P, (0, .004, 1.462), (.163, .176, .110))
        d = smax(d, .030 - .55 * np.abs(P[:, 2] - 1.44) - P[:, 1] - .010 * np.sin(P[:, 2] * 110), .012)
        d = smax(d, 1.368 + .010 * np.sin(np.arctan2(P[:, 0], P[:, 1]) * 13) - P[:, 2], .010)
        for a, z in ((.35, 1.392), (.95, 1.400), (1.45, 1.430), (0, 1.385)):
            b = np.array([.150 * math.sin(a), .004 + .160 * math.cos(a), z + .03])
            t = b + np.array([.046 * math.sin(a), .040 * math.cos(a), -.032])
            d = smin(d, cone(q, b, t, .026, .004), .016)
        u, v = hair_uv(P)
        d = d - .008 * (locks(u, v, .020, 45) - .7)
        return np.maximum(d, -(ear(q, EARC, 1.12, 34, 8, 1.15) - .004))

    def hair_uv(P):
        return np.arctan2(P[:, 0], P[:, 1]) * .165 + .03 * (vnoise(P, 9, 43) - .5), P[:, 2]

    # ------------------------------------------------------------ knitted beanie
    HATN = rotm(-13, 0, 0)

    def hat_q(P):
        return (P - A(0, .004, 1.520)) @ HATN

    def hat_a(q):
        return np.arctan2(q[:, 0], q[:, 1])

    RIBS = 34

    def beanie(P):
        q = hat_q(P)
        a = hat_a(q)
        z = q[:, 2]
        d = ell(q, (0, .002, .004), (.158, .176, .176))
        d = smin(d, ell(q, (.012, .075, .120), (.095, .092, .080)), .07)                  # slack end falling back
        fade = step(.02, .07, np.hypot(q[:, 0], q[:, 1] - .03))
        d = d - .0050 * np.abs(np.cos(a * RIBS / 2)) * fade - ring_folds(q, z, .010, .062, bell(z, .105, .04), 5, .3 * np.sin(a))
        d = smax(d, .010 - z, .008)
        b = loft(q, [-.03, .02, .07], [.161, .167, .161], [.180, .186, .180], [.002, .002, .002])
        b = smax(b - .0065 * np.abs(np.cos(a * RIBS / 2)), np.abs(z - .020) - .036, .022)   # folded brim
        d = smin(d, b, .004)
        return np.maximum(d, -ell(q, (0, .002, -.02), (.140, .158, .150)))

    PC = A(.018, .118, 1.735)

    def pom(P):
        r = P - PC
        n = r / (norm(r)[:, None] + 1e-6)
        return sphere(P, PC, .040) - .014 * (vnoise(n + 5, 5.5, 3) - .3) - .008 * vnoise(n + 5, 13, 4)

    # ------------------------------------------------------------ round glasses low on the nose
    GC, GR = A(.0615, -.2140, 1.4440), .0405
    GT = rotm(82, 0, 14)   # ring plane: nearly upright, wrapped a little round the face

    def glasses(P):
        q = mx(P)
        d = torus(q, GC, GR, .0052, GT)
        d = np.minimum(d, chain(q, [(0, -.2290, 1.4590), (.012, -.2280, 1.4570), (.0225, -.2230, 1.4500)], [.0046, .0046, .0046]))
        d = np.minimum(d, chain(q, [(.1000, -.2030, 1.4490), (.1130, -.1850, 1.4490), (.1700, -.0600, 1.4520), (.1830, .0000, 1.4560), (.1760, .0300, 1.4300)], [.0050, .0050, .0044, .0044, .0038]))
        return np.minimum(d, box(q, (.1060, -.1960, 1.4490), (.0060, .0070, .0080), .003))

    # ------------------------------------------------------------ patches: (centre x, z), half size, turn, colours
    def patch_front(P):  # on his right side over the belly
        U = (np.stack([P[:, 0] + .172, P[:, 2] - .745], 1)) @ rotm(0, 0, 9)[:2, :2]
        pts = [(-.034, -.040), (.036, -.036), (.034, .038), (-.036, .036)]
        _, al = polyline(U, pts, True)
        return np.where(P[:, 1] < .05, polygon(U, pts), 9), al

    def patch_back(P):
        U = (np.stack([P[:, 0] - .075, P[:, 2] - .800], 1)) @ rotm(0, 0, -14)[:2, :2]
        pts = [(-.048, -.044), (.046, -.050), (.052, .044), (-.044, .048)]
        _, al = polyline(U, pts, True)
        return np.where(P[:, 1] > .10, polygon(U, pts), 9), al

    def patch_elbow(P):
        e = J["LeftForeArm"]
        U = np.stack([(np.abs(P[:, 0]) - e[0] + .034) / 1.15, P[:, 2] - e[2]], 1)
        return np.where(P[:, 1] > e[1], norm(U) - .034, 9) * 1.1, np.arctan2(U[:, 1], U[:, 0]) * .037

    def d_patch(d, al):
        return .0030 * step(.002, -.002, d) + .0014 * stitches(d - .004, al, .012, .0022)

    # ------------------------------------------------------------ relief
    def knit_uv(P):
        return np.arctan2(P[:, 0], -(P[:, 1] - .07)) * .180, P[:, 2]

    def band(P):  # 1 on the ribbed hem and the front bands
        q = mx(P)
        return np.maximum(step(HEM + .057, HEM + .050, P[:, 2]), step(.0175, .0145, np.abs(q[:, 0] - open_w(P[:, 2]) - .015)) * (P[:, 1] < .05))

    def d_coat(P):
        u, v = knit_uv(P)
        b = band(P)
        vert = step(HEM + .050, HEM + .057, P[:, 2])
        t = P[:, 2] * vert + u * (1 - vert)
        rib = np.abs(np.cos(t / .0125 * math.pi))
        cab = mx(P)[:, 0] - open_w(P[:, 2]) - .064                                               # a cable down each front
        cb = step(.022, .017, np.abs(cab)) * (P[:, 1] < .05) * (1 - b)
        ph = P[:, 2] / .062 * 2 * math.pi
        rope = np.maximum(np.sqrt(np.clip(1 - ((cab - .009 * np.sin(ph)) / .010) ** 2, 0, 1)), np.sqrt(np.clip(1 - ((cab + .009 * np.sin(ph)) / .010) ** 2, 0, 1)))
        h = .0017 * knit(u, v) * (1 - b) * (1 - cb) + .0030 * rib * b + .0040 * rope * cb
        pf, pb = patch_front(P), patch_back(P)
        on = np.maximum(step(.002, -.002, pf[0]), step(.002, -.002, pb[0]))
        return h * (1 - on) + d_patch(*pf) + d_patch(*pb) + .0010 * fbm(P, 40, 2, 3)

    def d_collar(P):
        q = mx(P)
        t = q[:, 0] * 1.0 - (P[:, 1] - .08) * 1.0
        return .0030 * np.abs(np.cos((np.arctan2(q[:, 0], -(P[:, 1] - .08)) * .105 + P[:, 2] * .3) / .0125 * math.pi)) + 0 * t

    def d_arm(P):
        x = np.abs(P[:, 0])
        s = step(CUFF1 + .003, CUFF1 - .003, x)
        cf = step(CUFF0 - .003, CUFF0 + .003, x)
        u = np.arctan2(P[:, 1] - .1, P[:, 2] - 1.05) * .072
        d, al = patch_elbow(P)
        on = step(.002, -.002, d) * (1 - cf)
        h = s * ((1 - cf) * (1 - on) * .0017 * knit(u, x) + cf * .0032 * np.abs(np.cos(u / .0125 * math.pi)) + d_patch(d, al) * (1 - cf))
        v = ridged(P + .02 * (vnoise(P, 18, 4)[:, None] - .5), (7, 26, 26), 19)
        h = h + (1 - s) * (.0005 * vnoise(P, 260, 1) + .0022 * step(.90, .99, v) * step(.74, .64, x) + .0008 * step(.7, .95, ridged(P, (60, 22, 22), 6)))
        return h + 1.5 * d_hand(ch, P)

    def d_inner(P):
        h = .00030 * cloth_weave(P, 1700) + creases(P, 31, .0012)
        h = h - .0014 * step(.0022, .0008, np.abs(np.abs(P[:, 0]) - .016)) * (P[:, 1] < .05)
        for z in (.70, .79, .88, .97):
            r = np.hypot(P[:, 0], P[:, 2] - z)
            h = h + .0022 * step(.0080, .0065, r) * (P[:, 1] < .05) - .0016 * step(.0040, .0025, r) * (P[:, 1] < .05)
        return h

    def d_pants(P):
        q = mx(P)
        a = np.arctan2(q[:, 0] - .150, -(q[:, 1] - .07))
        h = .0011 * np.abs(np.cos(a * .085 / .0095 * math.pi)) + creases(P, 40, .0012)                     # corduroy
        d = np.where(P[:, 2] < .62, P[:, 1] - .078, 9)
        h = h - .0016 * step(.0045, .001, np.abs(d))
        kd, al = knee(P)
        return h * step(-.002, .002, kd) + d_patch(kd, al)

    def knee(P):
        U = np.stack([P[:, 0] - .150, P[:, 2] - .400], 1) @ rotm(0, 0, 7)[:2, :2]
        pts = [(-.046, -.052), (.044, -.048), (.042, .050), (-.044, .046)]
        _, al = polyline(U, pts, True)
        return np.where(P[:, 1] < .05, polygon(U, pts), 9), al

    def d_head(P):
        q = mx(P)
        h = .0005 * vnoise(P, 240, 1)
        a = np.degrees(np.arctan2(P[:, 2] - E[2], q[:, 0] - .086))
        r = np.hypot(P[:, 2] - E[2], q[:, 0] - .086)
        h = h - .0016 * (.5 + .5 * np.cos(a * math.pi / 11)) ** 6 * step(.008, .016, r) * step(.056, .034, r) * (np.abs(a) < 58) * (P[:, 1] < 0)      # laugh lines
        d, _ = polyline(q[:, [0, 2]], [(.046, 1.396), (.070, 1.365), (.080, 1.330)])
        h = h - .0026 * bell(d, 0, .0045) * (P[:, 1] < 0)
        return h

    def d_beanie(P):
        q = hat_q(P)
        a = hat_a(q)
        return .0018 * knit(a * RIBS / 2 / math.pi * .0135 * 2 + .00675, q[:, 2], .0135)

    # ------------------------------------------------------------ paint
    def wool(c, base, light, dark, h, top, seed=0):
        v = fbm(c.P, (7, 7, 5), 3, seed)
        s = np.clip(h / top, 0, 1)
        col = mix(base * .60, base * 1.10, s)
        col = mix(col, light, step(.50, .78, v) * .45 * (.4 + .6 * s))
        col = mix(col, dark, step(.46, .28, v) * .40)
        col = mix(col, light, np.clip(c.edge, 0, 1) * .4)
        fz = step(.72, .9, vnoise(c.P, 210, seed + 3))
        return mix(col, light, fz * .25)

    def put_patch(col, c, d, al, a, b, kind, thread):
        P = c.P
        on = step(.0015, -.0015, d)
        if kind == "check":
            t = np.maximum(step(.30, .20, np.abs((P[:, 0] / .022) % 1 - .5)), step(.30, .20, np.abs((P[:, 2] / .022) % 1 - .5)))
            f = mix(a, b, t * .65) * (1 - .18 * ((np.abs((P[:, 0] / .022) % 1 - .5) < .25) & (np.abs((P[:, 2] / .022) % 1 - .5) < .25)))[:, None]
        elif kind == "dots":
            g = np.stack([(P[:, 0] / .019) % 1 - .5, ((P[:, 2] / .019 + .5 * np.floor(P[:, 0] / .019)) % 1) - .5], 1)
            f = mix(a, b, step(.24, .18, norm(g)))
        else:
            f = mix(a, b, step(.4, .75, fbm(P, 22, 3, 5)))
        f = mix(f, f * .6, step(.6, .3, fbm(P, 12, 3, 4)) * .5)
        col = mix(col, f, on)
        col = mix(col, WOOL_DK * .6, bell(d, .003, .003) * .8)
        return mix(col, thread, stitches(d - .004, al, .012, .0022) * .95)

    def p_coat(c):
        P, z = c.P, c.P[:, 2]
        col = wool(c, WOOL, WOOL_LT, WOOL_DK, c.h, .0024, 3)
        b = band(P)
        col = mix(col, mix(hexc("#8E3A12"), hexc("#C76A2A"), np.clip(c.h / .003, 0, 1)), b * .75)
        col = put_patch(col, c, *patch_front(P), hexc("#3F5A72"), hexc("#D7CDB2"), "check", hexc("#E9DCB6"))
        col = put_patch(col, c, *patch_back(P), hexc("#5B6B3E"), hexc("#D9C98E"), "dots", hexc("#E9DCB6"))
        g = step(.70, .60, z) * .40 + step(.64, .82, vnoise(P, 7, 31)) * .35 + .10
        return dict(col=grime(col, c, np.clip(g, 0, 1)), rough=.92)

    def p_collar(c):
        col = mix(hexc("#8E3A12"), hexc("#D2783A"), np.clip(c.h / .003, 0, 1))
        col = mix(col, WOOL_LT, step(.5, .8, fbm(c.P, 9, 3, 4)) * .3)
        return dict(col=grime(col, c, .12), rough=.92)

    def p_buttons(c):
        d = np.stack([norm(c.P - b) for b in BUT], 0).min(0)
        i = np.stack([norm(c.P - b) for b in BUT], 0).argmin(0)
        r = c.P - np.array(BUT)[i]
        w = np.abs(np.sin(r[:, 0] * 420)) * (np.abs(r[:, 0]) > np.abs(r[:, 2])) + np.abs(np.sin(r[:, 2] * 420)) * (np.abs(r[:, 0]) <= np.abs(r[:, 2]))
        return dict(col=mix(hexc("#3A2314"), hexc("#8A5A34"), np.clip(w, 0, 1) * step(.016, .010, d)), rough=.5)

    def p_inner(c):
        P, z = c.P, c.P[:, 2]
        s = step(1.122, 1.117, z) * step(0, .002, shirt(P) * -1 + .012)
        w = mix(LINEN, hexc("#F1EAD6"), step(.4, .7, fbm(P, 9, 3, 2)))
        st = step(.0024, .0012, np.abs((P[:, 0] / .021) % 1 - .5) * .021)
        w = mix(w, hexc("#7A8CA0"), st * .75)                                                 # thin blue stripes
        w = mix(w, w * .55, step(.004, .001, np.abs(np.abs(P[:, 0]) - .016)) * (P[:, 1] < .05) * .7)
        for zb in (.70, .79, .88, .97):
            r = np.hypot(P[:, 0], z - zb)
            w = mix(w, w * .5, bell(r, .0092, .0018) * (P[:, 1] < .05) * .8)
            w = mix(w, hexc("#F3EDDC"), step(.0082, .0070, r) * (P[:, 1] < .05))
            w = mix(w, hexc("#5A4A3A"), step(.0036, .0024, r) * (P[:, 1] < .05) * .8)
        w = mix(w, hexc("#8F6B35"), step(.62, .76, vnoise(P, 15, 27)) * bell(z, .86, .08) * .45)      # tea
        w = mix(w, hexc("#17151A"), step(-.55, -.85, c.up) * step(.66, .60, z) * .9)
        w = grime(w, c, .10, hexc("#7A684C"), 18)
        sk = skin(c, SKIN, 3)
        return dict(col=mix(sk, w, s), rough=mix(F(.55), F(.88), s))

    def p_straps(c):
        P, z = c.P, c.P[:, 2]
        x = mx(P)[:, 0] - strap_x(z)
        col = mix(hexc("#3C2A22"), hexc("#7E2F24"), step(.0085, .0070, np.abs(x)))
        col = mix(col, hexc("#D8B15A"), step(.0022, .0012, np.abs(x)) * .8)
        col = col * (.86 + .14 * np.sin(z * 1800))[:, None]
        col = mix(col, col * 1.5, c.edge * .4)
        m = metal_paint(c)
        cl = step(.0165, .0155, np.abs(z - .715)) * step(.0172, .0190, shirt0(P))
        return dict(col=mix(col, m["col"], cl), rough=mix(F(.8), m["rough"], cl), metal=.85 * cl)

    def p_pants(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        a = np.arctan2(q[:, 0] - .150, -(q[:, 1] - .07))
        s = np.abs(np.cos(a * .085 / .0095 * math.pi))
        v = fbm(P, (7, 7, 5), 3, 6)
        col = mix(hexc("#5E4A33"), hexc("#8A7050"), s)
        col = mix(col, hexc("#AE9468"), step(.50, .78, v) * .45)
        col = mix(col, hexc("#3E2F20"), step(.46, .28, v) * .45)
        col = mix(col, hexc("#B9A17A"), c.edge * .4 + .35 * bell(z, .40, .05) * step(.02, -.02, P[:, 1]))
        d = np.where(z < .62, P[:, 1] - .078, 9)
        col = mix(col, hexc("#32251A"), step(.006, .001, np.abs(d)) * .75)
        col = put_patch(col, c, *knee(P), hexc("#B9561C"), hexc("#D98440"), "plain", hexc("#EFE0B8"))
        g = step(.28, .13, z) * .8 + step(.66, .84, vnoise(P, 6, 31)) * .3 + .06
        return dict(col=grime(col, c, np.clip(g, 0, 1)), rough=.90)

    def p_arm(c):
        P, x = c.P, np.abs(c.P[:, 0])
        s = step(CUFF1 + .0012, CUFF1 - .0012, x)
        cf = step(CUFF0 - .002, CUFF0 + .002, x)
        sl = wool(c, WOOL, WOOL_LT, WOOL_DK, c.h, .0024, 3)
        sl = mix(sl, mix(hexc("#8E3A12"), hexc("#D2783A"), np.clip(c.h / .003, 0, 1)), cf * .8)
        d, al = patch_elbow(P)
        d = np.where(x < CUFF0 - .004, d, 9)
        sl = put_patch(sl, c, d, al, hexc("#5A3A22"), hexc("#85603C"), "plain", hexc("#E3C98C"))         # leather elbows
        sl = mix(sl, WOOL_DK * .7, bell(x, CUFF0 - .003, .0035) * .7)
        sl = grime(sl, c, .12 + .25 * step(.6, .8, vnoise(P, 9, 8)))
        col = skin(c, SKIN, 5, bell(x, .40, .03) * .3)
        sp = step(.72, .82, vnoise(P, 75, 9)) * step(.42, .60, vnoise(P, 16, 4)) * (P[:, 2] > 1.03)
        col = mix(col, hexc("#A5694A"), sp * .5)                                                         # age spots
        v = ridged(P + .02 * (vnoise(P, 18, 4)[:, None] - .5), (7, 26, 26), 19)
        col = mix(col, hexc("#8E8AA0"), step(.86, .98, v) * step(.74, .62, x) * .30)                      # blue veins
        hr = step(.80, .95, ridged(P + .02 * (vnoise(P, 25, 5)[:, None] - .5), (70, 330, 330), 18)) * step(.68, .60, x)
        col = mix(col, hexc("#F2EEE2"), hr * .30)
        # an old faded swallow on the left forearm
        U = np.stack([P[:, 0] - .553, P[:, 1] - .075], 1) @ rotm(0, 0, 20)[:2, :2]
        b = np.minimum(flat_curve(U, [(-.024, 0, .0015), (-.006, .001, .0050), (.010, .002, .0042), (.017, .003, .0010)]),
                       np.minimum(flat_curve(U, [(0, .002, .0045), (-.004, .015, .0036), (-.018, .026, .0008)]), flat_curve(U, [(0, 0, .0045), (-.006, -.013, .0034), (-.020, -.021, .0008)])))
        b = np.minimum(b, np.minimum(flat_curve(U, [(-.022, 0, .0018), (-.036, .007, .0006)]), flat_curve(U, [(-.022, 0, .0018), (-.036, -.006, .0006)])))
        col = mix(col, hexc("#46607A"), step(.0008, -.0008, b) * (P[:, 2] > 1.05) * step(.2, .5, fbm(P, 80, 2, 3)) * .62)
        col = hand_paint(ch, TIPS, P, col, RED, hexc("#EBCFB4"), hexc("#7A4A34"), dirt=.05)
        col = grime(col, c, .06 * np.ones(len(P), F), hexc("#7A4A30"), 30)
        col = mix(col, hexc("#6A3A28"), step(CUFF1 + .016, CUFF1, x) * .45)
        return dict(col=mix(col, sl, s), rough=mix(F(.56), F(.90), s))

    def p_head(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        nose = step(.062, .022, norm(P - A(.001, -.238, 1.388)))
        blush = nose * .65 + bell(np.hypot(q[:, 0] - .082, z - 1.385), 0, .032) * fr * .60 + step(.155, .185, q[:, 0]) * .45
        col = skin(c, SKIN, 7, blush, RED)
        vn = step(.88, .98, ridged(P, 90, 6)) * np.clip(nose * 1.5 + bell(np.hypot(q[:, 0] - .082, z - 1.385), 0, .024) * fr, 0, 1)
        col = mix(col, hexc("#A83A34"), vn * .35)                                                       # tiny burst veins
        eye = np.hypot((q[:, 0] - .057) / 1.15, (z - 1.425) / .9)
        col = mix(col, hexc("#A8665C"), step(.050, .022, eye) * fr * .40)
        col = mix(col, hexc("#9A5A48"), bell(np.abs(z - 1.4035 - 6 * (q[:, 0] - .058) ** 2 + .008), 0, .003) * step(.036, .024, np.abs(q[:, 0] - .058)) * fr * .5)
        col = mix(col, hexc("#A5694A"), step(.74, .82, vnoise(P, 60, 9)) * step(.05, .09, q[:, 0]) * .40)
        d, _ = polyline(q[:, [0, 2]], [(.046, 1.396), (.070, 1.365), (.080, 1.330)])
        col = mix(col, hexc("#A05C46"), bell(d, 0, .005) * fr * .5)
        mouth = np.maximum(np.maximum(np.abs(z - 1.312) - .020, q[:, 0] - .050), P[:, 1] + .10)
        col = mix(col, hexc("#3A1512"), step(.004, -.004, mouth))
        col = mix(col, hexc("#4A231A"), step(.0035, -.001, ell(q, (.017, -.216, 1.350), (.0105, .015, .010))))
        col = mix(col, hexc("#9A4A38"), step(.004, -.003, ear_bowl(q, EARC, 1.12, 34, 8)) * .65)
        col = grime(col, c, .05 * np.ones(len(P), F), hexc("#8A5A40"), 24)
        return dict(col=col, rough=np.clip(.55 - .15 * nose, .2, 1))

    def p_beanie(c):
        q = hat_q(c.P)
        col = wool(c, GREY, GREY_LT, GREY_DK, c.h, .0020, 13)
        g = np.abs(np.cos(hat_a(q) * RIBS / 2))
        col = mix(col, GREY_DK, step(.45, .10, g) * .55)
        br = step(.058, .052, q[:, 2])
        col = mix(col, hexc("#9A3B1C"), br * step(.0065, .0050, np.abs(q[:, 2] - .020)) * .80)              # one orange line on the brim
        # darning on the left side
        U = np.stack([np.arctan2(q[:, 0], -q[:, 1]) * .18 - .115, q[:, 2] - .100], 1)
        dn = np.maximum(np.abs(U[:, 0]) - .022, np.abs(U[:, 1]) - .020)
        w = ((np.floor(U[:, 0] / .0055) + np.floor(U[:, 1] / .0055)) % 2)
        col = mix(col, mix(hexc("#B98B3A"), hexc("#E2BE6A"), w), step(.002, -.002, dn) * .85)
        return dict(col=grime(col, c, .10, hexc("#4A4238")), rough=.93)

    def p_pom(c):
        v = vnoise(c.P, 130, 4)
        return dict(col=mix(hexc("#7E3412"), hexc("#F09A4A"), v * .8 + .2 * c.edge), rough=.95)

    def p_lip(c):
        return dict(col=mix(hexc("#B8685A"), hexc("#8A4038"), step(.5, .8, ridged(c.P, (300, 60, 60), 3)) * .5), rough=.45)

    GOLDW = lambda c: metal_paint(c, hexc("#B08A3E"), hexc("#5A4218"), hexc("#F3D98C"), 5, .30)
    HB = ((-.26, -.30, 1.24), (.26, .20, 1.68))
    HAIR = lambda s, g=None: hair_paint(WHITE, WHITE_LT, s, .0020, g)
    ch.add(Part("head", head, HB, p_head, 4600, d_head, "Head", .0034, uv=1.30, shade=.95))
    ch.add(Part("beard", beard, ((-.22, -.30, .92), (.22, .03, 1.46)), HAIR(1, hexc("#8E8A82")), 3300, lambda P: .0020 * soft_strands(*beard_uv(P), 3, 115, .10), "Head", .0046, uv=.95, shade=.85))
    ch.add(Part("moustache", moustache, ((-.15, -.27, 1.17), (.15, -.12, 1.39)), HAIR(2), 1100, lambda P: .0020 * soft_strands(*mous_uv(P), 4, 125, .10), "Head", .0030, uv=1.05, shade=.8))
    ch.add(Part("brows", brows, ((-.16, -.22, 1.44), (.16, -.07, 1.56)), HAIR(3), 700,
                lambda P: .0020 * soft_strands(P[:, 2] * .8 + .75 * np.abs(P[:, 0]), P[:, 0], 6, 125, .12), "Head", .0026, uv=1.1, shade=.6, cast=False))
    ch.add(Part("hair", hair, ((-.24, -.08, 1.33), (.24, .24, 1.58)), HAIR(4, hexc("#8E8A82")), 1100, lambda P: .0020 * soft_strands(*hair_uv(P), 3, 115, .12), "Head", .0040, uv=.8, shade=.8))
    ch.add(Part("beanie", beanie, ((-.24, -.24, 1.42), (.24, .27, 1.76)), p_beanie, 3000, d_beanie, "Head", .0042, uv=.95, shade=.9))
    ch.add(Part("pom", pom, ((-.05, .05, 1.67), (.09, .19, 1.81)), p_pom, 420, lambda P: .003 * vnoise(P, 130, 4), "Head", .0040, uv=.7))
    ch.add(Part("eyes", lambda P: sphere(mx(P), E, ER), ((-.11, -.20, 1.39), (.11, -.10, 1.49)), paint_eye(hexc("#4E7FA8"), E, ER, (0, -1, -.10)), 520, None, "Head", .004, uv=1.8, shade=.35, brush=.2, cast=False))
    ch.add(Part("glasses", glasses, ((-.20, -.26, 1.37), (.20, .05, 1.50)), GOLDW, 1500, None, "Head", .0024, uv=.8, shade=.4, brush=.3, smooth=2, cast=False, hide=False))
    ch.add(Part("lip", lip, ((-.05, -.21, 1.28), (.05, -.14, 1.33)), p_lip, 200, None, "Head", .0024, shade=.5, cast=False))
    solid = lambda P: smin(smin(shirt0(P), neck(P), .04), legs(P), .05)

    def mixw(V, W, ix):
        c = step(.12, .05, norm(V - CARD.C))
        C = np.zeros_like(W)
        C[:, ix[CARD_BONE]] = 1
        return W + (C - W) * c[:, None]
    CARD = Card(ch, coat0, .146, .905, .015)
    ch.carrier(solid, ((-.32, -.18, .08), (.32, .32, 1.34)), 8, bone_mix=mixw)
    ch.add(Part("inner", inner, ((-.28, -.18, .50), (.28, .30, 1.30)), p_inner, 1600, d_inner, None, .0050))
    ch.add(Part("straps", straps, ((-.13, -.18, .59), (.13, .05, 1.11)), p_straps, 700, None, None, .0036, uv=.9, shade=.7, cast=False))
    ch.add(Part("pants", pants, ((-.30, -.12, .09), (.30, .28, .72)), p_pants, 2800, d_pants, None, .0048))
    ch.add(Part("coat", coat, ((-.32, -.20, .56), (.32, .34, 1.20)), p_coat, 3600, d_coat, None, .0048))
    ch.add(Part("collar", collar, ((-.15, -.08, 1.00), (.15, .24, 1.20)), p_collar, 800, d_collar, None, .0044))
    ch.add(Part("buttons", buttons, ((-.16, -.19, .63), (-.06, -.02, .97)), p_buttons, 210, None, "rigid", .0030, uv=1.0, shade=.5, cast=False, hide=False))
    ch.add(Part("boots", boots, ((-.27, -.20, -.01), (.27, .22, .18)),
                lambda c: boots_paint(c, FOOT, .168, hexc("#5E4630"), hexc("#4A3524"), hexc("#9A7A54"), hexc("#8E6C48"), hexc("#D8CBA6")), 2200,
                lambda P: .0007 * fbm(P, 70, 3, 1), None, .0042, smooth=2, carry=False))
    ch.add_v3_arms(p_arm, arms, d_arm, wrist=(.575, .650), puff=-.0015, tris=5000)
    LAMP = (0, .000, 1.594)
    return ch, dict(row="Prisoner_3", **ch.look(card=CARD.face, lamp=LAMP, name="Dede")), LAMP


# <<< dede
# >>> cita
def moved(p, about, size, off):
    """The same Part scaled round `about` and shifted: lets a finished head sit lower or be bigger."""
    a, o, n = A(*about), A(*off), F(size)
    into = lambda P: ((P - a - o) / n + a).astype(F)
    f, g, h = p.sdf, p.paint, p.detail

    def paint(c):
        k = copy.copy(c)
        k.P = into(c.P)
        return g(k)
    p.sdf, p.paint = (lambda P: f(into(P)) * n), paint
    if h:
        p.detail = lambda P: h(into(P))
    p.box = tuple(tuple((np.array(b) - a) * n + a + o) for b in p.box)
    return p


# ================================================================================================ 4 CITA
def cita():
    ch = Character("Prisoner_G50_4", rig="prisoner")
    J, TIPS = ch.J, finger_tips(ch)
    SKIN, RED = hexc("#93583A"), hexc("#A8412C")
    SUIT, SUIT_LT, SUIT_DK = hexc("#DE6A17"), hexc("#F79E45"), hexc("#8E390D")
    HAIR, HAIR_LT = hexc("#2B1C18"), hexc("#7A4A30")
    YEL, YEL_LT, YEL_DK = hexc("#EDB51F"), hexc("#FFE06A"), hexc("#A8690E")
    TAPE, BLACK = hexc("#DDE3DC"), hexc("#26262B")

    # ------------------------------------------------------------ body: straight shoulders, slim waist, strong legs
    Z_ = [.60, .68, .77, .86, .95, 1.02, 1.08, 1.13]

    def torso(P):
        q = mx(P)
        d = loft(P, Z_, [.166, .178, .148, .142, .162, .172, .150, .085], [.120, .128, .106, .102, .114, .116, .100, .062], [.078, .082, .076, .072, .072, .082, .098, .110])
        d = smax(smax(d, P[:, 2] - 1.112, .05), .625 - P[:, 2], .06)
        d = smin(d, ell(q, (.060, .004, .972), (.080, .060, .066)), .06)
        return smin(d, cone(q, (.05, .108, 1.080), (.222, .120, 1.074), .060, .056), .05)

    NECK = curve([(0, .108, 1.03, .074), (0, .096, 1.11, .063), (0, .062, 1.21, .058), (0, .025, 1.32, .060)], 4)

    def neck(P):
        d = chain(P, NECK[:, :3], NECK[:, 3])
        return smin(d, cone(mx(P), (.018, .014, 1.090), (.140, .070, 1.108), .010, .010), .022)

    def inner(P):
        return np.minimum(smin(neck(P), torso(P) + .002, .03), smax(torso(P) - .003, P[:, 2] - TOPZ(P), .004))

    def TOPZ(P):  # upper edge of the black tank top
        return 1.050 + .9 * np.maximum(np.abs(P[:, 0]) - .035, 0)

    def legs(P):
        q = mx(P)
        C = curve([(.108, .078, .655, .100), (.136, .068, .510, .090), (.153, .064, .370, .076), (.162, .090, .230, .072), (.165, .106, .160, .070)], 4)
        d = chain(q, C[:, :3], C[:, 3])
        d = smin(d, ell(P, (0, .078, .665), (.160, .118, .105)), .04)
        return smin(d, ell(q, (.070, .140, .655), (.086, .074, .084)), .04)

    def suit0(P):
        return smin(torso(P) - F(.012), legs(P) - F(.004), .05)

    def open_w(z):  # zipped up to the chest, open above
        return np.interp(z, [.985, 1.00, 1.06, 1.12], [-.02, .004, .040, .066]).astype(F)

    def suit_solid(P):
        q = mx(P)
        z = P[:, 2]
        a = np.arctan2(P[:, 0], -(P[:, 1] - .075))
        al = np.arctan2(q[:, 0] - .152, -(q[:, 1] - .075))
        f = ring_folds(P, z, .011, .046, bell(z, .835, .045), 23, .3 * np.sin(a * 2 + 1))                    # blouses over the belt
        f = f + ring_folds(P, z, .006, .036, bell(z, .715, .035), 25, .3 * np.sin(a))
        f = f + ring_folds(q, z, .008, .050, bell(z, .400, .055) * (q[:, 1] > .05) + .8 * bell(z, .285, .04), 22, .2 * np.sin(al))
        f = f + .006 * (.5 + .5 * np.sin(al * 5 + 4 * vnoise(P, 6, 28))) ** 2 * bell(z, .54, .07)
        f = f + ring_folds(q, q[:, 0], .0065, .036, step(.17, .21, q[:, 0]), 9, .4 * vnoise(P, 8, 2)) * step(1.12, 1.05, z)
        d = smin(suit0(P), cone(q, (.12, .116, 1.074), (.286, .121, 1.068), .076, .066), .035) - f
        r = np.hypot(q[:, 0] - .163, q[:, 1] - .094)
        roll = np.maximum(np.abs(z - .222) - .028, r - .108 + .002 * vnoise(P, 30, 3))                       # rolled trouser ends
        return smin(d, smax(smax(d - .012, roll, .012), z - .252, .012), .005)

    def suit(P):
        q = mx(P)
        z = P[:, 2]
        d = suit_solid(P)
        d = smax(d, -np.maximum(np.maximum(q[:, 0] - open_w(z), P[:, 1] - .05), .97 - z), .007)
        d = smax(d, -cone(P, (0, .094, 1.105), (0, .03, 1.36), .078, .150), .010)
        d = smax(d, .196 - z, .008)
        d = smax(d, q[:, 0] - .272, .008)
        lim = np.minimum(torso(P) - .003, neck(P)) - F(.0015)
        return np.maximum(d, -np.where(z > .95, lim, 9))

    def collar(P):  # popped collar
        q = mx(P)
        s = smin(torso(P) - .014, cone(P, (0, .100, 1.07), (0, .066, 1.24), .090, .104), .03)
        t = np.abs(s - .0075) - .0060
        U = q[:, [0, 2]]
        fl = np.maximum(polygon(U, [(.036, 1.158), (.092, 1.196), (.150, 1.090), (.106, 1.040), (.060, 1.075)]), P[:, 1] - .085)
        bk = np.maximum(np.abs(P[:, 2] - 1.158) - .040, .05 - P[:, 1])
        return smax(t, np.minimum(fl, bk), .006)

    BZ = lambda P: P[:, 2] - .768 - .012 * step(0, .2, P[:, 1])

    def belt(P):
        d = smax(suit0(P) - .0150, np.abs(BZ(P)) - .0205, .004)
        d = np.maximum(d, -(suit0(P) + .004))
        k = front_hit(suit0, 0, .768) + A(0, -.016, 0)
        d = np.minimum(d, np.maximum(box(P, k, (.032, .0065, .026), .005), -box(P, k + A(0, -.006, 0), (.020, .006, .013), .003)))
        return np.minimum(d, box(P, k + A(.004, -.004, 0), (.0035, .0050, .018), .002))

    PO = {}
    for nm, x, y in (("pouch", -.178, .040), ("roll", .186, .075)):
        g = grad(suit0, A(x, y, .745)[None], .02)[0]
        g[2] = 0
        g = g / np.sqrt((g ** 2).sum())
        c = A(x, y, .745) - g * suit0(A(x, y, .745)[None])[0]
        PO[nm] = (c, np.stack([np.cross(g, A(0, 0, 1)), g, A(0, 0, 1)], 1).astype(F))

    def pouch_q(P):
        c, R = PO["pouch"]
        return (P - c) @ R

    def pouch(P):  # tool pouch with a flap; a roll of tape on the other hip
        q = pouch_q(P)
        d = box(q, (0, .028, -.030), (.046, .022, .052), .012)
        d = smin(d, box(q, (0, .033, .004), (.050, .024, .022), .008), .003)
        d = np.minimum(d, ell(q, (0, .058, -.010), (.008, .005, .008)))
        c, R = PO["roll"]
        r = (P - c) @ R
        a = np.hypot(r[:, 0], r[:, 2] + .040)
        d = np.minimum(d, np.maximum(np.maximum(a - .040, .021 - a), np.abs(r[:, 1] - .032) - .013) - .002)
        return np.minimum(d, chain(r, [(0, .012, .030), (0, .036, .006), (0, .032, -.020)], [.0045] * 3))

    def pads(P):  # rubber knee pads
        q = mx(P)
        U = np.stack([(q[:, 0] - .153) / .82, q[:, 2] - .395], 1)
        reg = norm(U) - .062
        b = legs(P) - .010
        d = smax(b - .016 + .010 * np.clip(norm(U) / .062, 0, 1) ** 2, np.maximum(reg, P[:, 1] - .05), .006)
        rib = smax(b - .021, np.maximum(np.minimum(np.abs(U[:, 1]) - .005, np.abs(np.abs(U[:, 1]) - .024) - .005), np.maximum(norm(U) - .046, P[:, 1] - .05)), .004)
        st = smax(b - .0045, np.minimum(np.abs(U[:, 1] - .034), np.abs(U[:, 1] + .034)) - .0095, .003)
        return np.minimum(np.minimum(d, rib), np.maximum(st, -(b + .012)))

    FOOT = (.166, .022)

    def boots(P):
        return boot(mx(P), 1, c=FOOT, w=.066, l=.168, shaft=.080, top=.200, toe=.98)[0]

    # ------------------------------------------------------------ arms: rolled sleeves, taped wrists
    CUFF0, CUFF1 = .400, .492
    SL = {s: arm_curve(ch, s, [0, .30, .62, 1, 1.25, 1.55], [.064, .064, .062, .062, .061, .060]) for s in (1, -1)}
    FA = {s: arm_curve(ch, s, [.8, 1, 1.30, 1.70, 2.0], [.042, .045, .0485, .039, .037]) for s in (1, -1)}

    def arms(P):
        def f(q, s, k):
            x = q[:, 0] * s
            sl = chain(q, SL[s][:, :3], SL[s][:, 3])
            sl = sl - ring_folds(q, x, .008, .036, step(.24, .30, x) * step(.40, .38, x), 33 + s, .5 * vnoise(q, 9, 2))
            cf = smax(chain(q, SL[s][:, :3], SL[s][:, 3] + .010) - .0025 * vnoise(q, 26, 5), np.abs(x - (CUFF0 + CUFF1) / 2) - (CUFF1 - CUFF0) / 2, .013)
            sl = smin(smax(sl, x - CUFF1 + .01, .006), cf, .006)
            return np.minimum(sl, chain(q, FA[s][:, :3], FA[s][:, 3]))
        return both_arms(P, f)

    # ------------------------------------------------------------ head
    E, ER = (.0600, -.1130, 1.462), .0440
    EARC = (.146, .010, 1.440)

    def head0(P):
        q = mx(P)
        d = ell(q, (0, .018, 1.510), (.148, .160, .146))
        d = smin(d, ell(q, (0, -.030, 1.395), (.110, .112, .090)), .07)
        d = smin(d, ell(q, (0, -.108, 1.320), (.040, .034, .028)), .045)
        d = smin(d, ell(q, (.070, -.104, 1.406), (.042, .036, .034)), .04)                # round cheeks
        return smin(d, cone(q, (0, -.128, 1.522), (.080, -.110, 1.530), .018, .016), .03)

    MZ = lambda x: 1.3515 + .16 * x + 5.5 * x * x                                          # lopsided grin
    HH = lambda x: .0115 * np.sqrt(np.clip(1 - (x / .054) ** 2, 0, 1))

    def head1(P):
        return smin(head0(P), ell(P, (0, -.106, 1.362), (.058, .042, .038)), .03)
    LX = np.linspace(-.054, .054, 11)
    LY = np.array([front_hit(head1, x, MZ(x))[1] for x in LX])
    YL = lambda x: np.interp(x, LX, LY).astype(F)

    def mouth_hole(P):
        return np.maximum(np.maximum(np.abs(P[:, 2] - MZ(P[:, 0])) - HH(P[:, 0]), np.abs(P[:, 0]) - .053), P[:, 1] - YL(P[:, 0]) - .034)

    def head(P):
        q = mx(P)
        d = head1(P)
        d = smax(d, -ell(q, (.060, -.169, 1.470), (.054, .032, .044)), .034)
        d = smin(d, lids(q, E, ER, lambda t: .0215 + .10 * t - 7.0 * t * t, lambda t: -.0175 + .14 * t + 6.5 * t * t, .0048), .016)
        C = curve([(0, -.124, 1.488, .010), (0, -.136, 1.458, .012), (0, -.155, 1.428, .016), (0, -.165, 1.415, .021)], 4)
        n = chain(P, C[:, :3], C[:, 3])
        n = smin(n, ell(q, (.0195, -.148, 1.409), (.0155, .021, .0145)), .012)
        n = smax(n, -ell(q, (.0110, -.157, 1.393), (.0072, .011, .0075)), .005)
        d = smin(d, n, .020)
        z = MZ(LX)
        d = smin(d, chain(P, np.stack([LX, LY - .001, z + HH(LX) + .0070], 1), [.002, .005, .0075, .0092, .0100, .0088, .0100, .0092, .0075, .005, .002]), .007)
        d = smin(d, chain(P, np.stack([LX, LY - .001, z - HH(LX) - .0085], 1), [.002, .006, .0092, .0115, .0128, .0132, .0128, .0115, .0092, .006, .002]), .007)
        d = smax(d, -mouth_hole(P), .004)
        d = smax(d, -sphere(P, (.069, YL(np.array([.054]))[0] - .004, float(MZ(.060)) + .003), .0085), .010)      # dimple
        return smin(d, ear(q, EARC, .92, 20, 8, .95), .012)

    def teeth(P):
        x = P[:, 0]
        y = P[:, 1] - YL(x) - .010
        d = np.maximum(np.maximum(np.abs(y) - .005, np.abs(P[:, 2] - MZ(x) - .0030) - .0135), np.abs(x) - .049)
        return d * .8

    def lash(P):  # upper lash line with a little wing
        t = np.linspace(-.036, .040, 9)
        z = E[2] + .0215 + .10 * t - 7.0 * t * t
        r = ER + .0045
        y = E[1] - np.sqrt(np.clip(r * r - t * t - (z - E[2]) ** 2, 1e-5, None))
        pts = np.concatenate([np.stack([E[0] + t, y, z], 1), [[E[0] + .054, y[-1] + .008, z[-1] + .008]]])
        return chain(mx(P), pts, [.0016, .0024, .0030, .0034, .0036, .0038, .0040, .0042, .0038, .0008])

    def brows(P):
        q = mx(P)
        lift = np.where(P[:, 0] > 0, .013, 0).astype(F) * step(.02, .07, q[:, 0])
        reg = flat_curve(q[:, [0, 2]] - A(0, 1) * lift[:, None], [(.022, 1.5220, .0075), (.055, 1.5370, .0085), (.088, 1.5390, .0070), (.120, 1.5160, .0015)])
        lk = locks(q[:, 2] - .3 * q[:, 0], q[:, 0], .0065, 3)
        return smax(np.maximum(patch(head0, P, reg - .0015 * lk, .007 + .0025 * lk, .007), P[:, 1] + .03), -.02 - head0(P), .002)

    # ------------------------------------------------------------ hair: combed back tight into a big curly puff
    PUFF, PR = A(0, .092, 1.735), .118
    HL = lambda y: np.interp(y, [-.17, -.11, -.05, -.01, .03, .10, .20], [1.600, 1.592, 1.540, 1.490, 1.450, 1.410, 1.392]).astype(F)

    def cap(P):
        d = ell(P, (0, .022, 1.512), (.156, .172, .154))
        d = smin(d, cone(P, (0, .075, 1.600), PUFF, .088, .060), .05)
        d = smax(d, HL(P[:, 1]) - P[:, 2] + .004 * np.sin(P[:, 0] * 130), .010)
        u, v = cap_uv(P)
        return d - .005 * (locks(u, v, .016, 5) - .7)

    def cap_uv(P):  # flow lines run to the hair tie
        r = P - A(0, .085, 1.665)
        a = np.arctan2(r[:, 0], r[:, 1])
        return a * .150, norm(r)
    rng = np.random.default_rng(5)
    CURLS = []
    for i in range(84):
        k = (i + .5) / 84
        ph, th = math.acos(1 - 1.80 * k), i * 2.39996
        n = np.array([math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), math.cos(ph)])
        CURLS.append((PUFF + n * PR * rng.uniform(.88, 1.06) * np.array([1.10, .98, .92]), rng.uniform(.025, .036)))
    CP, CR = np.array([c for c, _ in CURLS], F), np.array([r for _, r in CURLS], F)

    def curl_near(P):
        D = np.sqrt(np.maximum(((P ** 2).sum(1)[:, None] + (CP ** 2).sum(1)[None] - 2 * P @ CP.T), 0)) - CR[None]
        return D

    def puff(P):
        d = ell(P, PUFF, (PR * 1.05, PR * .95, PR * .90))
        D = np.sort(curl_near(P), 1)
        c = smin(D[:, 0], D[:, 1], .012)
        return smin(d, c, .010) - .004 * (curl_rel(P) - .5)

    def curl_rel(P):  # every ball is wound like a spring
        i = curl_near(P).argmin(1)
        q = P - CP[i]
        n = CP[i] - PUFF
        n = n / norm(n)[:, None]
        t = np.stack([-n[:, 1], n[:, 0], n[:, 2] * 0], 1) + A(1e-4, 0, 0)
        t = t / norm(t)[:, None]
        w = np.cross(n, t)
        x, y = np.einsum("ij,ij->i", q, t), np.einsum("ij,ij->i", q, w)
        x, y = x + .006 * (vnoise(P, 45, 7) - .5), y + .006 * (vnoise(P, 45, 8) - .5)
        ph = np.hypot(x, y) / .0115 * math.pi + np.arctan2(y, x) * np.where(i % 2, .5, -.5)
        return np.sqrt(np.abs(np.sin(ph)) + 1e-4)

    # ------------------------------------------------------------ bandana
    BN = rotm(-17, 0, 0)

    def ban_q(P):
        return (P - A(0, .016, 1.578)) @ BN

    def bandana(P):
        q = ban_q(P)
        a = np.arctan2(q[:, 0], q[:, 1])
        s = ell(P, (0, .022, 1.512), (.1585, .1745, .1565))
        w = .030 + .008 * step(.5, 2.4, np.abs(a))
        f = .0040 * np.abs(np.sin(q[:, 2] * 105 + 1.6 * vnoise(np.stack([a * 2, a * 0, a * 0], 1), 1, 4) + 1.2 * np.sin(a * 2)))
        d = smax(s - .004 - f, np.abs(q[:, 2]) - w, .008)
        d = np.maximum(d, -(s + .006))
        K = A(.118, .128, 1.528)                                                              # knot behind the left ear
        d = np.minimum(d, ell(P, K, (.026, .024, .022)) - .004 * np.abs(np.sin(P[:, 2] * 160)))
        for tip, bend, r in ((A(.215, .205, 1.480), A(.170, .180, 1.545), .024), (A(.150, .225, 1.415), A(.150, .190, 1.480), .026)):
            C = curve([(*K, .012), (*bend, r), (*tip, r * .55)], 5)
            tl = chain(P, C[:, :3], C[:, 3])
            e = tip - K
            nn = np.cross(bend - K, e)
            nn = nn / np.sqrt((nn ** 2).sum())
            pl = np.abs((P - K) @ nn - .010 * np.sin((P - K) @ e * 260)) - .0048
            d = np.minimum(d, smax(tl, pl, .004))
        return d

    def hoops(P):
        return torus(mx(P), (.166, -.008, 1.372), .0195, .0034, rotm(0, 90, 70))

    # ------------------------------------------------------------ relief
    def suit_seams(P):
        q = mx(P)
        z = P[:, 2]
        yield np.where((z > .80) & (q[:, 0] > .09), P[:, 1] - .082, 9), z
        yield np.where(z < .68, P[:, 1] - .078, 9), z
        yield np.where((P[:, 1] > .08) & (z > .9), z - 1.035 - .012 * np.cos(P[:, 0] * 18), 9), P[:, 0]
        yield np.where((P[:, 1] < .07) & (z > .98), q[:, 0] - open_w(z) - .018, 9), z
        yield np.where((P[:, 1] < .05) & (z > .79) & (z <= .985), q[:, 0] - .018, 9), z
        yield np.where(z > .95, q[:, 0] - .222 - .02 * (P[:, 1] - .1), 9), P[:, 1] + P[:, 2]
        yield np.where((P[:, 1] > .1) & (z < .73) & (z > .56), P[:, 0], 9), z

    POCK = [(-.040, .036), (.040, .040), (.040, -.042), (0, -.054), (-.040, -.042)]

    def thigh(P):  # cargo pocket on the outside of each thigh
        q = mx(P)
        U = np.stack([P[:, 1] - .070, P[:, 2] - .540], 1)
        pts = [(-.046, .046), (.046, .046), (.043, -.048), (-.043, -.048)]
        _, al = polyline(U, pts, True)
        return np.where(q[:, 0] > .165, polygon(U, pts), 9), al, U[:, 1]

    def chestp(P):
        U = np.stack([P[:, 0] + .092, P[:, 2] - .985], 1)
        _, al = polyline(U, POCK, True)
        return np.where((P[:, 1] < .05), polygon(U, [(a * .85, b * .8) for a, b in POCK]), 9), al

    def tapes(P):  # < 0 on the reflective bands: round the chest, the sleeves and the shins
        x, z = np.abs(P[:, 0]), P[:, 2]
        d = np.where((z > .80) & (x < .22), np.abs(z - .905) - .0165, 9)
        d = np.minimum(d, np.where(x > .24, np.abs(x - .322) - .0165, 9))
        return np.minimum(d, np.where(z < .36, np.abs(z - .302) - .0165, 9))

    def d_suit(P):
        h = .00035 * cloth_weave(P, 1500) + .0009 * (fbm(P, 26, 3, 5) - .5) * 2 + creases(P, 54, .0012)
        for d, al in suit_seams(P):
            h = h - .0016 * step(.0045, .001, np.abs(d)) + .0009 * stitches(np.abs(d) - .007, al)
        d, al, v = thigh(P)
        h = h + .0026 * step(.0015, -.0015, d) + .0010 * stitches(d + .006, al) + .0016 * step(.018, .021, v) * step(.001, -.001, d)
        d, al = chestp(P)
        h = h + .0022 * step(.0015, -.0015, d) + .0010 * stitches(d + .006, al)
        t = tapes(P)
        h = h + .0014 * step(.0010, -.0010, t) + .0008 * stitches(t + .003, P[:, 0] + P[:, 1])
        zp = np.where((P[:, 1] < .05) & (P[:, 2] > .79) & (P[:, 2] < .985), np.abs(P[:, 0]), 9)
        return h + step(.0070, .0055, zp) * (.0015 + .0018 * (np.abs((P[:, 2] / .0072) % 1 - .5) < .27))

    def d_arm(P):
        x = np.abs(P[:, 0])
        s = step(CUFF1 + .003, CUFF1 - .003, x)
        h = s * (.00035 * cloth_weave(P[:, [1, 0, 2]], 1500) + .0008 * (fbm(P, 30, 3, 5) - .5))
        a = np.arctan2(P[:, 1] - .1, P[:, 2] - 1.06) * .065
        for e in (CUFF0 + .012, CUFF1 - .012):
            h = h + s * .0009 * stitches(x - e, a)
        h = h + .0014 * step(.0010, -.0010, tapes(P)) * s
        w, lay = wrap(P)
        h = h + (1 - s) * .0004 * vnoise(P, 260, 1) + w * (.0012 + .0010 * lay)
        return h + d_hand(ch, P) * (1 - w)

    def wrap(P):  # white athletic tape: wrists, and once round the left palm
        x = np.abs(P[:, 0])
        a = np.arctan2(P[:, 1] - .085, P[:, 2] - 1.046)
        e = .0009 * np.sin(a * 3 + 1)
        w = step(.0010, -.0010, np.abs(x - .583 - e) - .031)
        t = ((x + a * .0028 + .001 * np.sin(a * 5)) / .0175) % 1
        w2 = step(.0010, -.0010, np.abs(x - .668 - .25 * (P[:, 1] - .07)) - .0135) * (P[:, 0] > 0) * (P[:, 1] > .035)
        return np.maximum(w, w2), step(0, .85, t)

    def d_head(P):
        q = mx(P)
        h = .0003 * vnoise(P, 260, 1)
        h = h - .0011 * step(.6, .9, ridged(P, (300, 50, 50), 3)) * lipmask(P)
        x = np.array([.052, .066, .066, .050])
        d, _ = polyline(q[:, [0, 2]], [(.036, 1.414), (.060, 1.392), (.070, 1.372)])
        return h - .0014 * bell(d, 0, .0045) * (P[:, 1] < 0) + 0 * x[0]

    def lipmask(P):
        x, z = P[:, 0], P[:, 2]
        up = z - (MZ(x) + HH(x)) - .0165 * np.sqrt(np.clip(1 - (x / .058) ** 2, 0, 1)) + .0035 * bell(x, 0, .007)
        lo = (MZ(x) - HH(x)) - .0205 * np.sqrt(np.clip(1 - (x / .058) ** 2, 0, 1)) - z
        return step(.0012, -.0012, np.maximum(np.maximum(up, lo), np.abs(x) - .0565)) * (P[:, 1] < -.05)

    # ------------------------------------------------------------ paint
    def reflect(col, c, d, along):
        P = c.P
        on = step(.0010, -.0010, d)
        t = mix(TAPE, hexc("#F7FBF5"), step(.4, .7, fbm(P, 30, 2, 4)))
        hx = np.abs(np.sin((along + P[:, 2]) * 520)) * np.abs(np.sin((along - P[:, 2]) * 520))
        t = t * (.90 + .10 * hx)[:, None]
        t = mix(t, hexc("#8E948C"), step(.55, .75, fbm(P, 24, 3, 8)) * .45)
        t = mix(t, hexc("#E4C11E"), step(-.0062, -.0042, d))                                       # yellow borders
        col = mix(col, SUIT_DK, bell(d, .0015, .003) * .6)
        return mix(col, t, on), on

    def p_suit(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        col = cloth(c, SUIT, SUIT_LT, SUIT_DK, seed=4)
        for d, al in suit_seams(P):
            col = garment_seam(col, d, al, SUIT_DK, hexc("#FFD9A0"))
        d, al, v = thigh(P)
        col = mix(col, SUIT_DK, bell(d, .002, .003) * .8)
        col = mix(col, SUIT_DK, step(.0022, .0008, np.abs(v - .018)) * (d < 0) * .7)
        col = mix(col, hexc("#FFD9A0"), stitches(d + .006, al) * .85)
        d, al = chestp(P)
        col = mix(col, SUIT_DK, bell(d, .002, .003) * .8)
        col = mix(col, hexc("#FFD9A0"), stitches(d + .006, al) * .85)
        zp = np.where((P[:, 1] < .05) & (z > .79) & (z < .985), q[:, 0], 9)
        col = mix(col, hexc("#33241E"), step(.0095, .0080, zp))
        tz = step(.0062, .0050, zp) * (np.abs((z / .0072) % 1 - .5) < .27)
        col = mix(col, hexc("#C9C6BE"), tz)
        # a lightning bolt she painted on her back herself
        U = np.stack([P[:, 0] + .004, z - .985], 1)
        b = polygon(U, [(.018, .046), (-.026, -.006), (-.004, -.004), (-.018, -.050), (.028, .008), (.005, .006)])
        on = step(.0012, -.0012, b) * (P[:, 1] > .08) * step(.25, .45, fbm(P, 50, 3, 12))
        col = mix(col, hexc("#7A3410"), bell(b, .0025, .003) * (P[:, 1] > .08) * .5)
        col = mix(col, YEL_LT, on * .92)
        col, rf = reflect(col, c, tapes(P), np.arctan2(P[:, 0], P[:, 1]) * .15)
        g = step(.30, .18, z) * .55 + step(.66, .84, vnoise(P, 7, 31)) * .28 + .05
        g = g + .30 * bell(z, .66, .05) * (P[:, 1] > .10)
        return dict(col=grime(col, c, np.clip(g, 0, 1)), rough=mix(F(.80), F(.42), rf), metal=.6 * tz)

    def p_inner(c):
        P, z = c.P, c.P[:, 2]
        s = step(.001, -.001, z - TOPZ(P)) * step(.020, .012, torso(P))
        s = np.where(z > 1.12, 0, s)
        k = mix(BLACK, hexc("#4A4A54"), step(.45, .75, fbm(P, 12, 3, 6)) * .6 + c.edge * .3)
        k = mix(k, hexc("#6A6A74"), stitches(z - TOPZ(P) + .008, P[:, 0], .008, .0011) * .8)
        sk = skin(c, SKIN, 3, .1 * bell(z, 1.1, .03))
        # beaded cord round the neck
        b = z - 1.128 + .55 * (P[:, 1] - .10)
        bead = step(.0055, .0040, np.hypot(b, ((np.arctan2(P[:, 0], P[:, 1] - .09) * .062 / .0115) % 1 - .5) * .0115))
        i = np.floor(np.arctan2(P[:, 0], P[:, 1] - .09) * .062 / .0115)
        bc = np.array([hexc("#EDB51F"), hexc("#2F8F8A"), hexc("#EFE6D0"), hexc("#C6402B")], F)[(i % 4).astype(int)]
        sk = mix(sk, SKIN * .5, bell(b, 0, .006) * .5)
        sk = mix(sk, bc, bead)
        return dict(col=mix(sk, k, s), rough=mix(F(.50), F(.86), s))

    def p_belt(c):
        P = c.P
        b = BZ(P)
        k = front_hit(suit0, 0, .768)
        w = .85 + .15 * np.sin(b * 2600)
        col = mix(hexc("#4A5234"), hexc("#7D8656"), step(.4, .8, fbm(P, 14, 3, 3)) * .6 + c.edge * .4) * w[:, None]
        col = mix(col, hexc("#C9C08A"), stitches(np.abs(b) - .0155, np.arctan2(P[:, 0], P[:, 1]) * .15) * .8)
        m = metal_paint(c, **STEEL_KW)
        on = (np.abs(P[:, 0]) < .034) & (P[:, 1] < k[1] - .0100)
        on = on.astype(F)
        return dict(col=mix(col, m["col"], on), rough=mix(F(.82), m["rough"], on), metal=.85 * on)

    def p_pouch(c):
        P = c.P
        q = pouch_q(P)
        lft = P[:, 0] > 0
        col = leather_paint(c, hexc("#6A4426"), hexc("#B58A56"), 5)
        col = mix(col, hexc("#E2C48C"), stitches(np.abs(np.abs(q[:, 0]) - .040), q[:, 2]) * .9)
        col = mix(col, hexc("#E2C48C"), stitches(q[:, 2] + .012, q[:, 0]) * .9)
        st = step(.010, .008, norm((q - A(0, .058, -.010)) * A(1, 1, 1)))
        m = metal_paint(c)
        col = mix(col, m["col"], st)
        r = (P - PO["roll"][0]) @ PO["roll"][1]
        a = np.hypot(r[:, 0], r[:, 2] + .040)
        tp = mix(hexc("#C9CCC6"), hexc("#8E9490"), step(.3, .7, np.abs(np.sin(a * 2400))) * step(.012, .013, np.abs(r[:, 1] - .032)))
        tp = mix(tp, hexc("#B08A5A"), step(.0255, .0235, a))
        hk = step(-.006, .002, r[:, 2]) * (a > .035)
        tp = mix(tp, metal_paint(c, **STEEL_KW)["col"], hk)
        col = np.where(lft[:, None], tp, col)
        return dict(col=col, rough=np.where(lft, .45, .62), metal=np.where(lft, .7 * hk, .8 * st))

    def p_pads(c):
        P = c.P
        q = mx(P)
        U = np.stack([(q[:, 0] - .153) / .82, q[:, 2] - .395], 1)
        r = norm(U)
        on = step(.0635, .0615, r) * (P[:, 1] < .05)
        col = mix(hexc("#2B2C31"), hexc("#5E6066"), np.clip(c.edge * .9 + step(.55, .8, fbm(P, 30, 3, 2)) * .4, 0, 1))
        st = mix(hexc("#1F1F23"), hexc("#45454C"), .5 + .5 * np.sin(q[:, 2] * 2400))
        col = mix(st, col, on)
        sc = step(.72, .86, vnoise(P @ rotm(20, 35, 15), (260, 26, 40), 5)) * step(.05, .02, r)
        col = mix(col, hexc("#A8A294"), sc * on * .7)
        return dict(col=grime(col, c, .25 * on + .1, hexc("#7A5C3E"), 26), rough=.70)

    def p_arm(c):
        P, x = c.P, np.abs(c.P[:, 0])
        s = step(CUFF1 + .0012, CUFF1 - .0012, x)
        sl = cloth(c, SUIT, SUIT_LT, SUIT_DK, seed=4)
        a = np.arctan2(P[:, 1] - .1, P[:, 2] - 1.06) * .065
        sl = mix(sl, hexc("#F9B36A"), step(CUFF0, CUFF0 + .004, x) * .40)
        for e in (CUFF0 + .012, CUFF1 - .012):
            sl = mix(sl, hexc("#FFE0B0"), stitches(x - e, a) * .85)
        sl = mix(sl, SUIT_DK, bell(x, CUFF0 - .002, .0035) * .7)
        sl, rf = reflect(sl, c, np.where(x < CUFF0 - .004, tapes(P), 9), a)
        sl = grime(sl, c, .06 + .20 * step(.6, .8, vnoise(P, 9, 8)))
        col = skin(c, SKIN, 5, bell(x, .40, .03) * .2)
        # paler palms
        col = mix(col, hexc("#C98E6C"), step(.68, .72, x) * step(.012, -.012, P[:, 2] - 1.038 - .02 * (x - .7)) * .55)
        # small star tattoo inside the right forearm
        U = np.stack([P[:, 0] + .528, P[:, 1] - .075], 1)
        an, r = np.arctan2(U[:, 1], U[:, 0]), norm(U)
        star = r - .0125 * (1 + .42 * np.cos(an * 5 + .4))
        col = mix(col, hexc("#2A1A1C"), step(.0010, -.0008, np.abs(star) - .0012) * (P[:, 2] > 1.05) * .8)
        col = hand_paint(ch, TIPS, P, col, hexc("#7A3626"), YEL, hexc("#4A261A"))                          # yellow nail polish
        w, lay = wrap(P)
        t = mix(hexc("#B9B09C"), hexc("#F3EEE0"), step(0, .35, lay))
        t = grime(t, c, .18, hexc("#7A5C3E"), 40)
        col = mix(col, SKIN * .55, (1 - w) * bell(np.abs(x - .583) - .031, .002, .003) * .6)
        col = mix(col, t, w)
        col = mix(col, hexc("#3E2015"), step(CUFF1 + .016, CUFF1, x) * .45)
        return dict(col=mix(col, sl, s), rough=mix(mix(F(.48), F(.86), w), mix(F(.80), F(.42), rf), s))

    def p_head(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        ck = bell(np.hypot(q[:, 0] - .084, z - 1.412), 0, .030) * fr
        nose = step(.040, .014, norm(P - A(0, -.176, 1.415)))
        col = skin(c, SKIN, 7, ck * .55 + nose * .35 + step(.140, .165, q[:, 0]) * .3, RED)
        col = mix(col, hexc("#B9764E"), step(.45, .95, c.up) * fr * .18 + bell(q[:, 0], 0, .012) * bell(z, 1.45, .035) * fr * .35)       # light on nose bridge
        # freckles over nose and cheeks: one dot per cell
        for sd, cs in ((0, .0125), (3, .0165)):
            g = np.stack([P[:, 0], z], 1) / cs + sd * .37
            i = np.floor(g)
            rn = lambda k: ((np.sin(i[:, 0] * 127.1 + i[:, 1] * 311.7 + k * 74.7 + sd) * 43758.5453) % 1).astype(F)
            dd = np.hypot(g[:, 0] - i[:, 0] - .3 - .4 * rn(1), g[:, 1] - i[:, 1] - .3 - .4 * rn(2)) * cs
            sz = .0010 + .0016 * rn(3)
            zone = np.clip(bell(z, 1.420 + .10 * q[:, 0], .024) * step(.108, .080, q[:, 0]) * 1.4, 0, 1) * fr
            col = mix(col, hexc("#4E2716"), step(sz + .0006, sz - .0004, dd) * (rn(4) < .72) * zone * .85)
        sh = step(ER + .013, ER + .005, norm(q - A(*E))) * step(1.480, 1.490, z)
        col = mix(col, hexc("#5E2F26"), sh * fr * .55)
        d, _ = polyline(q[:, [0, 2]], [(.036, 1.414), (.060, 1.392), (.070, 1.372)])
        col = mix(col, hexc("#5E2E1E"), bell(d, 0, .0045) * fr * .35)
        lm = lipmask(P)
        lp = mix(hexc("#8E3B38"), hexc("#C46A5E"), step(1.352, 1.338, z) * .7 + .3 * step(.4, .7, vnoise(P, (160, 60, 60), 3)))
        col = mix(col, lp, lm * .92)
        col = mix(col, hexc("#2A0E0E"), step(.002, -.0015, mouth_hole(P)))
        col = mix(col, hexc("#4A2015"), step(.0015, -.0015, ell(q, (.0110, -.157, 1.3930), (.0062, .0095, .0062))) * .9)
        col = mix(col, hexc("#5E2A1E"), step(.004, -.003, ear_bowl(q, EARC, .92, 20, 8)) * .65)
        col = mix(col, HAIR, step(.012, -.004, HL(P[:, 1]) - z) * step(.10, .60, fbm(P, 160, 2, 3)) * step(-.02, -.04, P[:, 1]) * .8)                       # soft hairline
        return dict(col=col, rough=np.clip(.48 - .10 * nose - .16 * lm, .2, 1))

    def p_teeth(c):
        x, z = c.P[:, 0], c.P[:, 2]
        k = np.floor(x / .0112)
        e = np.abs((x / .0112) % 1 - .5) * .0112
        col = mix(hexc("#FBF6E8"), hexc("#E6DAB8"), step(MZ(x) + .004, MZ(x) + .014, z) * .8) * (1 - .04 * (k % 2))[:, None]
        return dict(col=mix(col, hexc("#A08A68"), step(.0046, .0054, e) * .65), rough=.22)

    def p_hair(c):
        s = np.clip(c.h / .0020, 0, 1)
        col = mix(HAIR * .55, HAIR * 1.25, s)
        return dict(col=mix(col, HAIR_LT, step(.6, 1, s) * step(.40, .75, fbm(c.P, (18, 18, 9), 2, 3)) * .55 + c.edge * .25), rough=.52)

    def p_puff(c):
        s = curl_rel(c.P)
        n = (c.P - PUFF) / norm(c.P - PUFF)[:, None]
        col = mix(HAIR * .45, HAIR * 1.35, s)
        t = step(.55, .98, s) * (.35 + .45 * step(-.2, .9, n[:, 2])) + c.edge * .35
        return dict(col=mix(col, HAIR_LT, np.clip(t, 0, 1) * .75), rough=.60)

    def p_ban(c):
        P = c.P
        q = ban_q(P)
        a = np.arctan2(q[:, 0], q[:, 1])
        col = cloth(c, YEL, YEL_LT, YEL_DK, seed=6)
        U = np.stack([a * .165 / .036, q[:, 2] / .036 + .5 * np.floor(a * .165 / .036)], 1)
        f = (U % 1 - .5) * .036
        r = norm(f)
        an = np.arctan2(f[:, 1], f[:, 0])
        m = np.maximum(step(.0036, .0028, r), step(.0016, .0008, np.abs(r - .0080 - .0014 * np.cos(an * 6))))
        dt = norm(((U * 3) % 1 - .5) * .012)
        col = mix(col, hexc("#FFF8E2"), np.maximum(m, step(.0018, .0010, dt) * (r > .0120)) * .9)
        col = mix(col, YEL_DK * .7, step(.0060, .0045, np.abs(np.abs(q[:, 2]) - .026)) * .35 * (norm(P - A(.118, .128, 1.528)) > .05))
        return dict(col=grime(col, c, .08), rough=.82)

    HEAD_OFF = (0, -.006, -.040)
    HB = ((-.22, -.24, 1.27), (.22, .21, 1.68))
    ch.add(Part("head", head, HB, p_head, 4700, d_head, "Head", .0032, uv=1.40, shade=.90))
    ch.add(Part("cap", cap, ((-.19, -.18, 1.36), (.19, .22, 1.82)), p_hair, 1300, lambda P: .0020 * strands(*cap_uv(P), 3, 170, .12), "Head", .0040, uv=.85, shade=.8))
    ch.add(Part("puff", puff, ((-.19, -.08, 1.58), (.19, .26, 1.89)), p_puff, 3300, lambda P: .0022 * curl_rel(P), "Head", .0046, uv=.85, shade=.8))
    ch.add(Part("bandana", bandana, ((-.20, -.20, 1.38), (.26, .26, 1.68)), p_ban, 1400, lambda P: .0003 * cloth_weave(P, 1500) + .0008 * fbm(P, 40, 2, 4), "Head", .0034, uv=1.0, shade=.8))
    ch.add(Part("brows", brows, ((-.14, -.17, 1.49), (.14, -.05, 1.58)), hair_paint(HAIR, HAIR_LT, 3, .0012), 420,
                lambda P: .0012 * strands(P[:, 2] - .3 * np.abs(P[:, 0]), P[:, 0], 6, 200, .12), "Head", .0024, uv=1.1, shade=.5, cast=False))
    ch.add(Part("eyes", lambda P: sphere(mx(P), E, ER), ((-.12, -.17, 1.40), (.12, -.06, 1.52)), paint_eye(hexc("#8A5A22"), E, ER, (.10, -1, .02)), 600, None, "Head", .004, uv=1.8, shade=.35, brush=.2, cast=False))
    ch.add(Part("lash", lash, ((-.13, -.18, 1.44), (.13, -.08, 1.52)), lambda c: dict(col=np.tile(hexc("#17100E"), (len(c.P), 1)), rough=.5), 300, None, "Head", .0018, uv=.5, shade=.2, brush=.1, smooth=1, cast=False, hide=False))
    ch.add(Part("teeth", teeth, ((-.06, -.18, 1.32), (.06, -.07, 1.41)), p_teeth, 260, None, "Head", .0022, uv=1.6, shade=.35, brush=.3, cast=False))
    ch.add(Part("hoops", hoops, ((-.20, -.05, 1.34), (.20, .04, 1.40)), lambda c: metal_paint(c, GOLD, hexc("#8A5A14"), hexc("#FFE9A0"), 4, .24), 210, None, "Head", .0020, uv=.8, shade=.3, brush=.2, cast=False, hide=False))
    for p in ch.parts:
        moved(p, (0, .02, 1.30), 1.07, HEAD_OFF)
    solid = lambda P: smin(smin(torso(P), neck(P), .04), legs(P), .05)

    def mixw(V, W, ix):
        c = step(.11, .045, norm(V - CARD.C))
        C = np.zeros_like(W)
        C[:, ix[CARD_BONE]] = 1
        return W + (C - W) * c[:, None]
    CARD = Card(ch, lambda P: torso(P) - .012, .088, .958, .006)
    ch.carrier(solid, ((-.32, -.12, .08), (.32, .30, 1.34)), 8, bone_mix=mixw)
    ch.add(Part("inner", inner, ((-.16, -.12, .95), (.16, .22, 1.34)), p_inner, 1300, lambda P: .0003 * vnoise(P, 200, 2), None, .0044))
    ch.add(Part("suit", suit, ((-.30, -.14, .16), (.30, .30, 1.20)), p_suit, 5700, d_suit, None, .0048))
    ch.add(Part("collar", collar, ((-.20, -.14, 1.00), (.20, .26, 1.24)), p_suit, 800, d_suit, None, .0040))
    ch.add(Part("belt", belt, ((-.24, -.14, .72), (.24, .28, .82)), p_belt, 800, None, None, .0038, shade=.8))
    ch.add(Part("pouch", pouch, ((-.32, -.08, .62), (.32, .18, .82)), p_pouch, 760, lambda P: .0006 * fbm(P, 70, 3, 1), "rigid", .0036, uv=.95, shade=.8))
    ch.add(Part("pads", pads, ((-.27, -.09, .30), (.27, .20, .49)), p_pads, 1100, lambda P: .0004 * fbm(P, 90, 2, 1), None, .0036, uv=.85))
    ch.add(Part("boots", boots, ((-.27, -.20, -.01), (.27, .23, .24)),
                lambda c: boots_paint(c, FOOT, .168, hexc("#4A3020"), hexc("#26262B"), hexc("#94673F"), hexc("#77777E"), YEL, stitch=hexc("#EDC45A"), mud=.8), 2100,
                lambda P: .0007 * fbm(P, 70, 3, 1), None, .0042, smooth=2, carry=False))
    ch.add_v3_arms(p_arm, arms, d_arm, wrist=(.575, .650), puff=-.0030, tris=5000)
    LAMP = (0, .012, 1.606)
    return ch, dict(row="Prisoner_4", **ch.look(card=CARD.face, lamp=LAMP, name="Cita")), LAMP


# <<< cita
# >>> cavus
# ================================================================================================ GUARD 2 CAVUS
def cavus():
    ch = Character("Guard_G50_1", rig="guard")
    J, TIPS = ch.J, finger_tips(ch)
    SKIN, RED = hexc("#CB8A63"), hexc("#B5492F")
    KHAKI, KHAKI_LT, KHAKI_DK = hexc("#B49A62"), hexc("#DAC68E"), hexc("#6B5630")
    OLIVE, OLIVE_LT, OLIVE_DK = hexc("#565A32"), hexc("#83875A"), hexc("#2E301A")
    HATC, HATC_LT, HATC_DK = hexc("#8E7846"), hexc("#BBA56C"), hexc("#4E3F20")
    THREAD, BLACK = hexc("#E6D7A6"), hexc("#211E1D")

    # ------------------------------------------------------------ body: a wedge on thin legs
    Z_ = [.44, .54, .62, .72, .82, .92, 1.00, 1.07, 1.13]

    def torso(P):
        q = mx(P)
        d = loft(P, Z_, [.196, .192, .184, .208, .258, .300, .292, .215, .110], [.136, .134, .130, .146, .176, .194, .178, .135, .080], [-.012, -.014, -.014, -.014, -.012, .002, .018, .040, .055])
        d = smax(smax(d, P[:, 2] - 1.095, .06), .425 - P[:, 2], .06)
        d = smin(d, ell(q, (.118, -.112, .925), (.128, .085, .092)), .07)            # chest
        return smin(d, cone(q, (.08, .050, 1.030), (.385, .080, .985), .098, .104), .07)

    def neck(P):
        q = mx(P)
        d = chain(P, [(0, .050, 1.02), (0, .030, 1.14), (0, -.005, 1.28)], [.110, .100, .092])
        return smin(d, cone(q, (.050, .050, 1.22), (.200, .060, 1.06), .034, .050), .06)       # bull neck

    SL = {s: arm_curve(ch, s, [-.02, .30, .65, .95, 1.32], [.104, .101, .097, .097, .094]) for s in (1, -1)}

    def arm_u(q, s):
        """0 at the shoulder, 1 at the elbow, 2 at the wrist; and the angle round the arm."""
        k = "Left" if s > 0 else "Right"
        a, b, c = J[k + "Arm"], J[k + "ForeArm"], J[k + "Hand"]
        r = []
        for p0, p1 in ((a, b), (b, c)):
            v = p1 - p0
            t = (q - p0) @ v / F(v @ v)
            r.append((t, norm(q - p0 - np.clip(t, 0, 1)[:, None] * v)))
        return np.where(r[0][1] <= r[1][1], r[0][0], 1 + np.maximum(r[1][0], 0)).astype(F)

    CU0, CU1 = .95, 1.27   # rolled cuff over the elbow

    def sleeve(P, fold=1.0):
        def f(q, s, k):
            u = arm_u(q, s)
            d = chain(q, SL[s][:, :3], SL[s][:, 3])
            d = d - fold * ring_folds(q, u * .34, .010, .050, step(.30, .45, u) * step(.90, .84, u), 41 + s, .4 * vnoise(q, 8, 2))
            cf = smax(chain(q, SL[s][:, :3], SL[s][:, 3] + .017) - .003 * vnoise(q, 22, 5), np.abs(u - (CU0 + CU1) / 2) * .30 - (CU1 - CU0) * .15, .014)
            return smin(smax(d, (u - CU1 + .04) * .30, .006), cf, .006)
        return both_arms(P, f)

    def shirt0(P):
        return smin(torso(P), sleeve(P, 0), .05)

    WAIST = .590

    def shirt(P):
        q = mx(P)
        z = P[:, 2]
        a = np.arctan2(P[:, 0], -(P[:, 1] + .01))
        f = ring_folds(P, z, .012, .050, bell(z, .655, .045), 51, .3 * np.sin(a * 2))                        # bloused over the belt
        f = f + .008 * (.5 + .5 * np.sin(a * 9 + 5 * vnoise(P, (4, 4, 2), 7))) ** 2 * bell(z, .73, .07)
        f = f + ring_folds(q, q[:, 0] - .5 * z, .009, .046, step(.24, .28, q[:, 0]) * step(.38, .33, q[:, 0]) * step(.98, .92, z), 59, .4 * vnoise(P, 7, 2))
        d = smin(torso(P) - F(.004) - f, sleeve(P), .045)
        d = smax(d, WAIST - z, .01)
        d = smin(d, ep(P), .004)
        return smax(d, -cone(P, (0, .046, 1.10), (0, .00, 1.36), .112, .15), .008)

    def ep_u(P):  # epaulettes: (along from the neck, across)
        q = mx(P)
        a, b = A(.135, .050, 1.115), A(.395, .078, 1.075)
        v = (b - a) / np.sqrt(((b - a) ** 2).sum())
        return (q - a) @ v, q[:, 1] - .050 - .11 * (q[:, 0] - .135)

    EPL = .222

    def ep(P):
        u, w = ep_u(P)
        reg = np.maximum(np.maximum(-u, u - EPL), np.abs(w) - .030 + .008 * step(.05, 0, u))
        return smax(smax(smin(torso(P), sleeve(P, 0), .045) - .013, reg, .006), 1.00 - P[:, 2], .01)

    def legs(P):
        q = mx(P)
        C = curve([(.112, -.012, .485, .096), (.172, -.012, .385, .080), (.198, -.002, .260, .064), (.203, .034, .180, .070)], 4)
        d = chain(q, C[:, :3], C[:, 3])
        d = smin(d, loft(P, [.40, .50, .62], [.170, .184, .180], [.112, .128, .128], [-.010, -.012, -.014]), .05)
        d = smax(smax(d, P[:, 2] - .61, .02), 0 * d - 9, .01)
        return smin(d, ell(q, (.085, .070, .480), (.100, .078, .080)), .05)

    def legs_cut(P):
        q = mx(P)
        return smax(legs(P), -np.maximum(np.maximum(P[:, 2] - .372, q[:, 0] - .055), -9), .05)            # daylight between the legs

    def pants(P):
        q = mx(P)
        z = P[:, 2]
        al = np.arctan2(q[:, 0] - .195, -(q[:, 1] + .005))
        f = ring_folds(q, z, .012, .036, bell(z, .262, .026), 52, .2 * np.sin(al))                           # bloused over the boots
        f = f + ring_folds(q, z, .009, .040, bell(z, .315, .030) * (q[:, 1] > -.02), 53, .2 * np.sin(al))
        f = f + ring_folds(q, z, .010, .044, bell(z, .400, .035), 54, .3 * np.sin(al + 1))
        return smax(smax(legs_cut(P) - .006 - f - .010 * bell(z, .252, .022), .200 - z, .012), z - .60, .008)

    BZ = lambda P: P[:, 2] - WAIST

    def waist(P):
        return smin(torso(P), legs(P), .03)

    def belt(P):
        s = waist(P)
        d = smax(s - .0200, np.abs(BZ(P)) - .0265, .005)
        d = np.maximum(d, -(s + .004))
        k = front_hit(waist, 0, WAIST) + A(0, -.022, 0)
        d = np.minimum(d, np.maximum(box(P, k, (.042, .0075, .034), .006), -box(P, k + A(0, -.007, 0), (.028, .006, .020), .003)))
        d = np.minimum(d, box(P, k + A(.004, -.005, 0), (.004, .0055, .026), .002))
        for x in (-.105, .105):                                                                             # keepers
            d = np.minimum(d, smax(s - .0245, np.maximum(np.maximum(np.abs(P[:, 0] - x) - .0075, np.abs(BZ(P)) - .030), P[:, 1]), .003))
        return d

    HIP = {}
    for nm, x, y in (("radio", .185, .015), ("keys", -.160, -.075), ("clip", -.150, .085)):
        p0 = A(x, y, WAIST)
        g = grad(waist, p0[None], .02)[0]
        g[2] = 0
        g = g / np.sqrt((g ** 2).sum())
        HIP[nm] = (p0 - g * (waist(p0[None])[0] - .020), np.stack([np.cross(g, A(0, 0, 1)), g, A(0, 0, 1)], 1).astype(F))

    def hip(P, n):
        return (P - HIP[n][0]) @ HIP[n][1]

    def radio(P):
        q = hip(P, "radio")
        d = box(q, (0, .026, -.030), (.032, .021, .062), .009)
        d = np.minimum(d, box(q, (0, .044, -.010), (.024, .006, .026), .004))
        d = np.minimum(d, cone(q, (.018, .024, .028), (.018, .024, .140), .0085, .0055))
        d = np.minimum(d, cone(q, (-.012, .024, .028), (-.012, .024, .046), .0090, .0090))
        d = np.minimum(d, box(q, (0, .012, -.052), (.036, .034, .034), .010))                                 # leather holster
        return d

    def keys(P):
        q = hip(P, "keys")
        d = torus(q, (0, .014, -.040), .023, .0034, rotm(90, 0, 0))
        d = np.minimum(d, box(q, (0, .010, -.006), (.009, .006, .022), .004))
        for a, l in ((-22, .062), (4, .074), (26, .058)):
            R = rotm(0, a, 0)
            r = (q - A(0, .016 + .004 * (a > 0) - .003 * (a < 0), -.062)) @ R
            k = np.maximum(np.maximum(np.hypot(r[:, 0], r[:, 2] + .012) - .0165, .006 - np.hypot(r[:, 0], r[:, 2] + .008)), np.abs(r[:, 1]) - .0024)
            k = np.minimum(k, box(r, (0, 0, -.012 - l / 2), (.0052, .0024, l / 2), .001))
            k = np.minimum(k, box(r, (.008, 0, -.010 - l), (.0080, .0024, .0042), .001))
            k = np.minimum(k, box(r, (.007, 0, -.022 - l + .024), (.0065, .0024, .0034), .001))
            d = np.minimum(d, k)
        return d

    CLR = rotm(0, 0, 0)

    def clip(P):  # clipboard hanging from the belt by its clamp
        q = hip(P, "clip") - A(0, .016, 0)
        d = box(q, (0, .018, -.090), (.066, .0050, .092), .004)
        d = np.minimum(d, box(q, (.003, .0245, -.096), (.057, .0030, .080), .001))
        d = np.minimum(d, box(q, (0, .026, -.008), (.030, .0085, .0130), .004))
        d = np.minimum(d, box(q, (0, .004, .012), (.012, .0170, .0220), .004))
        return np.minimum(d, cone(q, (.074, .020, -.130), (.074, .020, -.035), .0050, .0050))                  # pencil

    # collar, tie, whistle
    def collar(P):
        q = mx(P)
        s = smin(torso(P) - .006, cone(P, (0, .048, 1.07), (0, .022, 1.24), .118, .112), .03)
        t = np.abs(s - .0085) - .0065
        U = q[:, [0, 2]]
        fl = np.maximum(polygon(U, [(.010, 1.128), (.080, 1.180), (.150, 1.120), (.118, 1.020), (.046, 1.050)]), P[:, 1] - .03)
        bk = np.maximum(np.abs(P[:, 2] - 1.140) - .034, .00 - P[:, 1])
        return smax(t, np.minimum(fl, bk), .006)

    TW = lambda z: np.interp(z, [.700, .735, .90, 1.075, 1.12], [.004, .042, .034, .020, .026]).astype(F)

    def tie(P):
        s = torso(P)
        d = smax(s - .0190 - .004 * bell(P[:, 0], 0, .015), np.maximum(np.maximum(np.abs(P[:, 0]) - TW(P[:, 2]), np.maximum(P[:, 2] - 1.085, .700 - P[:, 2])), P[:, 1]), .006)
        k = front_hit(torso, 0, 1.090)
        d = np.minimum(d, ell(P, k + A(0, -.012, .010), (.028, .022, .027)))
        c = front_hit(torso, 0, .880)
        return np.minimum(d, box(P, c + A(0, -.022, 0), (.044, .0045, .0062), .002))                           # tie clip

    CPT = []
    for x, z in ((.112, 1.105), (.108, 1.040), (.088, .970), (.062, .905), (.034, .850)):
        CPT.append(front_hit(shirt0, x, z) + A(0, -.010 - .012 * (x < .05), 0))
    WH = front_hit(torso, -.004, .822) + A(0, -.034, 0)

    def cord(P):
        q = mx(P)
        C = curve([*CPT, tuple(WH + A(.004, .004, .022))], 4)
        d = chain(q, C, [.0046] * len(C))
        w = (P - WH) @ rotm(0, 24, 0)
        d = np.minimum(d, torus(w, (0, 0, .026), .0075, .0022, rotm(90, 0, 0)))
        b = np.maximum(np.hypot(w[:, 0], w[:, 2]) - .0175, np.abs(w[:, 1]) - .0110)                            # whistle
        b = smin(b, box(w, (.022, 0, .010), (.022, .0095, .0072), .002), .003)
        b = np.maximum(b, -box(w, (.012, 0, .020), (.0060, .0075, .0070), .001))
        return np.minimum(d, b)

    BAD = None

    def badge_q(P):
        return (P - BADGE[0]) @ BADGE[1]
    bc = front_hit(torso, .148, .985)
    bn = grad(torso, bc[None], .03)[0]
    bu = A(0, 0, 1) - bn * bn[2]
    bu = bu / np.sqrt((bu ** 2).sum())
    BADGE = (bc + bn * .008, np.stack([np.cross(bu, bn), bn, bu], 1).astype(F))

    def badge(P):  # six pointed star on a shield
        q = badge_q(P)
        r, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
        star = (r - .0335 * (1 + .20 * np.cos(a * 6))) * .8
        d = smax(star, np.abs(q[:, 1]) - .0060 + .06 * r, .002)
        return np.minimum(d, ell(q, (0, .004, 0), (.0150, .0062, .0150)))

    FOOT = (.203, -.058)

    def boots(P):
        return boot(mx(P), 1, c=FOOT, w=.068, l=.164, shaft=.076, top=.216, toe=1.05)[0]

    # ------------------------------------------------------------ head (modelled in the prisoners' frame, then moved)
    GLZ = 1.4870
    EARC = (.148, .022, 1.455)

    def head0(P):
        q = mx(P)
        d = ell(q, (0, .022, 1.520), (.142, .160, .142))
        d = smin(d, box(q, (0, -.018, 1.392), (.124, .112, .078), .060), .05)                                 # square jaw
        d = smin(d, box(q, (0, -.112, 1.342), (.056, .040, .038), .028), .035)
        return smin(d, cone(q, (0, -.134, 1.530), (.090, -.106, 1.528), .026, .022), .03)                     # brow ridge

    MZ = lambda x: 1.3860 - 3.2 * x * x + .03 * x

    def head(P):
        q = mx(P)
        d = head0(P)
        d = smax(d, -ell(q, (.060, -.165, 1.482), (.044, .034, .030)), .022)
        d = smin(d, ell(q, (.086, -.092, 1.438), (.034, .036, .022)), .03)                                    # cheek bones
        d = smax(d, -ell(q, (.120, -.095, 1.385), (.022, .046, .034)), .04)
        C = curve([(0, -.134, 1.512, .015), (.005, -.158, 1.480, .019), (.002, -.176, 1.446, .023), (0, -.184, 1.428, .027)], 4)
        n = chain(P, C[:, :3], C[:, 3])
        n = smin(n, ell(q, (.027, -.160, 1.424), (.018, .026, .018)), .012)
        n = smax(n, -ell(q, (.0145, -.174, 1.402), (.0090, .013, .009)), .006)
        d = smin(d, n, .020)
        d = smin(d, ell(P, (0, -.128, 1.392), (.052, .034, .034)), .03)
        x = np.linspace(-.048, .048, 9)
        y = np.interp(np.abs(x), [0, .02, .048], [-.1575, -.1560, -.1430])
        d = smin(d, chain(P, np.stack([x, y, MZ(x) + .0060], 1), [.002, .004, .005, .006, .0062, .006, .005, .004, .002]), .008)
        d = smin(d, chain(P, np.stack([x * .9, y - .002, MZ(x) - .0095], 1), [.003, .006, .008, .0095, .0100, .0095, .008, .006, .003]), .008)
        d = d + .0075 * bell(P[:, 2] - MZ(P[:, 0]), 0, .0030) * step(.054, .044, q[:, 0]) * step(-.08, -.11, P[:, 1])     # hard mouth line
        d = d + .0050 * bell(P[:, 0], .0, .0045) * bell(P[:, 2], 1.332, .020) * step(-.08, -.12, P[:, 1])                  # chin cleft
        for zc, w in ((1.5560, .060),):
            d = d + .0022 * bell(P[:, 2], zc, .0036) * step(w + .02, w - .01, q[:, 0]) * step(0, -.05, P[:, 1])
        d = d + .0030 * bell(np.abs(P[:, 0] - .003) - .011 - .25 * np.maximum(P[:, 2] - 1.525, 0), 0, .0030) * bell(P[:, 2], 1.530, .014) * step(-.08, -.12, P[:, 1])
        return smin(d, ear(q, EARC, .98, 24, 6, 1.0), .012)

    def brows(P):
        q = mx(P)
        reg = flat_curve(q[:, [0, 2]], [(.020, 1.5230, .0100), (.056, 1.5370, .0130), (.088, 1.5390, .0105), (.110, 1.5260, .0030)])
        lk = locks(q[:, 2] - .35 * q[:, 0], q[:, 0], .0080, 3)
        return smax(np.maximum(patch(head0, P, reg - .003 * lk, .012 + .004 * lk, .010), P[:, 1] + .03), -.02 - head0(P), .002)

    # mirrored aviators
    def lens_s(P):  # the glasses' face: a wide curved shield
        return ell(P, (0, -.020, 1.480), (.170, .1600, .30))

    def lens_reg(P):
        q = mx(P)
        x, z = q[:, 0] - .0620, P[:, 2] - GLZ
        w = np.where(x > 0, .0500, .0430) * (1 + .12 * np.clip(z / .03, -1, 1) * np.where(x > 0, 0, 1) + .16 * np.clip(-z / .04, 0, 1) * np.where(x > 0, -1, 0))
        h = np.where(z > 0, .0270, .0420)
        r = (np.abs(x / w) ** 2.5 + np.abs((z + .10 * np.abs(x)) / h) ** 2.5) ** (1 / 2.5)
        return (r - 1) * .036

    def shades(P):
        q = mx(P)
        s, reg = lens_s(P), lens_reg(P)
        front = P[:, 1] + .06
        lens = np.maximum(np.maximum(np.abs(s) - .0034, reg), front)
        rim = np.maximum(smax(np.abs(s) - .0062, np.abs(reg) - .0042, .003), front)
        d = np.minimum(lens, rim)
        for z, r in ((1.5110, .0036), (1.4960, .0034)):
            yb = float(front_hit(lens_s, 0, z)[1])
            d = np.minimum(d, chain(q, [(0, yb - .004, z + .001), (.024, yb, z)], [r, r]))
        yh = float(front_hit(lens_s, .112, 1.500)[1])
        return np.minimum(d, chain(q, [(.110, yh, 1.500), (.150, -.080, 1.502), (.166, .020, 1.500), (.158, .055, 1.478)], [.0044, .0040, .0036, .0032]))

    # campaign hat
    HR = rotm(5, 0, 0)
    HZ = 1.5720

    def hat_q(P):
        return (P - A(0, .010, HZ)) @ HR

    def crown(q):
        z = q[:, 2]
        d = loft(q, [-.02, .03, .10, .165, .21], [.1600, .1575, .1440, .1160, .0780], [.1780, .1745, .1580, .1230, .0800], [.004] * 5)
        d = smax(smax(d, z - .206, .045), -.010 - z, .004)
        for sx in (1, -1):
            for sy in (1, -1):
                d = smax(d, -ell(q, (sx * .112, .004 + sy * .118, .182), (.066, .070, .092)), .022)          # four dents
        return d

    def brim_z(q):
        return .030 * (np.abs(q[:, 0]) / .27) ** 2.2 - .010 * step(0, -.27, q[:, 1])

    def hat(P):
        q = hat_q(P)
        r = np.sqrt((q[:, 0] / 1.00) ** 2 + ((q[:, 1] - .002) / 1.02) ** 2)
        b = smax(np.abs(q[:, 2] - brim_z(q)) - .0055, r - .272, .006)
        b = np.minimum(b, np.hypot(q[:, 2] - brim_z(q), r - .270) - .0085)                                    # stitched edge
        d = smin(b, crown(q), .016)
        bd = smax(crown(q) - .0060, np.abs(q[:, 2] - .026) - .0170, .003)
        d = np.minimum(d, bd)
        return np.maximum(d, -np.maximum(ell(q, (0, .004, -.02), (.146, .164, .100)), q[:, 2] - .06))

    def hatpin(P):
        q = hat_q(P) - A(0, -.178, .040)
        r, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
        sh = np.maximum(np.abs(q[:, 0]) - .021 * np.sqrt(np.clip(1 - np.clip((-q[:, 2] + .002) / .034, 0, 1) ** 2, 0, 1)), np.abs(q[:, 2] + .004) - .028)
        d = smax(sh, np.abs(q[:, 1]) - .0070, .003)
        st = (r - .0115 * (1 + .30 * np.cos(a * 5))) * .7
        return np.minimum(d, smax(st, np.abs(q[:, 1] + .005) - .0050, .001))

    # ------------------------------------------------------------ relief
    def shirt_seams(P):
        q = mx(P)
        z = P[:, 2]
        yield np.where((z < .90) & (q[:, 0] > .15), P[:, 1] - .006, 9), z
        yield np.where((P[:, 1] < 0) & (q[:, 0] < .06), q[:, 0] - .024, 9), z                              # button strip
        yield np.where((P[:, 1] > .05) & (q[:, 0] < .33), z - 1.000 - .010 * np.cos(P[:, 0] * 12), 9), P[:, 0]
        yield np.where((P[:, 1] > .05) & (z < 1.0) & (q[:, 0] < .16), q[:, 0] - .085, 9), z                   # military creases
        yield np.where(z > .84, q[:, 0] - .328 + .10 * (z - .985), 9), P[:, 1] + P[:, 2]

    PK = [(-.052, .040), (.052, .040), (.050, -.050), (.034, -.062), (-.034, -.062), (-.050, -.050)]
    FLP = [(-.056, .046), (.056, .046), (.056, .016), (0, -.004), (-.056, .016)]

    def pocket(P):
        U = np.stack([np.abs(P[:, 0]) - .135, P[:, 2] - .888], 1)
        on = P[:, 1] < .02
        return np.where(on, polygon(U, PK), 9), np.where(on, polygon(U, FLP), 9), polyline(U, PK, True)[1], polyline(U, FLP, True)[1], U

    def chev(P):  # three chevrons on each upper arm: < 0 on the stripes
        o = np.full(len(P), 9, F)
        for s in (1, -1):
            m = P[:, 0] * s > .30
            q = P[m]
            u = arm_u(q, s)
            k = "Left" if s > 0 else "Right"
            a, b = J[k + "Arm"], J[k + "ForeArm"]
            v = (b - a) / np.sqrt(((b - a) ** 2).sum())
            fw = A(0, 1, 0) - v * v[1]
            fw = fw / np.sqrt((fw ** 2).sum())
            w = (q - a) @ fw
            out = (q - a - ((q - a) @ v)[:, None] * v) @ np.cross(v, fw) * s
            t = u * .345 - .150 - .55 * np.abs(w)
            st = np.maximum(np.maximum(np.abs((t / .0230) % 1 - .5) * .0230 - .0068, np.maximum(-t, t - .069)), np.abs(w) - .046)
            sgn = np.sign(np.cross(v, fw)[0] * s) or 1
            o[m] = np.where(out * sgn > .02, st, 9)
        return o

    def cuffmask(P):
        o = np.zeros(len(P), F)
        U = np.zeros(len(P), F)
        for s in (1, -1):
            m = P[:, 0] * s > .40
            u = arm_u(P[m], s)
            o[m], U[m] = step(CU0 - .008, CU0 + .008, u), u
        return o, U

    def d_shirt(P):
        h = .00035 * cloth_weave(P, 1500) + .0009 * (fbm(P, 26, 3, 5) - .5) * 2 + creases(P, 64, .0011)
        for d, al in shirt_seams(P):
            h = h - .0015 * step(.0045, .001, np.abs(d)) + .0008 * stitches(np.abs(d) - .006, al)
        p, f, a1, a2, U = pocket(P)
        h = h + .0024 * step(.0015, -.0015, p) + .0010 * stitches(p + .006, a1) * (f > .004) - .0008 * step(.012, .010, np.abs(U[:, 0])) * (p < -.004) * (f > 0)
        h = h + .0030 * step(.0015, -.0015, f) + .0010 * stitches(f + .006, a2) + .0024 * step(.0085, .0070, norm(U - A(0, .008)))
        for z in (.665, .720):
            h = h + .0022 * step(.0085, .0070, np.hypot(P[:, 0], P[:, 2] - z)) * (P[:, 1] < 0)
        u, w = ep_u(P)
        e = np.maximum(np.maximum(-u, u - EPL), np.abs(w) - .030) * 1.0
        e = np.where(P[:, 2] > 1.02, e, 9)
        h = h + .0009 * stitches(e + .006, u + w) + .0022 * step(.0090, .0075, np.hypot(u - .022, w)) * (P[:, 2] > 1.02)
        c, cu = cuffmask(P)
        h = h + .0008 * (stitches((cu - CU0 - .05) * .30, P[:, 1] + P[:, 2]) + stitches((cu - CU1 + .05) * .30, P[:, 1] + P[:, 2])) * c
        return h + .0018 * step(.0010, -.0010, chev(P))

    def pants_seams(P):
        q = mx(P)
        yield np.where((P[:, 2] < .56) & (q[:, 0] > .15), P[:, 1] + .004, 9), P[:, 2]
        yield np.where((P[:, 2] > .38) & (q[:, 0] < .06), P[:, 0], 9), P[:, 2]
        yield np.where((P[:, 1] < 0) & (q[:, 0] > .10), (P[:, 2] - .53) + 1.5 * (q[:, 0] - .155), 9), P[:, 2]

    def d_pants(P):
        h = .0004 * cloth_weave(P, 1300) + .0009 * (fbm(P, 26, 3, 5) - .5) * 2 + creases(P, 70, .0012)
        for d, al in pants_seams(P):
            h = h - .0016 * step(.0045, .001, np.abs(d)) + .0009 * stitches(np.abs(d) - .007, al)
        return h

    def d_arm(P):
        h = .0004 * vnoise(P, 260, 1)
        v = ridged(P + .02 * (vnoise(P, 18, 4)[:, None] - .5), (26, 26, 8), 9)
        h = h + .0014 * step(.90, .99, v) * step(.44, .52, P[:, 2])
        for s in ("Left", "Right"):
            for f in FINGERS[1:]:
                for i in (1, 2, 3):
                    j = J["%sHand%s%d" % (s, f, i)]
                    ax = J_dir(s, f, i)
                    r = np.abs((P - j) @ ax)
                    m = (norm(P - j) < .028) & ((P - j) @ BACK[s] > 0) & (r < .015)
                    h = h - m * .0007 * (.5 + .5 * np.cos(r / .0052 * 2 * math.pi)) * step(.015, .007, r)
        return h

    def J_dir(s, f, i):
        a, b = (i, i + 1) if i < 3 else (i - 1, i)
        d = J["%sHand%s%d" % (s, f, b)] - J["%sHand%s%d" % (s, f, a)]
        return d / np.sqrt((d ** 2).sum())
    BACK, SIDE = {}, {}
    for s, k in (("Left", 1), ("Right", -1)):
        d = J[s + "HandMiddle3"] - J[s + "HandMiddle1"]
        w = J[s + "HandIndex1"] - J[s + "HandPinky1"]
        n = np.cross(d, w)
        n = n / np.sqrt((n ** 2).sum())
        BACK[s] = (n if n[0] * k > 0 else -n).astype(F)
        SIDE[s] = (w / np.sqrt((w ** 2).sum())).astype(F)

    def nail_dir(s, f):
        v = BACK[s] if f != "Thumb" else BACK[s] * F(.6) + SIDE[s] * F(.8)
        return v / np.sqrt((v ** 2).sum())

    def buzz(P):  # 1 where the cropped hair is
        a = P[:, 1]
        return step(-.006, .010, a - .012 - .25 * np.maximum(1.47 - P[:, 2], 0)) * step(1.396, 1.416, P[:, 2] - 1.1 * np.maximum(.055 - a, 0)) + \
            step(-.020, -.012, a) * step(.030, .020, a) * step(1.462, 1.476, P[:, 2] + .25 * a) * (np.abs(P[:, 0]) > .1)

    def d_head(P):
        q = mx(P)
        h = .0004 * vnoise(P, 240, 1)
        b = np.clip(buzz(P), 0, 1)
        h = h + b * (.0010 + .0008 * vnoise(P, (330, 330, 120), 5))
        d, _ = polyline(q[:, [0, 2]], [(.034, 1.440), (.056, 1.412), (.066, 1.375), (.060, 1.350)])
        h = h - .0026 * bell(d, 0, .0042) * (P[:, 1] < 0)
        # pale old cut on the left cheek
        c, _ = polyline(P[:, [0, 2]], [(.082, 1.424), (.096, 1.396), (.094, 1.372)])
        return h + .0014 * bell(c, 0, .0022) * (P[:, 1] < 0)

    def d_hat(P):
        q = hat_q(P)
        r = np.hypot(q[:, 0], q[:, 1])
        a = np.arctan2(q[:, 0], q[:, 1])
        h = .0006 * fbm(P, 130, 2, 3) + .0008 * (fbm(P, 20, 3, 5) - .5)
        for e in (.246, .254):
            h = h + .0009 * stitches(r - e, a * r)
        return h - .0012 * bell(np.abs(q[:, 2] - .026), .0135, .0012) * (r < .20)

    # ------------------------------------------------------------ paint
    def p_shirt(c):
        P, z = c.P, c.P[:, 2]
        col = cloth(c, KHAKI, KHAKI_LT, KHAKI_DK, seed=3)
        for d, al in shirt_seams(P):
            col = garment_seam(col, d, al, KHAKI_DK, THREAD, .006)
        p, f, a1, a2, U = pocket(P)
        col = mix(col, KHAKI_DK, bell(p, .002, .003) * .75 * (f > 0))
        col = mix(col, THREAD, stitches(p + .006, a1) * (f > .004) * .8)
        col = mix(col, KHAKI_LT, step(.001, -.001, f) * .20)
        col = mix(col, KHAKI_DK * .8, bell(f, .0025, .003) * .85)
        col = mix(col, THREAD, stitches(f + .006, a2) * .85)
        r = norm(U - A(0, .008))
        r = np.where(P[:, 1] < .02, r, 9)
        for zb in (.665, .720):
            r = np.minimum(r, np.where(P[:, 1] < 0, np.hypot(P[:, 0], z - zb), 9))
        u, w = ep_u(P)
        top = z > 1.02
        e = np.where(top, np.maximum(np.maximum(-u, u - EPL), np.abs(w) - .030), 9)
        col = mix(col, KHAKI * .92, step(.001, -.001, e) * .5)
        col = mix(col, KHAKI_DK * .8, bell(e, .002, .003) * .7)
        col = mix(col, THREAD, stitches(e + .006, u + w) * .8)
        r = np.minimum(r, np.where(top, np.hypot(u - .022, w), 9))
        col = mix(col, KHAKI_DK * .7, bell(r, .0095, .0018) * .8)
        bt = step(.0085, .0072, r)
        m = metal_paint(c)
        col = mix(col, m["col"], bt)
        # name plate over the right pocket
        N = np.stack([-(P[:, 0] + .135), z - .958], 1)
        N[:, 0] = P[:, 0] + .135
        pl = np.where(P[:, 1] < .02, np.maximum(np.abs(N[:, 0]) - .052, np.abs(N[:, 1]) - .0140), 9)
        col = mix(col, KHAKI_DK * .7, bell(pl, .002, .003) * .8)
        col = mix(col, hexc("#1E1C1B"), step(.001, -.001, pl))
        col = mix(col, hexc("#D9B458"), step(.0008, -.0002, np.abs(pl + .0022) - .0006) * .8)
        L = {"C": [[(.4, .75), (.1, .9), (-.3, .8), (-.45, .3), (-.45, -.3), (-.3, -.8), (.1, -.9), (.4, -.75)], [(0, -.95), (.08, -1.25), (-.12, -1.4)]],
             "A": [[(-.5, -.9), (0, .9), (.5, -.9)], [(-.28, -.25), (.28, -.25)]], "V": [[(-.5, .9), (0, -.9), (.5, .9)]],
             "U": [[(-.45, .9), (-.45, -.4), (-.2, -.88), (.2, -.88), (.45, -.4), (.45, .9)]],
             "S": [[(.4, .7), (.1, .9), (-.3, .8), (-.4, .4), (0, .02), (.4, -.4), (.3, -.8), (-.1, -.9), (-.42, -.7)], [(0, -.95), (.08, -1.25), (-.12, -1.4)]]}
        near = pl < 0
        if near.any():
            g = np.full(int(near.sum()), 9, F)
            for i, k in enumerate("CAVUS"):
                Q = (N[near] - A(-.0365 + i * .01825, .0010)) / A(.0088, .0078)
                for ln in L[k]:
                    g = np.minimum(g, polyline(Q, ln)[0] * F(.0080))
            t = np.zeros(len(P), F)
            t[near] = step(.0017, .0008, g)
            col = mix(col, hexc("#F4EBCB"), t)
        # chevrons
        cv = chev(P)
        col = mix(col, KHAKI_DK * .7, bell(cv, .0018, .0025) * .8)
        col = mix(col, mix(hexc("#D9A62E"), hexc("#F6D469"), step(.4, .7, fbm(P, 40, 2, 3))), step(.0010, -.0010, cv))
        ck, cu = cuffmask(P)
        col = mix(col, KHAKI_LT, ck * .35)
        col = mix(col, KHAKI_DK, bell((cu - CU0) * .30, -.002, .004) * .7)
        col = mix(col, THREAD, (stitches((cu - CU0 - .05) * .30, P[:, 1] + z) + stitches((cu - CU1 + .05) * .30, P[:, 1] + z)) * ck * .8)
        # sweat under the arms and down the back
        sw = bell(norm(mx(P) - A(.300, .055, .860)), 0, .055) * .8 + bell(P[:, 0], 0, .055) * bell(z, .92, .10) * (P[:, 1] > .08) * .6
        col = mix(col, col * .68, np.clip(sw * step(.25, .5, fbm(P, 18, 3, 7) + .15), 0, 1))
        g = .06 + .28 * step(.66, .84, vnoise(P, 7, 31))
        return dict(col=grime(col, c, g), rough=mix(F(.82), m["rough"], bt), metal=.85 * bt)

    def p_collar(c):
        P = c.P
        col = cloth(c, KHAKI, KHAKI_LT, KHAKI_DK, seed=3)
        U = mx(P)[:, [0, 2]]
        PTS = [(.010, 1.128), (.080, 1.180), (.150, 1.120), (.118, 1.020), (.046, 1.050)]
        d = np.where(P[:, 1] < .03, polygon(U, PTS), 9)
        col = mix(col, THREAD, stitches(d + .007, polyline(U, PTS, True)[1]) * .8)
        r = norm(U - A(.100, 1.066))
        on = step(.0125, .0112, r * (1 + .0 * r)) * (P[:, 1] < .03)
        m = metal_paint(c)
        return dict(col=mix(mix(col, KHAKI_DK * .7, bell(r, .0135, .002) * (P[:, 1] < .03) * .8), m["col"], on), rough=mix(F(.82), m["rough"], on), metal=.85 * on)

    def p_tie(c):
        P, z = c.P, c.P[:, 2]
        col = cloth(c, hexc("#33371F"), hexc("#5D6238"), hexc("#17190D"), seed=5)
        st = step(.30, .20, np.abs(((z + P[:, 0] * .8) / .040) % 1 - .5))
        col = mix(col, hexc("#6E2A1C"), st * .55)
        m = metal_paint(c)
        k = front_hit(torso, 0, .880)
        on = ((np.abs(z - .880) < .0068) & (P[:, 1] < k[1] - .0165)).astype(F)
        return dict(col=mix(col, m["col"], on), rough=mix(F(.60), m["rough"], on), metal=.85 * on)

    def p_cord(c):
        P = c.P
        on = step(.034, .031, norm(P - WH - A(.006, 0, .002)))
        w = .5 + .5 * np.sin((P[:, 2] * 1.0 + P[:, 0] * .6) * 900)
        m = metal_paint(c, hexc("#C6C4BE"), hexc("#5D5A55"), hexc("#FFFFFF"), 2, .22)
        return dict(col=mix(mix(hexc("#B9B09A"), hexc("#F7F2E2"), w), m["col"], on), rough=mix(F(.8), m["rough"], on), metal=.95 * on)

    def p_badge(c):
        q = badge_q(c.P)
        r = np.hypot(q[:, 0], q[:, 2])
        m = metal_paint(c, GOLD, hexc("#8A5A14"), hexc("#FFE9A0"), 4, .26)
        en = step(.0130, .0120, r) * (q[:, 1] > .004)
        col = mix(m["col"], hexc("#20407A"), en)
        a = np.arctan2(q[:, 0], q[:, 2])
        col = mix(col, hexc("#FFF3C4"), step(.0008, -.0004, r - .0070 * (1 + .42 * np.cos(a * 5))) * en)
        return dict(col=col, rough=m["rough"], metal=.9 * (1 - en))

    def p_pants(c):
        P, z = c.P, c.P[:, 2]
        col = cloth(c, OLIVE, OLIVE_LT, OLIVE_DK, seed=6)
        for d, al in pants_seams(P):
            col = garment_seam(col, d, al, OLIVE_DK, hexc("#A9AA74"))
        sd = np.where((mx(P)[:, 0] > .15) & (z < .57), np.abs(P[:, 1] + .004), 9)
        col = mix(col, hexc("#2B2D18"), step(.0150, .0135, sd) * .85)                                      # dark stripe down the side
        g = step(.29, .22, z) * .35 + step(.66, .84, vnoise(P, 7, 31)) * .28 + .05
        return dict(col=grime(col, c, np.clip(g, 0, 1)), rough=.84)

    def p_belt(c):
        P = c.P
        b = BZ(P)
        k = front_hit(waist, 0, WAIST)
        col = leather_paint(c, hexc("#2C211C"), hexc("#7A5A44"), 5)
        an = np.arctan2(P[:, 0], P[:, 1]) * .17
        col = mix(col, hexc("#B79A6A"), stitches(np.abs(b) - .0205, an) * .85)
        t = np.hypot(b, ((an / .030) % 1 - .5) * .030)
        col = mix(col, hexc("#0F0B09"), step(.0042, .0030, t) * (P[:, 1] < 0) * .9)
        m = metal_paint(c)
        on = ((np.abs(P[:, 0]) < .044) & (P[:, 1] < k[1] - .0155) & (np.abs(b) < .036)).astype(F)
        return dict(col=mix(col, m["col"], on), rough=mix(F(.48), m["rough"], on), metal=.85 * on)

    def p_radio(c):
        q = hip(c.P, "radio")
        col = mix(hexc("#25272B"), hexc("#66696E"), np.clip(c.edge * .8, 0, 1))
        hol = step(-.018, -.022, q[:, 2]) * (np.abs(q[:, 0]) < .038)
        col = mix(col, leather_paint(c, hexc("#33251D"), hexc("#86654A"), 6), hol)
        col = mix(col, hexc("#C9A66B"), stitches(q[:, 2] + .025, q[:, 0]) * hol * .8)
        gr = (np.abs(q[:, 0]) < .020) & (q[:, 1] > .046) & (q[:, 2] > -.016)
        sl = step(.30, .20, np.abs((q[:, 2] / .0068) % 1 - .5))
        col = mix(col, hexc("#0A0A0B"), sl * gr * .9)
        lt = step(.0056, .0044, norm(q - A(.0, .034, .032))) + step(.0050, .0040, norm((q - A(-.022, .047, .022)) * A(1, .4, 1)))
        col = mix(col, hexc("#FF5A35"), np.clip(lt, 0, 1))
        return dict(col=col, rough=.52)

    def p_keys(c):
        q = hip(c.P, "keys")
        s = metal_paint(c, **STEEL_KW)
        b = metal_paint(c)
        on = ((q[:, 0] > -.012) & (q[:, 0] < .014) & (q[:, 2] < -.060)).astype(F)
        le = step(.010, .014, q[:, 2] + .022)
        col = mix(mix(s["col"], b["col"], on), leather_paint(c, hexc("#2C211C"), hexc("#7A5A44"), 5), le)
        return dict(col=col, rough=mix(F(.36), F(.5), le), metal=.85 * (1 - le))

    def p_clip(c):
        q = hip(c.P, "clip") - A(0, .016, 0)
        w = fbm(c.P, (40, 40, 9), 3, 3)
        col = mix(hexc("#7A4E2A"), hexc("#B98450"), step(.3, .7, w))
        col = mix(col, hexc("#D8AC78"), c.edge * .6)
        pg = ((np.abs(q[:, 0] - .003) < .0585) & (q[:, 1] > .0220) & (q[:, 2] < -.014) & (q[:, 2] > -.178)).astype(F)
        pp = hexc("#F2EBD6") * (1 - .06 * vnoise(c.P, 40, 4))[:, None]
        ln = (q[:, 2] + .040) / .0125
        row = np.floor(ln)
        ink = step(.0016, .0008, np.abs((ln % 1 - .5) * .0125)) * (q[:, 0] < .044 - .020 * np.abs(np.sin(row * 2.3))) * (q[:, 0] > -.030) * (row < 0) * (row > -11)
        pp = mix(pp, hexc("#4C5870"), ink * .85)
        bx = np.maximum(np.abs(q[:, 0] + .040), np.abs((ln % 1 - .5) * .0125))
        pp = mix(pp, hexc("#5A3A2E"), step(.0010, .0004, np.abs(bx - .0036)) * (row < 0) * (row > -11))
        pp = mix(pp, hexc("#B8322A"), step(.0030, .0020, bx) * (np.sin(row * 5.1) > -.2) * (row < 0) * (row > -11))
        pp = mix(pp, hexc("#2A2622"), step(.0030, .0022, np.abs(q[:, 2] + .029)) * (np.abs(q[:, 0]) < .030))
        col = mix(col, pp, pg)
        m = metal_paint(c, **STEEL_KW)
        on = ((q[:, 2] > -.0220) & (q[:, 1] > .0170) & (np.abs(q[:, 0]) < .031) | (q[:, 2] > .003)).astype(F)
        col = mix(col, m["col"], on)
        pc = (q[:, 0] > .0685).astype(F)
        col = mix(col, mix(hexc("#E0B02A"), hexc("#2A2420"), step(-.124, -.128, q[:, 2])), pc)
        return dict(col=col, rough=mix(mix(F(.6), F(.85), pg), m["rough"], on), metal=.85 * on)

    def p_arm(c):
        P, z = c.P, c.P[:, 2]
        col = skin(c, SKIN, 5, None)
        o = P[:, 0] * np.sign(P[:, 0])
        hr = step(.70, .86, vnoise(P @ rotm(0, 30, 0), (250, 250, 60), 18)) * step(.52, .60, z)
        col = mix(col, hexc("#4A2E1E"), hr * .13)
        # wrist watch on the left arm: painted strap and dial
        a, b = J["LeftForeArm"], J["LeftHand"]
        v = (b - a) / np.sqrt(((b - a) ** 2).sum())
        t = (P - b) @ v + .020
        on = step(.0010, -.0010, np.abs(t) - .0105) * (P[:, 0] > 0) * (norm(P - b) < .10)
        col = mix(col, SKIN * .5, bell(np.abs(t) - .0105, .002, .003) * (P[:, 0] > 0) * (norm(P - b) < .10) * .6)
        col = mix(col, mix(hexc("#2A1E18"), hexc("#5C4434"), c.edge), on)
        col = hand_paint(ch, TIPS, P, col, RED, hexc("#E8C4A6"), hexc("#7A4530"), back=nail_dir, dirt=.03)
        col = grime(col, c, .07 * np.ones(len(P), F), hexc("#7A4A30"), 30)
        cu = np.maximum(arm_u(P * A(1, 1, 1), 1), 0) * (P[:, 0] > 0) + np.maximum(arm_u(P, -1), 0) * (P[:, 0] <= 0)
        col = mix(col, hexc("#6A3A28"), step(CU1 + .09, CU1, cu) * .5)
        return dict(col=col, rough=.55)

    def p_head(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        fr = step(.02, -.05, P[:, 1])
        nose = step(.050, .018, norm(P - A(0, -.198, 1.426)))
        ck = bell(np.hypot(q[:, 0] - .088, z - 1.436), 0, .030) * fr
        col = skin(c, SKIN, 7, nose * .55 + ck * .55 + step(.142, .168, q[:, 0]) * .45, RED)
        # shaved this morning, still blue
        jaw = step(1.428, 1.392, z + .10 * np.maximum(q[:, 0] - .06, 0)) * step(.045, .0, P[:, 1])
        up = bell(z, 1.405, .012) * step(.060, .045, q[:, 0]) * fr
        sh = np.clip(np.maximum(jaw, up), 0, 1)
        col = mix(col, hexc("#7D7468"), sh * .38)
        col = mix(col, hexc("#4E433C"), sh * step(.58, .80, vnoise(P, 420, 3)) * .28)
        b = np.clip(buzz(P), 0, 1) * step(.002, .007, ear(q, EARC, .98, 24, 6, 1.0))
        ht = mix(hexc("#3E3129"), hexc("#7D6E60"), vnoise(P, (330, 330, 120), 5))
        col = mix(col, ht, b * .92)
        d, _ = polyline(q[:, [0, 2]], [(.034, 1.440), (.056, 1.412), (.066, 1.375), (.060, 1.350)])
        col = mix(col, hexc("#8A4A34"), bell(d, 0, .005) * fr * .5)
        mz = z - MZ(P[:, 0])
        m = step(.052, .044, q[:, 0]) * step(-.09, -.12, P[:, 1])
        col = mix(col, hexc("#A85A48"), (step(.0120, .0080, np.abs(mz - .004)) * .45 + step(-.0205, -.0160, mz) * step(.0, -.003, mz) * .5) * m)
        col = mix(col, hexc("#5A2A20"), bell(mz, 0, .0019) * step(.054, .042, q[:, 0]) * step(-.09, -.12, P[:, 1]) * .8)
        cc, _ = polyline(P[:, [0, 2]], [(.082, 1.424), (.096, 1.396), (.094, 1.372)])
        col = mix(col, hexc("#EDB79A"), bell(cc, 0, .0026) * fr * .75)
        col = mix(col, hexc("#6A3A2A"), step(1.530, 1.500, z) * bell(z, 1.488, .034) * step(.115, .095, q[:, 0]) * fr * .45)      # shade behind the glasses
        col = mix(col, hexc("#6A3A2A"), step(1.540, 1.570, z) * .45)                                                             # under the hat
        col = mix(col, hexc("#4A231A"), step(.0020, -.0015, ell(q, (.0145, -.175, 1.402), (.0080, .012, .0080))) * .85)
        col = mix(col, hexc("#9A4A38"), step(.004, -.003, ear_bowl(q, EARC, .98, 24, 6)) * .65)
        return dict(col=col, rough=np.clip(.54 - .14 * nose + .2 * b, .2, 1))

    def p_shades(c):
        P, z = c.P, c.P[:, 2]
        reg = lens_reg(P)
        on = step(-.0036, -.0046, reg) * (P[:, 1] < -.05)
        m = metal_paint(c, GOLD, hexc("#8A5A14"), hexc("#FFE9A0"), 4, .24)
        # painted reflection: sky, sea line, warm yard
        t = (z - GLZ) / .034 + .25 * (mx(P)[:, 0] - .06) / .05
        l = mix(hexc("#E8A24C"), hexc("#7A3E1E"), step(-.10, -.95, t))
        l = mix(l, mix(hexc("#F5E3B4"), hexc("#3E7FB4"), step(-.05, .75, t)), step(-.12, -.06, t))
        l = mix(l, hexc("#1E3A5C"), step(-.02, -.10, t) * step(-.20, -.12, t) * .8)
        x = P[:, 0] - .062 * np.sign(P[:, 0])
        gl = bell(x + .55 * (z - GLZ), -.013, .0055) + .6 * bell(x + .55 * (z - GLZ), .004, .0025)
        l = mix(l, A(1, 1, 1), np.clip(gl, 0, 1) * step(-1.2, -.4, t) * .75)
        return dict(col=mix(m["col"], l, on), rough=mix(m["rough"], F(.10), on), metal=mix(F(.85), F(.70), on))

    def p_hat(c):
        P = c.P
        q = hat_q(P)
        r, a = np.hypot(q[:, 0], q[:, 1]), np.arctan2(q[:, 0], q[:, 1])
        v = fbm(P, 9, 3, 4)
        col = mix(HATC, HATC_LT, step(.50, .75, v) * .45 + c.edge * .5)
        col = mix(col, HATC_DK, step(.46, .28, v) * .40)
        col = mix(col, HATC_LT, step(.6, .9, vnoise(P, 260, 3)) * .22)                                       # felt
        for e in (.246, .254):
            col = mix(col, HATC_DK, stitches(r - e, a * r) * .8)
        bd = step(.0180, .0165, np.abs(q[:, 2] - .026)) * step(.200, .195, r) * step(-.0045, -.0030, crown(q) * -1 + .0 - .0) if False else \
            step(.0180, .0165, np.abs(q[:, 2] - .026)) * step(.0030, .0045, crown(q))* step(.012, .010, crown(q))
        le = leather_paint(c, hexc("#3B2417"), hexc("#94673F"), 5)
        le = mix(le, hexc("#D9B981"), stitches(np.abs(q[:, 2] - .026) - .0125, a * .17) * .9)
        col = mix(col, le, bd)
        sw = bell(q[:, 2], .052, .010) * (crown(q) < .004) * step(.35, .6, fbm(P, 16, 3, 9))
        col = mix(col, HATC_DK, sw * .45)                                                                     # old sweat line
        col = mix(col, col * .55, step(-.3, -.8, c.up) * .6)
        return dict(col=grime(col, c, .10 + .2 * step(.68, .84, vnoise(P, 9, 5)), hexc("#5E4A30")), rough=mix(F(.92), F(.5), bd))

    def p_pin(c):
        q = hat_q(c.P) - A(0, -.178, .040)
        m = metal_paint(c, GOLD, hexc("#8A5A14"), hexc("#FFE9A0"), 4, .26)
        return dict(col=mix(m["col"], m["col"] * .5, step(-.0065, -.0050, q[:, 1]) * step(.024, .018, np.abs(q[:, 0])) * .7), rough=m["rough"], metal=.9)

    for p in (Part("head", head, ((-.23, -.26, 1.28), (.23, .22, 1.68)), p_head, 4600, d_head, "Head", .0034, uv=1.35, shade=.95),
              Part("brows", brows, ((-.15, -.19, 1.49), (.15, -.06, 1.57)), hair_paint(hexc("#3A2B22"), hexc("#7D6654"), 3, .0014), 380,
                   lambda P: .0014 * strands(P[:, 2] - .35 * np.abs(P[:, 0]), P[:, 0], 6, 200, .12), "Head", .0026, uv=1.0, shade=.5, cast=False),
              Part("shades", shades, ((-.19, -.22, 1.42), (.19, .08, 1.54)), p_shades, 1500, None, "Head", .0024, uv=1.25, shade=.3, brush=.2, smooth=2, cast=False, hide=False),
              Part("hat", hat, ((-.30, -.30, 1.50), (.30, .32, 1.80)), p_hat, 3300, d_hat, "Head", .0042, uv=.95, shade=.9),
              Part("pin", hatpin, ((-.035, -.21, 1.55), (.035, -.14, 1.67)), p_pin, 420, None, "Head", .0020, uv=1.3, shade=.5, cast=False, hide=False)):
        ch.add(moved(p, (0, .02, 1.30), 1.06, (0, -.054, -.076)))

    solid = lambda P: smin(smin(shirt0(P), neck(P), .04), legs_cut(P), .05)
    ch.carrier(solid, ((-.80, -.24, .06), (.80, .30, 1.30)), 8, vox=.014, tris=8000)
    ch.add(Part("neck", neck, ((-.16, -.14, 1.02), (.16, .18, 1.30)), lambda c: dict(col=skin(c, SKIN, 3), rough=.55), 500, lambda P: .0004 * vnoise(P, 200, 2), None, .0060, uv=.9))
    ch.add(Part("shirt", shirt, ((-.76, -.24, .57), (.76, .26, 1.18)), p_shirt, 5400, d_shirt, None, .0056))
    ch.add(Part("collar", collar, ((-.19, -.18, .99), (.19, .20, 1.22)), p_collar, 700, d_pants, None, .0044))
    ch.add(Part("tie", tie, ((-.06, -.25, .69), (.06, -.02, 1.14)), p_tie, 620, lambda P: .0004 * cloth_weave(P, 1300), None, .0040, uv=1.0))
    ch.add(Part("cord", cord, ((-.13, -.27, .78), (.13, .0, 1.13)), p_cord, 860, None, None, .0026, uv=.9, shade=.5, brush=.4, smooth=2, cast=False, hide=False))
    ch.add(Part("badge", badge, (BADGE[0] - .05, BADGE[0] + .05), p_badge, 420, None, "rigid", .0022, uv=1.4, shade=.5, brush=.4, cast=False, hide=False))
    ch.add(Part("pants", pants, ((-.32, -.18, .14), (.32, .18, .62)), p_pants, 3000, d_pants, None, .0048))
    ch.add(Part("belt", belt, ((-.25, -.20, .54), (.25, .18, .64)), p_belt, 1300, lambda P: .0005 * fbm(P, 70, 3, 1), None, .0036, shade=.8))
    ch.add(Part("radio", radio, (HIP["radio"][0] - A(.09, .09, .12), HIP["radio"][0] + A(.10, .10, .18)), p_radio, 900, None, "rigid", .0032, uv=.95, shade=.7, hide=False))
    ch.add(Part("keys", keys, (HIP["keys"][0] - A(.07, .07, .19), HIP["keys"][0] + A(.07, .07, .04)), p_keys, 700, None, "rigid", .0021, uv=.8, shade=.5, cast=False, hide=False))
    ch.add(Part("clip", clip, (HIP["clip"][0] - A(.11, .11, .20), HIP["clip"][0] + A(.11, .11, .05)), p_clip, 520, None, "rigid", .0032, uv=1.15, shade=.6, hide=False))
    ch.add(Part("boots", boots, ((-.32, -.28, -.01), (.32, .16, .27)),
                lambda c: boots_paint(c, FOOT, .166, hexc("#2A2523"), hexc("#1E1B1A"), hexc("#7A7068"), hexc("#8C847C"), hexc("#3E3833"), stitch=hexc("#8F8066"), mud=.7), 2300,
                lambda P: .0006 * fbm(P, 70, 3, 1), None, .0042, smooth=2, carry=False))
    ch.add_v3_arms(p_arm, None, d_arm, wrist=(9, 10), puff=0, tris=4200)
    return ch, dict(row="Guard_2", **ch.look(name="Cavus")), None


# <<< cavus
WHO = dict(koca=koca, sirik=sirik, dede=dede, cita=cita, cavus=cavus)
ARMS_ = (((-.35, -.5, 1), (-.45, .06, 1.02), .62), ((.15, -1, .1), (0, 0, .95), .85), ((.3, -1, .25), (0, 0, .28), .72))
EXTRA = dict(cavus=(((.2, -1, .1), (0, -.05, .90), .80), ((.3, -1, .25), (0, -.05, .28), .70), ((-.75, .8, .2), (-.05, 0, .60), .80), ((.6, -1, .3), (.76, -.10, .52), .50)), cita=ARMS_, dede=ARMS_, sirik=ARMS_, koca=(((.15, -1, .1), (0, 0, .95), .85), ((.3, -1, .25), (0, 0, .28), .72), ((-.35, -.5, 1), (-.45, .06, 1.02), .62), ((.35, -.5, 1), (.45, .06, 1.02), .62), ((.1, -.2, 1), (.72, .06, 1.02), .36)))


def main():
    for who in [a for a in ARGS if a in WHO]:
        clay = "clay" in ARGS
        ch, info, lamp = WHO[who]()
        tex = next((int(a[4:]) for a in ARGS if a.startswith("tex=")), 2048)
        only = next((a[5:].split(",") for a in ARGS if a.startswith("only=")), None)
        ch.build(tex=tex, clay=clay, only=only, reuse="paint" in ARGS)
        info["tris"] = ch.tris
        if not clay and not only:
            looks = json.load(open(LOOKS, encoding="utf8")) if os.path.exists(LOOKS) else {}
            looks.pop("SK_Prisoner_G50_1", None)
            looks.setdefault("Guard_1", dict(folder="/Game/Art/Characters/Rigged", body="Guard_V3_Clean", material="/Game/Art/Characters/Rigged/M_SK_Guard_V3"))
            looks[info.pop("row")] = info
            json.dump(looks, open(LOOKS, "w", encoding="utf8"), indent=1)
        print("[G50]", json.dumps(info))
        ch.preview(face=(0, -.08, 1.45) if who == "cavus" else (0, -.05, 1.47), fp=who != "cavus", lamp=lamp, poses="noposes" not in ARGS, extra=EXTRA.get(who, ()), clay=clay,
                   tile=next((int(a[5:]) for a in ARGS if a.startswith("tile=")), 620))


main()

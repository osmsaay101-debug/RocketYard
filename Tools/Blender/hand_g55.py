"""
G-55: a man's hand as a volume, with its bones, its poses and its paint. Used by build_prisoners_g54.py (body and first-person arms)
and by build_clips_g55.py (the finger poses of every clip).

LOCAL FRAME of a hand, the same numbers for both hands: origin at the wrist joint, u along the fingers, v towards the thumb, w out of the
back of the hand. Angles in degrees; flexion 0 = straight finger.

  blender -b --python hand_g55.py -- [out=<folder>] [clay] [inl=<RYHandPoseData.inl>]
  out: pictures of one hand in several poses; inl: the same poses for the engine
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from character_kit_g50 import *  # noqa: E402,F403

FING = ("Index", "Middle", "Ring", "Pinky")
HK = 1.44                                                                                          # size of Koca's hands against the numbers below
W_ = 1.10                                                                                          # a broad worker's hand
# knuckle (u, v, w), lengths of the three phalanges, radii at knuckle / joint / joint / tip, resting spread. G-167: thicker, blunt fingers on the same bones (at the middle joints two neighbours just clear each other)
HAND = {
    "Index": ((.0985, .0345 * W_, .0040), (.0485, .0300, .0245), (.0150, .0145, .0134, .0120), 6.0),
    "Middle": ((.1030, .0110 * W_, .0065), (.0540, .0345, .0255), (.0153, .0147, .0137, .0123), .5),
    "Ring": ((.0970, -.0125 * W_, .0045), (.0495, .0325, .0250), (.0147, .0140, .0130, .0116), -5.0),
    "Pinky": ((.0870, -.0345 * W_, -.0010), (.0390, .0240, .0220), (.0134, .0126, .0117, .0104), -13.0),
}
REST = {"Index": (8, 14, 8), "Middle": (8, 15, 9), "Ring": (9, 16, 9), "Pinky": (10, 16, 9)}
TH_P, TH_L, TH_R = (.0215, .0215, -.0090), (.0470, .0370, .0300), (.0200, .0178, .0168, .0148)
TH_REST = (10, 12)


def rx(a, axis):
    a = math.radians(a)
    c, s = math.cos(a), math.sin(a)
    return np.array({"u": ((1, 0, 0), (0, c, -s), (0, s, c)), "v": ((c, 0, s), (0, 1, 0), (-s, 0, c)), "w": ((c, -s, 0), (s, c, 0), (0, 0, 1))}[axis], np.float64)


def _thumb0():
    i, k = math.radians(40), math.radians(24)
    d = np.array([math.cos(i) * math.cos(k), math.sin(i) * math.cos(k), -math.sin(k)])
    n = .80 * np.array([-math.sin(i), math.cos(i), 0]) + .60 * np.array([0, 0, 1.])
    n -= (n @ d) * d
    n /= np.linalg.norm(n)
    return np.stack([d, np.cross(n, d), n], 1)


TH0 = _thumb0()


def fk(pose=None):
    """pose: {finger: (knuckle, middle joint, last joint[, extra spread])}, Thumb: (flex, abduct, twist, middle joint, last joint) from rest.
    -> {(finger, 0..2): (3x3 frame, joint)}, plus (finger, 3): the finger tip."""
    pose, o = pose or {}, {}
    for f, (p, L, _, sp) in HAND.items():
        a = tuple(pose.get(f, REST[f])) + (0,)
        q, M = np.array(p, np.float64), rx(sp + a[3], "w") @ rx(a[0], "v")
        for i in range(3):
            if i:
                M = M @ rx(a[i], "v")
            o[f, i] = (M, q.copy())
            q = q + M[:, 0] * L[i]
        o[f, 3] = (M, q)
    a = pose.get("Thumb", (0, 0, 0) + TH_REST)
    M, q = TH0 @ rx(a[1], "w") @ rx(a[0], "v") @ rx(a[2], "u"), np.array(TH_P, np.float64)
    for i in range(3):
        if i:
            M = M @ rx(a[2 + i], "v")
        o["Thumb", i] = (M, q.copy())
        q = q + M[:, 0] * TH_L[i]
    o["Thumb", 3] = (M, q)
    return o


R0 = fk()
ALLF = ("Thumb",) + FING
RAD = dict({f: HAND[f][2] for f in FING}, Thumb=TH_R)


def _in(P, f, i):
    """P in the frame of a phalanx: along, across, out of its back."""
    M, q = R0[f, i]
    return (P - q.astype(F)) @ M.astype(F)


# ------------------------------------------------------------------------------------------------ the volume
def _finger(P, f):
    r = RAD[f]
    J = [R0[f, i][1] for i in range(4)]
    L = [float(np.linalg.norm(J[i + 1] - J[i])) for i in range(3)]
    d = None
    for i in range(3):
        n = R0[f, i][0][:, 2]
        a, b = J[i] - n * .0008, J[i + 1] - n * (.0008 if i < 2 else .0012)
        mid = (a + b) / 2
        if i < 2:                                                                                  # a waist between two joints
            w = (r[i] + r[i + 1]) / 2 * (.925 if f != "Thumb" or i else 1.0)
            c = smin(cone(P, a, mid, r[i], w), cone(P, mid, b, w, r[i + 1] * 1.0), .004)
        else:
            q = _in(P, f, 2)                                                                       # the last one: flat, broad, with a full pulp
            e = b - (b - a) / L[2] * r[3]
            c = cone(P, a, e, r[2] * .97, r[3] * .97)
            c = smin(c, ell(q, (L[2] * .56, 0, -r[3] * .28), (L[2] * .50, r[3] * 1.10, r[3] * .90)), .005)
        d = c if d is None else smin(d, c, .0035)
    for i in range(2):                                                                             # soft pads on the palm side, a bony joint behind
        if f == "Thumb" and i == 0:
            continue
        q = _in(P, f, i)
        d = smin(d, ell(q, (L[i] * (.60 if i == 0 else .50), 0, -r[i + 1] * .42), (L[i] * .36, r[i + 1] * .92, r[i + 1] * .76)), .005)
        q = _in(P, f, i + 1)
        d = smin(d, ell(q, (-.001, 0, r[i + 1] * .32), (.0085, r[i + 1] * .86, r[i + 1] * .80)), .005)
    return d


def nail_uv(P, f):
    """(distance to the nail's edge in metres, along -1..1, across -1..1); only sensible on the back of the last phalanx."""
    r, L = RAD[f][3], float(np.linalg.norm(R0[f, 3][1] - R0[f, 2][1]))
    q = _in(P, f, 2)
    hl, hw = L * (.30 if f != "Thumb" else .29), r * .80
    c = L * .945 - hl
    x, y = q[:, 0] - c, q[:, 1]
    k = .55 * hw                                                                                   # rounded towards the finger, nearly straight in front
    k = np.where(x < 0, F(.92 * hw), F(k))
    ax, ay = np.abs(x) - (hl - k), np.abs(y) - (hw - k)
    e = np.hypot(np.maximum(ax, 0), np.maximum(ay, 0)) + np.minimum(np.maximum(ax, ay), 0) - k
    return e, x / F(hl), y / F(hw), (q[:, 2] > -r * .1) & (np.hypot(q[:, 1], q[:, 2]) < r * 1.5)        # its own finger, not the neighbour's side


def _nails(P, d, f):
    e, x, y, up = nail_uv(P, f)
    fold = d + F(.0009) * bell(e, .0004, .0009) * up - F(.0006) * bell(e, .0026, .0016) * up * (x < .6)     # groove, then the fold of skin round it
    lift = .0006 + .0006 * step(.2, 1.0, x)
    plate = np.where(up, np.maximum(d - lift, e), 9)
    return np.minimum(fold, plate)


def hand_local(P, nails=True):
    P = P.astype(F)
    d = cone(P, (-.012, 0, 0), (.020, .000, .000), .0275, .0240)
    d = smin(d, ell(P, (.004, 0, -.001), (.034, .0350, .0245)), .010)
    for f, c, r in (("Index", (.020, .014, .001), .0145), ("Middle", (.018, .004, .003), .0150), ("Ring", (.018, -.007, .002), .0145), ("Pinky", (.019, -.018, -.002), .0140)):
        k = np.array(HAND[f][0])
        d = smin(d, cone(P, c, k - (.004, 0, .003), r, RAD[f][0] * .93), .010)
    d = smin(d, ell(P, (.062, -.001, -.006), (.051, .042, .0150)), .012)                           # the palm's flesh
    d = smin(d, ell(P, (.050, -.030, -.0115), (.043, .0145, .0140), rx(-9, "w").astype(F)), .010)  # heel, little finger's side
    t0, t1 = R0["Thumb", 0][1], R0["Thumb", 1][1]
    d = smin(d, cone(P, t0 + (.002, .000, -.002), t1, .0190, .0150), .012)
    d = smin(d, ell(P, (t0 * .40 + t1 * .60) + (.003, -.006, -.0075), (.0300, .0165, .0150), rx(33, "w").astype(F)), .010)      # ball of the thumb
    d = smin(d, cone(P, t1 + (-.006, -.004, .002), np.array(HAND["Index"][0]) - (.034, .004, .002), .0085, .0090), .016)       # the web of skin
    for f in FING:                                                                                 # pads below the fingers, knuckles above
        k = np.array(HAND[f][0])
        d = smin(d, ell(P, k + (-.004, 0, -.0135), (.0125, .0120, .0085)), .008)
    d = smax(d, -ell(P, (.056, -.004, -.0345), (.036, .017, .0150), rx(12, "w").astype(F)), .012)  # the hollow
    fd = {}
    for f in ALLF:
        c = _finger(P, f)
        fd[f] = _nails(P, c, f) if nails else c
    for a, b in zip(FING, FING[1:]):                                                               # skin between two fingers
        p, q = np.array(HAND[a][0]), np.array(HAND[b][0])
        d = smin(d, cone(P, p + (.007, -.004, -.004), q + (.007, .004, -.004), .0088, .0085), .008)
    fing = np.minimum.reduce([fd[f] for f in FING])
    d = smin(d, fing, .0065)
    d = smin(d, fd["Thumb"], .0065)
    for f in FING:
        k = np.array(HAND[f][0])
        d = smin(d, ell(P, k + (-.001, 0, .0075), (.0100, .0088, .0078)), .006)
    return d


# ------------------------------------------------------------------------------------------------ lines, folds, veins
PALM = ([(.094, .046), (.080, .030), (.064, .016), (.046, .009), (.026, .008), (.012, .012)],       # round the thumb
        [(.093, .047), (.080, .028), (.068, .008), (.058, -.014), (.050, -.034)],                  # head
        [(.0985, .022), (.090, .012), (.082, -.004), (.077, -.022), (.077, -.044)],                 # heart
        [(.030, -.004), (.052, -.006), (.074, -.003)])
VEINS = ([(-.010, .010), (.020, .008), (.045, .016), (.075, .024), (.092, .023)], [(.045, .016), (.060, .004), (.084, .000), (.096, -.001)],
         [(-.005, -.012), (.022, -.014), (.050, -.012), (.078, -.024), (.090, -.025)], [(.022, -.014), (.036, .000), (.045, .016)], [(.050, -.012), (.060, .004)])


def _pl(U, p):
    c = curve(np.array(p, F), 6)
    return polyline(U, [tuple(x) for x in c])


def hand_lines(P):
    """(folds 0..1, relief in metres) of the skin at P, local frame."""
    fold, h = np.zeros(len(P), F), np.zeros(len(P), F)
    n = vnoise(P, 170, 7) - .5
    soft = .30 + .70 * step(.28, .66, vnoise(P, 230, 21))
    for f in ALLF:
        r = RAD[f]
        for i in (1, 2):
            q = _in(P, f, i)
            # the frame between both phalanges, so that the folds run round the joint
            near = (np.abs(q[:, 0]) < .014) & (np.abs(q[:, 1]) < r[i] * 1.6) & (np.abs(q[:, 2]) < r[i] * 1.9)
            y = q[:, 1] / F(r[i])
            up, dn = step(-.15, .35, q[:, 2] / r[i]) * near, step(.15, -.25, q[:, 2] / r[i]) * near
            big = 1. if i == 1 else .62
            for k, w in ((-.0062, .5), (-.0034, .85), (-.0010, 1.), (.0014, .95), (.0042, .8), (.0068, .45)) if i == 1 else ((-.0030, .7), (-.0008, 1.), (.0018, .8)):
                bow = k * (1 - .55 * y * y) * (1.25 if i == 1 else 1.1)                             # they close up like an eye at the sides
                b = bell(q[:, 0] - bow + .0034 * n, 0, .00055) * step(1.15, .55, np.abs(y)) * up * w * big
                fold = np.maximum(fold, b * soft)
            for k, w in ((0, 1.),):
                b = bell(q[:, 0] - k - .0009 * y * y + .0012 * n, 0, .00065) * step(1.25, .9, np.abs(y)) * dn * w
                fold = np.maximum(fold, b)
        if f != "Thumb":
            q = _in(P, f, 0)
            near = (np.abs(q[:, 0] - .019) < .02) & (np.abs(q[:, 1]) < r[0] * 1.3) & (q[:, 2] < -.002)
            for k, w in ((.0205, .9),):
                fold = np.maximum(fold, bell(q[:, 0] - k + .0012 * n, 0, .0007) * near * w)
            up = step(0, .004, P[:, 2])                                                            # loose skin over the knuckle
            y = q[:, 1] / F(.010)
            for k in (-.0050, -.0018, .0014, .0046):
                fold = np.maximum(fold, bell(q[:, 0] - k * (1 - .4 * y * y) + .0022 * n, 0, .0006) * step(1.2, .3, np.abs(y)) * up * .42)
    back, palm = step(-.001, .006, P[:, 2]), step(.0, -.006, P[:, 2])
    on = (P[:, 0] < .105) & (P[:, 0] > -.03)
    for p, w in zip(PALM, (1., .9, .95, .4)):
        dd = _pl(P[:, :2] + .0016 * np.stack([vnoise(P, 60, 2), vnoise(P, 60, 3)], 1), p)[0]
        fold = np.maximum(fold, bell(dd, 0, .00045 + .0006 * vnoise(P, 55, 23)) * palm * on * w * (.45 + .55 * vnoise(P, 80, 22)))
    for k in (-.004, .0005):
        fold = np.maximum(fold, bell(P[:, 0] - k - .10 * np.abs(P[:, 1]) + .0014 * n, 0, .0007) * palm * .55 * soft)
    fine = ridged(P + .004 * n[:, None], (210, 300, 260), 4)                                       # the net of tiny lines
    fold_f = step(.86, .99, fine) * (.22 + .10 * palm)
    h -= .00060 * fold + .00006 * fold_f                                                           # G-167: a drawn hand, not a photographed one
    for f in FING:                                                                                 # tendons
        a, b = np.array((.022, HAND[f][0][1] * .32)), np.array(HAND[f][0][:2])
        ba, pa = (b - a).astype(F), P[:, :2] - a.astype(F)
        t = np.clip(pa @ ba / F(ba @ ba), 0, 1)
        h += .0008 * bell(norm(pa - t[:, None] * ba), 0, .0034) * step(.05, .45, t) * step(1.0, .86, t) * back
    v = np.zeros(len(P), F)
    for p in VEINS:
        dd = _pl(P[:, :2] + .003 * np.stack([vnoise(P, 45, 5) - .5, vnoise(P, 45, 6) - .5], 1), p)[0]
        v = np.maximum(v, bell(dd, 0, .0019) * back * on)
    h += .0005 * v
    h += .00012 * (vnoise(P, 420, 11) - .5)
    for f in ALLF:                                                                                 # the nail: a groove round it, the plate a little higher towards its free edge
        e, x, _, up = nail_uv(P, f)
        m = up & (norm(P - R0[f, 3][1].astype(F)) < .032) & (_in(P, f, 2)[:, 2] > 0)
        h += m * (step(.0004, -.0006, e) * (.0004 + .0005 * step(.1, 1., x)) - .0007 * bell(e, .0006, .0007))
    return fold, h, v, palm


def hand_paint(P, col, nail=hexc("#CF977C"), red=.42, dirt=hexc("#3A2A1E")):
    """Paints the hand over the bare skin colour. -> (colour, shine 0..1 of the nails)."""
    base = col
    fold, _, v, palm = hand_lines(P)
    palm = palm * step(-.055, .02, P[:, 0])
    col = mix(col, base * A(1.13, 1.00, .95) + A(.03, .012, .008), palm * .55)                     # the inside is lighter and pinker
    warm = np.zeros(len(P), F)
    for f in ALLF:
        for i in range(4):
            q = P - R0[f, i][1].astype(F)
            warm = np.maximum(warm, step(.022, .004, norm(q)) * (.55, .9, .7, 1.)[i])
    for c, r in (((.045, -.034, -.02), .03), ((.05, .032, -.022), .03), ((.093, 0, -.018), .03)):
        warm = np.maximum(warm, .55 * step(r, .005, norm((P - A(*c)) * A(1, .7, 1))))
    col = mix(col, hexc("#B9553A"), warm * red)
    col = mix(col, base * A(.78, .80, .86), v * .12)
    col = mix(col, base * A(.60, .42, .34), np.clip(fold, 0, 1) * .34)
    col = mix(col, dirt, np.clip(fold - .35, 0, 1) * step(.45, .7, vnoise(P, 30, 12)) * .22)
    shine = np.zeros(len(P), F)
    for i, f in enumerate(ALLF):
        e, x, y, up = nail_uv(P, f)
        near = up & (norm(P - R0[f, 3][1].astype(F)) < .032)
        on = step(.0002, -.0002, e) * near
        n = mix(nail, nail * A(1.08, 1.13, 1.16), step(-.58, -.80, x - .22 * y * y) * .7)          # the moon
        n = mix(n, hexc("#D8C6A6"), step(.80, .88, x + .14 * y * y) * .8)                         # the free edge
        n = mix(n, dirt, bell(x + .16 * y * y, .98, .10) * .65)                                    # dirt under it
        n = n * (1 + .10 * (vnoise(np.stack([y * 5, y * 0, y * 0 + i], 1), 2.4, 3) - .5))[:, None]
        col = mix(col, n, on)
        col = mix(col, base * A(.55, .36, .28), bell(e, .0005, .0005) * near * .75)
        shine = np.maximum(shine, on)
    return col, shine


# ------------------------------------------------------------------------------------------------ bones
def hand_weights(P):
    """(n, 16): the hand, then Thumb1..3, Index1..3, Middle1..3, Ring1..3, Pinky1..3."""
    n = len(P)
    W = np.zeros((n, 16), F)
    D, S = [], []
    for f in ALLF:
        d, segs = np.full(n, 9, F), []
        J = [R0[f, i][1].astype(F) for i in range(4)]
        for i in range(3):
            ba, pa = J[i + 1] - J[i], P - J[i]
            L = math.sqrt(float(ba @ ba))
            t = pa @ ba / F(L)
            segs.append(t)
            if i or f == "Thumb":
                d = np.minimum(d, norm(pa - np.clip(t / L, 0, 1)[:, None] * ba))
            else:
                d = np.minimum(d, norm(pa - np.clip(t / L, .0, 1)[:, None] * ba))
        D.append(d)
        S.append(segs)
    D = np.stack(D, 1)
    fi = D[:, 1:]
    own = np.exp(-np.clip(fi - fi.min(1, keepdims=True), 0, .05) / F(.0016))
    own /= own.sum(1, keepdims=True)
    tip = step(-.004, .006, S[0][1])                                                               # past its knuckle the thumb is its own
    thumb = mix(step(.024, -.014, D[:, 0] - fi.min(1)), step(.004, -.004, D[:, 0] - fi.min(1)), tip) * step(-.016, .034, S[0][0]) * step(.046, .012, D[:, 0])
    # the ball of the thumb goes along, less and less towards the palm
    left = 1 - thumb
    a = step(-.0065, .0065, S[0][1])
    b = step(-.0060, .0060, S[0][2])
    W[:, 1], W[:, 2], W[:, 3] = thumb * (1 - a), thumb * a * (1 - b), thumb * a * b
    for k in range(4):
        s0, s1, s2 = S[k + 1]
        w = left * own[:, k]
        g = step(-.0085, .0105, s0)
        a, b = step(-.0052, .0052, s1), step(-.0046, .0046, s2)
        o = 4 + 3 * k
        W[:, o], W[:, o + 1], W[:, o + 2] = w * g * (1 - a), w * g * a * (1 - b), w * g * a * b
    W[:, 0] = np.clip(1 - W[:, 1:].sum(1), 0, 1)
    return W


NAMES = ["Hand"] + ["Hand%s%d" % (f, i + 1) for f in ALLF for i in range(3)]


def deltas(pose):
    """(16, 4, 4) local: rest -> pose for the bones of NAMES."""
    q, out = fk(pose), [np.eye(4)]
    for f in ALLF:
        for i in range(3):
            (A0, a), (B0, b) = R0[f, i], q[f, i]
            M = np.eye(4)
            M[:3, :3] = B0 @ A0.T
            M[:3, 3] = b - M[:3, :3] @ a
            out.append(M)
    return np.stack(out)


# finger poses: knuckle, middle joint, last joint, extra spread; thumb: flex, abduct, twist, middle joint, last joint (first three from rest)
P_ = dict
POSES = {
    "relaxed": P_(Index=(20, 26, 12, -1), Middle=(26, 32, 15, 0), Ring=(31, 36, 17, 1), Pinky=(34, 36, 17, 4), Thumb=(8, -6, 6, 16, 14)),
    "open": P_(Index=(2, 6, 3, 4), Middle=(0, 6, 3, 0), Ring=(2, 7, 3, -3), Pinky=(3, 8, 4, -6), Thumb=(-8, 12, 0, 4, 2)),
    "fist": P_(Index=(76, 100, 52, -5), Middle=(80, 102, 54, -1), Ring=(83, 102, 54, 4), Pinky=(86, 98, 52, 11), Thumb=(34, -24, 34, 34, 44)),
    "grip": P_(Index=(54, 74, 38, -3), Middle=(60, 78, 40, 0), Ring=(64, 80, 40, 3), Pinky=(68, 78, 40, 9), Thumb=(38, -8, 40, 22, 26)),
    "point": P_(Index=(6, 10, 5, 0), Middle=(74, 98, 50, -1), Ring=(80, 100, 52, 4), Pinky=(84, 96, 50, 11), Thumb=(36, -22, 34, 30, 34)),
    "press": P_(Index=(14, 16, 8, 0), Middle=(46, 62, 30, 0), Ring=(56, 70, 34, 2), Pinky=(60, 70, 34, 7), Thumb=(22, -10, 20, 22, 20)),
    "flat": P_(Index=(-6, 6, 3, 2), Middle=(-8, 6, 3, 0), Ring=(-7, 7, 3, -1), Pinky=(-6, 8, 4, -3), Thumb=(-2, 4, 6, 6, 4)),
    "table": P_(Index=(-2, 10, 6, 3), Middle=(-3, 11, 6, 0), Ring=(-2, 12, 7, -2), Pinky=(-1, 12, 7, -5), Thumb=(-12, -30, -10, 6, 8)),                          # G-355: the palm lies on the edge of a table
    "hook": P_(Index=(34, 82, 34, -2), Middle=(36, 86, 36, 0), Ring=(38, 86, 36, 2), Pinky=(40, 82, 34, 6), Thumb=(20, -14, 14, 18, 16)),
    "cup": P_(Index=(24, 24, 14, 5), Middle=(24, 26, 14, 1), Ring=(26, 26, 14, -3), Pinky=(26, 26, 14, -7), Thumb=(18, 12, 26, 10, 10)),
    "claw": P_(Index=(10, 34, 20, 4), Middle=(10, 36, 22, 0), Ring=(12, 36, 22, -3), Pinky=(14, 34, 20, -6), Thumb=(6, 12, 18, 12, 14)),
    "pinch": P_(Index=(48, 46, 22, -2), Middle=(40, 40, 18, 0), Ring=(34, 34, 16, 2), Pinky=(28, 30, 14, 5), Thumb=(30, 4, 38, 16, 18)),
    # G-126, new ones only at the end: the engine counts them. A cigarette between index and middle finger, a lighter in the fist with the
    # thumb just off its wheel (1 cm beside the flame), an open pack between the thumb and two fingertips (its lid lies on the index finger)
    "smoke": P_(Index=(11, 17, 8, -1.78), Middle=(17, 20, 10, 1.07), Ring=(38, 46, 22, 2), Pinky=(46, 48, 24, 5), Thumb=(13, -6, 16, 24, 18)),
    "lighter": P_(Index=(50, 109.38, 56.88, -3), Middle=(56, 112.33, 58.41, -1), Ring=(74, 100, 52, 3), Pinky=(80, 98, 52, 9), Thumb=(-25, -38, 20.8, 20.15, 64)),
    "packHold": P_(Index=(41.81, 36, 14, -3), Middle=(46, 40, 14, 0), Ring=(56, 50, 22, 2), Pinky=(63, 54, 24, 5), Thumb=(25.06, -10.81, -31.19, 2.88, -8)),
    # G-167: closed by hand_grasp_g167.py: round handles by their radius, the flat handle of a machine, one side of a ball by its radius, a wall, the edge of a board, a fan of cards
    "bar1": P_(Index=(66.6, 94.8, 56.5, -3.2), Middle=(80.3, 97.8, 58.3, -0.9), Ring=(78.5, 93.8, 62, 3.3), Pinky=(64.6, 87.9, 52.7, 5.4), Thumb=(-10.4, -4.8, 21.4, 31.7, 24.7)),
    "bar2": P_(Index=(59.7, 78.3, 46.6, -2.5), Middle=(66.1, 82.4, 49, -0.8), Ring=(65.7, 80, 47.4, 2.3), Pinky=(57, 69.8, 41.7, 4.1), Thumb=(-13.1, 2, 29.8, 17.5, 17.8)),
    "bar3": P_(Index=(51.3, 66.9, 39.7, -1.7), Middle=(57.6, 73.1, 43.5, -0.7), Ring=(56.2, 69.8, 41.3, 1.6), Pinky=(49.4, 57.8, 34.4, 2.8), Thumb=(-14.5, 6.8, 30.5, 19.6, 19.7)),
    "bar4": P_(Index=(44.6, 59.3, 35.2, -1), Middle=(51.3, 66.2, 39.3, -0.6), Ring=(49.5, 62.6, 36.9, 1.1), Pinky=(42.5, 51, 30.3, 1.7), Thumb=(-15.8, 11.4, 31.4, 21, 20.8)),
    "bar5": P_(Index=(39.8, 53.7, 31.8, -0.5), Middle=(46.1, 60.6, 36, -0.6), Ring=(44.4, 57.1, 33.6, 0.7), Pinky=(37.9, 46.5, 27.6, 0.9), Thumb=(-20.5, 16.9, 33.3, 24.2, 26.3)),
    "bar6": P_(Index=(34.9, 48.2, 28.5, 0), Middle=(40.6, 54.7, 32.4, -0.5), Ring=(39.1, 51.3, 30.1, 0.3), Pinky=(33.7, 42.3, 25, 0.2), Thumb=(-25.6, 24.4, 46, 24.6, 26.1)),
    "bar7": P_(Index=(31.3, 44.2, 26.1, 0.4), Middle=(36, 49.7, 29.4, -0.5), Ring=(34.8, 46.8, 27.3, -0), Pinky=(31, 39.6, 23.4, -0.3), Thumb=(-32, 25.1, 11.7, -6.7, 0.3)),
    "bar8": P_(Index=(24.3, 36.2, 21.3, 1.1), Middle=(28.1, 41.1, 24.3, -0.4), Ring=(27.3, 38.6, 22.4, -0.6), Pinky=(24, 32.7, 19.2, -1.5), Thumb=(-17.8, -16.6, -17.9, 12.1, 39.7)),
    "stock": P_(Index=(51.1, 66.6, 39.6, -1.6), Middle=(57, 72.4, 43.1, -0.7), Ring=(55.5, 69.1, 40.8, 1.5), Pinky=(50.5, 58.9, 35.1, 3), Thumb=(-6.3, 5.5, 32.5, 19.8, 16.5)),
    "ball1": P_(Index=(52.8, 68.6, 40.7, -1.8), Middle=(48.7, 63.4, 37.7, -0.6), Ring=(46.5, 59.3, 34.9, 0.8), Pinky=(52.7, 61.1, 36.4, 3.4), Thumb=(-19.5, -14.3, 16.1, 58.9, 17.6)),
    "ball2": P_(Index=(39.5, 53.4, 31.6, -0.4), Middle=(37.8, 51.6, 30.6, -0.5), Ring=(35.5, 47.5, 27.8, 0), Pinky=(37.2, 45.8, 27.1, 0.8), Thumb=(-20.9, -11.6, 22.6, 50.1, 18.3)),
    "ball3": P_(Index=(30.4, 43.1, 25.5, 0.5), Middle=(29.4, 42.5, 25.1, -0.4), Ring=(27.4, 38.8, 22.5, -0.6), Pinky=(28, 36.7, 21.6, -0.8), Thumb=(-18.8, -7.1, 26.7, 30.2, 18.9)),
    "ball4": P_(Index=(22.5, 34.1, 20, 1.3), Middle=(21.7, 34.1, 20, -0.3), Ring=(20.4, 31.2, 17.9, -1.1), Pinky=(20.8, 29.6, 17.3, -2), Thumb=(-17.9, -3.2, 29.9, 12.4, 16.1)),
    "wall": P_(Index=(5.6, 14.9, 8.6, 3), Middle=(5, 15.9, 9.1, -0.1), Ring=(5.3, 15.1, 8.1, -2.3), Pinky=(5.9, 14.8, 8.3, -4.5), Thumb=(-20.8, -10.1, 39, -2.9, 8.7)),
    "board1": P_(Index=(3.4, 13.8, 7.6, 2.2), Middle=(3.3, 14.1, 8.1, -0.1), Ring=(3.5, 13.1, 6.9, -2.4), Pinky=(3.6, 12.5, 6.9, -4.9), Thumb=(-15.1, -22.6, 30.6, 65.3, 62.8)),
    "board2": P_(Index=(3.4, 13.8, 7.6, 2.2), Middle=(3.3, 14.1, 8.1, -0.1), Ring=(3.5, 13.1, 6.9, -2.4), Pinky=(3.6, 12.5, 6.9, -4.9), Thumb=(-19.3, 24.1, -8.6, 65.8, 38.2)),
    "cards": P_(Index=(6.6, 16, 9.2, 2.9), Middle=(5.9, 17, 9.8, -0.1), Ring=(6.2, 16, 8.7, -2.2), Pinky=(7.1, 16, 9, -4.3), Thumb=(18.1, 7.3, -32.4, 54.9, 31.2)),
    "knob": P_(Index=(50, 50, 24, -3), Middle=(58.7, 56.8, 27.5, -0.9), Ring=(72, 70, 34, 3), Pinky=(76, 74, 34, 7), Thumb=(2.3, -7.6, 17.6, 20.5, -10.1)),
    # G-353, by hand_neck_g353.py: the left hand on the neck of the bağlama, the fingers a little above the strings and down on them
    "fret": P_(Index=(18.6, 90.6, 45.3, 0), Middle=(20.7, 99.2, 49.6, 0), Ring=(15.2, 92.1, 46, 0), Pinky=(16.6, 64.7, 32.4, 0), Thumb=(34, 22.6, 33.2, 7.9, 3.5)),
    "fretDown": P_(Index=(46.7, 66, 33, 0), Middle=(45.7, 76.4, 38.2, 0), Ring=(42.8, 69.6, 34.8, 0), Pinky=(52, 35, 17.5, 0), Thumb=(34, 22.6, 33.2, 7.9, 3.5)),
}
# Poses that hold one certain thing: where it is in the hand (cigarette: 3 cm above the filter's end; lighter: its origin; pack: the middle of
# its bottom, its origin), its own up (cigarette: from the filter to the tip), its own front; local
HOLDS = {
    "smoke": ((.1748, .0289, -.0241), (.444, -.098, .891), (.896, .024, -.444)),
    "lighter": ((.0987, .0350, -.0234), (0, 1, 0), (-.799, 0, -.602)),
    "packHold": ((.1223, .0009, -.0663), (0, 1, 0), (-1, 0, 0)),
    # G-167: the fourth number is the size (cm): radius of the handle or the ball, thickness of the board
    "bar1": ((0.0847, 0.0, -0.0281), (0.1392, 0.9903, 0.0), (1, 0, 0), 0.8),
    "bar2": ((0.0847, 0.0, -0.0337), (0.1392, 0.9903, 0.0), (1, 0, 0), 1.6),
    "bar3": ((0.0847, 0.0, -0.0392), (0.1392, 0.9903, 0.0), (1, 0, 0), 2.4),
    "bar4": ((0.0847, 0.0, -0.0448), (0.1392, 0.9903, 0.0), (1, 0, 0), 3.2),
    "bar5": ((0.0819, 0.0, -0.0526), (0.1392, 0.9903, 0.0), (1, 0, 0), 4.2),
    "bar6": ((0.0769, 0.0, -0.0667), (0.1392, 0.9903, 0.0), (1, 0, 0), 6),
    "bar7": ((0.0686, 0.0, -0.0901), (0.1392, 0.9903, 0.0), (1, 0, 0), 9),
    "bar8": ((0.0681, 0.0, -0.125), (0.1392, 0.9903, 0.0), (1, 0, 0), 14),
    "stock": ((0.0847, 0.0, -0.0399), (0.1392, 0.9903, 0.0), (1, 0, 0), 0),
    "ball1": ((0.0722, 0.0021, -0.0191), (0.0, 1.0, 0.0), (1, 0, 0), 5),
    "ball2": ((0.0722, 0.0021, -0.0194), (0.0, 1.0, 0.0), (1, 0, 0), 8),
    "ball3": ((0.0722, 0.0021, -0.0215), (0.0, 1.0, 0.0), (1, 0, 0), 12),
    "ball4": ((0.0722, 0.0021, -0.0257), (0.0, 1.0, 0.0), (1, 0, 0), 20),
    "wall": ((0.066, 0.0, -0.0295), (0.0, 1.0, 0.0), (1, 0, 0), 60),
    "board1": ((0.0729, 0.0319, -0.025), (0.0, 1.0, 0.0), (1, 0, 0), 1.4),
    "board2": ((0.0729, 0.0319, -0.025), (0.0, 1.0, 0.0), (1, 0, 0), 6),
    "cards": ((0.1167, 0.0, -0.0326), (0.0, 1.0, 0.0), (1, 0, 0), 0),
    "knob": ((0.1021, 0.0347, -0.0627), (0.0, 1.0, 0.0), (1, 0, 0), 1.05),
    # G-353: the middle of the neck, along it to the pegs, out of the strings
    "fret": ((0.0972, 0.0, -0.0858), (0.0, 1.0, 0.0), (0.5358, 0.0, 0.8443), 0),
    "fretDown": ((0.0972, 0.0, -0.0858), (0.0, 1.0, 0.0), (0.5358, 0.0, 0.8443), 0),
}


class Side:
    """Where a hand sits on the body: s = +1 left, -1 right. wrist: joint in sculpt space."""
    def __init__(self, s, wrist, axis, scale=1.0):
        u = np.array(axis, np.float64)
        u /= np.linalg.norm(u)
        w = np.array([0, 0, 1.]) - u[2] * u
        w /= np.linalg.norm(w)
        v = np.array([0, -1., 0])
        v = v - (v @ u) * u - (v @ w) * w
        v /= np.linalg.norm(v)
        self.s, self.o, self.B, self.k = s, np.array(wrist, np.float64), np.stack([u, v, w], 1), scale

    def local(self, P):
        return ((P - self.o.astype(F)) @ self.B.astype(F)) / F(self.k)

    def world(self, q):
        return np.asarray(q) * self.k @ self.B.T + self.o

    def joint(self, f, i):
        return self.world(R0[f, i][1])

    def matrix(self, M):
        """a local 4x4 (rest -> pose) in sculpt space"""
        T, Ti = np.eye(4), np.eye(4)
        T[:3, :3], T[:3, 3] = self.B * self.k, self.o
        return T @ M @ np.linalg.inv(T)


def sides(J):
    """Both hands on the prisoner's skeleton (J: the kit's joints, sculpt space)."""
    return [Side(1, J["LeftHand"], (1, -.07, -.02), HK), Side(-1, J["RightHand"], (-1, -.07, -.02), HK)]


def set_bones(arm, sd, cx):
    """Moves the finger bones of a V3 armature into the new hand (rest pose): y along the bone, z out of its back."""
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb, off = arm.data.edit_bones, np.array([cx, 0, 0])
    side = "Left" if sd.s > 0 else "Right"
    for f in ALLF:
        for i in range(4):
            b = eb[PRE + "%sHand%s%d" % (side, f, i + 1)]
            b.use_connect = False
            M, q = R0[f, i]
            b.head = Vector(sd.world(q) + off)
            b.tail = Vector(sd.world(R0[f, i + 1][1] if i < 3 else q + M[:, 0] * .02) + off)
            b.align_roll(Vector(sd.B @ M[:, 2]))
    bpy.ops.object.mode_set(mode="OBJECT")


def hold(name):
    """What the hand of a pose holds: (centre, axis towards the thumb, out of the palm), local."""
    if name in HOLDS:
        c, a, o = (np.array(v, np.float64) for v in HOLDS[name][:3])
        a /= np.linalg.norm(a)
        o -= a * (o @ a)
        return c, a, o / np.linalg.norm(o)
    q = fk(POSES[name])
    if name == "pinch":
        (A0, a), (B0, b) = q["Index", 3], q["Thumb", 3]
        a, b = a - A0[:, 2] * RAD["Index"][3] * .8 - A0[:, 0] * .006, b - B0[:, 2] * TH_R[3] * .8 - B0[:, 0] * .006
        out = q["Index", 2][0][:, 0]
        return (a + b) / 2, np.array([0, 1., 0]), out
    if name in ("point", "press"):
        A0, a = q["Index", 3]
        return a, np.array([0, 1., 0]), A0[:, 0]
    if name in ("open", "flat"):
        return np.array([.072, 0, -.023]), np.array([0, 1., 0]), np.array([0, 0, -1.])
    c = {}
    for f in FING:                                                                                 # circle through the inside of the curled finger
        X = np.array([q[f, i][1] - q[f, min(i, 2)][0][:, 2] * RAD[f][i] * (1. if i else 1.3) for i in range(4)])
        X = np.r_[X, [np.array(HAND[f][0]) * (.62, 1, 0) + (0, 0, -.021)]]
        M = np.c_[2 * X[:, [0, 2]], np.ones(5)]
        s = np.linalg.lstsq(M, (X[:, [0, 2]] ** 2).sum(1), rcond=None)[0]
        c[f] = np.array([s[0], X[:, 1].mean(), s[1]])
    ax = c["Index"] - c["Pinky"]
    ax /= np.linalg.norm(ax)
    out = np.array([0, 0, -1.]) + ax[2] * ax
    return (c["Index"] + c["Middle"] + c["Ring"] + c["Pinky"]) / 4, ax, out / np.linalg.norm(out)


def write_inl(path):
    """The finger poses for the first-person hands in the engine (component axes of the body, x left, y forward, z up)."""
    from mathutils import Quaternion
    ue = lambda v, k=1.: "{%.4ff, %.4ff, %.4ff}" % (v[0] * k, -v[1] * k, v[2] * k)
    names = list(POSES)
    o = ["// Written by Tools/Blender/hand_g55.py (inl=...): do not edit by hand.",
         "// Finger: turn of each phalanx against the one before it, from the rest pose, in the axes of the component (x, y, z, w).",
         "// Order: %s, three each. Hold: centre from the wrist joint (cm, rest pose), axis towards the thumb, direction out of the palm; size of the thing (cm), 0 = it has no row." % ", ".join(ALLF),
         "enum class ERYHandPose : uint8 { %s, Count };" % ", ".join(n[0].upper() + n[1:] for n in names),
         "struct FRYHandPoseData { float Finger[15][4]; float HoldCentre[3]; float HoldAxis[3]; float HoldOut[3]; float Size; };",
         "static const FRYHandPoseData GRYHandPoses[2][%d] = { // [0] left, [1] right" % len(names)]
    M = np.diag([1., -1., 1.])
    for sd in (Side(1, (0, 0, 0), (1, -.07, -.02), HK), Side(-1, (0, 0, 0), (-1, -.07, -.02), HK)):
        o.append("\t{")
        for n in names:
            q, fi = fk(POSES[n]), []
            for f in ALLF:
                last = np.eye(3)
                for i in range(3):
                    G = M @ sd.B @ q[f, i][0] @ R0[f, i][0].T @ sd.B.T @ M
                    k = Matrix((last.T @ G).tolist()).to_quaternion()
                    fi.append("{%.5ff, %.5ff, %.5ff, %.5ff}" % (k.x, k.y, k.z, k.w))
                    last = G
            c, a, u = hold(n)
            o.append("\t\t{ { %s }, %s, %s, %s, %.2ff }, // %s" % (", ".join(fi), ue(sd.world(c), 100), ue(sd.B @ a), ue(sd.B @ u), HOLDS[n][3] if len(HOLDS.get(n, ())) > 3 else 0, n))
        o.append("\t},")
    o.append("};")
    open(path, "w", encoding="utf8", newline="\n").write("\n".join(o) + "\n")
    print("wrote", path)


# ------------------------------------------------------------------------------------------------ pictures
def shell(sdf, lo, hi, vox):
    import openvdb
    n = np.ceil((A(*hi) - A(*lo)) / vox).astype(int) + 1
    B = 4
    m = -(-n // B)
    ax = [F(lo[i]) + (np.arange(m[i], dtype=F) * B + (B - 1) / 2) * F(vox) for i in range(3)]
    cd = _batched(sdf, np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3))
    d = np.repeat(np.repeat(np.repeat(cd.reshape(m), B, 0), B, 1), B, 2)
    o = np.arange(B)
    bi = np.stack(np.unravel_index(np.where(np.abs(cd) < vox * B * 1.9)[0], m), 1) * B
    ix = (bi[:, None] + np.stack(np.meshgrid(o, o, o, indexing="ij"), -1).reshape(1, -1, 3)).reshape(-1, 3)
    d[ix[:, 0], ix[:, 1], ix[:, 2]] = _batched(sdf, A(*lo) + ix.astype(F) * F(vox))
    g = openvdb.FloatGrid(1.0)
    g.copyFromArray(d.astype(np.float64))
    v, q = g.convertToQuads(isovalue=0.0)
    return np.asarray(v, F) * F(vox) + A(*lo), np.asarray(q)[:, ::-1]


from character_kit_g50 import _batched  # noqa: E402


def hand_solid(P):
    return smin(hand_local(P), cone(P, (-.075, 0, .002), (-.004, 0, 0), .036, .027), .014)


def pictures(out, clay=False, tile=260):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    V, Q = shell(hand_solid, (-.07, -.085, -.075), (.235, .125, .045), .0009)
    N = grad(hand_solid, V)
    print("hand", len(V), "verts")
    skin_c = np.broadcast_to(hexc("#C4845C"), (len(V), 3)).copy()
    skin_c *= (1 + .10 * (fbm(V, 40, 3, 2) - .5))[:, None]
    col, shine = hand_paint(V, skin_c)
    V1 = V + N * hand_lines(V)[1][:, None]
    W = hand_weights(V)
    mat = bpy.data.materials.new("m")
    mat.use_nodes = True
    nt = mat.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    if not clay:
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "col"
        nt.links.new(at.outputs[0], b.inputs["Base Color"])
        nt.links.new(at.outputs[3], b.inputs["Roughness"])
        b.inputs["Subsurface Weight"].default_value, b.inputs["Subsurface Scale"].default_value = .18, .012
    studio(sc)
    lin = np.where(col <= .04045, col / 12.92, ((np.clip(col, 0, 1) + .055) / 1.055) ** 2.4)
    rgba = np.concatenate([lin, (.52 - .25 * shine)[:, None]], 1).astype(F)
    views = (("back", rx(0, "u")), ("palm", rx(180, "u")), ("side", rx(75, "u")))
    names = list(POSES)
    for i, p in enumerate(names):
        X = V1 if p == "rest" else np.einsum("vb,bij,vj->vi", W, deltas(POSES[p]).astype(F), np.c_[V1, np.ones(len(V1), F)])[:, :3]
        for j, (_, R) in enumerate(views):
            me = bpy.data.meshes.new(p)
            me.from_pydata(((X - A(.075, .01, -.01)) @ (rx(90, "w") @ R).T.astype(F) + A(i * .255, -j * .29, 0)).tolist(), [], Q.tolist())
            me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
            me.attributes.new("col", "FLOAT_COLOR", "POINT").data.foreach_set("color", rgba.ravel())
            me.materials.append(mat)
            sc.collection.objects.link(bpy.data.objects.new(p, me))
    n = len(names)
    for o in [o for o in sc.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    for rot, e, ang in (((35, 25, 0), 3.2, 4), ((50, -55, 0), .9, 30), ((-60, 10, 0), 1.2, 20)):
        l = bpy.data.lights.new("s", "SUN")
        l.energy, l.angle = e, math.radians(ang)
        o = bpy.data.objects.new("s", l)
        o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.type, cam.data.ortho_scale = cam, "ORTHO", .255 * n
    cam.location = (.255 * (n - 1) / 2, -.29, 2)
    sc.render.resolution_x, sc.render.resolution_y = tile * n, int(tile * .29 * 3 / .255)
    sc.cycles.samples = 40
    sc.render.filepath = os.path.join(os.path.abspath(out), "hand_clay.png" if clay else "hand.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    o = dict(x.split("=", 1) for x in a if "=" in x)
    if "inl" in o:
        write_inl(os.path.abspath(o["inl"]))
    if "out" in o:
        pictures(o["out"], "clay" in a)

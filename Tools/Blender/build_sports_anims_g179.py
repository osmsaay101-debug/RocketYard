"""
G-179: the clips of the matches in the yard, on the shared body (arms_g167.Take), 30 frames a second, no root motion.

  Anim_Prisoner_V3_BallDunk    3.6 s  last step, up with the ball in both hands, the slam (.75 s), hangs from the ring (.80 - 1.30), lands (1.60), then the pose (2.25 - 3.35)
  Anim_Prisoner_V3_BallLayup   1.4 s  off the left foot (.25 s), the right hand lets the ball go (.62), lands (1.00)
  Anim_Av_Guard_Whistle        2.0 s  the whistle at the lips (.35 - 1.25), the left hand up: stop (.50 - 1.50)
  Anim_Av_Guard_Card           2.4 s  a card out of the breast pocket, straight up (.70 - 1.90)

The game moves the flying body along its way: the origin is the ground under the feet of the upright standing body, in the air a clip has only the pose.

  blender -b --factory-startup -P Tools/Blender/build_sports_anims_g179.py -- [only=BallDunk,Guard_Card] [pics=<folder>] [write=0] [fat=1] [nums=1]
  nums: the tables the C++ uses (cm: ahead, to his right, up), always measured on SK_Av_Body
"""
import math
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arms_g167 as K  # noqa: E402
import audit_clips_g167 as Q  # noqa: E402
import fix_clips_g167 as F  # noqa: E402
import numpy as np  # noqa: E402
from arms_g167 import A, DOWN, FRONT, SG, UP, Take, ap, blend, curve, ease, rot, tr, unit  # noqa: E402

BALL_R = .12
BOTH = ("Left", "Right")
RING_R, ROD_R = .225, .009                                                                          # the hoop's ring: to the middle of its rod, the rod
HANG = A(0, -.17, 1.660)                                                                            # the front of the ring's rod while he hangs, sculpt space
SHRUG = .42                                                                                         # how much the collar bones go up with the arms
HAND_X = .145                                                                                       # each fist beside the middle


def new(name, frames):
    return Take.new(name, frames + 1, False)


def keys(k, *q):
    """[(frame, value)] -> smooth over the clip"""
    n = k.n - 1
    return curve([(f / n, v if np.ndim(v) else float(v)) for f, v in q], k.u)


def span(k, a, b):
    """0 before frame a, 1 after frame b"""
    return ease((np.arange(k.n) - a) / max(b - a, 1e-6))


def frames(k, *q):
    return [(min(f / (k.n - 1), 1.), p) for f, p in q]


def first(name):
    """Frame 0 of a clip: what the others end in"""
    k = Take(Q.read_clip(name, Take.B), name)
    return k.clip().turn[0], k.p("Hips")[0], {s: (k.p(s + "Foot")[0], k.D(s + "Foot")[0]) for s in BOTH}


def to_first(k, idle, w, lift=0.):
    """Everything goes over into the first frame of an idle clip by w; the feet step there on the ground"""
    turn, hips, feet = idle
    c = k.clip()
    was = {s: (k.p(s + "Foot"), k.D(s + "Foot")) for s in BOTH}
    c.turn = np.where((w >= 1)[:, None, None, None], turn, blend(c.turn, np.broadcast_to(turn, c.turn.shape), np.broadcast_to(w[:, None], c.turn.shape[:2])))
    c.hips = c.hips + (hips - c.hips) * w[:, None]
    k.G = k.B.fk(c)
    for i, s in enumerate(BOTH):
        v = np.clip(w * 1.5 - .5 * i, 0, 1)                                                         # one foot after the other
        at = was[s][0] + (feet[s][0] - was[s][0]) * v[:, None] + UP * (lift * 4 * v * (1 - v))[:, None]
        out = blend(np.eye(3), was[s][1], np.full(k.n, .8))
        go = (w > 0) & (w < 1)
        if go.any():
            keep = k.G.copy()
            k.foot(s, at, blend(was[s][1], np.broadcast_to(feet[s][1], (k.n, 3, 3)), v), ap(out, FRONT))
            k.G[~go] = keep[~go]


# ================================================================================================ legs
def swinging(k, side, thigh, knee, point, out=4.):
    """A leg in the air: thigh = degrees ahead of straight down, knee = how far it is bent, point = the toes stretched -> (ankle, turn of the foot, the way of the knee)"""
    J, sg = k.B.J, SG[side]
    a, b = (np.linalg.norm(J[side + p] - J[side + q]) for p, q in (("Leg", "UpLeg"), ("Foot", "Leg")))
    t, s = np.radians(thigh), np.radians(thigh - knee)
    o = np.radians(out)
    way = lambda q: np.stack([sg * np.sin(o) + 0 * q, -np.sin(q) * np.cos(o), -np.cos(q) * np.cos(o)], 1)
    S = k.p(side + "UpLeg")
    m = np.radians(thigh + 90. - knee * .5)
    return S + a * way(t) + b * way(s), rot("x", -(thigh - knee) + point), np.stack([sg * np.sin(o) + 0 * m, -np.sin(m), -np.cos(m)], 1)


def leg(k, side, ground, air, w):
    """ground: (ankle, turn, knee), air: the same from `swinging`, w: 1 = on the ground"""
    at = air[0] + (ground[0] - air[0]) * w[:, None]
    k.foot(side, at, blend(air[1], ground[1], w), unit(air[2] + (ground[2] - air[2]) * w[:, None]))


def on_ground(k, side, y, pitch, out, wide=0.):
    """The boot on the ground: y = how far behind its rest it stands, pitch = up on the toes (degrees)"""
    J, sg = k.B.J, SG[side]
    ar = lambda v: np.broadcast_to(np.asarray(v, float), (k.n,))
    y, pitch, out, wide = map(ar, (y, pitch, out, wide))
    toe = A(0, -.225, -.045)                                                                        # from the ankle to the ball of the foot
    Dz = rot("z", sg * out)
    D = Dz @ rot("x", pitch)
    flat = J[side + "Foot"] + np.stack([sg * wide, y, 0 * y], 1)
    return flat + ap(Dz, toe) - ap(D, toe), D, ap(rot("z", sg * out * .8), FRONT)


# ================================================================================================ the ball
def at_ball(k, side, centre, n, fingers, what="ball3", r=BALL_R):
    """-> (wrist, turn) of the hand that lies on the ball; n: from the ball's middle to the palm, fingers: where they point"""
    sd = k.sides[0 if side == "Left" else 1]
    c = sd.world(np.asarray(K.H.HOLDS[what][0])) - k.B.J[side + "Hand"]
    n = unit(np.asarray(n, float))
    D = Take.aim(side, unit(np.asarray(fingers, float)), -n)
    n = ap(D, UP)                                                                                   # square to the fingers
    return centre + n * r - ap(D, c), D


def ring_hand(k, side, at=None):
    """The fist on the ring's rod: thumbs to the middle, the knuckles away from him"""
    sg = SG[side]
    a = math.asin(HAND_X / RING_R)
    at = HANG + A(sg * HAND_X, -RING_R * (1 - math.cos(a)), 0)
    axis = A(-sg * math.cos(a), math.sin(a), 0)
    W, D = k.closed(side, at, axis, unit(A(sg * .10, -.35, 1.)), "bar1")
    return W, D, at


POSE_ARM = dict(u=(1., .14, .07), f=(-.20, .16, .97), h=(-.56, .12, .82), p=(-.84, .06, -.52))
PUMP_ARM = dict(u=(1., .13, .17), f=(-.24, .17, .95), h=(-.70, .13, .70), p=(-.72, .08, -.66))
UP_ARM = dict(u=(.55, .35, .80), f=(.10, .30, .95), p=(-.4, .8, -.2))


def dunk(name):
    k = new(name, 108)
    f = np.arange(k.n, dtype=float)
    idle = first("Idle")
    J = k.B.J
    low = keys(k, (0, -.080), (5, -.135), (9, .010), (13, 0), (44, 0), (48, -.090), (51.5, -.205), (56, -.120), (61, -.025), (67, -.018), (108, -.018))
    back = keys(k, (0, 0), (5, .05), (9, 0), (24, 0), (29, -.075), (35, .055), (40, 0), (45, 0), (51.5, .075), (60, .005), (108, .005))
    k.move(J["Hips"] + np.stack([0 * low, back, low], 1) - k.p("Hips"))
    k.face("Hips", rot("z", keys(k, (0, -6), (5, -18), (12, 0), (108, 0))) @ rot("x", keys(k, (0, 10), (5, 18), (9, 5), (14, -5), (19, -8), (22.5, 10), (25, 4), (29, -16), (35, 9), (40, 2), (45, 5), (48, 16), (51.5, 27), (60, 4), (67, -2), (108, -2))))
    pump = np.exp(-((f - 77) / 3.) ** 2) + np.exp(-((f - 89) / 3.) ** 2)
    nod = np.exp(-((f - 83) / 3.2) ** 2)
    yaw = keys(k, (0, -10), (5, -26), (9, -14), (15, 0), (108, 0))
    chest = rot("z", yaw) @ rot("x", keys(k, (0, 17), (5, 30), (9, 10), (14, -8), (19, -13), (22.5, 17), (25, 2), (29, -18), (35, 2), (40, 0), (45, 8), (48, 24), (51.5, 35), (60, 6), (67.5, -10), (108, -10)) - 2.5 * pump)
    head = rot("z", yaw * .3) @ rot("x", keys(k, (0, -4), (5, -8), (10, -20), (16, -24), (20, -21), (22.5, -13), (26, -9), (30, -8), (35, -1), (40, 6), (48, 12), (51.5, 12), (60, 0), (67.5, -8), (108, -8)) + 9. * nod - 1.5 * pump)
    k.spine(chest, head)

    # while he hangs the ring stays where it is: the body is as high as its long arms let it
    rim = {s: ring_hand(k, s) for s in BOTH}
    dz = np.zeros(k.n)
    for s in BOTH:
        k.clavicle(s, np.broadcast_to(rim[s][0], (k.n, 3)), k=SHRUG)
        d = rim[s][0] - k.p(s + "Arm")
        L = .985 * (np.linalg.norm(J[s + "ForeArm"] - J[s + "Arm"]) + np.linalg.norm(J[s + "Hand"] - J[s + "ForeArm"]))
        dz += .5 * (d[:, 2] - np.sqrt(np.maximum(L * L - d[:, 0] ** 2 - d[:, 1] ** 2, 0)))
    hang = span(k, 21, 24) * (1 - span(k, 39, 45))
    print("   the body goes %.3f .. %.3f m up while he hangs" % (dz[24:40].min(), dz[24:40].max()))
    i = np.clip(np.arange(k.n), 24, 39)
    k.move(UP * (dz[i] * hang)[:, None])

    step = 1 - span(k, 9, 12.5) + span(k, 45.5, 48)
    air = swinging(k, "Left", keys(k, (0, 0), (9, -14), (13, -16), (18, 0), (22.5, 14), (25, 20), (29, 54), (35, -16), (40, 4), (45, 14), (48, 24)), keys(k, (0, 10), (9, 14), (13, 28), (18, 60), (22.5, 72), (25, 52), (29, 46), (35, 44), (40, 26), (45, 24), (48, 40)), keys(k, (0, 10), (12, 34), (40, 26), (47, 4)))
    leg(k, "Left", on_ground(k, "Left", keys(k, (0, -.15), (9, .13), (12, .13), (45, -.02), (108, -.02)), keys(k, (0, -8), (3, 0), (5, 6), (9, 38), (13, 45), (45, 10), (48, 0), (108, 0)), 16, keys(k, (0, -.02), (45, .03), (108, .085))), air, np.clip(step, 0, 1))
    step = 1 - span(k, 0, 4) + span(k, 45.5, 48)
    air = swinging(k, "Right", keys(k, (0, -24), (4, 4), (10, 74), (17, 82), (22.5, 40), (25, 22), (29, 46), (35, -24), (40, -2), (45, 12), (48, 24)), keys(k, (0, 40), (4, 84), (10, 104), (17, 106), (22.5, 78), (25, 60), (29, 52), (35, 40), (40, 30), (45, 24), (48, 40)), keys(k, (0, 30), (12, 20), (40, 26), (47, 4)))
    leg(k, "Right", on_ground(k, "Right", keys(k, (0, .27), (6, .20), (45, -.01), (108, -.01)), keys(k, (0, 45), (6, 45), (45, 10), (48, 0), (108, 0)), 16, keys(k, (0, -.02), (45, .03), (108, .085))), air, np.clip(step, 0, 1))

    # the ball in both hands, then the ring
    C = keys(k, (0, (-.03, -.36, .83)), (3, (-.17, -.36, .72)), (5.5, (-.29, -.28, .68)), (9, (-.18, -.44, .96)), (12, (-.06, -.44, 1.28)), (15, (0, -.29, 1.52)), (18, (0, -.145, 1.655)), (20, (0, -.145, 1.655)), (22.3, (0, -.375, 1.53)), (24, (0, -.39, 1.37)))
    k.ball = C
    turn = rot("z", keys(k, (0, -12), (5.5, -48), (9, -26), (13, 0), (108, 0)))
    n = keys(k, (0, (.95, .10, -.28)), (5.5, (.95, .15, -.05)), (12, (.95, .20, -.25)), (15, (.86, .30, -.42)), (20, (.82, .28, -.52)), (22.3, (.88, .46, .05)), (24, (.88, .46, .05)))
    fi = keys(k, (0, (-.05, -1, -.10)), (5.5, (-.05, -.85, -.50)), (9, (0, -.95, .25)), (12, (-.05, -.70, .72)), (19, (-.10, -.12, 1)), (22.5, (-.10, -.93, .36)), (24, (-.10, -.98, -.10)))
    grab = span(k, 22.2, 24)
    k.fists = rim
    over = {}
    for s in BOTH:
        m = A(SG[s], 1, 1)
        W, D = at_ball(k, s, C, ap(turn, n * m), ap(turn, fi * m))
        W = W + (rim[s][0] - W) * grab[:, None] + A(0, .02, .03) * (4 * grab * (1 - grab))[:, None]
        D = blend(D, np.broadcast_to(rim[s][1], D.shape), grab)
        k.clavicle(s, W, k=SHRUG)
        k.arm(s, W, D, pole=(1.0 * SG[s], .15, -.35), sigma=1.2, clav=False)
        over[s] = k.keep(s)
    # down with him, up again, the pose
    P = lambda q, **o: dict(q, **o)
    for s in BOTH:
        d = .4 * (s == "Left")
        k.limb(s, frames(k, (0, UP_ARM), (41, UP_ARM), (45 + d, dict(u=(.85, .45, .05), f=(.50, .75, .45), p=(-.3, .3, -.9))), (48.5 + d, dict(u=(.80, .30, -.55), f=(.45, .92, -.10), p=(-.35, 0, -1))), (52 + d, dict(u=(.62, .10, -.90), f=(.35, .95, -.35), p=(-.6, 0, -.8))),
                          (58 + d, dict(u=(.45, -.10, -.95), f=(.40, .55, -.75), p=(-.9, 0, -.4))), (62.5 + d, dict(u=(.92, .20, -.35), f=(.62, .55, .50), p=(-.5, .3, -.8))), (67.5, POSE_ARM), (73, POSE_ARM), (77, PUMP_ARM), (81, POSE_ARM), (85, POSE_ARM), (89, PUMP_ARM), (93, POSE_ARM), (108, POSE_ARM)),
               follow=.8, back=keys(k, (0, 0), (58, 2), (67, 10), (108, 10)), sigma=1.5)
        k.mix(s, over[s], span(k, 39.5, 44.5))
    for s in BOTH:
        k.hand(s, frames(k, (0, "ball3"), (22, "ball3"), (22.9, "open*.6+ball3"), (24, "bar1"), (39, "bar1"), (41, "open*.6+relaxed"), (50, "open*.5+relaxed"), (60, "fist*.4+relaxed"), (65, "fist"), (99, "fist"), (106, "loose"), (108, "loose")))
    to_first(k, idle, span(k, 100, 108), .025)
    return k


def layup(name):
    k = new(name, 42)
    idle = first("Idle")
    J = k.B.J
    low = keys(k, (0, -.080), (4, -.105), (7.5, .010), (12, 0), (27, 0), (30, -.070), (33.5, -.140), (38, -.05), (42, -.012))
    k.move(J["Hips"] + np.stack([0 * low, keys(k, (0, 0), (28, 0), (33.5, .045), (42, 0)), low], 1) - k.p("Hips"))
    k.face("Hips", rot("z", keys(k, (0, -14), (4, -14), (12, 8), (19, 12), (28, 0), (42, 0))) @ rot("y", keys(k, (0, 0), (8, 0), (18, 5), (28, 0), (42, 0))) @ rot("x", keys(k, (0, 8), (4, 11), (8, 4), (18, -4), (28, 4), (33.5, 15), (42, 1))))
    chest = rot("z", keys(k, (0, -20), (4, -20), (12, 10), (18.6, 24), (23, 18), (30, 0), (42, 0))) @ rot("y", keys(k, (0, 0), (8, 0), (18.6, 11), (23, 8), (30, 0), (42, 0))) @ rot("x", keys(k, (0, 14), (4, 19), (8, 6), (18, -7), (28, 6), (33.5, 20), (42, -5)))
    head = rot("z", keys(k, (0, -4), (18, 4), (42, 0))) @ rot("x", keys(k, (0, -4), (8, -18), (19, -24), (28, 0), (33.5, 8), (42, 0)))
    k.spine(chest, head)
    air = swinging(k, "Left", keys(k, (0, 0), (8, -14), (13, -18), (19, -10), (27, 6), (30, 16)), keys(k, (0, 10), (8, 12), (13, 24), (19, 38), (27, 16), (30, 30)), keys(k, (0, 10), (12, 36), (24, 26), (29, 4)))
    leg(k, "Left", on_ground(k, "Left", keys(k, (0, -.15), (7.5, .13), (11, .13), (28, -.03), (42, .01)), keys(k, (0, -6), (3, 0), (4.5, 6), (7.5, 38), (11, 45), (27, 10), (30, 0), (42, 0)), 13), air, np.clip(1 - span(k, 7.5, 11) + span(k, 27.5, 30), 0, 1))
    air = swinging(k, "Right", keys(k, (0, -24), (3, 4), (8.5, 76), (18, 80), (23, 52), (27, 12), (30, 16)), keys(k, (0, 40), (3, 84), (8.5, 104), (18, 98), (23, 66), (27, 20), (30, 30)), keys(k, (0, 30), (12, 16), (24, 26), (29, 4)))
    leg(k, "Right", on_ground(k, "Right", keys(k, (0, .27), (6, .20), (28, -.04), (42, -.045)), keys(k, (0, 45), (6, 45), (27, 10), (30, 0), (42, 0)), 18), air, np.clip(1 - span(k, 0, 3.5) + span(k, 27.5, 30), 0, 1))

    C = keys(k, (0, (-.24, -.35, .70)), (3.5, (-.25, -.37, .76)), (7.5, (-.22, -.44, 1.04)), (11, (-.20, -.42, 1.34)), (15, (-.18, -.33, 1.63)), (18.6, (-.16, -.36, 1.775)))
    k.ball = C
    # right: from behind the ball to under and behind it
    n = keys(k, (0, (-.62, .75, .10)), (4, (-.55, .82, -.10)), (8, (-.30, .90, -.30)), (13, (-.12, .85, -.52)), (18.6, (-.02, .86, -.50)))
    fi = keys(k, (0, (.10, -.60, -.75)), (4, (.05, -.45, -.20)), (8, (0, -.25, 1)), (13, (0, .15, 1)), (18.6, (0, .45, .90)))
    fi[:8] = keys(k, (0, (-.50, -.50, -.45)), (3, (-.45, -.55, .20)), (8, (0, -.25, 1)))[:8]
    W, D = at_ball(k, "Right", C, n, fi)
    e = span(k, 18.6, 21.5)                                                                         # lets go: the wrist goes on after the ball
    W = W + A(0, -.035, .005) * e[:, None]
    D = blend(D, np.broadcast_to(Take.aim("Right", A(0, -.75, .60), A(0, -.6, -.8)), D.shape), e)
    k.arm("Right", W, D, pole=(-.75, -.10, -.80), sigma=1.2)
    was = k.keep("Right")
    n = keys(k, (0, (.72, -.62, .15)), (4, (.80, -.50, .15)), (8, (.95, -.05, .10)), (12, (1, .1, .1)))
    fi = keys(k, (0, (-.62, -.75, -.20)), (4, (-.45, -.85, .20)), (8, (-.10, -.85, .55)), (12, (0, -.70, .75)))
    W, D = at_ball(k, "Left", C, n, fi)
    j = np.minimum(np.arange(k.n), 11)
    k.arm("Left", W[j], D[j], pole=(.8, .1, -.7), sigma=1.2)
    left = k.keep("Left")
    DOWN_ = [(27, dict(u=(.70, .30, -.55), f=(.40, .90, .05), p=(-.35, 0, -1))), (31, dict(u=(.68, .22, -.75), f=(.36, .95, -.25), p=(-.5, 0, -.85))), (36, dict(u=(.36, .02, -1), f=(.22, .65, -.75), p=(-.9, 0, -.3))), (42, dict(u=(.17, -.18, -.97), f=(-.12, .32, -.94), p=(-.97, .05, .12)))]
    k.limb("Right", frames(k, (0, UP_ARM), (22, dict(u=(.30, .60, .70), f=(.10, .60, .75), p=(-.3, .1, -.9))), *DOWN_), follow=.8, sigma=1.5)
    k.mix("Right", was, span(k, 20.5, 27))
    k.limb("Left", frames(k, (0, dict(u=(.75, .55, -.35), f=(.25, .90, .30), p=(-.7, 0, -.6))), (12, dict(u=(.80, .55, -.30), f=(.20, .90, .35), p=(-.7, 0, -.6))), (18.6, dict(u=(.90, .30, -.45), f=(.45, .85, .20), p=(-.5, 0, -.85))), *DOWN_), follow=.8, sigma=1.5)
    k.mix("Left", left, span(k, 9.5, 14.5))
    k.hand("Right", frames(k, (0, "ball3"), (18.2, "ball3"), (20, "open*.6+relaxed"), (24, "relaxed"), (33, "open*.4+relaxed"), (42, "loose")))
    k.hand("Left", frames(k, (0, "ball3"), (10, "ball3"), (13, "open*.6+ball3"), (20, "open*.5+relaxed"), (33, "open*.4+relaxed"), (42, "loose")))
    to_first(k, idle, span(k, 33, 42), .0)
    return k


# ================================================================================================ the guard
def guard(name, n):
    """n frames of the first frame of Guard_Idle"""
    turn, hips, _ = first("Guard_Idle")
    return Take(Q.Clip(np.repeat(turn[None], n + 1, 0), np.repeat(hips[None], n + 1, 0), False, name), name)


def lean(k, chest, head):
    k.spine(chest @ k.D("Spine2"), head @ k.D("Head"))


def on_hips(k, w):
    """The fists stay on the hips while the trunk leans by w"""
    q = guard(k.name, k.n - 1)
    for s in BOTH:
        was = k.keep(s)
        k.arm(s, q.p(s + "Hand"), q.D(s + "Hand"), pole=(SG[s], .5, -.1), clav=False, quiet=True)
        k.mix(s, was, np.clip(w * 3, 0, 1))


def pinched(k, at, fingers, palm):
    """-> (wrist, turn) of the right hand that has something at `at` between thumb and index"""
    c, _, _ = k.holding("Right", "pinch")
    D = Take.aim("Right", fingers, palm)
    return at - ap(D, c), D


MOUTH = A(-.004, -.150, 1.281)                                                                      # between the lips, goes with the head
WHISTLE = .036                                                                                      # from the lips to where thumb and index hold it


def whistle(name):
    k = guard(name, 60)
    f = np.arange(k.n, dtype=float)
    a, stop = F.hump(f, 0, 10.5, 37.5, 52), F.hump(f, 5, 15, 45, 58)
    blow = F.hump(f, 11.5, 14, 33, 36)
    lean(k, rot("z", -3 * stop) @ rot("y", -2 * stop) @ rot("x", -2.5 * blow + 2 * a), rot("x", 1.5 * a - 2 * blow) @ rot("z", 2 * stop))
    on_hips(k, np.maximum(a, stop))
    H_ = k.D("Head")
    W, D = pinched(k, k.on("Head", MOUTH + A(-.006, -WHISTLE, -.006)), ap(H_, unit(A(.52, .08, .85))), ap(H_, unit(A(.40, .85, -.40))))
    k.hand("Right", k.seconds((0, "belt"), (.18, "pinch"), (1.45, "pinch"), (1.8, "belt"), (2., "belt")))
    k.act("Right", W, D, a, clear=("body",), pole=(-.85, .05, -.60), bow=(-.05, -.07, 0))
    T = k.D("Spine2")
    S = k.on("Spine2", k.B.J["LeftArm"])
    W, D = S + ap(T, A(.030, -.030, .530)), Take.aim("Left", A(.02, -.04, 1), A(.0, -1, 0))
    k.hand("Left", k.seconds((0, "belt"), (.35, "flat"), (1.5, "flat"), (1.9, "belt"), (2., "belt")))
    k.act("Left", W, D, stop, clear=("body", "head"), pole=(1., .15, -.2), bow=(.16, -.10, 0))
    to_first(k, first("Guard_Idle"), span(k, 55, 60))
    return k


POCKET = A(.095, -.175, 1.050)                                                                      # over the breast pocket on his left


def card(name):
    k = guard(name, 72)
    f = np.arange(k.n, dtype=float)
    dip, high = F.hump(f, 0, 8, 11, 20), F.hump(f, 10.5, 21, 57, 71)
    lean(k, rot("z", 5 * dip - 3 * high) @ rot("y", 2.5 * high) @ rot("x", 2 * dip - 3 * high), rot("z", 6 * dip) @ rot("x", 9 * dip - 2 * high))
    on_hips(k, np.maximum(dip, high))
    T = k.D("Spine2")
    S = k.on("Spine2", k.B.J["RightArm"])
    way = keys(k, (0, (.85, .22, -.30)), (10.5, (.85, .22, -.30)), (15.5, (.45, -.30, .80)), (21, (.03, -.06, 1)), (57, (.03, -.06, 1)), (63, (-.10, -.75, .60)), (72, (-.10, -.80, .0)))
    palm = keys(k, (0, (-.10, 1, .15)), (10.5, (-.10, 1, .15)), (15.5, (.80, .55, -.10)), (21, (.30, -1, 0)), (57, (.30, -1, 0)), (63, (.85, -.10, -.30)), (72, (.8, .2, -.4)))
    pock = pinched(k, k.on("Spine2", POCKET), ap(T, unit(way)), ap(T, unit(palm)))
    at = keys(k, (0, (.0, .0, .0)), (10.5, (.0, .0, .0)), (15.5, (-.06, -.33, .13)), (21, (-.045, -.045, .515)), (57, (-.045, -.045, .515)), (63, (-.24, -.30, .06)), (72, (-.24, -.30, -.10)))
    out = span(k, 10.5, 15.5)
    W, D = pock[0] + (S + ap(T, at) - pock[0]) * out[:, None], pock[1]
    k.hand("Right", k.seconds((0, "belt"), (.20, "flat*.4+pinch"), (.32, "pinch"), (2.05, "pinch"), (2.3, "belt"), (2.4, "belt")))
    w = F.hump(f, 0, 8, 60, 71)
    k.act("Right", W, D, w, clear=("body", "head"), pole=(-1., .15, -.35), bow=(-.10, -.12, 0))
    to_first(k, first("Guard_Idle"), span(k, 66, 72))
    return k


CLIPS = {"BallDunk": dunk, "BallLayup": layup, "Guard_Whistle": whistle, "Guard_Card": card}
SHOW = {"BallDunk": ([0, 5, 9, 12, 15, 18, 21, 23, 25], [29, 35, 40, 45, 48, 52, 58, 63, 67], [70, 77, 83, 89, 95, 100, 103, 106, 108]), "BallLayup": ([0, 4, 7, 11, 15, 19, 22], [25, 28, 30, 33, 36, 39, 42]),
        "Guard_Whistle": ([0, 5, 9, 12, 20, 30], [38, 43, 48, 52, 56, 60]), "Guard_Card": ([0, 5, 10, 13, 17, 24], [40, 57, 61, 65, 68, 72])}


# ================================================================================================ numbers and pictures
out3 = lambda p: "(%6.1f, %6.1f, %6.1f)" % (-100 * p[1], -100 * p[0], 100 * p[2])                    # ahead, right, up


def nums(k):
    B = k.B
    palms = {s: k.palm(s, .030, .70)[0] for s in BOTH}
    shoes = np.where(B.part == 3)[0]
    low = [100 * B.skin(k.G[f], shoes)[:, 2].min() for f in range(k.n)]
    if k.name == "BallDunk":
        for f in (0, 5, 9, 15, 20, 22, 24, 30, 39):
            print("NUM palms f%02d %s" % (f, out3((palms["Left"][f] + palms["Right"][f]) / 2)))
        held = {s: k.fist(s, "bar1")[0] for s in BOTH}
        for s in BOTH:
            d = 100 * np.linalg.norm(held[s][24:40] - k.fists[s][2], axis=1)
            print("NUM hang %s fist on the rod %s, off by up to %.2f cm" % (s, out3(k.fists[s][2]), d.max()))
        print("NUM hang front of the ring %s, middle of the ring %s" % (out3(HANG), out3(HANG + A(0, -RING_R, 0))))
        for f in range(24, 49, 3):
            print("NUM feet f%02d lowest %.1f" % (f, low[f]))
        last = 24
    elif k.name == "BallLayup":
        last = 18
        print("NUM release f18.6 ball %s, f19 %s, right palm f19 %s" % (out3(k.ball[18] + (k.ball[19] - k.ball[18]) * .6), out3(k.ball[19]), out3(palms["Right"][19])))
        for f in range(9, 31, 3):
            print("NUM feet f%02d lowest %.1f" % (f, low[f]))
    else:
        for f in (15, 30, 40, 50):
            print("NUM %s f%02d right palm %s, pinch %s, mouth %s" % (k.name, f, out3(palms["Right"][f]), out3(k.held("Right", "pinch")[0][f]), out3(k.on("Head", MOUTH)[f])))
        for s in BOTH:
            p = k.p(s + "Foot")
            print("NUM %s %s foot moves %.2f cm" % (k.name, s, 100 * np.ptp(p, 0).max()))
        return
    for f in range(0, last + 1, 3):
        print("NUM ball f%02d %s" % (f, out3(k.ball[f])))
    head, body = ("head", "body")
    for f in range(0, last - 1, 2):
        c = k.ball[f]
        gap = {q: 100 * (Take.signed(B.tree(k.G[f], q), [c.tolist()], 1.)[0] - BALL_R) for q in (head, body, "legs")}
        hand = {s[0]: 100 * (np.linalg.norm(B.skin(k.G[f], np.where(B.W[:, B.kids[B.ix[s + "Hand"]]].sum(1) > .6)[0]) - c, axis=1).min() - BALL_R) for s in BOTH}
        print("GAP ball f%02d to %s, hands %s" % (f, " ".join("%s %.1f" % q for q in gap.items()), " ".join("%s %.1f" % q for q in hand.items())))


def picture(k, folder, tag="", B=None, G=None):
    """Two angles; the ball and the ring as they are in the clip"""
    import bpy
    B, G = B or k.B, k.G if G is None else G
    for r, fr in enumerate(SHOW[k.name]):
        turn = (0, 62) if not k.name.startswith("Guard") else (0, 40)
        high, step = 2.05, 1.12

        def add():                                                                                  # draw() puts everybody over his hips: the things go with them
            sc = bpy.context.scene
            for line, a in enumerate(turn):
                z = (len(turn) - 1 - line) * high
                M = rot("z", a)
                for i, f in enumerate(fr):
                    mid = G[f][B.ix["Hips"], :3, 3] * A(1, 1, 0)
                    put = lambda p: M @ (p - mid) + A((i + .5) * step, 0, z)
                    if hasattr(k, "ball") and f <= (24 if k.name == "BallDunk" else 19):
                        bpy.ops.mesh.primitive_uv_sphere_add(radius=BALL_R, location=put(k.ball[f]), segments=24, ring_count=16)
                        bpy.context.object.color = (.85, .38, .08, 1)
                    if k.name == "BallDunk" and 23 <= f <= 40:
                        bpy.ops.mesh.primitive_torus_add(major_radius=RING_R, minor_radius=ROD_R, location=put(HANG + A(0, -RING_R, 0)))
                        bpy.context.object.color = (.8, .1, .05, 1)
        real = Q.bpy
        Q.bpy = types.SimpleNamespace(context=bpy.context, data=bpy.data, ops=types.SimpleNamespace(render=types.SimpleNamespace(render=lambda **o: (add(), bpy.ops.render.render(**o)))))
        try:
            Q.draw(B, [("%s %s  %s" % (k.name, tag, " ".join(map(str, fr))), [G[f] for f in fr])], os.path.join(folder, "%s%s_%d.jpg" % (k.name, tag, r)), step=step, high=high, turn=turn, px=250, low=.0)
        finally:
            Q.bpy = real


def main():
    O = Q.options()
    K.LAG = {q: v * .35 for q, v in K.LAG.items()}                                                 # the little finger comes at most .06 s after the others
    B, write = F.begin(O.get("write", "1") != "0")
    want = O["only"].split(",") if "only" in O else list(CLIPS)
    rad = Q.finger_radii()
    fat = Q.Body(shapes=dict(Fat=1., Belly=1.)) if "fat" in O else None
    later = []
    for c in want:
        k = CLIPS[c](c)
        for n in k.note:
            print("   ", c, n)
        out, cv = Q.audit(B, Take.arms, k.clip(), 1, rad, True)
        print(Q.line(c, out), flush=True)
        for q in ("body", "head", "legs", "arm", "upper"):
            for s in BOTH:
                bad = [f for f in range(k.n) if cv[q][s][f] > 1.]
                if bad:
                    print("    %s %s: %s" % (q, s, " ".join("%d:%.1f" % (f, cv[q][s][f]) for f in bad[::3 if q != "upper" else 12])))
        if "nums" in O:
            nums(k)
        if write:
            write(k)
        later.append((k,))
        if fat:
            G = K.off_body(B, k.G, fat=1., belly=1.)
            print("FAT", Q.line(c, Q.audit(fat, Q.Arms(fat), fat.clip_of(G, name=c), 2, rad)), flush=True)
            later.append((k, "_fat", fat, G))
    if "pics" in O:                                                                                 # last: the pictures empty the scene
        for q in later:
            picture(q[0], O["pics"], *q[1:])
    print("DONE")


if __name__ == "__main__":
    main()

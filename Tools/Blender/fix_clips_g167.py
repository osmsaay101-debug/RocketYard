"""
G-167: new arms and hands, and where it was needed a new trunk, for every clip of the shared body: 83 of the prisoners, 10 of the guards, 13 of the traders.

  blender -b --factory-startup -P Tools/Blender/fix_clips_g167.py -- [only=Run,Walk] [pics=<folder>] [write=0]

It always starts from the clips as they were before G-167 (commit SOURCE, copies in Saved/G167), so it can be run again and again. Length, name and the hips and legs of the walks stay.
How a clip is made is written in RECIPES at the end: what the hands do, the rest is worked out by arms_g167.py. Measured with audit_clips_g167.py.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_clips_g167 as Q  # noqa: E402
import arms_g167 as K  # noqa: E402
import numpy as np  # noqa: E402
from arms_g167 import A, BACK, DOWN, FRONT, SG, TAU, UP, Take, ap, blend, curve, ease, rot, soft, soft_rot, swing, tr, turn2, turns, unit, wave  # noqa: E402

SOURCE = "d6f92214"
BOTH = ("Left", "Right")
RECIPES = {}


def recipe(*names):
    def f(fn):
        for n in names:
            RECIPES[n] = fn
        return fn
    return f


def old(name):
    return Q.read_clip(name, Take.B, SOURCE)


def take(name):
    return Take(old(name), name)


# ================================================================================================ standing
def stand(k, shift=.016, tilt=4., low=.010, chest=-6., wide=0.):
    """Weight on his left leg, chest up, feet turned out, the right one a little ahead. All numbers may be arrays."""
    J, n = Take.B.J, k.n
    ar = lambda v: np.broadcast_to(np.asarray(v, float), (n,))
    shift, tilt, low = ar(shift), ar(tilt), ar(low)
    d = np.stack([shift, np.zeros(n), -low], 1)
    k.move(J["Hips"] + d - k.p("Hips"))
    k.face("Hips", rot("y", -tilt) @ rot("x", 1.5))
    for s, out, ahead in (("Left", 14, .010), ("Right", 20, -.045)):
        a = J[s + "Foot"] + A(SG[s] * (.004 + wide), ahead, 0)
        k.foot(s, a, rot("z", SG[s] * out), rot("z", SG[s] * out * .8) @ FRONT)


@recipe("Idle")
def idle(name, right="loose"):
    """Breathes three times, shifts his weight a little, looks to his left, down, to his right. The short clips for things in the hand: one breath, nothing else."""
    k = Take.new(name, len(old(name)), True)
    u = k.u
    long_ = k.t[-1] > 6
    b = 3 if long_ else 1
    look = lambda a, b: ease((u - a) / .07) * ease((b - u) / .07) * long_
    l1, l2, l3 = look(.12, .36), look(.48, .62), look(.68, .90)
    away = ease((u - .40) / .10) * ease((.97 - u) / .10) * long_                                   # the weight comes nearly to the middle
    br = wave(u, b, .05)
    stand(k, shift=.017 - .013 * away + .0015 * wave(u, 2), tilt=4 - 3.0 * away, low=.010 + .003 * (.5 - .5 * wave(u, b, .3)))
    yaw = 5 * l1 - 5 * l3
    chest = rot("z", yaw * .6 + 1.2 * wave(u, 1, .1)) @ rot("y", 1.0 - .8 * away) @ rot("x", -5.0 - 1.3 * br)
    head = rot("z", 17 * l1 - 19 * l3 + 2 * wave(u, 1, .3)) @ rot("y", 1.5 - 2.5 * l1 + 2.5 * l3) @ rot("x", -.5 - 1. * l1 + 9 * l2 + 1.0 * l3 + .7 * wave(u, b, .2))
    k.spine(chest, head)
    for s, ph in (("Left", .0), ("Right", .22)):
        k.hand(s, right if s == "Right" else "loose", 3, b, ph)
        lazy = wave(u, 1, .15 + ph)
        q = dict(out=9.5 + .7 * br + (0 if s == "Left" else 1.5), fwd=-15 + 1.6 * lazy + (0 if s == "Left" else 3), flex=33 + 2.5 * wave(u, 2 if long_ else 1, .1 + ph) + (0 if s == "Left" else 5), inward=16, wrist=8 + 2 * wave(u, b, .3 + ph), back=7 - 1.0 * br)
        hang_fist(k, s, **q) if s == "Right" else k.hang(s, **q)
    return k


def hang_fist(k, side, **q):
    """The hanging arm with room for a closed fist too: in the game the fingers of the right hand often lie round a tool (ToolHold), whatever the clip has them do."""
    fingers = [side + "Hand" + f + str(i) for f in Q.FING for i in (1, 2, 3)]
    was = {b: k.rel(b) for b in fingers}
    k.hand(side, "grip")
    k.hang(side, **q)
    for b in fingers:
        j = k.B.par[k.i(b)]
        k.face(b, k.G[:, j, :3, :3] @ k.B.R0[j].T @ was[b])
    return k


def idle_arms(k, only=BOTH, amount=0., right=0., **o):
    """The arms of Idle on whatever the trunk does now, with a breath of life."""
    for s, ph in (("Left", .0), ("Right", .22)):
        if s in only:
            r = s == "Right"
            a = amount * wave(k.u, 1, ph)
            q = dict(out=9.5 + 1.5 * r, fwd=-15 + 3 * r + a, flex=33 + 5 * r + a, inward=16, wrist=8, back=7)
            q.update(o)
            hang_fist(k, s, **q) if r else k.hang(s, **q)


IDLE_CHEST, IDLE_HEAD = rot("y", 1.) @ rot("x", -5.), rot("y", 1.5) @ rot("x", -.5)


def shot(name, arms=BOTH, fingers=BOTH, trunk=1., legs=False):
    """A short action that begins and ends in Idle. The trunk moves as it did before, but from the new Idle; the hips lean half as much as in Idle, for the game lays these clips over other legs too."""
    k = take(name)
    c0, h0 = k.D("Spine2"), k.D("Head")
    hips = k.p("Hips")
    c = (blend(np.eye(3), c0 @ tr(c0[:1]), np.full(k.n, trunk)) if trunk != 1 else c0 @ tr(c0[:1])) @ IDLE_CHEST
    h = (blend(np.eye(3), h0 @ tr(h0[:1]), np.full(k.n, trunk)) if trunk != 1 else h0 @ tr(h0[:1])) @ IDLE_HEAD
    if not legs:
        low = hips[0, 2] - hips[:, 2]
        side = hips[:, 0] - hips[0, 0]
        stand(k, shift=.010 + side, tilt=2., low=.010 + low)
        k.move(np.stack([0 * low, hips[:, 1] - hips[0, 1], 0 * low], 1))
        plant(k)
    k.spine(c, h)
    for s in fingers:
        k.hand(s, "loose")
    idle_arms(k, arms)
    return k


FEET = dict(Left=(14, .010, .004), Right=(20, -.045, .004))


def plant(k):
    for s, (out, ahead, wide) in FEET.items():
        k.foot(s, k.B.J[s + "Foot"] + A(SG[s] * wide, ahead, 0), rot("z", SG[s] * out), rot("z", SG[s] * out * .8) @ FRONT)


# ================================================================================================ walking and running
def step_phase(k):
    """Where the left foot is furthest ahead (0..1 of the clip), from the first wave of the feet."""
    y = -(k.p("LeftFoot") - k.p("RightFoot"))[:-1, 1]
    c = np.fft.rfft(y - y.mean())
    return -np.angle(c[1]) / TAU, 2 * abs(c[1]) / len(y)


@recipe("Walk")
def walk(name, right="loose"):
    k = take(name)
    u = k.u
    ph, _ = step_phase(k)
    s1 = lambda lag=0.: np.cos(TAU * (u - ph - lag))                                                # +1: left foot ahead
    s2 = lambda lag=0.: np.cos(2 * TAU * (u - ph - lag))
    chest = rot("z", 8 * s1(.02)) @ rot("y", 2.2 * np.sin(TAU * (u - ph))) @ rot("x", 1.5 + 1.2 * s2(.05))
    head = rot("z", 1.5 * s1(.04)) @ rot("y", -1.0 * np.sin(TAU * (u - ph))) @ rot("x", 1.0 - 1.0 * s2(.09))
    k.spine(chest, head)
    for s in BOTH:
        a = -SG[s]                                                                                  # the right arm goes with the left foot
        k.hand(s, right if s == "Right" else "loose", 4, 1)
        f = a * s1(.03)
        k.hang(s, out=9, fwd=-5 + 19 * f, flex=17 + 15 * (a * s1(.08) + 1) / 2, inward=6 + 14 * np.clip(f, -.4, 1), wrist=8 + 9 * a * s1(.14), back=5, follow=.6)
    return k


@recipe("Run")
def run(name, right="fist*.8+relaxed"):
    k = take(name)
    u = k.u
    ph, _ = step_phase(k)
    s1 = lambda lag=0.: np.cos(TAU * (u - ph - lag))
    s2 = lambda lag=0.: np.cos(2 * TAU * (u - ph - lag))
    chest = rot("z", 13 * s1(.02)) @ rot("y", 2.5 * np.sin(TAU * (u - ph))) @ rot("x", 10 + 1.5 * s2(.05))
    head = rot("z", 2 * s1(.04)) @ rot("x", 1 - 1.5 * s2(.10))
    k.spine(chest, head)
    for s in BOTH:
        a = -SG[s]
        f = a * s1(.02)
        k.hand(s, right if s == "Right" else "fist*.8+relaxed", 3, 1)
        k.hang(s, out=15, fwd=-19 + 32 * f, flex=90 + 6 * f, inward=12 + 10 * f, wrist=4 + 5 * a * s1(.12), turn_=10, back=4, follow=.7)
    return k


@recipe("Crouch_Idle")
def crouch_idle(name):
    """Squats, the forearms on his thighs, the hands hang over the knees."""
    k = take(name)
    u = k.u
    k.spin("Spine", rot("x", -3 + 1.2 * wave(u, 1)))
    k.face("Head", rot("z", 5 * wave(u, 1, .2)) @ rot("x", 4 + wave(u, 1, .3)))
    for s in BOTH:
        sg = SG[s]
        k.hand(s, "loose*.7+carry", 4, 1)
        knee = k.p(s + "Leg")
        W = knee + A(-.015 * sg, -.055, .095) + A(0, 0, .004) * wave(u, 1, .1)[:, None]
        D = k.aim(s, A(-.28 * sg, -1, -.62), A(-.35 * sg, .25, -1))
        k.arm(s, k.push_out(s, W, D), D, pole=(.9 * sg, .1, -.5), back=3)
    return k


@recipe("Crouch_Walk")
def crouch_walk(name):
    k = take(name)
    u = k.u
    ph, _ = step_phase(k)
    s1 = lambda lag=0.: np.cos(TAU * (u - ph - lag))
    k.face("Head", rot("z", 1.5 * s1()) @ rot("x", 5 + 1.5 * np.cos(2 * TAU * (u - ph))))
    for s in BOTH:
        a = -SG[s]
        f = a * s1(.03)
        k.hand(s, "loose", 4, 1)
        k.hang(s, out=19, fwd=-3 + 13 * f, flex=104 + 8 * a * s1(.08), inward=10 + 6 * f, wrist=13 + 6 * a * s1(.14), turn_=8, back=2, follow=.55)      # the hands stay over the knees that come up
    return k


def carry_arms(k, wide=.205, ahead=-.325, high=.835):
    u = k.u
    for s in BOTH:
        sg = SG[s]
        k.hand(s, "carry", 1.5, 1)
        W = k.on("Spine2", A(sg * wide, ahead, high)) + A(0, 0, .004) * wave(u, 1, .08)[:, None]
        T = k.D("Spine2")
        D = T @ k.aim(s, A(-.20 * sg, -1, .14), A(-.94 * sg, 0, .34))
        k.arm(s, W, D, pole=(.50 * sg, .45, -1), back=3, kp=1.2)


@recipe("Carry")
def carry(name):
    """Leans back against the load, elbows at the body, the palms under and beside it. In the game the palms go to the thing he carries."""
    k = Take.new(name, len(old(name)), True)
    u = k.u
    stand(k, shift=.002, tilt=0, low=.022 + .003 * wave(u, 1))
    k.spine(rot("y", .8 * wave(u, 1, .1)) @ rot("x", -8 - 1.0 * wave(u, 1)), rot("x", 1 + .8 * wave(u, 1, .2)))
    carry_arms(k)
    return k


@recipe("Carry_Walk")
def carry_walk(name):
    k = take(name)
    u = k.u
    ph, _ = step_phase(k)
    k.spine(rot("z", 4 * np.cos(TAU * (u - ph))) @ rot("y", 1.5 * np.sin(TAU * (u - ph))) @ rot("x", -5), rot("x", 1))
    carry_arms(k)
    return k


# ================================================================================================ jump, fall, land
def fall_arms(k, w=None):
    """Arms out beside him, a little apart in time, as somebody does who looks for his balance."""
    u = k.u
    out = {}
    for s, ph in (("Left", 0.), ("Right", .37)):
        a, b = wave(u, 1, ph), wave(u, 1, ph + .25)
        out[s] = dict(u=np.stack([.93 + 0 * a, .16 + .12 * b, .10 + .16 * a], 1), f=np.stack([.66 - .10 * a, .42 + .10 * b, .62 + .16 * a], 1))
    return out


@recipe("FallLoop")
def fall(name):
    k = take(name)
    u = k.u
    k.spine(rot("z", 3 * wave(u, 1)) @ rot("y", 2 * wave(u, 1, .3)) @ rot("x", 5), rot("x", 9 + 1.5 * wave(u, 1, .2)))
    for s, d in fall_arms(k).items():
        k.hand(s, "open*.55+loose", 7, 2)
        t = np.linspace(0, 1, 9)
        i = np.round(t * (k.n - 1)).astype(int)
        k.limb(s, [(t[j], dict(u=d["u"][i[j]], f=d["f"][i[j]], p=(-.25, .55, -.8))) for j in range(9)])
    return k


UP_ARM = dict(u=(.93, .16, .10), f=(.66, .42, .62), p=(-.25, .55, -.8))


@recipe("Jump")
def jump(name, right=None):
    """The arms go back, then swing forward and up; the first 0.3 s are the take-off in the game, FallLoop follows."""
    k = take(name)
    c = curve([(0, -5.), (.10, 13.), (.28, -4.), (.55, 3.), (.85, 6.), (1, -5.)], k.u)
    k.spine(rot("x", c), rot("x", curve([(0, -.5), (.10, 4.), (.28, -7.), (.55, 5.), (1, -.5)], k.u)))
    for s in BOTH:
        d = .02 * (s == "Left")
        k.hand(s, right if right and s == "Right" else [(0, "loose"), (.12, "loose"), (.30, "open*.6+loose"), (.7, "open*.4+loose"), (1, "loose")])
        k.limb(s, [(0, dict(u=(.18, -.25, -1), f=(.12, .38, -1), p=(-1, -.1, 0))), (.10 + d, dict(u=(.32, -.95, -.75), f=(.30, -.55, -1), p=(-1, .2, -.2))), (.20 + d, dict(u=(.34, .45, -1), f=(.18, 1., -.35), p=(-1, 0, -.2))),
                   (.32 + d, dict(u=(.62, .85, .25), f=(.30, .75, .85), p=(-.65, .25, -.6))), (.55, UP_ARM), (.80, dict(u=(.60, .20, -.9), f=(.45, .75, -.5), p=(-.6, 0, -.8))),
                   (1, dict(u=(.18, -.25, -1), f=(.12, .38, -1), p=(-1, -.1, 0)))], back=4, clear=("body", "legs"))
    return k


@recipe("Land")
def land(name):
    k = take(name)
    k.face("Head", rot("x", curve([(0, 8.), (.22, 12.), (.6, 4.), (1, -.5)], k.u)))
    e = ease((k.u - .55) / .45)
    k.face("Spine2", blend(k.D("Spine2"), IDLE_CHEST, e))
    k.face("Neck", blend(k.D("Spine2"), k.D("Head"), np.full(k.n, .5)))
    k.face("Head", rot("x", curve([(0, 8.), (.22, 12.), (.6, 4.), (1, -.5)], k.u)))
    for s in BOTH:
        d = .02 * (s == "Left")
        k.hand(s, [(0, "open*.55+loose"), (.3, "open*.6+loose"), (.75, "loose"), (1, "loose")])
        k.limb(s, [(0, UP_ARM), (.20 + d, dict(u=(.62, .35, -.72), f=(.38, .95, -.25), p=(-.35, 0, -1))), (.38 + d, dict(u=(.50, .22, -.9), f=(.30, .9, -.55), p=(-.5, 0, -.9))),
                   (.70, dict(u=(.22, -.15, -1), f=(.12, .45, -1), p=(-1, -.1, -.1))), (1, dict(u=(.18, -.25, -1), f=(.12, .38, -1), p=(-1, -.1, 0)))], follow=.6, back=4, clear=("body", "legs"))
    return k


# ================================================================================================ short actions: from Idle and back to it
@recipe("Reach")
def reach(name):
    k = shot(name)
    k.hand("Right", k.seconds((0, "loose"), (.14, "open*.7+relaxed"), (.25, "open*.6+relaxed"), (.35, "grip*.9+relaxed"), (.46, "grip*.7+relaxed"), (.63, "loose")))
    W, D = k.way("Right", [(.20, (-.02, .455, -.02), (-.06, 1, -.02), (-.50, 0, -.85)), (.27, (-.02, .455, -.02), (-.06, 1, -.02), (-.50, 0, -.85)), (.37, (.00, .390, -.09), (-.10, 1, .05), (-.75, 0, -.65)), (.48, (.03, .31, -.17), (-.10, 1, -.05), (-.85, 0, -.5))])
    return k.act("Right", W, D, k.weight((0, 0), (.19, 1), (.40, 1), (.63, 0)), pole=(-.45, .45, -1))


@recipe("Press")
def press(name):
    k = shot(name)
    k.hand("Right", k.seconds((0, "loose"), (.12, "press"), (.34, "press"), (.53, "loose")))
    W, D = k.way("Right", [(.12, (.01, .37, .02), (-.05, 1, .02), (-.35, .05, -.93)), (.19, (-.01, .435, .05), (-.05, 1, -.02), (-.30, 0, -.95)), (.27, (-.01, .435, .05), (-.05, 1, -.02), (-.30, 0, -.95)), (.36, (.02, .36, .0), (-.05, 1, -.05), (-.40, 0, -.9))])
    return k.act("Right", W, D, k.weight((0, 0), (.16, 1), (.32, 1), (.53, 0)), pole=(-.45, .45, -1))


@recipe("Pull")
def pull(name):
    k = shot(name)
    k.hand("Right", k.seconds((0, "loose"), (.13, "open*.5+relaxed"), (.24, "grip"), (.58, "grip"), (.80, "loose")))
    W, D = k.way("Right", [(.20, (-.02, .44, .0), (-.10, 1, .02), (-.92, .05, -.35)), (.30, (-.02, .44, .0), (-.10, 1, .02), (-.92, .05, -.35)), (.48, (.05, .24, -.15), (-.12, 1, .06), (-.95, .10, -.30)), (.58, (.05, .23, -.17), (-.12, 1, .02), (-.95, .10, -.30))])
    return k.act("Right", W, D, k.weight((0, 0), (.19, 1), (.56, 1), (.80, 0)), pole=(-.40, .75, -.8))


@recipe("Give")
def give(name):
    k = shot(name)
    k.hand("Right", k.seconds((0, "loose"), (.20, "carry"), (.33, "flat*.4+carry"), (.48, "flat*.4+carry"), (.80, "loose")))
    W, D = k.way("Right", [(.18, (.02, .35, -.17), (-.10, 1, .02), (-.45, .05, .9)), (.32, (-.01, .425, -.08), (-.16, 1, .08), (-.22, .10, .97)), (.46, (-.01, .425, -.08), (-.16, 1, .08), (-.22, .10, .97)), (.60, (.03, .35, -.18), (-.10, 1, -.05), (-.6, 0, .8))])
    return k.act("Right", W, D, k.weight((0, 0), (.28, 1), (.48, 1), (.80, 0)), pole=(-.35, .5, -1))


@recipe("PickUp")
def pickup(name):
    """Whole body when he stands still: the right hand goes to the floor, the left one onto his thigh."""
    k = shot(name)
    k.hand("Right", k.seconds((0, "loose"), (.22, "open*.6+relaxed"), (.36, "claw*.6+relaxed"), (.46, "grip"), (.68, "grip*.8+relaxed"), (.93, "loose")))
    W, D = k.way("Right", [(.27, (-.185, -.40, .47), (.05, -.50, -.86), (.55, .62, -.55)), (.37, (-.17, -.40, .435), (.05, -.45, -.90), (.55, .65, -.5)), (.45, (-.17, -.40, .46), (.05, -.50, -.86), (.6, .60, -.5)), (.60, (-.21, -.36, .70), (.05, -.95, -.30), (.9, .1, -.4)), (.72, (-.24, -.33, .76), (.05, -1, -.12), (.95, 0, -.3))], "world")
    k.act("Right", W, D, k.weight((0, 0), (.31, 1), (.62, 1), (.93, 0)), pole=(-.8, .3, -.3), bow=(-.05, -.04, 0))
    k.hand("Left", k.seconds((0, "loose"), (.24, "knee"), (.52, "knee"), (.93, "loose")))
    W, D, _, _ = thigh_at(k, "Left", .85, .075, .35, .110)
    return k.act("Left", W, D, k.weight((0, 0), (.30, 1), (.46, 1), (.80, 0)), pole=(1, .35, .1), bow=(.20, .04, 0))


@recipe("Shove")
def shove(name):
    k = shot(name)
    for s in BOTH:
        k.hand(s, k.seconds((0, "loose"), (.12, "open*.7+relaxed"), (.40, "open*.8+relaxed"), (.60, "loose")))
        W, D = k.way(s, [(.12, (-.01, .235, -.10), (-.02, .62, .78), (-.05, .76, -.62)), (.22, (-.035, .445, .01), (.10, .50, .86), (-.06, .86, -.50)), (.32, (-.035, .460, .02), (.10, .55, .83), (-.06, .84, -.54)), (.42, (.02, .37, -.12), (.10, .85, .5), (-.15, .5, -.85))])
        k.act(s, W, D, k.weight((0, 0), (.12, 1), (.36, 1), (.60, 0)), pole=(.75 * SG[s], .55, -.6))
        soften_in(k, s, 62., (.01, 0), (.09, 1), (.40, 1), (.56, 0))
    return k


@recipe("Kick")
def kick(name):
    """The whole body is played: legs and hips as they were, the arms keep the balance: the left one swings forward, the right one back."""
    k = shot(name, legs=True)
    R_ = dict(k.B.J)
    t = lambda x: x / k.t[-1]
    hang_ = dict(u=(.17, -.28, -1), f=(.10, .36, -1), p=(-1, -.1, 0))
    for s in BOTH:
        k.hand(s, k.seconds((0, "loose"), (.2, "fist*.45+relaxed"), (.45, "fist*.3+relaxed"), (.77, "loose")))
    k.limb("Left", [(0, hang_), (t(.14), dict(u=(.75, .25, -.65), f=(.45, .75, -.35), p=(-.6, 0, -.8))), (t(.28), dict(u=(.55, .75, -.55), f=(-.25, 1, .10), p=(-.6, .1, -.75))), (t(.46), dict(u=(.50, .30, -.85), f=(.05, .9, -.5), p=(-.8, 0, -.6))), (1, hang_)], follow=.5, back=6, clear=("body", "legs"))
    k.limb("Right", [(0, hang_), (t(.14), dict(u=(.55, -.45, -.75), f=(.30, .15, -1), p=(-1, .1, -.1))), (t(.28), dict(u=(.70, -.75, -.40), f=(.50, .05, -1), p=(-1, .2, -.3))), (t(.46), dict(u=(.50, -.35, -.85), f=(.25, .4, -1), p=(-1, 0, -.2))), (1, hang_)], follow=.5, back=6, clear=("body", "legs"))
    return settle(k)


def settle(k, a=.12, b=.18, arms=BOTH):
    """The first and last moments go over into the arms of Idle."""
    n = Take(k.clip(), k.name)
    idle_arms(n, arms)
    w = np.minimum(ease(k.t / a), ease((k.t[-1] - k.t) / b))
    for s in arms:
        k.mix(s, n.keep(s), w)
    return k


@recipe("BallThrow")
def ball(name):
    """A basketball shot: from where he carries it up before his forehead, the right wrist snaps, the arms come down."""
    k = shot(name)
    c = Take.new("c", 2, False)
    k.hand("Right", k.seconds((0, "carry"), (.12, "carry"), (.20, "open*.5+carry"), (.30, "relaxed"), (.45, "relaxed"), (.70, "loose")))
    k.hand("Left", k.seconds((0, "carry"), (.16, "open*.3+carry"), (.45, "open*.3+relaxed"), (.70, "loose")))
    W, D = k.way("Right", [(0, (-.021, .37, -.22), (-.20, 1, .14), (-.94, 0, .34)), (.10, (-.05, .31, .02), (-.35, .45, .85), (-.60, .55, .40)), (.18, (-.06, .33, .27), (-.10, .05, 1), (-.15, .95, .15)), (.26, (-.05, .37, .32), (-.05, .85, .55), (-.05, .5, -.85)), (.38, (-.04, .38, .27), (-.05, .85, .20), (-.1, .3, -.95)), (.52, (.03, .32, -.1), (0, 1, -.3), (-.6, 0, -.8))])
    k.act("Right", W, D, k.weight((0, 1), (.40, 1), (.70, 0)), pole=(-.60, .1, -1))
    W, D = k.way("Left", [(0, (-.021, .37, -.22), (-.20, 1, .14), (-.94, 0, .34)), (.10, (-.03, .32, .02), (-.10, .75, .65), (-1, .05, .05)), (.18, (-.02, .33, .25), (-.05, .35, .95), (-1, .15, .0)), (.26, (.01, .33, .26), (.05, .45, .9), (-1, .25, .0)), (.38, (.03, .33, .18), (.05, .65, .75), (-.95, .25, -.2)), (.52, (.06, .30, -.12), (.05, 1, -.2), (-.9, 0, -.4))])
    return k.act("Left", W, D, k.weight((0, 1), (.38, 1), (.70, 0)), pole=(.75, .1, -1))


@recipe("HitReact")
def hit(name):
    k = shot(name)
    for s in BOTH:
        k.hand(s, k.seconds((0, "loose"), (.09, "open*.8+relaxed"), (.25, "open*.7+relaxed"), (.53, "loose")))
        W, D = k.way(s, [(.10, (.18, .20, -.16), (.25, .75, .62), (-.35, .60, -.72)), (.22, (.18, .20, -.17), (.25, .75, .62), (-.35, .60, -.72)), (.34, (.19, .18, -.27), (.25, .95, .1), (-.4, .2, -.9))])
        k.act(s, W, D, k.weight((0, 0), (.10, 1), (.26, 1), (.53, 0)), pole=(.8 * SG[s], .55, -.6))
    return k


@recipe("DiceThrow")
def dice(name):
    k = shot(name)
    sh = k.weight((.12, 0), (.24, 1), (.42, 1), (.50, 0)) * np.sin(TAU * 7 * k.t)
    k.hand("Right", k.seconds((0, "loose"), (.18, "fist*.75+cup"), (.50, "fist*.7+cup"), (.60, "open*.8+relaxed"), (.78, "open*.4+relaxed"), (1., "loose")))
    W, D = k.way("Right", [(.22, (-.02, .25, .0), (-.35, .75, .45), (-.55, -.1, .8)), (.44, (.02, .22, .02), (-.35, .75, .45), (-.55, -.1, .8)), (.58, (-.03, .43, -.20), (-.10, 1, -.1), (-.4, 0, -.9)), (.72, (-.01, .40, -.27), (-.05, 1, -.35), (-.5, .1, -.85))])
    return k.act("Right", W + sh[:, None] * A(0, .006, .016), D, k.weight((0, 0), (.20, 1), (.72, 1), (1., 0)), pole=(-.6, .35, -1))


@recipe("TossMoney")
def toss(name):
    """The left palm holds the notes, the right hand flicks them off forward and up; both hands stay there, he throws again and again."""
    k = shot(name)
    k.hand("Left", "cup*.75+flat")
    k.hand("Right", k.seconds((0, "pinch"), (.16, "pinch"), (.25, "open*.8+relaxed"), (.42, "open*.6+relaxed"), (.64, "pinch*.5+relaxed"), (.80, "pinch*.7+relaxed")))
    dip = np.exp(-((k.t - .2) / .083) ** 2)
    W, D = k.way("Left", [(0, (-.05, .34, -.14), (-.55, 1, .10), (-.05, .02, 1))])
    k.act("Left", W - A(0, 0, .014) * dip[:, None], D, 1., pole=(.45, .5, -1))
    W, D = k.way("Right", [(0, (-.17, .33, -.045), (-.72, .72, -.05), (-.12, -.15, -1)), (.10, (-.19, .29, -.015), (-.80, .60, .08), (-.22, -.15, -1)), (.23, (-.09, .42, .09), (-.30, .92, .30), (-.55, .20, -.80)), (.33, (-.03, .44, .20), (-.02, .86, .55), (-.75, .45, .0)), (.43, (-.03, .43, .19), (-.03, .88, .46), (-.72, .42, -.05)), (.80, (-.17, .33, -.045), (-.72, .72, -.05), (-.12, -.15, -1))])
    return k.act("Right", W, D, 1., clear=("body", "head", "legs", "arm"), pole=(-.8, .35, -.6))


# ================================================================================================ things in the hands
@recipe("Idle_Hold")
def idle_hold(name):
    """In the game only the right hand's fingers are taken from here: they lie round the handle, the arm hangs."""
    return idle(name, "grip")


@recipe("Walk_Hold")
def walk_hold(name):
    return walk(name, "grip")


@recipe("Run_Hold")
def run_hold(name):
    return run(name, "grip")


@recipe("Jump_Hold")
def jump_hold(name):
    return jump(name, "grip")


def torch(k, down=10., most=40.):
    """The lamp in the hanging hand: the forearm a little raised, the hand turned until the light goes ahead and a little down."""
    k.hand("Right", "grip")
    k.hang("Right", out=13, fwd=-13, flex=42, inward=10, wrist=0, back=4, follow=.6)
    _, up, _ = k.held("Right", "grip")
    want = ap(k.heading(), rot("x", down) @ FRONT)
    ax, a = np.cross(up, want), np.degrees(np.arccos(np.clip((up * want).sum(1), -1, 1)))
    k.face("RightHand", rot(ax, np.minimum(a, most)) @ k.D("RightHand"))
    return k


@recipe("Idle_Flash")
def idle_flash(name):
    return torch(idle(name, "grip"))


@recipe("Walk_Flash")
def walk_flash(name):
    return torch(walk(name, "grip"))


@recipe("Run_Flash")
def run_flash(name):
    return torch(run(name, "grip"))


@recipe("Jump_Flash")
def jump_flash(name):
    return torch(jump(name, "grip"))


def middle(k):
    """Between the two shoulders, on the chest"""
    return k.on("Spine2", (k.B.J["LeftArm"] + k.B.J["RightArm"]) / 2)


def two_hands(k, keys, wr, wl, poles=((-.75, .45, -.6), (.75, .3, -.6)), clear=("body", "head", "legs"), bows=((-.02, -.05, 0), (.05, -.10, 0))):
    """A handle in both fists. keys: [(seconds, right fist, the handle's way to the tool's head, gap to the left fist)], seen from the middle between the shoulders: (to his left, forward, up) as the chest looks.
    wr, wl: how much each hand is at the handle (0..1); without it the arm hangs as in Idle"""
    T, C = k.heading(), middle(k)
    v = lambda d: A(d[0], -d[1], d[2])
    q = [(min(a[0] / k.t[-1], 1.), a) for a in keys]
    m = C + ap(T, curve([(t, v(a[1])) for t, a in q], k.u))
    ax = ap(T, unit(curve([(t, unit(v(a[2]))) for t, a in q], k.u)))
    gap = curve([(t, float(a[3])) for t, a in q], k.u)
    for s, at, w, p, b in (("Right", m, wr, poles[0], bows[0]), ("Left", m + ax * gap[:, None], wl, poles[1], bows[1])):
        k.hand(s, "grip" if s == "Right" else [(0, "loose"), (.10, "open*.5+grip"), (.18, "grip"), (float((k.t[w > .6].max() if (w > .6).any() else 0) / k.t[-1]), "grip"), (1, "loose")])
        W, D = k.on_bar(s, at, ax, pole=p)
        k.act(s, W, D, w, clear=clear, pole=p, bow=b)
    return k


@recipe("ToolSwing")
def tool_swing(name):
    """Both fists on the handle: over the right shoulder, round to the front (the tool lands at .233 s), through to his left and back to Idle."""
    k = shot(name)
    keys = [(.05, (-.17, .27, -.20), (.0, .8, .6), .15), (.12, (-.255, .285, -.02), (-.45, -.30, .84), .15), (.19, (-.12, .39, -.02), (-.25, .75, .60), .14), (.235, (-.08, .35, -.20), (.32, .64, .54), .12),
            (.31, (-.02, .31, -.25), (.74, .22, .60), .12), (.40, (-.10, .27, -.27), (.40, .65, .50), .12)]
    return two_hands(k, keys, k.weight((0, 0), (.08, 1), (.37, 1), (.50, 0)), k.weight((0, 0), (.09, 1), (.34, 1), (.49, 0)))


@recipe("Dig")
def dig(name):
    """Both fists on the handle: up over the right shoulder, down before his feet (the pick lands at .367 s), a pull, back to Idle."""
    k = shot(name)
    keys = [(.07, (-.16, .27, -.22), (.05, .8, .6), .15), (.17, (-.26, .31, .03), (-.35, -.35, .87), .15), (.26, (-.13, .41, .01), (-.08, .50, .86), .14), (.33, (-.05, .30, -.27), (.05, .92, .25), .12),
            (.37, (-.045, .18, -.40), (.05, .985, -.15), .115), (.45, (-.045, .17, -.415), (.05, .97, -.22), .115), (.56, (-.09, .24, -.32), (.10, .97, .10), .12), (.66, (-.17, .25, -.28), (.10, .98, .05), .12)]
    return two_hands(k, keys, k.weight((0, 0), (.12, 1), (.58, 1), (.80, 0)), k.weight((0, 0), (.13, 1), (.53, 1), (.78, 0)))


def machine(k, name, o, down, left, roll, handle, poles=((-.6, .5, -.7), (.7, .2, -.7)), much=1., roll_l=0.):
    """A machine in both hands that goes with the chest. o: the right fist's middle in the first frame, down / left / roll: where its nose points (degrees); handle: the left fist's middle (cm: nose, his right, up), thumb to the machine's right.
    It trembles and tugs as it did in the old clip."""
    R_ = rot("z", left) @ rot("x", down) @ rot("y", roll)
    f, u = R_ @ FRONT, R_ @ UP
    four = lambda M, p: np.concatenate([np.concatenate([M, np.asarray(p)[..., None]], -1), np.broadcast_to(A(0, 0, 0, 1.), M.shape[:-2] + (1, 4))], -2)
    new0 = four(np.stack([f, np.cross(f, u), u], 1), A(*o))
    was = take(name)
    m, up, fr = was.fist("Right")
    i = was.i("Spine2")
    X = np.linalg.inv(was.G[:, i]) @ four(np.stack([fr, np.cross(fr, up), up], 2), m)
    go = np.linalg.inv(X[0]) @ X
    go = four(blend(np.eye(3), go[:, :3, :3], np.full(k.n, much)), go[:, :3, 3] * much)
    S_ = k.G[:, i]
    M = S_ @ np.linalg.inv(S_[0]) @ new0 @ go
    at = lambda p: ap(M[:, :3, :3], A(*p) * .01) + M[:, :3, 3]
    for s in BOTH:
        k.hand(s, "grip")
    k.arm("Right", *k.closed("Right", at((0, 0, 0)), M[:, :3, 2], M[:, :3, 0]), pole=poles[0])        # the game hangs it on this hand: the nose is where the knuckles point
    k.arm("Left", *k.on_bar("Left", at(handle), M[:, :3, 1], pole=poles[1], every=max(k.n // 8, 1), roll=roll_l), pole=poles[1])
    return k


HANDLE_VAC, HANDLE_SAW = (25, -15.5, 3), (22, -1, 16)                                                # middle of the left fist (build_vacuum_anims_g83.py, build_saw_anims_g84.py)


@recipe("Vacuum_Hold")
def vacuum_hold(name):
    """The machine before his right side, its mouth a little to the left and down. Only the arms are used in the game."""
    return machine(shot(name), name, (-.193, -.150, .842), 16., 21., 24., HANDLE_VAC)


@recipe("Vacuum_Suck")
def vacuum_suck(name):
    return machine(shot(name), name, (-.201, -.163, .846), 0., 19., 26., HANDLE_VAC)


@recipe("Saw_Hold")
def saw_hold(name):
    """Motor off: the saw lies flat before the belly, its bar to the front left."""
    k = take(name)
    c, h = k.D("Spine2"), k.D("Head")
    stand(k, shift=.010, tilt=2.)
    k.spine(c, h)
    return machine(k, name, (-.221, -.175, .795), -5., 19., 73., HANDLE_SAW)


@recipe("Sit_Toilet")
def toilet(name):
    """The hands on the knees; when he strains they become fists."""
    k = take(name)
    for s in BOTH:
        on_thigh(k, s, along=.95, fingers=[(0, "knee"), (.46, "knee"), (.58, "fist*.75+relaxed"), (.80, "fist*.75+relaxed"), (.93, "knee"), (1, "knee")])
    return k


# ================================================================================================ sitting, pushing: the place of the hands stays, the arms are new
def again(k, side, pole=None, out=("body", "head", "legs"), W=None, D=None, **o):
    """The same place of the hand, only pushed out of the body, and a new way there for the arm"""
    W, D = k.p(side + "Hand") if W is None else W, k.D(side + "Hand") if D is None else D
    if out:
        W = k.push_out(side, W, D, out)
    k.arm(side, W, D, pole=pole, **o)
    return k


def square(v, t):
    return unit(v - t * (v * t).sum(-1, keepdims=True))


def on_thigh(k, side, along=.90, out=.040, inward=.30, lift=0., pole=(.8, .55, -.45), fingers="knee", up=.095):
    """The palm on his thigh beside the belly, the fingers over the knee. along: 0 hip .. 1 knee"""
    if fingers:
        k.hand(side, fingers, 1.5, 1)
    W, D, n, o = thigh_at(k, side, along, out, inward, up)
    W = k.push_out(side, W, D, way=unit(n + .5 * o)) + UP * lift
    k.arm(side, W, D, pole=(pole[0] * SG[side], pole[1], pole[2]))
    return soften(k, side, 50.)


def thigh_at(k, side, along, out, inward, up):
    """-> wrist, turn of the hand on the thigh, away from the thigh, outward"""
    sg = SG[side]
    hip, knee = k.p(side + "UpLeg"), k.p(side + "Leg")
    t = unit(knee - hip)
    n = square(UP + .8 * FRONT, t)
    o = np.cross(n, t)
    o = o * np.sign((o * A(sg, 0, 0)).sum(1, keepdims=True))
    W = hip + (knee - hip) * along + n * up + o * out
    return W, k.aim(side, t - o * inward - n * .10, -n), n, o


def same_bar(k, side, roll=0., pole=None, x=None):
    """The fist stays round the bar the old clip has it on (x: but so far from the middle)"""
    m, up, _ = k.held(side, "grip")
    if x:
        m = np.concatenate([np.full((k.n, 1), x * SG[side]), m[:, 1:]], 1)
    W, D = k.on_bar(side, m, up, pole=pole, roll=roll, every=max(k.n // 8, 1))
    k.hand(side, "grip")
    k.arm(side, W, D, pole=pole)
    return k


@recipe("Sit_Drive")
def sit_drive(name):
    k = take(name)
    for s in BOTH:
        same_bar(k, s, pole=(.75 * SG[s], .1, -.8))
    return k


@recipe("Sit_RideFront")
def sit_front(name):
    """The right fist on the handle; the left hand on his thigh (the game puts it 5 cm lower: KneeDrop)."""
    k = take(name)
    same_bar(k, "Right", pole=(-.6, .3, -.9))
    return on_thigh(k, "Left", lift=.05)


@recipe("Sit_RideBack")
def sit_back(name):
    k = take(name)
    for s in BOTH:
        same_bar(k, s, pole=(.8 * SG[s], .4, -.6))
    return k


@recipe("Sit_Bar", "Sit_Sofa", "Sit_Rocket")
def sit(name):
    k = take(name)
    for s in BOTH:
        on_thigh(k, s, along=.74 if name == "Sit_Rocket" else .90)
    return k


@recipe("Sit_Cards")
def sit_cards(name):
    """The left hand holds the cards where it did (PistiTable.cpp), the right one lies on his thigh."""
    k = take(name)
    again(k, "Left", pole=(.8, .3, -.6))
    return on_thigh(k, "Right")


@recipe("Sit_Cards_Play")
def cards_play(name):
    """The right hand takes a card out of the fan and lays it on the table."""
    k = sit_cards(name)
    k.hand("Right", k.seconds((0, "knee"), (.12, "pinch"), (.32, "pinch"), (.42, "open*.4+relaxed"), (.55, "relaxed"), (.80, "knee")))
    W, D = k.way("Right", [(.15, (-.085, .37, -.11), (-.25, .92, .20), (-.60, -.1, -.75)), (.30, (-.035, .465, -.11), (-.05, 1, -.12), (-.18, -.1, -1)), (.45, (-.035, .465, -.13), (-.05, 1, -.20), (-.15, -.1, -1)), (.60, (.0, .34, -.20), (0, 1, -.30), (-.20, -.1, -1))])
    k.act("Right", W, D, k.weight((0, 0), (.14, 1), (.50, 1), (.80, 0)), clear=("body", "legs", "arm"), pole=(-.75, .35, -.6))
    return soften(k, "Right")


@recipe("Sit_Okey_Play")
def okey_play(name):
    """Takes a tile and puts another one away; begins and ends in Sit_Okey. The fingers are the old ones."""
    k = take(name)
    side = ((-.02, .99, .16), (-.99, -.04, -.12))
    W, D = k.way("Right", [(0, (.045, .25, -.21), *side), (.10, (.035, .32, -.10), (-.15, .97, -.05), (-.75, -.15, -.60)), (.22, (.015, .385, -.045), (-.12, .93, -.30), (-.25, -.3, -.90)), (.32, (.015, .375, -.04), (-.12, .93, -.30), (-.20, -.3, -.90)),
                           (.45, (.05, .25, -.10), (-.08, .97, -.25), (-.10, -.25, -.95)), (.56, (.06, .20, -.12), (-.08, .97, -.12), (-.20, -.15, -.95)), (.80, (.045, .25, -.21), *side)])
    k.arm("Right", W, D, pole=(-.8, .35, -.6))
    return soften(k, "Right")


@recipe("Sit_Boat", "Push_Walk", "Push_Brace", "Sit_ArmWrestle")
def hands_stay(name):
    k = take(name)
    for s in BOTH:
        again(k, s, pole=(.75 * SG[s], .35, -.65))
    return k


def soften(k, side, most=46.):
    """The hand gives way towards the forearm where the wrist would be bent further than `most` degrees"""
    fo = Take.arms.fore[side]
    S, E, W = k.p(side + "Arm"), k.p(side + "ForeArm"), k.p(side + "Hand")
    f, h = unit(W - E), ap(k.D(side + "Hand"), fo)
    over = np.degrees(np.arccos(np.clip((f * h).sum(1), -1, 1))) - most
    if over.max() < 1:
        return k
    over = K.envelope(np.clip(over, 0, None), 2, k.loop)
    D = rot(np.cross(h, f), over) @ k.D(side + "Hand")
    k.arm(side, W, D, pole=ap(tr(k.D("Spine2")), unit(E - (S + W) / 2)), clav=False, kp=1.5, quiet=True)
    return k


def soften_in(k, side, most, *w):
    """soften, but the arm stays as it was where the weight is 0 (the hanging arm at the ends of a shot). w: (seconds, weight)"""
    was = k.keep(side)
    soften(k, side, most)
    k.mix(side, was, k.weight(*w))
    return k


def unroll(k, side, most=100.):
    """The hand gives way round the forearm where the whole forearm would be rolled further than `most` degrees (elbow and wrist share it)"""
    fo, mid = Take.arms.fore[side], -70. * SG[side]
    S, E, W = k.p(side + "Arm"), k.p(side + "ForeArm"), k.p(side + "Hand")
    f, U, D = unit(W - E), k.D(side + "Arm"), k.D(side + "Hand")
    T = K.twist(tr(U @ K.swing(fo, ap(tr(U), f))) @ D, fo)
    T = mid + (T - mid + 180.) % 360. - 180.
    over = K.soft(T - np.clip(T, -most, most), 2., k.loop)
    if np.abs(over).max() < 1:
        return k
    k.note.append("%s hand rolled back by up to %.0f degrees" % (side, np.abs(over).max()))
    k.arm(side, W, rot(f, -over) @ D, pole=ap(tr(k.D("Spine2")), unit(E - (S + W) / 2)), clav=False, kp=1.5, quiet=True)
    return k


def repair(k, side, pole=None, most=46., out=("body", "head", "legs"), W=None, D=None, times=2, **o):
    """The hand stays where the old clip has it, only out of the body; the arm goes there without being wrung, the hand gives way a little"""
    again(k, side, pole or (.7 * SG[side], .35, -.7), out, W, D, **o)
    for i in range(times):
        soften(k, side, most)
    return k


# ================================================================================================ guards
GUARD_CHEST, GUARD_HEAD = rot("x", -5.), rot("x", 1.)


def akimbo(k, sides=BOTH, front=0., w=1.):
    """The fists on the hips, elbows out. front: 0 at the sides .. 1 at the buckle side of the belt"""
    T = k.D("Hips")
    for s in sides:
        sg = SG[s]
        k.hand(s, "belt", 1., 1)
        W = k.on("Hips", k.B.J["Hips"] + A(sg * (.262 - .02 * front), -.015 - .075 * front, .030))
        D = T @ k.aim(s, A(-(.55 + .2 * front) * sg, -.62 + .15 * front, -.42), A(-.62 * sg, .75, -.25))
        k.act(s, W, D, w, clear=("body", "legs"), pole=(sg, .50 - .25 * front, -.10))
    return k


def guard_stand(k, wide=.022):
    stand(k, shift=.004, tilt=.8, low=.008, wide=wide)


@recipe("Guard_Idle")
def guard_idle(name):
    """Upright, the fists on the hips, breathes and looks slowly to both sides."""
    k = Take.new(name, len(old(name)), True)
    u = k.u
    guard_stand(k)
    br = wave(u, 1, .05)
    look = 11 * wave(u, 1, .22)
    k.spine(rot("z", .25 * look) @ GUARD_CHEST @ rot("x", -1.2 * br), rot("z", look) @ GUARD_HEAD @ rot("x", .8 * wave(u, 1, .4)))
    return akimbo(k)


@recipe("Guard_Walk")
def guard_walk(name):
    k = take(name)
    u = k.u
    ph, _ = step_phase(k)
    s1 = lambda lag=0.: np.cos(TAU * (u - ph - lag))
    s2 = lambda lag=0.: np.cos(2 * TAU * (u - ph - lag))
    k.spine(rot("z", 7 * s1(.02)) @ rot("y", 2.8 * np.sin(TAU * (u - ph))) @ rot("x", -2.5 + 1.0 * s2(.05)), rot("z", 1.5 * s1(.04)) @ rot("x", 1.5 - .8 * s2(.09)))
    for s in BOTH:
        a = -SG[s]
        k.hand(s, "fist*.35+loose", 3, 1)
        f = a * s1(.03)
        k.hang(s, out=13, fwd=-5 + 17 * f, flex=22 + 12 * (a * s1(.08) + 1) / 2, inward=6 + 10 * np.clip(f, -.4, 1), wrist=6 + 7 * a * s1(.14), back=6, follow=.6)
    return k


@recipe("Guard_Run")
def guard_run(name):
    return run(name)


def guard_trunk(k, much=1.):
    c0, h0 = k.D("Spine2"), k.D("Head")
    k.spine(blend(np.eye(3), c0 @ tr(c0[:1]), np.full(k.n, much)) @ GUARD_CHEST, blend(np.eye(3), h0 @ tr(h0[:1]), np.full(k.n, much)) @ GUARD_HEAD)


@recipe("Guard_Watch")
def guard_watch(name):
    """Thumbs in the belt, looks round as before."""
    k = take(name)
    guard_stand(k)
    guard_trunk(k)
    return akimbo(k, front=1.)


@recipe("Guard_Point")
def guard_point(name):
    """You there! The finger jabs two times; the clip is played in a loop, so it ends as it begins."""
    k = Take.new(name, len(old(name)), True)
    u = k.u
    guard_stand(k)
    jab = (.5 - .5 * np.cos(2 * TAU * u)) ** 2
    k.spine(rot("z", 9 + 4 * jab) @ rot("x", 1 + 3 * jab), rot("z", 2.) @ rot("x", 3 + 2 * jab))
    akimbo(k, ("Left",))
    k.hand("Right", "point")
    T = k.heading()
    W = k.on("Spine2", k.B.J["RightArm"]) + ap(T, np.stack([.03 + 0 * u, -.415 - .055 * jab, .02 + .05 * jab], 1))
    k.arm("Right", W, T @ k.aim("Right", rot("x", -4 * jab) @ A(.08, -1, .06), A(.50, -.05, -.85)), pole=(-.6, .35, -.8))
    return k


@recipe("Guard_Search")
def guard_search(name):
    """Pats somebody down: a hand on each side, one goes up while the other goes down."""
    k = take(name)
    u = k.u
    T, C = k.heading(), middle(k)
    for s in BOTH:
        sg = SG[s]
        z = .15 * sg * np.cos(TAU * u)
        pat = .016 * (.5 + .5 * np.cos(6 * TAU * u + (0 if s == "Left" else np.pi)))
        k.hand(s, "relaxed*.6+flat", 5, 6)
        W = C + ap(T, np.stack([sg * (.165 + pat), -.385 + .10 * np.abs(z), -.13 + z], 1))
        k.arm(s, W, T @ k.aim(s, np.stack([-.10 * sg + 0 * z, -1 + 0 * z, 1.6 * z], 1), A(-sg, 0, 0)), pole=(.8 * sg, .3, -.7))
        soften(k, s)
    return k


@recipe("Guard_Inspect")
def guard_inspect(name):
    """Rummages: the fingers of both hands work side by side."""
    k = take(name)
    u = k.u
    T, C = k.heading(), middle(k)
    for s in BOTH:
        sg = SG[s]
        a = TAU * (2 * u + (.5 if s == "Left" else 0))
        k.hand(s, "claw*.45+relaxed", 9, 4)
        W = C + ap(T, np.stack([sg * (.115 + .018 * np.sin(a)), -.375 - .030 * np.cos(a), -.105 + .030 * np.sin(a)], 1))
        k.arm(s, W, T @ k.aim(s, np.stack([-.12 * sg + 0 * a, -1 + 0 * a, -.42 + .14 * np.sin(a + 1.2)], 1), A(-.12 * sg, -.35, -1)), pole=(.8 * sg, .3, -.7))
        soften(k, s)
    return k


@recipe("Guard_Tase")
def guard_tase(name):
    """The right hand aims exactly where it did (AimingHand in AI_GuardPatrol.cpp), before and after it is on the hip; the left one stays there."""
    k = take(name)
    was = Take(k.clip(), name)
    W, D = was.p("RightHand"), was.D("RightHand")
    t = k.t[-1]
    guard_stand(k)
    c0, h0 = was.D("Spine2"), was.D("Head")
    w = k.weight((0, 0), (.20, 1), (t - .22, 1), (t, 0))
    k.spine(blend(GUARD_CHEST, c0, w), blend(GUARD_HEAD, h0, w))
    akimbo(k)
    k.hand("Right", k.seconds((0, "belt"), (.14, "grip"), (t - .20, "grip"), (t, "belt")))
    return k.act("Right", W, D, w, clear=("body", "head", "legs"), pole=(-.7, .3, -.7))


@recipe("Guard_Trip", "Guard_StandUp")
def guard_floor(name):
    """The fall and the getting up: the hands stay on the floor (never under it), the arms are new."""
    k = take(name)
    for s in BOTH:
        W = k.p(s + "Hand")
        W[:, 2] = np.maximum(W[:, 2], .045)
        repair(k, s, W=W, most=60.)
    return k


@recipe("Trader_BlackMarket_Idle", "Trader_Club_Idle", "Trader_Drunkard_Idle", "Trader_GuardShip_Idle", "Trader_Mafia_Idle", "Trader_Canteen_Serve", "Trader_Canteen_Shrug")
def trader(name):
    """These hands are never in the body: only joints that are bent or rolled too far give way, the rest of the character stays."""
    k = take(name)
    for s in BOTH:
        soften(k, s, 60. if name == "Trader_Drunkard_Idle" else 56.)                                 # his mug hand would come into the other hand
        unroll(k, s, 110.)
    return k


@recipe("Trader_Canteen_Idle", "Trader_Canteen_Greet", "Trader_Canteen_Wipe")
def keeper(name):
    """Clean as they were; only his own belly needs room (SELLERS)."""
    return take(name)


CASINO_TOP = .710                                                                                    # G-355: the edge of the table over the croupier's feet; FDockNpc::StandAtTable puts him that high


@recipe("Trader_Casino_Idle")
def casino(name):
    """G-355: both palms rest on the edge of the table. He breathes, looks at the guests one after the other, and once his right hand shows the open table: place your bets."""
    k = Take.new(name, 301, True)
    u = k.u
    look = lambda a, b: ease((u - a) / .06) * ease((b - u) / .06)
    l1, l2, show = look(.08, .30), look(.36, .52), ease((u - .60) / .075) * ease((.86 - u) / .085)
    br = wave(u, 3, .05)
    stand(k, shift=.010 - .012 * show + .002 * wave(u, 1), tilt=2 - 2.0 * show, low=.010 + .002 * (.5 - .5 * wave(u, 3, .3)))
    k.spine(rot("z", 3 * l1 - 4 * l2 + 4 * show) @ rot("x", 8.5 - .9 * br - .5 * show),
            rot("z", 20 * l1 - 22 * l2 - 5 * show + 1.5 * wave(u, 1, .3)) @ rot("y", 1.5 * wave(u, 1, .1) - 2. * l1 + 2. * l2) @ rot("x", 3 + 1. * wave(u, 3, .2) - 2 * show))
    for s in BOTH:
        sg = SG[s]
        rest_ = A(sg * .425, -.255, CASINO_TOP + .055)
        flat = k.aim(s, unit(A(-sg * .10, -1, -.10)), unit(A(-.04 * sg, -.10, -1)))
        W, D = np.repeat(rest_[None], k.n, 0), np.broadcast_to(flat, (k.n, 3, 3))
        if s == "Right":
            k.hand(s, [(0, "table"), (.59, "table"), (.68, "open*.45+cup"), (.80, "open*.45+cup"), (.88, "table"), (1, "table")])
            sweep = ease((u - .66) / .12)
            up_ = np.stack([-.250 - .120 * sweep, -.330 - .015 * sweep, CASINO_TOP + .175 + .012 * np.sin(np.pi * sweep)], 1)
            open_ = k.aim(s, unit(A(-.30, -1, .06)), unit(A(.42, .10, .90)))
            W = W + (up_ - W) * show[:, None] + A(0, 0, .03) * (4 * show * (1 - show))[:, None]
            D = blend(D, np.broadcast_to(open_, (k.n, 3, 3)), show)
        else:
            k.hand(s, "table")
        k.arm(s, W, D, pole=(.75 * sg, .60, -.55))
    return k


@recipe("Trader_Canteen_Chain")
def chain(name):
    """Hand over hand down a chain that hangs before him; the hand that goes up lets go and stays out of the other one's way."""
    k = take(name)
    u = k.u
    T, C = k.heading(), middle(k)
    c, s_ = np.cos(TAU * u), np.sin(TAU * u)
    for s in BOTH:
        sg = SG[s]
        free = np.clip(sg * s_, 0, None)
        z = .07 - sg * .125 * c
        op = "open*.45+grip"
        k.hand(s, [(0, "grip"), (.5, "grip"), (.62, op), (.88, op), (1, "grip")] if s == "Right" else [(0, "grip"), (.12, op), (.38, op), (.5, "grip"), (1, "grip")])
        m = C + ap(T, np.stack([-.035 + sg * .115 * free, -.455 + .03 * free, z], 1))
        p = (.85 * sg, .30, -.65)
        k.arm(s, *k.on_bar(s, m, ap(T, UP), pole=p), pole=p)
        soften(k, s)
    return k


# ================================================================================================ mouth: glass and cigarette
LIPS = A(-.028, -.149, 1.283)                                                                       # the filter's end between the lips of the new face; it goes with the head
RIM = A(0, -.156, 1.276)                                                                            # where a glass touches the lower lip
CIG = dict(yaw=12., pitch=25., roll=50.)                                                            # how the cigarette stands at the lips, and where round it the hand is
CIG_L, CIG_GRIP, PACK_H, WICK = .112, .030, .114, A(0, .003, .0465)
GLASS_H, GLASS_R, GRIP_UP = .150, .037, .055


def path(a, b, w, bow=(0, 0, 0)):
    """From one (wrist, turn) to the other by w, in a bow"""
    w = np.asarray(w, float)
    return a[0] + (b[0] - a[0]) * w[:, None] + A(*bow) * (4 * w * (1 - w))[:, None], blend(a[1], b[1], w)


def hump(f, a, b, c, d):
    return ease((f - a) / (b - a)) * ease((d - f) / (d - c))


def with_chest(k, at, *dirs):
    """A place and directions given for the first frame, as they go with the chest"""
    T = k.D("Spine2") @ tr(k.D("Spine2")[:1])
    return (k.on("Spine2", k.rest_of("Spine2", A(*at))),) + tuple(ap(T, unit(A(*d))) for d in dirs)


POLE_LOW, POLE_LIP = A(-.62, .55, -.55), A(-.70, .10, -.80)


def cig_low(k, breath=None):
    at, ax, fr = with_chest(k, (-.245, -.325, .775), (-.42, -.52, .74), (.42, -.86, -.28))
    if breath is not None:
        at = at + A(0, 0, .0035) * breath[:, None]
    return k.gripped("Right", "smoke", at, ax, fr)


def cig_lip(k, **o):
    o = dict(CIG, **o)
    H_ = k.D("Head")
    ax = rot("z", -o["yaw"]) @ rot("x", -o["pitch"]) @ FRONT
    e1 = -unit(np.cross(ax, UP))
    e2 = np.cross(ax, e1)
    e2 = e2 * np.sign(e2[2])
    fr = math.cos(math.radians(o["roll"])) * e1 + math.sin(math.radians(o["roll"])) * e2
    at = k.on("Head", LIPS + ax * CIG_GRIP)
    return k.gripped("Right", "smoke", at, ap(H_, ax), ap(H_, fr)), k.on("Head", LIPS + ax * CIG_L), ap(H_, ax)


def poles(w):
    return POLE_LOW + (POLE_LIP - POLE_LOW) * np.asarray(w)[:, None]


@recipe("Smoke_Hold")
def smoke_hold(name):
    k = shot(name)
    k.hand("Right", "smoke")
    k.arm("Right", *cig_low(k, wave(k.u)), pole=POLE_LOW)
    return k


@recipe("Smoke_Draw", "Smoke_Draw_Zargana")
def smoke_draw(name):
    k = shot(name)
    k.hand("Right", "smoke")
    k.arm("Right", *cig_lip(k)[0], pole=POLE_LIP)
    return k


@recipe("Smoke_TakeOut")
def smoke_out(name):
    """The left hand holds the pack before the chest, the right one pulls a cigarette out (.45 s) and lets the hand sink."""
    k = shot(name)
    f = k.t * 30
    up, fr = unit(A(-.10, .50, .86)), A(.28, .84, -.45)
    tug = np.exp(-((f - 14.5) / 1.6) ** 2)[:, None]
    mid = k.on("Spine2", k.rest_of("Spine2", A(.030, -.370, 1.000))) - up * .010 * tug
    k.hand("Left", k.seconds((0, "loose"), (.20, "packHold"), (.72, "packHold"), (1., "loose")))
    W, D = k.gripped("Left", "packHold", mid, up, fr, along=PACK_H / 2)
    k.act("Left", W, D, hump(f, 0, 8, 21, 30), clear=("body", "head", "legs"), pole=(.85, .25, -.75))
    k.hand("Right", k.seconds((0, "loose"), (.25, "smoke"), (1., "smoke")))
    x = square(fr, up)
    top = mid + up * (.137 - PACK_H / 2) + np.cross(up, x) * 0 + x * .0086
    grab = k.gripped("Right", "smoke", top - up * CIG_GRIP, -up, A(.86, -.42, .10))
    out = k.gripped("Right", "smoke", top - up * CIG_GRIP + up * .100 + A(-.030, 0, 0), A(-.12, -.75, -.60), A(.80, -.50, .22))
    W, D = path(grab, out, ease((f - 13) / 6))
    W2, D2 = path(out, cig_low(k), ease((f - 19) / 11), (-.03, -.03, 0))
    late = f > 19
    W, D = np.where(late[:, None], W2, W), np.where(late[:, None, None], D2, D)
    return k.act("Right", W, D, ease(f / 10), clear=("body", "head", "legs", "arm"), pole=(-.75, .30, -.55))


@recipe("Smoke_Light", "Smoke_Light_Zargana")
def smoke_light(name):
    """The cigarette goes to the lips, the left hand brings the lighter under its tip (flame .45 .. 1.15 s), both sink."""
    k = shot(name)
    f = k.t * 30
    k.hand("Right", "smoke")
    mouth = hump(f, 1, 11, 35, 45)
    lip, tip, ax = cig_lip(k)
    W, D = path(cig_low(k), lip, mouth, (-.045, -.050, 0))
    k.arm("Right", W, D, pole=poles(mouth))
    up, fr = unit(A(.10, .06, 1)), A(-.62, .78, 0)
    x = square(fr, up)
    at = tip - ax * .004 - A(0, 0, .013) - up * WICK[2] - x * WICK[1]
    near = hump(f, 3, 13, 35, 41)
    k.hand("Left", k.seconds((0, "loose"), (.22, "lighter"), (1.2, "lighter"), (1.5, "loose")))
    W, D = k.gripped("Left", "lighter", at + A(.055, -.030, -.115) * (1 - near)[:, None], up, fr)
    k.act("Left", W, D, hump(f, 0, 10, 35, 45), clear=("body",), pole=(.85, .10, -.80), what=("body", "head", "legs", "arm"), bow=(.05, -.15, -.02))
    return soften_in(k, "Left", 72., (.06, 0), (.28, 1), (1.18, 1), (1.42, 0))


@recipe("Smoke_Blow", "Smoke_Blow_Zargana")
def smoke_blow(name):
    k = shot(name)
    f = k.t * 30
    k.hand("Right", "smoke")
    down = ease((f - 1) / 15)
    k.arm("Right", *path(cig_lip(k)[0], cig_low(k), down, (-.06, -.06, 0)), pole=poles(1 - down))
    return k


@recipe("Smoke_Cough", "Smoke_Cough_Zargana")
def smoke_cough(name):
    """He holds the cigarette away and coughs into his left fist."""
    k = shot(name)
    f = k.t * 30
    kick = sum(q * np.exp(-((f - c) / 1.5) ** 2) for c, q in ((5, .8), (15, .9), (26, 1.3)))
    k.hand("Right", "smoke")
    at, a, b = with_chest(k, (-.335, -.330, .900), (-.62, -.40, .68), (.12, -.98, .05))
    side = k.gripped("Right", "smoke", at + A(0, 0, .012) * kick[:, None], a, b)
    e = ease((f - 29) / 13)
    W, D = path(cig_lip(k)[0], side, ease(f / 7), (-.06, -.08, 0))
    W2, D2 = path(side, cig_low(k), e)
    late = f > 7
    k.arm("Right", np.where(late[:, None], W2, W), np.where(late[:, None, None], D2, D), pole=poles(1 - ease(f / 7)))
    H_ = k.D("Head")
    k.hand("Left", k.seconds((0, "loose"), (.20, "fist"), (1.05, "fist"), (1.4, "loose")))
    at = k.on("Head", LIPS + A(.030, -.066, -.030)) + ap(H_, A(0, .008, 0)) * kick[:, None]
    W, D = k.gripped("Left", "fist", at, ap(H_, unit(A(-.30, .25, .90))), ap(H_, A(-.75, .55, .10)))
    return k.act("Left", W, D, hump(f, 0, 7, 31, 42), clear=("head", "body"), pole=(.90, .05, -.62))


@recipe("Smoke_Flick")
def smoke_flick(name):
    k = shot(name)
    f = k.t * 30
    a = cig_low(k)
    at = lambda d, ax, fr: k.gripped("Right", "smoke", *with_chest(k, A(-.245, -.325, .775) + A(*d), ax, fr))
    back, out = at((.020, .055, .085), (-.30, -.20, .93), (.55, -.78, .05)), at((-.070, -.110, .060), (-.45, -.62, .55), (-.10, -.95, -.28))
    W, D = path(a, back, ease(f / 6))
    W2, D2 = path(back, out, np.clip((f - 6) / 4, 0, 1) ** 1.4)
    late = f > 6
    k.hand("Right", k.seconds((0, "smoke"), (.27, "smoke"), (.36, "open*.6+relaxed"), (k.t[-1], "loose")))
    return k.act("Right", np.where(late[:, None], W2, W), np.where(late[:, None, None], D2, D), 1 - ease((f - 11) / 10), pole=POLE_LOW)


def glass(k, way, tip):
    """The right hand round a glass. way: 0 before the chest .. 1 rim at the lower lip; tip: degrees it is tipped"""
    H_ = k.D("Head")
    turn = rot("z", -16.)                                                                           # it comes a little from his right
    a = ap(turn @ rot("x", -np.asarray(tip)), UP)                                                   # from the bottom to the rim: towards his face
    e = ap(turn @ rot("x", -np.asarray(tip)), BACK)                                                 # the edge of the rim that is at the lip
    a1, e1 = ap(H_, a), ap(H_, e)
    lip = k.on("Head", RIM) - e1 * GLASS_R - a1 * (GLASS_H - GRIP_UP)
    at, up = with_chest(k, (-.235, -.285, .945), (.05, -.04, 1))
    w = np.broadcast_to(np.asarray(way, float), (k.n,))
    m = at + (lip - at) * w[:, None] + A(-.02, -.045, 0) * (4 * w * (1 - w))[:, None]
    ax = unit(up + (a1 - up) * w[:, None])
    p = A(-.70, .35, -.70) + (A(-.85, .10, -.45) - A(-.70, .35, -.70)) * w[:, None]
    k.hand("Right", "grip")
    W, D = k.on_bar("Right", m, ax, pole=p)
    k.arm("Right", W, D, pole=p)
    return k


def lap(k):
    """The left hand lies before the belly: right on a stool as well as standing"""
    k.hand("Left", "knee", 1.5, 1)
    W, D = with_chest(k, (.185, -.185, .775), (1, 0, 0))[0], k.aim("Left", A(-.80, -.45, -.12), A(-.15, .75, -.65))
    return k.act("Left", W, D, 1., clear=("body", "legs"), pole=(.95, .35, -.35))


@recipe("Drink_Hold")
def drink_hold(name):
    k = shot(name)
    glass(k, 0., np.zeros(k.n))
    return lap(k)


@recipe("Drink")
def drink(name):
    """One long sip: the rim lies at his lower lip, the glass tips as the head goes back."""
    k = shot(name, trunk=0.)
    s = [(0, 0, 2, 0, 0), (11, 1, 14, 2, 1), (15, 1, 30, 7, 2), (20, 1, 44, 11, 3), (30, 1, 54, 14, 4), (35, .93, 26, 5, 2), (42, .25, 6, -2, 0), (48, 0, 2, 0, 0)]
    n = len(k) - 1
    way, tip, head, chest = (curve([(min(q[0] / n, 1.), float(q[i])) for q in s], k.u) for i in range(1, 5))
    k.spine(IDLE_CHEST @ rot("x", -chest), IDLE_HEAD @ rot("x", -head))
    idle_arms(k)
    glass(k, way, tip)
    return lap(k)


# ================================================================================================ gym, water, floor and the rest
@recipe("Gym_PunchL", "Gym_PunchR")
def punch(name):
    """Fists up before the chin, a straight punch at the moment the old one landed, back to the guard, the arms sink."""
    k = shot(name)
    hit, off = ("Left", "Right") if name.endswith("L") else ("Right", "Left")
    was = take(name)
    q = ap(tr(was.heading()), was.p(hit + "Hand") - was.on("Spine2", k.B.J[hit + "Arm"]))
    t = float(k.t[np.argmin(q[:, 1])])                                                              # furthest forward
    e = k.t[-1]
    k.note.append("the punch lands at %.2f s of %.2f" % (t, e))
    g = ((-.07, .27, .03), (-.18, .55, .85), (-.95, .10, -.25))
    keys = [(max(t - .10, .06), *g), (t, (-.075, .485, .06), (-.10, 1, .02), (-.35, .0, -.95)), (t + .05, (-.075, .470, .06), (-.10, 1, .02), (-.35, .0, -.95)), (min(t + .20, e), *g)]
    end = min(t + .24, e - .16)
    for s in BOTH:
        k.hand(s, k.seconds((0, "loose"), (max(t - .12, .05), "fist"), (end, "fist"), (e, "loose")))
    W, D = k.way(hit, keys)
    k.act(hit, W, D, k.weight((0, 0), (max(t - .10, .06), 1), (end, 1), (e, 0)), pole=(.75 * SG[hit], .45, -.75), bow=(.07 * SG[hit], -.08, 0))
    W, D = k.way(off, [(0, (-.08, .235, .035), (-.20, .45, .9), (-.95, .10, -.2))])
    k.act(off, W, D, k.weight((0, 0), (max(t - .08, .08), 1), (end, 1), (e, 0)), pole=(.75 * SG[off], .45, -.75), bow=(.07 * SG[off], -.08, 0))
    return k


@recipe("Gym_Curl")
def gym_curl(name):
    k = take(name)
    k.hand("Right", "grip")
    again(k, "Right", pole=(-.45, .8, -.9), out=None)
    soften(k, "Right", 30.)
    idle_arms(k, ("Left",))
    k.hand("Left", "loose")
    return k


@recipe("Gym_Dips")
def gym_dips(name):
    k = take(name)
    for s in BOTH:
        same_bar(k, s, pole=(.45 * SG[s], 1, -.05), x=.32)                                         # DipsHand in GymStation.cpp: where the real bars are
    return k


# on his back: the arms on the floor beside him, a little bent, the fists on their edge (outward, forward = away from the floor, up = to the head)
LIES = dict(u=(.60, -.17, -.78), f=(.42, -.05, -.90), h=(.36, -.05, -.93), p=(-.90, .10, -.42))
IDLE_ARM = dict(u=(.17, -.18, -.97), f=(-.12, .32, -.94), h=(-.10, .40, -.91), p=(-.97, .05, .12))


def from_idle(k, side, seconds, back=None):
    """The arm comes out of Idle's in the first `seconds` (back: and is in Idle's again at the end)"""
    now = k.keep(side)
    idle_arms(k, (side,))
    was = k.keep(side)
    k.mix(side, now, np.ones(k.n))
    w = ease(k.t / seconds) if seconds else np.ones(k.n)
    if back:
        w = w * ease((k.t[-1] - k.t) / back)
    for b in now:
        j = k.B.par[k.i(side + b)]
        k.face(side + b, k.G[:, j, :3, :3] @ k.B.R0[j].T @ blend(was[b], now[b], w))
    return k


def above(k, side, z=.050):
    """No wrist under the floor"""
    W = k.p(side + "Hand")
    if W[:, 2].min() < z:
        S, E = k.p(side + "Arm"), k.p(side + "ForeArm")
        pole = ap(tr(k.D("Spine2")), unit(E - (S + W) / 2))
        W[:, 2] = z + K.soft(np.maximum(W[:, 2] - z, 0), 1.5, k.loop)
        k.arm(side, W, k.D(side + "Hand"), pole=pole, clav=False, quiet=True)
    return k


@recipe("Tased_Fall")
def tased_fall(name):
    """The arms jerk up with clawed fingers, he goes over backwards, they drop to the floor beside him."""
    k = take(name)
    e = k.t[-1]
    for s in BOTH:
        q = .0 if s == "Right" else .025
        k.hand(s, k.seconds((0, "loose"), (.10, "claw*.8+open"), (.42, "claw*.7+open"), (.62, "fist*.6+claw"), (e, "fist*.7+claw")))
        k.limb(s, [(t / e, d) for t, d in ((0, IDLE_ARM), (.12 + q, dict(u=(.62, .42, -.62), f=(.12, .78, .60), h=(.02, .62, .78), p=(-.35, .70, -.55))), (.30 + q, dict(u=(.80, .36, -.42), f=(.38, .66, .64), h=(.30, .55, .78), p=(-.35, .75, -.50))),
                   (.47 + q, dict(u=(.80, .22, -.55), f=(.60, .52, -.10), h=(.55, .50, -.05), p=(-.60, .40, -.65))), (.60 + q, dict(u=(.66, -.05, -.74), f=(.50, .12, -.85), h=(.45, .15, -.87), p=(-.85, .10, -.45))), (.68 + q, dict(LIES, f=(.45, .05, -.89))), (e, LIES))], clear=("body", "head", "legs"))
        above(k, s)
        from_idle(k, s, .08)
    return k


@recipe("Tased_Loop")
def tased_loop(name):
    """He lies there and trembles: the arms stay beside him on the floor."""
    k = take(name)
    for i, s in enumerate(BOTH):
        r = np.random.default_rng(7 + i)
        k.hand(s, [(0, "fist*.7+claw"), (.25, "fist*.5+claw"), (.5, "fist*.75+claw"), (.75, "fist*.55+claw"), (1, "fist*.7+claw")])
        keys = []
        for j in range(12):
            a, b = r.normal(0, .035, 3), r.normal(0, .075, 3)
            keys.append((j / 12, dict(u=tuple(A(*LIES["u"]) + (a if j else 0)), f=tuple(A(*LIES["f"]) + (b if j else 0)), h=tuple(A(*LIES["h"]) + (b if j else 0)), p=LIES["p"])))
        k.limb(s, keys + [(1, keys[0][1])], sigma=0.)
        above(k, s)
    return k


@recipe("Tased_GetUp")
def tased_up(name):
    """Sits up, pushes himself off the floor with both hands beside him, rises over his knees into Idle."""
    k = take(name)
    e = k.t[-1]
    q = int(round(.42 * 30))
    for s in BOTH:
        sg = SG[s]
        k.hand(s, k.seconds((0, "fist*.7+claw"), (.20, "flat*.6+open"), (.56, "flat*.6+open"), (.80, "loose"), (e, "loose")))
        k.limb(s, [(0, LIES), (1, LIES)])
        W0, D0 = k.p(s + "Hand").copy(), k.D(s + "Hand")
        S = k.p(s + "Arm")
        floor = A(S[q, 0] + sg * .13, S[q, 1] + .03, .062)                                          # where the hand stands on the floor
        flat = k.aim(s, A(.80 * sg, -.55, -.02), A(0, .05, -1))
        w = ease(k.t / .24)
        W = W0[:1] + (floor - W0[:1]) * w[:, None] + A(0, 0, .10) * (4 * w * (1 - w))[:, None]
        D = blend(D0[:1].repeat(k.n, 0), np.broadcast_to(flat, (k.n, 3, 3)), w)
        T = k.heading()
        knee = k.p(s + "Leg")
        W1 = knee + A(sg * .06, -.01, .115)                                                         # then over the knees
        D1 = k.aim(s, A(-.25 * sg, -.85, -.45), A(-.05 * sg, .35, -.92))
        v = ease((k.t - .54) / .18)
        W = W + (W1 - W) * v[:, None] + A(sg * .06, 0, .05) * (4 * v * (1 - v))[:, None]
        D = blend(D, np.broadcast_to(D1, (k.n, 3, 3)), v)
        W = k.push_out(s, W, D)
        k.arm(s, W, D, pole=(.75 * sg, 1, -.1))
        soften(k, s, 62.)
        now = k.keep(s)
        idle_arms(k, (s,))
        was = k.keep(s)
        x = ease((e - k.t) / .34)
        for b in now:
            j = k.B.par[k.i(s + b)]
            k.face(s + b, k.G[:, j, :3, :3] @ k.B.R0[j].T @ blend(was[b], now[b], x))
    return k


@recipe("Faint")
def faint(name):
    """The old way down; on the floor the arms lie beside him instead of being rolled up under him."""
    k = take(name)
    for s in BOTH:
        k.hand(s, "loose")
        repair(k, s, most=50.)
        was = k.keep(s)
        k.limb(s, [(0, LIES), (1, LIES)])
        above(k, s)
        k.mix(s, was, ease((k.t - 1.10) / .40))
    return k


@recipe("Lie_Bed")
def lie_bed(name):
    """On his back: the right hand rests on the belly and goes with his breath, the left arm lies close beside him (the mattress is narrow)."""
    k = take(name)
    BED = dict(u=(.32, -.20, -.93), f=(.06, -.02, -1), h=(.02, .02, -1), p=(-.95, -.15, .05))
    k.hand("Left", "loose", 1.5, 1)
    k.limb("Left", [(0, BED), (1, BED)], clear=("body", "legs"))
    above(k, "Left")
    k.hand("Right", "knee", 1.5, 1)
    C = k.D("Spine2")
    W, D = k.on("Spine2", A(-.150, -.175, .850)), C @ k.aim("Right", A(.93, -.10, -.35), A(.05, 1, -.05))
    W = k.push_out("Right", W, D, way=ap(C, FRONT))
    k.arm("Right", W, D, pole=(-.9, .35, -.3))
    return k


@recipe("Fish_Cast", "Fish_Wait", "Fish_Reel")
def fish(name):
    """Both hands on the rod, its butt at the belt: the right fist above the reel, the left one at the reel's knob; the cast goes back over the right shoulder and forward."""
    k = shot(name)
    e = k.t[-1]
    at, up, gap = (-.01, .375, -.23), (.03, .52, .85), -.105
    keys = [(0, at, up, gap), (e, at, up, gap)]
    if name == "Fish_Cast":
        keys[1:1] = [(.24, (-.19, .25, .0), (-.10, -.40, .91), gap), (.34, (-.17, .30, .02), (-.10, .10, .99), gap), (.44, (-.08, .42, -.10), (0, .88, .47), gap), (.62, (-.04, .39, -.20), (.02, .72, .69), gap)]
    two_hands(k, keys, np.ones(k.n), np.ones(k.n))
    k.hand("Left", "grip")
    if name == "Fish_Reel":
        T, C = k.heading(), middle(k)
        m, ax, sd = C + ap(T, A(at[0], -at[1], at[2])), ap(T, unit(A(up[0], -up[1], up[2]))), ap(T, A(1, 0, 0))
        q = (TAU * k.u)[:, None]
        k.arm("Left", *k.on_bar("Left", m - ax * .100 + sd * .02 + (ax * np.cos(q) + np.cross(sd, ax) * np.sin(q)) * .032, ax, pole=(.75, .3, -.6)), pole=(.75, .3, -.6))
    return k


@recipe("Swim", "Lockpick", "ArmWrestle")
def rest(name):
    k = take(name)
    for s in BOTH:
        W = k.p(s + "Hand")
        repair(k, s, W=W, most=50., out=None if name in ("ArmWrestle",) else ("body", "head", "legs"))
    return k


# ================================================================================================ the run
# The sellers are played without the game's graph, so what it does with the arms of heavy bodies is part of their clips: fat, belly and bulk of their looks (presets in Tools/UE5/avatar_g161.json)
SELLERS = dict(Trader_Canteen=(.5, .4, 0.), Trader_Drunkard=(.6, .5, 0.), Trader_Mafia=(.6, 0., .3), Trader_GuardShip=(0., .4, 0.))


def make(name):
    k = RECIPES[name](name)
    for who, shape in SELLERS.items():
        if name.startswith(who):
            k.G = K.off_body(Take.B, k.G, *shape)
    for n in k.note:
        print("   ", name, n)
    if k.loop:
        k.G[-1] = k.G[0]
    return k


class Writer:
    """Writes a clip on the armature of the V3 prisoners (the skeleton all clips are imported on)."""
    def __init__(self):
        import bpy
        import build_prisoner_v3_carry_shove as base
        import refresh_clips_g55 as R
        self.base, self.rig = base, R.Rig()
        self.sc = bpy.context.scene

    def __call__(self, k):
        folder, name = Q.file_of(k.name)
        B = Take.B
        G = np.stack([k.G[:, B.names.index(n)] for n in self.rig.names], 1)
        G[..., 0, 3] += Q.CX
        self.base.RIG_DIR = os.path.join(Q.ART, folder)
        r = self.sc.render
        r.fps, r.fps_base = 30, 1.0                                                                 # every FBX that is read changes it
        self.rig.write(G, name)


def begin(writer=True):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w = Writer() if writer else None
    B = Q.Body()
    K.setup(B, Q.Arms(B))
    return B, w


if __name__ == "__main__":
    O = Q.options()
    B, write = begin(O.get("write", "1") != "0")
    want = O["only"].split(",") if "only" in O else [c for c in Q.all_clips() if c in RECIPES]
    rad, rows, shown = Q.finger_radii(), [], []
    for c in want:
        k = make(c)
        rows.append((c, Q.audit(B, Take.arms, k.clip(), 2, rad)))
        print(Q.line(*rows[-1]), flush=True)
        if write:
            write(k)
        shown.append((c, list(k.G[Q.moments(k, 6)])))
    if "pics" in O:
        for i in range(0, len(shown), 3):
            Q.draw(B, shown[i:i + 3], os.path.join(O["pics"], "n_%02d.jpg" % (i // 3)), turn=(24, 90))
    print("DONE", len(rows), "clips; without a recipe:", " ".join(c for c in Q.all_clips() if c not in RECIPES))

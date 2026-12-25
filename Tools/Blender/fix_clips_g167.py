"""
G-167: new arms and hands, and where it was needed a new trunk, for every clip of the shared body: 83 of the prisoners, 10 of the guards, 13 of the traders.

  blender -b --factory-startup -P Tools/Blender/fix_clips_g167.py -- [only=Run,Walk] [pics=<folder>] [write=0]

It always starts from the clips as they were before G-167 (commit SOURCE, copies in Saved/G167), so it can be run again and again. Length, name and the hips and legs of the walks stay.
How a clip is made is written in RECIPES at the end: what the hands do, the rest is worked out by arms_g167.py. Measured with audit_clips_g167.py.
"""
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
def idle(name):
    """Breathes three times, shifts his weight a little, looks to his left, down, to his right."""
    k = Take.new(name, len(old(name)), True)
    u = k.u
    look = lambda a, b: ease((u - a) / .07) * ease((b - u) / .07)
    l1, l2, l3 = look(.12, .36), look(.48, .62), look(.68, .90)
    away = ease((u - .40) / .10) * ease((.97 - u) / .10)                                           # the weight comes nearly to the middle
    br = wave(u, 3, .05)
    stand(k, shift=.017 - .013 * away + .0015 * wave(u, 2), tilt=4 - 3.0 * away, low=.010 + .003 * (.5 - .5 * wave(u, 3, .3)))
    yaw = 5 * l1 - 5 * l3
    chest = rot("z", yaw * .6 + 1.2 * wave(u, 1, .1)) @ rot("y", 1.0 - .8 * away) @ rot("x", -5.0 - 1.3 * br)
    head = rot("z", 17 * l1 - 19 * l3 + 2 * wave(u, 1, .3)) @ rot("y", 1.5 - 2.5 * l1 + 2.5 * l3) @ rot("x", -.5 - 1. * l1 + 9 * l2 + 1.0 * l3 + .7 * wave(u, 3, .2))
    k.spine(chest, head)
    for s, ph in (("Left", .0), ("Right", .22)):
        k.hand(s, "loose", 3, 3, ph)
        lazy = wave(u, 1, .15 + ph)
        k.hang(s, out=9.5 + .7 * br + (0 if s == "Left" else 1.5), fwd=-15 + 1.6 * lazy + (0 if s == "Left" else 3), flex=33 + 2.5 * wave(u, 2, .1 + ph) + (0 if s == "Left" else 5), inward=16, wrist=8 + 2 * wave(u, 3, .3 + ph), back=7 - 1.0 * br)
    return k


def idle_arms(k, only=BOTH, amount=0., right=0., **o):
    """The arms of Idle on whatever the trunk does now, with a breath of life."""
    for s, ph in (("Left", .0), ("Right", .22)):
        if s in only:
            r = s == "Right"
            a = amount * wave(k.u, 1, ph)
            q = dict(out=9.5 + 1.5 * r, fwd=-15 + 3 * r + a, flex=33 + 5 * r + a, inward=16, wrist=8, back=7)
            q.update(o)
            k.hang(s, **q)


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
def walk(name):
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
        k.hand(s, "loose", 4, 1)
        f = a * s1(.03)
        k.hang(s, out=9, fwd=-5 + 19 * f, flex=17 + 15 * (a * s1(.08) + 1) / 2, inward=6 + 14 * np.clip(f, -.4, 1), wrist=8 + 9 * a * s1(.14), back=5, follow=.6)
    return k


@recipe("Run")
def run(name):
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
        k.hand(s, "fist*.8+relaxed", 3, 1)
        k.hang(s, out=13, fwd=-19 + 32 * f, flex=90 + 6 * f, inward=16 + 10 * f, wrist=4 + 5 * a * s1(.12), turn_=10, back=4, follow=.7)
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
        k.hang(s, out=17, fwd=4 + 15 * f, flex=66 + 10 * a * s1(.08), inward=20 + 8 * f, wrist=10 + 6 * a * s1(.14), turn_=12, back=2, follow=.55)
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
def jump(name):
    """The arms go back, then swing forward and up; the first 0.3 s are the take-off in the game, FallLoop follows."""
    k = take(name)
    c = curve([(0, -5.), (.10, 13.), (.28, -4.), (.55, 3.), (.85, 6.), (1, -5.)], k.u)
    k.spine(rot("x", c), rot("x", curve([(0, -.5), (.10, 4.), (.28, -7.), (.55, 5.), (1, -.5)], k.u)))
    for s in BOTH:
        d = .02 * (s == "Left")
        k.hand(s, [(0, "loose"), (.12, "loose"), (.30, "open*.6+loose"), (.7, "open*.4+loose"), (1, "loose")])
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


# ================================================================================================ the run
def make(name):
    k = RECIPES[name](name)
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

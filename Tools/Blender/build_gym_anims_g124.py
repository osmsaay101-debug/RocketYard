"""G-124: what a prisoner does with the gym equipment of the dorm yard, on the 65-bone prisoner skeleton, 30 fps, no root motion.

Scrub clips (1 s, 31 frames; the game sets the time = how far the repetition is, so the way between both ends is even):
  Anim_Prisoner_V3_Gym_PullUp        frame 0 hangs with long arms, frame 30 the chin is over the bar
  Anim_Prisoner_V3_Gym_Dips          frame 0 on straight arms, frame 30 deep between the bars
  Anim_Prisoner_V3_Gym_Bench         frame 0 the bar at arms' length, frame 30 on the chest
Normal clips:
  Anim_Prisoner_V3_Gym_DumbbellHold  2 s loop, only the right arm counts (from RightShoulder down): a dumbbell hangs in the fist
  Anim_Prisoner_V3_Gym_Curl          1.2 s, upper body: from the hold up to the shoulder (squeezed at 0.55 s) and down again
  Anim_Prisoner_V3_Gym_PunchR / L    0.47 s (14 frames), upper body: the fist is furthest out at frame 4 (0.133 s)

The origin of the scrub clips is the seat point on the ground, he faces Blender -Y, his left is +X. Everything below is written in the seat's
Unreal axes: cm, (forward, right, up). Both looks of the prisoner have the same joints, so one clip fits both; only their skin differs.

  blender -b --factory-startup -P Tools/Blender/build_gym_anims_g124.py -- [clip=pullup,dips,bench,hold,curl,punchr,punchl] [export=0]
          [out=<folder: sheets, numbers, paths.json>] [who=Prisoner_G50_1,Zargana] [px=360, 0: numbers only] [frames=0,15,30] [skin=1: also how deep the arms are in the body]
"""
import json
import math
import os
import sys
import types

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_push_anims_g73 as P73  # noqa: E402
import build_vacuum_anims_g83 as V83  # noqa: E402
import hand_g55 as H  # noqa: E402
from build_push_anims_g73 import A, SIDES, TAU, X, Y, Z, Body, Pose, euler, rot, smooth, unit  # noqa: E402
from build_tuktuk_anims_g102 import cm, m, tube  # noqa: E402
from build_vacuum_anims_g83 import Fist, G50, squeezed  # noqa: E402

O, RC, base = P73.O, P73.RC, P73.base
N = types.SimpleNamespace
PRE, CX = P73.PRE, RC.CX
GYM = os.path.join(base.ROOT, "SourceArt", "Art", "DormIsland")
LAST = 30
# the bars: middle, half the distance of the hands, radius
PULL, PULL_HAND, PULL_R = A(0, 0, 235), 24., .017
DIPS_Y, DIPS_Z, DIPS_R = 27.5, 123., .021
BENCH0, BENCH1, BENCH_HAND, BENCH_R = A(1, 0, 122), A(4, 0, 94), 42., .014
GRIP_R = .0145                                                                                     # handle of a dumbbell
EYES = {"Prisoner_G50_1": A(0, -.170, 1.503), "Zargana": A(0, -.180, 1.440)}                       # between the eyes, rest pose


def mix(a, b, u):
    return tuple(p + (q - p) * u for p, q in zip(a, b))


class Gym:
    def __init__(self, body):
        self.b, self.fists = body, {}

    def fist(self, s, r):
        if (s, r) not in self.fists:
            f = Fist(self.b, s, (r, r), "")
            self.fists[s, r] = (f, f.close())
        return self.fists[s, r]

    def trunk(self, c):
        """pelvis, waist, chest, head: (pitch, yaw, roll) in the world, pitch > 0 forward; blades {s: (forward, up)}; shoulders: where the middle
        between the two shoulder joints is"""
        b, P = self.b, Pose(self.b)
        P.face("Hips", euler(*c.pelvis))
        P.face("Spine", euler(*mix(c.pelvis, c.waist, .5)))
        P.face("Spine1", euler(*c.waist))
        P.face("Spine2", euler(*c.chest))
        P.face("Neck", euler(*mix(c.chest, c.head, .5)))
        P.face("Head", euler(*c.head))
        C = euler(*c.chest)
        for side, s in SIDES:
            f, u = c.blades[s]
            P.turn(side + "Shoulder", C @ rot(Z, -s * f) @ rot(Y, -s * u) @ C.T)
        P.move(m(A(*c.shoulders)) - (P.at("LeftArm") + P.at("RightArm")) / 2)
        return P

    def hold(self, P, s, r, at, thumb, hint, bend=0., turn=0.):
        """The fist round a bar. The knuckles go on from the forearm as far as the bar allows; bend: how far the hand is bent to its back (degrees);
        hint: where the elbow goes; turn: the knuckles this much more round the bar"""
        side = "Left" if s > 0 else "Right"
        f, fingers = self.fist(s, r)
        at, thumb, hint, j = m(A(*at)), unit(m(A(*thumb))), m(A(*hint)), self.b.joint
        root, a, b = P.at(side + "Arm"), np.linalg.norm(j(side + "ForeArm") - j(side + "Arm")), np.linalg.norm(j(side + "Hand") - j(side + "ForeArm"))
        elbow = root
        for _ in range(24):
            R = f.turn(thumb, rot(thumb, s * bend + turn) @ unit(at - elbow))
            w = at - R @ f.centre
            d = w - root
            l = min(np.linalg.norm(d), (a + b) * .999)
            line = unit(d)
            along = (a * a - b * b + l * l) / (2 * l)
            sd = unit(hint - line * (hint @ line))
            elbow = root + line * along + sd * math.sqrt(max(a * a - along * along, 0))
        full = P.arm(side, w, R, hint)
        P.fingers(side, squeezed(fingers, 2.))
        return full

    def dangle(self, P, s, thigh, out, knee, cross, point):
        """A free leg: thigh = degrees forward from straight down, knee = how far it is bent, cross = where the ankle is sideways (cm to his
        left), point = the toes stretched"""
        side, j = "Left" if s > 0 else "Right", self.b.joint
        a, b = np.linalg.norm(j(side + "Leg") - j(side + "UpLeg")), np.linalg.norm(j(side + "Foot") - j(side + "Leg"))
        hip, t, o = P.at(side + "UpLeg"), math.radians(thigh), math.radians(out)
        way = A(s * math.sin(o), -math.sin(t) * math.cos(o), -math.cos(t) * math.cos(o))
        kn = hip + a * way
        q = math.radians(thigh - knee)
        x = (cross / 100 - kn[0]) / b
        k = math.sqrt(max(1 - x * x, .01))
        ankle = kn + b * A(x, -math.sin(q) * k, -math.cos(q) * k)
        P.limb(side + "UpLeg", side + "Leg", side + "Foot", ankle, way + A(0, -.2, .2), Y)
        P.face(side + "Foot", P.turned(side + "Leg") @ rot(X, point))
        P.face(side + "ToeBase", P.turned(side + "Foot") @ rot(X, 6))

    def stand(self, P, c):
        me = N(b=self.b)
        out = []
        for side, s in SIDES:
            ball, pitch, toe, o, knee = c.feet[s]
            out.append(P73.Pusher.foot(me, P, side, s, m(A(*ball)), pitch, toe, o, knee=knee))
        return out


# ------------------------------------------------------------------------------------------------ the three scrub clips
def pullup(g, u):
    """The body goes up behind the bar with the chest lifted: his big head has to pass it"""
    c = N(pelvis=mix((4, 0, 0), (2, 0, 0), u), waist=mix((-6, 0, 0), (-11, 0, 0), u), chest=mix((-14, 0, 0), (-22, 0, 0), u))
    c.head = mix((-16, 0, 0), (-24, 0, 0), u)
    up = 34 - 34 * u
    c.blades = {1: (6 - 4 * u, up), -1: (6 - 4 * u, up)}
    c.shoulders = A(-27.5 - 1.5 * u - 4.0 * math.sin(math.pi * u), 0, 180.5 + 31 * u)
    P = g.trunk(c)
    full = [g.hold(P, s, PULL_R, PULL + A(0, -s * PULL_HAND, 0), (0, s, 0), (-6 - 26 * u, -s * (30 - 6 * u), -20 - 30 * u), 8 * u) for _, s in SIDES]
    g.dangle(P, 1, 8 + 4 * u, 1, 80, -4.5, 26)
    g.dangle(P, -1, 3 + 4 * u, 1, 95, 4.5, 30)
    return P, full


def dips(g, u):
    c = N(pelvis=mix((2, 0, 0), (17, 0, 0), u), waist=mix((3, 0, 0), (21, 0, 0), u), chest=mix((2, 0, 0), (24, 0, 0), u), head=mix((-2, 0, 0), (4, 0, 0), u))
    up = -8 + 24 * u
    c.blades = {1: (4 - 6 * u, up), -1: (4 - 6 * u, up)}
    c.shoulders = mix((-1, 0, 184), (12, 0, 158), u)
    P = g.trunk(c)
    full = [g.hold(P, s, DIPS_R, (0, -s * DIPS_Y, DIPS_Z), (1, 0, 0), (-40, -s * (44 - 27 * u), -4), 48) for _, s in SIDES]
    g.dangle(P, 1, 2 + 14 * u, -9 + 11 * u, 80, -4.5, 26)
    g.dangle(P, -1, -3 + 14 * u, -9 + 11 * u, 96, 4.5, 30)
    return P, full


def bench(g, u):
    """On his back. His legs are 55 cm long, the pelvis lies 67 cm high: the balls of the feet stand on the ground, the heels are up."""
    c = N(pelvis=(-90, 0, 0), waist=mix((-89, 0, 0), (-87, 0, 0), u), chest=mix((-89, 0, 0), (-86, 0, 0), u), head=(-99, 0, 0))
    f, w = 16 - 24 * u, 2 - 4 * u
    c.blades = {1: (f, w), -1: (f, w)}
    c.shoulders = mix((2, 0, 64.5), (2, 0, 60), u)
    c.feet = {s: ((69, -s * 33, 0), 36, 0, 14, .55) for s in (1, -1)}
    P = g.trunk(c)
    bar = A(*mix(BENCH0, BENCH1, u))
    full = [g.hold(P, s, BENCH_R, bar + A(0, -s * BENCH_HAND, 0), (0, s, 0), (14, -s * 26, -26), 12) for _, s in SIDES]
    full += g.stand(P, c)
    return P, full


# ------------------------------------------------------------------------------------------------ the upper body, standing
def upright(g):
    """Frame 0 of Idle: what these clips begin and end in"""
    if not hasattr(g, "idle"):
        W = RC.read_clip(os.path.join(base.RIG_DIR, "Anim_Prisoner_V3_Idle.fbx"), g.b.names)
        W[:, :, 0, 3] -= CX
        L = V83.locals_of(g.b, W[:1])
        g.idle = V83.world_of(g.b, L)[0]
    P = Pose(g.b)
    P.G = g.idle.copy()
    return P


def nudge(P, c):
    """The body turned a little from Idle: c = {bone: (pitch, yaw, roll)}"""
    for n in ("Spine", "Spine1", "Spine2", "Neck", "Head", "LeftShoulder", "RightShoulder"):
        if n in c:
            P.turn(n, euler(*c[n]))


HANG = A(3, 37.5, 50.5)                                                                            # the fist with the dumbbell beside the thigh


def carry(g, P, breath=0.):
    P.turn("RightShoulder", rot(Y, -3 - .8 * breath))
    return g.hold(P, -1, GRIP_R, HANG + A(0, .15 * breath, .25 * breath), (1, 0, .02), (-26, 14, -6), 0)


def hold(g, u):
    P = upright(g)
    return P, [carry(g, P, math.sin(TAU * u))]


def local(g, P):
    return V83.locals_of(g.b, P.G[None])[0]


def quats(L):
    return [Matrix(M[:3, :3].tolist()).to_quaternion() for M in L]


def composed(g, L, Q):
    L = L.copy()
    L[:, :3, :3] = [np.array(q.to_matrix()) for q in Q]
    return V83.world_of(g.b, L[None])[0]


def blend(g, a, b, t):
    """Between two poses (local matrices), bone by bone"""
    return composed(g, a * (1 - t) + b * t, [p.slerp(q, t) for p, q in zip(quats(a), quats(b))])


def through(g, a, h, b, w):
    """A smooth way from pose a over h (w = .5) to b: a parabola in the turns measured from a"""
    Q = []
    for qa, qh, qb in zip(quats(a), quats(h), quats(b)):
        def vec(q):
            d = qa.inverted() @ q
            d = -d if d.w < 0 else d
            return Vector(d.to_exponential_map())
        v = vec(qh) * (4 * w * (1 - w)) + vec(qb) * (w * (2 * w - 1))
        Q.append(qa @ Quaternion(v) if v.length > 1e-9 else qa)
    return composed(g, a, Q)


def lifted(g, w):
    """Key poses of the curl: w = 0 beside the thigh, .5 the forearm level, 1 at the shoulder"""
    P = upright(g)
    if w == 0:
        carry(g, P)
        return P
    nudge(P, dict(Spine=(-1.5 * w, 0, 1.2 * w), Spine1=(-2.0 * w, -1.5 * w, 1.5 * w), Spine2=(-1.0 * w, -1.5 * w, 1.0 * w), Head=(3.0 * w, -5 * w, -1.5 * w), LeftShoulder=(0, 0, 1.5 * w)))
    P.turn("RightShoulder", rot(Y, -3 - 2 * w))
    at, thumb, hint, turn = {.5: (A(25, 42, 83), A(-.12, .42, .90), (-26, 16, -30), 0), 1: (A(23, 37, 113), A(-.38, .92, .06), (-4, 14, -40), -14)}[w]
    g.hold(P, -1, GRIP_R, at, thumb, hint, turn)
    return P


def curl(g):
    a, h, b = (local(g, lifted(g, w)) for w in (0, .5, 1))
    G = []
    for f in range(37):
        # 0..15 up, squeezed at 16.5, 19..36 down again, a little slower at the end
        w = smooth(f / 15.5) if f < 16.5 else 1 - smooth((f - 18.5) / 17.5)
        w += .035 * math.exp(-((f - 16.5) / 1.8) ** 2) * (1 if 11 < f < 22 else 0)
        G.append(through(g, a, h, b, w))
    G[-1] = G[0].copy()
    return np.array(G)


def struck(g, s, hit, wind=0.):
    """A moment of the punch: s = the side that hits (1 left, -1 right); hit: 0 .. 1 how far the arm is out; wind: 1 = it started beside the ribs,
    0 = from the chin. The other fist guards the chin."""
    side, o = ("Left", "Right") if s > 0 else ("Right", "Left")
    big = 1. if s < 0 else .85
    P = upright(g)
    y = -s * (38 * hit - 12 * wind * (1 - hit)) * big                                             # > 0 turns to his left
    p = 10 * hit * big - 2 * wind * (1 - hit)
    nudge(P, dict(Spine=(p * .4, y * .30, 0), Spine1=(p * .4, y * .35, 0), Spine2=(p * .3, y * .35, s * 2 * hit), Neck=(-p * .3, -y * .45, 0), Head=(-p * .5 + 3, -y * .52, -s * 8 * hit)))
    C = P.turned("Spine2")
    chin = lambda z: (A(35, -z * 17, 124), A(-.35, z * .35, 1), A(-10, -z * 22, -40))              # thumb up and in
    ribs = lambda z: (A(20, -z * 29, 113), A(-.25, z * .75, .70), A(-30, -z * 24, -18))
    out = lambda z: (A(57.5, -z * 1.5, 133), A(-.05, z * 1, -.02), A(-6, -z * 30, -12))            # straight ahead, the back of the hand up
    for sd, k in ((side, 1), (o, 0)):
        z = 1 if sd == "Left" else -1
        P.turn(sd + "Shoulder", C @ rot(Z, -z * (30 * hit * k + 8 - 8 * wind * (1 - hit) * k)) @ rot(Y, -z * (10 * hit * k + 4)) @ C.T)
        a, b = (ribs(z) if wind else chin(z)) if k else chin(z), out(z)
        at, thumb, hint = (p_ + (q - p_) * hit * k for p_, q in zip(a, b))
        full = g.hold(P, z, GRIP_R, at, thumb, hint)
        P.fingers(sd, H.POSES["fist"])
        if hit in (0, 1):
            print("NUM punch key %s hit %.1f wind %.1f: arm straight %.3f" % (sd, hit, wind, full))
    return P


def punch(g, s):
    rest, wind, out, back = local(g, upright(g)), local(g, struck(g, s, 0, 1)), local(g, struck(g, s, 1, 1)), local(g, struck(g, s, 0))
    other = g.b.kids[g.b.ix["RightShoulder" if s > 0 else "LeftShoulder"]]
    G = []
    for f in range(15):
        if f <= 1.5:
            q = blend(g, rest, wind, .95 * smooth(f / 1.7))
        elif f <= 4:
            q = struck(g, s, ((f - 1.3) / 2.7) ** 1.3, 1).G                                       # still fast when it lands
        elif f <= 9:
            q = blend(g, out, back, smooth((f - 4.4) / 4.8))
        else:
            q = blend(g, back, rest, smooth((f - 8.6) / 5.4))
        if f < 5:                                                                                  # the other fist needs longer to the chin
            L = V83.locals_of(g.b, q[None])[0]
            K = L.copy()
            K[other] = (wind if f < 1.5 else L)[other]
            h = V83.locals_of(g.b, blend(g, rest, K, smooth((f + .6) / 5.2) if f else 0)[None])[0]
            L[other] = h[other]
            q = V83.world_of(g.b, L[None])[0]
        G.append(q)
    return np.array(G)


CLIPS = {
    "pullup": ("Anim_Prisoner_V3_Gym_PullUp", pullup, LAST), "dips": ("Anim_Prisoner_V3_Gym_Dips", dips, LAST), "bench": ("Anim_Prisoner_V3_Gym_Bench", bench, LAST),
    "hold": ("Anim_Prisoner_V3_Gym_DumbbellHold", hold, 60), "curl": ("Anim_Prisoner_V3_Gym_Curl", None, 36),
    "punchr": ("Anim_Prisoner_V3_Gym_PunchR", None, 14), "punchl": ("Anim_Prisoner_V3_Gym_PunchL", None, 14)}
SCRUB = ("pullup", "dips", "bench")
KEYED = {"curl": curl, "punchr": lambda g: punch(g, -1), "punchl": lambda g: punch(g, 1)}


def frames_of(g, key):
    name, fn, n = CLIPS[key]
    if key in KEYED:
        G = KEYED[key](g)
        full = [[0]]
    else:
        G, full = [], []
    for i in range(0 if key in KEYED else n + 1):
        P, f = fn(g, i / n)
        G.append(P.G)
        full.append(f)
    full = np.array(full)
    print("NUM %s: %d frames, limbs straight %s" % (name, n, ", ".join("%.3f..%.3f" % (c.min(), c.max()) for c in full.T)))
    G = np.array(G)
    ang = np.array([[math.degrees(Matrix((a[:3, :3].T @ b[:3, :3]).tolist()).to_quaternion().angle) for a, b in zip(G[f], G[f + 1])] for f in range(n)])
    ang = np.minimum(ang, 360 - ang)
    k = int(ang.max(0).argmax())
    print("NUM   fastest bone %s %.1f degrees a frame (frame %d); hands %.1f" % (g.b.names[k][len(PRE):], ang.max(), ang[:, k].argmax(), max(ang[:, g.b.ix[s + "Hand"]].max() for s in ("Left", "Right"))))
    return G


# ------------------------------------------------------------------------------------------------ looking and measuring
def model(name, turn=True):
    """A model of the gym as it stands round the seat point (Unreal X of the model = the seat's X)"""
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(GYM, name + ".fbx"))
    ob = None
    for o in [o for o in bpy.data.objects if o not in old]:
        if o.type != "MESH" or o.name.startswith("UCX") or ob:
            bpy.data.objects.remove(o)
            continue
        ob = o
    M = ob.matrix_world.copy()
    ob.parent = None
    ob.matrix_world = Matrix()
    ob.data.transform(M)
    ob.data.materials.clear()
    ob.data.materials.append(P73.material(None, (.36, .44, .52, 1)))
    return ob


def props(key, frame):
    steel, blue = (.62, .64, .66, 1), (.25, .36, .48, 1)
    if key == "pullup":
        return [tube("bar", [PULL + A(0, y, 0) for y in (-71, 0, 71)], PULL_R * 100, blue)] + [tube("post", [A(0, y, 0), A(0, y, 244)], 3.8, blue) for y in (-71, 71)]
    if key == "dips":
        o = [tube("bar", [A(x, y, DIPS_Z) for x in (-110, 0, 110)], DIPS_R * 100, blue) for y in (-DIPS_Y, DIPS_Y)]
        return o + [tube("post", [A(x, y, 0), A(x, y, 122)], 2.6, blue) for x in (-82, 82) for y in (-DIPS_Y, DIPS_Y)]
    if key == "bench":
        a = model("SM_Dorm_Gym_Bench")
        b = model("SM_Dorm_Gym_Barbell")
        b.data.transform(Matrix.Translation(Vector(m(A(*mix(BENCH0, BENCH1, frame / LAST))))))
        return [a, b]
    return []


def dumbbell(g, P_G):
    """A dumbbell in the right fist: middle and direction of its handle"""
    f, _ = g.fist(-1, GRIP_R)
    i = g.b.ix["RightHand"]
    R = P_G[i, :3, :3] @ g.b.rest[i, :3, :3].T
    c, t = cm(P_G[i, :3, 3] + R @ f.centre), cm(R @ f.rest[:, 1] / 100)
    return c, unit(t)


def bell(g, G):
    c, t = dumbbell(g, G)
    return [tube("handle", [c - 20 * t, c + 20 * t], 1.45, (.62, .64, .66, 1)), tube("h1", [c + 8 * t, c + 20 * t], 7.6, (.15, .15, .16, 1), k=16), tube("h2", [c - 20 * t, c - 8 * t], 7.6, (.15, .15, .16, 1), k=16)]


def fist_at(g, G, s, r):
    side, f = "Left" if s > 0 else "Right", g.fist(s, r)[0]
    i = g.b.ix[side + "Hand"]
    R = G[i, :3, :3] @ g.b.rest[i, :3, :3].T
    return cm(G[i, :3, 3] + R @ f.centre), cm(R @ f.rest[:, 1] / 100)


def grip_of(key, s, u):
    if key == "pullup":
        return PULL + A(0, -s * PULL_HAND, 0), PULL_R
    if key == "dips":
        return A(0, -s * DIPS_Y, DIPS_Z), DIPS_R
    return A(*mix(BENCH0, BENCH1, u)) + A(0, -s * BENCH_HAND, 0), BENCH_R


def owners(b):
    return np.array([n[len(PRE):] for n in b.names])[b.owner]


def arms_in_body(g, G, own):
    """Skin of the forearms, hands and lower half of the upper arms inside the head or the trunk: deepest, cm"""
    if O.get("skin") != "1":
        return {}
    b = g.b
    b.mesh.calc_loop_triangles()
    tri = np.array([t.vertices[:] for t in b.mesh.loop_triangles])
    out, S = {}, b.skin(G)
    for nm, sel in (("head", own == "Head"), ("trunk", np.isin(own, ("Hips", "Spine", "Spine1", "Spine2", "LeftUpLeg", "RightUpLeg")))):
        t = tri[sel[tri].all(1)]
        bv, T = BVHTree.FromPolygons([Vector(v) for v in S], t.tolist()), S[t].astype(np.float32)
        lo, hi = S[sel].min(0), S[sel].max(0)
        for side in ("Left", "Right"):
            for part in ("Arm", "ForeArm", "Hand"):
                q = S[np.array([o == side + part or (part == "Hand" and o.startswith(side + "Hand")) for o in own])]
                if part == "Arm":
                    q = q[np.linalg.norm(q - G[b.ix[side + "Arm"], :3, 3], axis=1) > .13]
                q = q[(q > lo).all(1) & (q < hi).all(1)]
                q = q[::max(len(q) // 90, 1)]
                if len(q):
                    w = V83.inside(q, T) > .5
                    deep = max([bv.find_nearest(Vector(v))[3] for v in q[w]], default=0)
                    if deep > .003:
                        out["%s%s in %s" % (side, part, nm)] = round(deep * 100, 1)
    return out


def measure(g, G, key, who):
    b, own, rows = g.b, owners(g.b), []
    n = len(G) - 1
    at = lambda f, j: cm(G[f][b.ix[j], :3, 3])
    limb = np.array(["Arm" in o or "Hand" in o for o in own])
    hand = np.array(["Hand" in o for o in own])
    if key not in SCRUB:
        return measure_more(g, G, key, who)
    for f in range(0, n + 1, 5 if key in SCRUB else max(n // 6, 1)):
        i = b.ix["Head"]
        e = G[f][i] @ b.inv[i] @ np.append(EYES[who], 1)
        l, r = at(f, "LeftArm"), at(f, "RightArm")
        S = cm(b.skin(G[f]))
        d = N(frame=f, eyes=cm(e[:3]), shoulders=(l + r) / 2, half=float(np.linalg.norm(l - r) / 2), elbow_right=at(f, "RightForeArm"), elbow_left=at(f, "LeftForeArm"), hip_joints=(at(f, "LeftUpLeg") + at(f, "RightUpLeg")) / 2, low=float(S[:, 2].min()))
        d.look = cm((G[f][i] @ b.inv[i])[:3, :3] @ A(0, -1, 0) / 100)
        off = []
        for s in (1, -1):
            p, rad = grip_of(key, s, f / n)
            q, t = fist_at(g, G[f], s, rad)
            off.append(float(np.linalg.norm(q - p)))
        d.fist_off = max(off)
        if key == "pullup":
            gap = np.hypot(S[:, 0] - PULL[0], S[:, 2] - PULL[2]) - PULL_R * 100
            d.gap = {nm: round(float(gap[q].min()), 1) for nm, q in (("head", own == "Head"), ("trunk", ~limb & (own != "Head")), ("arms", limb & ~hand))}
        elif key == "dips":
            gap = np.hypot(np.abs(S[:, 1]) - DIPS_Y, S[:, 2] - DIPS_Z) - DIPS_R * 100
            in_bar = lambda q: round(float(DIPS_Y - DIPS_R * 100 - np.abs(S[q & (np.abs(S[:, 2] - DIPS_Z) < 2)][:, 1]).max(initial=0)), 1)  # < 0: over the bar's inner side
            d.gap = {nm: in_bar(q) if nm != "arms" else round(float(gap[q].min()), 1) for nm, q in (("legs", np.array(["Leg" in o or "Foot" in o or "Toe" in o for o in own])), ("trunk", ~limb & ~np.array(["Leg" in o or "Foot" in o or "Toe" in o for o in own])), ("arms", limb & ~hand))}
        else:
            p, rad = grip_of(key, 1, f / n)
            gap = np.hypot(S[:, 0] - p[0], S[:, 2] - p[2]) - rad * 100
            on = (np.abs(S[:, 1]) < 14.5) & (S[:, 0] > -56) & (S[:, 0] < 62)
            deep = lambda q: round(float((S[q & on][:, 2]).min() - 45.5), 1) if (q & on).any() else 99.       # < 0: sunk into the pad
            d.gap = {"bar-chest": round(float(gap[~limb & (own != "Head")].min()), 1), "bar-head": round(float(gap[own == "Head"].min()), 1), "head top x": round(float(S[own == "Head"][:, 0].min()), 1)}
            for nm, q in (("pad: hips", own == "Hips"), ("pad: back", np.isin(own, ("Spine", "Spine1", "Spine2"))), ("pad: head", own == "Head"), ("pad: thighs", np.isin(own, ("LeftUpLeg", "RightUpLeg")))):
                d.gap[nm] = deep(q)
            d.gap["racked bar-head"] = round(float((np.hypot(S[:, 0] + 48, S[:, 2] - 98) - 1.4)[own == "Head"].min()), 1)
            up = np.hypot(S[:, 0] + 50.5, np.abs(S[:, 1]) - 50) - 3.5
            d.gap["uprights"] = round(float(up[S[:, 2] < 114].min()), 1)
        rows.append(d)
    arr = lambda v: [round(float(x), 1) for x in v]
    out = []
    for d in rows:
        inside = arms_in_body(g, G[d.frame], own) if d.frame in (0, 15, 30) else {}
        print("NUM %s %s f%02d eyes %s look %s shoulders %s half %.1f elbow R %s hips %s fist off %.2f low %.1f gaps %s %s" % (key, who[:4], d.frame, arr(d.eyes), [round(float(x), 2) for x in d.look], arr(d.shoulders), d.half, arr(d.elbow_right), arr(d.hip_joints), d.fist_off, d.low, d.gap, inside or ""))
        out.append(dict(frame=d.frame, eyes=arr(d.eyes), look=[round(float(x), 3) for x in d.look], shoulders=arr(d.shoulders), shoulder_half=round(d.half, 2), elbow_right=arr(d.elbow_right), elbow_left=arr(d.elbow_left), hip_joints=arr(d.hip_joints), fist_off_bar=round(d.fist_off, 2), lowest_skin=round(d.low, 1), gaps=d.gap))
        if key == "bench":
            out[-1]["bar"] = arr(mix(BENCH0, BENCH1, d.frame / n))
    return out


def measure_more(g, G, key, who):
    own, n = owners(g.b), len(G) - 1
    print("NUM %s %s: first against last frame %.2f mm" % (key, who[:4], np.abs(G[0] - G[-1])[:, :3, 3].max() * 1000))
    for f in {"hold": (0, 15, 45), "curl": (0, 4, 8, 12, 16, 17, 22, 28, 36)}.get(key, (0, 1, 2, 3, 4, 5, 7, 10, 14)):
        S = cm(g.b.skin(G[f]))
        if key in ("hold", "curl"):
            c, t = dumbbell(g, G[f])
            q = S[~np.array([o.startswith("Right") and ("Hand" in o or "Arm" in o) for o in own])]
            w = (q - c) @ t
            near = np.hypot(np.maximum(np.linalg.norm(q - c - w[:, None] * t, axis=1) - 7.6, 0), np.maximum(np.maximum(8 - np.abs(w), np.abs(w) - 20), 0)).min()
            print("NUM %s %s f%02d dumbbell %s along %s, to the body %.1f cm %s" % (key, who[:4], f, c.round(1), t.round(2), near, arms_in_body(g, G[f], own)))
        else:
            side = "Right" if key == "punchr" else "Left"
            q = S[np.array([o.startswith(side + "Hand") for o in own])]
            print("NUM %s %s f%02d fist skin front %.1f, middle %s %s" % (key, who[:4], f, q[:, 0].max(), ((q.max(0) + q.min(0)) / 2).round(1), arms_in_body(g, G[f], own)))
    return None


V_SIDE, V_FRONT, V_BACK = (1, .02, .06), (0, -1, .10), (-.55, 1, .35)
VIEWS = {"pullup": [(V_SIDE, (0, .15, 1.90), 1.9, 1), (V_FRONT, (0, .1, 1.90), 1.9, 1), (V_BACK, (0, .1, 1.90), 1.9, 1)],
         "dips": [(V_SIDE, (0, .0, 1.60), 2.0, 1), (V_FRONT, (0, 0, 1.60), 2.0, 1), (V_BACK, (0, .0, 1.60), 2.0, 1)],
         "bench": [((1, -.05, .12), (0, .0, .68), 2.0, .8), ((.05, -1, .35), (0, 0, .65), 2.0, .8), ((-.7, -.8, .9), (0, 0, .65), 2.0, .8), ((0, .001, 1), (0, 0, .65), 2.0, .9)],
         "hold": [((-1, -.35, .10), (0, 0, .88), 1.9, 1), (V_FRONT, (0, 0, .88), 1.9, 1)],
         "curl": [((-1, -.35, .10), (0, 0, .95), 1.7, 1), (V_FRONT, (0, 0, .95), 1.7, 1)],
         "punchr": [((-1, -.12, .10), (0, -.15, 1.0), 1.9, 1), ((.25, -1, .20), (0, 0, 1.0), 1.9, 1), ((1, -.25, .3), (0, -.15, 1.0), 1.9, 1)]}
VIEWS["punchl"] = [((-d[0], d[1], d[2]), a, s, k) for d, a, s, k in VIEWS["punchr"]]
SHOW = {"hold": [0, 15, 45], "curl": [0, 4, 8, 12, 17, 23, 29], "punchr": [0, 1, 2, 3, 4, 7, 10], "punchl": [0, 1, 2, 3, 4, 7, 10]}


def sheet(rows, path):
    T = []
    for p in rows:
        im = bpy.data.images.load(p, check_existing=False)
        T.append(np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4))
        bpy.data.images.remove(im)
        os.remove(p)
    a = np.concatenate(T, 1)
    o = bpy.data.images.new("o", a.shape[1], a.shape[0])
    o.pixels = a.ravel()
    o.filepath_raw, o.file_format = path, "PNG"
    o.save()


if __name__ == "__main__":
    keys = O["clip"].split(",") if "clip" in O else list(CLIPS)
    whos = O.get("who", "Prisoner_G50_1,Zargana").split(",")
    rig = RC.Rig()
    if O.get("export", "1") == "1":
        g = Gym(Body(os.path.join(G50, "SK_Prisoner_G50_1.fbx")))
        for k in keys:
            rig.write(frames_of(g, k), CLIPS[k][0])
    bpy.data.objects.remove(rig.arm)
    if "out" in O:
        out = os.path.abspath(O["out"])
        pj = os.path.join(out, "paths.json")
        paths = json.load(open(pj)) if os.path.exists(pj) else {}
        tiles = {k: [] for k in keys}
        for who in whos:
            P73.BODY = os.path.join(G50, "SK_%s.fbx" % who)
            g = Gym(Body(P73.BODY))
            for k in keys:
                path = os.path.join(base.RIG_DIR, CLIPS[k][0] + ".fbx")
                L = V83.clip_locals(g.b, CLIPS[k][0])                                              # the written file, as the engine plays it
                L[:, 0, 0, 3] += CX                                                                # (these are centred on x = 0)
                if k not in SCRUB:
                    U = V83.locals_of(g.b, upright(g).G[None])[0]
                    keep = g.b.kids[g.b.ix["RightShoulder" if k == "hold" else "Spine"]]
                    M_ = np.repeat(U[None], len(L), 0)
                    M_[:, keep] = L[:, keep]
                    L = M_
                G = V83.world_of(g.b, L)
                r = measure(g, G, k, who)
                if r:
                    paths.setdefault(CLIPS[k][0], {})[who] = r
                if O.get("px") != "0":
                    fr = [int(x) for x in O["frames"].split(",")] if "frames" in O else SHOW.get(k, [0, 15, 30])
                    for f in fr:
                        ob = props(k, f) if k in SCRUB else bell(g, G[f]) if k in ("hold", "curl") else []
                        p = os.path.join(out, "_%s_%s_%02d.png" % (k, who, f))
                        P73.pictures(g.b, G, [f], p, ob, int(O.get("px", 360)), VIEWS[k])
                        tiles[k].append(p)
                        for q in ob:
                            bpy.data.objects.remove(q)
        paths["_about"] = dict(
            space="seat point on the ground, Unreal cm: x ahead, y to his right, z up; at frame f of the 30 the repetition is f / 30", looks="Prisoner_G50_1 = Koca, Zargana",
            eyes="between the eyes, on their front", look="the way the face points", shoulders="middle of the two Arm joints; each is shoulder_half beside it",
            pullup=dict(bar=PULL.tolist(), hand=PULL_HAND, radius=PULL_R * 100), dips=dict(bars_y=DIPS_Y, z=DIPS_Z, hands_x=0, radius=DIPS_R * 100),
            bench=dict(bar_frame0=BENCH0.tolist(), bar_frame30=BENCH1.tolist(), hand=BENCH_HAND, radius=BENCH_R * 100), gaps="cm of air, < 0 = inside")
        with open(pj, "w") as f:
            json.dump(paths, f, indent=1)
        for k in keys:
            if tiles[k]:
                sheet(tiles[k], os.path.join(out, "sheet_%s.png" % k))
    print("DONE")

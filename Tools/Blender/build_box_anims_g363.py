"""G-363: the boxing clips of the ring on the club ship, on the 65-bone prisoner skeleton, 30 fps, no root motion.

  Anim_Prisoner_V3_Box_Guard          1.0 s loop, upper body: both fists before the chin
  Anim_Prisoner_V3_Box_PunchR / L     0.47 s (14 frames), upper body, from Guard and back into it; the fist is furthest out at frame 4 (0.133 s)
  Anim_Prisoner_V3_Box_Block          1.0 s loop, upper body: the forearms closed before the face, the head down
  Anim_Prisoner_V3_Box_Stance         0.6 s loop, whole body: one foot before the other, bouncing in place, for the uncle as a boxer
  Anim_Prisoner_V3_Box_Count          1.0 s loop, whole body: the referee counts somebody out, the arm is down at 0.5 s

Written in the axes of build_gym_anims_g124.py: cm, (forward, right, up), the hands of the right and the left side by s = -1 and 1.

  blender -b --factory-startup -P Tools/Blender/build_box_anims_g363.py -- [clip=guard,punchr,punchl,block,stance,count] [export=0] [out=<folder: a sheet per clip>] [px=300]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import build_gym_anims_g124 as Y  # noqa: E402
from build_gym_anims_g124 import A, H, N, O, P73, RC, SIDES, TAU, V83, X, Z, Body, Gym, base, blend, cm, euler, local, m, mix, nudge, rot, smooth, unit, upright  # noqa: E402

AY = Y.Y                                                                                           # the world's y axis
G50 = Y.G50
GLOVE, GLOVE_AT = 9.0, 13.0                                                                        # radius of a boxing glove, its middle from the wrist (cm)


def chest_arms(g, P, blades):
    C = P.turned("Spine2")
    for side, s in SIDES:
        f, u = blades[s]
        P.turn(side + "Shoulder", C @ rot(Z, -s * f) @ rot(AY, -s * u) @ C.T)


def fists(g, P, at, thumb, hint):
    for side, s in SIDES:
        g.hold(P, s, Y.GRIP_R, at[s], thumb[s], hint[s])
        P.fingers(side, H.POSES["fist"])


# where the fists are in the guard: (forward, right, up); the left one a little ahead
CHIN = {1: A(36, -15.5, 125), -1: A(32, 14.5, 126)}
CHIN_THUMB = {s: A(-.40, s * .30, 1) for s in (1, -1)}
CHIN_HINT = {s: A(-8, -s * 20, -44) for s in (1, -1)}


def guarded(g, bob=0., hit=0., s=0):
    """The guard; bob -1..1 breathes; hit 0..1: the arm of side s is so far out"""
    P = upright(g)
    big = 0. if not s else 1. if s < 0 else .85
    y, p = -s * 38 * hit * big, 10 * hit * big
    nudge(P, dict(Spine=(2 + p * .4 + .5 * bob, y * .30, 0), Spine1=(3 + p * .4 + .8 * bob, y * .35, 0), Spine2=(3 + p * .3 + .7 * bob, y * .35, s * 2 * hit),
                  Neck=(-2 - p * .3, -y * .45, 0), Head=(-p * .5 + 1 - 1.4 * bob, -y * .52, -s * 8 * hit)))
    chest_arms(g, P, {q: (8 + 30 * hit * (q == s), 6 + 8 * hit * (q == s) + 1.2 * bob) for q in (1, -1)})
    drift = A(.3 * bob, 0, -1.1 * bob)
    at, th, hi = {}, {}, {}
    for q in (1, -1):
        k = hit if q == s else 0.
        at[q] = CHIN[q] + drift + (A(57.5, -q * 1.5, 133) - CHIN[q]) * k
        th[q] = CHIN_THUMB[q] + (A(-.05, q * 1, -.02) - CHIN_THUMB[q]) * k
        hi[q] = CHIN_HINT[q] + (A(-6, -q * 30, -12) - CHIN_HINT[q]) * k
    fists(g, P, at, th, hi)
    return P


def loop(fn, n):
    def f(g):
        L = [fn(g, i / n).G for i in range(n)]
        return np.array(L + [L[0].copy()])
    return f


def guard(g, u):
    return guarded(g, math.sin(TAU * u))


def punch(g, s):
    rest, out = guarded(g), guarded(g, 0, 1, s)
    a, b = local(g, rest), local(g, out)
    wound = guarded(g, 0, -.10, s)                                                                 # drawn back a little first
    G = []
    for f in range(15):
        if f <= 1:
            G.append(blend(g, a, local(g, wound), smooth(f / 1.)) if f else rest.G.copy())
        elif f <= 4:
            G.append(guarded(g, 0, -.10 + 1.10 * ((f - 1) / 3) ** 1.25, s).G)
        else:
            G.append(blend(g, b, a, smooth((f - 4.3) / 8.7)))
    G[-1] = rest.G.copy()
    return np.array(G)


def block(g, u):
    """Curled up behind the forearms"""
    b = math.sin(TAU * u)
    P = upright(g)
    nudge(P, dict(Spine=(6 + .4 * b, 0, 0), Spine1=(8 + .6 * b, 0, 0), Spine2=(7 + .5 * b, 0, 0), Neck=(4, 0, 0), Head=(3 - .6 * b, 0, 0)))
    chest_arms(g, P, {q: (20, 15 + b) for q in (1, -1)})
    at = {1: A(40, -9.8, 131 - .8 * b), -1: A(39, 9.8, 132 - .8 * b)}
    fists(g, P, at, {q: A(-.75, -q * .62, .05) for q in (1, -1)}, {q: A(4, -q * 6, -50) for q in (1, -1)})
    return P


def stance(g, u):
    """Side on, the left foot ahead; the weight goes from one foot to the other in small hops"""
    b, w = math.cos(2 * TAU * u), math.sin(TAU * u)                                                # two bounces a loop; w > 0: the front foot is light
    turn = -24
    c = N(pelvis=(4, turn, 1.5 * w), waist=(9, turn * .8, 1.0 * w), chest=(13, turn * .55 + 2 * w, 0), head=(4, 0, -1.5 * w))
    c.blades = {q: (9, 7 + b) for q in (1, -1)}
    c.shoulders = A(-4 + 1.5 * w, .8 * w, 102.0 + 1.4 * b)
    lift = {1: max(w, 0.), -1: max(-w, 0.)}
    c.feet = {1: ((25 + 1.5 * w, -18, 3.2 * lift[1]), 9 + 16 * lift[1], 2 + 8 * lift[1], 6, .16), -1: ((-17 + 1.5 * w, 20, 3.2 * lift[-1]), 24 + 14 * lift[-1], 2 + 8 * lift[-1], 38, .10)}
    P = g.trunk(c)
    g.stand(P, c)
    at = {1: A(43 + 1.5 * w, -15, 120 + 1.1 * b), -1: A(36 + 1.5 * w, 15, 122 + 1.1 * b)}
    fists(g, P, at, CHIN_THUMB, CHIN_HINT)
    return P


def count(g, u):
    """Down with the arm at half the loop, then up again a little slower"""
    k = P73.curve([(0., 0.), (.20, -.06), (.46, 1.), (.56, 1.03), (.70, .82), (.90, .08)], u)
    lean = 1 + .14 * k
    c = N(pelvis=(15 * lean, 5, 0), waist=(24 * lean, 3 + 5 * k, 0), chest=(29 * lean, 2 + 10 * k, 2 * k), head=(17 + 9 * k, 0, -2))
    c.blades = {1: (4, 4), -1: (6 + 12 * k, 22 - 18 * k)}
    c.shoulders = A(6 + 1.5 * k, -1, 97.5 - 1.6 * k)
    c.feet = {1: ((12, -20, 0), 0, 0, 14, .12), -1: ((-10, 21, 0), 6, 0, 22, .10)}
    P = g.trunk(c)
    g.stand(P, c)
    # the left hand on the thigh above the knee
    knee, hip = cm(P.at("LeftLeg")), cm(P.at("LeftUpLeg"))
    on = knee + (hip - knee) * .30 + A(7.0, -1.0, 4.5)
    g.hold(P, 1, .030, on, A(-.15, 1, .10), A(-20, -46, 10))
    P.fingers("Left", H.POSES["bar7"])
    at = P73.curve([(0., 44.), (.25, 47.), (.42, 58.), (.55, 55.), (.80, 53.)], u), 20 - 9 * k, 136 - 68 * k
    g.hold(P, -1, Y.GRIP_R, at, mix((-.75, .15, .65), (.35, -.25, .90), min(max(k, 0), 1)), mix((-16, 30, -14), (-14, 34, 22), min(max(k, 0), 1)))
    P.fingers("Right", H.POSES["point"])
    return P


CLIPS = {"guard": ("Guard", loop(guard, 30)), "punchr": ("PunchR", lambda g: punch(g, -1)), "punchl": ("PunchL", lambda g: punch(g, 1)), "block": ("Block", loop(block, 30)),
         "stance": ("Stance", loop(stance, 18)), "count": ("Count", loop(count, 30))}
SHOW = {"guard": [0, 8, 22], "punchr": [0, 1, 2, 4, 7, 11], "punchl": [0, 1, 2, 4, 7, 11], "block": [0, 8], "stance": [0, 3, 6, 9, 13], "count": [0, 8, 12, 15, 20, 26]}
VIEW = [((-1, -.35, .10), (0, -.12, .85), 1.9, 1), ((.15, -1, .10), (0, 0, .85), 1.9, 1)]
if "near" in O:                                                                                    # only the hands and the head
    VIEW = [((-1, -.35, .10), (0, -.35, 1.25), .75, 1), ((.15, -1, .10), (0, 0, 1.25), .75, 1)]


def gloves(g, G):
    """Balls where the gloves are; -> objects, middles"""
    obs, at = [], []
    for side, s in SIDES:
        w, k = G[g.b.ix[side + "Hand"], :3, 3], G[g.b.ix[side + "HandMiddle1"], :3, 3]
        c = w + unit(k - w) * GLOVE_AT / 100
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=GLOVE / 100, location=c)
        o = bpy.context.object
        o.data.materials.append(P73.material(None, (.65, .08, .08, 1)))
        obs.append(o)
        at.append(cm(c))
    return obs, at


def facts(g, key, G):
    b, own = g.b, Y.owners(g.b)
    ang = max(math.degrees(math.acos(min(1, max(-1, (np.trace(p[:3, :3].T @ q[:3, :3]) - 1) / 2)))) for f in range(len(G) - 1) for p, q in zip(G[f], G[f + 1]))
    print("NUM %s: %d frames, ends meet within %.2f mm, fastest bone %.0f degrees a frame" % (key, len(G) - 1, np.abs(G[0] - G[-1])[:, :3, 3].max() * 1000, ang))
    for f in SHOW[key]:
        S = cm(b.skin(G[f]))
        at = [cm(G[f][b.ix[q + "Hand"], :3, 3] + unit(G[f][b.ix[q + "HandMiddle1"], :3, 3] - G[f][b.ix[q + "Hand"], :3, 3]) * GLOVE_AT / 100) for q, _ in SIDES]
        head = [round(float(np.linalg.norm(S[own == "Head"] - c, axis=1).min() - GLOVE), 1) for c in at]
        body = [round(float(np.linalg.norm(S[np.isin(own, ("Spine", "Spine1", "Spine2", "Hips"))] - c, axis=1).min() - GLOVE), 1) for c in at]
        print("NUM   f%02d gloves %s %s, air between them %.1f, to the head %s, to the trunk %s, lowest skin %.1f" % (f, at[0].round(0), at[1].round(0), np.linalg.norm(at[0] - at[1]) - 2 * GLOVE, head, body, S[:, 2].min()))


if __name__ == "__main__":
    keys = O["clip"].split(",") if "clip" in O else list(CLIPS)
    rig = RC.Rig()
    P73.BODY = os.path.join(G50, "SK_Prisoner_G50_1.fbx")
    g = Gym(Body(P73.BODY))
    I = upright(g)
    print("NUM idle: shoulders", cm((I.at("LeftArm") + I.at("RightArm")) / 2).round(1), "hips", cm(I.at("Hips")).round(1), "knee", cm(I.at("LeftLeg")).round(1))
    made = {k: CLIPS[k][1](g) for k in keys}
    if O.get("export", "1") == "1":
        for k in keys:
            rig.write(made[k], "Anim_Prisoner_V3_Box_" + CLIPS[k][0])
    bpy.data.objects.remove(rig.arm)
    for k in keys:
        facts(g, k, made[k])
        if "out" in O:
            tiles = []
            for f in SHOW[k]:
                obs = [] if k == "count" else gloves(g, made[k][f])[0]
                p = os.path.join(os.path.abspath(O["out"]), "_%s_%02d.png" % (k, f))
                P73.pictures(g.b, made[k], [f], p, obs, int(O.get("px", 300)), VIEW)
                for o in obs:
                    if o.name in bpy.data.objects:
                        bpy.data.objects.remove(o)
                tiles.append(p)
            Y.sheet(tiles, os.path.join(os.path.abspath(O["out"]), "sheet_%s.png" % k))
    print("DONE")

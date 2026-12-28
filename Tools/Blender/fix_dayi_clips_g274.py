"""
G-274: the uncle's four clips (Dance, Walk, Thanks, Bow; made for his old body by build_dayi_g100.py) on the shared body with his belly.

  blender -b --factory-startup -P Tools/Blender/fix_dayi_clips_g274.py -- [only=Dance,Walk] [pics=<folder>] [write=0]

Trunk, legs, length and beat stay. The arms of the shared body are longer: the hands go back to where they were (a kiss lands on the mouth, not behind it), stretched arms stay stretched, and everything keeps
out of the new belly. Fingers are laid anew in the poses of hand_g55.py, the handkerchief swings round the new body. Starts from the clips as they were in SOURCE, so it can be run again.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_clips_g167 as Q  # noqa: E402
import arms_g167 as K  # noqa: E402
import fix_clips_g167 as FX  # noqa: E402
import build_dayi_g100 as D  # noqa: E402
import avatar_dayi_g274 as DA  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from arms_g167 import A, SG, Take, ap, ease, rot, tr, unit  # noqa: E402

SOURCE = "724b9245"
FRAMES = dict(Dance=480, Walk=30, Thanks=60, Bow=60)
Q.KINDS = Q.KINDS + (("G50", "Anim_Club_Dayi_", "Dayi_"),)
Q.LOOPS |= {"Dayi_Dance", "Dayi_Walk"}
Q.THICK.update(body=.32)
_tube = Q.Body._tube
Q.Body._tube = lambda s, verts, rings, n, far, give=None: _tube(s, verts, rings, n, .52 if far == .36 and len(rings) == 32 else far, give)      # the belly reaches further than the rays began


def places(name, B):
    """Where shoulders, elbows and wrists were on his old skeleton (frames, 3)."""
    keep = os.path.join(Q.SAVE, "read", "dayi_%s.npz" % name)
    if os.path.exists(keep):
        return dict(np.load(keep))
    new = Q.load(Q.path_of("Dayi_" + name, SOURCE))
    a = next(o for o in new if o.type == "ARMATURE")
    f0 = a.animation_data.action.frame_range[0]
    n = FRAMES[name] + 1
    fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
    out = {s + b: np.zeros((n, 3)) for s in FX.BOTH for b in ("Arm", "ForeArm", "Hand")}
    for i in range(n):
        f = f0 + i * fps / 30
        bpy.context.scene.frame_set(int(f + 1e-4), subframe=float(min(max(f + 1e-4 - int(f + 1e-4), 0), .999)))
        for k in out:
            out[k][i] = np.array(a.matrix_world @ a.pose.bones[Q.PRE + k].head) - A(Q.CX, 0, 0)
    for o in new:
        bpy.data.objects.remove(o)
    np.savez_compressed(keep, **out)
    return out


def fingers(k, name):
    """The right hand pinches the cloth. The left one has what the old clip gave it: snapping, open, a slap."""
    k.hand("Right", "pinch")
    fn = D.CLIPS[name][0]
    D.touch = lambda side, tip, e, pt, pm, on="Head": D.hold(tip, e, pt, pm, D.PINCH, on)            # only the fingers are wanted here
    keys = []
    for f in range(k.n):
        g = D.blend([(w, h["g"]) for w, h in fn(f % FRAMES[name] if k.loop else f)["arms"]["Left"]])
        t = g["thumb"]
        p = {n: tuple(g[n]) + (g["spread"] * c,) for n, c in (("Index", -.8), ("Middle", 0), ("Ring", .8), ("Pinky", 1.4))}
        p["Thumb"] = (10, -4 + .5 * t[1], 8, 10 + .8 * t[0], 10 + .8 * t[1])
        keys.append((f / (k.n - 1), p))
    k.hand("Left", keys)


def handkerchief(k):
    """Two weights on a string behind the pinching fingers (build_dayi_g100.swing), round the new belly."""
    B = k.B
    D.CX = 0.
    D.ROUND = (("Spine", (0, -.055, .765), (.345, .315, .190)), ("Spine2", (0, .070, 1.000), (.275, .215, .180)), ("Head", (0, -.020, 1.440), (.235, .235, .270)), ("Hips", (0, .070, .590), (.320, .260, .170)))
    n = k.n - 1 if k.loop else k.n
    V3 = lambda p: Vector([float(v) for v in p])
    pts = [V3(p) for p in k.p("RightHandIndex4")[:n]]
    mats = []
    for f in range(n):
        ms = [Matrix((k.G[f, k.i(b)] @ B.inv[k.i(b)]).tolist()) for b, _, _ in D.ROUND]
        mats.append([(m, m.inverted()) for m in ms])
    at = D.swing(pts, mats, k.loop)
    fr = ap(k.D("Hips"), K.FRONT)
    Y = rot("z", np.degrees(np.arctan2(fr[:, 0], -fr[:, 1])))
    J = B.J
    for b, u0, w in (("RightHandIndex4", A(0, 0, -.15), 0), ("RightHandMiddle4", J["RightHandIndex4"] + A(0, 0, -.28) - J["RightHandMiddle4"], 1)):
        i = k.i(b)
        v = np.array([tuple(q[w]) for q in at])
        v = np.concatenate([v, v[:1]]) if k.loop else v
        u = ap(Y, u0)
        k.G[:, i, :3, :3] = K.swing(u, v - k.p(b)) @ Y @ B.R0[i]


def bridge(k, side, f, half=6):
    """The old clip turned this arm round between two frames (f, f + 1): now it takes the shortest way from half frames before to half frames after."""
    a, b = max(f - half, 0), min(f + 1 + half, k.n - 1)
    chain = [k.i(side + n) for n in ("Arm", "ForeArm", "Hand")]
    rest = [i for i in range(len(k.B.names)) if k.B.names[i].startswith(Q.PRE + side + "Hand") and i != chain[2]]
    up = [k.B.par[chain[0]]] + chain[:2]
    loc = {i: np.linalg.inv(k.G[:, p]) @ k.G[:, i] for i, p in [(c, u) for c, u in zip(chain, up)] + [(i, k.B.par[i]) for i in rest]}
    for i in chain:
        qa, qb = (Matrix(loc[i][q][:3, :3].tolist()).to_quaternion() for q in (a, b))
        if qa.dot(qb) < 0:
            qb.negate()
        for q in range(a + 1, b):
            t = (q - a) / (b - a)
            loc[i][q][:3, :3] = np.array(qa.slerp(qb, t * t * (3 - 2 * t)).to_matrix())
    for i, p in list(zip(chain, up)) + [(i, k.B.par[i]) for i in sorted(rest)]:
        k.G[a:b + 1, i] = k.G[a:b + 1, p] @ loc[i][a:b + 1]


FLIPS = dict(Thanks=(("Left", 44), ("Right", 25), ("Right", 55)), Bow=(("Left", 31), ("Left", 53), ("Right", 10), ("Right", 53)))


def make(name):
    c = Q.read_clip("Dayi_" + name, Take.B, SOURCE)
    k = Take(c, "Dayi_" + name)
    was = places(name, k.B)
    J = k.B.J
    fingers(k, name)
    for s in FX.BOTH:
        S0, E0, W0 = (was[s + b] for b in ("Arm", "ForeArm", "Hand"))
        long0 = (np.linalg.norm(E0 - S0, axis=1) + np.linalg.norm(W0 - E0, axis=1)).max()
        long1 = np.linalg.norm(J[s + "ForeArm"] - J[s + "Arm"]) + np.linalg.norm(J[s + "Hand"] - J[s + "ForeArm"])
        v = W0 - S0
        r = np.linalg.norm(v, axis=1) / long0
        grow = 1 + (long1 / long0 - 1) * ease((r - .70) / .25)
        W, H = k.p(s + "Arm") + v * grow[:, None], k.D(s + "Hand")
        t = unit(v)
        e = E0 - S0
        e = e - t * (e * t).sum(1, keepdims=True)
        e = np.where(np.linalg.norm(e, axis=1, keepdims=True) > .02, unit(e), ap(k.D("Spine2"), unit(A(.7 * SG[s], .35, -.7))))
        pole = ap(tr(k.D("Spine2")), unit(K.soft(e, 2., k.loop)))
        print("   %s %s: old arm %.3f, new %.3f" % (name, s, long0, long1))
        FX.again(k, s, pole, W=W, D=H, kp=.8)
        FX.soften(k, s, 50.)
        FX.unroll(k, s, 110.)
        for side, f in FLIPS.get(name, ()):
            if side == s:
                bridge(k, s, f)
        W2 = k.push_out(s, k.p(s + "Hand"), k.D(s + "Hand"), ("body", "head", "legs"), rounds=3)
        if np.abs(W2 - k.p(s + "Hand")).max() > .004:
            k.arm(s, W2, k.D(s + "Hand"), pole=pole, clav=False, kp=.8, quiet=True)
    handkerchief(k)
    if k.loop:
        k.G[-1] = k.G[0]
    for n in k.note:
        print("   ", name, n)
    return k


def floor(k):
    """Lowest point of the slippers in every frame (metres)."""
    B = k.B
    ids = np.where(B.part == B.parts.index("Shoes_Slippers"))[0]
    return np.array([B.skin(g, ids)[:, 2].min() for g in k.G])


if __name__ == "__main__":
    O = Q.options()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    write = FX.Writer() if O.get("write", "1") != "0" else None
    B = Q.Body(("Body", "Top_Dayi", "Pants_Dayi", "Shoes_Slippers"), DA.looks()[1])
    K.setup(B, Q.Arms(B))
    Q.PAINT.update(Top=(.86, .82, .72), Pants=(.42, .56, .76), Shoes=(.12, .42, .52))
    rad, shown = Q.finger_radii(), []
    for c in O["only"].split(",") if "only" in O else list(FRAMES):
        if "before" in O:
            print("before", Q.line(c, Q.audit(B, Take.arms, Q.read_clip("Dayi_" + c, B, SOURCE), 6, rad)), flush=True)
        k = make(c)
        z = floor(k)
        print("after ", Q.line(c, Q.audit(B, Take.arms, k.clip(), 4 if c == "Dance" else 2, rad)), "floor %.1f .. %.1f cm, sinks in %d frames" % (100 * z.min(), 100 * z.max(), (z < -.006).sum()), flush=True)
        if write:
            write(k)
        shown.append((c, list(k.G[Q.moments(k, 10)])))
    if "pics" in O:
        for i, r in enumerate(shown):
            Q.draw(B, [r], os.path.join(O["pics"], "dayi_%s.jpg" % r[0]), turn=(15, 80))
    print("DONE")

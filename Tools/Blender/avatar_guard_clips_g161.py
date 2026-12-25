"""G-161: the guards' ten clips on the prisoners' skeleton, for guards that wear the shared body.

Both rigs come from Mixamo and have the same bones. Trunk and feet turn as far from their rest as the guard's did; arms, legs and fingers point where the guard's
pointed (his rest pose is an A, ours a T), with the bones' own twist taken out: the right shoulder's differs by half a turn. The build differs too: the old guard had short legs (hips at 57 cm, here 72) and wide shoulders. So: the hips move as far as the legs are longer, the body comes down until its lowest point is as high over the
ground as it was (never under it, which the old clips were), and feet that stood still stand still.

  blender -b --factory-startup -P Tools/Blender/avatar_guard_clips_g161.py -- [only=Walk,Search]
writes SourceArt/Art/Characters/Avatar/Anim_Av_Guard_<Clip>.fbx
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_prisoner_v3_carry_shove as base  # noqa: E402
import build_reaction_anims as rx  # noqa: E402
import refresh_clips_g55 as R  # noqa: E402

rx.PREVIEW = None
RIG = os.path.join(base.ROOT, "SourceArt", "Art", "Characters", "Rigged")
OUT = os.path.join(base.ROOT, "SourceArt", "Art", "Characters", "Avatar")
CLIPS = "Idle Walk Run Trip StandUp Tase Watch Point Search Inspect".split()
STANDS = ("Idle", "Tase", "Watch", "Point", "Search", "Inspect")                                   # both feet stay where they are
ARMS = dict(Idle=(21, 21), Walk=(12, 12), Tase=(21, 0), Point=(4, 0))                              # degrees the upper arms (left, right) come nearer to the body: the old guard's was far wider
# the hands of hand_g55.py (right, left, finger motion, its cycles); whoever runs or aims has the taser in his right hand
R_, LOOSE, FISTY = R.R_, R.LOOSE, R.FISTY
R.CLIPS.update({"Guard_" + k: v for k, v in dict(
    Idle=(R_, R_, 3.5, 3), Walk=(LOOSE, LOOSE, 4, 1), Run=("grip", FISTY, 1.5, 1), Tase=("grip", R_, 1, 1), Watch=(R_, R_, 3, 2),
    Point=([(0, R_), (.25, "press"), (.8, "press"), (1, R_)], R_, 0, 1), Search=("flat*.6+relaxed", "flat*.6+relaxed", 6, 3), Inspect=("pinch*.7+relaxed", "flat*.5+relaxed", 5, 2),
    Trip=([(0, R_), (.3, "open"), (.7, "flat"), (1, LOOSE)],) * 2 + (0, 1), StandUp=([(0, LOOSE), (.45, "flat"), (.72, "flat"), (.85, R_), (1, R_)],) * 2 + (0, 1)).items()})
PRE = base.PRE
A = lambda *v: np.array(v, np.float64)


def skin(path, names):
    """(vertices, weights over names, rest matrices, parents' names) of a skinned FBX, world space"""
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in old]
    arm = next(o for o in new if o.type == "ARMATURE")
    V, W = [], []
    ix = {n: i for i, n in enumerate(names)}
    for o in new:
        if o.type != "MESH":
            continue
        mw = np.array(o.matrix_world, np.float64)
        v = np.array([w.co[:] for w in o.data.vertices], np.float64) @ mw[:3, :3].T + mw[:3, 3]
        g = {k.index: ix[k.name] for k in o.vertex_groups if k.name in ix}
        w = np.zeros((len(v), len(names)))
        for i, q in enumerate(o.data.vertices):
            for e in q.groups:
                if e.group in g:
                    w[i, g[e.group]] = e.weight
        V.append(v)
        W.append(w / np.maximum(w.sum(1, keepdims=True), 1e-9))
    rest = np.array([R.unscaled(arm.matrix_world @ arm.data.bones[n].matrix_local) for n in names])
    for o in new:
        bpy.data.objects.remove(o)
    return np.concatenate(V), np.concatenate(W), rest


def carried(names, rg, rp):
    """per bone: ("rest", None) or ("aim", twist)"""
    out = []
    for i, n in enumerate(names):
        n = n[len(PRE):]
        if n.startswith(("Hips", "Spine", "Neck", "Head")) or n.endswith(("Shoulder", "Foot", "ToeBase", "Toe_End")):
            out.append(None)
        else:
            swing = np.array(Vector(rp[i][:3, 1]).rotation_difference(Vector(rg[i][:3, 1])).to_matrix())
            out.append(rg[i][:3, :3].T @ swing @ rp[i][:3, :3])
    return out


def lowest(G, sk):
    V, W, rest = sk
    out = []
    for g in G:
        M = np.einsum("bij,bjk->bik", g, np.linalg.inv(rest))
        z = np.einsum("vb,bj->vj", W, M[:, 2, :3])
        out.append(float(((z * V).sum(1) + W @ M[:, 2, 3]).min()))
    return np.array(out)


def main():
    rig = R.Rig()
    names = rig.names
    guard = skin(os.path.join(RIG, "SK_Guard_V3_Clean.fbx"), names)
    body = [skin(os.path.join(OUT, "SK_Av_%s.fbx" % n), names) for n in ("Body", "Top_Jumpsuit", "Pants_Jumpsuit", "Shoes_WorkBoot")]
    body = (np.concatenate([b[0] for b in body]), np.concatenate([b[1] for b in body]), body[0][2])
    b = rig.b
    leg = lambda r: sum(np.linalg.norm(r[b("Left" + p)][:3, 3] - r[b("Left" + q)][:3, 3]) for p, q in (("UpLeg", "Leg"), ("Leg", "Foot")))
    longer = leg(rig.rest) / leg(guard[2])
    flat = lowest(rig.rest[None], body)[0]
    print("legs x%.2f, soles at %.3f (guard %.3f)" % (longer, flat, lowest(guard[2][None], guard)[0]))
    how = carried(names, guard[2], rig.rest)
    only = R.O.get("only", "").split(",") if R.O.get("only") else CLIPS
    for clip in only:
        S = R.read_clip(os.path.join(RIG, "Anim_Guard_V3_%s.fbx" % clip), names)
        n = len(S)
        src_low = lowest(S, guard)
        G = np.zeros_like(S)
        G[:, :, 3, 3] = 1
        for i in range(len(names)):                                                               # parents come first
            j = rig.par[i]
            G[:, i, :3, :3] = S[:, i, :3, :3] @ (guard[2][i][:3, :3].T @ rig.rest[i][:3, :3] if how[i] is None else how[i])
            if j < 0 or names[i] == PRE + "Hips":
                G[:, i, :3, 3] = rig.rest[i][:3, 3] + (S[:, i, :3, 3] - guard[2][i][:3, 3]) * longer
            else:
                off = np.linalg.inv(rig.rest[j]) @ rig.rest[i]
                G[:, i, :3, 3] = np.einsum("fij,j->fi", G[:, j, :3, :3], off[:3, 3]) + G[:, j, :3, 3]
        for s, deg, sign in zip(("Left", "Right"), ARMS.get(clip, (0, 0)), (-1, 1)):
            for g in G:
                rig.turn(g, s + "Arm", np.array(Matrix.Rotation(np.radians(sign * deg), 3, Vector(np.cross(g[b("Spine2"), :3, 1], A(-1, 0, 0))))))
        # down to the ground
        up = np.maximum(src_low, 0.) - lowest(G, body)
        k = np.ones(5) / 5
        pad = np.concatenate([up[-3:-1], up, up[1:3]]) if clip in ("Walk", "Run") else np.pad(up, 2, "edge")
        up = np.convolve(pad, k, "valid")
        G[:, :, 2, 3] += up[:, None]
        if clip in STANDS:
            for s in ("Left", "Right"):
                f = b(s + "Foot")
                p = G[:, f, :3, 3]
                mid = np.median(p, 0)
                still = np.linalg.norm(S[:, f, :3, 3] - np.median(S[:, f, :3, 3], 0), axis=1) < .02
                lift = np.convolve(np.pad((~still).astype(float), 4, "edge"), np.ones(9) / 9, "valid")
                for q in range(n):
                    foot = G[q][rig.kids[f]].copy()
                    foot[:, :3, 3] += (mid - p[q]) * (1 - min(1., lift[q] * 2))
                    rig.plant(G[q], s, foot)
        print("%-8s %3d frames, body %+.3f..%+.3f, now lowest %.3f..%.3f (was %.3f..%.3f)" % ((clip, n, up.min(), up.max()) + tuple(f(lowest(G, body)) for f in (np.min, np.max)) + (src_low.min(), src_low.max())))
        # how far the hands are from the chest and from each other, there and here
        for s in ("Left", "Right"):
            d = lambda X, r: np.linalg.norm(X[:, b(s + "Hand"), :3, 3] - X[:, b("Spine2"), :3, 3], axis=1)
            o = "Right" if s == "Left" else "Left"
            h = lambda X: np.linalg.norm(X[:, b(s + "Hand"), :3, 3] - X[:, b(o + "Hand"), :3, 3], axis=1)
            print("   %-5s hand to chest %.2f..%.2f (was %.2f..%.2f), to the other hand %.2f..%.2f (was %.2f..%.2f)" % (s, d(G, 0).min(), d(G, 0).max(), d(S, 0).min(), d(S, 0).max(), h(G).min(), h(G).max(), h(S).min(), h(S).max()))
        rig.fingers(G, "Guard_" + clip)
        write(rig, G, "Anim_Av_Guard_" + clip)


def write(rig, G, name):
    keep = base.export

    def export(arm, nm, last):
        keep(arm, nm, last)
        a, z = os.path.join(RIG, nm + ".fbx"), os.path.join(OUT, nm + ".fbx")
        if os.path.exists(a):
            os.replace(a, z)
        print("   ->", os.path.relpath(z, base.ROOT))
    base.export = export
    try:
        rig.write(G, name)
    finally:
        base.export = keep


main()

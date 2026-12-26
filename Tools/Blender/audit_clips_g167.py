"""
G-167: measures every clip of the shared body the way the engine shows it, and says where an arm or a hand goes wrong.

The engine takes a bone's LENGTH from the mesh and only its turn against the parent bone from the clip (the hips also their place). So a clip is judged on the
skeleton of SK_Av_Body.fbx, never on the one in the clip's own file. Checked against the engine (AnimPose of SK_Av_Body, 12 poses of 9 clips): 0.000 cm.
Never carry "how far a bone is from its rest" from a clip over to another skeleton: the finger bones of the right hand lie turned by up to 180 degrees in the
old rest pose. That broke the right hand in every earlier Blender picture, while the engine showed it right.

  blender -b --factory-startup -P Tools/Blender/audit_clips_g167.py -- [only=Run,Walk] [from=<git commit>] [csv=<file>] [old=<csv to compare with>] [combos] [pics=<folder> n=7 per=3]
  prints one line per clip and writes the table (cm, degrees; the worst frame of the clip and its time)

What is measured, for both arms:
  body, head, legs, arm   how deep the forearm, hand or fingers are in the trunk, the head, a leg, the other arm (skinned vertices against the skinned surface)
  upper                   how deep the outer half of the upper arm is in the trunk
  wrist, elbow, shoulder  how far the joint is wrung about the bone's own length against the rest pose; bend: the wrist's bend
  hinge                   how far beside its own direction the elbow bends (90 and more: the wrong way)
  finger                  how deep two fingers are in each other
  jump, seam              the largest turn of an arm bone from one frame to the next; the same from the last frame to the first (loops)
"""
import csv
import math
import os
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(os.path.dirname(HERE))
ART = os.path.join(ROOT, "SourceArt", "Art", "Characters")
SAVE = os.path.join(ROOT, "Saved", "G167")
PRE, CX = "mixamorig:", .0325                                                                       # the FBX stand 3.25 cm to the side; here the body's middle is x = 0
KINDS = (("Rigged", "Anim_Prisoner_V3_", ""), ("Avatar", "Anim_Av_Guard_", "Guard_"), ("G50", "Anim_Trader_", "Trader_"))
SIDES = (("Left", 1), ("Right", -1))
FING = ("Thumb", "Index", "Middle", "Ring", "Pinky")
LOOPS = set("""Idle Idle_Hold Idle_Flash Walk Walk_Hold Walk_Flash Run Run_Hold Run_Flash FallLoop Crouch_Idle Crouch_Walk Carry Carry_Walk Tased_Loop Swim HandsUp
Sit_Rocket Sit_Boat Sit_ArmWrestle Sit_Toilet Lie_Bed Sit_Cards Sit_Sofa Sit_Bar Sit_Drive Sit_RideFront Sit_RideBack Sit_Okey Push_Walk Push_Brace Vacuum_Hold Vacuum_Suck
Saw_Hold Saw_Cut Drink_Hold Smoke_Hold Smoke_Draw Smoke_Draw_Zargana Gym_DumbbellHold Fish_Wait Fish_Reel Lockpick ArmWrestle Guard_Idle Guard_Walk Guard_Run Guard_Watch Guard_Point
Guard_Search Guard_Inspect Trader_BlackMarket_Idle Trader_Casino_Idle Trader_Club_Idle Trader_Drunkard_Idle Trader_GuardShip_Idle Trader_Mafia_Idle Trader_Stoner_Idle
Trader_Canteen_Idle""".split())
A = lambda *v: np.array(v, np.float64)


def options():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return dict(q.split("=", 1) if "=" in q else (q, "1") for q in a)


# ================================================================================================ files
def file_of(short):
    """Idle, Guard_Walk, Trader_Mafia_Idle -> (folder, name of the FBX without its ending)"""
    for folder, start, tag in KINDS[::-1]:
        if tag and short.startswith(tag):
            return folder, start + short[len(tag):]
    return "Rigged", "Anim_Prisoner_V3_" + short


def all_clips():
    out = []
    for folder, start, tag in KINDS:
        out += [tag + f[len(start):-4] for f in sorted(os.listdir(os.path.join(ART, folder))) if f.startswith(start) and f.endswith(".fbx")]
    return out


def path_of(short, commit=None):
    """The clip's FBX as it lies there, or as it was in a commit (kept in Saved/G167/src_<commit>)."""
    folder, name = file_of(short)
    if not commit:
        return os.path.join(ART, folder, name + ".fbx")
    d = os.path.join(SAVE, "src_" + commit)
    out = os.path.join(d, name + ".fbx")
    if not os.path.exists(out):
        os.makedirs(d, exist_ok=True)
        ptr = subprocess.run(["git", "show", "%s:SourceArt/Art/Characters/%s/%s.fbx" % (commit, folder, name)], cwd=ROOT, capture_output=True, check=True).stdout
        data = subprocess.run(["git", "lfs", "smudge"], cwd=ROOT, input=ptr, capture_output=True, check=True).stdout
        with open(out + ".part", "wb") as f:
            f.write(data)
        os.replace(out + ".part", out)
    return out


def unscaled(m):
    m = np.array(m, np.float64)
    m[:3, :3] /= np.linalg.norm(m[:3, :3], axis=0)
    return m


def load(path):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    return [o for o in bpy.data.objects if o not in old]


class Clip:
    """turn: (frames, bones, 3, 3) each bone against its parent; hips: (frames, 3) metres. 30 frames a second."""
    def __init__(self, turn, hips, loop=False, name=""):
        self.turn, self.hips, self.loop, self.name = turn, hips, loop, name

    def __len__(self):
        return len(self.hips)

    def copy(self):
        return Clip(self.turn.copy(), self.hips.copy(), self.loop, self.name)


def read_clip(short, sk, commit=None):
    """Reads an animation FBX; what has been read is kept beside it in Saved/G167 (by the file's date and size)."""
    p = path_of(short, commit)
    st = os.stat(p)
    keep = os.path.join(SAVE, "read", "%s_%s_%d_%d.npz" % (short, commit or "now", st.st_mtime, st.st_size))
    if os.path.exists(keep):
        z = np.load(keep)
        return Clip(z["turn"], z["hips"], short in LOOPS, short)
    sc = bpy.context.scene
    new = load(p)
    a = next(o for o in new if o.type == "ARMATURE")
    f0, f1 = a.animation_data.action.frame_range
    fps = sc.render.fps / sc.render.fps_base
    n = int(round((f1 - f0) / fps * 30))
    pb = [a.pose.bones[b] for b in sk.names]
    G = np.zeros((n + 1, len(pb), 4, 4))
    for i in range(n + 1):
        f = f0 + (f1 - f0) * i / n
        k = math.floor(f + 1e-4)
        sc.frame_set(int(k), subframe=float(min(max(f - k, 0), .999)))
        mw = np.array(a.matrix_world)
        G[i] = [mw @ np.array(b.matrix) for b in pb]
    G[..., :3, :3] /= np.linalg.norm(G[..., :3, :3], axis=-2, keepdims=True)
    for o in new:
        bpy.data.objects.remove(o)
    turn = G[..., :3, :3].copy()
    for b, j in enumerate(sk.par):
        if j >= 0:
            turn[:, b] = np.einsum("fji,fjk->fik", G[:, j, :3, :3], G[:, b, :3, :3])
    os.makedirs(os.path.dirname(keep), exist_ok=True)
    c = Clip(turn, G[:, 0, :3, 3] - A(CX, 0, 0), short in LOOPS, short)
    np.savez_compressed(keep, turn=c.turn, hips=c.hips)
    return c


# ================================================================================================ the shared body
def quat(m):
    """(..., 3, 3) -> (..., 4) w x y z"""
    m = np.asarray(m, np.float64)
    q = np.empty(m.shape[:-2] + (4,))
    t = np.stack([m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2], m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2], m[..., 1, 1] - m[..., 0, 0] - m[..., 2, 2], m[..., 2, 2] - m[..., 0, 0] - m[..., 1, 1]], -1)
    k = t.argmax(-1)
    s = np.sqrt(np.maximum(1 + np.take_along_axis(t, k[..., None], -1)[..., 0], 1e-12)) * 2
    a, b, c = m[..., 2, 1] - m[..., 1, 2], m[..., 0, 2] - m[..., 2, 0], m[..., 1, 0] - m[..., 0, 1]
    d, e, f = m[..., 1, 0] + m[..., 0, 1], m[..., 0, 2] + m[..., 2, 0], m[..., 2, 1] + m[..., 1, 2]
    v = np.stack([np.stack([s / 4, a / s, b / s, c / s], -1), np.stack([a / s, s / 4, d / s, e / s], -1), np.stack([b / s, d / s, s / 4, f / s], -1), np.stack([c / s, e / s, f / s, s / 4], -1)], -2)
    q = np.take_along_axis(v, k[..., None, None], -2)[..., 0, :]
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def mat(q):
    q = np.asarray(q, np.float64)
    q = q / np.linalg.norm(q, axis=-1, keepdims=True)
    w, x, y, z = np.moveaxis(q, -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1), np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def twist(R, axis):
    """Degrees that the turn R goes round `axis` (the rest is swing). R: (..., 3, 3)"""
    q = quat(R)
    a = 2 * np.arctan2(q[..., 1:] @ np.asarray(axis, np.float64), q[..., 0])
    return np.degrees((a + math.pi) % (2 * math.pi) - math.pi)


def angle(R):
    return np.degrees(np.arccos(np.clip((np.trace(R, axis1=-2, axis2=-1) - 1) / 2, -1, 1)))


unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Body:
    """Skeleton and skin of the shared body in the prisoner's clothes, sculpt space (metres, z up, the face looks to -y, his left is +x)."""
    PARTS = ("Body", "Top_Jumpsuit", "Pants_Jumpsuit", "Shoes_WorkBoot")

    def __init__(self, parts=PARTS, shapes=None, folder=os.path.join(ART, "Avatar")):
        V, W, T, P = [], [], [], []
        n = 0
        for k, part in enumerate(parts):
            new = load(os.path.join(folder, "SK_Av_%s.fbx" % part))
            arm, o = next(q for q in new if q.type == "ARMATURE"), next(q for q in new if q.type == "MESH")
            if k == 0:
                self.names = [b.name for b in arm.data.bones]
                self.ix = {b[len(PRE):]: i for i, b in enumerate(self.names)}
                self.par = [self.names.index(b.parent.name) if b.parent else -1 for b in arm.data.bones]
                self.rest = np.array([unscaled(arm.matrix_world @ b.matrix_local) for b in arm.data.bones])
                self.rest[:, 0, 3] -= CX
            me, mw = o.data, np.array(o.matrix_world, np.float64)
            co = np.empty(len(me.vertices) * 3)
            ks = me.shape_keys.key_blocks if me.shape_keys else None
            (ks[0].data if ks else me.vertices).foreach_get("co", co)
            tot = co.copy()
            for s, w in (shapes or {}).items():
                if ks and s in ks:
                    c = np.empty_like(co)
                    ks[s].data.foreach_get("co", c)
                    tot += (c - co) * w
            v = tot.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3] - A(CX, 0, 0)
            g = {q.index: self.names.index(q.name) for q in o.vertex_groups if q.name in self.names}
            w = np.zeros((len(v), len(self.names)))
            for q in me.vertices:
                for e in q.groups:
                    if e.group in g:
                        w[q.index, g[e.group]] = e.weight
            me.calc_loop_triangles()
            t = np.empty(len(me.loop_triangles) * 3, np.int64)
            me.loop_triangles.foreach_get("vertices", t)
            V.append(v)
            W.append(w / np.maximum(w.sum(1, keepdims=True), 1e-9))
            T.append(t.reshape(-1, 3) + n)
            P.append(np.full(len(v), k))
            n += len(v)
            for q in new:
                bpy.data.objects.remove(q)
        self.V, self.W, self.T, self.part, self.parts = np.concatenate(V), np.concatenate(W), np.concatenate(T), np.concatenate(P), parts
        self.top = np.argsort(-self.W, 1)[:, :6]                                                    # six bones a vertex are plenty
        self.tw = np.take_along_axis(self.W, self.top, 1)
        self.tw /= self.tw.sum(1, keepdims=True)
        self.off = np.array([(self.rest[j][:3, :3].T @ (self.rest[i][:3, 3] - self.rest[j][:3, 3])) if j >= 0 else self.rest[i][:3, 3] for i, j in enumerate(self.par)])
        self.R0 = self.rest[:, :3, :3]
        self.J = {b: self.rest[i][:3, 3] for b, i in self.ix.items()}
        self.kids = [[j for j in range(len(self.names)) if self._under(j, i)] for i in range(len(self.names))]
        self.inv = np.linalg.inv(self.rest)
        self._regions()

    def _under(self, j, i):
        while j >= 0:
            if j == i:
                return True
            j = self.par[j]
        return False

    def fk(self, clip, f=None):
        """World matrices (frames, bones, 4, 4) of a clip on this body, as the engine has them."""
        t = clip.turn if f is None else clip.turn[f]
        h = clip.hips if f is None else clip.hips[f]
        G = np.zeros(t.shape[:-2] + (4, 4))
        G[..., 3, 3] = 1
        for b, j in enumerate(self.par):
            if j < 0:
                G[..., b, :3, :3], G[..., b, :3, 3] = t[..., b, :, :], h
            else:
                G[..., b, :3, :3] = G[..., j, :3, :3] @ t[..., b, :, :]
                G[..., b, :3, 3] = G[..., j, :3, 3] + (G[..., j, :3, :3] @ self.off[b])
        return G

    def clip_of(self, G, like=None, loop=False, name=""):
        """The clip whose fk() is G (its bone lengths are lost)."""
        t = G[..., :3, :3].copy()
        for b, j in enumerate(self.par):
            if j >= 0:
                t[:, b] = np.einsum("fji,fjk->fik", G[:, j, :3, :3], G[:, b, :3, :3])
        return Clip(t, G[:, 0, :3, 3].copy(), like.loop if like else loop, like.name if like else name)

    def skin(self, g, which=None):
        """Skinned points of one frame."""
        M = (g @ self.inv)[:, :3]                                                                   # (bones, 3, 4)
        V, top, tw = (self.V, self.top, self.tw) if which is None else (self.V[which], self.top[which], self.tw[which])
        Q = np.einsum("vk,vkij->vij", tw, M[top])
        return np.einsum("vij,vj->vi", Q[:, :, :3], V) + Q[:, :, 3]

    def _regions(self):
        """Which vertices are tested, and the closed shells they are tested against: the outermost skin or cloth all round trunk, head, legs and arms."""
        i, W = self.ix, self.W
        col = lambda f: W[:, [k for b, k in i.items() if f(b)]].sum(1)
        trunk = col(lambda b: b.startswith(("Hips", "Spine", "Neck")) or b.endswith("Shoulder"))
        head = col(lambda b: b.startswith("Head"))
        up, fore, hand, leg = {}, {}, {}, {}
        for s, _ in SIDES:
            up[s] = col(lambda b: b == s + "Arm")
            fore[s] = col(lambda b: b.startswith((s + "ForeArm", s + "Hand")))
            hand[s] = col(lambda b: b.startswith(s + "Hand"))
            leg[s] = col(lambda b: b.startswith((s + "UpLeg", s + "Leg", s + "Foot", s + "Toe")))
        body = self.part == 0
        J = self.J
        X_, Y_, Z_ = np.eye(3)
        self.shell = {}
        legs = leg["Left"] + leg["Right"]
        z0, z1 = J["LeftUpLeg"][2] - .07, 1.185
        self.shell["body"] = self._tube(trunk + .6 * legs > .5, [(A(0, .055, z), X_, -Y_) for z in np.linspace(z0, z1, 32)], 48, .36,
                                        {k: i["Hips"] for b, k in i.items() if b[-3:] in ("Leg", "oot", "ase", "End")} | {i[s + b]: i[s + "Shoulder"] for s, _ in SIDES for b in ("Arm", "ForeArm")})
        hv = self.V[(head > .5) & body]
        c = (hv.min(0) + hv.max(0)) / 2 * A(0, 1, 1)
        self.shell["head"] = self._tube((head > .5) & body, [(c, X_, -Y_, Z_ * -math.cos(t), math.sin(t)) for t in np.linspace(.12, math.pi - .12, 26)], 48, .36)
        tubes = []
        for s, sg in SIDES:
            rings = []
            for a, b, t in (("UpLeg", "Leg", np.linspace(-.02, .94, 11)), ("Leg", "Foot", np.linspace(.04, .96, 10))):
                p, q = J[s + a], J[s + b]
                w = unit(q - p)
                u = unit(X_ - w * w[0])
                rings += [(p + (q - p) * k, u, np.cross(u, w) * -1) for k in t]
            tubes.append(self._tube((leg[s] > .5) & ~body, rings, 24, .15))
            rings = []
            for a, b, t in (("Arm", "ForeArm", np.linspace(.12, .97, 9)), ("ForeArm", "Hand", np.linspace(.05, 1., 9))):
                p, q = J[s + a], J[s + b]
                w = unit(q - p)
                u = unit(Z_ - w * w[2])
                rings += [(p + (q - p) * k, u, np.cross(u, w) * -1) for k in t]
            arm = self._tube(up[s] + fore[s] > .5, rings, 20, .13)
            self.shell["arm" + s] = self._join([arm, self._capped((hand[s] > .5) & body)])
        self.shell["legs"] = self._join(tubes)
        self.test, self.upper = {}, {}
        rs = np.random.RandomState(1)
        for s, sg in SIDES:
            m = np.where((fore[s] > .6) & body)[0]
            h = np.abs(self.V[m, 0]) > abs(J[s + "Hand"][0]) - .01
            a, b = m[h], m[~h]
            self.test[s] = np.sort(np.concatenate([rs.choice(a, min(len(a), 620), False), rs.choice(b, min(len(b), 260), False)]))
            a0, a1 = J[s + "Arm"], J[s + "ForeArm"]
            t = (self.V - a0) @ (a1 - a0) / ((a1 - a0) @ (a1 - a0))
            m = np.where((up[s] > .5) & (t > .5) & (self.V[:, 0] * sg > .2))[0]
            self.upper[s] = np.sort(rs.choice(m, min(len(m), 260), False))

    def _tube(self, verts, rings, n, far, give=None):
        """A closed shell: from outside towards the middle of every ring, the first face of `verts` that is met. ring: (middle, u, v[, w, k]): directions u, v, or on a ball w + k (u, v).
        give: {bone: the bone its weights go to}, so that the seat does not fold with the thighs"""
        F_ = self.T[verts[self.T].all(1)]
        tree = BVHTree.FromPolygons(self.V.tolist(), F_.tolist(), all_triangles=True)
        P, r = np.zeros((len(rings), n, 3)), np.full((len(rings), n), np.nan)
        W = np.zeros((len(rings), n, len(self.names)))
        D = np.zeros((len(rings), n, 3))
        for j, g in enumerate(rings):
            for i in range(n):
                a = 2 * math.pi * i / n
                d = g[1] * math.cos(a) + g[2] * math.sin(a)
                D[j, i] = d if len(g) == 3 else g[3] + g[4] * d
                at, no, f, dist = tree.ray_cast((g[0] + D[j, i] * far).tolist(), (-D[j, i]).tolist(), far)
                if at is not None:
                    r[j, i] = far - dist
                    q = self.V[F_[f]]
                    e = np.linalg.solve(np.array([q[0] - q[2], q[1] - q[2], np.cross(q[0] - q[2], q[1] - q[2]) * 1e3]).T, np.array(at) - q[2])
                    b = np.clip(A(e[0], e[1], 1 - e[0] - e[1]), 0, 1)
                    W[j, i] = b @ self.W[F_[f]] / max(b.sum(), 1e-9)
            r[j][r[j] < .55 * np.nanmedian(r[j])] = np.nan                                         # through a hole: the inside of the other side
        if len(rings[0]) == 3:                                                                      # single spikes (a hem, a rim)
            near = np.stack([np.roll(np.pad(r, ((1, 1), (0, 0)), "edge"), k, 1)[1 + d:len(r) + 1 + d] for d in (-1, 0, 1) for k in (-2, -1, 0, 1, 2)])
            r[np.abs(r - np.nanmedian(near, 0)) > .016] = np.nan
        bad = np.isnan(r)
        r[bad], W[bad] = 0, 0
        w = (~bad).astype(float)
        for _ in range(400):                                                                        # holes (arms, legs, neck): filled from their rim
            if w.min() > 0:
                break
            R_, S_, N_ = r * w, W * w[..., None], w.copy()
            for ax, sh in ((1, 1), (1, -1), (0, 1), (0, -1)):
                k, a, b = np.roll(w, sh, ax), np.roll(r * w, sh, ax), np.roll(W * w[..., None], sh, ax)
                if ax == 0:                                                                         # the first ring has none before it, the last none after it
                    e = 0 if sh == 1 else -1
                    k[e], a[e], b[e] = 0, 0, 0
                R_, S_, N_ = R_ + a, S_ + b, N_ + k
            new = (w == 0) & (N_ > 0)
            r[new], W[new] = R_[new] / np.maximum(N_[new], 1e-9), S_[new] / np.maximum(N_[new], 1e-9)[:, None]
            w[new] = 1
        P = np.array([g[0] for g in rings])[:, None] + D * r[..., None]
        m = len(rings)
        V = np.concatenate([P.reshape(-1, 3), P[0].mean(0)[None], P[-1].mean(0)[None]])
        W = np.concatenate([W.reshape(-1, len(self.names)), W[0].mean(0)[None], W[-1].mean(0)[None]])
        for a, b in (give or {}).items():
            W[:, b] += W[:, a]
            W[:, a] = 0
        T = []
        for j in range(m - 1):
            for i in range(n):
                a, b, c, d = j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i
                T += [(a, b, c), (a, c, d)]
        for i in range(n):
            T += [(m * n, (i + 1) % n, i), (m * n + 1, (m - 1) * n + i, (m - 1) * n + (i + 1) % n)]
        T = np.array(T)
        vol = np.einsum("ij,ij->i", V[T[:, 0]], np.cross(V[T[:, 1]], V[T[:, 2]])).sum()
        return self._shell(V, W, T if vol > 0 else T[:, ::-1])

    def _capped(self, verts):
        F_ = self.T[verts[self.T].all(1)]
        ids, inv = np.unique(F_, return_inverse=True)
        T, V, W = inv.reshape(-1, 3), self.V[ids], self.W[ids]
        key = np.round(V, 6)                                                                        # one point where the UVs are cut
        _, first, same = np.unique(key, axis=0, return_index=True, return_inverse=True)
        T, V, W = same.reshape(-1)[T], V[first], W[first]
        E = {}
        for t in T:
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                E[(a, b)] = 1
        rim = [(a, b) for a, b in E if (b, a) not in E]
        c = np.unique(np.array(rim).ravel())
        T = np.concatenate([T, np.array([(b, a, len(V)) for a, b in rim])])
        return self._shell(np.concatenate([V, V[c].mean(0)[None]]), np.concatenate([W, W[c].mean(0)[None]]), T)

    def _shell(self, V, W, T):
        top = np.argsort(-W, 1)[:, :4]
        w = np.take_along_axis(W, top, 1)
        return V, top, w / np.maximum(w.sum(1, keepdims=True), 1e-9), T

    @staticmethod
    def _join(parts):
        n = np.cumsum([0] + [len(p[0]) for p in parts])
        return tuple(np.concatenate([p[k] + (n[i] if k == 3 else 0) for i, p in enumerate(parts)]) for k in range(4))

    def shell_at(self, g, k):
        V, top, tw, T = self.shell[k]
        M = (g @ self.inv)[:, :3]
        Q = np.einsum("vk,vkij->vij", tw, M[top])
        return np.einsum("vij,vj->vi", Q[:, :, :3], V) + Q[:, :, 3], T

    def tree(self, g, k):
        V, T = self.shell_at(g, k)
        return BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True)


THICK = dict(body=.24, head=.24, legs=.11, arm=.065, upper=.12)                                     # nothing can be deeper: a fold in the skin, not a depth


RAYS = [tuple(unit(A(*d)).tolist()) for d in ((.31, -.92, .23), (-.83, .35, .43), (.52, .61, -.60))]


def inside(tree, p, at, n, d):
    """Is p behind the skin? at, n, d: the nearest point of the closed shell. Where the shell is folded the nearest face can look the wrong way, so a deep one must also cross the shell an odd number of times."""
    if (p[0] - at[0]) * n[0] + (p[1] - at[1]) * n[1] + (p[2] - at[2]) * n[2] >= -.3 * d:                       # not just beside a sharp rim
        return False
    if d < .03:
        return True
    odd = 0
    for r in RAYS:
        q, c = p, 0
        while c < 24:
            hit, _, _, _ = tree.ray_cast(q, r, 2.)
            if hit is None:
                break
            c += 1
            q = (hit[0] + r[0] * 1e-5, hit[1] + r[1] * 1e-5, hit[2] + r[2] * 1e-5)
        odd += c % 2
    return odd >= 2


def depth(tree, P, far=.22):
    """How deep each point is inside a skin (metres; outside: 0). far: the thickest it can be."""
    out = np.zeros(len(P))
    find = tree.find_nearest
    for i, p in enumerate(P):
        at, n, _, d = find(p, far)
        if at is not None and inside(tree, p, at, n, d):
            out[i] = d
    return out


# ================================================================================================ joints
class Arms:
    """The arm's own axes in the rest pose (a T, palms down)."""
    def __init__(self, body):
        self.up, self.fore, self.hinge = {}, {}, {}
        for s, sg in SIDES:
            J = body.J
            self.up[s], self.fore[s] = unit(J[s + "ForeArm"] - J[s + "Arm"]), unit(J[s + "Hand"] - J[s + "ForeArm"])
            self.hinge[s] = unit(np.cross(self.up[s], A(0, -1, 0)))                                 # a turn about this bends the elbow

    def measure(self, body, G, s):
        """Joints of one arm over all frames (degrees)."""
        i = body.ix
        D = {b: G[:, i[s + b], :3, :3] @ body.R0[i[s + b]].T for b in ("Shoulder", "Arm", "ForeArm", "Hand")}
        rel = lambda a, b: np.einsum("fji,fjk->fik", D[a], D[b])
        w, e, h = rel("ForeArm", "Hand"), rel("Arm", "ForeArm"), rel("Shoulder", "Arm")
        tw = twist(w, self.fore[s])
        bend = np.degrees(np.arccos(np.clip(np.einsum("i,fij,j->f", self.fore[s], w, self.fore[s]), -1, 1)))
        d = np.einsum("fij,j->fi", e, self.fore[s])
        flex = np.degrees(np.arccos(np.clip(d @ self.up[s], -1, 1)))
        ax = unit(np.cross(self.up[s], d))
        off = np.degrees(np.arccos(np.clip(ax @ self.hinge[s], -1, 1)))
        return dict(wrist=np.abs(tw), bend=bend, elbow=np.abs(twist(e, self.fore[s])), shoulder=np.abs(twist(h, self.up[s])), flex=flex, hinge=np.where(flex > 18, off, 0))


# fingers as chains of round sticks (radii of hand_g55.py, a little less: flesh gives way)
def finger_radii():
    import hand_g55 as H
    return {f: np.array(H.RAD[f]) * H.HK * .88 for f in FING}


def seg_dist(a, b, c, d):
    """Smallest distance of the sticks a-b and c-d; arrays (..., 3)."""
    u, v, w = b - a, d - c, a - c
    A_, B, C = (u * u).sum(-1), (u * v).sum(-1), (v * v).sum(-1)
    D, E = (u * w).sum(-1), (v * w).sum(-1)
    den = A_ * C - B * B
    s = np.where(den > 1e-12, np.clip((B * E - C * D) / np.maximum(den, 1e-12), 0, 1), 0)
    t = np.clip((B * s + E) / np.maximum(C, 1e-12), 0, 1)
    s = np.clip((B * t - D) / np.maximum(A_, 1e-12), 0, 1)
    return np.linalg.norm(w + s[..., None] * u - t[..., None] * v, axis=-1), s, t


def fingers(body, G, s, rad):
    """How deep neighbouring fingers are in each other (metres), per frame. Knuckles are left out: there the skin is one."""
    P = {f: np.stack([G[:, body.ix["%sHand%s%d" % (s, f, k)], :3, 3] for k in (1, 2, 3, 4)], 1) for f in FING}
    worst = np.zeros(len(G))
    for i, f in enumerate(FING):
        for g in FING[i + 1:]:
            for a in range(3):
                for b in range(3):
                    if a + b == 0 or (f == "Thumb" and a == 0):
                        continue
                    d, u, v = seg_dist(P[f][:, a], P[f][:, a + 1], P[g][:, b], P[g][:, b + 1])
                    r = rad[f][a] + (rad[f][a + 1] - rad[f][a]) * u + rad[g][b] + (rad[g][b + 1] - rad[g][b]) * v
                    worst = np.maximum(worst, r - d)
    return worst


# ================================================================================================ the audit
COLS = ("body", "head", "legs", "arm", "upper", "wrist", "elbow", "shoulder", "bend", "hinge", "finger", "jump", "seam")
UNIT = dict(body=100, head=100, legs=100, arm=100, upper=100, finger=100)


def audit(body, arms, clip, every=2, rad=None, detail=False):
    """{column: (worst value, time in s, side)}"""
    G = body.fk(clip)
    n = len(G)
    fr = sorted(set(range(0, n, every)) | {n - 1})
    out = {c: (0., 0., "") for c in COLS}
    curve = {c: {s: np.zeros(n) for s, _ in SIDES} for c in COLS}

    def put(c, s, v, at=None):
        v = np.asarray(v, np.float64)
        k = int(v.argmax())
        f = k if at is None else at[k]
        if v[k] > out[c][0]:
            out[c] = (float(v[k]), f / 30., s[0])
    D = {k: {s: np.zeros(len(fr)) for s, _ in SIDES} for k in ("body", "head", "legs", "arm", "upper")}
    for q, f in enumerate(fr):
        t = {k: body.tree(G[f], k) for k in ("body", "head", "legs", "armLeft", "armRight")}
        for s, _ in SIDES:
            P = body.skin(G[f], body.test[s]).tolist()
            for k in ("body", "head", "legs"):
                D[k][s][q] = depth(t[k], P, THICK[k]).max()
            D["arm"][s][q] = depth(t["armRight" if s == "Left" else "armLeft"], P, THICK["arm"]).max()
            D["upper"][s][q] = depth(t["body"], body.skin(G[f], body.upper[s]).tolist(), THICK["upper"]).max()
    rad = rad or finger_radii()
    for s, _ in SIDES:
        for k in D:
            put(k, s, D[k][s] * 100, fr)
            curve[k][s] = np.interp(np.arange(n), fr, D[k][s]) * 100
        m = arms.measure(body, G, s)
        for k in ("wrist", "elbow", "shoulder", "bend", "hinge"):
            put(k, s, m[k])
            curve[k][s] = m[k]
        fi = fingers(body, G, s, rad) * 100
        put("finger", s, fi)
        curve["finger"][s] = fi
        for b in ("Arm", "ForeArm", "Hand"):
            R = G[:, body.ix[s + b], :3, :3]
            put("jump", s, np.r_[0, angle(np.einsum("fji,fjk->fik", R[:-1], R[1:]))])
            if clip.loop:
                put("seam", s, angle(R[-1].T @ R[0])[None], [n - 1])
    return (out, curve) if detail else out


def combine(base, over, roots, body):
    """The graph's overlays: the bones below `roots` from the other clip (looped over the base)."""
    c = base.copy()
    keep = [b for r in roots for b in body.kids[body.ix[r.lstrip("-")]] if not (r[0] == "-" and b == body.ix[r[1:]])]
    f = np.arange(len(base)) % max(len(over) - 1, 1) if len(over) > 1 else np.zeros(len(base), int)
    c.turn[:, keep] = over.turn[f][:, keep]
    return c


ARM_R, BOTH = ("RightShoulder",), ("LeftShoulder", "RightShoulder")
COMBOS = [(b, o, r) for b in ("Idle", "Walk", "Run", "Crouch_Walk") for o, r in (("Idle_Hold", ("-RightHand",)), ("Idle_Flash", ARM_R), ("Carry", BOTH), ("Drink_Hold", ARM_R), ("Smoke_Hold", ARM_R),
          ("Smoke_Draw_Zargana", ARM_R), ("Gym_DumbbellHold", ARM_R), ("Vacuum_Hold", BOTH), ("Vacuum_Suck", BOTH), ("Saw_Hold", ("Spine1",)), ("Saw_Cut", ("Spine",)))]
SHOTS = "Reach PickUp Press Pull Give Dig ToolSwing Shove Kick BallThrow Drink Smoke_TakeOut Smoke_Light_Zargana Smoke_Blow_Zargana Smoke_Cough_Zargana Smoke_Flick TossMoney Gym_PunchL Gym_PunchR Gym_Curl".split()


def shot_over(base, shot, body):
    """A one-shot clip from Spine up over the legs of another clip, as long as the shot."""
    c = shot.copy()
    keep = set(body.kids[body.ix["Spine"]])
    f = np.arange(len(shot)) % max(len(base) - 1, 1)
    low = [b for b in range(len(body.names)) if b not in keep]
    c.turn[:, low] = base.turn[f][:, low]
    c.hips = base.hips[f].copy()
    c.loop = False
    return c


def line(name, r):
    return "%-28s " % name + " ".join("%s %5.1f%s@%-5.2f" % (c, r[c][0], r[c][2] or "-", r[c][1]) for c in COLS)


def write_csv(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["clip"] + [q for c in COLS for q in (c, c + "_t", c + "_side")])
        for n, r in rows:
            w.writerow([n] + [q for c in COLS for q in ("%.2f" % r[c][0], "%.2f" % r[c][1], r[c][2])])


def read_csv(path):
    with open(path, encoding="utf8", newline="") as f:
        return {r["clip"]: {c: (float(r[c]), float(r[c + "_t"]), r[c + "_side"]) for c in COLS} for r in csv.DictReader(f)}


# ================================================================================================ quick pictures
PAINT = dict(Body=(.80, .55, .42), Top=(.72, .33, .13), Pants=(.62, .28, .12), Shoes=(.16, .12, .10))


def draw(body, rows, out, step=1.0, high=1.95, px=230, turn=(24, -24), low=-.06, size=1.):
    """rows: [(text, [bone matrices of the people in this row])]; every row is drawn once per angle in `turn` (degrees the people are turned to their right, seen from the front)."""
    sc = bpy.context.scene
    for o in list(sc.objects):
        bpy.data.objects.remove(o)
    lines = [(t if k == 0 else "", G, a) for t, G in rows for k, a in enumerate(turn)]
    wide = max(len(G) for _, G, _ in lines) * step
    tall = len(lines) * high
    made = []
    if not hasattr(body, "sheets"):
        body.sheets = []
        for k, part in enumerate(body.parts):
            m = np.where(body.part == k)[0]
            f = body.T[(body.part[body.T] == k).all(1)] - m[0]
            me = bpy.data.meshes.new("d_" + part)
            me.vertices.add(len(m))
            me.loops.add(len(f) * 3)
            me.loops.foreach_set("vertex_index", f.ravel().astype(np.int32))
            me.polygons.add(len(f))
            me.polygons.foreach_set("loop_start", np.arange(0, len(f) * 3, 3, dtype=np.int32))
            me.update(calc_edges=True)
            me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
            body.sheets.append((part, m, me))
    for r, (text, G, a) in enumerate(lines):
        z = (len(lines) - 1 - r) * high
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
        R = A((c, s_, 0), (-s_, c, 0), (0, 0, 1)).reshape(3, 3).T
        for i, g in enumerate(G):
            P = body.skin(g)
            mid = g[body.ix["Hips"], :3, 3] * A(1, 1, 0)
            P = (P - mid) @ R.T * size + A((i + .5) * step, 0, z)
            for part, m, me in body.sheets:
                q = me.copy()
                q.vertices.foreach_set("co", P[m].astype(np.float32).ravel())
                q.update()
                o = bpy.data.objects.new(part, q)
                o.color = PAINT[part.split("_")[0]] + (1,)
                sc.collection.objects.link(o)
                made.append(q)
        if text:
            cu = bpy.data.curves.new("t", "FONT")
            cu.body, cu.size = text, .10
            o = bpy.data.objects.new("t", cu)
            o.location, o.rotation_euler, o.color = (.03, -2, z + high - .13), (math.pi / 2, 0, 0), (1, .9, .1, 1)
            sc.collection.objects.link(o)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type, cam.data.ortho_scale = "ORTHO", max(wide, tall)
    cam.location, cam.rotation_euler = (wide / 2, -9, tall / 2 + low), (math.pi / 2, 0, 0)
    sc.render.engine = "BLENDER_WORKBENCH"
    d = sc.display.shading
    d.light, d.color_type, d.show_cavity, d.show_shadows = "STUDIO", "OBJECT", True, False
    d.cavity_type = "BOTH"
    sc.display.render_aa = "8"
    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")
    sc.world.color = (.09, .10, .11)
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = int(wide * px), int(tall * px)
    sc.render.image_settings.file_format = "JPEG" if out.endswith("jpg") else "PNG"
    sc.render.image_settings.quality = 88
    sc.render.filepath = out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    for o in list(sc.objects):
        bpy.data.objects.remove(o)
    for q in made:
        bpy.data.meshes.remove(q)


def moments(clip, n):
    """n frames spread over a clip; a loop's last frame is its first."""
    k = len(clip) - 1
    return [int(round(k * i / (n if clip.loop else max(n - 1, 1)))) for i in range(n)]


if __name__ == "__main__":
    O = options()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body = Body()
    arms, rad = Arms(body), finger_radii()
    commit = O.get("from")
    want = [c for c in O["only"].split(",")] if "only" in O else all_clips()
    rows = []
    if "combos" in O:
        got = {}
        R_ = lambda n: got.setdefault(n, read_clip(n, body, commit))
        for b, o, r in COMBOS:
            rows.append(("%s + %s" % (b, o), audit(body, arms, combine(R_(b), R_(o), r, body), 3, rad)))
            print(line(*rows[-1]), flush=True)
        for b in ("Idle", "Walk", "Run"):
            for o in SHOTS:
                rows.append(("%s / %s" % (b, o), audit(body, arms, shot_over(R_(b), R_(o), body), 3, rad)))
                print(line(*rows[-1]), flush=True)
    elif "pics" in O:
        n, per = int(O.get("n", 7)), int(O.get("per", 3))
        for k in range(0, len(want), per):
            draw(body, [(c, list(body.fk(q, moments(q, n)))) for c in want[k:k + per] for q in (read_clip(c, body, commit),)], os.path.join(O["pics"], "p_%02d.jpg" % (k // per)))
            print("p_%02d" % (k // per), " ".join(want[k:k + per]), flush=True)
    else:
        for c in want:
            rows.append((c, audit(body, arms, read_clip(c, body, commit), int(O.get("every", 2)), rad)))
            print(line(*rows[-1]), flush=True)
    if "csv" in O:
        write_csv(O["csv"], rows)
    if "old" in O:
        old = read_csv(O["old"])
        for n, r in rows:
            if n in old:
                print("%-28s " % n + "  ".join("%s %.1f>%.1f" % (c, old[n][c][0], r[c][0]) for c in COLS))
    print("DONE", len(rows))

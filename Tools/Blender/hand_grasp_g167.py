"""
G-167: closes the hand of hand_g55.py round things and prints the angles for its POSES (and where the thing sits, for its HOLDS).

  blender -b --factory-startup -P hand_grasp_g167.py -- [only=bar,ball,...] [out=<picture.png>] [old=fist,grip]

Every finger closes from open towards a fist; a phalanx that touches stays there and only the joints beyond it go on. The thumb looks for the
place where it lies on the thing or over the fingers without going into either. All of it with the capsules of the fingers (RAD of hand_g55),
so run it again and copy the lines when their thickness changes. Lengths in the hand's own cm (local units x 144), axes as in hand_g55:
u along the fingers, v towards the thumb, w out of the back of the hand.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hand_g55 as H  # noqa: E402

K = H.HK * 100
RAD = {f: np.array(H.RAD[f]) * K for f in H.ALLF}
SOFT = .10                                                                                          # the skin gives that much
OPEN = {"Index": (-4, 4, 2, 4), "Middle": (-6, 4, 2, 0), "Ring": (-4, 5, 2, -3), "Pinky": (-3, 6, 3, -6)}
SHUT = {"Index": (84, 104, 62, -5), "Middle": (86, 104, 62, -1), "Ring": (88, 104, 62, 4), "Pinky": (92, 100, 60, 10)}
# thumb: flex, abduct, twist, middle joint, last joint: what is comfortable, how far from it costs one, and what no thumb does
COMFORT = np.array([(18, 18), (-8, 14), (24, 18), (26, 20), (28, 22)], float)
LIMIT = np.array([(-25, 62), (-42, 24), (-32, 60), (-4, 66), (-10, 78)], float)


class Solid:
    def __init__(s, kind, at, half, axes=None):
        s.kind, s.at, s.half, s.R = kind, np.array(at, float), np.array(half, float), np.eye(3) if axes is None else np.array(axes, float)

    def d(s, P):
        L = (np.atleast_2d(P) - s.at) @ s.R
        if s.kind == "ball":
            return np.linalg.norm(L, axis=1) - s.half[0]
        if s.kind == "rod":
            q, h = L[:, :2], s.half[:2]
            k, k2 = np.linalg.norm(q / h, axis=1), np.linalg.norm(q / h ** 2, axis=1)
            r = np.where(k2 > 1e-9, k * (k - 1) / np.maximum(k2, 1e-9), -min(h))                    # near enough for an oval
            q = np.stack([r, np.abs(L[:, 2]) - s.half[2]], 1)
        else:
            q = np.abs(L) - s.half
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)


# ---------------------------------------------------------------------------------------------------- closing
def lerp(p, q, t):
    return tuple(x + (y - x) * u for x, y, u in zip(p, q, t))


def joints(pose, f):
    q = H.fk(pose)
    P = [q[f, i][1] * K for i in range(4)]
    e = P[3] - P[2]
    P[3] = P[3] - e / np.linalg.norm(e) * RAD[f][3]                                                 # the middle of the round tip
    return P, q[f, 2][0]


def capsule(P, f, i, lo=0., n=6):
    t = np.linspace(lo, 1, n)[:, None]
    return P[i] * (1 - t) + P[i + 1] * t, (RAD[f][i] * (1 - t) + RAD[f][i + 1] * t)[:, 0]


def close_finger(f, solids, shut=None):
    A, B, t, first = OPEN[f], shut or SHUT[f], np.zeros(3), 0
    pose = lambda t: {f: lerp(A, B, (t[0], t[1], t[2], t[0]))}

    def gaps(x):
        u = t.copy()
        u[first:] = x
        P, _ = joints(pose(u), f)
        out = []
        for i in range(first, 3):
            X, R = capsule(P, f, i)
            out.append(min(float((s.d(X) - R * 1.06).min()) for s in solids) + SOFT)
        return out

    while first < 3:
        lo, hi, hit = t[2], 1., None
        while lo < 1.:
            x = min(1., lo + 1 / 24)
            g = gaps(x)
            if min(g) < 0:
                hi, hit = x, first + int(np.argmin(g))
                break
            lo = x
        if hit is None:
            t[first:] = 1.
            break
        for _ in range(6):
            m = (lo + hi) / 2
            g = gaps(m)
            if min(g) < 0:
                hi, hit = m, first + int(np.argmin(g))
            else:
                lo = m
        t[first:] = lo
        first = hit + 1
    return tuple(round(a, 1) for a in pose(t)[f])


def nelder(f, x0, step, n):
    m = len(x0)
    S = [np.array(x0, float)] + [np.array(x0, float) + step[i] * np.eye(m)[i] for i in range(m)]
    V = [f(s) for s in S]
    for _ in range(n):
        o = np.argsort(V)
        S, V = [S[i] for i in o], [V[i] for i in o]
        c = np.mean(S[:-1], axis=0)
        r = 2 * c - S[-1]
        vr = f(r)
        if vr < V[0]:
            e = 3 * c - 2 * S[-1]
            ve = f(e)
            S[-1], V[-1] = (e, ve) if ve < vr else (r, vr)
        elif vr < V[-2]:
            S[-1], V[-1] = r, vr
        else:
            k = c + .5 * (S[-1] - c)
            vk = f(k)
            if vk < V[-1]:
                S[-1], V[-1] = k, vk
            else:
                S = [S[0]] + [S[0] + .5 * (s - S[0]) for s in S[1:]]
                V = [V[0]] + [f(s) for s in S[1:]]
    i = int(np.argmin(V))
    return S[i], V[i]


def place_thumb(solids, fingers, goal, like=None):
    """goal(joints, frame of the last phalanx) -> cost of where it lies. like: the neighbour's thumb; it stays near it, so that the engine can go from one to the other"""
    def cost(x):
        P, M = joints({"Thumb": tuple(x)}, "Thumb")
        c, near = 0., 9.
        for i in range(3):
            X, R = capsule(P, "Thumb", i, .5 if i == 0 else 0.)
            g = np.min([s.d(X) for s in solids], axis=0) - R + SOFT
            c += 30 * float((np.minimum(g, 0) ** 2).sum())
            if i == 2:
                near = min(near, float(g[-3:].min()))
            for Y, S in fingers:
                D = (np.linalg.norm(X[:, None] - Y[None], axis=2) - R[:, None] - S[None] + .18).min(1)
                c += 30 * float((np.minimum(D, 0) ** 2).sum())
                if i == 2:
                    near = min(near, float(D[-3:].min()))
        c += 6 * max(0., near) ** 2 + .10 * float((((x - COMFORT[:, 0]) / COMFORT[:, 1]) ** 2).sum())
        c += .05 * float((np.maximum(0, LIMIT[:, 0] - x) ** 2 + np.maximum(0, x - LIMIT[:, 1]) ** 2).sum())
        if like is not None:
            c += .12 * float((((x - like) / 12.) ** 2).sum())
        return c + goal(P, M)

    best = None
    for s in ((10, 0, 20, 10, 10), (40, -10, 40, 30, 40), (0, -30, 10, 30, 30), (30, -30, 0, 40, 50), (-10, 16, 0, 10, 0)) if like is None else (like,):
        x, v = nelder(cost, s, (12, 10, 14, 14, 14), 260)
        x, v = nelder(cost, x, (5, 4, 6, 6, 6), 160)
        if best is None or v < best[1]:
            best = (x, v)
    return tuple(round(float(a), 1) for a in best[0])


def grasp(solids, goal, shut=None, keep=None, against=None, like=None):
    """keep: fingers that stay as they are; against: what the thumb sees instead of the solids"""
    out, caps = dict(keep or {}), []
    for f in H.FING:
        if f not in out:
            out[f] = close_finger(f, solids, (shut or {}).get(f))
        if f != "Pinky":
            P, _ = joints(out, f)
            caps += [capsule(P, f, i) for i in range(3)]
    out["Thumb"] = place_thumb(against or solids, caps, goal, None if like is None else np.array(like["Thumb"], float))
    return out


# ---------------------------------------------------------------------------------------------------- where the thumb goes
def round_it(rod):
    """across the axis of a handle and as far round it as it can"""
    ax = rod.R[:, 2]

    def goal(P, M):
        t = P[3] - rod.at
        t = t - ax * (t @ ax)
        t /= np.linalg.norm(t)
        a = math.atan2(-t[0], t[2])                                                                 # 0 at the palm, growing on the thumb's side of the handle
        return -1.1 * (a if a > -.6 else a + 2 * math.pi) + 1.6 * (1 + float(M[:, 2] @ t)) + float(M[:, 0] @ ax) ** 2
    return goal


def on_place(at, face, k=.10):
    """the pulp at this place, looking along face"""
    at, face = np.array(at, float), np.array(face, float)
    return lambda P, M: k * float(((P[3] - at) ** 2).sum()) + 2. * (1 + float(M[:, 2] @ face))


# ---------------------------------------------------------------------------------------------------- the things
def rod(r, deep=0., tilt=8., half=16.):
    """a handle in the palm, its axis towards the thumb. deep: its other radius, out of the palm. A thick one lies nearer to the heel of the hand"""
    t, deep = math.radians(tilt), deep or r
    ax, x = np.array([math.sin(t), math.cos(t), 0.]), np.array([math.cos(t), -math.sin(t), 0.])
    far = min(1., max(0., (r - 3.2) / 6.))
    return Solid("rod", (12.2 - 2.4 * far, 0, -(3.25 + .75 * far + deep)), (r, deep, half), np.stack([x, np.cross(ax, x), ax], 1))


def held(s, size, at=None, axis=None, front=(1, 0, 0)):
    """for HOLDS: where, its axis, its front, its size (cm)"""
    return tuple(round(float(v) / K, 4) for v in (s.at if at is None else at)), tuple(round(float(v), 4) for v in (s.R[:, 2] if axis is None else axis)), tuple(front), size


def things():
    out, thumb, done = {}, RAD["Thumb"][3], {}
    bars = (.8, 1.6, 2.4, 3.2, 4.2, 6., 9., 14.)                                                    # round handles, then rolls and logs, by their radius

    def bar(i):
        if i not in done:
            s = rod(bars[i])
            done[i] = grasp([s], round_it(s), like=bar(i + 1) if i < 3 else None), [s], held(s, bars[i])   # the thin ones like the next thicker one
        return done[i][0]
    for i in range(len(bars)):
        out["bar%d" % (i + 1)] = lambda i=i: (bar(i), done[i])[1]
    s1 = rod(1.5, 2.5)                                                                              # the flat handle of a machine
    out["stock"] = lambda: (grasp([s1], round_it(s1), like=bar(2)), [s1], held(s1, 0))
    for i, (r, deep) in enumerate(((5., 2.75), (8., 2.8), (12., 3.1), (20., 3.7))):                 # one side of a ball by its radius
        s = Solid("ball", (10.4, .3, -(deep + r)), (r,) * 3)
        d = np.array((math.cos(math.radians(58)), math.sin(math.radians(58)), 0.))                  # the thumb lies on it, away from the fingers
        n = np.array((3.1, 3.1, -1.3)) + d * 14.
        n = (n - s.at) / np.linalg.norm(n - s.at)
        out["ball%d" % (i + 1)] = lambda s=s, r=r, n=n: (grasp([s], on_place(s.at + n * (r + thumb), -n)), [s], held(s, r, s.at + (0, 0, r), (0, 1, 0)))
    w = Solid("box", (0, 0, -(4.25 + 40)), (60, 60, 40))                                            # a wall, the side of a big box
    out["wall"] = lambda: (grasp([w], on_place((11.5, 14.2, -4.25 + thumb), (0, 0, -1))), [w], held(w, 60, (9.5, 0, -4.25), (0, 1, 0)))
    for i, t in enumerate((1.4, 6.)):                                                               # something flat that lies on the fingers, the thumb over its edge
        e = 4.6
        s = Solid("box", (6 + 40, e - 40, -(3.6 + t / 2)), (40, 40, t / 2))
        out["board%d" % (i + 1)] = lambda s=s, t=t: (grasp([s], on_place((12.5, e - 1.5, -(3.6 + t + thumb)), (0, 0, 1))), [s], held(s, t, (10.5, e, -3.6), (0, 1, 0)))
    c = Solid("box", (12.4 + 8, 0, -4.7), (8, 9, .12))                                              # a fan of cards: the fingers behind it, the thumb on it
    out["cards"] = lambda: (grasp([c], on_place((16.8, 1.2, -4.82 - thumb), (0, 0, 1))), [c], held(c, 0, (16.8, 0, -4.7), (0, 1, 0)))
    first, r = (50, 50, 24, -3), 1.05                                                               # the knob of a crank: between thumb and forefinger, its pin along them
    P, M = joints({"Index": first}, "Index")
    at = P[3] - M[:, 2] * (RAD["Index"][3] + r - SOFT)
    k = Solid("rod", at - (0, .5, 0), (r, r, 1.7), np.stack([(1, 0, 0), (0, 0, -1), (0, 1, 0)], 1))
    out["knob"] = lambda: (grasp([k], on_place(at - M[:, 2] * (r + thumb), M[:, 2]), {"Middle": (70, 66, 32, -1), "Ring": (72, 70, 34, 3), "Pinky": (76, 74, 34, 7)}, {"Index": first}), [k], held(k, r))
    return out


# ---------------------------------------------------------------------------------------------------- the picture
def solid_mesh(s):
    if s.kind == "ball":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=s.half[0] / K)
    elif s.kind == "rod":
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1, depth=2)
    else:
        bpy.ops.mesh.primitive_cube_add(size=2)
    o = bpy.context.object
    m = o.data
    bpy.data.objects.remove(o)
    if s.kind != "ball":
        m.transform(Matrix.Diagonal(Vector((*(s.half / K).tolist(), 1))))
    m.transform(Matrix(s.R.tolist()).to_4x4())
    m.transform(Matrix.Translation(Vector((s.at / K).tolist())))
    return m


def picture(cases, out, tile=420, vox=.0016):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    V, Q = H.shell(H.hand_solid, (-.07, -.085, -.075), (.235, .125, .045), vox)
    W = H.hand_weights(V)
    H.studio(sc)
    for o in [o for o in sc.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    skin, wood = bpy.data.materials.new("s"), bpy.data.materials.new("w")
    for m, col, r in ((skin, (.60, .30, .17, 1), .55), (wood, (.18, .30, .42, 1), .7)):
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = col, r
    views, wide = (H.rx(90, "u"), H.rx(0, "u"), H.rx(180, "u")), .27
    own = W.argmax(1)
    for i, (name, (pose, solids, _)) in enumerate(cases.items()):
        X = np.einsum("vb,bij,vj->vi", W, H.deltas(pose).astype(H.F), np.c_[V, np.ones(len(V), H.F)])[:, :3]
        d = np.min([s.d(X * K) for s in solids], axis=0) if solids else np.zeros(len(X))
        gap = [round(float(d[np.isin(own, [k for k, n in enumerate(H.NAMES) if f in n])].min()), 2) for f in H.ALLF] + [round(float(d[(own == 0) & (V[:, 0] > 0)].min()), 2)]
        print("VV %-7s gaps thumb..little, palm %s" % (name, gap))
        me = bpy.data.meshes.new(name)
        me.from_pydata(X.tolist(), [], Q.tolist())
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        me.materials.append(skin)
        parts = [me]
        for s in solids:
            small = Solid(s.kind, s.at, s.half, s.R)
            if s.kind == "box":                                                                     # only as much of it as the picture needs
                lo, hi = np.maximum(s.at - s.half, (-2, -9, -14)), np.minimum(s.at + s.half, (24, 16, 14))
                small = Solid("box", (lo + hi) / 2, (hi - lo) / 2)
            m = solid_mesh(small)
            m.materials.clear()
            m.materials.append(wood)
            parts.append(m)
        for j, R in enumerate(views):
            for m in parts:
                m2 = m.copy()
                m2.transform(Matrix.Translation(Vector((-.085, 0, .03))))
                m2.transform(Matrix((H.rx(90, "w") @ R).tolist()).to_4x4())
                m2.transform(Matrix.Translation(Vector((i * wide, -j * wide, 0))))
                sc.collection.objects.link(bpy.data.objects.new(name, m2))
    for rot, e, ang in (((35, 25, 0), 3.0, 4), ((50, -55, 0), 1.0, 30), ((-60, 10, 0), 1.2, 20)):
        l = bpy.data.lights.new("s", "SUN")
        l.energy, l.angle = e, math.radians(ang)
        o = bpy.data.objects.new("s", l)
        o.rotation_euler = [math.radians(x) for x in rot]
        sc.collection.objects.link(o)
    n, cam = len(cases), bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.type, cam.data.ortho_scale = cam, "ORTHO", wide * max(n, len(views))
    cam.location = (wide * (n - 1) / 2, -wide * (len(views) - 1) / 2, 2)
    sc.render.resolution_x, sc.render.resolution_y = int(tile * n), int(tile * len(views))
    sc.cycles.samples = 24
    sc.render.filepath = os.path.abspath(out)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    a = dict(x.split("=", 1) for x in sys.argv[sys.argv.index("--") + 1:] if "=" in x)
    only = [x for x in a.get("only", "").split(",") if x]
    T = {n: t() for n, t in things().items() if not only or any(n.startswith(o) for o in only)}
    for n, (p, _, h) in T.items():
        print('    "%s": P_(%s),' % (n, ", ".join("%s=%s" % (f, "(%s)" % ", ".join("%g" % v for v in p[f])) for f in H.FING + ("Thumb",))))
    for n, (_, _, h) in T.items():
        print('    "%s": %s,' % (n, h))
    for n in [x for x in a.get("old", "").split(",") if x]:
        T[n] = (H.POSES[n], [], None)
    if "out" in a:
        picture(T, a["out"])

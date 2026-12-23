"""
G-85: two leather shoulder straps that hold the corn basket on a prisoner's back while the sickle is out.

  SourceArt/Art/Props/Goods/SM_CornBasket_Straps.fbx, _LOD1; Textures/T_CornBasket_Straps_BC/_N/_ORM (1024, both straps share it)

One mesh in the space of SM_Goods_CornBasket (UNREAL's axes, cm: origin in the middle of its underside, z up, +x = towards the back it hangs on, +y = the wearer's
right). WAY was measured on the bodies in the clip Anim_Prisoner_V3_Idle_Hold: it lies on the shirt of Koca (SK_Prisoner_G50_1, the biggest) at scale 1; for the
other bodies the game scales and moves the mesh (Source/RocketYard/WorkStations/CornBasketBack.h).
Grids, bake and shaders: build_chain_saw_g84.py and build_sickle_g85.py.

  blender --background --factory-startup --python Tools/Blender/build_basket_straps_g85.py -- [draft] [bake] [export] [look=front,back,side,buckle] [lod=1] [rich]
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_sickle_g85 as sickle                                                                           # noqa: E402
from build_sickle_g85 import ROOT, STY, g                                                                    # noqa: E402

PI, V = math.pi, Vector
OUT = os.path.join(ROOT, "SourceArt", "Art", "Props", "Goods")
PREVIEW = g.PREVIEW = os.path.join(ROOT, "Saved", "StrapsPreview")
NAME = "CornBasket_Straps"
STY["leather"].update(a="#8A5229", b="#653B1E", under="#C48F58", rough=0.62)
STY["pad"] = dict(STY["leather"], a="#5A3820", b="#40271A", under="#93683F")
g.save_png = lambda name, folder, arr, data=False: sickle._save(name.replace("ChainSaw", NAME), folder, arr, data)

# the right strap from the rim of the basket over the shoulder, down the chest, below the arm and back: place on the shirt and the way out of it
WAY = [(22.84, 13.42, 34.45, -0.70, -0.41, 0.59), (24.93, 13.78, 36.97, -0.76, -0.06, 0.65), (27.08, 14.62, 39.55, -0.76, 0.21, 0.62), (29.71, 15.70, 41.62, -0.47, 0.45, 0.76),
       (33.12, 16.13, 42.21, 0.05, 0.61, 0.79), (36.47, 15.63, 41.59, 0.31, 0.63, 0.71), (39.55, 15.03, 40.96, 0.16, 0.70, 0.70), (42.58, 15.00, 40.89, -0.07, 0.75, 0.66),
       (45.60, 15.36, 41.00, -0.12, 0.77, 0.62), (48.63, 15.76, 40.94, -0.05, 0.79, 0.62), (51.66, 16.04, 40.61, 0.05, 0.76, 0.65), (54.68, 16.19, 39.99, 0.18, 0.67, 0.72),
       (57.58, 16.27, 38.84, 0.39, 0.56, 0.73), (60.10, 16.35, 36.99, 0.56, 0.51, 0.65), (62.26, 16.68, 34.73, 0.59, 0.48, 0.65), (64.32, 17.44, 32.50, 0.54, 0.45, 0.71),
       (66.34, 18.56, 30.39, 0.52, 0.45, 0.73), (68.12, 19.88, 28.15, 0.57, 0.51, 0.64), (69.29, 21.19, 25.49, 0.63, 0.64, 0.44), (69.55, 22.37, 22.49, 0.58, 0.78, 0.24),
       (68.82, 23.43, 19.53, 0.45, 0.88, 0.15), (67.17, 24.55, 17.12, 0.32, 0.94, 0.16), (64.68, 25.31, 15.55, 0.06, 0.99, 0.10), (61.71, 25.03, 14.69, -0.26, 0.96, 0.10),
       (58.71, 24.00, 14.21, -0.36, 0.92, 0.13), (55.75, 22.96, 13.91, -0.29, 0.94, 0.15), (52.81, 22.26, 13.70, -0.19, 0.97, 0.17), (49.88, 21.81, 13.54, -0.14, 0.98, 0.17),
       (46.94, 21.44, 13.40, -0.13, 0.98, 0.16), (43.99, 21.09, 13.25, -0.12, 0.98, 0.14), (41.04, 20.80, 13.10, -0.07, 0.99, 0.11), (38.06, 20.78, 12.91, 0.06, 1.00, 0.03),
       (35.00, 21.14, 12.63, 0.14, 0.99, -0.05), (31.86, 21.42, 12.29, -0.01, 0.99, -0.12), (28.76, 20.90, 12.01, -0.31, 0.94, -0.12), (25.95, 19.49, 11.78, -0.54, 0.84, -0.05)]
RIM = lambda z: 16.8 + 6.4 * (max(0.0, min(z, 33.0)) / 33.0) ** 0.75                                         # the basket's wall
HALF, THICK, PAD = 1.90, 0.45, (4, 15)                                                                       # half width, thickness, from where to where the pad lies (numbers in WAY)


class Ribbon:
    """The strap's middle line with its frame: t = cm along it"""
    def __init__(self):
        on = lambda deg, z: (V((math.cos(math.radians(deg)), math.sin(math.radians(deg)), 0)), RIM(z) + 1.45)
        head = [(d * r + V((0, 0, z)), -d) for z in (24.5, 27.0, 29.5) for d, r in [on(33.0, z)]]            # its ends lie on the basket's wall
        tail = [(d * r + V((0, 0, 9.3)), -d) for a in (36.0, 28.0, 19.0, 11.0) for d, r in [on(a, 9.3)]]
        rows = head + [(V(w[:3]), V(w[3:])) for w in WAY] + tail
        self.first = len(head)
        P = [p for p, _ in rows]
        for _ in range(2):
            P = [P[0]] + [(a + b * 2 + c) / 4 for a, b, c in zip(P, P[1:], P[2:])] + [P[-1]]
        self.k = 12
        self.P, N = g.smooth(P, self.k), g.smooth([n for _, n in rows], self.k)
        self.run = [0.0]
        for a, b in zip(self.P, self.P[1:]):
            self.run.append(self.run[-1] + (b - a).length)
        self.long, c = self.run[-1], len(self.P)
        self.T = [(self.P[min(i + 5, c - 1)] - self.P[max(i - 5, 0)]).normalized() for i in range(c)]
        self.N = [(n - t * n.dot(t)).normalized() for n, t in zip(N, self.T)]

    def way(self, number):
        """cm along at a number in WAY"""
        return self.run[(self.first + number) * self.k]

    def at(self, t):
        import bisect
        i = min(max(bisect.bisect_right(self.run, t) - 1, 0), len(self.P) - 2)
        u = min(max((t - self.run[i]) / max(self.run[i + 1] - self.run[i], 1e-6), 0), 1)
        T, N = self.T[i].lerp(self.T[i + 1], u).normalized(), self.N[i].lerp(self.N[i + 1], u)
        N = (N - T * N.dot(T)).normalized()
        return self.P[i].lerp(self.P[i + 1], u), T, T.cross(N), N

    def put(self, t, across, out):
        p, _, w, n = self.at(t)
        return p + w * across + n * out

    def frame(self, t, out=0.0):
        """x along the strap, y across, z out"""
        p, d, w, n = self.at(t)
        return Matrix.Translation(p + n * out) @ Matrix((d, w, n)).transposed().to_4x4()

    def marks(self, t0, t1, tol, most=9.0):
        """Few places between t0 and t1 so that the strap stays within tol of its line"""
        n = 260
        q = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
        P = [[self.put(t, s * HALF, 0.5) for s in (-1, 1)] for t in q]
        keep = [q[i] for i in g.thin(P, 0, n, tol)]
        out = [keep[0]]
        for t in keep[1:]:
            k = math.ceil((t - out[-1]) / most)
            a = out[-1]
            out += [a + (t - a) * i / k for i in range(1, k + 1)]
        return out


def leather(a, r, t0, t1, half, lo, hi, mat, tol, end=0.0, lod=1, spread=None, stitch=0.30, d=1.0, cuts=(), under=True, seam="thread"):
    """A band on the ribbon between the heights lo and hi; end: how far its last piece runs to a point. The underside, seldom seen, is a part of its own with a coarser picture"""
    wide = lambda t: half * (1.0 if not end else min(1.0, max(0.12, ((t1 - t) / end) ** 0.6 if t1 - t < end else 1.0)))
    q = r.marks(t0, t1, tol)
    if end:
        q = [t for t in q if t < t1 - end - 0.3] + [t1 - end * f for f in (1.0, 0.45, 0.12, 0.0)]
    top = lambda t, k=1.0: [r.put(t, x, z) for x, z in ((-wide(t), lo), (-wide(t), hi), (wide(t), hi), (wide(t), lo))]
    n = max(60, int((t1 - t0) / 0.30))
    fine = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
    e = min(0.13, (hi - lo) * 0.4)

    def rich(t):
        w, groove = wide(t), stitch + 0.02
        line = [(-w, lo), (-w, hi - e), (-w + e * 0.35, hi - e * 0.35), (-w + e, hi)]
        if w > groove + 0.6:                                                                                 # pressed line in which the seam lies
            line += [(-w + groove - 0.10, hi + 0.01), (-w + groove, hi - 0.06), (-w + groove + 0.10, hi + 0.01)]
        else:
            line += [(-w * f, hi) for f in (0.7, 0.6, 0.5)]
        line += [(-w * f, hi + 0.05) for f in (0.55, 0.2)]
        wave = 0.045 * math.sin(t * 1.9 + lo * 9) + 0.03 * math.sin(t * 4.3)
        return [r.put(t, x + wave, z) for x, z in line + [(-x, z) for x, z in line[::-1]]]
    with a.at(spread=spread, d=d):
        a.grid([top(t) for t in q], mat, closed=False, lod=lod, high=[rich(t) for t in fine], rcuts=[min(range(len(q)), key=lambda i: abs(q[i] - c)) for c in cuts], ang=50, slack=0.6)
        if under:                                                                                            # a hair's breadth hollow, so that it knows which way it looks
            sole = lambda t: [r.put(t, x, z) for x, z in ((-wide(t), lo), (0.0, lo - 0.05), (wide(t), lo))]
            a.grid([sole(t) for t in q], mat, closed=False, lod=0, d=0.36, high=[sole(t) for t in fine[::2] + [fine[-1]]], ang=60)
        if seam:                                                                                             # stitches: small sausages in the pressed lines
            t = t0 + 0.5
            while t < t1 - max(0.8, end * 1.05):
                for s in (-1, 1):
                    x = s * (wide(t) - stitch)
                    ends = [(t - 0.30, -0.03, 0.02), (t - 0.22, 0.04, 0.10), (t, 0.075, 0.115), (t + 0.22, 0.04, 0.10), (t + 0.30, -0.03, 0.02)]
                    a.tube([r.put(u, x + (u - t) * 0.12 * s, hi + h) for u, h, _ in ends], [c for _, _, c in ends], seam, K=6, only_high=True)
                t += 0.98


def rivet(a, r, t, x, z, spread=None, size=0.42):
    with a.at(r.frame(t), spread=spread):
        with a.at(Matrix.Translation((0, x, z))):
            a.lathe([(size * 1.25, -0.04), (size * 1.2, 0.05), (size, 0.07), (size * 0.92, 0.20), (size * 0.55, 0.30), (0, 0.33)], "brass", K=8, only_high=True)


def strap(a):
    r = Ribbon()
    a.ribbon = r
    L, lo, hi = r.long, 0.40, 0.40 + THICK
    leather(a, r, 0.0, L, HALF, lo, hi, "leather", 0.14, cuts=[L * i / 5 for i in range(1, 5)], d=1.0)
    for t in (1.1, 3.4, L - 1.0, L - 3.2):
        rivet(a, r, t, 0.0, hi)
    p0, p1 = r.way(PAD[0]), r.way(PAD[1])
    leather(a, r, p0, p1, 2.75, 0.0, 0.41, "pad", 0.22, spread=(0, 60, 0), stitch=0.42, d=0.8, cuts=[(p0 + p1) / 2])
    # the buckle on the chest: a brass frame, its bar and thorn, a keeper of leather, the loose end with holes
    b = r.way(17)
    a.buckle = r.put(b, 0, hi)
    leather(a, r, b + 0.4, b + 8.6, 1.62, hi + 0.02, hi + 0.33, "leather", 0.2, end=1.5, lod=0, spread=(0, -45, 0), d=1.0, under=False)
    with a.at(r.frame(b, hi)):
        with a.at(spread=(0, 0, 50)):
            X, Y, c = 1.55, 2.55, 0.6                                                                         # half length, half width, corners cut
            loop = [(X, -Y + c), (X, Y - c), (X - c, Y), (-X + c, Y), (-X, Y - c), (-X, -Y + c), (-X + c, -Y), (X - c, -Y)]

            def bar(path, w, z0, z1, round_=False):
                rows, n = [], len(path)
                for i in range(n + 1):
                    p, q, s = V(path[(i - 1) % n]), V(path[i % n]), V(path[(i + 1) % n])
                    d1, d2 = (q - p).normalized(), (s - q).normalized()
                    m = V((d1.y + d2.y, -d1.x - d2.x)).normalized()
                    m = m / max(0.5, m.dot(V((d1.y, -d1.x))))
                    prof = [(-w, z0), (-w, z1), (w, z1), (w, z0)] if not round_ else [(w * 1.05 * math.cos(u), (z0 + z1) / 2 + (z1 - z0) / 2 * 1.05 * math.sin(u)) for u in [PI * 2 * k / 14 + 0.4 for k in range(14)]]
                    rows.append([(q.x + m.x * x, q.y + m.y * x, z) for x, z in prof])
                return rows
            fine = []
            for i, p in enumerate(loop):                                                                     # corners rounded for the rich one
                q = loop[(i + 1) % 8]
                fine += [V(p).lerp(V(q), f) for f in (0.12, 0.5, 0.88)]
            a.grid(bar(loop, 0.27, -0.12, 0.46), "brass", caps=(False, False), lod=1, high=bar(fine, 0.27, -0.12, 0.46, True), ang=60, d=1.2)
            a.box((0.42, 2 * Y - 0.3, 0.42), "brass", Matrix.Translation((-0.10, 0, 0.14)), lod=0, caps=(False, False))
            thorn = [(-0.15, 0, 0.48), (0.5, 0, 0.60), (1.35, 0, 0.62), (1.85, 0, 0.52)]
            a.tube(thorn, [0.20, 0.19, 0.17, 0.10], "steel", K=4, k=0, lod=0)
    k = b + 4.3                                                                                              # keeper
    with a.at(spread=(0, 0, -45)):
        ring = lambda t, o: [r.put(t, x, z) for x, z in ((-HALF - 0.05 - o, lo - 0.02), (-HALF - 0.05 - o, hi + 0.38 + o), (HALF + 0.05 + o, hi + 0.38 + o), (HALF + 0.05 + o, lo - 0.02))]
        a.grid([ring(k - 0.62, 0.0), ring(k - 0.60, 0.20), ring(k + 0.60, 0.20), ring(k + 0.62, 0.0)], "pad", closed=False, lod=0, ang=50,
               high=[ring(k - 0.62, 0.0), ring(k - 0.61, 0.14), ring(k - 0.50, 0.21), ring(k - 0.25, 0.22), ring(k, 0.22), ring(k + 0.25, 0.22), ring(k + 0.50, 0.21), ring(k + 0.61, 0.14), ring(k + 0.62, 0.0)])
    for i in range(4):                                                                                       # holes in the loose end
        with a.at(r.frame(b + 2.6 + (i + (i > 0) * 0.9) * 1.05, hi + 0.33), spread=(0, -45, 0)):
            a.lathe([(0.25, 0.0), (0.22, 0.095), (0.17, 0.095), (0.15, 0.065), (0.0, 0.065)], "hole", K=8, only_high=True)


def build():
    STY.setdefault("hole", dict(kind="leather", a="#1A120C", b="#120C08", under="#2B1E14", rough=0.9, metal=0.0))
    a = g.Machine(86)
    at = a.high["Body"].verts.layers
    at.float.new("pb")
    a.lay["Body"] = (at.float_vector["pc"], at.float["pr"], at.float_vector["sp"])
    strap(a)
    return a


def both(a, name, lod, uvs, nrm, unit):
    """The right strap and its mirror image in one mesh"""
    ob = g.model(a, name, ("Body",), lod, uvs, nrm if lod else None, unit=unit)[0]
    ob.data.attributes.remove(ob.data.attributes["key"])
    two = bpy.data.objects.new(name + "_l", ob.data.copy())
    bpy.context.scene.collection.objects.link(two)
    two.data.transform(Matrix.Scale(-1, 4, (0, 1, 0)))
    two.data.flip_normals()
    g.pick(two, ob)
    bpy.ops.object.join()
    return ob


def export(a, uvs, nrm, folder):
    os.makedirs(folder, exist_ok=True)
    counts = []
    for lod in range(2):
        name = "SM_" + NAME + ("_LOD%d" % lod if lod else "")
        ob = both(a, name, lod, uvs, nrm, 0.01)
        ob.name = ob.data.name = name
        ob.data.materials.append(bpy.data.materials.get("M_" + NAME) or bpy.data.materials.new("M_" + NAME))
        g.pick(ob)
        bpy.ops.export_scene.fbx(filepath=os.path.join(folder, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        counts.append(g.tris(ob))
        if not lod:
            q = [v.co * 100 for v in ob.data.vertices]
            print("[G85] in Unreal: x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f, one strap %.0f cm long" % (min(v.x for v in q), max(v.x for v in q), -max(v.y for v in q), -min(v.y for v in q), min(v.z for v in q), max(v.z for v in q), a.ribbon.long))
        bpy.data.objects.remove(ob)
    print("[G85] triangles of both straps", counts)


g.VIEWS = {"front": ((190, 60, 60), (35, 0, 25), 60), "back": ((-120, 90, 70), (35, 0, 25), 60), "side": ((40, 190, 40), (40, 0, 25), 60), "buckle": ((112, 34, 38), (68.5, 20, 25), 60), "pad": ((62, 44, 84), (46, 16, 40), 60), "under": ((40, -30, 10), (42, 20, 15), 60), "tail": ((-10, 60, 30), (22, 14, 12), 60)}


def main(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    draft = "draft" in args
    folder = os.path.join(PREVIEW, "Draft") if draft else os.path.join(OUT, "Textures")
    a = build()
    views = next((x[5:].split(",") for x in args if x.startswith("look=")), [])
    uvs = nrm = None
    if "bake" in args:
        uvs, nrm = g.bake(a, 1024, 5 if draft else 14, folder, 1 if draft else 2)
    elif "rich" not in args:
        uvs, nrm = g.bake(a, 1024, 0, None)
    if "bake" in args or "export" in args:
        export(a, uvs, nrm, folder if draft else OUT)
    if views:
        lod = next((int(x[4:]) for x in args if x.startswith("lod=")), 0)
        if "rich" in args:
            g.rich(a, "Body")
        else:
            both(a, "Show", lod, uvs, nrm, 1.0).data.materials.append(sickle.baked_look(folder, "T_" + NAME))
        g.shoot(views, "rich" if "rich" in args else "baked%s" % (lod or ""), (900, 900))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

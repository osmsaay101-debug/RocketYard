"""
G-47: SM_Dorm_Cellblock again, with the detail of a real old prison building. Outer size, walls, openings, bars, cell and
corridor sizes are those of build_dorm_cellblock.py: guards, the solitary cell door, lamps, signs and furniture on the map stay right.

  SourceArt/Art/DormIsland/SM_Dorm_Cellblock.fbx                 near
  SourceArt/Art/DormIsland/LOD/SM_Dorm_Cellblock_LOD1..3.fbx     farther; number 3 is also the collision (walls, bars, floors as plain shapes)

Metres, Z up, door at +X. Blender (x, y, z) -> Unreal (x, -y, z). Cells start at x = -8.4, -4.4, -0.4, 3.6 on both sides.
Every corner carries: UV0 in metres; UV1 = (bricks bared, damp), each 0..1; colour = tint of the paint, alpha = occlusion.
The materials are made by import_dorm_cellblock_g47.py, the pictures by build_dorm_surfaces_g47.py.

  blender -b --python-exit-code 1 --python Tools/Blender/build_dorm_cellblock_g47.py [-- blend]
"""
import math
import os
import random
import sys

import bpy
from mathutils import Euler, Matrix, Vector

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "Art", "DormIsland")
PLASTER, DADO, EXT, FLOOR, SLAB, STEEL, SHEET, GLOW = SLOTS = (
    "DormB_Plaster", "DormB_Dado", "DormB_Ext", "DormB_Floor", "DormB_Slab", "DormB_Steel", "DormB_Sheet", "M_Dorm_LampGlow")
V = Vector


def lin(h, k=1.0):
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(min(1.0, f(int(h[i:i + 2], 16) / 255.0) * k) for i in (1, 3, 5))


W1 = (1.0, 1.0, 1.0)
BARS, DOOR, POST, FRAME = lin("#75827C", 1.5), lin("#6F8C99", 1.5), lin("#8D968A", 1.5), lin("#5D6A66", 1.5)
GREY, ZINC, DARK, RED, YELLOW, CREAM = lin("#8E9492", 1.5), lin("#B4B8B6", 1.5), lin("#3A3D3C", 1.3), lin("#8E3A2C", 1.5), lin("#D0A23A", 1.4), lin("#D9CFB2", 1.4)
TEAL, ORANGE = lin("#3F8F88", 1.6), lin("#B9632F", 1.6)
GREEN, BLUE = lin("#7FA38B", 1.5), lin("#7B95A3", 1.5)
STRIPES = [lin(c, 1.5) for c in ("#8C3B30", "#B98A35", "#3F6B73", "#6C7F3C", "#A65F33", "#4F5F8A", "#7A4A63", "#3E7A5B")]

X0, X1, Y1, T, H = -8.8, 8.8, 5.4, 0.24, 3.55
YI, XI = Y1 - T, X1 - T                          # inner faces of the outside walls: 5.16, 8.56
CELLS = [-8.4, -4.4, -0.4, 3.6]
WALLS = [-4.4, -0.4, 3.6, 7.6]
C = 1.60                                         # the bars stand at |y| = 1.6
RAIL = 1.30                                      # top of the painted lower wall
FZ, CZ = 0.016, 0.0245                           # floor of the cells (just above the yard slab, which runs under the house) and the corridor
roof = lambda y: 4.08 - (abs(y) - 2.95) * (1.18 / 5.75)
SLOPE = math.atan2(1.18, 5.75)


class Kit:
    def __init__(self, lod):
        self.L, self.r = lod, random.Random(47)
        self.v, self.f, self.slot, self.smooth, self.uv, self.uv1, self.col = [], [], [], [], [], [], []

    def poly(self, pts, slot, tint=W1, n=None, uv=None, uv1=None, ao=None, smooth=False, off=(0, 0)):
        """One face. n: the way it looks. uv: own coordinates in metres, else laid on from the nearest axis."""
        pts = [V(p) for p in pts]
        nn = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        if nn.length < 1e-10 and len(pts) > 3:
            nn = (pts[2] - pts[0]).cross(pts[3] - pts[0])
        idx = list(range(len(pts)))
        if n is not None and nn.dot(V(n)) < 0:
            idx.reverse()
            nn = -nn
        a = [abs(q) for q in nn]
        k = a.index(max(a))
        b = len(self.v)
        for i in idx:
            p = pts[i]
            self.v.append(p)
            u = uv[i] if uv else ((p.y, p.z), (p.x, p.z), (p.x, p.y))[k]
            self.uv.append((u[0] + off[0], u[1] + off[1]))
            self.uv1.append(uv1[i] if uv1 else (0.0, 0.0))
            self.col.append((*tint, ao[i] if ao else 1.0))
        self.f.append(tuple(range(b, b + len(pts))))
        self.slot.append(SLOTS.index(slot))
        self.smooth.append(smooth)

    def some(self):
        return (self.r.random() * 7, self.r.random() * 7)

    def box(self, c, s, slot=STEEL, tint=GREY, rot=None, bevel=0.0, skip="", ao=1.0):
        """skip: faces that nobody sees, of -x +x -y +y -z +z written as x X y Y z Z."""
        h = V(s) * 0.5
        off = self.some() if slot in (STEEL, SHEET) else (0, 0)
        m = Euler(rot, "XYZ").to_matrix() if rot else None
        c = V(c)
        at = lambda p: c + (m @ p if m else p)
        e = min(bevel, min(h) * 0.6) if self.L == 0 else 0.0
        for ax in range(3):
            for sg in (-1, 1):
                if "xyz"[ax] in skip and sg < 0 or "XYZ"[ax] in skip and sg > 0:
                    continue
                i, j = (ax + 1) % 3, (ax + 2) % 3
                P = []
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = V((0, 0, 0))
                    p[ax], p[i], p[j] = sg * h[ax], a * (h[i] - e), b * (h[j] - e)
                    P.append(p)
                n = V((0, 0, 0))
                n[ax] = sg
                uv = [((q.y, q.z), (q.x, q.z), (q.x, q.y))[ax] for q in ((p + c) for p in P)]
                self.poly([at(p) for p in P], slot, tint, at(n) - c, uv, None, [ao] * 4, off=off)
        if e:
            for ax in range(3):                  # the twelve edges and eight corners
                i, j = (ax + 1) % 3, (ax + 2) % 3
                for a in (-1, 1):
                    for b in (-1, 1):
                        P = []
                        for t, (ea, eb) in ((-1, (0, e)), (-1, (e, 0)), (1, (e, 0)), (1, (0, e))):
                            p = V((0, 0, 0))
                            p[ax], p[i], p[j] = t * (h[ax] - e), a * (h[i] - ea), b * (h[j] - eb)
                            P.append(p)
                        n = V((0, 0, 0))
                        n[i], n[j] = a, b
                        self.poly([at(p) for p in P], slot, tint, at(n) - c, None, None, [ao] * 4, off=off)
            for a in (-1, 1):
                for b in (-1, 1):
                    for d in (-1, 1):
                        g = V((a, b, d))
                        P = [V((a * (h.x - e * (k != 0)), b * (h.y - e * (k != 1)), d * (h.z - e * (k != 2)))) for k in range(3)]
                        self.poly([at(p) for p in P], slot, tint, at(g) - c, None, None, [ao] * 3, off=off)

    def pipe(self, pts, r, slot=STEEL, tint=GREY, seg=8, caps=False, closed=False, r2=None):
        """Round bar or pipe through the points. r2: other thickness at the end."""
        pts = [V(p) for p in pts]
        seg = max(3, {0: seg, 1: min(seg, 5), 2: 4, 3: 4}[self.L])
        off, n = self.some(), len(pts)
        rings, u, up = [], 0.0, None
        run = [0.0]
        for i in range(1, n):
            run.append(run[-1] + (pts[i] - pts[i - 1]).length)
        for i, p in enumerate(pts):
            d = ((pts[(i + 1) % n] if closed or i < n - 1 else p) - (pts[i - 1] if closed or i else p)).normalized()
            if up is None:
                up = d.cross(V((0, 0, 1)) if abs(d.z) < 0.9 else V((1, 0, 0))).normalized()
            up = (up - d * up.dot(d)).normalized()
            w = d.cross(up)
            q = r if r2 is None else r + (r2 - r) * run[i] / run[-1]
            a0 = math.pi / 4 if seg == 4 else 0
            rings.append([p + (up * math.cos(a0 + 2 * math.pi * k / seg) + w * math.sin(a0 + 2 * math.pi * k / seg)) * q for k in range(seg)])
        b = len(self.v)
        # shared points, so that the light runs round it
        for i, ring in enumerate(rings):
            for k in range(seg + 1):
                self.v.append(ring[k % seg])
                self.uv.append((k / seg * 2 * math.pi * r + off[0], run[i] + off[1]))
                self.uv1.append((0.0, 0.0))
                self.col.append((*tint, 1.0))
        m = seg + 1
        for i in range(n if closed else n - 1):
            i2 = (i + 1) % n
            for k in range(seg):
                self.f.append((b + i * m + k, b + i * m + k + 1, b + i2 * m + k + 1, b + i2 * m + k))
                self.slot.append(SLOTS.index(slot))
                self.smooth.append(True)
        # the direction of the faces: outward from the middle line
        q = self.f[-1]
        nn = (self.v[q[1]] - self.v[q[0]]).cross(self.v[q[2]] - self.v[q[0]])
        mid = (pts[-1] + pts[-2]) * 0.5 if not closed else (pts[-1] + pts[0]) * 0.5
        if nn.dot((self.v[q[0]] + self.v[q[1]] + self.v[q[2]] + self.v[q[3]]) / 4 - mid) < 0:
            for i in range(len(self.f) - (n if closed else n - 1) * seg, len(self.f)):
                self.f[i] = tuple(reversed(self.f[i]))
        if caps:
            for e, o in ((0, 1), (-1, -2)):
                self.poly(rings[e], slot, tint, pts[e] - pts[o], off=off)

    def bolt(self, p, n, r=0.014, tint=GREY, sides=5):
        if self.L:
            return
        n, p = V(n).normalized(), V(p)
        a = n.cross(V((0, 0, 1)) if abs(n.z) < 0.9 else V((1, 0, 0))).normalized()
        b, o = n.cross(a), self.some()
        R = [a * math.cos(2 * math.pi * k / sides) + b * math.sin(2 * math.pi * k / sides) for k in range(sides)]
        lo, hi = [p + q * r for q in R], [p + q * r * 0.8 + n * r * 0.75 for q in R]
        for k in range(sides):
            k2 = (k + 1) % sides
            self.poly([lo[k], lo[k2], hi[k2], hi[k]], STEEL, tint, R[k] + R[k2], off=o)
        self.poly(hi, STEEL, tint, n, off=o)

    def wall(self, ax, at, face, a0, a1, z0, z1, slot, tint=W1, holes=(), step=0.32, cuts=(), marks=None, edge=(1, 1), top=None, low=True):
        """Upright flat surface made of small squares. ax: 'x' = runs along x at y = at; 'y' = runs along y at x = at. face: side it looks to.
        marks(a, z) -> (bricks, damp). edge: darker towards the ends. top(a): height of the upper edge."""
        step = {0: step, 1: step * 1.6, 2: step * 3, 3: 99}[self.L]
        A, Z = {a0, a1}, {z0, z1}
        for q in holes:
            A |= {min(max(q[0], a0), a1), min(max(q[1], a0), a1)}
            Z |= {min(max(q[2], z0), z1), min(max(q[3], z0), z1)}
        if top and self.L == 3:
            A |= {t for t in (0.0,) if a0 < t < a1}
        A |= {c for c in cuts if a0 < c < a1}

        def fill(s):
            s, out = sorted(s), []
            for p, q in zip(s, s[1:]):
                k = max(1, math.ceil((q - p) / step - 0.01))
                out += [p + (q - p) * i / k for i in range(k)]
            return out + [s[-1]]
        A, Z = fill(A), fill(Z)
        pt = (lambda a, z: (a, at, z)) if ax == "x" else (lambda a, z: (at, a, z))
        n = (0, face, 0) if ax == "x" else (face, 0, 0)

        def shade(a, z):
            q = 0.40 * math.exp(-(z - 0.0) / 0.22) if low else 0.0
            for on, e in zip(edge, (a - a0, a1 - a)):
                q = max(q, 0.45 * math.exp(-e / 0.20) * on)
            return max(0.0, 1.0 - q)
        none = lambda a, z: (0.0, 0.0)
        mk = marks if marks and self.L < 3 else none
        for i in range(len(A) - 1):
            for j in range(len(Z) - 1):
                a, b, c, d = A[i], A[i + 1], Z[j], Z[j + 1]
                if any(q[0] < (a + b) / 2 < q[1] and q[2] < (c + d) / 2 < q[3] for q in holes):
                    continue
                last = top and j == len(Z) - 2
                P = [(a, c), (b, c), (b, top(b) if last else d), (a, top(a) if last else d)]
                self.poly([pt(*p) for p in P], slot, tint, n, [(p[0], p[1]) for p in P], [mk(*p) for p in P], [shade(*p) for p in P])

    def corrugated(self, o, ux, uy, n, wide, long, waves, amp, tint, seg=4, both=True, lap=0.0):
        """Roof sheet: o = lower left corner, ux across the waves, uy up the slope."""
        o, ux, uy, n = V(o), V(ux).normalized(), V(uy).normalized(), V(n).normalized()
        seg = {0: seg, 1: 3, 2: 2, 3: 0}[self.L]
        off = self.some()
        k = waves * seg if seg else 1
        prof = [(wide * i / k, amp * math.cos(2 * math.pi * waves * i / k) if seg else 0.0) for i in range(k + 1)]
        for side in ((1, -1) if both else (1,)):
            b = len(self.v)
            for x, z in prof:
                for t in (0.0, long):
                    self.v.append(o + ux * x + uy * t + n * (z + lap * t / long - (0.002 if side < 0 else 0)))
                    self.uv.append((x + off[0], t + off[1]))
                    self.uv1.append((0.0, 0.0))
                    self.col.append((*tint, 1.0 if side > 0 else 0.75))
            for i in range(k):
                f = (b + 2 * i, b + 2 * i + 2, b + 2 * i + 3, b + 2 * i + 1)
                nn = (self.v[f[1]] - self.v[f[0]]).cross(self.v[f[2]] - self.v[f[0]])
                self.f.append(f if nn.dot(n) * side > 0 else tuple(reversed(f)))
                self.slot.append(SLOTS.index(SHEET))
                self.smooth.append(True)

    def text(self, body, size, at, right, up, n, deep, slot, tint, thick=0.0):
        """Letters, middle at `at`; read by somebody who looks against n."""
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u, cu.offset = body, size, "CENTER", "CENTER", {0: 5, 1: 2}.get(self.L, 1), thick
        cu.space_character = 1.10
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        co = [v.co for v in me.vertices]
        cx, cy = (min(c.x for c in co) + max(c.x for c in co)) / 2, (min(c.y for c in co) + max(c.y for c in co)) / 2
        R, U, N, at = V(right), V(up), V(n), V(at)
        P = [at + R * (c.x - cx) + U * (c.y - cy) for c in co]
        o, seen = self.some(), {}
        for p in me.polygons:
            vs = list(p.vertices)
            self.poly([P[i] + N * deep for i in vs], slot, tint, N, off=o)
            for a, b in zip(vs, vs[1:] + vs[:1]):
                seen[(a, b)] = seen.get((b, a), 0) or 1
                if (b, a) in seen:
                    seen[(a, b)] = seen[(b, a)] = 2
        if deep > 0.004 and self.L < 2:
            for (a, b), k in seen.items():
                if k == 1:
                    d = P[b] - P[a]
                    w = d.cross(N)
                    self.poly([P[a], P[b], P[b] + N * deep, P[a] + N * deep], slot, tuple(t * 0.55 for t in tint), w if p.normal.z > 0 else -w, off=o)
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)

    # ------------------------------------------------------------ out
    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def export(self, path, name="SM_Dorm_Cellblock"):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.v], [], self.f)
        for s in SLOTS:
            me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        me.polygons.foreach_set("material_index", self.slot)
        me.polygons.foreach_set("use_smooth", self.smooth)
        a, b = me.uv_layers.new(name="UV0"), me.uv_layers.new(name="UV1")
        co = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        li = [0] * len(me.loops)
        me.loops.foreach_get("vertex_index", li)
        a.uv.foreach_set("vector", [q for i in li for q in self.uv[i]])
        b.uv.foreach_set("vector", [q for i in li for q in self.uv1[i]])
        co.data.foreach_set("color", [q for i in li for q in self.col[i]])
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        per = [0] * len(SLOTS)
        for f, s in zip(self.f, self.slot):
            per[s] += len(f) - 2
        lo, hi = [min(v[i] for v in self.v) for i in range(3)], [max(v[i] for v in self.v) for i in range(3)]
        print("[G47] LOD%d %d tris %s bounds %s %s" % (self.L, self.tris(), dict(zip(SLOTS, per)), [round(q, 3) for q in lo], [round(q, 3) for q in hi]))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                                 use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR", use_triangles=True)


def blobs(items, damps=()):
    """Round patches of bared bricks (a, z, radius) and damp (a, z, half width, reach down) as a function for wall()."""
    def f(a, z):
        b = max([0.0] + [max(0.0, 1.0 - math.hypot(a - q[0], (z - q[1]) * 1.15) / (q[2] * 2.3)) for q in items])
        d = 0.0
        for x, zt, w, reach in damps:
            side = max(0.0, 1.0 - abs(a - x) / (w * 1.5))
            down = 1.0 if z <= zt + 0.02 and zt - z < reach * 0.25 else (max(0.0, 1.0 - (zt - z - reach * 0.25) / reach) if z <= zt else max(0.0, 1.0 - (z - zt) / 0.25))
            d = max(d, side * down)
        return min(1.0, b), min(1.0, d)
    return f


# ---------------------------------------------------------------- the house
def walls(k):
    r = random.Random(470)
    inside = lambda *a, **q: (k.wall(*a[:5], 0.0, RAIL, DADO, q.pop("paint", GREEN), step=0.36, **q), k.wall(*a[:5], RAIL, H, PLASTER, low=False, step=0.36, **q))
    near, d0 = k.L < 2, k.L == 0
    for s in (-1, 1):
        # outside
        win = [(x + 1.35, x + 2.65, 2.40, 3.15) for x in CELLS]
        spots = [(-7.9, 0.75, 0.34), (-5.35, 2.05, 0.26), (-1.05, 0.55, 0.40), (1.0, 2.95, 0.22), (2.95, 0.7, 0.30), (7.05, 1.9, 0.33)] if s > 0 else \
                [(-6.9, 1.85, 0.36), (-3.95, 0.5, 0.30), (0.2, 1.1, 0.34), (4.05, 0.55, 0.38), (4.2, 2.9, 0.22), (8.2, 1.3, 0.28)]
        k.wall("x", s * Y1, s, X0, X1, 0.0, H, EXT, holes=win, step=0.30, edge=(0, 0), marks=blobs(spots, [(x + 2.0, 2.38, 0.55, 0.9) for x in CELLS]))
        for x in CELLS:
            a, b = x + 1.35, x + 2.65
            yo, yi, ym = s * Y1, s * YI, s * (Y1 - T / 2)
            for p, n in ((a, 1), (b, -1)):
                k.poly([(p, yo, 2.40), (p, yi, 2.40), (p, yi, 3.15), (p, yo, 3.15)], PLASTER, W1, (n, 0, 0), ao=[0.8] * 4)
            for z, n in ((2.40, 1), (3.15, -1)):
                k.poly([(a, yo, z), (b, yo, z), (b, yi, z), (a, yi, z)], PLASTER, W1, (0, 0, n), ao=[0.75] * 4)
            m = x + 2.0
            k.box((m, s * (Y1 + 0.03), 2.365), (1.46, 0.20, 0.07), SLAB, W1, rot=(-s * 0.10, 0, 0), bevel=0.010)
            k.box((m, s * (Y1 + 0.02), 3.205), (1.50, 0.10, 0.11), SLAB, W1, bevel=0.012)
            if near:
                k.box((m, s * (YI - 0.008), 2.375), (1.44, 0.036, 0.045), SLAB, W1, bevel=0.008)
            # steel frame and grille
            for z in (2.425, 3.125):
                k.box((m, ym, z), (1.30, 0.05, 0.05), STEEL, FRAME)
            if k.L < 3:
                for p in (a + 0.02, b - 0.02):
                    k.box((p, ym, 2.775), (0.04, 0.05, 0.75), STEEL, FRAME)
            for z in ((2.62, 2.92) if k.L < 3 else (2.77,)):
                k.box((m, ym, z), (1.30, 0.045, 0.014 if k.L < 3 else 0.05), STEEL, BARS)
            for b_ in range(5):
                p = a + 0.16 + b_ * 0.245
                k.pipe([(p, ym, 2.40), (p, ym, 3.15)], 0.015 if k.L < 3 else 0.022, tint=BARS, seg=6)
        # inside: the cells
        for i, x in enumerate(CELLS):
            c = i + (0 if s > 0 else 4)
            paint = GREEN if (i + (s > 0)) % 2 else BLUE
            a, b = x + 0.10, x + 3.90
            holes = [(x + 1.35, x + 2.65, 2.40, 3.15)]
            sp = [(x + r.uniform(2.1, 2.5), r.uniform(0.35, 0.8), r.uniform(0.18, 0.26))] if r.random() < 0.6 else [(x + r.uniform(0.5, 1.1), r.uniform(1.9, 2.3), 0.2)]
            damp = [(x + 2.0, 2.40, 0.62, 1.05 + r.random() * 0.5), (x + r.uniform(3.3, 3.8), 0.28, 0.5, 0.4)]
            inside("x", s * YI, -s, a, b, holes=holes, marks=blobs(sp, damp), paint=paint)
            for px, n in ((a, 1), (b, -1)):
                y0, y1 = sorted((s * 1.70, s * YI))
                sp = [(s * r.uniform(3.9, 4.9), r.choice((0.45, 2.2, 2.7)), r.uniform(0.16, 0.30))] if r.random() < 0.65 else []
                sink = [(s * 2.75, 0.75, 0.35, 0.8)] if n > 0 else []
                inside("y", px, n, y0, y1, marks=blobs(sp, sink), paint=paint)
                if near:
                    ym = (y0 + y1) / 2
                    k.box((px + n * 0.007, ym, FZ + 0.045), (0.014, y1 - y0, 0.09), SLAB, W1, skip="zy" + "Y" + ("x" if n > 0 else "X"), ao=0.8)
                    # the band of paint on top of the lower wall, one colour a cell
                    k.poly([(px + n * 0.0018, y0, RAIL - 0.055), (px + n * 0.0018, y1, RAIL - 0.055), (px + n * 0.0018, y1, RAIL + 0.012), (px + n * 0.0018, y0, RAIL + 0.012)], DADO, STRIPES[c], (n, 0, 0))
            if near:
                k.box((x + 2.0, s * (YI - 0.007), FZ + 0.045), (3.8, 0.014, 0.09), SLAB, W1, skip="zxX" + ("Y" if s > 0 else "y"), ao=0.8)
                q = s * (YI - 0.0018)
                k.poly([(a, q, RAIL - 0.055), (b, q, RAIL - 0.055), (b, q, RAIL + 0.012), (a, q, RAIL + 0.012)], DADO, STRIPES[c], (0, -s, 0))
            if d0 and c == 6:                                                                    # only who plans to leave counts (G-60: no two cells alike)
                tally(k, x, s, c)
        # partitions: top and the lining behind the sink of the first cell (all cells have the same width now)
        y0, y1 = sorted((s * 1.60, s * YI))
        for p in WALLS:
            k.poly([(p - 0.1, y0, H), (p + 0.1, y0, H), (p + 0.1, y1, H), (p - 0.1, y1, H)], PLASTER, W1, (0, 0, 1))
        k.poly([(-XI, y0, H), (-8.3, y0, H), (-8.3, y1, H), (-XI, y1, H)], PLASTER, W1, (0, 0, 1))
        k.poly([(-XI, s * YI, H), (XI, s * YI, H), (XI, s * Y1, H), (-XI, s * Y1, H)], PLASTER, W1, (0, 0, 1))
        # niche beside the entrance
        y0, y1 = sorted((s * 1.70, s * YI))
        inside("y", 7.70, 1, y0, y1, marks=blobs([(s * 4.4, 0.5, 0.3)]))
        inside("x", s * YI, -s, 7.70, XI)
        y0, y1 = sorted((s * 1.20, s * YI))
        inside("y", XI, -1, y0, y1, marks=blobs([(s * 2.0, 2.6, 0.22)]))
        k.box((X0 / 1.0 + 8.8, s * (Y1 + 0.03), 0.20), (17.6, 0.06, 0.40), SLAB, W1, bevel=0.015, skip="z" + ("y" if s > 0 else "Y"))
    # ends
    for x, s in ((X0, -1), (X1, 1)):
        hole = [(-0.9, 0.9, 2.40, 3.15)] if s < 0 else [(-1.2, 1.2, 0.0, 2.70)]
        spots = [(-4.4, 0.6, 0.38), (3.6, 1.2, 0.36), (1.5, 3.9, 0.22), (-1.6, 0.4, 0.30)] if s < 0 else [(-4.55, 0.55, 0.36), (4.75, 2.55, 0.30), (2.35, 0.42, 0.26), (-3.3, 3.75, 0.24)]
        hole += [HOLE if near else CRAWL] if s < 0 else []
        k.wall("y", x, s, -Y1, Y1, 0.0, H, EXT, holes=hole, step=0.30, edge=(0, 0), cuts=(0.0,), marks=(around_hole if s < 0 else lambda f: f)(blobs(spots, [(0.0, 2.38, 0.8, 1.0)] if s < 0 else [(-2.5, 3.5, 0.5, 1.2), (3.9, 3.5, 0.6, 1.0)])))
        k.wall("y", x, s, -Y1, Y1, H, H + 0.001, EXT, step=0.45, edge=(0, 0), cuts=(0.0,), top=lambda y: max(roof(y) - 0.02, H), low=False, marks=blobs(spots))
        k.wall("y", x - s * T, -s, -YI, YI, H, H + 0.001, PLASTER, step=0.45, edge=(0, 0), cuts=(0.0,), top=lambda y: roof(y) - 0.02, low=False)
        for q in (-1, 1):                                                                        # skirting; at the back it stops at the prisoners' hole
            k.box((x + s * 0.03, q * (3.13 if s < 0 else 3.40), 0.20), (0.06, 4.66 if s < 0 else 4.12, 0.40), SLAB, W1, bevel=0.015, skip="z" + ("x" if s > 0 else "X"))
    k.wall("y", XI, -1, -1.2, 1.2, 2.70, H, PLASTER, low=False)
    inside("y", -XI, 1, -1.70, 1.70, holes=[(-0.9, 0.9, 2.40, 3.15), HOLE if near else CRAWL], marks=around_hole(blobs([(-1.3, 0.5, 0.2)], [(0, 2.4, 0.8, 1.2)])))
    crawl_hole(k)
    # reveals of the back window and of the door
    for p, n in ((-0.9, 1), (0.9, -1)):
        k.poly([(X0, p, 2.40), (-XI, p, 2.40), (-XI, p, 3.15), (X0, p, 3.15)], PLASTER, W1, (0, n, 0), ao=[0.8] * 4)
    for z, n in ((2.40, 1), (3.15, -1)):
        k.poly([(X0, -0.9, z), (X0, 0.9, z), (-XI, 0.9, z), (-XI, -0.9, z)], PLASTER, W1, (0, 0, n), ao=[0.75] * 4)
    for p in (-1.2, 1.2):
        k.poly([(XI, p, 0), (X1, p, 0), (X1, p, 2.7), (XI, p, 2.7)], EXT, W1, (0, -p, 0))
    k.poly([(XI, -1.2, 2.7), (X1, -1.2, 2.7), (X1, 1.2, 2.7), (XI, 1.2, 2.7)], EXT, W1, (0, 0, -1))
    k.box((X0 - 0.03, 0, 2.365), (0.20, 1.96, 0.07), SLAB, W1, bevel=0.010)
    k.box((X0 - 0.02, 0, 3.205), (0.10, 2.00, 0.11), SLAB, W1, bevel=0.012)
    bx = X0 + T / 2
    for b in range(7):
        k.pipe([(bx, -0.78 + b * 0.26, 2.40), (bx, -0.78 + b * 0.26, 3.15)], 0.016 if k.L < 3 else 0.022, tint=BARS)
    for z in ((2.425, 2.62, 2.92, 3.125) if k.L < 3 else (2.77,)):
        k.box((bx, 0, z), (0.05, 1.80, 0.05 if z in (2.425, 3.125, 2.77) else 0.014), STEEL, FRAME)
    if near:
        for s in (-1, 1):
            k.box((X1 + 0.035, s * 5.20, 1.98), (0.07, 0.40, 3.10), EXT, W1, bevel=0.015, skip="xz")                       # pilasters of the front
            k.box((X1 + 0.045, s * 5.20, 3.44), (0.09, 0.44, 0.10), SLAB, W1, bevel=0.012)
            k.box((XI - 0.007, s * 3.18, CZ + 0.045), (0.014, 3.96, 0.09), SLAB, W1, skip="XzyY", ao=0.8)
        k.text("SESSİZLİK", 0.36, (-XI + 0.002, 0, 1.78), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.0, DADO, lin("#4A3F38"), 0.006)


# G-60: the way out at night, under SESSİZLİK. CRAWL is what a crouched prisoner (110 cm) passes, also in the collision; near by the wall is broken
# out brick by brick inside HOLE. The big poster that covers it is SM_Dorm_EscapePoster (build_dorm_escape_poster_g60.py).
CRAWL, HOLE = (-0.56, 0.56, 0.0, 1.20), (-0.80, 0.80, 0.0, 1.30)
BRICK_L, BRICK_H = 1.5 / 7, 0.075                                                               # as in the picture T_DormB_Brick


def bared(a, z):
    """How bare the bricks lie around the hole: a ragged line that ends inside HOLE."""
    def rag(t, w):
        t = max(0.0, min(1.0, t))
        return 1.1 * (1 - t) + 1.5 * w * t * (1 - t)
    side = rag((abs(a) - 0.56) / 0.24, 0.6 * math.sin(z * 11 + (2.0 if a < 0 else 0.3)) + 0.4 * math.sin(z * 27 + a))
    return max(0.0, min(1.0, side, rag((z - 1.19) / 0.11, math.sin(a * 13 + 1.0))))


def around_hole(f):
    return lambda a, z: (max(f(a, z)[0], bared(a, z)), f(a, z)[1])


def crawl_hole(k):
    if k.L >= 2:
        a, b, _, z = CRAWL
        for p, n in ((a, 1), (b, -1)):
            k.poly([(X0, p, 0), (-XI, p, 0), (-XI, p, z), (X0, p, z)], EXT, W1, (0, n, 0), uv1=[(1, 0)] * 4, ao=[0.6] * 4)
        k.poly([(X0, a, z), (X0, b, z), (-XI, b, z), (-XI, a, z)], EXT, W1, (0, 0, -1), uv1=[(1, 0)] * 4, ao=[0.4] * 4)
        return
    r = random.Random(60)
    # the courses of the picture lie at z = 0.025 + 0.075 i, their joints at multiples of a brick, every second course shifted by half of one
    Z = [0.0] + [0.025 + BRICK_H * i for i in range(18)]
    MID = -(XI + X0 * -1) / 2
    ends = []                                                                                    # per course: (left, right) of the inner and the outer layer
    for i in range(len(Z) - 1):
        odd = (12 - (i - 1)) % 2
        if i == len(Z) - 2:
            ends.append(((0.0, 0.0), (0.0, 0.0)))
            continue
        far, close = (3.5 * BRICK_L, 2.5 * BRICK_L) if odd else (3 * BRICK_L, 3 * BRICK_L)
        w = [far if odd and r.random() < 0.28 else close for _ in range(4)]
        w = [q - (0.0 if r.random() < 0.6 else r.uniform(0.0, 0.03)) for q in w]
        if i == len(Z) - 3:
            w[1], w[2] = 1.5 * BRICK_L, 1.5 * BRICK_L
        ends.append(((-w[0], w[1]), (-w[2], w[3])))
    one = [(1.0, 0.0)] * 4
    for layer, (xf, xb, face, slot) in enumerate(((-XI, MID, 1, DADO), (X0, MID, -1, EXT))):
        for i, (z0, z1) in enumerate(zip(Z, Z[1:])):
            e = ends[i][layer]
            for lo, hi in (((HOLE[0], HOLE[1]),) if e == (0.0, 0.0) else ((HOLE[0], e[0]), (e[1], HOLE[1]))):
                n = 8 if hi - lo > 1 else 3
                A = [lo + (hi - lo) * t / n for t in range(n + 1)]
                for a, b in zip(A, A[1:]):
                    P = [(a, z0), (b, z0), (b, z1), (a, z1)]
                    k.poly([(xf, *p) for p in P], slot, GREEN if slot == DADO else W1, (face, 0, 0), P, [(bared(*p), 0.0) for p in P], [max(0.35, 1.0 - 0.4 * math.exp(-p[1] / 0.22)) for p in P])
            if e != (0.0, 0.0):
                for a, n in ((e[0], 1), (e[1], -1)):                                             # the broken sides
                    k.poly([(xf, a, z0), (xb, a, z0), (xb, a, z1), (xf, a, z1)], slot, W1, (0, n, 0), uv1=one, ao=[0.9, 0.45, 0.45, 0.9])
            # what one course leaves of the next: undersides and tops
            if i:
                q = ends[i - 1][layer]
                for a, b, up in ((q[0], e[0], e[0] < q[0]), (e[1], q[1], e[1] > q[1])):
                    if abs(a - b) > 1e-4:
                        k.poly([(xf, a, z0), (xb, a, z0), (xb, b, z0), (xf, b, z0)], slot, W1, (0, 0, 1 if up else -1), uv1=one, ao=[0.8, 0.5, 0.5, 0.8] if up else [0.45, 0.3, 0.3, 0.45])
            # where the other layer reaches farther in, its back is seen
            o = ends[i][1 - layer]
            for a, b in ((e[0], o[0]), (o[1], e[1])):
                if b - a > 1e-4:
                    k.poly([(MID, a, z0), (MID, b, z0), (MID, b, z1), (MID, a, z1)], slot, W1, (face, 0, 0), uv1=one, ao=[0.5] * 4)
    k.poly([(X0, -0.8, 0.014), (-XI, -0.8, 0.014), (-XI, 0.8, 0.014), (X0, 0.8, 0.014)], EXT, W1, (0, 0, 1), uv1=one, ao=[0.7] * 4)
    if k.L:
        return

    def brick(c, s, rot):
        """One loose brick: each side takes one brick of the picture."""
        m, c, h, slot = Euler(rot, "XYZ").to_matrix(), V(c), V(s) * 0.5, r.choice((EXT, DADO))
        for ax in range(3):
            i, j = ((1, 2), (0, 2), (0, 1))[ax]
            for sg in (-1, 1):
                n, P, uv = V((0, 0, 0)), [], []
                n[ax] = sg
                u0, v0 = (r.randrange(7) + 0.5) * BRICK_L, 0.025 + BRICK_H * (2 * r.randrange(9) + 0.5) + BRICK_H    # an even row: joints at whole bricks
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = V((0, 0, 0))
                    p[ax], p[i], p[j] = sg * h[ax], a * h[i], b * h[j]
                    P.append(c + m @ p)
                    uv.append((u0 + a * min(h[i], 0.094), v0 + b * 0.029))
                k.poly(P, slot, W1, m @ n, uv, one, [0.6 if q.z < c.z else 1.0 for q in P])

    S = (0.10, 0.205, 0.068)
    # crooked ones that still sit in the edge
    for y, z, lay in ((-0.60, 0.29, 0), (0.62, 0.59, 0), (-0.585, 0.89, 1), (0.60, 1.04, 1), (0.605, 0.14, 1), (-0.61, 0.665, 1)):
        k_ = V((-XI - 0.055 if lay == 0 else X0 + 0.050, y, z))
        brick(k_, S, (r.uniform(-0.10, 0.10), r.uniform(-0.05, 0.05), r.uniform(-0.22, 0.22)))
    # carried out and piled against the outer wall
    for q in range(26):
        row = 0 if q < 13 else 1 if q < 21 else 2
        i = q - (0, 13, 21)[row]
        brick((X0 - 0.14 - 0.115 * (i % 2) + r.uniform(-0.02, 0.02), 0.92 + 0.225 * (i // 2) + 0.05 * row + r.uniform(-0.015, 0.015), 0.036 + 0.070 * row), S, (0, 0, r.uniform(-0.12, 0.12)))
    for x, y, q in ((X0 - 0.47, 1.05, 0.9), (X0 - 0.40, 0.72, 0.3), (X0 - 0.52, 1.62, 1.9)):
        brick((x, y, 0.036), S, (0, 0, q))
    # crumbs on the corridor side: the only thing that tells when the poster hangs
    for q in range(11):
        t = r.uniform(0.012, 0.030)
        brick((-XI + r.uniform(0.02, 0.17), r.uniform(-0.62, 0.62), CZ + t * 0.42), (t, t * 1.6, t), (r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), r.uniform(0, 3)))


def tally(k, x, s, c):
    """Days scratched into the wall, between the bed and the toilet."""
    r = random.Random(900 + c)
    for a0, z0, groups in ((x + 2.66, 1.46, 18),):
        for g in range(groups):
            gx, gz = a0 + (g % 5) * 0.155 + r.uniform(-0.01, 0.01), z0 + (g // 5) * 0.125 + r.uniform(-0.008, 0.008)
            n = 5 if g < groups - 1 else r.randint(1, 5)
            for i in range(n):
                p, q = ((gx + i * 0.024 + r.uniform(-0.003, 0.003), gz), (gx + i * 0.024 + r.uniform(-0.008, 0.008), gz + r.uniform(0.07, 0.088))) if i < 4 else ((gx - 0.018, gz + 0.012), (gx + 0.092, gz + 0.066))
                w = r.uniform(0.0022, 0.0036)
                d = V((q[0] - p[0], q[1] - p[1])).normalized()
                e = (-d.y * w, d.x * w)
                y = s * (YI - 0.0014)
                k.poly([(p[0] - e[0], y, p[1] - e[1]), (p[0] + e[0], y, p[1] + e[1]), (q[0] + e[0] * 0.4, y, q[1] + e[1] * 0.4), (q[0] - e[0] * 0.4, y, q[1] - e[1] * 0.4)],
                       PLASTER, (0.20, 0.17, 0.14), (0, -s, 0))


def floors(k):
    r = random.Random(471)
    k.box((0, 0, -0.227), (18.0, 11.2, 0.446), SLAB, W1, bevel=0.03, skip="z")
    k.box((X1 + 0.35, 0, -0.05), (0.85, 3.10, 0.14), SLAB, W1, bevel=0.02)

    def ground(x0, x1, y0, y1, z, spots=()):
        step = {0: 0.42, 1: 0.7, 2: 1.6, 3: 99}[k.L]
        nx, ny = max(1, math.ceil((x1 - x0) / step)), max(1, math.ceil((y1 - y0) / step))
        A, B = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)], [y0 + (y1 - y0) * i / ny for i in range(ny + 1)]

        def sh(x, y):
            return 1.0 - 0.45 * math.exp(-min(x - x0, x1 - x, y - y0, y1 - y) / 0.16)
        wet = lambda x, y: (0.0, max([0.0] + [max(0.0, 1.0 - math.hypot(x - q[0], y - q[1]) / (q[2] * 1.5)) for q in spots]) if k.L < 3 else 0.0)
        for i in range(nx):
            for j in range(ny):
                P = [(A[i], B[j]), (A[i + 1], B[j]), (A[i + 1], B[j + 1]), (A[i], B[j + 1])]
                k.poly([(*p, z) for p in P], FLOOR, W1, (0, 0, 1), P, [wet(*p) for p in P], [sh(*p) for p in P])
    for s in (-1, 1):
        for x in CELLS:
            y0, y1 = sorted((s * 1.56, s * YI))
            ground(x + 0.10 if x > -8 else -8.30, x + 3.90, y0, y1, FZ, [(x + 3.24, s * 4.62, 0.55), (x + 0.45, s * 2.75, 0.45)])
            # worn steel edge of the doorway
            k.box((x + 3.175, s * 1.555, (CZ + 0.003) / 2), (1.25, 0.06, CZ + 0.003), STEEL, ZINC, skip="zxX")
        y0, y1 = sorted((s * 1.56, s * YI))
        ground(7.70, XI, y0, y1, FZ)
    ground(-XI, X1 - 0.02, -1.56, 1.56, CZ, [(-6, 0.2, 0.5), (2.6, -0.5, 0.7), (7.9, 0.3, 0.8)])
    k.box((X1 - 0.02, 0, 0.018), (0.09, 2.32, 0.026), STEEL, ZINC, skip="z")
    # drains down the middle of the corridor
    if k.L < 2:
        for x in (-6.4, -0.4, 5.0):
            z = CZ + 0.0012
            k.poly([(x - 0.17, -0.17, z), (x + 0.17, -0.17, z), (x + 0.17, 0.17, z), (x - 0.17, 0.17, z)], STEEL, (0.02, 0.018, 0.015), (0, 0, 1), ao=[0.2] * 4)
            for q in (-1, 1):
                k.box((x + q * 0.18, 0, z + 0.001), (0.03, 0.39, 0.004), STEEL, GREY, skip="z")
                k.box((x, q * 0.18, z + 0.001), (0.39, 0.03, 0.004), STEEL, GREY, skip="z")
            if k.L == 0:
                for i in range(8):
                    k.box((x - 0.133 + i * 0.038, 0, z + 0.001), (0.016, 0.33, 0.004), STEEL, GREY, skip="z")


def cell_fronts(k):
    d0, near = k.L == 0, k.L < 2
    r = random.Random(472)
    for s in (-1, 1):
        y = s * C
        for i, p in enumerate([-8.43] + WALLS):
            k.box((p, y, H / 2), (0.26, 0.20, H), STEEL, POST, bevel=0.012, skip="z")
            if near:
                k.box((p, y, 0.10), (0.30, 0.24, 0.20), STEEL, FRAME, bevel=0.010, skip="z")
                k.box((p, y, 3.40), (0.29, 0.23, 0.04), STEEL, FRAME)
            for q in ((-0.10, 0.10) if d0 else ()):
                for z in (0.06, 0.15):
                    k.bolt((p + q, y - s * 0.12, z), (0, -s, 0), 0.012)
                k.bolt((p + q, y - s * 0.115, 3.40), (0, -s, 0), 0.010)
        for ci, x in enumerate(CELLS):
            m = x + 2.0
            # beam over the bars: a channel with its two lips
            if near:
                k.box((m, y, 2.46), (3.96, 0.13, 0.20), STEEL, POST, skip="xX")
                for z in (2.545, 2.375):
                    k.box((m, y, z), (3.96, 0.18, 0.03), STEEL, POST, bevel=0.005, skip="xX")
            else:
                k.box((m, y, 2.46), (3.96, 0.18, 0.20), STEEL, POST, skip="xX")
            for q in range(9 if d0 else 0):
                k.bolt((x + 0.32 + q * 0.42, y - s * 0.065, 2.46), (0, -s, 0), 0.013)
            for b in range(13):
                p = x + 0.24 + b * 0.295
                k.pipe([(p, y, 2.55), (p, y, 3.49)], 0.017 if k.L < 3 else 0.020, tint=BARS, seg=6)
            k.box((m, y, 3.505), (3.96, 0.07, 0.05), STEEL, FRAME, skip="xX")
            if near:
                k.box((m, y, 3.02), (3.96, 0.045, 0.012), STEEL, FRAME, skip="xX")
            # fixed bars
            fm, fl = x + (0.12 + 2.55) / 2, 2.43
            k.box((fm, y, 0.10), (fl, 0.20, 0.20), SLAB, W1, bevel=0.014, skip="z")
            if near:
                k.box((fm, y, 0.212), (fl, 0.11, 0.024), STEEL, FRAME, bevel=0.004)
                k.box((x + 2.52, y, 1.29), (0.06, 0.09, 2.18), STEEL, FRAME, bevel=0.006)
            for z in (0.78, 1.64):
                k.box((fm, y, z), (fl, 0.07 if k.L < 3 else 0.09, 0.06), STEEL, FRAME, bevel=0.005)
            for b in range(9):
                p = x + 0.22 + b * ((fl - 0.18) / 8)
                k.pipe([(p, y, 0.20), (p, y, 2.37)], 0.0205 if k.L < 3 else 0.024, tint=BARS, seg=7)
                for z in ((0.78, 1.64) if d0 else ()):
                    k.bolt((p, y - s * 0.035, z), (0, -s, 0), 0.011, GREY, 4)
            # the door, slid open in front of the fixed bars
            dy, dm = y - s * 0.12, x + 1.38
            for z, hz in ((2.30, 0.07), (0.115, 0.09), (1.18, 0.07)):
                k.box((dm, dy, z), (1.22, 0.055, hz), STEEL, DOOR, bevel=0.006)
            for q in (-0.585, 0.585):
                k.box((dm + q, dy, 1.21), (0.05, 0.055, 2.13), STEEL, DOOR, bevel=0.006)
            for b in range(5):
                p = dm - 0.44 + b * 0.22
                k.pipe([(p, dy, 0.14), (p, dy, 2.28)], 0.0175 if k.L < 3 else 0.020, tint=DOOR, seg=7)
            if near:
                k.box((x + 2.24, dy, 2.415), (3.10, 0.050, 0.016), STEEL, FRAME)                         # rail with its lip
                k.box((x + 2.24, dy - s * 0.022, 2.395), (3.10, 0.008, 0.055), STEEL, FRAME)
                for q in range(5):
                    k.box((x + 0.85 + q * 0.70, y - s * 0.105, 2.445), (0.05, 0.05, 0.05), STEEL, FRAME)
                k.box((dm + 0.50, dy - s * 0.006, 1.18), (0.18, 0.085, 0.27), STEEL, FRAME, bevel=0.008)              # lock case
                k.box((dm + 0.50, dy - s * 0.050, 1.22), (0.09, 0.006, 0.12), STEEL, ZINC)
            if d0:
                for q in (-0.45, 0.45):
                    k.pipe([(dm + q, dy - s * 0.012, 2.40), (dm + q, dy + s * 0.012, 2.40)], 0.042, tint=ZINC, seg=12, caps=True)
                    k.box((dm + q, dy - s * 0.034, 2.36), (0.045, 0.008, 0.13), STEEL, DOOR)
                    k.bolt((dm + q, dy - s * 0.038, 2.40), (0, -s, 0), 0.012)
                hx = dm + 0.36
                k.pipe([(hx, dy - s * 0.027, 1.06), (hx, dy - s * 0.070, 1.075), (hx, dy - s * 0.070, 1.285), (hx, dy - s * 0.027, 1.30)], 0.009, tint=ZINC, seg=6)
                k.pipe([(dm + 0.50, dy - s * 0.052, 1.235), (dm + 0.50, dy - s * 0.058, 1.235)], 0.012, tint=DARK, seg=8, caps=True)
                for a in (-0.07, 0.07):
                    for z in (1.07, 1.29):
                        k.bolt((dm + 0.50 + a, dy - s * 0.0485, z), (0, -s, 0), 0.008)
            # the post the door shuts against
            k.box((x + 3.86, y, 1.23), (0.13, 0.18, 2.46), STEEL, POST, bevel=0.010, skip="z")
            k.box((x + 3.86, y - s * 0.10, 1.18), (0.16, 0.10, 0.28), STEEL, FRAME, bevel=0.008)
            if d0:
                k.box((x + 3.80, y - s * 0.151, 1.20), (0.035, 0.004, 0.14), STEEL, DARK)
                for a, z in ((-0.06, 1.07), (0.06, 1.07), (-0.06, 1.29), (0.06, 1.29)):
                    k.bolt((x + 3.86 + a, y - s * 0.15, z), (0, -s, 0), 0.009)
                # cable pipe down the partition post to a bell push
                p = x + 4.0
                k.pipe([(p - 0.04, y - s * 0.115, 2.60), (p - 0.04, y - s * 0.115, 1.56)], 0.010, tint=ZINC, seg=6)
                k.box((p - 0.04, y - s * 0.120, 1.50), (0.075, 0.04, 0.11), STEEL, GREY, bevel=0.006)
                k.pipe([(p - 0.04, y - s * 0.140, 1.50), (p - 0.04, y - s * 0.147, 1.50)], 0.014, tint=RED, seg=8, caps=True)
                for z in (1.85, 2.25):
                    k.box((p - 0.04, y - s * 0.106, z), (0.045, 0.012, 0.014), STEEL, ZINC)
        # cable pipe along the whole row, a box at every post
        if near:
            k.pipe([(-8.5, y - s * 0.112, 2.62), (8.5, y - s * 0.112, 2.62)], 0.012, tint=ZINC, seg=6)
            for p in [-8.43] + WALLS:
                k.box((p, y - s * 0.120, 2.62), (0.12, 0.045, 0.12), STEEL, GREY, bevel=0.007)
                for a in ((-0.045, 0.045) if d0 else ()):
                    k.bolt((p + a, y - s * 0.143, 2.62 + a), (0, -s, 0), 0.006)


def services(k):
    """What hangs under the roof: duct, pipes, lamps, trusses; switch box and riser beside the entrance; the lead in every cell."""
    d0, near = k.L == 0, k.L < 2
    y, z = 0.78, 3.34
    k.box((-0.2, y, z), (17.0, 0.44, 0.30), STEEL, ZINC, bevel=0.0)
    if near:
        for i in range(15):
            x = -8.6 + i * 1.2
            for sy in (-0.235, 0.235):
                k.box((x, y + sy, z), (0.05, 0.03, 0.36), STEEL, GREY, skip="Y" if sy < 0 else "y")
            for sz in (-0.165, 0.165):
                k.box((x, y, z + sz), (0.05, 0.50, 0.03), STEEL, GREY, skip="Z" if sz < 0 else "z")
            if d0:
                for sy in (-0.22, 0.22):
                    k.bolt((x, y + sy, z - 0.18), (0, 0, -1), 0.010)
        for x in (-7.4, -3.8, -0.2, 3.4, 7.0):                                         # outlets towards the corridor
            k.box((x, y - 0.226, z), (0.52, 0.014, 0.20), STEEL, GREY, skip="Y")
            if d0:
                for j in range(6):
                    k.box((x, y - 0.238, z - 0.075 + j * 0.030), (0.46, 0.022, 0.004), STEEL, ZINC, rot=(0.6, 0, 0))
                k.poly([(x - 0.23, y - 0.2335, z - 0.09), (x + 0.23, y - 0.2335, z - 0.09), (x + 0.23, y - 0.2335, z + 0.09), (x - 0.23, y - 0.2335, z + 0.09)], STEEL, (0.02, 0.02, 0.02), (0, -1, 0))
    k.pipe([(-8.6, -0.78, 3.38), (8.4, -0.78, 3.38)], 0.062, tint=RED, seg=12)
    k.pipe([(-8.6, -0.96, 3.28), (8.4, -0.96, 3.28)], 0.040, tint=ZINC, seg=10)
    if near:
        for i in range(9):
            x = -7.9 + i * 2.0
            for py, pz, pr, t in ((-0.78, 3.38, 0.062, RED), (-0.96, 3.28, 0.040, ZINC)):
                k.pipe([(x - 0.05, py, pz), (x + 0.05, py, pz)], pr + 0.012, tint=t, seg=12, caps=True)
                x2 = x + 0.8
                if x2 > 8.0:
                    continue
                k.pipe([(x2 - 0.012, py, pz), (x2 + 0.012, py, pz)], pr + 0.006, tint=GREY, seg=12, caps=True)
                k.pipe([(x2, py, pz + pr), (x2, py, roof(py) - 0.06)], 0.006, tint=GREY, seg=4)
        x = 6.3                                                                        # valve
        k.pipe([(x - 0.11, -0.78, 3.38), (x + 0.11, -0.78, 3.38)], 0.085, tint=GREY, seg=12, caps=True)
        k.pipe([(x, -0.78, 3.38), (x, -0.78, 3.16)], 0.014, tint=ZINC, seg=6)
        if d0:
            k.pipe([(x + 0.085 * math.cos(a * math.pi / 6), -0.78 + 0.085 * math.sin(a * math.pi / 6), 3.17) for a in range(12)], 0.010, tint=RED, seg=5, closed=True)
            for a in (0, math.pi / 2):
                k.pipe([(x - 0.085 * math.cos(a), -0.78 - 0.085 * math.sin(a), 3.17), (x + 0.085 * math.cos(a), -0.78 + 0.085 * math.sin(a), 3.17)], 0.007, tint=RED, seg=4)
    for tx in (-6.4, -2.4, 1.6, 5.6):
        # truss: beam, king post, struts, rafters
        if near:
            k.box((tx, 0, 3.52), (0.03, 10.36, 0.18), STEEL, FRAME, skip="yY")
            for sz in (-0.08, 0.08):
                k.box((tx, 0, 3.52 + sz), (0.15, 10.36, 0.02), STEEL, FRAME, skip="yY")
        else:
            k.box((tx, 0, 3.52), (0.15, 10.36, 0.18), STEEL, FRAME, skip="yY")
        if k.L < 3:
            for s in (-1, 1):
                a, b = V((tx, s * 0.02, roof(0) - 0.15)), V((tx, s * 5.10, roof(5.10) - 0.13))
                c, L = (a + b) / 2, (b - a).length
                k.box(c, (0.09, L, 0.09), STEEL, FRAME, rot=(-s * SLOPE, 0, 0), skip="yY")
                a, b = V((tx, s * 0.05, 3.62)), V((tx, s * 2.3, roof(2.3) - 0.16))
                k.box((a + b) / 2, (0.05, (b - a).length, 0.06), STEEL, FRAME, rot=(s * math.atan2(b.z - a.z, abs(b.y - a.y)), 0, 0), skip="yY")
                k.box((tx, s * 2.3, (3.61 + roof(2.3) - 0.1) / 2), (0.05, 0.05, roof(2.3) - 0.1 - 3.61), STEEL, FRAME, skip="zZ")
                if d0:
                    k.box((tx, s * 2.3, 3.66), (0.012, 0.26, 0.16), STEEL, GREY)
                    for q in (-0.08, 0.0, 0.08):
                        for sx in (-1, 1):
                            k.bolt((tx + sx * 0.006, s * 2.3 + q, 3.68), (sx, 0, 0), 0.011)
            k.box((tx, 0, 4.09), (0.07, 0.07, 0.98), STEEL, FRAME, skip="zZ")
        k.box((tx, 0.78, 3.17), (0.05, 0.52, 0.025), STEEL, GREY)
        if near:
            for q in (-0.255, 0.255):
                k.box((tx, 0.78 + q, 3.36), (0.05, 0.012, 0.38), STEEL, GREY)
        # lamp in a cage: the light of the map hangs under it
        k.pipe([(tx, 0, 3.44), (tx, 0, 3.10)], 0.014, tint=FRAME, seg=8)
        if near:
            k.pipe([(tx, 0, 3.44), (tx, 0, 3.40)], 0.055, tint=FRAME, seg=12, caps=True)
            prof = [(0.045, 3.15), (0.055, 3.09), (0.14, 3.05), (0.235, 2.985), (0.24, 2.97)]
            n = 16 if d0 else 8
            for side in (1, -1):
                for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
                    b = len(k.v)
                    for a in range(n + 1):
                        c_, s_ = math.cos(2 * math.pi * a / n), math.sin(2 * math.pi * a / n)
                        for rr, zz in ((r0, z0), (r1, z1)):
                            q = rr - (0.003 if side < 0 else 0)
                            k.v.append(V((tx + c_ * q, s_ * q, zz - (0.002 if side < 0 else 0))))
                            k.uv.append((a / n * 1.2, zz * 2))
                            k.uv1.append((0.0, 0.0))
                            k.col.append((*(CREAM if side < 0 else GREEN), 1.0))
                    for a in range(n):
                        f = (b + 2 * a, b + 2 * a + 1, b + 2 * a + 3, b + 2 * a + 2)
                        k.f.append(f if side > 0 else tuple(reversed(f)))
                        k.slot.append(SLOTS.index(STEEL))
                        k.smooth.append(True)
            k.pipe([(tx, 0, 3.05), (tx, 0, 3.01), (tx, 0, 2.90), (tx, 0, 2.855)], 0.062, GLOW, W1, seg=10, caps=True)
        else:
            k.box((tx, 0, 3.04), (0.40, 0.40, 0.09), STEEL, GREEN)
            k.box((tx, 0, 2.94), (0.13, 0.13, 0.12), GLOW, W1)
        if d0:
            for zz, rr in ((2.965, 0.088), (2.90, 0.088)):
                k.pipe([(tx + rr * math.cos(a * math.pi / 5), rr * math.sin(a * math.pi / 5), zz) for a in range(10)], 0.0035, tint=ZINC, seg=3, closed=True)
            for a in range(5):
                c_, s_ = math.cos(a * 2 * math.pi / 5), math.sin(a * 2 * math.pi / 5)
                k.pipe([(tx + 0.088 * c_, 0.088 * s_, 3.02), (tx + 0.088 * c_, 0.088 * s_, 2.88), (tx + 0.045 * c_, 0.045 * s_, 2.835), (tx, 0, 2.828)], 0.0035, tint=ZINC, seg=3)
    if near:
        for s in (-1, 1):
            for x in CELLS:
                # lead along the outside wall over the window, a box, and a drop beside the cell door side
                k.pipe([(x + 0.10, s * (YI - 0.016), 3.33), (x + 3.90, s * (YI - 0.016), 3.33)], 0.011, tint=ZINC, seg=6)
                k.box((x + 3.0, s * (YI - 0.022), 3.33), (0.11, 0.044, 0.11), STEEL, GREY, bevel=0.007)
                k.box((x + 0.75, s * (YI - 0.010), 3.02), (0.30, 0.020, 0.20), STEEL, GREY, bevel=0.0)            # air grille
                if d0:
                    for j in range(5):
                        k.box((x + 0.75, s * (YI - 0.022), 2.95 + j * 0.035), (0.25, 0.012, 0.010), STEEL, DARK)
                    for q in (-0.6, 0.6, 1.2):
                        k.box((x + 2.0 + q, s * (YI - 0.010), 3.33), (0.018, 0.020, 0.045), STEEL, ZINC)
                    for q in (-0.13, 0.13):
                        k.bolt((x + 0.75 + q, s * (YI - 0.02), 3.02), (0, -s, 0), 0.007)
        # beside the entrance: switch box (Blender +y) and riser with a stop valve (-y)
        k.box((XI - 0.075, 2.75, 1.60), (0.15, 0.56, 0.78), STEEL, GREY, bevel=0.010, skip="X")
        k.box((XI - 0.156, 2.75, 1.60), (0.014, 0.52, 0.74), STEEL, GREEN, bevel=0.004)
        for q in (-0.12, 0.0, 0.12):
            k.pipe([(XI - 0.05, 2.75 + q, 1.99), (XI - 0.05, 2.75 + q, 3.52)], 0.013, tint=ZINC, seg=6)
        k.pipe([(XI - 0.09, -4.75, 0.02), (XI - 0.09, -4.75, 3.62)], 0.055, tint=RED, seg=12)
        k.pipe([(XI - 0.08, -4.55, 0.02), (XI - 0.08, -4.55, 3.62)], 0.032, tint=ZINC, seg=10)
        if d0:
            k.pipe([(XI - 0.165, 2.55, 1.52), (XI - 0.195, 2.55, 1.52), (XI - 0.195, 2.55, 1.66), (XI - 0.165, 2.55, 1.66)], 0.006, tint=ZINC, seg=5)
            k.poly([(XI - 0.1642, 2.75, 1.86), (XI - 0.1642, 2.84, 1.71), (XI - 0.1642, 2.66, 1.71)], DADO, YELLOW, (-1, 0, 0))
            for zz in (1.33, 1.87):
                k.pipe([(XI - 0.160, 3.015, zz - 0.04), (XI - 0.160, 3.015, zz + 0.04)], 0.010, tint=GREY, seg=6, caps=True)
            for zz in (0.5, 1.7, 2.9):
                k.pipe([(XI - 0.09, -4.75, zz - 0.015), (XI - 0.09, -4.75, zz + 0.015)], 0.062, tint=GREY, seg=12, caps=True)
                k.pipe([(XI - 0.08, -4.55, zz - 0.015), (XI - 0.08, -4.55, zz + 0.015)], 0.038, tint=GREY, seg=10, caps=True)
            k.pipe([(XI - 0.21 + 0.0, -4.75 + 0.09 * math.cos(a * math.pi / 6), 1.15 + 0.09 * math.sin(a * math.pi / 6)) for a in range(12)], 0.010, tint=RED, seg=5, closed=True)
            k.pipe([(XI - 0.09, -4.75, 1.15), (XI - 0.215, -4.75, 1.15)], 0.014, tint=ZINC, seg=6)
            for a in (0, math.pi / 2):
                k.pipe([(XI - 0.21, -4.75 - 0.09 * math.cos(a), 1.15 - 0.09 * math.sin(a)), (XI - 0.21, -4.75 + 0.09 * math.cos(a), 1.15 + 0.09 * math.sin(a))], 0.007, tint=RED, seg=4)


def roofs(k):
    d0, near = k.L == 0, k.L < 2
    r = random.Random(473)
    up = {s: V((0, -s * math.cos(SLOPE), math.sin(SLOPE))) for s in (-1, 1)}
    nn = {s: V((0, s * math.sin(SLOPE), math.cos(SLOPE))) for s in (-1, 1)}
    XR, YE = 9.25, 5.945
    cs = math.cos(SLOPE)
    if k.L == 3:
        for s in (-1, 1):
            for i, t in enumerate((TEAL, ZINC, TEAL) if s < 0 else (ZINC, TEAL, ORANGE)):
                a, b = -XR + i * 6.1667, -XR + (i + 1) * 6.1667
                P = [(a, s * YE, roof(YE)), (b, s * YE, roof(YE)), (b, 0, roof(0)), (a, 0, roof(0))]
                for q, n in ((0.03, 1), (-0.03, -1)):
                    k.poly([(p[0], p[1], p[2] + q) for p in P], SHEET, t, (0, 0, n))
            k.poly([(-XR, s * YE, roof(YE) - 0.03), (XR, s * YE, roof(YE) - 0.03), (XR, s * YE, roof(YE) + 0.03), (-XR, s * YE, roof(YE) + 0.03)], SHEET, ZINC, (0, s, 0))
    else:
        n = 20 if near else 10
        w = 2 * XR / n
        for s in (-1, 1):
            home = (TEAL, ZINC, TEAL) if s < 0 else (ZINC, TEAL, ORANGE)
            for i in range(n):
                for row, (y0, y1) in enumerate(((YE, 2.90), (3.06, 0.03))):
                    t = home[min(2, int(i * 3 / n))]
                    if r.random() < 0.20:
                        t = r.choice((TEAL, ZINC, ZINC, ORANGE))
                    t = tuple(min(1.0, q * r.uniform(0.78, 1.12)) for q in t)
                    lift = 0.012 * row + r.uniform(0, 0.005)
                    o = V((-XR + i * w - 0.02, s * y0, roof(y0))) + nn[s] * lift
                    k.corrugated(o, (1, 0, 0), up[s], nn[s], w + 0.04, (y0 - y1) / cs, 6 if near else 8, 0.017, t, lap=r.uniform(-0.002, 0.003))
                    if d0:
                        for y in ((5.75, 4.2) if row == 0 else (2.75, 0.55)):
                            k.bolt(V((-XR + i * w - 0.02 + 0.167 * (w + 0.04), s * y, roof(y))) + nn[s] * (lift + 0.017), nn[s], 0.014, ZINC, 4)
            for y in (0.45, 1.55, 2.70, 3.85, 5.00):
                k.box((0, s * y, roof(y) - 0.055), (18.2, 0.055, 0.07), STEEL, FRAME, rot=(-s * SLOPE, 0, 0), ao=0.8)
            # boards along the slanting edges
            for x in (-XR + 0.0, XR - 0.0):
                k.box((x, s * YE / 2, roof(YE / 2) - 0.02), (0.035, YE / cs, 0.14), STEEL, RED, rot=(-s * SLOPE, 0, 0), bevel=0.004)
    # ridge
    if near:
        for i in range(8):
            a, b = -9.28 + i * 2.32, -9.28 + (i + 1) * 2.32 + 0.05
            q = 0.004 * (i % 2)
            for s in (-1, 1):
                P = [(a, 0, roof(0) + 0.055 + q), (b, 0, roof(0) + 0.055 + q), (b, s * 0.26, roof(0.26) + 0.034 + q), (a, s * 0.26, roof(0.26) + 0.034 + q)]
                k.poly(P, SHEET, RED, (0, 0, 1))
                k.poly([P[3], P[2], (b, s * 0.265, roof(0.26) + 0.005), (a, s * 0.265, roof(0.26) + 0.005)], SHEET, RED, (0, s, 0))
            k.pipe([(a, 0, roof(0) + 0.055 + q), (b, 0, roof(0) + 0.055 + q)], 0.035, SHEET, RED, seg=8, caps=True)
    else:
        k.box((0, 0, 4.72), (18.56, 0.44, 0.10), SHEET, RED)
    # chimney pipe and hatch
    k.pipe([(-3.6, 1.6, 4.30), (-3.6, 1.6, 5.36)], 0.20, SHEET, ZINC, seg=16)
    k.pipe([(-3.6, 1.6, 5.34), (-3.6, 1.6, 5.42), (-3.6, 1.6, 5.55)], 0.34, SHEET, RED, seg=16, r2=0.05, caps=True)
    k.box((2.8, -1.8, 4.70), (0.68, 0.68, 0.60), SHEET, ZINC, bevel=0.012, skip="z")
    k.box((2.8, -1.8, 5.03), (0.80, 0.80, 0.08), SHEET, RED, bevel=0.015)
    if near:
        for q in (4.45, 5.02):
            k.pipe([(-3.6, 1.6, q), (-3.6, 1.6, q + 0.03)], 0.212, SHEET, GREY, seg=16, caps=True)
        k.box((-3.6, 1.6, roof(1.6) + 0.035), (0.72, 0.72, 0.02), SHEET, ZINC, rot=(-SLOPE, 0, 0))
        k.box((2.8, -1.8, roof(1.8) + 0.035), (1.0, 1.0, 0.02), SHEET, ZINC, rot=(SLOPE, 0, 0))
        for i in range(5 if d0 else 0):
            for q, sk in ((-0.345, 0), (0.345, 0)):
                k.box((2.8 + q, -1.8, 4.60 + i * 0.075), (0.03, 0.50, 0.012), STEEL, DARK, rot=(0, 0.6 if q < 0 else -0.6, 0))
    # gutters
    for s in (-1, 1):
        y, z = s * 5.872, 3.40
        if near:
            seg, rad = 6 if d0 else 4, 0.072
            for side in (1, -1):
                pr = [(y + math.cos(math.pi + math.pi * i / seg) * (rad - (0.004 if side < 0 else 0)), z + math.sin(math.pi + math.pi * i / seg) * (rad - (0.004 if side < 0 else 0))) for i in range(seg + 1)]
                for (ya, za), (yb, zb) in zip(pr, pr[1:]):
                    m = V((0, (ya + yb) / 2 - y, (za + zb) / 2 - z)) * side
                    k.poly([(-9.2, ya, za), (9.2, ya, za), (9.2, yb, zb), (-9.2, yb, zb)], SHEET, ZINC, m, [(-9.2, za), (9.2, za), (9.2, zb), (-9.2, zb)])
            for i in range(9 if d0 else 0):
                x = -8.8 + i * 2.2
                k.pipe([(x, s * 5.79, z + 0.005)] + [(x, y + math.cos(math.pi + s * 0 + math.pi * j / 6) * 0.078, z + math.sin(math.pi + math.pi * j / 6) * 0.078) for j in range(7)], 0.007, tint=GREY, seg=4)
            for x in (-9.2, 9.2):
                k.poly([(x, y + math.cos(math.pi + math.pi * i / 6) * 0.074, z + math.sin(math.pi + math.pi * i / 6) * 0.074) for i in range(7)], SHEET, ZINC, (x, 0, 0))
            for x, yy in ((-8.5, 5.74), (8.15, 5.47)):
                k.pipe([(x, y, z - 0.06), (x, y, z - 0.14), (x, s * yy, z - 0.36), (x, s * yy, 0.24), (x, s * yy, 0.16), (x, s * (yy + 0.13), 0.09)], 0.048, SHEET, ZINC, seg=10, caps=True)
                for zz in ((0.6, 1.7, 2.8) if d0 else ()):
                    k.pipe([(x, s * yy, zz - 0.015), (x, s * yy, zz + 0.015)], 0.056, tint=GREY, seg=10, caps=True)
                    k.box((x, s * (yy - 0.05), zz), (0.13, 0.06, 0.02), STEEL, GREY)
        else:
            k.box((0, y, z), (18.4, 0.14, 0.12), SHEET, ZINC)
            k.box((-8.5, s * 5.74, 1.70), (0.10, 0.10, 3.36), SHEET, ZINC)


def outside(k):
    d0, near = k.L == 0, k.L < 2
    r = random.Random(474)
    for s in (-1, 1):
        for px in (-8.7, -4.4, -0.4, 3.6, 7.6, 8.7):
            y = s * (Y1 + 0.15)
            k.box((px, y, 1.52), (0.38, 0.30, 3.04), SLAB, W1, bevel=0.022, skip="z" + ("y" if s > 0 else "Y"))
            # sloping cap
            a, b, z0, z1 = px - 0.19, px + 0.19, 3.04, 3.36
            yo, yi = s * (Y1 + 0.30), s * Y1
            k.poly([(a, yo, z0), (b, yo, z0), (b, yi, z1), (a, yi, z1)], SLAB, W1, (0, s, 1))
            for x, n in ((a, -1), (b, 1)):
                k.poly([(x, yo, z0), (x, yi, z1), (x, yi, z0)], SLAB, W1, (n, 0, 0))
            if near:
                for z in (2.86, 0.55):
                    k.box((px, s * (Y1 + 0.305), z), (0.42, 0.012, 0.08), STEEL, FRAME)
                    for q in (-0.196, 0.196):
                        k.box((px + q, s * (Y1 + 0.155), z), (0.012, 0.31, 0.08), STEEL, FRAME)
                    for q in (-0.12, 0.12):
                        k.bolt((px + q, s * (Y1 + 0.311), z), (0, s, 0), 0.018)
        # sheets screwed over the worst places
        for x, z, w, h, t, tilt in ((-2.4, 1.32, 1.65, 0.98, ORANGE if s > 0 else TEAL, 0.035 * s), (5.6, 1.08, 1.30, 0.84, YELLOW if s > 0 else ZINC, -0.04 * s)):
            ux, uy = V((math.cos(tilt), 0, math.sin(tilt))), V((-math.sin(tilt), 0, math.cos(tilt)))
            c = V((x, s * (Y1 + 0.030), z))
            k.corrugated(c - ux * w / 2 - uy * h / 2, ux, uy, (0, s, 0), w, h, round(w / 0.11), 0.012, t, both=False)
            for a in ((-0.46, -0.15, 0.17, 0.46) if d0 else ()):
                for b in (-0.44, 0.44):
                    k.bolt(c + ux * a * w + uy * b * h + V((0, s * 0.012, 0)), (0, s, 0), 0.014, ZINC, 5)
        if near:
            # cable that sags from post to post
            P = []
            pts = [-8.7, -4.4, -0.4, 3.6, 7.6]
            for a, b in zip(pts, pts[1:]):
                n = 6 if d0 else 3
                P += [(a + (b - a) * i / n, s * (Y1 + 0.325), 3.30 - 0.16 * math.sin(math.pi * i / n)) for i in range(n)]
            P += [(7.6, s * (Y1 + 0.325), 3.30), (7.6, s * (Y1 + 0.33), 3.20)]
            k.pipe(P, 0.010, tint=DARK, seg=5)
            for px in pts:
                k.box((px, s * (Y1 + 0.27), 3.27), (0.05, 0.12, 0.05), STEEL, GREY)
            # louvre over the toilet of every cell
            for x in CELLS:
                k.box((x + 3.25, s * (Y1 + 0.012), 2.88), (0.36, 0.024, 0.30), STEEL, FRAME, bevel=0.0)
                for j in range(6 if d0 else 0):
                    k.box((x + 3.25, s * (Y1 + 0.030), 2.775 + j * 0.042), (0.31, 0.030, 0.006), STEEL, GREY, rot=(-s * 0.7, 0, 0))
    # back: riser pipes, meter box, condenser
    cy = -1.22                                                                                   # the condenser: beside the hole, not over it (G-60)
    k.pipe([(X0 - 0.15, 2.4, 0.02), (X0 - 0.15, 2.4, 3.66)], 0.075, SHEET, RED, seg=12)
    k.pipe([(X0 - 0.15, 2.7, 0.02), (X0 - 0.15, 2.7, 3.66)], 0.045, SHEET, ZINC, seg=10)
    k.box((X0 - 0.17, -2.2, 1.48), (0.30, 0.68, 0.88), STEEL, GREY, bevel=0.012)
    k.box((X0 - 0.24, cy, 1.88), (0.42, 0.92, 0.62), STEEL, ZINC, bevel=0.015)
    if near:
        x = X0 - 0.325
        k.box((x, -2.2, 1.48), (0.014, 0.62, 0.82), STEEL, GREY, bevel=0.004)
        k.box((X0 - 0.17, -2.2, 1.95), (0.38, 0.78, 0.03), STEEL, GREY, rot=(0, -0.10, 0))
        for y in (-2.38, -2.02):
            k.pipe([(X0 - 0.10, y, 1.96), (X0 - 0.10, y, 3.50)], 0.016, tint=ZINC, seg=6)
        for y in (2.4, 2.7):
            for z in (0.7, 2.1, 3.3):
                pr = 0.075 if y < 2.5 else 0.045
                k.pipe([(X0 - 0.15, y, z - 0.02), (X0 - 0.15, y, z + 0.02)], pr + 0.012, tint=GREY, seg=12, caps=True)
        for y in (cy - 0.36, cy + 0.36):                                                              # brackets of the condenser
            k.box((X0 - 0.25, y, 1.55), (0.48, 0.04, 0.04), STEEL, FRAME)
            k.box((X0 - 0.21, y, 1.37), (0.50, 0.03, 0.03), STEEL, FRAME, rot=(0, 0.72, 0))
        k.pipe([(X0 - 0.20, cy + 0.50, 1.75), (X0 - 0.12, cy + 0.62, 1.75), (X0 - 0.04, cy + 0.68, 1.90), (X0 - 0.04, cy + 0.68, 2.32)], 0.022, tint=DARK, seg=6)
    if d0:
        x = X0 - 0.334
        k.poly([(x, -2.2, 1.80), (x, -2.09, 1.62), (x, -2.31, 1.62)], DADO, YELLOW, (-1, 0, 0))
        k.box((x, -2.2, 1.40), (0.006, 0.26, 0.16), STEEL, DARK)
        for i in range(5):
            k.box((x - 0.004, -2.2, 1.14 + i * 0.03), (0.018, 0.36, 0.006), STEEL, ZINC, rot=(0, 0.6, 0))
        for z in (1.22, 1.74):
            k.pipe([(X0 - 0.328, -1.885, z - 0.04), (X0 - 0.328, -1.885, z + 0.04)], 0.010, tint=GREY, seg=6, caps=True)
        k.box((x - 0.012, -2.46, 1.48), (0.02, 0.03, 0.10), STEEL, ZINC)
        gx = X0 - 0.456
        for rr in (0.07, 0.14, 0.21, 0.26):
            n = 10 if rr < 0.1 else 16
            k.pipe([(gx, cy - 0.14 + rr * math.cos(2 * math.pi * a / n), 1.88 + rr * math.sin(2 * math.pi * a / n)) for a in range(n)], 0.004, tint=DARK, seg=3, closed=True)
        for a in range(4):
            c_, s_ = math.cos(a * math.pi / 4) * 0.27, math.sin(a * math.pi / 4) * 0.27
            k.pipe([(gx, cy - 0.14 - c_, 1.88 - s_), (gx, cy - 0.14 + c_, 1.88 + s_)], 0.004, tint=DARK, seg=3)
        P = [(X0 - 0.4515, cy - 0.14 + 0.26 * math.cos(2 * math.pi * a / 20), 1.88 + 0.26 * math.sin(2 * math.pi * a / 20)) for a in range(20)]
        k.poly(P, STEEL, (0.03, 0.03, 0.03), (-1, 0, 0))
        for i in range(7):
            k.box((X0 - 0.453, cy + 0.32, 1.66 + i * 0.07), (0.008, 0.16, 0.02), STEEL, DARK)


def front(k):
    d0, near = k.L == 0, k.L < 2
    fx = X1 - T / 2
    for s in (-1, 1):
        k.box((fx + 0.04, s * 1.24, 1.35), (0.36, 0.16, 2.70), STEEL, FRAME, bevel=0.012, skip="z")
        if near:
            k.box((fx + 0.225, s * 1.24, 1.35), (0.014, 0.10, 2.60), STEEL, GREY, skip="xz")
            for i in range(7 if d0 else 0):
                k.bolt((fx + 0.232, s * 1.24, 0.25 + i * 0.38), (1, 0, 0), 0.013)
            for z in (0.45, 1.35, 2.25):                                                    # hinge eyes of the gate that is long gone
                k.pipe([(X1 + 0.12, s * 1.15, z - 0.06), (X1 + 0.12, s * 1.15, z + 0.06)], 0.024, tint=GREY, seg=8, caps=True)
        k.box((X1 + 0.68, s * 1.56, 2.44), (1.38, 0.06, 0.06), STEEL, FRAME, rot=(0, -0.58, 0))
        k.box((X1 + 0.78, s * 1.56, 2.845), (1.66, 0.06, 0.07), STEEL, FRAME, rot=(0, 0.17, 0))
        if near:
            k.box((X1 + 0.012, s * 1.56, 2.55), (0.024, 0.14, 0.95), STEEL, FRAME)
            for z in ((2.15, 2.55, 2.93) if d0 else ()):
                k.bolt((X1 + 0.024, s * 1.56 + 0.04, z), (1, 0, 0), 0.013)
        # lamp beside the door: base, glass, cage
        y = s * 1.86
        k.box((X1 + 0.035, y, 2.36), (0.07, 0.19, 0.30), STEEL, FRAME, bevel=0.012)
        k.pipe([(X1 + 0.13, y, 2.25), (X1 + 0.13, y, 2.45)], 0.052, GLOW, W1, seg=10, caps=True)
        if near:
            for z in (2.235, 2.465):
                k.pipe([(X1 + 0.13, y, z - 0.014), (X1 + 0.13, y, z + 0.014)], 0.068, tint=FRAME, seg=12, caps=True)
                k.box((X1 + 0.075, y, z), (0.10, 0.05, 0.02), STEEL, FRAME)
            for a in range(6 if d0 else 0):
                c_, s_ = 0.062 * math.cos(a * math.pi / 3), 0.062 * math.sin(a * math.pi / 3)
                k.pipe([(X1 + 0.13 + c_, y + s_, 2.24), (X1 + 0.13 + c_, y + s_, 2.46)], 0.004, tint=ZINC, seg=3)
            k.pipe([(X1 + 0.02, y, 2.51), (X1 + 0.02, y, 3.30)], 0.011, tint=ZINC, seg=6)
    k.box((fx + 0.04, 0, 2.73), (0.38, 2.72, 0.18), STEEL, FRAME, bevel=0.012)
    # canopy: the waves run with the water
    ux, a = V((0, 1, 0)), 0.17
    uy = V((-math.cos(a), 0, math.sin(a)))
    n = V((math.sin(a), 0, math.cos(a)))
    c = V((X1 + 0.80, 0, 2.925))
    for i in range(4):
        y0 = -1.84 + i * 0.92
        k.corrugated(c + uy * -0.90 + V((0, y0 - 0.02, 0)) + n * (0.003 * (i % 2)), ux, uy, n, 0.96, 1.72, 7, 0.015, (ORANGE, ORANGE, ZINC, ORANGE)[i], seg=6)
        for q in ((0.25, 1.45) if d0 else ()):
            for w in (0.14, 0.82):
                k.bolt(c + uy * (-0.90 + q) + V((0, y0 - 0.02 + w, 0)) + n * 0.017, n, 0.013, ZINC, 5)
    if near:
        for q in (-0.80, 0.0, 0.72):
            p = c + uy * q - n * 0.045
            k.box(p, (0.05, 3.66, 0.045), STEEL, FRAME, rot=(0, a, 0))
        k.box((X1 + 0.012, 0, 3.10), (0.024, 3.72, 0.10), STEEL, FRAME)
    # the sign
    sx, z = X1 + 0.105, 3.72
    k.box((sx, 0, z), (0.11, 3.40, 0.70), STEEL, RED, bevel=0.012)
    k.box((sx + 0.058, 0, z), (0.012, 3.24, 0.56), STEEL, CREAM, bevel=0.003)
    k.text("KOĞUŞ", 0.43, (sx + 0.064, 0, z), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.022 if near else 0.002, STEEL, lin("#5A1F18", 1.0), 0.004)
    if near:
        for s in (-1, 1):
            for q in (-0.285, 0.285):
                k.bolt((sx + 0.055, s * 1.655, z + q), (1, 0, 0), 0.014)
            y = s * 0.95                                                                 # bent lamps over the sign
            k.pipe([(X1, y, 4.16), (X1 + 0.12, y, 4.24), (X1 + 0.34, y, 4.26), (X1 + 0.44, y, 4.19)], 0.012, tint=FRAME, seg=6)
            k.pipe([(X1 + 0.43, y, 4.22), (X1 + 0.46, y, 4.16), (X1 + 0.485, y, 4.10)], 0.030, tint=GREEN, seg=12, r2=0.11)
            k.pipe([(X1 + 0.46, y, 4.15), (X1 + 0.484, y, 4.098)], 0.028, GLOW, W1, seg=8, r2=0.10, caps=True)


def build(lod):
    k = Kit(lod)
    for part in (walls, floors, cell_fronts, services, roofs, outside, front):
        n = k.tris()
        part(k)
        print("[G47]   %-12s %6d" % (part.__name__, k.tris() - n))
    return k


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for lod in (0, 1, 2, 3):
        build(lod).export(os.path.join(OUT, "SM_Dorm_Cellblock.fbx") if lod == 0 else os.path.join(OUT, "LOD", "SM_Dorm_Cellblock_LOD%d.fbx" % lod))
        if "blend" in sys.argv and lod in (0, 3):
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.environ["DORM_PREVIEW"], "cellblock_%d.blend" % lod))

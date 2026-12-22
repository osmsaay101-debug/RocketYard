"""
Finds of the diggable mine (G-52), first half: snare drum, trumpet, megaphone, the dig gauge with its needle, the iron-bound chest closed and open.

No texture per model: colour and shade sit in the vertices (attribute Col: RGB linear base colour, A = open to the light), M_CaveFind in Unreal
(import_cave_finds_a_g52.py) adds scratches and soil from UV0, which is laid on from the sides, 1 UV = 30 cm. Slot M_Find_Timber is the timber
picture of the mine (swatches of build_cave_props_g43.py), tinted by the vertices.

Everything below is written in centimetres, X = front, Z up; Unreal gets (x, -y, z).
  blender --background --factory-startup --python Tools/Blender/build_cave_finds_a_g52.py -- [drum horn megaphone gauge needle chest] [show <folder>]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import build_cave_props_g43 as g43  # noqa: E402
from mathutils import Matrix, Vector, noise  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

PI, sin, cos = math.pi, math.sin, math.cos
OUT = os.path.join(g43.kit.ROOT, "SourceArt", "Art", "CaveFinds")
T, Rot = Matrix.Translation, Matrix.Rotation
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
WOOD, DARK, PLANK, IRON, RUST = g43.WOOD, g43.DARK, g43.PLANK, g43.IRON, g43.RUST
PAINT, METAL, MATTE, TIMBER = "M_Find_Paint", "M_Find_Metal", "M_Find_Matte", "M_Find_Timber"
CHROME, BRASS, GOLD, COPPER, SOIL = (0.70, 0.71, 0.72), (0.80, 0.47, 0.13), (1.0, 0.60, 0.13), (0.62, 0.27, 0.13), (0.15, 0.080, 0.038)
BLACK, STEEL = (0.022, 0.021, 0.022), (0.30, 0.29, 0.28)


def turn(axis, up=None):
    """Matrix that takes +Z to axis and +X as near to up as it goes"""
    z = Vector(axis).normalized()
    x = Vector(up) if up is not None else (Z if abs(z.z) < 0.9 else X)
    x = (x - z * x.dot(z)).normalized()
    return Matrix((x, z.cross(x), z)).transposed().to_4x4()


def bow(points, n):
    """Smooth path through the points"""
    P, out = [Vector(p) for p in points], []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for k in range(n):
            t = k / n
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [P[-1]]


def thin(P, tol, dist=None):
    """Leaves points out that lie nearer than tol to the line between the others: which ones stay"""
    if tol <= 0 or len(P) < 3:
        return list(range(len(P)))
    V, keep = [Vector(p[:3] if len(p) > 2 else (p[0], p[1], 0)) for p in P], {0, len(P) - 1}

    def cut(a, b):
        ab, worst, at = V[b] - V[a], tol, None
        for i in range(a + 1, b):
            t = max(0.0, min(1.0, (V[i] - V[a]).dot(ab) / max(ab.length_squared, 1e-9)))
            d = (V[a] + ab * t - V[i]).length
            if d > worst:
                worst, at = d, i
        if at is not None:
            keep.add(at)
            cut(a, at)
            cut(at, b)
    far = max(range(len(V)), key=lambda i: (V[i] - V[0]).length)
    if 0 < far < len(V) - 1:
        keep.add(far)
        cut(0, far)
        cut(far, len(V) - 1)
    else:
        cut(0, len(V) - 1)
    return sorted(keep)


def light(fn):
    def run(self, *a, **k):
        old, self.light = self.light, True
        r = fn(self, *a, **k)
        self.light = old
        return r
    return run


class Model:
    """LOD 0, 1, 2: the same lines with fewer sides (n), straightened paths and profiles (tol) and without the small parts"""

    def __init__(self, name, lod=0, seed=1, tol=(0.0, 0.12, 0.40), keep=(1.0, 0.55, 0.30)):
        self.name, self.lod, self.tol, self.keep = name, lod, tol[lod], keep[lod]
        self.bm, self.slots, self.rng = bmesh.new(), [], random.Random(seed)
        self.uv, self.col = self.bm.loops.layers.uv.new("UVMap"), self.bm.loops.layers.float_color.new("Col")
        self.small = self.bm.faces.layers.int.new("small")
        self.frame, self.off = Matrix(), (0.0, 0.0)
        self.bare, self.light = False, False                                          # bare: no shade falls on it, light: it throws none

    def n(self, k, least=5):
        return k if self.lod == 0 else max(least, int(round(k * self.keep)))

    def u(self, a, b):
        return self.rng.uniform(a, b)

    def slot(self, name):
        if name not in self.slots:
            self.slots.append(name)
        return self.slots.index(name)

    def tone(self, col, p, ring, amount=0.10):
        c = col(p, ring) if callable(col) else col[ring] if isinstance(col, list) else col
        q = p * 0.23 + Vector(self.off + (0,)) * 9
        k = 1.0 + amount * (noise.noise(q) + 0.6 * noise.noise(q * 3.1))
        return tuple(max(0.0, x * k) for x in c)

    def face(self, vs, slot, col, ring=0, rings=None, smooth=True, uvs=None):
        if len({v.index if v.index >= 0 else id(v) for v in vs}) < 3 or len(set(vs)) < len(vs):
            return None
        f = self.bm.faces.new(vs)
        f.material_index, f.smooth, f[self.small] = self.slot(slot), smooth, int(self.light)
        f.normal_update()
        a = max(range(3), key=lambda i: abs(f.normal[i]))
        for i, l in enumerate(f.loops):
            p = l.vert.co
            l[self.uv].uv = uvs[i] if uvs else ((p[(a + 1) % 3]) / 30.0 + self.off[0], p[(a + 2) % 3] / 30.0 + self.off[1])
            l[self.col] = (*self.tone(col, p, rings[i] if rings else ring), 2.0 if self.bare else 1.0)
        return f

    def part(self):
        self.off = (self.u(0, 1), self.u(0, 1))

    def skin(self, rings, slot, col, caps=(False, False), loop=False, open_=False, smooth=True):
        """rings: lists of points, counter-clockwise seen from the end they grow to; a ring of one point is a tip"""
        self.part()
        V = [[self.bm.verts.new(self.frame @ Vector(p)) for p in r] for r in rings]
        n = max(len(r) for r in rings)
        for i in range(len(V) if loop else len(V) - 1):
            j = (i + 1) % len(V)
            a, b = V[i], V[j]
            for k in range(n - 1 if open_ else n):
                m = (k + 1) % n
                if len(a) == 1 and len(b) == 1:
                    continue
                if len(a) == 1:
                    self.face((a[0], b[m], b[k]), slot, col, rings=(i, j, j), smooth=smooth)
                elif len(b) == 1:
                    self.face((a[k], a[m], b[0]), slot, col, rings=(i, i, j), smooth=smooth)
                else:
                    self.face((a[k], a[m], b[m], b[k]), slot, col, rings=(i, i, j, j), smooth=smooth)
        if caps[0]:
            self.face(V[0][::-1], slot, col, 0, smooth=smooth)
        if caps[1]:
            self.face(V[-1], slot, col, len(V) - 1, smooth=smooth)
        return V

    def turned(self, prof, at, axis, segs, slot, col, up=None, loop=False, squash=1.0, phase=0.0, least=5, smooth=True):
        """Round part. prof: (radius, along the axis), up on the outside, down on the inside"""
        i = thin(prof, self.tol * (0.5 if loop else 1.0))
        if loop and len(i) < 3:
            i = list(range(0, len(prof), max(1, len(prof) // 3)))[:3]
        if isinstance(col, list):
            col = [col[k] for k in i]
        prof, n = [prof[k] for k in i], self.n(segs, least)
        q = T(at) @ turn(axis, up)
        rows = [[q @ Vector((0, 0, z))] if r < 1e-4 else [q @ Vector((r * cos(2 * PI * k / n + phase), r * squash * sin(2 * PI * k / n + phase), z)) for k in range(n)] for r, z in prof]
        return self.skin(rows, slot, col, loop=loop, smooth=smooth)

    def tube(self, pts, r, segs, slot, col, caps=(True, True), closed=False, wide=None, side=None, least=4):
        """Round pipe, or with wide (and side = the direction of its breadth) a flat strap; r may be a list"""
        P = [Vector(p) for p in pts]
        i = thin(P, self.tol) if not closed else list(range(0, len(P), 1 if self.lod == 0 else 2))
        P, R = [P[k] for k in i], [r[k] for k in i] if isinstance(r, list) else [r] * len(i)
        n, rows, up, N = self.n(segs, least), [], None, len(P)
        for k, p in enumerate(P):
            d0, d1 = (p - P[k - 1]) if k or closed else (P[1] - p), (P[(k + 1) % N] - p) if k < N - 1 or closed else (p - P[k - 1])
            d = (d0.normalized() + d1.normalized()).normalized()
            up = (Vector(side) if side is not None else (d.orthogonal() if up is None else up))
            up = (up - d * up.dot(d)).normalized()
            s = d.cross(up)
            g = 1.0 / max(0.6, d.dot(d1.normalized()))
            if wide:
                w = wide / 2
                rows.append([p + up * a + s * b * g for a, b in ((-w, -R[k]), (w, -R[k]), (w, R[k]), (-w, R[k]))])
            else:
                rows.append([p + (up * cos(2 * PI * m / n) + s * sin(2 * PI * m / n)) * R[k] for m in range(n)])
        return self.skin(rows, slot, col, caps=(False, False) if closed else caps, loop=closed)

    def box(self, size, at, slot, col, bev=0.0, m=None, back=False, taper=1.0):
        """bev: broken edges (only near); taper: size of the top against the bottom"""
        b = bmesh.new()
        bmesh.ops.create_cube(b, size=1)
        for v in b.verts:
            k = taper if v.co.z > 0 else 1.0
            v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2]))
        if back:                                                                       # the side towards -Z is never seen
            bmesh.ops.delete(b, geom=[f for f in b.faces if f.normal.z < -0.9], context="FACES_ONLY")
        if bev and self.lod == 0:
            bmesh.ops.bevel(b, geom=[e for e in b.edges if not e.is_boundary], offset=bev, segments=1, affect="EDGES")
        self.put(b, T(at) @ (m or Matrix()), slot, col)

    def put(self, b, m, slot, col, smooth=True):
        self.part()
        new = {v: self.bm.verts.new(self.frame @ m @ v.co) for v in b.verts}
        for f in b.faces:
            self.face([new[v] for v in f.verts], slot, col, smooth=smooth)
        b.free()

    def ball(self, r, at, slot, col, segs=10, rows=6, scale=(1, 1, 1), axis=Z, half=False):
        a = PI / 2 if half else PI
        self.frame, keep = self.frame @ T(at) @ turn(axis) @ Matrix.Diagonal((*scale, 1)), self.frame
        k = self.n(rows, 2)
        self.turned([(r * sin(a * (1 - i / k)) if 0 < i < k or half and i == 0 else 0.0, r * cos(a * (1 - i / k))) for i in range(k + 1)], (0, 0, 0), Z, segs, slot, col, up=X, least=4)
        self.frame = keep

    @light
    def rivet(self, at, axis, r, slot, col, high=0.6, segs=6, till=1):
        """Head without a back"""
        if self.lod < till:
            s = segs if self.lod == 0 else 4
            q = T(at) @ turn(axis)
            ring = lambda a, z: [q @ Vector((a * cos(2 * PI * k / s), a * sin(2 * PI * k / s), z)) for k in range(s)]
            self.skin([ring(r, 0), ring(r * 0.72, r * high * 0.75), [q @ Vector((0, 0, r * high))]] if self.lod == 0 and r > 0.45 else [ring(r, 0), [q @ Vector((0, 0, r * high))]], slot, col)

    @light
    def clod(self, at, axis, r, high=0.55, till=2):
        """Soil that stuck"""
        if self.lod >= till:
            return
        n, q, s = (8, 6)[self.lod], T(at) @ turn(axis), self.u(0, 99)
        rows = []
        for a, z in ((1.0, -0.12), (0.86, 0.52), (0.45, 0.92)):
            row = []
            for k in range(n):
                t = 2 * PI * (k + 0.5 * (z > 0.5)) / n
                g = 1 + 0.42 * noise.noise((cos(t) * 1.3 + s, sin(t) * 1.3, z * 2))
                row.append(q @ Vector((a * r * g * cos(t), a * r * g * sin(t), z * r * high * (1 + 0.35 * noise.noise((k * 1.7 + s, z, 3))))))
            rows.append(row)
        self.skin(rows + [[q @ Vector((0, 0, r * high))]], MATTE, lambda p, i: tuple(c * (1.0 + 0.45 * noise.noise(p * 0.9)) for c in SOIL))

    def board(self, p0, p1, w, h, sw, up=Z, n=3, c=0.5, tint=(1, 1, 1), rough=0.0, caps=(True, True), dens=None, w1=None, skip=()):
        """Sawn piece out of the timber picture, grain along it; n: rows of points along it (the shade needs them), c: broken edges"""
        self.part()
        a, b, sw = Vector(p0), Vector(p1), self.rng.choice(sw)
        d, long = (b - a).normalized(), (b - a).length
        s = Vector(up).cross(d).normalized()
        u = d.cross(s)
        n, c = max(2, n if self.lod == 0 else 2), 0.0 if self.lod == 2 else c
        rows, seed = [], self.u(0, 99)
        for i in range(n):
            t = i / (n - 1)
            x, y = (w + ((w1 or w) - w) * t) / 2, h / 2
            q = [(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)] if c else [(-x, -y), (x, -y), (x, y), (-x, y)]
            rows.append([a.lerp(b, t) + s * (e + rough * noise.noise((t * 3 + seed, j, 0))) + u * (f + rough * noise.noise((t * 3, j + seed, 7))) for j, (e, f) in enumerate(q)])
        V = [[self.bm.verts.new(self.frame @ p) for p in r] for r in rows]
        k, flip = min(dens or 4.6, (sw.long - 4) / long), self.rng.random() < 0.5      # points of the picture per centimetre
        a0 = self.u(2, sw.long - 2 - k * long)
        A = [a0 + k * long * (1 - i / (n - 1) if flip else i / (n - 1)) for i in range(n)]
        m = len(rows[0])
        for j in range(m):
            if j in skip:
                continue
            e = (j + 1) % m
            wide = min((rows[0][e] - rows[0][j]).length * k, sw.wide - 4)
            q0 = self.u(2, sw.wide - 2 - wide)
            for i in range(n - 1):
                self.face((V[i][j], V[i][e], V[i + 1][e], V[i + 1][j]), TIMBER, tint, uvs=[sw.uv(A[i], q0), sw.uv(A[i], q0 + wide), sw.uv(A[i + 1], q0 + wide), sw.uv(A[i + 1], q0)])
        for end, on in ((0, caps[0]), (-1, caps[1])):
            if on:
                g = min(k, (sw.wide - 4) / max(w, h))
                uv = [sw.uv(2 + g * ((p - rows[end][0]).dot(u) + 0.01), 2 + g * ((p - rows[end][0]).dot(s) + (c or 0.01))) for p in rows[end]]
                vs = V[end]
                self.face(vs[::-1] if end == 0 else vs, TIMBER, tuple(0.62 * x for x in tint), uvs=uv[::-1] if end == 0 else uv)

    @light
    def band(self, path, side, w, h, sw=IRON, tint=(1, 1, 1), caps=True):
        """Flat iron bent along a path, side = the direction of its breadth"""
        self.part()
        P, sw = [Vector(p) for p in path], self.rng.choice(sw)
        P = [P[i] for i in thin(P, self.tol)]
        s, rows, run = Vector(side).normalized(), [], [0.0]
        for i, p in enumerate(P):
            d0, d1 = (p - P[i - 1]).normalized() if i else (P[1] - p).normalized(), (P[i + 1] - p).normalized() if i < len(P) - 1 else (p - P[i - 1]).normalized()
            d = (d0 + d1).normalized()
            u = d.cross(s)
            g = h / max(0.5, d.dot(d1))
            rows.append([p - s * w / 2, p + s * w / 2, p + s * w / 2 + u * g, p - s * w / 2 + u * g])
            run.append(run[-1] + (P[i + 1] - p).length if i < len(P) - 1 else 0)
        V = [[self.bm.verts.new(self.frame @ p) for p in r] for r in rows]
        k = min(4.6, (sw.long - 4) / run[len(P) - 1], (sw.wide - 4) / w)
        a0, b0 = self.u(2, sw.long - 2 - k * run[len(P) - 1]), self.u(2, sw.wide - 2 - k * w)
        for i in range(len(P) - 1):
            for j, q0, q1 in ((0, 0, w), (1, 0, h), (2, w, 0), (3, h, 0)):
                e = (j + 1) % 4
                self.face((V[i][j], V[i][e], V[i + 1][e], V[i + 1][j]), TIMBER, tint, smooth=True, uvs=[sw.uv(a0 + k * run[m], b0 + k * q) for m, q in ((i, q0), (i, q1), (i + 1, q1), (i + 1, q0))])
        if caps:
            for vs in (V[0][::-1], V[-1]):
                self.face(vs, TIMBER, tint, uvs=[sw.uv(a0 + x, b0 + y) for x, y in ((0, 0), (0, k * w), (k * h, k * w), (k * h, 0))])

    # -- out ------------------------------------------------------------------------------------------------------------
    def shade(self, me, far, floor):
        """How open each corner is, by rays; written into the alpha of the vertex colour"""
        small = me.attributes["small"].data
        tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons if not small[p.index].value])
        rays, gold = [], PI * (3 - 5 ** 0.5)
        for i in range(44):
            r = math.sqrt((i + 0.5) / 44)
            rays.append(Vector((r * cos(i * gold), r * sin(i * gold), math.sqrt(1 - r * r))))
        data, normals, seen = me.color_attributes["Col"].data, me.corner_normals, {}
        for li, l in enumerate(me.loops):
            n = normals[li].vector
            key = (l.vertex_index, round(n.x, 1), round(n.y, 1), round(n.z, 1))
            if key not in seen:
                p, q, hit = me.vertices[l.vertex_index].co + n * 0.06, turn(n).to_3x3(), 0.0
                for r in rays:
                    d = q @ r
                    h = tree.ray_cast(p, d, far)
                    t = h[3] if h[0] is not None else far
                    if floor and d.z < -1e-3:
                        t = min(t, max(0.0, p.z) / -d.z * 1.6)
                    hit += max(0.0, 1.0 - t / far) ** 1.2
                seen[key] = min(1.0, max(0.0, 1.10 - 1.12 * hit / len(rays)))
            c = data[li].color
            data[li].color = (c[0], c[1], c[2], 1.0 if c[3] > 1.5 else seen[key])

    def out(self, limit, far=7.0, floor=False, hull=None):
        bm, angle = self.bm, (40, 58, 75)[self.lod]
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(angle):
                e.smooth = False
        g43.inside_out(bm, self.name)
        name = self.name + ("_LOD%d" % self.lod if self.lod else "")
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        for s in self.slots:
            me.materials.append(look(s))
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        w = ob.modifiers.new("W", "WEIGHTED_NORMAL")
        w.keep_sharp, w.weight = True, 60
        bpy.ops.object.modifier_apply(modifier="W")
        self.shade(me, far, floor)
        me.attributes.remove(me.attributes["small"])
        me.transform(Matrix.Scale(0.01, 4))
        me.color_attributes.active_color = me.color_attributes["Col"]
        if hull and not self.lod:
            h = bmesh.new()
            for p in hull:
                h.verts.new(Vector(p) * 0.01)
            r = bmesh.ops.convex_hull(h, input=h.verts)
            bmesh.ops.delete(h, geom=[v for v in h.verts if not v.link_faces], context="VERTS")
            hm = bpy.data.meshes.new("UCX_" + name + "_00")
            h.to_mesh(hm)
            ho = bpy.data.objects.new("UCX_" + name + "_00", hm)
            bpy.context.scene.collection.objects.link(ho)
            ho.select_set(True)
        os.makedirs(OUT, exist_ok=True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", colors_type="SRGB", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        if hull and not self.lod:
            bpy.data.objects.remove(ho)
        lo, hi = [min(v.co[i] for v in me.vertices) * 100 for i in range(3)], [max(v.co[i] for v in me.vertices) * 100 for i in range(3)]
        n = sum(len(p.vertices) - 2 for p in me.polygons)
        print("[G52A] %s: %d tris%s, slots %s, Unreal cm x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (
            name, n, "  <-- MORE THAN %d" % limit if n > limit else "", self.slots, lo[0], hi[0], -hi[1], -lo[1], lo[2], hi[2]))
        ob.hide_render = True
        return ob


def look(name):
    """Preview only"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = {PAINT: 0.32, METAL: 0.28}.get(name, 0.8)
    b.inputs["Metallic"].default_value = 1.0 if name == METAL else 0.0
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "Col"

    def times(x, y):
        k = nt.nodes.new("ShaderNodeMix")
        k.data_type, k.blend_type = "RGBA", "MULTIPLY"
        k.inputs[0].default_value = 1.0
        i = [q for q in k.inputs if q.type == "RGBA"]
        nt.links.new(x, i[0])
        nt.links.new(y, i[1])
        return next(q for q in k.outputs if q.type == "RGBA")
    c = times(a.outputs[0], a.outputs[1])
    if name == TIMBER:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(g43.PICS["M_Mine_Timber"] + "_BC.png", check_existing=True)
        c = times(c, t.outputs[0])
    nt.links.new(c, b.inputs["Base Color"])
    return m


# -- snare drum ----------------------------------------------------------------------------------------------------------
def drum(lod):
    p = Model("SM_Find_Drum", lod, 3)
    R, S = 17.2, 44
    red = lambda q, i: (0.44, 0.012, 0.014) if noise.noise(q * 0.35) > -0.42 else (0.30, 0.012, 0.012)
    p.turned([(R, 2.0), (R, 6.4), (R, 10.6), (R, 15.0), (R, 19.6)], (0, 0, 0), Z, S, PAINT, red, up=X, least=12)
    for z in (6.4, 14.8):                                                              # beads of the shell
        p.turned([(R - 0.1, z - 0.55), (R + 0.32, z - 0.25), (R + 0.32, z + 0.25), (R - 0.1, z + 0.55)], (0, 0, 0), Z, S, METAL, CHROME, up=X, least=12)
    hoop = [(16.75, 1.9), (17.35, 1.9), (17.6, 2.3), (17.6, 3.0), (18.75, 3.15), (18.95, 3.45), (18.75, 3.75), (17.75, 3.9), (17.7, 5.3), (17.35, 5.55), (16.95, 5.3), (16.85, 3.6)]
    p.turned([(r, z + 16.2) for r, z in hoop], (0, 0, 0), Z, S, METAL, CHROME, up=X, loop=True, least=12)
    p.turned([(r, 5.55 - z) for r, z in hoop][::-1], (0, 0, 0), Z, S, METAL, CHROME, up=X, loop=True, least=12)
    used = [(0.42, 0.37, 0.29), (0.50, 0.45, 0.36), (0.66, 0.61, 0.51), (0.70, 0.65, 0.55), (0.62, 0.57, 0.47), (0.44, 0.40, 0.32)]
    p.turned([(17.3, 19.4), (16.85, 20.25), (13.6, 20.4), (9.5, 20.4), (5.5, 20.4), (0, 20.4)], (0, 0, 0), Z, S, MATTE, used[::-1], up=X, least=12)
    p.turned([(0, 1.7), (9.0, 1.7), (17.0, 1.7)], (0, 0, 0), Z, S, MATTE, (0.55, 0.50, 0.42), up=X, least=12)
    for i in range(8):                                                                 # lugs with their rods
        a = 2 * PI * (i + 0.5) / 8
        c, s = Vector((cos(a), sin(a), 0)), Vector((-sin(a), cos(a), 0))
        q = Matrix((c, s, Z)).transposed().to_4x4()
        if lod < 2:
            p.box((1.6, 2.0, 7.2), c * (R + 0.75) + Z * 10.7, METAL, CHROME, 0.55, q)
            p.tube([c * 18.35 + Z * 2.0, c * 18.35 + Z * 19.6], 0.27, 5, METAL, CHROME, caps=(False, False), least=3)
        else:
            p.box((1.6, 2.0, 15.0), c * (R + 0.75) + Z * 10.7, METAL, CHROME, 0, q)
        for z, k in ((18.7, 1), (2.9, -1)):
            if lod == 0:
                p.box((1.7, 2.1, 0.9), c * 18.55 + Z * z, METAL, CHROME, 0.22, q)
                p.turned([(0.62, 0.0), (0.62, 0.5), (0.42, 0.62), (0.42, 1.5), (0.0, 1.6)], c * 18.35 + Z * (z + 0.45 * k), (0, 0, k), 6, METAL, CHROME)
    if lod < 2:                                                                        # snare wires, held by two clips
        for i in range(10 if lod == 0 else 4):
            y = (i - 4.5) * 0.52 if lod == 0 else (i - 1.5) * 1.4
            p.tube([(-15.6, y, 1.35), (15.6, y, 1.35)], 0.16 if lod == 0 else 0.3, 3, METAL, STEEL, caps=(False, False), least=3)
        for x in (-15.4, 15.4):
            p.box((1.9, 5.8, 0.5), (x, 0, 1.3), METAL, BRASS, 0.12)
        p.box((1.5, 3.2, 5.2), (0, -R - 0.7, 10.6), METAL, CHROME, 0.3)                # strainer with its lever
        p.box((0.7, 1.5, 6.4), (0, -R - 1.9, 11.6), METAL, CHROME, 0.25, Rot(0.22, 4, "X"))
        p.turned([(0.8, 0), (0.8, 0.9), (0, 1.1)], (0, -R - 1.4, 8.6), (0, -1, 0), 8, METAL, BRASS)
    a = 0.02                                                                           # plate of the maker, with the air hole
    q = Vector((cos(a), sin(a), 0))
    p.turned([(1.9, 0), (1.9, 0.22), (1.6, 0.36), (0.6, 0.36), (0.5, 0.12), (0, 0.1)], q * (R - 0.05) + Z * 10.7, q, 14, METAL, [BRASS] * 4 + [BLACK] * 2, up=Z, squash=0.66)
    oak = lambda q, i: (0.50, 0.29, 0.12) if noise.noise(q * 0.6) > -0.3 else (0.36, 0.19, 0.075)
    for a, b in (((-18.6, -6.8, 22.2), (13.0, 5.2, 21.0)), ((11.2, -14.9, 22.25), (2.2, 18.0, 22.25))):
        a, b = Vector(a), Vector(b)
        p.turned([(0, 0), (0.55, 0.05), (0.72, 0.4), (0.74, 8), (0.74, 18), (0.70, 24), (0.42, 31.4), (0.36, 32.0), (0.55, 32.6), (0.58, 33.3), (0.36, 34.0), (0, 34.1)], a, b - a, 9, MATTE, oak)
    # carrying strap: from two lugs, hanging loose round the front
    web, pts = (0.055, 0.036, 0.026), []
    for i in range(15):
        t = i / 14
        a, d = math.radians(-70 + 78 * t), (2 * t - 1) ** 2
        pts.append((cos(a) * (20.4 + 1.5 * (1 - d)), sin(a) * (20.4 + 1.5 * (1 - d)), 3.2 + 13.6 * d ** 0.8 + 1.2 * t))
    side = lambda t: (0, 0, 1)
    p.tube(pts, 0.17, 4, MATTE, web, wide=2.8, side=side(0))
    for a, z in ((-70, 17.6), (8, 18.6)):
        c = Vector((cos(math.radians(a)), sin(math.radians(a)), 0))
        s = Z.cross(c)
        if lod < 2:
            p.tube([c * 20.2 + Z * (z - 0.4) + s * (1.3 * cos(t)) + Z * (1.3 * sin(t)) for t in [2 * PI * k / 10 for k in range(10)]], 0.2, 4, METAL, BRASS, closed=True)
    if lod == 0:
        q = Vector(pts[4])
        c = Vector((q.x, q.y, 0)).normalized()
        s = Z.cross(c)
        p.tube([q + c * 0.25 + s * a + Z * b for a, b in ((-1.1, -1.8), (1.1, -1.8), (1.1, 1.8), (-1.1, 1.8))], 0.2, 4, METAL, BRASS, closed=True)
    for a, r, z, k, h in ((205, 15.6, 20.35, 2.1, 0.5), (235, 14.2, 20.35, 1.2, 0.5), (150, 16.0, 20.35, 1.6, 0.6), (60, 15.4, 20.35, 1.9, 0.45), (72, 13.0, 20.35, 0.9, 0.6), (300, 7.0, 20.35, 0.8, 0.6)):
        p.clod((r * cos(math.radians(a)), r * sin(math.radians(a)), z), Z, k, h)
    for a, z, k in ((40, 5.9, 1.9), (128, 5.8, 2.4), (170, 15.2, 1.5), (215, 6.0, 2.0), (95, 14.9, 1.2)):
        c = Vector((cos(math.radians(a)), sin(math.radians(a)), 0))
        p.clod(c * (R + 0.1) + Z * z, c + Z * 0.4, k, 0.5)
    ring = lambda r, z: [(r * cos(2 * PI * k / 12), r * sin(2 * PI * k / 12), z) for k in range(12)]
    return p.out((7000, 2600, 900)[lod], 6.0, hull=ring(18.6, 0) + ring(18.6, 22.4))


# -- trumpet -------------------------------------------------------------------------------------------------------------
def horn(lod):
    p = Model("SM_Find_Horn", lod, 5, tol=(0.0, 0.10, 0.32))
    K = 50.9
    p.frame = T((0.8, 0, 5.35)) @ Matrix(((0, 0, K, 0), (0, -K, 0, 0), (K, 0, 0, 0), (0, 0, 0, 1)))      # bell (+Z of the drawing) to +X, valves (+X) up
    p.tol /= K
    br, si = lambda q, i: tuple(c * (1 + 0.10 * noise.noise(q * 0.5)) for c in BRASS), CHROME
    prof = [(.0145, -.16), (.0148, -.06), (.0152, .05), (.017, .14), (.021, .22), (.028, .29), (.040, .35), (.060, .40), (.088, .437), (.120, .458), (.142, .466), (.148, .4665), (.1525, .464), (.154, .469), (.150, .475), (.146, .474)]
    inner = [(r - .004, z + .006) for r, z in prof[10:3:-1]]
    p.turned(prof + inner, (.062, 0, 0), Z, 40, METAL, br, least=10)
    p.turned([(.0275, .305), (.024, .312), (0, .320)], (.062, 0, 0), Z, 14, MATTE, SOIL)                # soil deep in the bell
    arc = lambda z0, s, y0, y1: [(.062 * cos(t), y0 + (y1 - y0) * k / 10, z0 + s * .062 * sin(t)) for k, t in enumerate(PI * i / 10 for i in range(11))]
    S = 10
    p.tube(arc(-.16, -1, 0, 0) + [(-.062, 0, .02)], .0145, S, METAL, br, least=5)
    p.tube([(.062, .040, -.40)] + arc(.25, 1, .040, .040) + [(-.062, .040, .08)], .0125, S, METAL, br, least=5)
    for x in (-.062, .062):
        p.tube([(x, .040, .12), (x, .040, .245)], .0165, S, METAL, si, least=5)
    if lod < 2:
        for x, y, z in ((.062, .040, .10), (-.062, .040, .10), (.062, .040, -.10), (.062, 0, -.12), (-.062, 0, -.12), (.062, .04, .25), (-.062, .04, .25), (.062, 0, -.158), (-.062, 0, -.158)):
            p.turned([(.0140, -.010), (.0190, -.007), (.0190, .007), (.0140, .010)], (x, y, z), Z, S, METAL, si)
    p.turned([(.0125, -.36), (.0135, -.42), (.012, -.45), (.017, -.47), (.028, -.488), (.031, -.50), (.029, -.507), (.022, -.505), (.012, -.48), (0, -.47)][::-1], (.062, .040, 0), Z, 14, METAL, si, least=6)
    for i in range(3):
        z, y = -.045 + i * .060, .018
        p.turned([(0, -.108), (.010, -.107), (.012, -.103), (.026, -.100), (.0285, -.095), (.0285, -.084), (.0245, -.081), (.0245, .084), (.0285, .087), (.0285, .108), (.022, .115), (.011, .119), (.007, .121), (.007, .156),
                  (.0195, .158), (.0215, .163), (.0205, .169), (.0165, .170)], (0, y, z), X, 16, METAL, [br(Vector((i, k, 0)), 0) if 6 < k < 8 else (si if k > 11 or k < 7 else BRASS) for k in range(18)], least=6)
        p.turned([(.0165, .1695), (.012, .1725), (0, .1735)], (0, y, z), X, 12, PAINT, (0.72, 0.68, 0.60))
        if lod == 0:
            for x in (-.060, .062):
                p.turned([(.0243, -.005), (.0268, -.003), (.0268, .003), (.0243, .005)], (x, y, z), X, 16, METAL, si)
        L, x = (.10, .06, .13)[i], (.02, -.012, -.030)[i]
        e = y + .055 + L * .25
        lo = [(x, y + .02, z), (x, e, z)] + [(x - .018 + .018 * cos(t), e + .018 * sin(t), z) for t in [PI * q / 6 for q in range(1, 6)]] + [(x - .036, e, z), (x - .036, y + .02, z)]
        p.tube(lo, .0095, 7, METAL, br, caps=(False, False), least=4)
        if lod == 0:
            for q in (x, x - .036):
                p.turned([(.0093, -.006), (.0120, -.004), (.0120, .004), (.0093, .006)], (q, e - .012, z), Y, 7, METAL, si)
            p.ball(.006, (x - .018, e + .027, z), METAL, si, 6, 4)
    if lod < 2:
        p.tube([(.062, 0, .12), (.062, .040, .12)], .0045, 5, METAL, si)
        p.tube([(.062, 0, -.12), (-.062, 0, -.12)], .0045, 5, METAL, si)
        p.tube([(-.062, 0, -.02), (-.062, .040, .10)], .0045, 5, METAL, si)
        p.tube(bow([(.075, .045, .10), (.103, .05, .104), (.112, .05, .122), (.102, .05, .142), (.086, .05, .147)], 3), .0045, 5, METAL, si)       # hook for the little finger
        p.tube([(-.030, .062 + .018 * cos(t) - .02, .19 + .022 * sin(t)) for t in [2 * PI * k / 12 for k in range(12)]], .0042, 5, METAL, si, closed=True)
        p.box((.007, .008, .05), (-.082, .040, .27), METAL, si, .002, Rot(0.25, 4, "Y"))                                                  # water key
        p.ball(.0085, (-.080, .040, .298), METAL, si, 6, 4)
    p.frame, p.tol = Matrix(), p.tol * K                                                # soil: on the bows, between the valves, on the lip of the bell
    for at, ax, r in (((-7.6, 0.2, 9.1), Z, 0.9), ((13.2, -2.0, 9.7), Z, 0.9), ((23.6, 5.2, 13.6), (-0.6, 0.5, 0.8), 1.3), ((22.8, -4.4, 3.2), (-0.7, -0.5, -0.3), 1.5), ((0.4, -0.9, 9.8), Z, 0.8), ((3.4, -0.9, 9.8), Z, 0.7), ((-9.2, 0, 1.7), (-1, 0, 0.3), 1.0)):
        p.clod(at, ax, r, 0.55, 1)
    for a, r in ((-70, 1.7), (-112, 1.3), (-90, 1.5), (-40, 1.0)):
        a = math.radians(a)
        p.clod((23.2, 4.7 * cos(a), 8.5 + 4.7 * sin(a)), (0.75, -cos(a), -sin(a)), r * 0.8, 0.6)
    return p.out((7000, 2600, 900)[lod], 4.0)


# -- megaphone -----------------------------------------------------------------------------------------------------------
def megaphone(lod):
    p = Model("SM_Find_Megaphone", lod, 7)
    H = 14.0
    white, red, dark = (0.66, 0.62, 0.54), (0.46, 0.016, 0.014), (0.05, 0.048, 0.046)
    A = Vector((0, 0, H))
    old = lambda c: (lambda q, i: tuple(x * (0.72 if noise.noise(q * 0.42) < -0.33 else 1.0) for x in c))
    outer = [(4.9, 1.6), (4.95, 3.2), (5.5, 6.0), (6.5, 9.0), (7.9, 12.0), (9.3, 14.6), (10.25, 16.3)]
    inner = [(9.9, 16.4), (8.9, 14.4), (7.4, 11.4), (6.0, 8.4), (5.1, 5.6), (4.8, 4.2), (0, 4.0)]
    p.turned(outer, A, X, 40, PAINT, old(white), least=12)
    p.turned(inner, A, X, 40, PAINT, [tuple(c * k for c in white) for k in (1, 0.9, 0.7, 0.5, 0.35, 0.2, 0.1)], least=12)
    p.turned([(10.1, 15.9), (10.75, 16.1), (11.0, 16.8), (10.75, 17.5), (10.1, 17.6), (9.75, 17.0), (9.8, 16.2)], A, X, 40, PAINT, old(red), loop=True, least=12)
    p.turned([(3.6, 4.2), (3.5, 8.0), (3.0, 11.0), (2.2, 12.6), (1.1, 13.4), (0, 13.6)], A, X, 18, PAINT, white, least=7)               # the sound turns round in here
    if lod < 2:
        for a in (90, 210, 330):
            d = Vector((0, cos(math.radians(a)), sin(math.radians(a))))
            p.box((5.6, 0.35, 2.8), A + X * 9.0 + d * 4.0, PAINT, white, 0.1, Matrix((X, d.cross(X), d)).transposed().to_4x4())
    p.turned([(0, -13.4), (4.4, -13.4), (5.1, -13.0), (5.35, -12.2), (5.35, -7.6), (5.35, -3.0), (5.35, 0.8), (5.0, 1.5), (4.7, 1.7)], A, X, 32, PAINT, old(red), least=10)
    p.turned([(5.3, 0.6), (5.65, 0.8), (5.65, 1.9), (5.2, 2.2), (4.8, 2.2)], A, X, 32, METAL, CHROME, least=10)
    if lod < 2:
        for x in (-11.6, -1.4):
            p.turned([(5.3, x - 0.45), (5.55, x - 0.3), (5.55, x + 0.3), (5.3, x + 0.45)], A, X, 32, PAINT, white, least=10)
    # microphone: ring and a dome of wire
    p.turned([(3.7, -13.2), (3.9, -13.9), (3.5, -15.0), (3.1, -15.3)][::-1], A, X, 20, MATTE, dark, least=8)
    p.turned([(3.2, -15.1), (2.9, -16.2), (1.8, -17.1), (0, -17.45)][::-1], A, X, 20, METAL, [(0.10, 0.10, 0.10), (0.17, 0.17, 0.17), (0.24, 0.24, 0.24), (0.12, 0.12, 0.12)], least=8)
    if lod == 0:
        for k in range(8):
            a = PI * k / 8
            p.tube([A + Vector((-15.2 - 2.35 * sin(t) ** 0.8, 3.25 * cos(t) * cos(a), 3.25 * cos(t) * sin(a))) for t in [PI * j / 6 for j in range(7)]], 0.10, 3, METAL, STEEL, caps=(False, False))
    # lid of the batteries, bent round the back, with latch, screw and ribs
    n = (8, 4, 2)[lod]
    ring = lambda x, r, a0, a1: [A + Vector((x, -r * cos(math.radians(a0 + (a1 - a0) * k / n)), r * sin(math.radians(a0 + (a1 - a0) * k / n)))) for k in range(n + 1)]
    if lod < 2:
        rows = [ring(-10.6, 5.2, 42, 138), ring(-10.5, 5.65, 43, 137), ring(-6.5, 5.7, 43, 137), ring(-2.6, 5.65, 43, 137), ring(-2.5, 5.2, 42, 138)]
        p.skin([r[::-1] for r in rows], PAINT, lambda q, i: tuple(0.72 * c for c in red), open_=True)
        for s in (-1, 1):
            a = math.radians(90 + s * 47)
            p.tube([A + Vector((x, -5.5 * cos(a), 5.5 * sin(a))) for x in (-10.5, -2.6)], 0.22, 4, PAINT, red)
        p.box((1.3, 2.6, 0.7), A + Vector((-3.4, 0, 5.8)), PAINT, BLACK, 0.2)
        for k in range(4 if lod == 0 else 0):
            p.box((0.4, 3.4, 0.4), A + Vector((-9.4 + k * 1.1, 0, 5.75)), PAINT, tuple(0.8 * c for c in red), 0.12)
    for y, z in ((-1.9, 5.35), (1.9, 5.35)):
        p.rivet(A + Vector((-4.0, y, z)), (0, y * 0.35, 1), 0.42, METAL, STEEL, 0.4)
    # volume wheel on the left, siren button on the right
    p.turned([(1.5, 0), (1.5, 0.9), (1.25, 1.2), (0, 1.2)], A + Vector((-7.5, 5.15, 0.6)), Y, 12, MATTE, BLACK)
    if lod < 2:
        p.box((0.3, 1.5, 0.25), A + Vector((-7.5, 6.42, 0.6)), PAINT, white, 0, Rot(PI / 2, 4, "X") @ Rot(0.6, 4, "Z"))
        p.turned([(1.1, 0), (1.1, 0.5), (0.75, 0.55), (0.75, 1.0), (0.6, 1.15), (0, 1.2)], A + Vector((-7.5, -5.15, 0.6)), (0, -1, 0), 10, METAL, [STEEL] * 3 + [(0.6, 0.02, 0.02)] * 3)
    # grip with grooves for the fingers, trigger with its bow
    rows, m = [], p.n(14, 6)
    for i in range(p.n(15, 5)):
        t = i / (p.n(15, 5) - 1)
        c, g = Vector((-4.6 - 1.7 * t, 0, 9.4 - 9.0 * t)), (0.24 * cos(t * 2 * PI * 3.6) if lod == 0 else 0.0)
        a, b = 2.15 + 0.35 * t + (0.35 if i < 1 else 0) + (0.3 if t > 0.94 else 0), 1.55 + 0.1 * t + (0.3 if i < 1 else 0) + (0.25 if t > 0.94 else 0)
        rows.append([c + Vector(((a + (g if cos(2 * PI * k / m) > 0.2 else 0)) * cos(2 * PI * k / m), -b * sin(2 * PI * k / m), 0)) for k in range(m)])
    p.skin(rows, MATTE, (0.040, 0.038, 0.037), caps=(False, True))
    p.box((7.4, 3.6, 1.6), (-4.4, 0, 9.3), PAINT, red, 0.4)
    p.tube(bow([(-2.1, 0, 8.9), (-1.35, 0, 7.6), (-1.5, 0, 6.3), (-1.0, 0, 5.4)], 2 if lod == 0 else 1), 0.42, 4, PAINT, (0.62, 0.30, 0.02), wide=1.5, side=Y)
    if lod < 2:
        p.tube(bow([(-1.0, 0, 9.0), (0.9, 0, 8.2), (1.0, 0, 5.6), (-0.6, 0, 4.2), (-3.0, 0, 4.0)], 3), 0.16, 4, PAINT, red, wide=1.3, side=Y)
    # hand strap from the back of the body to the foot of the grip
    pts = bow([(-12.0, 0, 8.9), (-12.9, 0.2, 7.2), (-13.6, 0.9, 4.0), (-12.4, 1.5, 1.2), (-9.6, 0.9, 0.35), (-7.4, 0.1, 0.9)], 4 if lod == 0 else 2)
    p.tube(pts, 0.16, 4, MATTE, (0.42, 0.035, 0.022), wide=1.9, side=Y)
    if lod == 0:
        p.tube([(-12.0 + 0.9 * cos(t), 0, 9.0 + 0.9 * sin(t)) for t in [2 * PI * k / 10 for k in range(10)]], 0.18, 4, METAL, CHROME, closed=True)
        p.box((1.0, 2.5, 1.0), pts[9], METAL, CHROME, 0.2, Rot(0.3, 4, "Y"))
    for at, ax, r, h in (((12.6, 3.0, 22.0), (-0.5, 0.35, 0.85), 1.7, 0.4), ((9.8, 1.2, 20.6), (-0.5, 0.1, 0.9), 1.0, 0.5), ((3.2, -2.0, 18.7), (0.2, -0.4, 0.9), 1.3, 0.5), ((-12.6, 2.6, 18.2), (-0.4, 0.4, 0.8), 1.2, 0.5),
                         ((14.2, -2.0, 5.9), (-0.4, 0.1, 1), 2.3, 0.45), ((13.0, 1.8, 6.8), (-0.4, 0, 1), 1.8, 0.5), ((14.8, 1.0, 5.2), (-0.4, 0, 1), 1.4, 0.6), ((-6.2, -1.7, 3.0), (0, -1, 0.2), 1.0, 0.4)):
        p.clod(at, ax, r, h)
    return p.out((7000, 2600, 900)[lod], 6.0)


# -- dig gauge -----------------------------------------------------------------------------------------------------------
AXLE, SWEEP, START = Vector((9.0, 0.0, 150.0)), 240.0, -120.0


def on_dial(value, r, x=0.0):
    """Place on the dial: 0 lower left, clockwise for one who stands in front of it (his right is +Y here, -Y in Unreal)"""
    a = math.radians(START + SWEEP * value / 100.0)
    return AXLE + Vector((x, r * sin(a), r * cos(a)))


def toilet(p, at, k):
    """The golden toilet, small, looking to +X"""
    p.frame, keep = p.frame @ T(at) @ Matrix.Scale(k, 4), p.frame
    p.box((2.2, 5.0, 4.2), (-2.6, 0, 2.6), METAL, GOLD, 0.45)
    p.box((2.7, 5.6, 0.8), (-2.6, 0, 5.0), METAL, GOLD, 0.25)
    egg = lambda s, z, dx=0.0: [((3.1 if cos(t) > 0 else 2.2) * s * cos(t) + dx, 2.35 * s * sin(t), z) for t in [2 * PI * i / p.n(18, 8) for i in range(p.n(18, 8))]]
    p.skin([egg(0.66, -4.6, -0.6), egg(0.62, -3.9, -0.6), egg(0.52, -2.8, -0.5), egg(0.78, -1.2, 0), egg(1.02, -0.3, 0.5), egg(1.08, 0.2, 0.5), egg(1.02, 0.7, 0.5), egg(0.72, 0.75, 0.5), egg(0.62, 0.1, 0.5), egg(0.30, -0.9, 0.3)], METAL, GOLD, caps=(False, True))
    lid = [[Vector((-1.35 + b, y, 3.3 + z)) for y, z in [(2.3 * s * cos(t), 2.75 * s * sin(t)) for t in [2 * PI * i / p.n(16, 8) for i in range(p.n(16, 8))]]] for s, b in ((1.0, 0.0), (1.02, 0.35), (0.9, 0.62))]
    p.skin(lid, METAL, GOLD, caps=(False, True))
    p.frame = keep


def gauge(lod):
    p = Model("SM_DigGauge", lod, 11, tol=(0.0, 0.35, 1.1))
    wood, iron = (0.92, 0.86, 0.78), (0.80, 0.76, 0.72)
    # stand: two feet on the floor, sill, two posts with a cross beam, struts to the front and the back
    for s in (-1, 1):
        p.board((-31, s * 31, 5.5), (31, s * 31, 5.5), 12, 11, WOOD, n=5, c=1.1, tint=wood, rough=0.9)
        p.board((-9.5, s * 30.5, 10.5), (-9.5, s * 30.5, 171), 10.5, 10.5, WOOD, up=X, n=9, c=1.0, tint=wood, rough=0.7)
        for x, z in ((25, 48), (-28, 52)):
            p.board((x, s * 30.8, 9), (-9.5 + (4 if x > 0 else -4), s * 30.8, z), 7, 6.5, WOOD, up=Y, n=3, c=0.7, tint=wood, rough=0.5)
    p.board((-9.5, -36, 14.5), (-9.5, 36, 14.5), 9, 8, DARK, n=5, c=0.8, tint=wood, rough=0.6)
    p.board((-10, -40, 100), (-10, 40, 100), 9, 12, WOOD, n=5, c=1.0, tint=wood, rough=0.8)
    p.board((-10, -38, 164), (-10, 38, 164), 8, 9, WOOD, n=5, c=0.9, tint=wood, rough=0.7)
    # iron: straps round the joints, shoes, bolts
    for s in (-1, 1):
        for z in (100, 164):
            w = 7.0 if z == 100 else 5.5
            p.band([(-16.5, s * 30.5 - s * 5.9, z), (-3.4, s * 30.5 - s * 5.9, z), (-3.4, s * 30.5 + s * 5.9, z), (-16.5, s * 30.5 + s * 5.9, z)][::s], Z * -1, w, 0.8, IRON, iron)
            for y in (-2.6, 2.6):
                p.rivet((-2.7, s * 30.5 + y, z), X, 1.15, METAL, STEEL, 0.75, 6, 2)
        p.band([(-31.8, s * 31, 0.2), (-31.8, s * 31, 11.6), (-22, s * 31, 11.6)], Y, 9, 0.7, IRON, iron)
        p.band([(22, s * 31, 11.6), (31.8, s * 31, 11.6), (31.8, s * 31, 0.2)], Y, 9, 0.7, IRON, iron)
        for x in (-26, 26):
            p.rivet((x, s * 31, 12.2), Z, 1.2, METAL, STEEL, 0.75, 6, 2)
        p.band([(-9.5, s * 36.0, 12), (-9.5, s * 36.0, 40)], X * s, 6.0, 0.7, IRON, iron)
        for z in (17, 26, 35):
            p.rivet((-9.5, s * 36.7, z), Y * s, 1.0, METAL, STEEL, 0.7, 6, 1)
    # housing of the dial
    S = 56
    p.turned([(0, -4.4), (30, -4.4), (36.5, -4.2), (38.4, -3.0), (38.8, -0.5), (38.8, 6.6), (40.3, 7.2), (41.0, 8.6), (40.6, 10.6), (39.2, 11.8), (37.4, 11.7), (36.3, 10.6), (35.9, 9.0), (35.7, 8.9)], (0, 0, AXLE.z), X, S, METAL,
             [(0.20, 0.17, 0.14)] * 4 + [tuple(c * 0.8 for c in BRASS)] * 2 + [BRASS] * 8, up=Z, least=18)
    for k in range(12 if lod == 0 else 0):
        a = 2 * PI * k / 12
        p.rivet((-4.35, 33.5 * sin(a), AXLE.z + 33.5 * cos(a)), -X, 1.2, METAL, STEEL, 0.7)
    p.bare = True
    cream = [(0.52, 0.43, 0.28), (0.70, 0.61, 0.43), (0.74, 0.65, 0.47), (0.72, 0.63, 0.45), (0.66, 0.57, 0.40)]
    p.turned([(35.8, 9.0), (33.0, 9.0), (22.0, 9.0), (10.0, 9.0), (0, 9.0)], (0, 0, AXLE.z), X, S, PAINT, cream, up=Z, least=18)
    p.bare = False
    for k in range(16):
        a = 2 * PI * (k + 0.5) / 16
        if min(abs(math.degrees(a) - b) for b in (0, 360, 72, 120)) > 11:
            p.rivet((11.55, 39.0 * sin(a), AXLE.z + 39.0 * cos(a)), X, 1.0, METAL, BRASS, 0.7)
    for y, z in ((-24, 164), (24, 164), (-30.5, 139), (30.5, 139)):                                  # what holds it to the posts
        p.box((4.0, 5.5, 7.0), (-4.4, y, z), METAL, STEEL, 0.5)

    def band(v0, v1, r0, r1, x, col, step):
        n = max(1, int(round((v1 - v0) / step)))
        rows = [[on_dial(v0 + (v1 - v0) * i / n, r0, x), on_dial(v0 + (v1 - v0) * i / n, r1, x)] for i in range(n + 1)]
        p.skin(rows[::-1], PAINT, col, open_=True)
    p.bare = p.light = True
    st = (10 / 3.0, 5.0, 10.0)[lod]
    for v0, v1, col in ((0, 50, (0.125, 0.052, 0.020)), (50, 80, (0.78, 0.19, 0.012)), (80, 100, (0.92, 0.58, 0.035))):
        band(v0, v1, 23.0, 31.0, 0.30, col, st)
    if lod < 2:
        for r in (22.5, 31.0):
            band(0, 100, r, r + 0.55, 0.32, BLACK, st)

    def tick(v, r0, r1, w, col, x=0.36, high=0.5):
        a, b = on_dial(v, r0, x), on_dial(v, r1, x)
        d = (b - a).normalized()
        p.box((w, (b - a).length, high * 2), (a + b) / 2, PAINT, col, 0.0, Matrix((d.cross(X), d, X)).transposed().to_4x4(), back=True)
    for v in (0, 10, 20, 30, 40, 60, 70):
        tick(v, 28.2, 34.4, 1.0, BLACK)
    for v in (50, 80, 85, 90, 95, 100):
        tick(v, 21.0 if v in (50, 80, 100) else 23.6, 35.0, 1.9 if v in (50, 80, 100) else 1.5, BLACK, high=0.6)
    if lod == 0:
        for v in range(5, 80, 10):
            tick(v, 31.4, 33.4, 0.55, BLACK, high=0.35)
        for v in (-4.0, 104.0):
            p.rivet(on_dial(v, 26, 0), X, 1.0, METAL, BRASS, 2.0)
    p.bare = p.light = False
    # three medals on the rim: what waits at 50, 80 and 100
    for v, back in ((50, (0.085, 0.045, 0.022)), (80, (0.030, 0.012, 0.085)), (100, (0.012, 0.050, 0.030))):
        at = on_dial(v, 41.2)
        at.x = 0
        p.turned([(0, 2.0), (6.0, 2.2), (7.6, 4.0), (8.7, 11.2), (9.0, 12.6), (8.6, 13.9), (7.9, 13.9), (7.4, 12.9)], at, X, 26, METAL, BRASS, up=Z, least=10)
        p.turned([(7.5, 12.8), (0, 12.8)], at, X, 26, PAINT, back, up=Z, least=10)
        keep, p.frame = p.frame, T(at + X * 12.8) @ Matrix.Scale(1.25, 4)
        at, p.bare = Vector(), True
        if v == 50:                                                                   # a stone, hewn flat all round
            b = bmesh.new()
            bmesh.ops.create_icosphere(b, subdivisions=2 if lod == 0 else 1, radius=1)
            r = random.Random(8)
            cuts = [(Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized(), r.uniform(0.60, 0.80)) for _ in range(11)]
            for q in b.verts:
                d = q.co.normalized()
                q.co = d * min([1.0] + [w / d.dot(n) for n, w in cuts if d.dot(n) > 0.05])
            p.put(b, T(at + X * 0.4) @ Matrix.Diagonal((3.2, 5.2, 4.5, 1)), PAINT, lambda q, i: tuple(c * (1 + 0.5 * noise.noise(q * 0.5)) for c in (0.33, 0.31, 0.29)), smooth=False)
        elif v == 80:                                                                 # a tuft of crystals
            for y, z, a, r, h, c in ((0.1, -3.6, 0.05, 1.75, 8.6, (0.05, 0.62, 0.80)), (-1.8, -3.4, -0.52, 1.25, 6.2, (0.10, 0.36, 0.85)), (1.9, -3.4, 0.55, 1.35, 6.4, (0.03, 0.50, 0.78)), (3.0, -3.3, 1.0, 0.85, 4.0, (0.16, 0.75, 0.85)), (-3.0, -3.3, -1.0, 0.85, 3.8, (0.05, 0.55, 0.85))):
                d = Vector((0.16, sin(a), cos(a)))
                p.turned([(r * 0.7, 0), (r, h * 0.35), (r * 0.94, h * 0.72), (0, h)], at + Vector((1.2 if h > 5 else 1.9, y, z)), d, 6, PAINT, [tuple(q * 0.35 for q in c), c, c, tuple(min(1, q * 1.2 + 0.25) for q in c)], up=X, least=6, smooth=False)
        else:
            toilet(p, at + Vector((1.9, 0, 0.1)), 0.92)
        p.frame, p.bare = keep, False
    # the pipe that brings the pressure: out of the floor, valve with a red wheel, union nut under the dial
    pipe = [(2.5, 0, 0.0), (2.5, 0, 104.0), (2.5, 0, 112.5)]
    p.tube([Vector(pipe[0]).lerp(Vector(pipe[2]), i / 6) for i in range(7)] if lod == 0 else pipe[::2], 2.5, 12, METAL, COPPER, caps=(False, False), least=6)
    for z in (0.0, 58.0, 107.0):
        p.turned([(2.4, z), (6.4 if z == 0 else 4.1, z), (6.4 if z == 0 else 4.1, z + (1.8 if z == 0 else 4.4)), (2.4, z + (2.6 if z == 0 else 5.2))], (2.5, 0, 0), Z, 12 if z == 0 else 6, METAL, tuple(c * 0.8 for c in BRASS))
    p.box((4.4, 11.5, 5.0), (-2.6, 0, 100), METAL, STEEL, 0.5)                          # clamp on the cross beam
    p.band([(-4.6, -3.4, 101), (5.6, -3.4, 101), (5.6, 3.4, 101), (-4.6, 3.4, 101)], Z * -1, 3.6, 0.6, IRON, iron)
    p.ball(5.0, (2.5, 0, 74), METAL, tuple(c * 0.8 for c in BRASS), 12, 6, (1, 1, 1.15))
    p.tube([(2.5, 0, 74), (13.0, 0, 74)], 1.5, 8, METAL, BRASS, least=5)
    p.turned([(2.3, 6.6), (2.7, 7.0), (2.7, 9.0), (2.2, 9.6)], (2.5, 0, 74), X, 6, METAL, BRASS)
    red = (0.45, 0.018, 0.014)
    p.tube([(13.4, 7.2 * cos(t), 74 + 7.2 * sin(t)) for t in [2 * PI * k / 20 for k in range(20)]], 0.95, 6, PAINT, red, closed=True, least=4)
    for k in range(4 if lod < 2 else 2):
        a = PI / 4 + PI / 2 * k
        p.tube([(13.0, 0.6 * cos(a), 74 + 0.6 * sin(a)), (13.4, 6.8 * cos(a), 74 + 6.8 * sin(a))], [1.0, 0.7], 5, PAINT, red, caps=(False, False), least=4)
    p.turned([(1.9, 11.8), (1.9, 14.0), (1.2, 14.6), (0, 14.8)], (0, 0, 74), X, 8, METAL, BRASS)
    if lod < 2:                                                                         # thin line with a coil to the side of the housing
        line = [(3.5, 3.2, 64), (4, 9, 64), (4, 15, 66)] + [(3.0 + 3.4 * cos(t), 17 + 0.55 * t, 71 + 3.4 * sin(t)) for t in [2 * PI * k / 8 - PI / 2 for k in range(0, 17)]] + [(3, 27, 74), (3, 29, 84), (3, 27, 104), (3, 23, 116), (3, 21, 120)]
        p.tube(line, 0.65, 6, METAL, COPPER, least=4)
    return p.out((8000, 3000, 1100)[lod], 16.0, True)


def needle(lod):
    p = Model("SM_DigGauge_Needle", lod, 12, tol=(0.0, 0.1, 0.3))
    a = math.radians(START)
    d, s = Vector((0, sin(a), cos(a))), None
    s = X.cross(d)                                                                      # to the left of the needle, seen from the front
    red = (0.62, 0.014, 0.010)
    rows = []
    for t, w, h in ((-10.5, 1.5, 0.35), (-6.0, 1.15, 0.45), (0.0, 1.9, 0.8), (12.0, 1.45, 0.7), (25.5, 0.95, 0.5), (26.0, 1.9, 0.5), (31.0, 0.12, 0.25)):
        c = d * t + X * 2.0
        rows.append([c - s * w - X * 0.35, c + s * w - X * 0.35, c + s * w + X * 0.05, c + X * h, c - s * w + X * 0.05])
    p.skin(rows, PAINT, red, caps=(True, True))
    if lod < 2:                                                                         # crescent as a counterweight
        q = [(-13.6 + 3.4 * cos(t), 3.4 * sin(t)) for t in [math.radians(-140 + 280 * k / 12) for k in range(13)]]
        p.tube([d * x + s * y + X * 2.0 for x, y in q], 0.62, 5, PAINT, red, least=4)
    p.turned([(1.2, -0.2), (1.2, 1.4), (3.4, 1.5), (3.5, 2.6), (3.0, 3.3), (1.7, 3.5), (1.5, 4.1), (0.8, 4.5), (0, 4.6)], (0, 0, 0), X, 16, METAL, BRASS, up=Z, least=7)
    return p.out((800, 320, 140)[lod], 4.0)


# -- chest ---------------------------------------------------------------------------------------------------------------
def coin(p, at, axis):
    p.turned([(2.0, 0), (2.05, 0.3), (0, 0.32)], at, axis, 9, METAL, GOLD, least=6)


def chest(lod, open_):
    p = Model("SM_CaveChest_" + ("Open" if open_ else "Closed"), lod, 21, tol=(0.0, 0.5, 1.6))
    W, D, B, Hh = 45.6, 25.9, 4.0, 38.0                                                  # half width, half depth, floor, rim of the box
    old, iron, th = (0.80, 0.70, 0.60), (0.66, 0.62, 0.60), 2.6
    tone = lambda: tuple(c * p.u(0.82, 1.10) for c in old)
    hb = (Hh - B) / 3
    for i in range(3):
        z = B + hb * (i + 0.5)
        for s in (-1, 1):
            p.board((s * (D - th / 2), -W, z), (s * (D - th / 2), W, z), th, hb - 0.25, WOOD, n=4, c=0.45, tint=tone(), rough=0.30)
            p.board((-D + th, s * (W - th / 2), z), (D - th, s * (W - th / 2), z), th, hb - 0.25, WOOD, n=3, c=0.45, tint=tone(), rough=0.30)
    nb = 4
    for i in range(nb if open_ else 0):
        w = 2 * (D - th) / nb
        p.board((-D + th + w * (i + 0.5), -W + th, B + 1.2), (-D + th + w * (i + 0.5), W - th, B + 1.2), w - 0.2, 2.0, DARK, n=3, c=0.3, tint=tone(), rough=0.2)
    if not open_:
        p.board((0, -W + 1, B + 1.0), (0, W - 1, B + 1.0), 2 * D - 2, 2, DARK, n=2, c=0, skip=(1, 2, 3), caps=(False, False))
    for s in (-1, 1):                                                                    # skids
        p.board((-D + 0.5, s * 35, 2.0), (D - 0.5, s * 35, 2.0), 7.5, 4.0, DARK, n=3, c=0.7, tint=old, rough=0.4)
    # iron of the box
    for y in (-30.0, 0.0, 30.0):
        for s in (-1, 1):
            p.band([(s * D, y, B - 0.4), (s * D, y, Hh)][::-s], Y, 5.4, 0.75, IRON, iron)
            for z in ((8, 20, 30) if y and s > 0 else (8,)):
                for e in (-1.4, 1.4):
                    p.rivet((s * (D + 0.75), y + e, z), X * s, 0.85, METAL, STEEL, 0.75, 5, 1)
    for s in (-1, 1):
        for e in (-1, 1):                                                                # corners: two legs each
            path = [(s * D, e * (W - 6.5), 0), (s * D, e * W, 0), (s * (D - 6.5), e * W, 0)]
            for z, w in ((B + 3.2, 7.2), (Hh - 3.4, 6.6)):
                q = [Vector((x, y, z)) for x, y, _ in path]
                p.band(q if s * e < 0 else q[::-1], -Z, w, 0.8, RUST, iron)
                p.rivet((s * (D + 0.8), e * (W - 3.4), z), X * s, 0.95, METAL, STEEL, 0.75, 5, 1)
                p.rivet((s * (D - 3.4), e * (W + 0.8), z), Y * e, 0.95, METAL, STEEL, 0.75, 5, 1)
    for e in (-1, 1):                                                                    # carrying rings on the ends
        p.box((13, 1.1, 5.5), (0, e * (W + 0.4), 24), METAL, (0.13, 0.12, 0.115), 0.35)
        for x in (-4.6, 4.6):
            p.turned([(1.5, 0), (1.5, 1.6), (0.9, 1.9), (0, 1.9)], (x, e * (W + 0.7), 24), Y * e, 7, METAL, STEEL)
        t = [math.radians(180 + 180 * k / 9) for k in range(10)]
        p.tube([(4.6 * cos(a), e * (W + 1.65 - 0.25 * sin(a)), 23.6 + 6.6 * sin(a)) for k, a in enumerate(t)], 0.62, 6, METAL, STEEL, least=4)
    # -- lid: staves over an arch, built closed and turned open round the hinge at the back
    hinge, keep = Vector((-D - 0.2, 0, Hh + 0.6)), p.frame
    if open_:
        p.frame = T(hinge) @ Rot(-math.radians(100), 4, "Y") @ T(-hinge)
    top, N = 20.6, 8
    arch = lambda t, r=0.0: Vector(((D - 0.1 + r) * cos(t), 0, Hh + 2.2 + (top - 3.0 + r) * sin(t)))
    for s in (-1, 1):                                                                    # frame of the lid
        p.board((s * (D - th / 2), -W, Hh + 1.4), (s * (D - th / 2), W, Hh + 1.4), th, 2.6, WOOD, n=4, c=0.4, tint=tone(), rough=0.2)
    for i in range(N):
        a, b = arch(PI * i / N), arch(PI * (i + 1) / N)
        m, d = (a + b) / 2, (b - a)
        nrm = d.cross(Y).normalized()
        nrm = nrm if nrm.z > 0 or abs(nrm.z) < 1e-3 and nrm.x * m.x > 0 else -nrm
        m = m - nrm * 1.1
        p.board(m - Y * (W - 0.15), m + Y * (W - 0.15), d.length + 0.25, 2.2, WOOD, up=nrm, n=4, c=0.4, tint=tone(), rough=0.25)
    for s in (-1, 1):                                                                    # half-round ends of three boards
        zs = [Hh + 0.4, Hh + 6.6, Hh + 12.8, Hh + 2.2 + top - 4.6]
        for z0, z1 in zip(zs, zs[1:]):
            wide = [2 * (D - 1.2) * math.sqrt(max(0.02, 1 - (max(0.0, z - Hh - 2.2) / (top - 3.6)) ** 2)) for z in (z0, z1)]
            y0, y1, tint = s * (W - th), s * (W - 0.5), tone()
            sw, m = p.rng.choice(WOOD), (5, 4, 3)[lod]
            for y, flip in ((y1, s > 0), (y0, s < 0)):
                rows = [[Vector((-wide[i] / 2 + wide[i] * k / m, y, z)) for k in range(m + 1)] for i, z in ((0, z0), (1, z1 - 0.15))]
                vs = [[p.bm.verts.new(p.frame @ v) for v in r] for r in rows]
                for k in range(m):
                    o = [(0, k), (0, k + 1), (1, k + 1), (1, k)]
                    p.face([vs[i][q] for i, q in (o[::-1] if flip else o)], TIMBER, tint, uvs=[sw.uv(4 + (rows[i][q].x + D) * 4.4, 3 + (rows[i][q].z - z0) * 4.4) for i, q in (o[::-1] if flip else o)])
    M = (10, 8, 6)[lod]
    for y in (-30.0, 0.0, 30.0):
        pts = [Vector((D, y, Hh + 0.2))] + [arch(PI * k / M, 0.05) + Y * y for k in range(M + 1)] + [Vector((-D, y, Hh + 0.2))]
        p.band(pts, -Y, 5.4, 0.75, IRON, iron)
        for k in (1, 3, 5, 7, 9):
            c = arch(PI * (k + 0.5) / 12, 0.0) + Y * y
            nrm = Vector((c.x / D ** 2, 0, (c.z - Hh - 2.2) / (top - 3) ** 2)).normalized()
            for e in (-1.4, 1.4):
                p.rivet(c + Y * e + nrm * 0.62, nrm, 0.85, METAL, STEEL, 0.75, 5, 1)
    for e in (-1, 1):
        pts = [arch(PI * k / M, 0.12) + Y * e * (W - 1.3) for k in range(M + 1)]
        p.band(pts, -Y, 3.4, 0.6, RUST, iron)
    p.band([(D, W - 0.5, Hh + 1.5), (D, -W + 0.5, Hh + 1.5)], Z, 2.4, 0.6, RUST, iron)
    # hasp
    if open_:
        p.box((0.8, 5.2, 9.5), (D + 1.0, 0, Hh - 2.0), METAL, STEEL, 0.3, Rot(-0.35, 4, "Y"))
    else:
        p.box((0.9, 5.2, 10.5), (D + 1.35, 0, Hh - 2.6), METAL, STEEL, 0.3)
    p.frame = keep
    p.box((1.0, 13.5, 13.0), (D + 0.35, 0, 26.5), METAL, tuple(c * 0.62 for c in BRASS), 0.45)   # plate of the lock
    for y in (-5.4, 5.4):
        for z in (21.3, 31.7):
            p.rivet((D + 0.85, y, z), X, 0.8, METAL, BRASS, 0.7, 6, 1)
    k = math.radians(24 if open_ else 0)                                                  # padlock, broken open in the empty chest
    lock = T((D + 2.6, 0, 27.5)) @ Rot(k, 4, "X")
    p.frame = lock
    p.box((3.0, 6.6, 6.2), (0, 0, -3.6), METAL, tuple(c * 0.85 for c in BRASS), 0.6)
    p.turned([(1.15, 0), (1.15, 0.25), (0.55, 0.3), (0.5, 0.05), (0, 0.05)], (1.5, 0, -3.6), X, 9, METAL, [BRASS] * 3 + [BLACK] * 2)
    if lod == 0:
        p.box((0.5, 0.5, 1.5), (1.52, 0, -4.6), METAL, BLACK, 0)
    y0 = 1.9
    p.tube([(0, y0, -0.6), (0, y0, 2.0)] + [(0, y0 * cos(t), 2.0 + y0 * sin(t)) for t in [PI * q / 6 for q in range(1, 6)]] + [(0, -y0, 2.0), (0, -y0, 1.0 if open_ else -0.6)], 0.55, 6, METAL, CHROME, least=4)
    p.frame = keep
    p.tube([(D + 0.6, 0, 30.6), (D + 3.1, 0, 30.6), (D + 3.1, 0, 28.6), (D + 0.6, 0, 28.6)], 0.4, 5, METAL, STEEL, least=4)
    for y in (-30.0, 30.0):                                                              # hinges
        p.tube([(-D - 0.9, y - 4.2, Hh + 0.6), (-D - 0.9, y + 4.2, Hh + 0.6)], 0.95, 7, METAL, STEEL, least=5)
    if open_:                                                                            # what the last visitor left in the corners
        f = B + 2.2
        for x, y, r in ((D - 4.6, W - 5.0, 5.2), (-D + 5.0, -W + 5.4, 6.0), (D - 5.0, -W + 5.0, 3.8), (-D + 4.2, 12, 3.0)):
            p.clod((x, y, f - 0.4), Z, r, 0.32)
        r = random.Random(5)
        for cx, cy, sx, sy, n in ((D, W, -1, -1, 7), (-D, -W, 1, 1, 8), (D, -W, -1, 1, 4)):
            for i in range(n if lod == 0 else n // 2 if lod == 1 else 0):
                u, v = r.uniform(4.6, 11.0), r.uniform(4.6, 12.0)
                h = f + max(0.0, 1.7 - 0.16 * (u + v - 9)) + (0.25 * i)  * 0.35
                p.part()
                coin(p, (cx + sx * u, cy + sy * v, h), (r.uniform(-0.45, 0.45), r.uniform(-0.45, 0.45), 1))
        if lod == 0:
            coin(p, (D - 3.0, W - 9.5, f + 1.9), (1, 0.2, 0.25))
            coin(p, (-D + 3.2, -W + 9.0, f + 1.9), (-1, 0.3, 0.3))
            coin(p, (2, 7, f + 0.05), Z)
    return p.out((5000, 2000, 800)[lod], 14.0, True)


ALL = {"drum": [drum], "horn": [horn], "megaphone": [megaphone], "gauge": [gauge], "needle": [needle], "chest": [lambda l: chest(l, False), lambda l: chest(l, True)]}
VIEWS = {"SM_Find_Drum": [(1, -0.75, 0.85), (-0.9, 0.9, 0.35), (0.6, 0.5, -0.9)], "SM_Find_Horn": [(0.75, -1, 0.45), (0.9, 0.9, 0.35), (-0.5, 1, 0.5)], "SM_Find_Megaphone": [(0.8, -1, 0.35), (-0.9, 0.9, 0.5), (1, 0.35, 0.05)],
         "SM_DigGauge": [(1, 0.0, 0.05), (0.8, -0.75, 0.15), (-0.8, 0.8, 0.2)], "SM_DigGauge_Needle": [(1, 0.2, 0.2)], "SM_CaveChest_Closed": [(1, -0.8, 0.55), (-0.9, 0.9, 0.5)], "SM_CaveChest_Open": [(1, -0.7, 0.9), (0.5, 0.9, 0.7)]}


def show(objs, folder):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    g43.kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 40, True
    sc.render.resolution_x, sc.render.resolution_y = 900, 675
    sc.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("W")
    sc.world, w.use_nodes = w, True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.30, 0.24, 0.20, 1), 0.7
    cd = bpy.data.cameras.new("C")
    cd.lens = 55
    cam = bpy.data.objects.new("C", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    lamps = []
    for e, size, col in ((60, 0.5, (1, 0.78, 0.5)), (26, 0.8, (0.75, 0.85, 1)), (30, 0.3, (1, 0.9, 0.75))):
        d = bpy.data.lights.new("L", "AREA")
        d.energy, d.size, d.color = e, size, col
        o = bpy.data.objects.new("L", d)
        sc.collection.objects.link(o)
        lamps.append((o, e))
    for ob in objs:
        base = ob.name
        views = VIEWS.get(base) or VIEWS[base[:-5]][:1]
        ob.hide_render = False
        lo, hi = [Vector([f(v.co[i] for v in ob.data.vertices) for i in range(3)]) for f in (min, max)]
        mid, r = (lo + hi) / 2, (hi - lo).length / 2
        for i, c in enumerate(views):
            c = Vector(c).normalized()
            side = Z.cross(c).normalized()
            cam.location = mid + c * r * 3.5
            cam.rotation_euler = (-c).to_track_quat("-Z", "Y").to_euler()
            for (o, e), at in zip(lamps, (c + Z * 0.9 - side * 0.8, c * 0.5 + side * 1.6 + Z * 0.3, -c + Z * 1.2 + side * 0.5)):
                o.location = mid + at * r * 3
                o.data.energy, o.data.size = e * (r * 3) ** 2 * 1.3, r
                o.rotation_euler = (mid - o.location).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(folder, "%s_%d.png" % (base, i))
            bpy.ops.render.render(write_still=True)
        ob.hide_render = True


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    want = [a for a in args if a in ALL] or list(ALL)
    lods = [int(a[3:]) for a in args if a.startswith("lod")] or [0, 1, 2]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    made = [f(l) for w in want for f in ALL[w] for l in lods]
    if "show" in args:
        show(made, args[args.index("show") + 1])

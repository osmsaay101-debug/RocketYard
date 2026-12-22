"""
Finds of the diggable mine (G-52), second half: rubber duck, garden gnome, mirror ball, bowling ball, golden toilet.

Tools, materials and rules of the vertex colours are those of build_cave_finds_a_g52.py. New here is sculpt(): a soft body is written as a distance field,
turned into a mesh, thinned out to a number of triangles and given the normals of the field, so that few triangles still look round.
The bodies are drawn in their own units (as in the concept picture) and scaled by the frame of the model. X = front, Z up; Unreal gets (x, -y, z) in cm.

  blender --background --factory-startup --python Tools/Blender/build_cave_finds_b_g52.py -- [duck gnome disco bowling toilet] [lod0 lod1 lod2] [show <folder>]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import build_cave_finds_a_g52 as A  # noqa: E402
import numpy as np  # noqa: E402
import openvdb as vdb  # noqa: E402
from build_cave_finds_a_g52 import BLACK, GOLD, MATTE, METAL, PAINT, PI, STEEL, T, Rot, X, Y, Z, bow, cos, sin, turn  # noqa: E402
from mathutils import Matrix, Vector, noise  # noqa: E402

RUBBER, MIRROR = "M_Find_Rubber", "M_Find_Mirror"
CHROME = (0.72, 0.73, 0.75)
WHITE = (0.80, 0.78, 0.72)


# -- fields --------------------------------------------------------------------------------------------------------------
def ell(X, Y, Z, c, r):
    a, b = (np.sqrt(sum(((v - m) / q ** k) ** 2 for v, m, q in zip((X, Y, Z), c, r))) for k in (1, 2))
    return a * (a - 1) / np.maximum(b, 1e-6)


def cap(X, Y, Z, a, b, ra, rb):
    a = np.array(a, float)
    d = np.array(b, float) - a
    t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1] + (Z - a[2]) * d[2]) / d.dot(d), 0, 1)
    return np.sqrt((X - a[0] - t * d[0]) ** 2 + (Y - a[1] - t * d[1]) ** 2 + (Z - a[2] - t * d[2]) ** 2) - (ra + (rb - ra) * t)


def ball(X, Y, Z, c, r):
    return np.sqrt((X - c[0]) ** 2 + (Y - c[1]) ** 2 + (Z - c[2]) ** 2) - r


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


class Find(A.Model):
    """The model of helper A with sculpted parts"""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        # soft: normals of sculpted points; clean: points that no soil sticks to; dirt: share of the shade that is kept; grain: size of the dirt
        self.soft, self.clean, self.dirt, self.grain = {}, set(), 1.0, 1.0

    def sculpt(self, field, lo, hi, h, tris, slot, col, keep=(1.0, 0.36, 0.13)):
        """tris: triangles of LOD0, keep: share of them in each LOD"""
        ax = [np.arange(lo[i], hi[i], h, dtype=np.float32) for i in range(3)]
        F = field(*np.meshgrid(*ax, indexing="ij"))
        g = vdb.FloatGrid(1.0)
        g.copyFromArray(F.astype(np.float32))
        p, t, q = g.convertToPolygons(0.0, 0.0)
        p = np.asarray(p) * h + np.array(lo)
        me = bpy.data.meshes.new("sculpt")
        me.from_pydata(p.tolist(), [], np.asarray(t).tolist() + np.asarray(q).tolist())
        me.update()
        ob = bpy.data.objects.new("sculpt", me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        want = max(24, tris * keep[self.lod])
        m = ob.modifiers.new("D", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = min(1.0, want / sum(len(f.vertices) - 2 for f in me.polygons)), True
        bpy.ops.object.modifier_apply(modifier="D")
        me = ob.data
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3).astype(np.float64)
        e = h * 0.8

        def grad(v):
            return np.stack([(field(*(v + d).T) - field(*(v - d).T)) / (2 * e) for d in np.eye(3) * e], -1)
        for _ in range(2):                                                               # back onto the surface
            n = grad(v)
            v -= n * (field(*v.T) / np.maximum((n * n).sum(-1), 0.2))[:, None].clip(-h, h)
        n = grad(v)
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
        self.part()
        rot = self.frame.to_3x3()
        new = [self.bm.verts.new(self.frame @ Vector(q)) for q in v]
        for a, b in zip(new, n):
            self.soft[a] = (rot @ Vector(b)).normalized()
        paint = (lambda p, i: col(v[i], n[i])) if callable(col) else col
        for f in me.polygons:
            i = list(f.vertices)
            if self.bm.faces.get([new[k] for k in i]) is None:
                self.face([new[k] for k in i], slot, paint, rings=i)
        bpy.data.objects.remove(ob)

    def out(self, limit, far=7.0, floor=False):
        bm, angle = self.bm, (40, 58, 75)[self.lod]
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(angle) and e.verts[0] not in self.soft:
                e.smooth = False
        A.g43.inside_out(bm, self.name)
        bm.verts.index_update()
        soft, clean = {v.index: n for v, n in self.soft.items() if v.is_valid}, {v.index for v in self.clean if v.is_valid}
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
        me = ob.data
        me.normals_split_custom_set([soft.get(l.vertex_index) or me.corner_normals[i].vector.copy() for i, l in enumerate(me.loops)])
        self.shade(me, far, floor)
        for i, c in enumerate(me.color_attributes["Col"].data):
            r, g, b, a = c.color
            c.color = (r, g, b, 1.0 if me.loops[i].vertex_index in clean else 1.0 - (1.0 - a) * self.dirt)
        if self.grain != 1.0:
            for u in me.uv_layers[0].data:
                u.uv = u.uv / self.grain
        me.transform(Matrix.Scale(0.01, 4))
        me.color_attributes.active_color = me.color_attributes["Col"]
        os.makedirs(A.OUT, exist_ok=True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(A.OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", colors_type="SRGB", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        lo, hi = ([f(v.co[i] for v in me.vertices) * 100 for i in range(3)] for f in (min, max))
        n = sum(len(p.vertices) - 2 for p in me.polygons)
        print("[G52B] %s: %d tris%s, slots %s, Unreal cm x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (
            name, n, "  <-- MORE THAN %d" % limit if n > limit else "", self.slots, lo[0], hi[0], -hi[1], -lo[1], lo[2], hi[2]))
        ob.hide_render = True
        return ob


def look(name):
    new = name not in bpy.data.materials
    m = A.look(name)
    if new:
        b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        if name == MIRROR:
            b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = 0.08, 1.0
        if name == RUBBER:
            b.inputs["Roughness"].default_value = 0.42
    return m


def times(c, k):
    return tuple(x * k for x in c)


def blend(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# -- rubber duck ---------------------------------------------------------------------------------------------------------
def duck(lod):
    p = Find("SM_Find_Duck", lod, 4)
    K, F = 41.5, -0.170                                                                  # cm in a unit, height of the flat underside
    p.frame = Matrix.Scale(K, 4) @ T((-0.005, 0, -F))
    p.tol /= K

    def body(X, Y, Z):
        d = ell(X, Y, Z, (0, 0, 0), (.30, .225, .185))
        d = smin(d, ell(X, Y, Z, (.12, 0, -.01), (.19, .19, .18)), .05)
        d = smin(d, cap(X, Y, Z, (-.22, 0, .05), (-.36, 0, .19), .10, .022), .09)
        d = smin(d, cap(X, Y, Z, (.13, 0, .12), (.14, 0, .20), .105, .10), .05)
        d = smin(d, ball(X, Y, Z, (.155, 0, .315), .158), .035)
        for y, x1, z1 in ((0, .05, .512), (.012, .085, .500), (-.012, .025, .487)):         # tuft of three feathers
            d = smin(d, cap(X, Y, Z, (.12, y, .455), (x1, y * 1.8, z1), .024, .007), .022)
        Y2 = np.abs(Y)
        w = ell(X + .35 * (Z - .03), Y2, Z, (-.06, .205, .035), (.165, .045, .095))
        for z0, x1, z1, r in ((.075, -.262, .118, .042), (.045, -.238, .066, .037), (.012, -.200, .018, .032)):   # three feathers at the end of the wing
            w = smin(w, cap(X, Y2, Z, (-.13, .213, z0), (x1, .204, z1), r, .017), .022)
        d = smin(d, w, .010)
        return smax(d, F - Z, .022)
    yellow, deep = (0.92, 0.50, 0.012), (0.80, 0.29, 0.008)

    def skin(v, n):
        c = blend(yellow, deep, 0.55 * max(0.0, -n[2]) + 1.2 * max(0.0, 0.10 - abs(math.hypot(v[0] + .05, v[2] - .03) - .17)) * (abs(v[1]) > .17))
        return blend(c, times(yellow, 0.80), 0.8 if abs(v[1]) < 0.0035 and v[2] > F + 0.03 else 0)
    p.sculpt(body, (-.45, -.32, -.25), (.40, .32, .56), .009, 3300, RUBBER, skin)

    def beak(X, Y, Z):
        u = smin(ell(X, Y, Z, (.315, 0, .295), (.095, .080, .026)), ell(X, Y, Z, (.385, 0, .312), (.035, .062, .016)), .03)
        for s in (-1, 1):
            u = smax(u, -ell(X, Y, Z, (.352, s * .024, .323), (.012, .006, .008)), .004)
        return np.minimum(u, ell(X, Y, Z, (.300, 0, .262), (.075, .062, .018)))
    p.sculpt(beak, (.18, -.12, .22), (.46, .12, .36), .0042, 900, PAINT, lambda v, n: blend((0.80, 0.115, 0.008), (0.30, 0.03, 0.004), max(0, 1 - abs(v[2] - .275) / .006) * (v[0] > .25)))
    for s in (-1, 1):
        n, c = Vector((.80, s * .50, .30)).normalized(), Vector((.155, 0, .315))
        p.ball(.036, c + n * .1465, PAINT, WHITE, 14, 5, (1, 1, .52), n, half=True)
        p.ball(.0245, c + n * .1595, PAINT, BLACK, 12, 4, (1, 1, .42), n, half=True)
        if lod < 2:
            g = (n + Vector((0, s * -.03, .085))).normalized()
            p.ball(.0078, c + g * .1690, PAINT, (0.9, 0.9, 0.88), 6, 2, (1, 1, .5), g, half=True)
    p.frame = Matrix()
    if lod == 0:                                                                         # the hole that squeaks
        p.turned([(1.35, 0.0), (1.1, -0.12), (0.9, 0.0), (0.7, 0.9), (0, 1.0)][::-1], (-2, 0, 0.16), Z, 10, RUBBER, [BLACK, BLACK, deep, deep, deep])
    return p.out((5500, 2100, 900)[lod], 6.0)


# -- garden gnome --------------------------------------------------------------------------------------------------------
def gnome(lod):
    p = Find("SM_Find_Gnome", lod, 6)
    K, F = 45.6, -0.295
    p.frame = Matrix.Scale(K, 4) @ T((-0.02, 0, -F))
    p.tol /= K
    red, blue, white, flesh = (0.52, 0.016, 0.012), (0.020, 0.085, 0.30), (0.74, 0.70, 0.61), (0.66, 0.27, 0.155)
    brown, leather, green = (0.155, 0.075, 0.035), (0.060, 0.028, 0.013), (0.075, 0.16, 0.030)

    def worn(c, k=0.35):
        """Paint of many winters: paler where it looks up"""
        pale = blend(c, (0.60, 0.55, 0.47), 0.42)
        return lambda v, n: blend(c, pale, k * max(0.0, n[2]) * (0.5 + noise.noise(Vector(v) * 9)) * 1.5)

    # base: a mossy mound with stones and a toadstool
    def mound(X, Y, Z):
        an = np.arctan2(Y, X)
        r = .285 + .012 * np.sin(an * 5 + 1) + .008 * np.sin(an * 11)
        d = np.maximum(np.sqrt(X ** 2 + (Y * .96) ** 2) - r, np.abs(Z + .262) - .034)
        d = smin(d + .012, ell(X, Y, Z, (.03, 0, -.245), (.235, .245, .050)), .03)
        for x, y, q in ((.215, .165, .045), (.265, -.05, .032), (-.20, -.17, .055), (.10, .255, .034)):
            d = smin(d, ell(X, Y, Z, (x, y, -.238), (q, q * .85, q * .75)), .008)
        return smax(d, F - Z, .006)

    def moss(v, n):
        for x, y, q in ((.215, .165, .045), (.265, -.05, .032), (-.20, -.17, .055), (.10, .255, .034)):
            if math.hypot(v[0] - x, v[1] - y) < q * 1.05 and v[2] > -.250:
                return blend((0.23, 0.22, 0.205), (0.34, 0.32, 0.29), n[2])
        return blend(times(green, 0.55), blend(green, (0.17, 0.24, 0.05), 0.5 + noise.noise(Vector(v) * 22)), n[2] * 1.2)
    p.sculpt(mound, (-.34, -.34, -.33), (.34, .34, -.15), .009, 640, MATTE, moss)
    p.frame, keep = p.frame @ T((.205, -.175, -.245)) @ Rot(0.16, 4, "X"), p.frame
    p.turned([(.022, 0), (.017, .03), (.016, .062)], (0, 0, 0), Z, 8, PAINT, white, up=X)
    cap_ = [(.014, .058), (.050, .052), (.062, .056), (.062, .064), (.050, .083), (.028, .097), (0, .102)]
    p.turned(cap_, (0, 0, 0), Z, 14, PAINT, [white, times(white, .8), red, red, red, red, red], up=X)
    if lod == 0:
        for a, r, z in ((0.3, .034, .0945), (1.8, .045, .087), (3.1, .030, .0965), (4.3, .046, .086), (5.4, .042, .0895)):
            c = Vector((r * cos(a), r * sin(a), z))
            p.ball(.0085, c, PAINT, white, 6, 2, (1, 1, .4), (c - Vector((0, 0, .03))), half=True)
    p.frame = keep

    def boots(X, Y, Z):                                                                  # turned out a little, soles below
        Y = np.abs(Y)
        x, y = X - .22 * (Y - .10), Y + .22 * X
        d = smin(ell(x, y, Z, (.120, .118, -.160), (.105, .078, .066)), cap(x, y, Z, (.0, .112, -.165), (.0, .110, -.06), .072, .076), .05)
        d = smin(d, np.sqrt((np.sqrt((x + .0) ** 2 + (y - .110) ** 2) - .074) ** 2 + (Z + .075) ** 2) - .017, .008)
        d = smax(d, -.205 - Z, .006)
        s = np.maximum(np.minimum(ell(x, y, 0 * Z, (.112, .118, 0), (.122, .088, 1)), ell(x, y, 0 * Z, (.0, .114, 0), (.085, .082, 1))), np.abs(Z + .212) - .014)
        return np.minimum(d, s)
    p.sculpt(boots, (-.12, -.25, -.24), (.28, .25, .02), .0075, 700, PAINT, lambda v, n: times(BLACK, .8) if v[2] < -.200 else blend(leather, times(leather, 2.2), max(0, n[2]) * .8))

    def coat(X, Y, Z):
        Y2 = np.abs(Y)
        d = smax(ell(X, Y, Z, (0, 0, .16), (.21, .225, .26)), -Z - .05, .01)
        d = smin(d, cap(X, Y2, Z, (.0, .17, .32), (.05, .262, .19), .070, .062), .03)
        d = smin(d, cap(X, Y2, Z, (.05, .262, .19), (.17, .165, .14), .062, .056), .03)
        an = np.arctan2(Y * .95, X)
        rim = .208 + (.10 - Z) * (.24 + .10 * np.sin(an * 9))                              # the skirt of the coat, in folds
        d = smin(d, smax(np.sqrt(X ** 2 + (Y * .95) ** 2) - rim, np.abs(Z - .025) - .085, .022) * .9, .02)
        return d + .003 * np.sin(18 * (Z * 1.6 + Y2 * 2.2)) * np.exp(-((Y2 - .24) / .05) ** 2)     # folds at the elbows
    p.sculpt(coat, (-.32, -.36, -.12), (.32, .36, .46), .0085, 950, PAINT, worn(blue))
    p.sculpt(lambda X, Y, Z: cap(X, np.abs(Y), Z, (.150, .182, .147), (.180, .158, .137), .068, .066), (.0, -.3, .0), (.3, .3, .28), .007, 200, PAINT, worn(white, .1), keep=(1, .5, .24))

    def hands(X, Y, Z):
        Y = np.abs(Y)
        d = ell(X, Y, Z, (.215, .115, .125), (.058, .052, .055))
        for k in range(3):
            d = smin(d, cap(X, Y, Z, (.235, .10, .155 - k * .028), (.268, .062, .15 - k * .028), .021, .017), .006)
        return smin(d, cap(X, Y, Z, (.205, .10, .165), (.245, .075, .185), .021, .016), .008)
    p.sculpt(hands, (.1, -.22, .02), (.32, .22, .24), .0055, 470, PAINT, flesh)
    p.turned([(.214, .045), (.236, .048), (.241, .056), (.241, .094), (.236, .102), (.212, .105)], (0, 0, 0), Z, 30, PAINT, leather, up=X, squash=1.06)
    if lod < 2:
        p.tube([(.246, a, b) for a, b in ((-.05, .035), (0, .035), (.05, .035), (.05, .0735), (.05, .112), (0, .112), (-.05, .112), (-.05, .0735))], .010, 5, METAL, GOLD, closed=True)

    def head(X, Y, Z):
        d = smin(ball(X, Y, Z, (0, 0, .475), .165), ell(X, np.abs(Y), Z, (0, .175, .47), (.028, .034, .050)), .02)
        d = smax(d, -ell(X, np.abs(Y), Z, (.024, .188, .472), (.012, .018, .028)), .008)
        for s in (-1, 1):
            d = smin(d, ell(X, Y, Z, (.140, s * .098, .482), (.022, .036, .029)), .012)      # cheeks
        return smin(d, ell(X, Y, Z, (.196, 0, .490), (.046, .048, .043)), .010)             # nose
    rosy = lambda v, n: blend(flesh, (0.70, 0.13, 0.075), max(1 - math.dist(v, (.215, 0, .490)) / .06, 1 - math.dist(v, (.155, math.copysign(.10, v[1]), .480)) / .045, 0) * 0.9)
    p.sculpt(head, (-.2, -.24, .40), (.26, .24, .62), .0075, 500, PAINT, rosy)

    def beard(X, Y, Z):
        an = np.arctan2(Y, X + .05)
        g = .011 * np.sin(an * 22 + 4 * np.sin(Z * 13) + 2 * np.sin(Z * 29))
        d = ell(X, Y, Z, (.075, 0, .375), (.135, .165, .175))
        return smin(d, cap(X, Y, Z, (.15, 0, .32), (.225, 0, .165), .105, .02), .05) + g * .8
    curl = lambda v, n: blend(times(white, .60), times(white, 1.05), .55 - 52 * float(.011 * math.sin(math.atan2(v[1], v[0] + .05) * 22 + 4 * math.sin(v[2] * 13) + 2 * math.sin(v[2] * 29))))
    p.sculpt(beard, (-.12, -.24, .08), (.33, .24, .60), .0052, 1230, PAINT, curl, keep=(1, .30, .11))

    def tache(X, Y, Z):
        Y = np.abs(Y)
        d = smin(cap(X, Y, Z, (.198, .022, .450), (.193, .095, .430), .034, .027), cap(X, Y, Z, (.193, .095, .430), (.158, .152, .460), .027, .008), .02)
        return d + .0035 * np.sin(Z * 240 + Y * 70)
    p.sculpt(tache, (.08, -.2, .36), (.27, .2, .52), .0045, 420, PAINT, lambda v, n: times(white, 1.05 - .22 * (math.sin(v[2] * 240 + abs(v[1]) * 70) > .2)), keep=(1, .4, .16))
    for s in (-1, 1):
        n = Vector((1, s * .30, .06)).normalized()
        p.ball(.0265, (.143, s * .060, .522), PAINT, WHITE, 10, 4, (1.15, 1, .75), n, half=True)
        p.ball(.0170, (.1575, s * .058, .5215), PAINT, BLACK, 9, 3, (1.15, 1, .55), n, half=True)
        if lod == 0:
            p.ball(.0055, (.1665, s * .058 - .004, .5295), PAINT, (.9, .9, .88), 5, 2, (1, 1, .5), n, half=True)
        if lod < 2:
            p.tube(bow([(.160, s * .030, .556), (.166, s * .060, .568), (.147, s * .096, .553)], 3), [.0095, .0115, .013, .014, .012, .009, .005], 6, PAINT, white)

    def twist(X, Y, Z):
        t = np.clip((Z - .55) / .52, 0, 1)
        cx, cy = -.02 - .15 * t ** 2.2, .05 * np.sin(t * 3)
        r = .198 * (1 - t) ** .92 + .012 + .010 * np.sin(Z * 52 + 3 * np.arctan2(Y, X)) * np.sin(t * 3.14)
        d = (np.sqrt((X - cx) ** 2 + (Y - cy) ** 2) - r) * .85
        d = smax(np.maximum(d, .55 - Z), Z - 1.066, .012)
        return smin(d, np.sqrt((np.sqrt((X + .015) ** 2 + Y ** 2) - .188) ** 2 + (Z - .572) ** 2) - .030, .012)
    p.sculpt(twist, (-.30, -.26, .50), (.26, .26, 1.12), .0085, 900, PAINT, worn(red, .22))
    return p.out((7200, 2800, 1150)[lod], 6.5)


# -- mirror ball ---------------------------------------------------------------------------------------------------------
def disco(lod):
    p = Find("SM_Find_Disco", lod, 4, tol=(0.0, 0.10, 0.5))
    R, N, r = 21.7, (26, 18, 12)[lod], random.Random(4)
    grout = (0.010, 0.010, 0.012)
    core = p.turned([(R * .985 * sin(PI * k / 16) if 0 < k < 16 else 0, -R * .985 * cos(PI * k / 16)) for k in range(17)] if lod < 2 else [(0, -R * .97)] + [(R * .97 * sin(PI * k / 8), -R * .97 * cos(PI * k / 8)) for k in range(1, 8)] + [(0, R * .97)], (0, 0, 0), Z, (30, 18, 12)[lod], PAINT, grout, up=X, least=(30, 18, 12)[lod])
    p.clean.update(v for r in core for v in r)
    glass = [(.80, .82, .86), (.70, .76, .84), (.52, .56, .64), (.88, .80, .66), (.34, .37, .44)]
    at = lambda a, b: Vector((sin(a) * cos(b), sin(a) * sin(b), cos(a)))
    g = .055
    for i in range(N):
        a0, a1 = PI * i / N, PI * (i + 1) / N
        n = max(4, round(2 * N * sin((a0 + a1) / 2)))
        for j in range(n):
            b0, b1 = 2 * PI * j / n, 2 * PI * (j + 1) / n
            da, db = (a1 - a0) * g, (b1 - b0) * g
            q = [at(a0 + da, b0 + db), at(a1 - da, b0 + db), at(a1 - da, b1 - db), at(a0 + da, b1 - db)]
            if r.random() < .012 and lod < 2:                                             # a few have come off
                continue
            c = sum(q, Vector()) / 4
            nn = (c.normalized() + Vector([r.gauss(0, .040) for _ in range(3)])).normalized()
            q = [(k - nn * ((k - c).dot(nn))) * R + c.normalized() * .12 for k in q]
            if i == 0 or i == N - 1:                                                     # triangles round the poles
                q = [k for m, k in enumerate(q) if (k - q[m - 1]).length > .05]
            p.off = (r.random(), r.random())
            vs = [p.bm.verts.new(k) for k in q]
            # in a dark cave a mirror has nothing to show: some pieces are light by themselves, some are dull enough to catch the lamp from the side
            k, u = r.random(), r.random()
            slot, col = (PAINT, times(r.choice(((.62, .74, .95), (.95, .78, .50), (.80, .84, .90))), .05 + .75 * u ** 2)) if k < .20 else (METAL if k < .50 else MIRROR, times(r.choices(glass, (4, 4, 3, 2, 3))[0], .30 + .55 * u if k < .50 else 1.0))
            if r.random() < .8:
                p.clean.update(vs)
            p.face(vs, slot, col, smooth=False)
    p.turned([(5.2, R - .9), (5.4, R + .3), (4.9, R + 1.0), (2.4, R + 1.5), (1.9, R + 2.6), (0, R + 2.8)], (0, 0, 0), Z, 18, MIRROR, CHROME, up=X)
    if lod < 2:
        for k in range(3):
            a = 2 * PI * k / 3
            p.rivet((3.6 * cos(a), 3.6 * sin(a), R + 1.15), (0.2 * cos(a), 0.2 * sin(a), 1), .55, MIRROR, STEEL)
    z, eye = R + 4.0, (12, 10, 10)[lod]
    p.tube([(1.75 * cos(t), 0, z + 1.75 * sin(t)) for t in [2 * PI * k / eye for k in range(eye)]], .45, 6, MIRROR, CHROME, closed=True)
    links = [((0, .5, z + 3.3), (0, .25, 1)), ((.8, 2.3, z + 5.0), (.55, .8, .35)), ((1.6, 5.0, z + 4.5), (.2, 1, -.55))]
    for k, (c, d) in enumerate(links[:(3, 3, 1)[lod]]):                                       # what is left of its chain
        q = T(c) @ turn(d, X if k % 2 else Y)
        m = (10, 8, 8)[lod]
        p.tube([q @ Vector((1.05 * cos(t), 0, 1.55 * sin(t) + (.5 if sin(t) > 0 else -.5))) for t in [2 * PI * (i + .5) / m for i in range(m)]], .36, 5, MIRROR, CHROME, closed=True)
    return p.out((5500, 2700, 1200)[lod], 4.0)


# -- bowling ball --------------------------------------------------------------------------------------------------------
def bowling(lod):
    p = Find("SM_Find_Bowling", lod, 9)
    R, f = 10.9, (17, 9, 5)[lod]
    ico = bmesh.new()
    bmesh.ops.create_icosphere(ico, subdivisions=1, radius=1)
    b = bmesh.new()
    known = {}
    for t in ico.faces:                                                                   # every side cut into f x f triangles
        P = [v.co for v in t.verts]

        def vert(i, j):
            c = (P[0] * (f - i - j) + P[1] * i + P[2] * j).normalized()
            key = tuple(round(x, 4) for x in c)
            if key not in known:
                known[key] = b.verts.new(c)
            return known[key]
        for i in range(f):
            for j in range(f - i):
                b.faces.new((vert(i, j), vert(i + 1, j), vert(i, j + 1)))
                if i + j < f - 1:
                    b.faces.new((vert(i + 1, j), vert(i + 1, j + 1), vert(i, j + 1)))
    ico.free()
    fwd = Vector((0.62, 0, 0.78)).normalized()                                            # the holes look up and forward
    s = Y
    u = fwd.cross(s)
    holes = [((fwd * R + s * a + u * c).normalized(), q) for a, c, q in ((-2.0, -2.0, 1.22), (2.0, -2.0, 1.22), (0, 2.7, 1.55))]
    rims = []
    if lod == 0:
        for h, q in holes:
            bmesh.ops.delete(b, geom=[v for v in b.verts if v.co.angle(h) < math.asin(q / R) * 0.85], context="VERTS")
        loose = {v for v in b.verts if v.is_boundary}
        while loose:                                                                      # the edge of each opening is pulled onto a circle
            edge = [loose.pop()]
            while True:
                nxt = next((e.other_vert(edge[-1]) for e in edge[-1].link_edges if e.is_boundary and e.other_vert(edge[-1]) in loose), None)
                if nxt is None:
                    break
                loose.discard(nxt)
                edge.append(nxt)
            mid = sum((v.co for v in edge), Vector()).normalized()
            h, q = min(holes, key=lambda x: mid.angle(x[0]))
            ang, k = math.asin(q / R), turn(h).inverted()
            for v in edge:
                v.co = h * cos(ang) + (v.co - h * v.co.dot(h)).normalized() * sin(ang)
            rims.append((h, q, sorted((v.co.copy() for v in edge), key=lambda c: math.atan2((k @ c).y, (k @ c).x))))

    def marble(q, _):
        q = q / R
        w = Vector((noise.noise(q * 1.6), noise.noise(q * 1.6 + Vector((7, 1, 3))), noise.noise(q * 1.6 + Vector((2, 9, 5)))))
        q = q + w * 0.7
        v = noise.noise(q * 1.5) + 0.18 * noise.noise(q * 3.1)
        vein = max(0.0, 1 - abs(v) / 0.24)
        c = blend((0.012, 0.030, 0.150), (0.060, 0.012, 0.130), 0.5 + 1.4 * noise.noise(q * 1.3 + Vector((4, 4, 4))))
        c = blend(c, (0.030, 0.21, 0.42), 1.5 * max(0.0, v - 0.12))
        return blend(c, (0.36, 0.48, 0.70), vein ** 1.4 * (0.25 + 0.9 * max(0.0, noise.noise(q * 3.1 + Vector((1, 5, 2))) + 0.3)))
    p.part()
    new = {v: p.bm.verts.new(v.co * R) for v in b.verts}
    for t in b.faces:
        p.face([new[v] for v in t.verts], PAINT, marble)
    for v, w in new.items():
        p.soft[w] = v.co.normalized()
    b.free()
    for h, q, rim in rims:
        rows = [[c * R + h * z + (c - h * c.dot(h)).normalized() * -k for c in rim] for z, k in ((0, 0), (-.16, .10), (-3.6, .14))]          # from the rim down
        dark = (0.030, 0.028, 0.034)
        p.skin(rows + [[sum(rows[2], Vector()) / len(rim)]], MATTE, [(0.16, 0.18, 0.25), dark, times(dark, .3), times(dark, .3)])
    if lod:
        for h, q in holes:
            p.turned([(q, .05), (0, .1)], h * (R - (.02, .02, .1)[lod]), h, 11, MATTE, BLACK, least=6)
    return p.out((7000, 2200, 700)[lod], 4.0)


# -- golden toilet -------------------------------------------------------------------------------------------------------
def toilet(lod):
    p = Find("SM_Find_GoldToilet", lod, 12, tol=(0.0, 0.18, 0.55))
    p.dirt, p.grain = 0.5, 2.6                                                             # it has to shine
    K, F = 84.5, -0.452
    p.frame = Matrix.Scale(K, 4) @ T((0.095, 0, -F))
    p.tol /= K
    n = (40, 20, 12)[lod]

    def gold(q, _=0):
        return times(blend(GOLD, (0.94, 0.47, 0.085), 0.5 + 0.9 * noise.noise(q * 0.06)), 0.95)

    def egg(sx, sy, dx, z, m=n):
        r = []
        for i in range(m):
            t = 2 * PI * i / m
            c = cos(t)
            r.append((c * (.30 if c > 0 else .22) * sx + dx, .205 * sin(t) * sy, z))
        return r
    foot = [egg(*a) for a in ((.60, .60, -.10, F), (.60, .60, -.10, F + .022), (.575, .57, -.10, F + .034), (.50, .50, -.10, F + .040), (.46, .47, -.10, F + .075), (.43, .44, -.10, -.32), (.45, .46, -.095, -.25),
                             (.56, .60, -.07, -.185), (.76, .80, -.03, -.12), (.90, .93, -.008, -.075), (.985, .985, 0, -.047), (1.03, 1.04, 0, -.036), (1.045, 1.055, 0, -.022), (1.03, 1.04, 0, -.008), (1.0, 1.0, 0, 0), (.80, .76, 0, 0), (.76, .72, 0, -.02), (.72, .68, -.005, -.07), (.60, .58, -.02, -.14))]
    keep = range(len(foot)) if lod == 0 else (0, 2, 3, 5, 7, 9, 11, 12, 14, 15, 17, 18) if lod == 1 else (0, 5, 8, 12, 14, 15, 18)
    p.skin([foot[i] for i in keep], METAL, gold, caps=(True, False))
    p.skin([egg(.60, .58, -.02, -.14), [(-.03, 0, -.143)]], PAINT, (0.030, 0.050, 0.045))      # the water of long ago
    if lod == 0:                                                                          # bolts of the foot, rim of the water
        for s in (-1, 1):
            p.ball(.017, (-.13, s * .118, F + .036), METAL, gold, 8, 3, (1, 1, .9), Z, half=True)
    s = lambda z, k: egg(k, k + .01, 0, z)
    seat = [(.008, .74), (.008, 1.03), (.014, 1.06), (.026, 1.06), (.036, 1.03), (.040, .98), (.040, .80), (.034, .74), (.020, .71)]
    p.skin([s(*seat[i]) for i in (range(9) if lod == 0 else (0, 1, 3, 5, 6, 8) if lod == 1 else (0, 2, 5, 7))], METAL, gold, loop=True)
    # lid: turned up round the hinge, its inside looks to the front
    keep_, p.frame = p.frame, p.frame @ T((-.215, 0, .055)) @ Rot(math.radians(-100), 4, "Y")
    k = lambda z, q: egg(q, q, .22, z)
    lid = [(-.004, .84), (-.008, .90), (-.008, .985), (0, 1.035), (.010, 1.06), (.024, 1.05), (.034, 1.0), (.038, .90), (.041, .50)]
    pick = range(9) if lod == 0 else (0, 1, 2, 4, 6, 8) if lod == 1 else (0, 3, 6)
    p.skin([k(*lid[i]) for i in pick], METAL, gold, caps=(True, True))
    if lod == 0:                                                                          # a crown in relief on the inside of the lid
        crown = [(-.075, -.045), (.075, -.045), (.092, .045), (.045, .005), (0, .065), (-.045, .005), (-.092, .045)]
        # in the lid: x runs up when it stands, y across, -z to the front
        lay = lambda z, q: [(.235 + b * q, a * q, z) for a, b in crown]
        p.skin([lay(-.003, 1.0), lay(-.011, .94)], METAL, lambda q, i: (1.0, .72, .28), caps=(False, True), smooth=False)
        for a, b in ((.092, .052), (0, .073), (-.092, .052)):
            p.ball(.011, (.235 + b, a, -.005), METAL, (1.0, .72, .28), 7, 2, axis=-Z, half=True)
    p.frame = keep_
    for e in (-1, 1):
        p.turned([(0, -.03), (.016, -.03), (.019, -.026), (.019, .026), (.016, .03), (0, .03)], (-.215, e * .085, .045), Y, 12, METAL, gold)
        if lod < 2:
            p.box((.05, .035, .03), (-.215, e * .085, .018), METAL, gold, .006)

    def slab(x, wx, wy, z, r, m=(5, 3, 1)[lod]):
        o = []
        for a, (cx, cy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for i in range(m + 1):
                t = PI / 2 * (a + (i / m if m else .5))
                o.append((x + cx * (wx / 2 - r) + r * cos(t), cy * (wy / 2 - r) + r * sin(t), z))
        return o
    c = -.40
    tank = [slab(c, .13, .40, -.045, .03), slab(c, .165, .455, .0, .035), slab(c, .185, .490, .030, .035), slab(c, .190, .500, .20, .035), slab(c, .195, .505, .385, .035), slab(c, .200, .512, .394, .035), slab(c, .200, .512, .404, .035), slab(c, .190, .500, .411, .035)]
    p.skin(tank if lod == 0 else [tank[i] for i in ((0, 2, 4, 7) if lod == 1 else (0, 2, 7))], METAL, gold, caps=(True, False))
    top = [slab(c, .190, .500, .409, .035), slab(c, .222, .537, .413, .04), slab(c, .230, .545, .420, .042), slab(c, .230, .545, .440, .042), slab(c, .222, .537, .450, .04), slab(c, .190, .505, .456, .035)]
    p.skin(top if lod == 0 else [top[i] for i in ((0, 2, 3, 5) if lod == 1 else (1, 5))], METAL, gold, caps=(False, True))
    p.box((.10, .20, .06), (-.27, 0, -.055), METAL, gold, .012)                                 # neck between bowl and tank
    # flush handle on the side, the raised lid would hide it in front
    at = Vector((c + .035, .2510, .330))
    p.turned([(.026, 0), (.026, .008), (.018, .014), (.011, .016), (.011, .034), (0, .036)], at, Y, 14, METAL, gold)
    arm = [at + Vector((0, .028, 0)), at + Vector((.035, .034, -.004)), at + Vector((.100, .034, -.022))]
    p.tube(arm, [.009, .008, .011], 8, METAL, gold)
    p.ball(.016, arm[2], METAL, gold, 9, 5)
    if lod < 2:                                                                          # water pipe and its tap at the side
        pipe = bow([(c, -.17, -.04), (c, -.17, -.15), (c - .01, -.185, -.26), (c - .02, -.19, -.33)], 3)
        p.tube(pipe, .010, 7, METAL, gold, caps=(False, False))
        p.turned([(.0, -.028), (.020, -.026), (.020, .026), (0, .028)], pipe[-1], Z, 9, METAL, gold)
        p.turned([(.007, 0), (.007, .03), (.026, .032), (.026, .040), (0, .043)], pipe[-1], (.3, -1, 0), 10, METAL, gold, squash=.6)
        p.turned([(.022, 0), (.022, .012), (0, .012)], (c, -.17, -.062), Z, 8, METAL, gold)
    return p.out((6500, 2600, 950)[lod], 13.0, True)


ALL = {"duck": duck, "gnome": gnome, "disco": disco, "bowling": bowling, "toilet": toilet}
A.VIEWS.update({"SM_Find_Duck": [(1, -.8, .35), (-1, .7, .45)], "SM_Find_Gnome": [(1, -.35, .15), (.2, 1, .2)], "SM_Find_Disco": [(1, -.5, .35)], "SM_Find_Bowling": [(1, -.4, .5)],
                "SM_Find_GoldToilet": [(1, -.75, .55), (.6, 1, .3)]})

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    want = [a for a in args if a in ALL] or list(ALL)
    lods = [int(a[3:]) for a in args if a.startswith("lod")] or [0, 1, 2]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    made = [ALL[w](l) for w in want for l in lods]
    if "show" in args:
        A.show(made, args[args.index("show") + 1])

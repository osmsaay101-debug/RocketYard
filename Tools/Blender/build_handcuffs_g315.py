"""
G-315: handcuffs of the arrival (Intro/IntroPuppet.cpp puts them on).
  SM_Handcuff       one cuff round a forearm: the arm goes along x, the lock and its eye look to Unreal +y, inner radius INNER
  SM_Handcuff_Link  one link of the chain, long along x

  blender -b --factory-startup -P build_handcuffs_g315.py -- [picture.png]
Metres; vertex colour = paint (M_Handcuff_Steel multiplies it).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector as V

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "SourceArt", "Art", "Props", "Handcuffs")
CM, PI = 0.01, math.pi
INNER = 5.0
STEEL, WORN, SHADE, DARK = (.74, .76, .79), (.90, .91, .93), (.50, .52, .56), (.035, .035, .04)


class Part:
    def __init__(self):
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.uv = self.bm.loops.layers.uv.new("UV")

    def _paint(self, faces, tint, smooth):
        for f in faces:
            f.smooth = smooth
            for l in f.loops:
                l[self.col] = (*tint, 1)
                p = l.vert.co
                l[self.uv].uv = (p.x * 20 + p.y * 7, p.z * 20 + p.y * 13)

    def add(self, make, tint, smooth=True, bevel=0.0, seg=2, only=None):
        old = set(self.bm.faces)
        make(self.bm)
        new = [f for f in self.bm.faces if f not in old]
        self._paint(new, tint, smooth)
        if bevel:
            edges = {e for f in new for e in f.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.6}
            r = bmesh.ops.bevel(self.bm, geom=list(edges), offset=bevel * CM, segments=seg, profile=0.6, affect="EDGES", clamp_overlap=True)
            self._paint(r["faces"], tuple(min(1, c * 1.14) for c in tint), True)

    def arc(self, a0, a1, r0, r1, x0, x1, tint, n=22, teeth=False, bevel=0.07):
        """A bent bar round x: angles from +y (Blender -y is Unreal +y, so the lock sits at angle pi), radii and x in cm."""
        def make(bm):
            rings = []
            for i in range(n + 1):
                a = a0 + (a1 - a0) * i / n
                out = r1 + (0.22 if teeth and i % 2 else 0.0)
                rings.append([bm.verts.new(V((x, r * math.cos(a), r * math.sin(a))) * CM) for x, r in ((x0, r0), (x1, r0), (x1, out), (x0, out))])
            for A, B in zip(rings, rings[1:]):
                for k in range(4):
                    bm.faces.new((A[k], A[(k + 1) % 4], B[(k + 1) % 4], B[k]))
            bm.faces.new(rings[0][::-1])
            bm.faces.new(rings[-1])
        self.add(make, tint, bevel=bevel)

    def drum(self, c, r, half, tint, dome=0.0, n=18, bevel=0.05):
        """A pin along x"""
        rows = [(-half - dome, r * 0.45), (-half - dome * 0.5, r * 0.85), (-half, r), (half, r), (half + dome * 0.5, r * 0.85), (half + dome, r * 0.45)] if dome else [(-half, r), (half, r)]

        def make(bm):
            rings = [[bm.verts.new(V((c[0] + x, c[1] + q * math.cos(2 * PI * i / n), c[2] + q * math.sin(2 * PI * i / n))) * CM) for i in range(n)] for x, q in rows]
            for A, B in zip(rings, rings[1:]):
                for i in range(n):
                    bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
            bm.faces.new(rings[0][::-1])
            bm.faces.new(rings[-1])
        self.add(make, tint, bevel=0.0 if dome else bevel)

    def plate(self, outline, x0, x1, tint, bevel=0.1):
        """A flat piece: outline [(y, z)] in cm, between x0 and x1"""
        def make(bm):
            A, B = [[bm.verts.new(V((x, y, z)) * CM) for y, z in outline] for x in (x0, x1)]
            n = len(outline)
            for i in range(n):
                bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
            bm.faces.new(A[::-1])
            bm.faces.new(B)
        self.add(make, tint, bevel=bevel)

    def loop(self, path, r, tint, side=8):
        """A closed wire through the points (cm)"""
        def make(bm):
            P, n = [V(p) for p in path], len(path)
            rings = []
            up = V((0, 0, 1)) if abs(sum((P[i].z - P[i - 1].z) for i in range(n))) < 1 and all(abs(p.z - P[0].z) < 1e-6 for p in P) else V((1, 0, 0))
            for i in range(n):
                t = (P[(i + 1) % n] - P[i - 1]).normalized()
                s = t.cross(up).normalized()
                rings.append([bm.verts.new((P[i] + (s * math.cos(2 * PI * k / side) + up * math.sin(2 * PI * k / side)) * r) * CM) for k in range(side)])
            for i in range(n):
                A, B = rings[i], rings[(i + 1) % n]
                for k in range(side):
                    bm.faces.new((A[k], A[(k + 1) % side], B[(k + 1) % side], B[k]))
        self.add(make, tint)

    def done(self, name):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        bmesh.ops.triangulate(self.bm, faces=[f for f in self.bm.faces if len(f.verts) > 4])
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        me.color_attributes.active_color_name = "Col"
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        m = ob.modifiers.new("n", "WEIGHTED_NORMAL")
        m.keep_sharp = True
        with bpy.context.temp_override(object=ob, active_object=ob):
            bpy.ops.object.modifier_apply(modifier="n")
        return ob


def cuff():
    p, R = Part(), INNER
    # the double bow: two plates from the lock (angle pi) over the top to the hinge near angle 0.35
    for s in (-1, 1):
        a, b = sorted((s * 0.34, s * 0.74))
        p.arc(0.30, PI - 0.30, R, R + 0.95, a, b, STEEL, 30)
        p.arc(0.50, PI - 0.55, R + 0.28, R + 0.62, *sorted((s * 0.74, s * 0.80)), WORN, 26, bevel=0.03)   # a raised line along the plate
    # the single bow between them, its teeth in the lock
    p.arc(-PI + 0.22, 0.36, R + 0.04, R + 0.86, -0.27, 0.27, STEEL, 34)
    p.arc(-PI + 0.20, -PI + 1.35, R + 0.60, R + 0.98, -0.22, 0.22, WORN, 26, teeth=True, bevel=0.0)
    hinge = (0, (R + 0.48) * math.cos(0.33), (R + 0.48) * math.sin(0.33))
    p.drum(hinge, 0.80, 0.80, STEEL, bevel=0.08)
    p.drum(hinge, 0.42, 0.86, WORN, dome=0.14)
    # the lock: two cheeks and the case between them
    y0, y1 = -(R - 0.10), -(R + 2.55)
    case = [(y0, -2.0), (y0 - 0.35, -2.45), (y1 + 0.75, -2.2), (y1, -1.35), (y1, 1.35), (y1 + 0.75, 2.2), (y0 - 0.35, 2.45), (y0, 2.0)]
    p.plate(case, -0.60, 0.60, SHADE, 0.08)
    small = [(y * 0.93 - 0.45, z * 0.86) for y, z in case]
    for s in (-1, 1):
        p.plate(small, *sorted((s * 0.58, s * 0.88)), STEEL, 0.10)
        yk = (y0 + y1) / 2 - 0.05
        p.drum((s * 0.885, yk, 0.35), 0.62, 0.02, WORN, n=20, bevel=0.0)                                # ring round the keyhole
        p.drum((s * 0.905, yk, 0.35), 0.40, 0.02, DARK, n=16, bevel=0.0)
        p.plate([(yk - 0.13, 0.35), (yk + 0.13, 0.35), (yk + 0.16, -0.62), (yk - 0.16, -0.62)], *sorted((s * 0.88, s * 0.925)), DARK, 0.0)
        for z in (-1.45, 1.45):
            p.drum((s * 0.86, yk + 0.35, z), 0.24, 0.02, WORN, dome=0.07, n=10)
    # the swivel with its eye
    def neck(bm):
        n, rows = 12, [(y1 + 0.05, .62), (y1 - 0.18, .62), (y1 - 0.28, .42), (y1 - 0.52, .42), (y1 - 0.62, .30)]
        rings = [[bm.verts.new(V((q * math.cos(2 * PI * i / n), y, q * math.sin(2 * PI * i / n))) * CM) for i in range(n)] for y, q in rows]
        for A, B in zip(rings, rings[1:]):
            for i in range(n):
                bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    p.add(neck, WORN)
    p.loop([(0, y1 - 1.15 + 0.62 * math.cos(2 * PI * i / 16), 0.62 * math.sin(2 * PI * i / 16)) for i in range(16)], 0.22, STEEL)
    return p.done("SM_Handcuff")


def link():
    p = Part()
    half, r = 0.62, 0.62
    path = [(half + r * math.cos(a), r * math.sin(a), 0) for a in [-PI / 2 + PI * i / 9 for i in range(10)]]
    path += [(-half - r * math.cos(a), -r * math.sin(a), 0) for a in [-PI / 2 + PI * i / 9 for i in range(10)]]
    p.loop(path, 0.235, STEEL)
    return p.done("SM_Handcuff_Link")


bpy.ops.wm.read_factory_settings(use_empty=True)
os.makedirs(OUT, exist_ok=True)
made = [cuff(), link()]
for ob in made:
    for o in made:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + ".fbx"), use_selection=True, object_types={"MESH"}, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", add_leaf_bones=False,
                             mesh_smooth_type="FACE", colors_type="LINEAR", bake_anim=False)
    print("[G315]", ob.name, sum(len(f.vertices) - 2 for f in ob.data.polygons), "triangles", [round(v * 100, 1) for v in ob.dimensions])

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if args:
    mat = bpy.data.materials.new("steel")
    mat.use_nodes = True
    n = mat.node_tree.nodes
    b = next(q for q in n if q.type == "BSDF_PRINCIPLED")
    c = n.new("ShaderNodeVertexColor")
    c.layer_name = "Col"
    mat.node_tree.links.new(c.outputs[0], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = 0.85, 0.32
    for ob in made:
        ob.data.materials.append(mat)
    made[1].location = (0.0, -0.12, 0)
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = next(q for q in w.node_tree.nodes if q.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.55, .60, .68, 1), 0.9
    for at, e in (((.3, -.4, .5), 9), ((-.4, .2, .3), 5)):
        L = bpy.data.lights.new("l", "AREA")
        L.energy, L.size = e, 0.25
        o = bpy.data.objects.new("l", L)
        o.location = at
        o.rotation_euler = (-V(at)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.location = (0.26, -0.24, 0.14)
    cam.rotation_euler = (V((0, -0.025, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 60
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 900, 700
    sc.render.filepath = args[0]
    bpy.ops.render.render(write_still=True)

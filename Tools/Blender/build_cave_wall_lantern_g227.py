"""
G-227: the old lantern on the timber of the mine's deeper corridor: a forged bracket, a dented hood, a cage of wire round a sooty glass.

Vertex colour "Col": R = bright worn edge, G = open to hollow, B = rust. Slots: 0 = M_CaveWallLantern (iron), 1 = the flame (C++ puts its own glow there).
Metres here, Unreal gets (x, -y, z) in cm. Origin = where the bracket sits on the post, X = away from the post.

  blender --background --factory-startup --python Tools/Blender/build_cave_wall_lantern_g227.py -- [fbx] [pictures]
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Work", "G227")
FBX = os.path.join(HERE, "..", "..", "SourceArt", "Art", "DailyCave", "SM_CaveWallLantern.fbx")
PI = math.pi
HANG = Vector((0.235, 0.0, 0.012))                                                       # where the lantern hangs from
rng = random.Random(5)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


class Build:
    def __init__(self):
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def take(self, t, slot=0, open_=1.0, smooth=False):
        t.normal_update()
        new = {v: self.bm.verts.new(v.co) for v in t.verts}
        for f in t.faces:
            g = self.bm.faces.new([new[v] for v in f.verts])
            g.material_index, g.smooth = slot, smooth
            small = f.calc_area() < 0.00009
            ax = max(range(3), key=lambda i: abs(f.normal[i]))
            for l, v in zip(g.loops, f.verts):
                rust = clamp(0.5 + 0.9 * noise.noise(v.co * 21) + (0.22 if v.normal.z < -0.3 else 0))
                l[self.col] = (1.0 if small else 0.35 + 0.3 * noise.noise(v.co * 55), clamp(open_ * (0.75 + 0.25 * v.normal.z)), rust, 1.0)
                if slot == 1:                                                              # the flame's glow: hot in the middle, soot at both ends
                    mid = v.co.z - (HANG.z - 0.030 - 0.150)
                    l[self.col] = (clamp(1.0 - (mid / 0.095) ** 2 * 0.6), 1.0, 0.0, 1.0)
                q = [v.co[i] for i in range(3) if i != ax]
                l[self.uv].uv = (q[0] / 0.2, q[1] / 0.2)
        t.free()

    def box(self, at, size, rot=Matrix(), bevel=0.004, **k):
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        t.transform(Matrix.Diagonal((*size, 1)))
        bmesh.ops.bevel(t, geom=list(t.edges), offset=bevel, segments=1, affect="EDGES")
        t.transform(Matrix.Translation(at) @ rot.to_4x4())
        self.take(t, **k)

    def turned(self, rows, sides=14, at=Vector(), dent=0.0, **k):
        """A turned shape: (radius, height) from bottom to top"""
        t = bmesh.new()
        rings = []
        for r, z in rows:
            rings.append([t.verts.new(at + Vector((r * math.cos(2 * PI * i / sides), r * math.sin(2 * PI * i / sides), z))) for i in range(sides)])
        for a, b in zip(rings, rings[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                t.faces.new((a[i], a[j], b[j], b[i]))
        for ring, flip in ((rings[0], True), (rings[-1], False)):
            t.faces.new(list(reversed(ring)) if flip else ring)
        if dent:
            for v in t.verts:
                v.co += (v.co - at).normalized() * dent * noise.noise(v.co * 19 + Vector((4, 1, 2)))
        self.take(t, **k)

    def bar(self, points, r, sides=6, flat=1.0, **k):
        """A round bar along points"""
        t = bmesh.new()
        rings = []
        for i, p in enumerate(points):
            d = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            side = d.cross(Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))).normalized()
            up = side.cross(d)
            rings.append([t.verts.new(p + side * (r * math.cos(2 * PI * j / sides)) + up * (r * flat * math.sin(2 * PI * j / sides))) for j in range(sides)])
        for a, b in zip(rings, rings[1:]):
            for j in range(sides):
                m = (j + 1) % sides
                t.faces.new((a[j], b[j], b[m], a[m]))
        t.faces.new(rings[0])
        t.faces.new(list(reversed(rings[-1])))
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        self.take(t, **k)


def lantern():
    b = Build()
    # plate on the post, two bolts, one of them half out
    b.box((0.006, 0, -0.02), (0.012, 0.062, 0.21), bevel=0.003)
    for z, out in ((0.062, 0.018), (-0.098, 0.027)):
        t = bmesh.new()
        bmesh.ops.create_cone(t, cap_ends=True, segments=6, radius1=0.013, radius2=0.011, depth=0.014)
        t.transform(Matrix.Translation((out, 0.0, z)) @ Matrix.Rotation(PI / 2, 4, "Y"))
        b.take(t)
    # arm: out of the plate, rises a little and curls round at its end; a stay under it
    arm = [Vector((0.01, 0, 0.045))] + [Vector((0.02 + 0.235 * s, 0, 0.045 + 0.028 * math.sin(PI * s))) for s in (0.2, 0.4, 0.6, 0.8, 1.0)]
    curl = Vector((0.255, 0, 0.018))
    arm += [curl + Vector((0.027 * math.cos(a), 0, 0.027 * math.sin(a))) * (1 - 0.09 * i) for i, a in enumerate((1.1, 0.4, -0.4, -1.2, -2.0, -2.8, -3.6, -4.3))]
    b.bar(arm, 0.0085, 6)
    b.bar([Vector((0.012, 0, -0.085)), Vector((0.05, 0, -0.062)), Vector((0.10, 0, -0.012)), Vector((0.145, 0, 0.066))], 0.0062, 5, open_=0.8)
    # it hangs a little crooked from a ring
    first = len(b.bm.verts)
    b.bar([HANG + Vector((0, 0.016 * math.sin(a), -0.012 + 0.016 * math.cos(a))) for a in [2 * PI * i / 10 for i in range(11)]], 0.0036, 5)
    top = HANG + Vector((0, 0, -0.030))
    b.turned([(0.088, -0.066), (0.093, -0.058), (0.070, -0.040), (0.036, -0.024), (0.030, -0.010), (0.014, 0.000), (0.008, 0.004)], 14, top, dent=0.006)     # hood
    b.turned([(0.040, -0.074), (0.046, -0.064), (0.040, -0.056)], 12, top, open_=0.35)                                                               # rim of the glass
    b.turned([(0.030, -0.212), (0.047, -0.190), (0.050, -0.150), (0.043, -0.100), (0.036, -0.072)], 12, top, slot=1, smooth=True)                          # sooty glass, lit from inside
    b.turned([(0.052, -0.272), (0.066, -0.262), (0.068, -0.232), (0.058, -0.218), (0.050, -0.206), (0.034, -0.202)], 14, top, dent=0.005)                   # oil can
    b.turned([(0.012, -0.236), (0.012, -0.224)], 8, top + Vector((0.060, 0.022, 0)), open_=0.8)                                                          # its cap
    for i in range(4):
        a = PI / 4 + PI / 2 * i
        out = lambda r, z: top + Vector((r * math.cos(a), r * math.sin(a), z))
        bent = 0.012 if i == 2 else 0.0
        b.bar([out(0.070, -0.052), out(0.069 + bent, -0.10), out(0.071 + bent * 1.6, -0.15), out(0.068, -0.20), out(0.062, -0.232)], 0.0038, 5)
    b.bar([top + Vector((0.0725 * math.cos(a), 0.0725 * math.sin(a), -0.135)) for a in [2 * PI * i / 16 for i in range(17)]], 0.0032, 5)
    b.bm.verts.ensure_lookup_table()
    tip = Matrix.Translation(HANG) @ Matrix.Rotation(0.07, 4, "X") @ Matrix.Rotation(-0.05, 4, "Y") @ Matrix.Translation(-HANG)
    for v in b.bm.verts[first:]:
        v.co = tip @ v.co
    bmesh.ops.triangulate(b.bm, faces=b.bm.faces)
    me = bpy.data.meshes.new("SM_CaveWallLantern")
    b.bm.to_mesh(me)
    me.color_attributes.active_color = me.color_attributes["Col"]
    for n in ("M_CaveWallLantern", "M_CaveWallLantern_Flame"):
        me.materials.append(bpy.data.materials.new(n))
    ob = bpy.data.objects.new("SM_CaveWallLantern", me)
    bpy.context.scene.collection.objects.link(ob)
    lo = [min(v.co[i] for v in me.vertices) * 100 for i in range(3)]
    hi = [max(v.co[i] for v in me.vertices) * 100 for i in range(3)]
    print("[G227] lantern %d tris, %s .. %s cm" % (len(me.polygons), [round(x, 1) for x in lo], [round(x, 1) for x in hi]))
    return ob


def picture(ob):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.device = 32, True, "CPU"
    sc.view_settings.view_transform = "Standard"
    for m, col, em in zip(ob.data.materials, ((0.10, 0.075, 0.055, 1), (1, 0.45, 0.12, 1)), (0, 2.5)):
        m.use_nodes = True
        p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value, p.inputs["Roughness"].default_value = col, 0.6
        p.inputs["Emission Color"].default_value, p.inputs["Emission Strength"].default_value = col, em
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.05, 0.055, 0.07, 1)
    sc.world = w
    l = bpy.data.lights.new("l", "AREA")
    l.energy, l.size = 9, 0.3
    lo = bpy.data.objects.new("l", l)
    lo.location = (0.7, -0.8, 0.5)
    lo.rotation_euler = (Vector((0.15, 0, -0.1)) - lo.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(lo)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.lens = 60
    cam.location = (0.55, -0.85, 0.08)
    cam.rotation_euler = (Vector((0.15, 0, -0.10)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x = sc.render.resolution_y = 700
    sc.render.filepath = os.path.join(OUT, "lantern.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(OUT, exist_ok=True)
    for x in list(bpy.data.objects):
        bpy.data.objects.remove(x)
    made = lantern()
    if "fbx" in args:
        made.select_set(True)
        bpy.context.view_layer.objects.active = made
        bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", colors_type="LINEAR",
                                 use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    if "pictures" in args:
        picture(made)

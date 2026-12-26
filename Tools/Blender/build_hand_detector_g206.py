"""
G-206: the hand detector the guard at the X-ray searches with.

  blender --background --factory-startup --python Tools/Blender/build_hand_detector_g206.py -- [--tex=512]

SM_HandDetector    47 cm long; origin: the middle of the handle, +Z along it to the paddle (the thumb's side), the flat side that feels looks to +X.
                   Two materials: the baked sheet (T_HandDetector) and "Lamp", the dome on its back; the game gives it its colour (AXRaySearch)
Built several times as big, for the wear of the kit's paint has the size of furniture.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
from dorm_detail_kit import Asset, shoot, style

K = 5.0
cm = 0.01 * K
LAMP = Vector((-2.35, 0, 12.2))                                                                     # its middle, cm
AT = Vector((0, 0, 1.0))


def styles():
    style("shell", kind="plain", a="#2F3A40", b="#263036", under="#6F7B80", wear=0.80, rough=0.62, bump=0.25)
    style("band", kind="plain", a="#C98A24", b="#AD741B", under="#3A3F40", wear=0.95, rough=0.60, bump=0.20)
    style("rubber", kind="plain", a="#1B1D1E", b="#141516", under="#2C2F30", wear=0.55, rough=0.92, bump=0.45)
    style("bare", like="steel", a="#8F918E", b="#6D6F6C", under="#B9BAB5", wear=0.7, rough=0.45, metal=0.8)
    style("hole", kind="plain", a="#0D0D0D", b="#0A0A0A", under="#0D0D0D", wear=0.0, rough=0.95, bump=0.0)


def paddle(a, half, thick, mat, z, r, inner=None):
    """A flat box with round corners along Z; inner: only a rim of that width"""
    t = bmesh.new()
    n = 7
    ring = []
    for cy, cz, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n):
            w = math.radians(a0 + 90 * i / (n - 1))
            ring.append((cy * (half[0] - r) + r * math.cos(w), cz * (half[1] - r) + r * math.sin(w)))
    rows = []
    for x, s in ((-thick / 2, .90), (-thick / 2 + .35, 1), (thick / 2 - .35, 1), (thick / 2, .90)):
        rows.append([t.verts.new(Vector((x, y * (1 - (1 - s) * 2.2 / half[0]), z + q * (1 - (1 - s) * 2.2 / half[1]))) * cm) for y, q in ring])
    m = len(ring)
    for A, B in zip(rows, rows[1:]):
        for i in range(m):
            t.faces.new((A[i], A[(i + 1) % m], B[(i + 1) % m], B[i])).smooth = True
    t.faces.new(rows[0][::-1])
    t.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    a.add(t, mat, AT)


def build(a):
    V = lambda x, y, z: AT + Vector((x, y, z)) * cm
    # the handle: an oval grip with rubber rings, a cap below, a cord ring
    a.cyl(1.62 * cm, 14.2 * cm, V(0, 0, 0), "shell", segs=18, bevel=.25 * cm)
    for i in range(7):
        a.cyl(1.80 * cm, .95 * cm, V(0, 0, -5.4 + i * 1.62), "rubber", segs=18, bevel=.22 * cm)
    a.cyl(1.85 * cm, 1.1 * cm, V(0, 0, -7.4), "shell", segs=18, bevel=.30 * cm)
    ring = [V(.0, .62 * math.cos(w), -8.35 + .62 * math.sin(w)) for w in (2 * math.pi * i / 12 for i in range(12))]
    a.tube(ring, .11 * cm, "bare", segs=6, closed=True)
    # the neck with the switch, the speaker and the bed of the lamp
    a.box((3.5 * cm, 4.3 * cm, 7.6 * cm), V(-.1, 0, 10.8), "shell", bevel=.75 * cm, segs=3)
    a.box((.35 * cm, 2.9 * cm, 1.3 * cm), V(-1.80, 0, 8.6), "hole", bevel=.10 * cm)
    a.box((.55 * cm, 1.2 * cm, .85 * cm), V(-2.02, -.6, 8.6), "bare", bevel=.15 * cm)
    a.cyl(1.42 * cm, .55 * cm, V(-1.95, 0, LAMP.z), "rubber", rot=(0, math.pi / 2, 0), segs=18, bevel=.12 * cm)
    for i in range(4):
        a.box((.14 * cm, .22 * cm, 1.9 * cm), V(1.66, -.9 + i * .6, 10.9), "hole", bevel=0)
    # the paddle: a shell, the coloured band round it, the plate that feels
    paddle(a, (4.7, 12.0), 2.5, "shell", 26.4, 2.8)
    paddle(a, (4.95, 12.25), .95, "band", 26.4, 3.0)
    paddle(a, (3.5, 10.6), 2.95, "rubber", 26.4, 2.1)
    for z in (17.4, 35.4):
        for y in (-3.95, 3.95):
            a.cyl(.26 * cm, .22 * cm, V(-1.27, y * .82, z), "bare", rot=(0, math.pi / 2, 0), segs=8)


def main():
    a = Asset("SM_HandDetector", seed=206)
    styles()
    build(a)
    ob = a.finish(tex=TEXS or 512, preview=False)
    os.remove(os.path.join(kit.OUT, ob.name + ".fbx"))
    me = ob.data
    # the lamp is put on after the bake: its own slot, no picture
    b = bmesh.new()
    b.from_mesh(me)
    bmesh.ops.translate(b, vec=-AT, verts=b.verts)
    lamp = bpy.data.materials.new("Lamp")
    me.materials.append(lamp)
    slot = len(me.materials) - 1
    old = set(b.faces)
    bmesh.ops.create_uvsphere(b, u_segments=14, v_segments=8, radius=1.12 * cm, matrix=Matrix.Translation(LAMP * cm) @ Matrix.Diagonal((1.05, 1, 1, 1)))
    for f in b.faces:
        if f not in old:
            f.material_index, f.smooth = slot, True
    bmesh.ops.scale(b, vec=(1 / K,) * 3, verts=b.verts)
    b.to_mesh(me)
    b.free()
    ob.location = (0, 0, 0)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, "SM_HandDetector.fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    co = [v.co for v in me.vertices]
    print("[G206] %d tris, slots %s, cm %s..%s" % (sum(len(p.vertices) - 2 for p in me.polygons), [m.name for m in me.materials], [round(100 * min(c[j] for c in co), 2) for j in range(3)], [round(100 * max(c[j] for c in co), 2) for j in range(3)]))
    n = next(x for x in lamp.node_tree.nodes if x.type == "BSDF_PRINCIPLED") if lamp.node_tree else None
    if n:
        n.inputs["Base Color"].default_value = (.05, 1, .12, 1)
    ob.scale, ob.location = (8,) * 3, (0, 0, 1)
    co = [v.co * 8 + Vector((0, 0, 1)) for v in me.vertices]
    box = ([min(c[j] for c in co) for j in range(3)], [max(c[j] for c in co) for j in range(3)])
    shoot("G206_Detector_back", box, (-1, .5, .3), size=(620, 700))
    shoot("G206_Detector_front", box, (1, .6, .2), size=(620, 700))


TEXS = next((int(x[6:]) for x in sys.argv if x.startswith("--tex=")), 0)
main()

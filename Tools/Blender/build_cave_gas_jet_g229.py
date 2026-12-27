"""
G-229: SM_CaveGasJet, the jet of gas out of a hole in the mine: three thin open cones in each other along +X (the material makes them soft and lets them stream).
UV u = along the jet (0 = at the hole), v = round it. Vertex colour R = which cone.

  blender --background --factory-startup --python Tools/Blender/build_cave_gas_jet_g229.py
"""
import math
import os

import bpy

ART = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Art", "DailyCave")
SIDES, RINGS = 20, 9
verts, faces, uvs, tone = [], [], [], []
for k, (length, wide) in enumerate(((1.55, 0.40), (1.25, 0.25), (0.90, 0.12))):
    first = len(verts)
    for r in range(RINGS + 1):
        u = r / RINGS
        radius = 0.03 + (wide - 0.03) * u ** 0.8
        for s in range(SIDES + 1):
            a = 2 * math.pi * s / SIDES
            verts.append((length * u, radius * math.cos(a), radius * math.sin(a)))
    for r in range(RINGS):
        for s in range(SIDES):
            a, b = first + r * (SIDES + 1) + s, first + (r + 1) * (SIDES + 1) + s
            faces.append((a, b, b + 1, a + 1))
            uvs += [(r / RINGS, s / SIDES), ((r + 1) / RINGS, s / SIDES), ((r + 1) / RINGS, (s + 1) / SIDES), (r / RINGS, (s + 1) / SIDES)]
            tone += [k / 2] * 4
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new("SM_CaveGasJet")
me.from_pydata(verts, [], faces)
uv, col = me.uv_layers.new(name="UVMap"), me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
for i, (p, t) in enumerate(zip(uvs, tone)):
    uv.data[i].uv = p
    col.data[i].color = (t, 0, 0, 1)
me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
me.materials.append(bpy.data.materials.new("M_CaveGasJet"))
ob = bpy.data.objects.new("SM_CaveGasJet", me)
bpy.context.scene.collection.objects.link(ob)
ob.select_set(True)
bpy.context.view_layer.objects.active = ob
bpy.ops.export_scene.fbx(filepath=os.path.join(ART, "SM_CaveGasJet.fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                         mesh_smooth_type="FACE", colors_type="LINEAR", add_leaf_bones=False, bake_anim=False)
print("tris", 2 * len(faces))

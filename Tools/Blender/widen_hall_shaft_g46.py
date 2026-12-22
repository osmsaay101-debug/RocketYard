"""
G-46: the shaft hole in the floor of the volcano's hall, from 280 x 280 cm to 370 x 330 cm, for the wide cage of the daily cave.

The vertices round the hole are moved apart (everything further than 3.2 m from its middle and everything above knee height stays), so the
rock, its colours and the walls of the hole stay as they were. Changes SM_Cave_CentralHall.fbx and its collision, SM_Cave_CentralHall_Col.fbx;
then: Tools/UE5/import_mine_g37.py import SM_Cave_CentralHall

  blender --background --factory-startup --python Tools/Blender/widen_hall_shaft_g46.py
"""
import os
import bpy

OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Art", "MainIsland", "Mine"))
OLD, NEW, STILL = 1.40, (1.85, 1.65), 3.20                                         # half sizes in metres

for name in ("SM_Cave_CentralHall", "SM_Cave_CentralHall_Col"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), colors_type="LINEAR")
    ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me = ob.data
    hole = [v.co for v in me.vertices if v.co.z < 0.05 and max(abs(v.co.x), abs(v.co.y)) < 2.0]
    before = min(max(abs(c.x), abs(c.y)) for c in hole)
    if before > OLD + 0.1:
        raise SystemExit("[HALL] %s: the hole is wide already (%.2f)" % (name, before))
    for v in me.vertices:
        r = max(abs(v.co.x), abs(v.co.y))
        t = min(1.0, max(0.0, (STILL - r) / (STILL - OLD))) * min(1.0, max(0.0, (1.0 - v.co.z) / 0.6))
        v.co.x *= 1 + (NEW[0] / OLD - 1) * t
        v.co.y *= 1 + (NEW[1] / OLD - 1) * t
    near = [v.co for v in me.vertices if v.co.z < 0.05]
    lo, hi = [min(v.co[i] for v in me.vertices) * 100 for i in range(3)], [max(v.co[i] for v in me.vertices) * 100 for i in range(3)]
    print("[HALL] %s: hole edge was %.2f, now x %.2f y %.2f; bounds %s %s; colours %s" % (
        name, before, min(abs(c.x) for c in near if abs(c.y) < 1.2), min(abs(c.y) for c in near if abs(c.x) < 1.2), [round(x) for x in lo], [round(x) for x in hi],
        [(a.name, a.data_type) for a in me.color_attributes]))
    ob.name = name
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)

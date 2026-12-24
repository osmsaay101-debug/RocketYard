"""
G-124: the parallel bars 9 cm further apart (centres x +-0.275 -> +-0.32 m): Koca's hips did not fit between them.
Works on G-27's finished SM_Dorm_Gym_ParallelBars.fbx: each side moves out as it is, only the braces between them get longer. Texture and
UVs stay. Leaves a model alone that is wide already.

  blender --background --factory-startup --python Tools/Blender/widen_bars_g124.py
  then: Tools/UE5/place_dorm_west_g27.py import SM_Dorm_Gym_ParallelBars
"""
import os

import bpy
from mathutils import Matrix

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Art", "DormIsland", "SM_Dorm_Gym_ParallelBars.fbx")
OLD, NEW, INNER = 0.275, 0.32, 0.13                         # centres of the bars; the feet begin further out than INNER

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=PATH, axis_forward="X", axis_up="Z")
ob = next(o for o in bpy.data.objects if o.type == "MESH")
me = ob.data
me.transform(ob.matrix_world)
ob.matrix_world = Matrix()
top = max(v.co.z for v in me.vertices)
bar = [v.co.x for v in me.vertices if v.co.z > top - 0.06 and abs(v.co.y) > 1.05 and v.co.x > 0]
at = (min(bar) + max(bar)) / 2
print("[G124] top %.3f, bar centre %.4f, %d vertices, %d faces" % (top, at, len(me.vertices), len(me.polygons)))
if abs(at - OLD) < 0.01:
    for v in me.vertices:
        v.co.x += (NEW - OLD) * max(-1.0, min(1.0, v.co.x / INNER))
    ob.name = "SM_Dorm_Gym_ParallelBars"
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=PATH, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    print("[G124] widened, x %.3f..%.3f" % (min(v.co.x for v in me.vertices), max(v.co.x for v in me.vertices)))
else:
    print("[G124] left alone")

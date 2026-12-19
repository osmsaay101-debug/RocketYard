"""G-30: light far copies of the eight cliff pieces of the dorm island (SourceArt/Art/DormIsland/LOD/<name>_LOD1.fbx).

  blender --background --factory-startup --python <this file> -- [piece numbers]

The vertices on the border of a piece do not move, so a near piece and a far one still meet without a gap.
"""
import os
import sys
import bpy
import numpy as np

SRC = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../SourceArt/Art/DormIsland"))
KEEP = 0.45


def border(me):
    n = np.zeros(len(me.edges), int)
    for p in me.polygons:
        for k in p.edge_keys:
            n[index[k]] += 1
    return {v for e in me.edges if n[e.index] == 1 for v in e.vertices}


for k in [int(a) for a in sys.argv[sys.argv.index("--") + 1:]] or range(1, 9):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name = "SM_DormIsland_Cliff_%02d" % k
    bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, name + ".fbx"), use_manual_orientation=True, axis_forward="X", axis_up="Z")
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.transform_apply()
    me = ob.data
    index = {e.key: e.index for e in me.edges}
    b = border(me)
    old = {tuple(np.round(me.vertices[v].co, 3)) for v in b}
    box = np.array([v.co for v in me.vertices])
    full = ob.copy()
    full.data = me.copy()
    bpy.context.scene.collection.objects.link(full)
    full.select_set(False)
    g = ob.vertex_groups.new(name="free")
    g.add([v.index for v in me.vertices if v.index not in b], 1.0, "REPLACE")
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio, m.vertex_group, m.vertex_group_factor = KEEP, "free", 10.0
    tris = len(me.polygons)
    bpy.ops.object.modifier_apply(modifier="d")
    me = ob.data
    me.shade_smooth()
    t = ob.modifiers.new("n", "DATA_TRANSFER")                                    # the light falls on it as on the full piece
    t.object, t.use_loop_data, t.data_types_loops, t.loop_mapping = full, True, {"CUSTOM_NORMAL"}, "POLYINTERP_NEAREST"
    bpy.ops.object.modifier_apply(modifier="n")
    me = ob.data
    now = np.array([v.co for v in me.vertices])
    have = {tuple(np.round(q, 3)) for q in now}
    ob.name = name
    os.makedirs(os.path.join(SRC, "LOD"), exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(SRC, "LOD", name + "_LOD1.fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X",
                             axis_up="Z", mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    print("[LOD] %s %d -> %d tris, border %d kept, %d lost, box %s %s -> %s %s, uv %d colour %d" % (
        name, tris, len(me.polygons), len(old), len(old - have), box.min(0).round(2), box.max(0).round(2), now.min(0).round(2), now.max(0).round(2), len(me.uv_layers), len(me.color_attributes)))

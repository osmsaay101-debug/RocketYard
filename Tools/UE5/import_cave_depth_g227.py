"""
G-227: the old wall lantern of the deeper corridor, from SourceArt/Art/DailyCave (made by Tools/Blender/build_cave_wall_lantern_g227.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_depth_g227.py"

Two slots: forged iron (M_CaveWallLantern, vertex colour R = worn edge, G = open to hollow, B = rust) and the flame, which wears M_CaveGas_Glow.
"""
import os
import sys

import unreal

sys.path.insert(0, unreal.SystemLibrary.get_project_directory() + "Tools/UE5")
import import_cave_props_g43 as g43  # noqa: E402

DEST = g43.DEST
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/DailyCave/"
EAL, TOOLS = g43.EAL, g43.TOOLS

IRON = """
float k = saturate((VC.b - 0.42 + (Fine.r - 0.5) * 0.9) * 2.4), worn = saturate(VC.r * 1.6 - 0.85 + (Fine.b - 0.5) * 0.5);
float3 c = lerp(float3(0.060, 0.056, 0.054), float3(0.150, 0.062, 0.024) * lerp(0.6, 1.25, Fine.g), k);
c = lerp(c, float3(0.24, 0.22, 0.20), worn * (1.0 - 0.6 * k)) * lerp(0.35, 1.0, VC.g);
Rough = lerp(lerp(0.52, 0.86, k), 0.38, worn);
Metal = 0.75 * (1.0 - 0.85 * k);
return c;
"""


def iron():
    if g43.again("M_CaveWallLantern", unreal.MaterialProperty.MP_BASE_COLOR, IRON):
        return
    g = g43.Graph("M_CaveWallLantern", used_with_instanced_static_meshes=True)
    uv = g.node("TextureCoordinate", u_tiling=2.0, v_tiling=2.0)
    fine = g.tex("/Game/Art/DormIsland/Textures/T_Dorm_Macro", "MASKS")
    assert g43.MEL.connect_material_expressions(uv, "", fine, "UVs")
    c = g.custom(IRON, (("Rough", 1), ("Metal", 1)), ("Fine", fine, "RGB"), ("VC", g.node("VertexColor"), ""))
    for prop, out in (("BASE_COLOR", "return"), ("ROUGHNESS", "Rough"), ("METALLIC", "Metal")):
        g.out(c, prop, out)
    g.save()


def mesh(name, slots, screens, parts, src=SRC):
    """One mesh without collision; slots = material paths"""
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.options = src + name + ".fbx", DEST, name, o
    t.replace_existing = t.automated = True
    t.save = False
    TOOLS.import_asset_tasks([t])
    m = unreal.load_asset(DEST + "/" + name)
    for i, s in enumerate(slots):
        m.set_material(i, unreal.load_asset(s))
    opt = unreal.StaticMeshReductionOptions()
    opt.auto_compute_lod_screen_size = False
    opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in zip(parts, screens)]
    sm.set_lods(m, opt)
    sm.set_lod_screen_sizes(m, list(screens))
    sm.remove_collisions(m)
    EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False)
    q = m.get_bounding_box()
    unreal.log_warning("VV [G227] %s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s slots %s" % (name, q.min.x, q.max.x, q.min.y, q.max.y, q.min.z, q.max.z,
        [m.get_num_triangles(i) for i in range(sm.get_lod_count(m))], [(str(x.material_slot_name), x.material_interface.get_name()) for x in m.static_materials]))


if __name__ == "__main__":
    iron()
    mesh("SM_CaveWallLantern", (DEST + "/M_CaveWallLantern", DEST + "/M_CaveGas_Glow"), (1.0, 0.09, 0.03), (1.0, 0.4, 0.14))

"""
G-76: silver, gold, diamond and emerald, from SourceArt/Art/MainIsland/Mine (made by Tools/Blender/build_cave_ores_g76.py) to /Game/Art/DailyCave.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_ores_g76.py [mats] [check]"

One material for all four, M_CaveOre: vector "Color" (the code sets it from DT_CaveLuck), scalars "Metal", "Shine" (roughness of the ore)
and "Glow". Vertex colour R = ore, G = open to hollow, B = tone of the facet (on rock: pale quartz). No new textures.
"""
import os
import sys

import unreal

sys.path.insert(0, unreal.SystemLibrary.get_project_directory() + "Tools/UE5")
import import_cave_props_g43 as g43  # noqa: E402

DEST, SRC, MINE = g43.DEST, g43.SRC, g43.MINE
EAL, MEL, TOOLS = g43.EAL, g43.MEL, g43.TOOLS
SCREENS = (1.0, 0.055, 0.022)
# colour (as in DT_CaveLuck), metal, roughness of the ore, glow
ORES = {"Silver": ((0.75, 0.85, 1.0), 0.45, 0.32, 0.03), "Gold": ((1.0, 0.62, 0.08), 0.50, 0.32, 0.04),
        "Diamond": ((0.25, 0.9, 1.0), 0.0, 0.10, 0.22), "Emerald": ((0.05, 1.0, 0.25), 0.0, 0.14, 0.18)}

CODE = """
float g = dot(BC, float3(0.35, 0.45, 0.2)), ore = step(0.5, VC.r), tone = saturate(VC.b), wide = saturate(VC.g);
float3 rock = lerp(g.xxx, BC, 0.55) * float3(0.36, 0.35, 0.36) * lerp(0.70, 1.20, ORM.z) * lerp(0.30, 1.0, wide);
rock = lerp(rock, float3(0.50, 0.48, 0.44) * lerp(0.55, 1.15, saturate(g * 2.0)), tone);
float lit = (pow(tone, 1.8) * 0.9 + 0.10) * (wide * 0.8 + 0.2);
float3 c = Color.rgb * lerp(Metal > 0.1 ? 0.40 : 0.07, 0.95, lit) * lerp(0.88, 1.08, saturate(g * 2.0));
Rough = lerp(ORM.y, Shine + 0.10 * (1.0 - wide), ore);
Metallic1 = ore * Metal;
Glowing = Color.rgb * (Glow * ore * lerp(0.25, 1.0, lit) + Edge * ore * Glow * 0.8);
Normal = normalize(lerp(Nrm, float3(Nrm.xy * 0.12, 1.0), ore));
return lerp(rock, c, ore);
"""


def log(m):
    unreal.log_warning("VV [G76] " + m)


def material():
    path = DEST + "/M_CaveOre"
    if EAL.does_asset_exist(path):                                                     # its nodes must not be deleted: only the code changes
        m = unreal.load_asset(path)
        MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR).set_editor_property("code", CODE)
        MEL.recompile_material(m)
        EAL.save_asset(path, only_if_is_dirty=False)
    else:
        g = g43.Graph("M_CaveOre")
        t = MINE + "Textures/T_Mine_Rock_"
        bc, orm, n = g.tex(t + "BC", "COLOR"), g.tex(t + "ORM", "MASKS"), g.tex(t + "N", "NORMAL")
        par = lambda name, v: g.node("ScalarParameter", parameter_name=name, default_value=v)
        c = g.custom(CODE, (("Rough", 1), ("Metallic1", 1), ("Glowing", 3), ("Normal", 3)), ("BC", bc, "RGB"), ("ORM", orm, "RGB"), ("Nrm", n, "RGB"),
                     ("VC", g.node("VertexColor"), ""), ("Edge", g.node("Fresnel", ("Normal", g.node("VertexNormalWS"), ""), exponent=3.0), ""),
                     ("Color", g.node("VectorParameter", parameter_name="Color", default_value=unreal.LinearColor(1, 0.62, 0.08, 1)), ""),
                     ("Metal", par("Metal", 0.75), ""), ("Shine", par("Shine", 0.3), ""), ("Glow", par("Glow", 0.1), ""))
        for prop, out in (("BASE_COLOR", "return"), ("ROUGHNESS", "Rough"), ("METALLIC", "Metallic1"), ("EMISSIVE_COLOR", "Glowing"), ("NORMAL", "Normal")):
            g.out(c, prop, out)
        g.out(orm, "AMBIENT_OCCLUSION", "R")
        g.save()
    for k, (color, metal, shine, glow) in ORES.items():
        name = "MI_CaveOre_" + k
        mi = unreal.load_asset(DEST + "/" + name) if EAL.does_asset_exist(DEST + "/" + name) else TOOLS.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, unreal.load_asset(path))
        MEL.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*color, 1))
        for p, v in (("Metal", metal), ("Shine", shine), ("Glow", glow)):
            MEL.set_material_instance_scalar_parameter_value(mi, p, v)
        MEL.update_material_instance(mi)
        EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False)


def meshes():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for k in ORES:
        n = "SM_CaveOre_" + k
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name, t.options = SRC + n + ".fbx", DEST, n, o
        t.replace_existing = t.automated = True
        t.save = False
        TOOLS.import_asset_tasks([t])
        mesh = unreal.load_asset(DEST + "/" + n)
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, unreal.load_asset(DEST + "/MI_CaveOre_" + k))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in zip((1.0, 0.45, 0.15), SCREENS)]
        sm.set_lods(mesh, opt)
        sm.set_lod_screen_sizes(mesh, list(SCREENS))
        sm.remove_collisions(mesh)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)


def check():
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for k in ORES:
        mesh = unreal.load_asset(DEST + "/SM_CaveOre_" + k)
        q = mesh.get_bounding_box()
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s slots %s" % (k, q.min.x, q.max.x, q.min.y, q.max.y, q.min.z, q.max.z,
            [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], [(str(m.material_slot_name), m.material_interface.get_name()) for m in mesh.static_materials]))


if __name__ == "__main__":
    if "check" not in sys.argv:
        material()
        if "mats" not in sys.argv:
            meshes()
    check()

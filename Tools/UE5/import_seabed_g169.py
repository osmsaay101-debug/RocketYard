"""G-169, G-174: brings in the sea floor that Tools/Blender/build_seabed_g169.py built. The map is not touched: URYIslandSafety lays both pieces out at
the origin of the world when the level begins (DT_IslandSafety, Seabed).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<full path>/import_seabed_g169.py [mats] [import]"
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_dorm_island_g29 as isle  # noqa: E402
from place_dorm_west_g27 import DEST, EAL, MATS  # noqa: E402

NATURE = "/Game/Art/MainIsland/Nature"
ART = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Art/"


def do_mats():
    """the beach's wet sand with the beach's soft patches, and the cliffs' rock where the vertex colour says so (red: rock, green: light in its cracks)"""
    g = isle.G("M_Dorm_Seabed")
    uv = g.node("TextureCoordinate")
    xy, _ = g.pos()
    sand, rock = g.set_of("WetSand", uv), g.set_of("CliffRock", g.op("Multiply", uv, 0.7))
    vc, stone = g.node("VertexColor"), g.node("Saturate")
    grain = g.op("Multiply", g.op("Subtract", rock[2], 0.75, "R"), 0.9)
    g.link(g.op("Add", g.op("Multiply", g.op("Subtract", g.op("Add", vc, grain, "R"), 0.45), 3.5), 0.5), stone)
    far, near = g.masks("T_Dorm_Macro", g.op("Divide", xy, 1820.0)), g.masks("T_Dorm_Macro", g.op("Divide", xy, 530.0))
    soft = g.tint(sand[0], (0.66, 0.66, 0.60), g.ramp(far, 0.35, 0.75, "R"), "RGB")
    soft = g.tint(soft, (0.80, 0.80, 0.74), g.ramp(near, 0.45, 0.8, "G"))
    hard = g.op("Multiply", rock[0], g.rgb(0.50, 0.54, 0.44), "RGB")
    g.out(g.op("Multiply", g.lerp(soft, hard, stone), vc, "", "G"), "BASE_COLOR")
    g.out(g.lerp(sand[1], rock[1], stone, "RGB", "RGB"), "NORMAL")
    g.out(g.lerp(sand[2], rock[2], stone, "G", "G"), "ROUGHNESS")
    g.out(g.op("Multiply", g.lerp(sand[2], rock[2], stone, "R", "R"), vc, "", "G"), "AMBIENT_OCCLUSION")
    g.save()


def do_import():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    old = unreal.load_asset(NATURE + "/SM_Nature_Seabed")
    for folder, src, name, mat in ((DEST, "DormIsland/", "SM_DormIsland_Seabed", unreal.load_asset(MATS + "/M_Dorm_Seabed")),
                                   (NATURE, "MainIsland/Nature/", "SM_Nature_Seabed_Slope", old.get_material(0))):
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = ART + src + name + ".fbx", folder, name
        t.replace_existing = t.automated = True
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        q = o.static_mesh_import_data
        q.combine_meshes, q.generate_lightmap_u_vs, q.auto_generate_collision = True, False, False
        q.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        q.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        t.options = o
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        mesh = unreal.load_asset(folder + "/" + name)
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, mat)
        sm.remove_collisions(mesh)
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        EAL.save_asset(folder + "/" + name, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        unreal.log_warning("VV %s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f, %d tris, %s" % (name, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z,
                                                                                    mesh.get_num_triangles(0), mat.get_name()))


if __name__ == "__main__":
    want = [a for a in sys.argv[1:] if a in ("mats", "import")] or ["mats", "import"]
    for step in want:
        {"mats": do_mats, "import": do_import}[step]()

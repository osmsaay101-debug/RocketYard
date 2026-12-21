"""
G-45: lift and stations of the daily cave, from SourceArt/Art/MainIsland/Mine (made by Tools/Blender/build_cave_elevator_g45.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_elevator_g45.py [SM_...]"

Without names everything is imported. Every LOD is a model of its own; collision is boxes only; the materials are the ones of the mine,
the roadside and the old lift cage. No new textures or materials.
"""
import os
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
SRC = ROOT + "SourceArt/Art/MainIsland/Mine/"
DEST = "/Game/Art/DailyCave"
MINE, ROAD, DORM = "/Game/Art/MainIsland/Mine/", "/Game/Art/MainIsland/Roadside/", "/Game/Art/DormIsland/"
EAL = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
V = unreal.Vector
BIG, SMALL = (1.0, 0.42, 0.13), (1.0, 0.28, 0.09)
# mesh: screen sizes of the LODs, collision boxes in cm (centre, size)
MESHES = {
    "SM_CaveCage": (BIG, [((0, 0, 4), (340, 300, 8)),                                      # floor
                          ((0, 143.5, 140), (314, 13, 264)), ((0, -143.5, 140), (314, 13, 264)), ((-163.5, 0, 140), (13, 300, 264)),      # walls
                          ((163, 142.75, 145), (14, 14.5, 290)), ((163, -142.75, 145), (14, 14.5, 290)),                                 # front posts
                          ((0, 0, 283.5), (340, 300, 23)),                                 # roof
                          ((-129, 0, 35), (54, 132, 54))]),                                # buffer stop
    "SM_CaveCage_Lever": (SMALL, [((13, 0, 0), (30, 36, 51))]),
    "SM_CaveStation_Deck": (BIG, [((408, 0, -3), (464, 660, 22)), ((197.5, 230, 63), (14, 188, 110)), ((197.5, -230, 63), (14, 188, 110))]),
    "SM_CaveChute": (BIG, [((-4.5, 0, 27), (139, 160, 54)), ((-115, 0, 37.5), (92, 130, 75)), ((-160, 72, 80), (13, 13, 160)), ((-160, -72, 80), (13, 13, 160)),
                           ((-160, 0, 145), (14, 160, 50)), ((-158, 0, 189), (20, 42, 42))]),
    "SM_CaveChute_Cradle": (SMALL, [((62, 0, -3.5), (124, 112, 7)), ((62, 53, 5), (124, 6, 12)), ((62, -53, 5), (124, 6, 12))]),
}
SLOTS = {"M_Mine_Timber": MINE + "Materials/MI_Mine_Timber", "M_Mine_Cage": MINE + "Materials/MI_Mine_Cage", "M_Road_Props": ROAD + "Materials/MI_Road_Props",
         "M_Road_ChainLink": ROAD + "Materials/M_Road_ChainLink", "M_Dorm_LampGlow": DORM + "Materials/M_Dorm_LampGlow"}


def log(m):
    unreal.log_warning("VV [G45] " + m)


def do_import(only):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, (screen, boxes) in MESHES.items():
        if only and n not in only:
            continue
        path = DEST + "/" + n
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        if EAL.does_asset_exist(path):
            EAL.delete_asset(path)
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name, t.options = SRC + n + ".fbx", DEST, n, o
        t.replace_existing = t.automated = True
        t.save = False
        TOOLS.import_asset_tasks([t])
        mesh = unreal.load_asset(path)
        for i, m in enumerate(mesh.static_materials):
            mesh.set_material(i, unreal.load_asset(SLOTS[str(m.material_slot_name)]))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(1.0, screen[0])]
        sm.set_lods(mesh, opt)
        for i in (1, 2):
            if sm.import_lod(mesh, i, SRC + "%s_LOD%d.fbx" % (n, i)) != i:
                log("%s: LOD%d did not import" % (n, i))
        sm.set_lod_screen_sizes(mesh, list(screen))
        slots = [str(m.material_slot_name) for m in mesh.static_materials]
        used = []
        for lod in range(sm.get_lod_count(mesh)):
            row = [slots[sm.get_lod_material_slot(mesh, lod, i)] for i in range(mesh.get_num_sections(lod))]
            used.append([r.replace("M_", "", 1) for r in row])
            for i, r in enumerate(row):
                if r == "M_Road_ChainLink":                                                # a masked shadow costs more than it shows
                    sm.enable_section_cast_shadow(mesh, False, lod, i)
        sm.remove_collisions(mesh)
        agg, out = unreal.KAggregateGeom(), []
        for c, s in boxes:
            b = unreal.KBoxElem()
            for k, v in (("center", V(*c)), ("x", s[0]), ("y", s[1]), ("z", s[2])):
                b.set_editor_property(k, v)
            out.append(b)
        agg.set_editor_property("box_elems", out)
        body = mesh.get_editor_property("body_setup")
        body.set_editor_property("agg_geom", agg)
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        EAL.save_asset(path, only_if_is_dirty=False)
        q = mesh.get_bounding_box()
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s boxes %d" % (
            n, q.min.x, q.max.x, q.min.y, q.max.y, q.min.z, q.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], sm.get_simple_collision_count(mesh)))
        log("%s slots %s sections %s" % (n, [(str(m.material_slot_name), m.material_interface.get_name() if m.material_interface else None) for m in mesh.static_materials], used))


if __name__ == "__main__":
    assert all(os.path.exists(SRC + n + s + ".fbx") for n in MESHES for s in ("", "_LOD1", "_LOD2"))
    do_import([a for a in sys.argv[1:] if a in MESHES])

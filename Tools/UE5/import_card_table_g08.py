"""
G-08: the Pişti table of dorm cell 3 and its stool, from SourceArt/Art/DormIsland to /Game/Art/DormIsland (no map is opened or saved).
Built by Tools/Blender/build_card_table_g08.py. Same settings as import_dorm_cell_props_g47.py.

  (no word)  the shared textures and material, both meshes with LODs, box collision for the table, none for the stool
  check      sizes, triangles, LODs, collision, slots

  SM_Dorm_CardTable, SM_Dorm_CardStool     slot M_Dorm_CardTable = Materials/MI_Dorm_CardTable (parent M_Dorm_Baked)
  Textures/T_Dorm_CardTable_BC/_N/_ORM

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_card_table_g08.py"
"""
import sys

import unreal

SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/DormIsland/"
DEST = "/Game/Art/DormIsland"
MATS, TEXS, SET = DEST + "/Materials", DEST + "/Textures", "Dorm_CardTable"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
# name: LODs (part of the triangles, screen size), collision boxes in the file
MESHES = {
    "SM_Dorm_CardTable": (((1.0, 1.0), (0.45, 0.26), (0.16, 0.10), (0.05, 0.04)), 6),
    "SM_Dorm_CardStool": (((1.0, 1.0), (0.45, 0.16), (0.16, 0.07), (0.05, 0.03)), 0),
}


def log(m):
    unreal.log_warning("VV [G08] " + m)


def task(filename, folder, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, folder, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(folder + "/" + name)
    if not a:
        raise RuntimeError("[G08] not imported: " + name)
    return a


def save(a):
    EAL.save_loaded_asset(a, only_if_is_dirty=False)


def baked_set():
    C = unreal.TextureCompressionSettings
    path, tex = MATS + "/MI_" + SET, {}
    for k, c in (("BC", C.TC_DEFAULT), ("N", C.TC_NORMALMAP), ("ORM", C.TC_MASKS)):
        t = tex[k] = task(SRC + "Textures/T_%s_%s.png" % (SET, k), TEXS, "T_%s_%s" % (SET, k))
        t.set_editor_property("srgb", k == "BC")
        t.set_editor_property("compression_settings", c)
        if k == "ORM":
            t.set_editor_property("max_texture_size", 1024)                       # wear and shine do not need the full size
        save(t)
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_" + SET, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(MATS + "/M_Dorm_Baked"))
    for k, t in tex.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.set_material_instance_scalar_parameter_value(mi, "Brightness", 1.0)
    MEL.update_material_instance(mi)
    save(mi)
    return mi


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def do_import():
    sm, mi = editor(), baked_set()
    for n, (lods, boxes) in MESHES.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.one_convex_hull_per_ucx = True, False, boxes > 0, True
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        if EAL.does_asset_exist(DEST + "/" + n):                                   # a clean start: an import over a mesh keeps old slots and hulls
            EAL.delete_asset(DEST + "/" + n)
        mesh = task(SRC + n + ".fbx", DEST, n, o)
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, mi)
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
        sm.set_lods(mesh, opt)
        sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
        if not boxes:
            sm.remove_collisions(mesh)
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        save(mesh)


def check():
    sm = editor()
    for n, (_, boxes) in MESHES.items():
        mesh = unreal.load_asset(DEST + "/" + n)
        b = mesh.get_bounding_box()
        log("%s x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f tris %s hulls %d+%d of %d slots %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))],
            sm.get_convex_collision_count(mesh), sm.get_simple_collision_count(mesh), boxes,
            ["%s=%s" % (s.material_slot_name, s.material_interface.get_name() if s.material_interface else None) for s in mesh.static_materials]))


if "check" not in sys.argv[1:]:
    do_import()
check()

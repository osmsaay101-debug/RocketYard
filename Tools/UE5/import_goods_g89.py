"""
G-89: imports the cob of corn (model with a baked texture set) and fills DT_CaveOddities and DT_Tuktuk from Content/Data/*.csv.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_goods_g89.py [mesh] [table]"      (nothing = both)
"""
import sys

import unreal

DEST = "/Game/Art/Props/Goods"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = ROOT + "SourceArt/Art/Props/Goods/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
LODS = ((1.0, 1.0), (0.35, 0.10), (0.10, 0.04))


def log(m):
    unreal.log_warning("VV [G89] " + m)


def task(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    return unreal.load_asset(dest + "/" + name)


def do_mesh():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh = task(SRC + "SM_Goods_Corn.fbx", DEST, "SM_Goods_Corn", o)
    tex = {}
    for k in ("BC", "N", "ORM"):
        name = "T_Goods_Corn_" + k
        t = tex[k] = task(SRC + "Textures/" + name + ".png", DEST + "/Textures", name)
        if k != "BC":
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if k == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("srgb", False)
        EAL.save_asset(DEST + "/Textures/" + name, only_if_is_dirty=False)
    path = DEST + "/Materials/MI_Goods_Corn"
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_Goods_Corn", DEST + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"))
    for k, t in tex.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    mesh.set_material(0, mi)
    opt = unreal.StaticMeshReductionOptions()
    opt.auto_compute_lod_screen_size = False
    opt.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in LODS]
    sm.set_lods(mesh, opt)
    EAL.save_asset(DEST + "/SM_Goods_Corn", only_if_is_dirty=False)
    log("cob %s tris %s slots %d" % (mesh.get_bounding_box(), [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], len(mesh.static_materials)))


def do_table():
    lib = unreal.DataTableFunctionLibrary
    for n in ("DT_Tuktuk", "DT_CaveOddities"):
        table = unreal.load_asset("/Game/Data/" + n)
        ok = lib.fill_data_table_from_csv_file(table, ROOT + "Content/Data/%s.csv" % n)
        EAL.save_loaded_asset(table, False)
        log("%s ok=%s rows %s" % (n, ok, [str(r) for r in lib.get_data_table_row_names(table)]))
    table = unreal.load_asset("/Game/Data/DT_CaveOddities")
    for row, size, turn, path in zip(lib.get_data_table_row_names(table), *(lib.get_data_table_column_as_string(table, c) for c in ("Size", "MeshTurn", "Mesh"))):
        mesh = unreal.load_asset(str(path).strip("'\"").split(".")[0]) if str(row).startswith("Goods_") else None
        if str(row).startswith("Goods_"):
            b = mesh.get_bounding_box() if mesh else None
            log("%s body %s turn %s model %s" % (row, size, turn, "%.0f %.0f %.0f" % tuple((b.max - b.min).to_tuple()) if b else "MISSING"))


want = [a for a in sys.argv[1:] if a in ("mesh", "table")] or ["mesh", "table"]
for w in want:
    globals()["do_" + w]()

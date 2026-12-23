"""
G-82: imports what the levels put on the axe and on the corn basket, the two icons of the upgrade screen, and DT_ToolUpgrades.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_tool_levels_g82.py [mesh] [icons] [table]"      (nothing = all)
"""
import sys

import unreal

DEST = "/Game/Art/Tools/Upgrades"
UI = "/Game/UI/Theme/IronBrass"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


def log(m):
    unreal.log_warning("VV [G82] " + m)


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
    src = ROOT + "SourceArt/Art/Tools/Upgrades/"
    for kind, lods in (("Axe", ((1.0, 1.0), (0.45, 0.12))), ("Basket", ((1.0, 1.0), (0.45, 0.20), (0.14, 0.08)))):
        for lv in (2, 3, 4, 5):
            short = "Upg_%s_Lv%d" % (kind, lv)
            o = unreal.FbxImportUI()
            o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
            d = o.static_mesh_import_data
            d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
            d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
            mesh = task(src + "SM_%s.fbx" % short, DEST, "SM_" + short, o)
            path = DEST + "/Materials/MI_" + short
            mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_" + short, DEST + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            MEL.set_material_instance_parent(mi, unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"))
            for k in ("BC", "N", "ORM"):
                name = "T_%s_%s" % (short, k)
                t = task(src + "Textures/" + name + ".png", DEST + "/Textures", name)
                if k != "BC":
                    t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if k == "N" else unreal.TextureCompressionSettings.TC_MASKS)
                    t.set_editor_property("srgb", False)
                EAL.save_asset(DEST + "/Textures/" + name, only_if_is_dirty=False)
                MEL.set_material_instance_texture_parameter_value(mi, k, t)
            MEL.update_material_instance(mi)
            EAL.save_asset(path, only_if_is_dirty=False)
            mesh.set_material(0, mi)
            opt = unreal.StaticMeshReductionOptions()
            opt.auto_compute_lod_screen_size = False
            opt.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in lods]
            sm.set_lods(mesh, opt)
            EAL.save_asset(DEST + "/SM_" + short, only_if_is_dirty=False)
            b = mesh.get_bounding_box()
            log("%s %s..%s tris %s" % (short, [round(v, 1) for v in b.min.to_tuple()], [round(v, 1) for v in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))]))


def do_icons():
    for name in ("T_Icon_IB_Hoe", "T_Icon_IB_CornBasket"):
        t = task(ROOT + "SourceArt/UI/Theme/IronBrass/" + name + ".png", UI, name)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        EAL.save_asset(UI + "/" + name, only_if_is_dirty=False)
        log("icon %s %dx%d" % (name, t.blueprint_get_size_x(), t.blueprint_get_size_y()))


def do_table():
    lib = unreal.DataTableFunctionLibrary
    table = unreal.load_asset("/Game/Data/DT_ToolUpgrades")
    ok = lib.fill_data_table_from_csv_file(table, ROOT + "Content/Data/DT_ToolUpgrades.csv")
    EAL.save_loaded_asset(table, False)
    log("table ok=%s %s" % (ok, [(str(r), *(str(lib.get_data_table_column_as_string(table, c)[i]) for c in ("Price", "DigWider", "ChopPower", "BasketMore"))) for i, r in enumerate(lib.get_data_table_row_names(table))]))


want = [a for a in sys.argv[1:] if a in ("mesh", "icons", "table")] or ["mesh", "icons", "table"]
for w in want:
    globals()["do_" + w]()

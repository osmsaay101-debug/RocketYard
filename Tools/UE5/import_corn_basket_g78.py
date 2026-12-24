"""
G-78: imports the corn basket and its bench (models with baked textures), fills DT_CaveOddities from its csv,
and puts the bench with the baskets into the farm shed of Map_Island_Main.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_corn_basket_g78.py [mesh] [table] [map]"      (nothing = all)
"""
import sys

import unreal

DEST = "/Game/Art/Props/Goods"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = ROOT + "SourceArt/Art/Props/Goods/"
EAL, MEL, MATH = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MathLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
MODELS = {"Goods_CornBasket": ((1.0, 1.0), (0.45, 0.20), (0.14, 0.07)), "Farm_BasketRack": ((1.0, 1.0), (0.4, 0.15))}
AT = unreal.Vector(178, -178, 4)                                                                   # in the shed: beside the doorway, along the wall with the window


def log(m):
    unreal.log_warning("VV [G78] " + m)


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
    for short, lods in MODELS.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = task(SRC + "SM_%s.fbx" % short, DEST, "SM_" + short, o)
        path = DEST + "/Materials/MI_" + short
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_" + short, DEST + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"))
        for k in ("BC", "N", "ORM"):
            name = "T_%s_%s" % (short, k)
            t = task(SRC + "Textures/" + name + ".png", DEST + "/Textures", name)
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


def do_table():
    lib = unreal.DataTableFunctionLibrary
    table = unreal.load_asset("/Game/Data/DT_CaveOddities")
    ok = lib.fill_data_table_from_csv_file(table, ROOT + "Content/Data/DT_CaveOddities.csv")
    EAL.save_loaded_asset(table, False)
    names = [str(r) for r in lib.get_data_table_row_names(table)]
    log("table ok=%s, %d rows, baskets %s" % (ok, len(names), [(n, c) for n, c in zip(names, lib.get_data_table_column_as_string(table, "BasketFor")) if str(c) != "None"]))


def do_map():
    unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    everybody = actors.get_all_level_actors()
    shed = [a for a in everybody if a.get_actor_label() == "WorkFarm_Shed"][0]
    for a in [a for a in everybody if isinstance(a, unreal.FarmBasketRack)]:
        actors.destroy_actor(a)
    at = MATH.transform_location(shed.get_actor_transform(), AT)
    rack = actors.spawn_actor_from_class(unreal.FarmBasketRack, at, unreal.Rotator(0, 0, shed.get_actor_rotation().yaw))
    rack.set_actor_label("WorkFarm_BasketRack")
    rack.set_folder_path(shed.get_folder_path())
    ok = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("bench at %s yaw %.0f, saved %s" % ([round(v) for v in at.to_tuple()], rack.get_actor_rotation().yaw, ok))


want = [a for a in sys.argv[1:] if a in ("mesh", "table", "map")] or ["mesh", "table", "map"]
for w in want:
    globals()["do_" + w]()

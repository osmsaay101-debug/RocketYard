"""
G-79: imports the tuktuk (models with baked textures, far versions, simple collision), its two sounds and its two tables.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_tuktuk_g79.py [mesh] [sound] [table]"      (nothing = all)
"""
import os
import sys

import unreal

DEST = "/Game/Art/Props/Tuktuk"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = ROOT + "SourceArt/Art/Props/Tuktuk/"
PARENT = "/Game/Art/DormIsland/Materials/M_Dorm_Baked"
EAL, MEL, V = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.Vector
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
BIG, SMALL = ((1.0, 1.0), (0.45, 0.34), (0.16, 0.14), (0.05, 0.05)), ((1.0, 1.0), (0.40, 0.14), (0.12, 0.06))
# centre x y z, size x y z (cm)
CAB = [(46, 0, 41, 104, 118, 8), (121, 0, 72, 46, 112, 70), (16, 0, 60, 42, 102, 32), (-6, 0, 112, 5, 114, 130), (41, 0, 188, 122, 126, 9),
       (76, 50, 145, 8, 8, 84), (76, -50, 145, 8, 8, 84), (-96, 0, 44, 150, 62, 28), (-95, 56, 28, 56, 16, 50), (-95, -56, 28, 56, 16, 50)]
BED = [(-96, 0, 62, 154, 142, 8), (-96, 69, 86, 154, 5, 44), (-96, -69, 86, 154, 5, 44), (-22, 0, 102, 5, 136, 76)]
MESHES = {"Cab": (BIG, CAB), "Bed": (BIG, BED), "Gate": (BIG, []), "Steer": (BIG, []), "Wheel": (BIG, []),
          "Load_Log": (SMALL, []), "Load_Corn": (SMALL, []), "Load_Fish": (SMALL, []), "Load_Stone": (SMALL, []), "Load_Crate": (SMALL, [])}


def log(m):
    unreal.log_warning("VV [G79] " + m)


def task(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    if not a:
        log("FAILED %s" % name)
    return a


def material(n):
    tex = {}
    for k in ("BC", "N", "ORM"):
        name = "T_Tuktuk_%s_%s" % (n, k)
        t = tex[k] = task(SRC + "Textures/" + name + ".png", DEST + "/Textures", name)
        if k != "BC":
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if k == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("srgb", False)
        EAL.save_asset(DEST + "/Textures/" + name, only_if_is_dirty=False)
    path = DEST + "/Materials/MI_Tuktuk_" + n
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_Tuktuk_" + n, DEST + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(PARENT))
    for k, t in tex.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


def do_mesh():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, (lods, boxes) in MESHES.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        path = DEST + "/SM_Tuktuk_" + n
        if EAL.does_asset_exist(path):
            EAL.delete_asset(path)
        mesh = task(SRC + "SM_Tuktuk_%s.fbx" % n, DEST, "SM_Tuktuk_" + n, o)
        mesh.set_material(0, material(n))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
        sm.set_lods(mesh, opt)
        sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
        sm.remove_collisions(mesh)
        agg, elems = unreal.KAggregateGeom(), []
        for x, y, z, sx, sy, sz in boxes:
            b = unreal.KBoxElem()
            for k, v in (("center", V(x, y, z)), ("x", sx), ("y", sy), ("z", sz)):
                b.set_editor_property(k, v)
            elems.append(b)
        agg.set_editor_property("box_elems", elems)
        body = mesh.get_editor_property("body_setup")
        body.set_editor_property("agg_geom", agg)
        EAL.save_asset(path, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s size %.0f %.0f %.0f .. %.0f %.0f %.0f, tris %s, slots %d, boxes %d" % (n, b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z,
            [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], len(mesh.static_materials), len(boxes)))


def do_sound():
    for n in ("SFX_Tuktuk_Engine_Loop", "SFX_Tuktuk_Horn"):
        w = task(ROOT + "SourceArt/Audio/Environment/%s.wav" % n, "/Game/Audio/Environment", n)
        w.set_editor_property("looping", n.endswith("_Loop"))
        like = unreal.load_asset("/Game/Audio/Environment/SFX_Farm_Hoe")
        if like:                                                                                    # the same volume slider as the other effects
            w.set_editor_property("sound_class_object", like.get_editor_property("sound_class_object"))
        EAL.save_asset("/Game/Audio/Environment/" + n, only_if_is_dirty=False)
        log("%s %.2f s, class %s" % (n, w.get_editor_property("duration"), w.get_editor_property("sound_class_object")))


def do_table():
    lib = unreal.DataTableFunctionLibrary
    for n, struct in (("DT_Tuktuk", "TuktukRow"), ("DT_TuktukGoods", "TuktukGoodsRow")):
        path = "/Game/Data/" + n
        table = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
        if not table:
            f = unreal.DataTableFactory()
            f.struct = unreal.load_object(None, "/Script/RocketYard." + struct)
            table = TOOLS.create_asset(n, "/Game/Data", unreal.DataTable, f)
        ok = lib.fill_data_table_from_csv_file(table, ROOT + "Content/Data/%s.csv" % n)
        EAL.save_loaded_asset(table, False)
        log("%s ok=%s rows %s" % (n, ok, [str(r) for r in lib.get_data_table_row_names(table)]))
        if n == "DT_Tuktuk":
            log("park %s yaw %s capacity %s" % tuple(lib.get_data_table_column_as_string(table, c) for c in ("Park", "ParkYaw", "Capacity")))


want = [a for a in sys.argv[1:] if a in ("mesh", "sound", "table")] or ["mesh", "sound", "table"]
for w in want:
    globals()["do_" + w]()

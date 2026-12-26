"""
G-173: the pieces of the rocket rig's tasks (Tools/Blender/build_rocket_tasks_g173.py) to /Game/Art/Tactile, the details of the rocket's twelve
parts (Tools/Blender/build_rocket_detail_g173.py) to /Game/Art/Rocket/Detail, and DT_RocketParts with the task of every part. The classes place the
models themselves (ARocketTaskView, ARocketSiteBase, ARocketPrelaunchFX); no map is opened or saved.

  (no word)  all of it: textures, materials, meshes with LODs, the table. No collision but for the pumps (BOXES): nothing here is hit by [E]
  tasks / detail / table   only that
  only=SM_Task_Peg,..      only these meshes, no textures
  check      sizes, triangles, LODs, slots

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_rocket_g173.py"
"""
import glob
import os
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
EAL, MEL, TSC = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.TextureCompressionSettings
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
BAKED = "/Game/Art/DormIsland/Materials/M_Dorm_Baked"
WORDS = [a for a in sys.argv[1:] if "=" not in a]
ONLY = next((a[5:].split(",") for a in sys.argv[1:] if a.startswith("only=")), None)
TASKS, DETAIL = "/Game/Art/Tactile", "/Game/Art/Rocket/Detail"
SMALL, BOARD = ((1.0, 1.0), (0.45, 0.10), (0.15, 0.03)), ((1.0, 1.0), (0.45, 0.32), (0.15, 0.10))
HULL = ((1.0, 1.0), (0.50, 0.55), (0.22, 0.25), (0.08, 0.10))                       # as the parts of G-53 they sit on
BOARDS = ("RivetSheet", "PanelFrame", "Panel", "SandPlate", "HoistFrame", "Manifold", "StrapBed", "CableBoard", "SwitchBox")
# the pumps stand at the height of a body: middle, size and yaw of a box for each (cm, rocket coordinates)
BOXES = {
    "SM_RocketDetail_07": ((-201.8, 72.4, 115.2, 20, 39, 36, 159.9), (201.8, -72.4, 115.2, 20, 39, 36, -20.1), (-72.2, -201.9, 115.2, 20, 39, 36, -110.1)),
    "SM_RocketDetail_10": ((-49.7, 145.3, 73.7, 39, 67, 85, 112.0), (59.4, 139.9, 73.2, 40, 60, 77, 67.0), (-147.6, -65.0, 86.2, 32, 31, 68, -158.7)),
}
# source folder, textures and materials: name -> (texture's name, largest colour/normal, largest ORM, two-sided)
SETS = {
    "tasks": ("SourceArt/Art/Tactile/", TASKS, "SM_Task_*.fbx", {"MI_Tactile_TasksA": ("T_Tactile_TasksA", 2048, 1024, False), "MI_Tactile_TasksB": ("T_Tactile_TasksB", 2048, 1024, False)}),
    "detail": ("SourceArt/Art/Rocket/Detail/", DETAIL, "SM_RocketDetail_*.fbx", {"MI_RocketDetail": ("T_RocketDetail", 2048, 1024, True)}),
}


def say(m):
    unreal.log_warning("VV [G173] " + m)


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
        say("FAILED %s" % name)
    return a


def save(a):
    EAL.save_loaded_asset(a, only_if_is_dirty=False)


def material(src, folder, name, texture, size, orm, two_sided):
    path = folder + "/Materials/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, folder + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(BAKED))
    for k in ("BC", "N", "ORM"):
        t = task(src + "Textures/%s_%s.png" % (texture, k), folder + "/Textures", "%s_%s" % (texture, k))
        t.set_editor_property("srgb", k == "BC")
        t.set_editor_property("compression_settings", {"BC": TSC.TC_DEFAULT, "N": TSC.TC_NORMALMAP, "ORM": TSC.TC_MASKS}[k])
        t.set_editor_property("max_texture_size", orm if k == "ORM" else size)
        save(t)
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    if two_sided:                                                                  # nozzles, bowls and sheets are seen from inside too
        o = mi.get_editor_property("base_property_overrides")
        o.set_editor_property("override_two_sided", True)
        o.set_editor_property("two_sided", True)
        mi.set_editor_property("base_property_overrides", o)
    MEL.update_material_instance(mi)
    save(mi)


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def meshes(which):
    src, folder, files, mats = SETS[which]
    for f in sorted(glob.glob(ROOT + src + files)):
        n = os.path.basename(f)[:-4]
        if not ONLY or n in ONLY:
            yield f, n, folder, mats


def do_import(which):
    src, folder, _, mats = SETS[which]
    if not ONLY:
        for name, args in mats.items():
            material(ROOT + src, folder, name, *args)
    sm = editor()
    for f, n, _, _ in meshes(which):
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = task(f, folder, n, o)                                               # written over, never deleted: the classes hold them
        if not mesh:
            continue
        for i, m in enumerate(mesh.static_materials):
            mesh.set_material(i, unreal.load_asset(folder + "/Materials/MI_" + str(m.material_slot_name)[2:]))
        lods = HULL if which == "detail" else BOARD if n[8:] in BOARDS else SMALL
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
        sm.set_lods(mesh, opt)
        sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
        sm.remove_collisions(mesh)
        agg, elems = unreal.KAggregateGeom(), []
        for x, y, z, sx, sy, sz, yaw in BOXES.get(n, ()):
            b = unreal.KBoxElem()
            for k, v in (("center", unreal.Vector(x, y, z)), ("rotation", unreal.Rotator(yaw=yaw)), ("x", sx), ("y", sy), ("z", sz)):
                b.set_editor_property(k, v)
            elems.append(b)
        agg.set_editor_property("box_elems", elems)
        body = mesh.get_editor_property("body_setup")
        body.set_editor_property("agg_geom", agg)
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        save(mesh)
    check(which)


def check(which):
    sm, total = editor(), 0
    for _, n, folder, _ in meshes(which):
        mesh = unreal.load_asset(folder + "/" + n)
        b = mesh.get_bounding_box()
        tris = [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))]
        total += tris[0]
        say("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s %s boxes %d" % (n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, tris, [m.material_interface.get_name() if m.material_interface else None for m in mesh.static_materials],
                                                                               len(mesh.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"))))
    say("%s: %d triangles" % (which, total))


def do_table():
    path = "/Game/Data/DT_RocketParts"
    table = unreal.load_asset(path)
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(table, ROOT + "Content/Data/DT_RocketParts.csv")
    say("DT_RocketParts: %s, tasks %s" % (ok, unreal.DataTableFunctionLibrary.get_data_table_column_as_string(table, "Task")))
    if ok:
        EAL.save_asset(path, only_if_is_dirty=False)


todo = [w for w in WORDS if w in ("tasks", "detail", "table")] or ["tasks", "detail", "table"]
for w in todo:
    if w != "table":
        check(w) if "check" in WORDS else do_import(w)
    elif "check" not in WORDS and not ONLY:
        do_table()
say("done")

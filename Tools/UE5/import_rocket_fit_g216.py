"""
G-216: what the twelve fitting games are worked with (Tools/Blender/build_rocket_fit_g216.py) to /Game/Art/Rocket/Fit. ARocketFitSpot places the
models itself; no map is opened or saved. No collision: nothing here is hit by [E].

  (no word)  all of it: textures, materials, meshes with LODs
  a / b / c  only the textures and materials of that set (and all meshes)
  only=SM_Fit_Gate,..   only these meshes, no textures
  check      sizes, triangles, LODs, slots

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_rocket_fit_g216.py"
"""
import glob
import os
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
SRC, FOLDER = ROOT + "SourceArt/Art/Rocket/Fit/", "/Game/Art/Rocket/Fit"
EAL, MEL, TSC = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.TextureCompressionSettings
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
BAKED = "/Game/Art/DormIsland/Materials/M_Dorm_Baked"
WORDS = [a for a in sys.argv[1:] if "=" not in a]
ONLY = next((a[5:].split(",") for a in sys.argv[1:] if a.startswith("only=")), None)
# share of the triangles, screen size: a board fills the screen of the one who works, for the others it is small
BOARD, PIECE, SMALL = ((1.0, 1.0), (0.5, 0.35), (0.2, 0.14), (0.07, 0.05)), ((1.0, 1.0), (0.5, 0.12), (0.2, 0.05), (0.08, 0.02)), ((1.0, 1.0), (0.45, 0.06), (0.18, 0.02))
TWO_SIDED = ("B", "C")                                                             # one looks into the nose rings, the nozzle and the cans
bad = 0


def say(m):
    unreal.log_warning("VV [G216] " + m)


def task(filename, folder, name, options=None):
    global bad
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, folder, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(folder + "/" + name)
    if not a:
        bad += 1
        say("FAILED %s" % name)
    return a


def save(a):
    EAL.save_loaded_asset(a, only_if_is_dirty=False)


def material(key):
    name, path = "MI_RocketFit_" + key, FOLDER + "/Materials/MI_RocketFit_" + key
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, FOLDER + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(BAKED))
    for k in ("BC", "N", "ORM"):
        n = "T_RocketFit_%s_%s" % (key, k)
        t = task(SRC + "Textures/%s.png" % n, FOLDER + "/Textures", n)
        t.set_editor_property("srgb", k == "BC")
        t.set_editor_property("compression_settings", {"BC": TSC.TC_DEFAULT, "N": TSC.TC_NORMALMAP, "ORM": TSC.TC_MASKS}[k])
        t.set_editor_property("max_texture_size", {"BC": 4096, "N": 2048, "ORM": 1024}[k])
        save(t)
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    if key in TWO_SIDED:
        o = mi.get_editor_property("base_property_overrides")
        o.set_editor_property("override_two_sided", True)
        o.set_editor_property("two_sided", True)
        mi.set_editor_property("base_property_overrides", o)
    MEL.update_material_instance(mi)
    save(mi)


def files():
    for f in sorted(glob.glob(SRC + "SM_Fit_*.fbx")):
        n = os.path.basename(f)[:-4]
        if not ONLY or n in ONLY:
            yield f, n


unreal.load_module("StaticMeshEditor")
sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
if "check" not in WORDS:
    for k in [w.upper() for w in WORDS if w in "abc"] or ([] if ONLY else ["A", "B", "C"]):
        material(k)
    for f, n in files():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = task(f, FOLDER, n, o)                                               # written over, never deleted: the class holds them
        if not mesh:
            continue
        for i, m in enumerate(mesh.static_materials):
            mesh.set_material(i, unreal.load_asset(FOLDER + "/Materials/MI_" + str(m.material_slot_name)[2:]))
        lods = BOARD if n.endswith(("Board", "TailSheet")) else PIECE if mesh.get_num_triangles(0) > 2000 else SMALL
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
        sm.set_lods(mesh, opt)
        sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
        sm.remove_collisions(mesh)
        nan = mesh.get_editor_property("nanite_settings")
        nan.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nan)
        save(mesh)

total = count = 0
for f, n in files():
    mesh = unreal.load_asset(FOLDER + "/" + n)
    if not mesh:
        bad += 1
        say("MISSING %s" % n)
        continue
    b = mesh.get_bounding_box()
    tris = [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))]
    mats = [m.material_interface.get_name() if m.material_interface else None for m in mesh.static_materials]
    boxes = sm.get_simple_collision_count(mesh)
    if None in mats or any(not str(m).startswith("MI_RocketFit_") for m in mats) or boxes:
        bad += 1
        say("WRONG %s" % n)
    count, total = count + 1, total + tris[0]
    say("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s %s" % (n[7:], b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, tris, mats))
say("%d meshes, %d triangles, %d faults. done" % (count, total, bad))

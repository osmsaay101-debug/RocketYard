"""
G-216: the scaffold, the helicopter with its load and the twelve parts to carry (Tools/Blender/build_rocket_delivery_g216.py) to /Game/Art/Rocket/Delivery,
the cleaned silo floor to /Game/Art/RocketSilo and the rocket's floor without a ladder to /Game/Art/Rocket/Scrap. No map is opened or saved.

  (no word)  everything that has files
  floors scaffold cargo heli drop   only that
  meshes     no textures and materials
  check      sizes, triangles, LODs, slots, collision

No collision on any of them but SM_RocketScrap_Floor2, which keeps the hull of SM_RocketScrap_Floor, and G-270 the scaffold and its planks:
a capsule along every bar and a box along every side of the stairs (RocketScaffold_bars.json, written by the Blender script). What one walks on
are boxes of RocketScaffold.cpp.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_rocket_delivery_g216.py"
"""
import json
import os
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
EAL, MEL, TSC = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.TextureCompressionSettings
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
BAKED, GLOW = "/Game/Art/DormIsland/Materials/M_Dorm_Baked", "/Game/Art/DormIsland/Materials/M_Dorm_LampGlow"
SRC, DEST = ROOT + "SourceArt/Art/Rocket/Delivery/", "/Game/Art/Rocket/Delivery"
BIG = ((1.0, 1.0), (0.50, 0.55), (0.22, 0.25), (0.08, 0.10))
MID = ((1.0, 1.0), (0.50, 0.40), (0.22, 0.16), (0.09, 0.06))
SMALL = ((1.0, 1.0), (0.45, 0.22), (0.15, 0.08))
# word: (texture set, largest colour/normal, largest ORM, {mesh: LODs})
SETS = {
    "scaffold": ("RocketScaffold", 4096, 2048, dict([("SM_RocketScaffold", ((1.0, 1.0), (0.55, 0.60), (0.28, 0.28), (0.12, 0.10)))] + [("SM_RocketFlap_%d" % i, MID) for i in (1, 2, 3)])),
    "cargo": ("RocketCargo", 4096, 2048, {"SM_RocketCargo_%02d" % i: MID for i in range(1, 13)}),
    "heli": ("DropHeli", 2048, 1024, {"SM_DropHeli_Body": BIG, "SM_DropHeli_Rotor": SMALL, "SM_DropHeli_Tail": SMALL}),
    "drop": ("RocketDrop", 2048, 1024, {"SM_RocketDrop_Pallet": SMALL, "SM_RocketDrop_Net": MID, "SM_RocketDrop_Chute": SMALL, "SM_RocketDrop_ChuteDown": SMALL, "SM_RocketDrop_Flare": SMALL}),
}
# mesh: (file, folder, the mesh whose materials it takes, hulls)
FLOORS = {
    "SM_RocketSilo_Floor": ("SourceArt/Art/RocketSilo/", "/Game/Art/RocketSilo", "/Game/Art/RocketSilo/SM_RocketMineSilo_Workshop", 0, ((1.0, 1.0),)),
    "SM_RocketScrap_Floor2": ("SourceArt/Art/Rocket/Scrap/", "/Game/Art/Rocket/Scrap", "/Game/Art/Rocket/Scrap/SM_RocketScrap_Floor", 1, BIG),
}


def say(m):
    unreal.log_warning("VV [G216] " + m)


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


def material(short, size, orm):
    name, folder = "MI_" + short, DEST + "/Materials"
    path = folder + "/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(BAKED))
    for k in ("BC", "N", "ORM"):
        t = task(SRC + "Textures/T_%s_%s.png" % (short, k), DEST + "/Textures", "T_%s_%s" % (short, k))
        t.set_editor_property("srgb", k == "BC")
        t.set_editor_property("compression_settings", {"BC": TSC.TC_DEFAULT, "N": TSC.TC_NORMALMAP, "ORM": TSC.TC_MASKS}[k])
        t.set_editor_property("max_texture_size", orm if k == "ORM" else size)
        save(t)
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    o = mi.get_editor_property("base_property_overrides")                          # cloth and sheets have one layer only
    o.set_editor_property("override_two_sided", True)
    o.set_editor_property("two_sided", True)
    mi.set_editor_property("base_property_overrides", o)
    MEL.update_material_instance(mi)
    save(mi)


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def mesh_in(sm, src, folder, n, lods, mats, hulls=0):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.one_convex_hull_per_ucx = True, False, hulls > 0, True
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh = task(src + n + ".fbx", folder, n, o)                                    # written over, never deleted: the classes hold them
    if not mesh:
        return
    for i, m in enumerate(mesh.static_materials):
        mesh.set_material(i, mats(str(m.material_slot_name)))
    if len(lods) > 1:
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
        sm.set_lods(mesh, opt)
        sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
    if not hulls:
        sm.remove_collisions(mesh)
    mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", ns)
    save(mesh)


def bars_in(n):
    """G-270: the collision lies where the bars lie, and nowhere else"""
    with open(SRC + "RocketScaffold_bars.json") as f:
        bars = json.load(f)[n]
    ML, V = unreal.MathLibrary, lambda v: unreal.Vector(*v)
    round_, flat = [], []
    for bar in bars["round"]:
        a, b, e = V(bar["a"]), V(bar["b"]), unreal.KSphylElem()
        way = b - a
        for k, v in (("center", (a + b) * 0.5), ("rotation", ML.make_rot_from_z(way)), ("radius", bar["r"]), ("length", max(0.1, way.length() - 2 * bar["r"]))):
            e.set_editor_property(k, v)
        round_.append(e)
    for bar in bars["flat"]:
        e = unreal.KBoxElem()
        for k, v in (("center", V(bar["at"])), ("rotation", ML.make_rot_from_xz(V(bar["x"]), V(bar["z"]))), ("x", 2 * bar["half"][0]), ("y", 2 * bar["half"][1]), ("z", 2 * bar["half"][2])):
            e.set_editor_property(k, v)
        flat.append(e)
    mesh = unreal.load_asset(DEST + "/" + n)
    body = mesh.get_editor_property("body_setup")
    agg = unreal.KAggregateGeom()
    agg.set_editor_property("sphyl_elems", round_)
    agg.set_editor_property("box_elems", flat)
    body.set_editor_property("agg_geom", agg)
    save(mesh)


def do_import(word, textures):
    sm = editor()
    if word == "floors":
        for n, (src, folder, like, hulls, lods) in FLOORS.items():
            old = {str(m.material_slot_name): m.material_interface for m in unreal.load_asset(like).static_materials}
            say("%s: slots of the old mesh %s" % (n, {k: v.get_name() if v else None for k, v in old.items()}))
            mesh_in(sm, ROOT + src, folder, n, lods, lambda s: old[s], hulls)
        return
    short, size, orm, meshes = SETS[word]
    if textures:
        material(short, size, orm)
    for n, lods in meshes.items():
        mesh_in(sm, SRC, DEST, n, lods, lambda s: unreal.load_asset(GLOW if s.endswith("LampGlow") else DEST + "/Materials/MI_" + short))
        if word == "scaffold":
            bars_in(n)


def check(word):
    sm = editor()
    for n in FLOORS if word == "floors" else SETS[word][3]:
        mesh = unreal.load_asset((FLOORS[n][1] if word == "floors" else DEST) + "/" + n)
        if not mesh:
            say("MISSING %s" % n)
            continue
        b = mesh.get_bounding_box()
        say("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s hulls %d+%d nanite %s slots %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))],
            sm.get_convex_collision_count(mesh), sm.get_simple_collision_count(mesh), mesh.get_editor_property("nanite_settings").get_editor_property("enabled"),
            ["%s=%s" % (s.material_slot_name, s.material_interface.get_name() if s.material_interface else None) for s in mesh.static_materials]))


todo = [w for w in sys.argv[1:] if w in SETS or w == "floors"] or [w for w in ["floors"] + list(SETS) if w == "floors" or os.path.exists(SRC + list(SETS[w][3])[0] + ".fbx")]
for w in todo:
    if "check" not in sys.argv:
        do_import(w, "meshes" not in sys.argv)
    check(w)
say("done")

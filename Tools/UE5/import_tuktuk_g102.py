"""
G-102: imports the bigger tuktuk of build_tuktuk_g102.py: seven models with baked textures, far versions and the collision from their files
(UCX_... in the fbx: the cab and the bed one can stand in, and the tailgate).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_tuktuk_g102.py [Cab] [Bed] ..."      (nothing = all)
"""
import sys

import unreal

DEST = "/Game/Art/Props/Tuktuk"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = ROOT + "SourceArt/Art/Props/Tuktuk/"
PARENT = "/Game/Art/DormIsland/Materials/M_Dorm_Baked"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
# (share of the triangles, screen size from which it is used)
BIG = ((1.0, 1.0), (0.45, 0.34), (0.16, 0.14), (0.05, 0.05))
SMALL = ((1.0, 1.0), (0.45, 0.16), (0.16, 0.07))
# far versions, number of collision hulls
MESHES = {"Cab": (BIG, 22), "Bed": (BIG, 6), "Gate": (BIG, 1), "Chain": (SMALL, 0), "Steer": (BIG, 0), "Helm": (SMALL, 0), "Wheel": (BIG, 0)}


def log(m):
    unreal.log_warning("VV [G102] " + m)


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


def do(n):
    lods, hulls = MESHES[n]
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.one_convex_hull_per_ucx = True, False, True
    d.auto_generate_collision = bool(hulls)                                                          # off = the UCX_ parts are left out too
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
    if not hulls:
        sm.remove_collisions(mesh)
    EAL.save_asset(path, only_if_is_dirty=False)
    b = mesh.get_bounding_box()
    agg = mesh.get_editor_property("body_setup").get_editor_property("agg_geom")
    got = len(agg.get_editor_property("convex_elems"))
    log("%s size %.1f %.1f %.1f .. %.1f %.1f %.1f, tris %s, slots %d, hulls %d%s" % (n, b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z,
        [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], len(mesh.static_materials), got, "" if got == hulls else "  WRONG, should be %d" % hulls))


unreal.load_module("StaticMeshEditor")
sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
for piece in [a for a in sys.argv[1:] if a in MESHES] or list(MESHES):
    do(piece)

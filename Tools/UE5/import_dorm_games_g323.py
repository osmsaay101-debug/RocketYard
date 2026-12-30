"""
G-323, G-324: the bağlama, the dart board and the dart (Tools/Blender/build_dorm_games_g323.py) from SourceArt/Art/DormIsland to /Game/Art/DormIsland.
No map is opened or saved. The two decor meshes they were taken out of come in again with import_dorm_cell_props_g47.py.

  SM_Dorm_Baglama     MI_Dorm_Baglama (parent M_Dorm_Baked), two boxes
  SM_Dorm_DartBoard   MI_Dorm_DartBoard, one box
  SM_Dorm_Dart        slot 0 MI_Dorm_Dart, slot 1 "Flights" = M_Dorm_DartFlight (vector "Tint", white = the baked grey-white), no collision

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<full path>/Tools/UE5/import_dorm_games_g323.py"      (word check: only the numbers)
"""
import sys

import unreal

SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/DormIsland/"
DEST = "/Game/Art/DormIsland"
MATS, TEXS = DEST + "/Materials", DEST + "/Textures"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
# name: LODs (part of the triangles, screen size), collision boxes in the file
MESHES = {
    "SM_Dorm_Baglama": (((1.0, 1.0), (0.45, 0.30), (0.15, 0.10)), 2),
    "SM_Dorm_DartBoard": (((1.0, 1.0), (0.50, 0.20)), 1),
    "SM_Dorm_Dart": (((1.0, 1.0), (0.40, 0.04)), 0),
}
FLIGHT = "M_Dorm_DartFlight"


def log(m):
    unreal.log_warning("VV [G323] " + m)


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
        raise RuntimeError("[G323] not imported: " + name)
    return a


def save(a):
    EAL.save_loaded_asset(a, only_if_is_dirty=False)


def baked_set(short):
    """T_<short>_BC/_N/_ORM and MI_<short>"""
    C = unreal.TextureCompressionSettings
    path, tex = MATS + "/MI_" + short, {}
    for k, c in (("BC", C.TC_DEFAULT), ("N", C.TC_NORMALMAP), ("ORM", C.TC_MASKS)):
        t = tex[k] = task(SRC + "Textures/T_%s_%s.png" % (short, k), TEXS, "T_%s_%s" % (short, k))
        t.set_editor_property("srgb", k == "BC")
        t.set_editor_property("compression_settings", c)
        if k == "ORM":
            t.set_editor_property("max_texture_size", 1024)                       # wear and shine do not need the full size
        save(t)
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_" + short, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(MATS + "/M_Dorm_Baked"))
    for k, t in tex.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.set_material_instance_scalar_parameter_value(mi, "Brightness", 1.0)
    MEL.update_material_instance(mi)
    save(mi)
    return mi, tex


def flight(tex):
    """The dart's own set, its colour times Tint: the code gives every player's darts their colour."""
    path = MATS + "/" + FLIGHT
    if EAL.does_asset_exist(path):                                                 # clearing the nodes of a material in use crashes: start clean, the path stays
        EAL.delete_asset(path)
    m = TOOLS.create_asset(FLIGHT, MATS, unreal.Material, unreal.MaterialFactoryNew())
    node = lambda cls, y, **p: MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -700, y)
    s = {}
    for i, (k, kind) in enumerate((("BC", "COLOR"), ("N", "NORMAL"), ("ORM", "MASKS"))):
        s[k] = node("TextureSampleParameter2D", 300 * i)
        s[k].set_editor_property("parameter_name", k)
        s[k].set_editor_property("texture", tex[k])
        s[k].set_editor_property("sampler_type", getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))
    tint = node("VectorParameter", -250)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -350, -100)
    assert MEL.connect_material_expressions(s["BC"], "RGB", mul, "A") and MEL.connect_material_expressions(tint, "", mul, "B")
    for n, pin, prop in ((mul, "", "BASE_COLOR"), (s["N"], "RGB", "NORMAL"), (s["ORM"], "R", "AMBIENT_OCCLUSION"), (s["ORM"], "G", "ROUGHNESS"), (s["ORM"], "B", "METALLIC")):
        assert MEL.connect_material_property(n, pin, getattr(unreal.MaterialProperty, "MP_" + prop)), prop
    MEL.recompile_material(m)
    save(m)
    return m


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def do_import():
    sm = editor()
    for n, (lods, boxes) in MESHES.items():
        mi, tex = baked_set(n[3:])
        mats = {"Flights": flight(tex)} if n == "SM_Dorm_Dart" else {}
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.one_convex_hull_per_ucx = True, False, boxes > 0, True
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        if EAL.does_asset_exist(DEST + "/" + n):                                   # a clean start: an import over a mesh keeps old slots and hulls
            EAL.delete_asset(DEST + "/" + n)
        mesh = task(SRC + n + ".fbx", DEST, n, o)
        for i, s in enumerate(mesh.static_materials):
            mesh.set_material(i, mats.get(str(s.material_slot_name), mi))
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
            ["%d:%s=%s" % (i, s.material_slot_name, s.material_interface.get_name() if s.material_interface else None) for i, s in enumerate(mesh.static_materials)]))


if "check" not in sys.argv:
    do_import()
check()

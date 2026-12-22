"""
G-47: the furniture and the lived-in things of the dorm cells, from SourceArt/Art/DormIsland to /Game/Art/DormIsland (no map is opened or saved).

  (no word)  textures, materials, meshes with LODs and simple collision
  check      sizes, triangles, LODs, collision, slots
  mats       also makes the two small materials again
  names      only those meshes, for example SM_PrisonBed SM_Dorm_CellDecor

Baked sets use M_Dorm_Baked (G-27). New: M_Dorm_CellBulb (slot "Bulb" of SM_Dorm_CellLamp, scalar "Glow", 0 = off, 1 = on) and M_Dorm_TapWater.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_dorm_cell_props_g47.py"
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
    "SM_PrisonBed": (((1.0, 1.0), (0.45, 0.34), (0.16, 0.14), (0.05, 0.05)), 3),
    "SM_PrisonSinkMirror": (((1.0, 1.0), (0.45, 0.30), (0.16, 0.13), (0.05, 0.05)), 4),
    "SM_ToiletBucket": (((1.0, 1.0), (0.45, 0.12), (0.15, 0.05)), 1),
    "SM_WallTPDispenser": (((1.0, 1.0), (0.40, 0.09), (0.12, 0.04)), 1),
    "SM_Dorm_CellLamp": (((1.0, 1.0), (0.45, 0.10), (0.15, 0.04)), 0),
    "SM_Dorm_CellLampCord": (((1.0, 1.0), (0.40, 0.20)), 0),
    "SM_Dorm_TapWater": (((1.0, 1.0),), 0),
    "SM_Dorm_CellDecor": (((1.0, 1.0), (0.50, 0.72), (0.22, 0.48)), 9),
}
BRIGHT = {"WallTPDispenser": 0.72}
NO_SET = ("SM_Dorm_TapWater",)


def log(m):
    unreal.log_warning("VV [G47] " + m)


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
        log("FAILED %s" % name)
    return a


def save(a):
    EAL.save_loaded_asset(a, only_if_is_dirty=False)


def baked_set(short):
    """T_<short>_BC/_N/_ORM and MI_<short>"""
    path, tex = MATS + "/MI_" + short, {}
    for k in ("BC", "N", "ORM"):
        t = tex[k] = task(SRC + "Textures/T_%s_%s.png" % (short, k), TEXS, "T_%s_%s" % (short, k))
        t.set_editor_property("srgb", k == "BC")
        t.set_editor_property("compression_settings", {"BC": unreal.TextureCompressionSettings.TC_DEFAULT, "N": unreal.TextureCompressionSettings.TC_NORMALMAP,
                                                       "ORM": unreal.TextureCompressionSettings.TC_MASKS}[k])
        if k == "ORM":
            t.set_editor_property("max_texture_size", 1024)                       # wear and shine do not need the full size
        save(t)
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_" + short, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(MATS + "/M_Dorm_Baked"))
    for k, t in tex.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.set_material_instance_scalar_parameter_value(mi, "Brightness", BRIGHT.get(short, 1.0))
    MEL.update_material_instance(mi)
    save(mi)
    return mi


# -- two small materials ---------------------------------------------------------------------------------------------
def new_material(name):
    path = MATS + "/" + name
    if EAL.does_asset_exist(path):                                                 # clearing the nodes of a material in use crashes: start clean, the path stays
        EAL.delete_asset(path)
    return TOOLS.create_asset(name, MATS, unreal.Material, unreal.MaterialFactoryNew())


def node(m, cls, x, y, **props):
    n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def out(n, prop, pin=""):
    assert MEL.connect_material_property(n, pin, getattr(unreal.MaterialProperty, "MP_" + prop)), prop


def custom(m, x, y, code, inputs, kind):
    c = node(m, "Custom", x, y, code=code, output_type=kind)
    ins = []
    for k in inputs:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", k)
        ins.append(i)
    c.set_editor_property("inputs", ins)
    for k, src in inputs.items():
        assert MEL.connect_material_expressions(src, "", c, k), k
    return c


def bulb():
    m = new_material("M_Dorm_CellBulb")
    F = unreal.CustomMaterialOutputType
    glow = node(m, "ScalarParameter", -700, 0, parameter_name="Glow", default_value=0.0)
    col = node(m, "VectorParameter", -700, 120, parameter_name="GlowColor", default_value=unreal.LinearColor(1.0, 0.60, 0.27, 1.0))
    power = node(m, "ScalarParameter", -700, 320, parameter_name="GlowStrength", default_value=14.0)
    uv = node(m, "TextureCoordinate", -700, 420)
    # brightest in the middle where the wire is; when it is off the glass is grey and dusty
    out(custom(m, -300, 0, "float b = 0.45 + 0.55 * exp(-pow((UV.y - 0.62) * 4.0, 2.0)); return Col.rgb * (Glow * Power * b);", {"Glow": glow, "Col": col, "Power": power, "UV": uv}, F.CMOT_FLOAT3), "EMISSIVE_COLOR")
    out(custom(m, -300, 250, "float w = exp(-pow((UV.y - 0.60) * 14.0, 2.0)); return lerp(float3(0.42, 0.39, 0.33), float3(0.16, 0.10, 0.05), w * 0.7) * lerp(1.0, 0.55, smoothstep(0.8, 1.0, UV.y));", {"UV": uv}, F.CMOT_FLOAT3), "BASE_COLOR")
    out(node(m, "Constant", -300, 420, r=0.16), "ROUGHNESS")
    MEL.recompile_material(m)
    save(m)
    return m


def water():
    m = new_material("M_Dorm_TapWater")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    m.set_editor_property("two_sided", False)
    F = unreal.CustomMaterialOutputType
    uv, t = node(m, "TextureCoordinate", -800, 0), node(m, "Time", -800, 120)
    # V 0..1 is the stream (it runs down), above 1 is the splash ring (it runs outwards and fades)
    wave = custom(m, -500, 0, """
float a = UV.x * 6.2832;
float s = saturate((UV.y - 1.0) * 2.0);
float v = UV.y < 1.0 ? UV.y * UV.y * 5.0 + UV.y * 9.0 - T * 11.0 : (UV.y - 1.0) * 26.0 - T * 13.0;
float w = 0.5 + 0.5 * sin(v * 2.3 + 1.4 * sin(a + v * 0.7)) * cos(v * 0.9 + a);
return float2(w, UV.y < 1.0 ? 1.0 : (1.0 - s) * (1.0 - s) * 0.55);""", {"UV": uv, "T": t}, F.CMOT_FLOAT2)
    tint = node(m, "VectorParameter", -500, 250, parameter_name="Tint", default_value=unreal.LinearColor(0.62, 0.74, 0.78, 1.0))
    out(custom(m, -200, 0, "return Tint.rgb * (0.55 + 0.75 * W.x);", {"Tint": tint, "W": wave}, F.CMOT_FLOAT3), "BASE_COLOR")
    out(custom(m, -200, 120, "return Tint.rgb * (0.010 + 0.030 * W.x * W.x);", {"Tint": tint, "W": wave}, F.CMOT_FLOAT3), "EMISSIVE_COLOR")
    out(custom(m, -200, 240, "return saturate(0.26 + 0.55 * W.x * W.x) * W.y;", {"W": wave}, F.CMOT_FLOAT1), "OPACITY")
    out(node(m, "Constant", -200, 360, r=0.08), "ROUGHNESS")
    MEL.recompile_material(m)
    save(m)
    return m


def small(name, make):
    """Made once; the word mats makes it again."""
    return make() if "mats" in sys.argv or not EAL.does_asset_exist(MATS + "/" + name) else unreal.load_asset(MATS + "/" + name)


# -- meshes ----------------------------------------------------------------------------------------------------------
def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def do_import(only):
    sm = editor()
    for n, (lods, boxes) in MESHES.items():
        if only and n not in only:
            continue
        mats = {"Bulb": small("M_Dorm_CellBulb", bulb)} if n == "SM_Dorm_CellLamp" else {}
        first = small("M_Dorm_TapWater", water) if n in NO_SET else baked_set(n[3:])
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.one_convex_hull_per_ucx = True, False, boxes > 0, True
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        if EAL.does_asset_exist(DEST + "/" + n):                                   # a clean start: an import over a mesh keeps old slots and hulls; the map finds it again by its path
            EAL.delete_asset(DEST + "/" + n)
        mesh = task(SRC + n + ".fbx", DEST, n, o)
        slots = [str(s.material_slot_name) for s in mesh.static_materials]
        for i, s in enumerate(slots):
            mesh.set_material(i, mats.get(s, first))
        if len(lods) > 1:
            opt = unreal.StaticMeshReductionOptions()
            opt.auto_compute_lod_screen_size = False
            opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
            sm.set_lods(mesh, opt)
            sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
        if not boxes:
            sm.remove_collisions(mesh)
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        save(mesh)
    check(only)


def check(only):
    sm = editor()
    for n, (_, boxes) in MESHES.items():
        if only and n not in only:
            continue
        mesh = unreal.load_asset(DEST + "/" + n)
        b = mesh.get_bounding_box()
        tris = [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))]
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s hulls %d+%d of %d slots %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, tris, sm.get_convex_collision_count(mesh), sm.get_simple_collision_count(mesh), boxes,
            ["%s=%s" % (s.material_slot_name, s.material_interface.get_name() if s.material_interface else None) for s in mesh.static_materials]))


words = [w for w in sys.argv[1:] if "=" not in w]
names = [w for w in words if w in MESHES]
check(names) if "check" in words else do_import(names)

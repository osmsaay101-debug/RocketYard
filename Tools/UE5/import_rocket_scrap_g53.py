"""
G-53: the scrap rocket's models from SourceArt/Art/Rocket/Scrap to /Game/Art/Rocket/Scrap (no map is opened or saved).

  (no word)  textures, materials, meshes with LODs and collision
  check      sizes, triangles, LODs, hulls, slots
  names      only those, for example SM_RocketScrap_Frame SM_RocketChair_Wood

Made by Tools/Blender/build_rocket_g53.py (bake=...). Every set uses M_Dorm_Baked (G-27).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_rocket_scrap_g53.py"
"""
import sys

import unreal

SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/Rocket/Scrap/"
DEST = "/Game/Art/Rocket/Scrap"
PARENT = "/Game/Art/DormIsland/Materials/M_Dorm_Baked"
GLOW = "/Game/Art/Lighting/M_NightGuide_Glow"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
BIG = ((1.0, 1.0), (0.50, 0.55), (0.22, 0.25), (0.08, 0.10))
SMALL = ((1.0, 1.0), (0.45, 0.22), (0.15, 0.08), (0.06, 0.03))
# name: LODs (part of the triangles, screen size), collision hulls in the file, largest colour/normal texture, largest ORM
MESHES = {
    "SM_RocketScrap_Frame": (BIG, 24, 2048, 1024),
    "SM_RocketScrap_Floor": (BIG, 1, 2048, 1024),
    "SM_RocketScrap_Pad": (((1.0, 1.0), (0.45, 0.30), (0.15, 0.10)), 2, 2048, 1024),
    "SM_RocketScrap_WorkLamp": (SMALL, 2, 1024, 512),
    "SM_RocketScrap_WorkLampPane": (((1.0, 1.0),), 0, 0, 0),
    "SM_RocketPart_01": (BIG, 20, 2048, 1024),
    "SM_RocketPart_02": (BIG, 12, 2048, 1024),
    "SM_RocketPart_03": (BIG, 5, 1024, 512),
    "SM_RocketPart_04": (BIG, 14, 4096, 2048),
    "SM_RocketPart_05": (BIG, 1, 2048, 1024),
    "SM_RocketPart_06": (BIG, 5, 2048, 1024),
    "SM_RocketPart_06_Door": (BIG, 1, 1024, 512),
    "SM_RocketPart_07": (BIG, 0, 1024, 512),
    "SM_RocketPart_08": (BIG, 2, 2048, 1024),
    "SM_RocketPart_09": (BIG, 3, 2048, 1024),
    "SM_RocketPart_10": (BIG, 2, 2048, 1024),
    "SM_RocketPart_11": (BIG, 2, 2048, 1024),
    "SM_RocketPart_11_Glow": (((1.0, 1.0),), 0, 0, 0),
    "SM_RocketPart_12": (BIG, 3, 1024, 512),
    "SM_RocketPart_12_Igniter": (SMALL, 1, 512, 256),
    "SM_RocketChair_Wood": (SMALL, 2, 1024, 512),
    "SM_RocketChair_Fold": (SMALL, 2, 1024, 512),
    "SM_RocketChair_Plastic": (SMALL, 2, 1024, 512),
    "SM_RocketChair_School": (SMALL, 2, 1024, 512),
}
# the same mesh with other paint: only a material
SETS = {"SM_RocketChair_%s_B" % n: (1024, 512) for n in ("Wood", "Fold", "School")}


def log(m):
    unreal.log_warning("VV [G53] " + m)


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


def baked_set(short, size, orm):
    """T_<short>_BC/_N/_ORM and MI_<short>"""
    path, tex = DEST + "/MI_" + short, {}
    for k in ("BC", "N", "ORM"):
        t = tex[k] = task(SRC + "Textures/T_%s_%s.png" % (short, k), DEST + "/Textures", "T_%s_%s" % (short, k))
        t.set_editor_property("srgb", k == "BC")
        t.set_editor_property("compression_settings", {"BC": unreal.TextureCompressionSettings.TC_DEFAULT, "N": unreal.TextureCompressionSettings.TC_NORMALMAP,
                                                       "ORM": unreal.TextureCompressionSettings.TC_MASKS}[k])
        t.set_editor_property("max_texture_size", orm if k == "ORM" else size)
        save(t)
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_" + short, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(PARENT))
    for k, t in tex.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    if short.startswith("RocketPart"):  # its sheets have no back of their own
        o = mi.get_editor_property("base_property_overrides")
        o.set_editor_property("override_two_sided", True)
        o.set_editor_property("two_sided", True)
        mi.set_editor_property("base_property_overrides", o)
    MEL.update_material_instance(mi)
    save(mi)
    return mi


# a grid, the ground, the way up and a dot that runs along it
PICTURE = """float2 p = float2(UV.x, 1 - UV.y);
float2 g = abs(frac(p * float2(8, 6)) - 0.5);
float v = 0.045 + 0.05 * step(0.47, max(g.x, g.y));
float y = 0.16 + 0.68 * sqrt(saturate((p.x - 0.14) / 0.74));
float on = step(0.14, p.x) * step(p.x, 0.88);
v += on * 0.55 * saturate(1 - abs(p.y - y) * 38);
v += 0.35 * saturate(1 - abs(p.y - 0.13) * 60);
float a = 0.14 + 0.74 * frac(T * 0.09);
float2 d = (p - float2(a, 0.16 + 0.68 * sqrt((a - 0.14) / 0.74))) * float2(1.2, 1);
v += 1.6 * saturate(1 - length(d) * 26);
v *= 0.86 + 0.14 * sin(p.y * 380);
v *= 0.92 + 0.16 * smoothstep(0.88, 1, frac(p.y + T * 0.21));
float2 e = (p - 0.5) * 2;
v *= saturate(1.15 - 0.55 * dot(e * e, e * e));
return v * float3(0.22, 0.95, 0.42);"""


def screen():
    """The old television's picture, drawn by the material. Made once; delete it to make it anew."""
    path = DEST + "/M_RocketScreen"
    if EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    m = TOOLS.create_asset("M_RocketScreen", DEST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)

    def node(c, x, **kw):
        e = MEL.create_material_expression(m, c, x, 0)
        for k, v in kw.items():
            e.set_editor_property(k, v)
        return e
    c = node(unreal.MaterialExpressionCustom, -300, code=PICTURE, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for n in ("UV", "T"):
        k = unreal.CustomInput()
        k.set_editor_property("input_name", n)
        inputs.append(k)
    c.set_editor_property("inputs", inputs)
    MEL.connect_material_expressions(node(unreal.MaterialExpressionTextureCoordinate, -600), "", c, "UV")
    MEL.connect_material_expressions(node(unreal.MaterialExpressionTime, -600), "", c, "T")
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    save(m)
    return m


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def do_import(only):
    sm = editor()
    for n, (size, orm) in SETS.items():
        if not only or n in only:
            baked_set(n[3:], size, orm)
    for n, (lods, hulls, size, orm) in MESHES.items():
        if only and n not in only:
            continue
        mat = baked_set(n[3:], size, orm) if size else unreal.load_asset(GLOW)
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.one_convex_hull_per_ucx = True, False, hulls > 0, True
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        if EAL.does_asset_exist(DEST + "/" + n):  # a clean start: an import over a mesh keeps old slots and hulls
            EAL.delete_asset(DEST + "/" + n)
        mesh = task(SRC + n + ".fbx", DEST, n, o)
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, screen() if "screen" in str(mesh.static_materials[i].material_slot_name) else mat)
        if len(lods) > 1:
            opt = unreal.StaticMeshReductionOptions()
            opt.auto_compute_lod_screen_size = False
            opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
            sm.set_lods(mesh, opt)
            sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
        if not hulls:
            sm.remove_collisions(mesh)
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        save(mesh)
    check(only)


def check(only):
    sm = editor()
    for n, (_, hulls, _, _) in MESHES.items():
        if only and n not in only:
            continue
        mesh = unreal.load_asset(DEST + "/" + n)
        b = mesh.get_bounding_box()
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s hulls %d+%d of %d slots %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))],
            sm.get_convex_collision_count(mesh), sm.get_simple_collision_count(mesh), hulls,
            ["%s=%s" % (s.material_slot_name, s.material_interface.get_name() if s.material_interface else None) for s in mesh.static_materials]))


words = [w for w in sys.argv[1:] if "=" not in w]
names = [w for w in words if w in MESHES or w in SETS]
check(names) if "check" in words else do_import(names)

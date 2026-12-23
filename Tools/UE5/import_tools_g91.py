"""
G-91: imports the pickaxe, the axe, the fishing rod with its reel and the headlamp, a model of its own for each of the five levels
(Tools/Blender/build_tool_*_g91.py), their four icons, and builds the material of the lamp's glass.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_tools_g91.py [lens] [Pick] [Axe] [Rod] [Reel] [Lamp] [icons]"      (nothing = all)
"""
import sys

import unreal

DEST = "/Game/Art/Tools/Levels"
UI = "/Game/UI/Theme/IronBrass"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = ROOT + "SourceArt/Art/Tools/G91/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
KINDS = ("Pick", "Axe", "Rod", "Reel", "Lamp")
LODS = ((1.0, 1.0), (0.45, 0.14), (0.16, 0.05))


def log(m):
    unreal.log_warning("VV [G91] " + m)


def task(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    return unreal.load_asset(dest + "/" + name)


def instance(name, parent, textures):
    path = DEST + "/Materials/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(parent))
    for k, t in textures.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


def do_lens():
    """The baked glass, lit from inside. Custom primitive data 0 is how dark it is: 0 (where nobody sets it) shines, 1 is switched off"""
    path = DEST + "/Materials/M_Tool_Lens"
    m = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("M_Tool_Lens", DEST + "/Materials", unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    P = unreal.MaterialProperty

    def node(cls, x, y, **props):
        e = MEL.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def join(a, b, pin, out=""):
        MEL.connect_material_expressions(a, out, b, pin)

    bc = node(unreal.MaterialExpressionTextureSampleParameter2D, -900, -100, parameter_name="BC", texture=unreal.load_asset("/Engine/EngineResources/DefaultTexture"))
    dark = node(unreal.MaterialExpressionScalarParameter, -900, 260, parameter_name="Dark", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=0)
    lit = node(unreal.MaterialExpressionOneMinus, -700, 260)
    join(dark, lit, "")
    glow = node(unreal.MaterialExpressionScalarParameter, -900, 380, parameter_name="Glow", default_value=5.0)
    warm = node(unreal.MaterialExpressionConstant3Vector, -900, 480, constant=unreal.LinearColor(1.0, 0.80, 0.48))
    a = node(unreal.MaterialExpressionMultiply, -520, 300)
    join(lit, a, "A"), join(glow, a, "B")
    b = node(unreal.MaterialExpressionMultiply, -360, 380)
    join(a, b, "A"), join(warm, b, "B")
    e = node(unreal.MaterialExpressionMultiply, -200, 200)
    join(bc, e, "A", "RGB"), join(b, e, "B")
    MEL.connect_material_property(e, "", P.MP_EMISSIVE_COLOR)
    grey = node(unreal.MaterialExpressionMultiply, -520, -100, const_b=0.42)
    join(bc, grey, "A", "RGB")
    MEL.connect_material_property(grey, "", P.MP_BASE_COLOR)
    MEL.connect_material_property(node(unreal.MaterialExpressionConstant, -300, 60, r=0.14), "", P.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    log("lens: %s" % MEL.get_scalar_parameter_names(m))


def do_kind(kind):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for lv in (1, 2, 3, 4, 5):
        short = "Tool_%s_L%d" % (kind, lv)
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = task(SRC + "SM_%s.fbx" % short, DEST, "SM_" + short, o)
        tex = {}
        for k in ("BC", "N", "ORM"):
            name = "T_%s_%s" % (short, k)
            t = tex[k] = task(SRC + "Textures/" + name + ".png", DEST + "/Textures", name)
            if k != "BC":
                t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if k == "N" else unreal.TextureCompressionSettings.TC_MASKS)
                t.set_editor_property("srgb", False)
            EAL.save_asset(DEST + "/Textures/" + name, only_if_is_dirty=False)
        slots = [str(s.material_slot_name) for s in mesh.static_materials]
        mesh.set_material(0, instance("MI_" + short, "/Game/Art/DormIsland/Materials/M_Dorm_Baked", tex))
        for i in range(1, len(slots)):
            mesh.set_material(i, instance("MI_%s_Lens" % short, DEST + "/Materials/M_Tool_Lens", {"BC": tex["BC"]}))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in LODS]
        sm.set_lods(mesh, opt)
        EAL.save_asset(DEST + "/SM_" + short, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s %s..%s tris %s slots %s" % (short, [round(v, 1) for v in b.min.to_tuple()], [round(v, 1) for v in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], slots))


def do_icons():
    for name in ("PickAxe", "Axe", "FishingRod", "Flashlight"):
        name = "T_Icon_IB_" + name
        t = task(ROOT + "SourceArt/UI/Theme/IronBrass/" + name + ".png", UI, name)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        EAL.save_asset(UI + "/" + name, only_if_is_dirty=False)
        log("icon %s %dx%d" % (name, t.blueprint_get_size_x(), t.blueprint_get_size_y()))


ALL = ("lens",) + KINDS + ("icons",)
for w in [a for a in sys.argv[1:] if a in ALL] or ALL:
    do_kind(w) if w in KINDS else globals()["do_" + w]()

"""
G-163: imports the fish scale, the notice board with its painted sheet, the scalpel, the organs, the splat and the two dirty-lens pictures of
Tools/Blender/build_fish_station_g163.py.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_fish_station_g163.py [mats] [names]"      (mats = only textures and materials)
  A weight in DT_SeaCatch.csv changed: blender ... build_fish_station_g163.py -- sheet bake, then this script with SM_FishBoard_Sheet

/Game/Art/Fishing/Station: SM_*, MI_* (instances of M_Goods_Baked, G-98), M_Fish_Splat (new: "Tint" x a pale wet surface), Textures/T_*. /Game/UI/Junk: T_View_Goo, T_View_Soot.
Everything looks along +Y. For the code (cm, from the origin of SM_FishScale on the ground):
  tray     SM_FishScale_Pan at (0, 10, 74); its stem reaches 7 cm into the housing: it may sink 1.5 cm
  display  the middle of the glass at (0, -24.3, 95.7), 31 x 12 cm, normal (0, 0.951, 0.309): Roll -18. SM_FishScale_Segment is one bar (along X), SM_FishScale_Kg the letters;
           both wear M_FishScale_Lit: custom data 0 of an instance = 1 lit, 0 off (it still shows faintly)
  board    SM_FishBoard_Sheet gets the same transform as SM_FishBoard. The free surface: middle (0, 4.6, 140), 150 wide, 110 high, normal +Y
  scalpel  origin = the point of the blade, handle along +Z, it cuts towards +X
"""
import sys

import unreal

DEST = "/Game/Art/Fishing/Station"
UI = "/Game/UI/Junk"
PARENT = "/Game/Art/Props/Goods/Materials/M_Goods_Baked"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = ROOT + "SourceArt/Art/Fishing/G163/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
V = unreal.Vector

# rim (linear), lift
SETS = {"FishScale": ((0.06, 0.06, 0.055), 0.03), "FishBoard": ((0.0, 0.0, 0.0), 0.02), "FishBoard_Sheet": ((0.0, 0.0, 0.0), 0.30), "Tool_Scalpel": ((0.10, 0.10, 0.11), 0.05),
        "Fish_Organs": ((0.26, 0.17, 0.15), 0.09)}
FAR = ((1.0, 1.0), (0.45, 0.14), (0.16, 0.05))
NEAR = ((1.0, 1.0), (0.5, 0.10))
ONE = ((1.0, 1.0),)
LEAN = (-18.0, 0.0, 0.0)                                                                           # roll, pitch, yaw
# set, LODs, boxes (middle, size[, turn])
MESHES = {
    "SM_FishScale": ("FishScale", FAR, [((0, -0.9, 29.3), (70, 65.4, 58.6)), ((0, -2.2, 63.8), (44.6, 57.8, 10.4)), ((0, -24.5, 78), (16, 9, 20)), ((0, -27.4, 93.4), (38.6, 10.4, 19.4), LEAN)]),
    "SM_FishScale_Pan": ("FishScale", FAR, [((0, 0, 0.2), (70, 38, 0.4))]),
    "SM_FishScale_Segment": ("FishScale_Lit", ONE, []),
    "SM_FishScale_Kg": ("FishScale_Lit", ONE, []),
    "SM_FishBoard": ("FishBoard", FAR, [((-79.5, -3.4, 108.5), (9.2, 9.2, 217)), ((79.5, -3.4, 108.5), (9.2, 9.2, 217)), ((0, 4.2, 140), (165, 6, 125))]),
    "SM_FishBoard_Sheet": ("FishBoard_Sheet", ONE, []),
    "SM_Tool_Scalpel": ("Tool_Scalpel", NEAR, []),
    "SM_Splat_Flesh": ("Splat_Flesh", ONE, []),
}
MESHES.update({"SM_Organ_" + n: ("Fish_Organs", NEAR, []) for n in ("Liver", "Heart", "Gut", "Stomach", "Bladder", "Roe", "Kidney", "Gall")})
VIEWS = ("T_View_Goo", "T_View_Soot")
SEEN = []


def log(m):
    unreal.log_warning("VV [G163] " + m)


def save(path):
    EAL.save_asset(path, only_if_is_dirty=False)
    SEEN.append(path)


def task(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    if a is None:
        log("!! did not import: " + filename)
    return a


def texture(name):
    t = task(SRC + "Textures/" + name + ".png", DEST + "/Textures", name)
    if t is None:
        return None
    if not name.endswith("_BC"):
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if name.endswith("_N") else unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("srgb", False)
    save(DEST + "/Textures/" + name)
    return t


def view(name):
    """The flags of f7_06_ui_textures.py"""
    t = task(ROOT + "SourceArt/UI/Junk/" + name + ".png", UI, name)
    if t is None:
        return
    for k, v in (("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI), ("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS), ("never_stream", True),
                 ("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON), ("srgb", True)):      # TC_EDITOR_ICON = UserInterface2D
        t.set_editor_property(k, v)
    save(UI + "/" + name)
    log("%s %d x %d" % (name, t.blueprint_get_size_x(), t.blueprint_get_size_y()))


def instance(name, parent, tex, vectors=(), scalars=()):
    path = DEST + "/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(parent))
    for k, t in dict(tex).items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    for k, c in dict(vectors).items():
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*c, 1))
    for k, v in dict(scalars).items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    MEL.update_material_instance(mi)
    save(path)


def splat_material(tex):
    """Pale and wet; the game gives it its colour: "Tint" (blood, gall, slime), "Lift" a little light of its own"""
    path = DEST + "/M_Fish_Splat"
    m = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("M_Fish_Splat", DEST, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    P, S = unreal.MaterialProperty, unreal.MaterialSamplerType

    def node(cls, x, y, *links, **props):
        e = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, e, pin), (cls, pin)
        return e
    bc, n, orm = (node("TextureSampleParameter2D", -1100, y, parameter_name=k, texture=tex[k], sampler_type=s)
                  for y, k, s in ((-300, "BC", S.SAMPLERTYPE_COLOR), (0, "N", S.SAMPLERTYPE_NORMAL), (300, "ORM", S.SAMPLERTYPE_MASKS)))
    tint = node("VectorParameter", -1100, -550, parameter_name="Tint", default_value=unreal.LinearColor(0.55, 0.03, 0.025, 1))
    col = node("Multiply", -700, -350, ("A", bc, "RGB"), ("B", tint, ""))
    lift = node("Multiply", -400, 100, ("A", col, ""), ("B", node("ScalarParameter", -700, 150, parameter_name="Lift", default_value=0.06), ""))
    for src, out, prop in ((col, "", P.MP_BASE_COLOR), (n, "RGB", P.MP_NORMAL), (orm, "R", P.MP_AMBIENT_OCCLUSION), (orm, "G", P.MP_ROUGHNESS), (lift, "", P.MP_EMISSIVE_COLOR)):
        assert MEL.connect_material_property(src, out, prop), prop
    MEL.recompile_material(m)
    save(path)
    instance("MI_Splat_Flesh", path, tex)


def lit_material():
    """The figures of the scale: a colour that shines by itself; an instance that is off keeps a trace of it"""
    path = DEST + "/M_FishScale_Lit"
    if EAL.does_asset_exist(path):
        return log("M_FishScale_Lit stays as it is (AFishScale holds it, it cannot be rebuilt): to change it, delete its file and those of SM_FishScale_Segment and _Kg first")
    m = TOOLS.create_asset("M_FishScale_Lit", DEST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    node = lambda cls, x, y: MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
    colour = node("VectorParameter", -800, -200)
    colour.set_editor_property("parameter_name", "Color")
    colour.set_editor_property("default_value", unreal.LinearColor(1.0, 0.20, 0.015, 1))
    on = node("PerInstanceCustomData", -800, 100)
    on.set_editor_property("data_index", 0)
    on.set_editor_property("const_default_value", 1.0)
    low, high = node("ScalarParameter", -800, 250), node("ScalarParameter", -800, 400)
    for n, name, v in ((low, "Off", 0.03), (high, "Glow", 1.6)):
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", v)
    mix, out = node("LinearInterpolate", -450, 200), node("Multiply", -200, 0)
    for a, b, pin in ((low, mix, "A"), (high, mix, "B"), (on, mix, "Alpha"), (colour, out, "A"), (mix, out, "B")):
        assert MEL.connect_material_expressions(a, "", b, pin), pin
    assert MEL.connect_material_property(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    save(path)


def material(k):
    if k == "FishScale_Lit":
        return lit_material()
    tex = {m: texture("T_%s_%s" % (k, m)) for m in ("BC", "N", "ORM")}
    if None in tex.values():
        return log("!! no material for " + k)
    if k == "Splat_Flesh":
        splat_material(tex)
    else:
        instance("MI_" + k, PARENT, tex, {"Rim": SETS[k][0]}, {"Lift": SETS[k][1]})


def model(name):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    k, lods, boxes = MESHES[name]
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh = task(SRC + name + ".fbx", DEST, name, o)
    if mesh is None:
        return
    for i in range(len(mesh.static_materials)):
        mesh.set_material(i, unreal.load_asset(DEST + ("/M_" if k == "FishScale_Lit" else "/MI_") + k))
    opt = unreal.StaticMeshReductionOptions()
    opt.auto_compute_lod_screen_size = False
    opt.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in lods]
    sm.set_lods(mesh, opt)
    sm.remove_collisions(mesh)
    agg, out = unreal.KAggregateGeom(), []
    for c, s, *turn in boxes:
        b = unreal.KBoxElem()
        for p, v in [("center", V(*c)), ("x", s[0]), ("y", s[1]), ("z", s[2])]:
            b.set_editor_property(p, v)
        if turn:
            r = unreal.Rotator()
            r.roll, r.pitch, r.yaw = turn[0]
            b.set_editor_property("rotation", r)
        out.append(b)
    agg.set_editor_property("box_elems", out)
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)          # without boxes nothing is hit at all
    save(DEST + "/" + name)
    b = mesh.get_bounding_box()
    log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s boxes %d %s" % (name, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], len(out),
                                                                        [s.material_interface.get_name() if s.material_interface else "!! none" for s in mesh.static_materials]))


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in MESHES] or list(MESHES)
    if not EAL.does_asset_exist(PARENT):
        log("!! no " + PARENT)
    for k_ in dict.fromkeys(MESHES[n][0] for n in names):
        material(k_)
    if "mats" not in sys.argv:
        for n_ in names:
            model(n_)
    if len(names) == len(MESHES):
        for n_ in VIEWS:
            view(n_)
    bad = [p for p in SEEN if unreal.load_asset(p) is None]
    log("CHECK %d assets saved, %s" % (len(SEEN), "all load" if not bad else "!! do not load: %s" % bad))

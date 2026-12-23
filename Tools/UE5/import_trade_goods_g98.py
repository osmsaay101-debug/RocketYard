"""
G-98: imports the goods of the black market that got a model of their own (Tools/Blender/build_trade_goods_g98.py) into /Game/Art/Props/Goods.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_trade_goods_g98.py [mats] [names]"      (mats = only the materials)

M_Goods_Baked (new): the baked set, and a warm rim and a little light of its own where the surface is smooth, because these things are shown before three
lamps without a sky to mirror. "Rim" (colour x strength), "Lift". Ruby and VolcanoDiamond are instances of M_CaveOre (G-76).
The Rocket... ones are pieces of SM_RocketPart_01, 03, 07 and 12 gathered for the shop window: they wear the materials of those parts (G-53).
"""
import sys

import unreal

DEST = "/Game/Art/Props/Goods"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = ROOT + "SourceArt/Art/Props/Goods/"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
LODS = ((1.0, 1.0), (0.45, 0.12), (0.15, 0.045))
RUM_LODS = ((1.0, 1.0), (0.65, 0.12), (0.35, 0.045))                                              # with fewer the label sinks into the glass
# rim (linear), lift; the weed has leaves of one skin
BAKED = {"GoldWatch": ((0.55, 0.30, 0.06), 0.10), "Pearl": ((0.50, 0.26, 0.38), 0.15), "Rum": ((0.40, 0.17, 0.035), 0.16), "XRayBag": ((0.10, 0.10, 0.11), 0.03),
         "Weed_Green": ((0.0, 0.0, 0.0), 0.0), "Weed_Purple": ((0.0, 0.0, 0.0), 0.0), "Weed_Gold": ((0.0, 0.0, 0.0), 0.0)}
# colour, roughness of the crystal, glow
ORES = {"Ruby": ((0.46, 0.004, 0.022), 0.10, 0.30), "VolcanoDiamond": ((0.85, 0.125, 0.007), 0.16, 0.60)}
ROCKET = ("RocketLegs", "RocketSill", "RocketPipes", "RocketThrusters")


def log(m):
    unreal.log_warning("VV [G98] " + m)


def task(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    return unreal.load_asset(dest + "/" + name)


def master():
    path = DEST + "/Materials/M_Goods_Baked"
    m = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("M_Goods_Baked", DEST + "/Materials", unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    P, S = unreal.MaterialProperty, unreal.MaterialSamplerType

    def node(cls, x, y, *links, **props):
        e = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, e, pin), (cls, pin)
        return e
    old = "/Game/Art/Props/Goods/Textures/T_Goods_Corn_"
    bc, n, orm = (node("TextureSampleParameter2D", -1100, y, parameter_name=k, texture=unreal.load_asset(old + k), sampler_type=s)
                  for y, k, s in ((-300, "BC", S.SAMPLERTYPE_COLOR), (0, "N", S.SAMPLERTYPE_NORMAL), (300, "ORM", S.SAMPLERTYPE_MASKS)))
    glow = node("Custom", -500, 500, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, description="Rim and lift of smooth faces",
                code="return (BC * Lift + Rim * Edge) * saturate(1.45 - ORM.g * 2.2) * ORM.r;",
                inputs=[_input(k) for k in ("BC", "ORM", "Lift", "Rim", "Edge")])
    for pin, src, out in (("BC", bc, "RGB"), ("ORM", orm, "RGB"), ("Lift", node("ScalarParameter", -1100, 600, parameter_name="Lift", default_value=0.05), ""),
                          ("Rim", node("VectorParameter", -1100, 700, parameter_name="Rim", default_value=unreal.LinearColor(0.2, 0.2, 0.2, 1)), "RGB"),
                          ("Edge", node("Fresnel", -800, 850, ("Normal", node("VertexNormalWS", -1100, 900), ""), exponent=3.0, base_reflect_fraction=0.0), "")):
        assert MEL.connect_material_expressions(src, out, glow, pin), pin
    for src, out, prop in ((bc, "RGB", P.MP_BASE_COLOR), (n, "RGB", P.MP_NORMAL), (orm, "R", P.MP_AMBIENT_OCCLUSION), (orm, "G", P.MP_ROUGHNESS), (orm, "B", P.MP_METALLIC), (glow, "", P.MP_EMISSIVE_COLOR)):
        assert MEL.connect_material_property(src, out, prop), prop
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)


def _input(name):
    i = unreal.CustomInput()
    i.set_editor_property("input_name", name)
    return i


def instance(name, parent, tex=(), vectors=(), scalars=(), two_sided=False):
    path = DEST + "/Materials/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(parent))
    if two_sided:
        o = mi.get_editor_property("base_property_overrides")
        o.set_editor_property("override_two_sided", True)
        o.set_editor_property("two_sided", True)
        mi.set_editor_property("base_property_overrides", o)
    for k, t in dict(tex).items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    for k, c in dict(vectors).items():
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*c, 1))
    for k, v in dict(scalars).items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


def texture(name):
    t = task(SRC + "Textures/" + name + ".png", DEST + "/Textures", name)
    if not name.endswith("_BC"):
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if name.endswith("_N") else unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("srgb", False)
    EAL.save_asset(DEST + "/Textures/" + name, only_if_is_dirty=False)
    return t


def material(k, fresh):
    if k in ORES:
        c, shine, glow = ORES[k]
        return instance("MI_Goods_" + k, "/Game/Art/DailyCave/M_CaveOre", vectors={"Color": c}, scalars={"Metal": 0.0, "Shine": shine, "Glow": glow})
    names = {m: "T_Goods_%s_%s" % ("Weed_Green" if k.startswith("Weed") and m != "BC" else k, m) for m in ("BC", "N", "ORM")}      # the bundles differ in colour only
    tex = {m: texture(n) if fresh and (m == "BC" or k in n) else unreal.load_asset(DEST + "/Textures/" + n) for m, n in names.items()}
    return instance("MI_Goods_" + k, DEST + "/Materials/M_Goods_Baked", tex, {"Rim": BAKED[k][0]}, {"Lift": BAKED[k][1]}, two_sided=k.startswith("Weed"))


def model(k):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    name = "SM_Goods_" + k
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    mesh = task(SRC + name + ".fbx", DEST, name, o)
    for i in range(len(mesh.static_materials)):
        own = "/Game/Art/Rocket/Scrap/MI_" + str(mesh.static_materials[i].material_slot_name)[2:]
        mesh.set_material(i, unreal.load_asset(own if k in ROCKET else DEST + "/Materials/MI_Goods_" + k))
    opt = unreal.StaticMeshReductionOptions()
    opt.auto_compute_lod_screen_size = False
    opt.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in (RUM_LODS if k == "Rum" else LODS)]
    sm.set_lods(mesh, opt)
    sm.remove_collisions(mesh)
    EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False)
    b = mesh.get_bounding_box()
    log("%s %s..%s tris %s %s" % (k, [round(v, 1) for v in b.min.to_tuple()], [round(v, 1) for v in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], [s.material_interface.get_name() for s in mesh.static_materials]))


ALL = list(BAKED) + list(ORES) + list(ROCKET)
if __name__ == "__main__":
    only_mats = "mats" in sys.argv
    if only_mats or not EAL.does_asset_exist(DEST + "/Materials/M_Goods_Baked"):
        master()
    for k_ in [a for a in sys.argv[1:] if a in ALL] or ALL:
        if k_ not in ROCKET:
            material(k_, fresh=not only_mats)
        if not only_mats:
            model(k_)

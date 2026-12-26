"""
G-163: imports the seven kinds of fish and the shark, closed and cut open (Tools/Blender/build_fish_species_g163.py), into /Game/Art/Fishing/Species.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_fish_g163.py [mats] [names]"      (mats = only the materials)
  names: HorseMackerel Mullet SeaBass Puffer Tuna MackerelB SnapperB Shark Flesh; none: all

Head at +X, back at +Z, origin in the middle of the body. Slot 0 = MI_Fish_<Name> (the shark: MI_Shark), slot 1 of the open ones = MI_Fish_Flesh, one for all.
The materials are instances of M_Goods_Baked (G-98). M_Shark is the same look and bends the body sideways: its points move along the model's own Y by
Swing (cm, 0 = straight) x t x t, where t is 0 at 30 % of BodyLength (cm) behind the nose and 1 at the tip of the tail. The model's middle is its origin.
G-169: Jaw (degrees, 0 = half open, as it was modelled) turns what is below the line of its mouth down round the corner of the mouth, and the snout a third of
that up; below 0 it closes. Only this material: import_fish_g163.shark_master() from another script.
"""
import json
import os
import sys

import unreal

DEST = "/Game/Art/Fishing/Species"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = ROOT + "SourceArt/Art/Fishing/G163/"
BAKED = "/Game/Art/Props/Goods/Materials/M_Goods_Baked"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
LODS = ((1.0, 1.0), (0.5, 0.14), (0.2, 0.05))
SHARK_LODS = ((1.0, 1.0), (0.55, 0.22), (0.25, 0.08))
FISH = ("HorseMackerel", "Mullet", "SeaBass", "Puffer", "Tuna", "MackerelB", "SnapperB")
ALL = FISH + ("Shark", "Flesh")
# rim (linear), lift: a little light of its own where the skin is wet
WET = {"HorseMackerel": ((0.10, 0.16, 0.14), 0.06), "Mullet": ((0.11, 0.14, 0.16), 0.06), "SeaBass": ((0.10, 0.13, 0.16), 0.06), "Puffer": ((0.18, 0.13, 0.05), 0.06),
       "Tuna": ((0.07, 0.12, 0.22), 0.07), "MackerelB": ((0.07, 0.16, 0.18), 0.06), "SnapperB": ((0.22, 0.08, 0.04), 0.06), "Shark": ((0.07, 0.11, 0.15), 0.05),
       "Flesh": ((0.22, 0.05, 0.05), 0.09)}


def log(m):
    unreal.log_warning("VV [G163] " + m)


def load(path):
    a = unreal.load_asset(path)
    if a is None:
        log("MISSING " + path)
        raise RuntimeError("missing " + path)
    return a


def task(filename, dest, name, options=None):
    if not os.path.exists(filename):
        log("NO FILE " + filename)
        raise RuntimeError("no file " + filename)
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    return load(dest + "/" + name)


def texture(name):
    t = task(SRC + "Textures/" + name + ".png", DEST + "/Textures", name)
    if not name.endswith("_BC"):
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if name.endswith("_N") else unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("srgb", False)
    EAL.save_asset(DEST + "/Textures/" + name, only_if_is_dirty=False)
    return t


def _input(name):
    i = unreal.CustomInput()
    i.set_editor_property("input_name", name)
    return i


def shark_master():
    """M_Goods_Baked's look, and the body that swings"""
    path = DEST + "/M_Shark"
    m = load(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("M_Shark", DEST, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    P, S = unreal.MaterialProperty, unreal.MaterialSamplerType

    def node(cls, x, y, *links, **props):
        e = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, e, pin), (cls, pin)
        return e

    def scalar(name, value, x, y):
        return node("ScalarParameter", x, y, parameter_name=name, default_value=value)

    def custom(code, x, y, what, **ins):
        e = node("Custom", x, y, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, description=what, code=code, inputs=[_input(k) for k in ins])
        for pin, (src, out) in ins.items():
            assert MEL.connect_material_expressions(src, out, e, pin), pin
        return e
    tex = DEST + "/Textures/T_Fish_Shark_"
    bc, n, orm = (node("TextureSampleParameter2D", -1100, y, parameter_name=k, texture=load(tex + k), sampler_type=s)
                  for y, k, s in ((-300, "BC", S.SAMPLERTYPE_COLOR), (0, "N", S.SAMPLERTYPE_NORMAL), (300, "ORM", S.SAMPLERTYPE_MASKS)))
    edge = node("Fresnel", -800, 850, ("Normal", node("VertexNormalWS", -1100, 900), ""), exponent=3.0, base_reflect_fraction=0.0)
    rim = node("VectorParameter", -1100, 700, parameter_name="Rim", default_value=unreal.LinearColor(0.07, 0.11, 0.15, 1))
    glow = custom("return (BC * Lift + Rim * Edge) * saturate(1.45 - ORM.g * 2.2) * ORM.r;", -500, 500, "Rim and lift of smooth faces",
                  BC=(bc, "RGB"), ORM=(orm, "RGB"), Lift=(scalar("Lift", 0.05, -1100, 600), ""), Rim=(rim, "RGB"), Edge=(edge, ""))
    swing = custom("""float t = saturate((0.5 * BodyLength - At.x - 0.3 * BodyLength) / max(0.7 * BodyLength, 1.0));
float Line = -2.0 - 0.44 * (At.x - 75.0);
float Low = 1.0 - smoothstep(Line - 1.0, Line + 1.0, At.z);
float Turn = radians(Jaw) * smoothstep(62.0, 80.0, At.x) * lerp(-0.35, 1.0, Low);
float2 Hinge = float2(72.0, -2.0);
float2 Off = float2(At.x, At.z) - Hinge;
float2 To = float2(Off.x * cos(Turn) + Off.y * sin(Turn), Off.y * cos(Turn) - Off.x * sin(Turn));
return float3(To.x - Off.x, Swing * t * t, To.y - Off.y);""", -800, 1150, "The body swings, the jaw opens",
                   At=(node("LocalPosition", -1100, 1100), ""), Swing=(scalar("Swing", 0.0, -1100, 1200), ""), BodyLength=(scalar("BodyLength", 250.0, -1100, 1300), ""),
                   Jaw=(scalar("Jaw", 0.0, -1100, 1400), ""))
    way = node("Transform", -500, 1150, ("", swing, ""), transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
               transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    for src, out, prop in ((bc, "RGB", P.MP_BASE_COLOR), (n, "RGB", P.MP_NORMAL), (orm, "R", P.MP_AMBIENT_OCCLUSION), (orm, "G", P.MP_ROUGHNESS), (orm, "B", P.MP_METALLIC),
                           (glow, "", P.MP_EMISSIVE_COLOR), (way, "", P.MP_WORLD_POSITION_OFFSET)):
        assert MEL.connect_material_property(src, out, prop), prop
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    log("M_Shark: %d nodes, scalars %s" % (MEL.get_num_material_expressions(m), [str(x) for x in MEL.get_scalar_parameter_names(m)]))
    return m


def material(k, fresh):
    tex = {c: texture("T_Fish_%s_%s" % (k, c)) if fresh else load(DEST + "/Textures/T_Fish_%s_%s" % (k, c)) for c in ("BC", "N", "ORM")}
    name = "MI_Shark" if k == "Shark" else "MI_Fish_" + k
    path = DEST + "/" + name
    parent = shark_master() if k == "Shark" else load(BAKED)
    mi = load(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for c, t in tex.items():
        MEL.set_material_instance_texture_parameter_value(mi, c, t)
    MEL.set_material_instance_vector_parameter_value(mi, "Rim", unreal.LinearColor(*WET[k][0], 1))
    MEL.set_material_instance_scalar_parameter_value(mi, "Lift", WET[k][1])
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    log("%s <- %s" % (name, parent.get_name()))
    return mi


def model(k, opened, want):
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    name = ("SM_Shark" if k == "Shark" else "SM_Fish_" + k) + ("_Open" if opened else "")
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh = task(SRC + name + ".fbx", DEST, name, o)
    slots = ["MI_Shark" if k == "Shark" else "MI_Fish_" + k] + (["MI_Fish_Flesh"] if opened else [])
    if len(mesh.static_materials) != len(slots):
        log("%s: %d slots instead of %d" % (name, len(mesh.static_materials), len(slots)))
    for i, s in enumerate(slots):
        mesh.set_material(i, load(DEST + "/" + s))
    opt = unreal.StaticMeshReductionOptions()
    opt.auto_compute_lod_screen_size = False
    opt.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in (SHARK_LODS if k == "Shark" else LODS)]
    sm.set_lods(mesh, opt)
    sm.remove_collisions(mesh)
    EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False)
    b = mesh.get_bounding_box()
    lo, hi = b.min.to_tuple(), b.max.to_tuple()
    off = max(abs(x - y) for x, y in zip(lo + hi, want["min"] + want["max"])) if want else -1
    log("%s %s..%s (%s) tris %s %s" % (name, [round(v, 1) for v in lo], [round(v, 1) for v in hi], "as in cavities.json" if 0 <= off < 0.5 else "OFF BY %.1f cm" % off,
                                       [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], [s.material_interface.get_name() for s in mesh.static_materials]))


if __name__ == "__main__":
    only_mats = "mats" in sys.argv
    names = [a for a in sys.argv[1:] if a in ALL] or list(ALL)
    sizes = json.load(open(SRC + "cavities.json"))
    if "Flesh" in names or not EAL.does_asset_exist(DEST + "/MI_Fish_Flesh"):
        material("Flesh", fresh=not only_mats or not EAL.does_asset_exist(DEST + "/Textures/T_Fish_Flesh_BC"))
    for k_ in [n_ for n_ in names if n_ != "Flesh"]:
        material(k_, fresh=not only_mats)
        if not only_mats:
            model(k_, False, sizes.get(k_, {}).get("closed"))
            model(k_, True, sizes.get(k_, {}).get("open"))
    log("done: " + " ".join(names))

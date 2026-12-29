"""G-297: the stars of the night, and the bent sea and the glowing rim that a passenger of the rocket sees (models: Tools/Blender/build_sky_g297.py). Can run again.
Not with -nullrhi: that hides errors in materials.
Before another run take the files M_RocketFarSea.uasset and M_RocketHaze.uasset away: ARocketFlightView holds them from its constructor, and the engine falls over when a held material is emptied.

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_sky_g297.py"

M_Sky_Stars    custom primitive data 0: how much of the stars there is (IslandAtmosphereController), 1: 1 = no air before them (RocketFlightView)
M_RocketFarSea, M_RocketHaze    Slope: how far under the level of the eye the rim of the sea is, Glow: the light of the air there (RocketFlightView)
"""
import os

import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Art/"
SKY, ROCKET = "/Game/Art/MapOverhaul/Sky", "/Game/Art/VFX/Rocket"

STAR = """
float2 q = UV * 2.0 - 1.0;
float r = length(q), a = saturate(1.0 - r), air = saturate(Dir.z * 5.0);
float cross_ = Kind.x, bright = Kind.y;
// a hard small core and a soft shine round it; the big ones have the thin rays
float core = exp(-r * r * lerp(16.0, 150.0, cross_)) * lerp(1.0, 2.2, cross_);
float shine = a * a * a * lerp(0.10, 0.20, cross_);
float rays = cross_ * a * (exp(-abs(q.x) * 70.0) + exp(-abs(q.y) * 70.0)) * 0.55 * a;
float t = T * (1.3 + 2.1 * frac(When * 7.13)) + When * 40.0;
float deep = lerp(0.10, 0.42, 1.0 - saturate(Dir.z * 1.6)) * (1.0 - Space);                 // the low ones twinkle more, in space none does
float beat = 1.0 - deep * (0.5 + 0.5 * sin(t) * sin(t * 1.73 + 1.0));
float low = lerp(smoothstep(0.01, 0.30, Dir.z), 1.0, Space);
return Tint * (core + shine + rays) * bright * beat * low * Fade * Power;
"""
SEA = """
float e = atan(Dir.z / max(length(Dir.xy), 0.001)) + atan(Slope);                             // over the rim +, under it -
float air = exp(min(e, 0.0) / 0.055);
float far_ = saturate((length(Pos.xy) - 140000.0) / 80000.0);
Mask = far_ > InterleavedGradientNoise(Parameters.SvPosition.xy, View.StateFrameIndexMod8) ? 1.0 : 0.0;   // the island's own sea goes over into it without a line
Colour = float3(0.03, 0.24, 0.36) * (1.0 - air * saturate(dot(Glow, 1.0) * 8.0));
return Glow * air * 1.2;
"""
HAZE = """
float e = atan(Dir.z / max(length(Dir.xy), 0.001)) + atan(Slope);
float up = max(e, 0.0);
float3 thin = lerp(float3(1, 1, 1), float3(0.35, 0.62, 1.0), saturate(up / 0.10));            // white-blue at the rim, deep blue above
return Glow * thin * (exp(-up / 0.028) + 0.20 * exp(-up / 0.11)) * smoothstep(0.62, 0.35, up);
"""


def say(m):
    unreal.log_warning("VV [G297] " + m)


def model(folder, name, dest):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.options = ROOT + folder + name + ".fbx", dest, name, o
    t.replace_existing = t.automated = True
    TOOLS.import_asset_tasks([t])
    return unreal.load_asset(dest + "/" + name)


def fresh(name, dest):
    path = dest + "/" + name
    if EAL.does_asset_exist(path):
        m = unreal.load_asset(path)
        MEL.delete_all_material_expressions(m)
        return m
    return TOOLS.create_asset(name, dest, unreal.Material, unreal.MaterialFactoryNew())


def node(m, kind, y, **props):
    n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + kind), -700, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def custom(m, code, inputs, outputs=()):
    c = node(m, "Custom", 0, code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    ins, outs = [], []
    for name, _, _ in inputs:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", name)
        ins.append(i)
    for name, size in outputs:
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", name)
        o.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size))
        outs.append(o)
    c.set_editor_property("inputs", ins)
    c.set_editor_property("additional_outputs", outs)
    for name, n, out in inputs:
        assert MEL.connect_material_expressions(n, out, c, name), name
    return c


def direction(m):
    """from the eye to what is seen"""
    cam, back = node(m, "CameraVectorWS", 300), node(m, "Multiply", 300, const_b=-1.0)
    MEL.connect_material_expressions(cam, "", back, "A")
    return back


def finish(m, name, dest):
    MEL.recompile_material(m)
    EAL.save_asset(dest + "/" + name, only_if_is_dirty=False)
    s = MEL.get_statistics(m)
    say("%s: pixel %d, vertex %d instructions" % (name, s.num_pixel_shader_instructions, s.num_vertex_shader_instructions))


def air_inputs(m):
    return [("Dir", direction(m), ""), ("Slope", node(m, "ScalarParameter", 500, parameter_name="Slope", default_value=0.0), ""),
            ("Glow", node(m, "VectorParameter", 600, parameter_name="Glow", default_value=unreal.LinearColor(0, 0, 0, 0)), "")]


def additive(m):
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("two_sided", True)
    for k, v in (("use_translucency_vertex_fog", False), ("apply_cloud_fogging", True), ("disable_depth_test", False)):
        try:
            m.set_editor_property(k, v)
        except Exception as e:
            say("no %s: %s" % (k, e))


def stars():
    m = fresh("M_Sky_Stars", SKY)
    additive(m)
    colour = node(m, "VertexColor", 0)
    fade = node(m, "ScalarParameter", 700, parameter_name="Fade", default_value=1.0, use_custom_primitive_data=True, primitive_data_index=0)
    space = node(m, "ScalarParameter", 800, parameter_name="Space", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=1)
    c = custom(m, STAR, [("UV", node(m, "TextureCoordinate", 100, coordinate_index=0), ""), ("Kind", node(m, "TextureCoordinate", 200, coordinate_index=1), ""), ("Tint", colour, ""),
                         ("When", colour, "A"), ("Dir", direction(m), ""), ("T", node(m, "Time", 900), ""), ("Fade", fade, ""), ("Space", space, ""),
                         ("Power", node(m, "ScalarParameter", 1000, parameter_name="Power", default_value=9.0), "")])
    assert MEL.connect_material_property(c, "", P.MP_EMISSIVE_COLOR)
    finish(m, "M_Sky_Stars", SKY)
    return m


def sea():
    m = fresh("M_RocketFarSea", ROCKET)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    c = custom(m, SEA, air_inputs(m) + [("Pos", node(m, "WorldPosition", 700), "")], (("Colour", 3), ("Mask", 1)))
    for out, prop in (("return", P.MP_EMISSIVE_COLOR), ("Colour", P.MP_BASE_COLOR), ("Mask", P.MP_OPACITY_MASK)):
        assert MEL.connect_material_property(c, out, prop), out
    for i, (prop, v) in enumerate(((P.MP_ROUGHNESS, 0.45), (P.MP_SPECULAR, 0.5))):
        assert MEL.connect_material_property(node(m, "Constant", 900 + 100 * i, r=v), "", prop)
    finish(m, "M_RocketFarSea", ROCKET)
    return m


def haze():
    m = fresh("M_RocketHaze", ROCKET)
    additive(m)
    assert MEL.connect_material_property(custom(m, HAZE, air_inputs(m)), "", P.MP_EMISSIVE_COLOR)
    finish(m, "M_RocketHaze", ROCKET)
    return m


for folder, name, dest, look in (("MapOverhaul/Sky/", "SM_Sky_StarDome", SKY, stars), ("VFX/Rocket/", "SM_RocketFarSea", ROCKET, sea), ("VFX/Rocket/", "SM_RocketHaze", ROCKET, haze)):
    x, mat = model(folder, name, dest), look()
    x.set_material(0, mat)
    EAL.save_asset(dest + "/" + name, only_if_is_dirty=False)
    b = x.get_bounds()
    say("%s: radius %.0f cm, %d triangles" % (name, b.sphere_radius, x.get_num_triangles(0)))
say("done")

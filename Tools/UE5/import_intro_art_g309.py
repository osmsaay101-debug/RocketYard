"""G-309…G-312: moon, earth and star streaks (Tools/Blender/build_space_g312.py), letter, note and empty page (Tools/Blender/build_letter_g310.py). Can run again.
Not with -nullrhi: that hides errors in materials.

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_intro_art_g309.py [folder for pictures [only-look]]"

On a second run the log says "Failed to compile" with "missing input": that is the graph while it is being put together again. only-look loads what is saved: there it must not come.

M_SpaceMoon    DetailSize: cm of the world that one tile of the fine grain covers, Detail: how strong it is, Bright
M_SpaceEarth   Rim: light of the air at the edge, RimColour, Clouds, CloudSpeed (turns a second)
M_SpaceStreak  Glow
M_CellLetter   nothing to set
"""
import os
import sys

import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Art/"
SPACE, LETTER = "/Game/Art/VFX/Space", "/Game/Art/Props/Letter"
F1, F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3

# the normal of the picture is the moon's own; two sizes of grain from three sides are laid on it
MOON = """
float3 base = Nor * 2.0 - 1.0;
base = normalize(lerp(VertexN, base, Ground));
float3 w = pow(abs(base), 4.0); w /= dot(w, 1.0);
float3 bump = 0; float grain = 0;
float3 q = Pos * Scale / max(Size, 1.0);
[unroll] for (int i = 0; i < 2; i++)
{
    float k = i == 0 ? 1.0 : 0.23;
    float3 s = q * k + i * 0.37;
    float4 x = Texture2DSample(Tile, TileSampler, s.yz), y = Texture2DSample(Tile, TileSampler, s.zx), z = Texture2DSample(Tile, TileSampler, s.xy);
    float3 a = x.rgb * 2.0 - 1.0, b = y.rgb * 2.0 - 1.0, c = z.rgb * 2.0 - 1.0;
    float m = i == 0 ? 0.8 : 1.0;
    bump += m * (w.x * float3(0, a.x, a.y) + w.y * float3(b.y, 0, b.x) + w.z * float3(c.x, c.y, 0));
    grain += m * (w.x * x.a + w.y * y.a + w.z * z.a - 0.5);
}
Shade = saturate(Col * Bright * (1.0 + grain * 0.75 * Detail) * lerp(0.72, 1.0, Ground));     // stones are darker
return normalize(base + bump * Detail);
"""
EARTH = """
float2 uv2 = float2(frac(UV.x + T * Speed), UV.y);
float c = saturate(Texture2DSampleGrad(Map, MapSampler, uv2, ddx(UV), ddy(UV)).a * Clouds);
float s = saturate(Texture2DSampleGrad(Map, MapSampler, uv2 + float2(0.004, 0.006), ddx(UV), ddy(UV)).a * Clouds);
float3 ground = Texture2DSample(Map, MapSampler, UV).rgb;
Rough = lerp(ground.b > ground.g * 1.15 ? 0.38 : 0.85, 0.95, c);
float f = 1.0 - saturate(dot(Eye, Nor));
Air = RimColour * Rim * (pow(f, 5.0) * 1.0 + pow(f, 2.2) * 0.16);
return lerp(lerp(ground * (1.0 - 0.45 * s), float3(0.93, 0.96, 1.0), c), RimColour, pow(f, 3.0) * 0.55);
"""
STREAK = """
float2 q = UV * 2.0 - 1.0;
float side = saturate(1.0 - abs(q.y)), along = saturate(1.0 - abs(q.x));
return lerp(float3(0.30, 0.55, 1.0), float3(1, 1, 1), pow(side, 5.0)) * pow(side, 2.5) * smoothstep(0.0, 0.7, along) * Glow;
"""


def say(m):
    unreal.log_warning("VV [G309] " + m)


def run(task):
    task.replace_existing = task.automated = True
    TOOLS.import_asset_tasks([task])


def model(folder, name, dest):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.options = ROOT + folder + name + ".fbx", dest, name, o
    run(t)
    return unreal.load_asset(dest + "/" + name)


def picture(folder, name, dest, srgb, kind, **more):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = ROOT + folder + "Textures/" + name + ".png", dest, name
    run(t)
    x = unreal.load_asset(dest + "/" + name)
    x.set_editor_property("srgb", srgb)
    x.set_editor_property("compression_settings", kind)
    for k, v in more.items():
        x.set_editor_property(k, v)
    EAL.save_asset(dest + "/" + name, only_if_is_dirty=False)
    say("%s: %d x %d" % (name, x.blueprint_get_size_x(), x.blueprint_get_size_y()))
    return x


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


def number(m, name, v, y):
    return node(m, "ScalarParameter", y, parameter_name=name, default_value=v)


def custom(m, code, inputs, outputs=()):
    c = node(m, "Custom", 0, code=code, output_type=F3)
    ins, outs = [], []
    for name, _, _ in inputs:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", name)
        ins.append(i)
    for name, size in outputs:
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", name)
        o.set_editor_property("output_type", size)
        outs.append(o)
    c.set_editor_property("inputs", ins)
    c.set_editor_property("additional_outputs", outs)
    for name, n, out in inputs:
        assert MEL.connect_material_expressions(n, out, c, name), name
    return c


def turned(m, n, a, b, y):
    """a direction from one space into another"""
    t = node(m, "Transform", y, transform_source_type=getattr(unreal.MaterialVectorCoordTransformSource, "TRANSFORMSOURCE_" + a), transform_type=getattr(unreal.MaterialVectorCoordTransform, "TRANSFORM_" + b))
    assert MEL.connect_material_expressions(n, "", t, "")
    return t


def finish(m, name, dest):
    MEL.recompile_material(m)
    EAL.save_asset(dest + "/" + name, only_if_is_dirty=False)
    s = MEL.get_statistics(m)
    say("%s: pixel %d instructions, %d samplers" % (name, s.num_pixel_shader_instructions, s.num_samplers))
    return m


def link(n, out, prop):
    assert MEL.connect_material_property(n, out, prop), (out, prop)


def moon(bc, nor, tile):
    m = fresh("M_SpaceMoon", SPACE)
    m.set_editor_property("tangent_space_normal", False)
    LIN = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    scale = node(m, "ObjectScale", 700) if hasattr(unreal, "MaterialExpressionObjectScale") else None
    pos = node(m, "LocalPosition", 600) if hasattr(unreal, "MaterialExpressionLocalPosition") else None
    if pos is None:
        w = node(m, "WorldPosition", 600)
        pos = node(m, "TransformPosition", 600, transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD, transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
        MEL.connect_material_expressions(w, "", pos, "")
    code = MOON
    ins = [("Col", node(m, "TextureSample", 0, texture=bc), "RGB"), ("Nor", node(m, "TextureSample", 200, texture=nor, sampler_type=LIN), "RGB"),
           ("VertexN", turned(m, node(m, "VertexNormalWS", 400), "WORLD", "LOCAL", 400), ""), ("Ground", node(m, "VertexColor", 500), "R"), ("Pos", pos, ""),
           ("Tile", node(m, "TextureObject", 800, texture=tile, sampler_type=LIN), ""), ("Size", number(m, "DetailSize", 420.0, 900), ""),
           ("Detail", number(m, "Detail", 0.55, 1000), ""), ("Bright", number(m, "Bright", 1.0, 1100), "")]
    if scale:
        ins.append(("Scale", scale, ""))
    else:
        code = code.replace("Pos * Scale", "Pos * length(TransformLocalVectorToWorld(Parameters, float3(1, 0, 0)))")
    c = custom(m, code, ins, (("Shade", F3),))
    link(turned(m, c, "LOCAL", "WORLD", 0), "", P.MP_NORMAL)
    link(c, "Shade", P.MP_BASE_COLOR)
    link(node(m, "Constant", 1200, r=0.95), "", P.MP_ROUGHNESS)
    link(node(m, "Constant", 1300, r=0.12), "", P.MP_SPECULAR)
    return finish(m, "M_SpaceMoon", SPACE)


def earth(bc):
    m = fresh("M_SpaceEarth", SPACE)
    c = custom(m, EARTH, [("Map", node(m, "TextureObject", 0, texture=bc), ""), ("UV", node(m, "TextureCoordinate", 100), ""), ("T", node(m, "Time", 200), ""), ("Speed", number(m, "CloudSpeed", 0.0006, 300), ""),
                          ("Clouds", number(m, "Clouds", 1.0, 400), ""), ("Eye", node(m, "CameraVectorWS", 500), ""), ("Nor", node(m, "VertexNormalWS", 600), ""), ("Rim", number(m, "Rim", 2.2, 700), ""),
                          ("RimColour", node(m, "VectorParameter", 800, parameter_name="RimColour", default_value=unreal.LinearColor(0.16, 0.48, 1.0, 1)), "")], (("Rough", F1), ("Air", F3)))
    link(c, "return", P.MP_BASE_COLOR)
    link(c, "Rough", P.MP_ROUGHNESS)
    link(c, "Air", P.MP_EMISSIVE_COLOR)
    link(node(m, "Constant", 900, r=0.3), "", P.MP_SPECULAR)
    return finish(m, "M_SpaceEarth", SPACE)


def streak():
    m = fresh("M_SpaceStreak", SPACE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("two_sided", True)
    MEL.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    link(custom(m, STREAK, [("UV", node(m, "TextureCoordinate", 100), ""), ("Glow", number(m, "Glow", 6.0, 200), "")]), "", P.MP_EMISSIVE_COLOR)
    return finish(m, "M_SpaceStreak", SPACE)


def paper(bc):
    m = fresh("M_CellLetter", LETTER)
    m.set_editor_property("two_sided", True)
    link(node(m, "TextureSample", 0, texture=bc), "RGB", P.MP_BASE_COLOR)
    link(node(m, "Constant", 200, r=0.92), "", P.MP_ROUGHNESS)
    link(node(m, "Constant", 300, r=0.15), "", P.MP_SPECULAR)
    return finish(m, "M_CellLetter", LETTER)


def dress(folder, name, dest, mat):
    x = model(folder, name, dest)
    x.set_material(0, mat)
    EAL.save_asset(dest + "/" + name, only_if_is_dirty=False)
    b = x.get_bounding_box()
    say("%s: %d triangles, %d slots, from %.2f %.2f %.2f to %.2f %.2f %.2f" % (name, x.get_num_triangles(0), len(x.static_materials), b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z))
    return x


def look(folder):
    """Pictures in an empty map: only for looking"""
    keep = []
    for d, names in ((SPACE, ("SM_SpaceMoon", "SM_SpaceEarth", "SM_SpaceStreak")), (LETTER, ("SM_CellLetter", "SM_WorkshopNote"))):
        for n in names:                                                          # asking for the numbers waits until all is compiled
            x = unreal.load_asset(d + "/" + n)
            m = x.get_material(0)
            keep += [x, m]
            say("saved %s: %d triangles, %s with %d instructions" % (n, x.get_num_triangles(0), m.get_name(), MEL.get_statistics(m).num_pixel_shader_instructions))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).new_level("/Temp/Look_g309") if hasattr(unreal, "LevelEditorSubsystem") else None
    AS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    V, RO = unreal.Vector, unreal.Rotator
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    def put(name, dest, at, size=1.0, turn=None):
        a = AS.spawn_actor_from_class(unreal.StaticMeshActor, at, turn or RO(0, 0, 0))
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        a.static_mesh_component.set_static_mesh(unreal.load_asset(dest + "/" + name))
        a.set_actor_scale3d(V(size, size, size))
        return a
    put("SM_SpaceMoon", SPACE, V(0, 0, 0), 90)
    put("SM_SpaceEarth", SPACE, V(0, 100000, 0), 90)
    put("SM_SpaceStreak", SPACE, V(-60000, 0, 0), 4)
    put("SM_CellLetter", LETTER, V(-60000, 5000, 0))
    put("SM_WorkshopNote", LETTER, V(-60000, 5060, 0))
    sun = AS.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 0), RO(0, 0, 0))
    sun.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    sun.light_component.set_intensity(4.0)
    rt = unreal.RenderingLibrary.create_render_target2d(world, 1100, 800, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cam = AS.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0), RO(0, 0, 0))
    cc = cam.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("capture_every_frame", False)
    s = cc.get_editor_property("post_process_settings")
    for k, v in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_bias", 0.0), ("auto_exposure_apply_physical_camera_exposure", False), ("bloom_intensity", 0.3)):
        s.set_editor_property("override_" + k, True)
        s.set_editor_property(k, v)
    cc.set_editor_property("post_process_settings", s)
    M = unreal.MathLibrary
    unreal.SystemLibrary.execute_console_command(world, "r.TextureStreaming 0")
    for name, at, to, light, fov in (("moon", V(17000, 13500, 19000), V(0, 0, 0), V(-0.8, 0.5, -0.4), 36), ("moon_near", V(1500, 1100, 9750), V(-100, -100, 9000), V(-0.7, 0.6, -0.4), 75), ("moon_ground", V(900, -600, 9130), V(-1400, 800, 9050), V(0.3, -0.8, -0.35), 75),
                                     ("earth", V(22000, 90000, 10000), V(0, 100000, 0), V(-0.8, -0.2, -0.4), 42), ("streak", V(-60000, -330, 60), V(-60000, 0, 0), V(0, 0.5, -1), 60),
                                     ("letter", V(-60012, 5000, 34), V(-60000, 5000, 0), V(0.5, 0.6, -0.6), 34), ("note", V(-59955, 5060, 0), V(-60000, 5060, 0), V(-0.6, -0.5, -0.6), 36)):
        cam.set_actor_location_and_rotation(at, M.find_look_at_rotation(at, to), False, True)
        sun.set_actor_rotation(M.find_look_at_rotation(V(0, 0, 0), light), True)
        cc.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()                # shaders and textures of things just loaded are not ready by themselves
        for _ in range(6):
            cc.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, folder, "ue_" + name + ".png")


TC = unreal.TextureCompressionSettings
sp, le = "VFX/Space/", "Props/Letter/"
if "only-look" not in sys.argv:
    bc_ = picture(sp, "T_SpaceMoon_BC", SPACE, True, TC.TC_BC7, never_stream=True)                  # the scene cuts to them: they have to be there at once
    n_ = picture(sp, "T_SpaceMoon_N", SPACE, False, TC.TC_BC7, never_stream=True)
    tile_ = picture(sp, "T_SpaceGrain", SPACE, False, TC.TC_BC7, never_stream=True)
    e_ = picture(sp, "T_SpaceEarth_BC", SPACE, True, TC.TC_BC7, never_stream=True)
    l_ = picture(le, "T_CellLetter_BC", LETTER, True, TC.TC_DEFAULT, never_stream=True)
    picture(le, "T_Letter_Page", LETTER, True, TC.TC_EDITOR_ICON, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, lod_group=unreal.TextureGroup.TEXTUREGROUP_UI, never_stream=True)
    look_ = paper(l_)
    for f_, n__, d_, m_ in ((sp, "SM_SpaceMoon", SPACE, moon(bc_, n_, tile_)), (sp, "SM_SpaceEarth", SPACE, earth(e_)), (sp, "SM_SpaceStreak", SPACE, streak()), (le, "SM_CellLetter", LETTER, look_), (le, "SM_WorkshopNote", LETTER, look_)):
        dress(f_, n__, d_, m_)
if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]):
    look(sys.argv[1])
say("done")

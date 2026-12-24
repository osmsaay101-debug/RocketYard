"""
G-126: the smoke of a cigarette, SourceArt/Art/VFX/Smoke (Tools/Blender/build_smoke_g126.py) -> /Game/Art/VFX/Smoke. Can run again.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_smoke_g126.py [tex] [mat] [mesh]"      (nothing = all)

M_SmokePuff is for instances of SM_SmokePuff (one quad, faces +X, up +Z), whose custom data say:
    0  opacity 0..1
    1  which puff 0..15:  0..7 clouds, 8 9 thick, 10 11 a strand (the ring), 12..15 a thread; strands and threads are upright in their picture
    2  age 0..1: it curls in itself, and from its thin edges on it is eaten away; at 1 nothing is left
    3..5  colour
It is lit like the air around it (the translucency's light volume, read at the corners of the quad only): sun, shadow of a roof, moon and lamps come by themselves, and in
the dark it is dark. The picture's G and B are the normal, so its sunny side is bright and the other one is not.

ARYSmokeField's class holds the quad and with it the material: one that is there already keeps its nodes, only the code of its Custom nodes and the values its parameters
start with change. To lay the nodes again delete M_SmokePuff.uasset before the run, then run `mat mesh`.
"""
import sys

import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
DEST = "/Game/Art/VFX/Smoke"
SRC = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Art/VFX/Smoke/"

# in the vertex shader: what all of the quad shares. D = opacity, puff, age, and over how many cm it fades where it meets something (a third of its smaller side)
SHARED = """
float cm = min(length(SY), length(SZ)) * 100.0;
return float4(Opacity, floor(Puff + 0.5), saturate(Age), clamp(cm * 0.33, 0.8, 12.0));
"""
# where to look in the picture. A cloud turns in itself, its middle more than its rim; a thread wavers. Never over the edge of its own field
WHERE = """
float puff = floor(D.y + 0.5), age = D.z;                    // on its way from the corners 8 became 7.9999
float2 p = UV - 0.5;
float cloud = step(puff, 9.5), a = cloud * (fmod(puff, 2.0) * 2.0 - 1.0) * Curl * age * saturate(1.0 - 2.0 * length(p));
float s, c;
sincos(a, s, c);
p = float2(c * p.x - s * p.y, s * p.x + c * p.y);
p.x += step(11.5, puff) * age * 0.05 * sin(UV.y * 5.0 + age * 7.0 + puff * 2.0);
Local = clamp(p + 0.5, 0.004, 0.996);
return (Local + float2(fmod(puff, 4.0), floor(puff * 0.25))) * 0.25;
"""
# the first look says which way the smoke bulges: the second one is shifted against it, so its folds open while it gets old
BILLOW = """
float puff = floor(D.y + 0.5);
float2 q = clamp(Local - (First.yz * 2.0 - 1.0) * Open * D.z * step(puff, 9.5), 0.004, 0.996);
return (q + float2(fmod(puff, 4.0), floor(puff * 0.25))) * 0.25;
"""
LOOK = """
float t = D.z * 1.6 - 0.30;
float left = smoothstep(t - 0.30, t + 0.30, Last);
float near = smoothstep(NearFade.x, NearFade.y, Depth);
Alpha = saturate(D.x * Smoke.r * left * near);
float2 n = (Smoke.gb * 2.0 - 1.0) * Relief;
Normal = normalize(float3(n, sqrt(saturate(1.0 - dot(n, n))) + 0.05));
return saturate(Tint) * Bright * lerp(1.0, 0.80, Smoke.r * Smoke.r);      // the thick middle swallows some
"""
START = {"Curl": 0.9, "Open": 0.055, "Relief": 0.95, "Bright": 0.76, "NearFade": (9.0, 24.0, 0.0, 0.0)}
CODES = {"Shared": SHARED, "Where": WHERE, "Billow": BILLOW, "Look": LOOK}
LIGHT = dict(translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_PER_VERTEX_NON_DIRECTIONAL, translucency_directional_lighting_intensity=1.25)


def say(m):
    unreal.log_warning("VV [G126] " + m)


def task(filename, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.replace_existing, t.automated, t.save = filename, DEST, name, True, True, False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(DEST + "/" + name)
    if not a:
        say("FAILED " + name)
    return a


def do_tex():
    t = task(SRC + "T_SmokePuffs.png", "T_SmokePuffs")
    t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)      # DXT leaves steps in such soft slopes
    t.set_editor_property("srgb", False)
    t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_EFFECTS)
    t.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    t.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    EAL.save_asset(DEST + "/T_SmokePuffs", only_if_is_dirty=False)
    say("T_SmokePuffs %d x %d, %.1f MB on the graphics card" % (t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.blueprint_get_memory_size() / 2 ** 20))


# -- material ----------------------------------------------------------------------------------------------------------
def value(v):
    return unreal.LinearColor(*v) if isinstance(v, tuple) else v


def again(m):
    left, todo, seen = dict(CODES), [MEL.get_material_property_input_node(m, p) for p in (P.MP_BASE_COLOR, P.MP_OPACITY)], set()
    while todo:
        n = todo.pop()
        if not n or n.get_name() in seen:
            continue
        seen.add(n.get_name())
        if isinstance(n, unreal.MaterialExpressionCustom) and n.get_editor_property("description") in left:
            n.set_editor_property("code", left.pop(n.get_editor_property("description")))
        if isinstance(n, unreal.MaterialExpressionParameter) and str(n.get_editor_property("parameter_name")) in START:
            n.set_editor_property("default_value", value(START[str(n.get_editor_property("parameter_name"))]))
        todo += list(MEL.get_inputs_for_material_expression(m, n))
    assert not left, "not found in the material: %s" % sorted(left)


def fresh(m):
    y = [-600]

    def node(cls, *links, **props):
        n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -1200, y[0])
        y[0] += 140
        for k, v in props.items():
            n.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, n, pin), (cls, pin)
        return n

    def custom(title, size, outs, *links):
        kind = lambda n: getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % n)
        c = node("Custom", code=CODES[title], output_type=kind(size), description=title)
        ins, extra = [], []
        for name, _, _ in links:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", name)
            ins.append(i)
        c.set_editor_property("inputs", ins)
        for name, n in outs:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", kind(n))
            extra.append(o)
        c.set_editor_property("additional_outputs", extra)
        for name, src, out in links:
            assert MEL.connect_material_expressions(src, out, c, name), name
        return c

    par = lambda n: node("VectorParameter" if isinstance(START[n], tuple) else "ScalarParameter", parameter_name=n, default_value=value(START[n]))
    own = lambda i, v: node("PerInstanceCustomData", data_index=i, const_default_value=v)
    axis = lambda yy, zz: node("Transform", ("", node("Constant3Vector", constant=unreal.LinearColor(0, yy, zz, 0)), ""), transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                               transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    look = lambda src, out: node("TextureSample", ("UVs", src, out), texture=unreal.load_asset(DEST + "/T_SmokePuffs"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    shared = custom("Shared", 4, (), ("Opacity", own(0, 1.0), ""), ("Puff", own(1, 0.0), ""), ("Age", own(2, 0.0), ""), ("SY", axis(1, 0), ""), ("SZ", axis(0, 1), ""))
    d = node("VertexInterpolator", ("", shared, ""))
    tint = node("PerInstanceCustomData3Vector", data_index=3, const_default_value=unreal.LinearColor(0.8, 0.8, 0.82, 1.0))
    tint = node("VertexInterpolator", ("", tint, ""))
    where = custom("Where", 2, (("Local", 2),), ("UV", node("TextureCoordinate"), ""), ("D", d, ""), ("Curl", par("Curl"), ""))
    first = look(where, "return")
    billow = custom("Billow", 2, (), ("Local", where, "Local"), ("First", first, "RGB"), ("D", d, ""), ("Open", par("Open"), ""))
    smoke = look(billow, "")
    c = custom("Look", 3, (("Alpha", 1), ("Normal", 3)), ("D", d, ""), ("Smoke", smoke, "RGB"), ("Last", smoke, "A"), ("Depth", node("PixelDepth"), ""), ("Tint", tint, ""), ("NearFade", par("NearFade"), ""),
               ("Relief", par("Relief"), ""), ("Bright", par("Bright"), ""))
    fade = node("DepthFade", ("Opacity", c, "Alpha"), ("FadeDistance", node("ComponentMask", ("", d, ""), r=False, g=False, b=False, a=True), ""))
    for n, out, prop in ((c, "return", "BASE_COLOR"), (c, "Normal", "NORMAL"), (fade, "", "OPACITY"), (node("Constant", r=1.0), "", "ROUGHNESS"), (node("Constant", r=0.0), "", "SPECULAR")):
        assert MEL.connect_material_property(n, out, getattr(P, "MP_" + prop)), prop
    MEL.layout_material_expressions(m)


def do_mat():
    path = DEST + "/M_SmokePuff"
    old = EAL.does_asset_exist(path)
    m = unreal.load_asset(path) if old else TOOLS.create_asset("M_SmokePuff", DEST, unreal.Material, unreal.MaterialFactoryNew())
    for k, v in dict(blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True, used_with_instanced_static_meshes=True, **LIGHT).items():
        m.set_editor_property(k, v)
    again(m) if old else fresh(m)
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    s = MEL.get_statistics(m)
    say("M_SmokePuff (%s): pixel %d, vertex %d instructions, %d samplers, %d texture samples a pixel" % ("same nodes" if old else "new", s.num_pixel_shader_instructions, s.num_vertex_shader_instructions, s.num_samplers, s.num_pixel_texture_samples))


def do_mesh():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.build_nanite = True, False, False, False
    mesh = task(SRC + "SM_SmokePuff.fbx", "SM_SmokePuff", o)
    mesh.set_material(0, unreal.load_asset(DEST + "/M_SmokePuff"))
    sm.remove_collisions(mesh)
    nan = sm.get_nanite_settings(mesh)
    if nan.enabled:
        nan.enabled = False
        sm.set_nanite_settings(mesh, nan)
    EAL.save_asset(DEST + "/SM_SmokePuff", only_if_is_dirty=False)
    b = mesh.get_bounding_box()
    say("SM_SmokePuff %s .. %s, %d triangles, %d LOD, material %s, collision %d" % ([round(q, 2) for q in b.min.to_tuple()], [round(q, 2) for q in b.max.to_tuple()], mesh.get_num_triangles(0), sm.get_lod_count(mesh),
        mesh.get_material(0).get_name(), sm.get_simple_collision_count(mesh) + sm.get_convex_collision_count(mesh)))
    v, _, n, uv, tan = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)
    for i in range(len(v)):
        say("  corner %s: looks along %s, U %.0f V %.0f, U runs along %s" % ([round(q) for q in v[i].to_tuple()], [round(q, 1) for q in n[i].to_tuple()], uv[i].x, uv[i].y, [round(q, 1) for q in tan[i].tangent_x.to_tuple()]))


ALL = ["tex", "mat", "mesh"]
for want in [a for a in ALL if a in sys.argv[1:]] or ALL:
    globals()["do_" + want]()

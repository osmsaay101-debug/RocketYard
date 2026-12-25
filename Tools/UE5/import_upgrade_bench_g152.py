"""
G-152: the bench of the upgrade page (AItemUpgradePreviewStage). No map is opened or saved. Can run again.

  /Game/Art/Tools/UpgradeBench    T_UpgradeBench_* and SM_UpgradeBench_Top, _Kit, _Hammer (Tools/Blender/build_upgrade_bench_g152.py),
                                  MI_UpgradeBench_* (parent M_Dorm_Baked), M_UpgradeBench_Missing (a tool he does not own yet: dark, only its edge is seen),
                                  M_UpgradeBench_Shadow (the tool's shadow from the lamp's picture of it)
  /Game/UI/Theme/IronBrass        M_UI_UpgradeBench: the stage's picture behind the page. Texture "PreviewRT"

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_upgrade_bench_g152.py [tex mat mesh]"
"""
import sys

import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
DEST, UI = "/Game/Art/Tools/UpgradeBench", "/Game/UI/Theme/IronBrass"
SRC = unreal.Paths.convert_relative_path_to_full(unreal.SystemLibrary.get_project_directory()) + "SourceArt/Art/Tools/UpgradeBench/"
PARTS = ("Top", "Kit", "Hammer")


def log(m):
    unreal.log_warning("VV [G152] " + m)


def save(a):
    EAL.save_loaded_asset(a, only_if_is_dirty=False)


def bring(path, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = path, DEST, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(DEST + "/" + name)
    if not a or not t.get_editor_property("imported_object_paths"):
        raise RuntimeError("[G152] not imported: " + name)
    return a


def textures():
    C = unreal.TextureCompressionSettings
    for part in PARTS:
        for k in ("BC", "N", "ORM"):
            t = bring(SRC + "Textures/T_UpgradeBench_%s_%s.png" % (part, k), "T_UpgradeBench_%s_%s" % (part, k))
            t.set_editor_properties({"srgb": k == "BC", "compression_settings": {"N": C.TC_NORMALMAP, "ORM": C.TC_MASKS}.get(k, C.TC_DEFAULT)})
            if k == "ORM" and part != "Hammer":
                t.set_editor_property("max_texture_size", 1024)
            save(t)
            log("%s %d x %d, %.1f MB" % (t.get_name(), t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.blueprint_get_memory_size() / 1048576.0))


def fresh(folder, name):
    path = folder + "/" + name
    if EAL.does_asset_exist(path) and not EAL.delete_asset(path):
        raise RuntimeError("[G152] %s could not be deleted" % name)
    return TOOLS.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())


def node(m, cls, x, y, **props):
    n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def custom(m, x, y, code, size, *links):
    c, ins = node(m, "Custom", x, y, code=code.strip(), output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size)), []
    for name, _, _ in links:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", name)
        ins.append(i)
    c.set_editor_property("inputs", ins)
    for name, src, out in links:
        assert MEL.connect_material_expressions(src, out, c, name), name
    return c


def materials():
    for part in PARTS:
        name = "MI_UpgradeBench_" + part
        path = DEST + "/" + name
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"))
        for k in ("BC", "N", "ORM"):
            MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset(DEST + "/T_UpgradeBench_%s_%s" % (part, k)))
        MEL.set_material_instance_scalar_parameter_value(mi, "Brightness", 0.82 if part == "Top" else 1.0)                     # the planks step back behind the tool
        MEL.update_material_instance(mi)
        save(mi)

    m = fresh(DEST, "M_UpgradeBench_Missing")
    m.set_editor_property("used_with_instanced_static_meshes", True)                                # the rod's hooks
    links = [
        MEL.connect_material_property(node(m, "Constant3Vector", -400, 0, constant=unreal.LinearColor(0.020, 0.024, 0.030, 1.0)), "", P.MP_BASE_COLOR),
        MEL.connect_material_property(node(m, "Constant", -400, 120, r=0.85), "", P.MP_ROUGHNESS),
        MEL.connect_material_property(node(m, "Constant", -400, 200, r=0.2), "", P.MP_SPECULAR),
        MEL.connect_material_property(custom(m, -400, 300, "return float3(0.30, 0.38, 0.48) * Edge * 0.55;", 3, ("Edge", node(m, "Fresnel", -700, 300, exponent=3.2, base_reflect_fraction=0.0), "")), "", P.MP_EMISSIVE_COLOR)]
    assert all(links), links
    MEL.recompile_material(m)
    save(m)

    # On the sheet over the mat. "LampRT" = how far the tool is from the lamp; the further it is above the mat, the softer its shadow
    m = fresh(DEST, "M_UpgradeBench_Shadow")
    m.set_editor_properties({"blend_mode": unreal.BlendMode.BLEND_TRANSLUCENT, "shading_model": unreal.MaterialShadingModel.MSM_UNLIT})
    P3 = lambda name, y: node(m, "VectorParameter", -900, y, parameter_name=name, default_value=unreal.LinearColor(0, 0, 0, 0))
    out = custom(m, -450, 0, """
float3 At = float3(UV, 1);
float2 On = float2(dot(At, ToU.rgb), dot(At, ToV.rgb));
float Far = dot(At, ToFar.rgb);
float Above = 0, Hits = 0.0001;
for (int i = 0; i < 12; ++i)
{
	float2 O = float2(cos(i * 2.39996), sin(i * 2.39996)) * sqrt((i + 0.5) / 12) * 3.2 / Width;
	float H = Far - Texture2DSampleLevel(Tex, TexSampler, On + O, 0).r;
	if (H > 0.25) { Above += H; Hits += 1; }
}
float Soft = clamp(0.35 + 0.07 * Above / Hits, 0.35, 3.2) / Width;
float Dark = 0;
for (int j = 0; j < 32; ++j)
{
	float2 O = float2(cos(j * 2.39996), sin(j * 2.39996)) * sqrt((j + 0.5) / 32) * Soft;
	Dark += Far - Texture2DSampleLevel(Tex, TexSampler, On + O, 0).r > 0.25;
}
return Dark / 32 * 0.62;""", 1,
                 ("UV", node(m, "TextureCoordinate", -900, -100), ""), ("ToU", P3("ToU", 0), ""), ("ToV", P3("ToV", 200), ""), ("ToFar", P3("ToFar", 400), ""),
                 ("Width", node(m, "ScalarParameter", -900, 600, parameter_name="Width", default_value=200.0), ""),
                 ("Tex", node(m, "TextureObjectParameter", -900, 700, parameter_name="LampRT", sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, texture=unreal.load_asset("/Engine/EngineMaterials/DefaultDiffuse")), ""))
    assert MEL.connect_material_property(node(m, "Constant3Vector", -450, -200, constant=unreal.LinearColor(0.004, 0.003, 0.002, 1.0)), "", P.MP_EMISSIVE_COLOR)
    assert MEL.connect_material_property(out, "", P.MP_OPACITY)
    MEL.recompile_material(m)
    save(m)

    # a little darker towards the edges, where the cards are
    m = fresh(UI, "M_UI_UpgradeBench")
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    uv = node(m, "TextureCoordinate", -900, 200)
    tex = node(m, "TextureSampleParameter2D", -700, 0, parameter_name="PreviewRT", sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, texture=unreal.load_asset("/Engine/EngineMaterials/DefaultDiffuse"))
    out = custom(m, -350, 0, "float2 D = (UV - 0.5) * float2(1.0, 0.8); return C * (1 - Dark * smoothstep(0.16, 0.36, dot(D, D) * 1.35));", 3,
                 ("C", tex, "RGB"), ("UV", uv, ""), ("Dark", node(m, "ScalarParameter", -700, 300, parameter_name="Vignette", default_value=0.45), ""))
    assert MEL.connect_material_property(out, "", P.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    save(m)
    log("materials saved")


def meshes():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for part in PARTS:
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.build_nanite = True, False, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        n = "SM_UpgradeBench_" + part
        if EAL.does_asset_exist(DEST + "/" + n):
            EAL.delete_asset(DEST + "/" + n)
        s = bring(SRC + n + ".fbx", n, o)
        assert len(s.static_materials) == 1, n
        s.set_material(0, unreal.load_asset(DEST + "/MI_UpgradeBench_" + part))
        sm.remove_collisions(s)
        save(s)
        b = s.get_bounding_box()
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %d" % (n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, s.get_num_triangles(0)))


JOBS = (("tex", textures), ("mat", materials), ("mesh", meshes))
want = [a for a in sys.argv[1:] if a in dict(JOBS)] or [k for k, _ in JOBS]
for k, f in JOBS:
    if k in want:
        f()
log("done")

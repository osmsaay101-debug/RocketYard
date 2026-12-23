"""
G-83: the soil vacuum, from SourceArt/Art/Tools/SoilVacuum (made by Tools/Blender/build_soil_vacuum_g83.py) to /Game/Art/Tools/SoilVacuum, and its picture for
the hot bar.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_soil_vacuum_g83.py [tex] [mat] [mesh] [icon] [check]"      (nothing = all)

SM_SoilVacuum (slots: MI_SoilVacuum on M_Dorm_Baked, M_SoilVacuum_Glass), _Fan, _Needle, _Soil (MI_SoilVacuum_Soil on the mine's M_SoilChip); three models each,
no collision, no Nanite. Everything is written over, never deleted, because the game's classes hold these assets. "check" measures the finished meshes.
"""
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
SRC, DEST, UI = ROOT + "SourceArt/Art/Tools/SoilVacuum/", "/Game/Art/Tools/SoilVacuum", "/Game/UI/Theme/IronBrass"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
TC, KIND = unreal.TextureCompressionSettings, unreal.MaterialSamplerType
TEX = {"T_SoilVacuum_BC": (True, TC.TC_DEFAULT), "T_SoilVacuum_N": (False, TC.TC_NORMALMAP), "T_SoilVacuum_ORM": (False, TC.TC_MASKS), "T_SoilVacuum_Glass": (False, TC.TC_MASKS)}
SLOTS = {"M_SoilVacuum": DEST + "/MI_SoilVacuum", "M_SoilVacuum_Glass": DEST + "/M_SoilVacuum_Glass", "M_SoilVacuum_Soil": DEST + "/MI_SoilVacuum_Soil"}
MESHES = {"SM_SoilVacuum": (1.0, 0.24, 0.07), "SM_SoilVacuum_Fan": (1.0, 0.045, 0.014), "SM_SoilVacuum_Needle": (1.0, 0.012, 0.004), "SM_SoilVacuum_Soil": (1.0, 0.045, 0.016)}
DIRT = 0.20                                              # more than this and the dial hides behind a grey veil in the dark
GLASS = """
float edge = pow(1.0 - saturate(dot(Eye, Nrm)), 3.0);
float dirt = saturate(T.r * 0.55 + T.g * 0.45);
Rough = lerp(0.07, 0.65, saturate(dirt * 1.3));
Alpha = saturate(0.02 + dirt * Dirt + T.b * 0.06 + edge * 0.52);
return lerp(float3(0.62, 0.74, 0.70), float3(0.50, 0.40, 0.28), saturate(dirt * 2.2)) * lerp(1.0, 0.75, edge);
"""


def log(m):
    unreal.log_warning("VV [G83] " + m)


def bring(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    assert a, name
    return a


def asset(name, cls, factory):
    path = DEST + "/" + name
    return unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, cls, factory)


def do_tex():
    for n, (srgb, how) in TEX.items():
        t = bring(SRC + "Textures/" + n + ".png", DEST, n)
        t.set_editor_property("srgb", srgb)
        t.set_editor_property("compression_settings", how)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if how == TC.TC_NORMALMAP else unreal.TextureGroup.TEXTUREGROUP_WORLD)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)
        log("%s %dx%d" % (n, t.blueprint_get_size_x(), t.blueprint_get_size_y()))


def glass():
    """Thin and a little dirty; one picture, no refraction, only the side that looks at the eye"""
    path = DEST + "/M_SoilVacuum_Glass"
    m = asset("M_SoilVacuum_Glass", unreal.Material, unreal.MaterialFactoryNew())
    # lit through the translucency volume: a third cheaper than per-pixel lights, and the jar is always in the player's face
    for k, v in (("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT), ("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)):
        m.set_editor_property(k, v)
    code = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    if isinstance(code, unreal.MaterialExpressionCustom):                                       # built before: only the text changes, the game holds the material
        code.set_editor_property("code", GLASS)
        for n in MEL.get_inputs_for_material_expression(m, code):
            if isinstance(n, unreal.MaterialExpressionScalarParameter):
                n.set_editor_property("default_value", DIRT)
    else:

        def node(cls, y, **k):
            n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -700, y)
            for p, v in k.items():
                n.set_editor_property(p, v)
            return n
        ins = (("T", node("TextureSample", 0, texture=unreal.load_asset(DEST + "/T_SoilVacuum_Glass"), sampler_type=KIND.SAMPLERTYPE_MASKS), "RGB"), ("Eye", node("CameraVectorWS", 260), ""),
               ("Nrm", node("VertexNormalWS", 360), ""), ("Dirt", node("ScalarParameter", 460, parameter_name="Dirt", default_value=DIRT), ""))
        c = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -300, 100)
        pins, outs = [], []
        for name, _, _ in ins:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", name)
            pins.append(i)
        for name in ("Rough", "Alpha"):
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
            outs.append(o)
        for k, v in (("code", GLASS), ("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3), ("description", "Glass"), ("inputs", pins), ("additional_outputs", outs)):
            c.set_editor_property(k, v)
        ok = [MEL.connect_material_expressions(src, out, c, name) for name, src, out in ins]
        ok += [MEL.connect_material_property(c, out, getattr(unreal.MaterialProperty, "MP_" + p)) for p, out in (("BASE_COLOR", "return"), ("ROUGHNESS", "Rough"), ("OPACITY", "Alpha"))]
        assert all(ok), ok
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    s = MEL.get_statistics(m)
    log("glass: %d pixel instructions, %d pictures" % (s.num_pixel_shader_instructions, s.num_pixel_texture_samples))


def do_mat():
    mi = asset("MI_SoilVacuum", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"))
    for k in ("BC", "N", "ORM"):
        MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset(DEST + "/T_SoilVacuum_" + k))
    so = asset("MI_SoilVacuum_Soil", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(so, unreal.load_asset("/Game/Art/DailyCave/M_SoilChip"))
    MEL.set_material_instance_scalar_parameter_value(so, "Scale", 1.0)
    MEL.set_material_instance_vector_parameter_value(so, "Color", unreal.LinearColor(1.5, 1.4, 1.26, 1))
    for i in (mi, so):
        MEL.update_material_instance(i)
        EAL.save_asset(DEST + "/" + i.get_name(), only_if_is_dirty=False)
    glass()


def do_mesh():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, screens in MESHES.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.build_nanite = True, False, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = bring(SRC + n + ".fbx", DEST, n, o)
        for i, m in enumerate(mesh.static_materials):
            mesh.set_material(i, unreal.load_asset(SLOTS[str(m.material_slot_name)]))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(1.0, screens[0])]
        sm.set_lods(mesh, opt)
        for i in (1, 2):
            if sm.import_lod(mesh, i, SRC + "%s_LOD%d.fbx" % (n, i)) != i:
                log("%s: LOD%d did not import" % (n, i))
        sm.set_lod_screen_sizes(mesh, list(screens))
        sm.remove_collisions(mesh)
        nan = sm.get_nanite_settings(mesh)
        if nan.enabled:
            nan.enabled = False
            sm.set_nanite_settings(mesh, nan)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)


def do_icon():
    n = "T_Icon_IB_SoilVacuum"
    t, like = bring(ROOT + "SourceArt/UI/Theme/IronBrass/%s.png" % n, UI, n), unreal.load_asset(UI + "/T_Icon_IB_PickAxe")
    for k in ("compression_settings", "lod_group", "mip_gen_settings", "srgb", "address_x", "address_y", "filter", "never_stream"):       # as its neighbours
        t.set_editor_property(k, like.get_editor_property(k))
    EAL.save_asset(UI + "/" + n, only_if_is_dirty=False)
    log("%s %dx%d, %s %s" % (n, t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.get_editor_property("compression_settings"), t.get_editor_property("lod_group")))


def do_check():
    """Sizes and axes as the game sees them, from the vertices themselves"""
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n in MESHES:
        mesh = unreal.load_asset(DEST + "/" + n)
        b = mesh.get_bounding_box()
        slots = [str(m.material_slot_name) + "=" + (m.material_interface.get_name() if m.material_interface else "-") for m in mesh.static_materials]
        lods = range(sm.get_lod_count(mesh))
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s sections %s screens %s collision %d nanite %s %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in lods], [mesh.get_num_sections(i) for i in lods], [round(s, 3) for s in sm.get_lod_screen_sizes(mesh)],
            sm.get_simple_collision_count(mesh) + sm.get_convex_collision_count(mesh), sm.get_nanite_settings(mesh).enabled, slots))
        d = mesh.get_static_mesh_description(0)
        P = [d.get_vertex_position(unreal.VertexID(i)) for i in range(d.get_vertex_count())]

        def span(name, ok):
            q = [p for p in P if ok(p)]
            log("  %s: %s" % (name, " ".join("%s %.1f..%.1f" % (k, min(getattr(p, k) for p in q), max(getattr(p, k) for p in q)) for k in "xyz") if q else "nothing"))
        if n == "SM_SoilVacuum":
            span("side handle, beyond y -13", lambda p: p.y < -13 and p.x < 40)
            span("beyond y +13 behind the mouth (must be nothing but the exhaust's can)", lambda p: p.y > 13 and p.x < 40)
            span("mouth, x over 61", lambda p: p.x > 61)
            span("jar and lid, z over 14.5", lambda p: p.z > 14.5 and p.x > 14)
            span("rear grip", lambda p: p.x < 1.2 and abs(p.z) < 5)
            span("exhaust's end", lambda p: p.y > 9.9 and p.z > 5.5 and p.x > 12.5)


if __name__ == "__main__":
    for w in [a for a in sys.argv[1:] if a in ("tex", "mat", "mesh", "icon", "check")] or ["tex", "mat", "mesh", "icon", "check"]:
        globals()["do_" + w]()

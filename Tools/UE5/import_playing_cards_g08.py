"""
G-08: the deck of cards into /Game/Art/Props/Cards and its sounds into /Game/Audio/Cards. Can run again.

  tex   T_PlayingCards     the sheet of Tools/Blender/build_playing_cards_g08.py, BC7, 4096 x 2048
  mat   M_PlayingCard      instance data 0 = card (suit * 13 + rank, 0..51; anything else shows the back on both sides), 1 = highlight 0..1
                           without instances the parameters CardId and Highlight do the same
  ship  MI_PlayingCard_Casino   the same card for the casino ship's strong lamps (G-117), without any shine (G-168)
  mesh  SM_PlayingCard
  snd   SFX_Card_*         Tools/Audio/make_card_sounds_g08.py

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_playing_cards_g08.py [tex mat ship mesh snd]"
  ... import_playing_cards_g08.py SFX_Card_Pisti SFX_Card_Bury"     only the sounds whose names begin so, nothing else (G-140)

A material that is there already only gets the new code, SPECULAR, BRIGHTNESS and RoughMin. For other new nodes or defaults delete Content/Art/Props/Cards/M_PlayingCard.uasset first and run `mat mesh`.
"""
import glob
import os
import sys

import unreal

EAL, MEL, TOOLS = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()
DEST, SOUNDS = "/Game/Art/Props/Cards", "/Game/Audio/Cards"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.SystemLibrary.get_project_directory())
SRC, WAV = ROOT + "SourceArt/Art/Props/Cards/", ROOT + "SourceArt/Audio/Cards/"


def log(m):
    unreal.log_warning("VV [G08] " + m)


def bring(path, folder, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = path, folder, name
    t.replace_existing = t.automated = True
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(folder + "/" + name)
    if not a:
        raise RuntimeError("Import failed: " + name)
    return a


def texture():
    t = bring(SRC + "T_PlayingCards.png", DEST, "T_PlayingCards")
    t.set_editor_properties({"srgb": True, "compression_settings": unreal.TextureCompressionSettings.TC_BC7, "lod_group": unreal.TextureGroup.TEXTUREGROUP_WORLD, "max_texture_size": 4096,
                             "mip_gen_settings": unreal.TextureMipGenSettings.TMGS_SHARPEN2, "virtual_texture_streaming": False,
                             # one card shows a 1/56 of the sheet over its whole UV square: the streamer would take a mip that is 14 times too small
                             "never_stream": True, "address_x": unreal.TextureAddress.TA_CLAMP, "address_y": unreal.TextureAddress.TA_CLAMP})
    EAL.save_asset(DEST + "/T_PlayingCards", only_if_is_dirty=False)
    log("T_PlayingCards %d x %d, %.1f MB" % (t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.blueprint_get_memory_size() / 1048576.0))


ATLAS_UV = """
float Card = floor(Id + 0.5);
float2 Cell = float2(13, 0);                                                     // the back
if (Vc.g > 0.5) { Cell = float2(13, 1); }                                        // the paper of the edges
else if (Vc.r > 0.5 && Card > -0.5 && Card < 51.5) { float Row = floor((Card + 0.5) / 13.0); Cell = float2(Card - Row * 13.0, Row); }
return (Cell + clamp(UV, 0.003, 0.997)) / float2(14, 4);
"""
LOOK = """
float Lum = dot(Pic, float3(0.3, 0.59, 0.11));
Rough = lerp(0.82, 0.87, saturate(Lum * 1.25));                                  // G-117: matt, a lamp close above leaves no white spot on a rank
float2 Cm = min(UV, 1 - UV) * float2(7.5, 10.7);                                 // from the edge of the card
float H = saturate(Highlight);
float Rim = Vc.g > 0.5 ? 1 : 1 - smoothstep(0.05, 0.24, min(Cm.x, Cm.y));
Glow = H * Warm * Rim * min(RimGlow, 0.2);                                       // the card he points at: a thin warm edge, its face stays paper
Glow += Pic * FaceGlow;                                                          // G-128: a hand held with its back to the yard's lamp is not black
return Pic * Brightness * lerp(1, Warm * 1.6, Rim * H);
"""
SPECULAR = 0.12
BRIGHTNESS = 0.6                                                                # the dorm's table
FACE_GLOW = 0.07                                                                # outside at night there is one lamp; the ship's tables have their own: none there
# the ship's eye is wide open at night: at 0.24 the paper is nearly white, at 0.6 it glows. G-168: and nothing of a lamp or a headlamp is mirrored in it
SHIP = {"Brightness": 0.125, "FaceGlow": 0.0, "RoughMin": 0.94, "Specular": 0.03}


def rough_floor(m, look):
    """G-168: RoughMin, the least roughness an instance allows. 0, the default, leaves the island's cards as they are."""
    P = unreal.MaterialProperty
    if isinstance(MEL.get_material_property_input_node(m, P.MP_ROUGHNESS), unreal.MaterialExpressionMax):
        return
    least = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -500, 900)
    least.set_editor_properties({"parameter_name": "RoughMin", "default_value": 0.0})
    most = MEL.create_material_expression(m, unreal.MaterialExpressionMax, -250, 800)
    assert MEL.connect_material_expressions(look, "Rough", most, "A") and MEL.connect_material_expressions(least, "", most, "B")
    assert MEL.connect_material_property(most, "", P.MP_ROUGHNESS)


def material():
    P, path = unreal.MaterialProperty, DEST + "/M_PlayingCard"
    if EAL.does_asset_exist(path):                                               # APistiTable holds it open: its nodes cannot be taken out, only their code changes
        m = unreal.load_asset(path)
        look = MEL.get_material_property_input_node(m, P.MP_BASE_COLOR)
        pic = [n for n in MEL.get_inputs_for_material_expression(m, look) if isinstance(n, unreal.MaterialExpressionTextureSample)][0]
        look.set_editor_property("code", LOOK.strip())
        MEL.get_inputs_for_material_expression(m, pic)[0].set_editor_property("code", ATLAS_UV.strip())
        MEL.get_material_property_input_node(m, P.MP_SPECULAR).set_editor_property("default_value", SPECULAR)
        for n in MEL.get_inputs_for_material_expression(m, look):
            new = {"Brightness": BRIGHTNESS, "FaceGlow": FACE_GLOW}.get(str(n.get_editor_property("parameter_name"))) if isinstance(n, unreal.MaterialExpressionScalarParameter) else None
            if new is not None:
                n.set_editor_property("default_value", new)
        rough_floor(m, look)
        MEL.recompile_material(m)
        EAL.save_asset(path, only_if_is_dirty=False)
        log("M_PlayingCard: new code")
        return
    m = TOOLS.create_asset("M_PlayingCard", DEST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_properties({"used_with_instanced_static_meshes": True, "two_sided": False, "blend_mode": unreal.BlendMode.BLEND_OPAQUE})
    y = [-600]

    def node(cls, *links, **props):
        n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), -1400 + 300 * min(len(links), 3), y[0])
        y[0] += 140
        for k, v in props.items():
            n.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, n, pin), (cls, pin)
        return n

    def custom(code, size, outs, *links):
        kind = lambda n: getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % n)
        c, ins, extra = node("Custom", code=code.strip(), output_type=kind(size)), [], []
        for name, _, _ in links:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", name)
            ins.append(i)
        c.set_editor_property("inputs", ins)
        for name, n in outs:
            o = unreal.CustomOutput()
            o.set_editor_properties({"output_name": name, "output_type": kind(n)})
            extra.append(o)
        c.set_editor_property("additional_outputs", extra)
        for name, src, out in links:
            assert MEL.connect_material_expressions(src, out, c, name), name
        return c

    par = lambda name, v: node("ScalarParameter", parameter_name=name, default_value=v)
    data = lambda i, name, v: node("PerInstanceCustomData", ("DefaultValue", par(name, v), ""), data_index=i, const_default_value=v)
    uv, vc = node("TextureCoordinate"), node("VertexColor")
    at = custom(ATLAS_UV, 2, (), ("UV", uv, ""), ("Vc", vc, ""), ("Id", data(0, "CardId", 52.0), ""))
    pic = node("TextureSample", ("UVs", at, ""), texture=unreal.load_asset(DEST + "/T_PlayingCards"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    look = custom(LOOK, 3, (("Rough", 1), ("Glow", 3)), ("Pic", pic, "RGB"), ("UV", uv, ""), ("Vc", vc, ""), ("Highlight", data(1, "Highlight", 0.0), ""),
                  ("Warm", node("VectorParameter", parameter_name="GlowColor", default_value=unreal.LinearColor(1.0, 0.42, 0.06, 1.0)), ""), ("RimGlow", par("RimGlow", 0.2), ""), ("FaceGlow", par("FaceGlow", FACE_GLOW), ""),
                  ("Brightness", par("Brightness", BRIGHTNESS), ""))
    # the same on the screen by day and by night
    glow = node("EyeAdaptationInverse", ("LightValueInput", look, "Glow"))
    for n, out, prop in ((look, "return", "BASE_COLOR"), (par("Specular", SPECULAR), "", "SPECULAR"), (glow, "", "EMISSIVE_COLOR")):
        assert MEL.connect_material_property(n, out, getattr(P, "MP_" + prop)), prop
    rough_floor(m, look)
    MEL.layout_material_expressions(m)
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    log("M_PlayingCard, instanced %s" % m.get_editor_property("used_with_instanced_static_meshes"))


def ship():
    path = DEST + "/MI_PlayingCard_Casino"
    if not EAL.does_asset_exist(path):
        TOOLS.create_asset("MI_PlayingCard_Casino", DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    i = unreal.load_asset(path)
    MEL.set_material_instance_parent(i, unreal.load_asset(DEST + "/M_PlayingCard"))
    for name, value in SHIP.items():
        MEL.set_material_instance_scalar_parameter_value(i, name, value)
    MEL.update_material_instance(i)
    EAL.save_asset(path, only_if_is_dirty=False)
    dorm = unreal.load_asset(DEST + "/M_PlayingCard")
    log("MI_PlayingCard_Casino (the dorm's): " + ", ".join("%s %.3f (%.3f)" % (n, MEL.get_material_instance_scalar_parameter_value(i, n), MEL.get_material_default_scalar_parameter_value(dorm, n)) for n in SHIP))


def mesh():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    q = o.static_mesh_import_data
    q.combine_meshes, q.generate_lightmap_u_vs, q.auto_generate_collision, q.build_nanite = True, False, False, False
    q.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    q.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    s = bring(SRC + "SM_PlayingCard.fbx", DEST, "SM_PlayingCard", o)
    s.set_material(0, unreal.load_asset(DEST + "/M_PlayingCard"))
    sm.remove_collisions(s)
    b = sm.get_lod_build_settings(s, 0)
    b.use_full_precision_u_vs, b.recompute_normals, b.recompute_tangents = True, False, True
    sm.set_lod_build_settings(s, 0, b)
    EAL.save_asset(DEST + "/SM_PlayingCard", only_if_is_dirty=False)
    b = s.get_bounding_box()
    log("SM_PlayingCard %s .. %s cm, %d triangles, %d LOD, vertex colours %s, nanite %s, %s" % (
        [round(v, 3) for v in b.min.to_tuple()], [round(v, 3) for v in b.max.to_tuple()], s.get_num_triangles(0), s.get_num_lods(), sm.has_vertex_colors(s),
        sm.get_nanite_settings(s).enabled, [x.material_interface.get_name() for x in s.static_materials]))


def sounds():
    for f in sorted(glob.glob(WAV + "SFX_Card_*.wav")):
        n = os.path.splitext(os.path.basename(f))[0]
        if only and not n.startswith(only):
            continue
        w = bring(f, SOUNDS, n)
        w.set_editor_property("looping", False)
        EAL.save_asset(SOUNDS + "/" + n, only_if_is_dirty=False)
        c, a = w.get_editor_property("sound_class_object"), w.get_editor_property("attenuation_settings")
        log("%s %.3f s, channels %d, class %s, attenuation %s" % (n, w.get_editor_property("duration"), w.get_editor_property("num_channels"), c.get_name() if c else None, a.get_name() if a else None))


only = tuple(a for a in sys.argv[1:] if a.startswith("SFX_Card_"))
want = ["snd"] if only else [a for a in sys.argv[1:] if a in ("tex", "mat", "ship", "mesh", "snd")] or ["tex", "mat", "ship", "mesh", "snd"]
for k, f in (("tex", texture), ("mat", material), ("ship", ship), ("mesh", mesh), ("snd", sounds)):
    if k in want:
        f()
log("done")

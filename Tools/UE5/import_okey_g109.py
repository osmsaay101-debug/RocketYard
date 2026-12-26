"""
G-109: everything of the Okey table except the code. No map is opened or saved. Can run again.

  tile    /Game/Art/Props/Okey   T_OkeyTiles, M_OkeyTile, SM_OkeyTile (2 LODs)          Tools/Blender/build_okey_tiles_g109.py
          M_OkeyTile: instance data 0 = face (colour * 13 + number - 1, 0..51; 52 the false joker; 53 and anything else blank), 1 = highlight 0..1,
          2 = read 0..1 (Read * ReadGlow of the picture's own light, for a rack with the lamp behind it); without instances the parameters
          FaceId, Highlight and Read do the same. Sides and back are always blank ivory.
  mat     only M_OkeyTile anew, and on SM_OkeyTile again (not part of a run without arguments)
  table   /Game/Art/Props/Okey   T_Okey_Table_BC/_N/_ORM, MI_Okey_Table (parent M_Dorm_Baked), SM_Okey_Table, SM_Okey_Rack          build_okey_table_g109.py
  snd     /Game/Audio/Okey       SFX_Okey_*                                             Tools/Audio/make_okey_sounds_g109.py
  anim    /Game/Art/Characters/Rigged   Anim_Prisoner_V3_Sit_Okey, _Play                Tools/Blender/build_okey_anims_g109.py
  check   sizes, triangles, LODs, collision, slots

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_okey_g109.py [tile mat table snd anim check]"

M_OkeyTile is always made from nothing. AOkeyTable's class holds it while the editor runs: if it cannot be deleted, delete M_OkeyTile.uasset first.
tile_matte_g209.py brings LOOK and the shine from here into the material that is there, without deleting it.
"""
import glob
import os
import sys

import unreal

EAL, MEL, TOOLS = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()
DEST, SOUNDS, RIG = "/Game/Art/Props/Okey", "/Game/Audio/Okey", "/Game/Art/Characters/Rigged"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.SystemLibrary.get_project_directory())
SRC, WAV, FBX = ROOT + "SourceArt/Art/Props/Okey/", ROOT + "SourceArt/Audio/Okey/", ROOT + "SourceArt/Art/Characters/Rigged/"
# name: LODs (part of the triangles, screen size), collision boxes in the file
MESHES = {
    "SM_Okey_Table": (((1.0, 1.0), (0.45, 0.26), (0.16, 0.10), (0.05, 0.04)), 6),
    "SM_Okey_Rack": (((1.0, 1.0), (0.45, 0.20), (0.15, 0.08)), 0),
}
CLIPS = {"Anim_Prisoner_V3_Sit_Okey": 4.0, "Anim_Prisoner_V3_Sit_Okey_Play": 0.8}


def log(m):
    unreal.log_warning("VV [G109] " + m)


def save(a):
    EAL.save_loaded_asset(a, only_if_is_dirty=False)


def bring(path, folder, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = path, folder, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(folder + "/" + name)
    if not a or not t.get_editor_property("imported_object_paths"):
        raise RuntimeError("[G109] not imported: " + name)
    return a


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def static_mesh(name, boxes=0, colours=False):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.one_convex_hull_per_ucx, d.build_nanite = True, False, boxes > 0, True, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    if colours:
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    if EAL.does_asset_exist(DEST + "/" + name):                                    # a clean start: an import over a mesh keeps old slots and hulls
        EAL.delete_asset(DEST + "/" + name)
    return bring(SRC + name + ".fbx", DEST, name, o)


# -- the tile --------------------------------------------------------------------------------------------------------------------------------
ATLAS_UV = """
float Face = floor(Id + 0.5);
float2 Cell = float2(13, 1);                                                     // blank ivory: sides, back, closed tiles
if (Vc.r > 0.5)
{
	if (Face > -0.5 && Face < 51.5) { float Row = floor((Face + 0.5) / 13.0); Cell = float2(Face - Row * 13.0, Row); }
	else if (Face > 51.5 && Face < 52.5) { Cell = float2(13, 0); }                // the false joker
}
return (Cell + clamp(UV, 0.006, 0.994)) / float2(14, 4);
"""
LOOK = """
float Lum = dot(Pic, float3(0.3, 0.59, 0.11));
Rough = lerp(0.82, 0.70, saturate(Lum * 1.2));                                   // G-209: dull, no lamp shines in the numbers (it was 0.46 to 0.34)
float3 Ink = Pic * lerp(0.5, 1.0, smoothstep(0.28, 0.58, Lum));                  // and the numbers darker, with a sharper edge
float2 Cm = min(UV, 1 - UV) * float2(2.9, 4.0);                                  // from the edge of the tile
float H = saturate(Highlight);
float Rim = Vc.g > 0.5 ? 1 : 1 - smoothstep(0.06, 0.34, min(Cm.x, Cm.y));
Glow = H * (Warm * Rim * RimGlow + Ink * float3(1.0, 0.80, 0.55) * FaceGlow);
Glow += saturate(Read) * ReadGlow * Ink;                                         // his own tiles with the lamp behind the rack: plain, no rim, no tint
return lerp(Ink * Brightness, Ink * lerp(1, Warm, Rim * 0.9), H);               // the tile he points at: full light and a warm golden rim
"""


def tile_texture():
    t = bring(SRC + "T_OkeyTiles.png", DEST, "T_OkeyTiles")
    t.set_editor_properties({"srgb": True, "compression_settings": unreal.TextureCompressionSettings.TC_BC7, "lod_group": unreal.TextureGroup.TEXTUREGROUP_WORLD, "max_texture_size": 2048,
                             "mip_gen_settings": unreal.TextureMipGenSettings.TMGS_SHARPEN2, "virtual_texture_streaming": False,
                             # one tile shows a 1/56 of the sheet over its whole UV square: the streamer would take a mip that is 14 times too small
                             "never_stream": True, "address_x": unreal.TextureAddress.TA_CLAMP, "address_y": unreal.TextureAddress.TA_CLAMP})
    save(t)
    log("T_OkeyTiles %d x %d, %.1f MB" % (t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.blueprint_get_memory_size() / 1048576.0))


def tile_material():
    P, path = unreal.MaterialProperty, DEST + "/M_OkeyTile"
    if EAL.does_asset_exist(path) and not EAL.delete_asset(path):                    # always from nothing, whatever pins it had
        raise RuntimeError("[G109] M_OkeyTile could not be deleted")
    m = TOOLS.create_asset("M_OkeyTile", DEST, unreal.Material, unreal.MaterialFactoryNew())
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
    at = custom(ATLAS_UV, 2, (), ("UV", uv, ""), ("Vc", vc, ""), ("Id", data(0, "FaceId", 53.0), ""))
    pic = node("TextureSample", ("UVs", at, ""), texture=unreal.load_asset(DEST + "/T_OkeyTiles"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    look = custom(LOOK, 3, (("Rough", 1), ("Glow", 3)), ("Pic", pic, "RGB"), ("UV", uv, ""), ("Vc", vc, ""), ("Highlight", data(1, "Highlight", 0.0), ""), ("Read", data(2, "Read", 0.0), ""),
                  ("Warm", node("VectorParameter", parameter_name="GlowColor", default_value=unreal.LinearColor(1.0, 0.42, 0.06, 1.0)), ""), ("RimGlow", par("RimGlow", 1.0), ""), ("FaceGlow", par("FaceGlow", 0.06), ""),
                  ("Brightness", par("Brightness", 0.6), ""), ("ReadGlow", par("ReadGlow", 0.3), ""))
    glow = node("EyeAdaptationInverse", ("LightValueInput", look, "Glow"))                  # the same on the screen by day and by night
    for n, out, prop in ((look, "return", "BASE_COLOR"), (look, "Rough", "ROUGHNESS"), (par("Specular", 0.15), "", "SPECULAR"), (glow, "", "EMISSIVE_COLOR")):
        assert MEL.connect_material_property(n, out, getattr(P, "MP_" + prop)), prop
    MEL.layout_material_expressions(m)
    MEL.recompile_material(m)
    save(m)
    log("M_OkeyTile, instanced %s" % m.get_editor_property("used_with_instanced_static_meshes"))
    return m


def material_only():
    """M_OkeyTile anew, on the tile that is already there"""
    m, s = tile_material(), unreal.load_asset(DEST + "/SM_OkeyTile")
    s.set_material(0, m)
    save(s)
    now = [x.material_interface.get_path_name() if x.material_interface else None for x in s.static_materials]
    log("SM_OkeyTile wears %s; parameters %s" % (now, sorted("%s=%.2f" % (n, MEL.get_material_default_scalar_parameter_value(m, n)) for n in MEL.get_scalar_parameter_names(m))))
    if now != [m.get_path_name()]:
        raise RuntimeError("[G109] the tile's material")


def tile():
    sm = editor()
    tile_texture()
    m = tile_material()
    s = static_mesh("SM_OkeyTile", colours=True)
    s.set_material(0, m)
    if sm.import_lod(s, 1, SRC + "SM_OkeyTile_LOD1.fbx") != 1:
        raise RuntimeError("[G109] LOD 1 of the tile")
    sm.set_lod_screen_sizes(s, [1.0, 0.040])
    sm.remove_collisions(s)
    for i in range(2):
        b = sm.get_lod_build_settings(s, i)
        b.use_full_precision_u_vs, b.recompute_normals, b.recompute_tangents = True, False, True
        sm.set_lod_build_settings(s, i, b)
    while len(s.static_materials) > 1:                                               # the LOD file must not bring a slot of its own
        raise RuntimeError("[G109] slots of the tile: %s" % [str(x.material_slot_name) for x in s.static_materials])
    save(s)


# -- table and rack --------------------------------------------------------------------------------------------------------------------------
def table():
    sm, C, tex = editor(), unreal.TextureCompressionSettings, {}
    for k, c in (("BC", C.TC_DEFAULT), ("N", C.TC_NORMALMAP), ("ORM", C.TC_MASKS)):
        t = tex[k] = bring(SRC + "T_Okey_Table_%s.png" % k, DEST, "T_Okey_Table_" + k)
        t.set_editor_property("srgb", k == "BC")
        t.set_editor_property("compression_settings", c)
        if k == "ORM":
            t.set_editor_property("max_texture_size", 1024)                        # wear and shine do not need the full size
        save(t)
    path = DEST + "/MI_Okey_Table"
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("MI_Okey_Table", DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"))
    for k, t in tex.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.set_material_instance_scalar_parameter_value(mi, "Brightness", 1.0)
    MEL.update_material_instance(mi)
    save(mi)
    for n, (lods, boxes) in MESHES.items():
        s = static_mesh(n, boxes)
        for i in range(len(s.static_materials)):
            s.set_material(i, mi)
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, z) for p, z in lods]
        sm.set_lods(s, opt)
        sm.set_lod_screen_sizes(s, [z for _, z in lods])
        if not boxes:
            sm.remove_collisions(s)
        s.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        save(s)


# -- sounds and clips ------------------------------------------------------------------------------------------------------------------------
def sounds():
    for f in sorted(glob.glob(WAV + "SFX_Okey_*.wav")):
        n = os.path.splitext(os.path.basename(f))[0]
        w = bring(f, SOUNDS, n)
        w.set_editor_property("looping", False)
        save(w)
        log("%s %.2f s, channels %d" % (n, w.get_editor_property("duration"), w.get_editor_property("num_channels")))


def clips():
    skeleton = unreal.load_asset(RIG + "/SK_Prisoner_V3_Clean").get_editor_property("skeleton")
    for n, seconds in CLIPS.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = False, False, True, False, False
        o.mesh_type_to_import, o.skeleton, o.automated_import_should_detect_type = unreal.FBXImportType.FBXIT_ANIMATION, skeleton, False
        a = bring(FBX + n + ".fbx", RIG, n, o)
        a.set_editor_property("enable_root_motion", False)
        save(a)
        ok = abs(a.get_play_length() - seconds) < 0.002 and a.get_editor_property("skeleton") == skeleton
        log("%s %.3f s, %d frames, hips %s%s" % (n, a.get_play_length(), unreal.AnimationLibrary.get_num_frames(a), unreal.AnimationLibrary.get_bone_pose_for_time(a, "Hips", 0.0, False).translation, "" if ok else "  WRONG"))


def check():
    sm = editor()
    for n in ("SM_Okey_Table", "SM_Okey_Rack", "SM_OkeyTile"):
        if not EAL.does_asset_exist(DEST + "/" + n):
            log("not there yet: " + n)
            continue
        s = unreal.load_asset(DEST + "/" + n)
        b = s.get_bounding_box()
        log("%s x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f tris %s screen %s hulls %d boxes %d colours %s slots %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [s.get_num_triangles(i) for i in range(sm.get_lod_count(s))], [round(v, 3) for v in sm.get_lod_screen_sizes(s)],
            sm.get_convex_collision_count(s), sm.get_simple_collision_count(s), sm.has_vertex_colors(s) if n == "SM_OkeyTile" else "-",                 # it crashes on LODs the engine made: they have no source mesh
            ["%s=%s" % (q.material_slot_name, q.material_interface.get_name() if q.material_interface else None) for q in s.static_materials]))


JOBS = (("tile", tile), ("mat", material_only), ("table", table), ("snd", sounds), ("anim", clips), ("check", check))
want = [a for a in sys.argv[1:] if a in dict(JOBS)] or [k for k, _ in JOBS if k != "mat"]
for k, f in JOBS:
    if k in want:
        f()
log("done")

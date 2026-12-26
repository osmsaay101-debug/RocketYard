"""
G-179: everything of the matches that is not code. Can run again; an asset that is there is imported over.

  Tools/Blender/build_sports_anims_g179.py   -> Rigged/Anim_Prisoner_V3_BallDunk, _BallLayup, Avatar/Anim_Av_Guard_Whistle, _Guard_Card
  Tools/Blender/build_sports_props_g179.py   -> DormIsland/SM_Dorm_RefWhistle, _RefCard_Yellow/_Red, _TeamBand_Red/_Blue, one MI_Dorm_RefParts, no collision
  Tools/Audio/make_sports_sounds_g179.py     -> Audio/Sports/SFX_Ref_Whistle_Short, _Long

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_sports_g179.py [clips] [props] [sounds]"      no word: all
"""
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
WHAT, sys.argv = sys.argv[1:] or ["clips", "props", "sounds"], sys.argv[:1]
import place_dorm_west_g27 as west  # noqa: E402

EAL, TOOLS = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
CHARS, SOUNDS = "/Game/Art/Characters/", "/Game/Audio/Sports"
CLIPS = (("Rigged", "Anim_Prisoner_V3_BallDunk", 3.6), ("Rigged", "Anim_Prisoner_V3_BallLayup", 1.4), ("Avatar", "Anim_Av_Guard_Whistle", 2.0), ("Avatar", "Anim_Av_Guard_Card", 2.4))
MESHES = ("SM_Dorm_RefWhistle", "SM_Dorm_RefCard_Yellow", "SM_Dorm_RefCard_Red", "SM_Dorm_TeamBand_Red", "SM_Dorm_TeamBand_Blue")
WAVES = (("SFX_Ref_Whistle_Short", 0.35), ("SFX_Ref_Whistle_Long", 1.10))
bad = []


def log(m, ok=True):
    unreal.log_warning("VV [G179] %s%s" % ("" if ok else "WRONG ", m))
    if not ok:
        bad.append(m)


def task(file, folder, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.replace_existing, t.automated, t.save = file, folder, name, True, True, False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    return unreal.load_asset(folder + "/" + name) if t.get_editor_property("imported_object_paths") else None


def clips():
    skeleton = unreal.load_asset(CHARS + "Rigged/SK_Prisoner_V3_Clean").get_editor_property("skeleton")
    for folder, name, long_ in CLIPS:
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = False, False, True, False, False
        o.mesh_type_to_import, o.skeleton = unreal.FBXImportType.FBXIT_ANIMATION, skeleton
        o.automated_import_should_detect_type = False
        a = task(ROOT + "SourceArt/Art/Characters/%s/%s.fbx" % (folder, name), CHARS + folder, name, o)
        if not a:
            log("%s: not imported" % name, False)
            continue
        a.set_editor_property("enable_root_motion", False)
        saved = EAL.save_loaded_asset(a, only_if_is_dirty=False)
        log("%s %.3f s, saved %s" % (name, a.get_play_length(), saved), saved and abs(a.get_play_length() - long_) < .002)


def props():
    west.import_textures(["T_Dorm_RefParts_" + s for s in ("BC", "N", "ORM")])
    mi = west.instance("MI_Dorm_RefParts", "M_Dorm_Baked", {s: "T_Dorm_RefParts_" + s for s in ("BC", "N", "ORM")})
    unreal.load_module("StaticMeshEditor")                                                    # a commandlet does not load it by itself
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for name in MESHES:
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        m = task(west.SRC + name + ".fbx", west.DEST, name, o)
        if not m:
            log("%s: not imported" % name, False)
            continue
        for i in range(len(m.static_materials)):
            m.set_material(i, mi)
        sm.remove_collisions(m)
        saved, b = EAL.save_loaded_asset(m, only_if_is_dirty=False), m.get_bounding_box()
        n = sm.get_simple_collision_count(m)
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f cm, %d triangles, %d collision shapes, %s, saved %s" % (
            name, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, m.get_num_triangles(0), n, m.get_material(0).get_name(), saved), saved and n == 0)


def sounds():
    like = unreal.load_asset("/Game/Audio/Player/SFX_Player_LandHard").get_editor_property("sound_class_object")      # the volume slider of the player's other sounds
    far = unreal.load_asset("/Game/Audio/Environment/ATT_LoudEvents") or next((unreal.load_asset(p.split(".")[0]) for p in EAL.list_assets("/Game/Audio", True, False) if p.endswith("ATT_LoudEvents")), None)
    if far:
        s = far.get_editor_property("attenuation")
        log("ATT_LoudEvents: full to %s, falls over %.0f cm" % (s.get_editor_property("attenuation_shape_extents"), s.get_editor_property("falloff_distance")))
    for name, long_ in WAVES:
        w = task(ROOT + "SourceArt/Audio/Sports/%s.wav" % name, SOUNDS, name)
        if not isinstance(w, unreal.SoundWave):
            log("%s: not imported" % name, False)
            continue
        w.set_editor_property("looping", False)
        w.set_editor_property("sound_class_object", like)
        w.set_editor_property("attenuation_settings", far)
        saved, t = EAL.save_loaded_asset(w, only_if_is_dirty=False), w.get_editor_property("duration")
        log("%s %.3f s, %d ch, class %s, %s, saved %s" % (name, t, w.get_editor_property("num_channels"), like.get_name() if like else None, far.get_name() if far else "NO attenuation", saved), saved and abs(t - long_) < .01)


for what in WHAT:
    {"clips": clips, "props": props, "sounds": sounds}[what]()
log("zz done, %d wrong %s" % (len(bad), bad))

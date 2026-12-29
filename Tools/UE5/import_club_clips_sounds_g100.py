"""G-100: import the club's prisoner clips and sounds.

clips   SourceArt/Art/Characters/Rigged/Anim_Prisoner_V3_{Sit_Sofa,Sit_Bar,Drink,Drink_Hold,TossMoney}.fbx (Tools/Blender/build_club_anims_g100.py)
        -> /Game/Art/Characters/Rigged, on the V3 skeleton, root motion off
sounds  SourceArt/Audio/Club/*.wav (Tools/Blender/generate_club_sounds_g100.py) -> /Game/Audio/Club, with
        ATT_Club_Music (the band and everything that happens on the stage) and ATT_Club_Close (what a guest does)

UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_club_clips_sounds_g100.py [clips] [sounds]"
Without words both. Safe to run again. Every line starts with VV [G100]; a problem says FAILED.
"""
import glob
import os
import sys

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
RIG_DIR = os.path.join(ROOT, "SourceArt", "Art", "Characters", "Rigged")
WAV_DIR = os.path.join(ROOT, "SourceArt", "Audio", "Club")
RIG, CLUB = "/Game/Art/Characters/Rigged", "/Game/Audio/Club"
CLIPS = {"Anim_Prisoner_V3_Sit_Sofa": 4.0, "Anim_Prisoner_V3_Sit_Bar": 4.0, "Anim_Prisoner_V3_Drink": 1.6, "Anim_Prisoner_V3_Drink_Hold": 2.0, "Anim_Prisoner_V3_TossMoney": .8}
WAVES = ["MUS_Club_Dancer_Loop", "MUS_Club_Dayi_Loop", "SFX_Club_RecordScratch", "SFX_Club_DrumRoll", "SFX_Club_Cheer", "SFX_Club_Boo", "SFX_Club_MoneyFlick_01", "SFX_Club_MoneyFlick_02",
         "SFX_Club_MoneyFlick_03", "SFX_Club_CoinJingle", "SFX_Club_SodaOpen", "SFX_Club_Pour", "SFX_Club_Gulp_01", "SFX_Club_Gulp_02", "SFX_Club_Burp_01", "SFX_Club_Burp_02", "SFX_Club_GlassDown"]
STAGE = ("MUS_", "SFX_Club_RecordScratch", "SFX_Club_DrumRoll", "SFX_Club_Cheer", "SFX_Club_Boo")

EAL = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
bad = 0


def say(text):
    unreal.log_warning("VV [G100] " + text)


def failed(text):
    global bad
    bad += 1
    say("FAILED " + text)


def attempt(what, do):
    """Runs one step; a problem is logged and the rest goes on"""
    try:
        return do()
    except Exception as e:
        failed("%s: %s" % (what, e))


def task(path, folder, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = path, folder, name
    t.replace_existing, t.automated, t.save = True, True, False
    if options:
        t.options = options
    return t


def import_clip(name, seconds):
    path = os.path.join(RIG_DIR, name + ".fbx")
    if not os.path.exists(path):
        return failed("%s: no file %s" % (name, path))
    o = unreal.FbxImportUI()
    o.set_editor_property("automated_import_should_detect_type", False)
    o.import_mesh, o.import_as_skeletal, o.import_animations = False, False, True
    o.import_materials, o.import_textures = False, False
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
    o.skeleton = unreal.load_asset(RIG + "/SK_Prisoner_V3_Clean").get_editor_property("skeleton")
    t = task(path, RIG, name, o)
    tools.import_asset_tasks([t])
    a = unreal.load_asset(RIG + "/" + name)
    if not isinstance(a, unreal.AnimSequence) or not t.get_editor_property("imported_object_paths"):
        return failed(name + ": not imported")
    a.set_editor_property("enable_root_motion", False)
    if not EAL.save_loaded_asset(a, only_if_is_dirty=False):
        failed(name + ": not saved")
    hips = unreal.AnimationLibrary.get_bone_pose_for_time(a, "Hips", 0.0, False).translation
    say("%s %.2f s, hips at (%.1f, %.1f, %.1f)" % (name, a.get_play_length(), hips.x, hips.y, hips.z))
    if abs(a.get_play_length() - seconds) > .05:
        failed("%s: %.2f s long, not %.2f" % (name, a.get_play_length(), seconds))


def attenuation(name, inner, falloff):
    path = CLUB + "/" + name
    att = EAL.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(name, CLUB, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    s = att.get_editor_property("attenuation")
    for k, v in (("attenuate", True), ("spatialize", True), ("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND), ("attenuation_shape", unreal.AttenuationShape.SPHERE),
                 ("attenuation_shape_extents", unreal.Vector(inner, 0.0, 0.0)), ("falloff_distance", falloff), ("d_b_attenuation_at_max", -45.0)):
        s.set_editor_property(k, v)
    att.set_editor_property("attenuation", s)
    if not EAL.save_loaded_asset(att, only_if_is_dirty=False):
        failed(name + ": not saved")
    say("%s inner %.0f cm, falloff %.0f cm" % (name, inner, falloff))
    return att


def finish_wave(name, music, close):
    w = EAL.load_asset(CLUB + "/" + name)
    if not isinstance(w, unreal.SoundWave):
        return failed(name + ": not imported")
    loop = name.endswith("_Loop")
    w.set_editor_property("looping", loop)
    att = music if name.startswith(STAGE) else close
    if att:
        w.set_editor_property("attenuation_settings", att)
    if loop:                                                                                       # half a minute of music: streamed, its first chunk ready with the ship
        for k, v in (("sound_asset_compression_type", lambda: unreal.SoundAssetCompressionType.BINK_AUDIO), ("compression_quality", lambda: 60), ("loading_behavior", lambda: unreal.SoundWaveLoadingBehavior.PRIME_ON_LOAD)):
            attempt("%s.%s" % (name, k), lambda: w.set_editor_property(k, v()))
    if not EAL.save_loaded_asset(w, only_if_is_dirty=False):
        failed(name + ": not saved")
    say("%s %.3f s, %d ch, looping %s, %s" % (name, w.get_editor_property("duration"), w.get_editor_property("num_channels"), w.get_editor_property("looping"), att.get_name() if att else "no attenuation"))


def import_sounds():
    have = {os.path.splitext(os.path.basename(f))[0]: f for f in glob.glob(os.path.join(WAV_DIR, "*.wav"))}
    for n in WAVES:
        if n not in have:
            failed("%s: no file in %s" % (n, WAV_DIR))
    names = [n for n in WAVES if n in have and (n in words or not set(words) & set(WAVES))]                 # "sounds MUS_x": only that one
    tools.import_asset_tasks([task(have[n], CLUB, n) for n in names])
    music = attempt("ATT_Club_Music", lambda: attenuation("ATT_Club_Music", 500.0, 1800.0))
    close = attempt("ATT_Club_Close", lambda: attenuation("ATT_Club_Close", 200.0, 900.0))
    for n in names:
        attempt(n, lambda: finish_wave(n, music, close))


words = sys.argv[1:]
if not words or "clips" in words:
    for clip, length in CLIPS.items():
        attempt(clip, lambda: import_clip(clip, length))
if not words or "sounds" in words:
    attempt("sounds", import_sounds)
say("done, %d problems" % bad)

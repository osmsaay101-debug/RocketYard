"""
G-125 / G-126: the canteen's and the smokers' sounds, SourceArt/Audio/Canteen/*.wav (Tools/Audio/make_canteen_sounds_g125.py) -> /Game/Audio/Canteen, and
ATT_Canteen_Shutter, with which the shutter is heard to about 25 m. Everything else sounds with the club's ATT_Club_Close. Can run again.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_canteen_sounds_g125.py"
"""
import glob
import os

import unreal

EAL, TOOLS = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
SRC = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Audio/Canteen/"
DEST, CLOSE = "/Game/Audio/Canteen", "/Game/Audio/Club/ATT_Club_Close"
LOOPS = ("SFX_Shutter_Run", "SFX_Smoke_Draw")


def say(m):
    unreal.log_warning("VV [G125] " + m)


def shutter_attenuation():
    name = "ATT_Canteen_Shutter"
    path = DEST + "/" + name
    att = EAL.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    s = att.get_editor_property("attenuation")
    for k, v in (("attenuate", True), ("spatialize", True), ("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND), ("attenuation_shape", unreal.AttenuationShape.SPHERE),
                 ("attenuation_shape_extents", unreal.Vector(300.0, 0.0, 0.0)), ("falloff_distance", 2300.0), ("d_b_attenuation_at_max", -45.0)):
        s.set_editor_property(k, v)
    att.set_editor_property("attenuation", s)
    say("%s: full to 3 m, gone at 26 m, saved %s" % (name, EAL.save_loaded_asset(att, only_if_is_dirty=False)))
    return att


shutter, close = shutter_attenuation(), unreal.load_asset(CLOSE)
like = unreal.load_asset("/Game/Audio/Player/SFX_Player_LandHard").get_editor_property("sound_class_object")      # the volume slider of the player's other sounds
bad = 0
for f in sorted(glob.glob(SRC + "*.wav")):
    n = os.path.splitext(os.path.basename(f))[0]
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.replace_existing, t.automated, t.save = f, DEST, n, True, True, False
    TOOLS.import_asset_tasks([t])
    w = unreal.load_asset(DEST + "/" + n)
    if not isinstance(w, unreal.SoundWave):
        bad += 1
        say("FAILED " + n)
        continue
    w.set_editor_property("looping", n in LOOPS)
    if n in LOOPS:                                                             # so short that it stays as it is: sample against sample at the seam
        w.set_editor_property("sound_asset_compression_type", unreal.SoundAssetCompressionType.PCM)
    w.set_editor_property("sound_class_object", like)
    w.set_editor_property("attenuation_settings", shutter if n.startswith("SFX_Shutter") else close)
    ok = EAL.save_loaded_asset(w, only_if_is_dirty=False)
    say("%-22s %.3f s, %d ch, looping %s, %s, %s, class %s, saved %s" % (n, w.get_editor_property("duration"), w.get_editor_property("num_channels"), w.get_editor_property("looping"),
        str(w.get_editor_property("sound_asset_compression_type")).split(".")[-1].split(":")[0], w.get_editor_property("attenuation_settings").get_name(), like.get_name() if like else None, ok))
say("done, %d problems" % bad)

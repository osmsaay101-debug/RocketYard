"""
G-323, G-333: SourceArt/Audio/Instruments/*.wav -> /Game/Audio/Instruments (ARYInstrument loads them by name). Can run again.
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<full path>/Tools/UE5/import_instrument_sounds_g323.py"
"""
import glob
import os

import unreal

EAL, TOOLS = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
SRC = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Audio/Instruments/"
DEST = "/Game/Audio/Instruments"
like = unreal.load_asset("/Game/Audio/Classes/SC_Effects")                       # the "effects" slider and the level of the whole game (G-245, G-319)
good = bad = 0
for f in sorted(glob.glob(SRC + "*.wav")):
    n = os.path.splitext(os.path.basename(f))[0]
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.replace_existing, t.automated, t.save = f, DEST, n, True, True, False
    TOOLS.import_asset_tasks([t])
    w = unreal.load_asset(DEST + "/" + n)
    if not isinstance(w, unreal.SoundWave):
        bad += 1
        unreal.log_warning("VV [G323] FAILED " + n)
        continue
    w.set_editor_property("sound_class_object", like)
    good += bool(EAL.save_loaded_asset(w, only_if_is_dirty=False))
unreal.log_warning("VV [G323] done: %d saved, %d problems, class %s" % (good, bad, like.get_name() if like else None))

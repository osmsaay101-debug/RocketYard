"""G-312: SourceArt/Audio/Escape/*.wav (Tools/Audio/make_ending_sounds_g312.py) -> /Game/Audio/Environment. Can run again.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_ending_sounds_g312.py"
"""
import glob
import os

import unreal

SRC, DEST = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Audio/Escape/", "/Game/Audio/Environment"
for f in sorted(glob.glob(SRC + "*.wav")):
    t, n = unreal.AssetImportTask(), os.path.splitext(os.path.basename(f))[0]
    t.filename, t.destination_path, t.destination_name, t.replace_existing, t.automated, t.save = f, DEST, n, True, True, True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    unreal.log_warning("VV %s %s" % (n, isinstance(unreal.load_asset(DEST + "/" + n), unreal.SoundWave)))

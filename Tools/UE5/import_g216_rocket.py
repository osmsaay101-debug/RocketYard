"""
G-216..G-219: fills DT_RocketParts and DT_RocketCrew from their CSV files and imports the helicopter's sound
(Tools/Audio/make_drop_heli_sound_g217.py). Can run again. Models: import_rocket_delivery_g216.py, import_rocket_fit_g216.py.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_g216_rocket.py"
"""
import os

import unreal

EAL, F = unreal.EditorAssetLibrary, unreal.DataTableFunctionLibrary
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
for name in ("DT_RocketParts", "DT_RocketCrew"):
    dt = EAL.load_asset("/Game/Data/" + name)
    ok = F.fill_data_table_from_csv_file(dt, os.path.join(ROOT, "Content", "Data", name + ".csv"))
    unreal.log_warning("VV %s ok=%s saved=%s rows=%d" % (name, ok, EAL.save_loaded_asset(dt, False), len(F.get_data_table_row_names(dt))))

t = unreal.AssetImportTask()
t.filename, t.destination_path, t.destination_name = ROOT + "SourceArt/Audio/Environment/SFX_DropHeli_Loop.wav", "/Game/Audio/Environment", "SFX_DropHeli_Loop"
t.replace_existing, t.automated, t.save = True, True, False
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
w = unreal.load_asset("/Game/Audio/Environment/SFX_DropHeli_Loop")
w.set_editor_property("looping", True)
w.set_editor_property("sound_asset_compression_type", unreal.SoundAssetCompressionType.PCM)
w.set_editor_property("sound_class_object", unreal.load_asset("/Game/Audio/Player/SFX_Player_LandHard").get_editor_property("sound_class_object"))
unreal.log_warning("VV sound %.2f s saved %s" % (w.get_editor_property("duration"), EAL.save_loaded_asset(w, False)))

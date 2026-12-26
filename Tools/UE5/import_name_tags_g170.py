"""
G-170: DT_NameTags from its CSV: how far a player's name over his head is to be seen, how it comes and goes, its size.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_name_tags_g170.py"
"""
import os

import unreal

DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data")
EAL, F = unreal.EditorAssetLibrary, unreal.DataTableFunctionLibrary
NAME = "DT_NameTags"

path = "/Game/Data/" + NAME
if EAL.does_asset_exist(path):
    dt = EAL.load_asset(path)
else:
    factory = unreal.DataTableFactory()
    factory.struct = unreal.load_object(None, "/Script/RocketYard.NameTagRulesRow")
    dt = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, "/Game/Data", unreal.DataTable, factory)
ok = F.fill_data_table_from_csv_file(dt, os.path.join(DATA, NAME + ".csv"))
saved = EAL.save_loaded_asset(dt, False)
unreal.log_warning("VV %s import ok=%s saved=%s rows=%s" % (NAME, ok, saved, F.get_data_table_row_names(dt)))
cols = open(os.path.join(DATA, NAME + ".csv"), encoding="utf-8").readline().strip().split(",")[1:]
unreal.log_warning("VV   " + " ".join("%s=%s" % (c, F.get_data_table_column_as_string(dt, c)[0]) for c in cols))

"""
G-146, G-147: DT_Tuktuk (the load holds it down in a bend) and DT_Canteen (four cigarettes in a pack) from their CSVs.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_tables_g144.py"
"""
import os

import unreal

DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data")
F = unreal.DataTableFunctionLibrary
SHOW = {"DT_Tuktuk": ("TipLimit", "TipLimitFull", "FullLoadPace", "Park"), "DT_Canteen": ("DisplayName", "Kind", "Uses", "Price")}

for name, cols in SHOW.items():
    dt = unreal.EditorAssetLibrary.load_asset("/Game/Data/" + name)
    ok = F.fill_data_table_from_csv_file(dt, os.path.join(DATA, name + ".csv"))
    saved = unreal.EditorAssetLibrary.save_loaded_asset(dt, False)
    unreal.log_warning("VV %s import ok=%s saved=%s rows=%s" % (name, ok, saved, [str(r) for r in F.get_data_table_row_names(dt)]))
    for c in cols:
        unreal.log_warning("VV   %s: %s" % (c, list(F.get_data_table_column_as_string(dt, c))))

# F5-02: re-imports Content/Data/DT_NightBoats.csv (new SpawnWeight column) into /Game/Data/DT_NightBoats
import os, unreal
csv = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data", "DT_NightBoats.csv")
dt = unreal.EditorAssetLibrary.load_asset("/Game/Data/DT_NightBoats")
ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(dt, csv)
unreal.EditorAssetLibrary.save_loaded_asset(dt)
names = unreal.DataTableFunctionLibrary.get_data_table_row_names(dt)
col = unreal.DataTableFunctionLibrary.get_data_table_column_as_string(dt, "SpawnWeight")
unreal.log_warning("F5-02 DT_NightBoats ok=%s rows=%s weights=%s" % (ok, [str(n) for n in names], list(col)))

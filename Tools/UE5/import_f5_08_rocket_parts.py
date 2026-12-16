# F5-08: re-imports Content/Data/DT_RocketParts.csv (new AssemblySteps column) into /Game/Data/DT_RocketParts
import os, unreal
csv = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data", "DT_RocketParts.csv")
dt = unreal.EditorAssetLibrary.load_asset("/Game/Data/DT_RocketParts")
ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(dt, csv)
unreal.EditorAssetLibrary.save_loaded_asset(dt)
names = unreal.DataTableFunctionLibrary.get_data_table_row_names(dt)
col = unreal.DataTableFunctionLibrary.get_data_table_column_as_string(dt, "AssemblySteps")
unreal.log_warning("F5-08 DT_RocketParts ok=%s rows=%s steps=%s" % (ok, [str(n) for n in names], list(col)))

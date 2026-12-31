# G-366: Content/Data/DT_TowerWatch.csv into /Game/Data/DT_TowerWatch (FTowerWatchRow). Run it again after a change of the csv.
import os, unreal

EAL = unreal.EditorAssetLibrary
path = "/Game/Data/DT_TowerWatch"
table = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
if not table:
    factory = unreal.DataTableFactory()
    factory.struct = unreal.load_object(None, "/Script/RocketYard.TowerWatchRow")
    table = unreal.AssetToolsHelpers.get_asset_tools().create_asset("DT_TowerWatch", "/Game/Data", unreal.DataTable, factory)
csv = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Data", "DT_TowerWatch.csv")
ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(table, csv)
unreal.log_warning("VV table filled %s, rows %s, saved %s" % (ok, unreal.DataTableFunctionLibrary.get_data_table_row_names(table), EAL.save_loaded_asset(table, False)))

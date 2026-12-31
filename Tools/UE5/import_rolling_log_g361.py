# G-361: Content/Data/DT_RollingLog.csv into /Game/Data/DT_RollingLog (FRYLogRules). Run it again after a change of the csv.
import os, unreal

EAL = unreal.EditorAssetLibrary
path = "/Game/Data/DT_RollingLog"
table = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
if not table:
    factory = unreal.DataTableFactory()
    factory.struct = unreal.load_object(None, "/Script/RocketYard.RYLogRules")
    table = unreal.AssetToolsHelpers.get_asset_tools().create_asset("DT_RollingLog", "/Game/Data", unreal.DataTable, factory)
csv = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Data", "DT_RollingLog.csv")
ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(table, csv)
unreal.log_warning("VV table filled %s, rows %s, saved %s" % (ok, unreal.DataTableFunctionLibrary.get_data_table_row_names(table), EAL.save_loaded_asset(table, False)))

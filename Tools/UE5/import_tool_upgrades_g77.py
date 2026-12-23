"""G-77, G-72: creates/updates DT_ToolUpgrades (price of one step of any tool, and how much wider the pick digs) from Content/Data/DT_ToolUpgrades.csv.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_tool_upgrades_g77.py"
"""
import os
import unreal

NAME = "DT_ToolUpgrades"
CSV = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Data", NAME + ".csv")
path = "/Game/Data/" + NAME
table = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
if not table:
    factory = unreal.DataTableFactory()
    factory.struct = unreal.load_object(None, "/Script/RocketYard.ToolUpgradeRow")
    table = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, "/Game/Data", unreal.DataTable, factory)
lib = unreal.DataTableFunctionLibrary
ok = lib.fill_data_table_from_csv_file(table, CSV)
unreal.EditorAssetLibrary.save_loaded_asset(table, False)
unreal.log_warning("VV %s ok=%s %s" % (NAME, ok, list(zip([str(r) for r in lib.get_data_table_row_names(table)], lib.get_data_table_column_as_string(table, "Price"), lib.get_data_table_column_as_string(table, "DigWider")))))

"""
G-172: the tables of the economy from their CSV files.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_tables_g172.py [only=DT_Economy,...]"

DT_Economy is new; the others are only filled again. The numbers come from Tools/Tests/economy_g172.py.
"""
import os
import sys

import unreal

NEW = {"DT_Economy": "RYEconomyRow"}
TABLES = list(NEW) + [
    "DT_BlackMarket", "DT_CaveLuck", "DT_CaveOddities", "DT_CaveTeam", "DT_DailyCave", "DT_DailyQuotas", "DT_FishGems",
    "DT_Haggle", "DT_RocketParts", "DT_SeaCatch", "DT_ToolUpgrades", "DT_TradeGoods",
]
DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data")
EAL, F = unreal.EditorAssetLibrary, unreal.DataTableFunctionLibrary
only = next((a[5:].split(",") for a in sys.argv[1:] if a.startswith("only=")), TABLES)

for name in only:
    path = "/Game/Data/" + name
    if EAL.does_asset_exist(path):
        dt = EAL.load_asset(path)
    else:
        factory = unreal.DataTableFactory()
        factory.struct = unreal.load_object(None, "/Script/RocketYard." + NEW[name])
        dt = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, "/Game/Data", unreal.DataTable, factory)
    ok = F.fill_data_table_from_csv_file(dt, os.path.join(DATA, name + ".csv"))
    saved = EAL.save_loaded_asset(dt, False)
    unreal.log_warning("VV %s import ok=%s saved=%s rows=%d" % (name, ok, saved, len(F.get_data_table_row_names(dt))))

"""
G-153: the data tables of the island's jobs from their CSV files.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_tables_g153.py [only=DT_Watch,...]"

TABLES: name -> row struct. A new table is one more line here and its CSV in Content/Data.
"""
import os
import sys

import unreal

TABLES = {
    "DT_Watch": "WatchRulesRow",
    "DT_GuardRules": "GuardRulesRow",
    "DT_GuardWays": "GuardPlaceRow",      # its CSV comes from plan_guard_ways_g171.py
    "DT_GuardPosts": "GuardBeatRow",      # ... and this one too
    "DT_GuardHunt": "GuardHuntRow",
    "DT_DailyCave": "DailyCaveRow",
    "DT_CasinoRules": "CasinoRulesRow",
    "DT_WorkDrops": "WorkDropRow",        # names with Turkish letters
    "DT_LabyrinthLoot": "LabyrinthLootRow",
    "DT_CaveLuck": "CaveLuckRow",
    "DT_CaveDays": "CaveDayRow",
    "DT_CaveOddities": "CaveOddityRow",
    "DT_CornPull": "CornPullRow",
    "DT_FishFight": "FishFightRow",
    "DT_SeaCatch": "SeaCatchRow",         # after the fish and junk models: it names them
    "DT_FishGems": "FishGemRow",
    "DT_SeaShark": "SeaSharkRow",
    "DT_IslandSafety": "IslandSafetyRow",
    "DT_OpenSeaShark": "OpenSeaSharkRow",
}
DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data")
EAL, F = unreal.EditorAssetLibrary, unreal.DataTableFunctionLibrary
only = next((a[5:].split(",") for a in sys.argv[1:] if a.startswith("only=")), list(TABLES))

for name in only:
    path = "/Game/Data/" + name
    if EAL.does_asset_exist(path):
        dt = EAL.load_asset(path)
    else:
        factory = unreal.DataTableFactory()
        factory.struct = unreal.load_object(None, "/Script/RocketYard." + TABLES[name])
        dt = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, "/Game/Data", unreal.DataTable, factory)
    ok = F.fill_data_table_from_csv_file(dt, os.path.join(DATA, name + ".csv"))
    saved = EAL.save_loaded_asset(dt, False)
    unreal.log_warning("VV %s import ok=%s saved=%s rows=%s" % (name, ok, saved, F.get_data_table_row_names(dt)))

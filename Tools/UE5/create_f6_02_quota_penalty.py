# F6-02: creates /Game/Data/DT_QuotaPenalty (FQuotaPenaltyRow, one row "Default") - what a missed daily quota costs.
# Values follow docs/GDD.md section 2 (decision K3); change them in the table, not in code.
import unreal
PATH = "/Game/Data/DT_QuotaPenalty"
ROW = {"CarryOverFraction": 1.0, "CarryOverCapFraction": 1.0, "RewardCutStreak": 2, "RewardCutBoatPayMultiplier": 0.75,
       "EnergyCutStreak": 3, "EnergyCutMultiplier": 0.8, "LoseStreak": 5, "AllInSolitaryLoseMinPlayers": 2}
struct = unreal.load_object(None, "/Script/RocketYard.QuotaPenaltyRow")
dt = unreal.load_asset(PATH)
if dt is None:
    f = unreal.DataTableFactory()
    f.set_editor_property("struct", struct)
    dt = unreal.AssetToolsHelpers.get_asset_tools().create_asset("DT_QuotaPenalty", "/Game/Data", unreal.DataTable, f)
import json
ok = unreal.DataTableFunctionLibrary.fill_data_table_from_json_string(dt, json.dumps([dict(Name="Default", **ROW)]))
unreal.EditorAssetLibrary.save_loaded_asset(dt)
print("RYDT quota penalty:", ok, unreal.DataTableFunctionLibrary.get_data_table_row_names(dt))

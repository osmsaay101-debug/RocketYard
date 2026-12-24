# G-118/G-119: fills DT_DailyQuotas from its CSV file and makes DT_QuotaDayScaling (row type FQuotaDayScalingRow; needs the
# compiled C++ of G-119), then prints both.
#   UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_quota_tables_g119.py"
import os
import unreal

DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data")
LIB, F = unreal.EditorAssetLibrary, unreal.DataTableFunctionLibrary

for name, struct, cols in (("DT_DailyQuotas", "DailyQuotaRow", ("ResourceId", "DisplayName", "BaseTargetAmount")),
                           ("DT_QuotaDayScaling", "QuotaDayScalingRow", ("FirstDays", "LaterDayStep", "MaxMultiplier", "ToolsFromLevel", "ToolLevelStep"))):
    path = "/Game/Data/" + name
    if LIB.does_asset_exist(path):
        table = LIB.load_asset(path)
    else:
        factory = unreal.DataTableFactory()
        factory.set_editor_property("struct", unreal.load_object(None, "/Script/RocketYard." + struct))
        table = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, "/Game/Data", unreal.DataTable, factory)
    ok = F.fill_data_table_from_csv_file(table, os.path.join(DATA, name + ".csv"))
    unreal.log_warning("VV %s filled=%s saved=%s" % (name, ok, LIB.save_loaded_asset(table, False)))
    for col in cols:
        unreal.log_warning("VV   %s: %s" % (col, [ascii(str(v)) for v in F.get_data_table_column_as_string(table, col)]))

# G-53: fills DT_RocketParts (twelve parts) and DT_BlackMarket (chairs, no rocket parts any more) from their CSV files.
#   UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_g53_rocket_tables.py"
import os
import unreal

DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data")
F = unreal.DataTableFunctionLibrary
for name, cols in (("DT_RocketParts", ("PartId", "DisplayName", "Number", "CoinCost")), ("DT_BlackMarket", ("ItemId", "CoinPrice", "bRequiresSharedVault"))):
    dt = unreal.EditorAssetLibrary.load_asset("/Game/Data/" + name)
    ok = F.fill_data_table_from_csv_file(dt, os.path.join(DATA, name + ".csv"))
    saved = unreal.EditorAssetLibrary.save_loaded_asset(dt, False)
    unreal.log_warning("G53 %s ok=%s saved=%s rows=%d" % (name, ok, saved, len(F.get_data_table_row_names(dt))))
    for c in cols:
        unreal.log_warning("G53   %s: %s" % (c, " | ".join(str(v) for v in F.get_data_table_column_as_string(dt, c))))

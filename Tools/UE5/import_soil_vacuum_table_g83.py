# G-83: fills DT_BlackMarket from its CSV file (new row: SoilVacuum) and prints every row before and after.
#   UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_soil_vacuum_table_g83.py"
import os
import unreal

CSV = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data", "DT_BlackMarket.csv")
COLS = ("ItemId", "DisplayName", "Category", "CoinPrice", "bRequiresSharedVault")
F = unreal.DataTableFunctionLibrary


def show(dt, when):
    names = [str(n) for n in F.get_data_table_row_names(dt)]
    cols = [F.get_data_table_column_as_string(dt, c) for c in COLS]
    for i, name in enumerate(names):
        # ascii(): the log may not keep Turkish letters, their codes show whether they came through
        unreal.log_warning("VV %s %s: %s" % (when, name, " | ".join(ascii(str(c[i])) for c in cols)))


dt = unreal.EditorAssetLibrary.load_asset("/Game/Data/DT_BlackMarket")
show(dt, "before")
ok = F.fill_data_table_from_csv_file(dt, CSV)
saved = unreal.EditorAssetLibrary.save_loaded_asset(dt, False)
unreal.log_warning("VV import ok=%s saved=%s" % (ok, saved))
show(dt, "after")

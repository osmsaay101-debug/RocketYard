"""
G-86, G-87: fills the tables of the fishing tools from their CSV files: hooks of the rod, the throw net, its price at the black market.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_fishing_tables_g86.py"
"""
import os

import unreal

DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data")
EAL, F = unreal.EditorAssetLibrary, unreal.DataTableFunctionLibrary
SHOW = {"DT_ToolUpgrades": ("Hooks",), "DT_FishingNet": ("FishMin", "FishMax", "Every", "HaulSeconds"), "DT_BlackMarket": ("DisplayName", "CoinPrice")}


def table(name, struct=None):
    path = "/Game/Data/" + name
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    factory = unreal.DataTableFactory()
    factory.struct = unreal.load_object(None, struct)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, "/Game/Data", unreal.DataTable, factory)


for name, cols in SHOW.items():
    dt = table(name, "/Script/RocketYard.FishingNetRow")
    ok = F.fill_data_table_from_csv_file(dt, os.path.join(DATA, name + ".csv"))
    saved = EAL.save_loaded_asset(dt, False)
    unreal.log_warning("VV %s import ok=%s saved=%s" % (name, ok, saved))
    values = [F.get_data_table_column_as_string(dt, c) for c in cols]
    for i, row in enumerate(F.get_data_table_row_names(dt)):
        unreal.log_warning("VV   %s: %s" % (row, " | ".join("%s=%s" % (c, ascii(str(v[i]))) for c, v in zip(cols, values))))

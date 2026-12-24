"""
G-116, G-118: fills the four tables of the baskets from Content/Data/*.csv and prints what came in: DT_ToolUpgrades (what a basket holds by
level, new row Level1), DT_CaveOddities (BasketFor instead of Capacity, new row Goods_FishBasket, no sickle), DT_BlackMarket and
DT_TradeGoods (no sickle). The module must be compiled first: two columns are new.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_basket_tables_g116.py"
"""
import unreal

DATA = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "Content/Data/"
LIB = unreal.DataTableFunctionLibrary
SHOW = {"DT_ToolUpgrades": ("Price", "BasketCorn", "BasketFish", "Hooks"), "DT_CaveOddities": ("BasketFor", "Range"), "DT_BlackMarket": (), "DT_TradeGoods": ()}

for name, columns in SHOW.items():
    table = unreal.load_asset("/Game/Data/" + name)
    ok = LIB.fill_data_table_from_csv_file(table, DATA + name + ".csv")
    saved = unreal.EditorAssetLibrary.save_loaded_asset(table, False)
    rows = [str(r) for r in LIB.get_data_table_row_names(table)]
    cells = [[str(c) for c in LIB.get_data_table_column_as_string(table, column)] for column in columns]
    unreal.log_warning("VV %s ok=%s saved=%s, %d rows: %s" % (name, ok, saved, len(rows), "; ".join(" ".join([row] + [c[i] for c in cells]) for i, row in enumerate(rows))))

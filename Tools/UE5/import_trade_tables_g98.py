"""G-98: creates or updates the tables of the trade window from their CSV files in Content/Data, and prints what came in:
DT_TradeGoods (what a thing is worth, who pays more, its models), DT_Haggle (how a trader takes an asked price) and DT_NightBoats (without prices now).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_trade_tables_g98.py"
"""
import csv
import os
import re

import unreal

DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data")
TABLES = (("DT_TradeGoods", "RYTradeGoodsRow"), ("DT_Haggle", "RYHaggleRow"), ("DT_NightBoats", "NightBoatRow"))
EAL, LIB = unreal.EditorAssetLibrary, unreal.DataTableFunctionLibrary


def log(text):
    unreal.log_warning("VV " + text)


def rows_of(table):
    return [str(n) for n in LIB.get_data_table_row_names(table)]


def column(table, name):
    """Row name -> cell, as the table holds it"""
    return dict(zip(rows_of(table), (str(v) for v in LIB.get_data_table_column_as_string(table, name))))


def import_table(name, struct_name):
    file = os.path.join(DATA, name + ".csv")
    struct = unreal.load_object(None, "/Script/RocketYard." + struct_name)
    if not struct:
        log("%s: FAILED, no struct %s (is the C++ module built?)" % (name, struct_name))
        return None
    path = "/Game/Data/" + name
    table = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
    if not table:
        factory = unreal.DataTableFactory()
        factory.struct = struct
        table = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, "/Game/Data", unreal.DataTable, factory)
    ok = LIB.fill_data_table_from_csv_file(table, file)
    with open(file, encoding="utf-8-sig", newline="") as f:
        wanted = [r[0] for r in csv.reader(f) if r][1:]
    same = rows_of(table) == wanted
    saved = ok and same and EAL.save_loaded_asset(table, False)
    log("%s: import ok=%s, %d rows (CSV %d, %s), saved=%s" % (name, ok, len(rows_of(table)), len(wanted), "the same names" if same else "OTHER NAMES", saved))
    return table


tables = {name: import_table(name, struct) for name, struct in TABLES}

goods = tables["DT_TradeGoods"]
if goods:
    # ascii(): the log may not keep Turkish letters, their codes show whether they came through
    log("Diamond: name=%s value=%s buyers=%s" % tuple(ascii(column(goods, c).get("Diamond")) for c in ("DisplayName", "Value", "BuyerPrices")))
    missing = 0
    for row, cell in column(goods, "Models").items():
        paths = re.findall(r"/Game/[A-Za-z0-9_/]+", cell)
        gone = [p for p in paths if not EAL.does_asset_exist(p)]
        missing += len(gone)
        if gone or not paths:
            log("no model on disk: %s %s" % (row, " ".join(gone) or "(none in the table)"))
    log("models not on disk: %d" % missing)

haggle = tables["DT_Haggle"]
if haggle:
    log("haggling: " + ", ".join("%s=%s" % (c, column(haggle, c).get("Default")) for c in ("MostOver", "MostTimesValue", "Fall", "MoodShare", "RefusalCost", "RefusalCostOver")))

boats = tables["DT_NightBoats"]
if boats:
    cols = [column(boats, c) for c in ("BoatId", "BoatDisplayName", "SpawnWeight")]
    for row in rows_of(boats):
        log("night boat %s: %s" % (row, " | ".join(ascii(c[row]) for c in cols)))

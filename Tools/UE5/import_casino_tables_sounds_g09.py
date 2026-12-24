"""
G-09: the tables and the sounds of the casino ship's games. Can run again.

  Content/Data/DT_CasinoGames.csv, DT_CasinoRules.csv, DT_SlotPays.csv   -> /Game/Data (the first one is written from Casino.json, "games")
  SourceArt/Audio/Casino/SFX_Casino_*.wav (Tools/Audio/make_casino_sounds_g09.py) -> /Game/Audio/Casino

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_casino_tables_sounds_g09.py"
"""
import glob
import json
import os

import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
DATA = os.path.join(ROOT, "Content", "Data")
EAL, F, TOOLS = unreal.EditorAssetLibrary, unreal.DataTableFunctionLibrary, unreal.AssetToolsHelpers.get_asset_tools()
TABLES = {"DT_CasinoGames": "CasinoGameRow", "DT_CasinoRules": "CasinoRulesRow", "DT_SlotPays": "SlotPayRow"}
KINDS = {"slot": "Slot", "wheel": "Wheel", "blackjack": "Blackjack", "roulette": "Roulette"}


def log(text):
    unreal.log_warning("VV " + text)


with open(os.path.join(ROOT, "SourceArt", "Art", "Ships", "G50", "Casino.json"), encoding="utf-8") as f:
    ship = json.load(f)
K = ship["scale"]                      # the places are kept in the hull's own space, the hull is scaled on the map
with open(os.path.join(DATA, "DT_CasinoGames.csv"), "w", encoding="utf-8", newline="\r\n") as f:
    f.write("---,Kind,Place,Yaw\n")
    for g in ship.get("games", []):
        p = g.get("pos") or g.get("position") or g.get("place")
        f.write('%s,%s,"(X=%.3f,Y=%.3f,Z=%.3f)",%.1f\n' % (g["name"], KINDS[g["kind"].lower()], p[0] / K, p[1] / K, p[2] / K, g["yaw"]))

for name, struct in TABLES.items():
    path = "/Game/Data/" + name
    if EAL.does_asset_exist(path):
        dt = EAL.load_asset(path)
    else:
        factory = unreal.DataTableFactory()
        factory.struct = unreal.load_object(None, "/Script/RocketYard." + struct)
        dt = TOOLS.create_asset(name, "/Game/Data", unreal.DataTable, factory)
    ok = F.fill_data_table_from_csv_file(dt, os.path.join(DATA, name + ".csv"))
    log("%s ok=%s saved=%s rows=%s" % (name, ok, EAL.save_loaded_asset(dt, False), [str(r) for r in F.get_data_table_row_names(dt)]))

for wav in sorted(glob.glob(os.path.join(ROOT, "SourceArt", "Audio", "Casino", "SFX_Casino_*.wav"))):
    name = os.path.splitext(os.path.basename(wav))[0]
    task = unreal.AssetImportTask()
    for k, v in dict(filename=wav, destination_path="/Game/Audio/Casino", destination_name=name, automated=True, replace_existing=True, save=False).items():
        task.set_editor_property(k, v)
    TOOLS.import_asset_tasks([task])
    wave = EAL.load_asset("/Game/Audio/Casino/" + name)
    wave.set_editor_property("looping", False)
    EAL.save_asset("/Game/Audio/Casino/" + name, only_if_is_dirty=False)
    log("%s %.2f s, channels %d" % (name, wave.get_editor_property("duration"), wave.get_editor_property("num_channels")))
log("done")

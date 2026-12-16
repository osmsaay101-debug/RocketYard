# F5-02 - The night boat is a weighted random pick from DT_NightBoats (SpawnWeight).
# 1) Ten nights in a row: the server picks the boat each night (SelectNightBoat), the client sees the same boat.
# 2) 10 000 simulated picks (the same roll, changing nothing) land within 2 points of each row's weight share;
#    a weight-0 row never comes up.
import os, sys, collections, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {"nights": []}
WEIGHTS = {}


def gs(k):
    return unreal.GameplayStatics.get_game_state(T.world(k))


def gm():
    return unreal.GameplayStatics.get_game_mode(T.world(0))


def s_setup():
    dt = unreal.load_asset("/Game/Data/DT_NightBoats")
    names = [str(n) for n in unreal.DataTableFunctionLibrary.get_data_table_row_names(dt)]
    ids = list(unreal.DataTableFunctionLibrary.get_data_table_column_as_string(dt, "BoatId"))
    ws = [float(x) for x in unreal.DataTableFunctionLibrary.get_data_table_column_as_string(dt, "SpawnWeight")]
    for n, i, w in zip(names, ids, ws):
        WEIGHTS[i] = WEIGHTS.get(i, 0.0) + w
    T.log("DT_NightBoats weights by BoatId: %s" % WEIGHTS)
    T.check("table has a SpawnWeight per row", len(ws) == len(names) and len(ws) >= 4, str(ws))


def night():
    g = gs(0)
    g.set_editor_property("current_day", len(S["nights"]) + 1)
    gm().select_night_boat()
    S["nights"].append(str(g.get_editor_property("active_night_boat_id")))


def check_client():
    i = len(S["nights"])
    srv = S["nights"][-1]
    cli = str(gs(1).get_editor_property("active_night_boat_id"))
    T.check("night %d: client sees the server's boat (%s)" % (i, srv), cli == srv, "%s vs %s" % (cli, srv))


def check_sim():
    T.log("10 nights: %s" % S["nights"])
    allowed = {k for k, w in WEIGHTS.items() if w > 0}
    T.check("every night's boat is a row with weight > 0", all(n in allowed for n in S["nights"]), str(S["nights"]))
    picks = [str(x) for x in gm().debug_simulate_night_boats(10000)]
    c = collections.Counter(picks)
    total = sum(w for w in WEIGHTS.values() if w > 0)
    T.log("10000 simulated nights: %s" % dict(c))
    for k, w in WEIGHTS.items():
        want = 100.0 * w / total
        got = 100.0 * c.get(k, 0) / len(picks)
        T.check("%s: %.1f%% of nights (weight share %.1f%%)" % (k, got, want), abs(got - want) <= 2.0 and (w > 0 or c.get(k, 0) == 0), "")


steps = [(3.0, s_setup)]
for _ in range(10):
    steps += [(0.1, night), (0.6, check_client)]
steps += [(0.2, check_sim)]
T.run("f5_02_night_boats", steps)

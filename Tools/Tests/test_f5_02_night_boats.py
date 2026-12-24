# F5-02 - The night boat is a weighted random pick from DT_NightBoats (SpawnWeight).
# 1) Ten nights in a row: the server picks the boat each night (SelectNightBoat), the client sees the same boat.
# 2) 10 000 simulated nights (the same roll, changing nothing). G-02: two boats a night, drawn without putting back,
#    so the shares follow the weights in order instead of equalling them: a heavier row comes more often, equal
#    weights come about as often (within 3 points), a weight-0 row never comes up. The club (Dancer) is left out of the
#    comparisons: it can not come on the casino ship's nights (G-09), so it falls behind its weight.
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
    nights = 10000
    picks = [str(x) for x in gm().debug_simulate_night_boats(nights)]
    c = collections.Counter(picks)
    T.log("10000 simulated nights (2 boats each): %s" % dict(c))
    share = {k: 100.0 * c.get(k, 0) / nights for k in WEIGHTS}
    for k, w in WEIGHTS.items():
        if w <= 0:
            T.check("%s (weight 0) never comes" % k, c.get(k, 0) == 0, str(c.get(k, 0)))
            continue
        T.check("%s (weight %.0f) comes on %.1f%% of nights" % (k, w, share[k]), share[k] > 15.0)
        for o, wo in WEIGHTS.items():
            if "Dancer" in (k, o):
                continue
            if wo > 0 and o != k and w > wo:
                T.check("%s (weight %.0f) comes more often than %s (%.0f): %.1f%% > %.1f%%" % (k, w, o, wo, share[k], share[o]), share[k] > share[o])
            elif wo > 0 and o > k and w == wo:
                T.check("%s and %s (both weight %.0f) about as often: %.1f%% / %.1f%%" % (k, o, w, share[k], share[o]), abs(share[k] - share[o]) <= 3.0)


steps = [(3.0, s_setup)]
for _ in range(10):
    steps += [(0.1, night), (0.6, check_client)]
steps += [(0.2, check_sim)]
T.run("f5_02_night_boats", steps)

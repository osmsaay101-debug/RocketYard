# Rocket Yard - G-02: two boats at the dorm pier every night, the black market at most every other night, an empty
# pier by day. 2 player PIE (listen server + 1 client).
# - Day: no boat at the pier (traders, black market, casino): every hull hidden, the market closed, on both machines.
# - Eight nights in a row (the night starts with SelectNightBoat and the phase change): exactly 2 different boats,
#   both sailing in, every other boat staying away; never two nights in a row without the black market; the client
#   sees the same boats.
# - One night waited out: both boats moor on both machines; on a black-market night the market opens (client too).
# - Morning: everything sails off.
# - The casino ship comes on some nights (G-09), with at most 3 nights between two visits (G-107).
# - 4000 simulated nights: 2 different boats each night, the black-market gap never over 1 night, every trader with a
#   weight comes, a weight-0 row never.
# Run: Tools/Tests/run_pie_test.sh Tools/Tests/test_g02_night_boats.py

import unreal, sys, os, collections
sys.path.append(os.path.dirname(__file__))
from ry_pie import *

BM = "BlackMarket"
S = {"nights": []}


def gs_(k):
    return unreal.GameplayStatics.get_game_state(world(k))


def ids(k):
    return [str(x) for x in gs_(k).get_editor_property("active_night_boat_ids")]


def boats(k):
    """Every sailing boat on machine k: {id: voyage}"""
    out = {}
    for b in actors(k, unreal.PirateBoatBase):
        if b.voyage.get_num_boat_actors() > 0:
            out[str(b.get_boat_id())] = b.voyage
    for m in actors(k, unreal.BlackMarketShipBase):
        out[BM] = m.voyage
    for c in actors(k, unreal.CasinoShipBase):
        out["Casino"] = c.voyage
    return out


def market(k):
    found = actors(k, unreal.BlackMarketShipBase)
    return found[0] if found else None


def st(v):
    return str(v.get_voyage_state()).split(".")[-1].split(":")[0].strip().upper()


def setup():
    for k in (0, 1):
        pawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    b = boats(0)
    log("boats on the map: %s" % {n: v.get_num_boat_actors() for n, v in b.items()})
    check("the black market and the casino ship have their map boats", b.get(BM) and b[BM].get_num_boat_actors() > 0
          and b.get("Casino") and b["Casino"].get_num_boat_actors() > 0, str({n: v.get_num_boat_actors() for n, v in b.items()}))


def check_day(label):
    def f():
        for k in (0, 1):
            shown = [n for n, v in boats(k).items() if v.is_boat_shown()]
            check("%s %s: no boat at the pier %s" % (label, side(k), shown), not shown)
            check("%s %s: the black market is closed" % (label, side(k)), not market(k).get_editor_property("is_docked"))
    return f


def to_night():
    g = gm()
    g.advance_phase()   # day -> evening
    g.advance_phase()   # evening -> night: SelectNightBoat, then the night starts


def night_check():
    i = len(S["nights"]) + 1
    srv = ids(0)
    S["nights"].append(srv)
    check("night %d: 2 different boats %s" % (i, srv), len(srv) == 2 and len(set(srv)) == 2)
    prev = S["nights"][-2] if len(S["nights"]) > 1 else None
    if prev is not None:
        check("night %d: the black market came last night or tonight" % i, BM in prev or BM in srv, "%s / %s" % (prev, srv))
    b = boats(0)
    coming = sorted(n for n, v in b.items() if st(v) in ("ARRIVING", "DOCKED"))
    check("night %d: tonight's boats sail in, the rest stay away (%s)" % (i, coming), coming == sorted(srv))


def client_check():
    i = len(S["nights"])
    check("night %d: the client sees the same boats" % i, ids(1) == S["nights"][-1], "%s vs %s" % (ids(1), S["nights"][-1]))
    # last night's boats may still be sailing off (the nights here follow each other in a second)
    b = boats(1)
    shown = sorted(n for n, v in b.items() if v.is_boat_shown())
    extra = [n for n in shown if n not in S["nights"][-1] and st(b[n]) != "LEAVING"]
    check("night %d: client shows tonight's boats, the rest away or sailing off %s" % (i, shown),
          all(n in shown for n in S["nights"][-1]) and not extra, "extra %s" % extra)


def market_night():
    """A night with the black market, so its opening is checked too (it comes at the latest the night after)"""
    to_night()
    if BM not in ids(0):
        S["nights"].append(ids(0))
        to_morning()
        to_night()


def to_morning():
    gm().advance_phase()  # night -> day


def moored():
    srv = S["nights"][-1]
    for k in (0, 1):
        b = boats(k)
        states = {n: st(b[n]) for n in srv}
        check("%s: both boats moored %s" % (side(k), states), all(s == "DOCKED" for s in states.values()))
        if BM in srv:
            check("%s: black-market night, the market is open" % side(k), market(k).get_editor_property("is_docked"))
        check("%s: the casino ship is away or moored" % side(k), not b["Casino"].is_boat_shown() or st(b["Casino"]) == "DOCKED")  # G-09: it comes on some nights


def leaving():
    for k in (0, 1):
        b = boats(k)
        out = {n: st(v) for n, v in b.items() if st(v) not in ("LEAVING", "AWAY")}
        check("%s: morning, every boat sails off %s" % (side(k), out), not out)
        check("%s: morning, the market is closed" % side(k), not market(k).get_editor_property("is_docked"))


def sim():
    picks = [str(x) for x in gm().debug_simulate_night_boats(4000)]
    nights = [picks[i:i + 2] for i in range(0, len(picks), 2)]
    check("4000 simulated nights, 2 different boats each", len(nights) == 4000 and all(len(set(n)) == 2 and "None" not in n for n in nights))
    gap, worst = 0, 0
    for n in nights:
        gap = 0 if BM in n else gap + 1
        worst = max(worst, gap)
    check("simulated: at most 1 night in a row without the black market (worst %d)" % worst, worst <= 1)
    gap, worst = 0, 0
    for n in nights:
        gap = 0 if "Casino" in n else gap + 1
        worst = max(worst, gap)
    check("simulated: at most 3 nights in a row without the casino ship (worst %d)" % worst, worst <= 3)
    c = collections.Counter(x for n in nights for x in n)
    log("simulated counts: %s" % dict(c))
    dt = unreal.load_asset("/Game/Data/DT_NightBoats")
    bids = list(unreal.DataTableFunctionLibrary.get_data_table_column_as_string(dt, "BoatId"))
    ws = [float(x) for x in unreal.DataTableFunctionLibrary.get_data_table_column_as_string(dt, "SpawnWeight")]
    for b, w in zip(bids, ws):
        if b in ("None", ""):
            check("simulated: the empty row never comes", c.get("None", 0) == 0)
        elif w > 0:
            check("simulated: %s (weight %.0f) comes on %.1f%% of nights" % (b, w, 100.0 * c.get(b, 0) / 4000), c.get(b, 0) > 4000 * 0.15)
    check("simulated: the black market comes on %.1f%% of nights (at least half)" % (100.0 * c.get(BM, 0) / 4000), c.get(BM, 0) >= 2000)


steps = [(3.0, setup), (2.0, check_day("first day:"))]
for _ in range(8):
    steps += [(0.2, to_night), (0.3, night_check), (1.0, client_check), (0.2, to_morning)]
steps += [(30.0, check_day("after the nights, morning:")), (0.2, market_night), (0.3, night_check), (30.0, moored), (0.5, to_morning), (1.0, leaving),
          (0.5, sim), (1.0, lambda: None)]
run("g02_night_boats", steps)

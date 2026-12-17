# F6-02 part B: the game was closed after part A (test_f6_02_save_penalty.py) and is opened again from the save.
# Run with PIE_EXTRA_ARGS="-RYLoadSave" (the menu's "load" button sets the same flag through URY_SaveSubsystem).
#   the island opens on the saved day (5) with the saved vault, rocket parts, quota streak and targets, on both machines;
#   the host and the client get back their money, suspicion and chest number (PIE ids change between launches,
#   so the save matches them by join order: host = 0)
import os, sys, json, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
EXPECT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "PieTests", "f6_02_expect.json")


def gs(k=0):
    return G.get_game_state(T.world(k))


def spawn(k):
    if k == 0:
        return T.pawn(0)
    n = T.pawn(1).player_state.get_player_name()
    return [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == n][0]


def c_loaded():
    with open(EXPECT) as f:
        e = json.load(f)
    T.log("expected: %s" % e)
    T.check("the game mode opened the island from the save", T.gm().was_loaded_from_save())
    for k in (0, 1):
        g = gs(k)
        sd = T.side(k)
        T.check("%s: day %d (want %d), HUD %s | %s" % (sd, g.get_editor_property("current_day"), e["day"], T.text(k, "Txt_DayNumber"), T.text(k, "Txt_PhaseName")),
                g.get_editor_property("current_day") == e["day"] and T.text(k, "Txt_DayNumber") == "GUN %d" % e["day"] and T.text(k, "Txt_PhaseName") == "GUNDUZ")
        T.check("%s: vault $%d" % (sd, g.get_editor_property("shared_vault_coins")), g.get_editor_property("shared_vault_coins") == e["vault"])
        parts = [str(p) for p in g.get_editor_property("rocket_parts_owned")]
        T.check("%s: the rocket parts %s" % (sd, parts), parts == e["parts"])
        T.check("%s: quota streak %d" % (sd, g.get_editor_property("quota_fail_streak")), g.get_editor_property("quota_fail_streak") == e["streak"])
        t = {str(q.resource_id): q.target_amount for q in g.get_editor_property("daily_quotas")}
        T.check("%s: today's targets %s" % (sd, t), t == e["targets"])
        if "bm_nights" in e:
            n = g.get_editor_property("nights_since_black_market")
            T.check("%s: nights without the black market %d (want %d, G-02)" % (sd, n, e["bm_nights"]), n == e["bm_nights"])
    for k, key in ((0, "host"), (1, "client")):
        st = spawn(k).get_stash_component()
        got = {"coins": st.get_editor_property("personal_black_market_coins"), "number": spawn(k).get_prisoner_number(),
               "susp": round(st.get_editor_property("suspicion_level"), 1)}
        T.check("%s gets back %s (want %s)" % (key, got, e[key]), got == e[key])
        own = T.pawn(k).get_stash_component()
        T.check("%s sees its own money $%d and #%d on its machine" % (key, own.get_editor_property("personal_black_market_coins"), T.pawn(k).get_prisoner_number()),
                own.get_editor_property("personal_black_market_coins") == e[key]["coins"] and T.pawn(k).get_prisoner_number() == e[key]["number"])
    T.shot(0, "loaded_day5_host")


def s_night():
    T.gm().advance_phase()
    T.gm().advance_phase()


def c_night():
    for k in (0, 1):
        got = [str(x) for x in gs(k).get_editor_property("active_night_boat_ids")]
        T.check("%s: the first night after loading has 2 boats, one the black market %s (G-02)" % (T.side(k), got), len(got) == 2 and "BlackMarket" in got)


T.run("f6_02_load", [(4.0, c_loaded), (0.3, s_night), (1.0, c_night)])

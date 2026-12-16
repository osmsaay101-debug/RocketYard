# F7-10 - The HUD and the night boat trade window do not redo their work every frame (Unreal Insights).
# Run with:  Tools/Tests/run_trace_test.sh Tools/Tests/test_f7_10_ui_perf.py "F7_10_*"  then  f7_10_check.py
# Timing regions (both are client frames of a 2 player PIE; the host's HUD ticks in the same process):
#   F7_10_HUD    6 s of play with the HUD only; the phase clock counts down, the coins change once
#   F7_10_Trade  6 s with the client's trade window open next to a boat, its coins changing once
# The checks here make sure the texts still follow their values (only the work per frame may go away).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector


def boat(k):
    b = sorted(T.actors(0, unreal.PirateBoatBase), key=lambda a: a.get_name())[0]
    if k == 0:
        return b
    loc = b.get_actor_location()
    return min(T.actors(k, unreal.PirateBoatBase), key=lambda a: a.get_actor_location().distance(loc))


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    live = [a for a in found if a.get_controller() is not None]
    return (live or found or [None])[0]


def item(iid, qty, value=100):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", iid)
    it.set_editor_property("category", unreal.ItemCategory.CONTRABAND)
    it.set_editor_property("quantity", qty)
    it.set_editor_property("base_value", value)
    return it


def hud_text(name):
    t = T.text(1, name)
    return t if t is not None else ""


def coins_on_server():
    return S["copy"].get_stash_component().get_editor_property("personal_black_market_coins")


def set_coins(v):
    S["copy"].get_stash_component().set_editor_property("personal_black_market_coins", v)


def s_setup():
    S["copy"] = server_copy_of_client()
    T.check("server copy of the client found", S["copy"] is not None)
    S["copy"].get_stash_component().add_contraband_item(item("Diamond", 3))
    S["coins0"] = coins_on_server()
    # the boat must already be present on the client when the window opens (it closes itself next to an absent boat)
    boat(0).set_editor_property("is_present", True)


def s_hud_begin():
    S["clock0"] = hud_text("Txt_PhaseTimer")
    unreal.RYTestLibrary.trace_region("F7_10_HUD", True)


def s_hud_coins():
    set_coins(S["coins0"] + 123)


def s_hud_end():
    unreal.RYTestLibrary.trace_region("F7_10_HUD", False)
    clock1 = hud_text("Txt_PhaseTimer")
    T.check("the phase clock still counts down on the client HUD", clock1 != "" and clock1 != S["clock0"], "%s -> %s" % (S["clock0"], clock1))
    cash = hud_text("Txt_HudCash")
    T.check("the HUD shows the new pocket money", ("$%d" % (S["coins0"] + 123)) in cash, cash)


def s_open_trade():
    b = boat(0)
    T.check("the client sees the boat on the pier", boat(1).get_editor_property("is_present"), "")
    S["copy"].set_actor_location(b.get_actor_location() + V(0, 150, 100), False, True)
    T.pc(1).client_open_pirate_haggle_ui(boat(1), 0)  # runs locally on the client, as the server's Client RPC would


def trade_window():
    pc = T.pc(1)
    ws = [w for w in unreal.ObjectIterator(unreal.WBP_NightBoatTradeBase) if w.get_owning_player() == pc and w.is_in_viewport()]
    return ws[0] if ws else None


def trade_text(name):
    w = trade_window()
    t = T.text(1, name, w) if w else None
    return t if t is not None else ""


def s_trade_begin():
    T.check("the trade window is open on the client", trade_window() is not None)
    S["price_table"] = trade_text("Txt_PriceComparison")
    T.check("the price table was built", "->" in S["price_table"], S["price_table"][:80])
    unreal.RYTestLibrary.trace_region("F7_10_Trade", True)


def s_trade_coins():
    set_coins(S["coins0"] + 456)


def s_trade_end():
    unreal.RYTestLibrary.trace_region("F7_10_Trade", False)
    cash = trade_text("Txt_PersonalCash")
    T.check("the trade window shows the new pocket money", ("$%d" % (S["coins0"] + 456)) in cash, cash)
    T.check("the price table is unchanged", trade_text("Txt_PriceComparison") == S["price_table"], "")
    T.shot(1, "trade_window")


steps = [(4.0, s_setup), (1.0, s_hud_begin), (3.0, s_hud_coins), (3.0, s_hud_end),
         (0.5, s_open_trade), (1.0, s_trade_begin), (3.0, s_trade_coins), (3.0, s_trade_end), (1.0, lambda: None)]

T.run("f7_10_ui_perf", steps)

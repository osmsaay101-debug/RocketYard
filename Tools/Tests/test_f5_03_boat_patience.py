# F5-03 - The captain's patience is kept per prisoner, and the stash can be sold item by item.
# 1) The host haggles greedily (+25%) until the captain has had enough of him: his patience is 0 and even a fair
#    offer from him is refused.
# 2) The client's patience is still full (server and client both see it), and the client sells ONE diamond through
#    Server_SellItemsToNightBoat (run on the server copy of its controller): 1 diamond leaves the stash, the rest
#    stays, the coins go up by exactly that diamond's price.
# 3) The server checks the request against the stash: an item the client does not have, or more than it has, is
#    refused and nothing changes.
# 4) "Sell all" still sells every contraband item.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector


def boat(k):
    # actor names differ on the client: the client's copy is the boat at the server boat's place
    b = S.get("boat") or sorted(T.actors(0, unreal.PirateBoatBase), key=lambda a: a.get_name())[0]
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


def sold(r):
    # UE Python: a bool function with out params returns None when it returns false, else the out value
    return r is not None


def item(iid, qty, value=100):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", iid)
    it.set_editor_property("category", unreal.ItemCategory.CONTRABAND)
    it.set_editor_property("quantity", qty)
    it.set_editor_property("base_value", value)
    return it


def line(iid, qty):
    l = unreal.BoatSaleLine()
    l.set_editor_property("item_id", iid)
    l.set_editor_property("quantity", qty)
    return l


def count(stash, iid):
    return sum(max(1, i.quantity) for i in stash.get_editor_property("secret_stash") if str(i.item_id) == iid)


def ps_by_id(k, pid):
    for p in unreal.GameplayStatics.get_game_state(T.world(k)).get_editor_property("player_array"):
        if p.get_editor_property("player_id") == pid:
            return p
    return None


def s_night():
    # trade is aboard only (G-09): tonight's boat has to come in; one that buys diamonds
    gm = unreal.GameplayStatics.get_game_mode(T.world(0))
    gm.set_editor_property("phase_timer_frozen", True)
    for b in T.actors(0, unreal.PirateBoatBase):
        b.voyage.set_editor_property("arrive_seconds", 2.0)
    gm.advance_phase()
    gm.advance_phase()
    T.log("tonight: %s" % T.gs(0).get_editor_property("active_night_boat_id"))


def docked():
    on = [b for b in T.actors(0, unreal.PirateBoatBase) if b.voyage.is_docked() and b.get_editor_property("is_present")]
    if on:
        S["boat"] = on[0]
    return bool(on)


def s_setup():
    b = boat(0)
    b.set_editor_property("player_patience", [])
    S["copy"] = server_copy_of_client()
    T.check("boat on the pier and server copy of the client found", b is not None and S["copy"] is not None)
    S["host_id"] = T.pawn(0).player_state.get_editor_property("player_id")
    S["cli_id"] = S["copy"].player_state.get_editor_property("player_id")
    T.pawn(0).get_stash_component().add_contraband_item(item("Diamond", 10))
    cs = S["copy"].get_stash_component()
    cs.add_contraband_item(item("Diamond", 3))
    cs.add_contraband_item(item("GoldPouch", 2))
    mid = b.voyage.get_boat_location() - b.get_actor_location()  # a step from the trader towards the middle of the deck
    mid = V(mid.x, mid.y, 0).normal() * 110
    unreal.RYTestLibrary.move_later(S["copy"], b.get_actor_location() + mid + V(0, 0, 40), 0.0)


def s_host_haggles():
    b = boat(0)
    host_ps = T.pawn(0).player_state
    tries = 0
    while b.get_patience_for(host_ps) > 0 and tries < 10:
        b.sell_items_to_boat(T.pc(0), [line("Diamond", 1)], False, 25.0)
        tries += 1
    S["host_tries"] = tries
    S["host_fair"] = b.sell_items_to_boat(T.pc(0), [line("Diamond", 1)], False, 0.0)


def check_host():
    b = boat(0)
    T.check("host's greedy haggling used up his patience (%d offers)" % S["host_tries"], b.get_patience_for(T.pawn(0).player_state) <= 0)
    T.check("captain refuses even a fair offer from the host now", not sold(S["host_fair"]), str(S["host_fair"]))
    mx = b.get_editor_property("max_patience")
    T.check("client's patience is untouched on the server (%.0f/%.0f)" % (b.get_patience_for(S["copy"].player_state), mx),
            b.get_patience_for(S["copy"].player_state) == mx)
    cb = boat(1)
    T.check("client sees its own full patience", cb.get_patience_for(ps_by_id(1, S["cli_id"])) == mx,
            str(cb.get_patience_for(ps_by_id(1, S["cli_id"]))))
    T.check("client sees the host's patience at 0", cb.get_patience_for(ps_by_id(1, S["host_id"])) <= 0)


def s_client_sells_one():
    cs = S["copy"].get_stash_component()
    S["coins0"] = cs.get_editor_property("personal_black_market_coins")
    S["offer0"] = boat(0).calculate_total_stash_offer(S["copy"])
    S["copy"].get_controller().server_sell_items_to_night_boat(boat(0), [line("Diamond", 1)], False, 0.0)


def check_client_sold():
    cs = S["copy"].get_stash_component()
    coins = cs.get_editor_property("personal_black_market_coins")
    offer = boat(0).calculate_total_stash_offer(S["copy"])
    T.check("client's sale went through despite the host's lost patience: Diamond 3 -> %d" % count(cs, "Diamond"), count(cs, "Diamond") == 2)
    T.check("the rest of the stash stays (GoldPouch %d)" % count(cs, "GoldPouch"), count(cs, "GoldPouch") == 2)
    T.check("coins went up by one diamond's price ($%d)" % (coins - S["coins0"]), coins - S["coins0"] == S["offer0"] - offer and coins > S["coins0"])
    me = T.pawn(1).get_stash_component()
    T.check("client sees its stash and coins", count(me, "Diamond") == 2 and me.get_editor_property("personal_black_market_coins") == coins)
    S["coins1"] = coins


def s_bad_requests():
    b = boat(0)
    pc = S["copy"].get_controller()
    S["bad_missing"] = b.sell_items_to_boat(pc, [line("RarePearl", 1)], False, 0.0)
    S["bad_toomany"] = b.sell_items_to_boat(pc, [line("Diamond", 5)], False, 0.0)
    S["bad_mixed"] = b.sell_items_to_boat(pc, [line("GoldPouch", 1), line("Diamond", 9)], False, 0.0)
    S["bad_zero"] = b.sell_items_to_boat(pc, [line("Diamond", 0)], False, 0.0)


def check_bad():
    cs = S["copy"].get_stash_component()
    T.check("item not in the stash refused", not sold(S["bad_missing"]))
    T.check("more than the stash holds refused", not sold(S["bad_toomany"]))
    T.check("one bad line refuses the whole sale, nothing taken", (not sold(S["bad_mixed"])) and count(cs, "GoldPouch") == 2 and count(cs, "Diamond") == 2)
    T.check("zero quantity refused", not sold(S["bad_zero"]))
    T.check("coins unchanged by refused requests", cs.get_editor_property("personal_black_market_coins") == S["coins1"])


def s_open_window():
    # the client opens the trade window on its own machine (a Client RPC called here runs locally)
    T.pc(1).client_open_pirate_haggle_ui(boat(1), 0)  # runs locally on the client, as the server's Client RPC would


def trade_window():
    pc = T.pc(1)
    ws = [w for w in unreal.ObjectIterator(unreal.WBP_NightBoatTradeBase) if w.get_owning_player() == pc and w.is_in_viewport()]
    return ws[0] if ws else None


def s_click_sell_one():
    w = trade_window()
    S["win"] = w is not None
    S["picked"] = str(w.get_editor_property("selected_item_id")) if w else "-"
    S["d_before"] = count(S["copy"].get_stash_component(), S["picked"]) if w else -1
    if w:
        # the button's code, on a later tick (outside Python's script guard), so the client really sends
        # Server_SellItemsToNightBoat over the network
        unreal.RYTestLibrary.call_later(w, "SellSelectedItem false", 0.0)


def check_click():
    T.check("trade window open on the client, item picked (%s)" % S["picked"], S["win"] and S["picked"] != "None")
    n = count(S["copy"].get_stash_component(), S["picked"])
    T.check("'Seciliden 1 Sat' sold exactly one %s over the network (%d -> %d)" % (S["picked"], S["d_before"], n), n == S["d_before"] - 1)
    w = trade_window()
    if w:
        w.close_trade_ui()


def s_sell_all():
    S["all"] = boat(0).sell_stash_to_boat(S["copy"].get_controller(), False, 0.0)


def check_all():
    cs = S["copy"].get_stash_component()
    T.check("sell-all still sells every contraband item", sold(S["all"]) and count(cs, "Diamond") == 0 and count(cs, "GoldPouch") == 0, str(S["all"]))


steps = [(2.0, s_night), ("until", 25.0, docked, "the boat is at the pier"), (1.0, s_setup), (1.5, lambda: T.check("the client stands aboard", boat(0).voyage.is_aboard(S["copy"]))),
         (0.5, s_host_haggles), (1.0, check_host), (0.6, s_client_sells_one), (1.2, check_client_sold),
         (0.2, s_bad_requests), (0.6, check_bad), (0.2, s_open_window), (0.8, s_click_sell_one), (1.5, check_click), (0.6, s_sell_all), (0.6, check_all)]
T.run("f5_03_boat_patience", steps)

# F5 phase exit test - the whole docs/DIKEY_DILIM.md day with 3 players (host + 2 clients), day 1 -> morning of day 2.
# Run with PIE_PLAYERS=3. Every action goes through the game's own server code; client actions that must reach the
# server over the network (chops, cob clicks, choice buttons, the trade window) are sent on a later tick so the
# real RPCs and Client messages travel. Phases are advanced by the game mode instead of waiting 20 minutes.
#   1 morning : HUD phase/time/day on all 3, four quota rows with the 3-player targets, guard ship sailing in
#   2 work    : host + client1 fell a tree together (co-op bonus on both screens), client1 digs stone, client2
#               picks a cob through its SOL/SAG order, the host lands a fish; each sees its "+N" notice
#   3 find    : client1 hides a find in the stash, client2 hands one to the guard (choice buttons on their screens)
#   4 quota   : the rest of the quota is put in the baskets and everyone delivers at the box; "kota doldu" for all
#   5 evening : AKSAM on all 3; host walks the X-ray clean (green), client1 with the hidden find (alarm, taken, +25)
#   6 night   : quota reward on all 3 screens (+$150 each), roll call: client2 is not on the dorm island (+30)
#   7 boat    : tonight's boat sails in on its route and moors; HUD names it on all 3; client1 sells ONE item
#               through the trade window; the host sells to the shared vault
#   8 market  : the host buys tonight's rocket part from the shared vault; all 3 see the part and the vault
#   9 morning : day 2 on all 3, new-day notice, day-2 quota targets, the felled tree is still down for everyone
#   all day   : all 3 still connected, no ensure in the log
import os, sys, time, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

# G-22: a thief mole (chance 20%) would open its task screen in the middle of this test: it waits for ever here
unreal.get_default_object(unreal.FarmMole).set_editor_property("ambush_seconds", 100000.0)

G = unreal.GameplayStatics
V = unreal.Vector
S = {"seen": {0: [], 1: [], 2: []}}
K = (0, 1, 2)
DAY1 = {"Wood": 40, "Stone": 16, "Hay": 24, "Fish": 12}      # DIKEY_DILIM table, 3 players (x0.80)
DAY2 = {"Wood": 48, "Stone": 20, "Hay": 28, "Fish": 16}      # (base + per-day increase) x 0.80


# ------------------------------------------------------------ players

def name(k):
    p = T.pawn(k)
    return p.player_state.get_player_name() if p and p.player_state else None


def spawn(k):
    """Player k's prisoner in the server world."""
    if k == 0:
        return T.pawn(0)
    n = name(k)
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == n]
    live = [a for a in found if a.get_controller() is not None]
    return (live or found or [None])[0]


def spc(k):
    return spawn(k).get_controller()


def stash(k):
    return spawn(k).get_stash_component()


def later(obj, cmd, delay=0.0):
    unreal.RYTestLibrary.call_later(obj, cmd, delay)


def vec(v):
    return "(X=%f,Y=%f,Z=%f)" % (v.x, v.y, v.z)


def item(iid, nm, cat, qty=1, value=100):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", iid)
    it.set_editor_property("display_name", nm)
    it.set_editor_property("category", cat)
    it.set_editor_property("quantity", qty)
    it.set_editor_property("base_value", value)
    it.set_editor_property("quota_value", 1)
    return it


def basket(k, iid):
    return sum(i.quantity for i in stash(k).get_editor_property("legal_basket") if str(i.item_id) == iid)


def hidden(k, iid):
    return sum(max(1, i.quantity) for i in stash(k).get_editor_property("secret_stash") if str(i.item_id) == iid)


def susp(k, own=False):
    p = T.pawn(k) if own else spawn(k)
    return p.get_stash_component().get_editor_property("suspicion_level")


def coins(k, own=False):
    p = T.pawn(k) if own else spawn(k)
    return p.get_stash_component().get_editor_property("personal_black_market_coins")


def gs(k):
    return G.get_game_state(T.world(k))


# ------------------------------------------------------------ notices on each player's own HUD

def notices(k):
    stack = T.widget(k, "NoticeStack")
    out = []
    if not stack:
        return out
    for border in stack.get_all_children():
        for c in border.get_content().get_all_children():
            if isinstance(c, unreal.SizeBox) and c.get_content() and isinstance(c.get_content(), unreal.TextBlock):
                out.append(str(c.get_content().get_text()))
    return out


def collect():
    for k in K:
        for t in notices(k):
            if t not in S["seen"][k]:
                S["seen"][k].append(t)


def seen(k, part):
    collect()
    return any(part in t for t in S["seen"][k])


def wait_seen(k, part, label, t=5.0):
    return ("until", t, lambda: seen(k, part), "%s sees %s" % (T.side(k), label))


def wait_all(part, label, t=5.0):
    return ("until", t, lambda: all(seen(k, part) for k in K), "all 3 see %s" % label)


def check_seen(k, part, label):
    def f():
        ok = seen(k, part)
        T.check("%s sees: %s" % (T.side(k), label), ok, "" if ok else repr(S["seen"][k][-6:]))
    return f


def check_all_seen(part, label):
    def f():
        for k in K:
            check_seen(k, part, label)()
    return f


# ------------------------------------------------------------ step 1: morning of day 1

def quotas(k=0):
    return {str(q.resource_id): (q.current_amount, q.target_amount) for q in gs(k).get_editor_property("daily_quotas")}


def s_start():
    T.check("3 players in the session (server sees %d player states, %d worlds)" % (len(gs(0).player_array), len(T.worlds())),
            len(gs(0).player_array) == 3 and len(T.worlds()) == 3)
    q = quotas()
    T.check("day-1 quota targets for 3 players %s" % {k: v[1] for k, v in q.items()}, all(q.get(r, (0, -1))[1] == n for r, n in DAY1.items()))
    for k in K:
        sd = T.side(k)
        T.check("%s: HUD shows GUN 1 | GUNDUZ | %s" % (sd, T.text(k, "Txt_PhaseTimer")),
                T.text(k, "Txt_DayNumber") == "GUN 1" and T.text(k, "Txt_PhaseName") == "GUNDUZ" and ":" in (T.text(k, "Txt_PhaseTimer") or ""))
        rows = []
        for rid, (cur, tgt) in quotas(k).items():
            bar = T.widget(k, "Bar_Quota_" + rid)
            rows.append(T.text(k, "Txt_QuotaValue_" + rid) == "%d / %d" % (cur, tgt) and bar is not None and bool(T.text(k, "Txt_QuotaLabel_" + rid)))
        T.check("%s: four quota rows: name, current / target and a bar" % sd, len(rows) == 4 and all(rows))
        g = T.actors(k, unreal.GuardShipBase)
        stv = T.ename(g[0].voyage.get_voyage_state()) if g else "-"
        T.check("%s: the guard ship comes in to its pier in the morning (%s)" % (sd, stv), bool(g) and stv in ("ARRIVING", "DOCKED") and g[0].voyage.is_boat_shown())
    for b in T.actors(0, unreal.PirateBoatBase):
        b.voyage.set_editor_property("arrive_seconds", 4.0)
        b.voyage.set_editor_property("leave_seconds", 4.0)
    for m in T.actors(0, unreal.BlackMarketShipBase):   # G-02: the black market sails in too (the first night has it)
        m.voyage.set_editor_property("arrive_seconds", 4.0)
        m.voyage.set_editor_property("leave_seconds", 4.0)
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)   # guards would jail the X-ray runner
    T.shot(0, "1_morning_host")
    T.shot(2, "1_morning_client2")


# ------------------------------------------------------------ step 2: the four jobs

def s_work_setup():
    box = T.actors(0, unreal.QuotaDropoffActor)[0].get_actor_location()
    S["box"] = box
    trees = sorted([t for t in T.actors(0, unreal.ChoppableTree) if t.get_editor_property("tree_state") == unreal.TreeState.STANDING],
                   key=lambda t: (t.get_actor_location() - box).length())
    S["tree"] = trees[0]
    S["tree"].set_editor_property("rhythm_min_gap", 0.0)
    loc = S["tree"].get_actor_location()
    spawn(0).set_actor_location(loc + V(-150, 0, 100), False, True)
    unreal.RYTestLibrary.move_later(spawn(1), loc + V(150, 0, 100), 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), loc + V(150, 0, 100), 0.0)
    S["wood0"] = basket(0, "Wood") + basket(1, "Wood")
    T.log("tree %s at %s, health %d" % (S["tree"].get_name(), loc, S["tree"].get_editor_property("max_health")))


def s_chop_together():
    t = S["tree"]
    l = t.get_actor_location() + V(0, 0, 120)
    for i in range(t.get_editor_property("max_health") + 2):
        who = spawn(i % 2)
        later(t, "ApplyAxeHit %s %s (X=1,Y=0,Z=0)" % (who.get_path_name(), vec(l)), 0.25 * i)


def s_pick_logs():
    S["logs"] = list(T.actors(0, unreal.FallenLogPickup))
    for i, lg in enumerate(S["logs"]):
        k = i % 2
        spawn(k).set_actor_location(lg.get_actor_location() + V(0, 0, 100), False, True)
        later(lg, "Interact %s" % spc(k).get_path_name(), 0.1 * i)


def c_wood():
    w = basket(0, "Wood") + basket(1, "Wood") - S["wood0"]
    T.check("wood: the tree is down for all 3 (%s) and %d logs gave %d Wood" % (
        [T.ename(min(T.actors(k, unreal.ChoppableTree), key=lambda a: a.get_actor_location().distance(S["tree"].get_actor_location())).get_editor_property("tree_state")) for k in K],
        len(S["logs"]), w),
        all(min(T.actors(k, unreal.ChoppableTree), key=lambda a: a.get_actor_location().distance(S["tree"].get_actor_location())).get_editor_property("tree_state") != unreal.TreeState.STANDING for k in K) and w > 0)


def s_mine():
    g = T.actors(0, unreal.VoxelMineGrid)[0]
    S["stone0"] = basket(1, "Stone")
    unreal.RYTestLibrary.move_later(spawn(1), g.get_actor_location() + V(0, 0, 300), 0.0)
    pts = [(x, y, z) for z in (-50, -130, -210) for x, y in ((0, 0), (70, 70), (70, -70), (-70, 70), (-70, -70), (0, 95), (0, -95), (95, 0), (-95, 0))]
    for i, p in enumerate(pts):
        later(g, "Debug_PickaxeCarveAtLocal %s %s" % (spawn(1).get_path_name(), vec(V(*p))), 0.1 + 0.04 * i)


def c_mine():
    T.check("stone: client1 dug a cell (+%d Stone)" % (basket(1, "Stone") - S["stone0"]), basket(1, "Stone") > S["stone0"])


def s_corn():
    corn = [c for c in T.actors(0, unreal.CornStalkHarvestActor) if c.get_editor_property("has_ripe_cob")]
    S["cob"] = min(corn, key=lambda c: (c.get_actor_location() - S["box"]).length())
    loc = S["cob"].get_actor_location() + V(110, 0, 90)
    spawn(2).set_actor_location(loc, False, True)
    unreal.RYTestLibrary.move_later(T.pawn(2), loc, 0.0)
    S["hay0"] = basket(2, "Hay")
    later(S["cob"], "Interact %s" % spc(2).get_path_name(), 0.2)


def corn_order_ready():
    return len(list(T.pawn(2).get_tools_component().get_harvest_sequence())) > 0


def s_corn_clicks():
    seq = list(T.pawn(2).get_tools_component().get_harvest_sequence())
    T.log("client2's click order: %s" % ["SAG" if b else "SOL" for b in seq])
    S["seq"] = seq
    S["seq_i"] = 0


def corn_click():
    def f():
        i = S["seq_i"]
        if i < len(S["seq"]):
            if S["seq"][i]:
                unreal.RYTestLibrary.press_secondary_use_later(T.pawn(2))
            else:
                unreal.RYTestLibrary.press_primary_use_later(T.pawn(2), True)
            S["seq_i"] = i + 1
    return f


def c_corn():
    T.log("client2 notices: %s; harvesting %s step %d" % (S["seen"][2][-5:], T.pawn(2).get_tools_component().is_harvesting(), T.pawn(2).get_tools_component().get_harvest_step()))
    y = S["cob"].get_editor_property("last_harvest_yield")
    mole = any("KOSTEBEK" in t for t in S["seen"][2])
    T.check("corn: client2 picked the cob by its order (cob gave %d, Hay %+d%s)" % (y, basket(2, "Hay") - S["hay0"], ", a mole stole it" if mole else ""),
            y >= 1 and (basket(2, "Hay") > S["hay0"] or mole))


def s_fish():
    me = spawn(0)
    S["fish0"] = basket(0, "Fish")
    S["fish"] = unreal.RYTestLibrary.spawn_live_fish_for_test(me, me.get_actor_location() + V(60, 0, -60))


def fish_landed():
    return S["fish"].get_catch_state() == unreal.CaughtSeaState.FLOPPING_ON_GROUND


def s_grab():
    S["fish"].interact(T.pc(0))   # the host is the server: its messages are local anyway


def s_slap():
    S["fish"].apply_slap_from_holder(spawn(0))
    S["fish"].apply_slap_from_holder(spawn(0))


def c_fish():
    T.check("fish: the host landed a fish (+%d Fish)" % (basket(0, "Fish") - S["fish0"]), basket(0, "Fish") > S["fish0"])


# ------------------------------------------------------------ step 3: the find

def window(k):
    w = T.pc(k).get_top_window()
    return w if w and w.get_class().get_name().startswith("WBP_ChoicePrompt") else None


def s_offer(k):
    def f():
        stash(k).set_editor_property("suspicion_level", 40.0)
        unreal.RYTestLibrary.offer_contraband_later(spc(k), item("Diamond", "Elmas", unreal.ItemCategory.CONTRABAND, 1, 120))
    return f


def s_choose(k, hand_over):
    def f():
        w = window(k)
        T.check("%s: the find's choice window is open on its screen" % T.side(k), w is not None)
        S["susp_%d" % k] = susp(k)
        if w:
            later(w, "ChooseHandOverToGuard" if hand_over else "ChooseStealToStash", 0.0)
    return f


def c_kept():
    T.log("client1 secret stash: %s" % [(str(i.item_id), i.quantity) for i in stash(1).get_editor_property("secret_stash")])
    T.check("client1 kept the find: Diamond in its hidden stash on the server (%d), suspicion %.0f -> %.0f" % (hidden(1, "Diamond"), S["susp_1"], susp(1)),
            hidden(1, "Diamond") == 1 and susp(1) > S["susp_1"])


def c_handed():
    T.check("client2 handed it over: not in its stash, suspicion %.0f -> %.0f" % (S["susp_2"], susp(2)),
            hidden(2, "Diamond") == 0 and susp(2) < S["susp_2"])


# ------------------------------------------------------------ step 4: quota delivery

def s_fill_and_deliver():
    # what the four jobs above did not bring in is put in the baskets, split over the three players
    need = {r: DAY1[r] - quotas()[r][0] for r in DAY1}
    have = {r: sum(basket(k, r) for k in K) for r in DAY1}
    T.log("quota now %s, in baskets %s" % (quotas(), have))
    for i, r in enumerate(("Wood", "Stone", "Hay", "Fish")):
        extra = max(0, need[r] - have[r])
        if extra:
            stash(i % 3).add_legal_item(item(r, r, unreal.ItemCategory.LEGAL_QUOTA, extra, 2))
    box = T.actors(0, unreal.QuotaDropoffActor)[0]
    for k in K:
        spawn(k).set_actor_location(box.get_actor_location() + V(-150 + 100 * k, 0, 100), False, True)
        later(box, "Interact %s" % spc(k).get_path_name(), 0.3 * k)


def c_quota_full():
    for k in K:
        q = quotas(k)
        rows = [T.text(k, "Txt_QuotaValue_" + r) == "%d / %d" % q[r] for r in DAY1]
        T.check("%s: every quota full on its HUD %s" % (T.side(k), {r: T.text(k, "Txt_QuotaValue_" + r) for r in DAY1}),
                all(q[r][0] >= q[r][1] for r in DAY1) and all(rows))


# ------------------------------------------------------------ step 5: evening and the X-ray bridge

def advance():
    # on a later tick: the phase change's messages to the clients must leave Python's script guard
    later(T.gm(), "AdvancePhase", 0.0)


def s_evening():
    advance()


def c_evening():
    for k in K:
        T.check("%s: HUD shows AKSAM KONTROLU with the countdown %s" % (T.side(k), T.text(k, "Txt_PhaseTimer")),
                T.text(k, "Txt_PhaseName") == "AKSAM KONTROLU" and ":" in (T.text(k, "Txt_PhaseTimer") or ""))


def gate():
    return T.actors(0, unreal.BridgeDetectorGate)[0].get_editor_property("detector_trigger").get_world_location()


def s_xray(k):
    def f():
        S["xs_%d" % k] = susp(k)
        spawn(k).set_actor_location(V(0, 0, 3000), False, True)
        unreal.RYTestLibrary.move_later(spawn(k), gate(), 0.1)
    return f


def c_alarm():
    T.check("client1: the hidden Diamond was taken at the X-ray (%d left), suspicion %.0f -> %.0f (+25)" % (hidden(1, "Diamond"), S["xs_1"], susp(1)),
            hidden(1, "Diamond") == 0 and susp(1) >= S["xs_1"] + 24.9)


def s_to_dorm():
    # host and client1 go home to the dorm island; client2 stays out on the main island (misses the roll call)
    for k, loc in ((0, V(12150, -17000, 560)), (1, V(12150, -17400, 560)), (2, V(2000, -6000, 400))):
        spawn(k).set_actor_location(loc, False, True)
        if k:
            unreal.RYTestLibrary.move_later(T.pawn(k), loc, 0.0)


# ------------------------------------------------------------ step 6: night start

def s_night():
    S["coins_n"] = {k: coins(k) for k in K}
    S["susp_n"] = {k: susp(k) for k in K}
    advance()


def c_night():
    for k in K:
        T.check("%s: HUD shows GECE" % T.side(k), T.text(k, "Txt_PhaseName") == "GECE")
    T.check("quota reward: +$150 for each prisoner %s" % {k: coins(k) - S["coins_n"][k] for k in K},
            all(coins(k) - S["coins_n"][k] == 150 for k in K))
    T.check("roll call: client2 was missing, +30 suspicion (%.0f -> %.0f; the others -20 for the quota: %s)" % (
        S["susp_n"][2], susp(2), {k: round(susp(k) - S["susp_n"][k]) for k in (0, 1)}),
        abs(susp(2) - (max(0.0, S["susp_n"][2] - 20.0) + 30.0)) < 0.6 and all(susp(k) < S["susp_n"][k] or S["susp_n"][k] == 0 for k in (0, 1)))
    T.check("client2 sees its own suspicion go up on its machine (%.0f)" % susp(2, True), abs(susp(2, True) - susp(2)) < 0.6)
    T.check("each client sees its own reward on its machine %s" % {k: coins(k, True) for k in (1, 2)}, all(coins(k, True) == coins(k) for k in (1, 2)))


# ------------------------------------------------------------ step 7: tonight's boat

def tonight(k=0):
    present = [b for b in T.actors(0, unreal.PirateBoatBase) if b.voyage.get_voyage_state() != unreal.BoatVoyageState.AWAY]
    if k == 0:
        return present[0] if present else None
    if not present:
        return None
    m = present[0].voyage.get_moored_transform().translation
    return min(T.actors(k, unreal.PirateBoatBase), key=lambda b: (b.voyage.get_moored_transform().translation - m).length())


def boat_open():
    b = tonight()
    return b is not None and b.get_editor_property("is_present")


def c_boat():
    b = tonight()
    n = str(gs(0).get_editor_property("active_night_boat_name"))
    T.log("tonight's boat: %s (%s)" % (n, b.get_name() if b else None))
    for k in K:
        bk = tonight(k)
        T.check("%s: tonight's boat sailed in on its route and moored (%s), HUD: %s" % (T.side(k), T.ename(bk.voyage.get_voyage_state()), T.text(k, "Txt_ActiveNightBoat")),
                bk.voyage.has_placed_route() and T.ename(bk.voyage.get_voyage_state()) == "DOCKED" and T.text(k, "Txt_ActiveNightBoat") == "ISKELEDE: " + n)
    for k in (0, 1):
        spawn(k).set_actor_location(b.get_actor_location() + V(0, 150 + 120 * k, 120), False, True)
    unreal.RYTestLibrary.move_later(T.pawn(1), b.get_actor_location() + V(0, 270, 120), 0.0)
    stash(1).add_contraband_item(item("GoldPouch", "Altin Kesesi", unreal.ItemCategory.CONTRABAND, 2, 150))
    stash(0).add_contraband_item(item("Diamond", "Elmas", unreal.ItemCategory.CONTRABAND, 6, 120))
    T.shot(1, "7_boat_client1")


def s_open_trade():
    T.pc(1).client_open_pirate_haggle_ui(tonight(1), 0)   # runs on the client, as the server's Client RPC would


def trade_window():
    ws = [w for w in unreal.ObjectIterator(unreal.WBP_NightBoatTradeBase) if w.get_owning_player() == T.pc(1) and w.is_in_viewport()]
    return ws[0] if ws else None


def s_sell_one():
    w = trade_window()
    tw = T.pc(1).get_top_window()
    T.log("client1 top window %s, notices %s, stash on client %s" % (tw.get_class().get_name() if tw else None, S["seen"][1][-4:],
          [(str(i.item_id), i.quantity) for i in T.pawn(1).get_stash_component().get_editor_property("secret_stash")]))
    S["sold_id"] = str(w.get_editor_property("selected_item_id")) if w else "-"
    S["sold_before"] = hidden(1, S["sold_id"])
    S["c1_before"] = coins(1)
    T.check("client1: the trade window is open, %s picked" % S["sold_id"], w is not None and S["sold_id"] not in ("-", "None"))
    if w:
        later(w, "SellSelectedItem false", 0.0)


def c_sold_one():
    n = hidden(1, S["sold_id"])
    T.check("client1 sold ONE %s (%d -> %d) for $%d" % (S["sold_id"], S["sold_before"], n, coins(1) - S["c1_before"]),
            n == S["sold_before"] - 1 and coins(1) > S["c1_before"])
    w = trade_window()
    if w:
        w.close_trade_ui()


def line(iid, qty):
    l = unreal.BoatSaleLine()
    l.set_editor_property("item_id", iid)
    l.set_editor_property("quantity", qty)
    return l


def s_host_vault():
    S["vault0"] = gs(0).get_editor_property("shared_vault_coins")
    S["host_sale"] = tonight().sell_items_to_boat(T.pc(0), [line("Diamond", 6)], True, 0.0)


def c_vault():
    v = gs(0).get_editor_property("shared_vault_coins")
    T.check("host sold to the shared vault ($%d -> $%d)" % (S["vault0"], v), S["host_sale"] is not None and v > S["vault0"])


# ------------------------------------------------------------ step 8: the black market

def s_market():
    m = T.actors(0, unreal.BlackMarketShipBase)[0]
    S["part"] = str(T.actors(0, unreal.RocketSiteBase)[0].get_next_part_id())
    S["vault1"] = gs(0).get_editor_property("shared_vault_coins")
    T.check("the black market is docked at night", m.get_editor_property("is_docked"))
    S["bought"] = m.purchase_from_black_market(T.pc(0), S["part"], True)


def c_market():
    v = gs(0).get_editor_property("shared_vault_coins")
    T.check("host bought %s from the shared vault ($%d -> $%d)" % (S["part"], S["vault1"], v), S["bought"] and v < S["vault1"])
    for k in K:
        owned = [str(x) for x in gs(k).get_editor_property("rocket_parts_owned")]
        T.check("%s sees the team's %s and the vault $%d" % (T.side(k), S["part"], gs(k).get_editor_property("shared_vault_coins")),
                S["part"] in owned and gs(k).get_editor_property("shared_vault_coins") == v)


# ------------------------------------------------------------ step 9: morning of day 2

def s_morning():
    S["tree_loc"] = S["tree"].get_actor_location()
    advance()


def c_morning():
    q = quotas()
    T.check("day-2 quota targets for 3 players %s" % {k: v[1] for k, v in q.items()}, all(q[r][1] == n for r, n in DAY2.items()))
    for k in K:
        sd = T.side(k)
        T.check("%s: HUD shows GUN 2 | GUNDUZ and the new targets %s" % (sd, {r: T.text(k, "Txt_QuotaValue_" + r) for r in DAY2}),
                T.text(k, "Txt_DayNumber") == "GUN 2" and T.text(k, "Txt_PhaseName") == "GUNDUZ"
                and all(T.text(k, "Txt_QuotaValue_" + r) == "0 / %d" % n for r, n in DAY2.items()))
        tr = min(T.actors(k, unreal.ChoppableTree), key=lambda a: a.get_actor_location().distance(S["tree_loc"]))
        T.check("%s: yesterday's felled tree is still down (%s)" % (sd, T.ename(tr.get_editor_property("tree_state"))), tr.get_editor_property("tree_state") != unreal.TreeState.STANDING)
    b = tonight()
    T.check("tonight's boat has cast off by morning (%s)" % (T.ename(b.voyage.get_voyage_state()) if b else "AWAY"),
            b is None or T.ename(b.voyage.get_voyage_state()) in ("LEAVING", "AWAY"))


def c_all_day():
    ws = T.worlds()
    T.check("all 3 players still connected at the end (%d worlds, server has %d player states)" % (len(ws), len(gs(0).player_array)),
            len(ws) == 3 and len(gs(0).player_array) == 3 and all(T.pawn(k) for k in K))
    log = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_log_dir()), "RocketYard.log")
    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except Exception:
        lines = []
    start = max([i for i, l in enumerate(lines) if "RYPIE output folder" in l and CTX_OUT in l] or [0])
    tail = lines[start:]
    ensures = [l.strip()[:200] for l in tail if "Ensure condition failed" in l or "Assertion failed" in l]
    errors = [l.strip()[:200] for l in tail if ": Error: " in l and "LogPython" not in l]
    T.log("log since the test began: %d lines, %d ensures, %d error lines" % (len(tail), len(ensures), len(errors)))
    for l in errors[:12]:
        T.log("  error line: " + l)
    T.check("no ensure or assertion in the log during the day", not ensures, repr(ensures[:3]))
    T.check("no error line in the log during the day (F5-13)", not errors, repr(errors[:3]))
    S["errors"] = errors


CTX_OUT = ""


def s_mark():
    global CTX_OUT
    CTX_OUT = T.CTX["out"]


steps = [(0.1, s_mark), (4.0, s_start),
         # 2 work
         (0.5, s_work_setup), (0.5, s_chop_together), wait_seen(0, "CO-OP BONUSU", "the co-op bonus (host)", 8.0),
         wait_seen(1, "CO-OP BONUSU", "the co-op bonus (client1)", 4.0), (2.0, s_pick_logs), wait_seen(1, "Odun toplandi", "+N Odun"),
         (0.5, c_wood),
         (0.2, s_mine), wait_seen(1, "Tas", "+N Tas", 6.0), (0.3, c_mine),
         (0.2, s_corn), ("until", 5.0, corn_order_ready, "client2 gets its click order"), (0.2, s_corn_clicks)] + \
        [(0.25, corn_click()) for _ in range(6)] + \
        [wait_seen(2, "Misir", "+N Misir", 5.0), (0.3, c_corn),
         (0.2, s_fish), ("until", 5.0, fish_landed, "the fish lands"), (0.2, s_grab), (0.5, s_slap), wait_seen(0, "sepete girdi", "+N balik", 4.0), (0.3, c_fish),
         (0.3, lambda: T.shot(1, "2_work_client1")),
         # 3 find
         (0.3, s_offer(1)), ("until", 4.0, lambda: window(1) is not None, "client1 choice window"), (0.3, s_choose(1, False)),
         wait_seen(1, "gizli zulaya", "the find hidden"), (0.3, c_kept),
         (0.3, s_offer(2)), ("until", 4.0, lambda: window(2) is not None, "client2 choice window"), (0.3, s_choose(2, True)),
         wait_seen(2, "gardiyana teslim", "the find handed over"), (0.3, c_handed),
         # 4 quota
         (0.5, s_fill_and_deliver), wait_all("Gunluk kota doldu", "the quota is full"), (0.8, c_quota_full),
         (0.1, check_all_seen("kotaya teslim edildi", "its own delivery")),
         # 5 evening
         (0.5, s_evening), (1.5, c_evening),
         (0.2, s_xray(0)), wait_seen(0, "X-Ray temiz", "X-ray clean", 5.0),
         (1.0, s_xray(1)), wait_seen(1, "X-RAY ALARMI", "X-ray alarm", 5.0), (0.5, c_alarm),
         (0.3, lambda: T.shot(1, "5_xray_alarm_client1")),
         (0.5, s_to_dorm),
         # 6 night
         (1.5, s_night), wait_all("kota TAMAM", "the quota result"), wait_seen(2, "YOKLAMADA YOKTUN", "the roll call warning"),
         (1.0, c_night),
         # 7 boat
         ("until", 20.0, boat_open, "tonight's boat moors and opens"), (1.5, c_boat),
         (0.5, s_open_trade), (1.0, s_sell_one), wait_seen(1, "Sat", "its sale", 5.0), (0.8, c_sold_one),
         (0.3, s_host_vault), (0.5, c_vault),
         # 8 market
         (0.3, s_market), (1.0, c_market),
         (0.3, lambda: T.shot(0, "8_night_host")),
         # 9 morning
         (0.5, s_morning), wait_all("Yeni gun", "the new day"), (2.0, c_morning),
         (0.3, lambda: T.shot(2, "9_day2_client2")),
         (0.5, c_all_day)]
T.run("f5_exit_full_day", steps)

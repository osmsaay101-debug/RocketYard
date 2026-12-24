# F6-02 part A: missed-quota penalties (DT_QuotaPenalty, GDD section 2 / K3) and the morning save. 2 players.
#   day 1 missed  -> streak 1, +15 suspicion, the missing amount is added to day 2's targets (on both HUDs)
#   day 2 missed  -> streak 2: tonight the boats pay 25% less, the same price on the client
#   day 3 missed  -> streak 3: day 4 everyone's maximum energy is 80% (the client's own bar too)
#   day 4 done    -> streak 0, the boats pay full again, day 5 energy is back to 100%
#   every morning the island is saved; the day-5 save holds the day, vault, rocket parts and both prisoners
#   the expected values are written for part B (test_f6_02_load.py, run with -RYLoadSave)
import os, re, sys, json, math, struct, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
S = {"seen": {0: [], 1: []}}
EXPECT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "PieTests", "f6_02_expect.json")


def later(obj, cmd, delay=0.0):
    unreal.RYTestLibrary.call_later(obj, cmd, delay)


def gs(k=0):
    return G.get_game_state(T.world(k))


def saves(k=0):
    return unreal.RY_SaveSubsystem.get_save_subsystem(T.world(k))


def spawn(k):
    if k == 0:
        return T.pawn(0)
    n = T.pawn(1).player_state.get_player_name()
    return [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == n][0]


def quotas(k=0):
    return {str(q.resource_id): (q.current_amount, q.target_amount) for q in gs(k).get_editor_property("daily_quotas")}


def base_targets(day):
    dt = unreal.load_asset("/Game/Data/DT_DailyQuotas")
    col = lambda c: list(unreal.DataTableFunctionLibrary.get_data_table_column_as_string(dt, c))
    mult = f32(unreal.RocketYardScalingLibrary.get_quota_multiplier(2))
    out = {}
    mult = f32(mult * f32(unreal.RocketYardScalingLibrary.get_day_quota_multiplier(T.gm().get_quota_day_scaling(), day)))  # G-119; tools at level 1 add nothing
    for rid, base in zip(col("ResourceId"), col("BaseTargetAmount")):
        # the game rounds in float32: FMath::RoundToInt(float(base) * QuotaScale)
        out[rid] = max(1, int(math.floor(f32(f32(int(base) * mult) + 0.5))))
    return out


def f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def notices(k):
    stack = T.widget(k, "NoticeStack")
    out = []
    for border in (stack.get_all_children() if stack else []):
        for c in border.get_content().get_all_children():
            if isinstance(c, unreal.SizeBox) and isinstance(c.get_content(), unreal.TextBlock):
                out.append(str(c.get_content().get_text()))
    return out


def seen(k, part):
    for t in notices(k):
        if t not in S["seen"][k]:
            S["seen"][k].append(t)
    return any(part in t for t in S["seen"][k])


def wait_both(part, label, t=6.0):
    return ("until", t, lambda: seen(0, part) and seen(1, part), "both see " + label)


def advance():
    later(T.gm(), "AdvancePhase", 0.0)


def to_night():
    return [(0.2, advance), ("until", 4.0, lambda: T.ename(gs().get_editor_property("current_phase")) == "EVENING_BRIDGE_CHECK", "evening"),
            (0.3, advance), ("until", 4.0, lambda: T.ename(gs().get_editor_property("current_phase")) == "NIGHT", "night"), (1.0, lambda: None)]


def to_morning(day):
    return [(0.2, advance), ("until", 6.0, lambda: gs(0).get_editor_property("current_day") == day and gs(1).get_editor_property("current_day") == day, "day %d on both" % day),
            (1.5, lambda: None)]


def streak(k=0):
    return gs(k).get_editor_property("quota_fail_streak")


def pay(k=0):
    return round(gs(k).get_editor_property("night_boat_pay_multiplier"), 3)


def max_energy(k, own=True):
    p = T.pawn(k) if own else spawn(k)
    return round(p.get_stamina_component().get_max_stamina(), 2)


def s_start():
    saves(0).delete_save()
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(g.get_actor_location() + unreal.Vector(0, 40000, 0), False, True)
    S["susp0"] = {k: spawn(k).get_stash_component().get_editor_property("suspicion_level") for k in (0, 1)}
    S["d1"] = quotas()
    T.log("table day 1: %s, rows %s" % (base_targets(1), [list(unreal.DataTableFunctionLibrary.get_data_table_column_as_string(unreal.load_asset("/Game/Data/DT_DailyQuotas"), c)) for c in ("ResourceId", "BaseTargetAmount")]))
    T.check("day 1 targets are the plain table targets %s" % {r: v[1] for r, v in S["d1"].items()}, {r: v[1] for r, v in S["d1"].items()} == base_targets(1))
    T.check("no save before the first morning", not saves(0).has_save())


def c_day1_missed():
    T.check("day 1 missed: streak %d on the server and %d on the client" % (streak(0), streak(1)), streak(0) == 1 and streak(1) == 1)
    d = {str(k): v for k, v in T.gm().get_carried_deficit().items()}
    T.log("carried deficit: %s" % d)
    T.check("all of day 1's missing amount is carried %s" % d, d == {r: v[1] for r, v in S["d1"].items()})
    up = {k: round(spawn(k).get_stash_component().get_editor_property("suspicion_level") - S["susp0"][k]) for k in (0, 1)}
    T.check("everyone +15 suspicion %s" % up, all(v == 15 for v in up.values()))
    T.check("the boats still pay full after one missed day (%.2f)" % pay(), pay() == 1.0)
    S["deficit1"] = d


def c_day2_targets():
    b = base_targets(2)
    want = {r: b[r] + min(S["deficit1"].get(r, 0), b[r]) for r in b}
    got = {r: v[1] for r, v in quotas().items()}
    T.check("day 2 targets = table + yesterday's missing amount (capped at the day's own target) %s vs %s" % (got, want), got == want)
    for k in (0, 1):
        T.check("%s HUD shows the bigger targets %s" % (T.side(k), {r: T.text(k, "Txt_QuotaValue_" + r) for r in want}),
                all(T.text(k, "Txt_QuotaValue_" + r) == "0 / %d" % n for r, n in want.items()))
    sm = saves(0).get_save_summary()
    T.check("the island was saved this morning (day %d, %s)" % (sm.day, sm.saved_at_text), sm.valid and sm.day == 2 and saves(0).has_save())


def table_price(item_id, buyer):
    dt, lib = unreal.load_asset("/Game/Data/DT_TradeGoods"), unreal.DataTableFunctionLibrary
    row = [str(n) for n in lib.get_data_table_row_names(dt)].index(item_id)
    more = dict(re.findall(r'"?(\w+)"?,\s*(\d+)', str(lib.get_data_table_column_as_string(dt, "BuyerPrices")[row])))
    return int(more.get(buyer, lib.get_data_table_column_as_string(dt, "Value")[row]))


def c_day2_missed():
    T.check("day 2 missed: streak 2 (client %d)" % streak(1), streak(0) == 2 and streak(1) == 2)
    T.check("tonight the boats pay 75%% (server %.2f, client %.2f)" % (pay(0), pay(1)), pay(0) == 0.75 and pay(1) == 0.75)
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", "Diamond")
    it.set_editor_property("base_value", 100)
    # G-98: the same trader on both machines, and what DT_TradeGoods says he pays
    ours, theirs = ({str(b.trader.buyer_id): b.trader for b in T.actors(k, unreal.PirateBoatBase)} for k in (0, 1))
    bid = str(gs().get_editor_property("active_night_boat_id"))
    if bid not in ours:
        bid = sorted(ours)[0]
    full = table_price("Diamond", bid)
    srv, cli = ours[bid].get_price(it), theirs[bid].get_price(it)
    T.log("Diamond on %s: table %s, server %d, client %d" % (bid, full, srv, cli))
    T.check("a Diamond is worth 75%% of its price on both machines (%d / %d)" % (srv, cli), srv == cli == max(1, int(math.floor(full * 0.75 + 0.5))))


def c_day3_morning():
    T.check("the reward cut ends with the night (pay %.2f)" % pay(), pay() == 1.0)


def c_day3_missed():
    T.check("day 3 missed: streak 3", streak(0) == 3 and streak(1) == 3)


def c_day4_energy():
    T.check("day 4: everyone's maximum energy is 80 (host %s, client on the server %s, client on its machine %s)" % (
        max_energy(0), max_energy(1, False), max_energy(1)), max_energy(0) == 80 and max_energy(1, False) == 80 and max_energy(1) == 80)
    pct = T.pawn(1).get_stamina_component().get_stamina_percent()
    T.check("the client's energy bar is full against the lower maximum (%.2f)" % pct, pct > 0.99)


def s_fill_day4():
    for r, (cur, tgt) in quotas().items():
        T.gm().add_resource_to_quota(r, tgt)


def c_day4_done():
    T.check("day 4 done: the streak is reset (%d) and the boats pay full (%.2f)" % (streak(), pay()), streak() == 0 and pay() == 1.0)
    T.check("nothing is carried after a completed day", len(T.gm().get_carried_deficit()) == 0)


def s_before_day5_save():
    gs().set_editor_property("shared_vault_coins", 777)
    parts = gs().get_editor_property("rocket_parts_owned")
    parts.append("RocketFrame")
    gs().set_editor_property("rocket_parts_owned", parts)
    spawn(0).get_stash_component().set_editor_property("personal_black_market_coins", 222)
    spawn(1).get_stash_component().set_editor_property("personal_black_market_coins", 111)
    spawn(1).get_stash_component().set_editor_property("suspicion_level", 44.0)
    gs().set_editor_property("nights_since_black_market", 1)   # G-02: no black market tonight; saved, it comes the first night after loading


def c_day5():
    T.check("day 5: the energy is back to 100 (host %s, client %s)" % (max_energy(0), max_energy(1)), max_energy(0) == 100 and max_energy(1) == 100)
    targets = {r: v[1] for r, v in quotas().items()}
    T.check("day 5 targets are the plain table targets %s" % targets, targets == base_targets(5))
    sm = saves(0).get_save_summary()
    T.check("the day-5 save: day %d, vault $%d, %d prisoners (%s)" % (sm.day, sm.shared_vault_coins, sm.player_count, sm.saved_at_text),
            sm.valid and sm.day == 5 and sm.shared_vault_coins == 777 and sm.player_count == 2)
    exp = {"day": 5, "vault": 777, "parts": ["RocketFrame"], "streak": 0, "targets": targets, "bm_nights": gs().get_editor_property("nights_since_black_market"),
           "host": {"coins": 222, "number": T.pawn(0).get_prisoner_number(), "susp": round(spawn(0).get_stash_component().get_editor_property("suspicion_level"), 1)},
           "client": {"coins": 111, "number": T.pawn(1).get_prisoner_number(), "susp": round(spawn(1).get_stash_component().get_editor_property("suspicion_level"), 1)}}
    with open(EXPECT, "w") as f:
        json.dump(exp, f)
    T.log("expected after loading: %s" % exp)


steps = [(3.0, s_start)] + to_night() + [wait_both("Eksik kalan yarina", "the missed-quota notice"), (0.3, c_day1_missed)] + \
        to_morning(2) + [wait_both("Dunun acigi", "the carried amount"), (0.5, c_day2_targets)] + \
        to_night() + [wait_both("az odeyecek", "the reward cut"), (0.3, c_day2_missed)] + \
        to_morning(3) + [(0.3, c_day3_morning)] + to_night() + [wait_both("enerjisi", "the energy cut warning"), (0.3, c_day3_missed)] + \
        to_morning(4) + [(1.0, c_day4_energy), (0.3, s_fill_day4)] + to_night() + [(0.3, c_day4_done), (0.2, s_before_day5_save)] + \
        to_morning(5) + [(1.0, c_day5)]
T.run("f6_02_save_penalty", steps)

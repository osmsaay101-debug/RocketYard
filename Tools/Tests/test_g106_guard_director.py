# G-106 - Physical contraband pocketing (no 2D choice popup) with 3-tier guard reaction,
# fishing pier boundary, mine interior guard, night dorm pier safe zone, and light guard director.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
R = unreal.Rotator
S = {}


def item(item_id, label, value=120):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", item_id)
    it.set_editor_property("display_name", label)
    it.set_editor_property("category", unreal.ItemCategory.CONTRABAND)
    it.set_editor_property("quantity", 1)
    it.set_editor_property("base_value", value)
    it.set_editor_property("quota_value", 1)
    return it


def host_pawn():
    return T.pawn(0)


def client_pawn_srv():
    h = host_pawn()
    return [p for p in T.actors(0, unreal.CH_Prisoner) if p != h][0]


def director():
    w = T.world(0)
    for sub in unreal.ObjectIterator(unreal.RYGuardDirectorSubsystem):
        if sub.get_outer() == w:
            return sub
    return None


def guards_srv():
    return list(T.actors(0, unreal.AI_GuardPatrol))


def main_surface_guard():
    # Not the mine's; the dorm's guard (farthest in +X) has no breaks, on which a guard hears less (G-171)
    return max([g for g in guards_srv() if g.get_actor_location().z > 0.0] or guards_srv(), key=lambda g: g.get_actor_location().x)


def move_all_guards_far(center, except_guard=None):
    for i, g in enumerate(guards_srv()):
        if g == except_guard:
            continue
        if g.get_actor_location().z < -50.0:
            continue
        g.set_actor_location(center + V(4500.0 + i * 300.0, 4500.0, 0.0), False, True)


def hidden_count(pawn, item_id):
    return sum(i.quantity for i in pawn.get_stash_component().get_editor_property("secret_stash") if str(i.item_id) == item_id)


def s_setup():
    h = host_pawn()
    c = client_pawn_srv()
    S["h"] = h
    S["c"] = c
    S["g"] = main_surface_guard()
    S["base_loc"] = V(-5000.0, -7000.0, 450.0)
    # Check mine guard spawned by ADailyCave
    caves = list(T.actors(0, unreal.DailyCave))
    S["caves"] = caves
    if caves:
        mine_guards = [g for g in guards_srv() if g.get_actor_location().z < 100.0 and (g.get_actor_location() - caves[0].get_actor_location()).length() < 7000.0]
        T.check("mine interior guard spawned inside DailyCave", len(mine_guards) >= 1, "count=%d" % len(mine_guards))
    else:
        T.check("DailyCave actor present", False, "none found")

    # Ensure clean slate for 3-tier tests
    move_all_guards_far(S["base_loc"], None)
    h.set_actor_location(S["base_loc"], False, True)
    h.get_stash_component().set_editor_property("suspicion_level", 0.0)
    S["h_before_clean"] = hidden_count(h, "Diamond")


def s_tier1_clean():
    h = S["h"]
    move_all_guards_far(S["base_loc"], None)
    unreal.RYTestLibrary.offer_contraband_later(T.pc(0), item("Diamond", "Elmas"))


def s_tier1_check():
    h = S["h"]
    top = T.pc(0).get_top_window()
    no_popup = (top is None) or (not top.get_class().get_name().startswith("WBP_ChoicePrompt"))
    T.check("tier1 clean: no WBP_ChoicePrompt popup opened", no_popup, "top=%s" % (top.get_class().get_name() if top else "None"))
    got_item = hidden_count(h, "Diamond") == S["h_before_clean"] + 1
    susp = float(h.get_stash_component().get_editor_property("suspicion_level"))
    res = director().get_last_pocket_result()
    T.check("tier1 clean: item pocketed with +0 suspicion", got_item and susp == 0.0 and res == unreal.ContrabandPocketResult.CLEAN,
            "got=%s susp=%.1f res=%s" % (got_item, susp, res))


def s_tier2_suspicious():
    h = S["h"]
    g = S["g"]
    move_all_guards_far(S["base_loc"], g)
    h.get_stash_component().set_editor_property("suspicion_level", 0.0)
    # Place guard 800 cm away FACING AWAY from prisoner (no line-of-sight cone)
    g.set_actor_location(S["base_loc"] + V(800.0, 0.0, 0.0), False, True)
    g.set_actor_rotation(R(roll=0.0, pitch=0.0, yaw=0.0), True)
    unreal.RYTestLibrary.offer_contraband_later(T.pc(0), item("GoldBar", "Altın Külçe"))


def s_tier2_check():
    h = S["h"]
    susp = float(h.get_stash_component().get_editor_property("suspicion_level"))
    res = director().get_last_pocket_result()
    T.check("tier2 suspicious: nearby guard without LoS adds +12 suspicion",
            abs(susp - 12.0) < 0.5 and res == unreal.ContrabandPocketResult.SUSPICIOUS,
            "susp=%.1f res=%s" % (susp, res))


def s_tier3_caught():
    h = S["h"]
    g = S["g"]
    move_all_guards_far(S["base_loc"], g)
    h.get_stash_component().set_editor_property("suspicion_level", 0.0)
    # Place prisoner 850 cm directly in front of the guard's sight cone (clear LoS, won't be tased before check)
    g.set_actor_rotation(R(roll=0.0, pitch=0.0, yaw=180.0), True)
    h.set_actor_location(g.get_actor_location() + g.get_actor_forward_vector() * 850.0, False, True)
    unreal.RYTestLibrary.offer_contraband_later(T.pc(0), item("Emerald", "Zumrut"))


def s_tier3_check():
    h = S["h"]
    g = S["g"]
    susp = float(h.get_stash_component().get_editor_property("suspicion_level"))
    alerted = bool(g.get_editor_property("is_alerted"))
    res = director().get_last_pocket_result()
    T.check("tier3 caught: guard with LoS adds +35 suspicion and alerts",
            susp >= 35.0 and alerted and res == unreal.ContrabandPocketResult.CAUGHT_RED_HANDED,
            "susp=%.1f alerted=%s res=%s" % (susp, alerted, res))


def s_fishing_pier_check():
    h = S["h"]
    tools = h.get_tools_component()
    tools.server_equip_tool_slot(3)
    # Away from fishing pier -> cast must be refused
    h.set_actor_location(V(1000.0, -7000.0, 450.0), False, True)
    T.pc(0).set_control_rotation(R(0.0, 0.0, 180.0))
    tools.server_cast_fishing_line(0.5)
    refused = h.get_active_fishing_bobber() is None
    T.check("fishing away from fishing pier is refused", refused, "bobber=%s" % h.get_active_fishing_bobber())

    # At fishing pier -> cast is accepted
    h.set_actor_location(V(-9000.0, -7000.0, 320.0), False, True)
    T.pc(0).set_control_rotation(R(0.0, 0.0, 180.0))
    tools.server_cast_fishing_line(0.5)
    accepted = h.get_active_fishing_bobber() is not None
    T.check("fishing at fishing pier is allowed", accepted, "bobber=%s" % h.get_active_fishing_bobber())


def s_night_safe_pier():
    gs = T.gs(0)
    gm = T.gm()
    if gm:
        for _ in range(4):
            if T.gs(0).get_editor_property("current_phase") == unreal.DayPhase.NIGHT:
                break
            gm.advance_phase()
    h = S["h"]
    g = S["g"]
    # Move host onto the dorm pier at night and put guard facing him
    pier_loc = V(17000.0, -14900.0, 260.0)
    h.get_stash_component().set_editor_property("suspicion_level", 0.0)
    h.set_actor_location(pier_loc, False, True)
    g.set_actor_location(pier_loc + V(-500.0, 0.0, 0.0), False, True)
    g.set_actor_rotation(R(roll=0.0, pitch=0.0, yaw=0.0), True)
    S["pier_susp_before"] = float(h.get_stash_component().get_editor_property("suspicion_level"))
    # Verify IsOnDormPier helper via direct check of guard reaction over 2s


def s_night_safe_pier_check():
    h = S["h"]
    susp_after = float(h.get_stash_component().get_editor_property("suspicion_level"))
    T.check("night dorm pier is safe zone (no guard suspicion added)",
            susp_after <= S["pier_susp_before"] + 0.01,
            "before=%.1f after=%.1f" % (S["pier_susp_before"], susp_after))


def s_fuse_sabotage_counter():
    fuses = list(T.actors(0, unreal.XRayFuseBox))
    if not fuses:
        T.check("fuse box sabotage counter check", False, "no XRayFuseBox in map")
        return
    f = fuses[0]
    d = director()
    before = int(d.get_fuse_sabotage_count())
    S["h"].set_actor_location(f.get_actor_location() + f.get_actor_forward_vector() * 120.0 + V(0, 0, 60), False, True)
    f.interact(T.pc(0))
    after = int(d.get_fuse_sabotage_count())
    T.check("fuse sabotage counter increments in director", after == before + 1, "before=%d after=%d" % (before, after))


T.run("g106_guard_director", [
    (2.0, s_setup),
    (0.5, s_tier1_clean),
    (0.8, s_tier1_check),
    (0.5, s_tier2_suspicious),
    (0.8, s_tier2_check),
    (0.5, s_fishing_pier_check),
    (0.5, s_tier3_caught),
    (0.4, s_tier3_check),
    (0.8, s_night_safe_pier),
    (2.5, s_night_safe_pier_check),
    (0.4, s_fuse_sabotage_counter),
])

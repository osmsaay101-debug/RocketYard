# F5-06 - The four island jobs play differently, a failure costs something you can see, and working together pays a
# co-op bonus the server works out and shows on screen.
#   wood : swings on the beat (0.6-1.2 s apart) stack up (+1 from the second beat); a rushed swing glances off and
#          costs stamina; a tree two prisoners chop drops one more log
#   farm : [E] on a ripe cob starts a SOL/SAG click order (sent by the client's own mouse buttons); a wrong click or
#          running out of time ruins the cob (no corn); picking next to a partner gives one more corn
#   mine : an ore wall two prisoners hit drops one more ore
#   fish : the knocked-out fish goes in the basket with a message; fishing next to a partner gives one more fish
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

# G-22: a thief mole (chance 20%) would open its task screen in the middle of this test: it waits for ever here
unreal.get_default_object(unreal.FarmMole).set_editor_property("ambush_seconds", 100000.0)

S = {"seen": {0: [], 1: []}}
V = unreal.Vector


def srv_copy():
    me = T.pawn(1)
    name = me.player_state.get_player_name()
    return [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name][0]


def notices(k):
    stack = T.widget(k, "NoticeStack")
    out = []
    if not stack:
        return out
    for border in stack.get_all_children():
        row = border.get_content()
        for c in row.get_all_children():
            if isinstance(c, unreal.SizeBox) and c.get_content() and isinstance(c.get_content(), unreal.TextBlock):
                out.append(str(c.get_content().get_text()))
    return out


def collect():
    for k in (0, 1):
        for t in notices(k):
            if t not in S["seen"][k]:
                S["seen"][k].append(t)


def seen(k, part):
    collect()
    return any(part in t for t in S["seen"][k])


def wait_seen(k, part, label, t=4.0):
    return ("until", t, lambda: seen(k, part), "%s: %s" % (T.side(k), label))


def check_seen(k, part, label):
    def f():
        ok = seen(k, part)
        T.check("%s sees: %s" % (T.side(k), label), ok, "" if ok else repr(S["seen"][k][-6:]))
    return f


def basket(p, item):
    return sum(i.quantity for i in p.get_stash_component().get_editor_property("legal_basket") if str(i.item_id) == item)


def stamina(p):
    return p.get_stamina_component().get_current_stamina()


def move_both(loc):
    unreal.RYTestLibrary.move_later(srv_copy(), loc, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), loc, 0.0)


def s_setup():
    S["H"] = T.pawn(0)
    S["C"] = srv_copy()
    trees = [t for t in T.actors(0, unreal.ChoppableTree) if t.get_editor_property("tree_state") == unreal.TreeState.STANDING]
    a = trees[0]
    far = [t for t in trees if (t.get_actor_location() - a.get_actor_location()).length() > 3000]
    S["treeA"], S["treeB"] = a, far[0]
    corn = [c for c in T.actors(0, unreal.CornStalkHarvestActor) if c.get_editor_property("has_ripe_cob")]
    c0 = corn[0].get_actor_location()
    near = sorted(corn, key=lambda c: (c.get_actor_location() - c0).length())
    S["corn"] = near[:5]      # five ripe cobs close together (well inside the 15 m co-op range)
    T.log("corn picked for the test, distances from the first: %s" % [round((c.get_actor_location() - c0).length()) for c in S["corn"]])
    ores = [n for n in T.actors(0, unreal.MineOreNode) if not n.get_editor_property("is_contraband_ore") and not n.get_editor_property("is_depleted")]
    T.log("legal ore walls: %d" % len(ores))
    S["ores"] = ores
    T.check("test has two trees, five ripe cobs and two legal ore walls", len(far) > 0 and len(S["corn"]) == 5 and len(ores) >= 2)


# ----------------------------------------------------------------------------- wood
def hit(who, tree):
    loc = tree.get_actor_location()
    # aimed high up the trunk, far from the yellow weak spot, so damage is just the base hit plus the rhythm bonus
    tree.apply_axe_hit(S[who], loc + V(0, 0, 900.0), V(1, 0, 0))


def w_hit(who, tree):
    return lambda: hit(who, S[tree])


def w_hit_later(who, key):
    # next tick, outside the script guard, so the hit's message reaches the client's own screen
    def f():
        t = S[key]
        l = t.get_actor_location() + V(0, 0, 900.0)
        unreal.RYTestLibrary.call_later(t, "ApplyAxeHit %s (X=%f,Y=%f,Z=%f) (X=1,Y=0,Z=0)" % (S[who].get_path_name(), l.x, l.y, l.z), 0.0)
    return f


def w_beat():
    t = S["treeA"]
    before = t.get_editor_property("current_health")
    hit("H", t)
    after = t.get_editor_property("current_health")
    T.check("wood: third swing on the beat does 2 (base 1 + rhythm 1): %d -> %d, beat x%d" % (before, after, t.get_rhythm_combo_for(S["H"])),
            before - after == 2 and t.get_rhythm_combo_for(S["H"]) == 2)


def w_rush():
    t = S["treeA"]
    before = t.get_editor_property("current_health")
    st0 = stamina(S["H"])
    hit("H", t)
    st1 = stamina(S["H"])
    T.check("wood: a rushed swing (0.2 s) glances off: health %d -> %d, beat reset to %d" % (before, t.get_editor_property("current_health"), t.get_rhythm_combo_for(S["H"])),
            t.get_editor_property("current_health") == before and t.get_rhythm_combo_for(S["H"]) == 0)
    T.check("wood: the rushed swing cost stamina %.1f -> %.1f" % (st0, st1), 7.5 <= st0 - st1 <= 8.5)


def fell(who, key):
    def f():
        t = S[key]
        t.set_editor_property("rhythm_min_gap", 0.0)
        for _ in range(20):
            if t.get_editor_property("tree_state") != unreal.TreeState.STANDING:
                break
            hit(who, t)
    return f


def w_logs(key, want, label):
    return lambda: T.check("wood: %s drops %d logs (%d)" % (label, want, S[key].get_last_logs_dropped()), S[key].get_last_logs_dropped() == want)


# ----------------------------------------------------------------------------- farm
def cob(i):
    return S["corn"][i]


def c_go(i):
    return lambda: move_both(cob(i).get_actor_location() + V(110, 0, 90))


def c_start(i):
    return lambda: unreal.RYTestLibrary.call_later(cob(i), "Interact %s" % S["C"].get_controller().get_path_name(), 0.0)


def client_seq():
    return list(T.pawn(1).get_tools_component().get_harvest_sequence())


def c_press(bit):
    if bit:
        unreal.RYTestLibrary.press_secondary_use_later(T.pawn(1))
    else:
        unreal.RYTestLibrary.press_primary_use_later(T.pawn(1), True)


def c_follow():
    seq = client_seq()
    S["seq"] = seq
    T.log("client's order: %s" % ["SAG" if b else "SOL" for b in seq])
    S["hay0"] = basket(S["C"], "Hay")


def c_hud(want_part):
    def f():
        w = T.widget(1, "Txt_RadialProgressLabel")
        txt = str(w.get_text()) if w else None
        T.check("farm: the client's HUD shows the click order: %r" % txt, txt is not None and want_part(txt))
    return f


def c_click(n):
    def f():
        if n < len(S["seq"]):
            c_press(S["seq"][n])
    return f


def c_wrong():
    seq = client_seq()
    S["hay0"] = basket(S["C"], "Hay")
    c_press(0 if seq[0] else 1)


def f_ruined(i, label):
    def f():
        c = cob(i)
        T.check("farm: %s -> cob ruined, no corn (ripe=%s, yield=%d, Hay %d -> %d)" % (label, c.get_editor_property("has_ripe_cob"), c.get_editor_property("last_harvest_yield"), S["hay0"], basket(S["C"], "Hay")),
                not c.get_editor_property("has_ripe_cob") and c.get_editor_property("last_harvest_yield") == -1 and basket(S["C"], "Hay") == S["hay0"])
    return f


def h_farm():
    # the host picks cob 3 itself (server side, its own order) -> it now works these rows
    h = S["H"]
    h.set_actor_location(cob(3).get_actor_location() + V(-110, 0, 90), False, True)
    cob(3).interact(T.pc(0))
    tools = h.get_tools_component()
    tools.set_editor_property("harvest_click_min_interval", 0.0)
    for b in list(tools.get_harvest_sequence()):
        tools.server_harvest_click(bool(b))
    T.check("farm: the host picks cob 3 right after the client picked these rows: co-op for the host too, yield %d" % cob(3).get_editor_property("last_harvest_yield"),
            cob(3).get_editor_property("last_harvest_yield") == 2)


# ----------------------------------------------------------------------------- mine
def m_solo():
    n = S["ores"][0]
    for _ in range(n.get_editor_property("max_hits") + 1):
        n.apply_pickaxe_hit(S["H"], n.get_actor_location())
    T.check("mine: host alone breaks ore wall 1: %d ore (normal %d)" % (n.get_editor_property("last_drop_quantity"), n.get_editor_property("drop_quantity")),
            n.get_editor_property("last_drop_quantity") == n.get_editor_property("drop_quantity"))


def m_partner():
    n = S["ores"][1]
    n.apply_pickaxe_hit(S["C"], n.get_actor_location())


def m_coop():
    n = S["ores"][1]
    for _ in range(n.get_editor_property("max_hits") + 1):
        n.apply_pickaxe_hit(S["H"], n.get_actor_location())
    T.check("mine: the host breaks ore wall 2 the client helped on: %d ore (normal %d + 1)" % (n.get_editor_property("last_drop_quantity"), n.get_editor_property("drop_quantity")),
            n.get_editor_property("last_drop_quantity") == n.get_editor_property("drop_quantity") + 1)


# ----------------------------------------------------------------------------- fish
def fish_spot():
    """A dry spot a few metres off the corn for the fish (some cobs grow by the shore: a fish that lands in the sea swims off)."""
    c = S["corn"][0].get_actor_location()
    for dx, dy in ((400, 400), (-400, 400), (400, -400), (-400, -400), (600, 0), (-600, 0), (0, 600), (0, -600)):
        x, y = c.x + dx, c.y + dy
        h = unreal.SystemLibrary.line_trace_single(T.world(0), V(x, y, c.z + 500), V(x, y, c.z - 1000), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                   False, [S["H"], S["C"]], unreal.DrawDebugTrace.NONE, True)
        if not h:
            continue
        g = h.to_tuple()[4]
        dry = all(not unreal.SeaWaterLibrary.is_point_in_water(T.world(0), V(x + ox, y + oy, g.z - 4)) for ox in (-150, 0, 150) for oy in (-150, 0, 150))
        if dry:
            return V(x, y, g.z + 95)
    return c + V(0, 0, 90)


def f_spawn():
    c = S["C"]
    S["fish"] = unreal.RYTestLibrary.spawn_live_fish_for_test(c, c.get_actor_location() + V(60, 0, -60))


def f_pick():
    unreal.RYTestLibrary.call_later(S["fish"], "Interact %s" % S["C"].get_controller().get_path_name(), 0.0)


def f_slap():
    fish = S["fish"]
    T.check("fish: the client's prisoner holds the fish (%s)" % fish.get_catch_state(), fish.get_catch_state() == unreal.CaughtSeaState.HELD_IN_HAND)
    S["fish0"] = basket(S["C"], "Fish")
    path = S["C"].get_path_name()
    unreal.RYTestLibrary.call_later(fish, "ApplySlapFromHolder %s" % path, 0.0)
    unreal.RYTestLibrary.call_later(fish, "ApplySlapFromHolder %s" % path, 0.3)


def f_got(want, label):
    def f():
        got = basket(S["C"], "Fish") - S["fish0"]
        T.check("fish: %s: %d fish into the basket (want %d)" % (label, got, want), got == want)
    return f


def h_cast():
    h = S["H"]
    h.set_actor_location(S["C"].get_actor_location() + V(-400, 0, 50), False, True)
    # cast away from the client (a line that lands on a teammate yanks them over, F4 prank)
    T.pc(0).set_control_rotation(unreal.Rotator(roll=0.0, pitch=10.0, yaw=180.0))
    tools = h.get_tools_component()
    tools.server_equip_tool_slot(3)
    tools.server_cast_fishing_line(0.5)
    T.check("fish: the host cast a line next to the client", h.get_active_fishing_bobber() is not None)


steps = [(3.0, s_setup)]
# wood, solo tree A: beat, beat, beat (+1), rushed swing
steps += [(0.0, w_hit("H", "treeA")), (0.8, w_hit("H", "treeA")), (0.8, w_beat), wait_seen(0, "RITIM x2", "rhythm x2 on the hit message")]
steps += [(0.2, w_rush), wait_seen(0, "RITIM BOZULDU", "rhythm broken, stamina lost")]
steps += [(0.2, fell("H", "treeA")), (2.2, w_logs("treeA", 3, "a tree felled alone"))]
# wood, co-op tree B: the host and the client's prisoner chop it together
steps += [(0.0, w_hit("H", "treeB")), (0.8, w_hit_later("C", "treeB")), wait_seen(1, "devrilince kutuk", "co-op bonus on the client's chop")]
steps += [(0.8, fell("H", "treeB")), (2.2, w_logs("treeB", 4, "a tree felled together")),
          wait_seen(1, "birlikte devirdiniz", "felled together (+1 log)"), wait_seen(0, "birlikte devirdiniz", "felled together (+1 log)")]
# farm: the client follows cob 0's order with its own mouse buttons
steps += [(0.0, c_go(0)), (0.6, c_start(0)), ("until", 3.0, lambda: len(client_seq()) == 4, "client got the 4-step click order"), (0.1, c_follow),
          (0.1, c_hud(lambda t: t.startswith("MISIR KOPAR: [") and t.count("SOL") + t.count("SAG") == 4))]
for n in range(4):
    steps += [(0.3, c_click(n))]
    if n == 1:
        steps += [("until", 2.0, lambda: (T.widget(1, "Txt_RadialProgressLabel") is not None and str(T.widget(1, "Txt_RadialProgressLabel").get_text()).startswith("MISIR KOPAR: - - [")), "HUD order after two clicks"),
                  (0.0, c_hud(lambda t: t.startswith("MISIR KOPAR: - - [")))]
steps += [(0.8, lambda: T.check("farm: the client's clicks in order picked cob 0: yield %d, ripe %s" % (cob(0).get_editor_property("last_harvest_yield"), cob(0).get_editor_property("has_ripe_cob")),
                                 cob(0).get_editor_property("last_harvest_yield") == 1 and not cob(0).get_editor_property("has_ripe_cob"))),
          wait_seen(1, "+1 Olgun Misir", "+1 corn")]
# farm failures: a wrong click, then running out of time
steps += [(0.3, c_go(1)), (0.6, c_start(1)), ("until", 3.0, lambda: len(client_seq()) == 4, "order for cob 1"), (0.1, c_wrong), (0.8, f_ruined(1, "a wrong click")),
          wait_seen(1, "kocan ezildi", "wrong click ruined the cob")]
steps += [(0.3, c_go(2)), (0.6, c_start(2)), ("until", 3.0, lambda: len(client_seq()) == 4, "order for cob 2"), (0.1, lambda: S.__setitem__("hay0", basket(S["C"], "Hay"))),
          (6.6, f_ruined(2, "no clicks for 6 s")), wait_seen(1, "kurudu", "ran out of time")]
# farm co-op: the host picks cob 3, then the client picks cob 4 next to it
steps += [(0.3, h_farm), (0.2, c_go(4)), (0.6, c_start(4)), ("until", 3.0, lambda: len(client_seq()) == 4, "order for cob 4"), (0.1, c_follow)]
for n in range(4):
    steps += [(0.3, c_click(n))]
steps += [(0.8, lambda: T.check("farm: picking next to the host gives one more corn: yield %d" % cob(4).get_editor_property("last_harvest_yield"), cob(4).get_editor_property("last_harvest_yield") == 2)),
          wait_seen(1, "+2 Olgun Misir koparildi", "co-op corn bonus")]
# mine
steps += [(0.3, m_solo), (0.3, m_partner), (0.5, m_coop), wait_seen(0, "x3 cevher dustu ([E] ile topla, Tas Ocaginda erit!) [CO-OP BONUSU! +1", "co-op ore bonus")]
# fish: alone first, then with the host fishing a few metres away
steps += [(0.3, lambda: move_both(fish_spot())), (0.6, f_spawn), (1.2, f_pick), (0.8, f_slap), (0.9, f_got(1, "alone")),
          wait_seen(1, "sepete girdi", "+1 fish message")]
steps += [(0.2, h_cast), (0.3, f_spawn), (1.2, f_pick), (0.8, f_slap), (0.9, f_got(2, "with the host fishing nearby")), wait_seen(1, "sepete girdi! [CO-OP BONUSU! +1", "co-op fish bonus")]
steps += [(0.5, lambda: T.log("client notices seen: %r" % S["seen"][1])), (0.0, lambda: T.log("host notices seen: %r" % S["seen"][0]))]
T.run("f5_06_work_jobs", steps)

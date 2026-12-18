# Rocket Yard - G-18: the mini-game HUD. 2 player PIE (listen server + 1 client).
# The client works a few stations and a tool job; each time the glass panel at the lower centre comes up on the
# client only (the host, standing next to it, sees nothing), with the station's title, its meters and the controls as
# key caps. Stepping back ([E] / Esc) or putting the tool away fades it out.
#   1) a station without HUD state (the G-15 test station): the fallback panel (its name, the hint as key caps)
#   2) the grill (cooking): MANGAL, a doneness meter
#   3) the rocket rig: ROKET - ..., the bolt meters
#   4) a tool job: the fishing rod being charged (no station): OLTA ...
#   5) the cell lock (the client locked up): KILIT, the feel and pick meters
#   6) visual pass: the HOST works the grill, the rig, the rod, the arm wrestle table (client on the other side) and
#      the cell lock, so the screenshots (T.shot = the host viewport) show the panel: hud_visual_*.png
# Screenshots: one per panel, from the client's view.
import os, sys, time, traceback, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}

CELL_INSIDE = V(11850, -16590, 536)      # from test_g04_cell_lock.py
CELL_DOOR_SHUT = V(12000, -16540, 556)


def guard(fn):
    def run():
        try:
            fn()
        except Exception as e:
            T.check("%s ran without an exception" % fn.__name__, False,
                    "%r | %s" % (e, traceback.format_exc().replace("\n", " | ")[-500:]))
    run.__name__ = fn.__name__
    return run


def cond(fn):
    def run():
        try:
            return bool(fn())
        except Exception:
            return False
    return run


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def srv_copy():
    me = T.pawn(1)
    name = me.player_state.get_player_name()
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    live = [a for a in found if a.get_controller() is not None]
    return (live or found)[0]


def client_ctrl():
    return srv_copy().get_controller()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def first(k, cls):
    found = T.actors(k, cls)
    return found[0] if found else None


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def station(k):
    t = tactile(k)
    return t.get_active_station() if t else None


def move_client(loc):
    unreal.RYTestLibrary.move_later(srv_copy(), loc, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), loc, 0.0)


def look(k, target):
    p = spawn(k) if k == 0 else srv_copy()
    rot = unreal.MathLibrary.find_look_at_rotation(p.get_actor_location() + V(0, 0, 64), target)
    if k == 0:
        spc(0).set_control_rotation(rot)
    else:
        client_ctrl().set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def cancel():
    later(tactile(1), "Debug_LocalInput 4", 0.0)


# ---------------------------------------------------------------- the HUD

def thud(k):
    return T.pc(k).get_tactile_hud()


def up(k):
    h = thud(k)
    return bool(h) and h.is_hud_visible() and h.get_shown_alpha() >= 0.99


def gone(k):
    h = thud(k)
    return bool(h) and not h.is_hud_visible() and h.get_shown_alpha() <= 0.0


def describe(k):
    h = thud(k)
    if not h:
        return "no HUD"
    return "visible=%s alpha=%.2f source=%r fallback=%s title=%r subtitle=%r status=%r meters=%d controls=%d" % (
        h.is_hud_visible(), h.get_shown_alpha(), h.get_shown_source(), h.is_showing_fallback(), h.get_shown_title(),
        h.get_shown_subtitle(), h.get_shown_status(), h.num_shown_meters(), h.num_shown_controls())


def panel_checks(what, title_part, min_meters, source="station", fallback=False):
    def f():
        h = thud(1)
        T.log("%s client HUD: %s" % (what, describe(1)))
        T.log("%s host HUD: %s" % (what, describe(0)))
        T.check("%s: the panel is up on the working client" % what, up(1), describe(1))
        T.check("%s: the title reads %r" % (what, title_part), title_part.upper() in h.get_shown_title().upper(), h.get_shown_title())
        T.check("%s: %d+ meter(s)" % (what, min_meters), h.num_shown_meters() >= min_meters, str(h.num_shown_meters()))
        T.check("%s: the controls show as key caps" % what, h.num_shown_controls() >= 1, str(h.num_shown_controls()))
        T.check("%s: it shows the %s (fallback %s)" % (what, source, fallback),
                h.get_shown_source() == source and h.is_showing_fallback() == fallback,
                "%s / %s" % (h.get_shown_source(), h.is_showing_fallback()))
        T.check("%s: the host next to it sees no panel" % what, not thud(0).is_hud_visible(), describe(0))
        T.shot(1, "hud_" + what.replace(" ", "_"))
    f.__name__ = "panel_" + what.replace(" ", "_")
    return f


def hidden_check(what):
    def f():
        T.check("%s: the panel faded out after the session ended" % what, gone(1), describe(1))
    f.__name__ = "hidden_" + what.replace(" ", "_")
    return f


# ---------------------------------------------------------------- 0) start

def s_start():
    T.check("both players have the mini-game HUD", thud(0) is not None and thud(1) is not None)
    T.check("nobody works anything: no panel on either machine", not thud(0).is_hud_visible() and not thud(1).is_hud_visible(),
            "%s | %s" % (describe(0), describe(1)))
    T.check("the HUD polls the state (ticks)", thud(1).get_poll_count() > 0, str(thud(1).get_poll_count()))


# ---------------------------------------------------------------- 1) fallback (test station)

def s_test_station():
    host = T.pawn(0)
    loc = host.get_actor_location() + host.get_actor_forward_vector() * 220.0
    st = unreal.RYTestLibrary.spawn_actor_for_test(T.world(0), unreal.RYTactileTestStation, loc, unreal.Rotator(0, 0, 0))
    S["test_station"] = st
    T.check("server: the test station spawned", st is not None, str(loc))
    move_client(loc + host.get_actor_right_vector() * 140.0)


def s_test_begin():
    look(1, S["test_station"].get_actor_location())
    later(S["test_station"], "Interact %s" % client_ctrl().get_path_name())


# ---------------------------------------------------------------- 2) grill

def grill(k):
    return first(k, unreal.CookingSpot)


def s_grill():
    if S.get("test_station"):
        S["test_station"].destroy_actor()
    T.check("the grill is in the map", grill(0) is not None)
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", "FishMeat")
    it.set_editor_property("display_name", "Balik Eti")
    it.set_editor_property("quantity", 2)
    srv_copy().get_stash_component().add_legal_item(it)
    g = grill(0).get_actor_location()
    move_client(g + V(110, 0, 100))
    spawn(0).set_actor_location(g + V(-110, 60, 100), False, True)


def s_grill_begin():
    look(1, grill(0).get_actor_location() + V(0, 0, 90))
    later(grill(0), "Interact %s" % client_ctrl().get_path_name())


# ---------------------------------------------------------------- 3) rocket rig

def site(k=0):
    return T.actors(k, unreal.RocketSiteBase)[0]


def s_rig():
    st = site(0)
    stages = sorted([getattr(unreal.RocketStage, n) for n in dir(unreal.RocketStage) if n.startswith("STAGE")], key=lambda e: e.value)
    st.set_editor_property("current_stage", stages[0])
    gs = G.get_game_state(T.world(0))
    owned = list(gs.get_editor_property("rocket_parts_owned"))
    owned.append("RocketFrame")
    gs.set_editor_property("rocket_parts_owned", owned)
    n = st.get_weld_bead_count()
    a, b = st.get_weld_bead_location(0), st.get_weld_bead_location(n - 1)
    d = V(b.x - a.x, b.y - a.y, 0.0)
    nrm = V(-d.y, d.x, 0.0)
    ln = max((nrm.x * nrm.x + nrm.y * nrm.y) ** 0.5, 1.0)
    m = st.get_weld_bead_location(n // 2)
    S["rig_mid"] = m
    move_client(V(m.x + nrm.x / ln * 130.0, m.y + nrm.y / ln * 130.0, st.get_actor_location().z + 100.0))
    spawn(0).set_actor_location(st.get_actor_location() + st.get_actor_forward_vector() * 170.0 + V(0, 0, 100), False, True)


def s_rig_begin():
    look(1, S["rig_mid"])
    later(site(0), "Interact %s" % client_ctrl().get_path_name())


# ---------------------------------------------------------------- 4) tool job (fishing rod charge)

def s_rod():
    move_client(spawn(0).get_actor_location() + V(300, 0, 0))
    later(T.pawn(1).get_tools_component(), "Server_EquipToolSlot 3")


def s_rod_charge():
    unreal.RYTestLibrary.press_primary_use_later(T.pawn(1), True)


def tool_up():
    h = thud(1)
    return up(1) and h.get_shown_source() == "tool"


def s_rod_away():
    unreal.RYTestLibrary.press_primary_use_later(T.pawn(1), False)
    later(T.pawn(1).get_tools_component(), "Server_EquipToolSlot 0", 0.3)


# ---------------------------------------------------------------- 5) cell lock

def cell(k):
    return first(k, unreal.SolitaryCell)


def s_lock_up():
    T.check("the solitary cell is in the map", cell(0) is not None)
    later(T.gm(), "SendToSolitary %s" % srv_copy().get_path_name())


def s_cell_stand():
    move_client(CELL_INSIDE)


def s_cell_begin():
    look(1, CELL_DOOR_SHUT)
    later(cell(0), "Interact %s" % client_ctrl().get_path_name())


# ---------------------------------------------------------------- 6) visual pass: the HOST works (T.shot sees player 0)

def host_cancel():
    later(tactile(0), "Debug_LocalInput 4", 0.0)


def host_look(target):
    rot = unreal.MathLibrary.find_look_at_rotation(spawn(0).get_actor_location() + V(0, 0, 64), target)
    spc(0).set_control_rotation(rot)


def soft_until(label, fn, secs):
    """Waits for fn up to secs; on timeout logs a skip instead of failing (the visual pass is for screenshots)"""
    def run():
        t0 = S.setdefault("soft_" + label, time.time())
        try:
            if fn():
                return True
        except Exception:
            pass
        if time.time() - t0 > secs:
            S["skip_" + label] = True
            T.log("visual pass: '%s' skipped (not met in %.0f s): %s" % (label, secs, describe(0)))
            return True
        return False
    return ("until", secs + 3.0, run, label)


def vshot(label, name):
    def f():
        T.log("visual %s host HUD: %s" % (name, describe(0)))
        if not S.get("skip_" + label):
            T.shot(0, "hud_visual_" + name)
    f.__name__ = "vshot_" + name
    return f


def v_grill():
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", "FishMeat")
    it.set_editor_property("display_name", "Balik Eti")
    it.set_editor_property("quantity", 2)
    spawn(0).get_stash_component().add_legal_item(it)
    g = grill(0).get_actor_location()
    move_client(g + V(-200, 300, 100))
    spawn(0).set_actor_location(g + V(110, 0, 100), False, True)


def v_grill_begin():
    host_look(grill(0).get_actor_location() + V(0, 0, 90))
    later(grill(0), "Interact %s" % spc(0).get_path_name())


def v_rig():
    st = site(0)
    m = S["rig_mid"]
    n = st.get_weld_bead_count()
    a, b = st.get_weld_bead_location(0), st.get_weld_bead_location(n - 1)
    nrm = V(-(b.y - a.y), b.x - a.x, 0.0)
    ln = max((nrm.x * nrm.x + nrm.y * nrm.y) ** 0.5, 1.0)
    spawn(0).set_actor_location(V(m.x + nrm.x / ln * 130.0, m.y + nrm.y / ln * 130.0, st.get_actor_location().z + 100.0), False, True)
    move_client(st.get_actor_location() + st.get_actor_forward_vector() * 260.0 + V(0, 0, 100))


def v_rig_begin():
    host_look(S["rig_mid"])
    later(site(0), "Interact %s" % spc(0).get_path_name())


def v_rod():
    spawn(0).set_actor_location(spawn(0).get_actor_location() + V(0, 300, 0), False, True)
    later(T.pawn(0).get_tools_component(), "Server_EquipToolSlot 3")


def v_rod_charge():
    unreal.RYTestLibrary.press_primary_use_later(T.pawn(0), True)


def v_rod_away():
    unreal.RYTestLibrary.press_primary_use_later(T.pawn(0), False)
    later(T.pawn(0).get_tools_component(), "Server_EquipToolSlot 0", 0.3)


def table():
    found = T.actors(0, unreal.ArmWrestleTable)
    return found[0] if found else None


def v_arm():
    t = table()
    if t is None:
        S["skip_arm wrestle up"] = True
        T.log("visual pass: no arm wrestle table")
        return
    for k, sign in ((0, -1), (1, 1)):
        p = spawn(k)
        p.get_stash_component().add_personal_coins(200)
        p.set_actor_location(t.get_actor_location() + t.get_actor_forward_vector() * (sign * 190) + V(0, 0, 100), False, True)
    t.interact(spc(0))


def v_arm_join():
    if table() is not None:
        table().interact(spc(1))


def v_arm_end():
    host_cancel()
    later(tactile(1), "Debug_LocalInput 4", 0.1)


def client_released():
    return not srv_copy().get_stash_component().get_editor_property("is_in_solitary_cell")


def v_lock():
    """The host goes in only once the client's sentence is over (everyone in the cell at once loses the match)"""
    if S.get("skip_client released"):
        S["skip_lock up"] = True
        T.log("visual pass: the client is still in the cell, the host lock shot is skipped")
        return
    move_client(spawn(0).get_actor_location())
    later(T.gm(), "SendToSolitary %s" % spawn(0).get_path_name(), 0.5)


def v_lock_stand():
    spawn(0).set_actor_location(CELL_INSIDE + V(40, -30, 0), False, True)


def v_lock_begin():
    host_look(CELL_DOOR_SHUT)
    later(cell(0), "Interact %s" % spc(0).get_path_name())


def host_gone():
    return gone(0)


VISUAL = [
    (0.5, guard(v_grill)), (1.0, guard(v_grill_begin)),
    soft_until("grill up", lambda: up(0) and station(0) == grill(0), 4.0),
    (1.0, guard(vshot("grill up", "grill"))), (0.4, guard(host_cancel)), soft_until("grill gone", host_gone, 4.0),
    (0.5, guard(v_rig)), (1.0, guard(v_rig_begin)),
    soft_until("rig up", lambda: up(0) and station(0) == site(0), 4.0),
    (1.0, guard(vshot("rig up", "rocket_rig"))), (0.4, guard(host_cancel)), soft_until("rig gone", host_gone, 4.0),
    (0.5, guard(v_rod)), (1.0, guard(v_rod_charge)),
    soft_until("rod up", lambda: up(0) and thud(0).get_shown_source() == "tool", 4.0),
    (1.0, guard(vshot("rod up", "fishing_rod"))), (0.2, guard(v_rod_away)), soft_until("rod gone", host_gone, 5.0),
    (0.5, guard(v_arm)), (1.2, guard(v_arm_join)),
    soft_until("arm wrestle up", lambda: up(0) and table() is not None and table().is_fight_on(), 5.0),
    (1.0, guard(vshot("arm wrestle up", "arm_wrestle"))), (0.3, guard(v_arm_end)), soft_until("arm wrestle gone", host_gone, 5.0),
]

VISUAL_LOCK = [
    soft_until("client released", client_released, 70.0),
    (0.5, guard(v_lock)), (1.5, guard(v_lock_stand)), (1.0, guard(v_lock_begin)),
    soft_until("lock up", lambda: up(0) and station(0) == cell(0), 4.0),
    (1.0, guard(vshot("lock up", "cell_lock"))), (0.4, guard(host_cancel)), soft_until("lock gone", host_gone, 4.0),
]

steps = [
    (2.0, guard(s_start)),
    # 1) fallback
    (0.5, guard(s_test_station)), (1.2, guard(s_test_begin)),
    ("until", 4.0, cond(lambda: up(1)), "test station panel up"),
    (0.6, guard(panel_checks("test station", "TACTILE TEST", 0, fallback=True))),
    (0.3, guard(cancel)),
    ("until", 4.0, cond(lambda: gone(1)), "test station panel gone"), (0.0, guard(hidden_check("test station"))),
    # 2) grill
    (0.5, guard(s_grill)), (1.2, guard(s_grill_begin)),
    ("until", 4.0, cond(lambda: up(1) and station(1) == grill(1)), "grill panel up"),
    (1.0, guard(panel_checks("grill", "MANGAL", 1))),
    (0.3, guard(cancel)),
    ("until", 4.0, cond(lambda: gone(1)), "grill panel gone"), (0.0, guard(hidden_check("grill"))),
    # 3) rocket rig
    (0.5, guard(s_rig)), (1.2, guard(s_rig_begin)),
    ("until", 4.0, cond(lambda: up(1) and station(1) == site(1)), "rig panel up"),
    (0.8, guard(panel_checks("rocket rig", "ROKET", 1))),
    (0.3, guard(cancel)),
    ("until", 4.0, cond(lambda: gone(1)), "rig panel gone"), (0.0, guard(hidden_check("rocket rig"))),
    # 4) tool job
    (0.5, guard(s_rod)), (1.0, guard(s_rod_charge)),
    ("until", 4.0, cond(tool_up), "rod panel up"),
    (0.4, guard(panel_checks("fishing rod", "OLTA", 0, source="tool"))),
    (0.3, guard(s_rod_away)),
    ("until", 5.0, cond(lambda: gone(1)), "rod panel gone"), (0.0, guard(hidden_check("fishing rod"))),
    # 6a) visual pass, host works (before the client is locked up: the arm wrestle needs it free)
] + VISUAL + [
    # 5) cell lock
    (0.5, guard(s_lock_up)), (1.5, guard(s_cell_stand)), (1.0, guard(s_cell_begin)),
    ("until", 4.0, cond(lambda: up(1) and station(1) == cell(1)), "lock panel up"),
    (0.8, guard(panel_checks("cell lock", "KILIT", 1))),
    (0.3, guard(cancel)),
    ("until", 4.0, cond(lambda: gone(1)), "lock panel gone"), (0.0, guard(hidden_check("cell lock"))),
] + VISUAL_LOCK + [
]

T.run("g18_tactile_hud", steps)

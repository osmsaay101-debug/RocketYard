# G-104 - the F10 menu belongs to every player, not only the host.
#   The guest opens it and clicks its buttons: the clicks go over the network (CallLater), the server gives the result to
#   the guest's own prisoner and the host's stays as he was. Requests one after another are thinned out, and the K2_*
#   console commands stay with the host (F1-07). The rocket button: test_g16_admin_rocket.
import os, re, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
MODE = unreal.AdminGameMode
S = {"climb": False}
# the clicks in the order the panel ties its buttons (WBP_AdminPanel.cpp, NativeConstruct)
CLICKS = ["mode0", "mode1", "mode2"] + ["cheat%d" % i for i in range(6)] + ["action%d" % i for i in range(6)] + ["close"]


def panel(k):
    w = T.pc(k).get_top_window()
    return w if w and w.get_class().get_name().startswith("WBP_AdminPanel") else None


def srv(k):
    """Player k's prisoner on the server."""
    return G.get_player_controller(T.world(0), k).get_controlled_pawn()


def host_at_guest():
    return next((a for a in T.actors(1, unreal.CH_Prisoner) if a != T.pawn(1)), None)


def coins(k):
    return srv(k).get_stash_component().get_editor_property("personal_black_market_coins")


def click(what):
    """The guest clicks a button of his menu, outside the script guard: what it asks goes to the server."""
    p = panel(1)
    if not p:
        T.check("click %s" % what, False, "the guest has no menu open")
        return
    key = p.get_path_name() + "."
    mine = [x for x in unreal.ObjectIterator(unreal.AdminPanelClick) if x.get_path_name().startswith(key)]
    mine.sort(key=lambda x: int(re.search(r"(\d+)$", x.get_name()).group(1)))
    if len(mine) != len(CLICKS):
        T.check("the menu has %d buttons" % len(CLICKS), False, str(len(mine)))
        return
    unreal.RYTestLibrary.call_later(mine[CLICKS.index(what)], "HandleClicked", 0.0)


def flying(p):
    return p.get_component_by_class(unreal.CharacterMovementComponent).get_editor_property("movement_mode") == unreal.MovementMode.MOVE_FLYING


def label(name):
    b = T.widget(1, name, panel(1))
    c = b.get_child_at(0) if b else None
    return str(c.get_text()) if isinstance(c, unreal.TextBlock) else None


def frozen(k):
    return T.gs(k).get_editor_property("phase_timer_frozen")


def phase(k):
    return T.ename(T.gs(k).get_editor_property("current_phase"))


def modes():
    return [T.ename(p.get_admin_game_mode()) for p in (srv(1), T.pawn(1), srv(0), host_at_guest())]


def toggle():
    T.pc(1).toggle_admin_panel()


def c_open():
    T.check("F10 opens the menu for the guest", panel(1) is not None)
    T.check("the host's screen has no menu opened by it", panel(0) is None)
    T.shot(1, "guest_menu")
    S["home"] = srv(1).get_actor_location()
    click("mode1")


def c_creative():
    T.check("creative: the guest on the server and on his own screen, the host stays normal", modes() == ["CREATIVE", "CREATIVE", "NORMAL", "NORMAL"], str(modes()))
    T.check("creative: he flies on both sides", flying(srv(1)) and flying(T.pawn(1)))
    toggle()
    unreal.RYTestLibrary.move_later(srv(1), S["home"] + unreal.Vector(0.0, 0.0, 3000.0), 0.0)


def s_climb():
    S["z0"] = T.pawn(1).get_actor_location().z
    S["climb"] = True


def c_climb():
    S["climb"] = False
    me, there = T.pawn(1).get_actor_location(), srv(1).get_actor_location()
    T.check("creative: he climbs by himself", me.z - S["z0"] > 300.0, "%.0f cm" % (me.z - S["z0"]))
    T.check("creative: the server has him at the same place", (me - there).length() < 150.0, "%.0f cm apart" % (me - there).length())
    unreal.RYTestLibrary.move_later(srv(1), S["home"], 0.0)
    toggle()


def c_spectator():
    T.check("spectator: on both sides, only the guest", modes() == ["SPECTATOR", "SPECTATOR", "NORMAL", "NORMAL"], str(modes()))
    T.check("spectator: the others do not see him", srv(1).get_editor_property("hidden"))
    click("mode0")


def c_normal():
    T.check("normal again: he is seen and does not fly", modes()[:2] == ["NORMAL", "NORMAL"] and not srv(1).get_editor_property("hidden")
            and not flying(srv(1)) and not flying(T.pawn(1)), str(modes()))
    click("cheat0")


def c_items():
    has = [p.get_stash_component().has_infinite_items() for p in (srv(1), T.pawn(1), srv(0))]
    T.check("cheat: every item without end for the guest, not for the host", has == [True, True, False], str(has))
    T.check("cheat: the button says so on his screen", label("Btn_Cheat0") == "TUM ESYALAR SINIRSIZ: ACIK", repr(label("Btn_Cheat0")))
    click("cheat0")
    S["coins"] = [coins(0), coins(1)]


def s_cash():
    T.check("cheat: off again", not srv(1).get_stash_component().has_infinite_items())
    click("action2")


def c_cash():
    now = [coins(0), coins(1)]
    T.check("money: 500 to the guest, nothing to the host", now == [S["coins"][0], S["coins"][1] + 500], "%s -> %s" % (S["coins"], now))
    S["frozen"] = frozen(0)
    click("action4")


def c_freeze():
    T.check("time: the guest stops the clock for everyone", not S["frozen"] and frozen(0) and frozen(1))
    T.check("time: his button offers to start it", label("Btn_Action4") == "ZAMANI BASLAT", repr(label("Btn_Action4")))
    click("action4")


def c_unfreeze():
    T.check("time: and starts it again", not frozen(0) and not frozen(1) and label("Btn_Action4") == "ZAMANI DURDUR", repr(label("Btn_Action4")))
    S["coins"] = [coins(0), coins(1)]
    for _ in range(20):
        unreal.RYTestLibrary.call_later(T.pc(1), "Server_AdminAction GiveCash", 0.0)


def c_spam():
    got = coins(1) - S["coins"][1]
    T.check("20 requests at once: the server takes the first and drops the rest", 500 <= got <= 1000, "%d coins" % got)
    S["phase"] = phase(0)
    unreal.RYTestLibrary.call_later(T.pc(1), "Server_DebugAdvancePhase", 0.0)


def c_debug():
    T.check("the console's phase command is still refused from the guest (F1-07)", phase(0) == S["phase"], "%s -> %s" % (S["phase"], phase(0)))
    click("action3")


def c_phase():
    T.check("next phase: the guest's button works for everyone", phase(0) != S["phase"] and phase(1) == phase(0), "%s -> %s / %s" % (S["phase"], phase(0), phase(1)))
    if panel(1):
        click("close")


def c_closed():
    T.check("the menu closes", panel(1) is None)


def per_tick(dt):
    if S["climb"]:
        T.pawn(1).add_movement_input(unreal.Vector(0.0, 0.0, 1.0), 1.0, True)


unreal.register_slate_post_tick_callback(per_tick)
T.run("g104_menu_everyone", [(3.0, toggle), (1.5, c_open), (1.0, c_creative), (1.0, s_climb), (1.5, c_climb),
                             (1.0, lambda: click("mode2")), (1.0, c_spectator), (1.5, c_normal), (1.0, c_items), (1.0, s_cash),
                             (1.0, c_cash), (1.0, c_freeze), (1.0, c_unfreeze), (1.5, c_spam), (1.0, c_debug), (1.0, c_phase), (1.0, c_closed)])

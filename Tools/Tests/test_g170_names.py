# G-170 - the preparation before the first day, and the names over the other players' heads.
#   The waiting is forced on (ry.PreGame 1; without it a test starts at once): the clock, the guard ship, the bridge and the quota
#   stand still until the host starts, and both sides see who is ready. Then the guest's name on the host's screen (and the other
#   way round): near, between, too far, behind a wall, and the sound wave while he speaks.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

unreal.SystemLibrary.execute_console_command(None, "ry.PreGame 1")
G, V, TL = unreal.GameplayStatics, unreal.Vector, unreal.RYTestLibrary
AISLE = 12690.0                                                                     # the passage between the cells runs along Y here
HOST, NEAR, BETWEEN, FAR = (V(AISLE, y, 560.0) for y in (-16750.0, -17150.0, -18050.0, -18250.0))
YARD = V(13390.0, -17000.0, 560.0)                                                  # outside the cell block, nearer than BETWEEN
S = {}


def window(k):
    w = T.pc(k).get_top_window()
    return w if isinstance(w, unreal.WBP_PreGame) else None


def hint(k):
    for w in unreal.ObjectIterator(unreal.WBP_PreGameHint):
        try:
            if w.is_in_viewport() and w.get_world() == T.world(k):
                return T.text(k, "Txt_PreGameHint", w) if T.widget(k, "Txt_PreGameHint", w).get_render_opacity() > 0.5 else ""
        except Exception:
            pass
    return None


def waiting():
    return [T.gs(k).is_pre_game() for k in (0, 1)]


def clock():
    return [T.gs(k).get_phase_time_remaining() for k in (0, 1)]


def states(k):
    """What player k's window says about the two of them"""
    return [T.text(k, "PreGame%d_State" % i, window(k)) for i in (0, 1)]


def ship():
    return T.ename(T.actors(0, unreal.GuardShipBase)[0].voyage.get_voyage_state())


def gate_shut():
    return [T.actors(k, unreal.DormBridgeGate)[0].get_editor_property("is_locked") for k in (0, 1)]


def wood():
    return T.gm().get_remaining_quota("Wood")


def srv(k):
    return G.get_player_controller(T.world(0), k).get_controlled_pawn()


def other(k):
    return next((a for a in T.actors(k, unreal.CH_Prisoner) if a != T.pawn(k)), None)


def alphas():
    """The other one's name on the host's and on the guest's screen"""
    return [round(T.pc(k).get_name_tags().get_name_alpha(other(k)), 2) for k in (0, 1)]


def c_waits():
    T.check("both sides wait", waiting() == [True, True], str(waiting()))
    T.check("both have the window", window(0) is not None and window(1) is not None)
    T.check("the clock's label says so", [T.text(k, "Txt_PhaseName") for k in (0, 1)] == ["HAZIRLIK"] * 2, str([T.text(k, "Txt_PhaseName") for k in (0, 1)]))
    T.check("only the host has the start button", T.shown(0, "Btn_PreGameStart", window(0)) and T.widget(1, "Btn_PreGameStart", window(1)).get_parent().get_visibility() == unreal.SlateVisibility.COLLAPSED)
    T.check("the guard ship, the bridge and the quota wait too", ship() == "AWAY" and gate_shut() == [True, True] and wood() == 0, "%s %s %s" % (ship(), gate_shut(), wood()))
    S["clock"] = clock()


def c_still():
    now = clock()
    T.check("the clock stands still on both sides", now == S["clock"], "%s -> %s" % (S["clock"], now))
    TL.press_key_on(window(1), "Enter")                                             # the same as his button


def c_ready():
    T.check("the guest is ready: both windows say so", states(0) == ["BEKLİYOR", "HAZIR"] and states(1) == ["BEKLİYOR", "HAZIR"], "%s / %s" % (states(0), states(1)))
    T.check("one is not enough", waiting() == [True, True])
    T.shot(0, "preparation")


def c_walk():
    TL.press_key_on(window(1), "Escape")


def c_hint():
    T.check("the guest walks about, a line says how to come back", window(1) is None and hint(1) == "[Enter] Hazırlık  •  1/2 hazır", repr(hint(1)))
    T.check("the host's window is open: no line there", hint(0) == "", repr(hint(0)))
    T.pc(1).toggle_pre_game()
    T.check("[Enter] brings the window back", window(1) is not None)
    TL.click_later(T.widget(0, "Btn_PreGameStart", window(0)))


def c_started():
    T.check("the host starts: over on both sides", waiting() == [False, False], str(waiting()))
    T.check("no window and no line is left", [window(0), window(1), hint(0), hint(1)] == [None] * 4)
    T.check("it is day", [T.text(k, "Txt_PhaseName") for k in (0, 1)] == ["GÜNDÜZ"] * 2)
    T.check("the ship comes, the bridge is open, the quota counts", ship() != "AWAY" and gate_shut() == [False, False] and wood() > 0, "%s %s %s" % (ship(), gate_shut(), wood()))
    S["clock"] = clock()
    T.pc(0).set_control_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=-90.0))
    TL.move_later(srv(0), HOST, 0.0)
    TL.move_later(srv(1), NEAR, 0.0)


def c_place():
    """The row really stands over his head on the host's screen; the alpha alone does not show that"""
    row = T.widget(0, "NameTag0_Row", T.pc(0).get_name_tags())
    head = T.pc(0).project_world_location_to_screen(other(0).mesh.get_socket_transform("Head").translation, True)
    spot, k = row.get_editor_property("render_transform").translation, unreal.WidgetLayoutLibrary.get_viewport_scale(T.world(0))
    aside, over = abs(spot.x * k - head.x), (head.y - spot.y * k) * 800.0 / T.pc(0).get_viewport_size()[0]          # 4 m away: 800 cm across
    T.check("the name stands over his head", aside < 6.0 and 45.0 < over < 95.0, "%.0f px aside, about %.0f cm over the neck" % (aside, over))


def c_near():
    now = clock()
    T.check("the clock runs on both sides", all(a - b > 1.0 for a, b in zip(S["clock"], now)), "%s -> %s" % (S["clock"], now))
    T.check("4 m: the name is there on both screens", min(alphas()) > 0.95, str(alphas()))
    T.check("nobody has his own name", T.pc(0).get_name_tags().get_name_alpha(T.pawn(0)) == 0.0)
    T.check("he is silent: no sound wave", not T.pc(0).get_name_tags().shows_speaking(other(0)))
    TL.speak_for_test(other(0), 2.0)


def c_speaks():
    T.check("he speaks: the sound wave is lit", T.pc(0).get_name_tags().shows_speaking(other(0)))
    T.shot(0, "name_speaking")


def c_silent():
    T.check("he is silent again: it goes out", not T.pc(0).get_name_tags().shows_speaking(other(0)))
    TL.move_later(srv(1), BETWEEN, 0.0)


def c_between():
    T.check("13 m: part of it", 0.15 < alphas()[0] < 0.85, str(alphas()))
    TL.move_later(srv(1), FAR, 0.0)


def c_far():
    T.check("15 m: gone on both screens", max(alphas()) == 0.0, str(alphas()))
    TL.move_later(srv(1), YARD, 0.0)


def c_wall():
    d = (other(0).get_actor_location() - T.pawn(0).get_actor_location()).length()
    T.check("behind the wall, %.0f cm away: gone on both screens" % d, d < 1100.0 and max(alphas()) == 0.0, str(alphas()))
    TL.move_later(srv(1), NEAR, 0.0)


def c_back():
    T.check("in sight again: there again", min(alphas()) > 0.95, str(alphas()))


T.run("g170_names", [("until", 20.0, lambda: window(0) and window(1), "both windows open"), (1.0, c_waits), (3.0, c_still), (1.0, c_ready), (1.0, c_walk),
                     (0.5, c_hint), (1.5, c_started), (2.0, c_near), (0.3, c_place), (0.5, c_speaks), (3.0, c_silent), (1.5, c_between), (1.5, c_far), (1.5, c_wall),
                     (1.5, c_back)], tools=False)

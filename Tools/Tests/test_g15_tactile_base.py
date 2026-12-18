# G-15 - The shared tactile base: a station worked with the hands in the world.
#   1) a test station spawned on the server shows on the client
#   2) client [E] on it through the real server path -> a session: the server and the client's world both see it,
#      walking is switched off on the client, a held prop shows in front of the client's camera
#   3) client left button down / up through the client path (RPC) -> the server counts the press and the release and
#      measures the hold; every machine bursts the code fallback FX (sparks / dust / steam / flash / sound) without art
#   4) presses closer than the server's minimum interval are dropped (a release never is)
#   5) [Esc]/[E] (Cancel) ends the session as "Cancelled"; walking is on again, the prop is hidden
#   6) walking away (moved 12 m off) ends the session as "TooFar" by the server's own measure
#   7) [E] from 12 m away starts no session; the host can work at a station too (listen-server path)
import os, sys, traceback, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector
G = unreal.GameplayStatics
END_CANCELLED, END_TOO_FAR = 1, 2


def guard(fn):
    def run():
        try:
            fn()
        except Exception as e:
            T.check("%s ran without an exception" % fn.__name__, False,
                    "%r | %s" % (e, traceback.format_exc().replace("\n", " | ")[-400:]))
    run.__name__ = fn.__name__
    return run


def cond(fn):
    def run():
        try:
            return bool(fn())
        except Exception:
            return False
    return run


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    live = [a for a in found if a.get_controller() is not None]
    return (live or found or [None])[0]


def client_ctrl():
    c = server_copy_of_client()
    return (c.get_controller() if c else None) or G.get_player_controller(T.world(0), 1)


def move_client(loc):
    unreal.RYTestLibrary.move_later(server_copy_of_client(), loc, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), loc, 0.0)


def interact(target, controller, delay=0.0):
    unreal.RYTestLibrary.call_later(target, "Interact %s" % controller.get_path_name(), delay)


def station(k):
    a = T.actors(k, unreal.RYTactileTestStation)
    return a[0] if a else None


def tactile(p):
    return p.get_tactile_component() if p else None


ACTIONS = {"Press": 0, "Release": 1, "AltPress": 2, "AltRelease": 3, "Cancel": 4}


def client_input(action, delay=0.0):
    """The client's own path: Debug_LocalInput runs LocalHandleInput on the client, which sends the RPC."""
    unreal.RYTestLibrary.call_later(tactile(T.pawn(1)), "Debug_LocalInput %d" % ACTIONS[action], delay)


def sp(name):
    return station(0).get_editor_property(name)


# ------------------------------------------------------------------ 1) spawn

def s_spawn():
    host = T.pawn(0)
    loc = host.get_actor_location() + host.get_actor_forward_vector() * 220.0
    S["station_loc"] = loc
    st = unreal.RYTestLibrary.spawn_actor_for_test(T.world(0), unreal.RYTactileTestStation, loc, unreal.Rotator(0, 0, 0))
    T.check("server: the test station spawned", st is not None, str(loc))
    move_client(loc + host.get_actor_right_vector() * 140.0)


def c_spawned():
    T.check("client: the station shows in the client's world", station(1) is not None, "")


# ------------------------------------------------------------------ 2) session

def s_begin():
    interact(station(0), client_ctrl())


def server_session():
    t = tactile(server_copy_of_client())
    return t and t.get_active_station() == station(0)


def client_session():
    t = tactile(T.pawn(1))
    return t and t.get_active_station() == station(1)


def c_begin():
    T.check("server: [E] on the station -> the client works at it", server_session(), "")
    T.check("client: the client's own world sees the session", client_session(), "")
    pc = T.pc(1)
    T.check("client: walking is switched off while working", pc.is_move_input_ignored(), "")
    T.check("client: the station's local begin ran once in the client's world", station(1).get_editor_property("local_begins") == 1,
            str(station(1).get_editor_property("local_begins")))
    S["bursts_before"] = len(T.actors(1, unreal.RYCosmeticBurst))
    t = tactile(T.pawn(1))
    T.check("client: the station's prop is in the hands and the tool is put away", t.is_holding_prop() if hasattr(t, "is_holding_prop") else False, "")
    T.shot(1, "tactile_session")


# ------------------------------------------------------------------ 3) press / release

def s_press():
    client_input("Press")


def s_release():
    client_input("Release")


def c_pressed():
    T.check("server: the press arrived through the client's RPC", sp("server_presses") == 1, str(sp("server_presses")))
    T.check("server: the release arrived too", sp("server_releases") == 1, str(sp("server_releases")))
    hold = sp("last_hold_seconds")
    T.check("server: the server measured the hold on its own clock (~0.6 s)", 0.35 <= hold <= 1.2, "%.2f s" % hold)
    T.check("server: the aim was measured from the server's view of the client", sp("last_aim_distance") >= 0.0,
            "%.0f cm from the target" % sp("last_aim_distance"))
    T.check("client: the press burst counted on the client", station(1).get_editor_property("rep_presses") == 1,
            str(station(1).get_editor_property("rep_presses")))


def c_fx():
    n = len(T.actors(1, unreal.RYCosmeticBurst)) + len(T.actors(1, unreal.RYLightFlash))
    T.check("client: the fallback FX spawned without art (bursts / flash)", n > 0, "%d fx actors" % n)
    T.check("server: the host's world shows the FX too", len(T.actors(0, unreal.RYCosmeticBurst)) > 0, "")


# ------------------------------------------------------------------ 4) rate

def s_spam():
    S["presses_before_spam"] = sp("server_presses")
    S["dropped_before"] = tactile(server_copy_of_client()).get_editor_property("dropped_inputs")
    for a in ("Press", "Release", "Press", "Release", "Press", "Release"):
        client_input(a)


def c_spam():
    got = sp("server_presses") - S["presses_before_spam"]
    dropped = tactile(server_copy_of_client()).get_editor_property("dropped_inputs") - S["dropped_before"]
    T.check("server: presses in the same frame are dropped (fewer than 3 counted)", got < 3, "%d counted, %d dropped" % (got, dropped))
    T.check("server: the dropped inputs are counted", dropped >= 1, str(dropped))
    T.check("server: no button is left held after the spam (releases always count)",
            not tactile(server_copy_of_client()).is_primary_held(), "")


# ------------------------------------------------------------------ 5) cancel

def s_cancel():
    client_input("Cancel")


def c_cancel():
    T.check("server: Cancel ended the session", not server_session(), "")
    T.check("server: the station heard 'Cancelled'", sp("last_end_reason") == END_CANCELLED, str(sp("last_end_reason")))
    T.check("client: walking is on again", not T.pc(1).is_move_input_ignored(), "")
    T.check("client: the local end ran", station(1).get_editor_property("local_ends") == 1, str(station(1).get_editor_property("local_ends")))


# ------------------------------------------------------------------ 6) too far

def s_begin_again():
    interact(station(0), client_ctrl())


def s_walk_off():
    move_client(S["station_loc"] + V(1200, 0, 0))


def c_too_far():
    T.check("server: walking 12 m off ended the session", not server_session(), "")
    T.check("server: the station heard 'TooFar'", sp("last_end_reason") == END_TOO_FAR, str(sp("last_end_reason")))


# ------------------------------------------------------------------ 7) from afar, and the host

def s_far_interact():
    S["ends_before_far"] = sp("server_ends")
    interact(station(0), client_ctrl())


def c_far():
    T.check("server: [E] from 12 m away starts no session", not server_session(), "")


def s_host_begin():
    interact(station(0), T.pc(0))


def s_host_press():
    unreal.RYTestLibrary.call_later(tactile(T.pawn(0)), "Debug_LocalInput 0", 0.0)
    unreal.RYTestLibrary.call_later(tactile(T.pawn(0)), "Debug_LocalInput 1", 0.3)


def c_host():
    t = tactile(T.pawn(0))
    T.check("server: the host works at the station too", t.get_active_station() == station(0), "")
    T.check("server: the host's press counted", sp("server_presses") >= S["presses_before_spam"] + 2, str(sp("server_presses")))
    T.check("server: the host holds the station's prop, tool put away", t.is_holding_prop(), "")
    T.shot(0, "host_session")
    unreal.RYTestLibrary.call_later(t, "Debug_LocalInput 4", 0.0)


steps = [
    (1.0, guard(s_spawn)),
    ("until", 4.0, cond(lambda: station(1) is not None), "station on the client"),
    (0.5, guard(c_spawned)),
    (0.2, guard(s_begin)),
    ("until", 3.0, cond(client_session), "session on the client"),
    (0.3, guard(c_begin)),
    (0.2, guard(s_press)),
    (0.6, guard(s_release)),
    (0.6, guard(c_pressed)),
    (0.0, guard(c_fx)),
    (0.5, guard(s_spam)),
    (0.6, guard(c_spam)),
    (0.3, guard(s_cancel)),
    ("until", 3.0, cond(lambda: not client_session()), "session ended on the client"),
    (0.3, guard(c_cancel)),
    (1.0, guard(s_begin_again)),
    ("until", 3.0, cond(server_session), "second session"),
    (0.3, guard(s_walk_off)),
    ("until", 3.0, cond(lambda: not server_session()), "too far ended it"),
    (0.3, guard(c_too_far)),
    (0.5, guard(s_far_interact)),
    (0.8, guard(c_far)),
    (0.3, guard(s_host_begin)),
    (0.5, guard(s_host_press)),
    (1.0, guard(c_host)),
    (0.5, lambda: None),
]

T.run("g15_tactile_base", steps)

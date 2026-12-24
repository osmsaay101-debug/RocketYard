# Rocket Yard - G-22: the cell lock is picked on a 2D task screen. 2 player PIE (listen server + 1 client).
# - The client is locked up and presses [E]: the lock screen opens on the client only; the server runs its own copy.
# - Pushing a pin three times without tension breaks the pick: the server says "failed", the host hears the snap, the
#   client stays in the cell, the result card closes with Tamam and the lock is free again.
# - Leaving early ([E] / Esc) closes the screen, sets nothing and keeps the client in the cell.
# - The bot picks the lock on the client: the server agrees (5 pins), the door opens early, +10 suspicion, the host hears
#   the pins, and the client watches the lock turn and reads the card.
# - The host is locked up and picks once too, for the pictures.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}
DOOR_SHUT = V(12000, -16840, 556)
INSIDE = V(11850, -16890, 536)
OUTSIDE = V(12135, -16840, 540)
PIN_X = [240 + i * 78 for i in range(5)]
LOCKPICK = "1"  # ERYTask::LockPick


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def cell(k):
    found = T.actors(k, unreal.SolitaryCell)
    return found[0] if found else None


def count(k, name):
    return cell(k).get_editor_property(name)


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def srv_tactile(k):
    return spawn(k).get_tactile_component()


def screen(k):
    t = tactile(k)
    return t.get_task_screen() if t else None


def state(k):
    """[game, step, outcome, grade, result card up] of k's own screen"""
    s = screen(k)
    return str(s.debug_get_state()).split() if s else []


def has_card(k):
    st = state(k)
    return len(st) > 4 and st[4] == "1"


def in_cell(k):
    return spawn(k).get_stash_component().get_editor_property("is_in_solitary_cell")


def suspicion(k):
    return spawn(k).get_stash_component().get_editor_property("suspicion_level")


def stand(k, at, look):
    spawn(k).set_actor_location(at, False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 64), look)
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def interact(k):
    later(cell(0), "Interact %s" % spc(k).get_path_name())


def lock_up(k):
    later(T.gm(), "SendToSolitary %s" % spawn(k).get_path_name())


def remember():
    S["n"] = {(k, p): count(k, p) for k in (0, 1)
              for p in ("pin_click_sounds_played", "pick_break_sounds_played", "pin_strikes", "picks_broken")}


def more(k, name):
    return count(k, name) - S["n"][(k, name)]


def mouse(k, kind, x=0.0, y=470.0, button=0):
    screen(k).debug_mouse(kind, x, y, button)


def free(k):
    return srv_tactile(k).get_active_station() is None and tactile(k).get_active_station() is None


# ------------------------------------------------------------------ the client

def s_start():
    T.check("the cell is on both machines", cell(0) is not None and cell(1) is not None)
    lock_up(1)


def s_stand():
    stand(1, INSIDE, DOOR_SHUT)
    stand(0, OUTSIDE, DOOR_SHUT)


def s_begin():
    T.check("the client is in the cell", in_cell(1))
    remember()
    interact(1)


def c_open():
    T.check("[E]: the lock screen is open on the client", bool(state(1)) and state(1)[0] == LOCKPICK, "%s" % state(1))
    T.check("the host has no screen", screen(0) is None)
    st = str(srv_tactile(1).debug_server_task_state()).split()
    T.check("the server runs its own copy of the lock", len(st) == 4 and st[0] == LOCKPICK and st[2] == "0", "%s" % st)
    interact(1)  # a second [E] must not start over
    S["step"] = int(state(1)[1])


def c_no_restart():
    T.check("a second [E] does not start over", int(state(1)[1]) > S["step"], "step %d -> %s" % (S["step"], state(1)[1]))
    mouse(1, 0, PIN_X[2])


def c_broken_server():
    T.check("three pushes without tension: the server counted three forces", more(0, "pin_strikes") == 3, "%d" % more(0, "pin_strikes"))
    T.check("the pick broke (server)", more(0, "picks_broken") == 1 and srv_tactile(1).last_task_outcome == 2,
            "outcome %d" % srv_tactile(1).last_task_outcome)
    T.check("no pin set", more(0, "pin_click_sounds_played") == 0)
    T.check("the host hears the snap once", more(0, "pick_break_sounds_played") == 1)
    T.check("the client's own screen made the sound: no second snap", more(1, "pick_break_sounds_played") == 0)
    T.check("still locked in", in_cell(1))


def c_card_broken():
    T.check("the card says failed on the client", state(1)[2] == "2", "%s" % state(1))


def s_close_card():
    mouse(1, 1, 400, 372)


def c_free(what):
    def f():
        T.check("%s: the lock is free, the client still in the cell" % what, free(1) and in_cell(1))
    return f


def s_cancel():
    T.check("[E] again after a broken pick: a new screen", bool(state(1)) and state(1)[2] == "0", "%s" % state(1))
    remember()
    unreal.RYTestLibrary.call_later(tactile(1), "LocalRequestEnd", 0.0)


def s_bot():
    T.check("the client picks again", bool(state(1)))
    remember()
    S["sus"] = suspicion(1)
    screen(1).debug_set_bot(True)


def door_watch():
    """Until the door opens; the suspicion right then (it fades by itself)"""
    S["sus_after"] = suspicion(1)
    return not in_cell(1)


def c_won():
    t = srv_tactile(1)
    T.check("the server's copy opened the lock with 5 pins", t.last_task_outcome == 1 and t.last_task_grade == 5,
            "outcome %d grade %d" % (t.last_task_outcome, t.last_task_grade))
    T.check("the prisoner is free early", not in_cell(1))
    gain = S["sus_after"] - S["sus"]
    T.check("+10 suspicion", 8.0 < gain < 10.5, "+%.1f" % gain)
    T.check("the host heard the pins (>= 4: two clicks may come in one update)", more(0, "pin_click_sounds_played") >= 4,
            "+%d" % more(0, "pin_click_sounds_played"))
    T.check("no doubled clicks on the client (its screen made them)", more(1, "pin_click_sounds_played") == 0)
    T.check("the session is over on the server", srv_tactile(1).get_active_station() is None)
    T.check("the client's screen stays up for the lock turning", screen(1) is not None)


def c_card_won():
    T.check("the client's card says opened", state(1)[2] == "1" and state(1)[3] == "5", "%s" % state(1))
    T.check("the client's copy and the server agree", int(state(1)[2]) == srv_tactile(1).last_task_outcome)


# ------------------------------------------------------------------ the host, for the pictures

def s_host_up():
    stand(1, OUTSIDE, DOOR_SHUT)
    lock_up(0)


def s_host_begin():
    stand(0, INSIDE, DOOR_SHUT)
    remember()
    interact(0)


def s_host_tension():
    T.shot(0, "lock_start")
    mouse(0, 0, PIN_X[1])
    mouse(0, 1, PIN_X[1], 470, 2)


def s_host_release():
    T.shot(0, "lock_pin_at_the_line")


def c_host_won():
    T.check("the host's lock opened", not in_cell(0))
    T.check("the client outside heard the pins", more(1, "pin_click_sounds_played") >= 4, "+%d" % more(1, "pin_click_sounds_played"))


FORCE = []
for _ in range(3):
    FORCE += [(0.6, lambda: mouse(1, 1, PIN_X[2])), (0.5, lambda: mouse(1, 2, PIN_X[2]))]

steps = [
    (3.0, s_start), (0.8, s_stand), (0.8, s_begin),
    ("until", 4.0, lambda: screen(1) is not None, "client screen open"), (0.5, c_open), (0.5, c_no_restart),
] + FORCE + [
    ("until", 3.0, lambda: more(0, "picks_broken") == 1, "the server broke the pick"), (0.4, c_broken_server),
    ("until", 5.0, lambda: has_card(1), "client card up"), (0.0, c_card_broken), (0.6, s_close_card),
    ("until", 2.0, lambda: screen(1) is None, "card closed"), (0.3, c_free("after a broken pick")),
    (0.2, lambda: interact(1)), ("until", 4.0, lambda: screen(1) is not None, "client screen open again"), (0.6, s_cancel),
    ("until", 2.0, lambda: screen(1) is None, "screen closed after leaving"), (0.3, c_free("left early")),
    (0.2, lambda: interact(1)), ("until", 4.0, lambda: screen(1) is not None, "client screen open for the bot"), (0.3, s_bot),
    ("until", 20.0, door_watch, "the bot opened the lock"), (0.4, c_won),
    ("until", 6.0, lambda: has_card(1), "client card up (won)"), (0.0, c_card_won),
    ("until", 8.0, lambda: screen(1) is None, "the card went away"),
    # the host
    (0.5, s_host_up), (0.8, s_host_begin), ("until", 4.0, lambda: screen(0) is not None, "host screen open"),
    (0.6, s_host_tension), (0.6, lambda: mouse(0, 1, PIN_X[1])), (0.6, s_host_release), (0.1, lambda: mouse(0, 2, PIN_X[1])),
    (0.1, lambda: T.shot(0, "lock_pin_set")), (0.4, lambda: screen(0).debug_set_bot(True)),
    ("until", 20.0, lambda: not in_cell(0), "the host's lock opened"), (0.9, lambda: T.shot(0, "lock_turning")), (0.5, c_host_won),
    ("until", 6.0, lambda: has_card(0), "host card up"), (0.7, lambda: T.shot(0, "lock_card")),
    ("until", 8.0, lambda: screen(0) is None, "host card went away"),
]
T.run("g22_lockpick", steps)

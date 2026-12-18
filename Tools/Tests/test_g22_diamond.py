# Rocket Yard - G-22: the cave diamond is freed on a 2D task screen. 2 player PIE (listen server + 1 client).
# - A find that the wall marks as a diamond after the spawn becomes a diamond on the server too (it used to stay a gold
#   nugget there, and the diamond's game never opened).
# - The client presses [E]: the screen opens on the client only; the server runs its own copy. A forged result list and a
#   second [E] change nothing. Leaving early frees the vein.
# - Three blows on the diamond shatter it: the server says "failed", pays one stone, the find is gone. The host gets the
#   blows' effects at the rock, the client's own machine does not (its screen makes them).
# - The bot frees a second diamond: the server agrees (no mistakes), the find is gone, and keeping it puts the diamond in
#   the client's hidden stash on the server.
# - The host plays a plain diamond vein once too, for the pictures: the vein is spent afterwards.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}
DIAMOND = "6"  # ERYTask::Diamond
PRECISION = unreal.CaveVeinMode.PRECISION_DIAMOND


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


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


def mouse(k, kind, x=400.0, y=318.0, button=0):
    screen(k).debug_mouse(kind, x, y, button)


def close_card(k):
    mouse(k, 0, 400, 372)
    mouse(k, 1, 400, 372)


def count(k, box, item_id):
    items = spawn(k).get_stash_component().get_editor_property(box)
    return sum(i.quantity for i in items if str(i.item_id) == item_id)


def node():
    return S["node"]


def on_server():
    return node() in T.actors(0, unreal.CaveWorkNode)


def on_client():
    at = S["at"]
    found = [x for x in T.actors(1, unreal.CaveWorkNode) if (x.get_actor_location() - at).length() < 10]
    return found[0] if found else None


def dig():
    return node().get_editor_property("dig_state")


def make(k, embedded):
    def f():
        p = spawn(k)
        loc = p.get_actor_location() + p.get_actor_forward_vector() * 190 - V(0, 0, 20)
        cls = unreal.CaveEmbeddedFindActor if embedded else unreal.CaveWorkNode
        n = unreal.RYTestLibrary.spawn_actor_for_test(T.world(0), cls, loc, unreal.Rotator(0, 0, 0))
        T.check("a diamond to work on spawned", n is not None)
        if embedded:
            n.set_editor_property("find_kind", unreal.CaveEmbeddedFindKind.DIAMOND_CLUSTER)  # after the spawn, like the wall does
        else:
            n.set_editor_property("vein_mode", PRECISION)
        S["node"] = n
        S["at"] = n.get_actor_location()
    return f


def interact(k):
    return lambda: later(node(), "Interact %s" % spc(k).get_path_name())


# ------------------------------------------------------------------ the client

def c_kind():
    T.check("marked as a diamond after the spawn: the server treats it as one", node().get_editor_property("vein_mode") == PRECISION,
            "%s" % node().get_editor_property("vein_mode"))
    T.check("the client sees the find too", on_client() is not None)


def c_open():
    st = state(1)
    T.check("[E]: the diamond screen is open on the client", bool(st) and st[0] == DIAMOND, "%s" % st)
    T.check("the host has no screen", screen(0) is None)
    sv = str(srv_tactile(1).debug_server_task_state()).split()
    T.check("the server runs its own copy", len(sv) == 4 and sv[0] == DIAMOND and sv[2] == "0", "%s" % sv)
    T.check("the vein is reserved", node().get_editor_property("is_being_mined") and node().is_tactile_dig())
    S["step"] = int(st[1]) if len(st) > 1 else 0
    S["sid"] = dig().session_id
    interact(1)()
    c = on_client()
    if c:
        T.pc(1).server_report_cave_mini_game_result(c, S["sid"], [1, 1, 1, 1])


def c_no_cheat():
    T.check("a second [E] and a forged result list change nothing",
            bool(state(1)) and int(state(1)[1]) > S["step"] and dig().session_id == S["sid"] and node().is_tactile_dig() and dig().hits == 0,
            "%s" % state(1))


def c_left():
    T.check("leaving early: the screen is gone, the vein is free again",
            on_server() and not node().is_tactile_dig() and not node().get_editor_property("is_being_mined"))
    T.check("the client works at nothing", srv_tactile(1).get_active_station() is None and tactile(1).get_active_station() is None)
    S["stone"] = count(1, "legal_basket", "Stone")
    S["diamond"] = count(1, "secret_stash", "Diamond")


def c_two_mistakes():
    c = on_client()
    T.check("two blows on the diamond: two mistakes on the server, no stone out", dig().misses == 2 and dig().hits == 0, "%d, %d" % (dig().hits, dig().misses))
    T.check("the client has the same dig state", c is not None and c.get_editor_property("dig_state").misses == 2)
    T.check("the host got the blows at the rock", node().get_editor_property("local_strike_fx") == 2, "%d" % node().get_editor_property("local_strike_fx"))
    T.check("the client did not (its screen makes them)", c is not None and c.get_editor_property("local_strike_fx") == 0)


def c_shattered():
    t = srv_tactile(1)
    T.check("three mistakes: the server says failed", t.last_task_outcome == 2, "outcome %d grade %d" % (t.last_task_outcome, t.last_task_grade))
    T.check("one stone is left of it", count(1, "legal_basket", "Stone") == S["stone"] + 1, "%d -> %d" % (S["stone"], count(1, "legal_basket", "Stone")))
    T.check("no diamond", count(1, "secret_stash", "Diamond") == S["diamond"])
    T.check("the find is out of the wall", not on_server())
    T.check("the client's screen stays for the ending", screen(1) is not None)


def c_card_lost():
    T.check("the card says failed on the client", state(1)[2] == "2", "%s" % state(1))


def c_won():
    t = srv_tactile(1)
    T.check("the server's copy freed the diamond without a mistake", t.last_task_outcome == 1 and t.last_task_grade == 2,
            "outcome %d grade %d" % (t.last_task_outcome, t.last_task_grade))
    T.check("the find is out of the wall (won)", not on_server())
    T.check("the session is over on the server", t.get_active_station() is None)


def c_card_won():
    T.check("the card says freed on the client", state(1)[2] == "1" and state(1)[3] == "2", "%s" % state(1))


def prompt(k):
    w = T.pc(k).get_top_window()
    return w if w and w.get_class().get_name().startswith("WBP_ChoicePrompt") else None


def c_kept():
    T.check("kept: the diamond is in the client's hidden stash (server)", count(1, "secret_stash", "Diamond") == S["diamond"] + 1,
            "%d -> %d" % (S["diamond"], count(1, "secret_stash", "Diamond")))


# ------------------------------------------------------------------ the host, for the pictures

def s_charge():
    T.shot(0, "diamond_start")
    mouse(0, 0, 400, 225)
    mouse(0, 1, 400, 225)


def c_host_won():
    T.check("the host freed the diamond", srv_tactile(0).last_task_outcome == 1)
    T.check("the plain vein is spent", on_server() and node().get_editor_property("is_depleted") and not node().is_tactile_dig())


def tap(k):
    return [(0.0, lambda: mouse(k, 1)), (0.1, lambda: mouse(k, 2))]


steps = [
    (3.0, make(1, True)), (1.0, c_kind), (0.2, interact(1)),
    ("until", 4.0, lambda: screen(1) is not None, "client screen open"), (0.5, c_open), (0.6, c_no_cheat),
    (0.0, lambda: unreal.RYTestLibrary.call_later(tactile(1), "LocalRequestEnd", 0.0)), ("until", 2.0, lambda: screen(1) is None, "screen closed after leaving"), (0.4, c_left),
    # three mistakes
    (0.3, interact(1)), ("until", 4.0, lambda: screen(1) is not None, "client screen open again"), (0.9, lambda: mouse(1, 0)), (0.6, lambda: None),
] + tap(1) + [(0.8, lambda: None)] + tap(1) + [(1.0, c_two_mistakes)] + tap(1) + [
    ("until", 3.0, lambda: srv_tactile(1).last_task_outcome == 2, "the server ended it"), (0.3, c_shattered),
    ("until", 5.0, lambda: has_card(1), "client card up"), (0.0, c_card_lost), (0.6, lambda: close_card(1)),
    ("until", 2.0, lambda: screen(1) is None, "card closed"),
    # the bot frees one
    (0.3, make(1, True)), (1.0, interact(1)), ("until", 4.0, lambda: screen(1) is not None, "client screen open for the bot"),
    (0.3, lambda: screen(1).debug_set_bot(True)), ("until", 30.0, lambda: srv_tactile(1).last_task_outcome == 1, "the bot freed the diamond"), (0.4, c_won),
    ("until", 8.0, lambda: has_card(1), "client card up (won)"), (0.0, c_card_won), (0.6, lambda: close_card(1)),
    ("until", 5.0, lambda: prompt(1) is not None, "the keep-or-hand-over question is up"), (0.4, lambda: later(prompt(1), "ChooseStealToStash")),
    (1.0, c_kept),
    # the host
    (0.3, make(0, False)), (0.8, interact(0)), ("until", 4.0, lambda: screen(0) is not None, "host screen open"),
    (1.2, s_charge), (0.32, lambda: T.shot(0, "diamond_power")), (0.05, lambda: mouse(0, 2, 400, 225)), (0.2, lambda: T.shot(0, "diamond_blow")),
    (0.5, lambda: screen(0).debug_set_bot(True)),
    ("until", 30.0, lambda: srv_tactile(0).last_task_outcome == 1, "the host's diamond is free"), (0.2, c_host_won),
    (1.9, lambda: T.shot(0, "diamond_in_hand")), ("until", 6.0, lambda: has_card(0), "host card up"), (0.7, lambda: T.shot(0, "diamond_card")),
    (0.2, lambda: close_card(0)), ("until", 5.0, lambda: prompt(0) is not None, "host question up"), (0.3, lambda: later(prompt(0), "ChooseHandOverToGuard")), (0.5, lambda: None),
]
T.run("g22_diamond", steps)

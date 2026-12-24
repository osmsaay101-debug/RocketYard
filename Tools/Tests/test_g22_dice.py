# Rocket Yard - G-22 / G-120: dice against the house, played at the table. 2 player PIE (listen server + 1 client).
# - By day [E] at the table opens nothing. At night the client works at it, without any window.
# - One player at a time: the host's [E] does nothing while the client plays.
# - Three rounds of $25: the button is held (the dice are in the hand) and let go. The server takes the stake at once and pays when the
#   dice lie still (beat the house x2, double six x3, a tie to the house); the 3D dice rest on the same faces on both machines.
# - Leaving frees the table and the camera is back where it was; an empty pocket cannot throw.
# - Left before the dice lie still: the money is right all the same. Morning ends the session.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}
BET = 25


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def stash(k):
    return spawn(k).get_stash_component()


def coins(k):
    return stash(k).get_editor_property("personal_black_market_coins")


def set_coins(k, n):
    have = coins(k)
    if have > n:
        stash(k).spend_personal_coins(have - n)
    elif have < n:
        stash(k).add_personal_coins(n - have)


def dealer(k):
    found = T.actors(k, unreal.DiceDealer)
    return found[0] if found else None


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def press(k, action):
    """0 left button down, 1 up, 2 right button down"""
    tactile(k).debug_local_input(action)


def eye(k):
    cams = [c for c in T.pawn(k).get_components_by_class(unreal.CameraComponent) if c.get_name() == "FirstPersonCamera"]
    return cams[0].get_editor_property("relative_location")


def station(k):
    """Where player k works, as the server knows it"""
    return spawn(k).get_tactile_component().get_active_station()


def interact(k):
    unreal.RYTestLibrary.call_later(dealer(0), "Interact %s" % spc(k).get_path_name(), 0.0)


def roll():
    r = dealer(0).get_editor_property("last_roll")
    return r.get_editor_property("roll_id"), [int(f) for f in r.get_editor_property("faces")], r


def stand(k):
    """in front of the table, on board: the guest on the croupier's left, the host on his right"""
    tm = dealer(0).get_actor_transform()
    at = tm.transform_location(V(212, 45 if k else -45, 95))
    spawn(k).set_actor_location(at, False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 64), tm.transform_location(V(60, 0, 95)))
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def s_start():
    T.check("the dice table is on both machines", len(T.actors(0, unreal.DiceDealer)) == 1 and len(T.actors(1, unreal.DiceDealer)) == 1)
    for k in (0, 1):  # night guards must not stun anybody in the middle of a round
        spawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    set_coins(1, 200)


def c_day():
    T.check("by day [E] opens nothing", station(1) is None)
    T.gm().advance_phase()


def s_table():
    T.check("it is night", "NIGHT" in str(T.gs(0).get_editor_property("current_phase")))
    stand(1)
    stand(0)
    set_coins(1, 200)


def c_open():
    T.check("[E]: the client works at the table", station(1) == dealer(0) and tactile(1).get_active_station() == dealer(1))
    T.check("no window is open", not T.pc(1).is_window_open())
    T.check("his eyes are over the table", (eye(1) - V(0, 0, 64)).length() > 20, "%s" % eye(1))
    interact(0)


def c_busy():
    T.check("the host cannot play while the client does", station(0) is None)
    T.check("the client still plays", station(1) == dealer(0))
    S["shown"] = [dealer(i).get_editor_property("local_rolls_shown") for i in (0, 1)]


def shake(k):
    def f():
        S["id"], _, _ = roll()
        S["coins"] = coins(k)
        press(k, 0)
    return f


def rolled():
    return roll()[0] > S["id"]


def c_taken(k):
    def f():
        T.check("the server took the stake with the throw", coins(k) == S["coins"] - BET, "$%d -> $%d" % (S["coins"], coins(k)))
    return f


def c_money(k, n):
    def f():
        rid, faces, r = roll()
        T.check("round %d: one roll of four dice" % n, rid == S["id"] + 1 and len(faces) == 4 and all(1 <= x <= 6 for x in faces), "%s" % faces)
        me, house = faces[0] + faces[1], faces[2] + faces[3]
        pay = BET * 3 if me == 12 else (BET * 2 if me > house else 0)
        T.check("round %d: paid by the rules" % n, coins(k) == S["coins"] - BET + pay,
                "%d against %d: $%d -> $%d, expected payout $%d" % (me, house, S["coins"], coins(k), pay))
        T.check("round %d: won flag" % n, bool(r.get_editor_property("won")) == (pay > 0))
        S["faces"] = faces
    return f


def c_table_dice(n):
    def f():
        for k, who in ((0, "host"), (1, "client")):
            seen = [dealer(k).get_shown_face(i) for i in range(4)]
            T.check("round %d: %s sees the same faces on the table" % (n, who), seen == S["faces"], "%s / %s" % (seen, S["faces"]))
            T.check("round %d: %s saw one more throw" % (n, who), dealer(k).get_editor_property("local_rolls_shown") == S["shown"][k] + n)
    return f


def leave(k):
    return lambda: unreal.RYTestLibrary.call_later(tactile(k), "LocalRequestEnd", 0.0)


def c_left():
    T.check("leaving frees the table", station(1) is None)
    T.check("his eyes are back", (eye(1) - V(0, 0, 64)).length() < 0.5, "%s" % eye(1))
    set_coins(0, 0)
    stand(0)
    interact(0)


def s_poor():
    T.check("now the host can play", station(0) == dealer(0))
    shake(0)()


def c_poor():
    T.check("empty pocket: nothing was rolled", roll()[0] == S["id"])
    T.check("empty pocket: no debt", coins(0) == 0, "$%d" % coins(0))
    set_coins(0, 100)


def s_morning():
    S["closed_coins"] = coins(0)
    interact(0)


def c_morning():
    T.check("morning: the table is free", station(0) is None)
    T.check("morning: the pocket was not touched", coins(0) == S["closed_coins"])


ROUNDS = []
for n in (1, 2, 3):
    ROUNDS += [(0.6, shake(1)), (0.7, lambda: T.shot(1, "dice_shaken")), (0.1, lambda: press(1, 1)), ("until", 5.0, rolled, "round %d rolled" % n), (0.0, c_taken(1)), (2.6, c_money(1, n)), (0.2, c_table_dice(n)),
               (0.1, lambda: T.shot(1, "dice_result")), (0.8, lambda: None)]

steps = [
    (3.0, s_start), (0.8, lambda: interact(1)), (1.0, c_day), (1.0, lambda: T.gm().advance_phase()),
    (1.0, T.casino_in), ("until", 10.0, T.casino_moored, "the casino ship is moored"), (0.8, s_table),
    (0.8, lambda: interact(1)), ("until", 4.0, lambda: station(1) is not None, "the client is at the table"), (1.5, c_open), (0.8, c_busy),
] + ROUNDS + [
    (0.2, leave(1)), ("until", 3.0, lambda: station(1) is None, "the client left"), (1.2, c_left),
    ("until", 4.0, lambda: station(0) is not None, "the host is at the table"), (0.8, s_poor), (0.6, lambda: press(0, 1)), (1.5, c_poor),
    (0.5, shake(0)), (0.2, lambda: press(0, 1)), ("until", 5.0, rolled, "the host's throw"), (0.3, leave(0)), (0.6, c_money(0, 1)),  # left while the dice are in the air
    (3.5, s_morning), ("until", 4.0, lambda: station(0) is not None, "the host plays again"), (0.5, lambda: T.gm().advance_phase()),
    ("until", 6.0, lambda: station(0) is None, "the table closed by itself"), (0.3, c_morning),
]
T.run("g22_dice", steps)

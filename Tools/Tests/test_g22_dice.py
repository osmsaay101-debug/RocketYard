# Rocket Yard - G-22: dice against the house on a 2D task screen. 2 player PIE (listen server + 1 client).
# - By day [E] at the table opens nothing. At night it opens the dice screen on the client only.
# - One player at a time: the host's [E] opens nothing while the client plays.
# - The screen bot plays three rounds of $25 on the client: every round the server takes the stake, rolls and pays at once
#   (beat the house x2, double six x3, a tie to the house), and the 3D dice on the table rest on the same faces on both.
# - Leaving frees the table; the host sits down with an empty pocket: the server refuses, nothing is rolled, no debt.
# - The host plays a round for the pictures; then morning comes: the screen closes by itself and the table is free.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}
DICE = "2"  # ERYTask::Dice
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
    """The same one of the two croupiers on both machines"""
    first = T.actors(0, unreal.DiceDealer)[0].get_actor_location()
    return min(T.actors(k, unreal.DiceDealer), key=lambda d: (d.get_actor_location() - first).length(), default=None)


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def screen(k):
    t = tactile(k)
    return t.get_task_screen() if t else None


def state(k):
    """[game, step, outcome, grade, result card up, frames] of k's own screen"""
    s = screen(k)
    return str(s.debug_get_state()).split() if s else []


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
    T.check("the dice table is on both machines", dealer(0) is not None and dealer(1) is not None)
    for k in (0, 1):  # night guards must not stun anybody in the middle of a round
        spawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    set_coins(1, 200)


def c_day():
    T.check("by day [E] opens nothing", screen(1) is None and station(1) is None)
    T.gm().advance_phase()


def s_table():
    T.check("it is night", "NIGHT" in str(T.gs(0).get_editor_property("current_phase")))
    stand(1)
    stand(0)
    set_coins(1, 200)


def c_open():
    T.check("[E]: the dice screen is open on the client", bool(state(1)) and state(1)[0] == DICE, "%s" % state(1))
    T.check("the server has the client at the table", station(1) == dealer(0))
    T.check("the host has no screen", screen(0) is None)
    interact(0)


def c_busy():
    T.check("the host cannot sit down while the client plays", screen(0) is None and station(0) is None)
    T.check("the client still plays", screen(1) is not None and station(1) == dealer(0))


def s_bot(k):
    def f():
        S["id"], _, _ = roll()
        S["coins"] = coins(k)
        S["shown"] = [dealer(i).get_editor_property("local_rolls_shown") for i in (0, 1)]
        screen(k).debug_set_bot(True)
    return f


def rolled():
    return roll()[0] > S["id"]


def c_money(k, n):
    def f():
        rid, faces, r = roll()
        T.check("round %d: one roll of four dice" % n, rid == S["id"] + 1 and len(faces) == 4 and all(1 <= x <= 6 for x in faces), "%s" % faces)
        me, house = faces[0] + faces[1], faces[2] + faces[3]
        pay = BET * 3 if me == 12 else (BET * 2 if me > house else 0)
        T.check("round %d: the server took $%d and paid by the rules" % (n, BET), coins(k) == S["coins"] - BET + pay,
                "%d against %d: $%d -> $%d, expected payout $%d" % (me, house, S["coins"], coins(k), pay))
        T.check("round %d: won flag" % n, bool(r.get_editor_property("won")) == (pay > 0))
        S["id"], S["coins"], S["faces"] = rid, coins(k), faces
    return f


def c_table_dice(n):
    def f():
        for k, who in ((0, "host"), (1, "client")):
            seen = [dealer(k).get_shown_face(i) for i in range(4)]
            T.check("round %d: %s sees the same faces on the table" % (n, who), seen == S["faces"], "%s / %s" % (seen, S["faces"]))
            T.check("round %d: %s saw one more throw" % (n, who), dealer(k).get_editor_property("local_rolls_shown") == S["shown"][k] + n)
    return f


def c_still_open():
    T.check("three rounds later the screen is still up with no outcome", bool(state(1)) and state(1)[2] == "0", "%s" % state(1))
    st = str(spawn(1).get_tactile_component().debug_server_task_state()).split()
    T.check("the server's copy has no outcome either", len(st) == 4 and st[0] == DICE and st[2] == "0", "%s" % st)
    unreal.RYTestLibrary.call_later(tactile(1), "LocalRequestEnd", 0.0)


def c_left():
    T.check("leaving frees the table", station(1) is None and screen(1) is None)
    set_coins(0, 0)
    stand(0)
    interact(0)


def s_poor():
    T.check("now the host can sit down", station(0) == dealer(0) and bool(state(0)) and state(0)[0] == DICE,
            "dist %.0f, station %s, window open %s, phase %s, tased %s" % (
                (spawn(0).get_actor_location() - dealer(0).get_actor_location()).length(), station(0), T.pc(0).is_window_open(),
                T.gs(0).get_editor_property("current_phase"), getattr(spawn(0), "is_tased", "?")))
    S["id"], _, _ = roll()
    screen(0).debug_set_bot(True)  # the bot bets without looking at the pocket: the server must say no


def c_poor():
    T.check("empty pocket: nothing was rolled", roll()[0] == S["id"])
    T.check("empty pocket: no debt", coins(0) == 0, "$%d" % coins(0))
    T.check("the screen stays up and says so (see the picture)", screen(0) is not None)
    unreal.RYTestLibrary.call_later(tactile(0), "LocalRequestEnd", 0.0)


def s_rich():
    set_coins(0, 100)
    interact(0)


def s_morning():
    T.gm().advance_phase()
    S["closed_coins"] = coins(0)


def c_morning():
    T.check("morning: the table is free, the screen is gone", station(0) is None and screen(0) is None)
    T.check("morning: the pocket was not touched", coins(0) == S["closed_coins"])


ROUNDS = []
for n in (1, 2, 3):
    ROUNDS += [("until", 30.0, rolled, "round %d rolled" % n), (0.0, c_money(1, n)), (1.9, c_table_dice(n))]

steps = [
    (3.0, s_start), (0.8, lambda: interact(1)), (1.0, c_day), (1.0, lambda: T.gm().advance_phase()),
    (1.0, T.casino_in), ("until", 10.0, T.casino_moored, "the casino ship is moored"), (0.8, s_table),
    (0.8, lambda: interact(1)), ("until", 4.0, lambda: screen(1) is not None, "client screen open"), (0.5, c_open), (0.8, c_busy),
    (0.2, s_bot(1)),
] + ROUNDS + [
    (16.0, c_still_open), ("until", 3.0, lambda: screen(1) is None and station(1) is None, "the client left"), (0.3, c_left),
    ("until", 4.0, lambda: screen(0) is not None, "host screen open"), (0.5, s_poor),
    (3.4, lambda: T.shot(0, "dice_no_money")), (1.0, c_poor),
    ("until", 3.0, lambda: screen(0) is None and station(0) is None, "the host left"), (0.5, s_rich),
    ("until", 4.0, lambda: screen(0) is not None, "host screen open again"), (0.8, lambda: T.shot(0, "dice_start")), (0.2, s_bot(0)),
    (1.8, lambda: T.shot(0, "dice_bet_down")), ("until", 10.0, rolled, "the host's throw"), (0.0, c_money(0, 1)),
    (0.0, lambda: screen(0).debug_set_bot(False)),  # the card stays up
    (0.8, lambda: T.shot(0, "dice_throw")), (2.5, lambda: T.shot(0, "dice_player_landed")), (4.5, lambda: T.shot(0, "dice_house")),
    (8.0, lambda: T.shot(0, "dice_card")), (0.5, s_morning),
    (2.0, lambda: T.shot(0, "dice_morning")),
    ("until", 14.0, lambda: screen(0) is None and station(0) is None, "the table closed by itself"), (0.3, c_morning),
]
T.run("g22_dice", steps)

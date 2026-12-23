# G-08 - Pisti at the card table in cell 3, host against guest: both sit down with [F], the guest deals, both play a whole deck by
# looking at a card and pressing the left button; no client ever knows a card of the other hand; [Esc] in the middle of a deck frees the table.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g08_pisti.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
S = {"moves": [0, 0], "strange": 0, "own": 0}


def table(k=0):
    return T.actors(k, unreal.PistiTable)[0]


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def state(k):
    return dict(zip(("phase", "seat", "turn", "move", "ready", "own", "strange"), map(int, table(k).get_test_state().split())))


def place():
    a = table().get_actor_transform()
    for k, y in ((0, -1), (1, 1)):
        at = a.transform_location(V(-95.0, 62.0 * y, 92.0))
        unreal.RYTestLibrary.move_later(srv(k), at, 0.0)
        if k:
            unreal.RYTestLibrary.move_later(T.pawn(k), at, 0.0)


def look():
    for k in (0, 1):
        eye = T.pawn(k).get_actor_location() + V(0, 0, 64)
        T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, table(k).get_actor_location() + V(0, 0, 56)))


def use(k):
    unreal.RYTestLibrary.press_use_key(T.pawn(k).get_interaction_component())


def key(k, what):
    unreal.RYTestLibrary.call_later(T.pawn(k).get_tactile_component(), "Debug_LocalInput %d" % what, 0.0)   # not by hand: python would run the RPCs here


def click(k):
    key(k, 0)


def play():
    """One look at both screens: whoever's turn it is plays the card he looks at"""
    a = state(1)
    S["strange"] = max(S["strange"], a["strange"])
    S["own"] = max(S["own"], a["own"])
    for k in (0, 1):
        if state(k)["ready"]:
            S["moves"][k] += 1
            click(k)


def c_sit():
    T.check("both sit", srv(0).is_seated() and srv(1).is_seated() and state(0)["seat"] >= 0 and state(1)["seat"] >= 0, "%s %s" % (state(0), state(1)))
    T.shot(1, "seated")


def c_dealt():
    a = state(1)
    T.check("the guest dealt and sees his own four cards, none of the host", a["phase"] == 1 and a["own"] == 4 and a["strange"] == 0, str(a))
    T.shot(1, "hand")


def c_deck():
    T.check("the whole deck is played, both see the result", state(0)["phase"] == 2 and state(1)["phase"] == 2, "%s %s, moves %s" % (state(0), state(1), S["moves"]))
    T.check("the guest never knew a card of the host", S["strange"] == 0 and S["own"] == 4, "strange %d, own %d" % (S["strange"], S["own"]))
    T.shot(1, "result")


def c_free():
    T.check("[Esc] in the middle of a deck: the deck is over, he stands, the host sits on", state(0)["phase"] == 0 and state(1)["phase"] == 0
            and not srv(1).is_seated() and srv(0).is_seated(), "%s %s" % (state(0), state(1)))


def c_empty():
    T.check("the table is free again", not srv(0).is_seated() and not srv(1).is_seated())


T.run("g08_pisti", [(2.5, place), (0.8, look), (0.5, lambda: use(0)), (0.8, look), (0.3, lambda: use(1)), (1.2, c_sit), (0.2, lambda: click(1)), (4.5, c_dealt)]
      + [(0.25, play)] * 420 + [(3.0, c_deck), (0.2, lambda: click(0)), (4.5, play), (1.0, lambda: key(1, 4)),
         (1.0, c_free), (0.2, lambda: use(0)), (1.0, c_empty)])

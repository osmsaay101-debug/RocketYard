# F5-09 - Arm wrestling: an auto-clicker at 20 presses/s can no longer win. Every press spends grip, a tired arm
# pushes weaker, and an empty grip cramps the arm (it slips back and pushes nothing for a moment).
# Presses reach the server the way the screen sends them: a count every 0.15 s through Server_MiniGameInput
# (the client's over the network).
# 1) the client's prisoner vs Iri Kemal, macro at 20/s -> loses, cramps (seen on the client too)
# 2) the host vs Iri Kemal at a steady human pace (~6.7/s) -> wins
# 3) the host at ~6.7/s vs the client's macro at 20/s -> the host wins
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {"cramp_srv": False, "cramp_cli": False, "grip_min": 1.0}
V = unreal.Vector


def srv_copy():
    host = T.pawn(0)
    return [p for p in T.actors(0, unreal.CH_Prisoner) if p != host][0]


def table(k=0):
    return T.actors(k, unreal.ArmWrestleTable)[0]


def coins(p):
    return p.get_stash_component().get_editor_property("personal_black_market_coins")


def seat(p, side):
    t = table()
    spot = t.get_actor_location() + unreal.MathLibrary.get_right_vector(t.get_actor_rotation()) * (side * 90) - t.get_actor_forward_vector() * 60 + V(0, 0, 100)
    p.set_actor_location(spot, False, True)


def start(case, who):
    def f():
        for p in who:
            seat(p, 1 if p == T.pawn(0) else -1)
            p.get_stash_component().add_personal_coins(200)
        S[case] = {id(p): coins(p) for p in who}
        S[case + "_who"] = who
        for p in who:
            table().interact(p.get_controller())
        T.log("%s: sat down %s" % (case, [p.get_name() for p in who]))
    return f


def press(p, n):
    # the client's prisoner presses on its own machine: the real RPC goes over the network
    if p == T.pawn(0):
        unreal.RYTestLibrary.send_mini_game_input_later(T.pc(0), table(0), n)
    else:
        tc = min(T.actors(1, unreal.ArmWrestleTable), key=lambda a: (a.get_actor_location() - table(0).get_actor_location()).length())
        unreal.RYTestLibrary.send_mini_game_input_later(T.pc(1), tc, n)


def watch():
    t = table()
    c = srv_copy()
    if t.is_cramped_for(c):
        S["cramp_srv"] = True
    S["grip_min"] = min(S["grip_min"], t.get_grip_for(c))
    tc = table(1)
    if tc.is_cramped_for(T.pawn(1)):
        S["cramp_cli"] = True


def fight_steps(macro=None, human=None, seconds=15.5):
    steps = []
    for i in range(int(seconds / 0.15)):
        def tick(i=i):
            if macro is not None:
                press(macro(), 3)          # 20 presses a second
            if human is not None:
                press(human(), 1)          # ~6.7 presses a second
            watch()
        steps.append((0.15, tick))
    return steps


def result(case, winner_fn, loser_fn, what):
    def f():
        w = winner_fn() if winner_fn else None
        l = loser_fn()
        before = S[case]
        if w is not None:
            T.check("%s: %s wins (+$50 net)" % (case, what), coins(w) - before[id(w)] == 50, "coins %d -> %d" % (before[id(w)], coins(w)))
        T.check("%s: the macro / loser lost the $50 stake" % case, coins(l) - before[id(l)] == -50, "coins %d -> %d" % (before[id(l)], coins(l)))
    return f


def check_macro_cramped():
    T.check("server: the 20/s macro ran its grip out and cramped (min grip %.2f)" % S["grip_min"], S["cramp_srv"] and S["grip_min"] < 0.05)
    T.check("client: its own screen state shows the cramp (replicated)", S["cramp_cli"])


steps = [(3.0, lambda: start("macro_vs_kemal", [srv_copy()])())]
steps += [(6.3, lambda: None)] + fight_steps(macro=srv_copy)
steps += [(0.8, lambda: result("macro_vs_kemal", None, srv_copy, "")()), (0.1, check_macro_cramped)]
steps += [(0.5, lambda: start("human_vs_kemal", [T.pawn(0)])())]
steps += [(6.3, lambda: None)] + fight_steps(human=lambda: T.pawn(0))
steps += [(0.8, lambda: T.check("human_vs_kemal: steady 6.7/s beats Iri Kemal (+$50 net)", coins(T.pawn(0)) - S["human_vs_kemal"][id(T.pawn(0))] == 50,
                   "coins %d -> %d" % (S["human_vs_kemal"][id(T.pawn(0))], coins(T.pawn(0)))))]
steps += [(0.5, lambda: start("human_vs_macro", [T.pawn(0), srv_copy()])())]
steps += fight_steps(macro=srv_copy, human=lambda: T.pawn(0))
steps += [(0.8, lambda: result("human_vs_macro", lambda: T.pawn(0), srv_copy, "the steady human")())]
T.run("f5_09_arm_wrestle", steps)

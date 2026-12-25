# F5-09 - Arm wrestling: an auto-clicker at 20 presses/s can no longer win. Every press spends grip, a tired arm
# pushes weaker, and an empty grip cramps the arm (it slips back and pushes nothing for a moment).
# Presses reach the server the way the player makes them: LMB down / up on the tactile session (the client's over the
# network; the old screen's Server_MiniGameInput is ignored for a player with a tactile component).
# G-17: there is no house champion (Iri Kemal) any more; a match is always two players at the table, so both
# cases are player against player, one at a steady human pace and one with a macro, once each way round:
# 1) the host at ~6.7/s vs the client's macro at 20/s -> the host wins, the client's arm cramps (seen on the client too)
# 2) the client at ~6.7/s vs the host's macro at 20/s -> the client wins, the host's arm cramps
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {"cramp_srv": False, "cramp_cli": False, "grip_min": 1.0}
V = unreal.Vector


def srv_copy():
    host = T.pawn(0)
    return [p for p in T.actors(0, unreal.CH_Prisoner) if p != host][0]


def table(k=0):
    if k == 0:
        return T.actors(0, unreal.ArmWrestleTable)[0]
    return min(T.actors(k, unreal.ArmWrestleTable), key=lambda a: (a.get_actor_location() - table(0).get_actor_location()).length())


def coins(p):
    return p.get_stash_component().get_editor_property("personal_black_market_coins")


def seat(p, side):
    # G-17 / G-20: stand behind the side's stool; [E] takes the nearest free side and the server seats you
    t = table()
    spot = t.get_actor_location() + t.get_actor_forward_vector() * (side * 190) + V(0, 0, 100)
    p.set_actor_location(spot, False, True)


def start(case, who):
    def f():
        for i, p in enumerate(who):
            seat(p, -1 if i == 0 else 1)
            p.get_stash_component().add_personal_coins(200)
        S[case] = {id(p): coins(p) for p in who}
        S[case + "_who"] = who
        for p in who:
            table().interact(p.get_controller())
        T.log("%s: took the sides %s" % (case, [(p.get_name(), table().get_side_of(p)) for p in who]))
        T.check("%s: both at the table, the match is on" % case, table().is_fight_on())
        T.check("%s: both sit on opposite stools (G-20)" % case,
                all(p.is_seated() and table().get_side_seat(table().get_side_of(p)) == p.get_editor_property("root_component").get_attach_parent()
                    for p in who) and table().get_side_of(who[0]) != table().get_side_of(who[1]))
    return f


def press(p, n):
    # G-17: presses go through the tactile session (LMB down / up), the old screen's RPC no longer counts for a
    # player at the table. The client's prisoner presses on its own machine: the real RPC goes over the network.
    k = 0 if p == T.pawn(0) else 1
    tc = T.pawn(k).get_tactile_component()
    for j in range(n):
        unreal.RYTestLibrary.call_later(tc, "Debug_LocalInput 0", j * 0.05)
        unreal.RYTestLibrary.call_later(tc, "Debug_LocalInput 1", j * 0.05 + 0.02)


def watch(macro_srv, macro_cli):
    def f():
        t = table()
        if t.is_cramped_for(macro_srv()):
            S["cramp_srv"] = True
        S["grip_min"] = min(S["grip_min"], t.get_grip_for(macro_srv()))
        if table(1).is_cramped_for(macro_cli()):
            S["cramp_cli"] = True
    return f


def fight_steps(macro, human, macro_cli, seconds=17.5):
    w = watch(macro, macro_cli)
    steps = []
    for i in range(int(seconds / 0.15)):
        def tick(i=i):
            press(macro(), 3)          # 20 presses a second
            press(human(), 1)          # ~6.7 presses a second
            w()
        steps.append((0.15, tick))
    return steps


def result(case, winner_fn, loser_fn, what):
    def f():
        w = winner_fn()
        l = loser_fn()
        before = S[case]
        T.check("%s: %s wins (+$50 net)" % (case, what), coins(w) - before[id(w)] == 50, "coins %d -> %d" % (before[id(w)], coins(w)))
        T.check("%s: the macro lost the $50 stake" % case, coins(l) - before[id(l)] == -50, "coins %d -> %d" % (before[id(l)], coins(l)))
    return f


def check_macro_cramped(who):
    def f():
        T.check("server: the 20/s macro (%s) ran its grip out and cramped (min grip %.2f)" % (who, S["grip_min"]), S["cramp_srv"] and S["grip_min"] < 0.05)
        T.check("client: its own copy of the table shows the %s's cramp (replicated)" % who, S["cramp_cli"])
        S.update({"cramp_srv": False, "cramp_cli": False, "grip_min": 1.0})
    return f


def client_on_client():
    return T.pawn(1)


def host_on_client():
    return table(1).get_side_prisoner(table(1).get_side_of(T.pawn(1)) ^ 1)


steps = [(3.0, lambda: start("human_vs_macro", [T.pawn(0), srv_copy()])())]
steps += fight_steps(macro=srv_copy, human=lambda: T.pawn(0), macro_cli=client_on_client)
steps += [(0.8, lambda: result("human_vs_macro", lambda: T.pawn(0), srv_copy, "the steady host")()), (0.1, check_macro_cramped("client"))]
steps += [(11.0, lambda: start("macro_vs_human", [T.pawn(0), srv_copy()])())]
steps += fight_steps(macro=lambda: T.pawn(0), human=srv_copy, macro_cli=host_on_client)
steps += [(0.8, lambda: result("macro_vs_human", srv_copy, lambda: T.pawn(0), "the steady client")()), (0.1, check_macro_cramped("host"))]
T.run("f5_09_arm_wrestle", steps)

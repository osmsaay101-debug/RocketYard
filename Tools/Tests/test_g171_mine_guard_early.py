# G-171 - Is the mine's guard noticed before he is there? The client works in the tunnel at suspicion 85, the guard sets out from the hall and
# comes to him. On the client's machine: his boots between 20 and 15 m, and pictures of what the client sees at 20, 17 and 12 m.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
S = {"steps": None, "heard": 0, "volume": 0.0, "shots": [], "far": 0.0}


def guard(k):
    cave = T.actors(0, unreal.DailyCave)[0].get_actor_location()
    return min(T.actors(k, unreal.AI_GuardPatrol), key=lambda g: (g.get_actor_location() - cave).length() + abs(g.get_actor_location().z - cave.z) * 10)


def s_setup():
    T.gs(0).set_phase_timer_frozen(True)
    S["c"] = c = [p for p in T.actors(0, unreal.CH_Prisoner) if p != T.pawn(0)][0]
    way = guard(0).get_editor_property("patrol_waypoints")
    spot = [p for p in way if (p - way[0]).length() > 2600.0][0]
    unreal.RYTestLibrary.move_later(c, spot + V(0, 0, 10), 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), spot + V(0, 0, 10), 0.0)
    guard(0).set_actor_location(way[0] + V(0, 0, 10), False, True)


def comes():
    S["c"].get_stash_component().set_editor_property("suspicion_level", 85.0)
    g, me = guard(1), T.pawn(1)
    eye, at = me.get_actor_location() + V(0, 0, 64), g.get_actor_location()
    d = (at - eye).length()
    feet = g.get_component_by_class(unreal.COMP_Footsteps)
    count = feet.get_editor_property("step_count")
    if S["steps"] is not None and 1500.0 <= d <= 2000.0 and count > S["steps"]:
        S["heard"] += count - S["steps"]
        S["volume"] = max(S["volume"], feet.get_editor_property("last_volume"))
    S["steps"] = count
    for far in (2000, 1700, 1200):
        if far not in S["shots"] and far - 250 < d <= far:
            S["shots"].append(far)
            T.capture(1, eye, at + V(0, 0, 40), "client_sees_%d_cm" % far, hide=[me])
            T.log("picture at %.0f cm" % d)
    return d < 900.0


def report():
    T.check("the client hears his boots between 20 and 15 m", S["heard"] >= 2, "%d steps, volume %.2f" % (S["heard"], S["volume"]))
    T.check("pictures at 20, 17 and 12 m", len(S["shots"]) == 3, str(S["shots"]))


T.run("g171_mine_guard_early", [(3.0, s_setup), (1.0, lambda: None), ("until", 90.0, comes, "the guard has come to the client"), (1.0, report)], tools=False)

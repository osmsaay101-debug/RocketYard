# G-290: a guard who chases somebody does not fall by himself. Two guards chase two prisoners, nine rounds of 22 seconds; some
# chases end early (the prisoner is caught), ten or more must last the whole time.
# Before and after, both guards are felled on purpose, so that a fall is known to be seen by this test.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
S = {"falls": 0, "ran": [], "way": 0.0}


def pose(g):
    a = g.mesh.get_anim_instance()
    return T.ename(a.get_anim_state()).upper() if a else "?"


def down(g):
    return "TRIP" in pose(g) or "STAND_UP" in pose(g) or "STANDUP" in pose(g)


def start():
    who = T.actors(0, unreal.CH_Prisoner)
    guards = T.actors(0, unreal.AI_GuardPatrol)
    S["pairs"] = list(zip(guards[:2], who[:2]))
    for g, _ in S["pairs"]:   # out of sight the pose would stand still, and a fall would not be seen
        g.mesh.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        g.mesh.set_editor_property("enable_update_rate_optimizations", False)
    for g in guards[2:]:
        g.set_actor_location(g.get_actor_location() + V(0, 60000, 0), False, True)
    T.check("two guards and two prisoners", len(S["pairs"]) == 2)


def chase():
    S["now"] = [0, 0]
    for g, p in S["pairs"]:
        unreal.RYTestLibrary.move_later(p, g.get_actor_location() + g.get_actor_forward_vector() * 1500.0 + V(0, 0, 30), 0.0)
        g.provoke_by_prisoner(p)
    S["last"] = [g.get_actor_location() for g, _ in S["pairs"]]


def step():
    for i, (g, p) in enumerate(S["pairs"]):
        if g.get_editor_property("is_alerted"):
            S["now"][i] += 1
            S["way"] += (g.get_actor_location() - S["last"][i]).length()
            if down(g):
                S["falls"] += 1
        S["last"][i] = g.get_actor_location()
        d = p.get_actor_location() - g.get_actor_location()
        d.z = 0
        if d.length() < 1000:
            unreal.RYTestLibrary.move_later(p, g.get_actor_location() + d / max(1.0, d.length()) * 1600.0 + V(0, 0, 30), 0.0)


def over():
    S["ran"] += [n * 0.5 for n in S["now"]]
    T.log("chased for %s s" % [n * 0.5 for n in S["now"]])


def fell(i):
    unreal.RYTestLibrary.call_later(S["pairs"][i][0], "Multicast_PlayTripAndFall", 0.0)


def seen(i, when):
    g = S["pairs"][i][0]
    T.check("%s: guard %d felled on purpose is seen to lie" % (when, i), down(g), pose(g))


def result():
    whole = [n for n in S["ran"] if n >= 20]
    T.check("ten or more whole chases", len(whole) >= 10, "%d whole, %s s, %.0f m run" % (len(whole), S["ran"], S["way"] / 100))
    T.check("nobody fell by himself", S["falls"] == 0, str(S["falls"]))


def both(when):
    return [(1.0, lambda: (fell(0), fell(1))), (1.0, lambda: (seen(0, when), seen(1, when))), (6.0, lambda: None)]


steps = [(3.0, start)] + both("before")
for _ in range(9):
    steps += [(0.5, chase)] + [(0.5, step)] * 42 + [(0.1, over), (3.0, lambda: None)]
steps += [(0.5, result)] + both("after")
T.run("g290_no_fall", steps)

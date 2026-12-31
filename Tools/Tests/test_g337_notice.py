# G-337: two players, at night. The client's prisoner sneaks out after the count and stands before a guard: he notices him, looks,
# comes, and only then runs after him; nobody has provoked him.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, G = unreal.Vector, unreal.GameplayStatics
S = {"log": -1.0, "seen": None, "near": 1e9}


def now():
    return G.get_time_seconds(T.world(0))


def guest():
    return [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.get_controller() is not None][0]


def night():
    T.gm().advance_phase()
    T.gm().advance_phase()


def out():
    g = [x for x in T.actors(0, unreal.AI_GuardPatrol) if str(x.get_beat()) == "Works"][0]
    S["g"], S["p"], S["t"] = g, guest(), now()
    T.check("nobody is after him yet", not g.get_editor_property("is_alerted"))
    S["p"].set_actor_location(g.get_actor_location() + g.get_actor_forward_vector() * 900.0 + V(0, 0, 60), False, True)


def noticed():
    g, p = S["g"], S["p"]
    d = (g.get_actor_location() - p.get_actor_location()).length()
    S["near"] = min(S["near"], d)
    if now() > S["log"] + 0.5:
        S["log"] = now()
        T.log("  %.1f s: %.0f cm, sees %s, speed %.0f, alerted %s, head %.0f" % (now() - S["t"], d, g.can_see_prisoner(p), g.get_velocity().length(), g.get_editor_property("is_alerted"), g.get_head_yaw()))
    return g.get_editor_property("is_alerted") or p.get_editor_property("is_tased")


def s_after():
    T.check("he took a moment to be sure", now() - S["t"] > 0.4, "%.1f s" % (now() - S["t"]))


def in_cell():
    return S["p"].get_component_by_class(unreal.COMP_PrisonerStash).get_editor_property("is_in_solitary_cell")


T.run("g337_notice", [(4.0, night), (3.0, out), ("until", 20.0, noticed, "he notices him and runs after him"), (0.0, s_after), ("until", 20.0, in_cell, "he takes him to his cell")])

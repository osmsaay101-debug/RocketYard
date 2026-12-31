# G-366: at night the client's prisoner stands where the light of a watchtower goes. The light finds him, a guard comes, both screens show the light
# at the same place.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, G = unreal.Vector, unreal.GameplayStatics
S = {"log": -1.0, "path": []}


def now():
    return G.get_time_seconds(T.world(0))


def watch(k):
    return T.actors(k, unreal.TowerWatch)[0]


def home():
    for i, a in enumerate(T.actors(0, unreal.CH_Prisoner)):      # or the 30 seconds after nightfall take them there
        a.set_actor_location(V(12280 + 150 * i, -15880, 660), False, True)


def night():
    T.gm().advance_phase()
    T.gm().advance_phase()


def pictures():
    for n, lamp, t in (("hub", V(-267, -10150, 1257), 0), ("logging", V(-591, -2526, 1290), 1)):
        a = watch(0).get_aim(t)
        T.log("  %s light at %s, on the client's screen %.0f cm off" % (n, a, (watch(1).get_aim(t) - a).length()))
        T.check(n + ": both see it at the same place", (watch(1).get_aim(t) - a).length() < 250.0)
        d = (a - lamp); d.z = 0.0; d = d * (1.0 / max(1.0, d.length()))
        s = V(-d.y, d.x, 0)
        T.capture(0, a - d * 900.0 + s * 1500.0 + V(0, 0, 900), a + V(0, 0, 150), "g366_" + n + "_near")
        T.capture(0, lamp - d * 1200.0 + s * 900.0 + V(0, 0, 900), a, "g366_" + n + "_far")


def stand():
    """He sneaks out and stands in the light of one tower, where no guard is near"""
    p = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.get_controller() is not None][0]
    for t in (0, 1):
        a = watch(0).get_aim(t)
        near = min((g.get_actor_location() - a).length() for g in T.actors(0, unreal.AI_GuardPatrol))
        if near > 2200.0:
            S["p"], S["t"], S["tower"] = p, now(), t
            p.set_actor_location(a + V(0, 0, 120), False, True)
            T.log("  put into the light of tower %d, nearest guard %.0f cm" % (t, near))
            return True
    return False


def lit():
    p = S["p"]
    if now() > S["log"] + 2.0:
        S["log"] = now()
        gs = sorted((g.get_actor_location() - p.get_actor_location()).length() for g in T.actors(0, unreal.AI_GuardPatrol))
        T.log("  %.0f s: light %.0f cm away, lit %s, guards %s" % (now() - S["t"], (watch(0).get_aim(S["tower"]) - p.get_actor_location()).length(), unreal.TowerWatch.is_lit(p), ["%.0f" % g for g in gs[:3]]))
    return unreal.TowerWatch.is_lit(p)


def found():
    S["t"] = now()
    p = S["p"].get_actor_location()
    T.capture(0, p + V(700, -700, 500), p, "g366_found")


def taken():
    p = S["p"]
    lit()
    return p.get_editor_property("is_tased") or any(g.get_editor_property("is_alerted") for g in T.actors(0, unreal.AI_GuardPatrol))


T.run("g366_tower_watch", [(4.0, home), (2.0, night), (6.0, pictures), ("until", 60.0, stand, "a light with no guard near it"), ("until", 20.0, lit, "the light finds him"), (1.0, found),
                           ("until", 60.0, taken, "a guard comes and runs after him")])

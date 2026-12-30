# G-336, G-337, G-346: two players. By day a guard runs after one of them, loses him, searches and gives up. When the night begins
# whoever is not on the dorm island is counted down and taken to his cell, wherever he is; whoever comes back in time is left alone.
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, G, EP = unreal.Vector, unreal.GameplayStatics, unreal.DayPhase
S = {"spots": [], "seen": set(), "lamp": [0, 0, 0.0]}
YARD = V(12280, -15880, 660)


def now():
    return G.get_time_seconds(T.world(0))


def host():
    return T.pawn(0)


def guest():
    """The client's prisoner on the server"""
    return [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.get_controller() is not None][0]


def held(p):
    return p.get_component_by_class(unreal.COMP_PrisonerStash).get_editor_property("is_in_solitary_cell")


def put(p, at):
    p.set_actor_location(at, False, True)


def guards(k=0):
    return T.actors(k, unreal.AI_GuardPatrol)


def on_beat():
    return {str(g.get_beat()): g for g in guards() if str(g.get_beat()) != "None"}


def s_posts():
    S["g"] = on_beat()
    T.check("three guards on the island, each with his beat", sorted(S["g"]) == ["Farm", "Pier", "Works"], str(sorted(S["g"])))


def s_provoke():
    w = S["g"]["Works"]
    S["w"] = w
    f = w.get_actor_forward_vector()
    put(host(), w.get_actor_location() + f * 700.0 + V(0, 0, 60))
    S["from"] = w.get_actor_location()


def s_chase():
    S["w"].provoke_by_prisoner(host())
    S["others"] = lambda: [g for g in guards() if g != S["w"] and g.get_editor_property("is_alerted")]


def chases():
    return S["w"].get_editor_property("is_alerted") and S["w"].get_velocity().length() > 250.0


def s_vanish():
    T.capture(1, S["w"].get_actor_location() + V(500, 500, 160), S["w"].get_actor_location() + V(0, 0, 30), "chase")
    S["last"] = host().get_actor_location()
    put(host(), YARD)
    S["t"] = now()


def searches():
    return S["w"].is_searching()


def s_searching():
    d = (S["w"].get_actor_location() - S["last"]).length()
    T.check("he searches where he saw him last, not where he is", d < 1800.0, "%.0f cm, after %.1f s" % (d, now() - S["t"]))


def gave_up():
    return not S["w"].get_editor_property("is_alerted")


def s_gave_up():
    T.check("he gives up after a while", now() - S["t"] < 45.0, "%.1f s" % (now() - S["t"]))


# ------------------------------------------------------------------ the night

def s_evening():
    T.gm().advance_phase()
    mine = [g for g in guards() if g.get_actor_location().z < 100.0 and str(g.get_beat()) == "None"]
    way = mine[0].get_editor_property("patrol_waypoints")
    S["deep"] = way[len(way) // 2] + V(0, 0, 100)


def s_night(a, b):
    def f():
        while T.gs(0).get_editor_property("current_phase") != EP.EVENING_BRIDGE_CHECK:
            T.gm().advance_phase() # a stay in the cell is longer than an evening
        put(host(), a() if callable(a) else a)
        put(guest(), b() if callable(b) else b)
        T.gm().advance_phase()
        S["t"] = now()
    return f


def gate(k):
    return T.actors(k, unreal.DormBridgeGate)[0].get_editor_property("is_locked")


def s_counting():
    for k in (0, 1):
        T.check("%s: he is counted down" % T.side(k), any("KOĞUŞ" in str(x.get_text()) for x in texts(k)), "")
    T.check("the gate stays open for them", not gate(0) and not gate(1))
    T.shot(0, "countdown")


def texts(k):
    root = T.hud(k).get_path_name() + "."
    return [x for x in unreal.ObjectIterator(unreal.TextBlock) if x.get_path_name().startswith(root)]


def both_held():
    if now() > S.get("said", 0.0) + 3.0:
        S["said"] = now()
        for who, p in (("host", host()), ("guest", guest())):
            a = p.get_actor_location()
            T.log("  %4.1f s %s %s at %d %d %d, held %s, tased %s" % (now() - S["t"], who, p.get_name(), a.x, a.y, a.z, held(p), p.get_editor_property("is_tased")))
    return held(host()) and held(guest())


def s_held():
    T.check("both are in their cells soon after the 30 seconds", 29.0 < now() - S["t"] < 42.0, "%.1f s" % (now() - S["t"]))
    T.check("the gate is locked behind them", gate(0))


def s_home():
    put(guest(), YARD)
    S["t2"] = now()


def counted(k):
    def on(x):
        while x:
            if T.ename(x.get_visibility()) not in T.VISIBLE:
                return False
            x = x.get_parent()
        return True
    return any("KOĞUŞ ADASINA" in str(x.get_text()) and on(x) for x in texts(k))


def s_only_him():
    T.check("only the one who is out is still counted down", counted(0) and not counted(1), "%s %s" % (counted(0), counted(1)))


def s_left_alone():
    T.check("the one who came back is left alone", not held(guest()), "")
    T.check("the one on the land is in his cell", held(host()), "")


def lamps():
    """Every guard's light, on both machines: it has shadows, or it ends at the wall"""
    for k in (0, 1):
        for g in guards(k):
            for l in g.get_components_by_class(unreal.SpotLightComponent):
                if not l.is_visible():
                    continue
                S["lamp"][0] += 1
                S["lamp"][1] += bool(l.get_editor_property("cast_shadows"))
                a = l.get_world_location()
                b = a + unreal.MathLibrary.get_forward_vector(unreal.Rotator(0, 0, l.get_world_rotation().yaw)) * 1500.0
                h = unreal.SystemLibrary.line_trace_single(T.world(k), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [g], unreal.DrawDebugTrace.NONE, True)
                if h and not l.get_editor_property("cast_shadows"):
                    t = h.to_tuple()
                    if t[6].z < 0.5 and not isinstance(t[9], unreal.Pawn):
                        S["far"] = S.get("far", 0) + (l.attenuation_radius - t[3] > 250.0)
                        if l.attenuation_radius - t[3] > 250.0:
                            n = "%s: %s" % ("client" if k else "server", t[9].get_actor_label() if t[9] else "?")
                            S.setdefault("what", {})[n] = S.get("what", {}).get(n, 0) + 1
                        S["walls"] = S.get("walls", 0) + 1
                        S["lamp"][2] = max(S["lamp"][2], l.attenuation_radius - t[3])
                        S["seen"].add(round(l.attenuation_radius / 100.0))
    return now() - S["t"] > 60.0


def s_lamps():
    T.log("lamps: %s, radii %s" % (S["lamp"], sorted(S["seen"])))
    T.log("walls in the light: %s, light goes on behind them: %s %s" % (S.get("walls"), S.get("far"), S.get("what")))
    T.check("on each machine at most one light has shadows", S["lamp"][1] * 4 <= S["lamp"][0], str(S["lamp"]))


def s_next_day():
    for _ in range(2):
        T.gm().advance_phase()
    for p in (host(), guest()):
        T.gm().release_from_solitary(p) if hasattr(T.gm(), "release_from_solitary") else None


steps = [
    (4.0, s_posts), (0.5, s_provoke), (0.3, s_chase), ("until", 5.0, chases, "he runs after him"), (0.6, s_vanish),
    ("until", 25.0, searches, "he searches"), (0.1, s_searching), ("until", 40.0, gave_up, "he gives up"), (0.1, s_gave_up),
    (1.0, s_evening), (2.0, s_night(V(-10250, -6600, 40), lambda: S["deep"])), (5.0, s_counting),
    ("until", 45.0, both_held, "both in their cells"), (0.2, s_held), ("until", 70.0, lamps, "the lamps were looked at"), (0.1, s_lamps),
    (1.0, s_next_day), ("until", 170.0, lambda: not held(host()) and not held(guest()), "they are let out"),
    (2.0, s_night(V(-6800, -11400, 700), V(-1500, -3000, 720))), (12.0, s_home), (5.0, s_only_him), ("until", 45.0, lambda: held(host()), "the one on the farm in his cell"),
    (0.5, s_left_alone),
]
T.run("g337_guards", steps)

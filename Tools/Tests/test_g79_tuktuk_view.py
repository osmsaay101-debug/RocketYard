# G-79 - the other half: the HOST drives, a prisoner stands on the bed, a guard and a prisoner in the way, night light, pictures, and
# the frame time with the loaded tuktuk 3 m in front of the camera against the same view without it.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g79_tuktuk_view.py
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
S = {"ms": {"with": [], "without": []}}


def tuk(k):
    return T.actors(k, unreal.Tuktuk)[0]


def at(x, y, z, k=0):
    return tuk(k).get_actor_transform().transform_location(V(x, y, z))


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def put(k, where):
    unreal.RYTestLibrary.move_later(srv(k), where, 0.0)
    if k:
        unreal.RYTestLibrary.move_later(T.pawn(k), where, 0.0)


def look(k, target, up=64):
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(T.pawn(k).get_actor_location() + V(0, 0, up), target))


def call(k, fn):
    if fn == "Server_TryInteract":
        unreal.RYTestLibrary.press_use_key(T.pawn(k).get_interaction_component())  # [E] or [F], whichever the thing wants (G-94)
        return
    unreal.RYTestLibrary.call_later(T.pawn(k).get_interaction_component(), fn, 0.0)


def s_start():
    tuk(0).debug_put(V(-1700, -6200, 700), 95)                      # flat, open road
    for iid, n in (("Wood", 12), ("Hay", 10), ("Fish", 6), ("Stone", 5)):
        tuk(0).debug_load(iid, n)


def s_view():
    put(0, at(330, -230, 110))
    put(1, at(-900, -500, 110))


def measure(label):
    def begin():
        tuk(0).set_actor_hidden_in_game(label == "without")
        tuk(1).set_actor_hidden_in_game(label == "without")
        look(0, at(-20, 0, 80))

    def f():
        u = unreal.RYTestLibrary.get_unit_times_ms()
        S["ms"][label].append((u.x, u.y, u.w))
    return [(0.1, begin), (1.0, lambda: None)] + [(0.03, f) for _ in range(50)]


def c_ms():
    T.shot(0, "loaded_eye")
    med = {k: [sorted(r[i] for r in v)[len(v) // 2] for i in range(3)] for k, v in S["ms"].items()}
    T.check("frame time with the loaded tuktuk before the camera (two windows)", all(med["with"][i] - med["without"][i] < 0.6 for i in range(3)),
            "game / draw / GPU ms: without %s, with %s" % tuple(" / ".join("%.2f" % x for x in med[k]) for k in ("without", "with")))


def s_pics():
    T.capture(0, at(300, -300, 190), at(-20, 0, 80), "day_front")
    T.capture(0, at(-380, 230, 230), at(-60, 0, 80), "day_bed")
    put(0, at(30, -150, 100))
    put(1, at(-100, 0, 175))


def c_driver():
    T.check("host drives, without a tool in his hands", srv(0).is_seated() and T.pawn(0).get_equipped_tool_slot() == 0, "")
    T.shot(0, "driver_eye")
    S["off0"] = tuk(0).get_actor_transform().inverse_transform_location(srv(1).get_actor_location())
    S["n"], S["worst"], S["seat"] = 0, 0.0, 0.0


def drive(gas, turn, seconds):
    def f():
        now = unreal.GameplayStatics.get_time_seconds(T.world(0))
        S.setdefault("end", now + seconds)
        tuk(0).add_local_wish(unreal.Vector2D(turn, gas))
        g, h = tuk(1), tuk(0)
        S["worst"] = max(S["worst"], (g.get_actor_location() - h.get_actor_location()).length())
        S["top"] = max(S.get("top", 0), h.get_speed())
        if gas == 1 and now > S["end"] - 1 and not S.get("way"):
            S["way"] = True
            T.shot(0, "on_the_way")
        if now > S["end"]:
            S.pop("end")
            return True
        return False
    return ("until", seconds + 5, f, "drive %s %s" % (gas, turn))


def c_ride():
    off = [t.get_actor_transform().inverse_transform_location(p.get_actor_location()) for t, p in ((tuk(0), srv(1)), (tuk(1), T.pawn(1)))]
    T.check("the prisoner who stands on the bed rides along (server and his own view)", all(abs(o.y) < 75 and -185 < o.x < 0 and o.z > 60 for o in off),
            "before %s, after %s; guest's picture of the tuktuk at most %.0f cm behind at %.0f cm/s" % (S["off0"], off, S["worst"], S["top"]))
    T.capture(1, at(250, 330, 190, 1), at(-40, 0, 90, 1), "bed_rider_guest_view")


def s_people():
    tuk(0).debug_put(V(-1700, -6200, 700), 95)
    S["guard"] = sorted(T.actors(0, unreal.AI_GuardPatrol), key=lambda g: (g.get_actor_location() - tuk(0).get_actor_location()).length())[0]
    S["guard"].set_actor_location(at(500, 20, 120), False, True)
    put(1, at(900, -20, 120))
    S["me"] = None


def s_hit():
    S["me"] = (srv(1).get_actor_location(), S["guard"].get_actor_location(), srv(1).get_actor_location().z)


def c_hit():
    d = [(a.get_actor_location() - b).length() for a, b in ((srv(1), S["me"][0]), (S["guard"], S["me"][1]))]
    p, g = [tuk(0).get_actor_transform().inverse_transform_location(a.get_actor_location()) for a in (srv(1), S["guard"])]
    T.check("a prisoner and a guard in the way are pushed aside, the tuktuk drives on", d[0] > 100 and d[1] > 60 and S["top"] > 500 and all(abs(o.y) > 75 or o.x < -185 for o in (p, g)), "prisoner %.0f cm, guard %.0f cm; from the tuktuk they are now at %s, %s" % (d[0], d[1], p, g))


def s_night():
    gs = T.gs(0)
    gs.set_editor_property("current_phase", unreal.DayPhase.NIGHT)


def c_night():
    lights = [tuk(k).get_component_by_class(unreal.SpotLightComponent).is_visible() for k in (0, 1)]
    T.check("the headlight is on at night with a driver", lights == [True, True], str(lights))
    T.capture(0, at(420, -420, 230), at(120, 0, 60), "night")
    T.shot(0, "driver_night")


T.run("g79_tuktuk_view", [(1.0, s_start), (0.5, s_view), (1.5, lambda: None)] + measure("without") + measure("with") + measure("without") + measure("with") + [
    (0.1, c_ms), (0.3, s_pics), (0.9, lambda: look(0, at(30, -30, 60))), (0.4, lambda: call(0, "Server_TryInteract")), (1.0, c_driver), (0.6, lambda: None),
    drive(1, 0, 3.0), drive(0.6, 1, 2.0), drive(-1, 0, 1.6), drive(0, 0, 1.0), (0.1, c_ride), (0.2, s_people), (0.8, s_hit), drive(1, 0, 2.6), (0.3, c_hit),
    (0.1, s_night), (1.0, c_night), (0.8, lambda: None)])

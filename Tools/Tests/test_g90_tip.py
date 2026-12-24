# G-90 - the tuktuk falls onto its side in a sharp turn at speed: when does it, when not; the load and the riders come off, nothing is
# lost, [E] sets it up again. G-146: the fuller the bed, the better it holds the road; heaped full it does not fall on flat ground. The guest drives (the slower case), the host watches.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g90_tip.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
ROAD, YAW = V(-1620, -7900, 700), 95   # flat, open road; nothing in the way of the widest turn
S = {}


def tuk(k=0):
    return T.actors(k, unreal.Tuktuk)[0]


def at(x, y, z):
    return tuk().get_actor_transform().transform_location(V(x, y, z))


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def put(k, where):
    unreal.RYTestLibrary.move_later(srv(k), where, 0.0)
    if k:
        unreal.RYTestLibrary.move_later(T.pawn(k), where, 0.0)


def look(k, target):
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(T.pawn(k).get_actor_location() + V(0, 0, 64), target))


def use(k):
    unreal.RYTestLibrary.press_use_key(T.pawn(k).get_interaction_component())


def goods():
    return T.actors(0, unreal.CaveOddity)


def turn(label, speed, wheel, falls, picture=False):
    """Straight ahead up to this speed, then the turn key for 4 s"""
    def begin():
        tuk().debug_put(ROAD, YAW)
        S.update(t0=None, v=0.0, top=0.0, tip=0.0, down=False, gap=0.0, shot=False)

    def drive():
        t, now = tuk(1), unreal.GameplayStatics.get_time_seconds(T.world(1))
        fast = t.get_speed() >= speed
        if S["t0"] is None and fast:
            S["t0"], S["v"] = now, tuk().get_speed()
        on = S["t0"] is not None
        S["top"] = max(S["top"], t.get_speed())
        t.add_local_wish(unreal.Vector2D(wheel if on else 0.0, 0.0 if on and tuk().get_speed() > speed + 5 else 1.0))
        S["tip"] = max(S["tip"], abs(tuk().get_tip()), key=abs)
        S["gap"] = max(S["gap"], abs(tuk().get_tip() - t.get_tip()))
        S["down"] = S["down"] or tuk().is_on_its_side()
        if picture and not S["shot"] and abs(tuk().get_tip()) > 45:
            S["shot"] = True
            T.capture(0, at(500, -500, 330), at(0, 0, 60), "falling")
        return on and (now - S["t0"] > 4.0 or abs(tuk().get_tip()) > 81)

    def end():
        T.check("%s: %s" % (label, "falls onto its side" if falls else "stays on its wheels"), S["down"] == falls,
                "top %.0f, turned at %.0f cm/s, leaned %.0f deg, guest and host apart by at most %.0f deg" % (S["top"], S["v"], S["tip"], S["gap"]))
    return [(0.05, begin), (0.4, lambda: None), ("until", 12, drive, label), (0.05, end)]


def s_seat():
    tuk().debug_put(ROAD, YAW)


def s_beside():
    put(1, at(30, -150, 100))
    put(0, at(30, 150, 100))
    for k in (0, 1):
        unreal.RYTestLibrary.call_later(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 0", 0.0)


def s_look():
    look(1, at(30, -30, 60))
    look(0, at(30, 30, 60))


def s_load():
    for n, c in (("Wood", 12), ("Hay", 10), ("Fish", 6), ("Stone", 6)):
        tuk().debug_load(n, c)


def s_little():
    for p in goods():
        p.destroy_actor()
    tuk().debug_load("Stone", 1)


def c_little():
    S["had"] = {p.get_path_name() for p in goods()}
    S["beside"] = set()
    T.check("one piece on the bed", tuk().count_load() == 1 and len(goods()) == 1, "%d of %d" % (tuk().count_load(), len(goods())))


def c_load():
    S["had"] = {p.get_path_name() for p in goods()}
    S["beside"] = {p.get_path_name() for p in goods() if p.get_attach_parent_actor() is None}   # stays where it was loaded
    T.check("the bed is heaped full (what finds no room falls beside it)", tuk().count_load() >= 30 and len(goods()) == 34, "%d of %d" % (tuk().count_load(), len(goods())))


def c_down():
    T.check("the bed is empty and every piece still exists", tuk().count_load() == 0 and S["had"] == {p.get_path_name() for p in goods()}, "bed %d, %d of %d pieces" % (tuk().count_load(), len(goods()), len(S["had"])))
    T.check("both riders are off and on their feet", not srv(0).is_seated() and not srv(1).is_seated() and all((srv(k).get_actor_location() - tuk().get_actor_location()).length() < 700 for k in (0, 1)),
            str([str(srv(k).get_actor_location() - tuk().get_actor_location()) for k in (0, 1)]))


def c_lies():
    z = tuk().get_actor_location().z
    p = [q.get_actor_location() for q in goods() if q.get_path_name() not in S["beside"]]
    T.check("it lies on its side for the guest too", abs(tuk().get_tip()) > 80 and tuk(1).is_on_its_side() and abs(tuk(1).get_tip()) > 80, "%.0f %.0f" % (tuk().get_tip(), tuk(1).get_tip()))
    T.check("the goods lie round it on the ground", all(-250 < q.z - z < 250 and (q - tuk().get_actor_location()).length() < 2500 for q in p),
            "%d pieces, farthest %.0f cm, z %.0f..%.0f" % (len(p), max((q - tuk().get_actor_location()).length() for q in p), min(q.z - z for q in p), max(q.z - z for q in p)))
    T.capture(0, at(0, 0, 60) + V(-520, -520, 420), at(0, 0, 60), "on_its_side")
    side = 1 if tuk().get_tip() > 0 else -1
    a = tuk().get_actor_transform()
    S["roof"] = at(30, 0, 100)
    out = tuk().get_actor_up_vector() * 1.0
    put(1, S["roof"] + V(out.x, out.y, 0) * 230 + V(0, 0, 60))


def s_look2():
    look(1, S["roof"])


def c_up():
    T.check("[E] set it up again", abs(tuk().get_tip()) < 0.1 and not tuk().is_on_its_side() and abs(tuk(1).get_tip()) < 0.1, "%.1f %.1f" % (tuk().get_tip(), tuk(1).get_tip()))
    T.capture(0, at(0, 0, 60) + V(-520, -520, 420), at(0, 0, 60), "up_again")


SEAT = [(0.4, s_beside), (0.8, s_look), (0.4, lambda: use(1)), (0.5, lambda: use(0)), (0.8, lambda: T.check("both sit", srv(0).is_seated() and srv(1).is_seated()))]
WANT = os.environ.get("G90", "")
T.run("g90_tip", [(2.5, s_seat)] + SEAT
      + turn("empty, half turn at full speed", 885, 0.5, False) + turn("empty, full turn at 700", 700, 1.0, False)
      + turn("empty, full turn at full speed", 885, 1.0, True) + [(0.05, s_seat)] + SEAT
      + [(0.1, s_load), (1.5, c_load)] + turn("loaded, gentle turn at top speed", 695, 0.35, False) + turn("loaded, full turn at 580", 580, 1.0, False)
      + turn("heaped full, full turn at top speed", 695, -1.0, False)
      + [(0.05, s_little), (1.0, c_little)] + turn("one piece, full turn at full speed", 875, -1.0, True, True)
      + [(0.3, c_down), (2.5, c_lies), (0.9, s_look2), (0.5, lambda: use(1)), (1.8, c_up)])

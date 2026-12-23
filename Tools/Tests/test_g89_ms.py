# G-89 - what many pieces cost: the same view of the open road with 80 pieces lying before the camera and without, twice in turn.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g89_ms.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
S = {"ms": {}}


def tuk():
    return T.actors(0, unreal.Tuktuk)[0]


def at(x, y, z):
    return tuk().get_actor_transform().transform_location(V(x, y, z))


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def s_start():
    tuk().debug_put(V(-1700, -6200, 700), 95)
    T.gs(0).set_editor_property("current_phase", unreal.DayPhase.DAY)


def s_view():
    for k in (0, 1):
        unreal.RYTestLibrary.move_later(srv(k), at(330, -230 + 160 * k, 110), 0.0)
        if k:
            unreal.RYTestLibrary.move_later(T.pawn(k), at(330, -70, 110), 0.0)


def s_look():
    for k in (0, 1):
        T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(T.pawn(k).get_actor_location() + V(0, 0, 64), at(800, 0, 0)))


def s_pieces():
    kinds = ("Wood", "Hay", "Fish", "Stone")
    for i in range(80):
        it = unreal.InventoryItemData()
        for n, v in dict(item_id=kinds[i % 4], display_name=kinds[i % 4], quantity=1, quota_value=1).items():
            it.set_editor_property(n, v)
        unreal.RYTestLibrary.drop_item_for_test(T.world(0), it, at(600 + 60 * (i // 10), -300 + 62 * (i % 10), 60))


def s_gone():
    for o in T.actors(0, unreal.CaveOddity):
        o.destroy_actor()


def sample(label):
    def f():
        u = unreal.RYTestLibrary.get_unit_times_ms()
        S["ms"].setdefault(label, []).append((u.x, u.y, u.w))
    return [(0.03, f) for _ in range(80)]


def report():
    med = {k: [sorted(r[i] for r in v)[len(v) // 2] for i in range(3)] for k, v in S["ms"].items()}
    n = {k: [(med[k + " 1"][i] + med[k + " 2"][i]) / 2 for i in range(3)] for k in ("80", "none")}
    T.check("80 pieces cost less than 1 ms (two windows open)", all(n["80"][i] - n["none"][i] < 1.0 for i in range(3)),
            "game / draw / GPU ms: " + ", ".join("%s %s" % (k, " / ".join("%.2f" % x for x in v)) for k, v in med.items()))


def c_there():
    n = [len(T.actors(k, unreal.CaveOddity)) for k in (0, 1)]
    T.check("80 pieces lie there for host and guest", n == [80, 80], str(n))
    T.shot(0, "eighty")


STEPS = [(1.5, s_start), (0.5, s_view), (0.8, s_look), (9.0, lambda: None)]  # the first seconds of a session say nothing
for n in ("1", "2"):
    STEPS += [(0.1, s_pieces), (5.0, c_there), (1.0, lambda: None)] + sample("80 " + n) + [(0.1, s_gone), (2.5, lambda: None)] + sample("none " + n)
T.run("g89_ms", STEPS + [(0.1, report)])

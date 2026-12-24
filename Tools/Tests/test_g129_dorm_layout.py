# G-129 - the dorm island stands in the game as the layout editor saved it (Tools/DormEditor/layout.json): what the server spawns
#   (canteen, card and okey table, arm wrestling table), what goes with the building (door, poster, solitary cell, where the players
#   start) and what the map holds (pitches, trees and benches, also the added ones); on the host and on the guest. With RY_GUARD_WALK=1 the dorm's guard is
#   watched for 90 seconds too: he must reach every point of his way.
import json, math, os, sys, unreal
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
sys.path.insert(0, os.path.join(ROOT, "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
LAY = json.load(open(os.path.join(ROOT, "Tools", "DormEditor", "layout.json"), encoding="utf-8"))
BASE = json.load(open(os.path.join(ROOT, "Tools", "DormEditor", "base.json"), encoding="utf-8"))
H = LAY["dorm"]
S = {"near": {}}


def spin(x, y, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return x * c - y * s, x * s + y * c


def at_dorm(x, y):
    """A spot measured when the building stood at (12150, -17500)"""
    ox, oy = spin(x - 12150.0, y + 17500.0, H["turn"])
    return H["x"] + ox, H["y"] + oy


def off(a, x, y):
    p = a.get_actor_location()
    return math.hypot(p.x - x, p.y - y)


def on_dorm_island(a):
    p = a.get_actor_location()
    return 7000 < p.x < 16000 and -21500 < p.y < -11500


def mesh(a):
    c = a.get_component_by_class(unreal.StaticMeshComponent)
    m = c.get_editor_property("static_mesh") if c else None
    return m.get_name() if m else ""


def c_places():
    q = {**{k: LAY[k] for k in ("canteen", "pisti", "okey")}, "arm": LAY["things"]["ArmWrestleTable"]}
    for k in (0, 1):
        for key, cls, yaw in (("canteen", unreal.DormCanteen, None), ("pisti", unreal.PistiTable, 97.0), ("okey", unreal.OkeyTable, 81.0), ("arm", unreal.ArmWrestleTable, 0.0)):
            got = [a for a in T.actors(k, cls) if on_dorm_island(a)]
            d = off(got[0], q[key]["x"], q[key]["y"]) if got else -1
            ok = len(got) == 1 and d < 3
            if ok and yaw is not None:
                ok = abs((got[0].get_actor_rotation().yaw - yaw - q[key]["turn"] + 180) % 360 - 180) < 1
            T.check("%s stands where the editor has it (%s)" % (key, T.side(k)), ok, "%d of them, %.0f cm off, z %.0f" % (len(got), d, got[0].get_actor_location().z if got else 0))
        x, y = at_dorm(12000.0, -16772.0)
        cell = [a for a in T.actors(k, unreal.SolitaryCell)]
        T.check("the solitary cell went with the building (%s)" % T.side(k), len(cell) == 1 and off(cell[0], x, y) < 3)
        for cls in (unreal.DormMainDoor, unreal.DormEscapePoster):
            a = [a for a in T.actors(k, cls) if a.get_class().get_name() == cls.__name__]      # the sheet over the wall's hole is a poster too
            ok = len(a) == 1
            if ok:
                p = a[0].get_actor_location()
                u, v = spin(p.x - H["x"], p.y - H["y"], -H["turn"])
                ok = abs(u) < 560 and abs(v) < 900
            T.check("%s is at the building (%s)" % (cls.__name__, T.side(k)), ok)
        p = T.pawn(k).get_actor_location()
        u, v = spin(p.x - H["x"], p.y - H["y"], -H["turn"])
        T.check("player %d starts at the building, before its door" % k, -480 < u < 870 and 880 < v < 1530 and p.z > 500, "%.0f %.0f: %.0f %.0f %.0f" % (u, v, p.x, p.y, p.z))


def c_map():
    meshes = [(mesh(a), a) for a in T.actors(0, unreal.Actor) if on_dorm_island(a)]
    for name, key in (("SM_Dorm_PitchGround", "football"), ("SM_Dorm_CourtGround", "basketball"), ("SM_Dorm_GymMat", None)):
        q = LAY[key] if key else LAY["gym"]["mat"]
        a = [a for m, a in meshes if m == name]
        T.check("%s stands where the editor has it" % name, len(a) == 1 and off(a[0], q["x"], q["y"]) < 3)
    for k in (0, 1):
        gym = [LAY["gym"][n] for n in ("PullUpBars", "ParallelBars", "Bench", "Sandbag")]
        far = [round(min(off(a, q["x"], q["y"]) for q in gym)) for c in (unreal.GymStation, unreal.GymBag) for a in T.actors(k, c)]
        T.check("the gym's bars, bench and bag are where the editor has them (%s)" % T.side(k), len(far) == 5 and max(far) < 30, str(far))
    like = {t["id"]: t for t in BASE["things"]}
    miss = []
    for k, q in LAY["things"].items():
        t = like.get(q.get("like", k))
        if t and k != "ArmWrestleTable" and not any(m == t["mesh"] and off(a, q["x"], q["y"]) < 3 for m, a in meshes):
            miss.append(k)
    T.check("%d trees, benches, stones and poles stand where the editor has them" % len(LAY["things"]), not miss, str(miss[:8]))


def s_guard():
    S["guard"] = min(T.actors(0, unreal.AI_GuardPatrol), key=lambda g: off(g, 12300.0, -15800.0))
    S["way"] = [(p.x, p.y) for p in S["guard"].get_editor_property("patrol_waypoints")]
    T.check("the guard's way stays in the yard", all(8880 < x < 13450 and -18450 < y < -14220 for x, y in S["way"]), str([(round(x), round(y)) for x, y in S["way"]]))


def per_tick(dt):
    if "guard" in S:
        for i, (x, y) in enumerate(S["way"]):
            S["near"][i] = min(S["near"].get(i, 1e9), off(S["guard"], x, y))


def c_guard():
    T.check("the guard reached every point of his way", all(d < 200 for d in S["near"].values()), str({i: round(d) for i, d in S["near"].items()}))


def s_gate():
    T.capture(0, V(9000.0, -14250.0, 1500.0), V(11400.0, -16700.0, 440.0), "avlu_kapidan")


def s_tables():
    T.capture(0, V(13350.0, -15900.0, 1200.0), V(10600.0, -14600.0, 440.0), "avlu_masalar")


def s_house():
    T.capture(0, V(11100.0, -15200.0, 1100.0), V(12300.0, -17600.0, 480.0), "avlu_kogus")


unreal.register_slate_post_tick_callback(per_tick)
T.run("g129_dorm_layout", [(4.0, c_places), (0.5, c_map), (0.5, s_guard), (1.0, s_gate), (2.0, s_gate), (0.2, s_tables), (2.0, s_tables), (0.2, s_house), (2.0, s_house)] + ([(90.0, c_guard)] if os.environ.get("RY_GUARD_WALK") else []))

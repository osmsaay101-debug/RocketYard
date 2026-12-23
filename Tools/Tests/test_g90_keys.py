# G-90 - the tuktuk driven as on a keyboard: the gas key stays down, a turn key is down all the way or not at all. The roads must be
# possible like that without falling over, empty and loaded; how long a turn key may be held at top speed is measured. And the view
# must be level again whatever the tuktuk stood on.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g90_keys.py        G90=roads / hold / view: only that part
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
FLAT, YAW = V(-1700, -6200, 700), 95   # open road
ROADS = {
    "bridge": [(2850, -14300), (3300, -14300), (3800, -14300), (4600, -14400), (6000, -14400), (8500, -14400)],
    "main road": [(3000, -13450), (1800, -13000), (200, -11500), (-450, -10800), (-1500, -10500), (-3600, -10400), (-5600, -10200)],
    "north road": [(-1500, -10500), (-1650, -8000), (-1750, -5600), (-1800, -3200), (-1800, 0)],
    "east road": [(-1500, -10500), (200, -9200), (960, -8550)],
}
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
    unreal.RYTestLibrary.call_later(T.pawn(k).get_interaction_component(), "Server_TryInteract", 0.0)


def beside():
    put(0, at(30, -150, 100))
    put(1, at(30, 150, 100))
    for k in (0, 1):
        unreal.RYTestLibrary.call_later(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 0", 0.0)


def looks():
    look(0, at(30, -30, 60))
    look(1, at(30, 30, 60))


SIT = [(0.5, beside), (0.7, looks), (0.5, lambda: use(0)), (0.7, lambda: use(1)), (0.5, lambda: T.check("both sit", srv(0).is_seated() and srv(1).is_seated()))]


def now():
    return unreal.GameplayStatics.get_time_seconds(T.world(0))


def keys(turn, gas=1.0):
    tuk().add_local_wish(unreal.Vector2D(turn, gas))


# ---------------------------------------------------------------- the roads, gas key always down

def road(name, load):
    pts = ROADS[name]

    def begin():
        yaw = math.degrees(math.atan2(pts[1][1] - pts[0][1], pts[1][0] - pts[0][0]))
        tuk().debug_put(V(pts[0][0], pts[0][1], 700), yaw)
        S.update(i=1, t0=now(), key=0.0, lean=0.0, top=0.0, held=0.0, longest=0.0, last=now(), fell=None, slow=0.0)

    def drive():
        t = tuk()
        p, dt = t.get_actor_location(), now() - S["last"]
        S["last"] = now()
        x, y = pts[S["i"]]
        if math.hypot(x - p.x, y - p.y) < 420:
            S["i"] += 1
            if S["i"] >= len(pts):
                return True
            x, y = pts[S["i"]]
        err = (math.degrees(math.atan2(y - p.y, x - p.x)) - t.get_actor_rotation().yaw + 180) % 360 - 180
        # A finger on a key: down when he is well off, up again when it points there
        S["key"] = (1.0 if err > 0 else -1.0) if abs(err) > (3 if S["key"] else 8) else 0.0
        S["held"] = S["held"] + dt if S["key"] else 0.0
        S["longest"] = max(S["longest"], S["held"])
        keys(S["key"])
        S["lean"], S["top"] = max(S["lean"], abs(t.get_tip())), max(S["top"], t.get_speed())
        S["slow"] = S["slow"] + dt if t.get_speed() < 60 and now() - S["t0"] > 1.5 else 0.0
        if t.is_on_its_side():
            S["fell"] = "%.0f %.0f at %.0f cm/s" % (p.x, p.y, t.get_speed())
        return S["fell"] is not None or S["slow"] > 1.5

    def end():
        T.check("%s, %s, gas key always down: driven to the end on its wheels" % (name, load), S["fell"] is None and S["i"] >= len(pts),
                "%s, point %d of %d, top %.0f cm/s, leaned at most %.0f deg, turn key held %.1f s at the longest, %.1f s"
                % ("fell at " + S["fell"] if S["fell"] else "against something" if S["slow"] > 1.5 else "arrived", S["i"], len(pts), S["top"], S["lean"], S["longest"], now() - S["t0"]))
    return [(0.05, begin), ("until", 40, drive, name), (0.05, end)]


def s_load(n):
    def f():
        for name, c in (("Wood", n // 3), ("Hay", n // 3), ("Fish", n - 2 * (n // 3))):
            tuk().debug_load(name, c)
    return f


# ---------------------------------------------------------------- one turn key, held

def hold(label, speed, seconds, falls, way=1.0, start=FLAT):
    """At this speed the turn key goes down for so many seconds, the gas key keeps the speed"""
    def begin():
        tuk().debug_put(start, YAW)
        S.update(t0=None, lean=0.0, v=0.0, yaw=0.0, down=None)

    def drive():
        t = tuk()
        if S["t0"] is None and t.get_speed() >= speed:
            S["t0"], S["v"], S["yaw"] = now(), t.get_speed(), t.get_actor_rotation().yaw
        since = now() - S["t0"] if S["t0"] is not None else -1.0
        keys(way if 0 <= since < seconds else 0.0, 1.0 if t.get_speed() < speed + 15 else 0.0)
        S["lean"] = max(S["lean"], abs(t.get_tip()))
        if t.is_on_its_side() and S["down"] is None:
            S["down"] = since
        return since > seconds + 0.8 or S["down"] is not None

    def end():
        T.check("%s: %s" % (label, "falls onto its side" if falls else "stays on its wheels"), (S["down"] is not None) == falls,
                "at %.0f cm/s, leaned %.0f deg, turned %.0f deg%s" % (S["v"], min(S["lean"], 90), abs((tuk().get_actor_rotation().yaw - S["yaw"] + 180) % 360 - 180), (", at %s" % tuk().get_actor_location()) if S["down"] is None else ", over after %.1f s" % S["down"]))
    return [(0.05, begin), ("until", 12, drive, label), (0.05, end)]


# ---------------------------------------------------------------- the view

def rolls():
    return [abs(r) for k in (0, 1) for r in (T.pc(k).get_control_rotation().roll, T.pc(k).get_editor_property("player_camera_manager").get_camera_rotation().roll, T.pawn(k).get_actor_rotation().roll)]


def level(what, body=True):
    def f():
        r = rolls()
        T.check("%s: the view of both is level" % what, max(r if body else r[:2] + r[3:5]) < 0.1, "tuktuk rolled %.1f deg; view, camera, body: %s" % (tuk().get_actor_rotation().roll, [round(x, 2) for x in r]))
    return f


def off():
    for k in (0, 1):
        unreal.RYTestLibrary.call_later(T.pawn(k).get_interaction_component(), "Server_LeaveTuktuk", 0.0)


def s_askew():
    tuk().debug_put(V(-6000, -11000, 900), 0)   # stands askew by 2 deg here: that much stayed in the view for good


def s_raise():
    side = tuk().get_actor_up_vector()
    S["roof"] = at(30, 0, 100)
    put(0, S["roof"] + V(side.x, side.y, 0) * 230 + V(0, 0, 60))


OPEN = [(-1.0, FLAT), (1.0, V(-1620, -7900, 700)), (-1.0, V(-1620, -7900, 700))][int(os.environ.get("G90_OPEN", "0"))]   # nothing in the way of the wide turn
part = os.environ.get("G90", "")
steps = [(2.0, lambda: tuk().debug_put(FLAT, YAW))]
if part in ("", "view"):
    steps += [(0.4, s_askew)] + SIT + [(0.2, level("sitting where it stands askew", False)), (0.2, off), (1.0, level("off again"))]
if part in ("", "roads", "hold", "empty"):
    steps += [(0.4, lambda: tuk().debug_put(FLAT, YAW))] + SIT
if part in ("", "hold", "empty"):
    steps += hold("empty, a turn key for 1 s at full speed", 885, 1.0, False) + hold("empty, a turn key held at 750", 750, 3.0, False) + hold("empty, a turn key held at full speed", 885, 5.0, True, *OPEN)
    steps += [(1.0, lambda: tuk().debug_put(FLAT, YAW))] + SIT
if part in ("", "roads"):
    for n in ROADS:
        steps += road(n, "empty")
    steps += [(0.3, s_load(24))]
    for n in ("main road", "north road", "east road"):
        steps += road(n, "loaded")
if part in ("", "hold", "empty"):
    steps += ([(0.3, s_load(24))] if part else []) + hold("loaded, a turn key for 1 s at full speed", 745, 1.0, False)
    steps += hold("a turn key held at full speed", 745, 5.0, True)
    steps += [(1.5, level("thrown off")), (0.7, s_raise), (0.3, lambda: look(0, S["roof"])), (0.4, lambda: use(0)), (2.0, lambda: T.check("[E] set it up again", not tuk().is_on_its_side()))]
    steps += SIT + [(0.2, level("in it again, after the fall", False)), (0.2, off), (1.0, level("off again, after the fall"))]
T.run("g90_keys", steps)

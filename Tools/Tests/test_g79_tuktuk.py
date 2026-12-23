# G-79 - the tuktuk: loading, driving (guest = driver, the slower case), the detector at the bridge, the roads, the quota box, the sea.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g79_tuktuk.py
# "Driving" steers with the same wish the move keys give; every road is driven from end to end, at full gas where the way ahead allows it,
# and slowed down in the bends (G-90: at full gas through a bend it falls over, test_g90_tip.py).
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, CAT = unreal.Vector, unreal.ItemCategory
PARK, YAW = V(3400, -13780, 400), 150
ROADS = {
    "bridge": [(2850, -14300), (3300, -14300), (3800, -14300), (4600, -14400), (6000, -14400), (8500, -14400)],
    "main road": [(3400, -13780), (3200, -13560), (1800, -13000), (200, -11500), (-450, -10800), (-1500, -10500), (-3600, -10400), (-5600, -10200)],
    "north road": [(-1500, -10500), (-1650, -8000), (-1750, -5600), (-1800, -3200), (-1800, 0)],
    "to the forest": [(-1750, -5600), (-2700, -5000)],
    "into a tree": [(-2700, -5000), (-3000, -4600), (-3500, -3300)],  # straight through the wood
    "east road": [(-1500, -10500), (200, -9200), (960, -8550)],
}
S = {"gap": 0.0, "jump": 0.0}


def tuk(k):
    a = T.actors(k, unreal.Tuktuk)
    return a[0] if a else None


def at(x, y, z):
    return tuk(0).get_actor_transform().transform_location(V(x, y, z))


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def stash(k):
    return srv(k).get_stash_component()


def item(iid, qty, cat=CAT.LEGAL_QUOTA):
    it = unreal.InventoryItemData()
    for n, v in dict(item_id=iid, display_name=iid, category=cat, quantity=qty, base_value=10, quota_value=1).items():
        it.set_editor_property(n, v)
    return it


def put(k, where):
    unreal.RYTestLibrary.move_later(srv(k), where, 0.0)
    if k:
        unreal.RYTestLibrary.move_later(T.pawn(k), where, 0.0)


def look(k, target):
    eye = T.pawn(k).get_actor_location() + V(0, 0, 64)
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, target))


def call(k, fn):
    if fn == "Server_TryInteract":
        unreal.RYTestLibrary.press_use_key(T.pawn(k).get_interaction_component())  # [E] or [F], whichever the thing wants (G-94)
        return
    unreal.RYTestLibrary.call_later(T.pawn(k).get_interaction_component(), fn, 0.0)


def seat(k, side=0):
    p = [a for a in T.actors(side, unreal.CH_Prisoner) if a.player_state and a.player_state.get_player_name() == srv(k).player_state.get_player_name()][0]
    o = tuk(side).get_actor_transform().inverse_transform_location(p.get_actor_location())
    return -1 if not p.is_seated() else 0 if o.y < 0 else 1


# ---------------------------------------------------------------- steps
def s_there():
    for k in (0, 1):
        t = tuk(k)
        T.check("%s: the tuktuk stands at its place" % ("host", "guest")[k], t is not None and (t.get_actor_location() - PARK).length() < 60, str(t and t.get_actor_location()))
    for iid, n in (("Wood", 9), ("Hay", 7), ("Fish", 5), ("Stone", 4)):
        tuk(0).debug_load(iid, n)
    stash(0).add_contraband_item(item("GoldWatch", 1, CAT.CONTRABAND))
    put(1, at(30, -150, 100))
    put(0, at(-95, -160, 100))


def s_aim():
    look(1, at(30, -30, 60))


def s_use():
    call(1, "Server_TryInteract")


def c_loaded():
    T.check("guest sits at the handlebar (host's and his own view)", seat(1) == 0 and seat(1, 1) == 0, "%s %s" % (seat(1), seat(1, 1)))
    T.check("host and guest see 25 pieces on the bed", tuk(0).count_load() == 25 and tuk(1).count_load() == 25, "%d %d" % (tuk(0).count_load(), tuk(1).count_load()))


def pics(name):
    def f():
        T.capture(0, at(330, -330, 200), at(-20, 0, 80), name + "_front")
        T.capture(0, at(-420, 260, 230), at(-60, 0, 80), name + "_rear")
    return f


def s_passenger():
    put(0, at(30, 150, 100))


def c_passenger():
    T.check("host sits beside the driver", seat(0) == 1, str(seat(0)))
    T.shot(0, "passenger_eye")


def blocker():
    a = tuk(0).get_actor_transform()
    lo, hi = a.transform_location(V(-12, 0, 98)), a.transform_location(V(40, 0, 98))
    r = unreal.SystemLibrary.box_trace_single_by_profile(T.world(0), lo, hi, V(158, 76, 44), a.rotation.rotator(), "Pawn", False,
                                                         T.actors(0, unreal.Character) + [tuk(0)], unreal.DrawDebugTrace.NONE, True)
    h = r.to_tuple() if r else None
    return h[9].get_actor_label() if h and h[9] else "-"


def go(name):
    pts = ROADS[name]

    def begin():
        a, b = pts[0], pts[1]
        tuk(0).debug_put(V(a[0], a[1], 470), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
        S.update(i=1, t0=None, slow=0.0, last=None, top=0.0, gap=0.0, tilt=0.0, lean=0.0, took=0, freed=0.0, back=0.0, bumps=[])

    def drive():
        t, now = tuk(1), unreal.GameplayStatics.get_time_seconds(T.world(1))
        p, r = t.get_actor_location(), t.get_actor_rotation()
        S["t0"] = S["t0"] or now
        dt = now - (S["last"] or now)
        S["last"] = now
        x, y = pts[S["i"]]
        if math.hypot(x - p.x, y - p.y) < 200:
            S["i"] += 1
            if S["i"] >= len(pts):
                S["took"] = now - S["t0"]
                return True
            x, y = pts[S["i"]]
        err = (math.degrees(math.atan2(y - p.y, x - p.x)) - r.yaw + 180) % 360 - 180
        # as a player does it: against something, back away for a moment with the wheel turned the other way, then on
        if S["slow"] > 0.7:
            S["slow"], S["back"] = 0.0, now + 1.6
            S["bumps"].append(blocker())
            S["hit_at"] = tuk(0).get_actor_location()
        if S["bumps"]:
            S["freed"] = max(S["freed"], (tuk(0).get_actor_location() - S["hit_at"]).length())
            if name == "into a tree" and now > S["back"]:
                return True
        turn = max(-1, min(1, err / 14))
        t.add_local_wish(unreal.Vector2D(1.0 if now < S["back"] and turn <= 0 else -1.0 if now < S["back"] else turn, -1.0 if now < S["back"] else 1.0 if abs(err) < 10 or t.get_speed() < 460 else -1.0 if t.get_speed() > 540 else 0.0))  # G-90: slow in the bends
        S["lean"] = max(S["lean"], abs(tuk(0).get_tip()))  # G-90
        S["top"], S["tilt"] = max(S["top"], t.get_speed()), max(S["tilt"], abs(r.pitch), abs(r.roll))
        if now - S["t0"] > 1:
            S["gap"] = max(S["gap"], (tuk(0).get_actor_location() - p).length())
        S["slow"] = S["slow"] + dt if abs(t.get_speed()) < 60 and now - S["t0"] > 1.5 and now > S["back"] else 0.0
        return len(S["bumps"]) > 4

    def end():
        p = tuk(0).get_actor_location()
        done = S["i"] >= len(pts)
        if name == "into a tree":
            T.check("a tree stops it, and it backs away from there", "Tree" in str(S["bumps"]) and S["freed"] > 150, "%s, backed %.0f cm in 1.6 s" % (S["bumps"], S["freed"]))
            return
        T.check("%s: driven from end to end" % name, done, "%s, point %d of %d, %.1f s, top %.0f cm/s, steepest %.0f deg, guest ahead of the server by at most %.0f cm, at %.0f %.0f %.0f, against %s"
                % ("arrived" if done else "STUCK", S["i"], len(pts), S.get("took", 0), S["top"], S["tilt"], S["gap"], p.x, p.y, p.z, S["bumps"]))
        T.check("%s: it did not fall over, all 25 pieces are still on it" % name, S["lean"] < 30 and tuk(0).count_load() == 25, "leaned at most %.0f deg, bed %d" % (S["lean"], tuk(0).count_load()))
        if not done:
            T.capture(0, p + V(-500, -500, 450), p, "stuck_" + name.replace(" ", "_"))
    return [(0.1, begin), (0.5, lambda: None), ("until", 45, drive, name), (0.05, end)]


def c_detector():
    T.check("the detector at the bridge found the passenger's contraband", stash(0).count_item(True, "GoldWatch") == 0, str(stash(0).count_item(True, "GoldWatch")))


def s_park():
    tuk(0).debug_put(PARK, YAW)


def s_off():
    call(0, "Server_TuktukKey")
    call(1, "Server_LeaveTuktuk")


def c_off():
    T.check("both got off beside it", seat(0) == -1 and seat(1) == -1 and all((srv(k).get_actor_location() - tuk(0).get_actor_location()).length() < 330 for k in (0, 1)),
            "%s" % [str((srv(k).get_actor_location() - tuk(0).get_actor_location())) for k in (0, 1)])
    S["before"] = tuk(0).count_load()
    S["want"] = {n: T.gm().get_remaining_quota(n) for n in ("Wood", "Hay", "Fish", "Stone")}
    box = T.actors(0, unreal.QuotaDropoffActor)[0].get_actor_location()
    put(0, box + V(170, 60, 90))


def s_box():
    look(0, T.actors(0, unreal.QuotaDropoffActor)[0].get_actor_location() + V(0, 0, 25))


def c_quota():
    now = {n: T.gm().get_remaining_quota(n) for n in S["want"]}
    T.check("[E] at the quota box takes the goods from the parked tuktuk", tuk(0).count_load() < S["before"] and sum(now.values()) < sum(S["want"].values()) and tuk(1).count_load() == tuk(0).count_load(),
            "bed %d -> %d, still wanted %s -> %s" % (S["before"], tuk(0).count_load(), S["want"], now))


def s_sea():
    S["load"] = tuk(0).count_load()
    tuk(0).debug_put(V(1800, -13000, 470), 140)


def s_sink():
    tuk(0).debug_put(V(3400, -17500, -150), 0)


def c_sea():
    p = tuk(0).get_actor_location()
    T.log("after the sea at %s" % p)
    T.check("out of the sea it comes back to dry land with its load, not to the quota box", p.z > 100 and tuk(0).count_load() == S["load"], str(p))


STEPS = [
    (3.0, s_there), (0.9, s_aim), (0.5, s_use), (1.0, c_loaded), (0.8, pics("loaded")), (0.1, s_passenger), (0.8, lambda: look(0, at(30, 30, 60))),
    (0.4, lambda: call(0, "Server_TryInteract")), (0.9, c_passenger),
] + go("bridge") + [(0.2, c_detector)] + go("main road") + go("north road") + go("to the forest") + go("into a tree") + go("east road") + [
    (0.2, s_park), (0.8, s_off), (1.0, c_off), (0.8, s_box), (0.3, lambda: call(0, "Server_TryInteract")), (0.8, c_quota),
    (0.1, s_sea), (1.5, s_sink), (3.0, c_sea)]
T.run("g79_tuktuk", STEPS)

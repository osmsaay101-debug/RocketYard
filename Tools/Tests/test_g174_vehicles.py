# G-174 - the mine cart and the tuktuk with a guest at them. The guest pushes the cart up and down the slope, lets go, sets its brake while
# he pushes, rides at the brake; then he drives the tuktuk through a bush and through the same bend with an empty and with a full bed.
#   PIE_EXTRA_ARGS="-PktLag=60" Tools/Tests/run_pie_test.sh Tools/Tests/test_g174_vehicles.py
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L = unreal.Vector, unreal.RYTestLibrary
ROAD, YAW = V(-1620, -7900, 700), 95   # flat, open road (test_g90_tip.py)
S = {}


def now():
    return unreal.GameplayStatics.get_time_seconds(T.world(0))


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def put(k, where):
    L.move_later(srv(k), where, 0.0)
    if k:
        L.move_later(T.pawn(k), where, 0.0)


def look(k, target):
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(T.pawn(k).get_actor_location() + V(0, 0, 64), target))


def use(k):
    L.press_use_key(T.pawn(k).get_interaction_component())   # [E] or [F], whichever the thing wants


def hands(k):
    return T.pawn(k).get_interaction_component()


# ------------------------------------------------------------------------------------------------------------------ the cart
def cart(k=0):
    return T.actors(k, unreal.BrakeCart)[0]


def from_cart(k):
    """The guest in the cart's own space, as machine k sees both"""
    return cart(k).get_actor_transform().inverse_transform_location((srv(1) if k == 0 else T.pawn(1)).get_actor_location())


def s_slope():
    c = cart()
    S["at"] = max(range(1300, 2600, 50), key=lambda a: min(c.get_pull_at(a + d) for d in range(-500, 501, 100)))
    T.log("the slope at %d cm of the track, the hill pulls %.0f cm/s2" % (S["at"], c.get_pull_at(S["at"])))
    c.debug_place_cart(S["at"], False)


def s_stand(uphill):
    put(1, cart().get_push_place(uphill, 5.0))


def s_look_cart():
    look(1, cart(1).get_actor_location() + V(0, 0, 70))


def push(seconds, key_at=None):
    """The guest walks against the cart for so long, and presses [E] once on the way"""
    def begin():
        S.update(t0=now(), a0=cart().get_along(), gap=[[], []], speed=[], apart=[], steps=[], was=None, pressed=None, pushed=0)

    def go():
        t = now() - S["t0"]
        me, c = T.pawn(1), cart(1)
        way = c.get_actor_location() - me.get_actor_location()
        me.add_movement_input(V(way.x, way.y, 0).normal(), 1.0)
        dt = unreal.GameplayStatics.get_world_delta_seconds(T.world(1))
        p = me.get_actor_location()
        if t > 0.7:
            for k in (0, 1):
                S["gap"][k].append(abs(from_cart(k).x) - 129)
            S["speed"].append(cart().get_roll_speed())
            S["apart"].append((cart(0).get_actor_location() - c.get_actor_location()).length())
            if S["was"] is not None and dt > 0:
                S["steps"].append((p - S["was"]).dot(V(way.x, way.y, 0).normal()) / dt)
        S["was"] = p
        if key_at is not None and t > key_at and S["pressed"] is None:
            S["pressed"] = t
            L.press_interact_later(me)
        if S["pressed"] is not None and t > S["pressed"] + 0.8 and "held" not in S:
            S["held"] = cart().get_along()
        return t > seconds

    def forget():
        S.pop("held", None)
    return [(0.02, forget), (0.02, begin), ("until", seconds + 4, go, "push")]


def told():
    med = sorted(S["steps"])[len(S["steps"]) // 2] if S["steps"] else 0
    jerks = sum(1 for v in S["steps"] if v < -60 or v > 420)
    return "%.0f cm in all, %.0f..%.0f cm/s; gap host %.0f..%.0f, guest %.0f..%.0f cm; the two carts %.0f cm apart at most; his own steps %.0f cm/s, %d jerks in %d frames" % (
        cart().get_along() - S["a0"], min(S["speed"]), max(S["speed"]), min(S["gap"][0]), max(S["gap"][0]), min(S["gap"][1]), max(S["gap"][1]), max(S["apart"]), med, jerks, len(S["steps"])), jerks


def c_up():
    text, jerks = told()
    T.check("the guest pushes it uphill, the brake gives way by itself", S["a0"] - cart().get_along() > 200 and not cart().is_brake_set() and max(S["speed"]) < -90, text)
    T.check("he stays at it, without being thrown back and forth", max(S["gap"][0]) < 75 and max(S["gap"][1]) < 40 and min(S["gap"][1]) > -25 and jerks <= 3, text)
    S["let"] = cart().get_along()


def c_stands(name, most=70):
    def begin():
        S["stood"] = cart().get_along()

    def end():
        a, b = cart().get_along(), cart(1).get_along()
        seen = (cart(0).get_actor_location() - cart(1).get_actor_location()).length()
        T.check(name, cart().is_brake_set() and cart(1).is_brake_set() and abs(S["stood"] - S["let"]) < most and abs(a - S["stood"]) < 0.5 and abs(a - b) < 0.5 and seen < 1 and cart().get_roll_speed() == 0,
                "it stood after %.0f cm; in the 4 s after that it moved %.2f cm; host %.1f, guest %.1f cm of the track, %.2f cm apart to look at" % (abs(S["stood"] - S["let"]), abs(a - S["stood"]), a, b, seen))
    return [(1.2, begin), (4.0, end)]


def c_key():
    a = cart().get_along()
    T.check("[E] while he pushes sets the brake on the slope; it holds although he goes on pushing", cart().is_brake_set_by_hand() and cart(1).is_brake_set_by_hand() and abs(a - S.get("held", 1e9)) < 0.5,
            "held at %.1f, now %.1f; by hand: host %s guest %s" % (S.get("held", -1), a, cart().is_brake_set_by_hand(), cart(1).is_brake_set_by_hand()))
    S["let"] = a


def c_key_off():
    text, _ = told()
    T.check("[E] again: it goes on in his hands", not cart().is_brake_set() and cart().get_roll_speed() < -90, text)
    S["let"] = cart().get_along()


def s_again():
    cart().debug_place_cart(S["at"], False)


def c_down():
    text, jerks = told()
    T.check("downhill it goes at his pace and does not run away from him", cart().get_along() - S["a0"] > 200 and max(S["speed"]) < 145 and max(S["gap"][0]) < 75 and max(S["gap"][1]) < 40 and jerks <= 3, text)
    S["let"] = cart().get_along()


def s_step():
    put(1, cart().get_actor_transform().transform_location(V(-185, 0, 92)))


def s_look_step():
    look(1, cart(1).get_actor_transform().transform_location(V(-112, 0, 30)))


def key(down):
    return lambda: L.call_later(hands(1), "Server_CartKey %s" % ("true" if down else "false"), 0.0)


def c_rides():
    T.check("the guest stands at the brake", srv(1).is_seated() and T.pawn(1).is_seated())


def c_rolls():
    T.check("he lets go: it rolls", cart().get_roll_speed() > 60, "%.0f cm/s" % cart().get_roll_speed())
    S["let"] = cart().get_along()


# ---------------------------------------------------------------------------------------------------------------- the tuktuk
def tuk(k=0):
    return T.actors(k, unreal.Tuktuk)[0]


def at(x, y, z):
    return tuk().get_actor_transform().transform_location(V(x, y, z))


def s_road():
    tuk().debug_put(ROAD, YAW)


def s_beside():
    put(1, at(30, -150, 100))
    put(0, at(30, 150, 100))
    for k in (0, 1):
        L.call_later(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 0", 0.0)


def s_look():
    look(1, at(30, -30, 60))
    look(0, at(30, 30, 60))


def s_load():
    for n, c in (("Wood", 12), ("Hay", 10), ("Fish", 6), ("Stone", 6)):
        tuk().debug_load(n, c)


def find_bush():
    """A bush one can drive through on fairly level ground, with nothing else in the way"""
    w, none, vis = T.world(0), unreal.DrawDebugTrace.NONE, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
    plants = [a for a in T.actors(0, unreal.StaticMeshActor) if a.static_mesh_component.static_mesh and "Bush" in a.static_mesh_component.static_mesh.get_name()]
    skip = plants + T.actors(0, unreal.Character) + [tuk()]
    best = None
    for b in plants:
        o, e = b.get_actor_bounds(False)
        for n in range(12):
            d = V(math.cos(math.radians(n * 30)), math.sin(math.radians(n * 30)), 0)
            ground = []
            for s in range(-1000, 801, 100):
                p = o + d * s
                h = unreal.SystemLibrary.line_trace_single(w, V(p.x, p.y, o.z + 500), V(p.x, p.y, o.z - 600), vis, False, skip, none, True)
                h = h.to_tuple() if h else None
                if not h or not h[9]:
                    break
                ground.append(h[5])
            if len(ground) < 19:
                continue
            steep = max(abs(q.z - p.z) for p, q in zip(ground, ground[1:]))
            if best and steep >= best[0]:
                continue
            rot = unreal.Rotator(0, 0, n * 30)
            half = V(60, 90, 40)
            if any(unreal.SystemLibrary.box_trace_single_by_profile(w, p + V(0, 0, 100), q + V(0, 0, 100), half, rot, "Pawn", False, skip, none, True) for p, q in zip(ground, ground[1:])):
                continue
            hit = [h for h in (unreal.SystemLibrary.box_trace_single_by_profile(w, p + V(0, 0, 100), q + V(0, 0, 100), half, rot, "Pawn", False, skip[len(plants):], none, True) for p, q in zip(ground, ground[1:])) if h]
            if hit:
                best = (steep, b, o, d, n * 30, ground, hit[0].to_tuple()[10])
    return best


def s_bush():
    S["bush"] = find_bush()
    if not T.check("there is a bush with free ground on both sides", S["bush"] is not None):
        return
    steep, b, o, d, yaw, ground, comp = S["bush"]
    size = b.get_actor_bounds(False)[1]
    T.log("bush %s at %.0f %.0f, %.0f cm tall, %.0f x %.0f; way %d deg, steepest metre %.0f cm; for a pawn it is solid: %s" % (b.get_actor_label(), o.x, o.y, size.z * 2, size.x * 2, size.y * 2, yaw, steep, comp.get_name()))
    tuk().debug_put(ground[1] + V(0, 0, 20), yaw)
    S.update(t0=None, low=1e9, top=0.0, far=-1e9)


def drive_bush():
    if not S["bush"]:
        return True
    _, b, o, d, yaw, ground, _ = S["bush"]
    S["t0"] = S["t0"] or now()
    tuk(1).add_local_wish(V2(0.0, 1.0))
    p = tuk().get_actor_location() - o
    S["far"] = p.x * d.x + p.y * d.y
    v = tuk().get_speed()
    if S["far"] > -650:
        S["low"] = min(S["low"], v)
    S["top"] = max(S["top"], v)
    return S["far"] > 450 or now() - S["t0"] > 7


def V2(x, y):
    return unreal.Vector2D(x, y)


def c_bush():
    if S["bush"]:
        T.check("the guest drives through the bush without being held up", S["far"] > 450 and S["low"] > 150, "%.0f cm behind its middle after %.1f s, slowest %.0f, fastest %.0f cm/s" % (S["far"], now() - S["t0"], S["low"], S["top"]))


def bend(label):
    def begin():
        s_road()
        S.update(t0=None, v=0.0, slip=[0.0, 0.0], tip=0.0, off=0.0, apart=0.0)

    def go():
        t = tuk(1)
        fast = 885 if label == "empty" else 660
        if S["t0"] is None and t.get_speed() >= fast:
            S["t0"], S["v"] = now(), tuk().get_speed()
        on = S["t0"] is not None
        t.add_local_wish(V2(1.0 if on else 0.0, 1.0))
        for k in (0, 1):
            S["slip"][k] = max(S["slip"][k], abs(tuk(k).get_slip()))
        S["off"] += abs(tuk().get_slip()) * unreal.GameplayStatics.get_world_delta_seconds(T.world(0))
        S["tip"] = max(S["tip"], abs(tuk().get_tip()))
        S["apart"] = max(S["apart"], (tuk(0).get_actor_location() - t.get_actor_location()).length() if on else 0.0)
        return on and now() - S["t0"] > 1.1

    def end():
        S[label] = dict(v=S["v"], slip=list(S["slip"]), off=S["off"], tip=S["tip"])
        T.log("%s bed: into the bend at %.0f cm/s, wheel hard over for 1.1 s: slides %.0f cm/s (host) %.0f (guest), %.0f cm off its line, leans %.1f deg; host and guest %.0f cm apart at most" % (
            label, S["v"], S["slip"][0], S["slip"][1], S["off"], S["tip"], S["apart"]))
    return [(0.05, begin), (0.5, lambda: None), ("until", 12, go, label), (0.05, end)]


def c_bends():
    e, f = S["empty"], S["full"]
    T.check("the full one holds the road better than the empty one", f["slip"][0] < 5 and e["slip"][0] > 40 and f["off"] < e["off"] and f["tip"] <= e["tip"], "slides %.0f / %.0f cm/s, off its line %.0f / %.0f cm, leans %.1f / %.1f deg (empty / full)" % (
        e["slip"][0], f["slip"][0], e["off"], f["off"], e["tip"], f["tip"]))


SEAT = [(0.4, s_beside), (0.9, s_look), (0.5, lambda: use(1)), (0.6, lambda: use(0)), (0.9, lambda: T.check("both sit in the tuktuk", srv(0).is_seated() and srv(1).is_seated()))]
CART = ([(2.5, s_slope), (0.4, lambda: s_stand(True)), (1.2, s_look_cart)]
        + push(3.0) + [(0.0, c_up)] + c_stands("he lets go on the slope: it stands, on both machines")
        + push(3.6, 1.2) + [(0.0, c_key)] + c_stands("nobody near it: it still stands")
        + push(2.0, 0.3) + [(0.0, c_key_off)] + c_stands("hands off again")
        + [(0.1, s_again), (0.4, lambda: s_stand(False)), (1.2, s_look_cart)]
        + push(3.0) + [(0.0, c_down)] + c_stands("he lets go downhill: it stands")
        + [(0.1, s_again), (0.3, s_step), (1.0, s_look_step), (0.4, lambda: use(1)), (0.9, c_rides), (0.1, key(True)), (0.2, key(False)), (2.4, c_rolls), (0.0, key(True))]
        + c_stands("he holds the key: it stands", 130) + [(0.1, key(False))] + [(2.0, lambda: T.check("and it stands when he lets go of the key", cart().is_brake_set() and cart().get_roll_speed() == 0)),
           (0.1, lambda: L.call_later(hands(1), "Server_LeaveCart", 0.0)), (0.6, lambda: T.check("he gets off beside it", not srv(1).is_seated()))])
TUKTUK = ([(0.1, s_road)] + SEAT + [(0.1, s_bush), (0.6, lambda: None), ("until", 9, drive_bush, "bush"), (0.0, c_bush)]
          + bend("empty") + [(0.05, s_road), (0.1, s_load), (1.5, lambda: T.check("the bed is full", tuk().count_load() >= 30, "%d" % tuk().count_load()))] + bend("full") + [(0.1, c_bends)])
T.run("g174_vehicles", CART + TUKTUK, tools=False)

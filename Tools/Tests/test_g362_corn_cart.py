# Rocket Yard - G-362: the corn cart in the field. 2 player PIE (listen server + 1 client).
#   1) It stands at the field's edge on both machines. The host takes it, pushes it through the corn: cobs in the cage, stripped squares on both.
#   2) He throws into a standing basket and onto the tuktuk's bed. A guard is hit: the hat flies, he comes.
#   3) A stone jams it until it is kicked out; a mole is swallowed and shot out again.
#   4) The client pushes it, throws into the host's surroundings; the cage bursts. The next day the field is whole again.
# Run: Tools/Tests/run_pie_test.sh Tools/Tests/test_g362_corn_cart.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

L, V, M = unreal.RYTestLibrary, unreal.Vector, unreal.MathLibrary
S = {}


def srv(k):
    return unreal.GameplayStatics.get_player_controller(T.world(0), k).get_controlled_pawn()


def cart(k=0):
    a = [c for c in T.actors(k, unreal.CornCart) if unreal.SystemLibrary.is_valid(c)]
    return a[0] if a else None


def mode(k=0):
    return T.ename(cart(k).get_mode()).upper()


def fwd(k=0):
    f = cart(k).get_actor_forward_vector()
    return M.normal(V(f.x, f.y, 0))


def look(k, rot):
    srv(k).get_controller().set_control_rotation(rot)
    T.pawn(k).get_controller().set_control_rotation(rot)


def click(k, code, later=0.0):
    L.call_later(T.pawn(k).get_tactile_component(), "Debug_LocalInput %d" % code, later)


def s_setup():
    for k in (0, 1):
        T.pawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)
    T.check("one cart on both machines", len(T.actors(0, unreal.CornCart)) == 1 and cart(1) is not None)
    d = (cart(1).get_actor_location() - cart(0).get_actor_location()).length()
    T.check("... at the same place", d < 5, "%.1f cm, %s" % (d, cart(0).get_actor_location()))
    c = cart()
    c.debug_no_surprises()
    p = c.get_actor_location()
    for k, s in ((0, 0), (1, 160)):
        srv(k).set_actor_location(p - fwd() * 190 + c.get_actor_right_vector() * s + V(0, 0, 110), False, True)
        look(k, M.find_look_at_rotation(srv(k).get_actor_location() + V(0, 0, 60), p + V(0, 0, 60)))


def pics_park():
    p, f, r = cart().get_actor_location(), fwd(), cart().get_actor_right_vector()
    T.capture(0, p - f * 330 + r * 190 + V(0, 0, 190), p + V(0, 0, 60), "park_behind")
    T.capture(1, p + f * 170 + r * 230 + V(0, 0, 150), p + V(0, 0, 60), "park_client")


def take(k):
    L.call_later(cart(), "Interact %s" % srv(k).get_controller().get_path_name(), 0.0)


def start_way():
    S["from"] = cart().get_actor_location()
    S["apart"] = 0.0


def walk(k, far, yaw=None):
    """Forward, where he looks; true when the cart has come so far"""
    me = T.pawn(k)
    rot = me.get_control_rotation()
    me.add_movement_input(M.get_forward_vector(unreal.Rotator(0, 0, rot.yaw if yaw is None else yaw)), 1.0)
    S["apart"] = max(S["apart"], (cart(1).get_actor_location() - cart(0).get_actor_location()).length())
    return (cart().get_actor_location() - S["from"]).length() > far


def side_pic(k, name, d=260, up=150):
    p, f, r = cart(k).get_actor_location(), fwd(k), cart(k).get_actor_right_vector()
    corn = list(T.actors(k, unreal.DenseCornfieldManager)) + list(T.actors(k, unreal.CornStalkHarvestActor))
    T.capture(k, p + r * d + f * 120 + V(0, 0, up), p + V(0, 0, 70), name, corn)  # without the corn: it would stand before the lens


def c_row():
    T.check("cobs in the cage after a row", cart().get_cobs() > 3, "%d cobs, %d squares" % (cart().get_cobs(), cart().debug_count_stripped()))
    T.check("the client sees the same squares stripped", cart(1).debug_count_shown() == cart(0).debug_count_stripped() > 6, "%d / %d" % (cart(1).debug_count_shown(), cart(0).debug_count_stripped()))
    T.check("both machines had it at the same place", S["apart"] < 90, "%.0f cm at the most" % S["apart"])
    side_pic(0, "row_beside")
    p, f = cart().get_actor_location(), fwd()
    T.capture(0, p - f * 420 + V(0, 0, 260), p - f * 60 + V(0, 0, 20), "row_behind")


def basket_before(far, k=0):
    me = srv(k)  # the one who pushes
    f = fwd()
    S["basket"] = L.pop_basket_for_test(me, 0, me.get_actor_location() + f * far + V(0, 0, 10), 1)


def aim_at(k, to, cobs):
    """The pitch that brings a cob from the pipe's end there"""
    me = srv(k)
    f = to - me.get_actor_location()
    yaw = M.find_look_at_rotation(V(0, 0, 0), V(f.x, f.y, 0)).yaw
    v = 650 + (1550 - 650) * min(1.0, cobs / 14.0)
    p = cart().get_actor_location()
    x = V(to.x - p.x, to.y - p.y, 0).length() - 52
    h = to.z - (p.z + 148)
    best, way = 0.0, 1e9
    for i in range(-100, 560):
        a = unreal.MathLibrary.degrees_to_radians(i / 10.0)
        c, s = M.cos(a), M.sin(a)
        t = x / (v * c)
        miss = abs(v * s * t - 490 * t * t - h)
        if miss < way:
            best, way = i / 10.0, miss
    look(k, unreal.Rotator(0, best - 12.0, yaw))


def throw_at(k, target, up, cobs=7):
    cart().debug_fill(cobs, 0)
    aim_at(k, target.get_actor_location() + V(0, 0, up), cobs)
    click(k, 0, 0.12)
    click(k, 1, 0.2)


def c_basket(name="cobs land in the basket"):
    n = cart().debug_inside(S["basket"])
    T.check(name, n >= 2, "%d in it" % n)


def tuktuk():
    a = T.actors(0, unreal.Tuktuk)
    return a[0] if a else None


def put_tuktuk():
    p, f = cart().get_actor_location(), fwd()
    at = p + f * 420
    tuktuk().debug_put(V(at.x, at.y, p.z + 30), cart().get_actor_rotation().yaw)
    S["load"] = tuktuk().count_load()


def bring_guard():
    g = T.actors(0, unreal.AI_GuardPatrol)[0]
    p, f = cart().get_actor_location(), fwd()
    g.set_actor_location(p + f * 380 + V(0, 0, 110), False, True)
    S["guard"] = g


def c_guard():
    T.check("the guard's hat flies on both machines", cart(0).debug_count_hats() == 1 and cart(1).debug_count_hats() == 1, "%d / %d" % (cart(0).debug_count_hats(), cart(1).debug_count_hats()))
    T.check("... and he is after him", S["guard"].get_editor_property("is_alerted"))


def guard_away():
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(V(0, 40000, 600), False, True)
        g.call_off() if hasattr(g, "call_off") else None


def kick(k):
    click(k, 2)
    click(k, 3, 0.1)


def c_moles():
    m = [a for a in T.actors(0, unreal.FarmMole) if unreal.SystemLibrary.is_valid(a)]
    T.check("the mole that was shot out digs itself in", len(m) >= 1, len(m))


def corn_on_ground():
    p = cart().get_actor_location()
    return len([o for o in T.actors(0, unreal.CaveOddity) if (o.get_actor_location() - p).length() < 1500 and o != S.get("basket")])


def ripe():
    p = cart().get_actor_location()
    a = [s for s in T.actors(0, unreal.CornStalkHarvestActor) if s.get_editor_property("has_ripe_cob")]
    return sorted(a, key=lambda s: -(s.get_actor_location() - p).length())


def pick_by_hand():
    s = S["stalk"] = ripe()[0]
    me = srv(1)
    me.set_actor_location(s.get_actor_location() + V(95, 0, 110), False, True)
    look(1, M.find_look_at_rotation(me.get_actor_location() + V(0, 0, 60), s.get_actor_location() + V(0, 0, 110)))


def client_comes():
    L.call_later(T.pawn(1).get_component_by_class(unreal.COMP_PrisonerCarry), "Server_DropHeld", 0.0)  # the cob he pulled off
    srv(1).set_actor_location(cart().get_actor_location() - fwd() * 170 + cart().get_actor_right_vector() * 130 + V(0, 0, 110), False, True)


steps = [
    (9.0, s_setup), (0.6, lambda: T.shot(0, "before_it")), (0.1, pics_park),
    (0.3, lambda: take(0)), ("until", 3, lambda: cart(1).get_pusher() is not None, "the host has it, the client sees it"),
    (0.8, lambda: T.shot(0, "own_view_empty")), (0.1, start_way), ("until", 14, lambda: walk(0, 1700), "seventeen metres through the corn"),
    (0.05, lambda: T.shot(0, "own_view_row")), (0.3, c_row), (0.3, lambda: T.shot(0, "own_view_after")),
    (0.1, lambda: look(0, unreal.Rotator(0, -42, cart().get_actor_rotation().yaw))), (0.4, lambda: T.shot(0, "own_view_down")),
    # by hand, as before
    (0.1, lambda: T.check("stalks beside its way still have cobs", len(ripe()) > 10, len(ripe()))), (0.1, pick_by_hand), (0.6, lambda: S["stalk"].grip_for_test(srv(1), 0.6)),
    ("until", 6, lambda: not S["stalk"].get_editor_property("has_ripe_cob"), "a cob is pulled off by hand"),
    # the basket, the bed, the guard
    (0.2, lambda: basket_before(560)), (0.8, lambda: throw_at(0, S["basket"], 45)), (0.42, lambda: (T.shot(0, "throws_own_view"), side_pic(1, "throws_client"))), (2.2, c_basket),
    (0.1, lambda: S["basket"].destroy_actor()), (0.1, put_tuktuk), (1.2, lambda: throw_at(0, tuktuk(), 105)), (0.5, lambda: T.shot(0, "tuktuk_own_view")),
    (2.0, lambda: T.check("cobs lie on the tuktuk's bed", tuktuk().count_load() - S["load"] >= 2, tuktuk().count_load() - S["load"])),
    (0.1, lambda: tuktuk().debug_put(V(3400, -13780, 420), 150)), (0.3, bring_guard), (0.3, lambda: throw_at(0, S["guard"], 55)), (0.62, lambda: T.shot(0, "hat_own_view")),
    (0.5, c_guard), (0.1, guard_away),
    # a stone, a mole
    (0.4, lambda: cart().debug_swallow(False)), (0.5, lambda: T.check("a stone jams it, the client knows", mode(1).endswith("JAMMED"), mode(1))), (0.1, lambda: T.shot(0, "jammed_own_view")),
    (0.2, start_way), ("until", 5.0, lambda: walk(0, 1e9) or S.setdefault("j", 0) > 20 or S.update(j=S["j"] + 1), "he pushes against it"),
    (0.1, lambda: T.check("it does not move", (cart().get_actor_location() - S["from"]).length() < 25)),
    (0.2, lambda: kick(0)), (0.6, lambda: kick(0)), (0.6, lambda: kick(0)), (0.5, lambda: T.check("three kicks free it", mode().endswith("GOOD"), mode())),
    (0.6, lambda: look(0, unreal.Rotator(0, 14, cart().get_actor_rotation().yaw))), (0.1, lambda: cart().debug_swallow(True)), (0.4, lambda: T.check("it has a mole inside", mode(1).endswith("MOLE"), mode(1))),
    ("until", 4, lambda: mode().endswith("GOOD"), "the mole is out"), (0.12, lambda: T.shot(0, "mole_own_view")), (3.0, c_moles),
    # golden cob
    (0.1, lambda: basket_before(560)), (0.7, lambda: throw_at(0, S["basket"], 45, 1)), (0.0, lambda: cart().debug_fill(1, 1)), (0.35, lambda: T.shot(0, "gold_own_view")),
    (2.0, lambda: T.check("a golden cob in the air counts four", cart().debug_inside(S["basket"]) == 4, cart().debug_inside(S["basket"]))),
    # the client
    (0.1, lambda: click(0, 4)), (0.6, lambda: T.check("he lets go", cart(1).get_pusher() is None)), (0.1, client_comes), (0.8, lambda: take(1)),
    ("until", 3, lambda: cart(1).get_pusher() is not None, "the client has it"), (0.8, lambda: look(1, unreal.Rotator(0, -6, cart().get_actor_rotation().yaw + 70))), (0.1, start_way),
    ("until", 9, lambda: walk(1, 700), "the client pushes it round"), (0.2, lambda: T.check("the machines agree with the client too", S["apart"] < 90, "%.0f cm" % S["apart"])),
    # he aims aside and pushes straight on
    (0.2, lambda: S.update(yaw=cart().get_actor_rotation().yaw)), (0.1, lambda: look(1, unreal.Rotator(0, -4, S["yaw"] + 90))), (0.1, start_way),
    ("until", 6, lambda: walk(1, 400, S["yaw"]), "straight on while he looks aside"),
    (0.0, lambda: T.check("the cart keeps its way, the pipe looks aside, his body faces the cart", abs(M.normalize_axis(cart().get_actor_rotation().yaw - S["yaw"])) < 12 and abs(M.normalize_axis(srv(1).get_actor_rotation().yaw - cart().get_actor_rotation().yaw)) < 12, "%.0f, %.0f" % (cart().get_actor_rotation().yaw - S["yaw"], srv(1).get_actor_rotation().yaw - S["yaw"]))),
    (0.1, lambda: (side_pic(0, "aims_aside"), T.shot(1, "aims_aside_own_view"))),
    (0.2, lambda: (side_pic(0, "client_pushes"), side_pic(1, "client_pushes_seen_by_himself", 240, 170))),
    (0.1, lambda: S["basket"].destroy_actor()), (0.1, lambda: basket_before(560, 1)), (0.9, lambda: throw_at(1, S["basket"], 45)), (0.42, lambda: (T.shot(1, "client_throws"), side_pic(0, "client_throws_beside"))), (0.1, lambda: T.log("cart %s basket %s aim %s / %s" % (cart().get_actor_transform(), S["basket"].get_actor_location(), srv(1).get_control_rotation(), T.pawn(1).get_control_rotation()))), (1.9, lambda: c_basket("the client's cobs land in the basket")),
    # too much
    (0.1, lambda: S.update(lie=corn_on_ground())), (0.1, lambda: cart().debug_fill(20, 0)), (1.6, lambda: T.shot(1, "strain")), (0.1, lambda: side_pic(0, "too_full")),
    ("until", 14, lambda: mode().endswith("BURST"), "the cage bursts"), (0.45, lambda: side_pic(0, "burst", 420, 200)), (0.1, lambda: T.check("nobody holds it, it is empty", cart(1).get_pusher() is None and cart().get_cobs() == 0)),
    (3.0, lambda: T.check("the cobs rain down", corn_on_ground() - S["lie"] >= 14, corn_on_ground() - S["lie"])), (0.1, lambda: side_pic(1, "after_burst", 420, 200)),
    ("until", 6, lambda: mode().endswith("GOOD"), "it works again"),
    (0.1, lambda: cart().debug_new_day()), (1.0, lambda: T.check("the next day the field is whole, on both machines", cart(0).debug_count_shown() == 0 and cart(1).debug_count_shown() == 0)),
    (0.3, lambda: T.check("... and it stands at its place", (cart(1).get_actor_location() - V(-4890, -9660, cart(1).get_actor_location().z)).length() < 15, cart(1).get_actor_location())),
]


def bare():
    """The stalks that had a cob before the row and have none now"""
    return [s for s in S["had"] if not s.get_editor_property("has_ripe_cob")]


def to_stalks(count):
    """Steers to the nearest stalk with a cob until so many are bare"""
    if S.get("to") is None or not S["to"].get_editor_property("has_ripe_cob"):
        S["to"] = ripe()[-1]
    p, q = T.pawn(0).get_actor_location(), S["to"].get_actor_location()
    walk(0, 1e9, M.find_look_at_rotation(V(p.x, p.y, 0), V(q.x, q.y, 0)).yaw)
    return len(bare()) >= count


# The real change of the day (RY_G362_DAY=1, about three minutes): a stripped stalk stays bare the whole day and has its cob again the next one
day = [
    (9.0, s_setup), (0.3, lambda: take(0)), ("until", 3, lambda: cart(1).get_pusher() is not None, "the host has it"), (0.1, lambda: S.update(had=ripe())), (0.5, start_way),
    ("until", 40, lambda: to_stalks(3), "three stalks are stripped"), (0.5, lambda: S.update(bare=len(bare()))),
    (62.0, lambda: T.check("longer than a cob needs to grow: they are still bare", len(bare()) == S["bare"] > 0, "%d / %d" % (len(bare()), S["bare"]))),
    (0.1, lambda: click(0, 4)), (0.3, lambda: L.call_later(T.gm(), "StartNewDay", 0.0)),
    ("until", 5, lambda: cart(0).debug_count_shown() == 0 and cart(1).debug_count_shown() == 0, "the squares are whole on both machines"),
    ("until", 58, lambda: not bare(), "the stalks have their cobs again"),
]
T.run("g362_corn_cart", day if os.environ.get("RY_G362_DAY") else steps)

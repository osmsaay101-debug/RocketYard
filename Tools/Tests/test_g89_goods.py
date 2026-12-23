# G-89 - goods are single pieces: nothing gets into the bag, one piece has one carrier, a piece stays where it was put down (also on
# the tuktuk's bed while it drives), the quota box counts what is handed over and what lies round it, a fish is gutted in the hands.
# G-90 is in test_g90_tip.py.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g89_goods.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, CAT = unreal.Vector, unreal.ItemCategory
SPOT, YAW = V(1800, -13000, 470), 140  # the main road, open on all sides
S = {}


def tuk(k=0):
    return T.actors(k, unreal.Tuktuk)[0]


def at(x, y, z):
    return tuk().get_actor_transform().transform_location(V(x, y, z))


def rel(p, k=0):
    return tuk(k).get_actor_transform().inverse_transform_location(p.get_actor_location())


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def stash(k):
    return srv(k).get_stash_component()


def in_bag(k):
    return sum(1 for i in stash(k).get_editor_property("secret_stash") if i.category == CAT.LEGAL_QUOTA)


def item(iid, qty=1, cat=CAT.LEGAL_QUOTA, name=None):
    it = unreal.InventoryItemData()
    for n, v in dict(item_id=iid, display_name=name or iid, category=cat, quantity=qty, base_value=10, quota_value=1).items():
        it.set_editor_property(n, v)
    return it


def put(k, where):
    unreal.RYTestLibrary.move_later(srv(k), where, 0.0)
    if k:
        unreal.RYTestLibrary.move_later(T.pawn(k), where, 0.0)


def look(k, target):
    eye = T.pawn(k).get_actor_location() + V(0, 0, 64)
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, target))


def use(k):
    unreal.RYTestLibrary.call_later(T.pawn(k).get_interaction_component(), "Server_TryInteract", 0.0)


def held(k):
    return srv(k).get_carry_component().get_carried_actor()


def pieces(k=0):
    return T.actors(k, unreal.CaveOddity)


def s_place():
    tuk().debug_put(SPOT, YAW)


def s_stand():
    S["old"] = set(p.get_path_name() for p in pieces())
    put(1, at(-95, -170, 100))
    put(0, at(-300, -170, 100))
    for k in (0, 1):
        unreal.RYTestLibrary.call_later(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 0", 0.0)  # everybody starts with the pickaxe in his hands


def s_give():
    look(1, at(-95, 0, 90))
    look(0, at(-300, 200, 60))
    stash(1).add_legal_item(item("Wood", 3))


def mine():
    return [p for p in pieces() if p.get_path_name() not in S["old"]]


def c_give():
    T.check("three logs: one in the hands, two at the feet, none in the bag", len(mine()) == 3 and held(1) in mine() and in_bag(1) == 0 and stash(1).count_item(False, "Wood") == 3,
            "pieces %d held %s bag %d count %d" % (len(mine()), held(1) and held(1).get_name(), in_bag(1), stash(1).count_item(False, "Wood")))
    T.shot(1, "log_in_hands")
    S["log"] = held(1)
    look(1, at(-120, -30, 70))


def c_on_bed():
    p = S["log"]
    T.check("[E] at the bed lays the log on it", held(1) is None and p.get_attach_parent_actor() == tuk() and tuk().count_load() == 1 and tuk(1).count_load() == 1,
            "held %s on %s, bed %d / %d, at %s" % (held(1), p.get_attach_parent_actor(), tuk().count_load(), tuk(1).count_load(), rel(p)))
    S["rel"] = rel(p)
    rest = [q for q in mine() if q != p]
    S["race"] = rest[0]
    a = rest[0].get_actor_location()
    put(0, a + V(-70, -70, 60))
    put(1, a + V(70, 70, 60))


def s_race():
    for k in (0, 1):
        look(k, S["race"].get_actor_location())


def s_grab():
    for k in (0, 1):
        cam = srv(k).get_editor_property("first_person_camera")
        eye, way = cam.get_world_location(), srv(k).get_base_aim_rotation().get_forward_vector()
        hit = unreal.SystemLibrary.line_trace_single(T.world(0), eye, eye + way * 300, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [srv(k)], unreal.DrawDebugTrace.NONE, True)
        a = hit.to_tuple()[9] if hit else None
        T.log("%s aims at %s, the log is %s, %.0f cm away, he moves %.0f cm/s" % (("host", "guest")[k], a.get_name() if a else None, S["race"].get_name(),
              eye.distance(S["race"].get_actor_location()), srv(k).get_velocity().length()))
    use(1)
    use(0)


def c_race():
    who = [k for k in (0, 1) if held(k) == S["race"]]
    T.check("two reach for one log, one gets it", len(who) == 1, "carriers %s" % who)
    S["who"] = who[0] if who else 0
    put(1 - S["who"], at(-300, 200, 100))


def s_drop():
    look(S["who"], srv(S["who"]).get_actor_location() + srv(S["who"]).get_actor_forward_vector() * 120 + V(0, 0, -90))


def came_to_rest():
    # still for 15 frames: in the hands and in the first frame after them it does not move either
    v = S["race"].get_velocity().length()
    S.setdefault("fall", []).append(round(v))
    S["still"] = S.get("still", 0) + 1 if held(S["who"]) is None and v < 1 else 0
    return S["still"] >= 15


def c_drop():
    T.log("speed after the key: %s" % S.get("fall"))
    p = S["race"]
    T.check("put down on the road it lies still before him", held(S["who"]) is None and p.get_velocity().length() < 5 and p.get_attach_parent_actor() is None, str(p.get_actor_location()))
    for n, c in (("Hay", 8), ("Fish", 5), ("Stone", 6), ("Wood", 7), ("Mackerel", 0)):
        if c:
            tuk().debug_load(n, c)
    T.log("bed after 27 pieces: %d" % tuk().count_load())


def c_load():
    on = [p for p in pieces() if p.get_attach_parent_actor() == tuk()]
    r = [rel(p) for p in on]
    T.check("27 pieces lie between the boards of the bed", tuk().count_load() == 27 and all(-175 < v.x < -18 and abs(v.y) < 72 and 60 < v.z < 190 for v in r), "%d, highest %.0f" % (len(on), max(v.z for v in r)))
    T.check("the first log did not move", (rel(S["log"]) - S["rel"]).length() < 2, str(rel(S["log"])))
    T.check("the guest sees the same load", tuk(1).count_load() == 27, str(tuk(1).count_load()))
    S["all"] = {p.get_path_name(): v for p, v in zip(on, r)}
    T.capture(0, at(-420, 220, 260), at(-80, 0, 80), "bed_rear")
    T.capture(0, at(-95, -330, 230), at(-95, 0, 80), "bed_side")
    put(1, at(-95, 175, 100))


def s_top():
    on = sorted((p for p in pieces() if p.get_attach_parent_actor() == tuk()), key=lambda p: rel(p).z - abs(rel(p).y - 40))
    S["take"] = on[-1]
    look(1, S["take"].get_actor_location())


def c_top():
    T.check("one piece comes off the bed into the hands", held(1) is not None and tuk().count_load() == 26, "held %s bed %d" % (held(1), tuk().count_load()))
    look(1, at(-22, 60, 100))


def c_board():
    T.check("aimed at the boards it finds room by itself", held(1) is None and tuk().count_load() == 27, "bed %d" % tuk().count_load())
    S["all"] = {p.get_path_name(): rel(p) for p in pieces() if p.get_attach_parent_actor() == tuk()}
    put(1, at(30, -150, 100))


def s_cab():
    look(1, at(30, -30, 60))


def s_drive():
    S["from"] = tuk().get_actor_location()


def d_drive():
    tuk(1).add_local_wish(unreal.Vector2D(0.12, 1.0))
    return (tuk().get_actor_location() - S["from"]).length() > 900


def c_drive():
    now = {p.get_path_name(): rel(p) for p in pieces() if p.get_attach_parent_actor() == tuk()}
    far = max((now[n] - v).length() for n, v in S["all"].items()) if set(now) == set(S["all"]) else 999
    T.check("after 9 m of driving every piece is where it was put on the bed", far < 1, "%d pieces, moved at most %.2f cm" % (len(now), far))
    a = [p for p in pieces(1) if p.get_attach_parent_actor() == tuk(1)]
    T.check("the guest sees them ride along", len(a) == 27 and all(-175 < rel(p, 1).x < -18 for p in a), str(len(a)))
    unreal.RYTestLibrary.call_later(T.pawn(1).get_interaction_component(), "Server_LeaveTuktuk", 0.0)


# ---- the quota box
def box():
    return T.actors(0, unreal.QuotaDropoffActor)[0].get_actor_location()


def s_box():
    tuk().debug_put(V(3400, -13780, 400), 150)
    put(0, box() + V(170, 60, 90))
    put(1, box() + V(-170, 60, 90))


def s_box_give():
    look(0, box() + V(0, 0, 25))
    look(1, box() + V(0, 0, 25))
    S["want"] = {n: T.gm().get_remaining_quota(n) for n in ("Wood", "Hay", "Fish", "Stone")}
    stash(0).add_legal_item(item("Wood", 2))


def c_box():
    now = {n: T.gm().get_remaining_quota(n) for n in S["want"]}
    T.check("the box takes the held log, the one lying there and the load of the tuktuk", held(0) is None and now["Wood"] <= S["want"]["Wood"] - 2 and tuk().count_load() < 27, "wanted %s -> %s, bed %d" % (S["want"], now, tuk().count_load()))
    stash(1).add_legal_item(item("Fish", 1, name="Mercan"))


def s_gut():
    T.check("a fish is in the hands", held(1) is not None, str(held(1)))
    T.shot(1, "fish_in_hands")
    put(1, box() + V(-900, 900, 120))


def s_gut2():
    unreal.RYTestLibrary.press_primary_use_later(T.pawn(1), True)


def c_gut():
    T.check("left click guts it: meat in the hands, fat beside", stash(1).count_item(False, "FishMeat") == 1 and stash(1).count_item(False, "Tallow") == 1 and stash(1).count_item(False, "Fish") == 0 and in_bag(1) == 0,
            "meat %d fat %d fish %d" % tuple(stash(1).count_item(False, n) for n in ("FishMeat", "Tallow", "Fish")))


T.run("g89_goods", [
    (2.5, s_place), (0.8, s_stand), (0.9, s_give), (0.9, c_give), (0.4, lambda: use(1)), (0.7, c_on_bed), (0.8, s_race), (0.4, s_grab), (0.7, c_race), (0.3, s_drop),
    (0.4, lambda: use(S["who"])), ("until", 5, came_to_rest, "the log left the hands and came to rest"), (0.1, c_drop), (0.8, c_load), (0.8, s_top), (0.4, lambda: use(1)), (0.7, c_top), (0.4, lambda: use(1)), (0.7, c_board), (0.8, s_cab),
    (0.4, lambda: use(1)), (0.7, s_drive), ("until", 12, d_drive, "drive"), (0.2, c_drive), (0.8, s_box), (0.9, s_box_give), (0.8, lambda: use(0)), (0.8, c_box),
    (0.6, s_gut), (0.7, s_gut2), (0.8, c_gut)])

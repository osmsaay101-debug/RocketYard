# G-264, G-265 - the wide elevator with both players in it, the box of the mine cart onto the tuktuk, straight through the hall and out of the
# mine, emptied at the quota stand; the guest does the work (the slower case).
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g265_tub_to_quota.py
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, CAT = unreal.Vector, unreal.ItemCategory
WAY = [(-1800, 4760), (-1800, 4000), (-1800, 2600), (-1800, 1200), (-1800, 200), (-1800, -900)]
S = {}


def one(cls, k=0):
    a = T.actors(k, cls)
    return a[0] if a else None


def tuk(k=0):
    return one(unreal.Tuktuk, k)


def tub(k=0):
    return one(unreal.CaveHopper, k)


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


def cage(k=0):
    return [c for c in one(unreal.DailyCave, k).get_components_by_class(unreal.StaticMeshComponent) if c.static_mesh and c.static_mesh.get_name() == "SM_CaveCage"][0]


def in_cage(x, y, z):
    return cage().get_world_transform().transform_location(V(x, y, z))


def stones():
    return int([t for t in one(unreal.DailyCave).debug_loot_state().split() if "hopperstone" in t][0].split("=")[1])


def vault():
    return T.gs(0).get_editor_property("shared_vault_coins")


def pictures():
    """In the morning the elevator waits up here with the cart in it"""
    T.capture(0, V(-1700, 2900, 480), V(-2400, 3650, 380), "elevator")
    T.capture(0, V(-1800, 2350, 480), V(-1800, 4600, 300), "hall_from_entrance")
    T.capture(0, V(-1800, 5000, 420), V(-1800, 2600, 300), "hall_from_back")
    T.capture(0, V(-1250, 4100, 460), V(-1060, 4660, 380), "furnace")
    T.capture(0, V(-2150, 2550, 430), V(-2560, 2760, 330), "tool_rack")
    T.capture(0, in_cage(420, 260, 330), in_cage(0, 0, 380), "ropes")
    T.capture(0, in_cage(330, 200, 640), in_cage(0, 0, 640), "winch")


# ---- the elevator
def s_cage():
    S["z"] = cage().get_world_location().z
    put(0, in_cage(20, -200, 110))
    put(1, in_cage(20, 190, 110))


def s_lever():
    look(1, in_cage(119, 288, 143))


def c_ride():
    z = cage().get_world_location().z
    T.check("the elevator took both along", abs(z - S["z"]) > 700 and all(abs(srv(k).get_actor_location().z - z) < 160 for k in (0, 1)),
            "cage %.0f -> %.0f, players %s" % (S["z"], z, [round(srv(k).get_actor_location().z) for k in (0, 1)]))
    T.capture(0, in_cage(130, 230, 340), in_cage(0, 0, 450), "ropes_below")


# ---- the box
def s_free():
    unreal.RYTestLibrary.call_later(T.pawn(1).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 0", 0.0)
    t = tub()
    put(1, t.get_actor_location() + t.get_actor_right_vector() * 110 + V(0, 0, 60))


def s_grip():
    put(1, tub().get_actor_transform().transform_location(V(135, 70, 60)))


def aim_grip():
    look(1, tub().get_actor_transform().transform_location(V(74, 15, 40)))


def s_stone():
    it = unreal.InventoryItemData()
    for n, v in dict(item_id="Stone", display_name="Stone", category=CAT.LEGAL_QUOTA, quantity=1, base_value=10, quota_value=1).items():
        it.set_editor_property(n, v)
    srv(1).get_stash_component().add_legal_item(it)


def aim_tub():
    look(1, tub().get_actor_location() + V(0, 0, 20))


def c_stone():
    p, t = srv(1).get_actor_location(), tub().get_actor_location()
    T.check("a stone lies in the box", stones() >= 1, "%s, carries %s, guest from the box %.0f %.0f %.0f" % (one(unreal.DailyCave).debug_loot_state(), srv(1).get_carry_component().get_carried_actor(), p.x - t.x, p.y - t.y, p.z - t.z))
    S["stones"] = stones()


def c_carry():
    T.check("the guest carries the box", tub().get_place_number() == 1, str(tub().get_place_number()))
    tuk().debug_put(V(-1800, 3500, 330), -90)


def s_to_tuktuk():
    t = tuk().get_actor_transform()
    put(1, t.transform_location(V(-165, 175, 110)))


def aim_bed():
    look(1, tuk().get_actor_transform().transform_location(V(-165, 0, 80)))


def on_bed(k):
    b, t = tub(k), tuk(k)
    p = t.get_actor_transform().inverse_transform_location(b.get_actor_location())
    return b.get_place_number() == 4 and abs(p.x + 165) < 25 and abs(p.y) < 25 and 50 < p.z < 110, str(p)


def c_loaded():
    T.check("host and guest see the box on the bed", on_bed(0)[0] and on_bed(1)[0], "%s %s %s" % (tub().get_place_number(), on_bed(0)[1], on_bed(1)[1]))
    a = tuk().get_actor_transform()
    T.capture(0, a.transform_location(V(-420, 300, 230)), a.transform_location(V(-120, 0, 80)), "box_on_tuktuk")


def s_seat():
    put(1, tuk().get_actor_transform().transform_location(V(30, -150, 100)))


def aim_seat():
    look(1, tuk().get_actor_transform().transform_location(V(30, -30, 60)))


def s_drive():
    tuk().debug_put(V(WAY[0][0], WAY[0][1], 330), -90)
    S.update(i=1, t0=None)


def drive():
    t, now = tuk(1), unreal.GameplayStatics.get_time_seconds(T.world(1))
    S["t0"] = S["t0"] or now
    p, r = t.get_actor_location(), t.get_actor_rotation()
    x, y = WAY[S["i"]]
    if math.hypot(x - p.x, y - p.y) < 200:
        S["i"] += 1
        if S["i"] >= len(WAY):
            S["took"] = now - S["t0"]
            return True
        x, y = WAY[S["i"]]
    err = (math.degrees(math.atan2(y - p.y, x - p.x)) - r.yaw + 180) % 360 - 180
    t.add_local_wish(unreal.Vector2D(max(-1, min(1, err / 14)), 1.0))
    return False


def c_drive():
    p = tuk().get_actor_location()
    T.check("the tuktuk drives from the back tunnel through the hall out of the mine", S["i"] >= len(WAY), "point %d of %d at %.0f %.0f %.0f, %.1f s" % (S["i"], len(WAY), p.x, p.y, p.z, S.get("took", 0)))
    T.check("the box did not fall off", on_bed(0)[0] and on_bed(1)[0], "%s %s" % (on_bed(0)[1], on_bed(1)[1]))
    if S["i"] < len(WAY):
        T.capture(0, p + V(0, 600, 300), p, "stuck")


# ---- the quota stand
def s_stand():
    unreal.RYTestLibrary.call_later(T.pawn(1).get_interaction_component(), "Server_LeaveTuktuk", 0.0)
    box = one(unreal.QuotaDropoffActor).get_actor_location()
    S["far"] = vault()
    tuk().debug_put(box + V(450, 0, 60), 90)


def s_at_stand():
    box = one(unreal.QuotaDropoffActor)
    put(1, box.get_actor_location() + V(170, 60, 90))


def aim_stand():
    S["vault"], S["want"] = vault(), T.gm().get_remaining_quota("Stone")
    look(1, one(unreal.QuotaDropoffActor).get_actor_location() + V(0, 0, 25))


def c_paid():
    S["paid"] = vault() - S["vault"]
    due = min(S["stones"], S["want"])
    T.check("emptied at the stand: coins and quota", S["paid"] > 0 and S["want"] - T.gm().get_remaining_quota("Stone") == due and stones() == S["stones"] - due,
            "coins %d, quota %d -> %d, stones %d -> %d" % (S["paid"], S["want"], T.gm().get_remaining_quota("Stone"), S["stones"], stones()))
    box = one(unreal.QuotaDropoffActor).get_actor_location()
    T.capture(0, box + V(-350, -500, 330), box + V(200, 0, 60), "at_the_stand")


def c_once():
    T.check("a second time nothing is counted", vault() - S["vault"] == S["paid"], "coins %d" % (vault() - S["vault"]))


T.run("g265_tub_to_quota", [
    (3.0, pictures), (0.2, s_free), (1.5, s_stone), (1.5, aim_tub), (0.5, lambda: use(1)), (1.0, c_stone), (0.3, s_grip), (0.8, aim_grip), (0.5, lambda: use(1)), (1.0, c_carry),
    (0.8, s_to_tuktuk), (0.8, aim_bed), (0.5, lambda: use(1)), (1.0, c_loaded),
    (0.2, s_seat), (0.8, aim_seat), (0.5, lambda: use(1)), (1.0, s_drive), (0.8, lambda: None), ("until", 45, drive, "out of the mine"), (0.2, c_drive),
    (0.2, s_stand), (1.2, s_at_stand), (1.0, aim_stand), (0.5, lambda: use(1)), (1.2, c_paid), (0.5, lambda: use(1)), (1.0, c_once),
    (0.2, s_cage), (1.2, s_lever), (0.5, lambda: use(1)), (9.0, c_ride)])

# G-89 - the work places with goods as pieces: ore into the furnace out of the hands, the metal back into them, fish meat onto the
# grill, the mole takes the corn that lies round its victim, the stone of the mine is not swallowed by the cart from the floor.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g89_work.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
S = {}


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def stash(k):
    return srv(k).get_stash_component()


def count(k, iid):
    return stash(k).count_item(False, iid)


def item(iid, qty=1):
    it = unreal.InventoryItemData()
    for n, v in dict(item_id=iid, display_name=iid, quantity=qty, base_value=10, quota_value=1).items():
        it.set_editor_property(n, v)
    return it


def held(k):
    a = srv(k).get_carry_component().get_carried_actor()
    return a and str(a.get_name())


def put(k, where):
    for p in {srv(k), T.pawn(k)}:
        unreal.RYTestLibrary.move_later(p, where, 0.0)


def look(k, target):
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(T.pawn(k).get_actor_location() + V(0, 0, 64), target))


def use(k):
    unreal.RYTestLibrary.call_later(T.pawn(k).get_interaction_component(), "Server_TryInteract", 0.0)


def front(a, d, side=0):
    return a.get_actor_location() + a.get_actor_forward_vector() * d + a.get_actor_right_vector() * side + V(0, 0, 100)


def furnace(k=0):
    return T.actors(k, unreal.SmeltingFurnace)[0]


def grill(k=0):
    return T.actors(k, unreal.CookingSpot)[0]


def s_free():
    for k in (0, 1):
        unreal.RYTestLibrary.call_later(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 0", 0.0)
    put(1, front(furnace(), 170))
    put(0, front(grill(), 110))


def s_give():
    stash(1).add_legal_item(item("IronOre", 2))
    stash(0).add_legal_item(item("FishMeat", 2))
    look(1, furnace().get_actor_location() + V(0, 0, 90))
    look(0, grill().get_actor_location() + V(0, 0, 70))


def c_give():
    T.check("ore and meat are in the hands, one more of each at the feet", held(1) is not None and held(0) is not None and count(1, "IronOre") == 2 and count(0, "FishMeat") == 2,
            "%s %s ore %d meat %d" % (held(1), held(0), count(1, "IronOre"), count(0, "FishMeat")))
    T.shot(0, "meat_at_grill")
    use(1)
    use(0)


def c_in():
    T.check("[E] puts the held ore into the furnace", furnace().get_editor_property("queued_iron_ore") == 1 and count(1, "IronOre") == 1 and held(1) is None,
            "in %d, ore %d, held %s" % (furnace().get_editor_property("queued_iron_ore"), count(1, "IronOre"), held(1)))
    T.check("[E] puts the held meat onto the grill", count(0, "FishMeat") == 1 and held(0) is None, "meat %d, held %s" % (count(0, "FishMeat"), held(0)))


def c_metal():
    T.check("the metal comes into the hands", count(1, "MetalSupport") == 1 and held(1) is not None, "metal %d held %s" % (count(1, "MetalSupport"), held(1)))
    look(1, srv(1).get_actor_location() + srv(1).get_actor_right_vector() * 110 + V(0, 0, -90))  # beside him, not onto the furnace


def s_down():
    use(1)


def c_down():
    T.check("[E] with the metal in the hands lays it down", held(1) is None and count(1, "MetalSupport") == 1, "held %s metal %d" % (held(1), count(1, "MetalSupport")))
    look(1, furnace().get_actor_location() + V(0, 0, 90))


def c_second():
    T.check("then [E] takes the second ore from the ground beside him", furnace().get_editor_property("queued_iron_ore") == 1 and count(1, "IronOre") == 0,
            "in %d ore %d held %s; he stands at %s, pieces %s" % (furnace().get_editor_property("queued_iron_ore"), count(1, "IronOre"), held(1), srv(1).get_actor_location(),
                [(str(o.get_name()), str(o.get_actor_location() - furnace().get_actor_location())) for o in T.actors(0, unreal.CaveOddity)]))
    T.capture(0, srv(1).get_actor_location() + V(0, 0, 70), furnace().get_actor_location() + V(0, 0, 90), "at_furnace", hide=[srv(1)])


# ---- the mine: nothing is swallowed from the floor
def s_mine():
    c = T.actors(0, unreal.DailyCave)[0]
    S["c"] = c
    for k in (0, 1):
        srv(k).set_actor_location(T.actors(0, unreal.CaveHopper)[0].get_actor_location() + T.actors(0, unreal.CaveHopper)[0].get_actor_right_vector() * 105 * (1 if k else -1) + V(0, 0, 45), False, True)


def s_mine_give():
    stash(1).add_legal_item(item("Stone", 3))
    look(1, T.actors(0, unreal.CaveHopper)[0].get_actor_location() + V(0, 0, 20))


def hopper_stone():
    return [t for t in S["c"].debug_loot_state().split() if "hopperstone" in t][0]


def c_mine():
    h = T.actors(0, unreal.CaveHopper)[0]
    T.check("three stones: one held, two on the floor", count(1, "Stone") == 3 and held(1) is not None, "%d %s; from the hopper %s, looks %s, %s" % (count(1, "Stone"), held(1), srv(1).get_actor_location() - h.get_actor_location(), T.pc(1).get_control_rotation(), S["c"].debug_loot_state()))
    T.capture(0, h.get_actor_location() + V(250, 250, 220), h.get_actor_location(), "hopper")
    use(1)


def c_mine2():
    T.check("[E] at the cart gives the held one only", hopper_stone().endswith("=1") and count(1, "Stone") == 2 and held(1) is None, "%s, still there %d, held %s" % (hopper_stone(), count(1, "Stone"), held(1)))


T.run("g89_work", [
    (2.5, s_free), (2.5, s_give), (1.2, c_give), (0.9, c_in), (6.2, c_metal), (0.4, s_down), (0.8, c_down), (0.4, lambda: use(1)), (0.8, c_second), (0.3, s_mine), (1.5, s_mine_give), (1.2, c_mine), (0.9, c_mine2)])

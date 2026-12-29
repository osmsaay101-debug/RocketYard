# G-89 - the work places with goods as pieces: the mole
# takes the corn that lies round its victim, the stone of the mine is not swallowed by the cart from the floor.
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
    unreal.RYTestLibrary.press_use_key(T.pawn(k).get_interaction_component())


def front(a, d, side=0):
    return a.get_actor_location() + a.get_actor_forward_vector() * d + a.get_actor_right_vector() * side + V(0, 0, 100)


def s_free():
    for k in (0, 1):
        unreal.RYTestLibrary.call_later(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 0", 0.0)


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
    (2.5, s_free), (0.3, s_mine), (1.5, s_mine_give), (1.2, c_mine), (0.9, c_mine2)])

# G-89 - pictures out of the host's own eyes: every kind of goods in his hands, the loaded bed, the tuktuk on its side.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g89_view.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector


def tuk():
    return T.actors(0, unreal.Tuktuk)[0]


def at(x, y, z):
    return tuk().get_actor_transform().transform_location(V(x, y, z))


def look(target):
    T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(T.pawn(0).get_actor_location() + V(0, 0, 64), target))


def item(iid, name):
    it = unreal.InventoryItemData()
    for n, v in dict(item_id=iid, display_name=name, quantity=1, base_value=10, quota_value=1).items():
        it.set_editor_property(n, v)
    return it


def s_start():
    tuk().debug_put(V(-1700, -6200, 700), 95)
    for n, c in (("Wood", 7), ("Hay", 8), ("Fish", 5), ("Stone", 6)):
        tuk().debug_load(n, c)
    unreal.RYTestLibrary.call_later(T.pawn(0).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 0", 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(0), at(-330, -140, 110), 0.0)


def give(iid, name):
    def f():
        T.pawn(0).get_stash_component().add_legal_item(item(iid, name))
        look(at(-120, 0, 70))
    return f


def drop():
    a = T.pawn(0).get_carry_component().get_carried_actor()
    if a:
        a.destroy_actor()


STEPS = [(2.5, s_start), (1.5, lambda: look(at(-90, 0, 70))), (1.5, lambda: T.shot(0, "bed_eye")), (0.8, lambda: None)]
for iid, name in (("Wood", "Odun"), ("Hay", "Misir"), ("Fish", "Mercan Baligi"), ("Fish", "Uskumru Baligi"), ("Stone", "Tas"), ("FishMeat", "Balik Eti"), ("IronOre", "Demir Cevheri"), ("MetalSupport", "Metal Destek")):
    STEPS += [(0.2, give(iid, name)), (1.3, lambda n=name: T.shot(0, "held_" + n.replace(" ", "_"))), (0.8, drop)]
T.run("g89_view", STEPS)

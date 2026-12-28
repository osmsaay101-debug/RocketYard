# G-237 - the name of the thing he looks at stands over its key; pictures of the belt bag, the pause page and the HUD.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g237_names.py      (host and guest; the pictures are the host's)
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, M = unreal.Vector, unreal.RYTestLibrary, unreal.MathLibrary
C = unreal.ItemCategory
S = {}


def item(iid, name, cat, n=1):
    it = unreal.InventoryItemData()
    for k, v in dict(item_id=iid, display_name=name, category=cat, quantity=n, base_value=320).items():
        it.set_editor_property(k, v)
    return it


def place():
    a = T.pawn(0)
    S["at"], f = a.get_actor_location(), a.get_actor_forward_vector()
    S["spot"] = S["at"] + f * 130 + V(0, 0, -60)


def lay(make):
    def f():
        if S.get("thing"):
            S["thing"].destroy_actor()
        S["thing"] = make()
    return f


def look():
    eye = T.pawn(0).get_component_by_class(unreal.CameraComponent).get_world_location()
    T.pc(0).set_control_rotation(M.find_look_at_rotation(eye, S["thing"].get_actor_bounds(False)[0]))


def reads(name, word):
    def f():
        plate, said = T.widget(0, "KeyMark_World_Name"), T.text(0, "KeyMark_World_Name_Txt")
        T.check("%s: its name is over the key" % name, plate and plate.is_visible() and said == word, "%s %s" % (said, plate.get_visibility() if plate else None))
        T.shot(0, name)
    return f


def fill():
    bag = T.pawn(0).get_stash_component()
    for iid, name, n in (("Diamond", "Elmas", 1), ("Ruby", "Yakut", 1), ("GoldNecklace", "Altın Kolye", 1)):
        L.offer_contraband_later(T.pc(0), item(iid, name, C.CONTRABAND, n)) if False else bag.add_contraband_item(item(iid, name, C.CONTRABAND, n))


THINGS = (
    ("diamond", "Elmas", lambda: L.drop_item_for_test(T.world(0), item("Diamond", "Elmas", C.CONTRABAND), S["spot"])),
    ("diamond_cracked", "Elmas, çok çatlak", lambda: L.drop_item_for_test(T.world(0), item("Diamond", "Elmas, çok çatlak", C.CONTRABAND), S["spot"])),
    ("toilet_cracked", "Altın klozet, çatlak", lambda: L.pop_find_for_test(T.world(0), "GoldToilet", S["spot"], 1)),
    ("log", "Odun", lambda: L.pop_find_for_test(T.world(0), "Goods_Wood", S["spot"], 0)),
)
steps = [(1.0, place)]
for n, word, make in THINGS:
    steps += [(0.3, lay(make)), (1.8, look), (0.9, look), (0.5, reads(n, word))]
steps += [(1.0, lambda: S["thing"].destroy_actor()), (0.2, fill), (1.0, lambda: L.press_key_on(T.hud(0), "Tab")), (1.5, lambda: T.shot(0, "tab")),
          (1.0, lambda: L.press_key_on(T.hud(0), "Tab")), (1.0, lambda: T.hud(0).set_pause_open(True) if hasattr(T.hud(0), "set_pause_open") else L.press_game_key(T.pc(0), "Escape")), (1.5, lambda: T.shot(0, "pause"))]
T.run("g237_names", steps)

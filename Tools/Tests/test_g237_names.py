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
        bag.add_contraband_item(item(iid, name, C.CONTRABAND, n))


THINGS = (
    ("diamond", "Elmas", lambda: L.drop_item_for_test(T.world(0), item("Diamond", "Elmas", C.CONTRABAND), S["spot"])),
    ("diamond_cracked", "Elmas, çok çatlak", lambda: L.drop_item_for_test(T.world(0), item("Diamond", "Elmas, çok çatlak", C.CONTRABAND), S["spot"])),
    ("disco_cracked", "Disko topu, çatlak", lambda: L.pop_find_for_test(T.world(0), "Disco", S["spot"], 1)),
    ("toilet", "Altın klozet", lambda: L.pop_find_for_test(T.world(0), "GoldToilet", S["spot"], 0)),
    ("log", "Odun", lambda: L.pop_find_for_test(T.world(0), "Goods_Wood", S["spot"], 0)),
)


def rod():
    L.set_tool_levels_for_test(T.pawn(0), [1] * 6)
    T.pawn(0).get_component_by_class(unreal.COMP_PrisonerTools).server_equip_tool_slot(3)
    T.pc(0).set_control_rotation(unreal.Rotator(roll=0, pitch=5, yaw=T.pc(0).get_control_rotation().yaw))


def ring():
    """G-243: while the rod is drawn the ring gets a new value in (nearly) every frame"""
    r = S.get("ring") or next((w for w in unreal.ObjectIterator(unreal.Image) if w.get_name() == "TactileHud_SignRing" and "Default__" not in w.get_path_name() and w.get_world() == T.world(0)), None)
    S["ring"] = r
    S["frames"] = S.get("frames", 0) + 1
    now = unreal.SystemLibrary.get_frame_count()                              # this runs more than once in a frame of the game
    if now == S.get("frame"):
        return False
    S["frame"] = now
    mat = r.get_editor_property("brush").get_editor_property("resource_object") if r else None
    if isinstance(mat, unreal.MaterialInstanceDynamic) and r.is_visible():
        S.setdefault("share", []).append(mat.get_scalar_parameter_value("Share"))
    share = S.get("share", [])
    if S["frames"] < 2000 and (not share or share[-1] < 0.6):
        return False
    steps_ = [b - a for a, b in zip(share, share[1:])]
    T.check("the ring of the cast fills in every frame", len(share) > 5 and sum(1 for d in steps_ if d <= 0) <= len(steps_) * 0.1, "%d frames, largest step %.3f, %d without a step" % (len(share), max(steps_ or [0]), sum(1 for d in steps_ if d <= 0)))
    T.shot(0, "cast_ring")
    return True


steps = [(1.0, place)]
for n, word, make in THINGS:
    steps += [(0.3, lay(make)), (1.8, look), (0.9, look), (0.5, reads(n, word))]
    if n == "toilet":
        steps += [(0.8, lambda: L.press_interact_later(T.pawn(0))), (1.2, lambda: T.shot(0, "toilet_in_hands")), (0.5, lambda: L.press_interact_later(T.pawn(0)))]
steps += [(1.0, lambda: S["thing"].destroy_actor()), (0.5, rod), (1.0, lambda: L.press_primary_use_later(T.pawn(0), True)), ("until", 15, ring, "the cast ring"), (0.6, lambda: L.press_primary_use_later(T.pawn(0), False)), (1.0, fill), (1.0, lambda: L.press_game_key(T.pc(0), "Tab")), (1.5, lambda: T.shot(0, "tab")),
          (1.0, lambda: L.press_game_key(T.pc(0), "Tab")), (1.0, lambda: L.press_game_key(T.pc(0), "Escape")), (1.5, lambda: T.shot(0, "pause"))]
# G-239, G-240: the smuggler's window: what he does not sell yet and why, and one of his new things
def night():
    T.pawn(0).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for m in T.actors(0, unreal.BlackMarketShipBase):
        m.voyage.set_editor_property("arrive_seconds", 0.5)
    T.pawn(0).get_stash_component().add_personal_coins(1000)
    T.gm().advance_phase()


def choose(name):
    return lambda: T.trade_window(0).choose(name)


steps += [(1.0, lambda: L.press_game_key(T.pc(0), "Escape")), (0.5, night), (1.0, lambda: T.gm().advance_phase()),
          (6.0, lambda: T.open_trade(0, T.actors(0, unreal.BlackMarketShipBase)[0])), (2.0, choose("SoilVacuum")), (3.0, lambda: T.shot(0, "market_locked")),
          (0.5, choose("SmokeBomb")), (2.0, lambda: T.shot(0, "market_smoke"))]
T.run("g237_names", steps)

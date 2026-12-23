# G-76 - every ore has its own model; an ore from the floor goes into the cart ([E] at the hopper) or into the pocket (left click).
# Host and guest press the real keys. Then the frame time of 60 lying ores with the old model and with the new ones, in the same scene.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g76_ores.py
import os, re, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
ORES = (("SilverOre", "Silver"), ("GoldNugget", "Gold"), ("Diamond", "Diamond"), ("Emerald", "Emerald"))
S = {"piece": None, "ms": {}, "new": {}}


def cave():
    return T.actors(0, unreal.DailyCave)[0]


def at(x, y, z):
    return cave().get_actor_transform().transform_location(V(x, y, z))


def state():
    return {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", cave().debug_loot_state())}


def server_pawn(k):
    host = T.pawn(0)
    return host if k == 0 else [x for x in T.actors(0, unreal.CH_Prisoner) if x != host][0]


def pocket(k, item, own=False):
    p = T.pawn(k) if own else server_pawn(k)
    return p.get_component_by_class(unreal.COMP_PrisonerStash).count_item(True, item)


def put(k, where):
    server_pawn(k).set_actor_location(where, False, True)


def look(k, target):
    eye = T.pawn(k).get_actor_location() + V(0, 0, 60)
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, target))


def use(k):
    unreal.RYTestLibrary.call_later(T.pawn(k).get_interaction_component(), "Server_TryInteract", 0.0)


def click(k):
    unreal.RYTestLibrary.press_primary_use_later(T.pawn(k), True)


def carried(k):
    return server_pawn(k).get_carry_component().get_carried_actor()


def visual(o):
    return [c for c in o.get_components_by_class(unreal.StaticMeshComponent) if c.get_name() == "Visual"][0]


def model(o):
    m = visual(o).static_mesh
    return m.get_name() if m else None


def drop(stone, luck):
    old = set(o.get_path_name() for o in T.actors(0, unreal.CaveOddity))
    cave().debug_drop_pieces(at(-300, 0, 60), 1, stone, luck)
    S["piece"] = [o for o in T.actors(0, unreal.CaveOddity) if o.get_path_name() not in old][0]


def start():
    put(0, at(-300, 90, 110))
    put(1, at(-300, -90, 110))


def take(k, stone, luck):
    """Drop one before him and pick it up with [E]"""
    return [(0.1, lambda: drop(stone, luck)), (0.9, lambda: look(k, S["piece"].get_actor_location())), (0.3, lambda: use(k)), (0.5, lambda: None)]


def models(luck):
    def f():
        want = "SM_CaveOre_" + ORES[luck][1]
        there = [model(o) for o in T.actors(1, unreal.CaveOddity)]
        T.check("%s has its own model for host and guest" % ORES[luck][1], model(S["piece"]) == want and want in there, "%s %s" % (model(S["piece"]), there))
    return f


def pocketed(k, luck):
    def f():
        s, item = state(), ORES[luck][0]
        T.check("%s: left click puts %s into the pocket" % (("host", "guest")[k], ORES[luck][1]),
                pocket(k, item) == 1 and pocket(k, item, True) == 1 and pocket(1 - k, item) == 0 and s["held"] == 0 and s["pieces"] == 0 and s["hopperfinds"] == 0, str(s))
    return f


def stone_stays():
    s = state()
    T.check("stone does not go into the pocket (the four ores are there)", carried(0) == S["piece"] and s["bags"] == 4 and s["held"] == 1, str(s))


def fill_pocket():
    stash = server_pawn(1).get_component_by_class(unreal.COMP_PrisonerStash)
    for i in range(5):
        d = unreal.InventoryItemData()
        d.set_editor_property("item_id", "Test%d" % i)
        d.set_editor_property("quantity", 1)
        d.set_editor_property("category", unreal.ItemCategory.CONTRABAND)
        stash.add_contraband_item(d)


def full_pocket():
    s = state()
    T.check("with a full pocket the ore stays in the hands", carried(1) == S["piece"] and pocket(1, "GoldNugget") == 0 and s["pieces"] == 1, str(s))


def hopper():
    return T.actors(0, unreal.CaveHopper)[0]


def to_hopper(k):
    h = hopper().get_actor_location()
    put(k, V(h.x, h.y, h.z + 45) + hopper().get_actor_right_vector() * 105.0)


def aim_hopper(k):
    look(k, hopper().get_actor_location() + V(0, 0, 20))


def hopper_has(n, label):
    def f():
        s = state()
        T.check(label, s["hopperfinds"] == n and s["held"] == 0, str(s))
    return f


def hopper_models():
    for k in (0, 1):
        h = T.actors(k, unreal.CaveHopper)[0]
        seen = sorted(set(c.static_mesh.get_name() for c in h.get_components_by_class(unreal.StaticMeshComponent) if c.get_name().startswith("Nugget_") and c.is_visible()))
        T.check("%s sees the right models on the heap" % ("host", "guest")[k], seen == sorted("SM_CaveOre_" + o[1] for o in ORES), str(seen))
    h = hopper().get_actor_location()
    T.capture(0, h + V(70, 95, 150), h + V(0, 0, 45), "on_the_cart")


# ---- frame time: 60 ores, the old model and the new ones in turn
def heap():
    put(0, at(-420, 0, 110))
    put(1, at(-420, 150, 110))
    for luck in range(4):
        cave().debug_drop_pieces(at(-190, 0, 70), 15, 0, luck)


def aim_heap():
    look(0, at(-190, 0, 0))


def wear(old):
    def f():
        nugget = unreal.load_asset("/Game/Art/DailyCave/SM_MineCart_Nugget")
        for k in (0, 1):
            for o in T.actors(k, unreal.CaveOddity):
                v = visual(o)
                S["new"].setdefault(o.get_path_name(), v.static_mesh)
                v.set_material(0, nugget.get_material(0) if old else S["new"][o.get_path_name()].get_material(0))
                v.set_static_mesh(nugget if old else S["new"][o.get_path_name()])
    return f


def sample(label):
    def f():
        u = unreal.RYTestLibrary.get_unit_times_ms()
        S["ms"].setdefault(label, []).append((u.x, u.y, u.w))
    return [(0.03, f) for _ in range(70)]


def median(rows, i):
    v = sorted(r[i] for r in rows)
    return v[len(v) // 2]


def report():
    for label in ("old", "new"):
        r = S["ms"][label]
        T.log("MS %-4s game %.2f  draw %.2f  gpu %.2f  (median of %d)" % (label, median(r, 0), median(r, 1), median(r, 2), len(r)))
    a, b = S["ms"]["old"], S["ms"]["new"]
    T.check("60 new ores cost less than 0.3 ms of the graphics card", median(b, 2) - median(a, 2) < 0.3, "%.2f ms" % (median(b, 2) - median(a, 2)))


def four():
    for o in T.actors(0, unreal.CaveOddity):
        o.destroy_actor()
    for i in range(4):
        cave().debug_drop_pieces(at(-300, 60 - 40 * i, 40), 1, 0, i)


def pictures():
    T.capture(0, at(-405, 0, 75), at(-300, 0, 0), "four_ores")


def hold_picture():
    T.shot(0, "held_own_view")


def main():
    steps = [(1.5, start)]
    for luck, k in ((0, 1), (1, 0), (2, 1), (3, 0)):
        steps += take(k, 0, luck) + [(0.1, models(luck))] + ([(0.1, hold_picture), (0.4, lambda: None)] if luck == 1 else []) + [(0.1, lambda k=k: click(k)), (0.6, pocketed(k, luck))]
    steps += take(0, 4, 255) + [(0.1, lambda: click(0)), (0.5, stone_stays), (0.1, lambda: S["piece"].destroy_actor()), (0.3, lambda: None)]
    # both paths: the pockets into the hopper, then one more straight from the floor
    for k, n in ((0, 2), (1, 4)):
        steps += [(0.1, lambda k=k: to_hopper(k)), (0.6, lambda k=k: aim_hopper(k)), (0.4, lambda k=k: use(k)), (0.6, hopper_has(n, "%s empties the pocket into the cart" % ("host", "guest")[k]))]
    steps += [(0.1, start)] + take(1, 0, 1) + [(0.1, lambda: to_hopper(1)), (0.6, lambda: aim_hopper(1)), (0.4, lambda: use(1)), (0.6, hopper_has(5, "an ore from the floor goes into the cart")), (0.8, hopper_models), (0.3, start), (0.1, fill_pocket)]
    steps += take(1, 0, 1) + [(0.1, lambda: click(1)), (0.5, full_pocket), (0.1, lambda: S["piece"].destroy_actor()), (0.2, heap), (0.3, aim_heap), (4.0, lambda: None)]
    for _ in range(3):
        steps += [(0.1, wear(True)), (0.8, lambda: None)] + sample("old") + [(0.1, wear(False)), (0.8, lambda: None)] + sample("new")
    steps += [(0.1, report), (0.1, four), (2.0, pictures), (0.6, pictures), (0.6, lambda: None)]
    return steps


T.run("g76_ores", main())

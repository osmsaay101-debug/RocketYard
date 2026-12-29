# Rocket Yard - G-286, G-305: 2 player PIE. Both prisoners are caught at once: the game goes on, each sits in a cell of his own. Then the client is
# put into cell 2 to 8, one after the other: he stands in the room, on its floor, behind a shut door. At the end the bag with 3 to 8 slots.
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G, V, L = unreal.GameplayStatics, unreal.Vector, unreal.RYTestLibrary
S = {"n": {}}


def spawn(k):
    return G.get_player_controller(T.world(0), k).get_controlled_pawn()


def stash(k):
    return spawn(k).get_editor_property("stash_component")


def inside(k):
    return stash(k).get_editor_property("is_in_solitary_cell")


def lock(k, number=0):
    S["n"][k] = L.lock_up_for_test(spawn(k), number)


def cells(k):
    return sorted(T.actors(k, unreal.SolitaryCell), key=lambda c: c.get_name())


def cell_of(k):
    """The door he sits behind: the nearest one whose room he is in, and where he is from its hinge"""
    best = None
    for c in cells(0):
        at = c.get_actor_transform().inverse_transform_location(spawn(k).get_actor_location())
        if -330 < at.x < -20 and -340 < at.y < 210 and (best is None or abs(at.x + 150) + abs(at.y) < best[2]):
            best = (c, at, abs(at.x + 150) + abs(at.y))
    return best


def trace(a, b, ignore):
    hit = unreal.SystemLibrary.line_trace_single(T.world(0), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore, unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    return (t[9], t[10], t[3]) if t else (None, None, -1.0)


def both():
    T.check("eight doors on both machines", len(cells(0)) == 8 and len(cells(1)) == 8, "%d %d" % (len(cells(0)), len(cells(1))))
    lock(0)
    lock(1)


def both_in():
    a, b = cell_of(0), cell_of(1)
    T.log("numbers %s" % S["n"])
    T.check("both are locked up", inside(0) and inside(1))
    T.check("each in a cell of his own", bool(a and b) and a[0] != b[0] and S["n"][0] != S["n"][1])
    T.check("the game goes on", not T.gs(0).get_editor_property("match_lost"))
    T.check("and is saved", T.gm().save_island_now())


def check_cell(n):
    p, c = spawn(1).get_actor_location(), cell_of(1)
    T.check("cell %d: he is in the room" % n, inside(1) and bool(c), str(c and c[1]))
    if not c:
        return
    floor = trace(p, p - V(0, 0, 200), [spawn(1)])
    T.check("cell %d: on its floor" % n, 70 < floor[2] < 110, "%s %.0f" % (floor[0] and floor[0].get_name(), floor[2]))
    X = c[0].get_actor_transform()
    for y in (-20, -68, -116):
        h = trace(X.transform_location(V(-60, y, 110)), X.transform_location(V(60, y, 110)), [spawn(1), spawn(0)])
        T.log("cell %d, doorway at %d: %s / %s" % (n, y, h[0] and h[0].get_name(), h[1] and h[1].get_name()))
        T.check("cell %d: the door shuts the opening at %d" % (n, y), h[0] == c[0])
    T.check("cell %d: not where he was before" % n, c[0].get_path_name() not in S.setdefault("seen", []))
    S["seen"].append(c[0].get_path_name())
    S["eye"] = (X.transform_location(V(190, 60, 170)), X.transform_location(V(-60, -90, 100)), "cell_%d" % n)
    T.capture(0, *S["eye"])


def bag(level, xray, n, k=0):
    L.set_tool_levels_for_test(spawn(k), [1, 1, 1, 1, 1])
    goods = {"Weed_Green": "Şifalı Bitki", "Weed_Purple": "Adaçayı", "Diamond": "Elmas", "GoldNecklace": "Altın Kolye", "GoldWatch": "Altın Saat", "Emerald": "Zümrüt", "MineRuby": "Yakut", "XRayProofBag": "X-Ray Korumalı Çanta"}
    items = []
    for g in list(goods)[:n]:
        i = unreal.InventoryItemData()
        i.set_editor_property("item_id", g)
        i.set_editor_property("display_name", goods[g])
        i.set_editor_property("category", unreal.ItemCategory.CONTRABAND)
        i.set_editor_property("quantity", 1)
        items.append(i)
    L.restore_old_bag_for_test(spawn(k), [], items)
    T.log("bag: %d slots for %d things" % (stash(k).get_bag_slots(), n))


def guest_bag():
    bag(1, False, 8, 1)


def guest_sees():
    mine = T.pawn(1).get_editor_property("stash_component")
    T.check("the guest's old bag lost nothing on his own machine", len(mine.get_editor_property("secret_stash")) == 8 and mine.get_bag_slots() == 8)
    T.check("a new bag has three slots there", mine.get_bag_capacity() == 3, str(mine.get_bag_capacity()))
    T.log("line: %s" % T.text(0, "Txt_ActiveNightBoat"))


def left():
    S["before"] = [r.get_editor_property("cell_number") for r in T.gm().get_offline_records()]
    T.log("kept for him: %s" % S["before"])
    T.reconnect_client()


def back():
    lock(1)
    T.check("he comes back to his own cell", S["before"] == [S["n"][1]] and S["n"][1] != S["n"][0], "%s %s" % (S["before"], S["n"]))


steps = [(4.0, both), (1.5, both_in)]
steps += [("until", 70.0, lambda: not inside(0) and not inside(1), "both are out again"), (1.0, lambda: T.check("both are out after their time", not inside(0) and not inside(1)))]
steps += [(0.5, lambda: G.get_player_controller(T.world(0), 0).get_controlled_pawn().set_actor_location(V(12690, -16500, 560), False, True))]
for n in (3, 5, 7, 2, 4, 6, 8):  # cell 1 is the host's
    steps += [(0.5, lambda n=n: lock(1, n)), (1.5, lambda n=n: check_cell(n)), (0.6, lambda: T.capture(0, *S["eye"]))]
steps += [(0.5, lambda: bag(1, False, 2)), (0.5, lambda: L.press_game_key(T.pc(0), "Tab")), (2.0, lambda: T.shot(0, "bag_3")),
          (1.0, lambda: bag(1, False, 8)), (2.0, lambda: T.shot(0, "bag_8")), (1.0, guest_bag), (1.5, guest_sees), (0.5, T.disconnect_client), (3.0, left), ("until", 60.0, T.client_joined, "the client is back"), (3.0, back), (1.0, lambda: T.check("and sits there", inside(1)))]
T.run("g286_own_cell", steps)

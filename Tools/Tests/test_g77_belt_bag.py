# G-77 - the belt bag: five slots, contraband only (host and guest).
#   1 goods never get in: they are pieces before his feet, whichever way they are handed over
#   2 five kinds fit, more of the same kind goes onto its slot, a sixth kind falls to the ground; the find prompt with a full bag adds no suspicion
#   3 a save from before (nine kinds, a basket, a stuffed fish): nothing is lost, the goods come out once, nothing new gets in
#   4 the window has five slots, more only while the old save fills them; dragging with the mouse moves and drops
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g77_belt_bag.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, CAT, LIB = unreal.Vector, unreal.ItemCategory, unreal.RYTestLibrary
SPOT = V(1800, -13000, 470)  # the main road
WHO = ("host", "guest")
REAL = [("Diamond", "Elmas"), ("GoldNugget", "Altın"), ("MineRuby", "Yakut"), ("GoldNecklace", "Altın Kolye"), ("GoldWatch", "Kaçak Altın Saat")]
S = {}


def item(iid, qty=1, cat=CAT.CONTRABAND, **more):
    it = unreal.InventoryItemData()
    for n, v in dict(dict(item_id=iid, display_name=iid, category=cat, quantity=qty, base_value=50, quota_value=1), **more).items():
        it.set_editor_property(n, v)
    return it


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def stash(k, own=False):
    return (T.pawn(k) if own else srv(k)).get_stash_component()


def bag(k, own=False):
    return {str(i.item_id): i.quantity for i in stash(k, own).get_editor_property("secret_stash")}


def slots(k, own=False):
    return sorted(i.slot_index for i in stash(k, own).get_editor_property("secret_stash"))


def goods(k, iid):
    return stash(k).count_item(False, iid)


def ground(iid):
    return sum(1 for p in T.actors(0, unreal.ItemPickupActor) if str(p.get_editor_property("item_data").item_id) == iid)


def each(f):
    def g():
        for k in (0, 1):
            f(k)
    return g


def rpc(k, text):
    LIB.call_later(T.pawn(k).get_stash_component(), text, 0.0)


def start(k):
    where = SPOT + V(0, 900 * k, 0)
    LIB.move_later(srv(k), where, 0.0)
    if k:
        LIB.move_later(T.pawn(k), where, 0.0)
    LIB.call_later(T.pawn(k), "Server_EquipToolSlot 0", 0.0)


def give_goods(k):
    stash(k).add_contraband_item(item("Wood", 2, CAT.LEGAL_QUOTA))  # the wrong way on purpose
    stash(k).add_legal_item(item("Stone", 1, CAT.LEGAL_QUOTA))


def c_goods(k):
    T.check("%s: goods do not get into the bag" % WHO[k], bag(k) == {} and bag(k, True) == {} and goods(k, "Wood") == 2 and goods(k, "Stone") == 1,
            "%s wood %d stone %d" % (bag(k), goods(k, "Wood"), goods(k, "Stone")))


def fill(k):
    for iid, name in REAL:
        stash(k).add_contraband_item(item(iid, 2, display_name=name))
    stash(k).add_contraband_item(item("Diamond", 3))
    stash(k).add_contraband_item(item("Late%d" % k))


def c_full(k):
    want = {iid: 5 if iid == "Diamond" else 2 for iid, _ in REAL}
    T.check("%s: five kinds fit, the same kind stacks, the sixth kind falls" % WHO[k],
            bag(k) == want and bag(k, True) == want and slots(k) == slots(k, True) == [0, 1, 2, 3, 4] and ground("Late%d" % k) == 1,
            "%s %s ground %d" % (bag(k), slots(k), ground("Late%d" % k)))
    S["susp", k] = stash(k).get_editor_property("suspicion_level")
    LIB.offer_contraband_later(srv(k).get_controller(), item("Found%d" % k))


def c_choice(k):
    T.check("%s: a find with a full bag lies on the ground, no suspicion" % WHO[k],
            "Found%d" % k not in bag(k) and ground("Found%d" % k) == 1 and stash(k).get_editor_property("suspicion_level") <= S["susp", k],
            "ground %d suspicion %.0f -> %.0f" % (ground("Found%d" % k), S["susp", k], stash(k).get_editor_property("suspicion_level")))


def cells(k):
    return sum(T.shown(k, "SecretCellSize_%d" % i) for i in range(14))


def c_window(want, name, head):
    def f(k):
        T.check("%s: %s: %d slots on the screen" % (WHO[k], name, want), cells(k) == want and T.text(k, "Txt_ContrabandHeaderCount") == "KAÇAK ZULA" and T.widget(k, "LegalGrid") is None,
                "%d, %s" % (cells(k), T.text(k, "Txt_ContrabandHeaderCount")))
        T.shot(k, "%s_%s" % (name.replace(" ", "_"), WHO[k]))
    return f


def slot_of(k, iid):
    return next((i.slot_index for i in stash(k).get_editor_property("secret_stash") if str(i.item_id) == iid), None)


def drag(iid, to):
    def f(k):
        LIB.drag_on(T.hud(k), T.widget(k, "SecretCellSize_%d" % slot_of(k, iid)), T.widget(k, "SecretCellSize_%d" % to) if to is not None else None)
    return f


def c_swapped(k):
    T.check("%s: dragging a stone onto another slot swaps the two" % WHO[k], slot_of(k, "Diamond") == 4 and slot_of(k, "GoldWatch") == 0 and slots(k) == [0, 1, 2, 3, 4])


def c_dragged_out(k):
    T.check("%s: dragged out of the window it lies on the ground" % WHO[k], "GoldWatch" not in bag(k) and "GoldWatch" not in bag(k, True) and ground("GoldWatch") == 2, "%s ground %d" % (bag(k), ground("GoldWatch")))
    rpc(k, "Server_MoveOrSplitItem 4 0 2")


def c_split(k):
    q = sorted(i.quantity for i in stash(k).get_editor_property("secret_stash") if str(i.item_id) == "Diamond")
    T.check("%s: a stack splits into the free slot" % WHO[k], q == [2, 3] and slots(k) == [0, 1, 2, 3, 4], str(q))
    rpc(k, "Server_MoveOrSplitItem 4 7 1")  # a slot that does not exist
    rpc(k, "Server_DropItemFromSlot 5 0")


def c_bad_slot(k):
    T.check("%s: a slot beyond the bag is refused" % WHO[k], slots(k) == [0, 1, 2, 3, 4] and sum(bag(k).values()) > 0)


def old_save(k):
    nine = [item("Old%d" % i, i + 1, slot_index=8 - i) for i in range(9)]
    basket = [item("Wood", 3, CAT.LEGAL_QUOTA), item("StuffedFish", 2, CAT.LEGAL_QUOTA, hidden_contraband_id="Diamond", hidden_contraband_name="Elmas", hidden_contraband_value=350),
              item("Corn%d" % k, 2, CAT.LEGAL_QUOTA)]
    S["wood", k] = goods(k, "Wood")
    S["rec", k] = LIB.restore_old_bag_for_test(srv(k), basket, nine)


OLD = dict({"Old%d" % i: i + 1 for i in range(9)}, Diamond=2)


def c_old(k):
    rec = S["rec", k]
    d = [i.base_value for i in stash(k).get_editor_property("secret_stash") if str(i.item_id) == "Diamond"]
    T.check("%s: an old save with nine kinds and a full fish loses nothing" % WHO[k], bag(k) == OLD and bag(k, True) == OLD and slots(k) == list(range(10)) and d == [350], "%s %s" % (bag(k), slots(k)))
    T.check("%s: its basket lies before him" % WHO[k], goods(k, "Wood") == S["wood", k] + 3 and goods(k, "Corn%d" % k) == 2, "wood %d -> %d" % (S["wood", k], goods(k, "Wood")))
    T.check("%s: the next save holds the bag and no basket" % WHO[k], len(rec.legal_basket) == 0 and len(rec.secret_stash) == 10, "%d / %d" % (len(rec.legal_basket), len(rec.secret_stash)))
    S["wood", k] = goods(k, "Wood")
    S["rec", k] = LIB.restore_old_bag_for_test(srv(k), rec.legal_basket, rec.secret_stash)
    stash(k).add_contraband_item(item("New%d" % k))
    stash(k).add_contraband_item(item("Old0", 4))


def c_again(k):
    want = dict(OLD, Old0=5)
    T.check("%s: saved and opened again: all there, the goods did not double" % WHO[k], bag(k) == want and goods(k, "Wood") == S["wood", k], "%s wood %d -> %d" % (bag(k), S["wood", k], goods(k, "Wood")))
    T.check("%s: nothing new gets in, more of an old kind does" % WHO[k], ground("New%d" % k) == 1 and "New%d" % k not in bag(k), "ground %d" % ground("New%d" % k))


def drop_first(k):
    rpc(k, "Server_DropItemFromSlot %d 0" % min(slots(k)))


def c_seven(k):
    # the slots of the server and of the window agree while the bag shrinks
    T.check("%s: three taken out: seven slots, every item in one of them" % WHO[k], len(bag(k)) == 7 and stash(k).get_bag_slots() == 7 and cells(k) == 7
            and sum(T.shown(k, "SecretCellIcon_%d" % i) for i in range(14)) == 7, "%d kinds, %d slots, %d cells" % (len(bag(k)), stash(k).get_bag_slots(), cells(k)))


def late(k):
    stash(k).add_contraband_item(item("Again%d" % k))


def c_five(k):
    T.check("%s: with five left the bag is still full" % WHO[k], len(bag(k)) == 5 and ground("Again%d" % k) == 1 and stash(k).get_bag_slots() == 5, "%d kinds" % len(bag(k)))


def c_four(k):
    T.check("%s: with four left a new kind fits again" % WHO[k], len(bag(k)) == 5 and "Again%d" % k in bag(k) and slots(k) == [0, 1, 2, 3, 4] and cells(k) == 5, "%s %s" % (bag(k), slots(k)))


one = (0.3, each(drop_first))
steps = [(2.0, each(start)), (1.0, each(give_goods)), (0.8, each(c_goods)), (0.1, each(fill)), (1.0, each(c_full)),
          (1.5, each(lambda k: LIB.call_later(T.pc(k).get_top_window(), "ChooseStealToStash", 0.0))), (1.0, each(c_choice)),
          (0.2, each(lambda k: T.hud(k).set_inventory_open(True))), (1.0, each(c_window(5, "full bag", "KACAK ZULA  (5/5)"))),
          (0.8, each(drag("Diamond", 4))), (0.6, each(c_swapped)), (0.1, each(drag("GoldWatch", None))), (0.8, each(c_dragged_out)), (0.6, each(c_split)), (0.6, each(c_bad_slot)),
          (0.1, each(old_save)), (1.0, each(c_old)), (1.0, each(c_again)), (0.6, each(c_window(10, "old save", "KACAK ZULA  (10/5)"))),
          one, one, one, (0.8, each(c_seven)), one, one, (0.6, each(late)), (0.6, each(c_five)), one, (0.6, each(late)), (0.8, each(c_four)),
          (0.2, each(c_window(5, "five again", "KACAK ZULA  (5/5)"))), (1.0, lambda: None)]
T.run("g77_belt_bag", steps)

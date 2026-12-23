# F2-03 - Messages carry a severity and the HUD shows them as a colour-coded stack (max 3, repeats "xN").
# Each of the five message kinds of the item is triggered through its real game path on the server,
# for the host (player 0) and for the client (player 1), and the colour is read on that player's own HUD:
#   item pickup (ItemPickupActor.Interact) -> Success, quota delivery (QuotaDropoffActor.Interact) -> Success,
#   X-ray alarm (walk into BridgeDetectorGate with contraband) -> Danger,
#   solitary penalty (GM.SendToSolitary) -> Danger, night boat sale (Server_OfferSale) -> Success.
# Also: stack limit, repeat counter, the work progress ring (no longer read from message text).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
COL = {  # text colour of a notice, from WBP_MainHUDInternal.h
    "Info": (0.95, 0.93, 0.87),
    "Success": (0.35, 0.86, 0.48),
    "Warning": (0.89, 0.72, 0.18),
    "Danger": (0.78, 0.20, 0.16),
}
S = {}


# ------------------------------------------------------------ server-side access to player k

def spc(k):
    """Player k's controller in the server world (k=1 is the client's controller on the server)."""
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def stash(k):
    return spawn(k).get_editor_property("stash_component")


def item(item_id, name, cat, value=10, qty=1):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", item_id)
    it.set_editor_property("display_name", name)
    it.set_editor_property("category", cat)
    it.set_editor_property("base_value", value)
    it.set_editor_property("quota_value", 1)
    it.set_editor_property("quantity", qty)
    return it


def later(target, command, delay=0.0):
    """Runs the call on the next game tick (outside Python's script guard, which would run Client RPCs
    locally on the server instead of sending them to the client)."""
    unreal.RYTestLibrary.call_later(target, command, delay)


def interact(actor, controller):
    later(actor, "Interact %s" % controller.get_path_name())


def move_to(k, loc):
    spawn(k).set_actor_location(loc, False, True)


def walk_into(k, loc):
    unreal.RYTestLibrary.move_later(spawn(k), loc, 0.0)


def say(k, msg, severity, delay):
    later(spc(k), 'Client_ShowStatusMessage "%s" %s' % (msg, severity), delay)


# ------------------------------------------------------------ reading the notice stack of player k's own HUD

def notices(k):
    stack = T.widget(k, "NoticeStack")
    out = []
    if not stack:
        return out
    for border in stack.get_all_children():
        row = border.get_content()
        label = None
        for c in row.get_all_children():
            if isinstance(c, unreal.SizeBox) and c.get_content() and isinstance(c.get_content(), unreal.TextBlock):
                label = c.get_content()
        if label:
            col = label.get_editor_property("color_and_opacity").get_editor_property("specified_color")
            out.append((str(label.get_text()), (col.r, col.g, col.b)))
    return out


def find_notice(k, part):
    for txt, col in notices(k):
        if part in txt:
            return txt, col
    return None


def severity_of(col):
    for name, c in COL.items():
        if all(abs(a - b) < 0.02 for a, b in zip(col, c)):
            return name
    return "?"


def wait_notice(k, part, key):
    def cond():
        n = find_notice(k, part)
        if n:
            S[(k, key)] = n
        return bool(n)
    return ("until", 4.0, cond, "%s %s" % (T.side(k), key))


def expect(k, key, want):
    n = S.get((k, key))
    T.check("%s: %s shown" % (T.side(k), key), n is not None, repr(n[0]) if n else "not in stack: %r" % notices(k))
    if n:
        T.check("%s: %s colour is %s" % (T.side(k), key, want), severity_of(n[1]) == want, "got %s %r" % (severity_of(n[1]), n[1]))


# ------------------------------------------------------------ scenarios

def s_start():
    for k in (0, 1):
        T.check("%s: notice stack exists" % T.side(k), T.widget(k, "NoticeStack") is not None)
        T.check("%s: stack starts empty" % T.side(k), notices(k) == [], repr(notices(k)))


def s_pickup(k):
    def f():
        # the game's own drop puts an ItemPickupActor on the ground; picking it up is the message under test
        st = stash(k)
        st.add_legal_item(item("Wood", "Odun", unreal.ItemCategory.LEGAL_QUOTA, 2, 3))
        slot = next(i.slot_index for i in st.get_editor_property("legal_basket") if str(i.item_id) == "Wood")
        S["pickups_before"] = set(x.get_name() for x in T.actors(0, unreal.ItemPickupActor))
        st.server_drop_item_from_slot(False, slot, 3)
        T.log("%s: dropped Wood x3 from slot %d" % (T.side(k), slot))
    return f


def s_pickup_take(k):
    def f():
        new = [x for x in T.actors(0, unreal.ItemPickupActor) if x.get_name() not in S["pickups_before"]]
        T.check("%s: dropped item lies on the ground" % T.side(k), len(new) == 1, "%d new pickups" % len(new))
        if new:
            interact(new[0], spc(k))
            T.log("%s: picked the Wood back up" % T.side(k))
    return f


def s_delivery(k):
    def f():
        box = T.actors(0, unreal.QuotaDropoffActor)
        T.check("map has a quota drop-off box", len(box) > 0)
        interact(box[0], spc(k))
        T.log("%s: interacted with the quota drop-off" % T.side(k))
    return f


def s_xray(k):
    def f():
        gates = T.actors(0, unreal.BridgeDetectorGate)
        T.check("map has an X-ray gate", len(gates) > 0)
        stash(k).add_contraband_item(item("Diamond", "Elmas", unreal.ItemCategory.CONTRABAND, 120))
        trig = gates[0].get_editor_property("detector_trigger")
        # guards near the gate would chase and jail the player after the alarm, which makes later steps random
        gate = trig.get_world_location()
        for g in T.actors(0, unreal.AI_GuardPatrol):
            if (g.get_actor_location() - gate).length() < 6000:
                g.set_actor_location(g.get_actor_location() + unreal.Vector(0, 40000, 0), False, True)
                T.log("moved guard %s away from the gate" % g.get_name())
        S["home_%d" % k] = spawn(k).get_actor_location()
        move_to(k, unreal.Vector(0, 0, 3000))  # step away first so walking in is a fresh overlap
        walk_into(k, trig.get_world_location())
        S["gate"] = trig
        T.log("%s: walked into the X-ray gate with a diamond (gate %s)" % (T.side(k), trig.get_world_location()))
    return f


def s_sale(k):
    def f():
        boats = [b for b in T.actors(0, unreal.PirateBoatBase) if b.get_editor_property("bIsPresent")]
        T.check("a night boat is at the pier", len(boats) > 0, "%d boats present" % len(boats))
        if not boats:
            return
        necklace = item("GoldNecklace", "Altin Kolye", unreal.ItemCategory.CONTRABAND, 80)
        stash(k).add_contraband_item(necklace)
        move_to(k, boats[0].get_actor_location() + unreal.Vector(0, 0, 150))
        price = boats[0].trader.get_price(necklace)  # asked no more than he pays, he always says yes
        later(spc(k), "Server_OfferSale %s GoldNecklace 1 %d false" % (boats[0].get_path_name(), price))
        T.log("%s: offered a necklace to %s for %d" % (T.side(k), boats[0].get_name(), price))
    return f


def s_penalty(k):
    def f():
        later(T.gm(), "SendToSolitary %s" % spawn(k).get_path_name())
        T.log("%s: sent to solitary" % T.side(k))
    return f


def s_stack_and_repeat():
    # fixed order: five different lines, then the same warning three times
    for i in range(5):
        say(1, "Yigin testi %d" % i, "Info", 0.05 + 0.05 * i)
    for i in range(3):
        say(1, "Tekrar testi", "Warning", 0.40 + 0.05 * i)


def stack_ready():
    return find_notice(1, "Tekrar testi") is not None


def s_after_stack():
    n = notices(1)
    T.check("client: at most 3 notices on screen", len(n) <= 3, repr([x[0] for x in n]))
    rep = find_notice(1, "Tekrar testi")
    T.check("client: repeated message counted, not stacked", rep is not None and rep[0].endswith("×3")
            and sum(1 for x in n if "Tekrar testi" in x[0]) == 1, repr(rep))
    T.check("client: repeated message is Warning colour", rep is not None and severity_of(rep[1]) == "Warning", repr(rep))
    T.check("client: oldest notices dropped", find_notice(1, "Yigin testi 0") is None, repr([x[0] for x in n]))


def s_progress():
    S["before_progress"] = len(notices(1))
    later(spc(1), 'Client_ShowWorkProgress "CEVHER 3 / 5" 0.6')


def progress_shown():
    return T.text(1, "Txt_RadialProgressLabel") == "CEVHER 3 / 5" and T.shown(1, "Txt_RadialProgressLabel")


def s_after_progress():
    T.check("client: work progress ring shows the sent label", progress_shown(), repr(T.text(1, "Txt_RadialProgressLabel")))
    T.check("client: work progress adds no text notice", not any("CEVHER" in x[0] for x in notices(1)), repr(notices(1)))


def s_expire():
    for k in (0, 1):
        T.check("%s: notices expire" % T.side(k), notices(k) == [], repr(notices(k)))



def fast_boats():
    # F5-01: night boats sail in before trade opens (26 s); the test only needs one at the pier
    for b in T.actors(0, unreal.PirateBoatBase):
        b.voyage.set_editor_property("arrive_seconds", 0.5)

steps = [(3.0, s_start)]
for k in (0, 1):
    steps += [
        (0.5, s_pickup(k)), (0.5, s_pickup_take(k)), wait_notice(k, "Yerden alindi", "item pickup"), (0.1, lambda k=k: expect(k, "item pickup", "Success")),
        (0.5, s_delivery(k)), wait_notice(k, "kotaya teslim edildi", "quota delivery"), (0.1, lambda k=k: expect(k, "quota delivery", "Success")),
    ]
steps += [(0.3, lambda: T.shot(0, "1_pickup_and_delivery"))]
for k in (0, 1):
    steps += [(4.5, s_xray(k)), wait_notice(k, "X-RAY ALARMI", "x-ray alarm"),
              (0.1, lambda k=k: T.log("%s pawn at %s" % (T.side(k), spawn(k).get_actor_location()))),
              (0.1, lambda k=k: expect(k, "x-ray alarm", "Danger"))]
steps += [(0.3, lambda: T.shot(0, "2_xray_alarm"))]
steps += [(4.5, s_stack_and_repeat), (0.7, lambda: None), ("until", 3.0, stack_ready, "stack"), (0.3, s_after_stack),
          (0.3, lambda: T.shot(0, "3_stack_and_repeat")),
          (0.5, s_progress), ("until", 3.0, progress_shown, "progress"), (0.1, s_after_progress)]
# night: the boat comes to the pier
steps += [(0.1, fast_boats), (1.0, lambda: T.gm().advance_phase()), (1.0, lambda: T.gm().advance_phase())]
for k in (0, 1):
    steps += [(4.5, s_sale(k)), wait_notice(k, "Anlaştık", "boat sale"), (0.1, lambda k=k: expect(k, "boat sale", "Success"))]
for k in (0, 1):
    steps += [(0.5, s_penalty(k)), wait_notice(k, "HUCREYE ATILDIN", "solitary penalty"), (0.1, lambda k=k: expect(k, "solitary penalty", "Danger"))]
steps += [(0.3, lambda: T.shot(0, "4_sale_and_penalty")), (6.0, s_expire), (1.0, lambda: None)]

T.run("f2_03_notifications", steps)

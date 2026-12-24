# F5-03, G-98 - Haggling with a trader: a prisoner names a price for each piece, the server knows what the trader pays and
# rolls the dice; each "no" costs patience with that prisoner alone. Two players (host + client), both aboard tonight's boat.
# 1) Prices: the trader, not the item in the bag, decides what it is worth (DT_TradeGoods), the same on both machines; his
#    price is always taken, the more is asked the smaller the chance, and at three times the price there is none.
# 2) The host sells one diamond with the buttons of the trade window.
# 3) The host asks far too much until the trader has had enough of him: each "no" takes patience, and with none left even his
#    own price is refused and the diamonds stay in the bag.
# 4) The client's patience is still full (server and client both see it). It sells ONE diamond for the trader's price over
#    the network (Server_OfferSale): one leaves the bag, the coins go up by exactly that price. Sold to the vault, the pocket
#    stays as it is.
# 5) The server checks the request: a thing he does not have, too many, zero pieces, no price: refused, and nothing changes.
#    Of two offers at the same moment only one counts. From far away nothing is sold.
# 6) The client asks far too much over the network: nothing is sold, only its own patience goes down, on both machines.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector
A = unreal.RYSaleAnswer


def boat(k):
    # actor names differ on the client: the client's copy is the boat at the server boat's place
    b = S["boat"]
    if k == 0:
        return b
    loc = b.get_actor_location()
    return min(T.actors(k, unreal.PirateBoatBase), key=lambda a: a.get_actor_location().distance(loc))


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    live = [a for a in found if a.get_controller() is not None]
    return (live or found or [None])[0]


def item(iid, qty=1, value=100):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", iid)
    it.set_editor_property("category", unreal.ItemCategory.CONTRABAND)
    it.set_editor_property("quantity", qty)
    it.set_editor_property("base_value", value)
    return it


def bag(who):
    """{item: pieces} in the belt bag of a prisoner in the server world"""
    out = {}
    for i in who.get_stash_component().get_editor_property("secret_stash"):
        out[str(i.item_id)] = out.get(str(i.item_id), 0) + max(1, i.quantity)
    return out


def coins(who):
    return who.get_stash_component().get_editor_property("personal_black_market_coins")


def vault():
    return T.gs(0).get_editor_property("shared_vault_coins")


def price(iid):
    return boat(0).trader.get_price(item(iid))


def patience(k, pid):
    """How machine k sees the patience left with the player of this id"""
    ps = [p for p in T.gs(k).get_editor_property("player_array") if p.get_editor_property("player_id") == pid]
    return boat(k).trader.get_patience(ps[0]) if ps else None


def offer(pc, iid, qty, asked):
    """On the server: (answer, paid)"""
    return boat(0).trader.offer(pc, iid, qty, asked, False)


def s_night():
    # trade is aboard only (G-09): tonight's boat has to come in
    gm = T.gm()
    gm.set_editor_property("phase_timer_frozen", True)
    # outside at night they are tased before they get aboard, and once they are up again they are locked up without their diamonds
    for who in (T.pawn(0), server_copy_of_client()):
        who.admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for b in T.actors(0, unreal.PirateBoatBase):
        b.voyage.set_editor_property("arrive_seconds", 2.0)
    gm.advance_phase()
    gm.advance_phase()
    T.log("tonight: %s" % T.gs(0).get_editor_property("active_night_boat_id"))


def keep_guards_away():
    """One that passes the pier sees the diamonds, takes them and locks their owner up: right in the game, chance in this test."""
    at = S["boat"].get_actor_location()
    for g in T.actors(0, unreal.AI_GuardPatrol):
        far = (g.get_actor_location() - at).length()
        if far < 12000:
            T.log("moved %s away, %.0f m from the boat" % (g.get_name(), far / 100))
            g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)


def docked():
    on = [b for b in T.actors(0, unreal.PirateBoatBase) if b.voyage.is_docked() and b.get_editor_property("is_present")]
    if on:
        S["boat"] = on[0]
    return bool(on)


def s_setup():
    b = boat(0)
    keep_guards_away()
    S["copy"] = server_copy_of_client()
    T.check("tonight's boat and the server's copy of the client found", S["copy"] is not None)
    S["host_id"] = T.pawn(0).player_state.get_editor_property("player_id")
    S["cli_id"] = S["copy"].player_state.get_editor_property("player_id")
    T.pawn(0).get_stash_component().add_contraband_item(item("Diamond", 10))
    cs = S["copy"].get_stash_component()
    cs.add_contraband_item(item("Diamond", 4))
    cs.add_contraband_item(item("GoldWatch", 2))
    mid = b.voyage.get_boat_location() - b.get_actor_location()  # a step from the trader towards the middle of the deck
    mid = V(mid.x, mid.y, 0).normal()
    side = V(-mid.y, mid.x, 0) * 55
    S["home"] = S["copy"].get_actor_location()
    S["aboard"] = b.get_actor_location() + mid * 110 + V(0, 0, 40)
    unreal.RYTestLibrary.move_later(S["copy"], S["aboard"] + side, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(0), S["aboard"] - side, 0.0)


# ------------------------------------------------------------ 1: prices and chances

def check_prices():
    b, cb = boat(0), boat(1)
    T.check("both prisoners stand aboard", b.voyage.is_aboard(S["copy"]) and b.voyage.is_aboard(T.pawn(0)))
    T.check("he is open for trade on both machines and is the same buyer (%s)" % b.trader.buyer_id,
            b.trader.is_open() and cb.trader.is_open() and b.trader.buyer_id == cb.trader.buyer_id)
    p = S["price"] = price("Diamond")
    T.check("what a bag says about its worth does not count: $%d" % p, p > 0 and b.trader.get_price(item("Diamond", 1, 1)) == b.trader.get_price(item("Diamond", 1, 99999)) == p)
    T.check("the client reads the same price", cb.trader.get_price(item("Diamond")) == p, str(cb.trader.get_price(item("Diamond"))))
    ps = T.pawn(0).player_state
    c = [b.trader.get_chance(ps, item("Diamond"), round(p * k)) for k in (0.5, 1.0, 1.2, 1.5, 3.0)]
    T.check("his own price or less is always taken, more has a smaller and smaller chance, 3x none: %s" % ["%.2f" % x for x in c],
            c[0] == c[1] == 1.0 and 1.0 > c[2] > c[3] > 0.0 and c[4] == 0.0)


# ------------------------------------------------------------ 2: the window's buttons (host: a click reaches the server at once)

def s_open_window():
    T.open_trade(0, boat(0))


def s_click_offer():
    w = T.trade_window(0)
    S["win"] = w is not None
    T.check("the trade window is open on the host's screen", S["win"])
    if not w:
        return
    if T.shown(0, "Btn_TabSell", w):
        T.press(0, "Btn_TabSell", w)
    T.press(0, "Btn_Goods_0", w)      # the only kind of thing in his bag
    for _ in range(12):
        T.press(0, "Btn_CountLess", w)  # down to one piece
    T.press(0, "Btn_ToPocket", w)
    for _ in range(3):
        T.press(0, "Btn_PriceLess", w)  # not above what the trader pays, so he surely says yes
    S["host_bag"], S["host_coins"] = bag(T.pawn(0)), coins(T.pawn(0))
    T.press(0, "Btn_Offer", w)


def check_click():
    n, paid = bag(T.pawn(0)).get("Diamond", 0), coins(T.pawn(0)) - S.get("host_coins", 0)
    T.check("the offer button sold exactly one diamond (%s -> %d) for $%d" % (S.get("host_bag"), n, paid),
            S["win"] and n == S["host_bag"]["Diamond"] - 1 and 0 < paid <= S["price"])
    w = T.trade_window(0)
    if w:
        T.press(0, "Btn_TradeCloseX", w)


def check_closed():
    T.check("the X closes the window", T.trade_window(0) is None)


# ------------------------------------------------------------ 3: the host wears him out

def s_host_haggles():
    b, ps, pc = boat(0), T.pawn(0).player_state, T.pc(0)
    S["host_left"] = bag(T.pawn(0))["Diamond"]
    left, answers = [b.trader.get_patience(ps)], []
    while left[-1] > 0 and len(answers) < 20:
        answers.append(offer(pc, "Diamond", 1, S["price"] * 3)[0])
        left.append(b.trader.get_patience(ps))
    T.check("each refused offer takes patience: %s" % ["%.2f" % x for x in left], left[0] == 1.0 and left[-1] == 0.0 and all(y < x for x, y in zip(left, left[1:])))
    T.check("he says it is too dear, and at the end that he has had enough", all(a == A.TOO_DEAR for a in answers[:-1]) and answers[-1] == A.FED_UP, str(answers))
    fair = offer(pc, "Diamond", 1, S["price"])
    T.check("then even his own price is refused and the diamonds stay (%s)" % bag(T.pawn(0)), fair[0] == A.FED_UP and fair[1] == 0 and bag(T.pawn(0))["Diamond"] == S["host_left"])


def check_patience():
    for k in (0, 1):
        T.check("%s: patience is kept for each prisoner: host %s, client %s" % (T.side(k), patience(k, S["host_id"]), patience(k, S["cli_id"])),
                patience(k, S["host_id"]) == 0.0 and patience(k, S["cli_id"]) == 1.0)


# ------------------------------------------------------------ 4: the client sells, over the network

def remember():
    S["bag"], S["coins"], S["vault"] = bag(S["copy"]), coins(S["copy"]), vault()


def s_client_sells_one():
    remember()
    T.offer_later(1, boat(1), "Diamond", 1, S["price"])


def check_client_sold():
    now = bag(S["copy"])
    T.check("the client's sale goes through although the host wore him out: %s -> %s" % (S["bag"], now), now == dict(S["bag"], Diamond=S["bag"]["Diamond"] - 1))
    T.check("its coins go up by exactly the price ($%d)" % (coins(S["copy"]) - S["coins"]), coins(S["copy"]) == S["coins"] + S["price"])
    T.check("the client sees its bag and coins", bag(T.pawn(1)) == now and coins(T.pawn(1)) == coins(S["copy"]))
    T.check("a yes costs no patience", patience(0, S["cli_id"]) == 1.0)


def s_client_to_vault():
    remember()
    S["watch"] = price("GoldWatch")
    T.offer_later(1, boat(1), "GoldWatch", 2, S["watch"], True)


def check_vault():
    T.check("both watches in one offer, paid to the vault ($%d -> $%d), not to the pocket" % (S["vault"], vault()),
            "GoldWatch" not in bag(S["copy"]) and vault() == S["vault"] + 2 * S["watch"] and coins(S["copy"]) == S["coins"])


# ------------------------------------------------------------ 5: what the server does not accept

def s_bad_requests():
    remember()
    pc, p = S["copy"].get_controller(), S["price"]
    for label, args in (("a thing he does not have", ("RarePearl", 1, 1)), ("more than he has", ("Diamond", S["bag"]["Diamond"] + 1, p)),
                        ("zero pieces", ("Diamond", 0, p)), ("less than zero pieces", ("Diamond", -3, p)), ("no price", ("Diamond", 1, 0))):
        r = offer(pc, *args)
        T.check("refused: %s" % label, r[0] == A.NO_DEAL and r[1] == 0, str(r))
    T.check("nothing was taken or paid, no patience lost", bag(S["copy"]) == S["bag"] and coins(S["copy"]) == S["coins"] and patience(0, S["cli_id"]) == 1.0)


def s_two_at_once():
    remember()
    for _ in range(2):
        T.offer_later(1, boat(1), "Diamond", 1, S["price"])


def check_two_at_once():
    T.check("of two offers at the same moment one counts: %s -> %s" % (S["bag"], bag(S["copy"])),
            bag(S["copy"]).get("Diamond", 0) == S["bag"]["Diamond"] - 1 and coins(S["copy"]) == S["coins"] + S["price"])


def s_go_away():
    remember()
    unreal.RYTestLibrary.move_later(S["copy"], S["home"], 0.0)


def s_offer_from_far():
    T.log("the client is %.0f m from the trader" % (S["copy"].get_actor_location().distance(boat(0).get_actor_location()) / 100))
    T.offer_later(1, boat(1), "Diamond", 1, S["price"])


def check_far():
    T.check("from far away nothing is sold", bag(S["copy"]) == S["bag"] and coins(S["copy"]) == S["coins"])
    unreal.RYTestLibrary.move_later(S["copy"], S["aboard"], 0.0)


# ------------------------------------------------------------ 6: the client cannot name its own price

def s_client_greedy():
    remember()
    T.offer_later(1, boat(1), "Diamond", 1, S["price"] * 3)


def check_greedy():
    T.check("three times the price over the network: nothing sold", bag(S["copy"]) == S["bag"] and coins(S["copy"]) == S["coins"])
    left = [patience(k, S["cli_id"]) for k in (0, 1)]
    T.check("the client's own patience went down, the same on both machines: %s" % left, left[0] == left[1] and 0.0 <= left[0] < 1.0)


steps = [(2.0, s_night), ("until", 25.0, docked, "the boat is at the pier"), (1.0, s_setup), (1.5, check_prices),
         (0.2, s_open_window), (1.0, s_click_offer), (0.6, check_click), (0.5, check_closed), (0.1, s_host_haggles), (1.0, check_patience),
         (0.2, s_client_sells_one), (1.2, check_client_sold), (0.2, s_client_to_vault), (1.2, check_vault), (0.2, s_bad_requests),
         (0.6, s_two_at_once), (1.2, check_two_at_once), (0.2, s_go_away), (1.0, s_offer_from_far), (1.2, check_far),
         (1.5, s_client_greedy), (1.2, check_greedy)]
T.run("f5_03_boat_patience", steps)

# G-09 - the games on the casino ship, 2 player PIE (listen server + 1 client).
#   1 the ship has seven slot machines, the wheel, the roulette and the blackjack table; both machines have them at the same places
#   2 host and guest play different machines at the same time; the money is right to the coin, both see the same reels
#   3 the wheel takes its price and pays the number it shows
#   4 roulette: both put chips down by looking at the cloth, both say "ready", the ball lies on the same number, payouts by the rules,
#     a chip taken back is money back, no chip once the ball rolls
#   5 blackjack: both at one table; only the one whose turn it is can act; the croupier's closed card is not known to the guest;
#     payouts by what lies on the table
#   6 no money: refused, no debt. When the ship casts off, stakes that were not played go back
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g09_casino_games.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G, V, L = unreal.GameplayStatics, unreal.Vector, unreal.RYTestLibrary
S = {}
WHO = ("host", "guest")
RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
PRIZES = [10, 5, 50, 2, 20, 5, 100, 0]


def spc(k):
    return G.get_player_controller(T.world(0), k)


def srv(k):
    return spc(k).get_controlled_pawn()


def coins(k):
    return srv(k).get_stash_component().get_editor_property("personal_black_market_coins")


def set_coins(k, n):
    have = coins(k)
    stash = srv(k).get_stash_component()
    if have > n:
        stash.spend_personal_coins(have - n)
    elif have < n:
        stash.add_personal_coins(n - have)


def games(k, cls):
    return sorted(T.actors(k, cls), key=lambda a: str(a.get_editor_property("row")))


def one(k, cls):
    return games(k, cls)[0]


def ship():
    return T.actors(0, unreal.CasinoShipBase)[0]


def station(k):
    return srv(k).get_tactile_component().get_active_station()


def st(actor):
    return [int(v) for v in str(actor.get_test_state()).split()]


def at(actor, x, y, z=0.0):
    return actor.get_actor_transform().transform_location(V(x, y, z))


def look(k, spot):
    eye = [c for c in T.pawn(k).get_components_by_class(unreal.CameraComponent) if c.get_name() == "FirstPersonCamera"][0].get_world_location()
    rot = unreal.MathLibrary.find_look_at_rotation(eye, spot)
    T.pc(k).set_control_rotation(rot)


def stand(k, actor, x, y, spot):
    """in the game's own space: where he stands, and what he looks at"""
    srv(k).set_actor_location(at(actor, x, y, 95.0), False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at(actor, x, y, 160.0), spot)
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def interact(k, actor):
    L.call_later(actor, "Interact %s" % spc(k).get_path_name(), 0.0)


def click(k, alt=False):
    t = T.pawn(k).get_tactile_component()
    L.call_later(t, "Debug_LocalInput %d" % (2 if alt else 0), 0.0)
    L.call_later(t, "Debug_LocalInput %d" % (3 if alt else 1), 0.08)


def leave(k):
    L.call_later(T.pawn(k).get_tactile_component(), "LocalRequestEnd", 0.0)


# ------------------------------------------------------------------------------------------------- the ship

def others():
    return list(T.actors(0, unreal.PirateBoatBase)) + list(T.actors(0, unreal.BlackMarketShipBase))


def s_start():
    for k in (0, 1):
        srv(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for boat in [ship()] + others():
        for what in ("arrive_seconds", "leave_seconds"):
            boat.voyage.set_editor_property(what, 6.0)
    T.gm().set_editor_property("phase_timer_frozen", True)
    for _ in range(4):
        if "NIGHT" not in str(T.gs(0).get_editor_property("current_phase")).upper():
            T.gm().advance_phase()


def s_ship():
    T.check("it is night", "NIGHT" in str(T.gs(0).get_editor_property("current_phase")).upper())
    L.call_boats_for_test(T.gm(), ["Casino"])  # it alone: the game gives no second ship its berth either


def moored():
    return ship().voyage.is_docked() and all(b.voyage.get_voyage_state() == unreal.BoatVoyageState.AWAY for b in others())


def c_there():
    want = {unreal.SlotMachine: 7, unreal.PrizeWheel: 1, unreal.RouletteTable: 1, unreal.BlackjackTable: 1}
    for cls, num in want.items():
        a, b = games(0, cls), games(1, cls)
        far = max([(x.get_actor_location() - y.get_actor_location()).length() for x, y in zip(a, b)] or [9999])
        T.check("%s: %d on board, the same place on both machines" % (cls.__name__, num), len(a) == num == len(b) and far < 5.0, "%d/%d, %.1f cm apart" % (len(a), len(b), far))
    T.check("they are open", all(g.is_open() for g in games(0, unreal.SlotMachine) + games(1, unreal.SlotMachine)))
    for k in (0, 1):
        set_coins(k, 300)


VIEWS = [("hall", (560, -30, 335), (-300, 10, 235)), ("hall_back", (-330, -20, 335), (400, 20, 230)), ("slots", (170, 120, 320), (300, 293, 265)),
         ("wheel_near", (-35, -60, 320), (-35, -292, 300)), ("blackjack_near", (-300, 60, 345), (-405, 215, 262)), ("roulette_near", (-380, -150, 625), (-600, 0, 520))]


def view(name, eye, look_to):
    """A picture of the ship with its moving parts, from the client's world. The points are in the ship's drawing (Casino.json), cm."""
    def f():
        t = T.actors(1, unreal.CasinoShipBase)[0].voyage.get_lead_boat_actor().get_actor_transform()
        flat = unreal.Transform(t.translation, t.rotation.rotator(), V(1, 1, 1))
        T.capture(1, flat.transform_location(V(*eye)), flat.transform_location(V(*look_to)), name)
    return f


# ------------------------------------------------------------------------------------------------- slot machines

def s_slots():
    for k in (0, 1):
        m = games(0, unreal.SlotMachine)[k]
        stand(k, m, 95, 0, at(m, 33, 0, 108))


def s_slots_use():
    for k in (0, 1):
        interact(k, games(0, unreal.SlotMachine)[k])


def c_slots():
    for k in (0, 1):
        T.check("%s stands at his own machine" % WHO[k], station(k) == games(0, unreal.SlotMachine)[k])
    S["slot"] = [coins(0), coins(1)]
    S["count"] = [st(games(0, unreal.SlotMachine)[k])[0] for k in (0, 1)]


def pull():
    click(0)
    click(1)


def c_stake():
    for k in (0, 1):
        s = st(games(0, unreal.SlotMachine)[k])
        T.check("%s: the stake is gone, the reels turn, nothing paid yet" % WHO[k], s[0] == S["count"][k] + 1 and s[6] == 1 and coins(k) == S["slot"][k] - s[4], "%s $%d" % (s, coins(k)))
        T.check("%s: his tool is out of the way" % WHO[k], not T.pawn(k).equipped_tool_mesh.is_visible())


def c_paid():
    for k in (0, 1):
        a, b = [st(games(i, unreal.SlotMachine)[k]) for i in (0, 1)]
        T.check("%s: paid what the machine shows" % WHO[k], a[6] == 0 and coins(k) == S["slot"][k] - a[4] + a[5], "%s: $%d -> $%d" % (a, S["slot"][k], coins(k)))
        T.check("%s: the same reels on both machines" % WHO[k], a[:6] == b[:6] and b[6] == 0, "%s / %s" % (a, b))
        S["slot"][k], S["count"][k] = coins(k), a[0]


def c_poor():
    s = st(games(0, unreal.SlotMachine)[0])
    T.check("without money nothing turns, no debt", s[0] == S["count"][0] and coins(0) == 0, "%s $%d" % (s, coins(0)))
    leave(0)
    leave(1)


# ------------------------------------------------------------------------------------------------- wheel

def s_wheel():
    w = one(0, unreal.PrizeWheel)
    set_coins(1, 100)
    stand(1, w, 115, 0, at(w, 24, 0, 140))
    S["wheel"] = st(w)[0]


def c_wheel_turns():
    s = st(one(0, unreal.PrizeWheel))
    T.check("the wheel took $25 and turns", s[0] == S["wheel"] + 1 and s[3] == 1 and coins(1) == 75, "%s $%d" % (s, coins(1)))


def c_wheel():
    a, b = st(one(0, unreal.PrizeWheel)), st(one(1, unreal.PrizeWheel))
    T.check("it paid the number under the flap", a[2] == PRIZES[a[1] % 8] and coins(1) == 75 + a[2], "%s $%d" % (a, coins(1)))
    T.check("both see the same number", a[:3] == b[:3], "%s / %s" % (a, b))


# ------------------------------------------------------------------------------------------------- roulette

def table():
    return one(0, unreal.RouletteTable)


def s_roulette():
    for k in (0, 1):
        set_coins(k, 200)
    stand(0, table(), 170, 100, at(table(), 170, 0, 92))
    stand(1, table(), 230, 100, at(table(), 200, 0, 92))


def s_roulette_use():
    interact(0, table())
    interact(1, table())


def c_roulette():
    T.check("both play at the same table", station(0) == table() and station(1) == table())


def bet(k, field):
    return [(0.25, lambda: look(k, one(k, unreal.RouletteTable).get_field_spot(field))), (0.35, lambda: S.__setitem__("pointed", st(one(k, unreal.RouletteTable))[5])),
            (0.0, lambda: T.check("%s looks at field %d" % (WHO[k], field), S["pointed"] == field, "%d" % S["pointed"])), (0.0, lambda: click(k))]


def c_chips():
    a, b = st(table()), st(one(1, unreal.RouletteTable))
    T.check("four chips of $5 lie there on both machines", a[0] == 1 and a[3:5] == [4, 20] and b[3:5] == [4, 20], "%s / %s" % (a, b))
    T.check("the stakes are paid", [coins(0), coins(1)] == [190, 190], "%d %d" % (coins(0), coins(1)))


def c_back():
    a = st(table())
    T.check("a chip taken back is money back", a[3:5] == [3, 15] and coins(1) == 195, "%s $%d" % (a, coins(1)))


def look_wheel():
    for k in (0, 1):
        look(k, at(one(k, unreal.RouletteTable), 72, 0, 92))


def ready():
    click(0)
    click(1)


def c_spin():
    a = st(table())
    T.check("all are ready: the ball runs at once", a[0] == 2, "%s" % a)
    look(0, one(0, unreal.RouletteTable).get_field_spot(20))


def c_late():
    T.check("no chip once the ball runs", st(table())[3:5] == [3, 15] and coins(0) == 190)


def c_number():
    a, b = st(table()), st(one(1, unreal.RouletteTable))
    n = a[2]
    T.check("the same number on both machines", a[2] == b[2] and 0 <= n <= 36, "%s / %s" % (a, b))
    host = (10 if n in RED else 0) + (180 if n == 17 else 0)                 # $5 on red, $5 on 17
    guest = 15 if 13 <= n <= 24 else 0                                      # $5 on the second dozen
    T.check("number %d is paid by the rules" % n, coins(0) == 190 + host and coins(1) == 195 + guest, "$%d (%d), $%d (%d)" % (coins(0), 190 + host, coins(1), 195 + guest))


# ------------------------------------------------------------------------------------------------- blackjack

def cards(k=0):
    return one(k, unreal.BlackjackTable)


def s_blackjack():
    leave(0)
    leave(1)


def s_blackjack_go():
    for k in (0, 1):
        set_coins(k, 200)
    stand(0, cards(), 120, -40, at(cards(), 60, -10, 95))
    stand(1, cards(), 120, 40, at(cards(), 60, 10, 95))


def s_blackjack_use():
    interact(0, cards())
    interact(1, cards())


def c_blackjack():
    a, b = st(cards(0)), st(cards(1))
    T.check("each has his own place", station(0) == cards() and station(1) == cards() and a[3] >= 0 and b[3] >= 0 and a[3] != b[3], "%s / %s" % (a, b))
    S["place"] = [a[3], b[3]]


def c_bets():
    a, b = st(cards(0)), st(cards(1))
    T.check("both stakes lie there", a[0] == 1 and a[6] == 10 and b[6] == 10 and [coins(0), coins(1)] == [190, 190], "%s / %s, $%d $%d" % (a, b, coins(0), coins(1)))


def dealt():
    s = st(cards())
    return s[0] >= 2 and (s[2] >= 0 or s[0] == 3)


def c_dealt():
    a, b = st(cards(0)), st(cards(1))
    if a[0] == 2 and a[2] >= 0:
        T.check("the croupier's second card is closed on both machines", a[8] == 1 and b[8] == 1 and a[5] <= 11 and b[5] <= 11, "%s / %s" % (a, b))
        other = 1 if a[2] == S["place"][0] else 0
        S["other"] = [other, st(cards(other))[4]]
        click(other)
    else:
        S["other"] = None


def c_turn():
    if S["other"]:
        k, before = S["other"]
        T.check("nobody plays out of his turn", st(cards(k))[4] == before)


def play_on():
    """draws to 16 like the house, then stands; every half second"""
    s = st(cards())
    if s[0] != 2:
        return s[0] == 3
    now = unreal.SystemLibrary.get_game_time_in_seconds(T.world(0))
    if s[2] >= 0 and now > S.get("next", 0.0):
        S["next"] = now + 0.9
        k = S["place"].index(s[2])
        click(k, alt=st(cards(k))[4] >= 17)
    return False


def c_paid_cards():
    for k in (0, 1):
        s = st(cards(k))
        mine, house, stake, back = s[4:8]
        ok = True if mine == house == 21 and back in (0, stake, stake * 5 // 2) else back in (stake * 5 // 2, stake) if back and mine == 21 and back != stake * 2 else back == (0 if mine > 21 else stake * 2 if house > 21 or mine > house else stake if mine == house else 0)
        T.check("%s has %d against %d: $%d for $%d" % (WHO[k], mine, house, back, stake), ok and coins(k) == 190 + back, "$%d" % coins(k))


def s_leave_stake():
    S["before"] = coins(1)
    click(1)


def c_staked():
    T.check("a new stake lies there", st(cards(1))[6] == 10 and coins(1) == S["before"] - 10, "%s $%d" % (st(cards(1)), coins(1)))
    ship().voyage.start_leave()


def c_left():
    T.check("the ship casts off: the stake is back, no debt", coins(1) == S["before"] and st(cards())[6] == 0, "$%d of $%d" % (coins(1), S["before"]))


steps = [
    (3.0, s_start), (1.5, s_ship), ("until", 60.0, moored, "the casino ship is moored"), (1.0, c_there),
    *[(0.35, view(*v)) for v in VIEWS for _ in (0, 1)],  # twice: the first picture of a new place is taken before its lights are up
    (0.5, s_slots), (0.8, s_slots_use), (1.0, c_slots), (0.2, pull), (0.8, c_stake), (0.4, lambda: T.shot(1, "slot_turning")), (3.6, c_paid), (0.2, lambda: T.shot(1, "slot")),
    (0.6, pull), (4.6, c_paid), (0.3, lambda: set_coins(0, 0)), (0.3, lambda: click(0)), (0.8, c_poor),
    (0.8, s_wheel), (0.8, lambda: interact(1, one(0, unreal.PrizeWheel))), (1.0, c_wheel_turns), (0.6, lambda: T.shot(1, "wheel")), (5.6, c_wheel),
    (0.3, s_roulette), (0.8, s_roulette_use), (1.0, c_roulette),
] + bet(0, 45) + bet(0, 17) + bet(1, 41) + bet(1, 30) + [
    (0.8, c_chips), (0.1, lambda: T.shot(1, "roulette_chips")),
] + [(0.25, lambda: click(1, alt=True))] * 4 + [(0.4, lambda: click(1)), (0.8, c_back), (0.2, look_wheel), (0.4, ready), (1.2, c_spin),
    (0.4, lambda: click(0)), (0.8, c_late), (0.6, look_wheel), (0.6, lambda: T.shot(0, "roulette_ball")),
    ("until", 9.0, lambda: st(table())[0] == 3, "the ball lies still"), (0.7, c_number), (0.8, lambda: T.shot(0, "roulette_result")),
    (0.5, s_blackjack), (0.8, s_blackjack_go), (0.8, s_blackjack_use), (1.0, c_blackjack), (0.2, pull), (0.7, c_bets),
    ("until", 14.0, dealt, "the cards are dealt"), (0.7, c_dealt), (0.8, c_turn), (0.1, lambda: T.shot(1, "blackjack")),
    ("until", 40.0, play_on, "the round is over"), (0.8, c_paid_cards), (0.4, lambda: T.shot(0, "blackjack_result")),
    ("until", 8.0, lambda: st(cards())[0] == 0, "the table is free again"), (0.5, s_leave_stake), (0.8, c_staked), (1.5, c_left),
]
T.run("g09_casino_games", steps)

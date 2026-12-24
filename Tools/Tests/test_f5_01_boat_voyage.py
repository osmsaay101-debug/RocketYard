# F5-01 - Night boats sail in, moor, sail away; the guard ship comes in the morning. Checked on both machines.
# Sailing times are cut to 6 s for the test (they replicate). Phases are advanced with the game mode's AdvancePhase.
# 1) Day: every night boat is out at sea (model hidden); the guard ship is on its way in or moored.
# 2) Night: one boat sails in from the open sea; trade stays shut while it sails; once moored trade opens, a sale
#    goes through, and the boat lies still (client): since G-09 people walk on it and over its plank.
# 3) Towards dawn it casts off: trade shuts, it sails out and disappears. The guard ship left at nightfall.
# 4) Next morning the guard ship sails in and moors again.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {"bob": []}
V = unreal.Vector
FAST = 6.0
EB = unreal.BoatVoyageState


def traders(k):
    return sorted(T.actors(k, unreal.PirateBoatBase), key=lambda a: (a.get_actor_location().x, a.get_actor_location().y))


def guard(k):
    g = T.actors(k, unreal.GuardShipBase)
    return g[0] if g else None


def gs(k):
    return unreal.GameplayStatics.get_game_state(T.world(k))


def st(v):
    return str(v).split(".")[-1].split(":")[0]


def xy(a, b):
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5


def sell_one():
    """The host offers one diamond for exactly what this trader pays: with trade open he always takes it."""
    t = S["boat"].trader
    return t.offer(T.pc(0), "Diamond", 1, t.get_price(S["item"]), False)[0]


def s_day():
    T.check("4 night traders and a guard ship on both machines",
            len(traders(0)) == 4 and len(traders(1)) == 4 and guard(0) is not None and guard(1) is not None)
    for k in (0, 1):
        tr = traders(k)
        T.check("%s: every trader found its boat model %s" % (T.side(k), [t.voyage.get_num_boat_actors() for t in tr]),
                all(t.voyage.get_num_boat_actors() >= 1 for t in tr))
        T.check("%s: by day all night boats are out at sea, hidden %s" % (T.side(k), [st(t.voyage.get_voyage_state()) for t in tr]),
                all(t.voyage.get_voyage_state() == EB.AWAY and not t.voyage.is_boat_shown() for t in tr))
        g = guard(k)
        T.check("%s: guard ship model found and coming in / moored (%s)" % (T.side(k), st(g.voyage.get_voyage_state())),
                g.voyage.get_num_boat_actors() >= 1 and g.voyage.get_lead_boat_actor().static_mesh_component.static_mesh.get_name() == "SM_Boat_GuardShip"
                and g.voyage.get_voyage_state() in (EB.ARRIVING, EB.DOCKED) and g.voyage.is_boat_shown())
    for t in traders(0) + [guard(0)]:
        t.voyage.set_editor_property("arrive_seconds", FAST)
        t.voyage.set_editor_property("leave_seconds", FAST)
    gm = unreal.GameplayStatics.get_game_mode(T.world(0))
    gm.set_editor_property("phase_timer_frozen", True)
    for who in T.actors(0, unreal.CH_Prisoner):
        who.admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)  # no guard takes the seller away with his diamonds
    gm.advance_phase()
    gm.advance_phase()


def active(k):
    tr = traders(k)
    if k == 0:
        on = [t for t in tr if t.voyage.get_voyage_state() != EB.AWAY]
        return on[0] if on else None
    srv = active(0)
    return min(tr, key=lambda a: xy(a.get_actor_location(), srv.get_actor_location())) if srv else None


def check_arriving():
    T.check("night: phase is Night", st(gs(0).get_editor_property("current_phase")).upper() == "NIGHT")
    on = [t for t in traders(0) if t.voyage.get_voyage_state() != EB.AWAY]
    T.check("night: exactly one boat sails in (%d)" % len(on), len(on) == 1)
    S["boat"] = active(0)
    T.log("tonight: %s" % gs(0).get_editor_property("active_night_boat_id"))
    for k in (0, 1):
        b = active(k)
        d = xy(b.voyage.get_boat_location(), b.voyage.get_moored_location())
        T.check("%s: boat is sailing in (%s), %.0f m from its mooring, shown" % (T.side(k), st(b.voyage.get_voyage_state()), d / 100),
                b.voyage.get_voyage_state() == EB.ARRIVING and d > 1000 and b.voyage.is_boat_shown())
        T.check("%s: trade is shut while it sails" % T.side(k), not b.get_editor_property("is_present"))
    S["d_srv"] = xy(active(0).voyage.get_boat_location(), active(0).voyage.get_moored_location())
    S["d_cli"] = xy(active(1).voyage.get_boat_location(), active(1).voyage.get_moored_location())
    T.check("both machines show it at about the same place (%.0f vs %.0f cm out)" % (S["d_srv"], S["d_cli"]), abs(S["d_srv"] - S["d_cli"]) < 700)
    st0 = T.pawn(0).get_stash_component()
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", "Diamond")
    it.set_editor_property("category", unreal.ItemCategory.CONTRABAND)
    it.set_editor_property("quantity", 3)
    it.set_editor_property("base_value", 100)
    st0.add_contraband_item(it)
    S["item"] = it
    T.check("a sale while it sails is refused", sell_one() == unreal.RYSaleAnswer.NO_DEAL)
    g = guard(0)
    T.check("the guard ship left at nightfall (%s)" % st(g.voyage.get_voyage_state()), g.voyage.get_voyage_state() in (EB.LEAVING, EB.AWAY))


def check_docked():
    for k in (0, 1):
        b = active(k)
        d = xy(b.voyage.get_boat_location(), b.voyage.get_moored_location())
        T.check("%s: boat moored (%s, %.0f cm from the mooring)" % (T.side(k), st(b.voyage.get_voyage_state()), d),
                b.voyage.get_voyage_state() == EB.DOCKED and d < 40)
        T.check("%s: trade is open" % T.side(k), b.get_editor_property("is_present"))
    T.check("a sale at the moored boat goes through", sell_one() == unreal.RYSaleAnswer.SOLD)
    g = guard(0)
    T.check("guard ship is out at sea by now (%s, hidden)" % st(g.voyage.get_voyage_state()), g.voyage.get_voyage_state() == EB.AWAY and not g.voyage.is_boat_shown())


def bob_sample():
    b = active(1)
    S["bob"].append((b.voyage.get_boat_location(), b.voyage.get_moored_location()))


def check_bob():
    zs = [p.z for p, m in S["bob"]]
    xyd = max(xy(p, m) for p, m in S["bob"])
    T.check("client: the moored boat lies still under the feet (%.1f cm up and down) at its mooring (%.0f cm)" % (max(zs) - min(zs), xyd),
            max(zs) - min(zs) < 1 and xyd < 40)


def s_toward_dawn():
    g = gs(0)
    b = S["boat"]
    g.set_phase_time_remaining(b.voyage.get_editor_property("leave_seconds") + b.get_editor_property("leave_before_dawn_seconds") - 1)


def check_leaving():
    for k in (0, 1):
        b = active(k)
        T.check("%s: before dawn the boat casts off (%s), trade shut" % (T.side(k), st(b.voyage.get_voyage_state())),
                b.voyage.get_voyage_state() == EB.LEAVING and not b.get_editor_property("is_present"))
    T.check("a sale after it cast off is refused", sell_one() == unreal.RYSaleAnswer.NO_DEAL)
    S["leave_d"] = xy(active(1).voyage.get_boat_location(), active(1).voyage.get_moored_location())


def check_gone():
    for k in (0, 1):
        b = S["boat"] if k == 0 else min(traders(1), key=lambda a: xy(a.get_actor_location(), S["boat"].get_actor_location()))
        T.check("%s: the boat sailed away and is gone (%s, hidden)" % (T.side(k), st(b.voyage.get_voyage_state())),
                b.voyage.get_voyage_state() == EB.AWAY and not b.voyage.is_boat_shown())
    unreal.GameplayStatics.get_game_mode(T.world(0)).advance_phase()  # morning


def check_guard_arriving():
    for k in (0, 1):
        g = guard(k)
        T.check("%s: morning: guard ship sails in (%s, shown)" % (T.side(k), st(g.voyage.get_voyage_state())),
                g.voyage.get_voyage_state() == EB.ARRIVING and g.voyage.is_boat_shown())


def check_guard_docked():
    for k in (0, 1):
        g = guard(k)
        d = xy(g.voyage.get_boat_location(), g.voyage.get_moored_location())
        T.check("%s: guard ship moored again (%s, %.0f cm)" % (T.side(k), st(g.voyage.get_voyage_state()), d),
                g.voyage.get_voyage_state() == EB.DOCKED and d < 40)
    gm = unreal.GameplayStatics.get_game_mode(T.world(0))
    gm.set_editor_property("phase_timer_frozen", False)


def capture_arrival():
    b = S["boat"]
    m = b.voyage.get_moored_location()
    T.capture(1, m + V(2500, 2600, 2200), b.voyage.get_boat_location(), "client_boat_arriving")


def capture_docked():
    b = S["boat"]
    m = b.voyage.get_moored_location()
    T.capture(1, m + V(2000, 2200, 1600), m, "client_boat_docked")


steps = [(3.0, s_day), (1.0, check_arriving), (0.5, capture_arrival), (6.5, check_docked), (0.2, capture_docked)]
steps += [(0.1, bob_sample)] * 32  # a bit over half a wave period (4.6 s)
steps += [(0.1, check_bob), (0.1, s_toward_dawn), (1.0, check_leaving), (6.5, check_gone), (1.0, check_guard_arriving), (6.5, check_guard_docked)]
T.run("f5_01_boat_voyage", steps)

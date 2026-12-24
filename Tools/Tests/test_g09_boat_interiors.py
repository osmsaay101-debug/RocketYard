# G-09 - inside the ships, 2 player PIE (listen server + 1 client).
#   Both prisoners walk with the keys' own movement: from the pier over the gangplank to the trader or the table (the paths are
#   those the ships were built with, SourceArt/Art/Ships/G50/*.json), press [E] there and are served.
#   1 the casino: dice and a slot machine, then the roulette upstairs and the blackjack table, both players playing at the same time
#   2 Mafia (berth 0) and Drunkard (berth 1), 3 Stoner and Club, 4 the black market: the trade window opens on his own screen
#   After every visit the ships cast off with everybody aboard: both stand on the pier, table and window are closed, no plank is
#   left out, and once at sea nothing of the ship is shown (its lamps go with it).
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g09_boat_interiors.py
import json, math, os, sys, unreal
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
sys.path.insert(0, os.path.join(ROOT, "Tools", "Tests"))
import ry_pie as T

G, V, L = unreal.GameplayStatics, unreal.Vector, unreal.RYTestLibrary
WHO = ("host", "guest")
S = {"walkers": []}
PIER_Y, PIER_Z = -14900.0, 155.0
HULL = {"Mafia": "SM_Boat_Rich", "Stoner": "SM_Boat_Weed", "Drunkard": "SM_Boat_Antique", "Club": "SM_Boat_StripClub_Hull",
        "BlackMarket": "SM_Boat_BlackMarket", "Casino": "SM_Boat_Casino"}
ID = {"Club": "Dancer"}


def spc(k):
    return G.get_player_controller(T.world(0), k)


def srv(k):
    return spc(k).get_controlled_pawn()


def ships(k):
    out = {}
    for cls in (unreal.PirateBoatBase, unreal.BlackMarketShipBase, unreal.CasinoShipBase):
        for o in T.actors(k, cls):
            lead = o.voyage.get_lead_boat_actor()
            if lead:
                mesh = lead.static_mesh_component.static_mesh.get_name()
                out.update({n: o for n, m in HULL.items() if m == mesh})
    return out


def data(ship):
    with open(os.path.join(ROOT, "SourceArt", "Art", "Ships", "G50", ship + ".json"), encoding="utf-8") as f:
        return json.load(f)


def frame(k, ship, p):
    """a point of the ship's drawing (cm) in machine k's world"""
    t = ships(k)[ship].voyage.get_lead_boat_actor().get_actor_transform()
    return unreal.Transform(t.translation, t.rotation.rotator(), V(1, 1, 1)).transform_location(V(*p))


def look(k, spot):
    eye = [c for c in T.pawn(k).get_components_by_class(unreal.CameraComponent) if c.get_name() == "FirstPersonCamera"][0].get_world_location()
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, spot))


def way_in(ship, walk, berth):
    """The paths are drawn for berth 0. At berth 1 the pier is on the ship's other side, the rooms stay where they are (measure_ships_g50.berth_route)."""
    pts = [(p[0], p[1]) for p in data(ship)["walks"][walk]["pts"]]
    if berth == 0 or ship in ("Casino", "Club"):
        return pts
    if ship == "BlackMarket":
        return [(390, -690), (390, -250)] + [p for p in pts if p[1] < 100][1 if pts[2][1] == -220 else 0:]
    n = max(i for i, p in enumerate(pts) if i < 3 and p[1] >= 200)
    return [(x, -y) for x, y in pts[:n + 1]] + pts[n + 1:]


AIM = {unreal.SlotMachine: V(33, 0, 108), unreal.PrizeWheel: V(24, 0, 142), unreal.BlackjackTable: V(66, 0, 100), unreal.RouletteTable: V(60, -30, 100)}


def spot(k, ship, what):
    """What to look at for [E], in machine k's world"""
    if what.startswith("game:"):
        for cls, p in AIM.items():
            for a in T.actors(k, cls):
                if str(a.get_editor_property("row")) == what[5:]:
                    return a.get_actor_transform().transform_location(p)
    d = data(ship)
    return frame(k, ship, (d["dealer" + what[4:]] if what.startswith("dice") else d["trader"])["box_center"])


def plays(what):
    return what.startswith(("dice", "game:"))


class Walker:
    """Walks machine k's own prisoner along the way, as if W was held down."""
    def __init__(self, k, ship, walk, berth, wait):
        self.k, self.ship, self.way, self.i, self.wait = k, ship, way_in(ship, walk, berth), 0, wait

    def done(self):
        return self.i >= len(self.way)

    def tick(self, dt):
        self.wait -= dt
        if self.done() or self.wait > 0:
            return
        me = T.pawn(self.k)
        at = me.get_actor_location()
        x, y = self.way[self.i]
        to = frame(self.k, self.ship, (x, y, 0)) - at
        far = math.hypot(to.x, to.y)
        last = self.i == len(self.way) - 1
        if far < (28.0 if last else 40.0):
            self.i += 1
            return
        T.pc(self.k).set_control_rotation(unreal.Rotator(roll=0, pitch=0, yaw=math.degrees(math.atan2(to.y, to.x))))
        me.add_movement_input(V(to.x / far, to.y / far, 0), 1.0, True)


def per_tick(dt):
    try:
        for w in S["walkers"]:
            w.tick(dt)
    except Exception as e:
        S["walkers"] = []
        T.check("the walkers run", False, str(e))


def s_start():
    unreal.register_slate_post_tick_callback(per_tick)
    for k in (0, 1):
        srv(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for o in ships(0).values():
        o.voyage.set_editor_property("arrive_seconds", 1.5)
        o.voyage.set_editor_property("leave_seconds", 2.5)
    T.check("all six ships are on the map", len(ships(0)) == 6 == len(ships(1)), "%s / %s" % (sorted(ships(0)), sorted(ships(1))))
    T.gm().set_editor_property("phase_timer_frozen", True)
    T.gm().advance_phase()
    T.gm().advance_phase()


def visit(plan):
    """plan: for host and guest (ship, berth, walk, 'dice<n>', 'game:<row>', 'trade' or '')"""
    names = sorted({p[0] for p in plan})

    def nobody_there():
        return all(o.voyage.get_voyage_state() == unreal.BoatVoyageState.AWAY for o in ships(0).values())

    def send_off():
        L.call_boats_for_test(T.gm(), [])

    def call():
        for ship, berth, _, _ in plan:
            ships(0)[ship].voyage.set_berth(berth)
        L.call_boats_for_test(T.gm(), [ID.get(n, n) for n in names])

    def moored():
        return all(ships(k)[n].voyage.is_docked() for k in (0, 1) for n in names)

    def start():
        for k, (ship, berth, walk, _) in enumerate(plan):
            foot = frame(0, ship, way_in(ship, walk, berth)[0] + (0,))
            srv(k).set_actor_location(V(foot.x + (k * 120 - 60 if plan[0][0] == plan[1][0] else 0), PIER_Y, PIER_Z + 95), False, True)

    def off():
        T.check("%s: both stand on the pier" % " + ".join(names), all(abs(srv(k).get_actor_location().y - PIER_Y) < 150 for k in (0, 1)))
        S["walkers"] = [Walker(k, p[0], p[2], p[1], 0.8 * k) for k, p in enumerate(plan)]  # not both on the plank at once

    def there():
        return all(w.done() for w in S["walkers"])

    def use():
        for k, (ship, _, walk, what) in enumerate(plan):
            w = S["walkers"][k]
            here = T.pawn(k).get_actor_location()
            T.check("%s walked from the pier into %s (%s)" % (WHO[k], ship, walk), w.done() and ships(0)[ship].voyage.is_aboard(srv(k)),
                    "at %d of %d, %s" % (w.i, len(w.way), here))
            T.check("%s stands at the same place on both machines" % WHO[k], (here - srv(k).get_actor_location()).length() < 60)
            if not what:
                continue
            look(k, spot(k, ship, what))

    def press():
        for k in (0, 1):
            if plan[k][3]:
                L.press_use_key(T.pawn(k).get_interaction_component())

    def served():
        for k, (ship, _, _, what) in enumerate(plan):
            if plays(what):
                T.check("%s plays (%s)" % (WHO[k], what), srv(k).get_tactile_component().get_active_station() is not None)
            elif what:
                T.check("%s: the trade window of %s is open on his screen" % (WHO[k], ship), T.trade_window(k) is not None)
            T.shot(k, "in_%s_%s" % (ship, WHO[k]))
        if plays(plan[0][3]):
            a, b = (srv(k).get_tactile_component().get_active_station() for k in (0, 1))
            T.check("they play different games at the same time", a and b and a != b)
        S["walkers"] = []

    def cast_off():
        L.call_boats_for_test(T.gm(), [])

    def ashore():
        for k, (ship, berth, _, _) in enumerate(plan):
            for m in (0, 1):
                p = (srv(k) if m == 0 else (T.pawn(1) if k else [a for a in T.actors(1, unreal.CH_Prisoner) if a != T.pawn(1)][0]))
                q = p.get_actor_location()
                T.check("%s's view: %s stands on the pier" % (WHO[m], WHO[k]), abs(q.y - PIER_Y) < 170 and abs(q.z - PIER_Z - 90) < 30, str(q))
            T.check("%s's table and window are closed" % WHO[k], T.trade_window(k) is None and srv(k).get_tactile_component().get_active_station() is None)
        for m in (0, 1):
            left = []
            for n in names:
                for a in ships(m)[n].voyage.get_boat_actors():
                    for c in a.get_components_by_class(unreal.StaticMeshComponent):
                        mesh = c.static_mesh.get_name() if c.static_mesh else ""
                        if ("Gangplank" in mesh or "Boarding" in mesh) and c.is_visible() and not a.get_editor_property("hidden"):
                            left.append(mesh)
            T.check("%s's view: no plank is left out" % WHO[m], not left, str(left))

    def at_sea():
        for m in (0, 1):
            lit = [n for n in names for a in ships(m)[n].voyage.get_boat_actors() if not a.get_editor_property("hidden")]
            T.check("%s's view: at sea nothing of the ship is shown, so no lamp of it burns" % WHO[m], not lit and not any(ships(m)[n].voyage.is_boat_shown() for n in names), str(lit))

    return [(0.1, send_off), ("until", 8.0, nobody_there, "the berths are free"), (0.1, call), ("until", 8.0, moored, "%s moored" % " + ".join(names)),
            (0.2, start), (0.5, off), ("until", 20.0, there, "both arrived"), (0.35, use), (0.3, press), (0.9, served),
            (0.6, cast_off), (0.9, ashore), ("until", 8.0, nobody_there, "%s sailed off" % " + ".join(names)), (0.4, at_sea)]


STEPS = [(3.0, s_start), (1.0, lambda: None)]
STEPS += visit([("Casino", 1, "table0", "dice0"), ("Casino", 1, "slot_0", "game:slot_0")])
STEPS += visit([("Casino", 1, "roulette_left", "game:roulette"), ("Casino", 1, "blackjack_1", "game:blackjack")])
STEPS += visit([("Mafia", 0, "customer", "trade"), ("Drunkard", 1, "customer", "trade")])
STEPS += visit([("Stoner", 0, "customer", "trade"), ("Club", 1, "trader", "trade")])
STEPS += visit([("BlackMarket", 1, "trader", "trade"), ("BlackMarket", 1, "store", "")])
T.run("g09_boat_interiors", STEPS)

# G-171 - Guards come, look around and leave again. On the real island, over a few minutes: when is a guard near somebody who works, when not?
# The host cuts wood in the logging camp, the client works in the mine's tunnel; both are held at suspicion 45. The game runs at double speed so
# that more rounds fit in; all the times below are the game's own seconds.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, G = unreal.Vector, unreal.GameplayStatics
SPEED, LONG, SUSPICION = 2.0, 330.0, 45.0
STEPS = ("round", "going", "looking", "leaving", "resting")
S = {"begin": None, "last": 0.0}


class Watch:
    """One prisoner and the guards who look after his place"""
    def __init__(self, name, pawn, guards):
        self.name, self.pawn, self.guards = name, pawn, guards
        self.near, self.free, self.longest, self.now, self.total = 0.0, 0.0, 0.0, 0.0, 0.0
        self.steps = {g: [g.get_turn_step(), None] for g in guards}
        self.looks, self.breaks, self.nearest, self.least_rest, self.way = [], [], 1e9, 1e9, []
        self.eye = pawn.get_component_by_class(unreal.COMP_PrisonerWatch)

    def sample(self, t, dt):
        self.pawn.get_stash_component().set_editor_property("suspicion_level", SUSPICION)
        self.total += dt
        at = self.pawn.get_actor_location()
        off = min((g.get_actor_location() - at).length() for g in self.guards)
        self.near += dt if off < 1400.0 else 0.0
        shut = T.ename(self.eye.get_watched()) in ("UNSEEN", "HIDDEN")
        self.free += dt if shut else 0.0
        self.now = self.now + dt if shut else 0.0
        self.longest = max(self.longest, self.now)
        for g in self.guards:
            step, since = self.steps[g]
            new = g.get_turn_step()
            d = (g.get_actor_location() - at).length()
            if step == 2:
                self.nearest = min(self.nearest, d)
            if step == 4:
                self.least_rest = min(self.least_rest, d)
            if new != step:
                if since is not None:
                    took = t - since
                    if step == 2:
                        self.looks.append(took)
                    if step == 4:
                        self.breaks.append(took)
                T.log("%6.1f s  %s: %s -> %s at %s, %.0f m from the %s" % (t, g.get_name(), STEPS[step], STEPS[new], tuple(round(v) for v in g.get_actor_location().to_tuple()), d / 100.0, self.name))
                self.steps[g] = [new, t]

    def report(self):
        T.log("%s: %.0f s; a guard within 14 m for %.0f s; the eye shut for %.0f s, %.0f s at a stretch; visits %s s; breaks %s s; nearest on a visit %.0f cm, on a break %.0f cm" % (
            self.name, self.total, self.near, self.free, self.longest, ["%.1f" % x for x in self.looks], ["%.1f" % x for x in self.breaks], self.nearest, self.least_rest))


def s_setup():
    h = T.pawn(0)
    c = [p for p in T.actors(0, unreal.CH_Prisoner) if p != h][0]
    S["cave"] = cave = list(T.actors(0, unreal.DailyCave))[0]
    guards = list(T.actors(0, unreal.AI_GuardPatrol))
    mine = [g for g in guards if g.get_actor_location().z < 100.0 and (g.get_actor_location() - cave.get_actor_location()).length() < 8000.0]
    T.check("the mine has its guard", len(mine) == 1, "%d" % len(mine))
    road = [g for g in guards if g not in mine and g.get_actor_location().x < 2500.0]
    T.check("the road has its guard", len(road) == 1, "%d" % len(road))
    # The miner: at the fifth point of the guard's tour (about 22 m from the cage), a step beside it
    way = mine[0].get_editor_property("patrol_waypoints")
    spot, on = way[min(5, len(way) - 2)], way[min(6, len(way) - 1)]
    side = unreal.MathLibrary.normal(V(-(on.y - spot.y), on.x - spot.x, 0.0))
    c.set_actor_location(spot + side * 95.0 + V(0, 0, 10), False, True)
    # The woodcutter: in the camp, on the ground
    h.set_actor_location(V(-1500.0, -3000.0, 620.0), False, True)
    S["phase"] = T.ename(T.gs(0).get_editor_property("current_phase"))
    S["mine"], S["road"], S["c"], S["h"] = mine[0], road[0], c, h


def s_begin():
    T.check("it is day", S["phase"] == "DAY", S["phase"])
    T.gs(0).set_phase_timer_frozen(True)
    G.set_global_time_dilation(T.world(0), SPEED)
    S["watches"] = [Watch("miner", S["c"], [S["mine"]]), Watch("woodcutter", S["h"], [S["road"]])]
    S["begin"] = S["last"] = G.get_time_seconds(T.world(0))


def sample():
    now = G.get_time_seconds(T.world(0))
    dt = now - S["last"]
    if dt > 0.0:
        S["last"] = now
        for w in S["watches"]:
            w.sample(now - S["begin"], dt)
    return now - S["begin"] >= LONG


def s_early():
    """What the client sees and hears of the mine's guard"""
    g = [a for a in T.actors(1, unreal.AI_GuardPatrol) if a.get_actor_location().z < 100.0]
    g = min(g, key=lambda a: (a.get_actor_location() - S["mine"].get_actor_location()).length()) if g else None
    torch = [m for m in (g.get_components_by_class(unreal.StaticMeshComponent) if g else []) if m.static_mesh and "Flashlight" in m.static_mesh.get_name()]
    lamp = [l for l in (g.get_components_by_class(unreal.SpotLightComponent) if g else []) if l.is_visible() and l.attenuation_radius > 2000.0]
    T.check("on the client the mine's guard has a torch in his hand and a light that reaches 26 m", bool(torch) and bool(lamp), "torch %d, light %s" % (len(torch), [l.attenuation_radius for l in lamp]))


def s_report():
    G.set_global_time_dilation(T.world(0), 1.0)
    miner, wood = S["watches"]
    for w in S["watches"]:
        w.report()
    inside = lambda xs, a, b: bool(xs) and all(a - 0.6 <= x <= b + 0.6 for x in xs)
    T.check("miner: visits of 15 to 25 s", inside(miner.looks, 15.0, 25.0), str(["%.1f" % x for x in miner.looks]))
    T.check("miner: breaks of 30 to 50 s", inside(miner.breaks, 30.0, 50.0), str(["%.1f" % x for x in miner.breaks]))
    T.check("miner: at least half a minute at a stretch without a guard", miner.longest >= 30.0, "%.0f s" % miner.longest)
    T.check("woodcutter: visits of 15 to 25 s", inside(wood.looks, 15.0, 25.0), str(["%.1f" % x for x in wood.looks]))
    T.check("woodcutter: breaks of 30 to 50 s", inside(wood.breaks, 30.0, 50.0), str(["%.1f" % x for x in wood.breaks]))
    T.check("woodcutter: at least half a minute at a stretch without a guard", wood.longest >= 30.0, "%.0f s" % wood.longest)
    T.check("on his break the road's guard is far away", wood.least_rest > 2500.0, "%.0f cm" % wood.least_rest)
    T.check("neither has a guard at his side half of the time", miner.near < 0.5 * miner.total and wood.near < 0.5 * wood.total, "%.0f and %.0f of %.0f s" % (miner.near, wood.near, miner.total))


T.run("g171_guard_windows", [
    (2.0, s_setup),
    (1.0, s_begin),
    ("until", 260.0, sample, "%.0f s of the day" % LONG),
    (0.1, s_early),
    (0.1, s_report),
], tools=False)

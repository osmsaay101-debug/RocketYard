# F4-06 - Fishing is as hard for the guest (150 ms lag) as for the host.
# The same bot angler runs on the host and on the client at the same time, each on its own spot on the west shore.
# It only reacts to what its own screen shows: it presses 0.40 s after it sees the bite, then holds the reel while the
# gauge it sees is below 0.42 and lets go above 0.58. G-15: while reeling it also looks 30 deg against the fish's pull it sees
# (the fish pulls left/right; reeling into an uncountered pull tightens the line until it snaps). Two rounds of five fish each; per fish: caught / escaped / bite missed.
# F4_06_LABEL names the run (before / after). F4_06_FISH (default 5) fish per round, F4_06_ROUNDS (default 2).
import os, sys, json, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

LABEL = os.environ.get("F4_06_LABEL", "run")
FISH = int(os.environ.get("F4_06_FISH", "5"))
ROUNDS = int(os.environ.get("F4_06_ROUNDS", "2"))
REACT = 0.40
LO, HI = 0.42, 0.58
V = unreal.Vector

S = {"clock": 0.0, "bots": {}, "spots": [], "done": False}


def side_pawn_on_server(k):
    if k == 0:
        return T.pawn(0)
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    return found[0] if found else None


def trace_down(world, x, y):
    hit = unreal.SystemLibrary.line_trace_single(world, V(x, y, 3000), V(x, y, -500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [], unreal.DrawDebugTrace.NONE, True)
    if not hit:
        return None
    t = hit.to_tuple()
    return t[4].z  # impact point


def find_shore_spots():
    w = T.world(0)
    out = []
    for y in (-7000.0, -6400.0):
        last_land = None
        for i in range(0, 140):
            x = -5000.0 - i * 50.0
            z = trace_down(w, x, y)
            if z is not None and z > 110.0:
                last_land = (x, z)
            elif last_land is not None and (z is None or z < 70.0):
                break
        if last_land:
            out.append(V(last_land[0] + 120.0, y, last_land[1] + 100.0))
    return out


def bobber_of(k):
    me = T.pawn(k)
    for b in T.actors(k, unreal.FishingBobber):
        if b.get_editor_property("caster_prisoner") == me:
            return b
    return None



def counter_aim(k, b):
    """G-15: the hooked fish pulls to one side; the angler looks against the pull (the server judges that with its own
    view of the aim), or the line tightens and snaps. The bot looks 30 deg off the line, away from the pull it sees."""
    line = unreal.MathLibrary.find_look_at_rotation(T.pawn(k).get_actor_location(), b.get_actor_location()).yaw
    pull = b.get_editor_property("fish_pull")
    off = -30.0 if pull > 0.15 else (30.0 if pull < -0.15 else 0.0)
    T.pc(k).set_control_rotation(unreal.Rotator(roll=0.0, pitch=-8.0, yaw=line + off))

class Bot:
    def __init__(self, k):
        self.k = k
        self.results = []      # per fish: dict
        self.phase = "start"
        self.t0 = 0.0
        self.held = False
        self.cur = None
        self.missed = 0
        self.seen_state = None
        self.bite_seen_at = None

    def press(self, on):
        unreal.RYTestLibrary.press_primary_use_later(T.pawn(self.k), on)
        self.held = on

    def tick(self, now):
        target = FISH * ROUNDS
        if len(self.results) >= target:
            if self.held:
                self.press(False)
            self.phase = "done"
            return
        b = bobber_of(self.k)
        st = b.get_editor_property("bobber_state").name if b else None
        if self.phase == "start":
            T.pc(self.k).set_control_rotation(unreal.Rotator(roll=0.0, pitch=-8.0, yaw=180.0))  # G-15: face the sea again after countering
            self.press(True)
            self.phase, self.t0 = "charging", now
        elif self.phase == "charging" and now - self.t0 > 0.45:
            self.press(False)
            self.phase, self.t0 = "cast", now
            self.cur = {"cast_at": now, "states": [], "max_danger": 0.0, "reel_s": 0.0, "missed_bites": 0}
        elif self.phase == "cast":
            if b is None:
                if now - self.t0 > 1.5:
                    self.finish("lost_bobber", now)
                return
            if st != self.seen_state:
                self.cur["states"].append(st)
                if st in ("BITING",):
                    self.bite_seen_at = now
                if self.seen_state == "BITING" and st == "FLOATING":
                    self.cur["missed_bites"] += 1
                self.seen_state = st
            if st == "LANDED_ON_GROUND":
                self.finish("landed_on_ground", now)
                return
            if st == "BITING" and self.bite_seen_at is not None and now - self.bite_seen_at >= REACT and not self.held:
                self.press(True)
            if st == "REELING" or (b.get_editor_property("reel_progress") > 0.0):
                self.phase = "reel"
                self.cur["reel_start"] = now
        elif self.phase == "reel":
            if b is None:
                self.finish(None, now)
                return
            counter_aim(self.k, b)
            spd = b.get_editor_property("reel_speed")
            self.cur["max_danger"] = max(self.cur["max_danger"], b.get_editor_property("escape_danger"))
            self.cur["max_tension"] = max(self.cur.get("max_tension", 0.0), b.get_editor_property("line_tension"))
            if spd < LO and not self.held:
                self.press(True)
            elif spd > HI and self.held:
                self.press(False)
        elif self.phase == "wait_next" and now - self.t0 > 1.2:
            self.phase = "start"

    def finish(self, why, now):
        if self.held:
            self.press(False)
        c = self.cur or {}
        if why is None:
            caught = S["catches"].get(self.k, 0) > S["catch_seen"].get(self.k, 0)
            S["catch_seen"][self.k] = S["catches"].get(self.k, 0)
            why = "caught" if caught else "escaped"
        c["result"] = why
        c["reel_s"] = round(now - c.get("reel_start", now), 2)
        c["max_danger"] = round(c.get("max_danger", 0.0), 2)
        self.results.append(c)
        T.log("[%s] %s fish %d: %s (reel %.1f s, max danger %.2f, max line tension %.2f, missed bites %d, states %s)" % (
            LABEL, T.side(self.k), len(self.results), why, c["reel_s"], c["max_danger"], c.get("max_tension", 0.0), c.get("missed_bites", 0), "/".join(c.get("states", []))))
        self.phase, self.t0, self.seen_state, self.bite_seen_at = "wait_next", now, None, None


def count_catches():
    # server: new caught-sea actors, credited to whoever was fishing nearest to where each one appeared
    for a in T.actors(0, unreal.CaughtSeaActor):
        n = a.get_name()
        if n in S["seen_catch_names"]:
            continue
        S["seen_catch_names"].add(n)
        loc = a.get_actor_location()
        best = min((0, 1), key=lambda k: (side_pawn_on_server(k).get_actor_location() - loc).length())
        S["catches"][best] = S["catches"].get(best, 0) + 1
        a.destroy_actor()


def per_tick(dt):
    S["clock"] += dt
    if not S["bots"] or S["done"]:
        return
    try:
        count_catches()
        for bot in S["bots"].values():
            bot.tick(S["clock"])
    except Exception as e:
        T.log("bot error: %s" % e)


def s_setup():
    spots = find_shore_spots()
    T.log("[%s] shore spots: %s" % (LABEL, [(round(s.x), round(s.y), round(s.z)) for s in spots]))
    T.check("found two shore spots facing the west sea", len(spots) == 2, "")
    S["spots"] = spots
    for k in (0, 1):
        p = spots[k]
        unreal.RYTestLibrary.move_later(side_pawn_on_server(k), p, 0.0)
        if k == 1:
            unreal.RYTestLibrary.move_later(T.pawn(1), p, 0.0)
        tools = T.pawn(k).get_tools_component()
        unreal.RYTestLibrary.call_later(tools, "Server_EquipToolSlot 3", 0.0)


def s_aim():
    for k in (0, 1):
        T.pc(k).set_control_rotation(unreal.Rotator(roll=0.0, pitch=-8.0, yaw=180.0))
    S["catches"], S["catch_seen"], S["seen_catch_names"] = {}, {}, set()
    S["bots"] = {0: Bot(0), 1: Bot(1)}
    unreal.register_slate_post_tick_callback(per_tick)


def s_wait():
    if all(b.phase == "done" for b in S["bots"].values()) or S["clock"] > S.setdefault("deadline", S["clock"] + 420.0):
        return True
    return False


def s_report():
    S["done"] = True
    out = T.CTX.get("out")
    if out:
        json.dump({k: b.results for k, b in S["bots"].items()}, open(os.path.join(out, "fishing_%s.json" % LABEL), "w"), indent=1)
    summary = {}
    for k, b in S["bots"].items():
        rounds = [b.results[r * FISH:(r + 1) * FISH] for r in range(ROUNDS)]
        per = [sum(1 for f in r if f["result"] == "caught") for r in rounds]
        missed = sum(f.get("missed_bites", 0) for f in b.results)
        reel = [f["reel_s"] for f in b.results if f["result"] == "caught"]
        summary[k] = per
        T.log("[%s] %s: caught per round %s of %d, missed bites %d, mean reel %.1f s, results %s" % (
            LABEL, T.side(k), per, FISH, missed, (sum(reel) / len(reel)) if reel else 0.0, [f["result"] for f in b.results]))
        T.check("[%s] %s finished %d fish" % (LABEL, T.side(k), FISH * ROUNDS), len(b.results) == FISH * ROUNDS, "%d" % len(b.results))
    stats = {}
    for k, b in S["bots"].items():
        reel = [f["reel_s"] for f in b.results if f["result"] == "caught"]
        stats[k] = ((sum(reel) / len(reel)) if reel else 99.0, max([f["max_danger"] for f in b.results] or [0.0]))
    T.check("[%s] the client reels a fish in about as fast as the host (mean reel time within 15%%)" % LABEL,
            stats[1][0] <= stats[0][0] * 1.15, "host %.2f s, client %.2f s" % (stats[0][0], stats[1][0]))
    T.check("[%s] the client's line is no tenser than the host's (max escape danger within 0.10)" % LABEL,
            stats[1][1] <= stats[0][1] + 0.10, "host %.2f, client %.2f" % (stats[0][1], stats[1][1]))
    T.check("[%s] client catches as many as the host (within 1 per round)" % LABEL,
            all(abs(summary[0][r] - summary[1][r]) <= 1 for r in range(ROUNDS)), "host %s client %s" % (summary[0], summary[1]))


steps = [(3.0, s_setup), (1.5, s_aim), ("until", 430.0, s_wait, "all fish done"), (0.0, s_report)]
T.run("f4_06_fishing", steps)

# G-86, G-87 - more hooks on a better rod, and the throw net.
#   1 every rod level has the hooks of DT_ToolUpgrades; a line with more hooks brings more fish and lays each down in its own place
#   2 the net: not without buying it; it opens on the sea, fish come in, both machines see the same; pulled in, the fish lie on the shore
#   3 it fails on land; put away while it is out it brings nothing; let go it waits
#   4 fish per minute, side by side: rod level 1, rod level 5, net (the same bot anglers as test_f4_06_fishing.py)
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g86_rod_net.py        G86_SECONDS (default 60) of fishing for each measurement
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, R, L = unreal.Vector, unreal.Rotator, unreal.RYTestLibrary
SECONDS = float(os.environ.get("G86_SECONDS", "60"))
HOOKS = [1, 2, 3, 4, 5]
S = {"clock": 0.0, "bots": [], "new": set(), "log": [], "err": [], "measuring": False, "watch": True, "shore": {0: (0, 0.0), 1: (0, 0.0)}}
WHO = ("host", "guest")


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def tools(k):
    return T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools)


def slot(k):
    return srv(k).get_equipped_tool_slot()


def equip(k, n):
    L.call_later(tools(k), "Server_EquipToolSlot %d" % n, 0.0)


def aim(k, yaw=180.0, pitch=-8.0):
    T.pc(k).set_control_rotation(R(roll=0.0, pitch=pitch, yaw=yaw))


def hold(k, on):
    L.press_primary_use_later(T.pawn(k), on)



def net(k, side=0):
    """the net of player k as machine side knows it"""
    name = srv(k).player_state.get_player_name()
    for p in T.actors(side, unreal.CH_Prisoner):
        if p.player_state and p.player_state.get_player_name() == name:
            return p.get_fishing_net().get_net()
    return None


def phase(n):
    return n.get_phase().name if n else None


def fish_goods(kind="SM_Fish_"):
    """fish (SM_Catch_: other finds) that lie about as goods: known by their model"""
    out = []
    for p in T.actors(0, unreal.CaveOddity):
        m = p.get_component_by_class(unreal.StaticMeshComponent)
        if m and m.static_mesh and m.static_mesh.get_name().startswith(kind):
            out.append(p)
    return out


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


class RodBot:
    """Sees the bite, presses 0.4 s later, keeps the gauge between 0.42 and 0.58 and looks against the pull."""
    def __init__(self, k):
        self.k, self.phase, self.t0, self.held, self.bite, self.fish, self.casts, self.busy = k, "start", 0.0, False, None, 0, 0, 0.0

    def press(self, on):
        if on != self.held:
            hold(self.k, on)
            self.held = on

    def tick(self, now):
        b = bobber_of(self.k)
        st = b.get_editor_property("bobber_state").name if b else None
        if self.phase == "start":
            aim(self.k)
            self.press(True)
            self.phase, self.t0 = "charge", now
        elif self.phase == "charge" and now - self.t0 > 0.45:
            self.press(False)
            self.phase, self.t0, self.bite = "cast", now, None
            self.casts += 1
        elif self.phase == "cast":
            if b is None:
                if now - self.t0 > 1.5:
                    self.phase, self.t0 = "wait", now
                return
            if st == "BITING":
                self.bite = self.bite or now
                if now - self.bite >= 0.4:
                    self.press(True)
            elif st == "FLOATING":
                self.bite = None
            elif st == "REELING":
                self.phase = "reel"
        elif self.phase == "reel":
            if b is None:
                self.press(False)
                self.phase, self.t0 = "wait", now
                return
            line = unreal.MathLibrary.find_look_at_rotation(T.pawn(self.k).get_actor_location(), b.get_actor_location()).yaw
            pull = b.get_editor_property("fish_pull")
            aim(self.k, line + (-30.0 if pull > 0.15 else 30.0 if pull < -0.15 else 0.0))
            speed = b.get_editor_property("reel_speed")
            self.press(True if speed < 0.42 else False if speed > 0.58 else self.held)
        elif self.phase == "wait" and now - self.t0 > 1.2:
            self.phase = "start"


class NetBot:
    """Throws with full power, waits until nothing has come for 2.2 s, pulls."""
    def __init__(self, k):
        self.k, self.phase, self.t0, self.held, self.fish, self.casts, self.last, self.seen = k, "start", 0.0, False, 0, 0, 0, 0.0

    def press(self, on):
        if on != self.held:
            hold(self.k, on)
            self.held = on

    def tick(self, now):
        n = net(self.k, self.k)
        if self.phase == "start" and n is None:
            aim(self.k)
            self.press(True)
            self.phase, self.t0 = "charge", now
        elif self.phase == "charge" and now - self.t0 > 0.95:
            self.press(False)
            self.phase, self.t0 = "out", now
            self.casts += 1
        elif self.phase == "out":
            if n is None:
                if now - self.t0 > 2.0:
                    self.phase, self.t0 = "wait", now
                return
            if n.get_num_caught() != self.last:
                self.last, self.seen = n.get_num_caught(), now
            if phase(n) == "SOAKING" and self.last > 0 and now - self.seen > 2.2:
                self.press(True)
                self.phase = "pull"
        elif self.phase == "pull" and n is None:
            self.press(False)
            self.phase, self.t0, self.last = "wait", now, 0
        elif self.phase == "wait" and now - self.t0 > 2.7:
            self.phase = "start"


def count(_):
    for a in T.actors(0, unreal.CaughtSeaActor):
        n = a.get_path_name()
        if n not in S["new"]:
            S["new"].add(n)
            if a.is_living_fish():
                near = min((0, 1), key=lambda k: (srv(k).get_actor_location() - a.get_actor_location()).length())
                S["fish"][near] += 1
            if S["measuring"]:
                a.destroy_actor()
    for p in fish_goods():
        n = p.get_path_name()
        if n not in S["new"]:
            S["new"].add(n)
            near = min((0, 1), key=lambda k: (srv(k).get_actor_location() - p.get_actor_location()).length())
            S["fish"][near] += 1
            if S["measuring"]:
                p.destroy_actor()


def per_tick(dt):
    S["clock"] += dt
    try:
        count(0)
        if S["watch"]:
            watch_shore()
        for b in S["bots"]:
            b.tick(S["clock"])
    except Exception as e:
        if str(e) not in S["err"]:  # once is enough to read
            S["err"].append(str(e))
            T.check("the bots run", False, str(e))


# ---------------------------------------------------------------------------------------------------------------- steps
def s_setup():
    S["spots"] = find_shore_spots()
    S["fish"] = [0, 0]
    T.check("two shore spots", len(S["spots"]) == 2)
    for k in (0, 1):
        L.move_later(srv(k), S["spots"][k], 0.0)
        if k:
            L.move_later(T.pawn(1), S["spots"][k], 0.0)
        equip(k, 8)


def c_not_bought():
    for k in (0, 1):
        T.check("%s: the net does not come out before it is bought" % WHO[k], slot(k) != 8, "slot %d" % slot(k))
        srv(k).get_stash_component().set_editor_property("has_fishing_net", True)
    unreal.register_slate_post_tick_callback(per_tick)


def s_hooks():
    rows = [int(x) for x in unreal.DataTableFunctionLibrary.get_data_table_column_as_string(unreal.load_asset("/Game/Data/DT_ToolUpgrades"), "Hooks")]
    T.check("the hooks are in the table", rows == HOOKS[1:], str(rows))
    for k in (0, 1):
        L.set_tool_levels_for_test(srv(k), [1, 1, 5, 1, 1])
        equip(k, 3)


def s_cast():
    for k in (0, 1):
        aim(k)
        T.check("%s has the rod in his hand" % WHO[k], slot(k) == 3)
        T.shot(k, "rod_l5_%s" % WHO[k])
        hold(k, True)


def s_let_go():
    for k in (0, 1):
        hold(k, False)
    S["bots"] = [Reeler(0), Reeler(1)]


class Reeler(RodBot):
    """Pulls in the line that is out, then stops"""
    def __init__(self, k):
        RodBot.__init__(self, k)
        self.phase, self.t0, self.hooks, self.shown = "cast", S["clock"], [], 0

    def tick(self, now):
        if self.phase in ("cast", "reel"):
            b, on_server = bobber_of(self.k), [x for x in T.actors(0, unreal.FishingBobber) if x.get_editor_property("caster_prisoner") == srv(self.k)]
            if on_server and not self.hooks:
                on_server[0].debug_force_catch(1)
                on_server[0].debug_force_more_bites(4)
                self.hooks = [on_server[0].get_hook_count()]
            if b:
                self.shown = max(self.shown, b.get_shown_more_catches())
                if self.shown >= 3 and b.get_editor_property("reel_progress") > 0.72 and not getattr(self, "taken", False):
                    self.taken = True
                    T.shot(self.k, "line_with_fish_%s" % WHO[self.k])
            RodBot.tick(self, now)
        elif self.phase == "wait":
            self.press(False)


def d_line():
    return all(b.phase == "wait" for b in S["bots"])


def c_line():
    for b in S["bots"]:
        T.check("%s: level 5 has 5 hooks" % WHO[b.k], b.hooks == [5], str(b.hooks))
        T.check("%s sees 4 more fish on his line" % WHO[b.k], b.shown == 4, str(b.shown))
    S["bots"] = []


def watch_shore():
    """The first fish makes for the sea at once, and one line is in before the other: the most that lay there at one time counts."""
    fish = [a for a in T.actors(0, unreal.CaughtSeaActor) if a.is_living_fish() and a.get_catch_state() == unreal.CaughtSeaState.FLOPPING_ON_GROUND]
    for k in (0, 1):
        mine = [a.get_actor_location() for a in fish if (a.get_actor_location() - srv(k).get_actor_location()).length() < 400]
        if len(mine) > S["shore"][k][0]:
            S["shore"][k] = (len(mine), min([(a - b).length() for i, a in enumerate(mine) for b in mine[:i]] or [0.0]))


def c_line_landed():
    S["watch"] = False
    for k in (0, 1):
        num, near = S["shore"][k]
        T.check("%s: five fish lie on the shore, each in its own place" % WHO[k], num == 5 and near > 15.0, "%d fish, the nearest two %.0f cm apart" % (num, near))
        T.capture(0, srv(k).get_actor_location() + V(-330, 160, 190), srv(k).get_actor_location() + V(-70, 0, -60), "five_fish_%s" % WHO[k])
    for a in T.actors(0, unreal.CaughtSeaActor):
        a.destroy_actor()


def s_net():
    for k in (0, 1):
        equip(k, 8)


def s_inland():
    for k in (0, 1):
        T.check("%s has the net in his hand" % WHO[k], slot(k) == 8)
        aim(k, 0.0)
        T.shot(k, "net_in_hand_%s" % WHO[k])
        hold(k, True)


def s_release():
    for k in (0, 1):
        T.shot(k, "net_back_%s" % WHO[k])
        hold(k, False)
    S["phases"] = [set(), set()]
    S["watch"] = unreal.register_slate_post_tick_callback(lambda dt: [S["phases"][k].add(phase(net(k))) for k in (0, 1)])


def c_missed():
    for k in (0, 1):
        T.check("%s: on land it brings nothing and comes back" % WHO[k], "MISSED" in S["phases"][k] and "SOAKING" not in S["phases"][k] and net(k) is None and S["fish"][k] == S["at"][k],
                "%s" % sorted(str(p) for p in S["phases"][k]))
        S["phases"][k].clear()
        aim(k)


def s_mark():
    S["at"] = list(S["fish"])


def s_throw():
    for k in (0, 1):
        hold(k, True)


def c_flies():
    for k in (0, 1):
        T.shot(k, "net_flies_%s" % WHO[k])


def s_shoal():
    for k in (0, 1):
        n = net(k)
        T.check("%s: the net lies on the sea" % WHO[k], phase(n) == "SOAKING", str(phase(n)))
        if n:
            n.debug_set_shoal(6)


def d_shoal():
    return all(net(k) and net(k).get_num_caught() >= 6 for k in (0, 1))


def c_shoal():
    for k in (0, 1):
        a, b = net(k, 0), net(k, 1)
        T.check("%s's net: both machines see 6 in it" % WHO[k], a and b and a.get_num_caught() == 6 and b.get_num_caught() == 6 and a.get_shown_fish() == 6 and b.get_shown_fish() == 6,
                "%s / %s, drawn %s / %s" % (a and a.get_num_caught(), b and b.get_num_caught(), a and a.get_shown_fish(), b and b.get_shown_fish()))
        T.shot(k, "net_soaks_%s" % WHO[k])
    n = net(0).get_actor_location()
    T.capture(1, n + V(200, 380, 260), n, "guest_sees_hosts_net")
    hold(0, True)


def c_only_host_pulls():
    T.check("the host's net comes, the guest's waits", net(0).get_progress() > 0.1 and net(1).get_progress() == 0.0 and phase(net(1)) == "SOAKING",
            "%.2f %.2f" % (net(0).get_progress(), net(1).get_progress()))
    hold(1, True)
    hold(0, False)
    S["p"] = None


def s_stopped():
    S["p"] = net(0).get_progress()


def c_stopped():
    T.check("let go, the net waits where it is", net(0) and abs(net(0).get_progress() - S["p"]) < 0.001, "%s" % (net(0) and net(0).get_progress()))
    n = net(1)
    T.check("the net is full on both machines", n.is_shown_full() and net(1, 1).is_shown_full())
    T.capture(0, n.get_actor_location() + V(-120, 230, 120), n.get_actor_location() - V(0, 0, 30), "full_net_in_water")
    hold(0, True)


def d_near():
    n = net(1, 1)
    return n is None or n.get_progress() > 0.93


def c_near():
    T.shot(1, "full_net_lifted_guest")
    n = net(1)
    if n:
        T.capture(0, srv(1).get_actor_location() + V(-150, 300, 70), n.get_actor_location() - V(0, 0, 20), "full_net_lifted")


def d_back():
    return net(0) is None and net(1) is None


def c_back():
    for k in (0, 1):
        hold(k, False)
        boots = [a for a in [c for c in T.actors(0, unreal.CaughtSeaActor) if not c.is_living_fish()] + fish_goods("SM_Catch_") if (a.get_actor_location() - srv(k).get_actor_location()).length() < 500]
        got = S["fish"][k] - S["at"][k]
        T.check("%s: all six lie on the shore" % WHO[k], got + len(boots) in (6, 7), "%d fish, %d boots" % (got, len(boots)))
        T.capture(0, srv(k).get_actor_location() + V(-330, 160, 190), srv(k).get_actor_location() + V(-70, 0, -60), "net_emptied_%s" % WHO[k])
        T.shot(k, "after_net_%s" % WHO[k])


def s_away():
    S["at"] = list(S["fish"])
    for k in (0, 1):
        T.check("%s: his net is out again" % WHO[k], net(k) is not None)
        equip(k, 1)


def c_away():
    for k in (0, 1):
        T.check("%s: put away, the net is gone and nothing is caught" % WHO[k], net(k) is None and net(k, 1) is None and slot(k) == 1 and S["fish"][k] == S["at"][k])
    for a in T.actors(0, unreal.CaughtSeaActor) + fish_goods():
        a.destroy_actor()


def begin(name, host, guest):
    """host, guest: 0 = net, 1..5 = rod of this level"""
    def f():
        S["measuring"] = True
        for k, what in ((0, host), (1, guest)):
            L.set_tool_levels_for_test(srv(k), [1, 1, max(1, what), 1, 1])
            equip(k, 3 if what else 8)
        S["next"] = [(k, what) for k, what in ((0, host), (1, guest))]
    return f


def go():
    S["fish"] = [0, 0]
    S["bots"] = [NetBot(k) if what == 0 else RodBot(k) for k, what in S["next"]]


def measured():
    for (k, what), b in zip(S["next"], S["bots"]):
        b.press(False)
        n = S["fish"][k]
        name = "net" if what == 0 else "rod level %d" % what
        S["log"].append((name, n))
        T.log("MEASURED %s (%s): %d fish in %.0f s, %d throws, %.1f s a fish" % (name, WHO[k], n, SECONDS, b.casts, SECONDS / max(1, n)))
    S["bots"] = []


def c_measured():
    got = {}
    for name, n in S["log"]:
        got.setdefault(name, []).append(n)
    mean = {k: sum(v) / len(v) for k, v in got.items()}
    # Wanted: the net is a match for the best rod in perfect hands (else nobody would upgrade the rod), and far better than the first one.
    # A minute of fishing varies a lot, hence the wide band.
    T.check("net and best rod are a match, both far better than the first rod",
            0.6 < mean["net"] / max(1.0, mean["rod level 5"]) < 1.7 and min(mean["net"], mean["rod level 5"]) > 1.8 * mean["rod level 1"], str(mean))


T.run("g86_rod_net", [
    (3.0, s_setup), (1.5, c_not_bought), (0.5, s_hooks), (1.0, s_cast), (0.45, s_let_go), ("until", 60.0, d_line, "lines in"), (0.0, c_line), (1.3, c_line_landed),
    (0.2, s_net), (1.0, s_mark), (0.1, s_inland), (0.9, s_release), (3.0, c_missed), (2.0, s_throw), (0.95, s_release), (0.45, c_flies), (1.6, s_shoal),
    ("until", 25.0, d_shoal, "six in each net"), (0.6, c_shoal), (1.6, c_only_host_pulls), (0.4, s_stopped), (1.6, c_stopped),
    ("until", 25.0, d_near, "guest's net at the shore"), (0.0, c_near), ("until", 25.0, d_back, "both nets back"), (0.8, c_back),
    (2.5, s_throw), (0.9, s_release), (2.0, s_away), (1.0, c_away),
    (0.5, begin("a", 1, 0)), (1.0, go), (SECONDS, measured), (2.0, begin("b", 0, 5)), (1.5, go), (SECONDS, measured), (0.5, c_measured)])

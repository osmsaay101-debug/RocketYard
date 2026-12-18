# F4-06 - Fishing rules: only real sea is water, a missed bite loses the fish, a catch belongs to its angler for 10 s.
#  1. USeaWaterLibrary at sample points: the sea is water; the mine, the cave and the secret passage below sea level are not.
#  2. A real cast in the mine (the cage lowered under sea level) and in the cave lands on the ground, never floats.
#  3. On the shore, host and client both let two bites pass without pressing: each time the fish is gone (back to
#     waiting, no reeling). On the third bite they press 0.40 s after seeing it and reel the fish in.
#  4. The host's catch: the other player tries to take it at 2 s (refused) and at 10.5 s (allowed).
#     The client's catch: the client itself takes it at 1 s (allowed).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
W = unreal.SeaWaterLibrary
S = {"clock": 0.0, "watch": None, "bots": {}, "catch": {}}


def side_pawn_on_server(k):
    if k == 0:
        return T.pawn(0)
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    return found[0] if found else None


def bobber_of(k):
    me = T.pawn(k)
    for b in T.actors(k, unreal.FishingBobber):
        if b.get_editor_property("caster_prisoner") == me:
            return b
    return None


def state(k):
    b = bobber_of(k)
    return b.get_editor_property("bobber_state").name if b else None


def trace_down(world, x, y, top=3000.0):
    hit = unreal.SystemLibrary.line_trace_single(world, V(x, y, top), V(x, y, -2500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [], unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else None


def press(k, on):
    unreal.RYTestLibrary.press_primary_use_later(T.pawn(k), on)


def per_tick(dt):
    S["clock"] += dt
    w = S["watch"]
    if w:
        st = state(w["k"])
        if st and (not w["states"] or w["states"][-1] != st):
            w["states"].append(st)
    for bot in list(S["bots"].values()):
        try:
            bot.tick(S["clock"])
        except Exception as e:
            T.log("bot error %s" % e)


# ---------------------------------------------------------------- 1. water at sample points
def s_points():
    unreal.register_slate_post_tick_callback(per_tick)
    pts = [("open sea, 1 m under the surface", V(-12000, -7000, -35), True),
           ("open sea, 1 m above the surface", V(-12000, -7000, 165), False),
           ("east sea", V(9000, 0, 0), True),
           ("mine room 1 m under sea level", V(-1800, 3700, -300), False),
           ("deep mine", V(-2400, 4300, -1200), False),
           ("cave crystal chamber below sea level", V(-1800, 7393, 40), False),
           ("secret passage to the crater below sea level", V(-1800, 10500, 30), False)]
    for k in (0, 1):
        for name, p, want in pts:
            got = W.is_point_in_water(T.world(k), p)
            T.check("%s: %s is %s" % (T.side(k), name, "water" if want else "dry"), got == want, "got %s" % got)
    T.log("sea level %.1f" % W.get_sea_level_z(T.world(0)))


# ---------------------------------------------------------------- 2. casts in the mine and the cave
def s_mine_dig():
    g = T.actors(0, unreal.VoxelMineGrid)[0]
    for z in (-50, -130, -210, -300, -390, -470):
        for x, y in ((0, 0), (70, 70), (70, -70), (-70, 70), (-70, -70), (0, 95), (0, -95), (95, 0), (-95, 0)):
            g.debug_pickaxe_carve_at_local(T.pawn(0), V(x, y, z))
    unreal.RYTestLibrary.call_later(T.pawn(0).get_tools_component(), "Server_EquipToolSlot 3", 0.0)


def s_mine_enter():
    e = T.actors(0, unreal.MineElevator)[0]
    floor = e.get_editor_property("cage_mesh").get_world_location().z + 24.5
    T.log("cage floor at z %.0f (sea level 65)" % floor)
    S["mine_floor"] = floor
    c = e.get_actor_location()
    unreal.RYTestLibrary.move_later(T.pawn(0), V(c.x + 40, c.y + 40, floor + 100.0), 0.0)


def cast(k, pitch, yaw, tag):
    def go():
        T.pc(k).set_control_rotation(unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw))
        S["watch"] = {"k": k, "states": [], "tag": tag}
        press(k, True)
        unreal.RYTestLibrary.call_later(T.pawn(k).get_tools_component(), "HandlePrimaryUseRelease", 0.3) if False else None
    return go


def release(k):
    return lambda: press(k, False)


def check_cast(tag):
    def go():
        w = S["watch"]
        T.log("%s: bobber states %s" % (tag, w["states"]))
        T.check("%s: the bobber lands on the ground" % tag, "LANDED_ON_GROUND" in w["states"], "/".join(w["states"]))
        T.check("%s: the bobber never floats (not water)" % tag, "FLOATING" not in w["states"] and "BITING" not in w["states"], "/".join(w["states"]))
        S["watch"] = None
    return go


def s_cave_enter():
    x, y = -1800.0, 7000.0
    z = trace_down(T.world(0), x, y, top=900.0)
    T.log("cave chamber floor at z %s" % z)
    unreal.RYTestLibrary.move_later(T.pawn(0), V(x, y, (z or 200.0) + 100.0), 0.0)


# ---------------------------------------------------------------- 3. missed bites, then a reaction
def find_shore_spots():
    out = []
    for y in (-7000.0, -6400.0):
        last = None
        for i in range(140):
            x = -5000.0 - i * 50.0
            z = trace_down(T.world(0), x, y)
            if z is not None and z > 110.0:
                last = (x, z)
            elif last is not None and (z is None or z < 70.0):
                break
        out.append(V(last[0] + 120.0, y, last[1] + 100.0))
    return out



def counter_aim(k, b):
    """G-15: the hooked fish pulls to one side; the angler looks against the pull (the server judges that with its own
    view of the aim), or the line tightens and snaps. The bot looks 30 deg off the line, away from the pull it sees."""
    line = unreal.MathLibrary.find_look_at_rotation(T.pawn(k).get_actor_location(), b.get_actor_location()).yaw
    pull = b.get_editor_property("fish_pull")
    off = -30.0 if pull > 0.15 else (30.0 if pull < -0.15 else 0.0)
    T.pc(k).set_control_rotation(unreal.Rotator(roll=0.0, pitch=-8.0, yaw=line + off))

class MissBot:
    """Lets MISS bites pass, then reacts 0.40 s after seeing the next one and reels with the gauge it sees."""
    MISS = 2

    def __init__(self, k):
        self.k, self.phase, self.t0, self.held = k, "start", 0.0, False
        self.misses, self.seen, self.bite_at, self.reeled, self.states = 0, None, None, False, []

    def p(self, on):
        press(self.k, on)
        self.held = on

    def tick(self, now):
        b = bobber_of(self.k)
        st = b.get_editor_property("bobber_state").name if b else None
        if st != self.seen:
            if st:
                self.states.append(st)
            if self.seen == "BITING" and st == "FLOATING":
                self.misses += 1
                T.log("%s: bite passed without a press -> fish gone, waiting again (%d)" % (T.side(self.k), self.misses))
            if st == "BITING":
                self.bite_at = now
            self.seen = st
        if self.phase == "start":
            self.p(True)
            self.phase, self.t0 = "charge", now
        elif self.phase == "charge" and now - self.t0 > 0.45:
            self.p(False)
            self.phase = "fish"
        elif self.phase == "fish":
            if st == "BITING" and self.misses >= self.MISS and now - self.bite_at >= 0.40 and not self.held:
                self.p(True)
            if st == "REELING" or (b and b.get_editor_property("reel_progress") > 0.0):
                self.reeled = True
                self.phase = "reel"
                if self.k == 1 and b:
                    # A cheating client claims the reel is already done; the server must cut it down
                    unreal.RYTestLibrary.call_later(b, "Server_ReportReel 0.5 1.0 0.0 true", 0.0)
                    S["cheat_at"] = now
        elif self.phase == "reel":
            if b is None:
                if self.held:
                    self.p(False)
                self.phase = "done"
                return
            counter_aim(self.k, b)
            spd = b.get_editor_property("reel_speed")
            if spd < 0.42 and not self.held:
                self.p(True)
            elif spd > 0.58 and self.held:
                self.p(False)


def s_shore():
    spots = find_shore_spots()
    for k in (0, 1):
        unreal.RYTestLibrary.move_later(side_pawn_on_server(k), spots[k], 0.0)
        if k == 1:
            unreal.RYTestLibrary.move_later(T.pawn(1), spots[1], 0.0)
    unreal.RYTestLibrary.call_later(T.pawn(1).get_tools_component(), "Server_EquipToolSlot 3", 0.0)


def s_bots():
    for k in (0, 1):
        T.pc(k).set_control_rotation(unreal.Rotator(roll=0.0, pitch=-8.0, yaw=180.0))
    S["catch_names"] = set(a.get_name() for a in T.actors(0, unreal.CaughtSeaActor))
    S["bots"] = {0: MissBot(0), 1: MissBot(1)}


def new_catches():
    for a in T.actors(0, unreal.CaughtSeaActor):
        if a.get_name() not in S["catch_names"]:
            S["catch_names"].add(a.get_name())
            loc = a.get_actor_location()
            k = min((0, 1), key=lambda j: (side_pawn_on_server(j).get_actor_location() - loc).length())
            S["catch"][k] = {"actor": a, "at": S["clock"], "type": a.get_editor_property("catch_type").name}
            T.log("catch by %s: %s" % (T.side(k), S["catch"][k]["type"]))


def server_bobber_of_client():
    me = side_pawn_on_server(1)
    for b in T.actors(0, unreal.FishingBobber):
        if b.get_editor_property("caster_prisoner") == me:
            return b
    return None


def check_cheat():
    b = server_bobber_of_client()
    if b is None or "cheat_logged" in S:
        return
    S["cheat_logged"] = True
    prog, n = b.get_editor_property("reel_progress"), b.get_clamped_reel_reports()
    T.log("server, %.2f s after the client claimed progress 1.0: progress %.2f, clamped reports %d" % (S["clock"] - S["cheat_at"], prog, n))
    T.check("server cuts a client's impossible reel report down (no instant catch)", prog < 0.5 and n >= 1, "progress %.2f, clamped %d" % (prog, n))


def s_wait_bots():
    if "cheat_at" in S and S["clock"] - S["cheat_at"] >= 0.6:
        check_cheat()
    new_catches()
    return all(b.phase == "done" for b in S["bots"].values()) and len(S["catch"]) == 2


def check_bites():
    for k, b in S["bots"].items():
        T.log("%s states: %s" % (T.side(k), "/".join(b.states)))
        T.check("%s: two bites passed without a press, both fish were lost (no reeling)" % T.side(k),
                b.misses >= 2 and b.states.index("REELING") > b.states.index("BITING") if "REELING" in b.states else False, "misses %d" % b.misses)
        T.check("%s: pressing 0.40 s after seeing the bite hooks the fish and it is reeled in" % T.side(k), k in S["catch"], "")


# ---------------------------------------------------------------- 4. the catch belongs to its angler for 10 s
def taken(c, by_pawn):
    a = c["actor"]
    if not unreal.SystemLibrary.is_valid(a):
        return True  # collected into the inventory (boot / necklace)
    return a.get_catch_state().name == "HELD_IN_HAND"


def try_take(owner_k, taker_k, at, want, tag):
    def go():
        c = S["catch"][owner_k]
        age = S["clock"] - c["at"]
        T.pc(taker_k) if taker_k == 0 else None
        pc = T.pc(0) if taker_k == 0 else side_pawn_on_server(1).get_controller()
        if unreal.SystemLibrary.is_valid(c["actor"]):
            c["actor"].interact(pc)
        got = taken(c, side_pawn_on_server(taker_k))
        T.log("%s: %s tries to take %s's %s at %.1f s -> %s" % (tag, T.side(taker_k), T.side(owner_k), c["type"], age, "taken" if got else "refused"))
        T.check("%s" % tag, got == want, "age %.1f s, %s" % (age, "taken" if got else "refused"))
    return go


def slap_own_fish(k):
    def go():
        c = S["catch"][k]
        a = c["actor"]
        if unreal.SystemLibrary.is_valid(a) and a.get_catch_state().name == "HELD_IN_HAND":
            for _ in range(2):
                a.apply_slap_from_holder(side_pawn_on_server(k))
            T.log("%s slapped its own fish twice (hands free again: %s)" % (T.side(k), not unreal.SystemLibrary.is_valid(a) or a.get_catch_state().name != "HELD_IN_HAND"))
    return go


def wait_age(owner_k, age):
    return lambda: S["clock"] - S["catch"][owner_k]["at"] >= age


steps = [(3.0, s_points),
         (0.0, s_mine_dig), (5.0, s_mine_enter), (2.0, cast(0, -35.0, 0.0, "mine")), (0.3, release(0)), (3.0, check_cast("mine (cage under sea level)")),
         (0.0, s_cave_enter), (2.0, cast(0, -35.0, 90.0, "cave")), (0.3, release(0)), (3.0, check_cast("cave")),
         (0.0, s_shore), (1.5, s_bots), ("until", 240.0, s_wait_bots, "both fish reeled in"), (0.0, check_bites),
         ("until", 12.0, wait_age(1, 1.0), "client catch 1 s old"), (0.0, try_take(1, 1, 1.0, True, "the client takes its own catch within 10 s")), (0.3, slap_own_fish(1)), (0.6, slap_own_fish(1)),
         ("until", 12.0, wait_age(0, 2.0), "host catch 2 s old"), (0.0, try_take(0, 1, 2.0, False, "the other player cannot take the host's catch at 2 s")),
         ("until", 12.0, wait_age(0, 10.5), "host catch 10.5 s old"), (0.0, try_take(0, 1, 10.5, True, "the other player can take it after 10 s"))]
T.run("f4_06_rules", steps)

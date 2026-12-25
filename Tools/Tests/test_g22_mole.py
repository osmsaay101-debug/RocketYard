# Rocket Yard - the thief mole (G-22), caught with one [E] (G-25). 2 player PIE (listen server + 1 client).
#   1) The mole robs the CLIENT (2 purple buds, 1 corn) at its feet. Both machines see it come up with the loot, change its
#      mound now and then (trail mounds, parted corn) and hit it with the [E] trace; nothing holds the victim.
#   2) The victim catches it, pressing twice in one frame: everything is back once, the mole dives and goes.
#   3) The HOST catches it for the client: too far away does nothing; near, the loot goes to the client.
#   4) Nobody catches it: it digs, dives and the loot is gone.
#   5) ambush_seconds 100000 (other tests use it): a quiet mole, never catchable, never leaving; when its victim leaves
#      the game it digs away.
# Run: PIE_PLAYERS=2 Tools/Tests/run_pie_test.sh Tools/Tests/test_g22_mole.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
MPC = "/Game/Art/MapOverhaul/Farm/MPC_Farm"
CAT = unreal.ItemCategory
S = {}


def valid(o):
    return o is not None and unreal.SystemLibrary.is_valid(o)


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def stash(k):
    return spawn(k).get_stash_component()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def field(k):
    return T.actors(k, unreal.DenseCornfieldManager)[0]


def moles(k):
    return [m for m in T.actors(k, unreal.FarmMole) if valid(m)]


def live(k):
    return [m for m in moles(k) if m.is_live()]


def st(m):
    return T.ename(m.get_editor_property("mole_state"))


def item(item_id, name, cat, value, n=1):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", item_id)
    it.set_editor_property("display_name", name)
    it.set_editor_property("category", cat)
    it.set_editor_property("quantity", n)
    it.set_editor_property("base_value", value)
    it.set_editor_property("quota_value", 1)
    return it


def count(k, prop, item_id):
    return sum(max(1, i.quantity) for i in stash(k).get_editor_property(prop) if str(i.item_id) == item_id)


def purple(k):
    return count(k, "secret_stash", "Weed_Purple")


def hay(k):
    return stash(k).count_item(False, "Hay")  # G-89: in his hands or lying round him


def give(k, n_purple, n_hay):
    """Exactly this much loot, whatever is there already"""
    if n_purple > purple(k):
        stash(k).add_contraband_item(item("Weed_Purple", "Mor Tomurcuk", CAT.CONTRABAND, 110, n_purple - purple(k)))
    if n_hay > hay(k):
        stash(k).add_legal_item(item("Hay", "Mısır", CAT.LEGAL_QUOTA, 0, n_hay - hay(k)))


def ground(x, y):
    hit = unreal.SystemLibrary.line_trace_single(T.world(0), V(x, y, 2600), V(x, y, -500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 True, [], unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else 480.0


def place(k, dx, dy):
    c = field(0).get_actor_location()
    at = V(c.x + 300 + dx, c.y - 500 + dy, 0)
    at.z = ground(at.x, at.y) + 100
    for p in (spawn(k), T.pawn(k)):  # the server's copy and the owner's
        unreal.RYTestLibrary.move_later(p, at, 0.0)


def mole_cdo(**props):
    """The next moles come with these numbers"""
    for name, value in props.items():
        unreal.get_default_object(unreal.FarmMole).set_editor_property(name, value)


def ambush(k):
    m = unreal.FarmMole.debug_force_ambush(spawn(k))
    S["mole"] = m
    S["seen"] = {0: set(), 1: set()}
    S["far"] = 0.0
    S["made"] = [field(i).get_trail_mounds_made() for i in (0, 1)]
    if valid(m):
        S["home"] = m.get_actor_location()
    return m


def watch():
    """Called while waiting: what both machines show of the mole"""
    for k in (0, 1):
        for m in moles(k):
            S["seen"][k].add(st(m))
            if m.is_live():
                S["far"] = max(S["far"], (m.get_visual_location() - S["home"]).length())


def until(fn):
    def f():
        watch()
        return bool(fn())
    return f


def no_mole():
    return not moles(0) and not moles(1)


def catchable(k):
    return any(m.can_be_caught() for m in moles(k))


def press_e(k, times=1):
    """Player k's [E] hits the mole, on the server's next tick"""
    for _ in range(times):
        later(S["mole"], "Interact %s" % spc(k).get_path_name())


def trace_hits(k):
    """The [E] trace of machine k, from 150 cm beside the mole at eye height to its head"""
    m = live(k)[0]
    p = m.get_visual_location()
    hit = unreal.SystemLibrary.line_trace_single(T.world(k), p + V(110, 100, 155), p + V(0, 0, 60), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [T.pawn(0), T.pawn(1)] if k == 0 else [T.pawn(1)], unreal.DrawDebugTrace.NONE, True)
    return bool(hit) and any(x == m for x in hit.to_tuple())


def rob(title):
    give(1, 2, 2)
    S["purple"], S["hay"] = purple(1), hay(1)
    T.check(title, valid(ambush(1)) and purple(1) == S["purple"] - 2 and hay(1) == S["hay"] - 1, "purple %d hay %d" % (purple(1), hay(1)))


def all_back():
    return purple(1) == S["purple"] and hay(1) == S["hay"]


def all_gone():
    return purple(1) == S["purple"] - 2 and hay(1) == S["hay"] - 1


# ---------------------------------------------------------------- 1) robbed

def s_setup():
    mole_cdo(max_flees=0, ambush_seconds=0.7, catch_seconds=60.0, peek_seconds_min=1.5, peek_seconds_max=2.0)
    for k in (0, 1):
        spawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)
    place(1, 0, 0)
    place(0, -900, 200)


def s_rob():
    rob("the mole robbed the client: 2 buds and 1 corn left the stash")
    m = S["mole"]
    if not valid(m):
        return
    took = [str(i.item_id) for i in m.get_editor_property("stolen_items")]
    T.check("the most valuable first", took == ["Weed_Purple", "Weed_Purple", "Hay"], str(took))
    T.check("it came up at the client's feet", (m.get_actor_location() - spawn(1).get_actor_location()).length() < 300)
    T.check("a second mole does not rob the same prisoner at once", unreal.FarmMole.debug_force_ambush(spawn(1)) is None)
    T.check("not catchable in the first moment", not m.can_be_caught())


def c_world():
    for k in (0, 1):
        T.check("%s: it peeks and dashes between mounds" % T.side(k), {"PEEKING", "SNEAKING"} <= S["seen"][k], str(S["seen"][k]))
        T.check("%s: it leaves dirt mounds" % T.side(k), field(k).get_trail_mounds_made() > S["made"][k])
        v = unreal.MaterialLibrary.get_vector_parameter_value(T.world(k), unreal.load_asset(MPC), "Mole0")
        T.check("%s: the corn parts around it" % T.side(k), v.a > 0 and (V(v.r, v.g, 0) - V(S["home"].x, S["home"].y, 0)).length() < 260, "%.2f" % v.a)
        T.check("%s: the loot is shown" % T.side(k), live(k)[0].get_editor_property("has_stolen_loot"))
        T.check("%s: the [E] trace hits it" % T.side(k), trace_hits(k))
        T.check("%s: the prompt" % T.side(k), "Köstebeği yakala" in str(live(k)[0].get_interact_prompt()), str(live(k)[0].get_interact_prompt()))
    T.check("it stays near the victim", S["far"] < 260, "%.0f cm" % S["far"])
    T.check("nothing holds the victim", spawn(1).get_tactile_component().get_active_station() is None and not spawn(1).get_editor_property("is_tased"))
    p = S["mole"].get_visual_location()
    T.capture(0, p + V(-330, -260, 240), p + V(0, 0, 40), "mole_seen_by_the_host")


# ---------------------------------------------------------------- 2) the victim catches it

def c_caught(who):
    T.check("%s: everything is back with the client, once" % who, all_back(), "purple %d/%d hay %d/%d" % (purple(1), S["purple"], hay(1), S["hay"]))
    for k in (0, 1):
        T.check("%s: seen dazed, without loot, not catchable any more" % T.side(k),
                "DAZED" in S["seen"][k] and not catchable(k) and not any(m.get_editor_property("has_stolen_loot") for m in moles(k)), str(S["seen"][k]))


def c_dived():
    for k in (0, 1):
        T.check("%s: caught, it dived at once" % T.side(k), "GONE" in S["seen"][k] and "BURROWING" not in S["seen"][k], str(S["seen"][k]))


# ---------------------------------------------------------------- 3) the host catches it for the client

def s_far():
    S["host_had"] = (purple(0), hay(0))
    press_e(0)


def c_far():
    T.check("the host is too far away: nothing happens", valid(S["mole"]) and S["mole"].get_editor_property("catchable") and all_gone())
    unreal.RYTestLibrary.move_later(spawn(0), S["mole"].get_actor_location() + V(120, 0, 100), 0.0)


def c_helped():
    c_caught("the host caught it")
    T.check("the host got nothing of it", purple(0) == S["host_had"][0] and spawn(0).get_carry_component().get_carried_actor() is None)  # G-89: the corn lies on the ground now


# ---------------------------------------------------------------- 4) nobody catches it

def s_rob_short():
    mole_cdo(catch_seconds=5.0)
    rob("robbed, 5 s to catch it")


def c_timeout():
    T.check("the loot is gone", all_gone(), "purple %d hay %d" % (purple(1), hay(1)))
    for k in (0, 1):
        T.check("%s: it dug itself in before it went" % T.side(k), {"BURROWING", "GONE"} <= S["seen"][k], str(S["seen"][k]))


# ---------------------------------------------------------------- 5) the quiet mole, and a victim who leaves

def s_rob_quiet():
    mole_cdo(ambush_seconds=100000.0, catch_seconds=3.0)
    rob("robbed by a quiet mole")
    press_e(1)


def c_quiet():
    T.check("it is still out, not catchable on both machines, with the loot",
            bool(live(0)) and bool(live(1)) and not catchable(0) and not catchable(1) and all_gone() and "BURROWING" not in S["seen"][0])
    T.check("the [E] trace passes through it", not trace_hits(0) and not trace_hits(1))
    T.disconnect_client(1)


steps = [
    (3.0, s_setup), (1.5, s_rob),
    ("until", 15.0, until(lambda: all({"PEEKING", "SNEAKING"} <= S["seen"][k] for k in (0, 1)) and catchable(0) and catchable(1)), "both machines saw it move"),
    (0.3, c_world), (0.1, lambda: press_e(1, 2)),
    ("until", 3.0, until(lambda: all("DAZED" in S["seen"][k] for k in (0, 1))), "caught on both machines"), (0.1, lambda: c_caught("the victim caught it")),
    ("until", 6.0, until(no_mole), "the mole is gone"), (0.1, c_dived),
    (0.5, lambda: rob("robbed again")), ("until", 5.0, until(lambda: catchable(0) and catchable(1)), "catchable"),
    (0.1, s_far), (0.5, c_far), ("until", 8.0, until(lambda: catchable(0)), "up beside the host"), (0.4, lambda: press_e(0)),
    ("until", 3.0, until(lambda: all("DAZED" in S["seen"][k] for k in (0, 1))), "the host caught it"), (0.1, c_helped),
    ("until", 6.0, until(no_mole), "the mole is gone again"),
    (0.5, s_rob_short), ("until", 12.0, until(no_mole), "the mole left with the loot"), (0.1, c_timeout),
    (0.5, s_rob_quiet), (5.0, watch), (0.1, c_quiet),
    ("until", 25.0, lambda: not moles(0), "the victim left the game: the mole digs away"),
    (0.5, lambda: None),
]
T.run("g22_mole", steps)

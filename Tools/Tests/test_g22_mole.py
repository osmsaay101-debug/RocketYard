# Rocket Yard - G-22: the thief mole and its 2D task screen. 2 player PIE (listen server + 1 client).
#   1) The mole robs the CLIENT (2 purple buds, 1 corn) at its feet; a moment later the whack screen opens on the client
#      only. Both machines see the same world mole popping up and down around a few mounds (trail mounds, parted corn).
#   2) The rules' bot plays on the client: every thing won back is given back by the server one by one, the server reaches
#      the same result, the others saw the blows, the mole digs away and the actor goes.
#   3) The client leaves after the first thing won back: that one stays, the rest is the mole's, the client is free.
#   4) Nobody hits it: the time runs out, the loot is gone.
#   5) A find's choice window is open on the client: the mole waits and the screen opens after the choice.
#   6) The HOST is robbed once, for the screenshots (T.shot = the host's viewport).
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


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def screen(k):
    c = tactile(k)
    return c.get_task_screen() if c else None


def state(k):
    """game step outcome grade result"""
    s = screen(k)
    return [int(x) for x in str(s.debug_get_state()).split()] if s else []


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
    return count(k, "legal_basket", "Hay")


def give(k, n_purple, n_hay):
    """Exactly this much loot, whatever is there already"""
    if n_purple > purple(k):
        stash(k).add_contraband_item(item("Weed_Purple", "Mor Tomurcuk", CAT.CONTRABAND, 110, n_purple - purple(k)))
    if n_hay > hay(k):
        stash(k).add_legal_item(item("Hay", "Misir", CAT.LEGAL_QUOTA, 0, n_hay - hay(k)))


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


def ambush(k, seconds=None):
    m = unreal.FarmMole.debug_force_ambush(spawn(k))
    S["mole"] = m
    S["seen"] = {0: set(), 1: set()}
    S["far"] = 0.0
    S["made"] = [field(i).get_trail_mounds_made() for i in (0, 1)]
    if valid(m):
        S["home"] = m.get_actor_location()
        if seconds:
            m.set_editor_property("play_seconds", seconds)
    return m


def watch():
    """Called while waiting: what both machines show of the world mole"""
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


def won():
    m = S["mole"]
    return m.get_editor_property("items_won") if valid(m) else -1


def server_tactile(k=1):
    return spawn(k).get_tactile_component()


def choice_window(k):
    w = T.pc(k).get_top_window()
    return w if w and w.get_class().get_name().startswith("WBP_ChoicePrompt") else None


# ---------------------------------------------------------------- 1) robbed

def s_setup():
    for k in (0, 1):
        spawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)
    place(1, 0, 0)
    place(0, -500, 200)


def s_rob():
    give(1, 2, 2)
    S["purple"], S["hay"] = purple(1), hay(1)
    m = ambush(1)
    T.check("the mole came up at the client's feet", valid(m) and (m.get_actor_location() - spawn(1).get_actor_location()).length() < 300)
    if not valid(m):
        return
    took = [str(i.item_id) for i in m.get_editor_property("stolen_items")]
    T.check("it took 3 things, the most valuable first", took == ["Weed_Purple", "Weed_Purple", "Hay"], str(took))
    T.check("they left the client's stash", purple(1) == S["purple"] - 2 and hay(1) == S["hay"] - 1, "purple %d hay %d" % (purple(1), hay(1)))
    T.check("a second mole does not rob the same prisoner at once", unreal.FarmMole.debug_force_ambush(spawn(1)) is None)
    T.check("the screen is not open in the first moment", screen(1) is None)


def c_open():
    T.check("the whack screen is open on the client", screen(1) is not None, str(state(1)))
    T.check("no screen on the host", screen(0) is None)
    T.check("the server runs its own copy of the rules", str(server_tactile().debug_server_task_state()) != "", str(server_tactile().debug_server_task_state()))
    T.check("the client works at the mole", valid(S["mole"]) and server_tactile().get_active_station() == S["mole"])


def c_world():
    for k in (0, 1):
        T.check("%s: the world mole pops up and dashes between mounds" % T.side(k), {"PEEKING", "SNEAKING"} <= S["seen"][k], str(S["seen"][k]))
        T.check("%s: it leaves dirt mounds" % T.side(k), field(k).get_trail_mounds_made() > S["made"][k])
        v = unreal.MaterialLibrary.get_vector_parameter_value(T.world(k), unreal.load_asset(MPC), "Mole0")
        T.check("%s: the corn parts around it" % T.side(k), v.a > 0 and (V(v.r, v.g, 0) - V(S["home"].x, S["home"].y, 0)).length() < 260, "%.2f" % v.a)
    T.check("it stays near the victim", S["far"] < 260, "%.0f cm" % S["far"])
    p = S["mole"].get_visual_location()
    S["cam"] = (p + V(-330, -260, 240), p + V(0, 0, 40))
    T.capture(0, S["cam"][0], S["cam"][1], "_warm")


def s_bot():
    T.capture(0, S["cam"][0], S["cam"][1], "world_mole_seen_by_the_host")
    S["given"] = []
    screen(1).debug_set_bot(True)


# ---------------------------------------------------------------- 2) the bot wins everything back

def all_won():
    """Every step of the give-back is seen on the server"""
    n = purple(1) + hay(1) - (S["purple"] - 2) - (S["hay"] - 1)
    if not S["given"] or S["given"][-1] != n:
        S["given"].append(n)
    return server_tactile().get_active_station() is None


def c_won():
    comp = server_tactile()
    out, grade = comp.get_editor_property("last_task_outcome"), comp.get_editor_property("last_task_grade")
    T.check("the server's rules: all 3 won back", out == 1 and grade == 3, "outcome %d grade %d" % (out, grade))
    T.check("the server gave them back one by one", S["given"] == [0, 1, 2, 3], str(S["given"]))
    T.check("to where they came from", purple(1) == S["purple"] and hay(1) == S["hay"], "purple %d hay %d" % (purple(1), hay(1)))
    for k in (0, 1):
        T.check("%s: the blow was seen on the world mole" % T.side(k), "DAZED" in S["seen"][k], str(S["seen"][k]))


def c_card():
    s = state(1)
    T.check("the client's copy reached the same result and shows the card", len(s) >= 5 and s[2] == 1 and s[3] == 3 and s[4] == 1, str(s))


def c_gone():
    for k in (0, 1):
        T.check("%s: it dug itself in before it went" % T.side(k), {"BURROWING", "GONE"} <= S["seen"][k], str(S["seen"][k]))


# ---------------------------------------------------------------- 3) leaving early

def s_rob_again():
    give(1, 2, 2)
    S["purple"], S["hay"] = purple(1), hay(1)
    T.check("robbed again", valid(ambush(1)))


def s_bot_on():
    screen(1).debug_set_bot(True)


def s_leave():
    S["won"] = won()
    later(tactile(1), "LocalRequestEnd")


def c_left():
    n = purple(1) + hay(1)
    S["won"] = max(S["won"], won())
    T.check("leaving closes the screen", screen(1) is None)
    T.check("and frees the client on both machines", server_tactile().get_active_station() is None and tactile(1).get_active_station() is None)
    T.check("what was won stays, the rest is the mole's", 1 <= S["won"] < 3 and n == S["purple"] + S["hay"] - 3 + S["won"],
            "won %d, has %d of %d" % (S["won"], n, S["purple"] + S["hay"]))
    T.check("the mole digs away", valid(S["mole"]) and st(S["mole"]) in ("DAZED", "BURROWING", "GONE"), st(S["mole"]) if valid(S["mole"]) else "gone")


# ---------------------------------------------------------------- 4) the time runs out

def s_rob_short():
    give(1, 2, 2)
    S["purple"], S["hay"] = purple(1), hay(1)
    T.check("robbed, 6 s to play", valid(ambush(1, 6.0)))


def c_timeout():
    comp = server_tactile()
    T.check("the time ran out", comp.get_editor_property("last_task_outcome") == 2 and comp.get_editor_property("last_task_grade") == 0)
    T.check("the loot is gone", purple(1) == S["purple"] - 2 and hay(1) == S["hay"] - 1)


# ---------------------------------------------------------------- 5) another window is open

def s_offer():
    unreal.RYTestLibrary.offer_contraband_later(spc(1), item("Diamond", "Elmas", CAT.CONTRABAND, 120))


def s_rob_busy():
    give(1, 1, 0)
    T.check("robbed while the choice window is open", choice_window(1) is not None and valid(ambush(1)))


def c_waits():
    T.check("the choice window is still up, no whack screen", choice_window(1) is not None and screen(1) is None)
    T.check("the mole waits with the loot", valid(S["mole"]) and S["mole"].is_live() and st(S["mole"]) != "BURROWING")
    later(choice_window(1), "ChooseStealToStash")


def s_leave_busy():
    later(tactile(1), "LocalRequestEnd")


# ---------------------------------------------------------------- 6) the host plays (pictures)

def s_host():
    place(1, -700, 500)
    place(0, 0, 0)


def s_host_rob():
    give(0, 1, 2)
    T.check("the host is robbed", valid(ambush(0)))


def s_host_bot():
    T.shot(0, "screen_start")
    screen(0).debug_set_bot(True)


def host_hit():
    m = S["mole"]
    return valid(m) and st(m) == "DAZED"


steps = [
    (3.0, s_setup), (1.5, s_rob),
    ("until", 5.0, until(lambda: screen(1) is not None), "the client's screen is open"), (0.6, c_open),
    ("until", 8.0, until(lambda: all({"PEEKING", "SNEAKING"} <= S["seen"][k] for k in (0, 1))), "both machines saw it move"),
    (0.2, c_world), (0.2, s_bot),
    ("until", 40.0, until(all_won), "the bot is done"), (0.4, watch), (0.1, c_won), (0.9, watch), (0.3, watch), (0.3, watch), (1.0, c_card),
    ("until", 10.0, until(no_mole), "the mole is gone"), (0.1, c_gone),
    ("until", 12.0, lambda: screen(1) is None, "the screen closed by itself"),
    (0.5, s_rob_again), ("until", 5.0, lambda: screen(1) is not None, "the screen for the second theft"), (0.5, s_bot_on),
    ("until", 30.0, lambda: won() >= 1, "the first thing won back"), (0.05, s_leave), (0.8, c_left),
    ("until", 10.0, no_mole, "the mole left with the rest"),
    (0.5, s_rob_short), ("until", 5.0, lambda: screen(1) is not None, "the screen for the third theft"),
    ("until", 12.0, lambda: server_tactile().get_active_station() is None, "the time is over"), (0.5, c_timeout),
    ("until", 15.0, lambda: no_mole() and screen(1) is None, "the mole and the screen are gone"),
    (0.5, s_offer), ("until", 5.0, lambda: choice_window(1) is not None, "the choice window"), (0.3, s_rob_busy), (3.0, c_waits),
    ("until", 6.0, lambda: screen(1) is not None, "the screen opens after the choice"), (1.5, s_leave_busy),
    ("until", 10.0, no_mole, "the mole is gone again"),
    (0.5, s_host), (1.0, s_host_rob), (0.35, lambda: T.shot(0, "world_mole_at_the_feet")),
    ("until", 5.0, lambda: screen(0) is not None, "the host's screen"), (1.6, s_host_bot),
    ("until", 20.0, host_hit, "the host's first hit"), (0.05, lambda: T.shot(0, "screen_hit")), (1.2, lambda: T.shot(0, "screen_item_home")),
    ("until", 40.0, lambda: server_tactile(0).get_active_station() is None, "the host is done"), (1.8, lambda: T.shot(0, "screen_result")),
    (1.0, lambda: None),
]
T.run("g22_mole", steps)

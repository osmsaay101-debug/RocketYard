# Rocket Yard - G-03: three prisoners chop the same tree at the same time; a fourth one, who did not chop, picks up
# the fallen logs. 4 player PIE (listen server + 3 clients): run with PIE_PLAYERS=4.
# - The host and clients 1 and 2 stand right against the trunk of the nearest tree and chop it with real clicks on
#   their own machines (G03_SERVER_PATH=1: straight Server_SwingTool), each on its own beat, until it falls. Every
#   frame is timed: no frame may take long. Nobody is thrown up onto the stump when it appears under the falling tree.
# - Client 3 never touched the tree. Once the logs are down it walks onto one: the log is its (+1 wood).
# - The logs lie apart, nobody gets one by touch in the moment it appears, and [E] from out of reach does nothing.
# - G03_ALL4=1: all four chop.
import os, sys, math, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
ALL4 = os.environ.get("G03_ALL4", "") == "1"   # all four chop (then nobody is left to test the pick-up by a non-chopper)
CHOPPERS = (0, 1, 2, 3) if ALL4 else (0, 1, 2)
OTHER = 3
INPUT = os.environ.get("G03_SERVER_PATH", "") != "1"   # default: real clicks on each machine
S = {"clock": 0.0, "timing": False, "frames": [], "swings": 0}


def name_of(k):
    p = T.pawn(k)
    return p.player_state.get_player_name() if p and p.player_state else None


def on_server(k):
    """Prisoner k as the server has it."""
    if k == 0:
        return T.pawn(0)
    n = name_of(k)
    for a in T.actors(0, unreal.CH_Prisoner):
        if a.player_state and a.player_state.get_player_name() == n:
            return a
    return None


def wood(p):
    st = p.get_stash_component()
    return sum(i.quantity for i in st.get_editor_property("legal_basket") if str(i.item_id) == "Wood")


def per_tick(dt):
    S["clock"] += dt
    if S["timing"]:
        S["frames"].append((S["clock"], dt))
    tree = S.get("tree")
    if tree and "spawned_at" not in S and tree.get_editor_property("tree_state") == unreal.TreeState.STUMP:
        S["spawned_at"] = S["clock"]


def ground(x, y, z):
    h = unreal.SystemLibrary.line_trace_single(T.world(0), V(x, y, z + 300), V(x, y, z - 1500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                               False, [on_server(k) for k in range(4)] + [S.get("tree")], unreal.DrawDebugTrace.NONE, True)
    return h.to_tuple()[4].z if h else z


def place(k, at, look_at=None):
    for p in (on_server(k), T.pawn(k)):
        unreal.RYTestLibrary.move_later(p, at, 0.0)
    if look_at is not None:
        eye = V(at.x, at.y, at.z + 64)
        rot = unreal.MathLibrary.find_look_at_rotation(eye, look_at)
        T.pc(k).set_control_rotation(rot)
        sp = on_server(k)
        if sp and sp.get_controller():
            sp.get_controller().set_control_rotation(rot)


def s_setup():
    unreal.register_slate_post_tick_callback(per_tick)
    T.check("4 players in the session", all(T.pawn(k) for k in range(4)) and all(on_server(k) for k in range(4)))
    me = T.pawn(0).get_actor_location()
    trees = sorted([t for t in T.actors(0, unreal.ChoppableTree) if t.get_editor_property("tree_state") == unreal.TreeState.STANDING],
                   key=lambda t: (t.get_actor_location() - me).length())
    T.check("map has a standing tree", bool(trees))
    tree = trees[0]
    S["tree"] = tree
    tree.set_editor_property("respawn_delay_seconds", 600.0)
    loc = tree.get_actor_location()
    S["aim"] = V(loc.x, loc.y, loc.z + 120.0)
    T.log("tree %s at %s, health %d" % (tree.get_name(), loc, tree.get_editor_property("current_health")))
    # Right against the trunk, where walking up to it stops you
    R = tree.trunk_collider.get_scaled_capsule_radius() + 36.0
    S["R"] = R
    T.log("standing %.0f cm from the trunk axis (stump radius %.0f)" % (R, tree.stump_mesh.get_editor_property("relative_scale3d").x * 50.0))
    for i, k in enumerate(CHOPPERS):
        a = math.radians(90 + i * 360.0 / len(CHOPPERS))
        x, y = loc.x + math.cos(a) * R, loc.y + math.sin(a) * R
        place(k, V(x, y, ground(x, y, loc.z) + 95.0), S["aim"])
    # The one who does not chop waits 6 m off, out of the way of the fall
    x, y = loc.x - 600.0, loc.y
    S["other_spot"] = V(x, y, ground(x, y, loc.z) + 95.0)
    if not ALL4:
        place(OTHER, S["other_spot"])
    for k in range(4):
        tl = on_server(k).get_tools_component()
        unreal.RYTestLibrary.call_later(tl, "Server_EquipToolSlot 1", 0.0)


def s_check_start():
    for k in CHOPPERS:
        tl = on_server(k).get_tools_component()
        if not on_server(k).is_pick_axe_in_axe_mode():
            unreal.RYTestLibrary.call_later(tl, "Server_FlipPickAxeMode", 0.0)
    S["wood_before"] = {k: wood(on_server(k)) for k in range(4)}
    S["z_before"] = {k: on_server(k).get_actor_location().z for k in range(4)}
    T.log("wood before: %s" % S["wood_before"])


def swing_round():
    """Each chopper swings once, a little apart, keeping its own beat (0.75 s)."""
    S["timing"] = True
    for k in CHOPPERS:
        place_look(k)
        if INPUT:
            # A real click on each player's own machine (client prediction, stamina, Server_SwingTool RPC)
            unreal.RYTestLibrary.press_primary_use_later(T.pawn(k), True)
            unreal.RYTestLibrary.press_primary_use_later(T.pawn(k), False)
        else:
            unreal.RYTestLibrary.call_later(on_server(k).get_tools_component(), "Server_SwingTool", 0.0)
    S["swings"] += 1


def place_look(k):
    sp = on_server(k)
    eye = sp.get_actor_location() + V(0, 0, 64)
    rot = unreal.MathLibrary.find_look_at_rotation(eye, S["aim"])
    T.pc(k).set_control_rotation(rot)
    if sp.get_controller():
        sp.get_controller().set_control_rotation(rot)


def tree_down():
    return S["tree"].get_editor_property("tree_state") != unreal.TreeState.STANDING


def chopping():
    """Until the tree is down: a round of swings every 0.75 s (one beat)."""
    if tree_down():
        return True
    if S["clock"] - S.get("last_round", -10.0) >= 0.75:
        S["last_round"] = S["clock"]
        swing_round()
    return False


def logs():
    return T.actors(0, unreal.FallenLogPickup)


def c_fell():
    T.check("the %d chopped the tree down" % len(CHOPPERS), tree_down(), "%d rounds, health %d" % (S["swings"], S["tree"].get_editor_property("current_health")))


def c_logs_down():
    ls = logs()
    S["logs"] = ls
    T.log("%d logs: %s" % (len(ls), [(round(l.get_actor_location().x), round(l.get_actor_location().y)) for l in ls]))
    T.check("the fall dropped logs", len(ls) >= 3, str(len(ls)))
    gaps = [(a.get_actor_location() - b.get_actor_location()).length() for i, a in enumerate(ls) for b in ls[i + 1:]]
    T.check("the logs lie apart (at least 80 cm between any two)", bool(gaps) and min(gaps) >= 80.0, "closest %.0f cm" % (min(gaps) if gaps else -1))


def s_other_walks_on():
    ls = [l for l in logs()]
    far = max(ls, key=lambda l: (l.get_actor_location() - S["tree"].get_actor_location()).length())
    S["target_log"] = far
    at = far.get_actor_location()
    place(OTHER, V(at.x, at.y, at.z + 60.0))


def c_other_took_it():
    got = wood(on_server(OTHER)) - S["wood_before"][OTHER]
    T.check("the prisoner who never chopped picks up a log (+1 wood)", got >= 1, "+%d" % got)


def c_stuck():
    """After the fall nobody was thrown up onto the stump or left inside it."""
    loc = S["tree"].get_actor_location()
    for k in CHOPPERS:
        p = on_server(k).get_actor_location()
        d = math.hypot(p.x - loc.x, p.y - loc.y)
        rise = p.z - S["z_before"][k]
        T.log("%s after the fall: %.0f cm from the trunk axis, %.0f cm higher than before" % (T.side(k), d, rise))
        T.check("%s: standing against the trunk, not thrown onto the stump when the tree falls" % T.side(k), abs(rise) < 20.0, "%+.0f cm" % rise)


def c_none_at_once():
    left = len(logs())
    T.check("nobody gets a log by touch in the moment it appears (first 0.3 s)", left == S["tree"].get_last_logs_dropped(),
            "%d of %d left" % (left, S["tree"].get_last_logs_dropped()))


def s_far_e():
    """[E] from far away does nothing (the server checks the reach)."""
    ls = logs()
    me = on_server(OTHER).get_actor_location()
    S["far_log"] = max(ls, key=lambda l: (l.get_actor_location() - me).length()) if ls else None
    if S["far_log"]:
        S["far_log_name"] = S["far_log"].get_name()
        T.log("[E] on a log %.0f cm away" % (S["far_log"].get_actor_location() - me).length())
        S["far_log"].interact(on_server(OTHER).get_controller())


def c_far_e():
    still = any(l.get_name() == S.get("far_log_name") for l in logs())
    T.check("[E] from out of reach does not take the log", still)
def c_frames():
    S["timing"] = False
    fr = S["frames"]
    worst = max(fr, key=lambda f: f[1]) if fr else (0, 0)
    spikes = [f for f in fr if f[1] > 0.1]
    T.log("frames timed: %d; worst %.0f ms at %.2f s (fall at %s); frames over 100 ms: %d" % (
        len(fr), worst[1] * 1000, worst[0], ("%.2f" % S["spawned_at"]) if "spawned_at" in S else "-", len(spikes)))
    T.check("no freeze while three chop and the tree falls (every frame under 250 ms)", bool(fr) and worst[1] < 0.25, "worst %.0f ms" % (worst[1] * 1000))
    for k in range(4):
        T.check("%s still runs (has its prisoner)" % T.side(k), T.pawn(k) is not None)


steps = [(4.0, s_setup), (1.5, s_check_start), (0.5, lambda: None)]
steps += [("until", 15.0, chopping, "the tree goes down")]
steps += [(0.0, c_fell), ("until", 6.0, lambda: "spawned_at" in S, "the tree is down and the logs spawned"),
          (0.0, c_logs_down), (0.3, c_none_at_once), (0.0, s_far_e), (0.1, c_far_e), (1.0, c_stuck), (1.0, c_frames),
          ] + ([] if ALL4 else [(0.5, s_other_walks_on), (1.5, c_other_took_it)])
T.run("g03_tree_3p", steps)

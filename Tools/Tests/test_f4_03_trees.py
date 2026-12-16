# F4-03 - Tree state is replicated, so a player who joins late sees felled trees as stumps; idle trees do not tick.
# Tree A is felled while both players are connected; tree B is felled while the client is away, then the client
# joins again (a real late join: disconnect + open). Tree C regrows (short delay) and its Tick goes off afterwards.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
ST = unreal.TreeState


def trees(k):
    return T.actors(k, unreal.ChoppableTree)


def copy(k, tree):
    for t in trees(k):
        if t.get_name() == tree.get_name():
            return t
    return None


def ticking(k):
    return [t for t in trees(k) if t.is_actor_tick_enabled()]


def chop(tree):
    """Server: hits the tree with the host's prisoner until it falls."""
    me = T.pawn(0)
    loc = tree.get_actor_location()
    d = loc - me.get_actor_location()
    d.z = 0.0
    d = d.normal()
    # F5-06: these hits come in one frame; the rhythm rule would call them rushed
    tree.set_editor_property("rhythm_min_gap", 0.0)
    for _ in range(tree.get_editor_property("max_health") + 2):
        tree.apply_axe_hit(me, loc + unreal.Vector(0, 0, 120.0), d)


def look(k, tree):
    t = copy(k, tree)
    if t is None:
        return None
    return {
        "state": t.get_editor_property("tree_state"),
        "tree_visible": t.tree_mesh.is_visible(),
        "stump_visible": t.stump_mesh.is_visible(),
        "trunk_collision": t.trunk_collider.get_collision_enabled(),
        "stump_collision": t.stump_mesh.get_collision_enabled(),
        "scale": t.tree_mesh.get_editor_property("relative_scale3d").z,
        "ticking": t.is_actor_tick_enabled(),
    }


def s_setup():
    me = T.pawn(0).get_actor_location()
    ts = sorted(trees(0), key=lambda t: (t.get_actor_location() - me).length())
    T.check("map has choppable trees", len(ts) >= 3, str(len(ts)))
    S["A"], S["B"], S["C"] = ts[0], ts[1], ts[2]
    S["C"].set_editor_property("respawn_delay_seconds", 3.0)
    T.log("trees: %d on the server, %d on the client" % (len(ts), len(trees(1))))
    for k in (0, 1):
        n = len(ticking(k))
        T.log("%s: %d of %d trees tick while idle" % (T.side(k), n, len(trees(k))))
        T.check("%s: idle trees do not tick" % T.side(k), n == 0, "%d ticking" % n)


def s_chop_a():
    chop(S["A"])


def check_falling():
    for k in (0, 1):
        l = look(k, S["A"])
        T.log("%s tree A while falling: %s" % (T.side(k), l))
        T.check("%s: tree A is falling and ticks" % T.side(k), l and l["state"] == ST.FALLING and l["ticking"], str(l))


def check_stump(name, k):
    l = look(k, S[name])
    T.log("%s tree %s: %s" % (T.side(k), name, l))
    ok = l and l["state"] == ST.STUMP and not l["tree_visible"] and l["stump_visible"] \
        and l["trunk_collision"] == unreal.CollisionEnabled.NO_COLLISION and l["stump_collision"] != unreal.CollisionEnabled.NO_COLLISION
    T.check("%s: tree %s is a stump (tree hidden, no trunk collision, stump solid)" % (T.side(k), name), ok, str(l))
    T.check("%s: stump of tree %s does not tick" % (T.side(k), name), l and not l["ticking"], str(l))


def s_chop_b():
    chop(S["B"])


def s_chop_c():
    chop(S["C"])


def check_late_join():
    T.check("client joined again", T.client_joined(1), "")
    T.log("after the late join the client has %d trees" % len(trees(1)))
    check_stump("A", 1)
    check_stump("B", 1)
    T.check("client: tree C (felled before it joined) is not standing", look(1, S["C"])["state"] != ST.STANDING, str(look(1, S["C"])))
    S["cap_eye"] = eye_near(S["B"])
    T.capture(1, S["cap_eye"], S["B"].get_actor_location() + unreal.Vector(0, 0, 40.0), "warmup")


def check_regrown():
    for k in (0, 1):
        l = look(k, S["C"])
        T.log("%s tree C after regrowth: %s" % (T.side(k), l))
        ok = l and l["state"] == ST.STANDING and l["tree_visible"] and not l["stump_visible"] and abs(l["scale"] - S["C"].tree_mesh.get_editor_property("relative_scale3d").z) < 0.01
        T.check("%s: tree C regrew to full size, trunk solid again" % T.side(k), ok and l["trunk_collision"] != unreal.CollisionEnabled.NO_COLLISION, str(l))
        n = len(ticking(k))
        T.check("%s: no tree ticks once all are idle" % T.side(k), n == 0, "%d ticking" % n)


def dump_ticks(tag):
    """The engine's own list of enabled tick functions, written to the log between two markers."""
    def go():
        T.log("DUMPTICKS BEGIN %s" % tag)
        unreal.SystemLibrary.execute_console_command(T.world(0), "dumpticks enabled")
        T.log("DUMPTICKS END %s" % tag)
    return go


def eye_near(tree):
    """A standing eye 4 m from the tree, on the side where the ground is open."""
    w = T.world(1)
    b = tree.get_actor_location()
    for yaw in range(0, 360, 30):
        r = unreal.MathLibrary.degrees_to_radians(yaw)
        x, y = b.x + 400.0 * unreal.MathLibrary.cos(r), b.y + 400.0 * unreal.MathLibrary.sin(r)
        h = unreal.SystemLibrary.line_trace_single(w, unreal.Vector(x, y, b.z + 600.0), unreal.Vector(x, y, b.z - 600.0),
                                                   unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        if h:
            t = h.to_tuple()
            if abs(t[4].z - b.z) < 120.0 and not (t[9] and t[9].get_class().get_name().startswith("ChoppableTree")):
                return unreal.Vector(x, y, t[4].z + 170.0)
    return b + unreal.Vector(-400.0, 0.0, 170.0)


def s_cam():
    a = S["B"].get_actor_location()
    unreal.RYTestLibrary.move_later(T.pawn(0), a + unreal.Vector(-450, 0, 150), 0.0)


steps = [(3.0, s_setup), (0.0, dump_ticks("idle")), (0.0, s_chop_a), (0.4, check_falling), (1.5, lambda: check_stump("A", 0)), (0.0, lambda: check_stump("A", 1)),
         (0.0, lambda: T.disconnect_client(1)), (2.0, s_chop_b), (0.3, s_chop_c), (2.0, lambda: check_stump("B", 0)),
         (0.0, lambda: T.reconnect_client(1)), ("until", 60.0, lambda: T.client_joined(1), "client joined again"),
         (2.0, check_late_join),
         (1.0, lambda: T.capture(1, S["cap_eye"], S["B"].get_actor_location() + unreal.Vector(0, 0, 40.0), "client_late_join_tree_B_stump")),
         (5.0, check_regrown), (0.0, dump_ticks("after regrowth"))]

T.run("f4_03_trees", steps)

# F4 phase exit test 1 - late join: while the client is away the server fells a tree, digs in the mine and picks
# corn in the field. The client then joins again (disconnect + open), walks to the field (corn stalks are only sent
# to players near them), and must see all three as the server does.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

# G-22: a thief mole (chance 20%) would open its task screen in the middle of this test: it waits for ever here
unreal.get_default_object(unreal.FarmMole).set_editor_property("ambush_seconds", 100000.0)

S = {}
ST = unreal.TreeState
V = unreal.Vector



def follow_corn_order(me):
    """F5-06: a picked cob only gives corn after its SOL/SAG click order (server side, in one frame)."""
    tools = me.get_tools_component()
    tools.set_editor_property("harvest_click_min_interval", 0.0)
    for b in list(tools.get_harvest_sequence()):
        tools.server_harvest_click(bool(b))

def same(k, actor, cls):
    for a in T.actors(k, cls):
        if a.get_name() == actor.get_name():
            return a
    return None


def near(k, actor, cls, tol=5.0):
    """Runtime-spawned actors (the corn stalks) have other names on the client: match by position."""
    p = actor.get_actor_location()
    best = sorted(T.actors(k, cls), key=lambda a: (a.get_actor_location() - p).length())
    return best[0] if best and (best[0].get_actor_location() - p).length() < tol else None


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    live = [a for a in found if a.get_controller() is not None]
    return (live or found or [None])[0]


def s_walk_to_field():
    # corn stalks use the default net cull distance: the late joiner sees them once it is near the field
    c = server_copy_of_client()
    T.check("server copy of the late joiner found", c is not None)
    c.set_actor_location(S["corn"][0].get_actor_location() + V(-200, 0, 90), False, True)
    T.log("late joiner moved next to the field")


def grid(k):
    g = T.actors(k, unreal.VoxelMineGrid)
    return g[0] if g else None


def s_setup():
    me = T.pawn(0).get_actor_location()
    trees = sorted(T.actors(0, unreal.ChoppableTree), key=lambda t: (t.get_actor_location() - me).length())
    T.check("map has choppable trees", len(trees) > 0, str(len(trees)))
    S["tree"] = trees[0]
    stalks = [s for s in T.actors(0, unreal.CornStalkHarvestActor) if s.get_editor_property("has_ripe_cob")]
    T.check("field has ripe corn", len(stalks) >= 2, str(len(stalks)))
    S["corn"] = stalks[:2]
    T.check("mine grid on both sides", grid(0) is not None and grid(1) is not None)
    S["ops0"] = grid(0).get_carve_op_count()
    S["corn_ripe_elsewhere"] = len(stalks) - 2
    T.log("tree %s, corn %s, mine ops %d" % (S["tree"].get_name(), [c.get_name() for c in S["corn"]], S["ops0"]))


def s_work_while_away():
    me = T.pawn(0)
    # fell the tree
    t = S["tree"]
    loc = t.get_actor_location()
    d = loc - me.get_actor_location()
    d.z = 0.0
    d = d.normal()
    # F5-06: these hits come in one frame; the rhythm rule would call them rushed
    t.set_editor_property("rhythm_min_gap", 0.0)
    for _ in range(t.get_editor_property("max_health") + 2):
        t.apply_axe_hit(me, loc + V(0, 0, 120.0), d)
    # dig the top of the shaft
    g = grid(0)
    for z in (-330, -420):
        for dx in (-40, 40):
            for dy in (-40, 40):
                g.debug_pickaxe_carve_at_local(me, V(dx, dy, z))
    S["ops1"] = g.get_carve_op_count()
    # pick corn: stand next to each stalk, then interact
    home = me.get_actor_location()
    for c in S["corn"]:
        me.set_actor_location(c.get_actor_location() + V(120, 0, 90), False, True)
        c.interact(T.pc(0))
        follow_corn_order(me)
    me.set_actor_location(home, False, True)
    T.log("server: tree %s, mine ops %d -> %d, corn ripe %s" % (t.get_editor_property("tree_state"), S["ops0"], S["ops1"],
                                                             [c.get_editor_property("has_ripe_cob") for c in S["corn"]]))
    T.check("server: tree felled", t.get_editor_property("tree_state") != ST.STANDING, str(t.get_editor_property("tree_state")))
    T.check("server: mine was dug while the client was away", S["ops1"] > S["ops0"], "%d -> %d" % (S["ops0"], S["ops1"]))
    T.check("server: both corn cobs picked", not any(c.get_editor_property("has_ripe_cob") for c in S["corn"]))


def check_late_join():
    T.check("client joined again", T.client_joined(1), "")
    t1 = same(1, S["tree"], unreal.ChoppableTree)
    st = t1.get_editor_property("tree_state") if t1 else None
    T.check("late joiner: tree is down (stump or falling), not standing", st in (ST.STUMP, ST.FALLING), str(st))
    T.check("late joiner: tree mesh hidden or falling", t1 is not None and (not t1.tree_mesh.is_visible() or st == ST.FALLING), "")
    T.check("late joiner: trunk has no collision", t1 is not None and (st == ST.FALLING or t1.trunk_collider.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION), "")
    g0, g1 = grid(0), grid(1)
    T.check("late joiner: mine density identical to the server (CRC)", g0.get_density_checksum() == g1.get_density_checksum(),
            "%d vs %d" % (g0.get_density_checksum(), g1.get_density_checksum()))
    T.check("late joiner: replayed every carve", g0.get_carve_op_count() == g1.get_carve_op_count(),
            "%d vs %d" % (g0.get_carve_op_count(), g1.get_carve_op_count()))
    T.check("late joiner: shaft top is dug", g1.get_density_at_local(V(0, 0, -380)) < 0, "%.2f" % g1.get_density_at_local(V(0, 0, -380)))
    for c in S["corn"]:
        c1 = near(1, c, unreal.CornStalkHarvestActor)
        ok = c1 is not None and not c1.get_editor_property("has_ripe_cob") and not c1.drooping_cob_mesh.is_visible()
        T.check("late joiner: corn %s picked (no ripe cob, cob hidden)" % c.get_name(), ok,
                "ripe=%s" % (c1.get_editor_property("has_ripe_cob") if c1 else None))
    ripe1 = len([a for a in T.actors(1, unreal.CornStalkHarvestActor) if a.get_editor_property("has_ripe_cob")])
    T.check("late joiner: the other ripe cobs are still ripe", ripe1 == S["corn_ripe_elsewhere"], "%d vs %d" % (ripe1, S["corn_ripe_elsewhere"]))


steps = [(3.0, s_setup), (0.0, lambda: T.disconnect_client(1)), (2.0, s_work_while_away), (1.0, lambda: T.reconnect_client(1)),
         ("until", 60.0, lambda: T.client_joined(1), "client joined again"), (2.0, s_walk_to_field), (4.0, check_late_join)]
T.run("f4_exit_latejoin", steps)

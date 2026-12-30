# Rocket Yard - G-341, G-342: the mole at the other end of the cob, the beehive on the tree. 2 player PIE (listen server + 1 client).
#   1) The host pulls while the mole breathes: he wins, holds the mole, slaps it twice and has back what it had stolen.
#   2) The client's prisoner does nothing: the mole runs off with the cob.
#   3) A tree with a hive: only blows on the sparkle, the hive comes down whole. The other machine shows it too.
#   4) Hard blows: the bees come out, sting, and give up when he is in the sea.
#   5) The hive is thrown between the client's prisoner and a guard: he is stung, then the guard runs.
# Run: Tools/Tests/run_pie_test.sh Tools/Tests/test_g341_mole_bees.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

L, V = unreal.RYTestLibrary, unreal.Vector
S = {"notes": []}


def spawn(k):
    return unreal.GameplayStatics.get_player_controller(T.world(0), k).get_controlled_pawn()


def valid(o):
    return o is not None and unreal.SystemLibrary.is_valid(o)


def first(k, cls):
    return next((a for a in T.actors(k, cls) if valid(a)), None)


def dist(a, b):
    return (a.get_actor_location() - b.get_actor_location()).length()


def ground(x, y):
    hit = unreal.SystemLibrary.line_trace_single(T.world(0), V(x, y, 3000), V(x, y, -500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, T.actors(0, unreal.CH_Prisoner), unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else 0.0


def put(k, x, y, look=None):
    p = spawn(k)
    p.set_actor_location(V(x, y, ground(x, y) + 95), False, True)
    if look:
        turn = unreal.MathLibrary.find_look_at_rotation(p.get_actor_location() + V(0, 0, 60), look)
        p.get_controller().set_control_rotation(turn)


# ---- the mole
def s_setup():
    for k in (0, 1):
        T.pawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    S["guards"] = {}
    for g in T.actors(0, unreal.AI_GuardPatrol):
        S["guards"][g] = g.get_actor_location()
        g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)
    unreal.CornStalkHarvestActor.force_mole_for_test(True, True)
    S["stalks"] = [s for s in T.actors(0, unreal.CornStalkHarvestActor) if s.get_editor_property("has_ripe_cob") and not s.get_editor_property("golden")] if False else \
                  [s for s in T.actors(0, unreal.CornStalkHarvestActor) if s.get_editor_property("has_ripe_cob")]


def grip(k):
    me = spawn(k)
    s = S["stalk"] = S["stalks"].pop(0 if k == 0 else 25)
    at = s.get_actor_location()
    put(1 - k, at.x - 95, at.y + 170, at + V(-95, 0, 60))  # the other one stands by: what is over 150 m away is not sent to him
    put(k, at.x - 95, at.y, at + V(0, 0, 90))
    S["held"] = s.grip_for_test(me, 0.8)
    T.log("grip by %d: %s" % (k, S["held"]))


def pull(dt=None):
    s = S["stalk"]
    if s.get_tug_for_test() in (1, 2):      # it breathes, or is about to heave
        s.tug_for_test(12.0)


def won():
    pull()
    return first(0, unreal.CaughtMole) is not None


def look_at_stalk(k, name):
    s, me = S["stalk"], S.get("puller", spawn(0))
    at = s.get_actor_location()
    T.capture(k, at + V(-40, 210, 130), at + V(-30, 0, 60), name)


def slap():
    m = first(0, unreal.CaughtMole)
    if m:
        L.call_later(m, "ApplySlapFromHolder %s" % spawn(0).get_path_name(), 0.0)


def own_view(name):
    me = spawn(0)
    T.shot(0, name)


def c_swam():
    me = spawn(0)
    T.log("he is at %s, mode %s" % (me.get_actor_location(), T.ename(me.get_component_by_class(unreal.CharacterMovementComponent).get_editor_property("movement_mode"))))


def c_flight():
    s = swarm()
    T.log("swarm %s, target %s, stings %s, victim at %s, hives %s" % (s and s.get_actor_location(), s and s.get_target(), s and s.get_stings(), S["victim"].get_actor_location(), [h.get_actor_location() for h in hives(0)]))


def c_mole_there():
    held = [m.get_attach_parent_actor() for m in T.actors(1, unreal.CaughtMole)]
    T.log("host %s, client %s" % (spawn(0).get_actor_location(), spawn(1).get_actor_location()))
    T.check("the client sees the mole in the host's hands", len(held) == 1, str(held))


def c_mole_gone():
    T.check("after two slaps the mole is out of his hands", first(0, unreal.CaughtMole) is None)
    T.check("the client has none left either", first(1, unreal.CaughtMole) is None)


# ---- the hive
def s_tree():
    unreal.CornStalkHarvestActor.force_mole_for_test(False, False)
    me = spawn(0)
    trees = [t for t in T.actors(0, unreal.ChoppableTree) if T.ename(t.get_editor_property("tree_state")).upper().endswith("STANDING")]
    T.log("%d trees, %d hives by themselves" % (len(trees), len(T.actors(0, unreal.BeeNest))))
    T.check("the client sees the hives (those within 150 m)", len(T.actors(1, unreal.BeeNest)) >= 0.6 * len(T.actors(0, unreal.BeeNest)), "%d / %d" % (len(T.actors(1, unreal.BeeNest)), len(T.actors(0, unreal.BeeNest))))
    S["trees"] = sorted(trees, key=lambda t: dist(t, trees[len(trees) // 2]))
    hung = [t for t in S["trees"][:12] if t.hang_nest_for_test(True)]
    T.check("a hive finds its place on every tree", len(hung) == 12, "%d of 12" % len(hung))
    S["trees"] = hung
    S["tree"] = hung[0]
    stand_before(hung[0])


def stand_before(tree):
    n, at = tree.get_nest(), tree.get_actor_location()
    d = n.get_actor_forward_vector()
    put(0, at.x + d.x * 130, at.y + d.y * 130, at + V(0, 0, 130))
    put(1, at.x + d.x * 330 - d.y * 200, at.y + d.y * 330 + d.x * 200, at + V(0, 0, 150))


def pics_nest(k, tag):
    for i, t in enumerate(S["trees"][:4 if k == 0 else 1]):
        n = t.get_nest() if k == 0 else None
        p = (n or S["tree"].get_nest()).get_actor_location()
        d, r = (n or S["tree"].get_nest()).get_actor_forward_vector(), (n or S["tree"].get_nest()).get_actor_right_vector()
        T.capture(k, p + d * 190 + r * 130 + V(0, 0, -20), p + V(0, 0, 15), "nest_%s_%d" % (tag, i))


def blow(spark):
    t, me = S["tree"], spawn(0)
    at, n = t.get_actor_location(), t.get_nest()
    d = me.get_actor_location() - at
    d.z = 0
    d = d.normal() if hasattr(d, "normal") else d
    d = V(d.x / max(1e-6, d.length()), d.y / max(1e-6, d.length()), 0)
    p = at + d * 30 + V(0, 0, 100)
    sp = t.get_editor_property("spark_at")
    if spark and (abs(sp.x) + abs(sp.y) + abs(sp.z)) > 0.01:
        p = unreal.MathLibrary.transform_location(t.get_actor_transform(), V(sp.x, sp.y, sp.z))
    t.apply_axe_hit(me, p, V(-d.x, -d.y, 0))


def careful():
    for i in range(14):
        if T.ename(S["tree"].get_editor_property("tree_state")).upper().endswith("STANDING"):
            blow(True)


def hives(k):
    return [o for o in T.actors(k, unreal.CaveOddity) if valid(o) and str(o.get_editor_property("row_name")) == "Wild_Beehive"] if False else \
           [o for o in T.actors(k, unreal.CaveOddity) if valid(o) and "Beehive" in "".join(c.static_mesh.get_name() for c in o.get_components_by_class(unreal.StaticMeshComponent) if c.static_mesh)]


def c_whole():
    T.check("careful blows: the hive came down whole", len(hives(0)) == 1, len(hives(0)))
    T.check("... on the client too", len(hives(1)) == 1, len(hives(1)))
    T.check("no bees are out", first(0, unreal.BeeSwarm) is None)
    if hives(0):
        p = hives(0)[0].get_actor_location()
        T.capture(0, p + V(150, 90, 70), p, "hive_on_ground")


def s_hard():
    S["tree"] = S["trees"][3]
    stand_before(S["tree"])


def hard():
    S["bees_at"] = spawn(0).get_actor_location()
    for i in range(4):
        blow(False)


def swarm(k=0):
    return first(k, unreal.BeeSwarm)


def pic_swarm(k, tag):
    s = swarm(k)
    if s:
        p = s.get_actor_location()
        T.capture(k, p + V(260, 160, 40), p + V(0, 0, -25), "swarm_%s" % tag)


def stung():
    s = swarm()
    return bool(s) and s.get_stings() >= 2


def s_sea():
    bees = swarm()
    me = bees.get_target() if bees and bees.get_target() else spawn(0)  # they may have gone over to the other one
    T.log("into the sea: %s" % me.get_name())
    best = None
    for x in range(-20000, 20001, 2000):
        for y in range(-20000, 20001, 2000):
            if unreal.SeaWaterLibrary.is_point_in_water(me, V(x, y, -60)) and ground(x, y) < -30 and (best is None or (x - me.get_actor_location().x) ** 2 + (y - me.get_actor_location().y) ** 2 < best[0]):
                best = ((x - me.get_actor_location().x) ** 2 + (y - me.get_actor_location().y) ** 2, x, y)
    T.log("sea at %s" % (best,))
    me.set_actor_location(V(best[1], best[2], -40), False, True)


def s_throw():
    h = hives(0)[0]
    S["hive"] = h
    p = h.get_actor_location()
    put(0, p.x - 100, p.y, p)


def s_pick():
    # a fresh one, right in his hands' reach
    me = spawn(0)
    a = me.get_actor_location() + me.get_actor_forward_vector() * 90
    S["hive"] = L.pop_find_for_test(T.world(0), "Wild_Beehive", a)


def s_take():
    h = S["hive"]
    me = spawn(0)
    turn = unreal.MathLibrary.find_look_at_rotation(me.get_actor_location() + V(0, 0, 60), h.get_actor_location())
    me.get_controller().set_control_rotation(turn)


def s_e():
    L.press_use_key(spawn(0).get_interaction_component())


def s_mates():
    """The client's prisoner before him, a guard a little further"""
    me = spawn(0)
    p, f = me.get_actor_location(), me.get_actor_forward_vector()
    put(1, p.x + f.x * 450, p.y + f.y * 450)
    S["guard"] = list(S["guards"])[0]
    S["victim"] = spawn(1)
    me.get_controller().set_control_rotation(unreal.Rotator(0, 8, unreal.MathLibrary.make_rot_from_x(f).yaw))


def s_do_throw():
    T.check("the hive is in his hands", any(dist(h, spawn(0)) < 150 for h in hives(0)), [round(dist(h, spawn(0))) for h in hives(0)])
    L.throw_for_test(spawn(0), 0.8)


def after_friend():
    s = swarm()
    return bool(s) and s.get_target() == S["victim"] and s.get_stings() >= 1


def s_guard():
    v = S["victim"].get_actor_location()
    S["guard"].set_actor_location(V(v.x + 60, v.y + 60, v.z + 10), False, True)


def guard_runs():
    s, g = swarm(), S["guard"]
    if s and not g.is_running_from_bees():
        g.set_actor_location(s.get_actor_location() + V(40, 0, -30), False, True)
    return g.is_running_from_bees()


steps = [
    (1.5, s_setup), (0.5, lambda: grip(0)),
    ("until", 6, lambda: S["stalk"].get_tug_for_test() > 0, "the mole hangs on"),
    (0.5, lambda: look_at_stalk(0, "tug_host")), (0.1, lambda: look_at_stalk(1, "tug_client")), (0.1, lambda: T.shot(0, "tug_own_view")),
    ("until", 20, won, "he pulls it out"),
    (1.2, lambda: T.shot(0, "mole_in_hands")), (0.1, c_mole_there), (0.1, lambda: T.capture(1, spawn(1).get_actor_location() + V(0, -50, 70), spawn(0).get_actor_location() + V(0, 0, 40), "mole_in_hands_client")),
    (0.6, slap), (1.6, slap), (3.0, c_mole_gone), (0.1, lambda: T.shot(0, "after_slaps")),
    (0.5, lambda: grip(1)), ("until", 6, lambda: S["stalk"].get_tug_for_test() > 0, "it hangs on at the client's cob"),
    ("until", 20, lambda: S["stalk"].get_tug_for_test() == 0, "who does nothing loses it"),
    (0.4, lambda: T.check("... and the cob is gone", not S["stalk"].get_editor_property("has_ripe_cob"))),
    (0.5, s_tree), (2.5, lambda: pics_nest(0, "host")), (0.3, lambda: pics_nest(1, "client")), (0.3, lambda: T.shot(0, "nest_own_view")),
    (0.5, careful), (4.0, c_whole),
    (0.5, s_hard), (1.0, hard),
    (0.5, lambda: T.check("hard blows bring them out", swarm() is not None)), (0.4, lambda: pic_swarm(0, "host_out")),
    ("until", 8, stung, "they sting him"), (0.1, lambda: pic_swarm(0, "host_at_him")), (0.1, lambda: pic_swarm(1, "client_at_him")), (0.1, lambda: T.shot(0, "stung_own_view")),
    (0.2, s_sea), (0.8, c_swam), ("until", 4, lambda: swarm() is None or swarm().is_leaving(), "in the sea they give up"),
    (3.0, lambda: T.check("the swarm is gone", swarm() is None and swarm(1) is None)),
    (0.2, lambda: stand_before(max(S["trees"][4:], key=lambda t: t.get_actor_location().z))), (1.5, s_pick), (1.5, s_take), (0.5, s_e), (1.0, lambda: T.shot(0, "hive_in_hands")), (0.2, s_mates), (0.6, s_do_throw), (2.5, c_flight),
    ("until", 9, after_friend, "the thrown hive's bees sting the other one"), (0.1, lambda: pic_swarm(1, "client_thrown")),
    (0.1, s_guard), ("until", 8, guard_runs, "they switch to the guard, he runs"), (0.8, lambda: pic_swarm(0, "guard_runs")),
    ("until", 16, lambda: swarm() is None, "it ends"),
]
T.run("g341_mole_bees", steps)

# F4-01 - Mine digs reach a player who joins late; the layer lock is the server's.
# 1) Both connected: the server digs the shaft and a side cell of layer 1 -> both density fields identical.
# 2) Locked layer: the server tries to dig into slice 2 (layer 1 not finished) -> nothing carved, on the client either.
# 3) Client away: the server digs another side cell and one more past it (a cave-in refill), and breaks cave wall blocks.
# 4) The client joins again (disconnect + open): same density CRC, same op count, same broken cave cells,
#    and its prisoner walks through the tunnel (client and server copy agree).
import os, sys, math, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {"drive": None}


def grid(k):
    gs = T.actors(k, unreal.VoxelMineGrid)
    return gs[0] if gs else None


def cave(k):
    gs = T.actors(k, unreal.CaveDiggableGrid)
    return gs[0] if gs else None


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    # The prisoner left behind by the earlier connection keeps the name; the live one has a controller
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    live = [a for a in found if a.get_controller() is not None]
    if len(found) > 1:
        T.log("server has %d prisoners named %s (%d with a controller)" % (len(found), name, len(live)))
    return (live or found or [None])[0]


def local_to_world(g, v):
    return g.get_actor_transform().transform_location(v)


def world_to_local(g, v):
    return g.get_actor_transform().inverse_transform_location(v)


def compare(tag):
    a, b = grid(0), grid(1)
    ca, cb = a.get_density_checksum(), b.get_density_checksum()
    oa, ob = a.get_carve_op_count(), b.get_carve_op_count()
    T.log("%s: server crc %d ops %d | client crc %d ops %d" % (tag, ca, oa, cb, ob))
    T.check("%s: client mine density identical to the server (CRC)" % tag, ca == cb, "%d vs %d" % (ca, cb))
    T.check("%s: client replayed every carve (%d)" % (tag, oa), oa == ob, "%d vs %d" % (oa, ob))


def dig(points):
    g = grid(0)
    for p in points:
        g.debug_pickaxe_carve_at_local(T.pawn(0), unreal.Vector(*p))


def shaft_cell(z_list):
    pts = []
    for z in z_list:
        for x, y in ((0, 0), (70, 70), (70, -70), (-70, 70), (-70, -70), (0, 95), (0, -95), (95, 0), (-95, 0)):
            pts.append((x, y, z))
    return pts


NEIGHBOURS = ((1, 0), (0, 1), (-1, 0), (0, -1))


def side_cell(dirx, diry, z_list=(-290, -370, -450)):
    """The layer 1 cell next to the shaft in direction (dirx, diry). Every point is hit twice, like a player
    clearing a cell (one hit only empties ~35 cm around its centre)."""
    pts = []
    for z in z_list:
        for along in (180, 240, 300, 360):
            for side in (-70, 0, 70):
                pts.append((dirx * along - diry * side, diry * along + dirx * side, z))
    return pts + pts


def s_setup():
    g0, g1 = grid(0), grid(1)
    T.check("map has the voxel mine on both sides", g0 is not None and g1 is not None, "")
    T.log("mine at %s, start hollow %s, layer 1 done %d/81" % (g0.get_actor_location(), g0.get_editor_property("start_empty_hollow"),
                                                            g0.count_completed_cells_in_layer(1)))
    S["base_ops"] = g0.get_carve_op_count()
    compare("start")
    c = cave(0)
    T.log("cave dig grid: %s" % (c.get_name() if c else None))


def s_dig_live():
    g = grid(0)
    free = [d for d in NEIGHBOURS if not g.is_cell_ore_at(1, 4 + d[0], 4 + d[1])]
    T.log("layer 1 cells next to the shaft without ore: %s" % (free,))
    T.check("two ore-free cells next to the shaft", len(free) >= 2, str(free))
    S["live_dir"], S["away_dir"] = free[0], free[1]
    dig(shaft_cell((-50, -130, -210)))
    dig(shaft_cell((-300, -390, -470)))
    dig(side_cell(*S["live_dir"]))


def check_live():
    compare("both connected")
    g0, g1 = grid(0), grid(1)
    for k, g in ((0, g0), (1, g1)):
        lx, ly = S["live_dir"]
        d1, d2 = g.get_density_at_local(unreal.Vector(0, 0, -390)), g.get_density_at_local(unreal.Vector(lx * 270, ly * 270, -390))
        st = g.get_cell_state_at(1, 4 + lx, 4 + ly)
        T.check("%s: shaft and side cell of layer 1 are dug (cell state %d)" % (T.side(k), st), d1 < 0 and d2 < 0 and st == 1, "%.2f %.2f" % (d1, d2))


def s_dig_locked():
    S["locked_before"] = grid(0).get_density_at_local(unreal.Vector(0, 0, -600))
    dig([(0, 0, -560), (0, 0, -600), (60, 0, -580), (0, 60, -580)])


def check_locked():
    for k in (0, 1):
        d = grid(k).get_density_at_local(unreal.Vector(0, 0, -600))
        T.log("%s: slice 2 density under the shaft %.2f (before %.2f)" % (T.side(k), d, S["locked_before"]))
        T.check("%s: locked slice 2 is not dug" % T.side(k), d > 0, "%.2f" % d)
    compare("after the locked dig")


def s_dig_away():
    ax, ay = S["away_dir"]
    dig(side_cell(ax, ay))
    S["ops_before_cavein"] = grid(0).get_carve_op_count()
    # A cell two away on the third side has nothing dug next to it -> cave-in refill
    cx, cy = [d for d in NEIGHBOURS if d not in (S["live_dir"], S["away_dir"])][0]
    S["cavein_cell"] = (4 + 2 * cx, 4 + 2 * cy)
    dig([(cx * 520 + dx, cy * 520 + dy, z) for z in (-330, -420) for dx in (-40, 40) for dy in (-40, 40)])
    T.log("ops while the client was away: %d (cave-in refill ops are in there)" % (grid(0).get_carve_op_count() - S["ops_before_cavein"]))
    c = cave(0)
    S["cave_broken"] = None
    if c:
        n = 0
        for ism in c.get_components_by_class(unreal.InstancedStaticMeshComponent):
            for i in range(min(ism.get_instance_count(), 400)):
                if n >= 4:
                    break
                r = ism.get_instance_transform(i, True)
                t = r[1] if isinstance(r, tuple) else r
                p = t.translation
                for _ in range(3):
                    c.handle_pickaxe_hit(T.pc(0), p + unreal.Vector(80, 0, 0), unreal.Vector(1, 0, 0))
                n += 1
        S["cave_broken"] = sorted(list(c.get_editor_property("broken_cell_indices")))
        T.log("cave cells broken on the server: %s" % S["cave_broken"])


def check_late_join():
    T.check("client joined again", T.client_joined(1), "")
    compare("after the late join")
    g1 = grid(1)
    lx, ly = S["live_dir"]
    ax, ay = S["away_dir"]
    for p, want in (((0, 0, -390), "dug"), ((lx * 270, ly * 270, -390), "dug"), ((ax * 270, ay * 270, -390), "dug"), ((0, 0, -600), "solid")):
        d = g1.get_density_at_local(unreal.Vector(*p))
        T.check("late joiner: %s at %s" % (want, p), (d < 0) == (want == "dug"), "%.2f" % d)
    if S.get("cave_broken") is not None:
        cb = sorted(list(cave(1).get_editor_property("broken_cell_indices")))
        T.check("late joiner: same broken cave wall cells", cb == S["cave_broken"] and len(cb) > 0, "%s vs %s" % (cb, S["cave_broken"]))


def walk_dir(g):
    ax, ay = S["away_dir"]
    return unreal.MathLibrary.transform_direction(g.get_actor_transform(), unreal.Vector(ax, ay, 0))


def s_place():
    """The client's prisoner stands in the cell dug while it was away, next to the shaft, facing away from it."""
    g = grid(0)
    me = T.pawn(1)
    T.log("client pawn %s, player %s, at %s" % (me.get_name(), me.player_state.get_player_name() if me.player_state else None, me.get_actor_location()))
    for a in T.actors(0, unreal.CH_Prisoner):
        T.log("  server prisoner %s player %s controller %s at %s" % (a.get_name(), a.player_state.get_player_name() if a.player_state else None,
              a.get_controller().get_name() if a.get_controller() else None, a.get_actor_location()))
    ax, ay = S["away_dir"]
    start = local_to_world(g, unreal.Vector(ax * 185, ay * 185, -400))
    # Both copies at once: the server owns the position, the client's own copy goes there too so its moves start there
    unreal.RYTestLibrary.move_later(server_copy_of_client(), start, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), start, 0.0)
    T.pc(1).set_control_rotation(unreal.MathLibrary.conv_vector_to_rotator(walk_dir(g)))


def s_walk():
    g = grid(1)
    S["walk_from"] = world_to_local(g, T.pawn(1).get_actor_location())
    S["drive"] = walk_dir(g)
    unreal.register_slate_post_tick_callback(per_tick)


def per_tick(dt):
    if S["drive"] is not None and T.pawn(1):
        T.pawn(1).add_movement_input(S["drive"], 1.0, True)
        S["t"] = S.get("t", 0.0) + dt
        if S["t"] > 0.4:
            S["t"] = 0.0
            p = T.pawn(1)
            cm = p.character_movement
            T.log("  drive: server copy %s" % world_to_local(grid(0), server_copy_of_client().get_actor_location()))
            T.log("  drive: pos %s vel %.0f mode %s tased %s input %s" % (world_to_local(grid(1), p.get_actor_location()), p.get_velocity().length(),
                  cm.movement_mode, p.get_editor_property("b_is_tased") if hasattr(p, "b_is_tased") else "?", p.get_pending_movement_input_vector()))


def probe(k, tag):
    w, g = T.world(k), grid(k)
    p = T.pawn(k) if k == 1 else server_copy_of_client()
    d = walk_dir(g)
    for dz in (-80, -40, 0, 40, 80):
        a = p.get_actor_location() + unreal.Vector(0, 0, dz)
        h = unreal.SystemLibrary.line_trace_single(w, a, a + d * 600.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [p], unreal.DrawDebugTrace.NONE, True)
        if h:
            t = h.to_tuple()
            T.log("  %s %s probe dz %d: hit %s / %s at %.0f cm" % (tag, T.side(k), dz, t[9].get_name() if t[9] else None, t[10].get_name() if t[10] else None, (t[4] - a).length()))
        else:
            T.log("  %s %s probe dz %d: free 600 cm" % (tag, T.side(k), dz))


def check_walk():
    probe(1, "after walk")
    probe(0, "after walk")
    S["drive"] = None
    g1, g0 = grid(1), grid(0)
    a = S["walk_from"]
    b = world_to_local(g1, T.pawn(1).get_actor_location())
    srv = world_to_local(g0, server_copy_of_client().get_actor_location())
    T.log("walk in the tunnel (local): from %s to %s; server copy at %s" % (a, b, srv))
    ax, ay = S["away_dir"]
    moved = (b.x - a.x) * ax + (b.y - a.y) * ay
    T.check("late joiner walks through the cell dug while it was away (>= 150 cm)", moved >= 150.0, "%.0f cm" % moved)
    T.check("late joiner stays in the tunnel (did not drop or pop up)", abs(b.z - a.z) < 60.0, "dz %.0f" % (b.z - a.z))
    T.check("server copy is where the client is (no correction fight)", (srv - b).length() < 60.0, "%.0f cm apart" % (srv - b).length())
    eye = T.pawn(1).get_actor_location() + unreal.Vector(0, 0, 60)
    T.capture(1, eye, local_to_world(g1, unreal.Vector(0, 0, -400)), "warmup", hide=[T.pawn(1)])


def s_shot():
    g1 = grid(1)
    eye = T.pawn(1).get_actor_location() + unreal.Vector(0, 0, 60)
    T.capture(1, eye, local_to_world(g1, unreal.Vector(0, 0, -400)), "client_late_join_tunnel", hide=[T.pawn(1)])


steps = [(3.0, s_setup), (0.0, s_dig_live), (1.5, check_live), (0.0, s_dig_locked), (1.0, check_locked),
         (0.0, lambda: T.disconnect_client(1)), (2.0, s_dig_away), (1.0, lambda: T.reconnect_client(1)),
         ("until", 60.0, lambda: T.client_joined(1), "client joined again"), (3.0, check_late_join),
         (0.0, s_place), (1.5, s_walk), (2.4, check_walk), (0.5, s_shot)]

T.run("f4_01_mine", steps)

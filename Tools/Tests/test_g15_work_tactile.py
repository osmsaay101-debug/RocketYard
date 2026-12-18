# G-15 - The work stations played with the hands in the world (2 players: host + client).
#   mine : a glowing vein spot sits on the ore, the same on both machines (replicated seed + index). The client swings
#          its real pickaxe at it: the server's swing trace lands on the spot -> a strong hit (2 of the ore's hits,
#          the spot moves, the strong-hit effect plays on both machines); a swing at bare rock is a normal hit (1).
#   wood : (see below)
#   smelt: (see below)
#   fish : (see below)
# WORK_PARTS=mine,wood,smelt,fish picks the parts (default: all).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
S = {}
PARTS = [p.strip() for p in os.environ.get("WORK_PARTS", "mine,wood,smelt,fish").split(",") if p.strip()]


def srv_copy():
    me = T.pawn(1)
    name = me.player_state.get_player_name()
    return [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name][0]


def cam_loc(k):
    for c in T.pawn(k).get_components_by_class(unreal.CameraComponent):
        if c.get_name() == "FirstPersonCamera":
            return c.get_world_location()
    return T.pawn(k).get_actor_location() + V(0, 0, 64)


def aim(k, p):
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(cam_loc(k), p))


def ground(x, y, z):
    hit = unreal.SystemLibrary.line_trace_single(T.world(0), V(x, y, z + 400), V(x, y, z - 1500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [T.pawn(0), srv_copy()], unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4] if hit else V(x, y, z - 90)


def mirror(k, server_actor, cls):
    """The copy of a server actor in world k (same name)."""
    n = server_actor.get_name()
    for a in T.actors(k, cls):
        if a.get_name() == n:
            return a
    return None


def tools(k):
    return T.pawn(k).get_tools_component()


def swing_client():
    swing(1)


def swing(k):
    unreal.RYTestLibrary.press_primary_use_later(T.pawn(k), True)
    unreal.RYTestLibrary.press_primary_use_later(T.pawn(k), False)


def dist(a, b):
    return (a - b).length()


def move_client(p):
    unreal.RYTestLibrary.move_later(srv_copy(), p, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), p, 0.0)


# ============================================================================ the open field
def blocked(a, b):
    hit = unreal.SystemLibrary.line_trace_single(T.world(0), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [T.pawn(0), srv_copy()], unreal.DrawDebugTrace.NONE, True)
    return hit is not None


def s_field():
    """An open, flat spot 5 m off a standing tree (no walls, the tree in reach for the wood part)."""
    trees = [t for t in T.actors(0, unreal.ChoppableTree) if t.get_editor_property("tree_state") == unreal.TreeState.STANDING]
    import math
    for t in trees:
        b = t.get_actor_location()
        for i in range(12):
            a = math.radians(30 * i)
            d = V(math.cos(a), math.sin(a), 0)
            p = b + d * 520.0
            g = ground(p.x, p.y, b.z + 200)
            if abs(g.z - b.z) > 60 or unreal.SeaWaterLibrary.is_point_in_water(T.world(0), g + V(0, 0, 5)):
                continue
            eye = g + V(0, 0, 120)
            ok = not blocked(b + V(0, 0, 120) + d * 60, eye)
            for j in range(8):
                e = math.radians(45 * j)
                ok = ok and not blocked(eye, eye + V(math.cos(e), math.sin(e), 0) * 330.0)
            if ok:
                S["tree"], S["field"], S["field_dir"] = t, g, d
                T.log("open field at %s, %.0f deg off tree %s" % (g, 30 * i, t.get_name()))
                move_client(g + V(0, 0, 95))
                unreal.RYTestLibrary.move_later(T.pawn(0), g + d * 260.0 + V(0, 0, 95), 0.0)
                return
    T.check("found an open field next to a tree", False)


# ============================================================================ mine
def m_setup():
    g0 = S.get("field") or srv_copy().get_actor_location()
    d = S.get("field_dir") or V(1, 0, 0)
    side = V(-d.y, d.x, 0)
    p = g0 + side * 185.0
    g = ground(p.x, p.y, p.z + 100)
    S["ore"] = unreal.RYTestLibrary.spawn_actor_for_test(T.world(0), unreal.MineOreNode, g, unreal.Rotator(0, 0, 0))
    T.check("mine: an ore rock spawned in front of the client", S["ore"] is not None)
    unreal.RYTestLibrary.call_later(tools(1), "Server_EquipToolSlot 1", 0.0)


def m_pick_mode():
    if tools(1).get_editor_property("pick_axe_in_axe_mode"):
        unreal.RYTestLibrary.call_later(tools(1), "Server_FlipPickAxeMode", 0.0)


def m_same_spot():
    o = S["ore"]
    oc = mirror(1, o, unreal.MineOreNode)
    S["ore_c"] = oc
    ok = oc is not None
    d = dist(o.get_vein_spot_world(), oc.get_vein_spot_world()) if ok else -1
    T.check("mine: the client's copy has the same vein seed and spot (seed %s / %s, spot %.1f cm apart)" % (
        o.get_editor_property("vein_seed"), oc.get_editor_property("vein_seed") if ok else None, d),
            ok and o.get_editor_property("vein_seed") == oc.get_editor_property("vein_seed") and o.get_editor_property("vein_seed") != 0 and d < 3.0)
    marks = [m for m in oc.get_components_by_class(unreal.StaticMeshComponent) if m.get_name().startswith("VeinMark") and m.is_visible()] if ok else []
    T.check("mine: the client draws the glowing vein marks on the rock (%d)" % len(marks), len(marks) >= 1)
    T.check("mine: the client holds the pickaxe, pick side forward (slot %d, axe mode %s)" % (
        tools(1).get_editor_property("equipped_tool_slot"), tools(1).get_editor_property("pick_axe_in_axe_mode")),
            tools(1).get_editor_property("equipped_tool_slot") == 1 and not tools(1).get_editor_property("pick_axe_in_axe_mode"))


def m_go_spot():
    o = S["ore"]
    n = o.get_vein_spot_normal()
    n.z = 0
    if n.length() < 0.2:
        n = srv_copy().get_actor_location() - o.get_actor_location()
        n.z = 0
    n = n.normal()
    p = o.get_actor_location() + n * 175.0
    g = ground(p.x, p.y, p.z + 100)
    move_client(V(g.x, g.y, g.z + 95))


def trace_on(k, start, end, actor):
    hit = unreal.SystemLibrary.line_trace_single(T.world(k), start, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [T.pawn(k)], unreal.DrawDebugTrace.NONE, True)
    if not hit:
        return None
    t = hit.to_tuple()
    return t[5] if t[9] == actor else None


def m_aim_spot():
    S["hits0"] = S["ore"].get_editor_property("current_hits")
    S["spot0"] = S["ore"].get_editor_property("vein_spot_index")
    aim(1, S["ore_c"].get_vein_spot_world())


def close_eye(spot, n, back=75.0, up=22.0):
    h = V(n.x, n.y, 0)
    h = h.normal() if h.length() > 0.1 else V(1, 0, 0)
    return spot + h * back + V(0, 0, up)


def m_shot_spot():
    oc = S["ore_c"]
    S["eye"] = close_eye(oc.get_vein_spot_world(), oc.get_vein_spot_normal())
    T.capture(1, S["eye"], oc.get_vein_spot_world(), "mine_vein_spot_client", hide=[T.pawn(1)])


def m_shot_hit():
    T.capture(1, S["eye"], S["ore_c"].get_actor_location() + V(0, 0, 30), "mine_strong_hit_client", hide=[T.pawn(1)])
    T.shot(0, "mine_strong_hit_host_window")


def m_swing():
    cam = cam_loc(1)
    fwd = T.pc(1).get_control_rotation().get_forward_vector()
    hit = unreal.SystemLibrary.line_trace_single(T.world(1), cam, cam + fwd * 400.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [T.pawn(1)], unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    T.log("client swings from %s: its view ray hits %s at %s (spot %s)" % (cam, t[9].get_name() if t and t[9] else None, t[5] if t else None, S["ore_c"].get_vein_spot_world()))
    swing(1)


def m_strong():
    o = S["ore"]
    T.check("mine: the client's swing on the vein spot is a strong hit (server: strong %d, normal %d, hits %d -> %d)" % (
        o.get_editor_property("server_strong_hits"), o.get_editor_property("server_normal_hits"), S["hits0"], o.get_editor_property("current_hits")),
            o.get_editor_property("server_strong_hits") == 1 and o.get_editor_property("current_hits") == S["hits0"] - 2)
    T.check("mine: the vein spot moved after the strong hit (index %d -> %d)" % (S["spot0"], o.get_editor_property("vein_spot_index")),
            o.get_editor_property("vein_spot_index") == S["spot0"] + 1)


def m_strong_fx():
    oc = S["ore_c"]
    T.check("mine: the strong-hit effect played on the client (%d) and on the host (%d)" % (
        oc.get_editor_property("local_strong_fx"), S["ore"].get_editor_property("local_strong_fx")),
            oc.get_editor_property("local_strong_fx") >= 1 and S["ore"].get_editor_property("local_strong_fx") >= 1)
    T.check("mine: the client sees the new spot where the server has it (%.1f cm)" % dist(oc.get_vein_spot_world(), S["ore"].get_vein_spot_world()),
            dist(oc.get_vein_spot_world(), S["ore"].get_vein_spot_world()) < 3.0)


def m_aim_bare():
    o = S["ore"]
    S["hits1"] = o.get_editor_property("current_hits")
    # a point of the rock the client sees, as far as possible from the lit spot
    spot = S["ore_c"].get_vein_spot_world()
    center = S["ore_c"].get_actor_location()
    cam = cam_loc(1)
    best, best_d = None, -1.0
    for dx in (-40, -20, 0, 20, 40):
        for dz in (5, 20, 35, 50):
            side = unreal.MathLibrary.get_right_vector(unreal.MathLibrary.find_look_at_rotation(cam, center))
            tgt = center + side * dx + V(0, 0, dz)
            p = trace_on(1, cam, cam + (tgt - cam) * 1.5, S["ore_c"])
            if p is not None and dist(p, spot) > best_d:
                best, best_d = p, dist(p, spot)
    T.log("mine: bare rock aim %.0f cm from the spot" % best_d)
    S["bare"] = best or center
    aim(1, S["bare"])


def m_normal():
    o = S["ore"]
    T.check("mine: a swing at bare rock is a normal hit (server: strong %d, normal %d, hits %d -> %d)" % (
        o.get_editor_property("server_strong_hits"), o.get_editor_property("server_normal_hits"), S["hits1"], o.get_editor_property("current_hits")),
            o.get_editor_property("server_normal_hits") == 1 and o.get_editor_property("current_hits") == S["hits1"] - 1)


def m_host_finish():
    # the host breaks it with strong hits straight on the server (its hit point is the lit spot each time)
    o = S["ore"]
    for _ in range(6):
        if o.get_editor_property("is_depleted"):
            break
        o.apply_pickaxe_hit(T.pawn(0), o.get_vein_spot_world())
    T.check("mine: strong hits break the ore sooner (depleted %s, strong %d, normal %d of %d)" % (
        o.get_editor_property("is_depleted"), o.get_editor_property("server_strong_hits"), o.get_editor_property("server_normal_hits"), o.get_editor_property("max_hits")),
            o.get_editor_property("is_depleted") and o.get_editor_property("server_strong_hits") + o.get_editor_property("server_normal_hits") < o.get_editor_property("max_hits"))


def m_cleanup():
    unreal.RYTestLibrary.call_later(tools(1), "Server_EquipToolSlot 0", 0.0)


MINE = [(1.0, m_setup), (0.6, m_pick_mode), (1.2, m_same_spot), (0.0, m_go_spot), (1.0, m_aim_spot), (0.6, m_shot_spot), (0.3, m_swing), (0.42, m_shot_hit),
        (0.6, m_strong), (0.4, m_strong_fx), (0.6, m_aim_bare), (0.6, m_swing), (1.0, m_normal), (0.2, m_host_finish), (0.3, m_cleanup)]



# ============================================================================ wood
def w_setup():
    t = S["tree"]
    S["tree_c"] = mirror(1, t, unreal.ChoppableTree)
    b = t.get_actor_location()
    d = S["field_dir"]
    p = b + d * 105.0
    g = ground(p.x, p.y, b.z + 150)
    move_client(V(g.x, g.y, g.z + 95))
    unreal.RYTestLibrary.call_later(tools(1), "Server_EquipToolSlot 1", 0.0)
    if not tools(1).get_editor_property("pick_axe_in_axe_mode"):
        unreal.RYTestLibrary.call_later(tools(1), "Server_FlipPickAxeMode", 0.4)
    T.check("wood: the client's copy of the tree (%s)" % t.get_name(), S["tree_c"] is not None)


def w_aim():
    t = S["tree"]
    S["hp0"] = t.get_editor_property("current_health")
    d = S["field_dir"]
    aim(1, t.get_actor_location() + d * 20.0 + V(0, 0, 95))


def w_first():
    t, tc = S["tree"], S["tree_c"]
    T.check("wood: the client's axe chop counted on the server (health %d -> %d, axe mode %s)" % (
        S["hp0"], t.get_editor_property("current_health"), tools(1).get_editor_property("pick_axe_in_axe_mode")),
            t.get_editor_property("current_health") < S["hp0"])
    T.check("wood: the notch is set where the axe bit (server height %.0f, yaw %.0f; client %.0f, %.0f)" % (
        t.get_editor_property("notch_height"), t.get_editor_property("notch_yaw"), tc.get_editor_property("notch_height"), tc.get_editor_property("notch_yaw")),
            55.0 <= t.get_editor_property("notch_height") <= 130.0 and abs(t.get_editor_property("notch_height") - tc.get_editor_property("notch_height")) < 0.5
            and abs(t.get_editor_property("notch_yaw") - tc.get_editor_property("notch_yaw")) < 0.5)
    parts = [m for m in tc.get_components_by_class(unreal.StaticMeshComponent) if m.get_name().startswith("NotchPart") and m.is_visible()]
    S["depth1"] = tc.get_editor_property("local_notch_drawn_depth_cm")
    T.check("wood: the client draws the notch on the trunk (%d parts, %.1f cm deep)" % (len(parts), S["depth1"]), len(parts) >= 1 and S["depth1"] > 0.0)
    T.check("wood: wood chips flew on the client (%d) and on the host (%d)" % (tc.get_editor_property("local_chip_bursts"), t.get_editor_property("local_chip_bursts")),
            tc.get_editor_property("local_chip_bursts") >= 1 and t.get_editor_property("local_chip_bursts") >= 1)


def w_deeper():
    t, tc = S["tree"], S["tree_c"]
    d2 = tc.get_editor_property("local_notch_drawn_depth_cm")
    T.check("wood: the second chop cut the notch deeper on the client (%.1f -> %.1f cm, health %d)" % (S["depth1"], d2, t.get_editor_property("current_health")),
            d2 > S["depth1"] + 0.5)


def w_shot_notch():
    t = S["tree_c"]
    h = t.get_editor_property("notch_height")
    import math
    a = math.radians(t.get_editor_property("notch_yaw"))
    n = unreal.MathLibrary.transform_direction(t.get_actor_transform(), V(math.cos(a), math.sin(a), 0))
    at = t.get_actor_location() + V(0, 0, h) + n * 25.0
    parts = [m for m in t.get_components_by_class(unreal.StaticMeshComponent) if m.get_name().startswith("NotchPart") and m.is_visible()]
    if parts:
        mid = parts[1] if len(parts) > 1 else parts[0]
        at = mid.get_world_location()
        n = mid.get_forward_vector()
    # a lamp for the picture only (the trunk is often in its own shadow at this time of day)
    lamp = unreal.RYTestLibrary.spawn_actor_for_test(T.pawn(1), unreal.PointLight, at + n * 90.0 + V(0, 0, 40), unreal.Rotator(0, 0, 0))
    if lamp:
        lamp.point_light_component.set_intensity(6000.0)
        lamp.point_light_component.set_attenuation_radius(500.0)
    T.capture(1, cam_loc(1) + V(0, 0, -20), at, "wood_notch_client", hide=[T.pawn(1)])
    side = V(-n.y, n.x, 0)
    T.capture(1, at + n * 70.0 + side * 45.0 + V(0, 0, 20), at, "wood_notch_client_side", hide=[T.pawn(1)])


def w_fell():
    t = S["tree"]
    t.set_editor_property("rhythm_min_gap", 0.0)
    d = S["field_dir"]
    for _ in range(20):
        if t.get_editor_property("tree_state") != unreal.TreeState.STANDING:
            break
        t.apply_axe_hit(T.pawn(0), t.get_actor_location() + d * 30.0 + V(0, 0, 100), V(-d.y, d.x, 0))
    T.check("wood: the felling blow -> the tree falls (state %s)" % t.get_editor_property("tree_state"), t.get_editor_property("tree_state") == unreal.TreeState.FALLING)


def w_shot_fall():
    t = S["tree_c"]
    d = S["field_dir"]
    side = V(-d.y, d.x, 0)
    eye = t.get_actor_location() + d * 900.0 - side * 500.0 + V(0, 0, 260)
    T.capture(1, eye, t.get_actor_location() + side * 250.0 + V(0, 0, 200), "wood_tree_falling_client", hide=[T.pawn(1)])


def w_landed():
    t, tc = S["tree"], S["tree_c"]
    T.check("wood: the crown hit the ground: the thud and dust played on the client (%d) and the host (%d), state %s" % (
        tc.get_editor_property("local_fall_thuds"), t.get_editor_property("local_fall_thuds"), tc.get_editor_property("tree_state")),
            tc.get_editor_property("local_fall_thuds") >= 1 and t.get_editor_property("local_fall_thuds") >= 1)
    parts = [m for m in tc.get_components_by_class(unreal.StaticMeshComponent) if m.get_name().startswith("NotchPart") and m.is_visible()]
    T.check("wood: the notch is gone with the trunk (%d parts shown)" % len(parts), len(parts) == 0)
    t.set_editor_property("rhythm_min_gap", 0.6)


WOOD = [(0.5, w_setup), (1.2, w_aim), (0.6, swing_client), (1.0, w_first), (0.0, w_aim), (0.2, swing_client), (1.0, w_deeper),
        (0.2, w_shot_notch), (0.3, w_fell), (0.75, w_shot_fall), (1.6, w_landed), (0.3, m_cleanup)]


steps = [(3.0, lambda: T.log("parts: %s" % PARTS)), (0.0, s_field)]
if "mine" in PARTS:
    steps += MINE
if "wood" in PARTS:
    steps += WOOD
T.run("g15_work_tactile", steps)

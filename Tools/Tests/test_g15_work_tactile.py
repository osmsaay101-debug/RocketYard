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
    seed = int(os.environ.get("MINE_SEED", "0") or 0)
    if seed > 0 and S["ore"]:
        S["ore"].debug_set_vein_seed(seed)   # replay a seed seen in an earlier run
        T.log("mine: vein seed forced to %d" % seed)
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
    """Stand where the client's eye really sees the lit spot on the drawn rock. A spot on the rock's top seen from a
    fixed 175 cm away can hide behind the rock's own bulge (the view meets the rock 40 cm short of it), so walk round
    the rock and come closer until the spot is in plain view, as a player would."""
    import math
    o = S["ore"]
    spot = o.get_vein_spot_world()
    sn = o.get_vein_spot_normal()
    base = o.get_actor_location()
    n = V(sn.x, sn.y, 0)
    if n.length() < 0.2:
        n = srv_copy().get_actor_location() - base
        n.z = 0
    n = n.normal()
    eye_up = cam_loc(1) - T.pawn(1).get_actor_location()
    a0 = math.atan2(n.y, n.x)
    best = None
    for r in (175.0, 150.0, 125.0, 200.0, 105.0):
        for k in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6):
            a = a0 + math.radians(30.0 * k)
            p = base + V(math.cos(a), math.sin(a), 0) * r
            g = ground(p.x, p.y, p.z + 100)
            if g.z - base.z > 30.0:
                continue   # that is the rock itself, not the ground beside it
            stand = V(g.x, g.y, g.z + 95)
            eye = stand + eye_up
            hit = unreal.SystemLibrary.line_trace_single(T.world(0), eye, spot + (spot - eye).normal() * 30.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                         True, [T.pawn(0), srv_copy()], unreal.DrawDebugTrace.NONE, True)
            tt = hit.to_tuple() if hit else None
            if tt and tt[9] == o and dist(tt[5], spot) < 5.0:
                best = (stand, r, 30 * k)
                break
        if best:
            break
    if best:
        T.log("mine: the spot is in plain view %.0f cm from the rock, %d deg round from its normal" % (best[1], best[2]))
        move_client(best[0])
    else:
        T.log("mine: no stand sees the spot on the drawn rock")
        p = base + n * 175.0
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
    oc = S["ore_c"]
    sp, sn = oc.get_vein_spot_world(), oc.get_vein_spot_normal()
    if t and t[5] is not None:
        dd = t[5] - sp
        dep = dd.dot(sn)
        lat = (dd - sn * dep).length()
        T.log("mine: ore at %s, spot normal %s; the view hit is %.1f cm across the face and %.1f cm deep from the spot (strong: <= %.0f across, <= 30 deep)" % (
            oc.get_actor_location(), sn, lat, dep, oc.get_editor_property("vein_hit_radius")))
        hc = unreal.SystemLibrary.line_trace_single(T.world(1), cam, cam + fwd * 400.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                    True, [T.pawn(1)], unreal.DrawDebugTrace.NONE, True)
        if hc and hc.to_tuple()[5] is not None:
            dc = hc.to_tuple()[5] - sp
            T.log("mine: on the drawn rock (complex trace) the same view meets it %.1f cm across the face from the spot" % (dc - sn * dc.dot(sn)).length())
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


# ============================================================================ smelt: the bellows and the heat
SMELT_SEC = 4.0


def sm_come():
    """The client walks into the furnace room first (the cave wakes its props then; the bellows may move off a crate)."""
    found = T.actors(0, unreal.SmeltingFurnace)
    if found:
        f = found[0]
        p = f.get_actor_location() + f.get_actor_forward_vector() * 220.0
        move_client(V(p.x, p.y, p.z + 95.0))


def sm_setup():
    found = T.actors(0, unreal.SmeltingFurnace)
    T.check("smelt: the map has a smelting furnace", bool(found), "%d" % len(found))
    if not found:
        return
    f = found[0]
    S["f"] = f
    S["fc"] = mirror(1, f, unreal.SmeltingFurnace)
    b = f.get_bellows()
    S["b"] = b
    S["bc"] = S["fc"].get_bellows() if S["fc"] else None
    T.check("smelt: the furnace put a bellows beside it, seen on the client too (%s / %s)" % (b.get_name() if b else None, S["bc"].get_name() if S["bc"] else None),
            b is not None and S["bc"] is not None and dist(b.get_actor_location(), f.get_actor_location()) < 400)
    if not b:
        return
    S["smelt_sec"] = f.get_editor_property("smelt_duration_sec")
    f.set_editor_property("smelt_duration_sec", SMELT_SEC)
    unreal.RYTestLibrary.call_later(f, "Debug_QueueOre 1", 0.0)
    S["light0"] = S["fc"].get_fire_light_intensity()
    T.log("furnace %s at %s, bellows at %s yaw %.0f, heat %.2f, light %.0f" % (f.get_name(), f.get_actor_location(), b.get_actor_location(),
          b.get_actor_rotation().yaw, f.get_editor_property("heat"), S["light0"]))
    back = b.get_actor_location() - b.get_actor_forward_vector() * 115.0
    move_client(V(back.x, back.y, b.get_actor_location().z + 95.0))


def sm_part(actor, name):
    for m in actor.get_components_by_class(unreal.StaticMeshComponent):
        if m.get_name() == name:
            return m
    return None


def sm_aim():
    if S.get("bc"):
        aim(1, sm_part(S["bc"], "TopBoard").get_world_location())


def sm_open():
    if S.get("b"):
        sc = srv_copy()
        c0 = [c for c in sc.get_components_by_class(unreal.CameraComponent) if c.get_name() == "FirstPersonCamera"][0].get_world_location()
        d = sc.get_controller().get_control_rotation().get_forward_vector() if sc.get_controller() else V(1, 0, 0)
        hit = unreal.SystemLibrary.line_trace_single(T.world(0), c0, c0 + d * 300.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [sc], unreal.DrawDebugTrace.NONE, True)
        if hit and hit.to_tuple()[9]:
            ha = hit.to_tuple()[9]
            o, e = ha.get_actor_bounds(False)
            sm = ha.get_component_by_class(unreal.StaticMeshComponent)
            T.log("blocker %s mesh %s bounds %s ext %s" % (ha.get_name(), sm.static_mesh.get_name() if sm and sm.static_mesh else None, o, e))
        T.log("server view of the client: cam %s dir %s hits %s at %s (top board %s); client pawn at %s, server copy at %s" % (c0, d, hit.to_tuple()[9].get_name() if hit and hit.to_tuple()[9] else None, hit.to_tuple()[5] if hit else None, sm_part(S["b"], "TopBoard").get_world_location(), T.pawn(1).get_actor_location(), sc.get_actor_location()))
        unreal.RYTestLibrary.call_later(T.pawn(1).get_interaction_component(), "Server_TryInteract", 0.0)


def sm_session():
    b, bc = S.get("b"), S.get("bc")
    if not b:
        return
    tc = T.pawn(1).get_tactile_component()
    T.check("smelt: [E] at the bellows starts the client's tactile session there (server pumper %s, client station %s)" %
            (b.get_editor_property("pumper").get_name() if b.get_editor_property("pumper") else None,
             tc.get_active_station().get_name() if tc.get_active_station() else None),
            b.get_editor_property("pumper") == srv_copy() and tc.get_active_station() == bc)
    S["heat0"] = S["f"].get_editor_property("heat")


def sm_hold():
    unreal.RYTestLibrary.call_later(T.pawn(1).get_tactile_component(), "Debug_LocalInput 0", 0.0)


def sm_release():
    unreal.RYTestLibrary.call_later(T.pawn(1).get_tactile_component(), "Debug_LocalInput 1", 0.0)


def sm_pumping():
    f, fc, b = S.get("f"), S.get("fc"), S.get("b")
    if not f:
        return
    h, hc = f.get_editor_property("heat"), fc.get_editor_property("heat")
    T.check("smelt: holding the button pumps the bellows on the server (pumping %s, %.1f s pumped)" % (b.get_editor_property("pumping"), b.get_editor_property("server_pump_seconds")),
            b.get_editor_property("pumping") and b.get_editor_property("server_pump_seconds") > 0.8)
    T.check("smelt: the heat rose while pumping (%.2f -> %.2f), the client sees the same heat (%.2f)" % (S["heat0"], h, hc),
            h > S["heat0"] + 0.2 and abs(h - hc) < 0.08)
    T.check("smelt: in the heat band the ore melts (zone %d, progress %.2f)" % (f.get_heat_zone(), f.get_editor_property("smelt_progress")),
            f.get_heat_zone() == 1 and f.get_editor_property("smelt_progress") > 0.0)
    T.check("smelt: the bellows pumps on both screens (strokes heard: client %d, host %d)" % (S["bc"].get_editor_property("local_pump_strokes"), b.get_editor_property("local_pump_strokes")),
            S["bc"].get_editor_property("local_pump_strokes") >= 1 and b.get_editor_property("local_pump_strokes") >= 1)
    T.check("smelt: the fire light follows the heat on the client (%.0f -> %.0f lm)" % (S["light0"], fc.get_fire_light_intensity()),
            fc.get_fire_light_intensity() > S["light0"] * 1.8)


def sm_shot_pump():
    bc = S.get("bc")
    if not bc:
        return
    T.capture(1, cam_loc(1), sm_part(bc, "TopBoard").get_world_location() + bc.get_actor_forward_vector() * 60.0, "smelt_bellows_client", hide=[T.pawn(1)])
    b = S["b"]
    side = V(-b.get_actor_forward_vector().y, b.get_actor_forward_vector().x, 0)
    eye = b.get_actor_location() + side * 230.0 - b.get_actor_forward_vector() * 60.0 + V(0, 0, 150)
    T.capture(0, eye, b.get_actor_location() + b.get_actor_forward_vector() * 80.0 + V(0, 0, 60), "smelt_bellows_host_view")


def sm_overheat_a():
    f = S.get("f")
    if f:
        S["p_hot"] = f.get_editor_property("smelt_progress")
        S["ov0"] = (S["fc"].get_editor_property("local_overheat_fx"), f.get_editor_property("local_overheat_fx"))


def sm_overheat_b():
    f, fc = S.get("f"), S.get("fc")
    if not f:
        return
    p = f.get_editor_property("smelt_progress")
    T.check("smelt: pumping on makes it too hot (heat %.2f, zone %d) and the smelt stalls (%.3f -> %.3f)" % (f.get_editor_property("heat"), f.get_heat_zone(), S["p_hot"], p),
            f.get_heat_zone() == 2 and abs(p - S["p_hot"]) < 0.005)
    T.check("smelt: too hot throws sparks/smoke on both machines (client %d, host %d)" % (fc.get_editor_property("local_overheat_fx"), f.get_editor_property("local_overheat_fx")),
            fc.get_editor_property("local_overheat_fx") >= 2 and f.get_editor_property("local_overheat_fx") >= 2)
    T.capture(1, cam_loc(1), S["f"].get_actor_location() + S["f"].get_actor_forward_vector() * 60.0 + V(0, 0, 100), "smelt_overheat_client", hide=[T.pawn(1)])


def sm_cooling():
    f, b = S.get("f"), S.get("b")
    if not f:
        return
    T.check("smelt: let go, the bellows stops (pumping %s) and the fire cools back into the band (heat %.2f, zone %d), melting again (%.3f > %.3f)" %
            (b.get_editor_property("pumping"), f.get_editor_property("heat"), f.get_heat_zone(), f.get_editor_property("smelt_progress"), S["p_hot"]),
            not b.get_editor_property("pumping") and f.get_heat_zone() == 1 and f.get_editor_property("smelt_progress") > S["p_hot"] + 0.02)


def sm_done():
    f, fc = S.get("f"), S.get("fc")
    if not f:
        return
    T.check("smelt: the ore became a metal support, the same on the client (server %d, client %d)" % (f.get_editor_property("ready_metal_supports"), fc.get_editor_property("ready_metal_supports")),
            f.get_editor_property("ready_metal_supports") >= 1 and fc.get_editor_property("ready_metal_supports") >= 1)
    T.check("smelt: the 'done' ring played on the client too, not only on the server (client %d, host %d)" % (fc.get_editor_property("local_smelt_done_fx"), f.get_editor_property("local_smelt_done_fx")),
            fc.get_editor_property("local_smelt_done_fx") >= 1 and f.get_editor_property("local_smelt_done_fx") >= 1)
    T.check("smelt: the molten metal was poured into a glowing bar on both machines (pours client %d, host %d; glow client %.2f)" %
            (fc.get_editor_property("local_pours_shown"), f.get_editor_property("local_pours_shown"), fc.get_editor_property("local_ingot_glow")),
            fc.get_editor_property("local_pours_shown") >= 1 and f.get_editor_property("local_pours_shown") >= 1 and fc.get_editor_property("local_ingot_glow") > 0.0)
    ing = [c for c in f.get_components_by_class(unreal.StaticMeshComponent) if "PourIngot" in c.get_name()]
    if ing:
        bar = ing[0].get_world_location()
        T.log("poured bar at %s (furnace %s), visible %s" % (bar, f.get_actor_location(), ing[0].is_visible()))
        fw = f.get_actor_forward_vector()
        T.capture(0, bar + fw * 90.0 + V(0, 0, 70), bar, "smelt_pour_bar_host_view")


def sm_cooled():
    f, fc = S.get("f"), S.get("fc")
    if not f:
        return
    T.check("smelt: the poured bar cooled to dark metal on the client (glow %.2f)" % fc.get_editor_property("local_ingot_glow"),
            fc.get_editor_property("local_ingot_glow") <= 0.01)


def sm_cleanup():
    unreal.RYTestLibrary.call_later(T.pawn(1).get_tactile_component(), "Debug_LocalInput 4", 0.0)
    if S.get("f"):
        S["f"].set_editor_property("smelt_duration_sec", S["smelt_sec"])


def sm_left():
    b = S.get("b")
    if b:
        T.check("smelt: [E] steps back from the bellows (pumper %s)" % b.get_editor_property("pumper"), b.get_editor_property("pumper") is None)


SMELT = [(0.5, sm_come), (4.0, sm_setup), (1.0, sm_aim), (0.5, sm_open), (0.8, sm_session), (0.0, sm_hold), (1.7, sm_pumping), (0.0, sm_shot_pump),
         (1.3, sm_overheat_a), (0.6, sm_overheat_b), (0.4, sm_release), (3.0, sm_cooling), (3.2, sm_done), (4.6, sm_cooled), (0.0, sm_cleanup), (0.6, sm_left)]


# ============================================================================ fish: the fish pulls, the angler counters
def f_trace_z(x, y):
    hit = unreal.SystemLibrary.line_trace_single(T.world(0), V(x, y, 3000), V(x, y, -500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [], unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else None


def f_setup():
    spot = None
    last = None
    for i in range(140):
        x = -5000.0 - i * 50.0
        z = f_trace_z(x, -6400.0)
        if z is not None and z > 110.0:
            last = (x, z)
        elif last is not None and (z is None or z < 70.0):
            break
    if last:
        spot = V(last[0] + 120.0, -6400.0, last[1] + 100.0)
    T.check("fish: found a shore spot facing the west sea", spot is not None)
    S["fspot"] = spot
    move_client(spot)
    unreal.RYTestLibrary.move_later(T.pawn(0), spot + V(150.0, -500.0, 0.0), 0.0)
    unreal.RYTestLibrary.call_later(tools(1), "Server_EquipToolSlot 3", 0.0)
    S["fbot"] = None
    S["catch_names"] = set(a.get_name() for a in T.actors(0, unreal.CaughtSeaActor))


def f_bobbers():
    me_c, me_s = T.pawn(1), srv_copy()
    bc = next((b for b in T.actors(1, unreal.FishingBobber) if b.get_editor_property("caster_prisoner") == me_c), None)
    bs = next((b for b in T.actors(0, unreal.FishingBobber) if b.get_editor_property("caster_prisoner") == me_s), None)
    return bc, bs


class FishBot:
    """The client's angler. mode 'counter': looks 30 deg against the pull it sees; 'with': looks along the pull (wrong)."""

    def __init__(self, mode):
        self.mode, self.phase, self.t0, self.held, self.bite_at, self.seen = mode, "start", 0.0, False, None, None
        self.r = {"pull_c": 0.0, "pull_s": 0.0, "same_sign": 0, "pull_samples": 0, "max_t_s": 0.0, "max_t_c": 0.0, "splash_c": 0, "splash_s": 0,
                  "creak_c": 0, "bow": 0.0, "counter_s": [], "reeled": False, "end": None, "shot": False, "forced": False, "catch_set": False}

    def p(self, on):
        unreal.RYTestLibrary.press_primary_use_later(T.pawn(1), on)
        self.held = on

    def tick(self, now):
        bc, bs = f_bobbers()
        st = bc.get_editor_property("bobber_state").name if bc else None
        if st == "BITING" and self.seen != "BITING":
            self.bite_at = now
        self.seen = st
        r = self.r
        # The fight checks need a fish that fights: a boot (0.35) or a necklace (0.3) pulls too weakly by design to
        # reach |pull| 0.5. The catch roll uses the global random stream, which other systems also draw from, so after
        # merges it can land on a boot every run; the test picks a snapper for the bite instead of hoping for one.
        if bs and not r.get("catch_set"):
            r["catch_set"] = True
            unreal.RYTestLibrary.call_later(bs, "Debug_ForceCatch 1", 0.0)
        r = self.r
        if self.phase == "start":
            T.pc(1).set_control_rotation(unreal.Rotator(roll=0.0, pitch=-8.0, yaw=180.0))
            self.p(True)
            self.phase, self.t0 = "charge", now
        elif self.phase == "charge" and now - self.t0 > 0.45:
            self.p(False)
            self.phase, self.t0 = "fish", now
        elif self.phase == "fish":
            if bc is None and now - self.t0 > 2.0:
                self.phase, self.t0 = "start", now   # landed on the ground or lost: cast again
            elif st == "BITING" and now - self.bite_at >= 0.3 and not self.held:
                self.p(True)
            elif st == "REELING" or (bc and bc.get_editor_property("reel_progress") > 0.0):
                self.phase = "reel"
                r["reeled"] = True
        elif self.phase == "reel":
            if bc is None:
                if self.held:
                    self.p(False)
                self.phase = "done"
                return
            if self.mode == "with" and bs and not r["forced"] and bs.get_editor_property("bobber_state").name == "REELING":
                r["forced"] = True
                unreal.RYTestLibrary.call_later(bs, "Debug_ForcePull 1.0 12.0", 0.0)
            pc_, ps_ = bc.get_editor_property("fish_pull"), (bs.get_editor_property("fish_pull") if bs else 0.0)
            r["pull_c"], r["pull_s"] = max(r["pull_c"], abs(pc_)), max(r["pull_s"], abs(ps_))
            if abs(ps_) > 0.5:
                r["pull_samples"] += 1
                r["same_sign"] += 1 if pc_ * ps_ > 0 else 0
            r["max_t_c"] = max(r["max_t_c"], bc.get_editor_property("line_tension"))
            if bs:
                r["max_t_s"] = max(r["max_t_s"], bs.get_editor_property("line_tension"))
                r["splash_s"] = bs.get_editor_property("local_splashes")
                if abs(ps_) > 0.5:
                    r["counter_s"].append(bs.get_editor_property("server_counter"))
            r["splash_c"] = bc.get_editor_property("local_splashes")
            r["creak_c"] = bc.get_editor_property("local_creaks")
            r["bow"] = max(r["bow"], bc.get_editor_property("local_line_bow_cm"))
            line = unreal.MathLibrary.find_look_at_rotation(T.pawn(1).get_actor_location(), bc.get_actor_location()).yaw
            off = 0.0
            if abs(pc_) > 0.15:
                off = (-30.0 if pc_ > 0 else 30.0) * (1.0 if self.mode == "counter" else -1.0)
            T.pc(1).set_control_rotation(unreal.Rotator(roll=0.0, pitch=-8.0, yaw=line + off))
            spd = bc.get_editor_property("reel_speed")
            if spd < 0.42 and not self.held:
                self.p(True)
            elif spd > 0.58 and self.held:
                self.p(False)
            if not r["shot"] and abs(pc_) > 0.5 and bc.get_editor_property("local_line_bow_cm") > 12.0:
                r["shot"] = True
                S["shot_" + self.mode] = (cam_loc(1), bc.get_actor_location())


def f_tick(dt):
    S["fclock"] = S.get("fclock", 0.0) + dt
    if S.get("fbot"):
        try:
            S["fbot"].tick(S["fclock"])
            sh = S.pop("shot_" + S["fbot"].mode, None)
            if sh:
                eye, tgt = sh
                T.capture(1, eye, tgt, "fish_pull_%s_client" % S["fbot"].mode, hide=[T.pawn(1)])
                side = V(-(tgt - eye).y, (tgt - eye).x, 0).normal()
                T.capture(0, eye + side * 260.0 + V(0, 0, 120.0), tgt, "fish_pull_%s_host_view" % S["fbot"].mode)
        except Exception as e:
            T.log("fish bot error: %s" % e)


def f_start(mode):
    def go():
        if not S.get("ftick"):
            S["ftick"] = True
            unreal.register_slate_post_tick_callback(f_tick)
        S["catch_names"] = set(a.get_name() for a in T.actors(0, unreal.CaughtSeaActor))
        S["fbot"] = FishBot(mode)
    return go


def f_done():
    return S["fbot"] is not None and S["fbot"].phase == "done"


def f_new_catch():
    new = [a for a in T.actors(0, unreal.CaughtSeaActor) if a.get_name() not in S["catch_names"]]
    for a in new:
        T.log("fish: new catch %s (%s)" % (a.get_name(), a.get_editor_property("catch_type").name))
        a.destroy_actor()
    return len(new)


def f_check_counter():
    r = S["fbot"].r
    caught = f_new_catch()
    cs = r["counter_s"]
    T.log("fish (counter): %s" % {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k != "counter_s"})
    T.check("fish: the hooked fish pulls to the sides on the server and the client sees it (max |pull| server %.2f, client %.2f, same side %d/%d)" %
            (r["pull_s"], r["pull_c"], r["same_sign"], r["pull_samples"]),
            r["pull_s"] > 0.5 and r["pull_c"] > 0.5 and r["pull_samples"] > 0 and r["same_sign"] >= 0.7 * r["pull_samples"])
    T.check("fish: the server judges the client's counter-aim from its own view (mean counter %.2f while surging)" % ((sum(cs) / len(cs)) if cs else -1),
            bool(cs) and sum(cs) / len(cs) > 0.5)
    T.check("fish: countering keeps the line from snapping (max tension server %.2f, client sees %.2f) and the fish is landed (%d)" %
            (r["max_t_s"], r["max_t_c"], caught), r["max_t_s"] < 1.0 and caught == 1)
    T.check("fish: splashes at the bobber on the client (%d) and on the host (%d); the line bows to the pull on the client (%.0f cm)" %
            (r["splash_c"], r["splash_s"], r["bow"]), r["splash_c"] >= 3 and r["splash_s"] >= 3 and r["bow"] > 15.0)


def f_check_with():
    r = S["fbot"].r
    caught = f_new_catch()
    T.log("fish (with): %s" % {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k != "counter_s"})
    T.check("fish: reeling into the pull without countering tightens the line (server %.2f, client sees %.2f) and it creaks on the client (%d)" %
            (r["max_t_s"], r["max_t_c"], r["creak_c"]), r["max_t_s"] >= 0.9 and r["max_t_c"] >= 0.6 and r["creak_c"] >= 1)
    T.check("fish: the line snapped, the fish is gone (no catch: %d)" % caught, r["reeled"] and caught == 0)


FISH = [(0.3, f_setup), (1.5, f_start("counter")), ("until", 90.0, f_done, "the countered fish is done"), (1.0, f_check_counter),
        (1.0, f_start("with")), ("until", 90.0, f_done, "the uncountered fish is done"), (1.0, f_check_with)]


steps = [(3.0, lambda: T.log("parts: %s" % PARTS)), (0.0, s_field)]
if "mine" in PARTS:
    steps += MINE
if "wood" in PARTS:
    steps += WOOD
if "smelt" in PARTS:
    steps += SMELT
if "fish" in PARTS:
    steps += FISH
T.run("g15_work_tactile", steps)

# F3-07 - aim offset: the client's prisoner looks up, level and down; on the HOST's screen that prisoner's head and
# arms must turn up and down with it. Measured from the host's copy of the prisoner: how far the head's (and the upper
# arms') forward direction tilts compared with looking level.
import os, sys, math, json, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
TRACE = getattr(unreal.TraceTypeQuery, "ECC_VISIBILITY", None) or unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
S = {"drive": None, "sprint": False, "seg": None, "samples": {}, "states": {0: [], 1: []}, "frames": 0, "clock": 0.0}


SUBJECT, VIEWER = 1, 0  # the client's prisoner is driven, the host watches it


def host_in(k):
    """The driven (client's) prisoner as seen in world k."""
    me = T.pawn(SUBJECT)
    if k == SUBJECT:
        return me
    name = me.player_state.get_player_name() if me and me.player_state else None
    for a in T.actors(k, unreal.CH_Prisoner):
        if a != T.pawn(k) and a.player_state and a.player_state.get_player_name() == name:
            return a
    return None


def anim(k):
    p = host_in(k)
    return p.mesh.get_anim_instance() if p else None


def trace(w, a, b, ignore):
    hit = unreal.SystemLibrary.line_trace_single(w, a, b, TRACE, False, ignore, unreal.DrawDebugTrace.NONE, True)
    if hit and hit.to_tuple()[0]:
        return hit.to_tuple()
    return None


def ground_z(w, x, y, z_from, ignore):
    h = trace(w, unreal.Vector(x, y, z_from + 300), unreal.Vector(x, y, z_from - 1500), ignore)
    return h[4].z if h else None  # impact point


def s_setup():
    for w in T.worlds():
        for a in G.get_all_actors_of_class(w, unreal.Character):
            for m in a.get_components_by_class(unreal.SkeletalMeshComponent):
                m.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    w = T.world(0)
    host = host_in(0)
    ignore = [T.pawn(0), host]
    # The longest flat, open straight line from any spawn spot (player starts and both prisoners)
    origins = [host.get_actor_location(), T.pawn(0).get_actor_location()]
    origins += [a.get_actor_location() for a in G.get_all_actors_of_class(w, unreal.PlayerStart)]
    best = None
    for o in origins:
        b = best_line(w, o, ignore)
        if b and (best is None or b[0] > best[0]):
            best = b
    _, yaw, free, flat, d, o = best
    if (o - host.get_actor_location()).length() > 50:
        unreal.RYTestLibrary.move_later(host, o, 0.0)
    S["dir"] = d
    S["start"] = o
    T.log("path: yaw %d, %.0f cm free, ground varies %.0f cm (from %s)" % (yaw, free, flat, o))
    T.check("found an open straight path for the test (>= 1500 cm)", free >= 1500.0, "free=%.0f flat=%.0f" % (free, flat))
    S["yaw"] = float(yaw)
    T.pc(SUBJECT).set_control_rotation(unreal.Rotator(0.0, 0.0, float(yaw)))
    # The host's empty-handed camera stands beside the path
    T.pawn(VIEWER).get_tools_component().server_equip_tool_slot(0)
    s_cam(700.0, 520.0)
    strides = anim(0).get_measured_strides()
    T.log("measured strides (cm/s, left/right touch-down): %s" % [(round(s.speed, 1), round(s.left_plant_phase, 3), round(s.right_plant_phase, 3)) for s in strides])
    T.check("walk and run strides measured from the clips", len(strides) == 2 and all(s.valid for s in strides),
            str([(s.speed, s.valid) for s in strides]))
    unreal.register_slate_post_tick_callback(per_tick)


def best_line(w, o, ignore):
    best = None
    for yaw in range(0, 360, 15):
        r = math.radians(yaw)
        d = unreal.Vector(math.cos(r), math.sin(r), 0)
        free = 2400.0
        for hz in (0.0, 45.0):
            # A fat sweep, so the capsule (and the camera standing beside the line) fits through
            hit = unreal.SystemLibrary.sphere_trace_single(w, o + unreal.Vector(0, 0, hz), o + d * 2400.0 + unreal.Vector(0, 0, hz), 45.0,
                                                           TRACE, False, ignore, unreal.DrawDebugTrace.NONE, True)
            if hit and hit.to_tuple()[0]:
                free = min(free, float(hit.to_tuple()[3]))
        gz = [ground_z(w, o.x + d.x * s, o.y + d.y * s, o.z, ignore) for s in range(0, int(free) - 150, 150)]
        if not gz or any(g is None for g in gz):
            continue
        flat = max(gz) - min(gz)
        score = free - flat * 10.0
        if best is None or score > best[0]:
            best = (score, yaw, free, flat, d, o)
    return best


def s_cam(along, side):
    """Puts the host's camera `side` cm to the right of the path, `along` cm from the start."""
    d = S["dir"]
    right = unreal.Vector(-d.y, d.x, 0)
    cam = S["start"] + d * along + right * side
    gz = ground_z(T.world(0), cam.x, cam.y, S["start"].z, [T.pawn(0), host_in(0)])
    if gz is not None:
        cam.z = gz + 95.0
    unreal.RYTestLibrary.move_later(T.pawn(VIEWER), cam, 0.0)


def per_tick(dt):
    S["clock"] += dt
    try:
        if "pitch" in S:
            T.pc(SUBJECT).set_control_rotation(unreal.Rotator(0.0, S["pitch"], S["yaw"]))
        cam, me = T.pawn(VIEWER), host_in(VIEWER)
        if cam and me:
            eye = cam.get_actor_location() + unreal.Vector(0, 0, 64)
            T.pc(VIEWER).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, me.get_actor_location() + unreal.Vector(0, 0, 20)))
    except Exception as e:
        T.log("tick error: %s" % e)


BONES = ("Head", "LeftArm", "RightArm")


def rots(k):
    m = host_in(k).mesh
    return {b: m.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_WORLD).rotation for b in BONES}


def s_place():
    unreal.RYTestLibrary.move_later(host_in(0), S["start"] + unreal.Vector(0, 0, 5), 0.0)
    T.pawn(SUBJECT).get_tools_component().server_equip_tool_slot(0)
    s_cam(240.0, 160.0)


def look(p):
    def go():
        S["pitch"] = float(p)
    return go


def s_level():
    S["level"] = rots(0)
    T.log("level: %s" % anim(0).get_anim_debug_string())


def tilt(k, name):
    """How far up (+) or down (-) each bone's level-forward direction now points, in degrees."""
    fwd = host_in(k).get_actor_forward_vector()
    out = {}
    for b, r in rots(k).items():
        local = S["level"][b].unrotate_vector(fwd)
        d = r.rotate_vector(local)
        out[b] = math.degrees(math.asin(max(-1.0, min(1.0, d.z))))
    return out


def check(p):
    def go():
        t = tilt(0, "pitch %d" % p)
        dbg = anim(0).get_anim_debug_string()
        T.log("look %+d: host sees tilts %s; %s" % (p, {k: round(v, 1) for k, v in t.items()}, dbg))
        sign = 1 if p > 0 else -1
        T.check("client looks %s: head turns %s on the host's screen" % ("up" if p > 0 else "down", "up" if p > 0 else "down"),
                t["Head"] * sign > 0.6 * abs(p), "head %.1f deg for a %+d deg look" % (t["Head"], p))
        T.check("client looks %s: arms turn with the chest on the host's screen" % ("up" if p > 0 else "down"),
                t["LeftArm"] * sign > 0.3 * abs(p) and t["RightArm"] * sign > 0.3 * abs(p),
                "left %.1f, right %.1f deg" % (t["LeftArm"], t["RightArm"]))
        S["result"][p] = {"tilt": t, "debug": dbg}
    return go


S["result"] = {}
steps = [(3.0, s_setup), (0.5, s_place), (0.0, look(0)), (2.0, s_level), (0.3, lambda: T.shot(VIEWER, "level")),
         (0.0, look(40)), (1.5, check(40)), (0.2, lambda: T.shot(VIEWER, "look_up")),
         (0.0, look(-40)), (1.5, check(-40)), (0.2, lambda: T.shot(VIEWER, "look_down")),
         (0.0, look(0)), (1.0, lambda: T.CTX["out"] and json.dump(S["result"], open(os.path.join(T.CTX["out"], "measurements.json"), "w"), indent=1, default=str))]

T.run("f3_07_aim", steps)

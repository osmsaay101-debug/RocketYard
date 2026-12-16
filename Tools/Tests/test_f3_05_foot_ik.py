# F3-05 - foot IK and ragdoll in a 2 player PIE. Test ramps and a step are spawned on both machines; the client's
# prisoner stands on them (across a 15 and a 25 degree slope, and with one foot on a 20 cm step) and the gap between
# each ankle and the ground under it is compared with the gap on flat ground, as the host sees that prisoner.
# Then the prisoner faints (health to zero on the server): its body must go ragdoll on both machines and be back on
# its capsule after waking up.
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
        cam, me = T.pawn(VIEWER), host_in(VIEWER)
        if cam and me:
            eye = cam.get_actor_location() + unreal.Vector(0, 0, 64)
            T.pc(VIEWER).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, me.get_actor_location() + unreal.Vector(0, 0, -25)))
    except Exception as e:
        T.log("tick error: %s" % e)


FEET = ("LeftFoot", "RightFoot")
CUBE = "/Engine/BasicShapes/Cube.Cube"


def feet_gaps(k):
    p = host_in(k)
    w = T.world(k)
    out = []
    for f in FEET:
        at = p.mesh.get_socket_location(f)
        gz = ground_z(w, at.x, at.y, at.z + 10.0, [p, T.pawn(k)] + S.get("cams", []))
        out.append(None if gz is None else at.z - gz)
    return out


def s_flat():
    p = host_in(0)
    S["ref"] = feet_gaps(0)
    T.log("flat ground ankle heights %s; %s" % (S["ref"], anim(0).get_anim_debug_string()))
    T.check("ankle height measured on flat ground", all(g is not None and 0.0 < g < 20.0 for g in S["ref"]), str(S["ref"]))
    S["mid"] = (p.mesh.get_socket_location(FEET[0]) + p.mesh.get_socket_location(FEET[1])) * 0.5
    side = p.mesh.get_socket_location(FEET[0]) - p.mesh.get_socket_location(FEET[1])
    side.z = 0.0
    S["side"] = side.normal()


def spawn_box(tag, loc, rot, scale):
    """The same static box in both worlds (test props are not replicated)."""
    mesh = unreal.load_asset(CUBE)
    for k in (0, 1):
        a = unreal.RYTestLibrary.spawn_actor_for_test(T.pawn(k), unreal.StaticMeshActor, loc, rot)
        c = a.static_mesh_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_static_mesh(mesh)
        c.set_world_scale3d(scale)
        S.setdefault("props", []).append(a)


def s_slope(deg):
    def go():
        for a in S.get("props", []):
            a.destroy_actor()
        S["props"] = []
        d = S["dir"]
        base = S["start"] + d * 500.0
        gz = ground_z(T.world(0), base.x, base.y, base.z, [T.pawn(0), host_in(0)])
        # A 6 m slab tilted about the path direction: the prisoner standing on it faces along the path, so one foot is uphill
        top = unreal.Vector(base.x, base.y, gz + 60.0)
        rot = unreal.MathLibrary.make_rot_from_xz(d, unreal.Vector(0, math.sin(0), 1))
        rot = unreal.MathLibrary.compose_rotators(unreal.Rotator(roll=float(deg), pitch=0.0, yaw=0.0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]))
        spawn_box("slope", top - unreal.Vector(0, 0, 10.0 / math.cos(math.radians(deg))), rot, unreal.Vector(6.0, 6.0, 0.2))
        unreal.RYTestLibrary.move_later(host_in(0), top + unreal.Vector(0, 0, 120.0), 0.0)
        T.pc(SUBJECT).set_control_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]))
        s_cam(760.0, 0.0)
    return go


def s_step():
    for a in S.get("props", []):
        a.destroy_actor()
    S["props"] = []
    p = host_in(0)
    loc = p.get_actor_location()
    gz = ground_z(T.world(0), loc.x, loc.y, loc.z, [T.pawn(0), p])
    # The prisoner is put back on flat ground (path start), then a 20 cm step is placed under its left foot only
    mid, side = S["mid"], S["side"]
    gz = ground_z(T.world(0), mid.x, mid.y, mid.z + 50.0, [T.pawn(0), p])
    centre = unreal.Vector(mid.x, mid.y, gz) + side * 53.0 + unreal.Vector(0, 0, 10.0)
    spawn_box("step", centre, unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]), unreal.Vector(1.0, 1.0, 0.2))
    s_cam(260.0, 0.0)


def s_back():
    unreal.RYTestLibrary.move_later(host_in(0), S["start"] + unreal.Vector(0, 0, 5.0), 0.0)
    T.pc(SUBJECT).set_control_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]))


def check_feet(name, k):
    gaps = feet_gaps(k)
    dbg = anim(k).get_anim_debug_string()
    err = [None if g is None else g - r for g, r in zip(gaps, S["ref"])]
    T.log("%s (world %d): ankle heights %s, off flat by %s; %s" % (name, k, gaps, err, dbg))
    T.check("%s: both feet on the ground (world %d, within 6 cm of the flat-ground ankle height)" % (name, k),
            all(e is not None and abs(e) <= 6.0 for e in err), "off by %s" % err)
    S["result"].setdefault(name, {})[k] = {"gaps": gaps, "err": err, "debug": dbg}


def s_faint():
    server_copy = host_in(0)
    server_copy.apply_health_damage(100000.0)
    S["faint_t"] = S["clock"]


def check_ragdoll(want):
    def go():
        for k in (0, 1):
            m = host_in(k).mesh
            sim = m.is_simulating_physics()
            T.check("ragdoll %s on world %d" % ("on" if want else "off again", k), sim == want,
                    "simulating=%s, mesh at %s" % (sim, m.get_editor_property("relative_location") if not want else m.get_world_location()))
            if not want:
                rel = m.get_editor_property("relative_location")
                T.check("mesh back on its capsule (world %d)" % k, abs(rel.z + 88.0) < 1.0 and abs(rel.x) < 1.0 and abs(rel.y) < 1.0, str(rel))
    return go


S["result"] = {}
steps = [(3.0, s_setup), (0.0, s_back), (0.5, lambda: s_cam(260.0, 0.0)), (2.0, s_flat)]
for deg in (15, 25):
    n = "slope %d deg" % deg
    steps += [(0.0, s_slope(deg)), (2.5, lambda n=n: check_feet(n, 0)), (0.0, lambda n=n: check_feet(n, 1)), (0.3, lambda deg=deg: T.shot(VIEWER, "slope_%d" % deg))]
steps += [(0.0, s_back), (2.0, s_step), (2.5, lambda: check_feet("20 cm step", 0)), (0.0, lambda: check_feet("20 cm step", 1)),
          (0.3, lambda: T.shot(VIEWER, "step"))]
steps += [(0.0, s_back), (1.5, lambda: s_cam(260.0, 0.0)), (1.0, s_faint), (0.8, check_ragdoll(True)), (0.2, lambda: T.shot(VIEWER, "ragdoll")),
          (5.0, check_ragdoll(False)), (0.0, lambda: T.CTX["out"] and json.dump(S["result"], open(os.path.join(T.CTX["out"], "measurements.json"), "w"), indent=1, default=str))]

T.run("f3_05_foot_ik", steps)

# F3-04 - the new prisoner clips, played on a real character in a 2 player PIE: the client's prisoner (as the host
# sees it) plays each Anim_Prisoner_V3_* clip in turn, held at a characteristic moment, and the host's camera takes
# one picture per clip. Checks that every clip loads on the V3 skeleton and has a sensible length.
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


CLIPS = [("FallLoop", 0.3), ("Land", 0.15), ("Crouch_Idle", 0.2), ("Crouch_Walk", 0.25), ("Carry_Walk", 0.25), ("Faint", 0.6),
         ("Death", 0.97), ("HitReact", 0.25), ("Sit_Boat", 0.3), ("Sit_Rocket", 0.3), ("Dig", 0.45), ("Fish_Cast", 0.4),
         ("Fish_Wait", 0.3), ("Fish_Reel", 0.3), ("Lockpick", 0.3), ("ArmWrestle", 0.3), ("DiceThrow", 0.55), ("Swim", 0.3)]


def per_tick(dt):
    S["clock"] += dt
    try:
        cam, me = T.pawn(VIEWER), host_in(VIEWER)
        if cam and me:
            eye = cam.get_actor_location() + unreal.Vector(0, 0, 64)
            T.pc(VIEWER).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, me.get_actor_location() + unreal.Vector(0, 0, -25)))
    except Exception as e:
        T.log("tick error: %s" % e)


def s_clip(name, at):
    p = host_in(0)
    anim = unreal.load_asset("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_%s" % name)
    skel = p.mesh.get_skeletal_mesh_asset().get_editor_property("skeleton") if p.mesh.get_skeletal_mesh_asset() else None
    ok = anim is not None and anim.get_editor_property("skeleton") == skel and 0.3 <= anim.get_play_length() <= 4.0
    T.check("%s loads on the V3 skeleton" % name, ok, "%s, %.2f s" % ("found" if anim else "missing", anim.get_play_length() if anim else 0))
    if anim:
        p.mesh.play_animation(anim, True)
        p.mesh.set_play_rate(0.0)
        p.mesh.set_position(anim.get_play_length() * at, False)


def s_restore():
    p = host_in(0)
    p.mesh.set_play_rate(1.0)
    p.mesh.set_anim_instance_class(unreal.ABP_Prisoner)


def s_place():
    # The clips are shot in the open middle of the path, with the camera beside it
    unreal.RYTestLibrary.move_later(host_in(0), S["start"] + S["dir"] * 700.0, 0.0)
    s_cam(760.0, 300.0)


steps = [(3.0, s_setup), (0.5, s_place), (1.5, lambda: None)]
for name, at in CLIPS:
    steps += [(0.0, (lambda n=name, a=at: s_clip(n, a))), (0.35, (lambda n=name: T.shot(VIEWER, n)))]
steps += [(0.0, s_restore), (1.0, lambda: None)]

T.run("f3_04_clips", steps)

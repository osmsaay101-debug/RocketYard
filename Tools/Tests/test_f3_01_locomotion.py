# F3-01 - ABP_Prisoner in a 2 player PIE: the client's prisoner walks, sprints, strafes, backs up, jumps, falls from
# a height and gets tased. Both worlds (the client itself and the host's copy of it) are measured every frame:
#   * foot sliding: world speed of the planted foot, as a share of the ground speed (0 = foot stays put)
#   * states: JumpStart -> InAir -> Land on a jump, a long InAir on a high fall, KnockFall -> KnockLying -> KnockGetUp
# Screenshots and a frame sequence (walk -> run) come from the host's camera, which follows the client's prisoner
# (in a one-process PIE the screenshot command always captures the host's window).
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
    try:
        S["clock"] += dt
        me = T.pawn(SUBJECT)
        if not me:
            return
        if S["drive"] is not None:
            me.add_movement_input(S["drive"], 1.0, True)
        if "yaw" in S:
            T.pc(SUBJECT).set_control_rotation(unreal.Rotator(0.0, -8.0, S["yaw"] + S.get("face", 0.0)))
        # The host's camera follows the client's prisoner
        cpawn = T.pawn(VIEWER)
        hp = host_in(VIEWER)
        if cpawn and hp:
            eye = cpawn.get_actor_location() + unreal.Vector(0, 0, 64)
            T.pc(VIEWER).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, hp.get_actor_location() + unreal.Vector(0, 0, -20)))
        for k in (0, 1):
            p = host_in(k)
            if not p:
                continue
            a = p.mesh.get_anim_instance()
            st = T.ename(a.get_anim_state()) if a else "?"
            hist = S["states"][k]
            if not hist or hist[-1][0] != st:
                hist.append([st, S["clock"], S["clock"]])
            else:
                hist[-1][2] = S["clock"]
            if S["seg"]:
                S["samples"].setdefault((S["seg"], k), []).append((
                    S["clock"], p.get_actor_location(), p.mesh.get_socket_location("LeftFoot"),
                    p.mesh.get_socket_location("RightFoot"), a.get_anim_debug_string() if a else "",
                    p.get_actor_rotation().yaw, p.get_velocity()))
    except Exception as e:
        S["tick_errors"] = S.get("tick_errors", 0) + 1
        if S["tick_errors"] <= 3:
            T.log("tick error: %s" % e)


def drive(fwd=0.0, side=0.0, sprint=False):
    d = S["dir"]
    right = unreal.Vector(-d.y, d.x, 0)
    S["drive"] = d * fwd + right * side if (fwd or side) else None
    if sprint != S["sprint"]:
        # Outside the script guard, so the server hears the sprint key like a real press
        unreal.RYTestLibrary.call_later(T.pawn(SUBJECT), "Debug_SetSprintKey %s" % ("true" if sprint else "false"), 0.0)
        S["sprint"] = sprint


def seg(name):
    S["seg"] = name


def slide_report(name, k, min_ratio_ok=0.2):
    rows = S["samples"].get((name, k), [])
    if len(rows) < 20:
        T.check("%s on %s: enough frames" % (name, T.side(k)), False, "frames=%d" % len(rows))
        return
    path_yaw = S.get("yaw", 0.0)

    def straight(r):  # moving along the path; a bump into something would bend the line
        v = r[6]
        return math.hypot(v.x, v.y) > 50 and abs((math.degrees(math.atan2(v.y, v.x)) - path_yaw + 180) % 360 - 180) < 10

    pairs = [(rows[i - 1], rows[i]) for i in range(1, len(rows)) if rows[i][0] > rows[i - 1][0] and straight(rows[i - 1]) and straight(rows[i])]
    T.log("%s on %s: %d of %d frame pairs straight along the path" % (name, T.side(k), len(pairs), len(rows) - 1))
    if len(pairs) < 15:
        T.check("%s on %s: enough straight frames" % (name, T.side(k)), False, "pairs=%d" % len(pairs))
        return
    dist = sum(math.hypot(b[1].x - a[1].x, b[1].y - a[1].y) for a, b in pairs)
    ground = dist / sum(b[0] - a[0] for a, b in pairs)
    planted = []
    for f in (2, 3):
        zmin = min(r[f].z for r in rows)
        for a, b in pairs:
            if a[f].z < zmin + 3.0 and b[f].z < zmin + 3.0:
                planted.append(math.hypot(b[f].x - a[f].x, b[f].y - a[f].y) / (b[0] - a[0]))
    planted.sort()
    med = planted[len(planted) // 2] if planted else -1
    ratio = med / ground if ground > 1 else 1
    T.log("%s on %s: ground %.0f cm/s, planted foot median %.0f cm/s -> slide %.0f%% (%d planted samples); last: %s"
          % (name, T.side(k), ground, med, ratio * 100, len(planted), pairs[-1][1][4]))
    S.setdefault("report", {})["%s_%s" % (name, T.side(k))] = {"ground": round(ground), "planted_median": round(med), "slide": round(ratio, 3)}
    T.check("%s on %s: planted foot slides < %d%% of ground speed" % (name, T.side(k), min_ratio_ok * 100), 0 <= ratio < min_ratio_ok,
            "ground %.0f, foot %.0f, slide %.0f%%" % (ground, med, ratio * 100))


def debug_field(s, key):
    for part in s.split(" "):
        if part.startswith(key + "="):
            return part[len(key) + 1:]
    return None


def check_strafe_and_back():
    for k in (0, 1):
        rows = S["samples"].get(("strafe", k), [])
        for r in rows[::max(1, len(rows) // 5)]:
            v = r[6]
            T.log("   strafe %s t=%.2f actor yaw %.0f, velocity yaw %.0f |v| %.0f: %s" % (T.side(k), r[0], r[5], math.degrees(math.atan2(v.y, v.x)), math.hypot(v.x, v.y), r[4]))
        yaws = [float(debug_field(r[4], "HipYaw") or 0) for r in rows[len(rows) // 2:]]
        avg = sum(yaws) / max(1, len(yaws))
        T.check("strafing right turns the hips toward the move (%s)" % T.side(k), avg > 30.0, "avg HipYaw %.1f" % avg)
        rows = S["samples"].get(("back", k), [])
        back = [debug_field(r[4], "Backward") for r in rows[len(rows) // 2:]]
        T.check("walking backward plays the cycle in reverse (%s)" % T.side(k), back and back.count("1") > 0.9 * len(back),
                "%d/%d frames Backward=1" % (back.count("1"), len(back)))


def runs(k, state):
    return [(round(a, 2), round(b - a, 2)) for s, a, b in S["states"][k] if s == state]


def check_jump():
    for k in (0, 1):
        seq = [s for s, a, b in S["states"][k] if S["jump_t"] - 0.1 <= a <= S["jump_t"] + 3.0]
        T.log("jump states on %s: %s" % (T.side(k), seq))
        ok = "JUMP_START" in seq and "IN_AIR" in seq and "LAND" in seq \
            and seq.index("JUMP_START") < seq.index("IN_AIR") < seq.index("LAND")
        T.check("jump plays take-off, air and landing in order (%s)" % T.side(k), ok, str(seq))


def check_fall():
    for k in (0, 1):
        air = [d for t, d in runs(k, "IN_AIR") if t >= S["fall_t"] - 0.1]
        seq = [s for s, a, b in S["states"][k] if a >= S["fall_t"] - 0.1][:6]
        T.log("high fall on %s: InAir runs %s, states %s" % (T.side(k), air, seq))
        T.check("high fall holds the in-air loop over 1 s, then lands (%s)" % T.side(k),
                bool(air) and max(air) >= 1.0 and "LAND" in seq, "InAir %s, %s" % (air, seq))


def check_tase():
    for k in (0, 1):
        seq = [s for s, a, b in S["states"][k] if a >= S["tase_t"] - 0.1]
        T.log("tased on %s: %s" % (T.side(k), seq[:8]))
        ok = all(x in seq for x in ("KNOCK_FALL", "KNOCK_LYING", "KNOCK_GET_UP")) and \
            seq.index("KNOCK_FALL") < seq.index("KNOCK_LYING") < seq.index("KNOCK_GET_UP") and "LOCOMOTION" in seq[seq.index("KNOCK_GET_UP"):]
        T.check("taser: fall -> lying -> get up -> locomotion (%s)" % T.side(k), ok, str(seq[:8]))


def s_jump():
    S["jump_t"] = S["clock"]
    T.pawn(SUBJECT).jump()


def s_high_fall():
    S["fall_t"] = S["clock"]
    p = host_in(0)  # the server moves it; the client follows the correction
    unreal.RYTestLibrary.move_later(p, p.get_actor_location() + unreal.Vector(0, 0, 1200), 0.0)


def s_tase():
    S["tase_t"] = S["clock"]
    host_in(0).apply_taser_stun(3.5)


def s_back_to_start():
    unreal.RYTestLibrary.move_later(host_in(0), S["start"], 0.0)


def s_save():
    with open(os.path.join(T.CTX["out"], "measurements.json"), "w", encoding="utf-8") as f:
        json.dump({"slide": S.get("report", {}), "states": {T.side(k): S["states"][k] for k in (0, 1)}}, f, indent=1)


def frame_seq(first, n, gap):
    steps = []
    for i in range(first, first + n):
        steps.append((gap, (lambda i=i: T.shot(VIEWER, "seq_%02d" % i))))
    return steps


shot = lambda name: (lambda: T.shot(VIEWER, name))
steps = [(3.0, s_setup), (1.0, shot("idle"))]
# Walk, then sprint from the start again: measured in the steady part of each
steps += [(0.1, lambda: drive(1.0)), (1.5, lambda: seg("walk")), (1.0, shot("walk")), (1.0, lambda: seg(None)),
          (0.0, lambda: drive()), (1.5, s_back_to_start), (2.0, lambda: None),
          (0.0, lambda: drive(1.0, 0.0, True)), (1.0, lambda: seg("run")), (0.6, shot("run")), (0.9, lambda: seg(None)),
          (0.0, lambda: drive()), (1.5, s_back_to_start), (2.0, lambda: None)]
# Frame sequence: walk into a sprint and stop (host camera)
steps += [(0.0, lambda: drive(1.0))] + frame_seq(0, 10, 0.1) + [(0.0, lambda: drive(1.0, 0.0, True))] + frame_seq(10, 12, 0.1) \
    + [(0.0, lambda: drive())] + frame_seq(22, 6, 0.1) + [(1.5, s_back_to_start), (2.0, lambda: None)]
# Strafe right and walk backward: the prisoner faces across (or against) the path, so the move still runs along it
face = lambda deg: (lambda: S.__setitem__("face", deg))
steps += [(0.0, face(-90.0)), (0.8, lambda: drive(1.0)), (1.2, lambda: seg("strafe")), (0.6, shot("strafe_right")), (1.0, lambda: seg(None)),
          (0.0, lambda: drive()), (1.5, s_back_to_start), (0.0, face(180.0)), (1.5, lambda: None),
          (0.0, lambda: drive(1.0)), (1.2, lambda: seg("back")), (0.6, shot("walk_backward")), (1.0, lambda: seg(None)),
          (0.0, lambda: drive()), (0.0, face(0.0)), (1.5, s_back_to_start), (2.0, lambda: None)]
# Jump in place, high fall, taser
steps += [(0.0, s_jump), (0.1, shot("jump_takeoff")), (0.3, shot("jump_air")), (0.45, shot("jump_land")), (2.0, lambda: None),
          (0.0, s_high_fall), (0.7, shot("fall_in_air")), (3.5, lambda: None),
          (0.0, s_tase), (0.4, shot("tased_fall")), (1.5, shot("tased_lying")), (2.1, shot("tased_getup")), (3.0, lambda: None)]
steps += [(0.0, lambda: slide_report("walk", 0)), (0.0, lambda: slide_report("walk", 1)),
          (0.0, lambda: slide_report("run", 0)), (0.0, lambda: slide_report("run", 1)),
          (0.0, check_strafe_and_back), (0.0, check_jump), (0.0, check_fall), (0.0, check_tase), (0.0, s_save)]

T.run("f3_01_locomotion", steps)

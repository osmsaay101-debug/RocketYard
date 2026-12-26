# F3-03 - the upper-body layer in a 2 player PIE: the client's prisoner swings its tool while sprinting, shoves while
# walking and walks with a carried load. Both worlds (the client itself and the host's copy) are measured every frame:
#   * the one-shot is really on (UpperBody slot weight) while the legs keep the run / walk cycle going:
#     state stays Locomotion, ground speed holds, and the planted foot does not slide (< 20% of ground speed)
#   * carrying: the Carry overlay is on at full weight and the legs walk
# Screenshots and a frame sequence come from the host's camera, which follows the client's prisoner.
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
            if S["seg"] == "carry_walk" or S.get("watch_drop"):
                it = item_in(k, p)
                if it:
                    S.setdefault("carry", {}).setdefault((S["seg"] or "drop", k), []).append((S["clock"], p.get_actor_location(), it.get_actor_location()))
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

    # Steady frames only: a long frame (a screenshot) and the catch-up frame after it are left out
    pairs = [(rows[i - 1], rows[i]) for i in range(2, len(rows))
             if 0 < rows[i][0] - rows[i - 1][0] < 0.06 and 0 < rows[i - 1][0] - rows[i - 2][0] < 0.06 and straight(rows[i - 1]) and straight(rows[i])]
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


def layer_report(name, k, want_upper, min_speed):
    """Frames of the segment where the layer is on: state, speed and foot sliding while it plays."""
    rows = S["samples"].get((name, k), [])
    if want_upper:
        on = [r for r in rows if float(debug_field(r[4], "Upper") or 0) > 0.5]
    else:
        on = [r for r in rows if (debug_field(r[4], "Overlay") or "0/0").split("/")[0] == "3" and float((debug_field(r[4], "Overlay") or "0/0").split("/")[1]) > 0.95]
    states = sorted({debug_field(r[4], "State") for r in on})
    speeds = sorted(math.hypot(r[6].x, r[6].y) for r in on)
    med = speeds[len(speeds) // 2] if speeds else 0
    T.log("%s on %s: %d of %d frames with the layer on, states %s, median speed %.0f" % (name, T.side(k), len(on), len(rows), states, med))
    T.check("%s on %s: layer on for at least 10 frames" % (name, T.side(k)), len(on) >= 10, "frames=%d" % len(on))
    T.check("%s on %s: legs stay in Locomotion at speed" % (name, T.side(k)), states == ["Locomotion"] and med >= min_speed,
            "states %s, median speed %.0f" % (states, med))
    S["samples"][(name + "_on", k)] = on
    dump = S.setdefault("dump", {})
    dump["%s_%s" % (name, T.side(k))] = [(round(r[0], 3), round(r[1].x, 1), round(r[1].y, 1), round(r[2].x, 1), round(r[2].y, 1), round(r[2].z - r[1].z, 1),
                                         round(r[3].x, 1), round(r[3].y, 1), round(r[3].z - r[1].z, 1), debug_field(r[4], "Upper"), debug_field(r[4], "Phase"),
                                         debug_field(r[4], "W")) for r in rows]
    slide_report(name + "_on", k)


def s_swing():
    unreal.RYTestLibrary.call_later(host_in(0).get_tools_component(), "Multicast_PlayToolSwing false", 0.0)


def s_shove():
    unreal.RYTestLibrary.call_later(host_in(0).get_interaction_component(), "Multicast_PlayShoveAnim", 0.0)


def item_in(k, near):
    key = "item_%d" % k
    if S.get(key) is None:
        items = T.actors(k, unreal.ItemPickupActor)
        if items:
            S[key] = min(items, key=lambda a: (a.get_actor_location() - near.get_actor_location()).length())
    return S.get(key)


def check_carry():
    for k in (0, 1):
        rows = S.get("carry", {}).get(("carry_walk", k), [])
        d = [(r[2] - r[1]).length() for r in rows]
        if not d:
            T.check("carried log follows the carrier (%s)" % T.side(k), False, "no samples")
            continue
        mean = sum(d) / len(d)
        spread = max(d) - min(d)
        moved = (rows[-1][1] - rows[0][1]).length()
        T.log("carry on %s: carrier moved %.0f cm, log distance %.0f..%.0f cm" % (T.side(k), moved, min(d), max(d)))
        T.check("carried log stays in front of the carrier while walking (%s)" % T.side(k), moved > 300 and mean < 200 and spread < 30,
                "moved %.0f, distance mean %.0f spread %.0f" % (moved, mean, spread))
        rows = S.get("carry", {}).get(("drop", k), [])
        if rows:
            z0, z1 = rows[0][2].z, rows[-1][2].z
            T.log("drop on %s: log z %.0f -> %.0f" % (T.side(k), z0, z1))
            T.check("dropped log falls (%s)" % T.side(k), z0 - z1 > 30, "z %.0f -> %.0f" % (z0, z1))
        else:
            T.check("dropped log falls (%s)" % T.side(k), False, "no samples")


def s_pick_up():
    p = host_in(0)
    w = T.world(0)
    loc = p.get_actor_location() + p.get_actor_forward_vector() * 60.0
    item = unreal.RYTestLibrary.spawn_actor_for_test(p, unreal.ItemPickupActor, loc, unreal.Rotator(0, 0, 0))
    S["item"] = item
    mesh = item.get_editor_property("item_mesh")
    mesh.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cylinder.Cylinder"))
    bark = unreal.load_asset("/Game/Art/Materials/M_Bark_Tex.M_Bark_Tex")
    if bark:
        mesh.set_material(0, bark)
    mesh.set_relative_rotation(unreal.Rotator(0.0, 90.0, 0.0), False, False)
    mesh.set_relative_scale3d(unreal.Vector(0.32, 0.32, 1.15))
    p.get_carry_component().server_attach_carried_actor(item)
    T.log("carrying: %s" % (p.get_carried_actor().get_name() if p.get_carried_actor() else None))


def s_drop():
    # From the client, through the real RPC
    S["watch_drop"] = True
    unreal.RYTestLibrary.call_later(T.pawn(SUBJECT).get_carry_component(), "Server_DropCarriedActor", 0.0)


def s_back_to_start():
    unreal.RYTestLibrary.move_later(host_in(0), S["start"], 0.0)


def s_save():
    with open(os.path.join(T.CTX["out"], "measurements.json"), "w", encoding="utf-8") as f:
        json.dump({"dump": S.get("dump", {}), "slide": S.get("report", {}), "states": {T.side(k): S["states"][k] for k in (0, 1)}}, f, indent=1)


def frame_seq(first, n, gap):
    steps = []
    for i in range(first, first + n):
        steps.append((gap, (lambda i=i: T.shot(VIEWER, "seq_%02d" % i))))
    return steps


shot = lambda name: (lambda: T.shot(VIEWER, name))
steps = [(3.0, s_setup), (1.0, shot("idle"))]
# Measured passes, with no screenshot in them (a screenshot stalls a frame and the movement catches up after it)
# Sprint and swing the tool three times on the way
steps += [(0.0, lambda: drive(1.0, 0.0, True)), (0.9, lambda: seg("run_swing")), (0.0, s_swing), (0.8, s_swing), (0.8, s_swing),
          (0.9, lambda: seg(None)), (0.0, lambda: drive()), (1.5, s_back_to_start), (2.0, lambda: None)]
# Walk and shove twice
steps += [(0.0, lambda: drive(1.0)), (1.0, lambda: seg("walk_shove")), (0.0, s_shove), (1.2, s_shove),
          (1.2, lambda: seg(None)), (0.0, lambda: drive()), (1.5, s_back_to_start), (2.0, lambda: None)]
# Pick a log up and walk with it
steps += [(0.0, s_pick_up), (1.0, lambda: drive(1.0)), (1.0, lambda: seg("carry_walk")), (2.0, lambda: seg(None)),
          (0.0, lambda: drive()), (1.5, s_back_to_start), (2.0, lambda: None)]
# Picture passes: the same moves again for the screenshots and the frame sequence
steps += [(0.0, lambda: drive(1.0)), (2.0, shot("carry_walk"))] + frame_seq(0, 10, 0.12) \
    + [(0.0, lambda: drive()), (0.5, s_drop), (1.5, shot("dropped")), (0.0, lambda: S.__setitem__("watch_drop", False)),
       (0.0, s_back_to_start), (2.0, lambda: None)]
steps += [(0.0, lambda: drive(1.0, 0.0, True)), (0.9, s_swing), (0.2, shot("run_swing_a")), (0.25, shot("run_swing_b")), (0.5, s_swing)] \
    + frame_seq(10, 8, 0.1) + [(0.0, lambda: drive()), (1.5, s_back_to_start), (2.0, lambda: None)]
steps += [(0.0, lambda: drive(1.0)), (1.0, s_shove), (0.3, shot("walk_shove")), (1.0, lambda: drive()), (1.0, lambda: None)]
steps += [(0.0, lambda: layer_report("run_swing", 0, True, 550.0)), (0.0, lambda: layer_report("run_swing", 1, True, 550.0)),
          (0.0, lambda: layer_report("walk_shove", 0, True, 250.0)), (0.0, lambda: layer_report("walk_shove", 1, True, 250.0)),
          (0.0, lambda: layer_report("carry_walk", 0, False, 250.0)), (0.0, lambda: layer_report("carry_walk", 1, False, 250.0)),
          (0.0, check_carry), (0.0, s_save)]

T.run("f3_03_upper_body", steps)

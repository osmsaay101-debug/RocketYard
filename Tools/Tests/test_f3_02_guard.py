# F3-02 - ABP_Guard in a 2 player PIE. One guard is followed in both worlds (the server and the client's copy):
#   * patrol and chase: the planted foot's world speed as a share of the guard's ground speed (0 = foot stays put)
#   * trip: Trip -> StandUp -> back on its feet, and the stand-up takes at most 3 s
#   * taser: the shot plays on the upper body slot
# Screenshots and a frame sequence come from the host's camera, which follows the guard.
import os, sys, math, json, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
S = {"seg": None, "samples": {}, "states": {0: [], 1: []}, "upper": {0: 0.0, 1: 0.0}, "clock": 0.0, "guard": None}


def guard_in(k):
    name = S["guard"]
    for g in T.actors(k, unreal.AI_GuardPatrol):
        if g.get_name() == name:
            return g
    return None


def debug_field(s, key):
    for part in s.split(" "):
        if part.startswith(key + "="):
            return part[len(key) + 1:]
    return None


def s_setup():
    for w in T.worlds():
        for a in G.get_all_actors_of_class(w, unreal.Character):
            for m in a.get_components_by_class(unreal.SkeletalMeshComponent):
                m.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    viewer = T.pawn(0)
    guards = T.actors(0, unreal.AI_GuardPatrol)
    T.check("guards are in the map", len(guards) > 0, "count=%d" % len(guards))
    g = min(guards, key=lambda a: (a.get_actor_location() - viewer.get_actor_location()).length())
    S["guard"] = g.get_name()
    T.log("following %s at %s" % (S["guard"], g.get_actor_location()))
    for k in (0, 1):
        a = guard_in(k).mesh.get_anim_instance() if guard_in(k) else None
        T.check("guard uses the ABP_Guard graph (%s)" % T.side(k), a is not None and a.get_class().get_name() == "ABP_Guard",
                a.get_class().get_name() if a else "none")
    strides = g.mesh.get_anim_instance().get_measured_strides()
    T.log("guard strides (cm/s, left/right touch-down): %s" % [(round(s.speed, 1), round(s.left_plant_phase, 3), round(s.right_plant_phase, 3)) for s in strides])
    # Unarmed viewer camera, a little way off the guard
    viewer.get_tools_component().server_equip_tool_slot(0)
    s_cam()
    unreal.register_slate_post_tick_callback(per_tick)


TRACE = getattr(unreal.TraceTypeQuery, "ECC_VISIBILITY", None) or unreal.TraceTypeQuery.TRACE_TYPE_QUERY1


def blocked(w, a, b, ignore, radius=0.0):
    if radius > 0:
        hit = unreal.SystemLibrary.sphere_trace_single(w, a, b, radius, TRACE, False, ignore, unreal.DrawDebugTrace.NONE, True)
    else:
        hit = unreal.SystemLibrary.line_trace_single(w, a, b, TRACE, False, ignore, unreal.DrawDebugTrace.NONE, True)
    return bool(hit and hit.to_tuple()[0])


def s_cam(dist=650.0):
    """Stands the host where it sees the guard: open ground at about the guard's height, nothing in between."""
    g = guard_in(0)
    w = T.world(0)
    ignore = [T.pawn(0), g] + [p for p in T.actors(0, unreal.CH_Prisoner)]
    o = g.get_actor_location()
    fwd = g.get_actor_forward_vector()
    base = math.degrees(math.atan2(fwd.y, fwd.x))
    for off in (60, -60, 90, -90, 30, -30, 120, -120, 0, 150, -150, 180):
        r = math.radians(base + off)
        for d in (dist, dist * 0.7, dist * 1.3):
            cam = o + unreal.Vector(math.cos(r), math.sin(r), 0) * d
            hit = unreal.SystemLibrary.line_trace_single(w, cam + unreal.Vector(0, 0, 250), cam + unreal.Vector(0, 0, -400), TRACE, False, ignore, unreal.DrawDebugTrace.NONE, True)
            if not (hit and hit.to_tuple()[0]):
                continue
            gz = hit.to_tuple()[4].z
            if abs(gz - (o.z - 90)) > 80:
                continue
            cam.z = gz + 100.0
            if blocked(w, cam + unreal.Vector(0, 0, 60), o + unreal.Vector(0, 0, 20), ignore, 8.0) or blocked(w, o, cam, ignore, 40.0):
                continue
            unreal.RYTestLibrary.move_later(T.pawn(0), cam, 0.0)
            return
    T.log("no clear camera spot near the guard")


def per_tick(dt):
    try:
        S["clock"] += dt
        viewer = T.pawn(0)
        g0 = guard_in(0)
        if viewer and g0:
            eye = viewer.get_actor_location() + unreal.Vector(0, 0, 64)
            T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, g0.get_actor_location() + unreal.Vector(0, 0, -20)))
            # Keep the guard in a good frame: step back in when it walks too far off
            if (viewer.get_actor_location() - g0.get_actor_location()).length() > 1300 and S.get("follow", True):
                s_cam()
        for k in (0, 1):
            g = guard_in(k)
            if not g:
                continue
            a = g.mesh.get_anim_instance()
            st = T.ename(a.get_anim_state()) if a else "?"
            hist = S["states"][k]
            if not hist or hist[-1][0] != st:
                hist.append([st, S["clock"], S["clock"]])
            else:
                hist[-1][2] = S["clock"]
            dbg = a.get_anim_debug_string() if a else ""
            up = float(debug_field(dbg, "Upper") or 0)
            if S.get("tase_t") is not None and S["clock"] >= S["tase_t"]:
                S["upper"][k] = max(S["upper"][k], up)
            if S["seg"]:
                S["samples"].setdefault((S["seg"], k), []).append((
                    S["clock"], g.get_actor_location(), g.mesh.get_socket_location("LeftFoot"),
                    g.mesh.get_socket_location("RightFoot"), dbg, g.get_velocity()))
    except Exception as e:
        S["tick_errors"] = S.get("tick_errors", 0) + 1
        if S["tick_errors"] <= 3:
            T.log("tick error: %s" % e)


def seg(name):
    S["seg"] = name


def slide_report(name, k, min_speed, limit=0.2):
    rows = S["samples"].get((name, k), [])

    def steady(a, b):  # moving, and not turning much between the two frames
        va, vb = a[5], b[5]
        sa, sb = math.hypot(va.x, va.y), math.hypot(vb.x, vb.y)
        if sa < min_speed or sb < min_speed or b[0] <= a[0]:
            return False
        turn = abs((math.degrees(math.atan2(vb.y, vb.x) - math.atan2(va.y, va.x)) + 180) % 360 - 180)
        return turn < 4.0

    pairs = [(rows[i - 1], rows[i]) for i in range(1, len(rows)) if steady(rows[i - 1], rows[i])]
    T.log("%s on %s: %d of %d frame pairs moving steadily" % (name, T.side(k), len(pairs), max(0, len(rows) - 1)))
    if len(pairs) < 15:
        T.check("%s on %s: enough steady frames" % (name, T.side(k)), False, "pairs=%d" % len(pairs))
        return
    ground = sum(math.hypot(b[1].x - a[1].x, b[1].y - a[1].y) for a, b in pairs) / sum(b[0] - a[0] for a, b in pairs)
    planted = []
    for f in (2, 3):
        rel = [r[f].z - r[1].z for r in rows]
        zmin = min(rel)
        for a, b in pairs:
            if a[f].z - a[1].z < zmin + 3.0 and b[f].z - b[1].z < zmin + 3.0:
                planted.append(math.hypot(b[f].x - a[f].x, b[f].y - a[f].y) / (b[0] - a[0]))
    planted.sort()
    med = planted[len(planted) // 2] if planted else -1
    ratio = med / ground if ground > 1 else 1
    T.log("%s on %s: ground %.0f cm/s, planted foot median %.0f cm/s -> slide %.0f%% (%d planted samples); last: %s"
          % (name, T.side(k), ground, med, ratio * 100, len(planted), pairs[-1][1][4]))
    S.setdefault("report", {})["%s_%s" % (name, T.side(k))] = {"ground": round(ground), "planted_median": round(med), "slide": round(ratio, 3)}
    T.check("%s on %s: planted foot slides < %d%% of ground speed" % (name, T.side(k), limit * 100), 0 <= ratio < limit,
            "ground %.0f, foot %.0f, slide %.0f%%" % (ground, med, ratio * 100))


def s_chase():
    # The guard chases the client's prisoner, who stands well away so the chase runs for a while
    g = guard_in(0)
    target = [p for p in T.actors(0, unreal.CH_Prisoner) if p != T.pawn(0)][0]
    fwd = g.get_actor_forward_vector()
    unreal.RYTestLibrary.move_later(target, g.get_actor_location() + fwd * 1800.0 + unreal.Vector(0, 0, 30), 0.0)
    S["chase_target"] = target
    g.provoke_by_prisoner(target)


def s_keep_away():
    # The target keeps a lead so the guard never reaches it during the measured run
    g, t = guard_in(0), S.get("chase_target")
    if g and t and (t.get_actor_location() - g.get_actor_location()).length() < 1000:
        d = t.get_actor_location() - g.get_actor_location()
        d.z = 0
        d = d / max(1.0, d.length())
        unreal.RYTestLibrary.move_later(t, g.get_actor_location() + d * 1600.0 + unreal.Vector(0, 0, 30), 0.0)


def s_trip():
    S["trip_t"] = S["clock"]
    unreal.RYTestLibrary.call_later(guard_in(0), "Multicast_PlayTripAndFall", 0.0)


def s_tase():
    S["tase_t"] = S["clock"]
    unreal.RYTestLibrary.call_later(guard_in(0), "Multicast_PlayTaserZap", 0.0)


def check_trip():
    for k in (0, 1):
        hist = [h for h in S["states"][k] if h[2] >= S["trip_t"] - 0.05]  # includes a trip already under way
        seq = [h[0] for h in hist][:6]
        T.log("trip on %s: %s" % (T.side(k), [(h[0], round(h[1] - S["trip_t"], 2), round(h[2] - h[1], 2)) for h in hist[:6]]))
        ok = "TRIP" in seq and "STAND_UP" in seq and seq.index("TRIP") < seq.index("STAND_UP") and len(seq) > seq.index("STAND_UP") + 1
        T.check("trip: Trip -> StandUp -> on its feet (%s)" % T.side(k), ok, str(seq))
        if ok:
            st = hist[seq.index("STAND_UP")]
            up = st[2] - st[1]
            T.check("guard is up within 3 s of landing (%s)" % T.side(k), up <= 3.0, "stand-up %.2f s" % up)


def check_tase():
    for k in (0, 1):
        T.check("taser shot plays on the upper body (%s)" % T.side(k), S["upper"][k] > 0.5, "max Upper weight %.2f" % S["upper"][k])


def check_acts():
    seen = sorted({h[0] for k in (0, 1) for h in S["states"][k]})
    T.log("states seen: %s" % seen)


def s_save():
    with open(os.path.join(T.CTX["out"], "measurements.json"), "w", encoding="utf-8") as f:
        json.dump({"slide": S.get("report", {}), "states": {T.side(k): S["states"][k] for k in (0, 1)}}, f, indent=1)


def frame_seq(first, n, gap):
    return [(gap, (lambda i=i: T.shot(0, "seq_%02d" % i))) for i in range(first, first + n)]


shot = lambda name: (lambda: T.shot(0, name))
steps = [(3.0, s_setup), (1.5, shot("patrol_start"))]
# Patrol for a while
steps += [(0.0, lambda: seg("patrol")), (3.0, shot("patrol")), (5.0, lambda: seg(None))]
steps += frame_seq(0, 12, 0.1)
# Chase
steps += [(0.0, s_chase), (0.8, lambda: seg("chase"))]
for i in range(6):
    steps += [(0.4, s_keep_away)]
steps += [(0.0, shot("chase"))] + frame_seq(12, 10, 0.1) + [(0.0, lambda: seg(None))]
# Trip while chasing, and the stand-up
steps += [(0.0, lambda: S.__setitem__("follow", False)), (0.0, s_trip), (0.5, shot("trip"))] + frame_seq(22, 12, 0.2) \
    + [(0.4, shot("stand_up")), (1.0, shot("stand_up_late")), (2.5, shot("back_up")), (0.0, lambda: S.__setitem__("follow", True))]
# Taser shot
steps += [(1.0, s_tase), (0.25, shot("tase")), (1.5, lambda: None)]
steps += [(0.0, lambda: slide_report("patrol", 0, 120.0)), (0.0, lambda: slide_report("patrol", 1, 120.0)),
          (0.0, lambda: slide_report("chase", 0, 300.0)), (0.0, lambda: slide_report("chase", 1, 300.0)),
          (0.0, check_trip), (0.0, check_tase), (0.0, check_acts), (0.0, s_save)]

T.run("f3_02_guard", steps)

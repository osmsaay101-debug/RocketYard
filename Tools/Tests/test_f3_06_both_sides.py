# F3-06 - each side sees the other's animations: in a 2 player PIE the host's prisoner and then the client's prisoner
# walk, swing a tool while walking and jump, and the OTHER machine's copy of that prisoner must show the same thing
# (walk cycle at walking speed, upper-body swing on the walking legs, airborne state). Guards are compared too:
# their state on the client must match the server's. All animation comes from the anim graph (no PlayAnimation).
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


import re


def parse(dbg):
    m = {k: v for k, v in re.findall(r"(\w+)=([^ ]+)", dbg or "")}
    return {"state": m.get("State"), "speed": float(m.get("Speed", 0)), "upper": float(m.get("Upper", 0))}


def per_tick(dt):
    S["clock"] += dt
    try:
        me = T.pawn(SUBJECT)
        if me is None:
            return
        if S["drive"] is not None:
            me.add_movement_input(S["drive"], 1.0, True)
        if "yaw" in S:
            T.pc(SUBJECT).set_control_rotation(unreal.Rotator(0.0, -8.0, S["yaw"]))
        if S.get("rec") is not None:
            other = 1 - SUBJECT
            S["rec"].append((S["clock"], parse(anim(other).get_anim_debug_string()), parse(anim(SUBJECT).get_anim_debug_string())))
    except Exception as e:
        T.log("tick error: %s" % e)


def set_subject(k):
    def go():
        global SUBJECT, VIEWER
        SUBJECT, VIEWER = k, 1 - k
        S["drive"] = None
        # The subject goes to the start of the open path, the other prisoner stands aside
        d = S["dir"]
        right = unreal.Vector(-d.y, d.x, 0)
        unreal.RYTestLibrary.move_later(host_in(0), S["start"] + unreal.Vector(0, 0, 5), 0.0)
        other_server = [a for a in T.actors(0, unreal.CH_Prisoner) if a != host_in(0)][0]
        unreal.RYTestLibrary.move_later(other_server, S["start"] + right * 400.0 + unreal.Vector(0, 0, 5), 0.0)
    return go


def start_rec():
    S["rec"] = []


def walk():
    S["drive"] = S["dir"]


def swing():
    unreal.RYTestLibrary.call_later(host_in(0).get_tools_component(), "Multicast_PlayToolSwing false", 0.0)


def jump():
    S["drive"] = None
    T.pawn(SUBJECT).jump()


def judge(label):
    def go():
        rec = S["rec"]
        S["rec"] = None
        who = "host's prisoner seen by the client" if SUBJECT == 0 else "client's prisoner seen by the host"
        walking = [r for r in rec if r[2]["state"] == "Locomotion" and r[2]["speed"] > 250]
        seen = [r for r in walking if r[1]["state"] == "Locomotion" and r[1]["speed"] > 200]
        T.check("%s: walking shows the walk cycle" % who, len(walking) >= 10 and len(seen) >= 0.8 * len(walking),
                "%d of %d walking frames" % (len(seen), len(walking)))
        sw = [r for r in rec if r[1]["upper"] > 0.5]
        T.check("%s: tool swing plays on the upper body while walking" % who,
                len(sw) >= 5 and all(r[1]["state"] == "Locomotion" for r in sw) and max(r[1]["speed"] for r in sw) > 200,
                "%d frames with the swing, speeds %s" % (len(sw), sorted(set(int(r[1]["speed"]) for r in sw))[-3:] if sw else []))
        air = [r for r in rec if r[1]["state"] in ("JumpStart", "InAir")]
        T.check("%s: the jump is seen" % who, len(air) >= 3, "%d airborne frames, states %s" % (len(air), sorted(set(r[1]["state"] for r in rec))))
        S["result"][label] = [(round(t, 3), o, s) for t, o, s in rec]
    return go


def check_guards():
    pairs = 0
    agree = 0
    for g0 in T.actors(0, unreal.AI_GuardPatrol):
        for g1 in T.actors(1, unreal.AI_GuardPatrol):
            if (g0.get_actor_location() - g1.get_actor_location()).length() < 60:
                a0, a1 = parse(g0.mesh.get_anim_instance().get_anim_debug_string()), parse(g1.mesh.get_anim_instance().get_anim_debug_string())
                pairs += 1
                agree += 1 if (a0["state"] == a1["state"] and abs(a0["speed"] - a1["speed"]) < 80) else 0
                T.log("guard %s: server %s / client %s" % (g0.get_name(), a0, a1))
    T.check("guards look the same on both machines", pairs >= 1 and agree >= pairs - 1, "%d of %d guards agree" % (agree, pairs))
    for k in (0, 1):
        for g in T.actors(k, unreal.AI_GuardPatrol):
            T.check("guard %s uses the anim graph (world %d)" % (g.get_name(), k),
                    g.mesh.get_animation_mode() == unreal.AnimationMode.ANIMATION_BLUEPRINT, str(g.mesh.get_animation_mode()))
    for k in (0, 1):
        for p in T.actors(k, unreal.CH_Prisoner):
            T.check("prisoner %s uses the anim graph (world %d)" % (p.get_name(), k),
                    p.mesh.get_animation_mode() == unreal.AnimationMode.ANIMATION_BLUEPRINT, str(p.mesh.get_animation_mode()))


S["result"] = {}
steps = [(3.0, s_setup), (0.0, check_guards)]
for k in (0, 1):
    steps += [(0.0, set_subject(k)), (1.5, start_rec), (0.0, walk), (1.2, swing), (1.5, jump), (1.5, judge("subject %d" % k))]
steps += [(0.0, lambda: T.CTX["out"] and json.dump(S["result"], open(os.path.join(T.CTX["out"], "measurements.json"), "w"), default=str))]

T.run("f3_06_both_sides", steps)

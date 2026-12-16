# F3 exit test - 2 player PIE, the whole move set on one prisoner while the other machine films it:
#   walk -> run -> jump -> land -> walk while swinging the pickaxe -> tased -> stand up.
# F3EXIT_PERFORMER=1 (default): the client's prisoner moves, the host films it (host_view.mp4).
# F3EXIT_PERFORMER=0: the host's prisoner moves, the client films it (client_view.mp4).
# Besides the frames, the watching machine's animation states are recorded every frame and checked in order.
import os, sys, math, json, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
TRACE = getattr(unreal.TraceTypeQuery, "ECC_VISIBILITY", None) or unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
PERFORMER = int(os.environ.get("F3EXIT_PERFORMER", "1"))
VIEWER = 1 - PERFORMER
SERVER = 0
S = {"drive": None, "sprint": False, "clock": 0.0, "rec": [], "frames": 0}


def performer():
    return T.pawn(PERFORMER)


def copy_in(k):
    """The performing prisoner as seen in world k."""
    me = performer()
    if k == PERFORMER:
        return me
    name = me.player_state.get_player_name() if me and me.player_state else None
    for a in T.actors(k, unreal.CH_Prisoner):
        if a != T.pawn(k) and a.player_state and a.player_state.get_player_name() == name:
            return a
    return None


def trace(w, a, b, ignore):
    hit = unreal.SystemLibrary.line_trace_single(w, a, b, TRACE, False, ignore, unreal.DrawDebugTrace.NONE, True)
    if hit and hit.to_tuple()[0]:
        return hit.to_tuple()
    return None


def ground_z(w, x, y, z_from, ignore):
    h = trace(w, unreal.Vector(x, y, z_from + 300), unreal.Vector(x, y, z_from - 1500), ignore)
    return h[4].z if h else None  # impact point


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
    d = S["dir"]
    right = unreal.Vector(-d.y, d.x, 0)
    cam = S["start"] + d * along + right * side
    gz = ground_z(T.world(SERVER), cam.x, cam.y, S["start"].z, [T.pawn(0), copy_in(0)])
    if gz is not None:
        cam.z = gz + 95.0
    # The viewer's prisoner is moved on the server (it owns positions)
    target = T.pawn(VIEWER) if VIEWER == SERVER else copy_in_viewer_on_server()
    unreal.RYTestLibrary.move_later(target, cam, 0.0)


def copy_in_viewer_on_server():
    v = T.pawn(VIEWER)
    name = v.player_state.get_player_name() if v and v.player_state else None
    for a in T.actors(SERVER, unreal.CH_Prisoner):
        if a.player_state and a.player_state.get_player_name() == name:
            return a
    return None


def s_setup():
    w = T.world(SERVER)
    p = copy_in(SERVER)
    ignore = [T.pawn(0), p]
    origins = [p.get_actor_location(), T.pawn(0).get_actor_location()] + [a.get_actor_location() for a in G.get_all_actors_of_class(w, unreal.PlayerStart)]
    best = None
    for o in origins:
        b = best_line(w, o, ignore)
        if b and (best is None or b[0] > best[0]):
            best = b
    _, yaw, free, flat, d, o = best
    S["dir"], S["start"], S["yaw"] = d, o, float(yaw)
    T.log("performer: %s prisoner; path yaw %d, %.0f cm free" % ("client's" if PERFORMER == 1 else "host's", yaw, free))
    T.check("open straight path (>= 1500 cm)", free >= 1500.0, "%.0f" % free)
    unreal.register_slate_post_tick_callback(per_tick)


def s_capture_on():
    if VIEWER == 1:
        capture_client_view("warmup")


def s_start():
    unreal.RYTestLibrary.move_later(copy_in(SERVER), S["start"] + unreal.Vector(0, 0, 5.0), 0.0)
    T.pc(PERFORMER).set_control_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]))
    unreal.RYTestLibrary.call_later(performer().get_tools_component(), "Server_EquipToolSlot 1", 0.0)
    unreal.RYTestLibrary.call_later(T.pawn(VIEWER).get_tools_component(), "Server_EquipToolSlot 0", 0.0)
    s_cam(-80.0, 470.0)


def per_tick(dt):
    S["clock"] += dt
    try:
        me = performer()
        if S["drive"] is not None and me:
            me.add_movement_input(S["drive"], 1.0, True)
        cam, seen = T.pawn(VIEWER), copy_in(VIEWER)
        if cam and seen:
            eye = cam.get_actor_location() + unreal.Vector(0, 0, 64)
            T.pc(VIEWER).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, seen.get_actor_location() + unreal.Vector(0, 0, -20)))
            if S.get("recording"):
                dbg = seen.mesh.get_anim_instance().get_anim_debug_string()
                st = dbg.split("State=")[1].split(" ")[0]
                up = float(dbg.split("Upper=")[1].split(" ")[0])
                S["rec"].append((round(S["clock"], 3), st, round(math.hypot(seen.get_velocity().x, seen.get_velocity().y), 0), up, S.get("phase", "")))
        if S.get("cap") is not None:
            v = T.pawn(1)
            S["cap"].set_actor_location_and_rotation(v.get_actor_location() + unreal.Vector(0, 0, 64), T.pc(1).get_control_rotation(), False, True)
    except Exception as e:
        T.log("tick error: %s" % e)


def phase(name, drive=None, sprint=None):
    def go():
        S["phase"] = name
        if drive == "fwd":
            S["drive"] = S["dir"]
        elif drive == "back":
            S["drive"] = S["dir"] * -1.0
            T.pc(PERFORMER).set_control_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"] + 180.0))
        elif drive == "stop":
            S["drive"] = None
        if sprint is not None and sprint != S["sprint"]:
            unreal.RYTestLibrary.call_later(performer(), "Debug_SetSprintKey %s" % ("true" if sprint else "false"), 0.0)
            S["sprint"] = sprint
        S["recording"] = True
    return go


def jump():
    unreal.RYTestLibrary.call_later(performer(), "Jump", 0.0)
    unreal.RYTestLibrary.call_later(performer(), "StopJumping", 0.3)


def swing():
    unreal.RYTestLibrary.call_later(performer().get_tools_component(), "Server_SwingTool", 0.0)


def tase():
    S["phase"] = "tased"
    copy_in(SERVER).apply_taser_stun(3.5)


def follow():
    """Keeps the filming prisoner about 5 m to the side of the performer, a little behind it."""
    p = copy_in(SERVER).get_actor_location()
    d = S["dir"]
    right = unreal.Vector(-d.y, d.x, 0)
    along = (p - S["start"]).dot(d)
    cam = S["start"] + d * (along - 80.0) + right * 470.0
    gz = ground_z(T.world(SERVER), cam.x, cam.y, S["start"].z, [T.pawn(0), copy_in(0)])
    if gz is not None:
        cam.z = gz + 95.0
    target = T.pawn(VIEWER) if VIEWER == SERVER else copy_in_viewer_on_server()
    if (target.get_actor_location() - cam).length() > 120.0:
        unreal.RYTestLibrary.move_later(target, cam, 0.0)


def capture_client_view(name):
    """Screenshots only see the host's window, so the client's view is rendered by a scene capture placed at its camera."""
    w = T.world(1)
    if S.get("cap") is None:
        cap = unreal.RYTestLibrary.spawn_actor_for_test(T.pawn(1), unreal.SceneCapture2D, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        rt = unreal.RenderingLibrary.create_render_target2d(w, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        c = cap.capture_component2d
        c.set_editor_property("texture_target", rt)
        c.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        # Every frame, so auto exposure settles like a real camera; the client's own body is left out
        c.set_editor_property("capture_every_frame", True)
        c.set_editor_property("always_persist_rendering_state", True)
        c.set_editor_property("fov_angle", 90.0)
        c.hide_actor_components(T.pawn(1), True)
        S["cap"], S["rt"] = cap, rt
    out = T.CTX.get("out")
    if out:
        unreal.RenderingLibrary.export_render_target(w, S["rt"], out, "client_%s.png" % name)


def frame():
    name = "f%03d" % S["frames"]
    T.shot(0, name)
    if VIEWER == 1:
        capture_client_view(name)
    S["frames"] += 1
    if S["frames"] % 3 == 0:
        follow()


def filmed(seconds, every=0.2, also=None):
    """Steps that take a frame every `every` seconds for `seconds`; `also` maps a frame index to an action."""
    out = []
    n = int(round(seconds / every))
    for i in range(n):
        out.append((every if i else 0.0, frame))
        if also and i in also:
            out.append((0.0, also[i]))
    return out


def check_sequence():
    rec = S["rec"]
    out = T.CTX.get("out")
    if out:
        json.dump(rec, open(os.path.join(out, "states.json"), "w"))
    side = "host" if VIEWER == 0 else "client"

    def in_phase(name):
        return [r for r in rec if r[4] == name]

    walk = [r[2] for r in in_phase("walk")][10:]
    run = [r[2] for r in in_phase("run")][15:]
    T.check("%s sees a walk (about 340 cm/s)" % side, walk and 300 <= sorted(walk)[len(walk) // 2] <= 380, "median %s" % (sorted(walk)[len(walk) // 2] if walk else None))
    T.check("%s sees a run (about 640 cm/s)" % side, run and 560 <= sorted(run)[len(run) // 2] <= 700, "median %s" % (sorted(run)[len(run) // 2] if run else None))
    js = [r[1] for r in in_phase("jump")]
    order = []
    for s in js:
        if not order or order[-1] != s:
            order.append(s)
    T.log("jump states seen on the %s: %s" % (side, order))
    want = ["InAir", "Land", "Locomotion"]
    it = iter(order)
    T.check("%s sees jump -> in air -> land -> locomotion" % side, ("JumpStart" in order or "InAir" in order) and all(any(s == w for s in it) for w in want), str(order))
    sw = in_phase("swing walk")
    swinging_moving = [r for r in sw if r[3] > 0.3 and r[2] > 150]
    T.check("%s sees the pickaxe swing while walking (upper body on, legs moving)" % side, len(swinging_moving) >= 5, "%d frames" % len(swinging_moving))
    ts = [r[1] for r in in_phase("tased")]
    order = []
    for s in ts:
        if not order or order[-1] != s:
            order.append(s)
    T.log("tased states seen on the %s: %s" % (side, order))
    it = iter(order)
    T.check("%s sees tased: fall -> lying -> get up -> locomotion" % side, all(any(s == w for s in it) for w in ["KnockFall", "KnockLying", "KnockGetUp", "Locomotion"]), str(order))


steps = [(3.0, s_setup), (0.0, s_start), (0.5, s_capture_on), (2.0, lambda: None)]
steps += [(0.0, phase("walk", "fwd", False))] + filmed(1.6)
steps += [(0.0, phase("run", "fwd", True))] + filmed(1.4)
steps += [(0.0, phase("jump", "fwd", True)), (0.0, jump)] + filmed(1.6)
steps += [(0.0, phase("swing walk", "back", False))] + filmed(2.4, also={0: swing, 4: swing, 8: swing})
steps += [(0.0, phase("stop", "stop", False))] + filmed(0.4)
steps += [(0.0, tase)] + filmed(5.0)
steps += [(0.0, check_sequence)]

T.run("f3_exit", steps)

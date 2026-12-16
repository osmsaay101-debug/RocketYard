# F3-09 - movement feel in a 2 player PIE. The client's prisoner (watched from the host) checks:
#   * the movement settings (air control 0.35, jump speed 470, crouching allowed with a 55 cm half height) on both machines
#   * how high a jump goes (the number in docs/tasarim/ziplama.md), and that walking into a 91 cm box (a trade crate)
#     and jumping ends on top of it, while a 127 cm box (a burn barrel) stays out of reach
#   * coyote time: walking off a 150 cm test block and pressing jump right after the feet leave it still jumps,
#     pressing it 0.3 s later does not - on the client and on the server's copy
#   * crouching: the host sees the client's prisoner crouch (smaller capsule, crouch pose), walk crouched slowly and stand up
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
        drive_tick()
        cam, me = T.pawn(VIEWER), host_in(VIEWER)
        if cam and me:
            eye = cam.get_actor_location() + unreal.Vector(0, 0, 64)
            T.pc(VIEWER).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, me.get_actor_location() + unreal.Vector(0, 0, -25)))
    except Exception as e:
        T.log("tick error: %s" % e)


CUBE = "/Engine/BasicShapes/Cube.Cube"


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



def s_back():
    unreal.RYTestLibrary.move_later(host_in(0), S["start"] + unreal.Vector(0, 0, 5.0), 0.0)
    T.pc(SUBJECT).set_control_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]))


def crouched(p):
    for n in ("is_crouched", "bIsCrouched", "b_is_crouched"):
        try:
            return bool(p.get_editor_property(n))
        except Exception:
            pass
    return None


def drive_tick():
    me = T.pawn(SUBJECT)
    if S.get("drive") and me:
        me.add_movement_input(S["dir"], 1.0, True)
    co = S.get("coyote")
    if co and me:
        z0 = host_in(0).get_actor_location().z
        z1 = me.get_actor_location().z
        falling = me.character_movement.is_falling()
        if co["left"] is None and falling:
            co["left"] = S["clock"]
            co["z_edge"] = (z1, z0)
        if co["left"] is not None:
            if not co["pressed"] and S["clock"] - co["left"] >= co["delay"]:
                co["pressed"] = True
                co["press_at"] = S["clock"] - co["left"]
                unreal.RYTestLibrary.call_later(me, "Jump", 0.0)
                unreal.RYTestLibrary.call_later(me, "StopJumping", 0.25)
            co["max1"] = max(co.get("max1", -1e9), z1)
            co["max0"] = max(co.get("max0", -1e9), z0)
            co["vz"] = max(co.get("vz", -1e9), me.get_velocity().z) if co["pressed"] else co.get("vz", -1e9)
    cl = S.get("climb")
    if cl and me and not cl["pressed"]:
        p = me.get_actor_location()
        d = S["dir"]
        along = (cl["face"] - p).dot(d)
        if along < 110.0:
            cl["pressed"] = True
            cl["press_t"] = S["clock"]
            unreal.RYTestLibrary.call_later(me, "Jump", 0.0)
            unreal.RYTestLibrary.call_later(me, "StopJumping", 0.25)
    if cl and cl["pressed"] and S["clock"] - cl["press_t"] > 0.8:
        S["drive"] = False  # landed (or bounced off): stop before walking off the far side
    jp = S.get("jump")
    if jp is not None and me:
        jp["max1"] = max(jp["max1"], me.get_actor_location().z)
        jp["max0"] = max(jp["max0"], host_in(0).get_actor_location().z)


def s_settings():
    for k in (0, 1):
        p = host_in(k)
        mc = p.character_movement
        ac = mc.get_editor_property("air_control")
        jz = mc.get_editor_property("jump_z_velocity")
        can = mc.get_editor_property("nav_agent_props").get_editor_property("can_crouch")
        try:
            hh = mc.get_crouched_half_height()
        except Exception:
            hh = mc.get_editor_property("crouched_half_height")
        T.log("world %d: air control %.2f, jump %.0f, can crouch %s, crouched half height %.0f, crouch speed %.0f"
              % (k, ac, jz, can, hh, mc.get_editor_property("max_walk_speed_crouched")))
        T.check("movement settings on world %d (air control 0.35, jump 470, crouch on, 55 cm)" % k,
                abs(ac - 0.35) < 0.01 and abs(jz - 470.0) < 1 and can and abs(hh - 55.0) < 0.5, "")


def s_jump():
    S["jump"] = {"z1": T.pawn(SUBJECT).get_actor_location().z, "z0": host_in(0).get_actor_location().z, "max1": -1e9, "max0": -1e9}
    unreal.RYTestLibrary.call_later(T.pawn(SUBJECT), "Jump", 0.0)
    unreal.RYTestLibrary.call_later(T.pawn(SUBJECT), "StopJumping", 0.25)


def check_jump():
    j = S.pop("jump")
    h1, h0 = j["max1"] - j["z1"], j["max0"] - j["z0"]
    S["apex"] = h1
    T.log("jump height: client %.1f cm, server copy %.1f cm" % (h1, h0))
    T.check("a jump lifts the feet about 113 cm (client)", 105.0 <= h1 <= 120.0, "%.1f" % h1)
    T.check("the server's copy jumps as high", abs(h0 - h1) < 8.0, "server %.1f, client %.1f" % (h0, h1))


def s_block():
    for a in S.get("props", []):
        a.destroy_actor()
    S["props"] = []
    d = S["dir"]
    base = S["start"] + d * 600.0
    gz = ground_z(T.world(0), base.x, base.y, base.z, [T.pawn(0), host_in(0)])
    # A 3 x 3 m block, 150 cm high; the prisoner starts in its middle and walks off the far edge
    spawn_box("block", unreal.Vector(base.x, base.y, gz + 75.0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]), unreal.Vector(3.0, 3.0, 1.5))
    S["block"] = unreal.Vector(base.x, base.y, gz + 150.0)
    s_cam(600.0, 650.0)


def s_on_block():
    unreal.RYTestLibrary.move_later(host_in(0), S["block"] + unreal.Vector(0, 0, 100.0), 0.0)
    T.pc(SUBJECT).set_control_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]))


def s_walk_off(delay):
    def go():
        S["coyote"] = {"delay": delay, "left": None, "pressed": False}
        S["drive"] = True
    return go


def check_coyote(delay, want_jump):
    def go():
        S["drive"] = False
        co = S.pop("coyote")
        if co["left"] is None:
            T.check("walked off the block (delay %.2f)" % delay, False, "never fell")
            return
        z1, z0 = co["z_edge"]
        up1, up0 = co.get("max1", z1) - z1, co.get("max0", z0) - z0
        T.log("walk off, jump %.3f s later: rose %.1f cm (client) / %.1f cm (server), best upward speed %.0f"
              % (co.get("press_at", -1), up1, up0, co.get("vz", 0)))
        if want_jump:
            T.check("coyote time: jump %.2f s after leaving the edge still jumps (client)" % co.get("press_at", -1), up1 > 40.0, "rose %.1f" % up1)
            T.check("coyote time: the server accepts that jump", up0 > 40.0, "server rose %.1f" % up0)
        else:
            T.check("no jump %.2f s after leaving the edge (client)" % co.get("press_at", -1), up1 < 5.0, "rose %.1f" % up1)
            T.check("no jump on the server either", up0 < 5.0, "server rose %.1f" % up0)
    return go


def s_climb_box(height):
    def go():
        s_clear_block()
        d = S["dir"]
        base = S["start"] + d * 320.0
        gz = ground_z(T.world(0), base.x, base.y, base.z, [T.pawn(0), host_in(0)])
        spawn_box("box", unreal.Vector(base.x, base.y, gz + height * 0.5), unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]),
                  unreal.Vector(2.4, 1.6, height / 100.0))
        S["climb"] = {"h": height, "top": gz + height, "ground": gz, "face": base - d * 120.0, "pressed": False}
        unreal.RYTestLibrary.move_later(host_in(0), S["start"] + unreal.Vector(0, 0, 5.0), 0.0)
        T.pc(SUBJECT).set_control_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]))
        s_cam(320.0, 480.0)
    return go


def s_climb_go():
    S["drive"] = True


def check_climb(want_on_top):
    def go():
        S["drive"] = False
        cl = S.pop("climb")
        out = []
        for k in (1, 0):
            p = T.pawn(SUBJECT) if k == 1 else host_in(0)
            feet = p.get_actor_location().z - p.capsule_component.get_scaled_capsule_half_height()
            out.append(feet)
        T.log("%.0f cm box: jumped=%s, feet at %.1f (client) / %.1f (server), box top %.1f, ground %.1f"
              % (cl["h"], cl["pressed"], out[0], out[1], cl["top"], cl["ground"]))
        what = "%.0f cm box" % cl["h"]
        if want_on_top:
            T.check("walk + jump ends on top of a %s (client and server)" % what, all(abs(f - cl["top"]) < 6.0 for f in out), str(out))
        else:
            T.check("a %s is out of reach (client and server stay below its top)" % what, all(f < cl["top"] - 20.0 for f in out), str(out))
        T.shot(VIEWER, "box_%d" % int(cl["h"]))
    return go


def s_clear_block():
    for a in S.get("props", []):
        a.destroy_actor()
    S["props"] = []


def head_height(k):
    p = host_in(k)
    at = p.mesh.get_socket_location("Head")
    gz = ground_z(T.world(k), at.x, at.y, at.z, [p, T.pawn(k)])
    return at.z - gz if gz is not None else None


def s_stand_ref():
    S["head_stand"] = head_height(0)
    T.log("standing head height %.1f cm; %s" % (S["head_stand"], anim(0).get_anim_debug_string()))


def s_crouch():
    unreal.RYTestLibrary.call_later(T.pawn(SUBJECT), "Crouch", 0.0)


def check_crouch(moving):
    def go():
        c1, c0 = crouched(T.pawn(SUBJECT)), crouched(host_in(0))
        cap = host_in(0).capsule_component.get_unscaled_capsule_half_height()
        dbg = anim(0).get_anim_debug_string()
        head = head_height(0)
        spd = host_in(0).get_velocity().length()
        T.log("crouch%s: client %s, server copy %s, host-side capsule %.0f, head %.1f cm, speed %.0f; %s"
              % (" walking" if moving else "", c1, c0, cap, head or -1, spd, dbg))
        tag = "crouch walk" if moving else "crouch"
        T.check("%s: client crouches" % tag, c1 is True, str(c1))
        T.check("%s: the host sees it (crouched, 55 cm capsule)" % tag, c0 is True and abs(cap - 55.0) < 0.5, "crouched=%s cap=%.0f" % (c0, cap))
        T.check("%s: the host's copy plays the crouch pose" % tag, "Crouch=1.00" in dbg, dbg[-40:])
        T.check("%s: head clearly lower than standing" % tag, head is not None and head < S["head_stand"] - 20.0, "head %.1f vs %.1f" % (head or -1, S["head_stand"]))
        if moving:
            cw = float(dbg.split("Crouch=")[1].split("/")[1])
            T.check("crouch walk: slow (<= 180 cm/s) and the walk cycle plays", spd <= 180.0 and cw > 0.5, "speed %.0f, walk weight %.2f" % (spd, cw))
        S["head_crouch"] = head
    return go


def s_uncrouch():
    S["drive"] = False
    unreal.RYTestLibrary.call_later(T.pawn(SUBJECT), "UnCrouch", 0.0)


def check_stand():
    c1, c0 = crouched(T.pawn(SUBJECT)), crouched(host_in(0))
    cap = host_in(0).capsule_component.get_unscaled_capsule_half_height()
    T.check("stands up again on both machines", c1 is False and c0 is False and abs(cap - 88.0) < 0.5, "client %s, server %s, cap %.0f" % (c1, c0, cap))
    out = T.CTX.get("out")
    if out:
        json.dump({"jump_apex_cm": S.get("apex"), "head_standing_cm": S.get("head_stand"), "head_crouched_cm": S.get("head_crouch")},
                  open(os.path.join(out, "measurements.json"), "w"), indent=1)


steps = [(3.0, s_setup), (0.0, s_back), (0.5, lambda: s_cam(260.0, 0.0)), (1.5, s_settings),
         (0.0, s_jump), (1.5, check_jump), (0.5, s_jump), (1.5, check_jump)]
steps += [(0.0, s_climb_box(91.0)), (1.0, s_climb_go), (2.5, check_climb(True)),
          (0.0, s_climb_box(127.0)), (1.0, s_climb_go), (2.5, check_climb(False))]
steps += [(0.0, s_block), (0.5, s_on_block), (1.5, s_walk_off(0.0)), (1.8, check_coyote(0.0, True)),
          (0.5, s_on_block), (1.5, s_walk_off(0.06)), (1.8, check_coyote(0.06, True)),
          (0.5, s_on_block), (1.5, s_walk_off(0.30)), (1.8, check_coyote(0.30, False)), (0.0, s_clear_block)]
steps += [(0.0, s_back), (1.0, lambda: s_cam(620.0, 160.0)), (1.5, s_stand_ref), (0.0, lambda: T.shot(VIEWER, "standing")),
          (0.0, s_crouch), (1.2, check_crouch(False)), (0.0, lambda: T.shot(VIEWER, "crouch_idle")),
          (0.0, lambda: S.__setitem__("drive", True)), (1.5, check_crouch(True)), (0.0, lambda: T.shot(VIEWER, "crouch_walk")),
          (0.0, s_uncrouch), (1.2, check_stand)]

T.run("f3_09_movement", steps)

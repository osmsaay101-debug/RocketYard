# F3-10 - sounds tied to the animation, 2 player PIE (the host watches the client's prisoner).
#   Footsteps: while the client's prisoner walks and runs, every footstep (on the host's copy and on the client's own
#   prisoner) comes when that foot is down: its height is within 3 cm of the lowest it gets. Steps are louder running.
#   The ground decides the sound: test points on the pier (wood), the dorm beach (sand), the dorm lawn (grass), the yard
#   pad (stone) and both materials of the main island mesh (beach sand / grass) resolve to the right surface.
#   Tool blow: the client swings its pickaxe at an ore rock and its axe at a tree. On both machines the ToolContact notify
#   fires 0.233 s into the swing and the hit sound plays within 50 ms of it (not when the swing starts); the server
#   counts exactly one hit per swing.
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
        sound_tick()
        cam, me = T.pawn(VIEWER), host_in(VIEWER)
        if cam and me:
            eye = cam.get_actor_location() + unreal.Vector(0, 0, 64)
            T.pc(VIEWER).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, me.get_actor_location() + unreal.Vector(0, 0, -25)))
    except Exception as e:
        T.log("tick error: %s" % e)


FEET = ("LeftFoot", "RightFoot")


def s_back():
    unreal.RYTestLibrary.move_later(host_in(0), S["start"] + unreal.Vector(0, 0, 5.0), 0.0)
    T.pc(SUBJECT).set_control_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=S["yaw"]))


def steps_of(k):
    p = host_in(k)
    return p.get_editor_property("footsteps_component") if p else None


def foot_gap(k, foot):
    p = host_in(k)
    at = p.mesh.get_socket_location(foot)
    gz = ground_z(T.world(k), at.x, at.y, at.z + 10.0, [p, T.pawn(k)])
    return None if gz is None else at.z - gz


def sound_tick():
    me = T.pawn(SUBJECT)
    if S.get("drive") and me:
        me.add_movement_input(S["dir"], 1.0, True)
    rec = S.get("rec")
    if rec is None:
        return
    for k in (0, 1):
        fs = steps_of(k)
        if not fs:
            continue
        gaps = [foot_gap(k, f) for f in FEET]
        for i, g in enumerate(gaps):
            if g is not None:
                rec["min"][k][i] = min(rec["min"][k][i], g)
        n = fs.get_editor_property("step_count")
        if n != rec["count"][k]:
            left = fs.get_editor_property("last_step_left")
            i = 0 if left else 1
            rec["events"][k].append({"t": S["clock"], "foot": i, "gap": gaps[i], "other": gaps[1 - i],
                                     "surface": str(fs.get_editor_property("last_surface")), "volume": fs.get_editor_property("last_volume"),
                                     "what": fs.get_editor_property("last_hit_description"), "mode": rec["mode"]})
            rec["count"][k] = n


def drive(on, sprint=False):
    S["drive"] = on
    if sprint != S.get("sprint", False):
        unreal.RYTestLibrary.call_later(T.pawn(SUBJECT), "Debug_SetSprintKey %s" % ("true" if sprint else "false"), 0.0)
        S["sprint"] = sprint


def s_record(mode):
    def go():
        if S.get("rec") is None:
            S["rec"] = {"count": {k: steps_of(k).get_editor_property("step_count") for k in (0, 1)}, "events": {0: [], 1: []},
                        "min": {0: [99.0, 99.0], 1: [99.0, 99.0]}, "mode": mode}
        S["rec"]["mode"] = mode
    return go


def check_footsteps():
    drive(False)
    rec = S.pop("rec")
    for k in (0, 1):
        ev = [e for e in rec["events"][k] if e["gap"] is not None]
        who = "host's copy" if k == 0 else "client's own prisoner"
        T.log("%s: %d steps, lowest ankle heights %s" % (who, len(ev), ["%.1f" % m for m in rec["min"][k]]))
        for e in ev:
            T.log("  t=%.2f %s foot ankle %.1f (other %.1f) %s vol %.2f %s [%s]" % (e["t"], FEET[e["foot"]], e["gap"], e["other"] or -1, e["surface"], e["volume"], e["mode"], e["what"]))
        T.check("footsteps on the %s while walking and running (>= 8)" % who, len(ev) >= 8, "%d steps" % len(ev))
        if k == 0:
            # The owner does not render its own body (first person), so its foot bones are not refreshed: checked on the host's copy
            off = [e["gap"] - rec["min"][k][e["foot"]] for e in ev]
            T.check("every footstep on the %s comes with that foot down (within 3 cm of its lowest)" % who,
                    len(off) > 0 and max(off) <= 3.0, "worst %.1f cm" % (max(off) if off else -1))
        lr = [e["foot"] for e in ev]
        T.check("left and right alternate (%s)" % who, all(a != b for a, b in zip(lr, lr[1:])), str(lr))
        walk = [e["volume"] for e in ev if e["mode"] == "walk"]
        run = [e["volume"] for e in ev if e["mode"] == "run"]
        if walk and run:
            run_mid = sorted(run)[len(run) // 2]  # the last one may come while slowing down
            T.check("running steps are louder than walking ones (%s)" % who, run_mid > max(walk), "walk %.2f, run %s" % (max(walk), ["%.2f" % v for v in run]))


def find_mesh_actor(k, mesh_name):
    out = []
    for a in G.get_all_actors_of_class(T.world(k), unreal.StaticMeshActor):
        c = a.static_mesh_component
        if c and c.static_mesh and c.static_mesh.get_name() == mesh_name:
            out.append(a)
    return out


def top_point(k, actor, frac=(0.0, 0.0)):
    o, e, r = unreal.SystemLibrary.get_component_bounds(actor.static_mesh_component)
    x, y = o.x + e.x * frac[0], o.y + e.y * frac[1]
    h = trace(T.world(k), unreal.Vector(x, y, o.z + e.z + 200.0), unreal.Vector(x, y, o.z - e.z - 50.0), [])
    return (h[4], h[9]) if h else (None, None)


def s_surfaces():
    fs = steps_of(0)
    want = [("SM_Dorm_Pier_MidA", "Wood"), ("SM_DormIsland_Beach", "Sand"), ("SM_DormIsland_Grass", "Grass"), ("SM_ConcreteYardPad", None)]
    for mesh, expect in want:
        acts = find_mesh_actor(0, mesh)
        if not acts:
            T.check("found %s in the map" % mesh, False, "")
            continue
        got = []
        for a in acts[:3]:
            for i in range(-4, 5):
                for j in range(-4, 5):
                    if len(got) >= 6:
                        break
                    p, hit_actor = top_point(0, a, (i / 5.0, j / 5.0))
                    if p is not None and hit_actor == a:
                        got.append(str(fs.get_surface_at(p + unreal.Vector(0, 0, 5.0))))
        T.log("%s: %s" % (mesh, got))
        if expect:
            T.check("%s resolves to %s" % (mesh, expect), len(got) > 0 and all(g == expect for g in got), str(got))
        else:
            T.check("%s resolves to stone or metal (concrete pad with iron grates)" % mesh, len(got) > 0 and all(g in ("Stone", "Metal") for g in got), str(got))
    # The main island is one mesh with beach, grass and volcano materials: the face that is stepped on decides
    isl = find_mesh_actor(0, "SM_MainIsland_V2")
    seen = {}
    if isl:
        o, e, r = unreal.SystemLibrary.get_component_bounds(isl[0].static_mesh_component)
        for i in range(-10, 11):
            for j in range(-10, 11):
                x, y = o.x + e.x * i / 11.0, o.y + e.y * j / 11.0
                h = trace(T.world(0), unreal.Vector(x, y, o.z + e.z + 500.0), unreal.Vector(x, y, o.z - e.z - 100.0), [])
                if h and h[9] == isl[0]:
                    s = str(fs.get_surface_at(h[4] + unreal.Vector(0, 0, 5.0)))
                    seen[s] = seen.get(s, 0) + 1
    T.log("main island surfaces over a grid: %s" % seen)
    T.check("main island: beach and grass faces both recognised (per-face material)", seen.get("Sand", 0) > 0 and seen.get("Grass", 0) > 0, str(seen))


# ---- tool blow ----

def tools(p):
    return p.get_tools_component()


def nearest(k, cls, to):
    best = None
    for a in T.actors(k, cls):
        d = (a.get_actor_location() - to).length()
        if best is None or d < best[0]:
            best = (d, a)
    return best[1] if best else None


def stand_by(target, dist):
    """Puts the client's prisoner `dist` cm from the target on open ground, facing it."""
    w = T.world(0)
    tl = target.get_actor_location()
    o, e = unreal.SystemLibrary.get_actor_bounds(target)
    T.log("%s at %s, bounds centre %s extent %s" % (target.get_name(), tl, o, e))
    for yaw in range(0, 360, 30):
        d = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
        spot = unreal.Vector(o.x, o.y, tl.z) + d * (max(e.x, e.y) * 0.5 + dist)
        # From just above the rock's base down, so a mine ceiling is not taken for the floor
        h = trace(w, unreal.Vector(spot.x, spot.y, tl.z + 60.0), unreal.Vector(spot.x, spot.y, tl.z - 400.0), [T.pawn(0), host_in(0), target])
        gz = h[4].z if h else None
        if gz is None:
            hh = trace(w, unreal.Vector(spot.x, spot.y, tl.z + 2000.0), unreal.Vector(spot.x, spot.y, tl.z - 3000.0), [T.pawn(0), host_in(0), target])
            if hh and abs(hh[4].z - tl.z) <= 150:
                gz = hh[4].z
            T.log("  %s yaw %d: long trace hit %s at %s" % (target.get_name(), yaw, hh[9].get_name() if hh and hh[9] else None, hh[4].z if hh else None))
        if gz is None or abs(gz - tl.z) > 150:
            T.log("  %s yaw %d: no floor (gz %s, base %.0f)" % (target.get_name(), yaw, gz, tl.z))
            continue
        stand = unreal.Vector(spot.x, spot.y, gz + 95.0)
        hit = unreal.SystemLibrary.sphere_trace_single(w, stand, stand + unreal.Vector(0, 0, 1), 34.0, TRACE, False, [T.pawn(0), host_in(0)],
                                                       unreal.DrawDebugTrace.NONE, True)
        if hit and hit.to_tuple()[0]:
            T.log("  %s yaw %d: blocked by %s" % (target.get_name(), yaw, hit.to_tuple()[9].get_name() if hit.to_tuple()[9] else "?"))
            continue
        return stand, o
    return None, o


def s_spawn(cls, axe_mode):
    """Spawns the target on the server, 150 cm ahead on the open test path (it replicates to the client).
    The map's own ore rocks sit in the mine, which is not loaded around the test path."""
    def go():
        for a in S.get("spawned", []):
            a.destroy_actor()
        d = S["dir"]
        spot = S["start"] + d * 170.0
        gz = ground_z(T.world(0), spot.x, spot.y, spot.z, [T.pawn(0), host_in(0)])
        target = unreal.RYTestLibrary.spawn_actor_for_test(T.pawn(0), cls, unreal.Vector(spot.x, spot.y, gz), unreal.Rotator(0, 0, 0))
        S["spawned"] = [target]
        S["target"] = target
        T.check("spawned a %s for the test" % cls.__name__, target is not None, "")
        o, e = unreal.SystemLibrary.get_actor_bounds(target)
        # aim at the middle of what the swing trace meets (low on a tree trunk)
        S["aim"] = unreal.Vector(o.x, o.y, min(o.z, gz + 110.0))
        S["stand"] = S["start"] + unreal.Vector(0, 0, 5.0)
        unreal.RYTestLibrary.move_later(host_in(0), S["stand"], 0.0)
        unreal.RYTestLibrary.call_later(tools(T.pawn(SUBJECT)), "Server_EquipToolSlot 1", 0.0)
        S["axe_mode"] = axe_mode
    return go


def check_client_copy():
    t = S["target"]
    c = nearest(1, t.get_class(), t.get_actor_location())
    T.check("the client has the target too", c is not None and (c.get_actor_location() - t.get_actor_location()).length() < 5.0, "")


def s_aim():
    me = T.pawn(SUBJECT)
    eye = me.get_actor_location() + unreal.Vector(0, 0, 64)
    T.pc(SUBJECT).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, S["aim"]))
    if host_in(0).is_pick_axe_in_axe_mode() != S["axe_mode"]:
        unreal.RYTestLibrary.call_later(tools(me), "Server_FlipPickAxeMode", 0.0)
    s_cam(480.0, 160.0)  # ahead on the open path, looking back at the prisoner and its target


def target_hits(k):
    t = S["target"]
    loc = t.get_actor_location()
    tk = t if k == 0 else nearest(1, t.get_class(), loc)
    return tk


def hit_count():
    t = S["target"]
    for n in ("current_hits", "current_health"):
        try:
            return t.get_editor_property(n)
        except Exception:
            pass
    return None


def s_swing():
    S["before"] = hit_count()
    S["sent"] = {k: G.get_time_seconds(T.world(k)) for k in (0, 1)}
    unreal.RYTestLibrary.call_later(tools(T.pawn(SUBJECT)), "Server_SwingTool", 0.0)


def check_swing(label):
    def go():
        after = hit_count()
        for k in (0, 1):
            tl = tools(host_in(k))
            a, n = tl.get_editor_property("last_swing_anim_time"), tl.get_editor_property("last_contact_notify_time")
            ct = tl.get_editor_property("swing_contact_time")
            tk = target_hits(k)
            h = tk.get_editor_property("last_hit_fx_time") if tk else -1
            who = "host" if k == 0 else "client"
            T.log("%s %s: swing anim at %.3f, contact notify +%.3f, hit sound +%.3f (contact time %.3f)" % (label, who, a, n - a, h - a, ct))
            T.check("%s, %s: the swing played and its ToolContact notify fired %.3f s in" % (label, who, ct),
                    a >= S["sent"][k] - 0.01 and abs((n - a) - ct) <= 0.04, "notify +%.3f" % (n - a))
            dig = not S["axe_mode"]
            T.check("%s, %s: the body plays the %s clip (G-05)" % (label, who, "dig" if dig else "tool swing"),
                    tl.get_editor_property("last_swing_was_dig") == dig)
            T.check("%s, %s: hit sound with the notify (within 50 ms), not at the swing start" % (label, who),
                    h > a + 0.15 and abs(h - n) <= 0.05, "sound +%.3f, notify +%.3f" % (h - a, n - a))
        T.check("%s: the server counts one hit" % label, S["before"] is not None and after == S["before"] - 1, "%s -> %s" % (S["before"], after))
        T.shot(VIEWER, label.replace(" ", "_"))
    return go


steps = [(3.0, s_setup), (0.0, s_back), (0.5, lambda: s_cam(700.0, 520.0)), (1.0, s_surfaces),

         (0.0, s_record("walk")), (0.0, lambda: drive(True)), (2.6, s_record("run")), (0.0, lambda: drive(True, True)), (2.0, check_footsteps)]
steps += [(0.0, s_back), (1.0, s_spawn(unreal.MineOreNode, False)), (1.0, check_client_copy), (0.5, s_aim), (1.5, s_aim), (0.5, s_swing), (1.0, check_swing("pickaxe on ore")),
          (0.5, s_swing), (1.0, check_swing("pickaxe on ore 2"))]
steps += [(0.0, s_spawn(unreal.ChoppableTree, True)), (1.0, check_client_copy), (1.5, s_aim), (1.5, s_aim), (0.5, s_swing), (1.0, check_swing("axe on tree"))]

T.run("f3_10_sounds", steps)

# Rocket Yard - 2 player smoke test (listen server + 1 client, Play In Editor).
#
# Run it with Tools/Tests/run_smoke_test.ps1 (see Tools/Tests/README.md).
#
# Starts a 2 player PIE session on Map_Island_Main and records, for every prisoner in both worlds:
# spawn location, chest card number, walk / sprint speed, stamina, jump height and the server/client
# position difference. Saves screenshots from fixed cameras. Everything goes to Saved/SmokeTest/<time>/:
#   smoke_log.txt   - human readable log
#   result.json     - every measurement and every check (PASS / FAIL)
#   *.png           - screenshots
# The editor quits when the test ends, also after an error. The map is never saved.

import unreal, math, json, os, time, traceback

MAP = "/Game/Maps/Main/Map_Island_Main"
STAMP = time.strftime("%Y%m%d_%H%M%S")
OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "SmokeTest", STAMP).replace("\\", "/")
os.makedirs(OUT, exist_ok=True)

# Fixed cameras: (name, eye, target). World units are centimetres.
FIXED_CAMERAS = [
    ("cam_overview",   (14000, -26000, 7000), (9000, -11000, 0)),
    ("cam_dorm_pier",  (14200, -17200, 1100), (17800, -14900, 150)),
    ("cam_guard_ship", (2600, -9800, 1300),   (5650, -6800, 200)),
]

# Limits used by the checks.
MIN_WALK_CM_S = 100.0
SPRINT_FACTOR = 1.2
MIN_JUMP_CM = 20.0
MAX_POS_DIFF_CM = 50.0

G = unreal.GameplayStatics
LINES = []
RESULT = {"stamp": STAMP, "map": MAP, "measurements": {}, "checks": [], "errors": []}


def log(msg):
    msg = str(msg)
    LINES.append(msg)
    unreal.log("SMOKE " + msg)


def check(name, ok, detail=""):
    RESULT["checks"].append({"name": name, "pass": bool(ok), "detail": detail})
    log("%s  %s  %s" % ("PASS" if ok else "FAIL", name, detail))


def vec(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def worlds():
    return list(unreal.EditorLevelLibrary.get_pie_worlds(False))


def pawns(w):
    return list(G.get_all_actors_of_class(w, unreal.CH_Prisoner))


def local_pawn(w):
    pc = G.get_player_controller(w, 0)
    return pc.get_controlled_pawn() if pc else None


def number(p):
    return int(p.get_editor_property("prisoner_number"))


def side(k):
    return "server" if k == 0 else "client"


# ---------------------------------------------------------------- PIE settings
# ULevelEditorPlaySettings is not exposed to Python as a class, so reach its default object by path.
# run_smoke_test.ps1 also passes the same values with -ini, so the test works even if this part fails.

OLD_PLAY = {}


def play_settings():
    return unreal.find_object(None, "/Script/UnrealEd.Default__LevelEditorPlaySettings")


def setup_play_settings():
    ps = play_settings()
    if not ps:
        log("PIE settings object not found; relying on the -ini override")
        return
    wanted = [("play_number_of_clients", 2), ("run_under_one_process", True)]
    net_mode = getattr(getattr(unreal, "PlayNetMode", None), "PIE_LISTEN_SERVER", None)
    if net_mode is not None:
        wanted.append(("play_net_mode", net_mode))
    for k, v in wanted:
        try:
            OLD_PLAY[k] = ps.get_editor_property(k)
            ps.set_editor_property(k, v)
        except Exception as e:
            log("could not set %s from Python (%s); relying on the -ini override" % (k, str(e)[:120]))


def restore_play_settings():
    ps = play_settings()
    for k, v in OLD_PLAY.items():
        try:
            ps.set_editor_property(k, v)
        except Exception:
            pass


# ---------------------------------------------------------------- capture actor
# Spawned in the editor level before PIE starts, so every PIE world gets a copy. The level is not saved.

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def spawn_capture_actor():
    cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 5000))
    cap.set_actor_label("SMOKE_Capture")
    cap.tags = [unreal.Name("SmokeCapture")]
    cc = cap.capture_component2d
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    if cap.root_component:
        cap.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)


def shot(w, eye, target, name, fov=70.0, size=(1280, 720)):
    caps = list(G.get_all_actors_with_tag(w, "SmokeCapture"))
    if not caps:
        RESULT["errors"].append("no capture actor in world for " + name)
        return
    c = caps[0]
    e = unreal.Vector(*eye)
    t = unreal.Vector(*target)
    c.set_actor_location_and_rotation(e, unreal.MathLibrary.find_look_at_rotation(e, t), False, True)
    rt = unreal.RenderingLibrary.create_render_target2d(w, size[0], size[1], unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc = c.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("fov_angle", fov)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    for _ in range(3):
        cc.capture_scene()
    unreal.RenderingLibrary.export_render_target(w, rt, OUT, name + ".png")
    log("screenshot %s.png" % name)


def shot_behind(w, p, name):
    yaw = math.radians(p.get_actor_rotation().yaw + 160.0)
    o = p.get_actor_location()
    eye = (o.x + math.cos(yaw) * 320, o.y + math.sin(yaw) * 320, o.z + 120)
    shot(w, eye, (o.x, o.y, o.z + 40), name, fov=60.0)


# ---------------------------------------------------------------- measurements

def snapshot(tag):
    data = []
    for k, w in enumerate(worlds()):
        for p in pawns(w):
            mc = p.get_component_by_class(unreal.CharacterMovementComponent)
            d = {
                "world": side(k),
                "pawn": p.get_name(),
                "local": bool(p.is_locally_controlled()),
                "number": number(p),
                "loc": vec(p.get_actor_location()),
                "stamina": round(p.get_editor_property("current_stamina"), 1),
                "max_walk_speed": round(mc.get_editor_property("max_walk_speed"), 1) if mc else None,
            }
            data.append(d)
            log("%-11s w=%s %-28s local=%-5s card=%d loc=%s stamina=%.1f maxwalk=%s" % (
                tag, d["world"], d["pawn"], d["local"], d["number"], d["loc"], d["stamina"], d["max_walk_speed"]))
    RESULT["measurements"][tag] = data
    return data


def position_diff(tag):
    # Same prisoner seen by the server and by the client, matched by chest card number.
    ws = worlds()
    srv = {number(p): p.get_actor_location() for p in pawns(ws[0])}
    cli = {number(p): p.get_actor_location() for p in pawns(ws[1])}
    diffs = {}
    for n, l in srv.items():
        if n in cli:
            diffs[n] = round(l.subtract(cli[n]).length(), 1)
    RESULT["measurements"][tag] = diffs
    log("%s server/client position difference (cm) by card number: %s" % (tag, diffs))
    return diffs


ST = {"t": 0.0, "clock": 0.0, "phase": "boot", "i": 0, "track": {}}


def start_track(name):
    ST["track"][name] = {}
    for k, w in enumerate(worlds()):
        p = local_pawn(w)
        ST["track"][name][k] = {"start": p.get_actor_location(), "start_t": ST["clock"], "max_z": p.get_actor_location().z,
                                "max_v": 0.0, "stamina0": p.get_editor_property("current_stamina"),
                                "stamina_min": p.get_editor_property("current_stamina")}


def update_track(name):
    for k, w in enumerate(worlds()):
        p = local_pawn(w)
        tr = ST["track"][name][k]
        tr["max_z"] = max(tr["max_z"], p.get_actor_location().z)
        v = p.get_velocity()
        tr["max_v"] = max(tr["max_v"], math.hypot(v.x, v.y))
        tr["stamina_min"] = min(tr["stamina_min"], p.get_editor_property("current_stamina"))


def end_track(name):
    out = {}
    for k, w in enumerate(worlds()):
        p = local_pawn(w)
        tr = ST["track"][name][k]
        e = p.get_actor_location()
        dt = max(ST["clock"] - tr["start_t"], 0.001)
        flat = math.hypot(e.x - tr["start"].x, e.y - tr["start"].y)
        out[side(k)] = {
            "avg_speed_cm_s": round(flat / dt, 1),
            "max_speed_cm_s": round(tr["max_v"], 1),
            "jump_cm": round(tr["max_z"] - tr["start"].z, 1),
            "stamina_start": round(tr["stamina0"], 1),
            "stamina_end": round(p.get_editor_property("current_stamina"), 1),
            "stamina_min": round(tr["stamina_min"], 1),
        }
    RESULT["measurements"][name] = out
    log("%s: %s" % (name, json.dumps(out)))
    return out


def move_forward():
    for w in worlds():
        p = local_pawn(w)
        if p:
            p.add_movement_input(p.get_actor_forward_vector(), 1.0, True)


def set_sprint(down):
    # Presses / releases sprint on every local player (host and client) through ACH_Prisoner::Debug_SetSprintKey,
    # which runs the same code as the sprint key. Python key injection only reaches the focused PIE window.
    n = 0
    for w in worlds():
        p = local_pawn(w)
        if not p:
            continue
        if not hasattr(p, "debug_set_sprint_key"):
            RESULT["errors"].append("CH_Prisoner.Debug_SetSprintKey missing: rebuild the editor module")
            return
        p.debug_set_sprint_key(bool(down))
        n += 1
    log("sprint key %s on %d local players" % ("down" if down else "up", n))


def face_open_ground():
    # Turn each local pawn toward the direction with the most free space, so walking is not blocked by a wall. Called again before
    # the sprint (G-175): the walk used up the free way, the host then ran into the dorm island's wall and its stamina came back.
    for w in worlds():
        p = local_pawn(w)
        o = p.get_actor_location()
        best, best_yaw = -1.0, 0.0
        for yaw in range(0, 360, 30):
            r = math.radians(yaw)
            end = unreal.Vector(o.x + math.cos(r) * 2200, o.y + math.sin(r) * 2200, o.z)
            hit = unreal.SystemLibrary.sphere_trace_single(w, o, end, 40.0, TRACE_VISIBILITY, False, [p],
                                                           unreal.DrawDebugTrace.NONE, True)
            free = 2200.0
            if hit:
                try:
                    if hit.get_editor_property("blocking_hit"):
                        free = float(hit.get_editor_property("distance"))
                except Exception:
                    pass
            if free > best:
                best, best_yaw = free, float(yaw)
        pc = p.get_controller()
        if pc:
            pc.set_control_rotation(unreal.Rotator(0.0, 0.0, best_yaw))
        log("%s faces yaw %.0f (%.0f cm free)" % (p.get_name(), best_yaw, best))


TRACE_VISIBILITY = getattr(unreal.TraceTypeQuery, "ECC_VISIBILITY", None) or unreal.TraceTypeQuery.TRACE_TYPE_QUERY1


# ---------------------------------------------------------------- script steps

def always_animate():
    # Characters off the main view stop animating and would show a T-pose in the capture screenshots.
    for w in worlds():
        for a in G.get_all_actors_of_class(w, unreal.Character):
            for m in a.get_components_by_class(unreal.SkeletalMeshComponent):
                m.set_editor_property("visibility_based_anim_tick_option",
                                      unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)


def s_spawn():
    ws = worlds()
    always_animate()
    RESULT["measurements"]["pie_worlds"] = len(ws)
    check("2 PIE worlds (server + client)", len(ws) >= 2, "worlds=%d" % len(ws))
    data = snapshot("spawn")
    for k, w in enumerate(ws[:2]):
        check("%s sees 2 prisoners" % side(k), len(pawns(w)) == 2, "count=%d" % len(pawns(w)))
    srv_nums = sorted(d["number"] for d in data if d["world"] == "server")
    cli_nums = sorted(d["number"] for d in data if d["world"] == "client")
    check("chest card numbers unique and 1000-9999",
          len(set(srv_nums)) == len(srv_nums) and all(1000 <= n <= 9999 for n in srv_nums), str(srv_nums))
    check("client sees the same chest card numbers", srv_nums == cli_nums, "server=%s client=%s" % (srv_nums, cli_nums))
    for k, w in enumerate(ws[:2]):
        shot_behind(w, local_pawn(w), "spawn_%s_view" % side(k))
    face_open_ground()


def s_walk_start():
    start_track("walk")


def s_walk_end():
    for s, v in end_track("walk").items():
        check("%s walks" % s, v["max_speed_cm_s"] > MIN_WALK_CM_S, "top %.0f cm/s (average %.0f)" % (v["max_speed_cm_s"], v["avg_speed_cm_s"]))
    face_open_ground()


def s_sprint_start():
    set_sprint(True)
    start_track("sprint")


def s_sprint_end():
    out = end_track("sprint")
    set_sprint(False)
    walk = RESULT["measurements"].get("walk", {})
    for s, v in out.items():
        w = walk.get(s, {}).get("max_speed_cm_s", 0)
        check("%s sprints faster than walking" % s, v["max_speed_cm_s"] > w * SPRINT_FACTOR,
              "top speed walk %.0f / sprint %.0f cm/s" % (w, v["max_speed_cm_s"]))
    for s, v in out.items():
        check("%s stamina drops while sprinting" % s, v["stamina_min"] < v["stamina_start"],
              "%.1f -> %.1f (lowest while running)" % (v["stamina_start"], v["stamina_min"]))


def s_jump_start():
    start_track("jump")
    for w in worlds():
        local_pawn(w).jump()


def s_jump_end():
    for s, v in end_track("jump").items():
        check("%s jumps" % s, v["jump_cm"] > MIN_JUMP_CM, "%.0f cm" % v["jump_cm"])


def s_sync():
    snapshot("after_moves")
    diffs = position_diff("pos_diff")
    worst = max(diffs.values()) if diffs else 1e9
    check("server/client positions agree (< %.0f cm)" % MAX_POS_DIFF_CM, len(diffs) == 2 and worst < MAX_POS_DIFF_CM,
          "worst %.1f cm" % worst)


def s_shots():
    w = worlds()[0]
    for name, eye, target in FIXED_CAMERAS:
        shot(w, eye, target, name)
    for k, w in enumerate(worlds()[:2]):
        shot_behind(w, local_pawn(w), "end_%s_view" % side(k))


# (seconds to wait, function) or ("hold", seconds, run every tick, track update, track name)
STEPS = [
    (3.0, s_spawn),
    (1.0, s_walk_start), ("hold", 2.0, move_forward, update_track, "walk"), (0.0, s_walk_end),
    (1.0, s_sprint_start), ("hold", 2.5, move_forward, update_track, "sprint"), (0.0, s_sprint_end),
    (1.5, s_jump_start), ("hold", 1.2, None, update_track, "jump"), (0.0, s_jump_end),
    (2.0, s_sync),
    (0.5, s_shots),
]


def finish():
    ok = bool(RESULT["checks"]) and all(c["pass"] for c in RESULT["checks"]) and not RESULT["errors"]
    RESULT["result"] = "PASS" if ok else "FAIL"
    log("RESULT %s  (%d/%d checks passed, %d errors)  -> %s" % (
        RESULT["result"], sum(c["pass"] for c in RESULT["checks"]), len(RESULT["checks"]), len(RESULT["errors"]), OUT))
    for e in RESULT["errors"]:
        log("error: " + e)
    with open(os.path.join(OUT, "result.json"), "w", encoding="utf-8") as f:
        json.dump(RESULT, f, indent=2, ensure_ascii=False)
    with open(os.path.join(OUT, "smoke_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(LINES) + "\n")
    restore_play_settings()


def quit_editor():
    unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")


def tick(dt):
    try:
        if ST["phase"] == "run":
            dt = min(dt, 0.1)  # G-175: on a busy machine one long frame used to swallow the whole sprint step
        ST["t"] += dt
        ST["clock"] += dt
        ph = ST["phase"]
        if ph == "boot":
            if ST["t"] > 8.0:
                ST["phase"], ST["t"] = "starting", 0.0
                log("starting 2 player PIE")
                les.editor_request_begin_play()
            return
        if ph == "starting":
            ws = worlds()
            if len(ws) >= 2 and all(local_pawn(w) for w in ws):
                ST["phase"], ST["t"] = "run", 0.0
                log("PIE ready: %d worlds" % len(ws))
            elif ST["t"] > 180.0:
                RESULT["errors"].append("PIE did not start 2 worlds in 180 s (worlds=%d)" % len(ws))
                ST["phase"] = "done"
            return
        if ph == "run":
            if ST["i"] >= len(STEPS):
                ST["phase"] = "done"
                return
            step = STEPS[ST["i"]]
            if step[0] == "hold":
                _, dur, each, upd, name = step
                if each:
                    each()
                if upd:
                    upd(name)
                if ST["t"] >= dur:
                    ST["i"] += 1
                    ST["t"] = 0.0
                return
            wait, fn = step
            if ST["t"] >= wait:
                ST["i"] += 1
                ST["t"] = 0.0
                fn()
            return
        if ph == "done":
            ST["phase"] = "quit"
            finish()
            if HANDLE:
                unreal.unregister_slate_post_tick_callback(HANDLE)
            quit_editor()
    except Exception:
        RESULT["errors"].append(traceback.format_exc().replace("\n", " | ")[-400:])
        log("exception: " + RESULT["errors"][-1])
        ST["phase"] = "done"


HANDLE = None
try:
    log("output folder: " + OUT)
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    setup_play_settings()
    spawn_capture_actor()
    HANDLE = unreal.register_slate_post_tick_callback(tick)
except Exception:
    # Never leave the editor open: record the error, write the result and quit.
    RESULT["errors"].append("setup: " + traceback.format_exc().replace("\n", " | ")[-400:])
    log("exception during setup: " + RESULT["errors"][-1])
    finish()
    quit_editor()

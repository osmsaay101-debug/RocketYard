# Rocket Yard - shared helpers for 2 player PIE tests (listen server + 1 client).
#
# A test file builds a list of steps and calls run(). Each step is (wait_seconds, function) or
# ("until", timeout_seconds, condition_function, label): the runner waits until the condition returns True.
# Results go to Saved/PieTests/<time>_<name>/report.txt (+ screenshots). The editor quits at the end.
#
# Start a test from the repo root (Git Bash) with Tools/Tests/run_pie_test.sh <test file>.

import unreal, os, sys, time, glob, shutil, traceback

G = unreal.GameplayStatics
MAP = "/Game/Maps/Main/Map_Island_Main"
VISIBLE = ("VISIBLE", "HIT_TEST_INVISIBLE", "SELF_HIT_TEST_INVISIBLE")

LINES, CHECKS, ERRORS = [], [], []
CTX = {"out": None, "name": "test", "shots": 0}
PLAYERS = int(os.environ.get("PIE_PLAYERS", "2") or 2)   # host + clients (run_pie_test.sh PIE_PLAYERS)


def log(msg):
    LINES.append(str(msg))
    unreal.log("RYPIE " + str(msg))


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))
    log("%s  %s  %s" % ("PASS" if ok else "FAIL", name, detail))
    return bool(ok)


def ename(v):
    return str(v).split(".")[-1].split(":")[0].strip("<> ")


def side(k):
    return "server" if k == 0 else ("client" if PLAYERS <= 2 else "client%d" % k)


def worlds():
    return list(unreal.EditorLevelLibrary.get_pie_worlds(False))


def world(k):
    return worlds()[k]


def pc(k):
    return G.get_player_controller(world(k), 0)


def pawn(k):
    p = pc(k)
    return p.get_controlled_pawn() if p else None


def gm():
    return G.get_game_mode(world(0))


def gs(k):
    return G.get_game_state(world(k))


def actors(k, cls):
    return list(G.get_all_actors_of_class(world(k), cls))


def give_tools(slot=1):
    """Server: every prisoner has pick, axe, rod and headlamp, the pick in his hands (slot). A new game starts without any of
    them (G-150: they are taken from their stands); the tests are about what comes after that."""
    for p in actors(0, unreal.CH_Prisoner):
        unreal.RYTestLibrary.give_tools_for_test(p)
        p.get_component_by_class(unreal.COMP_PrisonerTools).server_equip_tool_slot(slot)


# ---------------------------------------------------------------- HUD access

def hud(k):
    w = world(k)
    found = []
    for h in unreal.ObjectIterator(unreal.WBP_MainHUDBase):
        try:
            if h.get_world() == w and "Default__" not in h.get_name():
                found.append(h)
        except Exception:
            pass
    on_screen = [h for h in found if h.is_in_viewport()]
    return (on_screen or found or [None])[0]


def widget(k, name, user_widget=None):
    """Find a widget by name under a user widget (default: the HUD of world k). Not cached: rows can be rebuilt."""
    root = user_widget or hud(k)
    if not root:
        return None
    key = root.get_path_name() + "."
    for x in unreal.ObjectIterator(unreal.Widget):
        try:
            if x.get_name() == name and x.get_path_name().startswith(key):
                return x
        except Exception:
            pass
    return None


def text(k, name, user_widget=None):
    w = widget(k, name, user_widget)
    return str(w.get_text()) if w else None


def casino_in(seconds=0.5):
    """Server, at night: the casino ship sails in, whichever boats are tonight's. Its games are open once casino_moored()."""
    voyage = actors(0, unreal.CasinoShipBase)[0].voyage
    for what in ("arrive_seconds", "leave_seconds"):
        voyage.set_editor_property(what, seconds)
    if voyage.get_voyage_state() == unreal.BoatVoyageState.AWAY:
        voyage.start_arrive()


def casino_moored():
    return actors(0, unreal.CasinoShipBase)[0].voyage.is_docked()


def shown(k, name, user_widget=None):
    w = widget(k, name, user_widget)
    return bool(w) and ename(w.get_visibility()) in VISIBLE


def press(k, name, user_widget=None):
    b = widget(k, name, user_widget)
    if not b:
        raise RuntimeError("button not found: " + name)
    b.on_clicked.broadcast()


# ---------------------------------------------------------------- trade window of a ship (G-98)

def open_trade(k, ship):
    """Player k's machine opens the trade window of a ship (its own copy of it), what the server's Client_OpenTradeUI ends in"""
    pc(k).open_trade(ship)


def trade_window(k):
    """Player k's open trade window (black market or night boat); None when there is none on top"""
    w = pc(k).get_top_window()
    return w if isinstance(w, unreal.WBP_TradeWindow) else None


def offer_later(k, ship, item_id, count, asked, to_vault=False):
    """Next tick, outside Python's script guard: what the window's offer button sends. From a client's machine it goes over the network."""
    unreal.RYTestLibrary.call_later(pc(k), "Server_OfferSale %s %s %d %d %s" % (ship.get_path_name(), item_id, count, asked, "true" if to_vault else "false"), 0.0)


# ---------------------------------------------------------------- screenshots (with UI)

def shot(k, name):
    """Asks the viewport of world k for a screenshot with UI. The file is copied into the output folder later."""
    unreal.SystemLibrary.execute_console_command(world(k), "shot showui")
    CTX["shots"] += 1
    CTX.setdefault("shot_names", []).append(name)
    log("screenshot requested: %s" % name)


def _collect_shots():
    src = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.screen_shot_dir()))
    files = sorted(glob.glob(os.path.join(src, "**", "*.png"), recursive=True), key=os.path.getmtime)
    files = [f for f in files if os.path.getmtime(f) >= CTX["t0"]]
    names = CTX.get("shot_names", [])
    for i, f in enumerate(files):
        dst = os.path.join(CTX["out"], "%02d_%s.png" % (i, names[i] if i < len(names) else "extra"))
        shutil.copyfile(f, dst)
    log("screenshots saved: %d (requested %d)" % (len(files), CTX["shots"]))


# ---------------------------------------------------------------- runner

ST = {"phase": "boot", "t": 0.0, "i": 0, "steps": [], "handle": None}


def _finish():
    try:
        _collect_shots()
    except Exception:
        log("could not collect screenshots: " + traceback.format_exc()[-200:])
    ok = bool(CHECKS) and all(c[1] for c in CHECKS) and not ERRORS
    log("RESULT %s  (%d/%d checks passed, %d errors)  -> %s" % (
        "PASS" if ok else "FAIL", sum(c[1] for c in CHECKS), len(CHECKS), len(ERRORS), CTX["out"]))
    for e in ERRORS:
        log("error: " + e)
    with open(os.path.join(CTX["out"], "report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(LINES) + "\n")


def _tick(dt):
    try:
        ST["t"] += dt
        ph = ST["phase"]
        if ph == "boot":
            if ST["t"] > 8.0:
                ST["phase"], ST["t"] = "starting", 0.0
                log("starting %d player PIE" % PLAYERS)
                unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()
            return
        if ph == "starting":
            ws = worlds()
            if len(ws) >= max(2, PLAYERS) and all(G.get_player_controller(w, 0) and G.get_player_controller(w, 0).get_controlled_pawn()
                                    for w in ws) and all(hud(k) for k in range(len(ws))):
                ST["phase"], ST["t"] = "run", 0.0
                log("PIE ready: %d worlds" % len(ws))
                if CTX["tools"]:
                    give_tools()
            elif ST["t"] > 180.0:
                ERRORS.append("PIE did not start %d worlds with a HUD in 180 s (worlds=%d)" % (max(2, PLAYERS), len(ws)))
                ST["phase"] = "done"
            return
        if ph == "run":
            if ST["i"] >= len(ST["steps"]):
                ST["phase"], ST["t"] = "settle", 0.0
                return
            step = ST["steps"][ST["i"]]
            if step[0] == "until":
                _, timeout, cond, label = step
                if cond():
                    log("until '%s' met after %.2f s" % (label, ST["t"]))
                    CTX.setdefault("until", {})[label] = ST["t"]
                    ST["i"] += 1
                    ST["t"] = 0.0
                elif ST["t"] >= timeout:
                    check("until '%s'" % label, False, "not met in %.1f s" % timeout)
                    ST["i"] += 1
                    ST["t"] = 0.0
                return
            wait, fn = step
            if ST["t"] >= wait:
                ST["i"] += 1
                ST["t"] = 0.0
                fn()
            return
        if ph == "settle":
            if ST["t"] > 1.5:  # let the last screenshots reach the disk
                ST["phase"] = "done"
            return
        if ph == "done":
            ST["phase"] = "quit"
            _finish()
            unreal.unregister_slate_post_tick_callback(ST["handle"])
            unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
    except Exception:
        ERRORS.append(traceback.format_exc().replace("\n", " | ")[-600:])
        log("exception: " + ERRORS[-1])
        ST["phase"] = "settle"
        ST["t"] = 0.0


def waited(label):
    return CTX.get("until", {}).get(label)


def run(name, steps, map_path=MAP, tools=True):
    """tools=False: the prisoners start as in a new game, without tools (see give_tools)"""
    CTX["name"], CTX["tools"] = name, tools
    CTX["t0"] = time.time()
    stamp = time.strftime("%Y%m%d_%H%M%S")
    CTX["out"] = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()),
                              "PieTests", stamp + "_" + name).replace("\\", "/")
    os.makedirs(CTX["out"], exist_ok=True)
    ST["steps"] = steps
    try:
        log("output folder: " + CTX["out"])
        unreal.EditorLoadingAndSavingUtils.load_map(map_path)
        ST["handle"] = unreal.register_slate_post_tick_callback(_tick)
    except Exception:
        ERRORS.append("setup: " + traceback.format_exc().replace("\n", " | ")[-600:])
        _finish()
        unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")


# ---------------------------------------------------------------- late join (F4)

def disconnect_client(k=1):
    """Drops client k from the session; its world becomes a standalone copy of the map."""
    log("client %d disconnects" % k)
    unreal.SystemLibrary.execute_console_command(world(k), "disconnect")


def listen_port(default=17777):
    """The port the PIE listen server took (17777 is taken when another editor runs a session: then 17778...)."""
    import re
    path = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_log_dir()), "RocketYard.log")
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            ports = re.findall(r"LogNet: Browse: 127\.0\.0\.1:(\d+)/", f.read())
        return int(ports[0]) if ports else default
    except Exception:
        return default


def reconnect_client(k=1, port=None):
    """Joins the PIE listen server again, as a player who joins late."""
    port = port or listen_port()
    log("client %d joins again (late join) on port %d" % (k, port))
    CTX["rejoin_from_%d" % k] = world(k).get_path_name() + "@%d" % id(world(k))
    CTX["rejoin_old_%d" % k] = world(k)
    unreal.SystemLibrary.execute_console_command(world(k), "open 127.0.0.1:%d" % port)


def client_joined(k=1):
    """True once client k is connected again with a pawn and its HUD."""
    w = world(k)
    if w is None or unreal.SystemLibrary.is_server(w) or w == CTX.get("rejoin_old_%d" % k):
        return False
    p = G.get_player_controller(w, 0)
    pawn_ = p.get_controlled_pawn() if p else None
    return bool(pawn_ and pawn_.player_state and G.get_game_state(w) and hud(k))


# ---------------------------------------------------------------- picture from any world (scene capture)

_CAPS = {}


def capture(k, eye, target, name, hide=None, size=(1280, 720)):
    """Renders what world k shows from `eye` looking at `target` into <out>/<name>.png.
    Screenshots only see the host's window; this works for the client's world too."""
    w = world(k)
    cap = _CAPS.get(k)
    if cap is None or not unreal.SystemLibrary.is_valid(cap) or cap.get_world() != w:
        cap = unreal.RYTestLibrary.spawn_actor_for_test(pawn(k) or pawn(0), unreal.SceneCapture2D, eye, unreal.Rotator(0, 0, 0))
        rt = unreal.RenderingLibrary.create_render_target2d(w, size[0], size[1], unreal.TextureRenderTargetFormat.RTF_RGBA8)
        c = cap.capture_component2d
        c.set_editor_property("texture_target", rt)
        c.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        c.set_editor_property("capture_every_frame", True)
        c.set_editor_property("always_persist_rendering_state", True)
        _CAPS[k] = cap
    c = cap.capture_component2d
    for a in hide or []:
        c.hide_actor_components(a, True)
    cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, target), False, True)
    c.capture_scene()
    unreal.RenderingLibrary.export_render_target(w, c.get_editor_property("texture_target"), CTX["out"], name + ".png")
    log("captured %s from %s" % (name, side(k)))

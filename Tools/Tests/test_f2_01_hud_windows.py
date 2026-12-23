# Rocket Yard - F2-01 HUD window test (listen server + 1 client, Play In Editor).
#
# Opens every HUD window on the server and on the client and records what is visible:
#   inventory -> upgrade workbench (items tab, character tab, back, close) -> pause -> settings -> back
#   -> resume, then the work progress ring, a Danger notification and OpenUpgradeMenu / CloseUpgradeMenu called directly.
# Buttons are pressed by firing their OnClicked event, the same path a mouse click takes.
# It also writes the full widget tree (name, class, visibility, slot layout, brush, text) of both HUDs.
#
# Run the same test on two builds and compare the folders to prove a refactor changed nothing:
#   tree_server.txt / tree_client.txt  - widget tree right after the HUD was built
#   states_server.txt / states_client.txt - visibility of every widget after every step
#   report.txt - PASS / FAIL per check
# Output: Saved/HudWindowTest/<time>_<HUDTEST_TAG>/. The map is never saved. The editor quits at the end.
# Buttons that change saved settings, leave the game or quit (Apply, Quality, Lobby, Quit...) are never pressed.
#
# Start (from the repo root, Git Bash):
#   HUDTEST_TAG=branch "<UE_5.8>/Engine/Binaries/Win64/UnrealEditor.exe" "$PWD/RocketYard.uproject" \
#     "-ExecCmds=py $PWD/Tools/Tests/test_f2_01_hud_windows.py"   (absolute path: a relative one resolves from the engine folder) -RenderOffscreen -unattended -nop4 -nosplash -nosound \
#     "-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.LevelEditorPlaySettings]:PlayNetMode=PIE_ListenServer,[/Script/UnrealEd.LevelEditorPlaySettings]:PlayNumberOfClients=2,[/Script/UnrealEd.LevelEditorPlaySettings]:RunUnderOneProcess=True"

import unreal, os, time, traceback

MAP = "/Game/Maps/Main/Map_Island_Main"
TAG = os.environ.get("HUDTEST_TAG", "run")
STAMP = time.strftime("%Y%m%d_%H%M%S")
OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()),
                   "HudWindowTest", STAMP + "_" + TAG).replace("\\", "/")
os.makedirs(OUT, exist_ok=True)

G = unreal.GameplayStatics
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
LINES, CHECKS, ERRORS = [], [], []
STATES = {0: [], 1: []}

VISIBLE = ("VISIBLE", "HIT_TEST_INVISIBLE", "SELF_HIT_TEST_INVISIBLE")


def log(msg):
    LINES.append(str(msg))
    unreal.log("HUDTEST " + str(msg))


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))
    log("%s  %s  %s" % ("PASS" if ok else "FAIL", name, detail))


def ename(v):
    return str(v).split(".")[-1].split(":")[0].strip("<> ")


def side(k):
    return "server" if k == 0 else "client"


def worlds():
    return list(unreal.EditorLevelLibrary.get_pie_worlds(False))


def local_pawn(w):
    pc = G.get_player_controller(w, 0)
    return pc.get_controlled_pawn() if pc else None


def hud_of(w):
    # WidgetBlueprintLibrary is not exposed to Python here, so walk the live HUD objects, match the world
    # and take the one that is on screen.
    found = []
    for h in unreal.ObjectIterator(unreal.WBP_MainHUDBase):
        try:
            if h.get_world() == w and "Default__" not in h.get_name():
                found.append(h)
        except Exception:
            pass
    on_screen = [h for h in found if h.is_in_viewport()]
    return (on_screen or found or [None])[0]


WIDGETS = {}


def widget_map(hud):
    # Every widget the HUD built has the HUD (through its WidgetTree) in its outer chain.
    key = hud.get_path_name()
    if key not in WIDGETS:
        m = {}
        for x in unreal.ObjectIterator(unreal.Widget):
            try:
                if x.get_path_name().startswith(key + "."):
                    m[x.get_name()] = x
            except Exception:
                pass
        WIDGETS[key] = m
        log("%s: %d widgets under %s" % (hud.get_name(), len(m), key))
    return WIDGETS[key]


def wid(hud, name):
    return widget_map(hud).get(name)


def shown(hud, name):
    w = wid(hud, name)
    return bool(w) and ename(w.get_visibility()) in VISIBLE


def press(hud, name):
    b = wid(hud, name)
    if not b:
        raise RuntimeError("button not found: " + name)
    b.on_clicked.broadcast()


# ---------------------------------------------------------------- widget tree dump

def children(w):
    try:
        return list(w.get_all_children())
    except Exception:
        return []


def prop(o, k):
    try:
        return o.get_editor_property(k)
    except Exception:
        return None


def fmt(v):
    if v is None:
        return "-"
    if isinstance(v, float):
        return "%.2f" % v
    if isinstance(v, unreal.Margin):
        return "(%.1f,%.1f,%.1f,%.1f)" % (v.left, v.top, v.right, v.bottom)
    if isinstance(v, unreal.Vector2D):
        return "(%.2f,%.2f)" % (v.x, v.y)
    if isinstance(v, unreal.LinearColor):
        return "(%.3f,%.3f,%.3f,%.3f)" % (v.r, v.g, v.b, v.a)
    if isinstance(v, unreal.SlateBrush):
        ro = v.get_editor_property("resource_object")
        return "brush[%s %s %s]" % (ro.get_name() if ro else "none", ename(v.get_editor_property("draw_as")),
                                     fmt(v.get_editor_property("image_size")))
    if isinstance(v, unreal.AnchorData):
        o = v.get_editor_property("offsets")
        a = v.get_editor_property("anchors")
        mn, mx = a.get_editor_property("minimum"), a.get_editor_property("maximum")
        return "anchors%s%s off(%.1f,%.1f,%.1f,%.1f) align%s" % (fmt(mn), fmt(mx), o.left, o.top, o.right, o.bottom,
                                                               fmt(v.get_editor_property("alignment")))
    if isinstance(v, unreal.SlateChildSize):
        return "%s:%.2f" % (ename(v.get_editor_property("size_rule")), v.get_editor_property("value"))
    if hasattr(v, "name") and not isinstance(v, (str, int, bool)):
        return ename(v)
    return str(v)


SLOT_PROPS = ["layout_data", "auto_size", "z_order", "padding", "horizontal_alignment", "vertical_alignment",
              "size", "row", "column"]


def describe(w, with_text=True):
    parts = [w.get_name(), w.get_class().get_name(), ename(w.get_visibility()), "op=%.2f" % w.get_render_opacity()]
    s = w.get_editor_property("slot")
    if s:
        sp = ["%s=%s" % (k, fmt(prop(s, k))) for k in SLOT_PROPS if prop(s, k) is not None]
        parts.append("slot[%s %s]" % (s.get_class().get_name(), " ".join(sp)))
    for k in ("brush", "background"):
        b = prop(w, k)
        if b is not None:
            parts.append(fmt(b))
    if isinstance(w, unreal.TextBlock) and with_text:
        f = prop(w, "font")
        parts.append("text=%r size=%s" % (str(w.get_text()), f.get_editor_property("size") if f else "-"))
    return " | ".join(parts)


def walk(w, depth, out, with_text):
    out.append("  " * depth + describe(w, with_text))
    for c in children(w):
        walk(c, depth + 1, out, with_text)


def tree_lines(hud, with_text=True):
    root = wid(hud, "HUDCanvas")
    out = []
    if root:
        walk(root, 0, out, with_text)
    return out


def visibility_lines(hud):
    out = []

    def rec(w, d):
        out.append("  " * d + "%s %s" % (w.get_name(), ename(w.get_visibility())))
        for c in children(w):
            rec(c, d + 1)
    root = wid(hud, "HUDCanvas")
    if root:
        rec(root, 0)
    return out


def record(k, hud, label):
    STATES[k].append("=== " + label)
    STATES[k].extend(visibility_lines(hud))


# ---------------------------------------------------------------- steps (run for server, then client)

def hk(k):
    return hud_of(worlds()[k])


def step_tree(k):
    hud = hk(k)
    check("%s: HUD widget exists" % side(k), hud is not None)
    lines = tree_lines(hud)
    with open(os.path.join(OUT, "tree_%s.txt" % side(k)), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    check("%s: widget tree built" % side(k), len(lines) > 100, "%d widgets" % len(lines))
    check("%s: all windows closed at start" % side(k),
          not any(shown(hud, n) for n in ("InventoryBackdrop", "PauseBackdrop", "UpgradeWorkbenchRoot",
                                          "SplitPopupRoot", "FishPopupRoot")))
    record(k, hud, "start")


def step_inv_open(k):
    hud = hk(k)
    hud.set_inventory_open(True)


def step_inv_check(k):
    hud = hk(k)
    check("%s: inventory opens" % side(k), hud.is_inventory_open() and shown(hud, "InventoryBackdrop"))
    record(k, hud, "inventory open")
    hud.open_upgrade_menu()  # G-91: the bench in the cave opens it, there is no button any more


def step_upg_check(k):
    hud = hk(k)
    check("%s: upgrade workbench takes the inventory's place" % side(k), shown(hud, "UpgradeWorkbenchRoot"))
    check("%s: upgrade items tab shown first" % side(k), shown(hud, "Upg3Col") and not shown(hud, "UpgCharPhCard_Ov"))
    record(k, hud, "upgrade open")
    press(hud, "Btn_UpgTabChar")


def step_upg_char(k):
    hud = hk(k)
    check("%s: upgrade character tab" % side(k), shown(hud, "UpgCharPhCard_Ov") and not shown(hud, "Upg3Col"))
    record(k, hud, "upgrade char tab")
    press(hud, "Btn_UpgTabItems")


def step_upg_items(k):
    hud = hk(k)
    check("%s: upgrade items tab again" % side(k), shown(hud, "Upg3Col") and not shown(hud, "UpgCharPhCard_Ov"))
    record(k, hud, "upgrade items tab")
    press(hud, "Btn_UpgClose")


def step_upg_closed(k):
    hud = hk(k)
    check("%s: upgrade workbench closes" % side(k), not shown(hud, "UpgradeWorkbenchRoot"))
    record(k, hud, "upgrade closed")
    hud.set_inventory_open(False)


def step_inv_closed(k):
    hud = hk(k)
    check("%s: inventory closes" % side(k), not hud.is_inventory_open() and not shown(hud, "InventoryBackdrop"))
    record(k, hud, "inventory closed")
    hud.set_pause_open(True)


def step_pause(k):
    hud = hk(k)
    check("%s: pause menu opens" % side(k), hud.is_pause_open() and shown(hud, "PauseBackdrop")
          and shown(hud, "PauseDossierVBox") and not shown(hud, "PauseSettingsVBox"))
    record(k, hud, "pause open")
    press(hud, "Btn_PauseSettings")


def step_settings(k):
    hud = hk(k)
    check("%s: settings view opens" % side(k), shown(hud, "PauseSettingsVBox") and not shown(hud, "PauseDossierVBox"))
    record(k, hud, "settings open")
    press(hud, "Btn_SetBack")


def step_settings_back(k):
    hud = hk(k)
    check("%s: settings back to pause menu" % side(k), shown(hud, "PauseDossierVBox") and not shown(hud, "PauseSettingsVBox"))
    record(k, hud, "settings back")
    press(hud, "Btn_PauseResume")


def step_resume(k):
    hud = hk(k)
    check("%s: resume closes pause menu" % side(k), not hud.is_pause_open() and not shown(hud, "PauseBackdrop"))
    record(k, hud, "pause closed")
    # Since F2-03 the dig ring has its own call and the hazard stamp comes with a Danger notification
    # (before, both were picked out of the message text).
    hud.show_work_progress(unreal.Text("SAFT %40 / %95"), 0.42)


def step_toast_radial(k):
    hud = hk(k)
    check("%s: dig progress toast shows the ring" % side(k), shown(hud, "RadialProgressRoot"))
    record(k, hud, "toast dig progress")
    hud.show_notification(unreal.Text("GARDIYAN seni gordu"), unreal.NotifySeverity.DANGER, 3.0)


def step_toast_hazard(k):
    hud = hk(k)
    check("%s: hazard toast shows the stamp" % side(k), shown(hud, "HazardStamp_Ov"))
    record(k, hud, "toast hazard")
    hud.open_upgrade_menu()


def step_upg_direct(k):
    hud = hk(k)
    check("%s: OpenUpgradeMenu" % side(k), shown(hud, "UpgradeWorkbenchRoot"))
    record(k, hud, "upgrade open (direct)")
    hud.close_upgrade_menu()


def step_upg_direct_close(k):
    hud = hk(k)
    check("%s: CloseUpgradeMenu" % side(k), not shown(hud, "UpgradeWorkbenchRoot"))
    record(k, hud, "upgrade closed (direct)")


SEQ = [step_tree, step_inv_open, step_inv_check, step_upg_check, step_upg_char, step_upg_items, step_upg_closed,
       step_inv_closed, step_pause, step_settings, step_settings_back, step_resume, step_toast_radial, step_toast_hazard, step_upg_direct,
       step_upg_direct_close]
STEPS = [(2.0 if i == 0 else 0.6, fn, k) for k in (0, 1) for i, fn in enumerate(SEQ)]


# ---------------------------------------------------------------- driver

ST = {"phase": "boot", "t": 0.0, "i": 0}


def finish():
    ok = bool(CHECKS) and all(c[1] for c in CHECKS) and not ERRORS
    log("RESULT %s  (%d/%d checks passed, %d errors)  -> %s" % (
        "PASS" if ok else "FAIL", sum(c[1] for c in CHECKS), len(CHECKS), len(ERRORS), OUT))
    for e in ERRORS:
        log("error: " + e)
    for k in (0, 1):
        with open(os.path.join(OUT, "states_%s.txt" % side(k)), "w", encoding="utf-8") as f:
            f.write("\n".join(STATES[k]) + "\n")
    with open(os.path.join(OUT, "report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(LINES) + "\n")


def tick(dt):
    try:
        ST["t"] += dt
        ph = ST["phase"]
        if ph == "boot":
            if ST["t"] > 8.0:
                ST["phase"], ST["t"] = "starting", 0.0
                log("starting 2 player PIE")
                les.editor_request_begin_play()
            return
        if ph == "starting":
            ws = worlds()
            if len(ws) >= 2 and all(local_pawn(w) for w in ws) and all(hud_of(w) for w in ws):
                ST["phase"], ST["t"] = "run", 0.0
                log("PIE ready: %d worlds" % len(ws))
            elif ST["t"] > 180.0:
                ERRORS.append("PIE did not start 2 worlds with a HUD in 180 s (worlds=%d)" % len(ws))
                ST["phase"] = "done"
            return
        if ph == "run":
            if ST["i"] >= len(STEPS):
                ST["phase"] = "done"
                return
            wait, fn, k = STEPS[ST["i"]]
            if ST["t"] >= wait:
                ST["i"] += 1
                ST["t"] = 0.0
                fn(k)
            return
        if ph == "done":
            ST["phase"] = "quit"
            finish()
            unreal.unregister_slate_post_tick_callback(HANDLE)
            unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
    except Exception:
        ERRORS.append(traceback.format_exc().replace("\n", " | ")[-500:])
        log("exception: " + ERRORS[-1])
        ST["phase"] = "done"


HANDLE = None
try:
    log("output folder: " + OUT)
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    HANDLE = unreal.register_slate_post_tick_callback(tick)
except Exception:
    ERRORS.append("setup: " + traceback.format_exc().replace("\n", " | ")[-500:])
    finish()
    unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")

# F7-09 - what one player's machine draws: the game in a real window (-game, listen server, one player), three
# stretches (day from the pier end, night from the shore with the flashlight on, night on the pier), 15 s each,
# frame rate uncapped (t.MaxFPS 0, no vsync). In the pier stretch 7 bot prisoners (the same pawn class, flashlights
# on) stand on the pier in front of the camera, so the view draws what one player sees with 8 people there at night.
# Player input is ignored, so the real mouse and keys of the machine cannot turn the view.
# Writes Saved/PieTests/f7_09_single_view/results.txt (frame, game thread, draw thread, GPU: average and 95th
# percentile, from "stat unit") and quits.
#   UnrealEditor.exe RocketYard.uproject "/Game/Maps/Main/Map_Island_Main?listen" -game -nosteam -windowed
#       -ResX=1920 -ResY=1080 -nosound "-ExecCmds=py <abs>/Tools/Tests/f7_09_single_view.py"
import os, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
OUT = os.path.join(ROOT, "Saved", "PieTests", "f7_09_single_view")
os.makedirs(OUT, exist_ok=True)
V = unreal.Vector
# places from the F2-12 / F7-07 night views (checked on screen): the pier end looking back at the island, the shore end
# of the pier looking at the boats, the pier looking out to sea
DAY_AT, DAY_LOOK = V(23350, -14900, 450), V(12000, -15400, 700)
SHORE, SHORE_LOOK = V(15350, -14450, 450), V(19500, -14700, 260)
PIER, PIER_LOOK = V(15650, -14900, 520), V(21500, -14900, 260)
S = {"t": 0.0, "step": 0, "samples": None, "log": []}


def world():
    for w in unreal.ObjectIterator(unreal.World):
        if w.get_name() != "Default__World" and unreal.GameplayStatics.get_player_controller(w, 0):
            return w
    return None


def pc():
    return unreal.GameplayStatics.get_player_controller(world(), 0)


def pawn():
    return pc().get_controlled_pawn()


def log(msg):
    S["log"].append(msg)
    unreal.log("[F7-09] " + msg)


def stand(at, look):
    unreal.RYTestLibrary.move_later(pawn(), at, 0.0)
    pc().set_control_rotation(unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 60), look))


def setup():
    w = world()
    for c in ["t.MaxFPS 0", "r.VSync 0"]:
        unreal.SystemLibrary.execute_console_command(w, c)
    pawn().admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    pc().set_ignore_look_input(True)  # the window takes this PC's real mouse and keys; keep the view where the test puts it
    pc().set_ignore_move_input(True)
    gus = unreal.GameUserSettings.get_game_user_settings()
    log("viewport %s, scalability %d, %s" % (unreal.WidgetLayoutLibrary.get_viewport_size(w),
                                             gus.get_overall_scalability_level(), unreal.SystemLibrary.get_rendering_detail_mode()
                                             if hasattr(unreal.SystemLibrary, "get_rendering_detail_mode") else ""))
    stand(DAY_AT, DAY_LOOK)


def night():
    gm = unreal.GameplayStatics.get_game_mode(world())
    gm.advance_phase()
    gm.advance_phase()


def flashlight():
    tools = pawn().get_editor_property("tools_component")
    unreal.RYTestLibrary.give_tools_for_test(pawn())  # G-150: the headlamp is taken at the mine
    if not tools.get_editor_property("flashlight_on"):
        tools.server_toggle_flashlight()
    log("flashlight on: %s" % tools.get_editor_property("flashlight_on"))


def bots():
    cls, me = pawn().get_class(), pawn().get_actor_location()  # the player has landed on the deck by now
    n = 0
    for i in range(7):
        at = V(me.x + 500 + 260 * i, me.y + (180 if i % 2 else -180), me.z + 5)
        rot = unreal.MathLibrary.find_look_at_rotation(at, PIER_LOOK)
        a = unreal.RYTestLibrary.spawn_actor_for_test(pawn(), cls, at, rot)
        S.setdefault("bots", []).append(a)
        tools = a.get_editor_property("tools_component")
        unreal.RYTestLibrary.give_tools_for_test(a)
        tools.server_toggle_flashlight()
        n += bool(tools.get_editor_property("flashlight_on")) and a.get_editor_property("flashlight_beam").is_visible()
    log("bots with the flashlight on: %d of 7" % n)


def begin(name):
    def f():
        for a in S.get("bots", []):
            l = a.get_actor_location()
            log("bot at %.0f %.0f %.0f, drawn %s" % (l.x, l.y, l.z, a.get_editor_property("mesh").was_recently_rendered(0.5)))
        S["samples"], S["name"] = [], name
        unreal.SystemLibrary.execute_console_command(world(), "shot")
        l = pawn().get_actor_location()
        log("%s starts, player at %.0f %.0f %.0f" % (name, l.x, l.y, l.z))
    return f


def end(name):
    def f():
        s = S["samples"]
        S["samples"] = None
        if not s:
            log("%s: no frames" % name)
            return
        def stats(i):
            v = sorted(x[i] for x in s)
            return sum(v) / len(v), v[int(len(v) * 0.95) - 1]
        fr, gt, dr, gpu = stats(0), stats(1), stats(2), stats(4)
        log("%s: %d frames | frame %.2f ms (%.0f FPS), p95 %.2f | game %.2f p95 %.2f | draw %.2f p95 %.2f | GPU %.2f p95 %.2f"
            % (name, len(s), fr[0], 1000.0 / fr[0], fr[1], gt[0], gt[1], dr[0], dr[1], gpu[0], gpu[1]))
        unreal.SystemLibrary.execute_console_command(world(), "shot")
    return f


def done():
    open(os.path.join(OUT, "results.txt"), "w").write("\n".join(S["log"]) + "\n")
    unreal.unregister_slate_post_tick_callback(S["handle"])
    unreal.SystemLibrary.quit_game(world(), None, unreal.QuitPreference.QUIT, False)


# (seconds to wait before, action)
STEPS = [(10.0, setup), (4.0, begin("F7_09_Day")), (15.0, end("F7_09_Day")),
         (0.5, night), (25.0, flashlight), (0.5, lambda: stand(SHORE, SHORE_LOOK)), (4.0, begin("F7_09_Night")),
         (15.0, end("F7_09_Night")), (0.5, lambda: stand(PIER, PIER_LOOK)), (2.0, bots), (4.0, begin("F7_09_NightPier")),
         (15.0, end("F7_09_NightPier")), (1.0, done)]


def tick(dt):
    if S["samples"] is not None:
        u = unreal.RYTestLibrary.get_unit_times_ms()
        S["samples"].append((dt * 1000.0, u.x, u.y, u.z, u.w))
    S["t"] += dt
    while S["step"] < len(STEPS) and S["t"] >= STEPS[S["step"]][0]:
        S["t"] -= STEPS[S["step"]][0]
        fn = STEPS[S["step"]][1]
        S["step"] += 1
        try:
            fn()
        except Exception as e:
            log("error in step %d: %s" % (S["step"], e))


S["handle"] = unreal.register_slate_post_tick_callback(tick)

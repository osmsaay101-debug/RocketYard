# F7-09 - frame time of an 8-player session (host + 7 clients, PIE in one process), measured with Unreal Insights.
# PIE_PLAYERS=8 PIE_TIMEOUT=900 bash Tools/Tests/run_trace_test.sh Tools/Tests/test_f7_09_eight_players.py "F7_09_*"
# Three timing regions, 20 s each:
#   F7_09_Day        day, the 8 prisoners spread over the island (pier, guard ship pier, rocket site, mine, dorm)
#   F7_09_Night      night, boats in, guards with chest lamps, every flashlight on, players spread as by day
#   F7_09_NightPier  night, all 8 on the pier with flashlights on, looking at the boats (the most lights at once)
# The test also writes the frame times it sees (every tick of the editor, all 8 worlds) to frames_<region>.txt.
# One process ticks and draws all 8 worlds and 8 windows, so its frame is the sum of 8 players' frames, not one
# player's; docs/PERFORMANS.md adds it to the one-window measurement (f7_09_single_view.py) for a per-player estimate.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
# places from the F2-12 / F7-07 views, checked on screen to be on land or on the pier: pier (2), pier end, shore end
# of the pier, guard ship pier, rocket site, mine layer 1, dorm corridor
SPOTS = [V(15650, -14900, 450), V(16650, -14900, 450), V(19300, -14900, 450), V(15350, -14450, 450),
         V(3100, -6800, 450), V(-900, 10000, 450), V(-1800, 3200, -160), V(12150, -16700, 640)]
PIER = [V(15650 + 500 * i, -14900 + (120 if i % 2 else -120), 520) for i in range(8)]
LOOK_PIER = V(18150, -14900, 260)
S = {"frames": None, "region": None}


def prisoners():
    return T.actors(0, unreal.CH_Prisoner)


def place(spots, look=None):
    def f():
        ps = prisoners()
        T.log("server has %d prisoners" % len(ps))
        S["placed"] = ps
        for p, at in zip(ps, spots):
            p.admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
            unreal.RYTestLibrary.move_later(p, at, 0.0)
            if look is not None and p.get_controller():
                p.get_controller().set_control_rotation(unreal.MathLibrary.find_look_at_rotation(at, look))
    return f


def where():
    on = [p.get_actor_location() for p in S["placed"]]
    T.log("prisoners at " + ", ".join("%.0f %.0f %.0f" % (l.x, l.y, l.z) for l in on))
    swim = [p for p in S["placed"] if p.get_editor_property("character_movement").is_swimming()]
    T.check("nobody is in the water", not swim, "%d swimming" % len(swim))


def flashlights_on():
    n = 0
    for p in prisoners():
        tools = p.get_editor_property("tools_component")
        if not tools.get_editor_property("flashlight_on"):
            tools.server_toggle_flashlight()
        n += tools.get_editor_property("flashlight_on")
    T.check("all 8 flashlights on", n == 8, "%d" % n)


def begin(name):
    def f():
        unreal.RYTestLibrary.trace_region(name, True)
        S["region"], S["frames"] = name, []
        S["handle"] = unreal.register_slate_post_tick_callback(lambda dt: S["frames"].append(dt))
    return f


def end(name):
    def f():
        unreal.unregister_slate_post_tick_callback(S["handle"])
        unreal.RYTestLibrary.trace_region(name, False)
        fr = sorted(S["frames"])
        with open(os.path.join(T.CTX["out"], "frames_%s.txt" % name), "w") as out:
            out.write("\n".join("%.6f" % x for x in S["frames"]) + "\n")
        if fr:
            avg = sum(fr) / len(fr)
            p95 = fr[int(len(fr) * 0.95) - 1]
            T.log("%s: %d frames, average %.1f ms (%.0f FPS), 95th percentile %.1f ms" % (name, len(fr), avg * 1000, 1 / avg, p95 * 1000))
        T.check("%s measured" % name, len(fr) > 20, "%d frames" % len(fr))
    return f


steps = [(6.0, lambda: T.check("8 players", len(T.worlds()) == 8 and len(prisoners()) == 8,
                               "%d worlds, %d prisoners" % (len(T.worlds()), len(prisoners())))),
         (0.5, place(SPOTS)), (3.0, where), (1.0, begin("F7_09_Day")), (20.0, end("F7_09_Day")),
         (0.2, lambda: T.gm().advance_phase()), (0.5, lambda: T.gm().advance_phase()),
         (3.0, lambda: T.check("night", "NIGHT" in str(T.gs(0).get_editor_property("current_phase")))),
         (0.5, flashlights_on), (0.5, place(SPOTS)), (4.0, begin("F7_09_Night")), (20.0, end("F7_09_Night")),
         (0.5, place(PIER, LOOK_PIER)), (4.0, begin("F7_09_NightPier")), (20.0, end("F7_09_NightPier")),
         (1.0, lambda: None)]
T.run("f7_09_eight_players", steps)

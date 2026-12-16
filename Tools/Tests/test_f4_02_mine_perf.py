# F4-02 - Frame time spikes while digging and placing shoring pieces in the mine stay under 5 ms.
# Both prisoners stand in the mine (both cameras see it). Every frame's time is recorded (one process runs both worlds,
# so each frame includes the server's and the client's work). Spike of an event = worst frame in the 0.3 s after it
# minus the median frame of a quiet stretch before the events.
# F4_02_LABEL=before|after only names the run.
import os, sys, json, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

LABEL = os.environ.get("F4_02_LABEL", "run")
S = {"frames": [], "events": [], "clock": 0.0}
NEIGHBOURS = ((1, 0), (0, 1), (-1, 0), (0, -1))


def grid(k):
    gs = T.actors(k, unreal.VoxelMineGrid)
    return gs[0] if gs else None


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    return found[0] if found else None


def to_world(v):
    return grid(0).get_actor_transform().transform_location(unreal.Vector(*v))


def per_tick(dt):
    S["clock"] += dt
    S["frames"].append((S["clock"], dt * 1000.0))


def dig(points):
    g = grid(0)
    for p in points:
        g.debug_pickaxe_carve_at_local(T.pawn(0), unreal.Vector(*p))


def shaft_cell(z_list):
    return [(x, y, z) for z in z_list for x, y in ((0, 0), (70, 70), (70, -70), (-70, 70), (-70, -70), (0, 95), (0, -95), (95, 0), (-95, 0))]


def side_points(d, z_list=(-290, -370, -450)):
    pts = [(d[0] * a - d[1] * s, d[1] * a + d[0] * s, z) for z in z_list for a in (180, 240, 300, 360) for s in (-70, 0, 70)]
    return pts + pts


def s_setup():
    unreal.register_slate_post_tick_callback(per_tick)
    g = grid(0)
    g.set_editor_property("require_wood_for_support", False)  # placing pieces costs items; only the frame time matters here
    free = [d for d in NEIGHBOURS if not g.is_cell_ore_at(1, 4 + d[0], 4 + d[1])]
    S["cells"] = free[:2]
    T.log("[%s] ore-free cells next to the shaft: %s" % (LABEL, free))
    dig(shaft_cell((-50, -130, -210)))
    dig(shaft_cell((-300, -390, -470)))
    for d in S["cells"]:
        dig(side_points(d))


def s_place_players():
    d = S["cells"][0]
    a = to_world((d[0] * 300, d[1] * 300, -400))
    b = to_world((d[0] * 200 - d[1] * 60, d[1] * 200 + d[0] * 60, -400))
    unreal.RYTestLibrary.move_later(T.pawn(0), a, 0.0)
    unreal.RYTestLibrary.move_later(server_copy_of_client(), b, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), b, 0.0)
    look = unreal.MathLibrary.find_look_at_rotation(a, to_world((0, 0, -400)))
    T.pc(0).set_control_rotation(look)
    T.pc(1).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(b, to_world((0, 0, -400))))
    unreal.SystemLibrary.execute_console_command(T.world(0), "stat unit")


def s_mark_quiet():
    S["quiet_from"] = S["clock"]


def s_quiet_end():
    S["quiet_to"] = S["clock"]


def ev(kind, fn):
    def go():
        S["events"].append((S["clock"], kind))
        fn()
    return go


def dig_one(i):
    def go():
        # deeper into the second cell, one pickaxe hit
        d = S["cells"][1]
        a = 380 + 25 * i
        dig([(d[0] * a, d[1] * a, -370 + (i % 3 - 1) * 60)])
    return go


def place_one():
    unreal.RYTestLibrary.call_later(grid(0), "Interact %s" % T.pc(0).get_path_name(), 0.0)


def check():
    fr = S["frames"]
    quiet = sorted(ms for t, ms in fr if S["quiet_from"] <= t <= S["quiet_to"])
    med = quiet[len(quiet) // 2]
    p95 = quiet[int(len(quiet) * 0.95)]
    T.log("[%s] quiet stretch: %d frames, median %.2f ms, p95 %.2f ms" % (LABEL, len(quiet), med, p95))
    worst = {}
    for t0, kind in S["events"]:
        w = max([ms for t, ms in fr if t0 <= t <= t0 + 0.3] or [0.0])
        worst.setdefault(kind, []).append(round(w - med, 2))
    for kind, sp in worst.items():
        T.log("[%s] %s: %d events, spikes over the median (ms): %s" % (LABEL, kind, len(sp), sp))
        T.check("[%s] %s: worst frame spike under 5 ms" % (LABEL, kind), max(sp) < 5.0, "max %.2f ms" % max(sp))
    g0, g1 = grid(0), grid(1)
    T.check("client mine identical to the server after all of it (CRC)", g0.get_density_checksum() == g1.get_density_checksum(), "")
    out = T.CTX.get("out")
    if out:
        json.dump({"frames": fr, "events": S["events"], "median": med}, open(os.path.join(out, "frames_%s.json" % LABEL), "w"))


steps = [(3.0, s_setup), (2.0, s_place_players), (3.0, s_mark_quiet), (2.0, s_quiet_end)]
for i in range(10):
    steps.append((0.5, ev("pickaxe hit", dig_one(i))))
steps.append((1.0, lambda: None))
for i in range(13):
    steps.append((0.5, ev("shoring piece", place_one)))
# The screenshot (stat unit on screen) is taken after the measured events: writing it to disk is itself a long frame
steps += [(1.0, check), (0.5, lambda: T.shot(0, "stat_unit_%s" % LABEL))]

T.run("f4_02_mine_perf", steps)

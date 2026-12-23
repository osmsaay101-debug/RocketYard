"""
G-81: pictures of the thief mole in the corn field in each of its movements, and what it costs. The map is not saved.
The real AFarmMole is spawned; Debug_Pose runs the same code that moves it in the game.

  out=<folder>    pictures (only=a,b picks some)
  time            frame time with two moles near the camera: none, the old balls, the new model

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/check_farm_mole_g81.py time out=C:/..."
"""
import statistics
import sys
import time

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
W = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
V, RL, ST = unreal.Vector, unreal.RenderingLibrary, unreal.FarmMoleState
say = lambda m: unreal.log_warning("VV [G81] " + m)
F = next(a for a in EAS.get_all_level_actors() if isinstance(a, unreal.DenseCornfieldManager)).get_actor_location()
mi = unreal.load_asset("/Game/Art/MapOverhaul/Farm/Mole/MI_FarmMoleHill")
say("field at %s, hill texture %s" % (F.to_tuple(), unreal.MaterialEditingLibrary.get_material_instance_texture_parameter_value(mi, "BC").get_name()))


def ground(x, y):
    h = unreal.SystemLibrary.line_trace_single(W, V(x, y, F.z + 800), V(x, y, F.z - 800), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    return V(x, y, h.to_tuple()[4].z if h else F.z)


def mole(x, y, state, sec, loot, yaw=0.0):
    a = EAS.spawn_actor_from_class(unreal.FarmMole, ground(x, y), unreal.Rotator(0, 0, yaw))
    a.debug_pose(ST.PEEKING if state != ST.PEEKING else state, 1.0, loot)
    a.debug_pose(state, sec, loot)
    return a


cap = EAS.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
fill = EAS.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 3000), unreal.Rotator(0, -40, 150)).light_component     # no sky light in a commandlet
fill.set_mobility(unreal.ComponentMobility.MOVABLE)
fill.set_cast_shadows(False)
fill.set_editor_property("forward_shading_priority", -1)
fill.set_editor_property("atmosphere_sun_light", False)
fill.set_intensity(float(opt.get("fill", 1.5)))
fill.set_light_color(unreal.LinearColor(0.75, 0.85, 1.0, 1.0))


def aim(eye, at, fov, rt):
    cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, at), False, False)
    c.fov_angle, c.texture_target = fov, rt


SHOTS = {  # state, seconds in it, with loot, camera, looking at, fov
    "cikis": (ST.PEEKING, 0.12, "Hay", (210, 80, 130), (0, 0, 50), 45), "bakiyor": (ST.PEEKING, 1.6, "Hay", (170, 60, 150), (0, 0, 70), 50),
    "yuz": (ST.PEEKING, 2.42, "Hay", (105, 28, 95), (8, 0, 72), 45), "mor": (ST.PEEKING, 1.0, "Weed_Purple", (180, 40, 130), (0, 0, 50), 45),
    "kaciyor": (ST.SNEAKING, 0.40, "Hay", (170, 110, 120), (10, 0, 5), 45), "kaciyor2": (ST.SNEAKING, 0.58, "Hay", (60, 170, 90), (10, 0, 5), 45),
    "yakalandi": (ST.DAZED, 0.25, "None", (180, 60, 110), (0, 0, 40), 45), "yakalandi2": (ST.DAZED, 0.48, "None", (120, -140, 110), (0, 0, 40), 45),
    "kaziyor": (ST.BURROWING, 1.0, "Hay", (180, 90, 110), (0, 0, 35), 48), "kaziyor2": (ST.BURROWING, 1.25, "Hay", (150, -110, 120), (0, 0, 35), 48),
    "daliyor": (ST.GONE, 0.30, "None", (180, 80, 120), (0, 0, 30), 45), "oyuncu": (ST.PEEKING, 1.6, "Hay", (-10, 260, 160), (0, 0, 60), 90),
}


def pictures():
    rt = RL.create_render_target2d(W, 900, 700, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    for n, (state, sec, loot, a, b, fov) in SHOTS.items():
        if "only" in opt and n not in opt["only"].split(","):
            continue
        m = mole(F.x, F.y, state, sec, loot)
        p = m.get_actor_location()
        aim(p + V(*a), p + V(*b), fov, rt)
        for _ in range(4):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(12):
            c.capture_scene()
        RL.export_render_target(W, rt, opt["out"], "m_%s.png" % n)
        EAS.destroy_actor(m)
    say("pictures done")


def balls(p):
    """What a mole was before: four spheres"""
    ball, out = unreal.load_asset("/Engine/BasicShapes/Sphere"), []
    for at, s in (((0, 0, 2), (0.95, 0.95, 0.3)), ((-6, 0, 34), (0.62, 0.46, 0.34)), ((24, 0, 64), (0.36, 0.34, 0.32)), ((40, 0, 66), (0.1, 0.12, 0.08))):
        a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, p + V(*at))
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        a.static_mesh_component.set_static_mesh(ball)
        a.set_actor_scale3d(V(*s))
        out.append(a)
    return out


def cost():
    rt = RL.create_render_target2d(W, 1920, 1080, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    places = [ground(F.x, F.y + y) for y in (-70, 70)]
    aim(places[0] + V(260, 70, 150), places[0] + V(0, 70, 50), 90, rt)
    sets = {"without": [], "balls": [a for p in places for a in balls(p)], "new": [mole(p.x, p.y, ST.PEEKING, 1.6, "None") for p in places]}
    got = {k: [] for k in sets}

    def show(k):
        for n, group in sets.items():
            for a in group:
                a.set_actor_hidden_in_game(n != k)
                a.set_is_temporarily_hidden_in_editor(n != k)
        for _ in range(4):
            c.capture_scene()
        RL.read_render_target_pixel(W, rt, 5, 5)
    for _ in range(int(opt.get("rounds", 12))):
        for k in sets:
            show(k)
            t = time.perf_counter()
            for _ in range(20):
                c.capture_scene()
            RL.read_render_target_pixel(W, rt, 5, 5)                             # waits for the graphics card
            got[k].append((time.perf_counter() - t) * 50)
    say("frame time, 1080p, two moles 2.6 m away, middle of %d rounds: %s" % (len(got["new"]), ", ".join("%s %.2f ms (%.2f-%.2f)" % (k, statistics.median(v), min(v), max(v)) for k, v in got.items())))


if "out" in opt:
    pictures()
if "time" in sys.argv:
    cost()

"""
G-149: the way onto the fishing pier is clear: rods, crates and boxes stand beside it.

  list                        what stands near the pier (label, mesh, place, turn, bounds)
  map                         moves the things in MOVES and saves the map
  look out=<folder>           pictures of the pier from a player's eyes; nothing is saved
                              moved=1: with MOVES carried out for the pictures

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/clear_pier_g149.py list"
"""
import sys

import unreal

V, R, RL, M = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary
MAP = "/Game/Maps/Main/Map_Island_Main"
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
MIDDLE, HALF = V(-9850, -7000, 0), 2600.0
# (place, yaw): the rods and crates off the pier, the bait shack with its drying rack out of the way under the arch, the basket stand with it
MOVES = {"WorkFish_CratesPier": ((-9600, -7400, 175), 0), "WorkFish_BaitShack": ((-9100, -6440, 175), -125), "WorkFish_BasketRack": ((-9400, -6330, 175), 145),
         "WorkFish_Stone_01": ((-8830, -5790, 176), 80)}                                    # it lay before the shack's door now
SHOTS = {"shore": ((-8620, -7010, 360), (-9800, -7000, 230), 80), "arch": ((-9330, -7000, 340), (-10200, -7000, 220), 80), "back": ((-10450, -7000, 340), (-9400, -7000, 230), 80),
         "above": ((-9350, -6900, 2300), (-9351, -6900, 0), 70), "left": ((-9250, -6950, 340), (-9600, -7400, 220), 80), "shack": ((-9750, -6900, 340), (-9150, -6400, 260), 80), "shack_back": ((-8560, -6050, 400), (-9100, -6440, 260), 80), "stone": ((-9250, -5480, 330), (-8830, -5790, 180), 80), "shack_side": ((-8700, -6900, 380), (-9000, -6400, 260), 85), "side": ((-9450, -7750, 420), (-9450, -7000, 200), 80)}


def say(m):
    unreal.log_warning("VV " + m)


unreal.EditorLoadingAndSavingUtils.load_map(MAP)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

if "list" in sys.argv:
    for a in A.get_all_level_actors():
        p = a.get_actor_location()
        if abs(p.x - MIDDLE.x) > HALF or abs(p.y - MIDDLE.y) > HALF:
            continue
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        o, e = a.get_actor_bounds(False)
        if e.x > 6000:
            continue
        say("%-34s %-30s at %6.0f %6.0f %5.0f yaw %4.0f | x %6.0f..%6.0f y %6.0f..%6.0f z %4.0f..%4.0f"
            % (a.get_actor_label(), c.static_mesh.get_name() if c and c.static_mesh else a.get_class().get_name(), p.x, p.y, p.z, a.get_actor_rotation().yaw,
               o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z))

if "map" in sys.argv or opt.get("moved") == "1":
    for a in A.get_all_level_actors():
        if a.get_actor_label() in MOVES:
            (x, y, z), yaw = MOVES[a.get_actor_label()]
            was = a.get_actor_location()
            a.set_actor_location_and_rotation(V(x, y, z), R(yaw=yaw), False, False)
            say("%s %.0f %.0f %.0f -> %.0f %.0f %.0f yaw %.0f" % (a.get_actor_label(), was.x, was.y, was.z, x, y, z, yaw))
if "map" in sys.argv:
    unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)
    say("map saved")

if "deck" in sys.argv:                                                                      # height of what one walks on, across the pier
    skip = [a for a in A.get_all_level_actors() if a.get_actor_label().startswith("WorkFish_Crates")]
    for x in range(int(opt.get("x0", -9000)), int(opt.get("x1", -10700)), -100):
        row = []
        for y in range(int(opt.get("y0", -7280)), int(opt.get("y1", -6700)), 40):
            hit = unreal.SystemLibrary.line_trace_single(world, V(x, y, 330), V(x, y, -100), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, skip, unreal.DrawDebugTrace.NONE, True)
            row.append("%4.0f" % hit.to_tuple()[4].z if hit and hit.to_tuple()[0] else "   .")
        say("x %6d: %s" % (x, " ".join(row)))

if "look" in sys.argv:
    cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    rt = RL.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    for a in A.get_all_level_actors():                                                      # as IslandAtmosphereController has it by day
        if isinstance(a, unreal.DirectionalLight):
            moon = a.actor_has_tag("MoonLight")
            a.light_component.set_intensity(0.0 if moon else 3.8)
            if not moon:
                a.set_actor_rotation(R(pitch=-40, yaw=-100), False)
        if isinstance(a, unreal.SkyLight):
            a.light_component.set_intensity(1.5)
            a.light_component.recapture_sky()
    for n, (at, to, fov) in SHOTS.items():
        if "shots" in opt and n not in opt["shots"].split(","):
            continue
        cap.set_actor_location_and_rotation(V(*at), M.find_look_at_rotation(V(*at), V(*to)), False, False)
        c.fov_angle = fov
        for _ in range(6):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            c.capture_scene()
        RL.export_render_target(world, rt, opt["out"], n + ".png")
        say(n)

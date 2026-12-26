"""
G-199: the bait grinder beside the fisher's hut (WorkFish_BaitShack).

  where               only says where the hut and the things round it stand
  map                 puts it in its place (again: moves it) and saves the map
  look out=<folder>   pictures from a player's eyes; grinder=x,y,yaw tries another place. Without "map" nothing is saved

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/place_bait_grinder_g199.py look out=C:/..."
"""
import sys

import unreal

V, R, RL, M = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary
MAP = "/Game/Maps/Main/Map_Island_Main"
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
PLACE = tuple(float(x) for x in opt.get("grinder", "-9450,-6462,100").split(","))    # x, y, yaw; in the sun between the drying rack and the baskets, its front (+Y) looks at the shore


def say(m):
    unreal.log_warning("VV " + m)


unreal.EditorLoadingAndSavingUtils.load_map(MAP)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")


def ground(x, y, ignore):
    h = unreal.SystemLibrary.line_trace_single(world, V(x, y, 600), V(x, y, -200), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore, unreal.DrawDebugTrace.NONE, True)
    return h.to_tuple()[4].z if h else 175.0


act = next((a for a in A.get_all_level_actors() if a.get_actor_label() == "WorkFish_BaitGrinder"), None)
hut = next(a for a in A.get_all_level_actors() if a.get_actor_label() == "WorkFish_BaitShack")
if "where" in sys.argv:
    h = hut.get_actor_location()
    for a in A.get_all_level_actors():
        o, e = a.get_actor_bounds(True)
        if (o - h).length() < 900 and 0 < max(e.x, e.y) < 1500:
            say("%-28s at %.0f %.0f %.0f yaw %.0f  box x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (a.get_actor_label(), *a.get_actor_location().to_tuple(), a.get_actor_rotation().yaw,
                o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z))
else:
    zs = [ground(PLACE[0] + dx, PLACE[1] + dy, [act] if act else []) for dx in (-35, 0, 35) for dy in (-35, 0, 35)]
    at = V(PLACE[0], PLACE[1], min(zs))
    if not act:
        act = A.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.BaitGrinder"), at, R(yaw=PLACE[2]))
        act.set_actor_label("WorkFish_BaitGrinder")
        act.set_folder_path("WorkZones/Fishing")
    act.set_actor_location_and_rotation(at, R(yaw=PLACE[2]), False, True)
    o, e = act.get_actor_bounds(True)
    for other in A.get_all_level_actors():
        p, q = other.get_actor_bounds(True)
        if other != act and 0 < max(q.x, q.y) < 1500 and all(abs(getattr(o, k) - getattr(p, k)) < getattr(e, k) + getattr(q, k) for k in "xyz"):
            say("its box touches that of %s" % other.get_actor_label())
    say("grinder at %.0f %.0f %.0f, the ground under it %.0f..%.0f, box %.0f x %.0f x %.0f" % (at.x, at.y, at.z, min(zs), max(zs), 2 * e.x, 2 * e.y, 2 * e.z))

if "map" in sys.argv:
    say("saved %s" % unreal.EditorLoadingAndSavingUtils.save_map(world, MAP))

if "look" in sys.argv:
    cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    target = RL.create_render_target2d(world, 1280, 800, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = target
    for a in A.get_all_level_actors():
        if isinstance(a, unreal.IslandAtmosphereController):
            a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
    g, f, r = act.get_actor_location(), act.get_actor_right_vector(), act.get_actor_forward_vector()
    pier = next(a for a in A.get_all_level_actors() if a.get_actor_label() == "WorkFish_GrandPier")
    p, along = pier.get_actor_location(), pier.get_actor_forward_vector()
    shots = {"near": (g + f * 190 + r * 70 + V(0, 0, 165), g + V(0, 0, 75), 60, -1), "far": (g + f * 650 + r * 180 + V(0, 0, 175), g + V(0, 0, 90), 75, -1),
             "grind1": (g + f * 170 - r * 60 + V(0, 0, 165), g + V(0, 0, 85), 60, 0.2), "grind2": (g + f * 150 + r * 50 + V(0, 0, 170), g + V(0, 0, 85), 60, 0.7),
             "pier1": (p + along * 700 + V(0, 0, 180), p - along * 300 + V(0, 0, 60), 80, -1), "pier2": (p - along * 1100 + V(0, 0, 190), p + V(0, 0, 120), 80, -1)}
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for name, (eye, look, fov, grind) in shots.items():
        if grind >= 0:
            unreal.RYTestLibrary.grind_for_test(act, unreal.SeaCatchType.SNAPPER, eye - V(0, 0, 30), grind)
        cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, look), False, False)
        c.fov_angle = fov
        for _ in range(12):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(20):
            c.capture_scene()
        RL.export_render_target(world, target, opt["out"], "grinder_%s.png" % name)
    say("pictures done")

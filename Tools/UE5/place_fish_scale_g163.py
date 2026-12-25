"""
G-163: the scale and the board with the average weights on the fishing shore, beside the path to the pier.

  map                 puts them in their places (again: moves them) and saves the map
  look out=<folder>   the same without saving, and pictures from a player's eyes
                      scale=x,y,yaw  board=x,y,yaw  try other places

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/place_fish_scale_g163.py look out=C:/..."
"""
import sys

import unreal

V, R, RL, M = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary
MAP, ART = "/Game/Maps/Main/Map_Island_Main", "/Game/Art/Fishing/Station/"
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
SCALE = tuple(float(x) for x in opt.get("scale", "-8788,-7382,-15").split(","))    # x, y, yaw. G-166: on the open sand beside the path, no rope or crate before them; their fronts (+Y) look at the path
BOARD = tuple(float(x) for x in opt.get("board", "-8670,-7460,-15").split(","))


def say(m):
    unreal.log_warning("VV " + m)


unreal.EditorLoadingAndSavingUtils.load_map(MAP)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")


def ground(x, y, ignore):
    h = unreal.SystemLibrary.line_trace_single(world, V(x, y, 900), V(x, y, -200), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore, unreal.DrawDebugTrace.NONE, True)
    return h.to_tuple()[4].z if h else 175.0


def put(label, cls, place, mesh=None):
    act = next((a for a in A.get_all_level_actors() if a.get_actor_label() == label), None)
    z = min(ground(place[0] + dx, place[1] + dy, [act] if act else []) for dx in (-25, 0, 25) for dy in (-25, 0, 25))
    if not act:
        act = A.spawn_actor_from_class(cls, V(place[0], place[1], z), R(yaw=place[2]))
        act.set_actor_label(label)
        act.set_folder_path("WorkZones/Fishing")
    act.set_actor_location_and_rotation(V(place[0], place[1], z), R(yaw=place[2]), False, True)
    if mesh:
        act.static_mesh_component.set_static_mesh(unreal.load_asset(mesh))
    o, e = act.get_actor_bounds(True)
    for other in A.get_all_level_actors():
        p, q = other.get_actor_bounds(True)
        if other != act and 0 < max(q.x, q.y) < 1500 and all(abs(getattr(o, k) - getattr(p, k)) < getattr(e, k) + getattr(q, k) for k in "xyz"):
            say("%s: its box touches that of %s" % (label, other.get_actor_label()))
    say("%s at %.0f %.0f %.0f yaw %.0f, %.0f x %.0f x %.0f" % (label, place[0], place[1], z, place[2], 2 * e.x, 2 * e.y, 2 * e.z))
    return act


scale = put("WorkFish_Scale", unreal.load_class(None, "/Script/RocketYard.FishScale"), SCALE)
board = put("WorkFish_WeightBoard", unreal.StaticMeshActor, BOARD, ART + "SM_FishBoard")
sheet = next((a for a in A.get_all_level_actors() if a.get_actor_label() == "WorkFish_WeightSheet"), None)
if not sheet:
    sheet = A.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0))
    sheet.set_actor_label("WorkFish_WeightSheet")
    sheet.set_folder_path("WorkZones/Fishing")
sheet.static_mesh_component.set_static_mesh(unreal.load_asset(ART + "SM_FishBoard_Sheet"))
sheet.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
sheet.static_mesh_component.set_editor_property("cast_shadow", False)
sheet.set_actor_transform(board.get_actor_transform(), False, True)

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
    s, b = scale.get_actor_location(), board.get_actor_location()
    sf, sr, bf = scale.get_actor_right_vector(), scale.get_actor_forward_vector(), board.get_actor_right_vector()
    both = (s + b) * 0.5
    shots = {"both": (both + (sf + bf) * 190 + V(0, 0, 170), both + V(0, 0, 105), 75), "board": (b + bf * 190 + V(0, 0, 165), b + V(0, 0, 140), 60),
             "scale": (s + sf * 120 + sr * 40 + V(0, 0, 160), s + V(0, 0, 105), 60), "pier": (V(-9190, -7050, 355), both + V(0, 0, 80), 70),
             "arrive": (V(-8250, -7030, 390), V(-8850, -7330, 250), 80)}
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for name, (eye, at, fov) in shots.items():
        cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, at), False, False)
        c.fov_angle = fov
        for _ in range(12):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(20):
            c.capture_scene()
        RL.export_render_target(world, target, opt["out"], "fishscale_%s.png" % name)
    say("pictures done")

"""G-143: the drop-off box where it stands, with the flap shut, half way and open; and how far the guards' things at the bridge
are from each other. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/picture_dropoff_g143.py out=<folder>"
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT = opt.get("out", unreal.SystemLibrary.get_project_directory() + "Saved/G143")
V, R, ML, RL = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.RenderingLibrary


def log(m):
    unreal.log_warning("VV [G143] " + m)


unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
box = None
for a in actors.get_all_level_actors():
    if isinstance(a, unreal.IslandAtmosphereController):
        a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
    if isinstance(a, unreal.GuardContrabandDropoff):
        box = a
    if isinstance(a, (unreal.GuardContrabandDropoff, unreal.XRayFuseBox, unreal.BridgeDetectorGate, unreal.AI_GuardPatrol, unreal.DormBridgeGate)):
        p = a.get_actor_location()
        log("%s %s at %.0f %.0f %.0f yaw %.0f %s" % (a.get_class().get_name(), a.get_actor_label(), p.x, p.y, p.z, a.get_actor_rotation().yaw,
                                                    [tuple(round(x) for x in w.to_tuple()) for w in a.patrol_waypoints] if isinstance(a, unreal.AI_GuardPatrol) else ""))
    if isinstance(a, unreal.XRayFuseBox):
        log("   off %.1f s, again after %.0f s, %d a day" % (a.power_disable_duration, a.sabotage_cooldown_duration, a.pulls_per_day))
parts = {c.get_name(): c for c in box.get_components_by_class(unreal.StaticMeshComponent)}
log("parts %s" % {n: c.static_mesh.get_name() if c.static_mesh else None for n, c in parts.items()})
flap = parts["FlapMesh"]

cap = actors.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
target = RL.create_render_target2d(world, 1280, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = target
unreal.AutomationLibrary.finish_loading_before_screenshot()

at, fwd, right = box.get_actor_location(), box.get_actor_forward_vector(), box.get_actor_right_vector()
for name, angle in (("shut", 0.0), ("half", 50.0), ("open", 104.0)):
    flap.set_relative_rotation(R(pitch=angle), False, False)
    for side, eye in (("front", at + fwd * 150 + right * 70 + V(0, 0, 170)), ("side", at + fwd * 60 + right * 190 + V(0, 0, 150))):
        cap.set_actor_location_and_rotation(eye, ML.find_look_at_rotation(eye, at + V(0, 0, 105)), False, False)
        c.fov_angle = 60.0
        for _ in range(12):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(20):
            c.capture_scene()
        RL.export_render_target(world, target, OUT, "dropoff_%s_%s.png" % (name, side))
        log("picture %s %s" % (name, side))
actors.destroy_actor(cap)
log("done")

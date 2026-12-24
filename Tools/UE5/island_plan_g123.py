"""
G-123: the real island seen from straight above, for the plan on the dorm's notice board. Changes nothing in the project.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/island_plan_g123.py <folder>"
  height.exr  red = depth under the camera (cm; the camera is at z CAM), colour.png  the plain colours
Tools/Blender/build_dorm_noticeboard_g123.py draws the plan from the two.
"""
import sys

import unreal

V, OUT = unreal.Vector, sys.argv[1]
MID, SPAN, CAM, RES = (1500.0, -4000.0), 48000.0, 20000.0, 2048
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SKIP = ("boat", "ship", "water", "ocean", "sea", "cloud", "tree", "palm", "bush", "foliage", "fern", "grass_", "guard", "bird")
hidden = 0
for a in EAS.get_all_level_actors():
    n = (a.get_actor_label() + " " + a.get_class().get_name()).lower()
    if any(s in n for s in SKIP) and "dormisland_grass" not in n:
        a.set_is_temporarily_hidden_in_editor(True)
        hidden += 1
cap = EAS.spawn_actor_from_class(unreal.SceneCapture2D, V(MID[0], MID[1], CAM), unreal.Rotator(roll=0, pitch=-90, yaw=0))
c = cap.capture_component2d
c.capture_every_frame, c.capture_on_movement = False, False
c.projection_type, c.ortho_width = unreal.CameraProjectionMode.ORTHOGRAPHIC, SPAN
c.set_editor_property("auto_calculate_ortho_planes", False)
unreal.AutomationLibrary.finish_loading_before_screenshot()
RL, F, C = unreal.RenderingLibrary, unreal.TextureRenderTargetFormat, unreal.SceneCaptureSource
for name, fmt, src in (("height.exr", F.RTF_RGBA32F, C.SCS_SCENE_DEPTH), ("colour.png", F.RTF_RGBA8_SRGB, C.SCS_BASE_COLOR)):
    rt = RL.create_render_target2d(world, RES, RES, fmt)
    c.texture_target, c.capture_source = rt, src
    for _ in range(12):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    c.capture_scene()
    RL.export_render_target(world, rt, OUT, name)
    unreal.log_warning("VV %s, %d actors hidden" % (name, hidden))

"""G-55: Koca's hands and clips in the engine, close. Nothing is saved.
  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> out=<folder>"
"""
import sys

import unreal

OUT = [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("out=")][0]
D, RIG = "/Game/Art/Characters/G50", "/Game/Art/Characters/Rigged/Anim_Prisoner_V3_"
V, R, RL = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
O = V(17700, -14900, 155)
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, O)
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
for i in (-1, 1):
    l = A.spawn_actor_from_class(unreal.PointLight, O + V(i * 260, 380, 260))
    l.point_light_component.set_intensity(1000)
rts = {s: RL.create_render_target2d(world, s[0], s[1], unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB) for s in ((1500, 620), (620, 620))}


def body(mesh, clip, t, at, yaw):
    a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, at, R(0, 0, yaw))
    k = a.skeletal_mesh_component
    k.set_skinned_asset_and_update(mesh)
    k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    k.set_update_animation_in_editor(True)
    k.set_forced_lod(1)
    k.override_animation_data(clip, True, False, clip.get_play_length() * t, 1.0)
    k.set_skinned_asset_and_update(None)
    k.set_skinned_asset_and_update(mesh)
    return a


def shoot(size, eye, to, fov, name):
    c.texture_target, c.fov_angle = rts[size], fov
    cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, to), False, False)
    for _ in range(10):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        c.capture_scene()
    RL.export_render_target(world, rts[size], OUT, name + ".png")


mesh = unreal.load_asset(D + "/SK_Prisoner_G50_1")
for i, row in enumerate(((("Idle", .3), ("Walk", .4), ("Run", .4), ("Carry", .5)), (("Reach", .4), ("PickUp", .42), ("Press", .45), ("Give", .45)), (("Idle_Hold", .4), ("Lockpick", .4), ("Sit_Boat", .4), ("HandsUp", .4)))):
    acts = [body(mesh, unreal.load_asset(RIG + n), t, O + V((1.5 - j) * 120, 0, 0), 35) for j, (n, t) in enumerate(row)]
    shoot((1500, 620), O + V(0, 400, 150), O + V(0, 0, 80), 70, "row_%d" % i)
    for a in acts:
        A.destroy_actor(a)
# close: bone, which side of the hand looks at the camera
for name, clip, t, bone, d in (("back", "Idle", .3, "RightHandMiddle1", V(-70, 25, 12)), ("open", "HandsUp", .4, "RightHandMiddle1", V(5, 70, 0)), ("fist", "Idle_Hold", .4, "RightHandMiddle1", V(-20, 62, 22)),
                               ("reach", "Reach", .33, "RightHandMiddle1", V(-55, 40, 25)), ("give", "Give", .45, "RightHandMiddle1", V(-25, 45, 45)), ("cup", "Carry", .5, "LeftHandMiddle1", V(25, 60, 25))):
    a = body(mesh, unreal.load_asset(RIG + clip), t, O, 0 if name != "back" else 0)
    p = a.skeletal_mesh_component.get_socket_location(bone)
    unreal.log_warning("VV %s %s" % (name, [round(v, 1) for v in (p - O).to_tuple()]))
    shoot((620, 620), p + d, p, 34, "hand_" + name)
    A.destroy_actor(a)

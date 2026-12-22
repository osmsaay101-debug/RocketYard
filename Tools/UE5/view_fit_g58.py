"""G-58: do Koca's hands meet what they hold? Tools sit in the fist by the game's own formula (FRYHandRig::BodyGrip), the carried box where CarryAttachPoint puts it. Nothing is saved.
  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> out=<folder>"
"""
import re
import sys

import unreal

OUT = [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("out=")][0]
D, RIG, T = "/Game/Art/Characters/G50", "/Game/Art/Characters/Rigged/Anim_Prisoner_V3_", "/Game/Art/Tools/SM_"
V, R, RL, M = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
O = V(17700, -14900, 155)
# tool: mesh, point of the handle in the fist, scale on the body, the tool looks backwards (HeldToolSetups in COMP_PrisonerTools.cpp)
TOOLS = {"pick": ("Tool_PickAxe", V(0, 0, 20), .65, True), "hoe": ("Tool_Hoe", V(-15.2, 0, 36), .75, False), "rod": ("Tool_FishingRod", V(-6.2, -3, 20), .70, False), "lamp": ("Tool_Flashlight", V(0, 0, 6.5), .68, False)}
ROWS = ((("Idle_Hold", .4, "pick"), ("ToolSwing", .3, "pick"), ("ToolSwing", .6, "pick"), ("Dig", .5, "hoe")), (("Fish_Wait", .4, "rod"), ("Fish_Cast", .5, "rod"), ("Idle_Flash", .4, "lamp"), ("Walk_Hold", .5, "hoe")),
        (("Carry", .3, "box"), ("Carry", .7, "box"), ("Carry_Walk", .3, "box"), ("Carry_Walk", .7, "box")))
inl = open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "Source/RocketYard/Player/RYHandPoseData.inl", encoding="utf8").read()
hold = [[float(x) for x in re.findall(r"(-?\d+\.\d+)f", l.split("} }, {")[1])] for l in inl.splitlines() if l.rstrip().endswith("// grip")]
hold = next(h for h in hold if h[0] < 0)                      # the right hand
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, O)
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1500, 620, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target, c.fov_angle = rt, 70
for i in (-1, 1):
    l = A.spawn_actor_from_class(unreal.PointLight, O + V(i * 260, 380, 260))
    l.point_light_component.set_intensity(700)
mesh = unreal.load_asset(D + "/SK_Prisoner_G50_1")


def body(clip, t, at, yaw):
    a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, at, R(0, 0, yaw))
    k = a.skeletal_mesh_component
    k.set_skinned_asset_and_update(mesh)
    if clip:
        k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        k.set_update_animation_in_editor(True)
        q = unreal.load_asset(RIG + clip)
        k.override_animation_data(q, True, False, q.get_play_length() * t, 1.0)
        k.set_skinned_asset_and_update(None)
        k.set_skinned_asset_and_update(mesh)
    return a


rest = body(None, 0, O, 0).skeletal_mesh_component
if hold[0] and "old" in sys.argv:
    hold[:3] = [h / 1.2 for h in hold[:3]]
hand0 = rest.get_socket_rotation("RightHand").quaternion()
finger = rest.get_socket_location("RightHandMiddle1") - rest.get_socket_location("RightHand")
grip0 = M.make_rot_from_zx(V(*hold[3:6]), finger).quaternion()
A.destroy_actor(rest.get_owner())
YAW = 35
for i, row in enumerate(ROWS):
    acts = []
    for j, (clip, t, what) in enumerate(row):
        at = O + V((1.5 - j) * 125, 0, 0)
        a = body(clip, t, at, YAW)
        k = a.skeletal_mesh_component
        acts.append(a)
        s = A.spawn_actor_from_class(unreal.StaticMeshActor, at)
        s.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        acts.append(s)
        turn = R(0, 0, YAW).quaternion()
        if what == "box":                    # the eye 64 above the middle of the capsule (88), the box 90 ahead of it and 20 lower; the body looks along its +Y
            goal = V(0, 90, 88 + 64 - 20)
            s.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
            s.set_actor_scale3d(V(.35, .35, .3))
            s.set_actor_location_and_rotation(at + turn.rotate_vector(goal), R(0, 0, YAW), False, True)
            un = R(0, 0, -YAW).quaternion()
            p = [un.rotate_vector(k.get_socket_location(b + "HandMiddle1") - at) for b in ("Left", "Right")]
            unreal.log_warning("VV fit %s %.1f: left hand %s, right hand %s, box middle %s" % (clip, t, *[[round(x) for x in q.to_tuple()] for q in p], [0, 90, 132]))
            continue
        name, grip, size, back = TOOLS[what]
        d = k.get_socket_rotation("RightHand").quaternion() * hand0.inversed()
        q = d * grip0 * R(0, 0, 180 if back else 0).quaternion()
        s.static_mesh_component.set_static_mesh(unreal.load_asset(T + name))
        s.set_actor_scale3d(V(size, size, size))
        s.set_actor_location_and_rotation(k.get_socket_location("RightHand") + d.rotate_vector(V(*hold[:3])) - q.rotate_vector(grip * size), q.rotator(), False, True)
    eye = O + V(0, 400, 150)
    cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, O + V(0, 0, 90)), False, False)
    for _ in range(12):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(12):
        c.capture_scene()
    RL.export_render_target(world, rt, OUT, "fit_%d.png" % i)
    for a in acts:
        A.destroy_actor(a)

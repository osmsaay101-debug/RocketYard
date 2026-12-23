"""G-63: Zargana in the engine: beside Koca, close with the headlamp, tools in the fist, the game's clips, his arms from his own eyes. Nothing is saved.
  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> out=<folder>"
"""
import json
import re
import sys

import unreal

OUT = [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("out=")][0]
ROOT, D, RIG, T = unreal.SystemLibrary.get_project_directory(), "/Game/Art/Characters/G50", "/Game/Art/Characters/Rigged/Anim_Prisoner_V3_", "/Game/Art/Tools/SM_"
V, R, RL, M = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
O = V(17700, -14900, 155)          # the pier: open light, flat floor
ROWS = {q["body"]: q for n, q in json.load(open(ROOT + "Tools/UE5/looks_g50.json", encoding="utf8")).items() if n.startswith("Prisoner")}
KOCA, HE, KOCA_ARMS = "Prisoner_G50_1", "Zargana", "Koca_FPArms"
# tool: mesh, point of the handle in the fist, scale on the body, the tool looks backwards (HeldToolSetups in COMP_PrisonerTools.cpp)
TOOLS = {"pick": ("Tool_PickAxe", V(0, 0, 20), .65, True), "hoe": ("Tool_Hoe", V(-15.2, 0, 36), .75, False), "rod": ("Tool_FishingRod", V(-6.2, -3, 20), .70, False)}
inl = open(ROOT + "Source/RocketYard/Player/RYHandPoseData.inl", encoding="utf8").read()
hold = [[float(x) for x in re.findall(r"(-?\d+\.\d+)f", l.split("} }, {")[1])] for l in inl.splitlines() if l.rstrip().endswith("// grip")]
hold = next(h for h in hold if h[0] < 0)                      # the right hand
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, O)
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rts = {}
made = []


def shoot(name, eye, at, fov, size=(1500, 700)):
    if size not in rts:
        rts[size] = RL.create_render_target2d(world, size[0], size[1], unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target, c.fov_angle = rts[size], fov
    cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, at), False, False)
    for _ in range(12):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(12):
        c.capture_scene()
    RL.export_render_target(world, rts[size], OUT, "ue_%s.png" % name)


def spawn(cls, at, rot=R(0, 0, 0)):
    a = A.spawn_actor_from_class(cls, at, rot)
    made.append(a)
    return a


def clear():
    while made:
        A.destroy_actor(made.pop())


def body(who, clip, t, at, yaw, lamp=False):
    mesh = unreal.load_asset(D + "/SK_" + who)
    k = spawn(unreal.SkeletalMeshActor, at, R(0, 0, yaw)).skeletal_mesh_component
    k.set_skinned_asset_and_update(mesh)
    if lamp:                       # as ACH_Prisoner::ApplyLook puts it: on the head bone, moved by the look's shift
        h = k.get_socket_transform("Head", unreal.RelativeTransformSpace.RTS_COMPONENT)
        d = h.inverse_transform_direction(V(*ROWS[who]["headlamp_shift"]))
        s = spawn(unreal.StaticMeshActor, at)
        s.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        s.static_mesh_component.set_static_mesh(unreal.load_asset(T + "Tool_Headlamp"))
        s.root_component.set_absolute(False, False, True)
        s.attach_to_component(k, "Head", unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_WORLD, False)
        s.set_actor_relative_location(V(-0.033091 + d.x / h.scale3d.x, -0.400387 + d.y / h.scale3d.y, 0.078605 + d.z / h.scale3d.z), False, True)
        s.set_actor_relative_rotation(R(-81.428885, -19.294441, -20.706321), False, True)
        s.set_actor_scale3d(V(1, 1, 1) * ROWS[who].get("headlamp_scale", 1.0))
    if clip:
        k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        k.set_update_animation_in_editor(True)
        q = unreal.load_asset(RIG + clip)
        k.override_animation_data(q, True, False, q.get_play_length() * t, 1.0)
        k.set_skinned_asset_and_update(None)
        k.set_skinned_asset_and_update(mesh)
    return k


lights = [A.spawn_actor_from_class(unreal.PointLight, O + V(i * 260, 380, 260)) for i in (-1, 1)]
for l in lights:
    l.point_light_component.set_intensity(120)
rest = body(HE, None, 0, O, 0)
hand0 = rest.get_socket_rotation("RightHand").quaternion()
grip0 = M.make_rot_from_zx(V(*hold[3:6]), rest.get_socket_location("RightHandMiddle1") - rest.get_socket_location("RightHand")).quaternion()
clear()


def tool(k, what, at, yaw):
    s = spawn(unreal.StaticMeshActor, at)
    s.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    if what == "box":              # CarryAttachPoint: 90 ahead of the eye, 20 lower; the body looks along its +Y
        s.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
        s.set_actor_scale3d(V(.35, .35, .3))
        s.set_actor_location_and_rotation(at + R(0, 0, yaw).quaternion().rotate_vector(V(0, 90, 132)), R(0, 0, yaw), False, True)
        return
    name, grip, size, back = TOOLS[what]
    d = k.get_socket_rotation("RightHand").quaternion() * hand0.inversed()
    q = d * grip0 * R(0, 0, 180 if back else 0).quaternion()
    s.static_mesh_component.set_static_mesh(unreal.load_asset(T + name))
    s.set_actor_scale3d(V(size, size, size))
    s.set_actor_location_and_rotation(k.get_socket_location("RightHand") + d.rotate_vector(V(*hold[:3])) - q.rotate_vector(grip * size), q.rotator(), False, True)


body(KOCA, "Idle", .3, O + V(110, 0, 0), 15, True), body(HE, "Idle", .3, O, 15), body(HE, "Idle", .3, O + V(-110, 0, 0), 15, True)
shoot("yan_yana", O + V(0, 420, 120), O + V(0, 0, 90), 52)
clear()
body(HE, "Idle", .3, O, 0, True)
for n, p in (("lamba_on", V(20, 130, 160)), ("lamba_yan", V(135, 0, 160)), ("lamba_arka", V(-60, -125, 185)), ("yuz", V(-45, 120, 150))):
    shoot(n, O + p, O + V(0, 5, 148), 40, (750, 700))
clear()
for row, clips in enumerate(((("Idle_Hold", .4, "pick"), ("ToolSwing", .3, "pick"), ("Fish_Wait", .4, "rod"), ("Dig", .5, "hoe"), ("Carry_Walk", .3, "box")),
                             (("Run", .3, None), ("Crouch_Walk", .5, None), ("Sit_Rocket", .5, None), ("Sit_Toilet", .5, None), ("HandsUp", .5, None)),
                             (("Swim", .5, None), ("Tased_GetUp", .4, None), ("Jump", .45, None), ("Kick", .45, None), ("Shove", .45, None)))):
    for i, (clip, t, what) in enumerate(clips):
        at = O + V((2 - i) * 115, 0, 0)
        k = body(HE, clip, t, at, 35, True)
        if what:
            tool(k, what, at, 35)
    shoot("hareket_%d" % (row + 1), O + V(0, 420, 140), O + V(0, 0, 85), 72, (1700, 700))
    clear()
# the owner's arms, Koca's on the right, seen from behind the shoulders (the game bends them itself; this shows the mesh, the cut and the sleeve)
for i, who in enumerate((KOCA_ARMS, HE + "_FPArms")):
    body(who, "Lockpick", .4, O + V(60 - 120 * i, 0, 0), 180)
shoot("kollar", O + V(0, 95, 205), O + V(0, -20, 105), 70)
clear()
t = unreal.load_asset("/Game/Data/DT_CharacterLooks")
for col in ("Mesh", "FirstPersonArms", "ArmMaterial", "HeadlampShift", "HeadlampScale"):
    unreal.log_warning("VV %s %s" % (col, unreal.DataTableFunctionLibrary.get_data_table_column_as_string(t, col)[:2]))
unreal.log_warning("VV done")

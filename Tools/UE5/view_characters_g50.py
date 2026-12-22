"""G-50: the bodies side by side in the engine: a line-up by day, faces, the arms seen in first person. Nothing is saved.
  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> out=<folder>"
"""
import json
import os
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
ROOT, D, RIG = unreal.SystemLibrary.get_project_directory(), "/Game/Art/Characters/G50", "/Game/Art/Characters/Rigged"
V, R = unreal.Vector, unreal.Rotator
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
looks = json.load(open(ROOT + "Tools/UE5/looks_g50.json", encoding="utf8"))
O = V(17700, -14900, 155)          # the pier: open light, flat floor
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
RL = unreal.RenderingLibrary
rt = RL.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt


def shoot(name, eye, at, fov):
    cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, at), False, False)
    c.fov_angle = fov
    for _ in range(14):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(14):
        c.capture_scene()
    RL.export_render_target(world, rt, opt["out"], name + ".png")


LAMPS = []


def body(mesh, clip, at, yaw, shift=None):
    a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, at, R(0, 0, yaw))
    k = a.skeletal_mesh_component
    k.set_skinned_asset_and_update(mesh)
    if shift is not None:           # the headlamp as CH_Prisoner puts it: on the head bone, moved by the look's shift
        h = k.get_socket_transform("Head", unreal.RelativeTransformSpace.RTS_COMPONENT)
        d = h.inverse_transform_direction(V(*shift))
        lamp = A.spawn_actor_from_class(unreal.StaticMeshActor, at)
        lamp.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        lamp.static_mesh_component.set_static_mesh(unreal.load_asset("/Game/Art/Tools/SM_Tool_Headlamp"))
        lamp.root_component.set_absolute(False, False, True)
        lamp.attach_to_component(k, "Head", unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_WORLD, False)
        lamp.set_actor_relative_location(V(-0.033091 + d.x / h.scale3d.x, -0.400387 + d.y / h.scale3d.y, 0.078605 + d.z / h.scale3d.z), False, True)
        lamp.set_actor_relative_rotation(R(-81.428885, -19.294441, -20.706321), False, True)
        lamp.set_actor_scale3d(V(1, 1, 1))
        LAMPS.append(lamp)
    if clip:
        k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        k.set_update_animation_in_editor(True)
        k.override_animation_data(clip, True, False, clip.get_play_length() * 0.4, 1.0)
        k.set_skinned_asset_and_update(None)
        k.set_skinned_asset_and_update(mesh)
    return a


def find(folder, word):
    n = [p for p in unreal.EditorAssetLibrary.list_assets(folder, False) if word in p]
    return unreal.load_asset(n[0].split(".")[0]) if n else None


idle = {"Prisoner": find(RIG, "Anim_Prisoner_V3_Idle"), "Guard": find(RIG, "Anim_Guard_V3_Idle") or find(RIG, "Guard_V3_Idle")}
unreal.log_warning("VV idles %s" % {k: v and v.get_name() for k, v in idle.items()})
names = [n for n in looks]
x0 = -(len(names) - 1) * 55
for i, n in enumerate(names):
    q = looks[n]
    m = unreal.load_asset("%s/SK_%s" % (q.get("folder", D), q["body"]))
    body(m, idle[n.split("_")[0]], O + V(x0 + i * 110, 0, 0), 0, q.get("headlamp_shift"))   # the V3 bodies look along +y
shoot("lineup", O + V(0, 420, 130), O + V(0, 0, 88), 75)
for i, n in enumerate(names):
    p = O + V(x0 + i * 110, 0, 0)
    shoot("face_" + n, p + V(35, 105, 150), p + V(0, 0, 128), 50)
for a in LAMPS:
    a.static_mesh_component.set_visibility(False)
shoot("lineup_nolamp", O + V(0, 420, 130), O + V(0, 0, 88), 75)
traders = ["Mafia", "Stoner", "Drunkard", "BlackMarket", "Casino", "Club", "GuardShip"]
for i, n in enumerate(traders):
    m, a = unreal.load_asset(D + "/SK_Trader_" + n), unreal.load_asset(D + "/Anim_Trader_%s_Idle" % n)
    if m:
        body(m, a, O + V(-330 + i * 110, -110, 0), 0)
for a in A.get_all_level_actors():
    if isinstance(a, unreal.SkeletalMeshActor) and abs(a.get_actor_location().y - O.y) < 5:
        a.set_actor_location(V(0, 0, -9000), False, True)
shoot("traders", O + V(0, 330, 140), O + V(0, -110, 92), 80)
arm = unreal.load_asset(RIG + "/SM_Prisoner_V3_FPArm_Flash") or find("/Game/Art/Characters", "FPArm_Flash")
if arm:
    for i in range(5):              # the fifth: the old look on the same arm, to compare
        a = A.spawn_actor_from_class(unreal.StaticMeshActor, O + V({1: 0, 4: 45}.get(i, 9000), 60, 110))
        a.static_mesh_component.set_static_mesh(arm)
        a.static_mesh_component.set_cast_shadow(False)          # as in CH_Prisoner
        if i < 4:
            a.static_mesh_component.set_material(0, unreal.load_asset("%s/MI_Prisoner_G50_%d" % (D, i + 1)))
        b = arm.get_bounding_box()
    unreal.log_warning("VV arm %s %s" % (b.min, b.max))
    shoot("arms", O + V(20, 170, 150), O + V(20, 60, 112), 60)

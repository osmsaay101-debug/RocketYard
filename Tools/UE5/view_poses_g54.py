"""G-54: the new bodies in the middle of the game's own animations, photographed in the engine. Nothing is saved.
  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> out=<folder>"
"""
import sys

import unreal

OUT = [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("out=")][0]
D, RIG = "/Game/Art/Characters/G50", "/Game/Art/Characters/Rigged"
V, R, RL = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
O = V(17700, -14900, 155)
SETS = {"Prisoner_G50_1": ("Prisoner", ("Run", "Swim", "Sit_Boat", "Crouch_Walk", "Carry", "ToolSwing", "ArmWrestle", "Tased_Fall")),
        "Guard_G50_2": ("Guard", ("Run", "Tase", "Search", "Trip", "StandUp", "Inspect")),
        "Guard_G50_1": ("Guard", ("Run", "Tase", "Search", "Trip", "StandUp", "Inspect"))}
have = [str(p).split(".")[0] for p in unreal.EditorAssetLibrary.list_assets(RIG, False)]
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, O)
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1500, 620, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target, c.fov_angle = rt, 70
for i in (-1, 1):
    l = A.spawn_actor_from_class(unreal.PointLight, O + V(i * 260, 380, 260))
    l.point_light_component.set_intensity(1000)
for body, (rig, clips) in SETS.items():
    mesh, acts = unreal.load_asset("%s/SK_%s" % (D, body)), []
    found = [p for q in clips for p in have if p.endswith("Anim_%s_V3_%s" % (rig, q))]
    unreal.log_warning("VV %s: %s; not there: %s" % (body, [p.rsplit("_V3_")[-1] for p in found], [q for q in clips if not any(p.endswith("_V3_" + q) for p in found)]))
    for n in range(0, len(found), 4):
        part, acts = found[n:n + 4], []
        for i, p in enumerate(part):
            clip = unreal.load_asset(p)
            a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, O + V(((len(part) - 1) / 2 - i) * 120, 0, 0), R(0, 0, 35))
            k = a.skeletal_mesh_component
            k.set_skinned_asset_and_update(mesh)
            k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
            k.set_update_animation_in_editor(True)
            k.override_animation_data(clip, True, False, clip.get_play_length() * .4, 1.0)
            k.set_skinned_asset_and_update(None)
            k.set_skinned_asset_and_update(mesh)
            acts.append(a)
        eye = O + V(0, 400, 150)            # further away the camera stands inside a wall
        cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, O + V(0, 0, 80)), False, False)
        for _ in range(12):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(12):
            c.capture_scene()
        RL.export_render_target(world, rt, OUT, "%s_%d.png" % (body, n))
        for a in acts:
            A.destroy_actor(a)

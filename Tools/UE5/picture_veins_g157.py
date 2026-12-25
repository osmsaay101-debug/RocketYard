"""G-157: the cracks on the stones of the mine as the player sees them, by the light of his headlamp. Nothing is saved.
  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/picture_veins_g157.py out=<folder> [blows=0,3] [stones=4]"
blows: 0 = nobody has struck yet; n = after n blows, the last one on the vein. One picture per stone: <folder>/vein_<blows>_<stone>.png"""
import json
import sys

import unreal

ARGS = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, STONES = ARGS["out"], int(ARGS.get("stones", 4))
V, R, RL, M = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cave = [a for a in A.get_all_level_actors() if isinstance(a, unreal.DailyCave)][0]
DAY = (3, 24757, 4)

him = A.spawn_actor_from_class(unreal.CH_Prisoner, V(0, 0, 0))
beam = him.get_editor_property("flashlight_beam")
lamp = A.spawn_actor_from_class(unreal.SpotLight, V(0, 0, 0))
L = lamp.get_component_by_class(unreal.SpotLightComponent)
L.set_mobility(unreal.ComponentMobility.MOVABLE)
for q in ("intensity_units", "intensity", "attenuation_radius", "inner_cone_angle", "outer_cone_angle", "light_color", "source_radius",
          "soft_source_radius", "use_inverse_squared_falloff", "light_falloff_exponent", "specular_scale", "indirect_lighting_intensity", "cast_shadows"):
    L.set_editor_property(q, beam.get_editor_property(q))
ahead = beam.get_editor_property("relative_location")
A.destroy_actor(him)
cave.get_components_by_class(unreal.PostProcessComponent)[0].set_editor_property("blend_weight", 1.0)


def shoot(eye, r, save):
    cap = A.spawn_actor_from_class(unreal.SceneCapture2D, eye, r)
    c = cap.capture_component2d
    c.capture_every_frame = c.capture_on_movement = False
    c.fov_angle = 80
    c.set_editor_property("always_persist_rendering_state", True)
    c.capture_source = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    rt = RL.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    lamp.set_actor_location_and_rotation(eye + r.quaternion().rotate_vector(ahead), r, False, False)
    for _ in range(10):
        c.capture_scene()
    if save:
        RL.export_render_target(world, rt, OUT, save + ".png")
    A.destroy_actor(cap)


for n, blows in enumerate(int(b) for b in ARGS.get("blows", "0,3").split(",")):
    cave.call_method("Debug_BuildForEditorPicture", DAY)
    end = json.loads(cave.call_method("Debug_PlanAsJson", DAY))["track"][-1]
    seen = [list(map(float, s.split())) for s in cave.call_method("Debug_ShowVeins", (V(*end), 9000.0, blows))]
    unreal.log_warning("VV [G157] %d stones with a vein after %d blows" % (len(seen), blows))
    seen.sort(key=lambda s: -s[0])
    pick = seen[:STONES // 2] + [s for s in seen if s[0] == 1][:STONES - STONES // 2]
    for i, (size, x, y, z, wx, wy) in enumerate(pick):
        far = 230 if size == 2 else 175
        eye = V(x + wx * far + wy * 55, y + wy * far - wx * 55, z + (45 if size == 2 else 70))
        r = M.find_look_at_rotation(eye, V(x, y, z))
        if n == 0 and i == 0:
            shoot(eye, r, None)
            unreal.AutomationLibrary.finish_loading_before_screenshot()
        shoot(eye, r, "vein_%d_%d" % (blows, i + 1))
        unreal.log_warning("VV [G157] picture vein_%d_%d: size %d at %.0f %.0f %.0f" % (blows, i + 1, size, x, y, z))

"""G-69: the headlamp in the mine as the player sees it. Nothing is saved.
  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> out=<folder> [name=now] [old=1 | bright=N eye=N] [quick=1]"
Lamp and eye are read from the game's own classes; old=1: as they were before G-69; quick=1: only the pictures. Two walks along the day's main line:
  body  he stands still, his (unseen) body walks through the clip: what his own shadow takes from the light
  line  one picture every 1.5 m: how bright the whole picture and its brightest part are after the eye has settled"""
import json
import math
import sys

import unreal

ARGS = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, NAME = ARGS["out"], ARGS.get("name", "now")
V, R, RL, M = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cave = [a for a in A.get_all_level_actors() if isinstance(a, unreal.DailyCave)][0]
DAY, SEED, TEAM = 3, 24757, 2
cave.call_method("Debug_BuildForEditorPicture", (DAY, SEED, TEAM))
track = json.loads(cave.call_method("Debug_PlanAsJson", (DAY, SEED, TEAM)))["track"]
T = cave.get_actor_transform()

him = A.spawn_actor_from_class(unreal.CH_Prisoner, V(0, 0, 0))
beam = him.get_editor_property("flashlight_beam")
lamp = A.spawn_actor_from_class(unreal.SpotLight, V(0, 0, 0))
L = lamp.get_component_by_class(unreal.SpotLightComponent)
L.set_mobility(unreal.ComponentMobility.MOVABLE)
for q in ("intensity_units", "intensity", "attenuation_radius", "inner_cone_angle", "outer_cone_angle", "light_color", "source_radius",
          "soft_source_radius", "use_inverse_squared_falloff", "light_falloff_exponent", "specular_scale", "indirect_lighting_intensity"):
    L.set_editor_property(q, beam.get_editor_property(q))
SHADOWS = beam.get_editor_property("cast_shadows")
steady = cave.get_components_by_class(unreal.PostProcessComponent)[0]
steady.set_editor_property("blend_weight", 1.0)
if "old" in ARGS:
    for q, v in (("intensity_units", unreal.LightUnits.LUMENS), ("use_inverse_squared_falloff", True), ("light_falloff_exponent", 8.0), ("intensity", 500.0)):
        L.set_editor_property(q, v)
    SHADOWS = True
    steady.set_editor_property("blend_weight", 0.0)
if "bright" in ARGS:
    L.set_editor_property("intensity", float(ARGS["bright"]))
if "eye" in ARGS:
    pp = steady.get_editor_property("settings")
    for q in ("auto_exposure_min_brightness", "auto_exposure_max_brightness"):
        pp.set_editor_property(q, float(ARGS["eye"]))
    steady.set_editor_property("settings", pp)
L.set_cast_shadows(SHADOWS)
ahead = beam.get_editor_property("relative_location")
A.destroy_actor(him)
unreal.log_warning("VV %s lamp %.0f, radius %.0f, cones %.0f/%.0f, shadows %s, at %s" % (NAME, L.intensity, L.attenuation_radius, L.inner_cone_angle, L.outer_cone_angle, SHADOWS, ahead))

dummy = A.spawn_actor_from_class(unreal.SkeletalMeshActor, V(0, 0, -50000))
k = dummy.skeletal_mesh_component
k.set_cast_hidden_shadow(True)
k.set_visibility(False)
cams = []


def spot(s):
    for a, b in zip(track, track[1:]):
        d = math.dist(a, b)
        if s <= d:
            return V(*[a[i] + (b[i] - a[i]) * s / d for i in range(3)])
        s -= d
    return V(*track[-1])


def look(s, yaw=0.0, pitch=-4.0):
    p, q = M.transform_location(T, spot(s)), M.transform_location(T, spot(s + 60))
    r = M.find_look_at_rotation(p, V(q.x, q.y, p.z))
    return p, R(0, pitch, r.yaw + yaw)


def shoot(p, r, size, hdr, save=None):
    """A new camera every time: its eye settles at once"""
    eye = p + V(0, 0, 152)
    cap = A.spawn_actor_from_class(unreal.SceneCapture2D, eye, r)
    c = cap.capture_component2d
    c.capture_every_frame = c.capture_on_movement = False
    c.fov_angle = 90
    c.set_editor_property("always_persist_rendering_state", True)
    c.capture_source = unreal.SceneCaptureSource.SCS_SCENE_COLOR_HDR if hdr else unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    rt = RL.create_render_target2d(world, size[0], size[1], unreal.TextureRenderTargetFormat.RTF_RGBA16F if hdr else unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    lamp.set_actor_location_and_rotation(eye + r.quaternion().rotate_vector(ahead), r, False, False)
    for _ in range(6 if hdr else 10):
        c.capture_scene()
    if save:
        RL.export_render_target(world, rt, OUT, save + ".png")
    px = RL.read_render_target_raw(world, rt) if hdr else [unreal.LinearColor(q.r / 255.0, q.g / 255.0, q.b / 255.0) for q in RL.read_render_target(world, rt)]
    A.destroy_actor(cap)
    y = sorted(0.2126 * q.r + 0.7152 * q.g + 0.0722 * q.b for q in px)
    return sum(y) / len(y), y[int(len(y) * 0.98)], sum(1 for q in y if q > 0.9) / len(y)


warm = look(900)
shoot(*warm, (320, 180), False)
unreal.AutomationLibrary.finish_loading_before_screenshot()

QUICK = "quick" in ARGS
for who, path in () if QUICK else (("Koca", "SK_Prisoner_G50_1"), ("Zargana", "SK_Zargana")):
    mesh = unreal.load_asset("/Game/Art/Characters/G50/" + path)
    for clip in ("Walk", "Run"):
        anim = unreal.load_asset("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_" + clip)
        p, r = look(900)
        dummy.set_actor_location_and_rotation(p, R(0, 0, r.yaw - 90), False, False)
        got = []
        for i in range(8):
            k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
            k.set_update_animation_in_editor(True)
            k.override_animation_data(anim, True, False, anim.get_play_length() * i / 8.0, 1.0)
            k.set_skinned_asset_and_update(None)
            k.set_skinned_asset_and_update(mesh)
            head = k.get_socket_location("Head")
            got.append(shoot(p, r, (160, 90), True)[0])
        unreal.log_warning("VV %s body %s %s: light %.4f .. %.4f, %.0f %% of the best at worst | %s | head %s" % (
            NAME, who, clip, min(got), max(got), 100 * min(got) / max(got), " ".join("%.4f" % g for g in got), head - p))
dummy.set_actor_location(V(0, 0, -50000), False, False)

line = []
for i in range(0 if QUICK else 14):
    s, yaw = 500 + i * 150, (0, 28, 0, -28)[i % 4]
    p, r = look(s, yaw)
    line.append(shoot(p, r, (320, 180), False) + (shoot(p, r, (160, 90), True)[0],))
    unreal.log_warning("VV %s line %4d cm yaw %3d: picture %.3f, bright part %.3f, white %4.1f %%, light %.4f" % ((NAME, s, yaw) + line[-1][:2] + (100 * line[-1][2], line[-1][3])))
for i, (s, yaw, pitch) in enumerate(((650, 0, -4), (950, 60, -2), (1400, 0, -4), (1850, -40, -8))):
    p, r = look(s, yaw, pitch)
    shoot(p, r, (1280, 720), False, "%s_%d" % (NAME, i + 1))
m = [q[0] for q in line] or [1]
if line:
    unreal.log_warning("VV %s line: picture %.3f .. %.3f (x%.1f), bright part up to %.3f, white up to %.1f %%" % (NAME, min(m), max(m), max(m) / min(m), max(q[1] for q in line), 100 * max(q[2] for q in line)))

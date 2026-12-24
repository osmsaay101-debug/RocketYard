"""G-134: pictures of the farm hut (outside, in the door, inside) and of the sea from below.
  ... out=<folder> [shots=hut_front,...] [hut=0,0] [sea=1: with the material that the game shows under water] [fill=0.7]
Every eye and target is in cm from the middle of the hut on its ground, turned with the hut; `sea` places are in the world.
"""
import math, sys, unreal
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
V, R, RL, M = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt
fills = []                                                               # without a window the sky hardly lights anything; only for the pictures of the hut
for yaw, pitch in ((-70, -20), (110, -20), (20, 50)):                                                   # across the corners of the hut (it is turned by -115)
    f = A.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 3000), R(pitch=pitch, yaw=yaw))
    f.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    f.light_component.set_cast_shadows(False)
    f.light_component.set_editor_property("atmosphere_sun_light", False)
    fills.append(f)


def say(m):
    unreal.log_warning("VV " + m)


for a in A.get_all_level_actors():                                       # as IslandAtmosphereController has it by day
    if isinstance(a, unreal.DirectionalLight) and a not in fills:
        moon = a.actor_has_tag("MoonLight")
        a.light_component.set_intensity(0.0 if moon else 3.8)
        if not moon:
            a.set_actor_rotation(R(pitch=-40, yaw=float(opt.get("sun", -100))), False)
    if isinstance(a, unreal.SkyLight):
        a.light_component.set_intensity(0.9)
        a.light_component.recapture_sky()
hut = next(a for a in A.get_all_level_actors() if a.get_actor_label() == "WorkFarm_Shed")
o, e = hut.get_actor_bounds(True)
say("hut at %s turned %s, bounds %s +- %s" % (hut.get_actor_location().to_tuple(), hut.get_actor_rotation().yaw, o.to_tuple(), e.to_tuple()))
P = hut.get_actor_transform()


def shot(name, at, to, fov):
    cap.set_actor_location_and_rotation(at, M.find_look_at_rotation(at, to), False, False)
    c.fov_angle = fov
    for _ in range(6):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        c.capture_scene()
    RL.export_render_target(world, rt, opt["out"], name + ".png")
    say(name)


H = {"hut_front": ((900, 0, 190), (0, 0, 180), 70), "hut_right": ((0, 900, 190), (0, 0, 180), 70), "hut_back": ((-900, 0, 190), (0, 0, 180), 70), "hut_left": ((0, -900, 190), (0, 0, 180), 70),
     "in_a": ((0, 0, 165), (300, 0, 150), 95), "in_b": ((0, 0, 165), (-300, 0, 150), 95), "in_c": ((0, 0, 165), (0, 300, 150), 95), "in_d": ((0, 0, 165), (0, -300, 150), 95),
     "hut_corner": ((760, -640, 175), (60, -60, 165), 65), "hut_corner2": ((700, 700, 175), (60, 60, 165), 65), "hut_hinge": ((520, 20, 160), (325, -150, 135), 62), "in_e": ((255, 70, 165), (-300, -20, 130), 95),
     "roof_in": ((150, 0, 150), (-200, 0, 330), 95), "hinge_near": ((420, -30, 215), (318, -112, 215), 55), "tools": ((60, 60, 150), (-60, -205, 60), 80)}
W = {"sea_shore": ((-9400, -8000, -60), (-7000, -8000, -40), 90), "sea_out": ((-10500, -9000, -120), (-13000, -9500, -150), 90), "sea_up": ((-10500, -9000, -120), (-9000, -8600, 200), 90),
     "sea_bridge": ((6300, -16500, -100), (6300, -14400, -60), 90)}
only = opt["shots"].split(",") if "shots" in opt else list(H) + list(W)
for n in only:
    for i, f in enumerate(fills):
        on = n in H and (i < 2 or n == "roof_in")                        # from below only for the picture of the roof's inside
        f.light_component.set_intensity(float(opt.get("fill", 0.7)) if on else 0.0)
        f.light_component.set_visibility(on)
    if n in H:
        at, to, fov = H[n]
        shot(n, P.transform_location(V(*at)), P.transform_location(V(*to)), fov)
    else:
        at, to, fov = W[n]
        shot(n, V(*at), V(*to), fov)

"""
G-126: smoking (UCOMP_Smoking) as the others see it and from the own eyes, at every moment that matters. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_smoking_g126.py out=C:/... [only=koca,zargana,own] [shots=draw,blow,..] [RestAt=x,y,z ..]"
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, ONLY = opt["out"], opt.get("only", "koca,zargana,own").split(",")
V, R, RL, M, X = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary, unreal.Transform
T, F = unreal.RYTestLibrary, unreal.RYSmokeFx
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
LOOKS = {"koca": "/Game/Art/Characters/G50/SK_Prisoner_G50_1", "zargana": "/Game/Art/Characters/G50/SK_Zargana"}
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1100, 800, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt
O = V(17700, -14900, 155)                                                          # the pier
# name: brand, what happens, drawn before it, seconds into it, paper left, lit
SHOTS = {
    "takeout": (0, F.TAKE_OUT, 0, 0.45, 1, False), "hold": (0, F.NONE, 0, 0.8, 1, False), "light": (0, F.LIGHT, 0, 0.75, 1, False), "lit": (0, F.NONE, 0, 1.6, 0.8, True),
    "draw": (0, F.NONE, 1.4, 0.2, 0.7, True), "blow": (0, F.BLOW, 1.8, 0.55, 0.6, True), "blow_late": (0, F.BLOW, 1.8, 1.4, 0.6, True), "ring": (2, F.RING, 1.0, 0.75, 0.5, True),
    "mint": (3, F.BLOW, 1.8, 0.7, 0.5, True), "cough": (1, F.COUGH, 1.0, 0.7, 0.4, True), "flick": (0, F.FLICK, 0, 0.3, 0.05, True),
}


def say(m):
    unreal.log_warning("VV " + m)


def light(at, power):
    p = A.spawn_actor_from_class(unreal.PointLight, at).point_light_component
    p.set_intensity(power)
    p.set_attenuation_radius(1500)
    p.set_cast_shadows(False)


def shot(name, eye, to=None, fov=70, turn=None):
    c.fov_angle = fov
    cap.set_actor_location_and_rotation(eye, turn or M.find_look_at_rotation(eye, to), False, False)
    for _ in range(5):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(6):
        c.capture_scene()
    RL.export_render_target(world, rt, OUT, name + ".png")


canteen = A.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.DormCanteen"), V(10640, -17400, 441), R())
canteen.debug_picture(1, 0, None, 0)                                               # fills the table of brands
for i in (-1, 1):
    light(O + V(380, i * 260, 260), 160)
light(O + V(420, 0, 200), 60)
for who in ONLY:
    look = unreal.load_asset(LOOKS.get(who) or "/Game/Art/Characters/G50/SK_%s_FPArms" % opt.get("hands", "Zargana"))
    for name in opt["shots"].split(",") if "shots" in opt else SHOTS:
        brand, fx, drawn, secs, left, lit = SHOTS[name]
        p = A.spawn_actor_from_class(unreal.CH_Prisoner, O + V(0, 0, 88), R(0, 0, 0))
        s = p.get_component_by_class(unreal.COMP_Smoking)
        if who == "own":
            p.mesh.set_visibility(False)
            p.headlamp_mesh.set_visibility(False)
            for k, v in opt.items():                                                   # RestAt=38,11,-15 ..: tries other places of the hands
                if k[0].isupper():
                    s.set_editor_property(k, V(*[float(x) for x in v.split(",")]))
            said = s.debug_picture(look, brand, fx, drawn, secs, left, lit, True, -4, V())
            cam = p.first_person_camera
            shot("own_" + name, cam.get_world_location(), None, 90, cam.get_world_rotation())
        else:
            T.pose_carrier_for_test(p, look, "None", None, X(), 0.3, 0, 0)
            eye = O + V(150, 75, 165)
            said = s.debug_picture(look, brand, fx, drawn, secs, left, lit, False, 0, eye)
            shot("%s_%s" % (who, name), eye, O + V(8, 0, 128), 58)
        say("%s %s: %s" % (who, name, said))
        A.destroy_actor(p)
        for a in A.get_all_level_actors():                                         # no smoke of the picture before
            if a.get_class().get_name() == "RYSmokeField":
                A.destroy_actor(a)

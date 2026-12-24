"""
G-122: the dorm yard at the game's own night (IslandAtmosphereController's preset), without opening the game. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_yard_g122.py [out=<folder>] [time=1] [only=yard,lamp] [day=1] [noshadow=1,2,3] [hide=<part of a label>] [gym=1]"
"""
import sys
import time

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
V = unreal.Vector
VIEWS = {                                                    # eye, target, fov, timed
    "top": ((11150, -16200, 5200), (11151, -16210, 400), 62, False),
    "door": ((12150, -16250, 610), (12500, -14300, 640), 90, True),          # leaving the house
    "yard": ((12900, -14700, 610), (9300, -17200, 480), 90, True),
    "gate": ((13350, -14900, 610), (11600, -16300, 620), 90, True),          # coming from the pier
    "pitch": ((10350, -16150, 605), (9000, -17900, 560), 90, True),
    "court": ((10700, -14700, 605), (9000, -15700, 560), 90, True),
    "pier": ((17300, -14900, 330), (12600, -15300, 700), 70, True),
    "inside": ((12150, -16900, 610), (12150, -18200, 600), 90, True),
    "lamp1": ((12500, -15200, 610), (13230, -14340, 1300), 50, False),
    "lamp3": ((10300, -15750, 610), (8915, -16480, 1150), 60, False),
    "head": ((12350, -14250, 1150), (13230, -14340, 1390), 40, False),
    "over": ((14700, -12700, 1900), (11600, -15800, 600), 70, False),
    "lamp2": ((11300, -15000, 610), (11080, -16180, 1200), 60, False),
    # G-124: the gym; gym=1 adds what the game itself puts there
    "gym": ((12830, -16200, 620), (13180, -15900, 500), 90, True),
    "gym2": ((13330, -15400, 640), (13040, -15800, 520), 90, True),
    # G-123: the horns on the front wall and the board before it
    "front": ((12050, -15350, 610), (12150, -16450, 640), 80, True),
    "horn": ((12560, -16130, 610), (12620, -16451, 690), 50, False),
    "horn_side": ((12470, -16585, 690), (12620, -16600, 702), 55, False),
    "board": ((11800, -16330, 606), (11800, -16545, 590), 52, False),
    "board_side": ((11560, -16260, 606), (11805, -16545, 560), 55, False),
}
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in EAS.get_all_level_actors():
    if isinstance(a, unreal.IslandAtmosphereController):
        a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON if "day" in opt else unreal.IslandAtmospherePreset.NIGHT_MOON)
        unreal.log_warning("VV night set on %s" % a.get_actor_label())
    elif "hide" in opt and opt["hide"] in a.get_actor_label():   # what a thing costs
        a.set_is_temporarily_hidden_in_editor(True)
        unreal.log_warning("VV hidden %s" % a.get_actor_label())
    elif a.get_actor_label().startswith("Dorm_Boat"):        # the ships are out
        a.set_is_temporarily_hidden_in_editor(True)
    elif "noshadow" in opt and isinstance(a, unreal.SpotLight) and a.get_actor_label()[:6] in ["G122_" + i for i in opt["noshadow"].split(",")]:
        a.light_component.set_cast_shadows(False)            # what the shadows cost
if "gym" in opt:
    unreal.GymStation.spawn_for_yard_picture(world)
cap = EAS.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
RL = unreal.RenderingLibrary
rt = RL.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt
unreal.AutomationLibrary.finish_loading_before_screenshot()
total = []
for name, (e, t, fov, timed) in VIEWS.items():
    if "only" in opt and name not in opt["only"].split(","):
        continue
    e, t = V(*e), V(*t)
    cap.set_actor_location_and_rotation(e, unreal.MathLibrary.find_look_at_rotation(e, t), False, False)
    c.fov_angle = fov
    for _ in range(12):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(25):                                      # the eye gets used to the dark
        c.capture_scene()
    if timed and "time" in opt:
        runs = []
        for _ in range(4):
            RL.read_render_target_pixel(world, rt, 0, 0)
            s = time.perf_counter()
            for _ in range(25):
                c.capture_scene()
            RL.read_render_target_pixel(world, rt, 0, 0)
            runs.append((time.perf_counter() - s) / 25 * 1000)
        total.append(min(runs))
        unreal.log_warning("VV %-7s %6.2f ms" % (name, min(runs)))
    if "out" in opt:
        RL.export_render_target(world, rt, opt["out"], name + ".png")
if total:
    unreal.log_warning("VV mean    %6.2f ms" % (sum(total) / len(total)))

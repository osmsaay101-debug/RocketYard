"""G-34: how long the main island takes to draw from fixed places, without opening the editor or the game.

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> [map=/Game/...] [out=<folder>]"

Each view is captured many times in a row; reading the picture back at the end waits for the graphics card, so the time per
capture is the real cost. 1920x1080 shows the whole cost, 480x270 mostly the triangles and draw calls. Compare runs made
right after each other only. With out= every view is also saved as a picture.
"""
import sys
import time
import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
VIEWS = {
    "isl_all": ((14000, -22000, 14000), (-1500, -3000, 0), 60),
    "isl_fish": ((-11600, -8400, 500), (-9300, -6900, 200), 75),
    "isl_log": ((-300, -4700, 750), (-2000, -3100, 500), 75),
    "isl_farm": ((-2600, -13800, 900), (-5500, -11000, 450), 75),
    "isl_road": ((-1800, -9300, 620), (-1800, -5000, 560), 80),
    "isl_gate": ((2000, -14400, 620), (4200, -14400, 520), 80),
    "isl_bridge": ((5300, -13500, 700), (6600, -14400, 400), 75),
    "isl_volc": ((-1800, -3500, 900), (-1800, 1200, 900), 75),
    "isl_forest": ((-5200, -3400, 620), (-6800, -2700, 560), 80),
    "isl_cave": ((-1800, 2500, 420), (-1800, 4200, 380), 85),
}
DORM = {
    "air": ((20500, -9800, 5200), (11800, -16200, 200), 60),                       # everything at once
    "pier": ((17300, -14900, 330), (13000, -15900, 420), 90),                      # arriving by boat
    "beach": ((14900, -17900, 420), (14300, -14800, 380), 90),
    "yard": ((12900, -14700, 610), (9300, -17200, 480), 90),
    "ridge": ((8200, -18900, 1000), (12500, -15500, 400), 90),                     # the whole island from the cliff
    "bridge": ((7000, -14400, 560), (11000, -15500, 480), 90),
    "main": ((3000, -13500, 900), (11500, -16000, 500), 70),                       # from the main island
    "close": ((11500, -19150, 640), (10900, -19900, 620), 90),                     # plants in front of the nose
}
unreal.EditorLoadingAndSavingUtils.load_map(opt.get("map", "/Game/Maps/Main/Map_Island_Main"))
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
cap = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
RL = unreal.RenderingLibrary
big, small = [RL.create_render_target2d(world, *s, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB) for s in ((1920, 1080), (480, 270))]
unreal.AutomationLibrary.finish_loading_before_screenshot()


def cost(rt, n=40):
    c.texture_target = rt
    best = []
    for _ in range(4):
        RL.read_render_target_pixel(world, rt, 0, 0)
        t = time.perf_counter()
        for _ in range(n):
            c.capture_scene()
        RL.read_render_target_pixel(world, rt, 0, 0)
        best.append((time.perf_counter() - t) / n * 1000)
    return sorted(best)[0]


tot = [0, 0]
for name, (a, b, fov) in VIEWS.items():
    a, b = unreal.Vector(*a), unreal.Vector(*b)
    cap.set_actor_location_and_rotation(a, unreal.MathLibrary.find_look_at_rotation(a, b), False, False)
    c.fov_angle = fov
    c.texture_target = big
    for _ in range(10):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    r = cost(big), cost(small)
    tot = [tot[0] + r[0], tot[1] + r[1]]
    if "out" in opt:
        c.texture_target = big
        for _ in range(12):
            c.capture_scene()
        RL.export_render_target(world, big, opt["out"], "view_%s.png" % name)
    unreal.log_warning("VV [G30] %-7s 1080p %6.2f ms   270p %6.2f ms" % (name, *r))
unreal.log_warning("VV [G30] mean    1080p %6.2f ms   270p %6.2f ms" % (tot[0] / len(VIEWS), tot[1] / len(VIEWS)))

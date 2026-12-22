"""G-47: pictures and drawing time of the dorm building, inside and outside, without opening the game (see measure_dorm_view_g30.py).

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> [out=<folder>] [only=a,b] [time=0] [dump=1]"
"""
import sys
import time
import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
VIEWS = {
    "front": ((12950, -15150, 720), (12150, -16650, 640), 75),
    "corner": ((13500, -15800, 900), (12300, -17300, 620), 75),
    "side": ((13750, -17900, 640), (12600, -17300, 600), 80),
    "back": ((11000, -19050, 760), (12100, -18200, 620), 80),
    "corridor": ((12150, -16620, 610), (12150, -18300, 570), 90),
    "cell_in": ((12430, -17080, 610), (12620, -17330, 520), 95),
    "cell_bed": ((12350, -17000, 610), (12640, -17280, 500), 80),
    "cell_wc": ((12380, -17250, 600), (12640, -17040, 490), 80),
}
if "only" in opt:
    VIEWS = {k: VIEWS[k] for k in opt["only"].split(",")}
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if "dump" in opt:
    for a in actors.get_all_level_actors():
        l = a.get_actor_location()
        if abs(l.x - 12150) < 750 and abs(l.y + 17440) < 1150:
            m = a.get_component_by_class(unreal.StaticMeshComponent)
            mesh = m.static_mesh if m else None
            o, e = a.get_actor_bounds(False)
            unreal.log_warning("DD %s | %s | %s | %.0f %.0f %.0f yaw %.0f | ext %.0f %.0f %.0f | %s %s" % (
                a.get_actor_label(), a.get_class().get_name(), mesh.get_name() if mesh else "-", l.x, l.y, l.z, a.get_actor_rotation().yaw,
                e.x, e.y, e.z, m.get_collision_profile_name() if m else "", [str(s.material_interface.get_path_name()) for s in mesh.static_materials] if mesh and a.get_actor_label() in (
                    "Dorm_Cellblock_Main", "Dorm_Cell01_Bed", "Dorm_Cell01_SinkMirror", "Dorm_Cell01_ToiletChair", "Dorm_Cell01_ToiletBucket", "Dorm_Cell01_WallTP") else ""))
cap = actors.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
RL = unreal.RenderingLibrary
big = RL.create_render_target2d(world, 1920, 1080, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = big
unreal.AutomationLibrary.finish_loading_before_screenshot()
total = 0.0
for name, (a, b, fov) in VIEWS.items():
    a, b = unreal.Vector(*a), unreal.Vector(*b)
    cap.set_actor_location_and_rotation(a, unreal.MathLibrary.find_look_at_rotation(a, b), False, False)
    c.fov_angle = fov
    for _ in range(10):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    best = 0.0
    if opt.get("time") != "0":
        runs = []
        for _ in range(3):
            RL.read_render_target_pixel(world, big, 0, 0)
            t = time.perf_counter()
            for _ in range(15):
                c.capture_scene()
            RL.read_render_target_pixel(world, big, 0, 0)
            runs.append((time.perf_counter() - t) / 15 * 1000)
        best = min(runs)
        total += best
    if "out" in opt:
        for _ in range(12):
            c.capture_scene()
        RL.export_render_target(world, big, opt["out"], "in_%s.png" % name)
    unreal.log_warning("VV [G47] %-9s %6.2f ms" % (name, best))
unreal.log_warning("VV [G47] mean      %6.2f ms" % (total / len(VIEWS)))

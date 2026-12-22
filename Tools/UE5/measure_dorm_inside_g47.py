"""G-47: pictures and drawing time of the dorm building, inside and outside, without opening the game (see measure_dorm_view_g30.py).

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> [out=<folder>] [only=a,b] [time=0] [dump=1] [fix=1] [old=1: without the G-60 pieces]"
  fix=1 also puts up what the server adds when a match starts (ADormFixture: loose objects, a lamp in every cell, the paper rolls).
  mirror=<cell 1..8> [still=1]: a working mirror there (G-64) with only=mirror,mirror_side,mirror_far; still=1 times the views without redrawing the reflection
  only=c1a,c1b .. c8b, hole, hole_half, hole_open, hole_out, door_out, door_in, radio (G-60)
  only=paper,paper_seat (with fix=1): the first cell's paper roll, standing in front of it and from the toilet (G-57)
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
    "cell1": ((12345, -17975, 615), (12640, -18290, 500), 90),
    "cell6": ((11960, -17570, 615), (11640, -17850, 500), 90),
}
for i in range(8):                       # G-60: every cell from its doorway (a) and from beside the sink (b)
    side, y0 = 1 if i < 4 else -1, -18340 + 400 * (i % 4)
    q = lambda u, v, z: (12150 + side * v * 100, y0 + u * 100, 445 + z * 100)
    VIEWS["c%da" % (i + 1)] = (q(3.62, 1.85, 1.62), q(0.55, 4.7, 0.95), 88)
    VIEWS["c%db" % (i + 1)] = (q(0.42, 1.95, 1.62), q(3.55, 4.7, 0.95), 88)
VIEWS.update({
    "hole": ((12185, -17960, 600), (12150, -18356, 540), 75),
    "hole_out": ((11950, -18530, 610), (12160, -18370, 500), 95),
    "door_out": ((12330, -16050, 615), (12150, -16620, 575), 70),
    "door_in": ((12110, -17020, 610), (12150, -16620, 575), 80),
    "sign4": ((12185, -16880, 640), (12293, -16945, 690), 45),          # G-62: the number signs from the corridor and from inside
    "sign6": ((12105, -17800, 650), (12007, -17740, 690), 45),
    "sign_in": ((11830, -17770, 640), (11985, -17740, 685), 45),
    "fronts": ((12050, -17600, 610), (12330, -17200, 560), 90),
    "mirror": ((12385, -18130, 612), (12425, -18240, 597), 70),          # G-64, with mirror=1: the first cell's mirror (found on the map below)
    "mirror_side": None, "mirror_far": None,
    "radio": ((12475, -18225, 600), (12425, -18320, 572), 50),
})
VIEWS["hole_half"] = VIEWS["hole_open"] = VIEWS["hole"]
ROLL = {"hole_half": 0.5, "hole_open": 1.0, "hole_out": 1.0}
POSTER = None
TIMED = ("front", "corner", "side", "back", "corridor", "cell_in", "cell_bed", "cell_wc")
if "only" not in opt and "extra" not in opt:
    VIEWS = {k: VIEWS[k] for k in TIMED}   # the timed set stays comparable
if "only" in opt:
    VIEWS = {k: VIEWS.get(k) for k in opt["only"].split(",")}   # the paper views are found on the map below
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
if "fix" in opt:
    D = "/Game/Art/DormIsland/"
    def put(name, x, y, z, cull):
        a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, z), unreal.Rotator(yaw=90))
        a.static_mesh_component.set_static_mesh(unreal.load_asset(D + name))
        a.static_mesh_component.set_cull_distance(cull)
        return a.static_mesh_component
    put("SM_Dorm_CellDecor", 12150, -17500, 445, 2800)
    has = lambda n: "old" not in opt and unreal.EditorAssetLibrary.does_asset_exist(D + n)              # G-60; door=1 is the locked door of the night
    if has("SM_Dorm_CellDecorB"):
        put("SM_Dorm_CellDecorB", 12150, -17500, 445, 2800)
    if has("SM_Dorm_MainDoor_L"):
        for n, dx in (("L", 115), ("R", -115)):
            put("SM_Dorm_MainDoor_" + n, 12150 + dx, -17500 + 892, 445, 0).set_world_rotation(unreal.Rotator(yaw=90 + (0 if "door" in opt else -95 if n == "L" else 95)), False, False)
        if "door" in opt:
            put("SM_Dorm_MainDoor_Lock", 12150, -17500 + 892, 445, 4000)
    if has("SM_Dorm_EscapePoster"):
        POSTER = put("SM_Dorm_EscapePoster", 12150, -17500 - 855.7, 445, 4000).create_dynamic_material_instance(0)
    for s in (1, -1):
        for x0 in (-840, -440, -40, 360):
            x, y = 12150 + s * 320, -17500 + x0 + 200
            put("SM_Dorm_CellLamp", x, y, 788, 4000)
            put("SM_Dorm_CellLampCord", x, y - 30, 785, 2000).set_cast_shadow(False)
            l = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(x, y, 758)).get_component_by_class(unreal.PointLightComponent)
            l.set_mobility(unreal.ComponentMobility.MOVABLE)
            l.set_editor_properties({"intensity_units": unreal.LightUnits.LUMENS, "intensity": float(opt.get("lumens", 500)), "attenuation_radius": 430.0,
                "source_radius": 4.0, "cast_shadows": False, "max_draw_distance": 3000.0, "max_distance_fade_range": 600.0})
            l.set_light_color(unreal.LinearColor(1.0, 0.78, 0.5))
    of = lambda name: [a for a in actors.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh
                       and a.static_mesh_component.static_mesh.get_name() == name]
    at = lambda a, x, y, z: a.get_actor_transform().transform_location(unreal.Vector(x, y, z))
    toilets, rolls = of("SM_Toilet_Chair"), of("SM_WallTPDispenser")
    for t in rolls:
        near = sorted(toilets, key=lambda c: c.get_actor_location().distance2d(t.get_actor_location()))
        unreal.log_warning("VV [G57] %s: toilets %s cm away" % (t.get_actor_label(), ["%.0f" % c.get_actor_location().distance2d(t.get_actor_location()) for c in near[:2]]))
        for name in ("SM_Dorm_PaperRoll", "SM_Dorm_PaperSheet"):
            p = at(t, 17.2, 0, 71.7)
            c = put(name, p.x, p.y, p.z, 2000)
            c.set_world_rotation(t.get_actor_rotation(), False, False)
    seat = min(toilets, key=lambda c: c.get_actor_location().distance2d(rolls[0].get_actor_location()))
    v = lambda p: (p.x, p.y, p.z)
    for k, a in (("paper", at(rolls[0], 95, 45, 125)), ("paper_seat", at(seat, 60, 0, 116))):
        if k in VIEWS:
            VIEWS[k] = (v(a), v(at(rolls[0], 17, 0, 66)), 70)
MIRROR = None
if "mirror" in opt:                      # mirror=<cell>: ADormMirror over that sink, with a prisoner where the player stands
    sinks = [a for a in actors.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh
             and a.static_mesh_component.static_mesh.get_name() == "SM_PrisonSinkMirror"]
    want = (12150 + (1 if int(opt["mirror"]) < 5 else -1) * 275, -18340 + 400 * ((int(opt["mirror"]) - 1) % 4) + 12)
    sink = min(sinks, key=lambda a: abs(a.get_actor_location().x - want[0]) + abs(a.get_actor_location().y - want[1]))
    T = unreal.Transform(sink.get_actor_location(), sink.get_actor_rotation(), unreal.Vector(1, 1, 1))
    on = lambda x, y, z: T.transform_location(unreal.Vector(x, y, z))
    MIRROR = actors.spawn_actor_from_class(unreal.DormMirror, on(3.75, 0, 152), sink.get_actor_rotation())
    unreal.log_warning("VV [G64] %s, mirror %s" % (sink.get_actor_label(), MIRROR))
    who = actors.spawn_actor_from_class(unreal.SkeletalMeshActor, on(78, 0, 0), unreal.Rotator(yaw=sink.get_actor_rotation().yaw + 90))
    body = who.skeletal_mesh_component
    body.set_skinned_asset_and_update(unreal.load_asset("/Game/Art/Characters/G50/SK_Prisoner_G50_1"))
    idle = unreal.load_asset("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Idle")
    body.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    body.override_animation_data(idle, False, False, 0.5, 1.0)
    body.set_update_animation_in_editor(True)
    body.set_lighting_channels(True, True, False)
    v3 = lambda p: (p.x, p.y, p.z)
    VIEWS.update({k: q for k, q in {"mirror": (v3(on(92, 0, 160)), v3(on(0, 0, 152)), 75), "mirror_side": (v3(on(120, 70, 162)), v3(on(0, 0, 150)), 75),
                                    "mirror_far": (v3(on(260, -60, 162)), v3(on(0, 0, 130)), 75)}.items() if k in VIEWS})
VIEWS = {k: q for k, q in VIEWS.items() if q}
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
    if MIRROR:                           # through his own eyes: he sees his body only in the glass
        c.hide_actor_components(who, True) if name == "mirror" else c.clear_hidden_components()
    if POSTER:
        POSTER.set_scalar_parameter_value("Roll", ROLL.get(name, 0.0))
    if MIRROR:
        for _ in range(4):
            MIRROR.reflect_now(a)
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
                if MIRROR and "still" not in opt:
                    MIRROR.reflect_now(a)
                c.capture_scene()
            RL.read_render_target_pixel(world, big, 0, 0)
            runs.append((time.perf_counter() - t) / 15 * 1000)
        best = min(runs)
        total += best
    if "out" in opt:
        if MIRROR:
            MIRROR.reflect_now(a)
        for _ in range(12):
            c.capture_scene()
        RL.export_render_target(world, big, opt["out"], "in_%s.png" % name)
    unreal.log_warning("VV [G47] %-9s %6.2f ms" % (name, best))
unreal.log_warning("VV [G47] mean      %6.2f ms" % (total / len(VIEWS)))

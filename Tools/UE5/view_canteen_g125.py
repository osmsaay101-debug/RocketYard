"""
G-125: pictures of the dorm's canteen (ADormCanteen: open, being shut, shut; the keeper at his work) by day and by night, and what it costs to draw.
Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_canteen_g125.py out=C:/... [shots=customer,front,..]"
  ... cost     instead of the pictures: ms per frame from three places, without a canteen, with the old one (as long as its meshes are there) and with the new one
"""
import sys
import time

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
V, R, RL, M = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary
import re
_row = re.search(r'^Canteen,"\(X=([-\d.]+),Y=([-\d.]+),Z=([-\d.]+)\)",([-\d.]+)', open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "Content/Data/DT_DormLayout.csv", encoding="utf-8").read(), re.M)
SPOT, YAW = tuple(float(_row.group(i)) for i in (1, 2, 3)), float(_row.group(4))      # where the users have put it (G-129)
PLACE = unreal.Transform(V(*SPOT), R(yaw=YAW))
DIR = "/Game/Art/DormIsland/Canteen/"
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1440, 800, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt
fill = A.spawn_actor_from_class(unreal.DirectionalLight, V(*SPOT), R(pitch=-25, yaw=165))    # without a window the sky hardly lights anything; only for the pictures
fill.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
fill.light_component.set_cast_shadows(False)
fill.light_component.set_editor_property("atmosphere_sun_light", False)


def say(m):
    unreal.log_warning("VV " + m)


def light(night):
    """As IslandAtmosphereController has it in the morning and at night"""
    for a in A.get_all_level_actors():
        if a == fill:
            a.light_component.set_intensity(0.0 if night else float(opt.get("fill", 1.1)))
        elif isinstance(a, unreal.DirectionalLight):
            moon = a.actor_has_tag("MoonLight")
            a.light_component.set_intensity((1.55 if moon else 0.0) if night else (0.0 if moon else 3.8))
            a.set_actor_rotation((R(pitch=-44, yaw=130) if moon else R(pitch=16, yaw=25)) if night else R(pitch=-40, yaw=-100), False)
        if isinstance(a, unreal.SkyLight):
            a.light_component.set_intensity(0.26 if night else 0.9)
            a.light_component.recapture_sky()


def aim(at, to, fov):
    at, to = [PLACE.transform_location(V(*p)) for p in (at, to)]
    cap.set_actor_location_and_rotation(at, M.find_look_at_rotation(at, to), False, False)
    c.fov_angle = fov


def shot(name, at, to, fov):
    aim(at, to, fov)
    for _ in range(6):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        c.capture_scene()
    RL.export_render_target(world, rt, opt["out"], name + ".png")


def canteen():
    return A.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.DormCanteen"), V(*SPOT), R(yaw=YAW))


def clip(n):
    return unreal.load_asset("/Game/Art/Characters/G50/Anim_Trader_Canteen_" + n)


def around():
    """What of the map stands where the hut is, and the ground below it"""
    kinds = [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2]
    hit = unreal.SystemLibrary.box_overlap_components(world, PLACE.transform_location(V(-10, 0, 150)), V(215, 135, 125) if abs(YAW) % 180 > 45 else V(135, 215, 125), kinds, None, [])
    for h in hit or []:
        say("in the way: %s %s" % (h.get_owner().get_actor_label(), h.get_name()))
    low = []
    for x in (-120, -60, 0, 60, 130, 220):
        for y in (-200, -100, 0, 100, 200):
            at = PLACE.transform_location(V(x, y, 0))
            r = unreal.SystemLibrary.line_trace_single(world, at + V(0, 0, 60), at - V(0, 0, 200), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
            low.append("%.1f" % (r.to_tuple()[4].z - SPOT[2]) if r else "none")
    say("ground against the hut's floor: " + " ".join(low))


def pictures():
    around()
    hut = canteen()
    walk = unreal.load_asset("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Walk")
    # name, night, shutter, at the chain, clip, seconds into it, what he hands over, eye, looks at, fov
    cust, shelf = ((190, 6, 172), (50, 0, 140), 90), ((150, 40, 165), (40, 30, 135), 65)
    front, three = ((430, -40, 172), (40, 0, 165), 75), ((560, -330, 185), (50, 0, 160), 60)
    shots = {
        "customer": (0, 1, 0, None, 1.0, -1) + cust, "front": (0, 1, 0, None, 1.0, -1) + front, "whole": (0, 1, 0, None, 1.0, -1) + three, "goods": (0, 1, 0, None, 1.0, -1) + shelf,
        "wipe": (0, 1, 0, clip("Wipe"), 1.2, -1) + cust, "greet": (0, 1, 0, clip("Greet"), 0.9, -1) + cust, "serve": (0, 1, 0, clip("Serve"), 0.5, 4) + cust, "shrug": (0, 1, 0, clip("Shrug"), 0.9, -1) + cust,
        "chain": (0, 0.6, 1, clip("Chain"), 0.6, -1) + ((230, -60, 168), (30, 60, 150), 80), "walks": (0, 1, 0.5, walk, 0.5, -1) + cust, "shut": (0, 0, 1, None, 0.1, -1) + front,
        "side": (0, 1, 0, None, 1.0, -1) + ((260, 520, 175), (20, 0, 130), 70), "back": (0, 1, 0, None, 1.0, -1) + ((-470, -420, 200), (0, 0, 130), 70),
        "yard": (0, 1, 0, None, 1.0, -1) + ((900, 1300, 190), (0, 0, 150), 70),
        "night_shut": (1, 0, 1, None, 0.1, -1) + three, "night_shut_near": (1, 0, 1, None, 0.1, -1) + front, "evening_chain": (1, 0.6, 1, clip("Chain"), 0.6, -1) + front,
    }
    only, was = opt["shots"].split(",") if "shots" in opt else list(shots), None
    for name in only:
        night, up, chained, what, secs, serves, at, to, fov = shots[name]
        if night != was:
            light(night)
            was = night
        said = hut.debug_picture(up, chained, what, secs, serves)
        shot(name, at, to, fov)
        say("%s: %s" % (name, said))


def cost(n=60):
    rts = [RL.create_render_target2d(world, *s, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB) for s in ((1920, 1080), (480, 270))]
    light(0)

    def old():
        made = []
        for m, at in [(DIR + "SM_DormCanteen", (0, 0, 0)), (DIR + "SM_DormCanteen_Stock", (0, 0, 0))]:
            a = A.spawn_actor_from_object(unreal.load_asset(m), V(*[s + d for s, d in zip(SPOT, at)]))
            a.static_mesh_component.set_custom_primitive_data_float(1, 1.0)
            made.append(a)
        return made

    def new():
        hut = canteen()
        say(hut.debug_picture(1, 0, None, 1.0))
        return [hut]

    for name, make in (("none", lambda: []), ("old", old), ("new", new), ("none again", lambda: [])):
        try:
            made = make()
        except Exception as e:
            say("%s: left out, %s" % (name, e))
            continue
        for view, at, to, fov in (("customer", (190, 6, 172), (50, 0, 140), 90), ("front", (430, -40, 172), (40, 0, 165), 75), ("yard", (900, 1300, 190), (0, 0, 150), 90)):
            aim(at, to, fov)
            out = []
            for r in rts:
                c.texture_target = r
                for _ in range(10):
                    c.capture_scene()
                unreal.AutomationLibrary.finish_loading_before_screenshot()
                best = 1e9
                for _ in range(5):
                    RL.read_render_target_pixel(world, r, 0, 0)
                    t = time.perf_counter()
                    for _ in range(n):
                        c.capture_scene()
                    RL.read_render_target_pixel(world, r, 0, 0)
                    best = min(best, (time.perf_counter() - t) / n * 1000)
                out.append(best)
            say("cost %-10s %-8s 1080p %6.2f ms   270p %6.2f ms" % (name, view, *out))
        for a in made:
            A.destroy_actor(a)


cost() if "cost" in sys.argv[1:] else pictures()

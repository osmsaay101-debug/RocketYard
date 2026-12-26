"""G-53: pictures and drawing time of the new rocket in the silo, without opening the game. The map is changed in memory only, never saved.

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> [out=<folder>] [only=a,b] [time=0] [dump=1] [sets=new,bare,flat,old] [yaw=180] [parts=3] [site=1] [WorkLight_1=lumens,aim,outer,inner] [sitter=1 body=<skeletal mesh>] [door=110] [aim=<cm>]"
  parts: how many of the twelve are on. sets: new = the scrap rocket, bare = the skeleton without parts, flat = the same without lamp shadows, old = what is on the map now; all after one loading. yaw: which way the door looks, 0 = towards +Y, 180 = towards the tunnel.
  G-173 (with site=1): tasks=Rivets:1:4:1.78,Cables:0:3:1.33 = the close-up of a task of the rig: name, stage, seconds the bot has worked, width : height of the screen;
  fill=0.25: light for those. sets: plain = without the details of G-173, lit = the show before the launch, prelaunch=4 seconds after it began (last, it stays on).
"""
import math
import sys
import time

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
PAD = unreal.Vector(-1800, 10000, float(opt.get("z", 185)))
YAW = float(opt.get("yaw", 180))
# camera and target in cm from the middle of the pad, before the yaw; field of view
VIEWS = {
    "front": ((230, 730, 110), (0, 0, 320), 76),
    "right": ((-470, 520, 110), (0, 0, 320), 74),
    "back": ((-420, -640, 130), (0, 0, 330), 75),
    "floor": ((-130, 330, 420), (20, -60, 225), 75),
    "seats": ((0, 60, 385), (60, -150, 230), 90),
    "wood": ((-260, 300, 110), (-60, 60, 110), 60),
    "tail": ((560, -420, 150), (0, 0, 190), 62),
    "leg": ((330, 470, 120), (130, 150, 150), 62),
    "sill": ((-60, 470, 330), (20, 180, 200), 60),
    "far": ((-560, 900, 150), (0, 0, 470), 74),
    "nose": ((-420, 760, 560), (0, 0, 740), 62),
    "door": ((-150, 440, 340), (10, 180, 305), 68),
    "wall": ((-260, 330, 330), (-130, 130, 330), 62),
    "in": ((20, 110, 370), (-30, -120, 330), 95),
    "inleft": ((90, -20, 370), (-120, 60, 340), 95),
    "tanks": ((-560, 330, 150), (-140, 0, 330), 72),
    "gas": ((600, 330, 170), (170, 60, 330), 72),
    "belt": ((-330, 380, 130), (-150, 120, 190), 60),
    "oxygen": ((250, 420, 260), (90, 170, 265), 58),
    "engine": ((-330, 360, 55), (0, 0, 110), 58),
    "helm": ((25, 100, 325), (3, -10, 288), 60),
    "dish": ((330, 620, 560), (90, 160, 620), 50),
    "lamps": ((-60, 470, 390), (0, 185, 430), 58),
    "thruster": ((-470, 190, 50), (-235, 0, 95), 55),
    "battery": ((330, 440, 90), (170, 210, 10), 55),
    "up": ((0, 60, 340), (0, -40, 640), 95),
    "pumps": ((-300, -250, 95), (0, -40, 90), 62),
    "whole": ((-640, 860, 120), (0, 0, 420), 68),
    "side": ((-900, -120, 150), (0, 0, 420), 66),
    "hull": ((-380, -330, 420), (-60, -120, 430), 58),
    "consoles": ((-10, 40, 345), (10, -150, 300), 85),
}
if "only" in opt:
    VIEWS = {k: VIEWS[k] for k in opt["only"].split(",")}
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
S = "/Game/Art/Rocket/Scrap/"
C, SN = math.cos(math.radians(YAW)), math.sin(math.radians(YAW))


def log(m):
    unreal.log_warning("VV [G53] " + m)


def at(x, y, z):
    return unreal.Vector(PAD.x + C * x - SN * y, PAD.y + SN * x + C * y, PAD.z + z)


OLD, NEW, LAMPS, PARTS, SEATED = [], [], [], [], []
for a in actors.get_all_level_actors():
    l = a.get_actor_location()
    if (l - PAD).length() > 1900 and "Rocket" not in a.get_actor_label():
        continue
    ms = [m for m in a.get_components_by_class(unreal.StaticMeshComponent) if m.static_mesh]
    if "dump" in opt:
        o, e = a.get_actor_bounds(False)
        log("DD %s | %s | %s | %.0f %.0f %.0f yaw %.0f | mid %.0f %.0f %.0f ext %.0f %.0f %.0f" % (
            a.get_actor_label(), a.get_class().get_name(), ",".join(m.static_mesh.get_name() for m in ms)[:120], l.x, l.y, l.z, a.get_actor_rotation().yaw, o.x, o.y, o.z, e.x, e.y, e.z))
    for m in ms:
        if m.static_mesh.get_name() in ("SM_Rocket_LaunchPad", "SM_Rocket_Flyer", "SM_Rocket_Full", "SM_Rocket_Stage1_Frame", "SM_Rocket_Stage2_Hull"):
            OLD.append(m)


def put(name, p, yaw=0.0, mat=None):
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, p, unreal.Rotator(yaw=YAW + yaw))
    m = a.static_mesh_component
    m.set_mobility(unreal.ComponentMobility.MOVABLE)
    m.set_static_mesh(unreal.load_asset(S + name))
    if mat:
        m.set_material(0, unreal.load_asset(S + mat))
    NEW.append(m)


SITE = next((a for a in actors.get_all_level_actors() if isinstance(a, unreal.RocketSiteBase)), None) if opt.get("site") == "1" else None
if SITE:  # the real thing: the site's own rocket, pad and lamps (Tools/UE5/place_rocket_g53.py put it here)
    n = int(opt.get("parts", 3))
    for l in SITE.get_components_by_class(unreal.LightComponent):
        if l.get_name() == "CabinLight":
            l.set_visibility(n >= 11)
        if l.get_name() in opt:  # try other values: WorkLight_1=lumens,aim,outer,inner
            lm, aim, outer, inner = [float(v) for v in opt[l.get_name()].split(",")]
            l.set_editor_properties({"intensity": lm, "outer_cone_angle": outer, "inner_cone_angle": inner})
            l.set_world_rotation(unreal.MathLibrary.find_look_at_rotation(l.get_world_location(), at(0, 0, aim)), False, False)
    for m in SITE.get_components_by_class(unreal.StaticMeshComponent):
        w = m.get_name()
        need = int(w[-2:]) if w.startswith(("RocketPart_", "PartDetail_")) else {"DoorLeaf": 6, "HelmGlow": 11, "Igniter": 12}.get(w)
        if need:
            m.set_visibility(n >= need)
            PARTS.append(m)
        if w.startswith("PartCrate_"):
            m.set_visibility(True)
else:
    put("SM_RocketScrap_Frame", at(0, 0, 0))
    put("SM_RocketScrap_Floor", at(0, 0, 0))
    put("SM_RocketScrap_Pad", at(0, 0, 0))
    if int(opt.get("parts", 3)) > 5:  # the door, half open
        put("SM_RocketPart_06_Door", at(47, 196, 208), -float(opt.get("door", 110)))
        PARTS.append(NEW[-1])
    for need, extra in ((11, "11_Glow"), (12, "12_Igniter")):
        if int(opt.get("parts", 3)) >= need:
            put("SM_RocketPart_" + extra, at(0, 0, 0))
            PARTS.append(NEW[-1])
    for i in range(int(opt.get("parts", 3))):
        put("SM_RocketPart_%02d" % (i + 1), at(0, 0, 0))
        PARTS.append(NEW[-1])
    for x, y, lumens, aim in ((395, 235, 340, 300), (-400, 200, 230, 520), (330, -340, 230, 420)):  # the lamps look at the rocket; only the strong one throws shadows
        aim = float(opt.get("aim", aim))
        yaw = math.degrees(math.atan2(-y, -x)) + 90  # their front is -Y in Unreal
        put("SM_RocketScrap_WorkLamp", at(x, y, -65), yaw)
        put("SM_RocketScrap_WorkLampPane", at(x, y, -65), yaw)
        if opt.get("lamps") != "0":
            r = math.hypot(x, y)
            p = at(x - x / r * 14, y - y / r * 14, 131)
            l = actors.spawn_actor_from_class(unreal.SpotLight, p, unreal.MathLibrary.find_look_at_rotation(p, at(0, 0, aim)))
            s = l.get_component_by_class(unreal.SpotLightComponent)
            s.set_mobility(unreal.ComponentMobility.MOVABLE)
            s.set_editor_properties({"intensity_units": unreal.LightUnits.LUMENS, "intensity": lumens * float(opt.get("light", 1)), "attenuation_radius": 1100.0, "source_radius": 6.0,
                                     "outer_cone_angle": 58.0, "inner_cone_angle": 30.0, "cast_shadows": lumens > 300, "max_draw_distance": 4500.0, "max_distance_fade_range": 800.0})
            s.set_light_color(unreal.LinearColor(1.0, 0.86, 0.66))
            LAMPS.append(s)
if SITE:
    NEW = [m for m in SITE.get_components_by_class(unreal.StaticMeshComponent) if m.is_visible() and "Rocket" in m.static_mesh.get_name() and "Console" not in m.static_mesh.get_name()]
    LAMPS = [l for l in SITE.get_components_by_class(unreal.LightComponent) if l.is_visible() and l.get_name() != "ConsoleLight"]
if "old" in opt.get("sets", "") and not OLD:  # they left the map with G-53
    for n in ("SM_Rocket_Flyer", "SM_Rocket_LaunchPad"):
        a = actors.spawn_actor_from_class(unreal.StaticMeshActor, PAD)
        a.static_mesh_component.set_static_mesh(unreal.load_asset("/Game/Art/Rocket/" + n))
        OLD.append(a.static_mesh_component)
KIND = [("Wood", 0), ("School", 1), ("Plastic", 0), ("Fold", 0), ("School", 0), ("Wood", 1), ("Plastic", 0), ("Fold", 1)]
for k, (n, v) in enumerate(KIND):
    if k in (1, 6):  # two spots stay empty, those chairs stand on the pad
        put("SM_RocketChair_" + n, at(262, -75 + 14 * k, 0), 40 * k, "MI_RocketChair_%s_B" % n if v else None)
        continue
    an = -math.pi / 2 + 0.66 + k * (2 * math.pi - 1.32) / 7
    put("SM_RocketChair_" + n, at(118 * math.cos(an), -118 * math.sin(an), 208), -math.degrees(an + math.pi / 2) + (k * 37) % 13 - 6, "MI_RocketChair_%s_B" % n if v else None)
if opt.get("sitter") == "1":  # the seat's pose on chairs of every kind
    clips = opt.get("clips", "Sit_Rocket").split(",")
    for n, k in enumerate((0, 3, 4, 2)):
        an = -math.pi / 2 + 0.66 + k * (2 * math.pi - 1.32) / 7
        yaw = -math.degrees(an + math.pi / 2) + (k * 37) % 13 - 6 - 90  # +X of the seat = the chair's front
        up, back = float(opt.get("up", 0)), float(opt.get("back", 0))  # where the pose stands on the chair
        a = actors.spawn_actor_from_class(unreal.SkeletalMeshActor, at((118 + back) * math.cos(an), -(118 + back) * math.sin(an), 208 + up), unreal.Rotator(yaw=YAW + yaw - 90))
        sk = a.skeletal_mesh_component
        clip, body = unreal.load_asset("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_" + clips[n % len(clips)]), unreal.load_asset(opt["body"])
        sk.set_skinned_asset_and_update(body)
        if "V3" in opt["body"]:  # the others wear their own
            sk.set_material(0, unreal.load_asset("/Game/Art/Characters/Rigged/M_SK_Prisoner_V3"))
        sk.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        sk.set_update_animation_in_editor(True)
        sk.override_animation_data(clip, True, False, clip.get_play_length() * .4, 1.0)
        sk.set_skinned_asset_and_update(None)
        sk.set_skinned_asset_and_update(body)
        SEATED.append(a)
        inv = a.get_actor_transform()
        for b in ("pelvis", "calf_l", "calf_r", "foot_l", "hand_l", "head"):
            q = unreal.MathLibrary.inverse_transform_location(inv, sk.get_socket_location(b))
            log("%s %s side %.0f front %.0f up %.0f" % (clips[n % len(clips)], b, q.x, q.y, q.z))
if SITE:  # G-173: what the details add
    extra = [m for m in SITE.get_components_by_class(unreal.StaticMeshComponent) if m.get_name().startswith("PartDetail_") and m.static_mesh]
    log("details: %d meshes, %d triangles, materials %s" % (len(extra), sum(m.static_mesh.get_num_triangles(0) for m in extra), sorted({m.get_material(0).get_name() for m in extra})))
cap = actors.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
RL = unreal.RenderingLibrary
big = RL.create_render_target2d(world, 1600, 1000, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = big
for which in opt.get("sets", "new").split(","):
    for m in OLD:
        m.set_visibility(which == "old")
    for m in NEW + LAMPS:
        m.set_visibility(which != "old" and not (which == "bare" and m in PARTS) and not (which == "plain" and m.get_name().startswith("PartDetail_")))  # plain: without the details of G-173
    if which == "lit":  # G-173
        SITE.switch_prelaunch(True)
        SHOW = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.RocketPrelaunchFX)[0]
        SHOW.debug_advance(float(opt.get("prelaunch", 4)), at(*list(VIEWS.values())[0][0]))
        log("lamps lit: %d" % sum(m.is_visible() for m in SHOW.get_components_by_class(unreal.StaticMeshComponent)))
    for m in LAMPS if not SITE else []:
        m.set_cast_shadows(which in ("new", "bare") and m is LAMPS[0])
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    total = 0.0
    for name, (a, b, fov) in VIEWS.items():
        a, b = at(*a), at(*b)
        cap.set_actor_location_and_rotation(a, unreal.MathLibrary.find_look_at_rotation(a, b), False, False)
        c.fov_angle = fov
        if which == "lit":
            SHOW.debug_advance(0.1, a)  # the steam turns to the camera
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
            RL.export_render_target(world, big, opt["out"], "%s_%s.png" % (which, name))
        log("%s %-9s %6.2f ms" % (which, name, best))
    log("%s mean      %6.2f ms" % (which, total / len(VIEWS)))
if SITE and opt.get("tasks"):  # G-173: as the worker sees them
    lamp = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 0))
    lamp.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    lamp.light_component.set_intensity(float(opt.get("fill", 0.25)))
    lamp.light_component.set_cast_shadows(False)
    lamp.light_component.set_editor_property("atmosphere_sun_light", False)
    for k, words in enumerate(opt["tasks"].split(",")):
        name, stage, seconds, aspect = words.split(":")
        wide = float(aspect)
        eye = SITE.debug_pose_task(name, int(stage), float(seconds), wide)
        cap.set_actor_location_and_rotation(eye.translation, eye.rotation.rotator(), False, False)
        turn = eye.rotation.rotator()
        lamp.set_actor_rotation(unreal.Rotator(pitch=turn.pitch - 35, yaw=turn.yaw + 25), False)
        c.fov_angle = math.degrees(2 * math.atan(math.tan(math.radians(32)) / (16 / 9) * wide))  # the engine keeps what is seen up and down
        c.texture_target = small = RL.create_render_target2d(world, int(900 * wide), 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        for _ in range(8):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(12):
            c.capture_scene()
        RL.export_render_target(world, small, opt["out"], "task%02d_%s_%s.png" % (k, name, aspect))
        log("task %s stage %s at %s s, %s:1, eye %s" % (name, stage, seconds, aspect, eye.translation))

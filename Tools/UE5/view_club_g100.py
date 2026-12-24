"""G-100: the show on the club ship at its berth: pictures and drawing time, without opening the game. Nothing is saved.
Everything AClubStage puts aboard is put where DT_ShipFits (Club.json) says.

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> [out=<folder>] [time=1] [who=Dancer,Dayi] [without=sitters,show]"
  without=show: no lights, notes, glasses; with who=None the ship as it was, to see what the show costs
"""
import json
import math
import os
import random
import sys
import time

import unreal

sys.path.insert(0, os.path.join(unreal.SystemLibrary.get_project_directory(), "Tools", "UE5"))
import import_ship_interiors_g09 as old  # noqa: E402

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
V, R = unreal.Vector, unreal.Rotator
CH, RIG, CLUB = "/Game/Art/Characters/G50", "/Game/Art/Characters/Rigged", "/Game/Art/Ships/Club"
EAL = unreal.EditorAssetLibrary


def log(m):
    unreal.log_warning("VV [G100] " + m)


def load(p):
    if EAL.does_asset_exist(p):
        return unreal.load_asset(p)
    log("missing " + p)


unreal.EditorLoadingAndSavingUtils.load_map(old.MAP)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = old.actors()
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
L = old.by_label()
J = json.load(open(old.ROOT + "SourceArt/Art/Ships/G50/Club.json", encoding="utf8"))
EXTRA = json.load(open(old.ROOT + "Tools/UE5/ships_g50.json", encoding="utf8"))

cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
RL = unreal.RenderingLibrary
big = RL.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = big
for a in A.get_all_level_actors():       # the ship comes at night
    if isinstance(a, unreal.DirectionalLight):
        a.light_component.set_intensity(0.12)
    if isinstance(a, unreal.SkyLight):
        a.light_component.set_intensity(0.25)


def shoot(name, eye, at, fov, timed=False):
    cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, at), False, False)
    c.fov_angle = fov
    for _ in range(12):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    if timed and "time" in opt:
        runs = []
        for _ in range(4):
            RL.read_render_target_pixel(world, big, 0, 0)
            t = time.perf_counter()
            for _ in range(15):
                c.capture_scene()
            RL.read_render_target_pixel(world, big, 0, 0)
            runs.append((time.perf_counter() - t) / 15 * 1000)
        log("time %-22s %6.2f ms" % (name, min(runs)))
    if "out" in opt:
        for _ in range(10):
            c.capture_scene()
        RL.export_render_target(world, big, opt["out"], name + ".png")


T = old.berth_pose("StripClub", 0)
made = old.moor("StripClub", 0, L)
flat = unreal.Transform(T.translation, T.rotation.rotator(), V(1, 1, 1))
YAW = T.rotation.rotator().yaw
P = lambda p: flat.transform_location(V(*p))


def thing(mesh, at, yaw=0.0, rot=None):
    a = A.spawn_actor_from_class(unreal.StaticMeshActor, P(at), rot or R(0, 0, YAW + yaw))
    k = a.static_mesh_component
    k.set_mobility(unreal.ComponentMobility.MOVABLE)
    k.set_static_mesh(mesh)
    k.set_cast_shadow(False)
    return a


def body(mesh, clip, at, yaw, t):
    a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, P(at), R(0, 0, YAW + yaw - 90))
    k = a.skeletal_mesh_component
    k.set_skinned_asset_and_update(mesh)
    if clip:
        k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        k.set_update_animation_in_editor(True)
        k.override_animation_data(clip, True, False, t % clip.get_play_length(), 1.0)
        k.set_skinned_asset_and_update(None)
        k.set_skinned_asset_and_update(mesh)
    return a


for a in list(made):
    if "Counter" in a.static_mesh_component.static_mesh.get_name():
        A.destroy_actor(a)
for q in J["lights"]:
    a = A.spawn_actor_from_class(unreal.PointLight, P(q["at"]))
    k = a.get_component_by_class(unreal.PointLightComponent)
    k.set_mobility(unreal.ComponentMobility.MOVABLE)
    k.set_editor_properties(dict(intensity_units=unreal.LightUnits.LUMENS, intensity=float(q["lumens"]) * EXTRA["lamp_scale"]["Club"], attenuation_radius=float(q["radius"]), cast_shadows=False))
    k.set_light_color(unreal.LinearColor(*q["color"]))
gone = tuple(EXTRA["hidden_riders"]["Club"])
for a in A.get_all_level_actors():
    m = a.get_component_by_class(unreal.MeshComponent)
    mesh = (m.static_mesh if isinstance(m, unreal.StaticMeshComponent) else m.get_editor_property("skeletal_mesh_asset") if isinstance(m, unreal.SkeletalMeshComponent) else None) if m else None
    key = "Light" if isinstance(a, unreal.Light) else mesh.get_name() if mesh else ""
    if key.startswith(gone) and a.get_actor_label().startswith("Dorm_Boat"):
        a.set_actor_location(V(0, 0, -9000), False, True)
t = J["trader"]
body(load(CH + "/SK_Trader_Club"), load(CH + "/Anim_Trader_Club_Idle"), t["feet"], t["yaw"], 1.0)

podium = J["stage_path"][0]
COLORS = {"Dancer": [(1, .68, .7), (1, .82, .58), (.75, .6, 1)], "Dayi": [(.7, 1, .55), (1, .72, .38), (.4, .85, 1)]}
spots, without = [], opt.get("without", "").split(",")
for q in J.get("stage_lights", [])[:0 if "show" in without else 3]:
    e, w = P(q["at"]), P([podium[0], podium[1], podium[2] + 95])
    a = A.spawn_actor_from_class(unreal.SpotLight, e, unreal.MathLibrary.find_look_at_rotation(e, w))
    k = a.get_component_by_class(unreal.SpotLightComponent)
    k.set_mobility(unreal.ComponentMobility.MOVABLE)
    k.set_editor_properties(dict(intensity_units=unreal.LightUnits.LUMENS, intensity=float(opt.get("lumens", 14)) * 0.85, attenuation_radius=650.0, cast_shadows=False, inner_cone_angle=16.0, outer_cone_angle=27.0))
    spots.append(k)
random.seed(4)
bill = load(CLUB + "/SM_Club_Bill")
for i in range(30 if bill and "show" not in without else 0):
    f, r = math.sqrt(random.uniform(.03, 1)) * (J["stage"]["radius"] - 14), random.uniform(0, math.tau)
    thing(bill, [podium[0] + f * math.cos(r), podium[1] + f * math.sin(r), podium[2] + random.uniform(.8, 2.2)], rot=R(random.uniform(-7, 7), random.uniform(-7, 7), random.uniform(0, 360)))
for q in [] if "show" in without else J["drinks"]:
    g = load("%s/SM_Club_Drink_%s" % (CLUB, q["kind"]))
    if g:
        thing(g, q["at"], q["yaw"])
        if EAL.does_asset_exist("%s/SM_Club_Drink_%s_Liquid" % (CLUB, q["kind"])):
            thing(load("%s/SM_Club_Drink_%s_Liquid" % (CLUB, q["kind"])), [q["at"][0], q["at"][1], q["at"][2] + 1.0], q["yaw"])

# prisoners on the nearest sofas and stools
looks = json.load(open(old.ROOT + "Tools/UE5/looks_g50.json", encoding="utf8"))
clothes = [load("%s/SK_%s" % (q.get("folder", CH), q["body"])) for n, q in looks.items() if n.startswith("Prisoner")]
seats = sorted(J["seats"], key=lambda s: abs(s["at"][2] - podium[2]) * 5 + math.hypot(s["at"][0] - podium[0], s["at"][1] - podium[1]))
sofas, stools = [s for s in seats if s["pose"] != "Bar"][:3], [s for s in seats if s["pose"] == "Bar"][:2]
for i, s in enumerate([] if "sitters" in without else sofas + stools):
    clip = load("%s/Anim_Prisoner_V3_Sit_%s" % (RIG, "Bar" if s["pose"] == "Bar" else "Sofa"))
    body(clothes[i % len(clothes)], clip, s["at"], s["yaw"], 0.7 * i)


def eye_of(s):
    y = math.radians(s["yaw"])
    x, z = (8, 148) if s["pose"] == "Bar" else (-4, 118)
    return [s["at"][0] + x * math.cos(y), s["at"][1] + x * math.sin(y), s["at"][2] + z]


log("seats %d (%d stools), podium %s" % (len(seats), len([s for s in seats if s["pose"] == "Bar"]), podium))
y = math.radians(J["stage"].get("yaw", 180))
ROOM = (P([podium[0] + 300 * math.cos(y), podium[1] + 300 * math.sin(y) - 170, podium[2] + 150]), P([podium[0], podium[1], podium[2] + 70]), 85, True)
for who in opt.get("who", "Dancer,Dayi").split(","):
    if who not in COLORS:
        continue
    for k, col in zip(spots, COLORS[who]):
        k.set_light_color(unreal.LinearColor(*col))
    mesh, clip = load("%s/SK_Club_%s" % (CH, who)), load("%s/Anim_Club_%s_Dance" % (CH, who))
    if not mesh:
        continue
    for i, at in enumerate((1.3, 6.2, 11.4)):
        b = body(mesh, clip, podium, J["stage"].get("yaw", 180), at)
        far = seats[8] if len(seats) > 8 else seats[-1]
        front = math.radians(J["stage"].get("yaw", 180) + (-25, 0, 30)[i])
        e = [podium[0] + 300 * math.cos(front), podium[1] + 300 * math.sin(front), podium[2] + 95]
        shoot("%s_stage_%d" % (who.lower(), i), P(e), P([podium[0], podium[1], podium[2] + 85]), 55, i == 0)
        if i == 0:
            shoot("%s_room" % who.lower(), *ROOM)
        A.destroy_actor(b)
    # the closest look, for the face
    b = body(mesh, clip, podium, J["stage"].get("yaw", 180), 4.1)
    y = math.radians(J["stage"].get("yaw", 180))
    shoot("%s_face" % who.lower(), P([podium[0] + 105 * math.cos(y) , podium[1] + 105 * math.sin(y) + 20, podium[2] + 150]), P([podium[0], podium[1], podium[2] + 138]), 50)
    if who == "Dancer":
        for i, s in enumerate(sofas[:1] + stools[:1]):
            e = eye_of(s)
            y = math.radians(s["yaw"]) + (2.2 if s["pose"] == "Bar" else .7)      # the stools face the counter: from behind
            shoot("sitter_%d" % i, P([s["at"][0] + 230 * math.cos(y), s["at"][1] + 230 * math.sin(y), s["at"][2] + 135]), P([s["at"][0], s["at"][1], s["at"][2] + 85]), 60)
        g = J["drinks"]
        m = [sum(q["at"][k] for q in g) / len(g) for k in range(3)]
        side = math.copysign(1, stools[0]["at"][0] - m[0]) if stools else -1
        shoot("bar", P([m[0] + side * 170, m[1], m[2] + 50]), P([m[0], m[1], m[2] + 12]), 65, True)
        for i in (0, 2):
            h = [(g[i]["at"][k] + g[i + 1]["at"][k]) / 2 for k in range(3)] if len(g) > i + 1 else g[i]["at"]
            shoot("drinks_%d" % (i // 2), P([h[0] + side * 48, h[1], h[2] + 26]), P([h[0], h[1], h[2] + 7]), 62)
    A.destroy_actor(b)
if "time" in opt:
    shoot("room", *ROOM)                                                 # nobody on the podium
    shoot("pier", P((900, 1300, 420)), P((-60, 0, 230)), 70, True)
    shoot("deck", P((172, 60, 480)), P((-300, 0, 260)), 85, True)

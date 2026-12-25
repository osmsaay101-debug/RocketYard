"""
G-148: do the hands stay on the steel while only the view turns, and is one repetition one movement? Nothing is saved.
Puts a prisoner on every station, turns his view over everything AGymStation::LimitView allows and prints the largest distances (lines "VV ").

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_gym_g148.py out=C:/... [only=pull,low,dips,bench,held] [arms=0,1] [shots=pull:0.5:0:-20,...] [measure=0|1] [held=0|1] [near=50]"
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT = opt["out"]
ONLY = opt.get("only", "pull,low,dips,bench,held").split(",")
SEEN = [int(v) for v in opt.get("arms", "0,1").split(",")]
PARTS = [float(v) for v in opt.get("at", "0,0.25,0.5,0.75,1").split(",")]
SHOTS = [s.split(":") for s in opt.get("shots", "").split(",") if s]           # station : part : yaw : pitch, straight ahead = 0 : 0
V, R, RL, X = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.Transform
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
ARMS = [unreal.load_asset("/Game/Art/Characters/G50/" + n) for n in ("SK_Koca_FPArms", "SK_Zargana_FPArms")]
steel = {}
for a in A.get_all_level_actors():
    if isinstance(a, unreal.IslandAtmosphereController):
        a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
    elif isinstance(a, unreal.StaticMeshActor):
        m = a.static_mesh_component.static_mesh
        if m and "Gym" in m.get_name():
            steel[m.get_name()] = a.get_actor_transform()
for a in A.get_all_level_actors():
    if isinstance(a, unreal.SkyLight):
        a.light_component.recapture_sky()
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
fill = A.spawn_actor_from_class(unreal.PointLight, V(0, 0, 0)).point_light_component        # not saved: opens up the shaded sides near the eye
fill.set_mobility(unreal.ComponentMobility.MOVABLE)
fill.set_intensity(2)
fill.set_attenuation_radius(900)
fill.set_cast_shadows(False)


def shoot(name, eye, rot):
    c.texture_target, c.fov_angle = rt, 90
    cap.set_actor_location_and_rotation(eye, rot, False, False)
    fill.get_owner().set_actor_location(eye, False, False)
    for _ in range(8):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        c.capture_scene()
    RL.export_render_target(world, rt, OUT, name + ".png")


T, G = unreal.GymStation, unreal.GymStationType
# the steel's mesh, the bar in it, where the fists hold it in seat space at a part of the movement, the views tried
KINDS = {
    "pull": (G.PULL_UP, "SM_Dorm_Gym_PullUpBars", V(-70, 0, 234.5), lambda s, t: V(0, 24 * s, 235), 60),
    "low": (G.PULL_UP, "SM_Dorm_Gym_PullUpBars", V(72, 0, 204.5), lambda s, t: V(0, 24 * s, 235), 60),
    "dips": (G.DIPS, "SM_Dorm_Gym_ParallelBars", V(0, 0, 122.9), lambda s, t: V(0, 32 * s, 123), 60),
    "bench": (G.BENCH, "SM_Dorm_Gym_Bench", V(0, -48, 98), lambda s, t: V(1 + 3 * t, 42 * s, 122 - 28 * t), 85),
}
SIDES = (("Left", -1), ("Right", 1))
WORLD = unreal.RelativeTransformSpace.RTS_WORLD


def spread(points):
    return max(((p - q).length() for i, p in enumerate(points) for q in points[:i]), default=0.0)


for kind, (what, mesh, bar, hold, most) in KINDS.items():
    if kind not in ONLY:
        continue
    for n in SEEN:
        st = T.spawn_over(world, what, steel[mesh], bar)
        p = A.spawn_actor_from_class(unreal.CH_Prisoner, steel[mesh].translation + V(0, 0, 300), R(0, 0, 0))
        st.debug_put_on(p, False)
        tools, cam, hands = p.get_tools_component(), p.first_person_camera, p.get_component_by_class(unreal.RYFirstPersonHands)
        for lamp in p.get_components_by_class(unreal.StaticMeshComponent):
            lamp.set_hidden_in_game(True)                              # he does not see his own head lamp
            lamp.set_visibility(False)
        base = p.get_actor_transform()
        seat = X(base.translation - V(0, 0, p.capsule_component.get_scaled_capsule_half_height()), base.rotation.rotator(), V(1, 1, 1))
        ahead = base.rotation.rotator().yaw

        def turn(yaw, pitch, seconds):
            v = st.limit_view(R(0, pitch, ahead + yaw))
            tools.debug_seat_picture(ARMS[n], seconds, True, (v.yaw - ahead + 180) % 360 - 180, (v.pitch + 180) % 360 - 180)

        st.debug_hold_at(0)
        turn(0, 0, 1.5)
        for name, part, yaw, pitch in SHOTS:
            if name == kind:
                st.debug_hold_at(float(part))
                turn(float(yaw), float(pitch), 0.5)
                shoot("%s_%d_%03d_%s_%s" % (kind, n, round(float(part) * 100), yaw, pitch), cam.get_world_location(), cam.get_world_rotation())
        if opt.get("measure", "1") == "0":
            A.destroy_actor(st)
            A.destroy_actor(p)
            continue
        fist, worst, turned = {}, {"steel": 0.0, "roll": 0.0, "elbow": 0.0, "eye": 0.0}, {s: [] for s, _ in SIDES}
        cut = 180.0
        for part in PARTS:
            st.debug_hold_at(part)
            turn(0, 0, 0.5)
            seen = {k: {s: [] for s, _ in SIDES} for k in ("elbow", "hand")}
            eyes, rolls = [], {s: [] for s, _ in SIDES}
            for yaw in range(-most, most + 1, 15):
                for pitch in range(-80, 81, 16):
                    turn(yaw, pitch, 0.03)                                 # one frame: he has just swung round to this view
                    eye = cam.get_world_transform()
                    eyes.append(seat.inverse_transform_location(eye.translation))
                    for s, sign in SIDES:
                        h = hands.get_socket_transform(s + "Hand", WORLD)
                        steel_at = seat.transform_location(hold(sign, part))
                        if s not in fist:
                            fist[s] = h.inverse_transform_location(steel_at)    # the middle of the fist, seen from the hand's bone: always the same
                        worst["steel"] = max(worst["steel"], (h.transform_location(fist[s]) - steel_at).length())
                        seen["elbow"][s].append(seat.inverse_transform_location(hands.get_socket_location(s + "ForeArm")))
                        rolls[s].append(seat.inverse_transform_location(hands.get_socket_location(s + "HandMiddle1")))
                        # where the sleeve ends: degrees below the lower edge of the picture (58.7 high) or beside it
                        d = eye.inverse_transform_location(hands.get_socket_location(s + "Arm"))
                        reach = unreal.MathLibrary.sqrt(d.x * d.x + d.y * d.y + d.z * d.z)
                        across = unreal.MathLibrary.deg_atan2(abs(d.y), d.x) - 45.0
                        down = unreal.MathLibrary.deg_atan2(abs(d.z), d.x) - 29.35
                        cut = min(cut, max(across, down) - unreal.MathLibrary.radians_to_degrees(unreal.MathLibrary.asin(min(1.0, 7.0 / max(7.0, reach)))))
            worst["eye"] = max(worst["eye"], spread(eyes))
            for s, _ in SIDES:
                worst["elbow"] = max(worst["elbow"], spread(seen["elbow"][s]))
                worst["roll"] = max(worst["roll"], spread(rolls[s]))
                turned[s].append(rolls[s][0])
        for s, _ in SIDES:
            unreal.log_warning("VV %s %d %s knuckle over the repetition: %s" % (kind, n, s, [tuple(round(v, 2) for v in q.to_tuple()) for q in turned[s]]))
        unreal.log_warning("VV %s %d, only the view turns: fist off the steel %.2f cm, knuckles %.2f cm, elbows %.2f cm, eyes %.2f cm; sleeve's end outside the picture by %.1f deg" % (
            kind, n, worst["steel"], worst["roll"], worst["elbow"], worst["eye"], cut))
        A.destroy_actor(st)
        A.destroy_actor(p)
NEAR = float(opt.get("near", 50))
if "held" in ONLY:                                             # a dumbbell and a plate in his hands while his view turns, at 60 pictures a second
    away = steel["SM_Dorm_Gym_PullUpBars"].translation + V(0, 0, 100)
    ways = [V(unreal.MathLibrary.deg_cos(k * 45.0), unreal.MathLibrary.deg_sin(k * 45.0), 0) for k in range(8)]
    solid = [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1]                                 # WorldStatic, as the weight's own sweep
    walls = []
    for w in ways:
        hit = unreal.SystemLibrary.line_trace_single_for_objects(world, away + w * 150, away + w * 2000, solid, False, [], unreal.DrawDebugTrace.NONE, True)
        if hit and not hit.to_tuple()[1]:
            walls.append(((hit.to_tuple()[4] - away).length(), w))
    far, wall = min(walls, key=lambda f: f[0])
    towards = unreal.MathLibrary.conv_vector_to_rotator(wall).yaw
    unreal.log_warning("VV a post or wall %.0f cm away at %.0f degrees" % (far, towards))
    for name, no in (("dumbbell", 0), ("plate", 5)):
        for where, spot in (("in the open", away - wall * 100 - V(0, 0, 10)), ("%.0f cm before a post" % NEAR, away + wall * (far - NEAR) - V(0, 0, 10))):
            out = []
            for what, step, frames, curl in (("180 deg/s to the side", R(0, 0, 3), 31, 0), ("120 deg/s up and down", R(0, -2, 0), 21, 0), ("both", R(0, -1.5, 3), 31, 0), ("a curl", R(0, 0, 0), 73, 72),
                                             ("half a curl", R(0, 0, 1), 37, 72)):
                if curl and name == "plate":
                    continue
                before = set(A.get_all_level_actors())
                p = A.spawn_actor_from_class(unreal.CH_Prisoner, spot, R(0, 0, towards - (36 if curl else 90 if step.yaw else 0)))
                unreal.RYTestLibrary.gym_own_view_for_test(p, ARMS[0], 20 if step.pitch else -10, no, 0, 0)
                w = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.GymWeight)[0]
                out.append("%s %.2f cm" % (what, w.debug_turn_view(p, step, frames, curl)))
                if opt.get("held", "1") == "1" and what != "a curl":
                    shoot("%s_%s_%s" % (name, "post" if "post" in where else "open", what.split(" ")[0]), p.first_person_camera.get_world_location(), p.first_person_camera.get_world_rotation())
                for a in A.get_all_level_actors():
                    if a not in before:
                        A.destroy_actor(a)
            unreal.log_warning("VV %s %s slides in the hand: %s" % (name, where, ", ".join(out)))

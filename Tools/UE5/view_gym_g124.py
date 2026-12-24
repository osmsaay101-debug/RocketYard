"""
G-124: the gym of the dorm yard with prisoners on it, as the others see them and with their own eyes. Nothing is saved.
The game's own code poses them (AGymStation, FRYSeatGrips, AGymWeight, UABP_Prisoner, URYFirstPersonHands).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_gym_g124.py out=C:/... [only=pull,low,dips,bench,hold,bag,yard,hands] [at=0,0.5,1] [look=0,1] [own=0|1]"
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT = opt["out"]
ONLY = opt.get("only", "pull,low,dips,bench,hold,bag,yard").split(",")
PARTS = [float(v) for v in opt.get("at", "0,0.5,1").split(",")]
SEEN = [int(v) for v in opt.get("look", "0,1").split(",")]
OWN = [bool(int(v)) for v in opt.get("own", "0,1").split(",")]
V, R, RL, M, X = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary, unreal.Transform
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
D = "/Game/Art/Characters/G50/"
BODY = [unreal.load_asset(D + n) for n in ("SK_Prisoner_G50_1", "SK_Zargana")]
ARMS = [unreal.load_asset(D + n) for n in ("SK_Koca_FPArms", "SK_Zargana_FPArms")]
steel = {}
for a in A.get_all_level_actors():
    if isinstance(a, unreal.IslandAtmosphereController):
        a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
    elif isinstance(a, unreal.StaticMeshActor):
        m = a.static_mesh_component.static_mesh
        if m and "Gym" in m.get_name():
            steel[m.get_name()] = a.get_actor_transform()
            unreal.log_warning("VV %s at %s" % (m.get_name(), a.get_actor_location().to_tuple()))
for a in A.get_all_level_actors():
    if isinstance(a, unreal.SkyLight):
        a.light_component.recapture_sky()                              # after the preset, or the shaded sides stay black
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = {s: RL.create_render_target2d(world, s[0], s[1], unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB) for s in ((800, 800), (1280, 720))}


fill = A.spawn_actor_from_class(unreal.PointLight, V(0, 0, 0)).point_light_component        # not saved: opens up the shaded sides near the eye
fill.set_mobility(unreal.ComponentMobility.MOVABLE)
fill.set_intensity(float(opt.get("fill", "2")))
fill.set_attenuation_radius(900)
fill.set_cast_shadows(False)


def wear(prisoner, body):
    """The look's own materials: a fresh prisoner still has those of the class's mesh"""
    for i, m in enumerate(body.materials):
        prisoner.mesh.set_material(i, m.material_interface)


def shoot(name, eye, rot, fov, size=(800, 800)):
    c.texture_target, c.fov_angle = rt[size], fov
    cap.set_actor_location_and_rotation(eye, rot, False, False)
    fill.get_owner().set_actor_location(eye, False, False)
    for _ in range(8):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        c.capture_scene()
    RL.export_render_target(world, rt[size], OUT, name + ".png")


def look(name, eye, to, fov, size=(800, 800)):
    shoot(name, eye, M.find_look_at_rotation(eye, to), fov, size)


T = unreal.GymStation
# where the outside pictures are taken from and look at: seat space, cm
KINDS = {
    "pull": ("SM_Dorm_Gym_PullUpBars", V(-70, 0, 234.5), ((235, 170, 190), (0, 0, 165)), ((-230, -150, 190), (0, 0, 165))),
    "low": ("SM_Dorm_Gym_PullUpBars", V(72, 0, 204.5), ((235, 170, 190), (0, 0, 165)), ((-230, -150, 190), (0, 0, 165))),
    "dips": ("SM_Dorm_Gym_ParallelBars", V(0, 0, 122.9), ((210, 190, 170), (0, 0, 115)), ((-210, 190, 170), (0, 0, 115))),
    "bench": ("SM_Dorm_Gym_Bench", V(0, -48, 98), ((60, 250, 150), (-10, 0, 60)), ((-190, 150, 190), (-10, 0, 60))),
}
WHAT = {"pull": unreal.GymStationType.PULL_UP, "low": unreal.GymStationType.PULL_UP, "dips": unreal.GymStationType.DIPS, "bench": unreal.GymStationType.BENCH}
EYES = {"pull": (0, -4), "low": (0, -4), "dips": (0, -32), "bench": (0, 38)}
LOOKS = {"pull": (("down", 0, -85), ("side", 60, -85)), "low": (), "dips": (("down", 0, -85), ("side", 60, -85)), "bench": (("down", 0, -20), ("side", 85, -20))}
for kind, (mesh, bar, one, two) in KINDS.items():
    if kind not in ONLY:
        continue
    for look_no in SEEN:
        st = T.spawn_over(world, WHAT[kind], steel[mesh], bar)
        p = A.spawn_actor_from_class(unreal.CH_Prisoner, steel[mesh].translation + V(0, 0, 300), R(0, 0, 0))
        st.debug_put_on(p, False)
        tools = p.get_tools_component()
        root = p.get_actor_transform()
        feet = root.translation - V(0, 0, p.capsule_component.get_scaled_capsule_half_height())
        seat = X(feet, root.rotation.rotator(), V(1, 1, 1))
        for part in PARTS:
            st.debug_hold_at(part)
            tag = "%s_%d_%03d" % (kind, look_no, round(part * 100))
            if False in OWN:
                unreal.log_warning("VV %s %s" % (tag, tools.debug_seat_picture(BODY[look_no], 0.6, False)))
                wear(p, BODY[look_no])
                for k, (e, t) in enumerate((one, two)):
                    look("%s_%s" % (tag, "ab"[k]), seat.transform_location(V(*e)), seat.transform_location(V(*t)), 62)
            if True in OWN:
                yaw, pitch = EYES[kind]
                unreal.log_warning("VV %s own %s" % (tag, tools.debug_seat_picture(ARMS[look_no], 0.8, True, yaw, pitch)))
                cam = p.first_person_camera
                for part_ in p.get_components_by_class(unreal.StaticMeshComponent):
                    part_.set_hidden_in_game(True)                     # the head lamp: he does not see it himself
                    part_.set_visibility(False)
                shoot(tag + "_own", cam.get_world_location(), cam.get_world_rotation(), 90, (1280, 720))
                for name, turn, low in LOOKS[kind]:                         # down to his hands, over the shoulder: no cut arms
                    v = st.limit_view(unreal.Rotator(0, low, p.get_actor_rotation().yaw + turn))
                    tools.debug_seat_picture(ARMS[look_no], 0.5, True, turn, v.pitch if v.pitch < 90 else v.pitch - 360)
                    shoot(tag + "_" + name, cam.get_world_location(), cam.get_world_rotation(), 90, (1280, 720))
        for a in [st, p]:
            A.destroy_actor(a)
if "hold" in ONLY:                                            # dumbbells and plates in the hands
    O = V(13100, -15500, 536.5)
    for row, names in enumerate((("Weight0", "Weight3", "Weight5", "Weight10"), ("Weight1", "Weight2", "Weight7", "Weight8"))):
        before = set(A.get_all_level_actors())
        for j, what in enumerate(names):
            p = A.spawn_actor_from_class(unreal.CH_Prisoner, O + V((1.5 - j) * 130, 0, 0), R(0, 0, 65 if j % 2 else 115))
            unreal.RYTestLibrary.pose_carrier_for_test(p, BODY[(row + j) % 2], what, None, X(), 1.2)
        look("hold_%d" % row, O + V(0, 400, 60), O + V(0, 0, 0), 70, (1280, 720))
        for a in A.get_all_level_actors():
            if a not in before:
                A.destroy_actor(a)
if "yard" in ONLY or "bag" in ONLY:                            # everything the game puts there
    T.spawn_for_yard_picture(world)
    if "yard" in ONLY:
        look("yard_a", V(13330, -15400, 640), V(13040, -15800, 520), 90, (1280, 720))
        look("yard_b", V(12830, -16200, 620), V(13180, -15900, 500), 90, (1280, 720))
        look("rack", V(13290, -15760, 590), V(13280, -15960, 480), 60, (1280, 720))
        look("plates", V(13230, -16010, 560), V(13205, -16150, 465), 60, (1280, 720))
    if "bag" in ONLY:
        for k, (x, y, turn) in enumerate(((0, 0, 0), (0, 12, 0), (-12, 0, 40))):
            for b in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.GymBag):
                b.debug_hang(x, y, turn)
            look("bag_%d" % k, V(13120, -15430, 610), V(12935, -15610, 560), 70)
if "hands" in ONLY:                                           # his own view: weights, a curl, a throw, both fists on the bag
    T.spawn_for_yard_picture(world)
    bag = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.GymBag)[0]
    O = V(12935, -15540, 536.5)
    shots = [("db", -20, 0, 0, 0, -1, 0), ("curl", -20, 1, 0, 0.49, -1, 0), ("db_throw", 0, 3, 1, 0, -1, 0), ("plate20", -20, 5, 0, 0, -1, 0), ("plate2", -20, 10, 0, 0, -1, 0), ("plate_throw", 0, 6, 1, 0, -1, 0),
             ("punch_l", -8, -1, 0, 0, 0, 0.05), ("punch_l2", -8, -1, 0, 0, 0, 0.12), ("punch_r", -8, -1, 0, 0, 1, 0.12)]
    for n, (name, pitch, kind, charge, curl, fist, sec) in enumerate(shots):
        before = set(A.get_all_level_actors())
        p = A.spawn_actor_from_class(unreal.CH_Prisoner, O + (V(0, 0, 0) if fist >= 0 else V(250, 0, 0)), R(0, 0, -90))
        eye = unreal.RYTestLibrary.gym_own_view_for_test(p, ARMS[n % 2], pitch, kind, charge, curl, fist, V(12935, -15582, 575), sec)
        if "fist" in ONLY and fist < 0:
            pass
        else:
            shoot("hands_" + name, eye.translation, eye.rotation.rotator(), 90, (1280, 720))
        if "fist" in ONLY and fist >= 0:                          # the arm from the side and from above
            arm = p.get_component_by_class(unreal.RYFirstPersonHands)
            side = ("Left", "Right")[fist]
            unreal.log_warning("VV %s %s" % (name, [(b, [round(x) for x in eye.inverse_transform_location(arm.get_socket_location(side + b)).to_tuple()]) for b in ("Arm", "ForeArm", "Hand", "HandMiddle1", "HandMiddle3")]))
            for k, off in enumerate((V(15, 90 if fist else -90, -20), V(25, 0, 80))):
                look("fist_%s_%s" % (name, "ab"[k]), eye.transform_location(off), eye.transform_location(V(25, 0, -20)), 60)
        for a in A.get_all_level_actors():
            if a not in before:
                A.destroy_actor(a)

"""
G-126: the smoking things and clips in the engine, near, without the game's code (view_smoking_g126.py shows them with it). Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/look_smoking_g126.py out=<folder> [only=props,rows,near,numbers]"

"numbers" writes where the things sit on the hand bones, and where the hand is on the head while the filter is between the lips.
"""
import re
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, ONLY = re.sub(r"^/([a-z])/", r"\1:/", opt["out"]), opt.get("only", "props,rows,near,numbers").split(",")
ROOT, D, RIG, S = unreal.SystemLibrary.get_project_directory(), "/Game/Art/Characters/G50/SK_", "/Game/Art/Characters/Rigged/Anim_Prisoner_V3_", "/Game/Art/Props/Smoking/SM_"
V, R, RL, M, X = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary, unreal.Transform
BODIES = {"koca": "Prisoner_G50_1", "zargana": "Zargana"}
OWN = ("Draw", "Light", "Blow", "Cough")                                           # these exist for each mouth
GRIP, FLAME = 3.0, V(0, -.3, 4.65)                                                 # cm above the filter's end; the wick, on the lighter
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
O = V(17700, -14900, 155)                                                          # the pier: open light, flat floor
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, O)
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rts, made = {}, []
holds = {}
for l in open(ROOT + "Source/RocketYard/Player/RYHandPoseData.inl", encoding="utf8"):
    m = re.search(r"// (smoke|lighter|packHold)\s*$", l)
    if m:
        n = [float(x) for x in re.findall(r"(-?\d+\.\d+)f", l.split("} }, {")[1])]
        holds[(m.group(1), "Right" if n[0] < 0 else "Left")] = (V(*n[:3]), V(*n[3:6]), V(*n[6:9]))


def say(m):
    unreal.log_warning("VV [G126] " + m)


def spawn(cls, at, rot=R(0, 0, 0)):
    a = A.spawn_actor_from_class(cls, at, rot)
    made.append(a)
    return a


def clear():
    while made:
        A.destroy_actor(made.pop())


def shoot(name, eye, to, fov, size=(1400, 700)):
    if size not in rts:
        rts[size] = RL.create_render_target2d(world, size[0], size[1], unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target, c.fov_angle = rts[size], fov
    cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, to), False, False)
    for _ in range(8):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        c.capture_scene()
    RL.export_render_target(world, rts[size], OUT, "ue_%s.png" % name)
    say("picture " + name)


def thing(name, at, turn, data=(), lod=0):
    s = spawn(unreal.StaticMeshActor, at)
    k = s.static_mesh_component
    k.set_mobility(unreal.ComponentMobility.MOVABLE)
    k.set_static_mesh(unreal.load_asset(S + name))
    if lod:
        k.set_forced_lod_model(lod)
    for i, v in enumerate(data):
        k.set_custom_primitive_data_float(i, v)
    s.set_actor_location_and_rotation(at, turn, False, True)
    return s


def body(who, clip, seconds, at, yaw):
    mesh = unreal.load_asset(D + BODIES[who])
    k = spawn(unreal.SkeletalMeshActor, at, R(0, 0, yaw)).skeletal_mesh_component
    k.set_skinned_asset_and_update(mesh)
    k.set_forced_lod(1)
    if clip:
        q = unreal.load_asset(RIG + "Smoke_" + clip + ("_Zargana" if who == "zargana" and clip in OWN else ""))
        k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        k.set_update_animation_in_editor(True)
        k.override_animation_data(q, False, False, seconds, 1.0)
        k.set_skinned_asset_and_update(None)
        k.set_skinned_asset_and_update(mesh)
    return k


def frame(k, pose, side):
    """Where the hold of that pose is now: (place, turn), +Z = its axis, +X = its front"""
    centre, axis, out = holds[(pose, side)]
    turn = k.get_socket_rotation(side + "Hand").quaternion() * REST[side].inversed()
    return k.get_socket_location(side + "Hand") + turn.rotate_vector(centre), turn * M.make_rot_from_zx(axis, out).quaternion()


def dress(k, clip, t, left=1.0, lit=0.0, draw=0.0, brand="Samsun"):
    """The things in the hands at that moment of the clip"""
    if clip != "TakeOut" and not (clip == "Flick" and t > .3) or clip == "TakeOut" and t > .36:
        at, q = frame(k, "smoke", "Right")
        thing("Cigarette", at - q.rotate_vector(V(0, 0, GRIP)), q.rotator(), (left, lit, draw))
    if clip == "TakeOut" and t < .95:
        at, q = frame(k, "packHold", "Left")
        thing("CigPack_" + brand, at, q.rotator())
    if clip == "Light" and t < 1.45:
        at, q = frame(k, "lighter", "Left")
        thing("Lighter", at, q.rotator())
        if .45 < t < 1.15:
            thing("Lighter_Flame", at + q.rotate_vector(FLAME), q.rotator(), (1.0,))


for i in (-1, 1):
    A.spawn_actor_from_class(unreal.PointLight, O + V(i * 260, 380, 260)).point_light_component.set_intensity(120)
rest = body("koca", None, 0, O, 0)
REST = {s: rest.get_socket_rotation(s + "Hand").quaternion() for s in ("Left", "Right")}

if "numbers" in ONLY:
    rel = unreal.RelativeTransformSpace.RTS_WORLD
    for who in BODIES:
        clear()
        k = body(who, None, 0, O, 0)
        for (pose, side), (centre, axis, out) in sorted(holds.items()):
            bone = k.get_socket_transform(side + "Hand", rel)
            q = M.make_rot_from_zx(axis, out)
            place = X(bone.translation + centre - (M.greater_greater_vector_rotator(V(0, 0, GRIP), q) if pose == "smoke" else V()), q, V(1, 1, 1))
            r = M.make_relative_transform(place, bone)
            say("%s %s on %sHand: location (%.6f, %.6f, %.6f) quat (%.5f, %.5f, %.5f, %.5f) scale %.4f" % (
                who, pose, side, r.translation.x, r.translation.y, r.translation.z, r.rotation.x, r.rotation.y, r.rotation.z, r.rotation.w, r.scale3d.x))
        clear()
        k = body(who, "Draw", 0.0, O, 0)
        head, hand = k.get_socket_transform("Head", rel), k.get_socket_transform("RightHand", rel)
        r = M.make_relative_transform(hand, head)
        say("%s RightHand on Head in Draw: location (%.6f, %.6f, %.6f) quat (%.5f, %.5f, %.5f, %.5f) scale %.4f" % (
            who, r.translation.x, r.translation.y, r.translation.z, r.rotation.x, r.rotation.y, r.rotation.z, r.rotation.w, r.scale3d.x))
        at, q = frame(k, "smoke", "Right")
        end = M.inverse_transform_location(head, at - q.rotate_vector(V(0, 0, GRIP)))
        say("%s filter's end on Head: (%.6f, %.6f, %.6f)" % (who, end.x, end.y, end.z))
clear()

if "props" in ONLY:
    P = O + V(0, 0, 60)
    for i, (left, lit, draw) in enumerate(((1, 0, 0), (1, 1, 0), (.5, 1, 0), (.5, 1, 1), (.1, 1, 0), (.1, 1, 1), (0, 1, 0))):
        thing("Cigarette", P + V((3 - i) * 3.2, 0, -5), R(0, -14, 0), (left, lit, draw))
    shoot("cigarettes", P + V(0, 26, 8), P + V(0, 0, 1), 52)
    clear()
    for i, (draw, left) in enumerate(((0, .7), (1, .7), (.5, .7))):
        thing("Cigarette", P + V((1 - i) * 2.6, 0, -8), R(0, -8, 0), (left, 1, draw))
    shoot("ember", P + V(0, 12, 4), P + V(1.2, 0, 1.2), 52)
    clear()
    for i, b in enumerate(("Samsun", "Maltepe", "RoketGold", "Mentol")):
        thing("CigPack_" + b, P + V((1.5 - i) * 10.5, 0, -6), R(0, 0, 90))
    shoot("packs", P + V(6, 44, 22), P + V(0, 0, 0), 55)
    clear()
    for i, yaw in enumerate((60, 120)):
        thing("Lighter", P + V((.5 - i) * 13, 0, 0), R(0, 0, yaw))
        thing("Lighter_Flame", P + V((.5 - i) * 13, 0, 0) + M.greater_greater_vector_rotator(FLAME, R(0, 0, yaw)), R(0, 0, yaw), (1.0,))
    shoot("lighter", P + V(0, 26, 8), P + V(0, 0, 2), 50)
    clear()
    for i, g in enumerate((0, 1)):
        thing("Cigarette_Butt", O + V((.5 - i) * 6, 0, .1), R(0, 0, 30 + 90 * i), (0, g, 0))
    thing("Lighter", O + V(0, -7, 2.5), R(0, 0, 80))
    shoot("butts", O + V(0, 15, 13), O, 50)
    clear()
    for i, name in enumerate(("Cigarette", "CigPack_Samsun", "Lighter")):          # the far models, big, only to see that nothing breaks
        for lod in (1, 2, 3):
            thing(name, P + V((1 - i) * 34 + (2 - lod) * 10.5, 0, -5), R(0, 0, 60 if i else 0), (.6, 1, 0), lod)
    shoot("lods", P + V(0, 78, 22), P + V(0, 0, 0), 62)
    clear()

ROWS = (("TakeOut", (.27, .43, .60)), ("Light", (.30, .75, 1.25)), ("Blow", (0, .30, .70)), ("Cough", (.17, .5, .87)), ("Flick", (0, .2, .27, .37)), ("Hold", (0, 1.5)), ("Draw", (0,)))
if "rows" in ONLY:
    for who in BODIES:
        for name, group in (("a", ROWS[:2]), ("b", ROWS[2:4]), ("c", ROWS[4:])):
            row = [(clip, t) for clip, ts in group for t in ts]
            for i, (clip, t) in enumerate(row):
                k = body(who, clip, t, O + V(((len(row) - 1) / 2 - i) * 105, 0, 0), 25)
                dress(k, clip, t, .7, 0 if clip in ("TakeOut", "Light") else 1, 1 if clip == "Draw" else 0)
            shoot("%s_%s" % (who, name), O + V(0, 400, 135), O + V(0, 0, 92), 82, (2000, 760))
            clear()

if "near" in ONLY:
    for who in BODIES:
        k = body(who, "Draw", 0, O, 0)
        dress(k, "Draw", 0, .7, 1, 1)
        lips = k.get_socket_location("RightHandIndex3")
        for name, d in (("on", V(4, 52, 4)), ("sag", V(-48, 26, 6)), ("sol", V(46, 34, -2)), ("alt", V(-12, 40, -36))):
            shoot("%s_agiz_%s" % (who, name), lips + d, lips + V(4, 0, 0), 42, (800, 700))
        clear()
        k = body(who, "Light", .8, O, 0)
        dress(k, "Light", .8, 1, 0, 0)
        tip = k.get_socket_location("LeftHandThumb3")
        for name, d in (("on", V(-10, 58, 6)), ("sol", V(56, 30, 8)), ("sag", V(-52, 30, 14))):
            shoot("%s_yak_%s" % (who, name), tip + d, tip + V(-3, -4, 2), 44, (800, 700))
        clear()
        k = body(who, "Hold", 0, O, 0)
        dress(k, "Hold", 0, .8, 1, 0)
        at = k.get_socket_location("RightHandIndex3")
        for name, d in (("dis", V(-32, 26, 20)), ("ic", V(34, 30, 12)), ("on", V(0, 44, 8))):
            shoot("%s_parmak_%s" % (who, name), at + d, at, 44, (800, 700))
        clear()
        k = body(who, "TakeOut", .5, O, 0)
        dress(k, "TakeOut", .5)
        at = k.get_socket_location("LeftHandThumb3")
        for name, d in (("kendi", V(-8, -28, 34)), ("on", V(-14, 52, 10)), ("sol", V(50, 14, 14))):
            shoot("%s_paket_%s" % (who, name), at + d, at + V(-2, 0, 2), 52, (800, 700))
        clear()
say("done")

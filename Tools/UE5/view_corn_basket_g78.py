"""
G-78: pictures of the corn basket: in the shed, in a prisoner's hands (empty, half, full), and what it costs. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_corn_basket_g78.py out=C:/..."
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT = opt["out"]
V, R, RL, M, X = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary, unreal.Transform
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
READY = [unreal.load_asset("/Game/Art/Props/Goods/" + n) for n in ("SM_Goods_CornBasket", "SM_Goods_Corn", "SM_Farm_BasketRack")]
LOOKS = [unreal.load_asset("/Game/Art/Characters/G50/" + n) for n in ("SK_Zargana", "SK_Prisoner_G50_1", "SK_Zargana")]
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1280, 760, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt


def light(at, power):
    p = A.spawn_actor_from_class(unreal.PointLight, at).point_light_component
    p.set_intensity(power)
    p.set_attenuation_radius(1500)
    p.set_cast_shadows(False)


def shot(name, eye, to, fov=70):
    c.fov_angle = fov
    cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, to), False, False)
    for _ in range(8):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        c.capture_scene()
    RL.export_render_target(world, rt, OUT, name + ".png")


shed = [a for a in A.get_all_level_actors() if a.get_actor_label() == "WorkFarm_Shed"][0]
rack = [a for a in A.get_all_level_actors() if isinstance(a, unreal.FarmBasketRack)][0]
T = shed.get_actor_transform()
P = lambda x, y, z: M.transform_location(T, V(x, y, z))
if "shed" in opt.get("only", "shed"):
    light(P(60, 60, 230), 110)
    light(P(560, 60, 260), 110)
    shot("a_rack", P(120, 60, 165), rack.get_actor_location() + V(0, 0, 55), 60)
    shot("b_door", P(560, 130, 170), P(150, -90, 90), 65)
    shot("c_far", P(1100, 240, 175), P(200, -40, 120), 60)
    # is the way from outside to the bench free? A prisoner's capsule goes along it
    feet = lambda x, y: P(x, y, 0) + V(0, 0, 100)
    for p, q in (((700, 0), (330, 0)), ((330, 0), (180, -60)), ((180, -60), (178, -115))):
        hit = unreal.SystemLibrary.capsule_trace_single(world, feet(*p), feet(*q), 34, 88, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [cap], unreal.DrawDebugTrace.NONE, True)
        unreal.log_warning("VV way %s -> %s: %s" % (p, q, "free" if not hit else [str(hit.to_tuple()[9]), str(hit.to_tuple()[4])]))

O = V(17700, -14900, 155)
for i in (-1, 1):
    light(O + V(i * 260, 380, 260), 160)
kinds = ["Basket0", "Basket10", "Basket20"]
for j, what in enumerate(kinds):
    p = A.spawn_actor_from_class(unreal.CH_Prisoner, O + V((1 - j) * 150, 0, 88), R(0, 0, 125 if j != 1 else 90))
    palms = unreal.RYTestLibrary.pose_carrier_for_test(p, LOOKS[j], what, None, X(), 1.2, 0, 0)
    unreal.log_warning("VV %s: palms from its middle %s" % (what, [[round(x) for x in q.to_tuple()] for q in palms]))
shot("d_hands", O + V(0, 400, 170), O + V(0, 0, 95), 62)
shot("e_near", O + V(60, 190, 215), O + V(0, 10, 125), 62)
shot("f_side", O + V(-330, 150, 140), O + V(-150, 0, 105), 55)
stand = [unreal.RYTestLibrary.pop_basket_for_test(world, n, O + V((1.5 - i) * 62, 230, 19)) for i, n in enumerate((0, 5, 11, 20))]
light(O + V(0, 420, 200), 60)
shot("g_stand", O + V(0, 400, 130), O + V(0, 225, 22), 62)
# what he sees himself: the row's HoldOffset before the eye, looking ahead and down
for a in stand:
    A.destroy_actor(a)
light(P(900, 100, 260), 60)
for n, pitch in ((11, 0), (20, -28)):
    eye, turn = P(1000, 0, 165), R(0, pitch, T.rotation.rotator().yaw)
    b = unreal.RYTestLibrary.pop_basket_for_test(world, n, eye)
    at = M.transform_location(X(eye, turn), V(*(float(v) for v in opt.get("hold", "56,0,-40").split(","))))
    b.set_actor_location_and_rotation(at, turn, False, True)
    c.fov_angle = 90
    shot("h_own_%d" % n, eye, eye + M.get_forward_vector(turn) * 100, float(opt.get("fov", "90")))
    A.destroy_actor(b)

"""
G-82: what every level of the axe and the corn basket does (blows to fell a tree, room for corn), and their pictures. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_tool_levels_g82.py out=C:/... [only=numbers,stand,hands]"
The upgrade screen needs the editor itself (Slate):
  UnrealEditor.exe RocketYard.uproject -ExecutePythonScript="Tools/UE5/view_tool_levels_g82.py out=C:/... only=screen" -RenderOffscreen -unattended
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, ONLY = opt["out"], opt.get("only", "numbers,stand,hands").split(",")
V, R, RL, M, X = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary, unreal.Transform
T = unreal.RYTestLibrary
if ONLY != ["screen"]:
    unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
READY = [unreal.load_asset("/Game/Art/Tools/Upgrades/SM_Upg_%s_Lv%d" % (k, n)) for k in ("Axe", "Basket", "PickAxe") for n in (2, 3, 4, 5)]
READY += [unreal.load_asset("/Game/Art/Props/Goods/" + n) for n in ("SM_Goods_CornBasket", "SM_Goods_Corn")]
LOOKS = [unreal.load_asset("/Game/Art/Characters/G50/" + n) for n in ("SK_Zargana", "SK_Prisoner_G50_1", "SK_Zargana")]
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1280, 760, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt


def say(m):
    unreal.log_warning("VV " + m)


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


O = V(17700, -14900, 155)
if "numbers" in ONLY:
    man = A.spawn_actor_from_class(unreal.CH_Prisoner, O + V(0, 0, 88), R(0, 0, 90))
    for level in (1, 2, 3, 4, 5):
        T.set_tool_levels_for_test(man, [1, 1, 1, 1, level, level])
        tree = A.spawn_actor_from_class(unreal.ChoppableTree, O + V(0, 300, 0))
        left = [tree.current_health]
        while left[-1] > 0 and len(left) < 20:
            tree.apply_axe_hit(man, O + V(0, 280, 90), V(0, 0, 1))
            left.append(tree.current_health)
        say("axe level %d: %d blows, left after each %s" % (level, len(left) - 1, [round(x, 2) for x in left[1:]]))
        A.destroy_actor(tree)
        A.destroy_actor(T.pop_basket_for_test(world, 99, O, level))
    A.destroy_actor(man)

for i in (-1, 1):
    light(O + V(i * 260, 380, 260), 160)
light(O + V(0, 420, 200), 60)
if "stand" in ONLY:
    for name, many in (("empty", 0), ("full", 99)):
        stand = [T.pop_basket_for_test(world, many, O + V((2 - i) * 62, 230 if name == "empty" else 225, 19), i + 1) for i in range(5)]
        shot("a_" + name, O + V(0, 420, 150), O + V(0, 225, 25), 62)
        shot("a_%s_near" % name, O + V(-75, 340, 95), O + V(-93, 225, 25), 62)
        for a in stand:
            A.destroy_actor(a)
if "hands" in ONLY:
    for j, (what, levels) in enumerate((("Axe", [1, 1, 1, 1, 5, 1]), ("Basket99L5", []), ("Axe", [5, 1, 1, 1, 3, 1]))):
        p = A.spawn_actor_from_class(unreal.CH_Prisoner, O + V((1 - j) * 150, 0, 88), R(0, 0, 125 if j != 1 else 90))
        T.set_tool_levels_for_test(p, levels)
        T.pose_carrier_for_test(p, LOOKS[j], what, None, X(), 1.2, 0, 0)
        if what == "Axe":
            tool = p.equipped_tool_mesh
            say("tool shows %s" % [k.static_mesh.get_name() for k in tool.get_children_components(True) if isinstance(k, unreal.StaticMeshComponent) and k.static_mesh and k.is_visible()])
            at = tool.get_world_transform()
            head = M.transform_location(at, V(20, 0, 72))
            for s, side in enumerate((1,)):
                eye = head + M.transform_direction(at, V(0.25, side, 0.3)) * 75
                shot("c_axe%d_%d" % (j, s), eye, head, 60)
    shot("b_hands", O + V(0, 400, 170), O + V(0, 0, 95), 62)
    shot("b_near", O + V(60, 190, 215), O + V(0, 10, 125), 62)
if "screen" in ONLY:
    P = unreal.RocketYardUIShot
    screens = (("hoe1", 1, 1), ("axe5", 4, 5), ("basket3", 5, 3), ("pick3", 0, 3))
    for name, tool, level in screens + screens:                                                    # the first round is for the textures to come in
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        say("screen %s %s" % (name, P.capture_upgrade_screen(world, tool, [level] * 5, [], 1000, OUT, "d_%s.png" % name)))

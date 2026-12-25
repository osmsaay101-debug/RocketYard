"""
G-91: pictures of the new tools at every level. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_tools_g91.py out=C:/... [only=hands,heads,own] [tools=Pick,Axe,Rod]"
The upgrade screen needs the editor itself (Slate):
  UnrealEditor.exe RocketYard.uproject -ExecutePythonScript="Tools/UE5/view_tools_g91.py out=C:/... only=screen" -RenderOffscreen -unattended
"""
import json
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, ONLY = opt["out"], opt.get("only", "hands,heads,own").split(",")
WHICH = opt.get("tools", "Pick,Axe,Rod").split(",")
V, R, RL, M, X = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary, unreal.Transform
T = unreal.RYTestLibrary
if ONLY != ["screen"]:
    unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
READY = [unreal.load_asset("/Game/Art/Tools/Levels/SM_Tool_%s_L%d" % (k, n)) for k in ("Pick", "Axe", "Rod", "Reel", "Lamp") for n in (1, 2, 3, 4, 5)]
BODY = ["SK_Zargana", "SK_Prisoner_G50_1"]
LOOKS = [unreal.load_asset("/Game/Art/Characters/G50/" + n) for n in BODY]
TABLE = {q["body"]: q for q in json.load(open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "Tools/UE5/looks_g50.json", encoding="utf-8")).values()}
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1440, 760, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt


def say(m):
    unreal.log_warning("VV " + m)


def light(at, power):
    p = A.spawn_actor_from_class(unreal.PointLight, at).point_light_component
    p.set_intensity(power)
    p.set_attenuation_radius(1500)
    p.set_cast_shadows(False)


def shot(name, eye, to=None, fov=70, turn=None):
    c.fov_angle = fov
    cap.set_actor_location_and_rotation(eye, turn or M.find_look_at_rotation(eye, to), False, False)
    for _ in range(6):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        c.capture_scene()
    RL.export_render_target(world, rt, OUT, name + ".png")


def man(at, yaw, look, what, level):
    p = A.spawn_actor_from_class(unreal.CH_Prisoner, at + V(0, 0, 88), R(0, 0, yaw))
    T.set_tool_levels_for_test(p, [level] * 5)
    T.pose_carrier_for_test(p, LOOKS[look], what, None, X(), 1.2, 0, 0)
    shift = TABLE[BODY[look][3:]].get("headlamp_shift")
    if shift:                                                              # CH_Prisoner does this when a look is put on
        h = p.mesh.get_socket_transform("Head", unreal.RelativeTransformSpace.RTS_COMPONENT)
        d = h.inverse_transform_direction(V(*shift))
        p.headlamp_mesh.set_relative_location(p.headlamp_mesh.relative_location + V(d.x / h.scale3d.x, d.y / h.scale3d.y, d.z / h.scale3d.z), False, True)
    p.headlamp_mesh.set_world_scale3d(V(1, 1, 1) * TABLE[BODY[look][3:]].get("headlamp_scale", 1.0))
    return p


O = V(17700, -14900, 155)
for i in (-1, 1):
    light(O + V(i * 260, 380, 260), 160)
light(O + V(0, 420, 200), 60)
if "hands" in ONLY:
    for what in WHICH:
        men = [man(O + V((2 - i) * 95, 0, 0), 125, i % 2, what, i + 1) for i in range(5)]
        shot("a_%s" % what, O + V(0, 420, 150), O + V(0, 0, 88 if what != "Rod" else 110), 62)
        at = [p.equipped_tool_mesh.get_world_transform() for p in men]
        say("%s shows %s, reel %s" % (what, [p.equipped_tool_mesh.static_mesh.get_name() for p in men], [p.tool_reel_mesh.is_visible() for p in men]))
        for i in (0, 4):
            head = M.transform_location(at[i], V(8, 0, 40 if what == "Rod" else 60))
            shot("a_%s_L%d" % (what, i + 1), head + M.transform_direction(at[i], V(-0.95, 0.35, 0.3) if what == "Rod" else V(0.25, 1, 0.3)) * (62 if what == "Rod" else 80), head, 62)
        for p in men:
            A.destroy_actor(p)
if "heads" in ONLY:
    for look in (0, 1):
        men = [man(O + V((2 - i) * 62, 0, 0), 90, look, "None", i + 1) for i in range(5)]
        for i, p in enumerate(men):
            p.headlamp_mesh.set_custom_primitive_data_float(0, 1.0 if i % 2 else 0.0)
        shot("b_heads%d" % look, O + V(-40, 190, 160), O + V(0, 0, 150), 66)
        shot("b_heads%d_back" % look, O + V(90, -185, 175), O + V(0, 0, 150), 66)
        for i in ((0, 4) if look == 0 else (0, 2, 4)):
            p = O + V((2 - i) * 62, 0, 0)
            shot("b_head%d_L%d" % (look, i + 1), p + V(-45, 78, 170), p + V(0, 0, 160), 50)
            shot("b_head%d_L%d_side" % (look, i + 1), p + V(-34, -10, 172), p + V(0, 0, 160), 70)     # between him and the next
        for p in men:
            A.destroy_actor(p)
if "own" in ONLY:
    for what in WHICH:
        for level in (1, 3, 5):
            p = man(O, 90, 0, "None", level)
            tools = p.get_component_by_class(unreal.COMP_PrisonerTools)
            tools.server_equip_tool_slot({"Pick": 1, "Axe": 2, "Rod": 3}[what])
            tools.debug_push_picture(0, 0, 1.5, 0)
            p.mesh.set_visibility(False)
            p.headlamp_mesh.set_visibility(False)
            eye = p.first_person_camera
            shot("c_%s_L%d" % (what, level), eye.get_world_location(), None, 90, eye.get_world_rotation())
            A.destroy_actor(p)
if "screen" in ONLY:
    P = unreal.RocketYardUIShot
    screens = [("%s%d" % (n, lv), i, lv) for i, n, lv in ((0, "pick", 5), (1, "axe", 5), (2, "rod", 5), (3, "lamp", 5), (0, "pick", 1), (4, "basket", 3))]
    for name, tool, level in screens + screens:                            # the first round is for the textures to come in
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        say("screen %s %s" % (name, P.capture_upgrade_screen(world, tool, [level] * 5, [], 1000, OUT, "d_%s.png" % name)))

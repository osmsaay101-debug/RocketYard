"""
G-86, G-87: pictures of the hooks at every rod level and of the throw net in every state. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_fishing_g86.py out=C:/... [only=rod,ownrod,net,ownnet]"
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, ONLY = opt["out"], opt.get("only", "rod,ownrod,net,ownnet").split(",")
V, R, RL, M, X = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary, unreal.Transform
T, P = unreal.RYTestLibrary, unreal.FishingNetPhase
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
LOOK = unreal.load_asset("/Game/Art/Characters/G50/SK_Zargana")
READY = [unreal.load_asset("/Game/Art/Tools/Levels/SM_Tool_%s_L%d" % (k, n)) for k in ("Rod", "Reel", "Lamp") for n in (1, 2, 3, 4, 5)]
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


def man(at, yaw, what, level):
    p = A.spawn_actor_from_class(unreal.CH_Prisoner, at + V(0, 0, 88), R(0, 0, yaw))
    T.set_tool_levels_for_test(p, [level] * 5)
    if what:
        T.pose_carrier_for_test(p, LOOK, what, None, X(), 1.2, 0, 0)
    return p


O = V(17700, -14900, 155)
for i in (-1, 1):
    light(O + V(i * 260, 380, 260), 160)
light(O + V(0, 420, 200), 60)
if "rod" in ONLY:
    men = [man(O + V((2 - i) * 95, 0, 0), 125, "Rod", i + 1) for i in range(5)]
    shot("rods", O + V(0, 420, 150), O + V(0, 0, 110), 62)
    for i, p in enumerate(men):
        h = p.tool_hooks_mesh
        say("rod level %d: %d hooks, shown %s, mesh %s" % (i + 1, h.get_instance_count(), h.is_visible(), h.static_mesh and h.static_mesh.get_name()))
        head = M.transform_location(p.equipped_tool_mesh.get_world_transform(), V(4, 0, 105))
        shot("rod_L%d" % (i + 1), head + V(-10, 62, 6), head, 62)
    for p in men:
        A.destroy_actor(p)
if "ownrod" in ONLY or "ownnet" in ONLY:
    for what, slot, level in (("rod", 3, 1), ("rod", 3, 3), ("rod", 3, 5), ("net", 8, 1)):
        if "own" + what not in ONLY:
            continue
        p = man(O, 90, None, level)
        p.get_stash_component().set_editor_property("has_fishing_net", True)
        tools = p.get_component_by_class(unreal.COMP_PrisonerTools)
        tools.server_equip_tool_slot(slot)
        if what == "net":
            say("net: " + p.get_fishing_net().debug_picture(False, 1.5, 0))
        tools.debug_push_picture(0, 0, 1.5, 0)
        p.mesh.set_visibility(False)
        p.headlamp_mesh.set_visibility(False)
        eye = p.first_person_camera
        shot("own_%s_L%d" % (what, level), eye.get_world_location(), None, 90, eye.get_world_rotation())
        if what == "net":
            say("net: " + p.get_fishing_net().debug_picture(True, 0.6, 0))
            tools.debug_push_picture(0, 0, 0.02, 0)
            shot("own_net_back", eye.get_world_location(), None, 90, eye.get_world_rotation())
        A.destroy_actor(p)
if "net" in ONLY:
    sea = V(0, float(opt.get("y", "-7000")), 0)                                 # west shore: 5 m out from where the ground goes under
    for i in range(140):
        sea.x = -5000.0 - i * 50.0
        hit = unreal.SystemLibrary.line_trace_single(world, V(sea.x, sea.y, 3000), V(sea.x, sea.y, -500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        if i > 20 and (not hit or hit.to_tuple()[4].z < 20.0):
            break
    sea.x -= 500.0
    say("the net lies at %s" % sea)
    top = [v for v in A.get_all_level_actors() if isinstance(v, unreal.SeaWaterVolume)]
    say("sea volumes %s" % [(v.get_name(), v.get_actor_bounds(False)[0].z + v.get_actor_bounds(False)[1].z) for v in top])
    z = float(opt.get("z", "60"))
    sea.z = z
    light(sea + V(200, 300, 420), 120)
    hand = sea + V(620, 0, 190)
    for name, ph, prog, fish, secs, eye, to in (
            ("fly_a", P.FLYING, 0, 0, 0.12, V(260, 420, 220), V(0, 0, 120)), ("fly_b", P.FLYING, 0, 0, 0.7, V(260, 420, 260), V(0, 0, 120)),
            ("soak", P.SOAKING, 0, 5, 2.0, V(240, 360, 230), V(0, 0, -10)), ("soak_near", P.SOAKING, 0, 6, 2.0, V(120, 190, 150), V(0, 0, -20)),
            ("closing", P.HAULED, 0.13, 6, 2.0, V(200, 280, 170), V(0, 0, -10)), ("in_water", P.HAULED, 0.5, 6, 2.0, V(60, 210, 120), V(-30, 0, -10)),
            ("lifted", P.HAULED, 0.97, 6, 2.0, V(60, 210, 30), V(0, 0, -45)), ("lifted_two", P.HAULED, 0.97, 2, 2.0, V(60, 210, 30), V(0, 0, -45))):
        up = V(0, 0, 130) if name.startswith("fly") else V(0, 0, 110) if name.startswith("lifted") else V(0, 0, 4)
        n = A.spawn_actor_from_class(unreal.FishingNet, sea + up)
        n.debug_picture(ph, prog, fish, secs, hand)
        shot("net_" + name, sea + up + eye, sea + up + to, 60)
        say("%s: fish shown %d, full %s" % (name, n.get_shown_fish(), n.is_shown_full()))
        A.destroy_actor(n)

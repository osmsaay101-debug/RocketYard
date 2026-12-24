"""
G-125: pictures of the canteen keeper in the engine: whole, face, beside two others, behind a stand-in counter, moments of every clip. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_keeper_g125.py out=C:/... [shots=whole,face,back,line,counter,far,Idle,Wipe,...,Walk,hut]"
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
D, RIG = "/Game/Art/Characters/G50", "/Game/Art/Characters/Rigged"
V, R, RL, M = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
O = V(17700, -14950, 155)                                    # the pier: open light, flat floor; the bodies look along +y
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
big = RL.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
small = RL.create_render_target2d(world, 560, 560, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
fill = A.spawn_actor_from_class(unreal.DirectionalLight, O, R(pitch=-20, yaw=-60))           # a commandlet's sky lights hardly anything; only for the pictures
fill.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
fill.light_component.set_cast_shadows(False)
fill.light_component.set_editor_property("atmosphere_sun_light", False)
fill.light_component.set_intensity(float(opt.get("fill", 1.0)))


def say(m):
    unreal.log_warning("VV [G125] " + str(m))


def at(ahead, right, up):
    """From his point of view (cm, from the middle between his feet) to the world"""
    return O + V(-right, ahead, up)


def shoot(name, eye, to, fov, rt=big, n=10):
    c.texture_target = rt
    cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, to), False, False)
    c.fov_angle = fov
    for _ in range(n):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(n):
        c.capture_scene()
    RL.export_render_target(world, rt, opt["out"], name + ".png")


def body(mesh, clip, place):
    a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, place)
    pose(a, mesh, clip, 0.0)
    return a


def pose(a, mesh, clip, t):
    k = a.skeletal_mesh_component
    k.set_skinned_asset_and_update(mesh)
    k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    k.set_update_animation_in_editor(True)
    k.override_animation_data(clip, True, False, t, 1.0)
    k.set_skinned_asset_and_update(None)                      # twice: only then the pose is made without a tick
    k.set_skinned_asset_and_update(mesh)


def block(shape, lo, hi, mat=None):
    """A stand-in, ahead/right/up in cm"""
    a = A.spawn_actor_from_class(unreal.StaticMeshActor, at(*[(p + q) / 2 for p, q in zip(lo, hi)]))
    s = a.static_mesh_component
    s.set_mobility(unreal.ComponentMobility.MOVABLE)
    s.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/" + shape))
    a.set_actor_scale3d(V((hi[1] - lo[1]) / 100.0, (hi[0] - lo[0]) / 100.0, (hi[2] - lo[2]) / 100.0))
    if mat:
        s.set_material(0, mat)
    return a


def thing(path, socket=None, place=None):
    a = A.spawn_actor_from_class(unreal.StaticMeshActor, place or O, R(0, 0, 90))
    s = a.static_mesh_component
    s.set_mobility(unreal.ComponentMobility.MOVABLE)
    s.set_static_mesh(unreal.load_asset(path))
    s.set_custom_primitive_data_float(1, 1.0)                 # what is sold in the canteen is lit by the lamp of its hut
    if socket:
        a.root_component.set_absolute(False, False, True)     # the bones have a scale of 100
        a.attach_to_component(man.skeletal_mesh_component, socket, unreal.AttachmentRule.SNAP_TO_TARGET, unreal.AttachmentRule.SNAP_TO_TARGET, unreal.AttachmentRule.KEEP_WORLD, False)
        a.set_actor_scale3d(V(1, 1, 1))
        b = a.get_actor_bounds(False)[0] - O
        say("%s on %s: middle ahead %.1f, right %.1f, up %.1f" % (path.split("/")[-1], socket, b.y, -b.x, b.z))
    return a


SK = unreal.load_asset(D + "/SK_Trader_Canteen")
clip = lambda n: unreal.load_asset(D + "/Anim_Trader_Canteen_" + n)
man = body(SK, clip("Idle"), at(0, 3.25, 0))                  # the V3 bodies stand 3.25 cm beside their origin
only = opt["shots"].split(",") if "shots" in opt else "whole,back,face,face_side,line,counter,near,far,Idle,Wipe,Serve,Greet,Chain,Shrug,Walk,hut".split(",")
want = lambda n: n in only
if want("whole"):
    shoot("whole", at(300, 110, 125), at(0, 0, 90), 66)
if want("back"):
    shoot("back", at(-95, 250, 135), at(0, 0, 90), 72)
if want("face"):
    shoot("face", at(105, 28, 156), at(0, 0, 146), 38)
if want("face_side"):
    shoot("face_side", at(62, -92, 158), at(0, 0, 144), 38)
if want("line"):
    others = [body(unreal.load_asset(D + "/SK_" + m), unreal.load_asset(a), at(0, r + 3.25, 0)) for m, a, r in (
        ("Prisoner_G50_1", RIG + "/Anim_Prisoner_V3_Idle", 105), ("Trader_Mafia", D + "/Anim_Trader_Mafia_Idle", -105), ("Club_Dayi", D + "/Anim_Club_Dayi_Thanks", -205), ("Trader_Drunkard", D + "/Anim_Trader_Drunkard_Idle", 205))]
    shoot("line", at(400, 0, 140), at(0, 0, 90), 64)
    for a in others:
        A.destroy_actor(a)

ITEM = opt.get("item", "/Game/Art/DormIsland/Canteen/SM_Canteen_Kola")
wood = unreal.load_asset(opt.get("wood", "/Game/Art/DormIsland/Canteen/MI_Canteen"))
top = block("Cube", (30, -125, 88), (92, 125, 92))
front = block("Cube", (34, -122, 0), (86, 122, 88))
if want("counter"):
    shoot("counter", at(190, 25, 160), at(0, 0, 122), 60)
if want("near"):
    shoot("near", at(112, -16, 160), at(0, 0, 132), 62)
if want("far"):
    shoot("far", at(700, 160, 160), at(0, 0, 110), 40)
VIEWS = dict(cust=((150, -28, 162), (8, 0, 118), 58), side=((60, 210, 135), (18, 0, 108), 40), left=((130, -190, 140), (18, 0, 112), 42), all=((230, 160, 130), (0, 0, 92), 48))
MOMENTS = dict(Idle=(0, 55, 110, 170), Wipe=(0, 28, 60, 92), Serve=(6, 13, 20, 24, 27, 31), Greet=(5, 12, 18, 27), Shrug=(5, 10, 18, 30), Chain=(0, 9, 18, 27))
for n, frames in MOMENTS.items():
    if not want(n):
        continue
    extra = []
    if n == "Chain":                                          # he stands at the chain: the counter's edge is 26 cm away, not 30
        for b in (top, front):
            b.add_actor_world_offset(V(0, -4, 0), False, True)
        extra = [block("Cylinder", (33.3, r - .7, 102), (34.7, r + .7, 195)) for r in (14.5, 17.5)]
    for i, f in enumerate(frames):
        pose(man, SK, clip(n), f / 30.0)
        held = []
        if n == "Wipe":
            held = [thing(D + "/SM_Trader_Canteen_Rag", "Rag")]
        if n == "Serve":                                      # in his hand from the grab to the furthest frame, then on the counter
            held = [thing(ITEM, "Serve" if f <= 27 else None, at(55.5, 2.6, 92))] if f >= 11 else []
        for v in ("cust", "left" if n == "Idle" else "side"):
            e, to, fov = VIEWS[v]
            shoot("%s_%s_%d" % (n, v, i), at(*e), at(*to), fov, small, 6)
        for a in held:
            A.destroy_actor(a)
    for a in extra:
        A.destroy_actor(a)
    if n == "Chain":
        for b in (top, front):
            b.add_actor_world_offset(V(0, 4, 0), False, True)
if want("Walk"):
    for b in (top, front):
        b.set_actor_hidden_in_game(True)
        b.static_mesh_component.set_visibility(False)
    walk = unreal.load_asset(RIG + "/Anim_Prisoner_V3_Walk")
    say("walk clip %.2f s, same skeleton %s" % (walk.get_play_length(), walk.get_editor_property("skeleton") == SK.get_editor_property("skeleton")))
    for i in range(4):
        pose(man, SK, walk, walk.get_play_length() * i / 4.0)
        for v in ("all", "side"):
            e, to, fov = VIEWS["all"] if v == "all" else ((20, 330, 110), (0, 0, 90), 40)
            shoot("Walk_%s_%d" % (v, i), at(*e), at(*to), fov, small, 6)
if want("hut") and unreal.EditorAssetLibrary.does_asset_exist("/Game/Art/DormIsland/Canteen/SM_Kantin_Hut"):
    # in the real hut: its floor inside is 12 cm up, he stands 4 cm before its origin, at the chain 8 cm before it and 88 cm to his right
    for b in (top, front):
        b.static_mesh_component.set_visibility(False)
    inside = lambda x, y, z: at(x - 4, y, z - 12)
    hut = [thing("/Game/Art/DormIsland/Canteen/SM_Kantin_" + n, None, inside(*q)) for n, q in (("Hut", (0, 0, 0)), ("Goods", (0, 0, 0)), ("Chain", (42, 104, 206)))]
    for name, c_, f, chain in (("idle", "Idle", 0, 0), ("wipe", "Wipe", 60, 0), ("serve", "Serve", 27, 0), ("greet", "Greet", 12, 0), ("chain0", "Chain", 5, 1), ("chain1", "Chain", 23, 1)):
        man.set_actor_location(inside(8, 88 + 3.25, 12) if chain else at(0, 3.25, 0), False, True)
        pose(man, SK, clip(c_), f / 30.0)
        held = [thing(D + "/SM_Trader_Canteen_Rag", "Rag")] if c_ == "Wipe" else [thing(ITEM, "Serve")] if c_ == "Serve" else []
        if chain:
            shoot("hut_" + name, inside(150, 70, 165), inside(20, 95, 148), 60)
        else:
            shoot("hut_" + name, inside(190, 6, 172), inside(50, 0, 140), 80)
        for a in held:
            A.destroy_actor(a)
say("done")

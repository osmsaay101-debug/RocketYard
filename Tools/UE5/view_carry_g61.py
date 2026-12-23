"""
G-61: a real prisoner's body with everything he can carry in his hands, as the other players see it. Nothing is saved.
PoseCarrierForTest runs the game's own carry code and body animation.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_carry_g61.py out=C:/... only=Box,Fish poses=0:0,300:0"
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, ONLY = opt["out"], [w for w in opt.get("only", "").split(",") if w]
V, R, RL, M, X = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary, unreal.Transform
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
LOOKS = [unreal.load_asset("/Game/Art/Characters/G50/" + n) for n in ("SK_Prisoner_G50_1", "SK_Zargana")]
CUBE = "/Engine/BasicShapes/Cube"
# what: mesh, where it hangs before him (kutu: any carried actor; sandalye, hazne: RocketChair.cpp and BrakeCart.cpp)
OWN = {"Ball": ("/Game/Art/DormIsland/SM_Dorm_Basketball", X()), "Box": (CUBE, X(V(0, 0, 0), R(0, 0, 0), V(.35, .35, .3))), "WideBox": (CUBE, X(V(0, 0, 0), R(0, 0, 0), V(.45, .75, .35))),
       "Chair": ("/Game/Art/Rocket/Scrap/SM_RocketChair_Wood", X(V(62, 0, -55), R(0, 0, 90), V(1, 1, 1))), "Hopper": ("/Game/Art/DailyCave/SM_MineCart_Hopper", X(V(136, 0, -52), R(0, 0, 0), V(1, 1, 1)))}
ALL = ["None", "Box", "Fish", "LootStone", "LootFind", "Ball", "Drum", "Duck", "Gnome", "Disco", "Bowling", "Horn", "Megaphone", "GoldToilet", "Chair", "Hopper", "WideBox"]
# the finds load their models later than a script waits: have them ready
READY = [unreal.load_asset("/Game/Art/CaveFinds/SM_Find_" + n) for n in ("Drum", "Duck", "Gnome", "Disco", "Bowling", "Horn", "Megaphone", "GoldToilet")]
O = V(17700, -14900, 155)
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, O)
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1700, 640, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target, c.fov_angle = rt, 70
for i in (-1, 1):
    A.spawn_actor_from_class(unreal.PointLight, O + V(i * 260, 380, 260)).point_light_component.set_intensity(700)
# speed on the spot and where he looks, one after the other: poses=0:0,300:0,0:35
POSES = [tuple(float(v) for v in q.split(":")) for q in opt.get("poses", "0:0").split(",")]
names = [w for w in ALL if w in ONLY or not ONLY and w != "None"]
for k, pose in enumerate(POSES):
    for row in range(0, len(names), 4):
        before = set(A.get_all_level_actors())
        for j, what in enumerate(names[row:row + 4]):
            p = A.spawn_actor_from_class(unreal.CH_Prisoner, O + V((1.5 - j) * 150, 0, 88), R(0, 0, 125))
            mesh, at = OWN.get(what, (None, X()))
            kind = what if what in ("Box", "Fish", "Ball") else "Box" if what == "WideBox" else "Mesh" if mesh else what
            palms = unreal.RYTestLibrary.pose_carrier_for_test(p, LOOKS[(row // 4 + j) % len(LOOKS)], kind, unreal.load_asset(mesh) if mesh else None, at, 1.2, *pose)
            unreal.log_warning("VV %s: palms from its middle %s" % (what, [[round(x) for x in q.to_tuple()] for q in palms]))
        eye = O + V(0, 430, 150)
        cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, O + V(0, 0, 90)), False, False)
        for _ in range(10):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(12):
            c.capture_scene()
        RL.export_render_target(world, rt, OUT, "carry_%d%d.png" % (k, row // 4))
        for a in A.get_all_level_actors():
            if a not in before:
                A.destroy_actor(a)

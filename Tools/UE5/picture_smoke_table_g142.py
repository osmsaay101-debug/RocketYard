"""G-142: a cigarette at the card table and at the okey table: what the smoker sees from his stool, and how the others see him. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering
      -script="Tools/UE5/picture_smoke_table_g142.py out=<folder> [only=own,others] [shots=calm,draw,..] [TableTip=x,y,z ..]"

TableTip, TableAxis, TableDrawTip, TableDrawAxis: try another place of the cigarette (UCOMP_Smoking).
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT = opt.get("out", unreal.SystemLibrary.get_project_directory() + "Saved/G142")
ONLY = opt.get("only", "own,others").split(",")
V, R, ML, RL, FX = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.RenderingLibrary, unreal.RYSmokeFx
STOOL = 71.0                                                                             # ASeatedGameTable
TABLES = {"okey": (unreal.OkeyTable, V(1900.0, 160.0, 1.6), -9.0, (2.0, 126.0, -48.7, 76.0), unreal.RYSeatPose.OKEY, (True, 4, 30, 0, 5)),
          "batak": (unreal.PistiTable, V(1900.0, 530.0, 1.6), 7.0, (4.0, 124.0, -52.0, 74.0), unreal.RYSeatPose.CARDS, (True, 3, 0, 2, 5, 0))}
# what happens, drawn for so long before it, so long after it began, paper left, lit
SHOTS = {"calm": (FX.NONE, 0.0, 2.0, 0.9, True), "draw": (FX.NONE, 1.2, 0.0, 0.7, True), "blow": (FX.BLOW, 1.6, 0.45, 0.6, True), "after": (FX.BLOW, 1.6, 1.1, 0.6, True)}
SHOTS = {k: v for k, v in SHOTS.items() if k in opt.get("shots", ",".join(SHOTS)).split(",")}


def log(m):
    unreal.log_warning("VV [G142] " + m)


unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
house = None
for a in A.get_all_level_actors():
    if isinstance(a, unreal.IslandAtmosphereController):
        a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
    for k in a.get_components_by_class(unreal.StaticMeshComponent):
        if k.static_mesh and k.static_mesh.get_name() == "SM_Dorm_Cellblock":
            house = k.get_world_transform()
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt
canteen = A.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.DormCanteen"), V(10640, -17400, 441), R())
canteen.debug_picture(1, 0, None, 0)                                                     # fills the table of brands
body = unreal.load_asset("/Game/Art/Characters/G50/SK_Zargana")


def shot(name, eye, turn, fov):
    c.fov_angle = fov
    cap.set_actor_location_and_rotation(eye, turn, False, False)
    for _ in range(12):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(12):
        c.capture_scene()
    RL.export_render_target(world, rt, OUT, name + ".png")
    log("picture " + name)


for table, (cls, spot, askew, (ex, ez, pitch, fov), pose, laid) in TABLES.items():
    base, yaw = ML.transform_location(house, spot), house.rotation.rotator().yaw + askew
    t = A.spawn_actor_from_class(cls, base, R(yaw=yaw))
    t.lay_out_for_picture(*laid)
    yaw -= 90.0 * laid[3]                                                                 # SeatFrame
    fwd, right = ML.get_forward_vector(R(yaw=yaw)), ML.get_right_vector(R(yaw=yaw))
    stool = base - fwd * STOOL
    seat = min((k for k in t.get_components_by_class(unreal.SceneComponent) if type(k) is unreal.SceneComponent), key=lambda k: (k.get_world_location() - stool).length())
    log("%s: seat %s is %.1f cm from where it was looked for" % (table, seat.get_name(), (seat.get_world_location() - stool).length()))
    eye = stool + fwd * ex + V(0, 0, ez)
    lamp = A.spawn_actor_from_class(unreal.PointLight, stool + fwd * 170 + right * 90 + V(0, 0, 230))      # his face, for the pictures of him
    lamp.point_light_component.set_cast_shadows(False)
    for who in ONLY:
        lamp.point_light_component.set_intensity(400 if who == "others" else 0)
        for name, (fx, drawn, secs, left, lit) in SHOTS.items():
            p = A.spawn_actor_from_class(unreal.CH_Prisoner, stool + V(0, 0, 88), R(yaw=yaw))
            p.sit_in_seat(seat, pose)
            s = p.get_component_by_class(unreal.COMP_Smoking)
            for k, v in opt.items():
                if k.startswith("Table"):
                    s.set_editor_property(k, V(*[float(x) for x in v.split(",")]))
            if who == "own":
                p.mesh.set_visibility(False)
                p.headlamp_mesh.set_visibility(False)
                hands = unreal.load_asset("/Game/Art/Characters/G50/SK_Zargana_FPArms")
                said = s.debug_picture(hands, 0, fx, drawn, secs, left, lit, True, -4, V())
                shot("%s_own_%s" % (table, name), eye, R(pitch=pitch, yaw=yaw), fov)
            else:
                unreal.RYTestLibrary.pose_carrier_for_test(p, body, "None", None, unreal.Transform(), 0.3, 0, 0)
                at = stool + fwd * 135 + right * 55 + V(0, 0, 140)
                said = s.debug_picture(body, 0, fx, drawn, secs, left, lit, False, -20, at)
                shot("%s_others_%s" % (table, name), at, ML.find_look_at_rotation(at, stool + fwd * 18 + right * 6 + V(0, 0, 88)), 62)
            log("%s %s %s: seated %s, hands %s; %s" % (table, who, name, p.is_seated(), p.get_editor_property("first_person_hands").is_visible(), said))
            A.destroy_actor(p)
            for a in A.get_all_level_actors():
                if a.get_class().get_name() == "RYSmokeField":
                    A.destroy_actor(a)
    A.destroy_actor(t)
    A.destroy_actor(lamp)
log("done")

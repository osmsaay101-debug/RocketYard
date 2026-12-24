"""G-128: the tables stand in the yard now, use picture_yard_tables_g128.py. G-109: the okey table where the game puts it (cell 4), without opening the game. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/picture_okey_g109.py out=<folder> [fit=1] [time=1] [pics=0]"

Pictures: from a stool as the player sees it (eye and pitch of AOkeyTable), 101 with groups on the table, plain okey, a finished hand, and the cell.
fit: for every stool, is the seat free and where does ASeatedGameTable::StandUp put a player who gets up (as check_card_table_g08.py).
time: one view of the cell with and without the table.
"""
import os
import sys
import time

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT = opt.get("out", unreal.SystemLibrary.get_project_directory() + "Saved/G109")
SPOT = unreal.Vector(548.0, -303.0, 1.6)                                    # AOkeyTable::HouseSpot
STOOL, EYE, PITCH = 71.0, unreal.Vector(4, 0, 117), -46.0                  # AOkeyTable::AOkeyTable
SPOTS = ((-52, 0), (0, 72), (0, -72), (-45, 60), (-45, -60), (-80, 0), (-20, 105), (-20, -105))   # StandUp
HALF, RADIUS = 88.0, 34.0
V, R, ML, RL = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.RenderingLibrary


def log(m):
    unreal.log_warning("VV [G109] " + m)


unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Main/Map_Island_Main")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
house = None
for a in actors.get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        if c.static_mesh and c.static_mesh.get_name() == "SM_Dorm_Cellblock":
            house = c.get_world_transform()
base = ML.transform_location(house, SPOT)
yaw = house.rotation.rotator().yaw
table = actors.spawn_actor_from_class(unreal.OkeyTable, base, R(yaw=yaw))
log(f"table at {base.x:.0f} {base.y:.0f} {base.z:.1f}, yaw {yaw:.0f}")


def frame(seat):
    turn = R(yaw=yaw - 90.0 * seat)
    return ML.get_forward_vector(turn), ML.get_right_vector(turn)


if "fit" in opt:
    STATIC = [unreal.ObjectTypeQuery.ECC_WORLD_STATIC]
    TRACE = unreal.TraceTypeQuery.ECC_VISIBILITY

    def blockers(at, radius, half):
        names = set()
        for c in unreal.SystemLibrary.capsule_overlap_components(world, at, radius, half, STATIC, None, []) or []:
            if c.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN) == unreal.CollisionResponseType.ECR_BLOCK:
                m = getattr(c, "static_mesh", None)
                names.add(m.get_name() if m else c.get_name())
        return sorted(names)

    bad = 0
    for seat in range(4):
        fwd, right = frame(seat)
        stool = base - fwd * STOOL
        body, place = blockers(stool + V(0, 0, 75), 20.0, 40.0), None
        for x, y in SPOTS:
            over = stool + fwd * float(x) + right * float(y) + V(0, 0, HALF)
            hit = unreal.SystemLibrary.line_trace_single(world, over, over - V(0, 0, HALF + 40), TRACE, False, [], unreal.DrawDebugTrace.NONE, True)
            g = hit.to_tuple() if hit else None
            if not g or not g[0] or g[1] or g[7].z < 0.7:
                continue
            at = g[5] + V(0, 0, HALF + 3)
            full = blockers(at, RADIUS, HALF)
            wall = unreal.SystemLibrary.line_trace_single_for_objects(world, stool + V(0, 0, 112), V(at.x, at.y, stool.z + 112), STATIC, False, [], unreal.DrawDebugTrace.NONE, True)
            if not full and not (wall and wall.to_tuple()[0]):
                place = (x, y, round(at.z - HALF - base.z, 1))
                break
            log(f"   stool {seat}: spot {x},{y} no: {full} {'wall' if wall else ''}")
        bad += place is None or bool(body)
        log(f"stool {seat}: body {'free' if not body else body}, gets up at {place}")
    log("fit " + ("OK" if not bad else "BAD"))

cap = actors.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
target = RL.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = target


def look(eye, turn, fov=90.0, times=12):
    cap.set_actor_location_and_rotation(eye, turn, False, False)
    c.fov_angle = fov
    for _ in range(times):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()


def shoot(name, eye, turn, fov=90.0):
    look(eye, turn, fov)
    for _ in range(12):
        c.capture_scene()
    RL.export_render_target(world, target, OUT, name + ".png")
    log("picture " + name)


def from_stool(name, seat, pitch=PITCH, fov=90.0):
    fwd, right = frame(seat)
    shoot(name, base - fwd * STOOL + fwd * EYE.x + V(0, 0, EYE.z), R(pitch=pitch, yaw=yaw - 90.0 * seat), fov)


def cell_view():
    fwd, right = frame(0)
    eye = base - fwd * 60 + right * 175 + V(0, 0, 165)
    return eye, ML.find_look_at_rotation(eye, base + V(0, 0, 45))


if opt.get("pics", "1") != "0":
    table.lay_out_for_picture(True, 4, 14, 0, 5)
    from_stool("okey_101_seat0", 0)
    from_stool("okey_101_near", 0, -55.0, 50.0)
    table.lay_out_for_picture(True, 4, 20, 1, 11)
    from_stool("okey_101_seat1", 1)
    table.lay_out_for_picture(False, 4, 9, 0, 3)
    from_stool("okey_plain_seat0", 0)
    table.lay_out_for_picture(False, 4, 400, 2, 3)
    from_stool("okey_plain_end_seat2", 2)
    eye, turn = cell_view()
    shoot("okey_cell", eye, turn, 80.0)

if "time" in opt:
    eye, turn = cell_view()
    for name, hidden in (("without", True), ("with", False), ("without", True), ("with", False)):
        for m in table.get_components_by_class(unreal.StaticMeshComponent):
            m.set_visibility(not hidden)
        look(eye, turn, 80.0, 30)
        best = 1e9
        for _ in range(8):
            t = time.perf_counter()
            for _ in range(20):
                c.capture_scene()
            RL.read_render_target_pixel(world, target, 0, 0)                # waits for the picture card
            best = min(best, (time.perf_counter() - t) / 20 * 1000)
        log(f"time {name} the table: {best:.2f} ms")
actors.destroy_actor(cap)
actors.destroy_actor(table)

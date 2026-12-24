"""G-128: the tables stand in the yard now, use picture_yard_tables_g128.py. G-08: does the card table fit into cell 3? Loads the island, puts the real table where the game puts it (nothing is saved) and checks
for every stool: the seat is free, the way there is free, and where APistiTable::StandUp would put a player who gets up.

UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -nullrhi -script="Tools/UE5/check_card_table_g08.py"
"""
import math

import unreal

unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Main/Map_Island_Main")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
SPOT = unreal.Vector(145.0, -305.0, 1.6)                                    # APistiTable::HouseSpot
SPOTS = ((-52, 0), (0, 72), (0, -72), (-45, 60), (-45, -60), (-80, 0), (-20, 105), (-20, -105))   # StandUp
OUT, HALF, RADIUS = 60.0, 88.0, 34.0
PAWN = unreal.TraceTypeQuery.ECC_VISIBILITY

house = None
for a in actors.get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        if c.static_mesh and c.static_mesh.get_name() == "SM_Dorm_Cellblock":
            house = c.get_world_transform()
base = unreal.MathLibrary.transform_location(house, SPOT)
yaw = house.rotation.rotator().yaw
table = actors.spawn_actor_from_class(unreal.PistiTable, base, unreal.Rotator(yaw=yaw))
unreal.log_warning(f"[SPOT] table at {base.x:.0f} {base.y:.0f} {base.z:.1f}, yaw {yaw:.0f}")
STATIC = [unreal.ObjectTypeQuery.ECC_WORLD_STATIC]                        # WorldStatic


def blockers(at, radius, half):
    found = unreal.SystemLibrary.capsule_overlap_components(world, at, radius, half, STATIC, None, [])
    names = []
    for c in found or []:
        if c.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN) == unreal.CollisionResponseType.ECR_BLOCK:
            m = getattr(c, "static_mesh", None)
            names.append(m.get_name() if m else c.get_name())
    return sorted(set(names))


bad = 0
for seat in range(4):
    turn = unreal.Rotator(yaw=yaw - 90.0 * seat)
    fwd, right = unreal.MathLibrary.get_forward_vector(turn), unreal.MathLibrary.get_right_vector(turn)
    stool = base - fwd * OUT
    body = blockers(stool + unreal.Vector(0, 0, 75), 20.0, 40.0)
    place = None
    for x, y in SPOTS:
        over = stool + fwd * float(x) + right * float(y) + unreal.Vector(0, 0, HALF)
        hit = unreal.SystemLibrary.line_trace_single(world, over, over - unreal.Vector(0, 0, HALF + 40), PAWN, False, [], unreal.DrawDebugTrace.NONE, True)
        ground = hit.to_tuple() if hit else None
        if not ground or not ground[0] or ground[1] or ground[7].z < 0.7:
            continue
        at = ground[5] + unreal.Vector(0, 0, HALF + 3)
        full = blockers(at, RADIUS, HALF)
        eye = unreal.Vector(0, 0, 112)
        wall = unreal.SystemLibrary.line_trace_single_for_objects(world, stool + eye, unreal.Vector(at.x, at.y, stool.z + 112), STATIC, False, [], unreal.DrawDebugTrace.NONE, True)
        if not full and not (wall and wall.to_tuple()[0]):
            place = (x, y, at.z - HALF - base.z)
            break
        unreal.log_warning(f"   stool {seat}: spot {x},{y} no: {full} {'wall' if wall else ''}")
    bad += place is None or bool(body)
    unreal.log_warning(f"[SEAT] stool {seat} at {stool.x:.0f} {stool.y:.0f}: body {'free' if not body else body}, gets up at {place}")
unreal.log_warning(f"[RESULT] {'OK' if not bad else 'BAD'}")
actors.destroy_actor(table)

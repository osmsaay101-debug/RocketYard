# G-06: the cornfield fits inside the farm's ring fence (SM_Farm_OrganicFence, 48 x 52 m) instead of spilling 66 x 68 m
# over the fence and around the buildings. The shed, the hay cart and the water tank already stand outside the fence;
# the scarecrow moves out next to the water tank. Only the secret clearing stays an avoid zone inside the field.
import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
HALF_X, HALF_Y = 2300.0, 2500.0
SCARECROW_XY = (-4350.0, -12350.0)

unreal.EditorLevelLibrary.load_level(MAP)
w = unreal.EditorLevelLibrary.get_editor_world()
acts = unreal.EditorLevelLibrary.get_all_level_actors()


def ground(x, y, ignore):
    hit = unreal.SystemLibrary.line_trace_single(w, unreal.Vector(x, y, 3000), unreal.Vector(x, y, -500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 True, ignore, unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else None


for a in acts:
    lab = a.get_actor_label()
    if a.get_class().get_name() == "DenseCornfieldManager":
        a.set_editor_property("half_extent_x", HALF_X)
        a.set_editor_property("half_extent_y", HALF_Y)
        z = unreal.FarmAvoidZone()
        z.set_editor_property("center", unreal.Vector2D(-6800.0, -11800.0))
        z.set_editor_property("radius", 520.0)
        a.set_editor_property("avoid_zones", [z])
        unreal.log_warning("G06MAP manager %s half %d x %d, avoid zones 1, farm params %s" % (lab, HALF_X, HALF_Y, a.get_editor_property("farm_params")))
    elif lab == "Farm_Detailed_Scarecrow":
        gz = ground(SCARECROW_XY[0], SCARECROW_XY[1], [a])
        old = a.get_actor_location()
        a.set_actor_location(unreal.Vector(SCARECROW_XY[0], SCARECROW_XY[1], (gz if gz is not None else old.z) + (old.z - 481.0) + 0.0), False, False)
        unreal.log_warning("G06MAP scarecrow %s -> %s (ground %s)" % (old, a.get_actor_location(), gz))

unreal.EditorLevelLibrary.save_current_level()
unreal.log_warning("G06MAP saved")
unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")

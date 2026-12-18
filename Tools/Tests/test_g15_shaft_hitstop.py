# G-15 - Mine shaft (voxel grid): the pickaxe's blow on the shaft rock is felt like the ore and the cave rock.
#   The host's prisoner stands on the mine, looks down at the rock and swings the pickaxe (dig side). When the
#   ToolContact notify fires, the view gets its camera jolt (G-05) and now also a short hit-stop on this machine.
#   A swing at the open air (looking up) gives no hit-stop.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}


def grid(k):
    gs = T.actors(k, unreal.VoxelMineGrid)
    return gs[0] if gs else None


def tools():
    return T.pawn(0).get_tools_component()


def s_setup():
    g = grid(0)
    T.check("the map has the voxel mine", g is not None)
    if not g:
        return
    w = T.world(0)
    c = g.get_actor_location()
    # the rock's top: the first thing a straight-down ray from above meets on the mine
    for dx, dy in ((260, 260), (-260, 260), (260, -260), (-260, -260), (0, 300), (300, 0)):
        top = unreal.Vector(c.x + dx, c.y + dy, c.z + 900.0)
        hit = unreal.SystemLibrary.line_trace_single(w, top, top - unreal.Vector(0, 0, 2000.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                     False, [T.pawn(0)], unreal.DrawDebugTrace.NONE, True)
        t = hit.to_tuple() if hit else None
        if t and t[0] and t[9] == g:
            S["surface"] = t[4]
            break
    T.check("found the shaft rock's surface (%s)" % S.get("surface"), S.get("surface") is not None)
    if S.get("surface") is None:
        return
    p = S["surface"]
    unreal.RYTestLibrary.move_later(T.pawn(0), unreal.Vector(p.x, p.y, p.z + 100.0), 0.0)
    unreal.RYTestLibrary.call_later(tools(), "Server_EquipToolSlot 1", 0.0)


def s_aim_down():
    if S.get("surface") is None:
        return
    if T.pawn(0).is_pick_axe_in_axe_mode():
        unreal.RYTestLibrary.call_later(tools(), "Server_FlipPickAxeMode", 0.0)
    T.pc(0).set_control_rotation(unreal.Rotator(roll=0.0, pitch=-70.0, yaw=0.0))
    S["before"] = tools().get_editor_property("local_shaft_hit_stops")


def s_swing():
    unreal.RYTestLibrary.call_later(tools(), "Server_SwingTool", 0.0)


def c_hit():
    if S.get("surface") is None:
        return
    n = tools().get_editor_property("local_shaft_hit_stops")
    T.check("a pickaxe blow on the shaft rock gives a hit-stop on the miner's machine (%d -> %d, dig clip %s)" %
            (S["before"], n, tools().get_editor_property("last_swing_was_dig")),
            n == S["before"] + 1 and tools().get_editor_property("last_swing_was_dig"))
    T.shot(0, "shaft_pick_hit")


def s_aim_up():
    if S.get("surface") is None:
        return
    T.pc(0).set_control_rotation(unreal.Rotator(roll=0.0, pitch=60.0, yaw=0.0))
    S["before_air"] = tools().get_editor_property("local_shaft_hit_stops")


def c_air():
    if S.get("surface") is None:
        return
    n = tools().get_editor_property("local_shaft_hit_stops")
    T.check("a swing at the open air gives no hit-stop (%d -> %d)" % (S["before_air"], n), n == S["before_air"])


T.run("g15_shaft_hitstop", [(3.0, s_setup), (1.2, s_aim_down), (0.4, s_swing), (1.2, c_hit),
       (0.6, s_aim_up), (0.3, s_swing), (1.2, c_air)])

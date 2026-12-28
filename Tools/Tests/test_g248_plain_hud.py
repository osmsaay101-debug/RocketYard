# G-248 - pictures: the game screen (money, quota, tools, notice, key), the sea where the guard ship lay, a ball that is being thrown.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g248_plain_hud.py      (the pictures are the host's)
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, M = unreal.Vector, unreal.RYTestLibrary, unreal.MathLibrary
S = {}


def tools():
    T.pawn(0).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    L.set_tool_levels_for_test(T.pawn(0), [1] * 6)
    T.pawn(0).get_component_by_class(unreal.COMP_PrisonerTools).server_equip_tool_slot(1)
    T.pawn(0).get_stash_component().add_personal_coins(250)


def shot(n):
    return lambda: T.shot(0, n)


def sea(at, to):
    def f():
        T.pawn(0).set_actor_location(V(*at), False, True)
        T.pc(0).set_control_rotation(M.find_look_at_rotation(V(*at), V(*to)))
    return f


def no_ship():
    ships = [a.get_name() for a in T.actors(0, unreal.StaticMeshActor) if a.static_mesh_component.static_mesh and a.static_mesh_component.static_mesh.get_name() == "SM_Boat_GuardShip"]
    T.check("no guard ship on the map", not ships, str(ships))


def ball():
    """The basketball into his hands"""
    b = next(a for a in T.actors(0, unreal.SportsBall) if a.get_editor_property("ball_type") == unreal.SportsBallType.BASKETBALL)
    p = b.get_actor_location()
    T.pawn(0).set_actor_location(p + V(-90, 0, 80), False, True)
    S["ball"] = b


def look_ball():
    eye = T.pawn(0).get_component_by_class(unreal.CameraComponent).get_world_location()
    T.pc(0).set_control_rotation(M.find_look_at_rotation(eye, S["ball"].get_actor_location()))


def held():
    c = T.pawn(0).get_carried_actor()
    T.check("he holds the ball", c is not None and c == S["ball"], str(c))
    T.pc(0).set_control_rotation(unreal.Rotator(roll=0, pitch=12, yaw=T.pc(0).get_control_rotation().yaw))


steps = [(1.0, tools), (0.6, shot("hud")), (3.0, shot("hud_later")), (0.5, no_ship),
         (1.0, sea((1900, -6800, 700), (5600, -6600, 200))), (2.5, shot("guard_pier_place")),
         (0.5, ball), (1.0, look_ball), (0.4, lambda: L.press_game_key(T.pc(0), "E")), (1.0, held),
         (0.8, lambda: L.press_primary_use_later(T.pawn(0), True)), (1.6, shot("throwing")), (0.3, lambda: L.press_primary_use_later(T.pawn(0), False)), (0.4, shot("thrown"))]
T.run("g248_plain_hud", steps)

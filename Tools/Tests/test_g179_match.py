# G-179 - A basketball match, host against guest, with the real keys: [F] at the board opens the window, both join, the guard comes and whistles, the guest takes
# the ball, runs and dunks (2 points on both machines, the hang, the pose), and the host's lay-up afterwards.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g179_match.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, M = unreal.Vector, unreal.RYTestLibrary, unreal.MathLibrary
RING = V(12670, -14265, 450.2)  # on the ground under it; the field on its -Y side


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def board(k):
    return T.actors(k, unreal.BasketballScoreboard)[0]


def state(k=0):
    return str(board(k).debug_state())


def ball(k):
    return min(T.actors(k, unreal.SportsBall), key=lambda b: (b.get_actor_location() - RING).length())


def place(k, at):
    L.move_later(srv(k), at, 0.0)
    if k:
        L.move_later(T.pawn(k), at, 0.0)


def look(k, at):
    eye = T.pawn(k).get_component_by_class(unreal.CameraComponent).get_world_location()
    T.pc(k).set_control_rotation(M.find_look_at_rotation(eye, at))


def before_board(k, side):
    at, mid = board(0).get_actor_location(), RING + V(0, -500, 0)
    way = V(mid.x - at.x, 0, 0).normal()
    place(k, V(at.x, at.y, RING.z + 95) + way * 190 + V(0, side, 0))


def ask(k, what, value=0):
    L.call_later(T.pawn(k).get_component_by_class(unreal.COMP_Sports), "Server_AskMatch %s %s %d" % (board(k).get_path_name(), what, value), 0.0)


def key(k, name):
    L.press_game_key(T.pc(k), name)


def to_ball(k):
    b = ball(0).get_actor_location()
    place(k, V(b.x, b.y - 95, RING.z + 95))


def runs(k, until):
    """Every tick: towards the ring as if W and the sprint key were held"""
    p = T.pawn(k)
    way = V(RING.x, RING.y, 0) - V(p.get_actor_location().x, p.get_actor_location().y, 0)
    look(k, RING + V(0, 0, 300))
    p.add_movement_input(way.normal(), 1.0, True)
    return way.length() < until


def jump(k):
    T.log("jumps at %s, speed %.0f" % (T.pawn(k).get_actor_location(), T.pawn(k).get_velocity().length()))
    runs(k, 0)  # the key stays down: one tick without it brakes him
    L.press_primary_use_later(T.pawn(k), True)


def lamp():
    """The sun has only just risen: the wall lies in the dark"""
    for at in (V(0, -650, 420), V(-500, -500, 330)):
        a = L.spawn_actor_for_test(T.pawn(0), unreal.PointLight, RING + at, unreal.Rotator(0, 0, 0))
        c = a.point_light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("use_inverse_squared_falloff", False)
        c.set_attenuation_radius(2500)
        c.set_intensity(12)
        c.set_cast_shadows(False)


def pictures(name, eye, at):
    T.capture(0, eye, at, name)


def guard():
    return min(T.actors(0, unreal.AI_GuardPatrol), key=lambda g: (g.get_actor_location() - RING).length())


def see_referee(name):
    g = guard().get_actor_location()
    f = guard().get_actor_forward_vector()
    pictures(name, g + f * 260 + V(0, 0, 60), g + V(0, 0, 45))


def dunk_seen():
    p = srv(1).get_actor_location()
    T.log("hang: server %s, guest %s" % (p, T.pawn(1).get_actor_location()))
    T.check("he hangs on both machines", srv(1).is_seated() and p.z > RING.z + 180 and (p - T.pawn(1).get_actor_location()).length() < 60)
    pictures("hang", RING + V(260, -420, 300), RING + V(0, -30, 230))


STEPS = [
    (1.0, lamp), (1.0, lambda: before_board(0, -40)), (0.2, lambda: before_board(1, 60)), (1.2, lambda: look(0, board(0).get_actor_location() + V(0, 0, 215))), (0.6, lambda: T.log("prompt: %s" % T.text(0, "Txt_InteractPrompt"))),
    (0.1, lambda: T.shot(0, "board")), (0.3, lambda: key(0, "F")), (1.0, lambda: ask(0, "Join", 0)), (0.4, lambda: ask(1, "Join", 1)), (0.8, lambda: T.shot(0, "window")), (0.6, lambda: ask(1, "Start")),
    (0.5, lambda: T.check("the match is called", not state().startswith("Gathering"), state())), (0.1, lambda: key(0, "Escape")),
    ("until", 45, lambda: not state().startswith("Calling"), "the guard is here"), (0.1, lambda: T.log(state())), (1.0, lambda: T.shot(0, "countdown")),
    ("until", 10, lambda: state().startswith("Playing"), "it begins"), (0.8, lambda: see_referee("whistle")), (0.1, lambda: T.check("the guard is the referee", "referee 1" in state(), state())),
    (0.1, lambda: pictures("field", RING + V(0, -1500, 420), RING + V(0, -200, 100))),
    (0.1, lambda: to_ball(1)), (1.0, lambda: look(1, ball(1).get_actor_location())), (0.5, lambda: key(1, "E")),
    ("until", 4, lambda: srv(1).get_carried_actor() is not None, "the guest has the ball"),
    (0.2, lambda: L.call_later(T.pawn(1), "Debug_SetSprintKey true", 0.0)), ("until", 6, lambda: runs(1, 300), "he runs"), (0.0, lambda: jump(1)), ("until", 0.3, lambda: runs(1, 0) or srv(1).is_seated(), "he jumps"), (0.0, lambda: L.call_later(T.pawn(1), "Debug_SetSprintKey false", 0.0)),
    (0.75, dunk_seen), (1.75, lambda: pictures("pose", RING + V(60, -420, 130), RING + V(0, -85, 90))), (0.1, lambda: T.shot(0, "score")),
    (0.1, lambda: T.check("two points for blue, on both machines", " 0:2 " in state(0) and " 0:2 " in state(1), "%s | %s" % (state(0), state(1)))),
    (1.5, lambda: T.check("he stands again", not srv(1).is_seated() and not T.pawn(1).is_seated() and srv(1).get_actor_location().z < RING.z + 130)),
    ("until", 8, lambda: state().startswith("Playing"), "it goes on"), (0.2, lambda: to_ball(0)), (0.8, lambda: look(0, ball(0).get_actor_location())), (0.4, lambda: key(0, "E")),
    ("until", 4, lambda: srv(0).get_carried_actor() is not None, "the host has the ball"),
    ("until", 6, lambda: runs(0, 260), "he runs without sprinting"), (0.0, lambda: jump(0)), ("until", 0.3, lambda: runs(0, 0) or srv(0).is_seated(), "the host jumps"), (0.5, lambda: pictures("layup", RING + V(420, -260, 160), RING + V(0, -90, 170))),
    (1.6, lambda: T.check("the lay-up: two for red", " 2:2 " in state(), state())), (0.1, lambda: see_referee("referee")),
    (0.2, lambda: ask(1, "Leave")), (1.0, lambda: T.check("the guest leaves, it is over", state().startswith("Over"), state())),
]
T.run("g179_match", STEPS)

# G-188 - Football and basketball with the real mouse buttons, host and guest: a shot, a pass along the ground and a high one with the foot, the bounce, a pass out
# of the hands that the other one catches, and a throw of the guest that comes down where the bar on his screen ended.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g188_ball.py
import os, sys, time, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, M = unreal.Vector, unreal.RYTestLibrary, unreal.MathLibrary
RING = V(12670, -14265, 450.2)  # on the ground under it; the field on its -Y side
FOOT = unreal.SportsBallType.FOOTBALL
S = {}


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def ball(k, foot):
    of = [b for b in T.actors(k, unreal.SportsBall) if (b.get_editor_property("ball_type") == FOOT) == foot]
    return min(of, key=lambda b: (b.get_actor_location() - (S["pitch"] if foot else RING)).length())


def place(k, at):
    L.move_later(srv(k), at, 0.0)
    if k:
        L.move_later(T.pawn(k), at, 0.0)


def look(k, at):
    eye = T.pawn(k).get_component_by_class(unreal.CameraComponent).get_world_location()
    T.pc(k).set_control_rotation(M.find_look_at_rotation(eye, at))


def sports(k):
    return T.pawn(k).get_component_by_class(unreal.COMP_Sports)


def right(k):
    L.press_game_key(T.pc(k), "RightMouseButton")


def left(k, down):
    L.press_primary_use_later(T.pawn(k), down)


def lamp(at):
    for d in (V(0, -300, 420), V(-400, 200, 330)):
        a = L.spawn_actor_for_test(T.pawn(0), unreal.PointLight, at + d, unreal.Rotator(0, 0, 0))
        c = a.point_light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("use_inverse_squared_falloff", False)
        c.set_attenuation_radius(2500)
        c.set_intensity(12)
        c.set_cast_shadows(False)


# ---------------------------------------------------------------- football
def pitch():
    boards = T.actors(0, unreal.FootballScoreboard)
    S["pitch"] = RING if not boards else boards[0].get_actor_location()
    b = ball(0, True).get_actor_location()
    S["pitch"] = b
    lamp(b)
    T.log("football at %s" % b)


def kickoff(k, far):
    """The ball on its first place, k behind it, the other one FAR ahead"""
    b = S["pitch"]
    L.move_later(ball(0, True), b, 0.0)
    body = ball(0, True).get_component_by_class(unreal.SphereComponent)
    body.set_all_physics_linear_velocity(V(0, 0, 0))
    body.set_all_physics_angular_velocity_in_degrees(V(0, 0, 0))  # or it rolls away again
    way = S.setdefault("way", V(0, 1, 0))
    place(k, b - way * 85 + V(0, 0, 76))
    place(1 - k, b + way * far + V(0, 0, 76))
    S["from"] = b


def went():
    return (ball(0, True).get_actor_location() - S["from"]).length()


def near(k):
    return (ball(0, True).get_actor_location() - srv(k).get_actor_location()).length()


# ---------------------------------------------------------------- basketball
def to_ball(k):
    b = ball(0, False).get_actor_location()
    place(k, V(b.x, b.y - 95, RING.z + 95))


def back_to_court():
    """The ball lies still on the court again (it would roll on with the speed of the throw)"""
    L.move_later(ball(0, False), RING + V(0, -600, 15), 0.0)
    body = ball(0, False).get_component_by_class(unreal.SphereComponent)
    body.set_all_physics_linear_velocity(V(0, 0, 0))
    body.set_all_physics_angular_velocity_in_degrees(V(0, 0, 0))


def holds(k):
    c = srv(k).get_carried_actor()
    return c is not None and c == ball(0, False)


def seen_ball(k_world, k_who):
    """How low the drawn ball is in the world of the other one"""
    b = ball(k_world, False)
    m = b.get_component_by_class(unreal.StaticMeshComponent)
    z = m.get_world_location().z - RING.z
    S["low"] = min(S.get("low", 999), z)
    S["high"] = max(S.get("high", -999), z)
    return False


def release():
    S["end"] = sports(1).get_shown_end()
    S["miss"] = 9999
    T.log("the bar ends at %s" % S["end"])
    left(1, False)


def stays_full():
    """G-193: the bar is full after 2.4 s and does not go back"""
    now = sports(0).get_shown_end()
    T.check("the full bar stays full", S["full"].length() > 1 and (now - S["full"]).length() < 40, "the line ends at %s, 1.7 s later at %s" % (S["full"], now))


def follows():
    b = ball(0, False)
    if b.get_attach_parent_actor() is None:
        S["miss"] = min(S["miss"], (b.get_actor_location() - S["end"]).length())
    return False


def during(seconds, fn):
    """Every tick for so long"""
    since = []

    def step():
        since or since.append(time.time())
        fn()
        return time.time() - since[0] >= seconds
    return ("until", seconds + 5, step, "watched")


def beside(name, k_world, k_who):
    p = T.pawn(k_who).get_actor_location()
    f, r = T.pawn(k_who).get_actor_forward_vector(), T.pawn(k_who).get_actor_right_vector()
    T.capture(k_world, p + f * 230 + r * 150 + V(0, 0, 30), p + V(0, 0, -10), name)


STEPS = [
    (1.0, pitch),
    (0.2, lambda: kickoff(0, 900)), (0.8, lambda: look(0, srv(1).get_actor_location())), (0.4, lambda: T.log("prompt: %s | mate: %s" % (T.text(0, "Txt_InteractPrompt"), sports(0).get_shown_mate()))),
    (0.1, lambda: T.check("the guest is marked as the one to pass to", sports(0).get_shown_mate() != "")), (0.1, lambda: T.shot(0, "mate")),
    (0.3, lambda: right(0)), ("until", 4, lambda: near(1) < 130, "the pass comes to the guest"), (0.9, lambda: T.check("and stays with him", near(1) < 220, "%.0f cm" % near(1))),
    (0.2, lambda: kickoff(1, 900)), (0.8, lambda: look(1, T.pawn(0).get_actor_location())), (0.5, lambda: L.call_later(sports(1), "Server_Pass %s true" % T.pawn(0).get_path_name(), 0.0)),
    ("until", 4, lambda: near(0) < 150, "the guest's high pass comes to the host"),
    (0.2, lambda: kickoff(0, -400)), (0.8, lambda: look(0, S["pitch"] + S["way"] * 900)), (0.3, lambda: left(0, True)), (0.45, lambda: T.shot(0, "football_line")), (0.05, lambda: left(0, False)),
    (0.8, lambda: T.check("the shot", went() > 700, "%.0f cm" % went())),
    # basketball
    (0.1, lambda: lamp(RING + V(0, -500, 0))), (0.1, lambda: to_ball(0)), (0.8, lambda: look(0, ball(0, False).get_actor_location())), (0.4, lambda: L.press_game_key(T.pc(0), "E")),
    ("until", 4, lambda: holds(0), "the host has the ball"), (0.2, lambda: place(0, RING + V(0, -750, 95))), (0.2, lambda: place(1, RING + V(-450, -300, 95))),
    (0.8, lambda: look(0, RING + V(0, 0, 150))), (0.6, lambda: T.log("prompt: %s" % T.text(0, "Txt_InteractPrompt"))), (0.1, lambda: T.shot(0, "in_hands")),
    (0.3, lambda: right(0)), (0.1, lambda: T.shot(0, "bounce_1")), during(0.12, lambda: seen_ball(1, 0)), (0.02, lambda: T.shot(0, "bounce_2")), during(0.12, lambda: seen_ball(1, 0)),
    (0.02, lambda: T.shot(0, "bounce_3")), during(0.5, lambda: seen_ball(1, 0)),
    (0.1, lambda: T.check("the guest sees the ball go down and up", S["low"] < 45 and S["high"] > 75, "%.0f .. %.0f" % (S["low"], S["high"]))), (0.1, lambda: T.check("it stays his", holds(0))),
    (0.2, lambda: right(0)), (0.05, lambda: beside("other_1", 1, 0)), (0.12, lambda: beside("other_2", 1, 0)), (0.12, lambda: beside("other_3", 1, 0)),
    (0.8, lambda: look(0, RING + V(0, 0, 420))), (0.3, lambda: left(0, True)), (1.4, lambda: T.shot(0, "line")), (0.5, lambda: T.shot(0, "line_2")),
    (0.9, lambda: S.update(full=sports(0).get_shown_end())), (1.7, stays_full), (0.1, lambda: T.shot(0, "line_full")),
    (0.1, lambda: left(0, False)), (2.0, back_to_court), (0.1, back_to_court), (0.6, lambda: to_ball(0)), (0.8, lambda: look(0, ball(0, False).get_actor_location())), (0.4, lambda: L.press_game_key(T.pc(0), "E")),
    ("until", 4, lambda: holds(0), "the host has it again"), (0.2, lambda: place(0, RING + V(0, -750, 95))), (0.2, lambda: place(1, RING + V(0, -200, 95))), (0.8, lambda: look(0, srv(1).get_actor_location())),
    (0.5, lambda: T.shot(0, "hand_pass")), (0.3, lambda: L.press_game_key(T.pc(0), "E")), ("until", 3, lambda: holds(1), "the guest catches the pass"),
    (0.8, lambda: look(1, RING + V(350, -900, 260))), (0.4, lambda: left(1, True)), (1.2, lambda: T.shot(1, "line_guest")), (0.2, release), during(2.5, follows),
    (0.1, lambda: T.check("the guest's throw comes where the bar ended", S["miss"] < 45, "%.0f cm beside it" % S["miss"])),
]
T.run("g188_ball", STEPS, tools=False)

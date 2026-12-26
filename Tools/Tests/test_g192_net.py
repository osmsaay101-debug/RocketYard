# G-192 - The goal's net: hard shots at the middle, the corner, low down, the side and from outside, a body that leans on it, and that it comes to rest. Host and guest.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g192_net.py
import os, sys, time, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L = unreal.Vector, unreal.RYTestLibrary
FOOT = unreal.SportsBallType.FOOTBALL
S = {}


def ball(k):
    return min((b for b in T.actors(k, unreal.SportsBall) if b.get_editor_property("ball_type") == FOOT), key=lambda b: (b.get_actor_location() - S["goal"].translation).length())


def net(k):
    of = [n for b in T.actors(k, unreal.FootballScoreboard) for n in b.get_components_by_class(unreal.GoalNetComponent)]
    return of and min(of, key=lambda n: (n.get_world_location() - S["goal"].translation).length())


def state():
    return str(T.actors(0, unreal.FootballScoreboard)[0].debug_state())


def world(x, y, z):
    """x along the bar, y before the goal, in its own axes"""
    return S["goal"].transform_location(V(x, y, z))


def find():
    S["goal"] = [a for a in T.actors(0, unreal.StaticMeshActor) if a.actor_has_tag("RY_Goal")][0].get_actor_transform()
    for d in ((-250, 350, 420), (250, 200, 380)):
        a = L.spawn_actor_for_test(T.pawn(0), unreal.PointLight, world(*d), unreal.Rotator(0, 0, 0))
        c = a.point_light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("use_inverse_squared_falloff", False)
        c.set_attenuation_radius(2000)
        c.set_intensity(12)
    host = T.pawn(0)
    guest = [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]
    S["guest"] = guest
    L.move_later(host, world(500, 500, 100), 0.0)
    L.move_later(guest, world(-500, 500, 100), 0.0)
    L.move_later(T.pawn(1), world(-500, 500, 100), 0.0)


def shoot(start, to, speed):
    a, b = world(*start), world(*to)
    L.move_later(ball(0), a, 0.0)
    way = b - a
    body = ball(0).get_component_by_class(unreal.SphereComponent)
    body.set_all_physics_angular_velocity_in_degrees(V(0, 0, 0))
    body.set_all_physics_linear_velocity(way * (speed / way.length()))
    S.update(deep=0.0, side=0.0, bulge=[0.0, 0.0], sunk=None, seen=0.0)


def follow():
    p = S["goal"].inverse_transform_location(ball(0).get_actor_location())
    q = S["goal"].inverse_transform_location(ball(1).get_actor_location())
    if abs(p.x) < 400 and p.y > -400:
        S["deep"], S["side"], S["seen"] = max(S["deep"], -p.y), max(S["side"], abs(p.x)), max(S["seen"], -q.y)
    for k in (0, 1):
        S["bulge"][k] = max(S["bulge"][k], net(k).get_bulge())
    S["at"] = p
    return False


def during(seconds, fn):
    since = []

    def step():
        since or since.append(time.time())
        fn()
        return time.time() - since[0] >= seconds
    return ("until", seconds + 5, step, "watched")


def told(name, ok):
    T.check(name, ok(), "ball at most %.0f back (guest saw %.0f), %.0f aside, now %s; net %.0f / guest %.0f cm" % (S["deep"], S["seen"], S["side"], [round(v) for v in S["at"].to_tuple()], *S["bulge"]))


def picture(name, side=False):
    T.capture(1, world(*((430, 130, 150) if side else (-190, 330, 165))), world(0, -60, 100), name)


def shot(name, start, to, speed, ok, wait=1.4):
    out = [(0.1, lambda: shoot(start, to, speed))]
    for i in range(3):
        out += [during(0.10 if i else 0.14, follow), (0.0, lambda i=i: picture("%s_%d" % (name, i)))]
    return out + [during(wait, follow), (0.0, lambda: told(name, ok))]


inside = lambda: S["deep"] < 150 and abs(S["at"].x) < 185 and -150 < S["at"].y
STEPS = [(1.0, find), ("until", 20, lambda: bool(net(0) and net(1)), "both have the goals"), (2.0, lambda: T.check("both have a net that rests", net(0).is_resting() and net(1).is_resting()))]
STEPS += [(0.0, lambda: S.update(state=state()))]
STEPS += shot("middle", (0, 400, 60), (30, -90, 120), 2300, lambda: inside() and min(S["bulge"]) > 15)
STEPS += [(0.0, lambda: T.check("it counts as a goal", state() != S["state"], "%s -> %s" % (S["state"], state())))]
STEPS += [(3.0, lambda: None)] + shot("corner", (0, 400, 60), (140, -60, 190), 2300, inside)
STEPS += [(3.0, lambda: None)] + shot("low", (100, 400, 30), (-60, -90, 25), 2300, inside)
STEPS += [(3.0, lambda: None)] + shot("soft", (0, 300, 40), (0, -90, 70), 900, inside)
STEPS += [(3.0, lambda: None)] + shot("side", (-250, 200, 60), (170, -50, 90), 2000, lambda: inside() and S["at"].x > -170)
STEPS += [(3.0, lambda: None), (0.1, lambda: unreal.GameplayStatics.set_global_time_dilation(T.world(0), 0.08)), (0.1, lambda: shoot((0, 150, 100), (40, -90, 125), 2300))]
for i in range(16):
    STEPS += [during(0.12, follow), (0.0, lambda i=i: T.capture(1, world(-125, 170, 160), world(20, -80, 115), "slow_%02d" % i))]
STEPS += [(0.1, lambda: unreal.GameplayStatics.set_global_time_dilation(T.world(0), 1.0))]
STEPS += [(3.0, lambda: None)] + shot("outside", (-420, -50, 100), (0, -50, 100), 2000, lambda: S["at"].x < -170)
STEPS += [(0.1, lambda: shoot((600, 700, 30), (600, 720, 30), 1)), (0.1, lambda: L.move_later(T.pawn(0), world(0, -60, 100), 0.0)), (0.4, lambda: None),
          during(1.0, lambda: (T.pawn(0).add_movement_input(world(0, -100, 0) - world(0, 0, 0), 1.0), follow())), (0.0, lambda: T.log("a body leans on it: %.0f / %.0f cm" % tuple(net(k).get_bulge() for k in (0, 1)))),
          (0.0, lambda: T.check("a body pushes it out", net(0).get_bulge() > 3)), (0.0, lambda: picture("body", True)), (0.1, lambda: L.move_later(T.pawn(0), world(500, 500, 100), 0.0)),
          ("until", 14, lambda: net(0).is_resting() and net(1).is_resting(), "it comes to rest again")]
T.run("g192_net", STEPS, tools=False)

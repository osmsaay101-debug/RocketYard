# F5-10 - Pulling the X-ray fuse costs the saboteur suspicion; more with a guard nearby, more again if one sees it.
# The client's prisoner (its server copy) pulls the fuse three times: guards far away, a guard near but facing away,
# a guard right in front looking at it. The server adds the suspicion; the client sees its own bar go up.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector


def srv_copy():
    host = T.pawn(0)
    return [p for p in T.actors(0, unreal.CH_Prisoner) if p != host][0]


def fuse():
    return T.actors(0, unreal.XRayFuseBox)[0]


def guards():
    return T.actors(0, unreal.AI_GuardPatrol)


def pull(case, guard_at=None, guard_faces=None):
    fb = fuse()
    p = srv_copy()
    fwd = fb.get_actor_forward_vector()
    spot = fb.get_actor_location() + fwd * 160 + V(0, 0, 40)
    p.set_actor_location(spot, False, True)
    far = fb.get_actor_location() + V(60000, 60000, 0)
    for i, g in enumerate(guards()):
        g.set_actor_location(far + V(i * 500, 0, 0), False, True)
    if guard_at is not None:
        g = guards()[0]
        g.set_actor_location_and_rotation(spot + guard_at, unreal.Rotator(0, 0, guard_faces), False, True)
    fb.set_editor_property("is_sabotaged", False)
    fb.set_cooldown_remaining(0.0)
    fb.set_editor_property("pulls_per_day", 0)  # G-143: the padlock would stop the third pull
    st = p.get_stash_component()
    st.reset_suspicion()
    fb.interact(p.get_controller())
    S[case] = st.get_editor_property("suspicion_level")
    T.log("%s: +%.1f" % (case, S[case]))


def check_client(case, expect):
    def f():
        v = T.pawn(1).get_stash_component().get_editor_property("suspicion_level")
        T.check("client sees its own suspicion after '%s' (%.1f)" % (case, v), abs(v - expect) < 2.5)
    return f


def s_alone():
    T.check("a fuse box and guards are on the map", len(T.actors(0, unreal.XRayFuseBox)) > 0 and len(guards()) > 0)
    pull("alone")
    T.check("no guard near: sabotage costs the base suspicion (+%.0f)" % S["alone"], abs(S["alone"] - 12) < 0.5)
    T.check("the X-ray went down", fuse().get_editor_property("is_sabotaged"))


def s_near():
    fb = fuse()
    side = unreal.MathLibrary.get_right_vector(fb.get_actor_rotation())
    off = side * 1500
    away = unreal.MathLibrary.find_look_at_rotation(V(0, 0, 0), off).yaw  # facing further away from the prisoner
    pull("near", off, away)
    T.check("guard 15 m away, facing away: costs more (+%.0f)" % S["near"], abs(S["near"] - 27) < 0.5)


def s_seen():
    fb = fuse()
    fwd = fb.get_actor_forward_vector()
    off = fwd * 450 + V(0, 0, 50)
    look = unreal.MathLibrary.find_look_at_rotation(off, V(0, 0, 0)).yaw  # facing the prisoner
    pull("seen", off, look)
    T.check("guard right in front, watching: costs the most (+%.0f)" % S["seen"], abs(S["seen"] - 42) < 0.5)
    T.check("order: alone < near < seen", S["alone"] < S["near"] < S["seen"])


steps = [(3.0, s_alone), (1.0, check_client("alone", 12)), (0.2, s_near), (1.0, check_client("near", 27)),
         (0.2, s_seen), (1.0, check_client("seen", 42))]
T.run("f5_10_sabotage_suspicion", steps)

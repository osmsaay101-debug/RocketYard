# G-130 - Guard perception overhaul: 2-tier sight cone (55 deg / 1400 cm + 75 deg / 550 cm peripheral),
# 2-point LoS (head + chest), sprint hearing (<=750 cm), close proximity (<=220 cm, standing),
# distance-scaled night spotting, and night dorm pier safe zone.
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
R = unreal.Rotator
S = {}


def surface_guard():
    for g in T.actors(0, unreal.AI_GuardPatrol):
        if g.get_actor_location().z > 0.0:
            return g
    return list(T.actors(0, unreal.AI_GuardPatrol))[0]


def isolate_guards(center, keep):
    for i, g in enumerate(T.actors(0, unreal.AI_GuardPatrol)):
        if g == keep or g.get_actor_location().z < -50.0:
            continue
        g.set_actor_location(center + V(4500.0 + i * 300.0, 4500.0, 0.0), False, True)


def set_night():
    gm = T.gm()
    if gm:
        for _ in range(4):
            if T.gs(0).get_editor_property("current_phase") == unreal.DayPhase.NIGHT:
                break
            gm.advance_phase()


def s_setup():
    h = T.pawn(0)
    g = surface_guard()
    S["h"] = h
    S["g"] = g
    S["base"] = g.get_actor_location()
    isolate_guards(S["base"], g)
    h.get_stash_component().set_editor_property("suspicion_level", 0.0)


def s_check_sight_cones():
    h = S["h"]
    g = S["g"]
    g.set_actor_rotation(R(roll=0.0, pitch=0.0, yaw=0.0), True)
    g_loc = g.get_actor_location()

    # 1) Peripheral sight: 65 degrees off-axis at 400 cm -> MUST see!
    ang = math.radians(65.0)
    h.set_actor_location(g_loc + V(math.cos(ang) * 400.0, math.sin(ang) * 400.0, 0.0), False, True)
    can_periph = bool(g.can_see_prisoner(h))
    T.check("peripheral sight (65 deg, 400 cm) sees prisoner", can_periph, "got=%s" % can_periph)

    # 2) Stationary behind guard (450 cm directly behind) -> MUST NOT see!
    h.set_actor_location(g_loc + V(-450.0, 0.0, 0.0), False, True)
    can_behind = bool(g.can_see_prisoner(h))
    T.check("stationary behind guard (450 cm) is unseen", not can_behind, "got=%s" % can_behind)


def s_proximity_night():
    set_night()
    h = S["h"]
    g = S["g"]
    h.get_stash_component().set_editor_property("suspicion_level", 0.0)
    g.set_actor_rotation(R(roll=0.0, pitch=0.0, yaw=0.0), True)
    g_loc = g.get_actor_location()
    # Standing 160 cm directly behind guard at night -> close proximity sense should react & add suspicion!
    h.set_actor_location(g_loc + V(-160.0, 0.0, 0.0), False, True)
    S["prox_susp_before"] = float(h.get_stash_component().get_editor_property("suspicion_level"))


def s_proximity_check():
    h = S["h"]
    susp = float(h.get_stash_component().get_editor_property("suspicion_level"))
    T.check("close proximity behind guard at night raises suspicion",
            susp > S["prox_susp_before"] + 1.0,
            "before=%.1f after=%.1f" % (S["prox_susp_before"], susp))


def s_point_blank_night():
    h = S["h"]
    g = S["g"]
    h.get_stash_component().set_editor_property("suspicion_level", 0.0)
    g.set_actor_rotation(R(roll=0.0, pitch=0.0, yaw=0.0), True)
    g_loc = g.get_actor_location()
    # Point-blank 350 cm right in front at night -> should alert within ~1.4s!
    h.set_actor_location(g_loc + V(350.0, 0.0, 0.0), False, True)


def s_point_blank_check():
    h = S["h"]
    g = S["g"]
    susp = float(h.get_stash_component().get_editor_property("suspicion_level"))
    alerted = bool(g.get_editor_property("is_alerted"))
    T.check("point-blank night sight triggers fast chase/suspicion",
            alerted or susp >= 50.0,
            "susp=%.1f alerted=%s" % (susp, alerted))


def s_safe_pier():
    h = S["h"]
    g = S["g"]
    pier_loc = V(17000.0, -14900.0, 260.0)
    h.get_stash_component().set_editor_property("suspicion_level", 0.0)
    h.set_actor_location(pier_loc, False, True)
    g.set_actor_location(pier_loc + V(-180.0, 0.0, 0.0), False, True)
    g.set_actor_rotation(R(roll=0.0, pitch=0.0, yaw=0.0), True)


def s_safe_pier_check():
    h = S["h"]
    susp = float(h.get_stash_component().get_editor_property("suspicion_level"))
    T.check("night dorm pier remains safe zone even at close proximity",
            susp == 0.0,
            "susp=%.1f" % susp)


T.run("g130_guard_perception", [
    (2.0, s_setup),
    (0.5, s_check_sight_cones),
    (0.5, s_proximity_night),
    (1.2, s_proximity_check),
    (0.5, s_point_blank_night),
    (1.3, s_point_blank_check),
    (0.6, s_safe_pier),
    (2.0, s_safe_pier_check),
])

# Rocket Yard - G-15: prison activities in first person. 2 player PIE (listen server + 1 client).
# (The grill is a 2D task screen since G-22: test_g22_cooking.py.)
# Dice:
# - At night the client opens the table's 2D task screen (G-22) and its bot bets $25: four 3D dice tumble onto the
#   table on both machines and come to rest showing exactly the faces the server rolled (read from each die's real rotation, not from the server's numbers).
# Arm wrestling:
# - G-17: the host and the client take the two sides of the platform ([E]): tactile sessions, the two forearms and
#   clasped fists appear on the table on both machines. The host pushes in waves (surges); the client: LMB pushes, RMB
#   braces through the host's surges (both machines see the brace), a press right after a braced surge is a
#   counter-move. The arms lean with the server's balance on both machines. (No Iri Kemal: a match is two players.)
# - [E]/Esc gets up mid-fight: the session ends, the stake is lost, the arms leave the table.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}
FACE_AXES = [(1, V(0, 0, 1)), (2, V(1, 0, 0)), (3, V(0, 1, 0)), (4, V(0, -1, 0)), (5, V(-1, 0, 0)), (6, V(0, 0, -1))]


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def first(k, cls):
    found = T.actors(k, cls)
    return found[0] if found else None


def dealer(k):
    return first(k, unreal.DiceDealer)


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def station(k):
    t = tactile(k)
    return t.get_active_station() if t else None


def stand_at(k, actor, offset):
    p = spawn(k)
    at = actor.get_actor_location() + offset
    p.set_actor_location(at, False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 64), actor.get_actor_location() + V(0, 0, 90))
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def look_at(k, target, back=70.0, up=45.0):
    """Puts host k's camera close to target for a readable screenshot (the pawn steps back, looks down at it)."""
    p = spawn(k)
    d = p.get_actor_location() - target
    d.z = 0.0
    d = d / max(d.length(), 1.0)
    at = target + d * back + V(0, 0, up - 64.0)
    p.set_actor_location(at, False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 64), target)
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def s_start():
    T.check("the dice table is in the map on both machines", dealer(0) is not None and dealer(1) is not None)


# ------------------------------------------------------------------ dice

def s_night():
    T.gm().advance_phase()


def s_night2():
    T.gm().advance_phase()


def s_dice():
    spawn(1).get_stash_component().add_personal_coins(100)
    stand_at(1, dealer(0), V(120, 80, 100))
    stand_at(0, dealer(0), V(120, -160, 100))
    S["rolls"] = [dealer(k).get_editor_property("local_rolls_shown") for k in (0, 1)]
    S["roll_id"] = dealer(0).get_editor_property("last_roll").get_editor_property("roll_id")
    later(dealer(0), "Interact %s" % spc(1).get_path_name(), 0.3)


def s_roll():
    screen = tactile(1).get_task_screen()
    T.check("[E] at the dice table opens the 2D screen on the client", screen is not None and station(1) == dealer(1))
    if screen:
        screen.debug_set_bot(True)  # bets $25 and throws


def rolled():
    return dealer(0).get_editor_property("last_roll").get_editor_property("roll_id") > S["roll_id"]


def s_dice_leave():
    tactile(1).local_request_end()


def up_face(comp):
    t = comp.get_world_transform()
    up = unreal.MathLibrary.inverse_transform_direction(t, V(0, 0, 1))
    up = up / max(up.length(), 1e-4)
    return max(FACE_AXES, key=lambda f: up.dot(f[1]))[0]


def dice_meshes(k):
    out = {}
    for c in dealer(k).get_components_by_class(unreal.StaticMeshComponent):
        n = c.get_name()
        if n.startswith("Die") and not n.startswith("DiePips") and n[3:].isdigit():
            out[int(n[3:])] = c
    return [out[i] for i in sorted(out)]


def c_dice_landed():
    roll = dealer(0).get_editor_property("last_roll")
    faces = list(roll.get_editor_property("faces"))
    T.log("server rolled %s" % faces)
    T.check("the bet went through: the server rolled 4 dice", len(faces) == 4 and all(1 <= f <= 6 for f in faces))
    for k, who in ((0, "host"), (1, "client")):
        T.check("%s: the roll was shown" % who, dealer(k).get_editor_property("local_rolls_shown") > S["rolls"][k])
        dice = dice_meshes(k)
        shown = [up_face(d) for d in dice]
        T.check("%s: four dice on the table, visible" % who, len(dice) == 4 and all(d.is_visible() for d in dice),
                "%d dice" % len(dice))
        T.check("%s: the dice rest showing the server's faces (from their real rotation)" % who, shown == faces,
                "shown %s, rolled %s" % (shown, faces))
        z = [d.get_world_location().z for d in dice]
        T.check("%s: the dice rest on the table top (level)" % who, len(z) == 4 and max(z) - min(z) < 2.0, "%s" % z)


# ------------------------------------------------------------------ arm wrestling

def table(k):
    return min(T.actors(k, unreal.ArmWrestleTable), key=lambda a: (a.get_actor_location() - T.actors(0, unreal.ArmWrestleTable)[0].get_actor_location()).length())


def arm_parts(k):
    return [c for c in table(k).get_components_by_class(unreal.StaticMeshComponent) if c.get_name().startswith("ArmPart")]


def arms_shown(k):
    parts = arm_parts(k)
    return len(parts) == 5 and all(c.is_visible() for c in parts)


def s_arm():
    # G-17: two players, one on each side: the host off the -X end (side A), the client off the +X end (side B)
    t = table(0)
    fwd = t.get_actor_forward_vector()
    spawn(0).set_actor_location(t.get_actor_location() - fwd * 190 + V(0, 0, 100), False, True)
    spawn(1).set_actor_location(t.get_actor_location() + fwd * 190 + V(0, 0, 100), False, True)
    for k in (0, 1):
        spawn(k).get_stash_component().add_personal_coins(200)
    S["arm"] = {"brace_host": False, "brace_client": False, "tilt_ok": [0, 0], "tilt_n": [0, 0], "braced": False, "presses": 0, "tick": 0}
    later(t, "Interact %s" % spc(0).get_path_name(), 0.1)
    later(t, "Interact %s" % spc(1).get_path_name(), 0.3)


def c_arm_seated():
    T.check("[E] at the table: the client is in the arm wrestle session", station(1) == table(1))
    T.check("[E] at the table: the host is in the arm wrestle session", station(0) == table(0))
    T.check("both sides taken: the match is on", table(0).is_fight_on() and table(1).is_fight_on())
    T.check("the arms are on the table on both machines", arms_shown(0) and arms_shown(1))
    S["coins"] = spawn(1).get_stash_component().get_editor_property("personal_black_market_coins")


def arm_tick():
    t0 = table(0)
    a = S["arm"]
    a["tick"] += 1
    # the host pushes in waves: 10 ticks (1.5 s) of steady presses, then 8 ticks of rest
    if a["tick"] % 18 < 10 and t0.is_fight_on():
        later(tactile(0), "Debug_LocalInput 0", 0.0)
        later(tactile(0), "Debug_LocalInput 1", 0.05)
    tc = tactile(1)
    surging = t0.is_surging(spawn(0))
    if surging and not a["braced"]:
        later(tc, "Debug_LocalInput 2", 0.0)
        a["braced"] = True
    elif not surging and a["braced"]:
        later(tc, "Debug_LocalInput 3", 0.0)
        later(tc, "Debug_LocalInput 0", 0.05)
        later(tc, "Debug_LocalInput 1", 0.09)
        a["braced"] = False
    elif not surging:
        later(tc, "Debug_LocalInput 0", 0.0)
        later(tc, "Debug_LocalInput 1", 0.05)
        a["presses"] += 1
    if table(0).is_bracing(spawn(1)):
        a["brace_host"] = True
    if table(1).is_bracing(T.pawn(1)):
        a["brace_client"] = True
    for k in (0, 1):
        side_a = table(k).get_side_prisoner(0)
        if side_a is None:
            continue
        bal = table(k).get_balance_for(side_a)  # + = side A winning, as the drawn tilt
        tilt = table(k).get_editor_property("local_arm_tilt")
        if abs(bal) > 0.15:
            a["tilt_n"][k] += 1
            a["tilt_ok"][k] += 1 if (tilt > 0) == (bal > 0) else 0


def c_arm_fight():
    a = S["arm"]
    T.log("arm: %s, client counters seen %d" % (a, table(1).get_editor_property("local_counters_seen")))
    T.check("the client braced through the host's surge (server saw it)", a["brace_host"])
    T.check("the client sees its own brace (replicated)", a["brace_client"])
    T.check("a press right after a braced surge was a counter-move (seen on the client)",
            table(1).get_editor_property("local_counters_seen") >= 1)
    for k, who in ((0, "host"), (1, "client")):
        n, ok = a["tilt_n"][k], a["tilt_ok"][k]
        T.check("%s: the arms lean with the server's balance" % who, n == 0 or ok >= 0.8 * n, "%d/%d" % (ok, n))
    T.shot(0, "arm_wrestle_host_sees")
    S["still_fighting"] = station(1) == table(1)
    later(tactile(1), "Debug_LocalInput 4", 0.0)  # get up


def c_arm_up():
    T.check("getting up ends the session", station(1) is None)
    T.check("the arms left the table on both machines", not arms_shown(0) and not arms_shown(1))
    lost = S["coins"] - spawn(1).get_stash_component().get_editor_property("personal_black_market_coins")
    if S["still_fighting"]:
        T.check("getting up mid-fight loses the stake (no refund)", lost == 0, "coins change %d after the bet" % -lost)
    else:
        T.log("the fight was already over before getting up (coins change %d)" % -lost)


ARM_TICKS = [(0.15, arm_tick)] * 60

steps = [
    (3.0, s_start),
    (0.5, s_night), (1.0, s_night2), (1.0, s_dice), (1.0, s_roll),
    ("until", 10.0, rolled, "the client's throw reached the server"), (1.8, c_dice_landed), (0.0, s_dice_leave), (0.0, lambda: look_at(0, sum((d.get_world_location() for d in dice_meshes(0)), V(0, 0, 0)) / 4.0, 55.0, 40.0)),
    (0.3, lambda: T.shot(0, "dice_landed_host")),
    (0.5, s_arm), (1.0, c_arm_seated), (0.3, lambda: None),
] + ARM_TICKS + [
    (0.1, c_arm_fight), (1.0, c_arm_up),
]
T.run("g15_prison_tactile", steps)

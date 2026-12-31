# Rocket Yard - G-354: the runaway drill in the mine. 2 player PIE (listen server + 1 client).
#   1) The bays: stones, the drill in the first one, the same on both machines.
#   2) The host takes the drill to the stone, starts it with three pulls and fights it with the mouse; the client comes to the other handle.
#   3) It tears itself loose, runs, keeps off the track, stays in the open, shoves; it is caught with [E].
#   4) The client fights alone and wins: the stone is in two on both machines, stone and finds lie before it.
# Run: Tools/Tests/run_pie_test.sh Tools/Tests/test_g354_rock_drill.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

L, V, M = unreal.RYTestLibrary, unreal.Vector, unreal.MathLibrary
S = {"track": 1e9, "way": 0.0, "last": None, "crack": 0.0}


def srv(k):
    """Player k's prisoner on the server"""
    return unreal.GameplayStatics.get_player_controller(T.world(0), k).get_controlled_pawn()


def drill(k=0):
    a = [d for d in T.actors(k, unreal.RockDrill) if unreal.SystemLibrary.is_valid(d)]
    return a[0] if a else None


def stones(k=0):
    return sorted((s for s in T.actors(k, unreal.HardStone) if unreal.SystemLibrary.is_valid(s)), key=lambda s: s.get_actor_location().x)


def mode(k=0):
    return T.ename(drill(k).get_mode()).upper()


def put_before(k, s, far=235.0, side=0.0):
    p, f, r = s.get_actor_location(), s.get_actor_forward_vector(), s.get_actor_right_vector()
    me = srv(k)
    at = p + f * far + r * side + V(0, 0, 105)
    me.set_actor_location(at, False, True)
    turn = M.find_look_at_rotation(at + V(0, 0, 60), p + V(0, 0, 70))
    me.get_controller().set_control_rotation(turn)
    T.pawn(k).get_controller().set_control_rotation(turn)


def s_setup():
    for k in (0, 1):
        T.pawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)
    T.check("two hard stones for two prisoners", len(stones()) == 2, len(stones()))
    T.check("one drill", drill() is not None and len(T.actors(0, unreal.RockDrill)) == 1)
    S["stone"] = stones()[0]
    put_before(0, S["stone"], 330, 60)
    put_before(1, S["stone"], 330, -90)


def c_client():
    T.check("the client has the stones and the drill", len(stones(1)) == 2 and drill(1) is not None, "%d, %s" % (len(stones(1)), drill(1)))
    d = (drill(1).get_actor_location() - drill(0).get_actor_location()).length()
    T.check("... the drill at the same place", d < 5, "%.1f cm" % d)
    p, f, r = S["stone"].get_actor_location(), S["stone"].get_actor_forward_vector(), S["stone"].get_actor_right_vector()
    T.capture(0, p + f * 420 + r * 60 + V(0, 0, 175), p + V(0, 0, 75), "bay_host")
    T.capture(1, p + f * 330 - r * 170 + V(0, 0, 165), p + f * 60 + V(0, 0, 45), "bay_client")
    T.shot(0, "bay_own_view")


def take(k):
    d = drill()
    p = d.get_actor_location()
    me = srv(k)
    f = S["stone"].get_actor_forward_vector()
    at = p + f * 105 + V(0, 0, 70)
    me.set_actor_location(at, False, True)
    turn = M.find_look_at_rotation(at + V(0, 0, 60), p)
    me.get_controller().set_control_rotation(turn)
    T.pawn(k).get_controller().set_control_rotation(turn)


def key_e(k):
    L.press_use_key(T.pawn(k).get_interaction_component())


def carried(k):
    a = drill().get_attach_parent_actor()
    return a == srv(k)


def click(k, code, later=0.0):
    # not called from here directly: the script would run the client's RPC on the client itself
    L.call_later(T.pawn(k).get_tactile_component(), "Debug_LocalInput %d" % code, later)


def fight(k, good=True):
    """The hands: the mouse pushes back, the gas goes off while it is angry"""
    d, me = drill(k), T.pawn(k)
    if not mode().endswith("SET") or not d.is_motor_on():
        return
    slip, angry = d.get_slip(), d.get_phase() != 0
    if good:
        d.debug_look(me, max(-1.2, min(1.2, -slip * 0.9)))
    want = not angry if good else True
    if want != S.get("gas%d" % k, False):
        S["gas%d" % k] = want
        click(k, 0 if want else 1)
    S["crack"] = max(S["crack"], S["stone"].get_crack())


def fight_deep():
    """G-360: the host drills on alone; how the bit goes in, from his own eyes and from beside"""
    fight(0)
    d, s = drill(), S["stone"]
    part = int(s.get_crack() * 10)
    if part in (0, 2, 5) and part != S.get("part") and abs(d.get_slip()) < 0.3 and d.get_phase() == 0:
        S["part"] = part
        p, f, r = s.get_actor_location(), s.get_actor_forward_vector(), s.get_actor_right_vector()
        T.shot(0, "deep%d_own_view" % part)
        T.capture(0, p + f * 125 + r * 205 + V(0, 0, 115), p + f * 95 + V(0, 0, 80), "deep%d_beside" % part)
        S.setdefault("stood", []).append((srv(0).get_actor_location() - p).dot(f))
    return S.get("part") == 5


def pull(k):
    click(k, 0)
    click(k, 1, 0.1)


def watch_run():
    d = drill()
    p = d.get_actor_location()
    if S["last"]:
        S["way"] += (V(p.x, p.y, 0) - V(S["last"].x, S["last"].y, 0)).length()
    S["last"] = p
    S["track"] = min(S["track"], d.debug_track_distance())


def running(seconds):
    S.setdefault("t0", unreal.GameplayStatics.get_time_seconds(T.world(0)))
    watch_run()
    return unreal.GameplayStatics.get_time_seconds(T.world(0)) - S["t0"] > seconds


def c_run():
    d = (drill(1).get_actor_location() - drill(0).get_actor_location()).length()
    T.check("it runs", mode().endswith("WILD") and S["way"] > 600, "%s, %.0f cm" % (mode(), S["way"]))
    T.check("the client sees it run too", mode(1).endswith("WILD") and d < 120, "%.0f cm apart" % d)
    T.check("never near the rails", S["track"] > 95, "%.0f cm at the nearest" % S["track"])
    p = drill().get_actor_location()
    for k in (0, 1):
        q = T.pawn(k).get_actor_location()
        T.log("prisoner %d is %.0f cm away" % (k, (q - p).length()))
    f = drill().get_actor_forward_vector()
    T.capture(0, p - f * 190 + V(0, 0, 95), p, "runs_host")


def near_it(k):
    d = drill()
    v = d.get_actor_forward_vector()
    me = srv(k)
    at = d.get_actor_location() - v * 150 + V(0, 0, 75)
    me.set_actor_location(at, False, True)
    turn = M.find_look_at_rotation(at + V(0, 0, 60), d.get_actor_location())
    me.get_controller().set_control_rotation(turn)
    T.pawn(k).get_controller().set_control_rotation(turn)


def catch():
    if carried(0):
        return True
    near_it(0)
    key_e(0)
    return False


def set_by(k):
    S["stone"] = stones()[1]
    put_before(k, S["stone"], 200)


def working_pics(tag, side=150):
    p, f, r = S["stone"].get_actor_location(), S["stone"].get_actor_forward_vector(), S["stone"].get_actor_right_vector()
    T.capture(1 if tag.startswith("two") else 0, p + f * 230 + r * side + V(0, 0, 150), p + f * 120 + V(0, 0, 80), tag + "_beside")


def c_two():
    T.check("both are at the handles, on both machines", all(drill(k).get_crew(0) and drill(k).get_crew(1) for k in (0, 1)))
    working_pics("two")
    T.shot(0, "two_own_view")


def won():
    fight(1)
    return S["stone"].is_split()


def c_won():
    s = next((x for x in stones(1) if (x.get_actor_location() - S["stone"].get_actor_location()).length() < 30), None)
    T.check("it is in two on the client too", s is not None and s.is_split())
    T.check("nobody is at the drill any more", mode().endswith("IDLE") and not drill().get_crew(0) and not drill().get_crew(1), mode())
    p, f = S["stone"].get_actor_location(), S["stone"].get_actor_forward_vector()
    loot = [o for o in T.actors(0, unreal.CaveOddity) if not isinstance(o, unreal.RockDrill) and (o.get_actor_location() - p).length() < 420]
    T.check("stone and finds lie before it", len(loot) >= 4, len(loot))
    T.capture(0, p + f * 330 + V(0, 0, 170), p + f * 40 + V(0, 0, 50), "split_host")
    T.capture(1, p + f * 330 + V(0, 0, 170), p + f * 40 + V(0, 0, 50), "split_client")


def release_all():
    for k in (0, 1):
        S["gas%d" % k] = False


steps = [
    (9.0, s_setup), (3.0, c_client),  # the mine is made anew for two when the second one has joined
    (0.3, lambda: take(0)), (0.5, lambda: key_e(0)), (0.8, lambda: T.check("he has it in his hands", carried(0))), (0.1, lambda: T.shot(0, "carried_own_view")),
    (0.2, lambda: put_before(0, S["stone"], 200)), (0.6, lambda: T.shot(0, "before_stone")), (0.1, lambda: drill().debug_set()),
    (0.8, lambda: T.check("it is in the crack", mode().endswith("SET"), mode())), (0.4, lambda: T.shot(0, "set_own_view")),
    (0.6, lambda: pull(0)), (0.2, lambda: T.shot(0, "pull_own_view")), (0.6, lambda: pull(0)), (0.6, lambda: pull(0)),
    (0.4, lambda: T.check("three pulls start it", drill().is_motor_on())),
    ("until", 45, fight_deep, "the crack grows"), (0.05, lambda: T.check("he goes along with the drill", 9 < S["stood"][0] - S["stood"][-1] < 30, S["stood"])), (0.05, lambda: T.shot(0, "works_own_view")), (0.05, lambda: working_pics("one")),
    ("until", 25, lambda: (fight(0), drill().get_phase() == 2)[1], "it rages"), (0.35, lambda: T.shot(0, "rage_own_view")),
    ("until", 6, lambda: (fight(0), drill().get_phase() == 0)[1], "it calms down again"),
    (0.1, lambda: put_before(1, S["stone"], 330, -60)), (0.6, lambda: None), (0.1, lambda: L.call_later(drill(), "Interact %s" % srv(1).get_controller().get_path_name(), 0.0)),
    ("until", 3, lambda: (fight(0), drill(1).get_crew(1) is not None)[1], "the client takes the other handle"),
    ("until", 3, lambda: (fight(0), S.setdefault("n", 0) > 25 or S.update(n=S["n"] + 1))[1], "a moment together"), (0.05, c_two), (0.05, lambda: T.shot(1, "two_client_own_view")),
    (0.1, lambda: S.update(before=S["stone"].get_crack())), (0.1, lambda: fight(0, False)), (0.2, lambda: drill().debug_tear_loose()), (0.1, release_all),
    (0.1, lambda: T.check("half of the crack is lost", abs(S["stone"].get_crack() - S["before"] * 0.5) < 0.05, "%.2f -> %.2f" % (S["before"], S["stone"].get_crack()))),
    (0.1, lambda: T.shot(0, "torn_own_view")), ("until", 9, lambda: running(6), "six seconds of running"), (0.1, c_run),
    (0.1, lambda: near_it(0)), (0.25, lambda: T.shot(0, "runs_own_view")), ("until", 6, catch, "he catches it"), (0.6, lambda: T.check("the motor is off", not drill().is_motor_on() and mode().endswith("IDLE"), mode())),
    (0.2, lambda: key_e(0)), (2.5, lambda: T.log("lies at %s" % drill().get_actor_location())),
    (0.3, lambda: take(1)), (0.6, lambda: key_e(1)), (0.9, lambda: T.check("the client has it", carried(1))),
    (0.2, lambda: set_by(1)), (0.7, lambda: T.shot(1, "client_carries")), (0.1, lambda: drill().debug_set()), ("until", 3, lambda: mode(1).endswith("SET"), "the client is at the stone"),
    (0.6, lambda: pull(1)), (0.6, lambda: pull(1)), (0.6, lambda: pull(1)), (0.5, lambda: T.check("the client started it", drill(0).is_motor_on() and drill(1).is_motor_on())),
    (0.1, lambda: S.update(crack=0.0)), ("until", 75, won, "the client wins alone"), (0.25, lambda: T.shot(1, "splitting_client_view")), (2.0, c_won),
]
T.run("g354_rock_drill", steps)

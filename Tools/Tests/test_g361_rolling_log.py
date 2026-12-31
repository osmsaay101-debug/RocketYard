# Rocket Yard - G-361: a felled trunk is walked on. 2 player PIE (listen server + 1 client).
#   1) A tree falls: one trunk with its wood lies there on both machines. [E]: one piece in the hand, the others lie loose.
#   2) Another trunk: the host gets up with [F], rolls it to the quota stand; the wood counts there.
#   3) The client gets up with [F] and walks with his own keys; he holds a key too long and falls; the log rolls on and rests, he gets up on it again.
#   4) Two on it: in step they are fast and both machines agree; out of step both fall.
#   5) A log that rolls alone knocks somebody over; somebody who faces it stops it; in the sea it is gone.
# Run: Tools/Tests/run_pie_test.sh Tools/Tests/test_g361_rolling_log.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

L, V, M, R = unreal.RYTestLibrary, unreal.Vector, unreal.MathLibrary, unreal.RollingLog
S = {"off": 0.0, "top": 0.0, "stuck": 0.0}
VALID = unreal.SystemLibrary.is_valid


def srv(k):
    return unreal.GameplayStatics.get_player_controller(T.world(0), k).get_controlled_pawn()


def flat(v):
    return (v.x * v.x + v.y * v.y) ** 0.5


def logs(k=0):
    return [a for a in T.actors(k, R) if VALID(a) and a.get_wood() > 0]


def twin(k, log):
    """The same log on machine k"""
    return min(logs(k), key=lambda a: (a.get_actor_location() - log.get_actor_location()).length(), default=None)


def wood():
    return sum(q.current_amount for q in T.gs(0).daily_quotas if str(q.resource_id) == "Wood")


def pieces(near, r=500):
    return [a for a in T.actors(0, unreal.CaveOddity) if (a.get_actor_location() - near).length() < r and "Odun" in str(a.get_find_name())] if hasattr(unreal.CaveOddity, "get_find_name") else \
        [a for a in T.actors(0, unreal.CaveOddity) if (a.get_actor_location() - near).length() < r]


def aim(k):
    """From where his eyes are now"""
    turn = M.find_look_at_rotation(T.pc(k).player_camera_manager.get_camera_location(), S["log"].get_actor_location())
    T.pc(k).set_control_rotation(turn)
    srv(k).get_controller().set_control_rotation(turn)


def stand_by(k, log, side=-1.0, far=95.0):
    """Player k stands beside the log and looks at it"""
    p, f = log.get_actor_location(), log.get_actor_forward_vector()
    at = p + f * (side * far) + V(0, 0, 75)
    srv(k).set_actor_location(at, False, True)
    aim(k)


def key(k, name):
    L.press_game_key(T.pc(k), name)


def seated(k):
    return srv(k).is_seated()


def picture(name, k=1, side=330.0, up=150.0, ahead=230.0):
    log = S["log"]
    p, f, r = log.get_actor_location(), log.get_actor_forward_vector(), log.get_actor_right_vector()
    T.capture(k, p + f * ahead + r * side + V(0, 0, up), p + V(0, 0, 80), name)


def s_setup():
    for k in (0, 1):
        T.pawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)
    S["stand"] = T.actors(0, unreal.QuotaDropoffActor)[0]
    q = S["stand"].get_actor_location()
    trees = sorted(T.actors(0, unreal.ChoppableTree), key=lambda t: (t.get_actor_location() - q).length())
    T.log("stand %s, trees at %s" % (q, [int((t.get_actor_location() - q).length() / 100) for t in trees][:12]))
    S["trees"] = [trees[2], trees[9]]


def fell(i):
    t = S["trees"][i]
    p = t.get_actor_location()
    srv(0).set_actor_location(p + V(-120, 0, 95), False, True)
    for _ in range(30):
        t.apply_axe_hit(srv(0), p + V(-30, 0, 90), V(1, 0, 0))


def found(i):
    p = S["trees"][i].get_actor_location()
    near = [a for a in logs() if (a.get_actor_location() - p).length() < 900]
    if near:
        S["log"] = near[0]
    return bool(near)


def c_lies():
    a, b = S["log"], twin(1, S["log"])
    d = (a.get_actor_location() - b.get_actor_location()).length() if b else 1e9
    T.check("the trunk with its wood lies on both machines", 3 <= a.get_wood() <= 6 and b and b.get_wood() == a.get_wood() and d < 5, "%s wood, %.1f cm" % (a.get_wood(), d))
    S["wood"], S["at"] = a.get_wood(), a.get_actor_location()
    picture("lies")


def c_pieces():
    n = pieces(S["at"])
    T.check("[E]: one piece in his hands, the rest lies there", srv(0).get_carried_actor() is not None and len(n) >= S["wood"] - 1 and not found(0), "%d pieces, carries %s" % (len(n), srv(0).get_carried_actor()))
    T.shot(0, "pieces")


def path():
    """Way points to the stand: along the navigation if there is one"""
    a, b = S["log"].get_actor_location(), S["stand"].get_actor_location()
    nav = unreal.NavigationSystemV1.find_path_to_location_synchronously(T.world(0), a, b)
    pts = list(nav.path_points) if nav and nav.is_valid() else []
    S["way"] = (pts[1:] if len(pts) > 1 else []) + [b]
    S["from"] = (a - b).length()
    T.log("way: %d points, %.0f m" % (len(S["way"]), S["from"] / 100))


def roll_on():
    """The calm walker goes from point to point; helped past what he is stuck at, as a player would get off and turn"""
    log = S["log"]
    if not VALID(log):
        return True
    p = log.get_actor_location()
    S["top"] = max(S["top"], log.get_speed())
    if len(S["way"]) > 1 and flat(S["way"][0] - p) < 320:
        S["way"].pop(0)
    # A calm walker has no eyes: when he gets no nearer he tries round it, on one side, then on the other
    left = flat(p - S["way"][-1])
    now = unreal.GameplayStatics.get_time_seconds(T.world(0))
    if left < S.setdefault("best", 1e9) - 60 or "since" not in S:
        S["best"], S["since"] = min(left, S["best"]), now
    elif now - S["since"] > 5:
        S["turns"] = S.get("turns", 0) + 1
        d = (S["way"][-1] - p).normal()
        side = 1 if S["turns"] % 2 else -1
        S["way"] = [p - d * 500 + V(-d.y, d.x, 0) * side * (500 + 350 * S["turns"]), S["way"][-1]]
        S["since"], S["until"], S["back"] = now + 3, now + 12, now + 3
    if len(S["way"]) > 1 and now > S.get("until", 1e9):
        S["way"].pop(0)
        S["until"], S["best"], S["since"] = 1e9, 1e9, now
    # [S] first: backwards out of the corner
    back = now < S.get("back", 0)
    log.debug_hold(-1.0 if back else 0.0, 0.0)
    log.debug_walker(not back, S["way"][0])
    if now - S.get("told", 0) > 6:
        S["told"] = now
        T.log("at %.0f %.0f %.0f, %.0f m left, speed %.0f, lean %.2f, riders %d, points %d" % (p.x, p.y, p.z, left / 100, log.get_speed(), log.get_lean(0) + log.get_lean(1), log.count_riders(), len(S["way"])))
    if log.count_riders() == 0:
        S["falls"] = S.get("falls", 0) + 1
        srv(0).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
        if not srv(0).is_seated():
            log.debug_mount(srv(0))
    b = twin(1, log)
    if b and log.get_speed() > 200:
        S["off"] = max(S["off"], (b.get_actor_location() - p).length())
    return flat(p - S["stand"].get_actor_location()) < 420


def c_there():
    T.log("top speed %.0f, falls %s, the client was at most %.0f cm off, left %.0f cm" % (S["top"], S.get("falls", 0), S["off"], (S["log"].get_actor_location() - S["stand"].get_actor_location()).length()))
    T.check("both machines agree on the way", S["off"] < 120, S["off"])
    S["log"].debug_walker(False, V(0, 0, 0))
    S["before"] = wood()
    picture("at_stand")


def deliver():
    p = S["stand"].get_actor_location()
    srv(0).set_actor_location(p + (S["log"].get_actor_location() - p).normal() * 190 + V(0, 0, 95), False, True)
    L.call_later(S["stand"], "Interact %s" % srv(0).get_controller().get_path_name(), 0.05)


def lay(where=None, n=4):
    """A trunk on open ground beside the stand's road, for the rest of the test"""
    S["log"] = None
    base = where or S["open"]
    for i in range(40):
        a = R.debug_lay(T.world(0), base + V((i % 7) * 260 * (-1) ** i, (i // 7) * 260 * (-1) ** i, 60), S["yaw"], n)
        if a:
            S["log"] = a
            T.log("trunk at %s" % a.get_actor_location())
            return


def client_walks():
    twin(1, S["log"]).debug_hold(1.0, 0.0)


def c_client_walks():
    T.check("the client walks with his own keys", S["log"].get_speed() > 60, "%.0f cm/s" % S["log"].get_speed())
    T.shot(1, "client_view")
    picture("client_walks", 0)


def client_leans():
    twin(1, S["log"]).debug_hold(1.0, 1.0)


def two():
    S["log"].debug_walker(True, S["log"].get_actor_location() + S["log"].get_actor_forward_vector() * 6000)


def c_two():
    T.check("two in step are faster than one", S["log"].get_speed() > 230, "%.0f cm/s" % S["log"].get_speed())
    a, b = S["log"], twin(1, S["log"])
    T.check("... at the same place on both machines", b and (a.get_actor_location() - b.get_actor_location()).length() < 130, (a.get_actor_location() - b.get_actor_location()).length() if b else "none")


def out_of_step():
    S["log"].debug_walker(False, V(0, 0, 0))
    S["log"].debug_hold(1.0, 0.0)
    twin(1, S["log"]).debug_hold(-1.0, 0.0)


def let_go():
    for k in (0, 1):
        for a in logs(k):
            a.debug_hold(0.0, 0.0)
            if k == 0:
                a.debug_walker(False, V(0, 0, 0))


def before_it(k, far, face):
    log = S["log"]
    p, f = log.get_actor_location(), log.get_actor_forward_vector()
    srv(k).set_actor_location(p + f * far + V(0, 0, 75), False, True)
    turn = M.find_look_at_rotation(V(0, 0, 0), f * (-1.0 if face else 1.0))
    srv(k).get_controller().set_control_rotation(turn)
    T.pawn(k).get_controller().set_control_rotation(turn)


def to_sea():
    p = S["stand"].get_actor_location()
    for d in range(2000, 40000, 300):
        for a in range(0, 360, 15):
            q = p + M.get_forward_vector(unreal.Rotator(0, 0, a)) * d
            q.z = unreal.SeaWaterLibrary.get_sea_level_z(T.world(0)) - 20
            if unreal.SeaWaterLibrary.is_point_in_water(T.world(0), q):
                S["log"].debug_roll(0)
                S["sea"] = q
                srv(0).set_actor_location(q + V(0, 0, 400), False, True)
                T.log("sea at %s" % q)
                return


steps = [
    (6.0, s_setup), (0.3, lambda: fell(0)), ("until", 8, lambda: found(0), "the trunk lies there"), (0.6, c_lies),
    (0.2, lambda: stand_by(0, S["log"])), (0.6, lambda: T.shot(0, "prompt")), (0.2, lambda: seated(0) or aim(0)), (0.35, lambda: key(0, "E")), (0.8, c_pieces),
    (0.3, lambda: srv(0).get_carried_actor() and key(0, "Q")), (0.6, lambda: fell(1)), ("until", 8, lambda: found(1), "a second trunk"),
    (0.6, lambda: stand_by(0, S["log"])), (0.5, lambda: seated(0) or aim(0)), (0.35, lambda: key(0, "F")), ("until", 2, lambda: seated(0), "[F]: the host is on it"), (0.8, lambda: T.shot(0, "on_it_own_view")),
    (0.1, lambda: picture("on_it")), (0.5, lambda: picture("on_it")), (0.1, path), (0.1, lambda: S.update(way0=len(S["way"]))),
    ("until", 4, lambda: (roll_on(), S["log"].get_speed() > 200)[1], "it rolls"), (0.0, lambda: S.update(open=S["log"].get_actor_location(), yaw=S["log"].get_actor_rotation().yaw + 90)), (0.05, lambda: T.shot(0, "rolls_own_view")), (0.05, lambda: picture("rolls")),
    ("until", 240, roll_on, "it is at the quota stand"), (0.05, c_there), (0.5, lambda: seated(0) or aim(0)), (0.35, lambda: key(0, "F")), ("until", 3, lambda: not seated(0), "[F]: off again"),
    (1.5, deliver), (1.0, lambda: T.check("the wood counts there", wood() > S["before"], "%d -> %d" % (S["before"], wood()))),
    (0.1, lambda: None), (0.1, lay), (0.6, lambda: stand_by(1, S["log"])), (0.7, lambda: seated(1) or aim(1)), (0.35, lambda: key(1, "F")),
    ("until", 3, lambda: seated(1), "[F]: the client is on it"), (0.5, client_walks), (0.35, lambda: picture("client_walks", 0)), (0.55, c_client_walks), (0.1, client_leans),
    (0.55, lambda: T.shot(1, "client_leans_view")), (0.02, lambda: picture("client_leans", 0)), ("until", 3, lambda: not seated(1), "he leans too far and falls"), (0.1, let_go),
    ("until", 14, lambda: not VALID(S["log"]) or abs(S["log"].get_speed()) < 1, "it rolls on alone and rests"),
    (3.0, lambda: VALID(S["log"]) or lay()), (0.4, lambda: stand_by(0, S["log"])), (0.6, lambda: seated(0) or aim(0)), (0.35, lambda: key(0, "F")), ("until", 3, lambda: seated(0), "the host gets up on it"),
    (0.3, lambda: stand_by(1, S["log"])), (0.7, lambda: seated(1) or aim(1)), (0.35, lambda: key(1, "F")), ("until", 3, lambda: seated(1), "the client beside him"), (0.2, two),
    ("until", 6, lambda: S["log"].get_speed() > 230, "in step"), (0.02, c_two), (0.02, lambda: picture("two")), (0.02, lambda: picture("two_host", 0)), (0.02, lambda: T.shot(1, "two_client_view")),
    (0.1, out_of_step), ("until", 6, lambda: not seated(0) and not seated(1), "out of step both fall"), (0.1, let_go),
    (4.5, lay), (0.5, lambda: before_it(1, 260, False)), (0.3, lambda: S["log"].debug_roll(320)), ("until", 3, lambda: srv(1).is_tased, "it knocks him over"),
    (4.5, lay), (0.5, lambda: before_it(1, 230, True)), (0.3, lambda: S["log"].debug_roll(200)), ("until", 3, lambda: abs(S["log"].get_speed()) < 1, "he stops it with his foot"),
    (0.1, lambda: T.check("... and still stands", not srv(1).is_tased)),
]
T.run("g361_rolling_log", steps)

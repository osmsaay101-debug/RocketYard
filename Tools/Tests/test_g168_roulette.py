# G-168 - the roulette table, 2 player PIE (listen server + 1 client).
#   1 both have the same still view over the cloth, whatever they looked at before
#   2 chips on a number, a line, a corner and a street; wheel, right button, [X], [C], [R] and [Space] go the way of the real keys; the money is right
#   3 [Space] does not make him jump; the ball runs as soon as everybody is ready; both cameras go to the wheel by themselves
#   4 who steps back while the ball runs has his own eyes again, who comes back sees the wheel; after the ball lies still both see the cloth again
#   5 it pays by the rules, the board has the number on both machines, also for one who joins later
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g168_roulette.py        pictures: bet_view, wheel_view, result_view, standing_by
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G, V, L = unreal.GameplayStatics, unreal.Vector, unreal.RYTestLibrary
S = {}
WHO = ("host", "guest")
WHEEL, SPLIT, CORNER, STREET = 1000, 89, 119, 136                # 17/20, 16/17/19/20, 16/17/18
LAST = [17, 0, 32, 5, 26, 8, 20, 14, 36, 11, 23]


def spc(k):
    return G.get_player_controller(T.world(0), k)


def srv(k):
    return spc(k).get_controlled_pawn()


def coins(k):
    return srv(k).get_stash_component().get_editor_property("personal_black_market_coins")


def set_coins(k, n):
    have = coins(k)
    stash = srv(k).get_stash_component()
    if have > n:
        stash.spend_personal_coins(have - n)
    elif have < n:
        stash.add_personal_coins(n - have)


def table(k=0):
    return T.actors(k, unreal.RouletteTable)[0]


def st(k=0):
    return [int(v) for v in str(table(k).get_test_state()).split()]


def at(k, x, y, z):
    return table(k).get_actor_transform().transform_location(V(x, y, z))


def eye(k):
    return T.pc(k).player_camera_manager.get_camera_location()


def off(k, wheel):
    """How far his camera is from where it belongs"""
    return (eye(k) - table(k).get_view_spot(wheel)).length()


def key(k, name):
    L.press_game_key(T.pc(k), name)


def click(k, alt=False):
    t = T.pawn(k).get_tactile_component()
    L.call_later(t, "Debug_LocalInput %d" % (2 if alt else 0), 0.0)
    L.call_later(t, "Debug_LocalInput %d" % (3 if alt else 1), 0.08)


def point(k, field):
    return lambda: table(k).point_for_test(field)


def lay(k, field):
    return [(0.2, point(k, field)), (0.3, lambda: click(k))]


def s_night():
    for k in (0, 1):
        srv(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
        # tonight's own boat would moor at the same pier, its mast in front of the table: it stays out at sea
        for kind in (unreal.BlackMarketShipBase, unreal.PirateBoatBase, unreal.GuardShipBase):
            for boat in T.actors(k, kind):
                boat.voyage.set_editor_property("arrive_seconds", 36000.0)
    T.gm().set_editor_property("phase_timer_frozen", True)
    for _ in range(4):
        if "NIGHT" not in str(T.gs(0).get_editor_property("current_phase")).upper():
            T.gm().advance_phase()


def s_stand():
    table().set_last_numbers_for_test(LAST)
    for k, x in ((0, 170), (1, 240)):
        set_coins(k, 500)
        srv(k).set_actor_location(at(0, x, 104, 95), False, True)
        rot = unreal.MathLibrary.find_look_at_rotation(at(0, x, 104, 160), at(0, x, 0, 92))
        spc(k).set_control_rotation(rot)
        T.pc(k).set_control_rotation(rot)
        if srv(k).get_tools_component().get_editor_property("flashlight_on"):
            L.call_later(srv(k).get_tools_component(), "Server_ToggleFlashlight", 0.0)    # its beam burns out the cloth


def s_use(k):
    L.call_later(table(), "Interact %s" % spc(k).get_path_name(), 0.0)


def c_cloth():
    on = [srv(k).get_tactile_component().get_active_station() == table() for k in (0, 1)]
    T.check("both play and look at the cloth", all(on) and off(0, False) < 4 and off(1, False) < 4, "%s, %.1f and %.1f cm off" % (on, off(0, False), off(1, False)))


def c_laid():
    a, b = st(0), st(1)
    T.check("host: 17, 17/20, the corner, the street; guest: red, a split", a[0] == 1 and a[3:5] == b[3:5] == [6, 5 + 10 * 5] and [coins(0), coins(1)] == [465, 480], "%s / %s, $%d $%d" % (a, b, coins(0), coins(1)))


def c_double():
    a = st(0)
    T.check("[X] twice as much", a[3:5] == [6, 90] and coins(0) == 430, "%s $%d" % (a, coins(0)))


def c_back():
    a = st(0)
    T.check("the right button takes one chip back", a[3:5] == [6, 80] and coins(0) == 440, "%s $%d" % (a, coins(0)))


def c_clear():
    a = st(1)
    T.check("[C] gives the guest everything back, the host's chips stay", a[3:5] == [4, 60] and coins(1) == 500, "%s $%d" % (a, coins(1)))


def s_ready():
    S["z"] = srv(0).get_actor_location().z
    key(0, "SpaceBar")


def c_waits():
    p = srv(0)
    up = p.get_actor_location().z - S["z"]
    T.check("the host is ready, the table waits for the guest; he does not jump", st(0)[0] == 1 and up < 1 and not p.get_movement_component().is_falling(), "%s, %.1f cm up" % (st(0), up))


def c_wheel():
    T.check("the guest clicks on the wheel, all are ready: the ball runs, both look at the wheel", st(0)[0] == 2 and off(0, True) < 4 and off(1, True) < 4, "%s, %.1f and %.1f cm off" % (st(0), off(0, True), off(1, True)))


def s_step_back():
    L.call_later(T.pawn(1).get_tactile_component(), "LocalRequestEnd", 0.0)


def c_own_eyes():
    far = (eye(1) - T.pawn(1).get_actor_location()).length()
    T.check("who steps back has his own eyes", far < 90 and off(1, True) > 30, "%.0f cm from his body" % far)
    s_use(1)


def c_back_at_wheel():
    T.check("who comes back while the ball runs sees the wheel", off(1, True) < 4 and st(1)[0] == 2, "%.1f cm off, %s" % (off(1, True), st(1)))


def back(n):
    """What the host's chips bring: $10 on 17, $10 on 17/20, $20 on the corner, $20 on the street"""
    return (360 if n == 17 else 0) + (180 if n in (17, 20) else 0) + (180 if n in (16, 17, 19, 20) else 0) + (240 if n in (16, 17, 18) else 0)


def c_paid():
    n = st(0)[2]
    T.check("%d is paid by the rules, both have the same number" % n, st(1)[2] == n and coins(0) == S["had"] + back(n), "$%d, had $%d, gets $%d" % (coins(0), S["had"], back(n)))
    boards = [list(table(k).get_board_numbers()) for k in (0, 1)]
    T.check("the board has it on both machines", boards[0] == boards[1] == ([n] + LAST)[:12], "%s / %s" % tuple(boards))


def c_cloth_again():
    T.check("the view is back over the cloth", off(0, False) < 4 and off(1, False) < 4, "%.1f and %.1f cm off" % (off(0, False), off(1, False)))


def s_note():
    S["had"], S["before"] = coins(0), st(0)[4]


def stand_by():
    T.capture(1, at(1, 330, 190, 235), at(1, 120, -10, 95), "standing_by")


def c_repeat():
    T.check("[R] lays the last bet again", st(0)[0] == 1 and st(0)[4] == S["before"], "%s, last time $%d" % (st(0), S["before"]))


def c_joined():
    boards = [list(table(k).get_board_numbers()) for k in (0, 1)]
    T.check("who joins later has the same board", boards[0] == boards[1] and len(boards[1]) == 12, "%s / %s" % tuple(boards))


steps = [
    (2.5, s_night), (0.5, T.casino_in), ("until", 60.0, T.casino_moored, "the casino ship is moored"), (1.0, s_stand), (0.6, lambda: s_use(0)), (0.1, lambda: s_use(1)), (1.4, stand_by), (0.2, c_cloth),
] + lay(0, 17) + [(0.2, lambda: key(0, "MouseScrollUp"))] + lay(0, SPLIT) + lay(0, CORNER) + lay(0, STREET) + [(0.2, lambda: key(1, "MouseScrollUp"))] + lay(1, 45) + lay(1, 60) + [
    (0.6, c_laid), (0.2, point(0, 20)), (0.2, lambda: key(0, "X")), (0.6, c_double), (0.1, point(0, 17)), (0.2, lambda: T.shot(0, "bet_view")), (0.4, point(0, SPLIT)), (0.3, lambda: click(0, alt=True)), (0.6, c_back),
    (0.1, stand_by), (0.2, lambda: key(1, "C")), (0.6, c_clear), (0.1, s_note), (0.1, s_ready), (0.7, c_waits), (0.1, point(1, WHEEL)), (0.3, lambda: click(1)),
    (2.3, c_wheel), (0.1, lambda: T.shot(0, "wheel_view")), (0.2, s_step_back), (1.0, c_own_eyes), (1.4, c_back_at_wheel),
    ("until", 9.0, lambda: st(0)[0] == 3, "the ball lies still"), (1.9, c_cloth_again), (0.1, lambda: T.shot(0, "result_view")), (0.3, c_paid),
    ("until", 6.0, lambda: st(0)[0] == 0, "the table is free again"), (0.3, lambda: set_coins(0, 500)), (0.3, lambda: key(0, "R")), (0.7, c_repeat),
    (0.1, lambda: T.disconnect_client(1)), (2.5, lambda: T.reconnect_client(1)), ("until", 60.0, lambda: T.client_joined(1), "the guest is back"), (4.0, c_joined),
]
T.run("g168_roulette", steps)

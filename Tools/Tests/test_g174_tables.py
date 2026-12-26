# G-174 - the okey table and the card table, the host on one stool and the guest on the one across. The guest finishes a hand of plain okey, then the
# host opens at 101: on both machines the open tiles lie large and upright, with one thin line of text and the card behind [Tab].
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g174_tables.py
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
EYE, PITCH, FOV = (-82.0, 134.0), -46.0, 70.0      # SeatedGameTable.h (G-178): SeatEye from the stool at -71, SeatViewPitch, SeatFov
OPEN = "(4,9,10,11,12,4,21,22,23,24,3,7,33,46,3,39,40,41,3,4,17,30)"    # the groups of AOkeyTable::DealForTest at 101
S = {"loose": -1}


def table(k, cls=unreal.OkeyTable):
    return T.actors(k, cls)[0]


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def place(cls):
    a = table(0, cls).get_actor_transform()
    for k, x, y in ((0, -95.0, -62.0), (1, 95.0, 62.0)):
        at = a.transform_location(V(x, y, 92.0))
        unreal.RYTestLibrary.move_later(srv(k), at, 0.0)
        if k:
            unreal.RYTestLibrary.move_later(T.pawn(k), at, 0.0)


def look(cls):
    for k in (0, 1):
        eye = T.pawn(k).get_actor_location() + V(0, 0, 64)
        T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, table(k, cls).get_actor_location() + V(0, 0, 56)))


def use(k):
    unreal.RYTestLibrary.press_use_key(T.pawn(k).get_interaction_component())


def call(k, what):
    unreal.RYTestLibrary.call_later(T.pawn(k).get_tactile_component(), what, 0.0)   # not by hand: python would run the RPCs here


def hud(k):
    return unreal.WidgetLibrary.get_all_widgets_of_class(T.world(k), unreal.WBP_TactileHud, False)[0]


def guest_side(cls=unreal.OkeyTable, k=1):
    """(his stool, the way from the table to it): he may take the one beside it"""
    at = table(0, cls).get_actor_transform().inverse_transform_location(srv(k).get_actor_location())
    return max(((0, V(-1, 0, 0)), (1, V(0, -1, 0)), (2, V(1, 0, 0)), (3, V(0, 1, 0))), key=lambda s: s[1].x * at.x + s[1].y * at.y)


def guest_sees(name, cls=unreal.OkeyTable, narrow=False):
    """What the guest's machine draws, from his seat (stool 2 or, at 4 : 3, the same height of the picture)"""
    fov = 2.0 * math.degrees(math.atan(math.tan(math.radians(FOV * 0.5)) * 0.75)) if narrow else FOV
    a = table(1, cls).get_actor_transform()
    way = guest_side(cls)[1]
    eye = way * -EYE[0] + V(0, 0, EYE[1])
    ahead = eye + way * (-100.0 * math.cos(math.radians(PITCH))) + V(0, 0, 100.0 * math.sin(math.radians(PITCH)))
    old = T._CAPS.get(1)
    if old and abs(old.capture_component2d.get_editor_property("fov_angle") - fov) > 0.5:
        T._CAPS.pop(1)
        old = None
    shot = lambda: T.capture(1, a.transform_location(eye), a.transform_location(ahead), name, [T.pawn(1)], (1024, 768) if narrow else (1600, 900))
    if not old:
        shot()
        T._CAPS[1].capture_component2d.set_editor_property("fov_angle", fov)
    shot()


def opened(k):
    n, scale, face = table(k).get_open_state().split()
    return int(n), float(scale), int(face)


def c_sit():
    T.check("both sit at the okey table", srv(0).is_seated() and srv(1).is_seated())
    T.shot(0, "empty")


def deal(hundred, seat):
    S["loose"] = table(0).deal_for_test(hundred, seat)
    T.log("host and guest sit on stools %d and %d" % (guest_side(k=0)[0], guest_side()[0]))
    T.check("a known hand is dealt", S["loose"] >= 0, str(S["loose"]))


def c_hand(what):
    tags = [hud(k).get_shown_tag() for k in (0, 1)]
    T.check("both have a thin line, and how full the hand is stands over the rack", all(t.startswith(what) for t in tags) and all(hud(k).is_showing_thin() for k in (0, 1)),
            "%s, %s | %s" % (tags, hud(0).get_shown_status(), hud(1).get_shown_status()))
    T.shot(0, "hand_" + what)
    guest_sees("hand_%s_guest" % what)


def info():
    table(0).local_toggle_info()


def c_info(is_open):
    T.check("[Tab] opens the card" if is_open else "[Tab] closes it", hud(0).is_showing_thin() != is_open)
    if is_open:
        T.shot(0, "card")


def finish():
    call(1, "Server_StationChoice %s %d" % (table(1).get_path_name(), 200 + S["loose"]))


def c_open(name, tiles, scale):
    a, b = opened(0), opened(1)
    T.check("%s: both machines show the same open tiles, large" % name, a[0] == b[0] == tiles and a[2] == b[2] and min(a[1], b[1]) >= scale, "host %s, guest %s" % (a, b))
    T.shot(0, name)
    guest_sees(name + "_guest")


def lay():
    call(0, "Server_StationLayout %s %s" % (table(0).get_path_name(), OPEN))


def throw():
    call(0, "Server_StationChoice %s %d" % (table(0).get_path_name(), S["loose"]))


def up():
    for k in (0, 1):
        call(k, "Debug_LocalInput 4")


def c_cards(name):
    T.check("both sit at the card table: " + name, srv(0).is_seated() and srv(1).is_seated() and hud(0).is_showing_thin(), hud(0).get_shown_status())
    T.shot(0, name)
    guest_sees(name + "_guest", unreal.PistiTable)


def play():
    for k in (0, 1):
        if int(table(k, unreal.PistiTable).get_test_state().split()[4]):
            call(k, "Debug_LocalInput 0")


def unit():
    """In the same start of the editor: the test of the card table (its result stands in the editor's log)"""
    unreal.SystemLibrary.execute_console_command(None, "Automation RunTests RocketYard.Pisti.Table")


O, P = unreal.OkeyTable, unreal.PistiTable
T.run("g174_tables", [
    (2.5, lambda: place(O)), (0.8, lambda: look(O)), (0.5, lambda: use(0)), (0.8, lambda: look(O)), (0.3, lambda: use(1)), (2.0, c_sit),
    # plain okey: the guest finishes
    (0.5, lambda: deal(False, guest_side()[0])), (9.0, lambda: c_hand("Per")), (1.0, finish), (2.5, lambda: c_open("finished", 14, 2.0)),
    (0.6, lambda: guest_sees("finished_guest_4x3", narrow=True)), (0.4, info), (0.6, lambda: c_info(True)), (0.8, info), (0.5, lambda: c_info(False)),
    # 101: the host opens and throws one away
    (2.0, lambda: deal(True, guest_side(k=0)[0])), (11.0, lambda: c_hand("Seri")), (1.0, lay), (1.5, throw), (2.0, lambda: c_open("hundred", 17, 1.2)), (1.0, up),
    # the card table
    (1.5, lambda: place(P)), (0.8, lambda: look(P)), (0.5, lambda: use(0)), (0.8, lambda: look(P)), (0.3, lambda: use(1)), (2.0, lambda: call(0, "Debug_LocalInput 0")),
    (5.0, lambda: c_cards("pisti"))] + [(0.35, play)] * 14 + [(1.0, lambda: c_cards("pisti_later")), (1.0, unit), (40.0, lambda: None)])

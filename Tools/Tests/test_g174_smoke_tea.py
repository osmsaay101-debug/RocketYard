# G-174 - A pack of twenty cigarettes and the tea of the game tables, host against guest: the guest buys a pack, lights one (19/20 on both machines), throws it
# away half smoked, sits down at the okey table, taps the ash off, stubs the next one out in the ashtray and drinks a sip. The host does the same before his own
# eyes for the pictures. His keys go through UCOMP_Smoking::Debug_Key on his own machine, the RPCs over the network.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g174_smoke_tea.py
import os, sys, time, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L = unreal.Vector, unreal.RYTestLibrary
S = {}


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def smoking(p):
    return p.get_component_by_class(unreal.COMP_Smoking)


def seen():
    """The guest as the server has him, and as his own machine does: product in his hand (255: none), burning, pack"""
    return smoking(srv(1)).debug_state(), smoking(T.pawn(1)).debug_state()


def key(what, down=True, who=(0, 1)):
    for k in who:
        L.call_later(smoking(T.pawn(k)), "Debug_Key %s %s" % (what, "true" if down else "false"), 0.0)  # not by hand: python would run the RPCs here


def click(down):
    """The way of the left button, through the tools"""
    for k in (0, 1):
        L.press_primary_use_later(T.pawn(k), down)


def place(actor, spots, height):
    a = actor.get_actor_transform()
    for k in (0, 1):
        at = a.transform_location(V(spots[k][0], spots[k][1], height))
        L.move_later(srv(k), at, 0.0)
        if k:
            L.move_later(T.pawn(k), at, 0.0)


def face(cls, up):
    for k in (0, 1):
        eye = T.pawn(k).get_actor_location() + V(0, 0, 64)
        T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, T.actors(k, cls)[0].get_actor_location() + V(0, 0, up)))


def buy():
    for k in (0, 1):
        L.call_later(T.pawn(k).get_interaction_component(), "Server_CanteenBuy 0", 0.0)


def table_tea(k):
    """The glasses of the table where they sit"""
    there = T.pawn(0).get_actor_location()
    return min(T.actors(k, unreal.TableTea), key=lambda t: (t.get_actor_location() - there).length())


def clock(k):
    return T.G.get_time_seconds(T.world(k))


def mark():
    S["clock"], S["wall"] = [clock(k) for k in (0, 1)], time.time()


def runs(where):
    """On 2026-12-26 both worlds stood still from about the first sip to the end of the run (cause not found, the sip itself is not ruled out): what comes after proves nothing then"""
    wall, gone = time.time() - S["wall"], [clock(k) - S["clock"][k] for k in (0, 1)]
    T.check("the game clock runs: " + where, min(gone) > wall * 0.5, "%.2f and %.2f s in %.2f s" % (gone[0], gone[1], wall))


def at_tray(what, act):
    """Of the guest, while it happens"""
    T.check(what, smoking(T.pawn(1)).debug_why().startswith("act %d " % act), smoking(T.pawn(1)).debug_why())


def why(label):
    for k in (0, 1):
        T.log("clock %.2f, %s, %s: server %s | own %s | %s" % (clock(k), label, T.side(k), smoking(srv(k)).debug_state(), smoking(T.pawn(k)).debug_state(), smoking(T.pawn(k)).debug_why()))


def expect(what, state):
    """Of the guest, on both machines"""
    why(what)
    s, c = seen()
    T.check(what, s == state and c == s, "server %s, client %s, wanted %s" % (s, c, state))


def if_unlit():
    """The click did not do it: the same without the way through the tools"""
    if " 0 " in seen()[1]:
        T.log("the click did not light it: straight to the component")
        key("LMB"), key("LMB", False)


def look_at_host(name, side, up, down):
    """What the guest's machine shows of the host; the pictures of the runner are of the editor's own view"""
    at = T.pawn(1).get_world() and [p for p in T.actors(1, unreal.CH_Prisoner) if p != T.pawn(1)][0]
    here = at.get_actor_location()
    T.capture(1, here + at.get_actor_forward_vector() * 120 + at.get_actor_right_vector() * side + V(0, 0, up), here + at.get_actor_forward_vector() * 25 + V(0, 0, down), name)


def look_at_table(name):
    there = table_tea(1).get_actor_location()
    T.capture(1, there + V(-75, 55, 150), there + V(0, 0, 58), name)


def c_table():
    T.check("both sit at the okey table", srv(0).is_seated() and srv(1).is_seated())
    expect("the guest smokes the next one there", "0 1 18/20")
    look_at_table("table")


def c_tea():
    s, c = table_tea(0).get_levels_text(), table_tea(1).get_levels_text()
    T.check("two glasses of four are a sip lower, on both machines", s == c and sorted(s.split()) == ["4", "4", "5", "5"], "server %s, client %s" % (s, c))


STAND = lambda: place(T.actors(0, unreal.DormCanteen)[0], ((165, -35), (165, 45)), 100.0)
T.run("g174_smoke_tea", [
    (2.5, STAND), (0.8, lambda: face(unreal.DormCanteen, 120)), (0.2, lambda: [srv(k).get_stash_component().add_personal_coins(200) for k in (0, 1)]),
    (0.4, buy), (1.2, lambda: expect("a pack of twenty in his pocket", "255 0 20/20")), (0.2, lambda: key("7")), (0.1, lambda: key("7", False)), (1.6, lambda: expect("one is out, it costs nothing yet", "0 0 20/20")),
    (0.3, lambda: click(True)), (0.1, lambda: click(False)), (0.5, lambda: why("half a second after the click")), (1.6, if_unlit),
    (2.4, lambda: expect("lit", "0 1 19/20")), (0.1, lambda: look_at_host("lit", 60, 70, 55)),
    (0.4, lambda: key("LMB")), (0.8, lambda: key("LMB", False)), (0.5, lambda: key("Q")), (1.4, lambda: expect("thrown away half smoked, it has cost one", "255 0 19/20")),
    (0.3, lambda: place(T.actors(0, unreal.OkeyTable)[0], ((0, -125), (0, 125)), 95.0)), (0.9, lambda: face(unreal.OkeyTable, 30)),
    (0.5, lambda: L.press_use_key(T.pawn(0).get_interaction_component())), (0.8, lambda: face(unreal.OkeyTable, 30)),
    (0.3, lambda: L.press_use_key(T.pawn(1).get_interaction_component())), (1.2, lambda: key("7")), (0.1, lambda: key("7", False)), (3.6, c_table),
    (0.2, mark), (0.2, lambda: key("R")), (0.12, lambda: key("R", False)), (0.45, lambda: at_tray("a short press taps the ash off", 7)), (0.1, lambda: look_at_table("ash")),
    (1.4, lambda: expect("it burns on", "0 1 18/20")),
    (0.2, lambda: key("R")), (0.75, lambda: at_tray("held, it is pressed out", 8)), (0.1, lambda: key("R", False)), (0.1, lambda: look_at_table("stub")),
    (1.8, lambda: expect("stubbed out in the ashtray", "255 0 18/20")), (0.1, lambda: runs("before the first sip")),
    (0.2, mark), (0.2, lambda: key("X")), (0.75, lambda: look_at_table("sip")), (1.6, c_tea), (0.1, lambda: look_at_table("one_sip_less")), (0.5, lambda: runs("after the first sip")),
    (0.2, mark), (8.0, lambda: runs("ten seconds later")),
])

# G-267, G-268 - the way to the hidden workshop: stones, the secret door, the room behind it.
#   1 it starts closed on both machines, the bench stands in the workshop, no ore is left there
#   2 host and guest break the stones with the first pick, every blow counts on the server; both see the same heap get smaller until it is gone
#   3 the crooked lantern opens the door, the lever inside closes and opens it again, for host and guest
#   4 a tuktuk's box fits from the tunnel through the workshop to the passage at its back
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g268_workshop_way.py
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, M = unreal.Vector, unreal.RYTestLibrary, unreal.MathLibrary
WHO = ("host", "guest")
S = {"next": 0.0, "seen": []}


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def heap(k):
    return T.actors(k, unreal.CaveRubbleBlocker)[0]


def door(k):
    return T.actors(k, unreal.CaveSecretDoor)[0]


def lever(outer):
    """The door's own [E] spots on the server: the lantern hangs on the tunnel's side"""
    both = sorted(T.actors(0, unreal.CaveSecretLever), key=lambda a: a.get_actor_location().y)
    return both[0 if outer else -1]


def stand(k, at):
    L.move_later(srv(k), at, 0.0)
    if k:
        L.move_later(T.pawn(k), at, 0.0)


def look(k, target):
    eye = srv(k).get_actor_location() + V(0, 0, 64)
    T.pc(k).set_control_rotation(M.find_look_at_rotation(eye, target))
    if k:
        srv(k).get_controller().set_control_rotation(M.find_look_at_rotation(eye, target))


def start():
    for k in (0, 1):
        n = len(T.actors(k, unreal.CaveRubbleBlocker))
        T.check("%s: one heap of stones" % WHO[k], n == 1, n)
        T.check("%s: all its stones lie there" % WHO[k], heap(k).get_stones_left() == 16 and heap(k).is_blocking(), heap(k).get_stones_left())
        T.check("%s: the door is closed, at the tunnel's lower end" % WHO[k], not door(k).is_open() and abs(door(k).get_actor_location().y - 5830) < 1, str(door(k).get_actor_location()))
    b = T.actors(0, unreal.ToolBench)
    T.check("one tool bench, in the workshop", len(b) == 1 and 6050 < b[0].get_actor_location().y < 8000 and b[0].get_actor_location().z < 200, [str(a.get_actor_location()) for a in b])
    ore = [a for a in T.actors(0, unreal.MineOreNode) if 5830 < a.get_actor_location().y < 8130 and abs(a.get_actor_location().x + 1800) < 900 and 0 < a.get_actor_location().z < 800]
    T.check("no ore in the workshop", not ore, len(ore))
    for k in (0, 1):
        stand(k, V(-1735 - 130 * k, 5150, 330))
        L.call_later(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 1", 0.0)


def dig(who):
    """One of them after the other, a blow every 0.6 s, at the biggest stone that is left"""
    def step():
        now = unreal.GameplayStatics.get_time_seconds(T.world(0))
        if heap(0).get_stones_left() == 0:
            return True
        if now >= S["next"]:
            S["next"] = now + 0.6
            k = who if who is not None else len(S["seen"]) % 2
            look(k, heap(0).get_next_stone_place())
            L.call_later(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools), "Server_SwingTool", 0.15)
            S["seen"].append(heap(0).get_stones_left())
        return who is not None and heap(0).get_stones_left() < S["was"]
    return step


def was():
    S["was"] = heap(0).get_stones_left()


def fewer(name):
    T.check("%s: a stone less after his blows" % name, heap(0).get_stones_left() < S["was"], "%d -> %d" % (S["was"], heap(0).get_stones_left()))


def same():
    a, b = heap(0).get_stones_left(), heap(1).get_stones_left()
    T.check("both see the same number of stones", a == b, "%d %d" % (a, b))


def gone():
    same()
    T.check("the heap is gone", heap(1).get_stones_left() == 0 and not heap(1).is_blocking())
    T.check("it took a good many blows, one by one", 18 <= len(S["seen"]) <= 70 and all(a >= b for a, b in zip(S["seen"], S["seen"][1:])), len(S["seen"]))


def pull(k, outer):
    at = lever(outer).get_actor_location()
    way = 1 if outer else -1
    stand(k, V(at.x + (60 if not outer else 40), at.y - 130 * way, 235))


def press(k, outer):
    look(k, lever(outer).get_actor_location())
    L.press_use_key(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerInteraction))


def state(name, is_open):
    for k in (0, 1):
        T.check("%s, %s's screen: %s" % (name, WHO[k], "open" if is_open else "closed"), door(k).is_open() == is_open)


def fits():
    """A box as wide and high as the tuktuk, pushed along the middle of the way"""
    away = [srv(0), srv(1), T.pawn(1)]
    for k in (0, 1):
        for name, a, b in (("tunnel", V(-1800, 5080, 366), V(-1800, 5800, 266)), ("doorway", V(-1800, 5800, 266), V(-1800, 6100, 252)), ("workshop", V(-1800, 6100, 252), V(-1800, 7950, 252))):
            hit = unreal.SystemLibrary.box_trace_single(T.world(k), a, b, V(20, 85, 100), unreal.Rotator(0, 0, 90), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, away, unreal.DrawDebugTrace.NONE, True)
            t = hit.to_tuple() if hit else None
            T.check("%s, %s: room for the tuktuk" % (WHO[k], name), not t or not t[0], "%s %s" % (t[9], t[4]) if t and t[0] else "")


def aside():
    for k in (0, 1):
        stand(k, V(-1500 + 90 * k, 6900, 220))


T.run("g268_workshop_way", [
    (3.0, start), (2.0, lambda: T.shot(0, "stones")),
    (0.1, was), ("until", 15, dig(0), "the host breaks one"), (0.1, lambda: fewer("host")),
    (0.1, was), ("until", 15, dig(1), "the guest breaks one"), (0.1, lambda: fewer("guest")),
    (1.0, same), (0.2, lambda: T.shot(1, "fewer_stones")),
    ("until", 70, dig(None), "all stones are broken"), (1.5, gone), (0.2, lambda: T.shot(1, "way_open")),
    (0.2, lambda: pull(0, True)), (1.0, lambda: press(0, True)), (4.0, lambda: state("the host pulled the lantern", True)), (0.1, fits), (0.2, lambda: T.shot(0, "door_open")),
    (0.2, lambda: pull(1, False)), (1.0, lambda: look(1, lever(False).get_actor_location())), (0.8, lambda: T.shot(1, "lever")), (0.4, lambda: press(1, False)), (4.5, lambda: state("the guest pulled the lever inside", False)),
    (0.2, lambda: press(1, False)), (4.0, lambda: state("and once more", True)),
    (0.2, aside), (1.5, lambda: T.shot(0, "workshop")), (0.5, lambda: T.shot(1, "workshop")),
])

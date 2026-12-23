# G-75 - stone and finds of the mine fall to the floor; a prisoner carries them into the hopper of the cart.
# Host and guest press [E] with the server's own rules: nothing gets into the cart or a bag by itself, one piece has one carrier,
# a full hopper leaves the rest in the hands. At the end the frame time without and with 60 pieces in view.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g75_carry.py
import os, re, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
S = {"piece": None, "ms": {}}


def cave():
    return T.actors(0, unreal.DailyCave)[0]


def at(x, y, z):
    return cave().get_actor_transform().transform_location(V(x, y, z))


def state():
    text = cave().debug_loot_state()
    return {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", text)}


def server_pawn(k):
    host = T.pawn(0)
    return host if k == 0 else [x for x in T.actors(0, unreal.CH_Prisoner) if x != host][0]


def hopper(k=0):
    return T.actors(k, unreal.CaveHopper)[0]


def put(k, where):
    server_pawn(k).set_actor_location(where, False, True)


def look(k, target):
    eye = T.pawn(k).get_actor_location() + V(0, 0, 60)
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, target))


def use(k):
    # call_later: a server call made straight from Python never leaves the guest
    unreal.RYTestLibrary.call_later(T.pawn(k).get_interaction_component(), "Server_TryInteract", 0.0)


def carried(k, world=0):
    p = server_pawn(k) if world == 0 else (T.pawn(1) if k == 1 else [x for x in T.actors(1, unreal.CH_Prisoner) if x != T.pawn(1)][0])
    return p.get_carry_component().get_carried_actor()


def start():
    put(0, at(-300, 90, 110))
    put(1, at(-300, -90, 110))


def break_rocks():
    S["first"] = state()
    T.log("before: " + str(S["first"]))
    n = sum(1 for _ in range(6) if cave().debug_break_rock(server_pawn(0)))
    T.check("rocks broke", n == 6, "%d of 6" % n)


def fell():
    s = state()
    T.log("after six rocks: " + str(s))
    T.check("the stone of six rocks lies on the floor", s["pieces"] >= 6 and s["stone"] >= 6, str(s))
    T.check("nothing went into the cart by itself", s["hopperstone"] == 0 and s["hopperfinds"] == 0, str(s))
    T.check("nothing went into a bag by itself", s["bags"] == S["first"]["bags"], str(s))
    guest = len(T.actors(1, unreal.CaveOddity))
    T.check("the guest sees every piece", guest == len(T.actors(0, unreal.CaveOddity)), "%d" % guest)
    for o in T.actors(0, unreal.CaveOddity):
        z = o.get_actor_location().z - cave().get_actor_location().z
        if z < -150 or z > 400:
            T.check("a piece fell out of the mine", False, "z=%.0f" % z)


def drop(where, stone, luck):
    """One piece at a known place; remembers it"""
    old = set(o.get_path_name() for o in T.actors(0, unreal.CaveOddity))
    cave().debug_drop_pieces(where, 1, stone, luck)
    S["piece"] = [o for o in T.actors(0, unreal.CaveOddity) if o.get_path_name() not in old][0]


def aim_both():
    for k in (0, 1):
        look(k, S["piece"].get_actor_location())


def grab_both():
    use(1)
    use(0)


def guest_first():
    who = [k for k in (0, 1) if carried(k) == S["piece"]]
    T.check("the guest reached for it first and has it", who == [1] and state()["held"] == 1, "carriers=%s" % who)
    look(0, server_pawn(1).get_actor_location() + V(0, 0, 10))


def one_has_it():
    s = state()
    who = [k for k in (0, 1) if carried(k) == S["piece"]]
    T.check("two reach for one piece, one gets it", len(who) == 1 and s["held"] == 1, "carriers=%s %s" % (who, s))
    S["who"] = who[0] if who else 0
    seen = [k for k in (0, 1) if carried(k, 1)]
    T.check("the guest's game shows the same carrier", seen == who, "seen=%s" % seen)


def to_hopper(k):
    h = hopper().get_actor_location()
    side = hopper().get_actor_right_vector()
    put(k, V(h.x, h.y, h.z + 45) + side * 105.0)  # the cart starts the day in the cage, at the upper station


def aim_hopper(k):
    look(k, hopper(k).get_actor_location() + V(0, 0, 20))


def held_pictures():
    T.shot(0, "held_own_view")


def loaded(stone, finds, label):
    s = state()
    T.check(label, s["hopperstone"] == stone and s["hopperfinds"] == finds and s["held"] == 0 and s["bags"] == S["first"]["bags"], str(s))


# ---- the full hopper: the host stands between a heap of pieces and the cart
def fill_step(n):
    def grab():
        put(0, at(-300, 90, 110))
        drop(at(-300, 0, 60), 4, 255)
    return [(0.1, grab), (0.55, lambda: look(0, S["piece"].get_actor_location())), (0.1, lambda: use(0)), (0.3, lambda: to_hopper(0)),
            (0.25, lambda: aim_hopper(0)), (0.15, lambda: use(0))]


def full():
    s = state()
    T.check("a full hopper leaves the rest in the hands", s["hopperstone"] == 38 and s["hopperfinds"] == 1 and s["held"] == 1 and s["bags"] == S["first"]["bags"], str(s))
    held = carried(0)
    T.log("in the hands: %s" % (held.get_name() if held else None))


# ---- frame time
def perf_view():
    use(0)
    put(0, at(-420, 0, 110))
    put(1, at(-420, 150, 110))


def perf_aim():
    look(0, at(-150, 0, 0))


def sample(label):
    def f():
        u = unreal.RYTestLibrary.get_unit_times_ms()
        S["ms"].setdefault(label, []).append((u.x, u.y, u.w))
    return [(0.05, f) for _ in range(60)]


def heap():
    S["before_heap"] = state()["pieces"]
    cave().debug_drop_pieces(at(-190, 0, 70), 60, 4, 255)


def finds_heap():
    cave().debug_drop_pieces(at(-300, 110, 60), 1, 0, 0)
    cave().debug_drop_pieces(at(-300, 60, 60), 1, 0, 1)
    cave().debug_drop_pieces(at(-290, -60, 60), 1, 0, 2)
    cave().debug_drop_pieces(at(-300, -110, 60), 1, 0, 3)


def median(rows, i):
    v = sorted(r[i] for r in rows)
    return v[len(v) // 2]


def report():
    for label in ("without", "falling", "with"):
        r = S["ms"][label]
        T.log("MS %-8s game %.2f  draw %.2f  gpu %.2f  (median of %d)" % (label, median(r, 0), median(r, 1), median(r, 2), len(r)))
    T.log("pieces now: " + str(state()))
    a, b = S["ms"]["without"], S["ms"]["with"]
    T.check("60 lying pieces cost less than 1 ms of game thread", median(b, 0) - median(a, 0) < 1.0, "%.2f ms" % (median(b, 0) - median(a, 0)))


def pictures():
    T.shot(0, "heap")
    T.capture(0, at(-440, 60, 150), at(-200, 0, 10), "pieces")


def pictures2():
    T.capture(0, at(-440, 60, 150), at(-200, 0, 10), "pieces")


def main():
    steps = [(1.5, start), (1.0, break_rocks), (3.5, fell),
             (0.1, lambda: drop(at(-300, 0, 60), 4, 255)), (1.3, aim_both), (0.4, grab_both), (0.6, one_has_it),
             (0.1, lambda: use(S["who"])), (0.6, put_down_check_free),
             (0.1, lambda: drop(at(-300, 0, 60), 4, 255)), (1.0, aim_both), (0.4, lambda: use(1)), (0.3, lambda: use(0)), (0.5, guest_first),
             (0.3, lambda: T.shot(0, "guest_holds_seen_by_host")), (0.3, lambda: use(1)), (0.5, put_down_check_free),
             (0.1, lambda: drop(at(-300, 0, 60), 4, 255)), (1.0, aim_both), (0.4, lambda: use(0)), (0.4, lambda: to_hopper(0)), (0.4, lambda: aim_hopper(0)), (0.4, held_pictures),
             (0.4, lambda: use(0)), (0.4, lambda: loaded(4, 0, "the host puts stone into the hopper")),
             (0.1, start), (0.2, lambda: drop(at(-300, 0, 60), 0, 1)), (1.0, lambda: look(1, S["piece"].get_actor_location())), (0.5, lambda: use(1)), (0.5, lambda: to_hopper(1)),
             (0.6, lambda: aim_hopper(1)), (0.5, lambda: use(1)), (0.5, lambda: loaded(4, 1, "the guest puts a find into the hopper")), (0.1, start)]
    for n in range(9):
        steps += fill_step(n)
    steps += [(0.4, full), (0.4, perf_view), (0.4, perf_aim), (1.0, lambda: None)]
    steps += sample("without") + [(0.1, heap)] + sample("falling") + [(5.0, lambda: None)] + sample("with")
    steps += [(0.1, report), (0.1, finds_heap), (1.5, pictures), (0.5, pictures2), (0.5, lambda: None)]
    return steps


def put_down_check_free():
    s = state()
    T.check("[E] away from the cart puts it on the floor", s["held"] == 0 and s["hopperstone"] == 0, str(s))
    T.check("the guest's game shows empty hands too", not carried(0, 1) and not carried(1, 1), "")


T.run("g75_carry", main())

# G-182 - The way of an empty tea glass, host against guest and with the real keys: both drink theirs up at the okey table, get up ([F]), take the glass ([E]),
# have it filled at the canteen ([E]) and put it back onto its saucer ([E]).
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g182_tea_refill.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L = unreal.Vector, unreal.RYTestLibrary
SIDES = ((0, -125), (0, 125))  # where they stand at the table: they get the stools there
S = {}


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def okey(k):
    return T.actors(k, unreal.OkeyTable)[0]


def tea(k):
    at = okey(k).get_actor_location()
    return min(T.actors(k, unreal.TableTea), key=lambda t: (t.get_actor_location() - at).length())


def place(actor, spots, height):
    a = actor.get_actor_transform()
    for k in (0, 1):
        at = a.transform_location(V(spots[k][0], spots[k][1], height))
        L.move_later(srv(k), at, 0.0)
        if k:
            L.move_later(T.pawn(k), at, 0.0)


def look(k, at):
    eye = T.pawn(k).get_component_by_class(unreal.CameraComponent).get_world_location()
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, at))


def face_table():
    for k in (0, 1):
        look(k, okey(k).get_actor_location() + V(0, 0, 55))


def face_glass():
    """The one on the saucer of the stool where he sat: before him, on his right"""
    for k in (0, 1):
        a = okey(k).get_actor_transform()
        out = V(SIDES[k][0], SIDES[k][1], 0).normal()
        f, r = out * -1.0, V(out.y, -out.x, 0)  # forward to the middle, right of it
        look(k, a.transform_location(f * -40.4 + r * 40.4 + V(0, 0, 58 + 5.6)))


def face_canteen(down=0):
    for k in (0, 1):
        c = T.actors(k, unreal.DormCanteen)[0].get_actor_transform()
        look(k, c.transform_location(V(-60, 0, 150 - down)))


def key(name, who=(0, 1)):
    for k in who:
        L.press_game_key(T.pc(k), name)


def one_by_one(name):
    """Not in the same moment: a table hands out one glass at a time"""
    return [(0.1, lambda: key(name, (0,))), (0.7, lambda: key(name, (1,)))]


def says(k):
    return str(T.text(k, "Txt_InteractPrompt"))


def levels():
    return tea(0).get_levels_text(), tea(1).get_levels_text()


def tell(label):
    s, c = levels()
    T.log("%s: server %s, client %s | host reads '%s' | guest reads '%s'" % (label, s, c, says(0), says(1)))


def expect(what, wanted, *words):
    tell(what)
    s, c = levels()
    T.check(what, s == c and sorted(s.split()) == sorted(wanted.split()), "server %s, client %s, wanted %s" % (s, c, wanted))
    for k in (0, 1):
        for w in words:
            T.check("%s, %s reads '%s'" % (what, T.side(k), w), w in says(k), says(k))


AT = {"stove": (-67.5, -70, 110), "packs": (45, -64, 115), "keeper": (4, 0, 150), "drinks": (45, 63, 118), "counter": (60, 0, 104), "front": (75, 20, 80)}


def probe(name):
    for k in (0, 1):
        look(k, T.actors(k, unreal.DormCanteen)[0].get_actor_transform().transform_location(V(*AT[name])))


PROBES = [s for n in AT for s in ((0.2, lambda n=n: probe(n)), (0.5, lambda n=n: tell("empty glass, looks at the " + n)))]
STEPS = [(2.5, lambda: place(okey(0), SIDES, 95.0)), (1.0, face_table), (0.4, lambda: key("F")), (2.0, lambda: T.check("both sit", srv(0).is_seated() and srv(1).is_seated()))]
STEPS += [(2.1, lambda: key("X")) for _ in range(5)]
STEPS += [
    (2.2, lambda: expect("both have drunk up", "0 0 5 5")), (0.1, lambda: T.shot(0, "empty_seated")),
    (0.2, lambda: key("F")), (1.5, lambda: T.check("both stand", not srv(0).is_seated() and not srv(1).is_seated())), (0.2, face_glass), (0.6, lambda: tell("before the glass")),
    (0.1, lambda: T.shot(0, "before_glass")),
] + one_by_one("E") + [
    (1.0, lambda: expect("both have taken theirs", "-1 -1 5 5")), (0.1, lambda: T.shot(0, "in_hand")),
    (0.2, lambda: place(T.actors(0, unreal.DormCanteen)[0], ((165, -35), (165, 45)), 100.0)), (1.2, face_canteen),
] + PROBES + [
    (0.2, face_canteen), (0.8, lambda: tell("before the canteen")), (0.1, lambda: T.shot(0, "canteen")),
    (0.2, lambda: key("E")), (2.0, lambda: tell("after the key at the canteen")), (0.1, lambda: T.shot(0, "filled")),
    (0.2, lambda: place(okey(0), SIDES, 95.0)), (1.0, face_glass), (0.6, lambda: tell("before the saucer")),
] + one_by_one("E") + [
    (1.2, lambda: expect("full ones are back", "5 5 5 5")),
]
T.run("g182_tea_refill", STEPS)

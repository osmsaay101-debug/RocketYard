# G-182 - The way of a tea glass, host against guest and with the real keys: both drink theirs up at the okey table, get up, light a cigarette and take the empty
# glass in the same moment (the cigarette goes by itself). At the canteen the host points at the kiwi jar, the guest at the strawberry one; they put the glasses
# back, and each reads on the other's glass what is in it. Then the same at night, before the shut canteen: banana and plain oralet.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g182_tea_refill.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L = unreal.Vector, unreal.RYTestLibrary
SIDES = [(0, -125), (0, 125)]  # where they stand at the table; sit() writes down which stool each got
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


def face_glass(other=False):
    """The one on the saucer of the stool where he sat, or of the other one's: he stands behind that stool"""
    for k in (0, 1):
        a = okey(k).get_actor_transform()
        x, y = SIDES[1 - k if other else k]
        out = V(x, y, 0).normal()
        f, r = out * -1.0, V(out.y, -out.x, 0)  # forward to the middle, right of it
        look(k, a.transform_location(f * -40.4 + r * 40.4 + V(0, 0, 58 + 5.6)))


JARS = {"cay": -2.0, "kivi": -19.0, "oralet": -33.5, "muz": -48.0, "cilek": -62.5}


def face_jar(*jars):
    for k in (0, 1):
        look(k, T.actors(k, unreal.DormCanteen)[0].get_actor_transform().transform_location(V(82, JARS[jars[k]], 111)))


def face_at(x, y, z):
    for k in (0, 1):
        look(k, T.actors(k, unreal.DormCanteen)[0].get_actor_transform().transform_location(V(x, y, z)))


def key(name, who=(0, 1)):
    for k in who:
        L.press_game_key(T.pc(k), name)


def sit():
    T.check("both sit", srv(0).is_seated() and srv(1).is_seated())
    for k in (0, 1):
        at = okey(0).get_actor_transform().inverse_transform_location(srv(k).get_actor_location())
        SIDES[k] = (0, 125 if at.y > 0 else -125) if abs(at.y) > abs(at.x) else (125 if at.x > 0 else -125, 0)
    T.log("stools: %s" % SIDES)


def smoking(p):
    return p.get_component_by_class(unreal.COMP_Smoking)


def smoke_key(what, down=True):
    for k in (0, 1):
        L.call_later(smoking(T.pawn(k)), "Debug_Key %s %s" % (what, "true" if down else "false"), 0.0)


def click(down):
    for k in (0, 1):
        L.press_primary_use_later(T.pawn(k), down)


def smokes(what, wanted):
    got = [smoking(p).debug_state() for p in (srv(0), srv(1), T.pawn(1))]
    T.check(what, all(str(g).startswith(wanted) for g in got), " | ".join(map(str, got)))


def buy():
    for k in (0, 1):
        srv(k).get_stash_component().add_personal_coins(200)
        L.call_later(T.pawn(k).get_interaction_component(), "Server_CanteenBuy 0", 0.0)


def says(k):
    return small(str(T.text(k, "Txt_InteractPrompt")))


def small(t):
    """The prompt is in capitals"""
    return t.replace("\u0130", "i").replace("I", "\u0131").lower()


def no_guards():
    """At night they come and tase whoever stands about in the yard, and who lies on the ground takes no glass"""
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.destroy_actor()


def reads(what, *words):
    """words: for the host, for the guest"""
    for k in (0, 1):
        T.check("%s, %s reads '%s'" % (what, T.side(k), words[k % len(words)]), small(words[k % len(words)]) in says(k), says(k))


def levels(what, wanted):
    s, c = tea(0).get_levels_text(), tea(1).get_levels_text()
    T.check(what, s == c and sorted(s.split()) == sorted(wanted.split()), "server %s, client %s, wanted %s" % (s, c, wanted))


def canteen(k=0):
    return T.actors(k, unreal.DormCanteen)[0]


BEFORE = ((165, -55), (165, 15))


def fill(a, b, words, shot):
    return [(0.2, lambda: place(canteen(), BEFORE, 100.0)), (1.2, lambda: face_jar(a, b)), (0.7, lambda: reads("before " + shot, *words)), (0.1, lambda: T.shot(0, shot)),
            (0.2, lambda: key("E")), (2.2, lambda: T.shot(0, shot + "_filled"))]


def seen_by_guest(name):
    """The colours in the glasses as the guest's world draws them"""
    at = okey(1).get_actor_location()
    T.capture(1, at + V(-70, -70, 150), at + V(0, 0, 60), "guest_" + name)


def back(names, shot):
    return [(0.2, lambda: place(okey(0), SIDES, 95.0)), (1.0, face_glass), (0.6, lambda: reads("before the saucer", "Bardağı Masaya Koy")), (0.1, lambda: key("E")),
            (1.2, lambda: levels("both glasses are back and full: " + shot, "5 5 5 5")), (0.1, lambda: T.shot(0, shot)),
            (0.2, lambda: place(okey(0), SIDES[::-1], 95.0)), (1.0, lambda: face_glass(True)), (0.6, lambda: reads("the other one's glass", names[1], names[0])), (0.1, lambda: T.shot(0, shot + "_other")), (0.1, lambda: seen_by_guest(shot)), (0.6, lambda: seen_by_guest(shot))]


STEPS = [(2.5, lambda: place(canteen(), BEFORE, 100.0)), (1.2, lambda: face_at(45, -64, 115)), (0.4, buy), (1.2, lambda: face_jar("kivi", "kivi")), (0.6, lambda: reads("no glass", "masadaki boş bardağı getir")),
         (0.1, lambda: T.shot(0, "jars")), (0.2, lambda: place(okey(0), SIDES, 95.0)), (1.0, face_table), (0.4, lambda: key("F")), (2.0, sit)]
STEPS += [(2.1, lambda: key("X")) for _ in range(5)]
STEPS += [
    (2.2, lambda: levels("both have drunk up", "0 0 5 5")), (0.1, lambda: T.shot(0, "empty_seated")),
    (0.2, lambda: key("F")), (1.5, lambda: T.check("both stand", not srv(0).is_seated() and not srv(1).is_seated())), (0.2, face_glass),
    (0.2, lambda: smoke_key("7")), (0.1, lambda: smoke_key("7", False)), (1.6, lambda: click(True)), (0.1, lambda: click(False)), (3.0, lambda: smokes("both smoke", "0 1")),
    (0.1, lambda: reads("with a cigarette", "Sigarayı Bırak, Boş Bardağı Al")), (0.1, lambda: T.shot(0, "smoking")),
    (0.1, lambda: key("E")), (1.4, lambda: levels("both have taken theirs, in the same moment", "-1 -1 5 5")), (0.1, lambda: smokes("the cigarettes are gone", "255 0")),
    (0.2, lambda: place(canteen(), BEFORE, 100.0)), (1.2, lambda: face_at(45, -64, 115)), (0.6, lambda: reads("looks at the packs", "Doldur")),
    (0.1, lambda: face_at(75, 20, 80)), (0.6, lambda: reads("looks below the counter", "Doldur")),
] + fill("kivi", "cilek", ("Doldur: Kivi Oraleti", "Doldur: Çilek Oraleti"), "day") + back(("Kivi Oraleti", "Çilek Oraleti"), "table_day") + [
    (0.1, no_guards), (0.2, lambda: T.gm().advance_phase()), (0.5, lambda: T.gm().advance_phase()), (9.0, lambda: T.check("night", "NIGHT" in str(T.gs(0).get_editor_property("current_phase")))),
    (0.1, lambda: place(okey(0), SIDES, 95.0)), (1.0, face_glass), (0.6, lambda: reads("full glasses", "Kivi Oraleti Bardağını Al", "Çilek Oraleti Bardağını Al")), (0.1, lambda: key("E")),
    (1.2, lambda: levels("both have taken theirs at night", "-1 -1 5 5")),
] + fill("muz", "oralet", ("Doldur: Muz Oraleti", "Doldur: Oralet"), "night") + back(("Muz Oraleti", "Oralet Bardağını Al"), "table_night")
T.run("g182_tea_refill", STEPS)

# Rocket Yard - G-25: cooking with one key. 2 player PIE (listen server + 1 client).
#   1) The CLIENT (with fish meat) presses [E] at the grill: no screen, one fish meat is taken, both machines see it on
#      the grill with smoke; the host's [E] does not take the grill over and costs no meat.
#   2) After 3 s it is cooked by itself: the client is healed 25, the grill is free again.
#   3) The cook walks off: the meat stays on the grill, and the host's [E] eats it (+25, no meat of its own used).
#   4) Without meat [E] does nothing.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def grill(k):
    """The same grill on both machines: the one nearest to the server's first one"""
    at = T.actors(0, unreal.CookingSpot)[0].get_actor_location()
    return min(T.actors(k, unreal.CookingSpot), key=lambda a: (a.get_actor_location() - at).length())


def stage(k):
    return T.ename(grill(k).get_editor_property("cook_state").get_editor_property("stage"))


def no_screen():
    return all(T.pawn(k).get_tactile_component().get_task_screen() is None for k in (0, 1))


def grill_meat(k):
    for c in grill(k).get_components_by_class(unreal.StaticMeshComponent):
        if c.get_name() == "GrillMeat":
            return c
    return None


def meat_count(k=1):
    return spawn(k).get_stash_component().count_item(False, "FishMeat")


def health(k=1):
    return spawn(k).get_editor_property("current_health")


def give_meat(k, n):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", "FishMeat")
    it.set_editor_property("display_name", "Balik Eti")
    it.set_editor_property("quantity", n)
    spawn(k).get_stash_component().add_legal_item(it)


def stand_at(k, offset):
    p = spawn(k)
    at = grill(0).get_actor_location() + offset
    p.set_actor_location(at, False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 64), grill(0).get_actor_location() + V(0, 0, 126))
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def interact(k):
    later(grill(0), "Interact %s" % spc(k).get_path_name())


def free():
    return stage(0) == "EMPTY"


def hurt(k):
    """Room for the healing; the slow regen is tiny within one tick"""
    spawn(k).apply_health_damage(max(0.01, health(k) - 40.0))


def watch(k, done):
    """Until done(); keeps the health of the tick before"""
    def f():
        if not done():
            hurt(k)
            S["hp"] = health(k)
            return False
        S["hp_after"] = health(k)
        return True
    return f


# ---------------------------------------------------------------- 1) the client puts the meat on

def s_start():
    T.check("the grill is in the map on both machines", grill(0) is not None and grill(1) is not None)
    T.check("cooking takes 3 s and heals 25", abs(grill(0).get_editor_property("cook_seconds") - 3.0) < 0.01
            and abs(grill(0).get_editor_property("heal_amount") - 25.0) < 0.01)
    give_meat(1, 2)
    give_meat(0, 1)
    stand_at(1, V(110, 0, 100))
    stand_at(0, V(-100, 60, 100))


def s_cook():
    S["meat"] = meat_count()
    S["meat0"] = meat_count(0)
    S["smoke"] = [grill(k).get_editor_property("local_smoke_puffs") for k in (0, 1)]
    interact(1)


def c_cooking():
    T.check("no screen opens", no_screen())
    T.check("one fish meat was taken", meat_count() == S["meat"] - 1, "%d -> %d" % (S["meat"], meat_count()))
    T.check("it cooks on both machines", stage(0) == "COOKING" and stage(1) == "COOKING", "%s %s" % (stage(0), stage(1)))
    for k in (0, 1):
        m = grill_meat(k)
        T.check("machine %d sees the meat on the grill" % k, m is not None and m.is_visible())
    interact(0)  # the host tries to take over


def c_not_taken():
    T.check("the host's [E] does not take the grill over", stage(0) == "COOKING" and meat_count(0) == S["meat0"])
    T.check("the meat browns on both machines", all(0.2 < grill(k).get_doneness() < 1.0 for k in (0, 1)),
            "%.2f %.2f" % (grill(0).get_doneness(), grill(1).get_doneness()))
    T.shot(0, "world_meat")


# ---------------------------------------------------------------- 2) done by itself

def c_healed():
    T.check("healed 25 on the server", abs(S["hp_after"] - S["hp"] - 25) < 1.0, "+%.1f" % (S["hp_after"] - S["hp"]))


def c_empty():
    T.check("the grill is empty on both machines", stage(1) == "EMPTY" and not grill_meat(0).is_visible() and not grill_meat(1).is_visible())
    now = [grill(k).get_editor_property("local_smoke_puffs") for k in (0, 1)]
    T.check("smoke rose on both machines", all(now[k] > S["smoke"][k] for k in (0, 1)), "%s -> %s" % (S["smoke"], now))


# ---------------------------------------------------------------- 3) the cook walks off

def s_second():
    interact(1)


def s_walk_off():
    T.check("the second meat cooks", stage(0) == "COOKING" and meat_count() == S["meat"] - 2)
    stand_at(1, V(900, 0, 100))


def c_waits():
    T.check("the meat stays on the grill on both machines", stage(1) == "READY" and grill_meat(0).is_visible() and grill_meat(1).is_visible())
    interact(0)


def c_host_ate():
    T.check("the host ate it: +25, its own meat untouched", abs(S["hp_after"] - S["hp"] - 25) < 1.0 and meat_count(0) == S["meat0"],
            "+%.1f, meat %d -> %d" % (S["hp_after"] - S["hp"], S["meat0"], meat_count(0)))


# ---------------------------------------------------------------- 4) no meat

def s_no_meat():
    stand_at(1, V(110, 0, 100))
    spawn(1).get_stash_component().set_editor_property("legal_basket", [])


def s_no_meat_use():
    interact(1)


def c_no_meat():
    T.check("without meat [E] does nothing", free() and no_screen())


steps = [
    (3.0, s_start), (1.0, s_cook), (0.6, c_cooking), (0.8, c_not_taken),
    ("until", 5.0, watch(1, free), "cooked by itself"), (0.0, c_healed), (1.0, c_empty),
    (0.5, s_second), (0.6, s_walk_off),
    ("until", 5.0, lambda: stage(0) == "READY", "the meat waits"), (0.8, c_waits),
    ("until", 3.0, watch(0, free), "the host's [E]"), (0.0, c_host_ate),
    (0.5, s_no_meat), (0.5, s_no_meat_use), (0.8, c_no_meat),
]
T.run("g22_cooking", steps)

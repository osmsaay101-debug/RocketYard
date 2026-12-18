# Rocket Yard - G-22: cooking on the 2D task screen. 2 player PIE (listen server + 1 client).
#   1) The CLIENT (with fish meat) presses [E] at the grill: the cooking screen opens on its machine only, one fish meat
#      is taken, the host sees the meat on the grill with smoke; the host's [E] does not take the grill over.
#   2) The rules' bot plays on the client: the server's copy reaches the same result, heals 45, the host saw the flip,
#      the grill is free again and the screen closes by itself.
#   3) Nobody touches the meat: coal, it ends by itself, +5 only.
#   4) Stepping back in the middle: the screen closes, the grill is free, the meat is not given back.
#   5) The HOST plays once, for the screenshots (T.shot = the host's viewport).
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


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def screen(k):
    c = tactile(k)
    return c.get_task_screen() if c else None


def state(k):
    """game step outcome grade result..."""
    s = screen(k)
    return [int(x) for x in str(s.debug_get_state()).split()] if s else []


def cook(k, name):
    return grill(k).get_editor_property("cook_state").get_editor_property(name)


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
    return not cook(0, "bActive")


def watch_free(k=1):
    """Until the grill is free; keeps the health of the tick before (the slow regen is tiny within one tick)"""
    def f():
        if not free():
            spawn(k).apply_health_damage(max(0.01, health(k) - 40.0))  # no regen meanwhile, room for the +45
            S["hp"] = health(k)
            S["seen_held"] = S.get("seen_held", False) or bool(cook(0, "bHeld"))
            S["max_done"] = max(S.get("max_done", 0.0), cook(1, "doneness"))
            return False
        S["hp_after"] = health(k)
        return True
    return f


# ---------------------------------------------------------------- 1) the client starts

def s_start():
    T.check("the grill is in the map on both machines", grill(0) is not None and grill(1) is not None)
    give_meat(1, 3)
    give_meat(0, 2)
    spawn(1).apply_health_damage(70.0)
    stand_at(1, V(110, 0, 100))
    stand_at(0, V(-100, 60, 100))


def s_cook():
    S["meat"] = meat_count()
    S["flips"] = [grill(k).get_editor_property("local_flips_seen") for k in (0, 1)]
    interact(1)


def c_open():
    T.check("the cooking screen is open on the client", screen(1) is not None, str(state(1)))
    T.check("no screen on the host", screen(0) is None)
    T.check("one fish meat was taken", meat_count() == S["meat"] - 1, "%d -> %d" % (S["meat"], meat_count()))
    T.check("the server runs its own copy of the rules", str(spawn(1).get_tactile_component().debug_server_task_state()) != "",
            str(spawn(1).get_tactile_component().debug_server_task_state()))
    T.check("the grill is in use on both machines", cook(0, "bActive") and cook(1, "bActive"))
    m = grill_meat(0)
    T.check("the host sees the meat on the grill", m is not None and m.is_visible())
    interact(0)  # the host tries to take over


def c_not_taken():
    T.check("the host's [E] does not take over the grill", cook(0, "cook") == spawn(1) and screen(0) is None)
    T.check("the host kept its meat", meat_count(0) == 2, str(meat_count(0)))
    T.check("the meat cooks on the server", cook(0, "doneness") > 0.02, "%.3f" % cook(0, "doneness"))
    T.check("smoke rises on the host", grill(0).get_editor_property("local_smoke_puffs") > 0)
    screen(1).debug_set_bot(True)


# ---------------------------------------------------------------- 2) the bot wins

def flipped():
    return cook(0, "side") == 1


def c_flipped():
    T.check("the host saw the flip", grill(0).get_editor_property("local_flips_seen") > S["flips"][0])
    T.check("the side that looks up is golden", 0.7 <= cook(0, "top_doneness") <= 1.05, "%.2f" % cook(0, "top_doneness"))
    T.shot(0, "world_meat_second_side")


def c_won():
    comp = spawn(1).get_tactile_component()
    out, grade = comp.get_editor_property("last_task_outcome"), comp.get_editor_property("last_task_grade")
    T.check("the server's rules: done well, both sides golden", out == 1 and grade == 2, "outcome %d grade %d" % (out, grade))
    T.check("the station took that grade", grill(0).get_editor_property("last_server_grade") == 2)
    T.check("healed 45 on the server", abs(S["hp_after"] - S["hp"] - 45) < 1.0, "+%.1f" % (S["hp_after"] - S["hp"]))
    T.check("the meat was lifted on the way (others see it)", S.get("seen_held", False))
    T.check("the doneness reached the client's copy of the station", S.get("max_done", 0) > 0.6, "%.2f" % S.get("max_done", 0))
    T.check("the session ended on the server", comp.get_active_station() is None)


def c_same():
    st = state(1)
    T.check("the client's copy reached the same result and shows the card", len(st) >= 5 and st[2] == 1 and st[3] == 2 and st[4] == 1, str(st))


def screen_gone():
    return screen(1) is None


# ---------------------------------------------------------------- 3) coal

def s_coal():
    S["meat"] = meat_count()
    spawn(1).apply_health_damage(40.0)
    interact(1)


def c_coal():
    comp = spawn(1).get_tactile_component()
    T.check("left alone: coal, it ended by itself", comp.get_editor_property("last_task_outcome") == 2
            and grill(0).get_editor_property("last_server_grade") == 0)
    T.check("coal heals only 5", abs(S["hp_after"] - S["hp"] - 5) < 1.0, "+%.1f" % (S["hp_after"] - S["hp"]))
    T.check("and the meat is eaten", meat_count() == S["meat"] - 1)


# ---------------------------------------------------------------- 4) stepping back

def s_cancel_start():
    S["meat"] = meat_count()
    S["grade"] = grill(0).get_editor_property("last_server_grade")
    interact(1)


def s_cancel():
    T.check("the screen is open before stepping back", screen(1) is not None and not free())
    S["hp"] = health()
    later(tactile(1), "LocalRequestEnd")


def c_cancelled():
    T.check("stepping back closes the screen", screen(1) is None)
    T.check("and frees the grill on both machines", free() and not cook(1, "bActive"))
    T.check("the meat is not given back, nothing is healed", meat_count() == S["meat"] - 1 and health() - S["hp"] < 4.0,
            "meat %d -> %d, %+.1f" % (S["meat"], meat_count(), health() - S["hp"]))


# ---------------------------------------------------------------- 5) the host plays (pictures)

def s_host():
    stand_at(0, V(110, 0, 100))
    stand_at(1, V(-160, 160, 100))


def s_host_cook():
    interact(0)


def s_host_bot():
    T.check("the screen opens on the host too", screen(0) is not None)
    T.shot(0, "screen_start")
    if screen(0):
        screen(0).debug_set_bot(True)


steps = [
    (3.0, s_start), (1.0, s_cook),
    ("until", 4.0, lambda: screen(1) is not None, "the client's screen is open"), (0.8, c_open), (1.5, c_not_taken),
    ("until", 25.0, flipped, "first side flipped"), (1.0, c_flipped),
    ("until", 25.0, watch_free(), "served"), (0.1, c_won), (1.6, c_same),
    ("until", 8.0, screen_gone, "the screen closed by itself"),
    (0.5, s_coal), ("until", 4.0, lambda: not free(), "second cook"), (12.0, lambda: T.shot(0, "world_meat_burning")),
    ("until", 25.0, watch_free(), "coal"), (0.1, c_coal), ("until", 10.0, screen_gone, "the screen closed after the coal"),
    (0.5, s_cancel_start), ("until", 4.0, lambda: screen(1) is not None, "third cook"), (1.5, s_cancel), (1.0, c_cancelled),
    (0.5, s_host), (0.5, s_host_cook), (1.5, s_host_bot), (6.0, lambda: T.shot(0, "screen_cooking")),
    ("until", 25.0, flipped, "the host's flip"), (0.3, lambda: T.shot(0, "screen_flip")),
    (3.0, lambda: T.shot(0, "screen_second_side")),
    ("until", 25.0, free, "the host's meat served"), (1.8, lambda: T.shot(0, "screen_result")), (1.0, lambda: None),
]
T.run("g22_cooking", steps)

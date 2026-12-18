# Rocket Yard - G-25: smelting with one key. 2 player PIE (listen server + 1 client).
#   1) The CLIENT (with iron ore) presses [E] at the bellows: no screen, one ore goes in and melts by itself; the host
#      adds its own ore, which waits in line; the fire rises and the bellows pump on both machines.
#   2) Each one gets 1 MetalSupport for the own ore, 6 s each; the pour plays on both machines.
#   3) The loader walks off: the metal waits in the furnace, both machines see it, the host's [E] takes it.
#   4) A full basket: the metal waits; [E] does not take it until there is room. Nothing is lost.
#   5) A disconnected owner is the same as an ore without an owner (Debug_QueueOre): the metal waits.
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


def furnace(k):
    """The same furnace on both machines: the one nearest to the server's first one"""
    at = T.actors(0, unreal.SmeltingFurnace)[0].get_actor_location()
    return min(T.actors(k, unreal.SmeltingFurnace), key=lambda a: (a.get_actor_location() - at).length())


def fp(k, name):
    return furnace(k).get_editor_property(name)


def bellows(k):
    return furnace(k).get_bellows()


def count(k, item):
    return spawn(k).get_stash_component().count_item(False, item)


def give(k, item, name, n):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", item)
    it.set_editor_property("display_name", name)
    it.set_editor_property("quantity", n)
    spawn(k).get_stash_component().add_legal_item(it)


def stand_at(k, forward):
    f = furnace(0)
    at = f.get_actor_location() + f.get_actor_forward_vector() * forward + V(0, 0, 100)
    spawn(k).set_actor_location(at, False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 64), f.get_actor_location() + V(0, 0, 100))
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def interact(k, target=None):
    later(target or furnace(0), "Interact %s" % spc(k).get_path_name())


def no_screen():
    return all(T.pawn(k).get_tactile_component().get_task_screen() is None for k in (0, 1))


def idle():
    return fp(0, "queued_iron_ore") == 0


def counters():
    return [(fp(k, "local_pours_shown"), fp(k, "local_smelt_done_fx")) for k in (0, 1)]


def watch_idle():
    """Until nothing melts; remembers what the client's machine showed meanwhile"""
    if idle():
        return True
    S["heat"] = max(S.get("heat", 0.0), fp(1, "heat"))
    S["light"] = max(S.get("light", 0.0), furnace(1).get_fire_light_intensity())
    S["progress"] = max(S.get("progress", 0.0), furnace(1).get_smelt_progress())
    return False


# ---------------------------------------------------------------- 1) both load

def s_come():
    T.check("the furnace is in the map on both machines", bool(T.actors(0, unreal.SmeltingFurnace)) and bool(T.actors(1, unreal.SmeltingFurnace)))
    stand_at(1, 170.0)   # the cave wakes its props then; the bellows may move off a crate
    stand_at(0, 250.0)


def s_start():
    T.check("melting takes 6 s", abs(fp(0, "smelt_duration_sec") - 6.0) < 0.01, "%.1f" % fp(0, "smelt_duration_sec"))
    T.check("the bellows stands by the furnace on both machines", bellows(0) is not None and bellows(1) is not None)
    give(1, "IronOre", "Demir Cevheri", 3)
    give(0, "IronOre", "Demir Cevheri", 2)
    b = bellows(0)
    spawn(1).set_actor_location(b.get_actor_location() - b.get_actor_forward_vector() * 115.0 + V(0, 0, 95), False, True)
    S["ore"] = [count(k, "IronOre") for k in (0, 1)]
    S["metal"] = [count(k, "MetalSupport") for k in (0, 1)]
    S["fx"], S["strokes"] = counters(), [bellows(k).get_editor_property("local_pump_strokes") for k in (0, 1)]
    S["light0"] = furnace(1).get_fire_light_intensity()
    interact(1, b)


def c_loaded():
    T.check("[E] at the bellows: no screen, one ore in", no_screen() and fp(0, "queued_iron_ore") == 1 and count(1, "IronOre") == S["ore"][1] - 1,
            "in %d, ore %d -> %d" % (fp(0, "queued_iron_ore"), S["ore"][1], count(1, "IronOre")))
    interact(0)


def c_line():
    T.check("the host's ore waits in line", fp(0, "queued_iron_ore") == 2 and fp(1, "queued_iron_ore") == 2 and count(0, "IronOre") == S["ore"][0] - 1)


# ---------------------------------------------------------------- 2) each gets the own metal

def c_first():
    T.check("the client has its metal, the host not yet", count(1, "MetalSupport") == S["metal"][1] + 1 and count(0, "MetalSupport") == S["metal"][0])


def c_both():
    T.check("then the host has its own", count(0, "MetalSupport") == S["metal"][0] + 1 and count(1, "MetalSupport") == S["metal"][1] + 1
            and fp(0, "ready_metal_supports") == 0)
    T.check("the fire rose on the client's machine (heat %.2f, light %.0f -> %.0f, melted %.2f)" % (S["heat"], S["light0"], S["light"], S["progress"]),
            S["heat"] > 0.6 and S["light"] > S["light0"] * 1.8 and S["progress"] > 0.5)
    strokes = [bellows(k).get_editor_property("local_pump_strokes") - S["strokes"][k] for k in (0, 1)]
    T.check("the bellows pumped on both machines", min(strokes) >= 1, "strokes %s" % strokes)


def c_pours():
    now = counters()
    T.check("two pours on both machines", all(now[k][i] == S["fx"][k][i] + 2 for k in (0, 1) for i in (0, 1)), "%s -> %s" % (S["fx"], now))
    f = furnace(0)
    T.capture(0, f.get_actor_location() + f.get_actor_forward_vector() * 260.0 + V(0, 0, 150), f.get_actor_location() + V(0, 0, 60), "world_pour_host", hide=[T.pawn(0)])


# ---------------------------------------------------------------- 3) the loader walks off

def s_walk():
    S["metal"] = [count(k, "MetalSupport") for k in (0, 1)]
    interact(1)


def s_walk_off():
    T.check("the ore is in", fp(0, "queued_iron_ore") == 1)
    stand_at(1, 1200.0)


def c_waits():
    T.check("the metal waits, both machines see it", fp(0, "ready_metal_supports") == 1 and fp(1, "ready_metal_supports") == 1
            and count(1, "MetalSupport") == S["metal"][1])
    interact(0)


def c_host_took():
    T.check("the host's [E] takes it, no ore used", fp(0, "ready_metal_supports") == 0 and count(0, "MetalSupport") == S["metal"][0] + 1 and idle())


# ---------------------------------------------------------------- 4) a full basket

def s_full():
    stash = spawn(0).get_stash_component()
    stash.set_editor_property("legal_basket", [])
    give(0, "IronOre", "Demir Cevheri", 2)
    for i in range(11):
        give(0, "TestItem%d" % i, "Test %d" % i, 1)
    interact(0)


def c_full():
    T.check("a full basket: the metal waits", fp(0, "ready_metal_supports") == 1 and count(0, "MetalSupport") == 0)
    interact(0)


def c_still_full():
    T.check("[E] with a full basket leaves it there", fp(0, "ready_metal_supports") == 1 and count(0, "MetalSupport") == 0 and count(0, "IronOre") == 1)
    spawn(0).get_stash_component().set_editor_property("legal_basket", [])
    later(furnace(0), "Interact %s" % spc(0).get_path_name(), 0.4)


def c_taken():
    T.check("with room [E] takes it", fp(0, "ready_metal_supports") == 0 and count(0, "MetalSupport") == 1)


# ---------------------------------------------------------------- 5) nobody's ore

def s_nobody():
    furnace(0).debug_queue_ore(2)


def c_nobody():
    T.check("metal without an owner waits here, both bars", fp(0, "ready_metal_supports") == 2, str(fp(0, "ready_metal_supports")))


steps = [
    (3.0, s_come), (4.0, s_start), (0.8, c_loaded), (0.8, c_line),
    ("until", 8.0, lambda: watch_idle() or fp(0, "queued_iron_ore") == 1, "the first ore melted"), (0.1, c_first),
    ("until", 8.0, watch_idle, "the second ore melted"), (0.1, c_both), (1.2, c_pours),
    (0.5, s_walk), (1.0, s_walk_off), ("until", 8.0, idle, "melted without its player"), (0.8, c_waits), (0.8, c_host_took),
    (0.5, s_full), (1.0, lambda: None), ("until", 8.0, idle, "melted with a full basket"), (0.5, c_full), (0.5, c_still_full), (1.0, c_taken),
    (0.5, s_nobody), ("until", 14.0, idle, "two ores melted"), (0.3, c_nobody),
]
T.run("g22_smelting", steps)

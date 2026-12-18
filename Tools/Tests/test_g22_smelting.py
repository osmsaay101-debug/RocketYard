# Rocket Yard - G-22: smelting on the 2D task screen. 2 player PIE (listen server + 1 client).
#   1) The CLIENT (with iron ore) presses [E] at the bellows: the smelting screen opens on its machine only, one ore is
#      taken, the host's [E] does not take the furnace over.
#   2) The rules' bot plays on the client: the others see the heat rise and the bellows pump, the server's copy reaches
#      the same result, 1 MetalSupport is in the client's basket, the pour played on both machines.
#   3) Stepping back in the middle gives the ore back to the basket; an ore queued in the furnace goes back to the queue.
#   4) Too hot for too long: the crucible cracks, the ore is lost, everyone sees the crack.
#   5) The HOST plays once with a full basket, for the screenshots: the metal waits in the furnace, [E] takes it.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}
MELT_SEC = 6.0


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


def free():
    return fp(0, "worker") is None


def counters():
    return [(fp(k, "local_pours_shown"), fp(k, "local_smelt_done_fx"), fp(k, "local_crack_fx")) for k in (0, 1)]


def watch_free():
    """Until the furnace is free; remembers what both machines showed meanwhile"""
    if free():
        return True
    S["heat"] = max(S.get("heat", 0.0), fp(1, "heat"))
    S["light"] = max(S.get("light", 0.0), furnace(1).get_fire_light_intensity())
    S["progress"] = max(S.get("progress", 0.0), fp(1, "smelt_progress"))
    for k in (0, 1):
        b = bellows(k)
        S["pumped%d" % k] = S.get("pumped%d" % k, False) or bool(b and b.get_editor_property("pumping"))
    return False


# ---------------------------------------------------------------- 1) the client starts

def s_come():
    T.check("the furnace is in the map on both machines", bool(T.actors(0, unreal.SmeltingFurnace)) and bool(T.actors(1, unreal.SmeltingFurnace)))
    stand_at(1, 170.0)   # the cave wakes its props then; the bellows may move off a crate
    stand_at(0, 250.0)


def s_start():
    f = furnace(0)
    S["melt_sec"] = f.get_editor_property("smelt_duration_sec")
    T.check("melting takes 13 s in the band, as in the concept", abs(S["melt_sec"] - 13.0) < 0.01, "%.1f" % S["melt_sec"])
    T.check("the bellows stands by the furnace on both machines", bellows(0) is not None and bellows(1) is not None)
    f.set_editor_property("smelt_duration_sec", MELT_SEC)
    give(1, "IronOre", "Demir Cevheri", 3)
    b = bellows(0)
    back = b.get_actor_location() - b.get_actor_forward_vector() * 115.0 + V(0, 0, 95)
    spawn(1).set_actor_location(back, False, True)
    S["ore"], S["metal"] = count(1, "IronOre"), count(1, "MetalSupport")
    S["fx"], S["strokes"] = counters(), [bellows(k).get_editor_property("local_pump_strokes") for k in (0, 1)]
    S["light0"] = furnace(1).get_fire_light_intensity()
    interact(1, b)


def c_open():
    T.check("[E] at the bellows opens the smelting screen on the client", screen(1) is not None, str(state(1)))
    T.check("no screen on the host", screen(0) is None)
    T.check("one ore was taken", count(1, "IronOre") == S["ore"] - 1, "%d -> %d" % (S["ore"], count(1, "IronOre")))
    T.check("the furnace is the client's on both machines", fp(0, "worker") == spawn(1) and fp(1, "worker") == T.pawn(1))
    T.check("the server runs its own copy of the rules", str(spawn(1).get_tactile_component().debug_server_task_state()) != "",
            str(spawn(1).get_tactile_component().debug_server_task_state()))
    interact(0)


def c_not_taken():
    T.check("the host's [E] does not take the furnace over", fp(0, "worker") == spawn(1) and screen(0) is None)
    if screen(1):
        screen(1).debug_set_bot(True)


# ---------------------------------------------------------------- 2) the bot wins

def c_won():
    c = spawn(1).get_tactile_component()
    T.check("the bot's bar is good on the server", c.get_editor_property("last_task_outcome") == 1, str(c.get_editor_property("last_task_outcome")))
    T.check("1 Metal Destek in the client's basket, no more ore used",
            count(1, "MetalSupport") == S["metal"] + 1 and count(1, "IronOre") == S["ore"] - 1 and fp(0, "ready_metal_supports") == 0,
            "metal %d -> %d, ore %d, waiting %d" % (S["metal"], count(1, "MetalSupport"), count(1, "IronOre"), fp(0, "ready_metal_supports")))
    T.check("the fire followed the game on the client's machine (heat up to %.2f, light %.0f -> %.0f, melted %.2f)" % (S["heat"], S["light0"], S["light"], S["progress"]),
            S["heat"] > 0.45 and S["light"] > S["light0"] * 1.8 and S["progress"] > 0.5)
    strokes = [bellows(k).get_editor_property("local_pump_strokes") - S["strokes"][k] for k in (0, 1)]
    T.check("the bellows pumped on both machines", S.get("pumped0") and S.get("pumped1") and min(strokes) >= 1, "strokes %s" % strokes)


def c_same():
    st = state(1)
    T.check("the client's copy reached the same result", len(st) >= 4 and st[2] == 1, str(st))
    now = counters()
    T.check("the pour and the ring played once on both machines", all(now[k][i] == S["fx"][k][i] + 1 for k in (0, 1) for i in (0, 1)), "%s -> %s" % (S["fx"], now))
    f = furnace(0)
    T.capture(0, f.get_actor_location() + f.get_actor_forward_vector() * 260.0 + V(0, 0, 150), f.get_actor_location() + V(0, 0, 60), "world_pour_host", hide=[T.pawn(0)])


# ---------------------------------------------------------------- 3) stepping back

def s_again():
    S["ore"] = count(1, "IronOre")
    interact(1)


def s_cancel():
    T.check("the screen is open and the ore taken before stepping back", screen(1) is not None and count(1, "IronOre") == S["ore"] - 1)
    later(tactile(1), "LocalRequestEnd")


def c_cancelled():
    T.check("stepping back closes the screen and frees the furnace on both machines", screen(1) is None and free() and fp(1, "worker") is None)
    T.check("the ore is back in the basket", count(1, "IronOre") == S["ore"] and fp(0, "queued_iron_ore") == 0,
            "ore %d, queued %d" % (count(1, "IronOre"), fp(0, "queued_iron_ore")))
    furnace(0).debug_queue_ore(1)
    interact(1)


def s_cancel_queue():
    T.check("a queued ore is used first", screen(1) is not None and fp(0, "queued_iron_ore") == 0 and count(1, "IronOre") == S["ore"])
    later(tactile(1), "LocalRequestEnd")


def c_cancelled_queue():
    T.check("and goes back to the queue", free() and fp(0, "queued_iron_ore") == 1 and count(1, "IronOre") == S["ore"])


# ---------------------------------------------------------------- 4) the crucible cracks

def s_crack():
    f = furnace(0)
    S["band"] = [f.get_editor_property(n) for n in ("heat_band_min", "heat_band_max", "overheat_crack_sec")]
    for n, v in (("heat_band_min", 0.05), ("heat_band_max", 0.12), ("overheat_crack_sec", 1.0)):
        f.set_editor_property(n, v)   # the fire starts above this band: too hot at once
    S["fx"], S["metal"] = counters(), count(1, "MetalSupport")
    interact(1)


def c_cracked():
    c = spawn(1).get_tactile_component()
    T.check("too hot for too long: lost on the server", c.get_editor_property("last_task_outcome") == 2)
    T.check("the ore is gone, no metal", fp(0, "queued_iron_ore") == 0 and count(1, "IronOre") == S["ore"] and count(1, "MetalSupport") == S["metal"])
    for n, v in zip(("heat_band_min", "heat_band_max", "overheat_crack_sec"), S["band"]):
        furnace(0).set_editor_property(n, v)


def c_crack_seen():
    now = counters()
    T.check("the crack played on both machines, no pour", all(now[k][2] == S["fx"][k][2] + 1 and now[k][0] == S["fx"][k][0] for k in (0, 1)), "%s -> %s" % (S["fx"], now))


# ---------------------------------------------------------------- 5) the host plays (pictures), its basket is full

def s_host():
    later(tactile(1), "LocalRequestEnd")
    stand_at(0, 170.0)
    stand_at(1, 250.0)
    give(0, "IronOre", "Demir Cevheri", 2)
    basket = len(spawn(0).get_stash_component().get_editor_property("legal_basket"))
    for i in range(12 - basket):
        give(0, "TestItem%d" % i, "Test %d" % i, 1)
    S["metal"] = count(0, "MetalSupport")
    interact(0)


def s_host_bot():
    T.check("the screen opens on the host too", screen(0) is not None)
    T.shot(0, "screen_start")
    if screen(0):
        screen(0).debug_set_bot(True)


def c_waits():
    T.check("a full basket: the metal waits in the furnace", fp(0, "ready_metal_supports") == 1 and count(0, "MetalSupport") == S["metal"],
            "waiting %d" % fp(0, "ready_metal_supports"))


def c_waits_client():
    T.check("the client sees it waiting", fp(1, "ready_metal_supports") == 1)


def s_collect():
    T.shot(0, "screen_result")
    later(tactile(0), "LocalRequestEnd")
    interact(0, furnace(0))


def c_collected():
    T.check("[E] takes the waiting metal first (no screen)", fp(0, "ready_metal_supports") == 0 and free())
    furnace(0).set_editor_property("smelt_duration_sec", S["melt_sec"])


def gone(k):
    return lambda: screen(k) is None


steps = [
    (3.0, s_come), (4.0, s_start),
    ("until", 4.0, lambda: screen(1) is not None, "the client's screen is open"), (0.8, c_open), (1.0, c_not_taken),
    ("until", 45.0, watch_free, "the client's bar is poured"), (0.1, c_won), (1.2, c_same),
    ("until", 25.0, gone(1), "the screen closed by itself"),
    (0.5, s_again), (1.5, s_cancel), (1.0, c_cancelled), (1.5, s_cancel_queue), (1.0, c_cancelled_queue),
    (0.5, s_crack), ("until", 4.0, lambda: not free(), "the hot smelt began"), ("until", 8.0, free, "the crucible cracked"),
    (0.1, c_cracked), (1.2, c_crack_seen), ("until", 15.0, gone(1), "the screen closed after the crack"),
    (0.5, s_host), (1.5, s_host_bot), (5.0, lambda: T.shot(0, "screen_melting")),
    ("until", 45.0, lambda: fp(0, "smelt_progress") >= 1.0, "the host's ore melted"),
    (3.0, lambda: T.shot(0, "screen_pouring")),
    ("until", 30.0, free, "the host's bar is poured"), (0.1, c_waits), (1.0, c_waits_client), (2.0, lambda: T.shot(0, "screen_cooling")),
    (4.0, s_collect), (1.0, c_collected),
]
T.run("g22_smelting", steps)

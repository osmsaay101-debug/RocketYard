# Rocket Yard - G-15: prison activities in first person. 2 player PIE (listen server + 1 client).
# Grill (cooking):
# - The client has fish meat and presses [E] at the grill: the meat goes on the grill (a tactile session, no 2D screen).
#   Everyone sees the meat on the grill and its colour moving from raw to golden; smoke rises on the client.
# - Another player's [E] while the client cooks does not take over the grill.
# - LMB at the golden moment flips the meat (everyone sees the flip); LMB again takes it off: the server grades both
#   sides, heals, eats one fish meat, and the session ends.
# - Meat left on the fire turns to coal and comes off by itself: +5 only.
# Dice:
# - At night the client bets $25: four 3D dice tumble onto the table on both machines and come to rest showing exactly
#   the faces the server rolled (read from each die's real rotation, not from the server's numbers).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}
FACE_AXES = [(1, V(0, 0, 1)), (2, V(1, 0, 0)), (3, V(0, 1, 0)), (4, V(0, -1, 0)), (5, V(-1, 0, 0)), (6, V(0, 0, -1))]


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def first(k, cls):
    found = T.actors(k, cls)
    return found[0] if found else None


def grill(k):
    return first(k, unreal.CookingSpot)


def dealer(k):
    return first(k, unreal.DiceDealer)


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def station(k):
    t = tactile(k)
    return t.get_active_station() if t else None


def meat_count():
    return spawn(1).get_stash_component().count_item(False, "FishMeat")


def health():
    return spawn(1).get_editor_property("current_health")


def give_meat(n=1):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", "FishMeat")
    it.set_editor_property("display_name", "Balik Eti")
    it.set_editor_property("quantity", n)
    spawn(1).get_stash_component().add_legal_item(it)


def stand_at(k, actor, offset):
    p = spawn(k)
    at = actor.get_actor_location() + offset
    p.set_actor_location(at, False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 64), actor.get_actor_location() + V(0, 0, 90))
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def cook_state(k):
    return grill(k).get_editor_property("cook_state")


def zone_center(k):
    c = cook_state(k)
    return c.get_editor_property("zone_start") + c.get_editor_property("zone_width") * 0.5


def grill_meat(k):
    for c in grill(k).get_components_by_class(unreal.StaticMeshComponent):
        if c.get_name() == "GrillMeat":
            return c
    return None


def look_at(k, target, back=70.0, up=45.0):
    """Puts host k's camera close to target for a readable screenshot (the pawn steps back, looks down at it)."""
    p = spawn(k)
    d = p.get_actor_location() - target
    d.z = 0.0
    d = d / max(d.length(), 1.0)
    at = target + d * back + V(0, 0, up - 64.0)
    p.set_actor_location(at, False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 64), target)
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def press(k):
    later(tactile(k), "Debug_LocalInput 0", 0.0)
    later(tactile(k), "Debug_LocalInput 1", 0.1)


# ------------------------------------------------------------------ grill

def s_start():
    T.check("the grill and the dice table are in the map on both machines",
            all(x is not None for x in (grill(0), grill(1), dealer(0), dealer(1))))
    for k in (0, 1):
        spawn(k).get_editor_property("stash_component")
    give_meat(2)
    spawn(1).apply_health_damage(70.0)
    stand_at(1, grill(0), V(110, 0, 100))
    stand_at(0, grill(0), V(-110, 60, 100))


def s_cook():
    S["meat"] = meat_count()
    S["hp"] = health()
    T.log("client meat %d, health %.0f" % (S["meat"], S["hp"]))
    later(grill(0), "Interact %s" % spc(1).get_path_name(), 0.0)


def c_on_grill():
    T.check("[E] with fish meat: the meat is on the grill (server)", cook_state(0).get_editor_property("bActive"))
    T.check("the client is in the grill session (its own tactile station is the grill)", station(1) == grill(1))
    T.check("the client sees the grill state (replicated)", cook_state(1).get_editor_property("bActive"))
    T.check("the host sees the meat on the grill too", grill_meat(0) is not None and grill_meat(0).is_visible())
    S["d0"] = grill(1).get_doneness()
    later(grill(0), "Interact %s" % spc(0).get_path_name(), 0.0)  # the host tries to take over


def c_not_taken():
    cook = cook_state(0).get_editor_property("cook")
    T.check("another player's [E] does not take over the grill", cook == spawn(1) and station(0) != grill(0))
    T.check("the meat cooks over time (client's view of the server clock)", grill(1).get_doneness() > S["d0"],
            "%.2f -> %.2f" % (S["d0"], grill(1).get_doneness()))
    T.check("smoke rises on the client", grill(1).get_editor_property("local_smoke_puffs") > 0)
    if grill_meat(0):
        look_at(0, grill_meat(0).get_world_location(), 90.0, 60.0)  # the host watches for the screenshots


def golden(k=0):
    return grill(0).get_doneness() >= zone_center(0) - 0.035


def s_flip():
    T.log("flip at doneness %.3f (zone center %.3f)" % (grill(0).get_doneness(), zone_center(0)))
    T.shot(0, "meat_golden_flip")
    press(1)


def c_flipped():
    T.check("LMB flips the meat (server: second side)", cook_state(0).get_editor_property("side") == 1)
    T.check("the client sees the flip", grill(1).get_editor_property("local_flips_seen") >= 1)
    T.check("the host sees the flip", grill(0).get_editor_property("local_flips_seen") >= 1)
    T.check("the first side was cooked right (edible or perfect)", cook_state(0).get_editor_property("first_grade") >= 1,
            "grade %d" % cook_state(0).get_editor_property("first_grade"))
    T.check("the meat has not been eaten yet", meat_count() == S["meat"])


def s_serve():
    T.log("serve at doneness %.3f (zone center %.3f)" % (grill(0).get_doneness(), zone_center(0)))
    S["hp"] = health()  # health also comes back slowly by itself: measure the jump at the moment it comes off
    press(1)


def served_watch():
    """Until the grill is free; keeps the health of the tick before (the slow regen is tiny within one tick)."""
    done = not cook_state(0).get_editor_property("bActive")
    if not done:
        S["hp"] = health()
    return done


def c_served():
    g = grill(0).get_editor_property("last_server_grade")
    T.check("LMB again takes it off: the server graded it edible or perfect", g >= 1, "grade %d" % g)
    T.check("one fish meat eaten", meat_count() == S["meat"] - 1, "%d -> %d" % (S["meat"], meat_count()))
    gain = S["hp_after"] - S["hp"]
    T.check("healed 25 or 45", abs(gain - (45 if g == 2 else 25)) < 1.0, "+%.1f" % gain)
    T.check("the grill session ended on the client", station(1) is None)
    T.check("the grill is free again", not cook_state(0).get_editor_property("bActive"))


def s_burn():
    spawn(1).apply_health_damage(50.0)  # room under the 100 cap for the +5
    S["meat"] = meat_count()
    S["hp"] = health()
    later(grill(0), "Interact %s" % spc(1).get_path_name(), 0.0)


def c_burnt():
    g = grill(0).get_editor_property("last_server_grade")
    T.check("left on the fire: coal, it came off by itself", g == 0 and not cook_state(0).get_editor_property("bActive"),
            "grade %d" % g)
    T.check("coal still eats the meat and heals only 5", meat_count() == S["meat"] - 1 and abs(S["hp_after"] - S["hp"] - 5) < 1.0,
            "meat %d -> %d, +%.1f" % (S["meat"], meat_count(), S["hp_after"] - S["hp"]))
    T.check("the session ended with it", station(1) is None)


# ------------------------------------------------------------------ dice

def s_night():
    T.gm().advance_phase()


def s_night2():
    T.gm().advance_phase()


def s_dice():
    spawn(1).get_stash_component().add_personal_coins(100)
    stand_at(1, dealer(0), V(120, 80, 100))
    stand_at(0, dealer(0), V(120, -160, 100))
    S["rolls"] = [dealer(k).get_editor_property("local_rolls_shown") for k in (0, 1)]


def s_roll():
    unreal.RYTestLibrary.send_mini_game_input_later(T.pc(1), dealer(1), 25)


def up_face(comp):
    t = comp.get_world_transform()
    up = unreal.MathLibrary.inverse_transform_direction(t, V(0, 0, 1))
    up = up / max(up.length(), 1e-4)
    return max(FACE_AXES, key=lambda f: up.dot(f[1]))[0]


def dice_meshes(k):
    out = {}
    for c in dealer(k).get_components_by_class(unreal.StaticMeshComponent):
        n = c.get_name()
        if n.startswith("Die") and not n.startswith("DiePips") and n[3:].isdigit():
            out[int(n[3:])] = c
    return [out[i] for i in sorted(out)]


def c_dice_landed():
    roll = dealer(0).get_editor_property("last_roll")
    faces = list(roll.get_editor_property("faces"))
    T.log("server rolled %s" % faces)
    T.check("the bet went through: the server rolled 4 dice", len(faces) == 4 and all(1 <= f <= 6 for f in faces))
    for k, who in ((0, "host"), (1, "client")):
        T.check("%s: the roll was shown" % who, dealer(k).get_editor_property("local_rolls_shown") > S["rolls"][k])
        dice = dice_meshes(k)
        shown = [up_face(d) for d in dice]
        T.check("%s: four dice on the table, visible" % who, len(dice) == 4 and all(d.is_visible() for d in dice),
                "%d dice" % len(dice))
        T.check("%s: the dice rest showing the server's faces (from their real rotation)" % who, shown == faces,
                "shown %s, rolled %s" % (shown, faces))
        z = [d.get_world_location().z for d in dice]
        T.check("%s: the dice rest on the table top (level)" % who, len(z) == 4 and max(z) - min(z) < 2.0, "%s" % z)


steps = [
    (3.0, s_start), (1.0, s_cook), (0.8, c_on_grill), (1.0, c_not_taken),
    ("until", 8.0, golden, "first side golden"), (0.0, s_flip), (0.6, c_flipped),
    ("until", 8.0, golden, "second side golden"), (0.0, s_serve),
    ("until", 2.0, served_watch, "meat taken off"), (0.0, lambda: S.__setitem__("hp_after", health())), (0.5, c_served),
    (1.0, s_burn), (0.6, lambda: grill_meat(0) and look_at(0, grill_meat(0).get_world_location(), 90.0, 60.0)), (2.4, lambda: T.shot(0, "meat_burning")), ("until", 8.0, served_watch, "coal came off"),
    (0.0, lambda: S.__setitem__("hp_after", health())), (0.5, c_burnt),
    (0.5, s_night), (1.0, s_night2), (1.0, s_dice), (1.0, s_roll),
    (2.6, c_dice_landed), (0.0, lambda: look_at(0, sum((d.get_world_location() for d in dice_meshes(0)), V(0, 0, 0)) / 4.0, 55.0, 40.0)),
    (0.3, lambda: T.shot(0, "dice_landed_host")),
]
T.run("g15_prison_tactile", steps)

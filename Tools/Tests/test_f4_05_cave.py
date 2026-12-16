# F4-05 - Leaving the cave does not wipe the minecart; an empty cart gives nothing; "inside" follows real positions.
# Both prisoners are teleported into the cave (no entrance crossing) -> the server loads the interior. Ore goes into
# the cart and it is pushed a bit. Both are teleported far away (not through the exit) -> the server unloads the
# interior (the cart is gone). Back inside -> the cart comes back with the same ore and progress, on both sides.
# Then: an empty cart pushed to the end gives no quota; a cart with 3 ore gives 3.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}


def portal():
    ps = T.actors(0, unreal.CaveEntrancePortalActor)
    return ps[0] if ps else None


def portal_k(k):
    ps = T.actors(k, unreal.CaveEntrancePortalActor)
    return ps[0] if ps else None


def carts(k):
    return T.actors(k, unreal.CaveMinecart)


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    return found[0] if found else None


def stone_quota():
    for e in T.gs(0).get_editor_property("daily_quotas"):
        if str(e.resource_id) == "Stone":
            return e.current_amount
    return None


def teleport_both(loc):
    unreal.RYTestLibrary.move_later(T.pawn(0), loc, 0.0)
    off = loc + unreal.Vector(0, 120, 0)
    unreal.RYTestLibrary.move_later(server_copy_of_client(), off, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), off, 0.0)


def s_setup():
    p = portal()
    T.check("map has the cave entrance", p is not None, "")
    T.log("portal %s at %s forward %s, streaming %s level %s" % (p.get_name(), p.get_actor_location(), p.get_actor_forward_vector(),
          p.get_editor_property("enable_level_streaming"), p.get_editor_property("cave_interior_level_name")))
    T.log("carts before entering: server %d client %d; inside %d loaded %s" % (len(carts(0)), len(carts(1)), p.get_inside_prisoner_count(), p.is_interior_loaded_on_server()))
    S["outside"] = T.pawn(0).get_actor_location()
    S["inside"] = p.get_actor_location() + p.get_actor_forward_vector() * 900.0 + unreal.Vector(0, 0, 150)


def s_enter():
    teleport_both(S["inside"])


def check_loaded(tag):
    def go():
        p = portal()
        T.log("%s: inside %d, interior loaded %s, carts server %d client %d" % (tag, p.get_inside_prisoner_count(), p.is_interior_loaded_on_server(), len(carts(0)), len(carts(1))))
        T.check("%s: server counts 2 inside and has the interior loaded" % tag, p.get_inside_prisoner_count() == 2 and p.is_interior_loaded_on_server(), "")
        T.check("%s: the cart exists on both sides" % tag, len(carts(0)) >= 1 and len(carts(1)) >= 1, "%d %d" % (len(carts(0)), len(carts(1))))
        T.check("%s: the client loaded the interior it stands in" % tag, portal_k(1).is_interior_loaded_on_this_client(), "")
        # F4-16: they landed on the tunnel floor (only in the interior level) instead of falling to the dorm
        views = [("server's prisoner on the server", T.pawn(0)), ("client's prisoner on the server", server_copy_of_client()),
                 ("client's prisoner on the client", T.pawn(1))]
        for label, a in views:
            loc = a.get_actor_location()
            mode = a.character_movement.movement_mode.name
            T.log("%s: %s z %.0f (teleported to z %.0f)" % (tag, label, loc.z, S["inside"].z))
            T.check("%s: %s stands on the cave floor (not fallen to the dorm)" % (tag, label),
                    mode == "MOVE_WALKING" and S["inside"].z - 200.0 < loc.z < S["inside"].z + 10.0 and abs(loc.x - S["inside"].x) < 300.0 and abs(loc.y - S["inside"].y) < 400.0, "%s z %.0f" % (mode, loc.z))
    return go


def s_fill():
    c = carts(0)[0]
    S["cart"] = c.get_name()
    c.add_ore(5)
    c.interact(T.pc(0))


def check_filled():
    c = carts(0)[0]
    S["ore"], S["progress"] = c.get_editor_property("stored_ore_count"), c.get_editor_property("track_progress")
    T.log("cart %s: %d ore, progress %.3f" % (c.get_name(), S["ore"], S["progress"]))
    T.check("cart holds 5 ore and moved a bit", S["ore"] == 5 and S["progress"] > 0, "")


def s_leave():
    teleport_both(S["outside"])


def check_unloaded():
    p = portal()
    T.log("after leaving by teleport: inside %d, loaded %s, carts server %d client %d" % (p.get_inside_prisoner_count(), p.is_interior_loaded_on_server(), len(carts(0)), len(carts(1))))
    T.check("teleported out: server counts nobody inside", p.get_inside_prisoner_count() == 0, "")
    T.check("teleported out: server unloaded the interior (the cart is gone)", not p.is_interior_loaded_on_server() and len(carts(0)) == 0, "%d carts" % len(carts(0)))
    T.check("teleported out: the client dropped the interior too", not portal_k(1).is_interior_loaded_on_this_client(), "")


def check_restored():
    for k in (0, 1):
        cs = [c for c in carts(k) if c.get_name() == S["cart"]]
        c = cs[0] if cs else None
        got = (c.get_editor_property("stored_ore_count"), round(c.get_editor_property("track_progress"), 3)) if c else None
        T.log("%s after coming back: cart %s" % (T.side(k), got))
        T.check("%s: cart is back with its 5 ore and its progress" % T.side(k), got == (S["ore"], round(S["progress"], 3)), str(got))


def push_to_end(c):
    for i in range(40):
        if c.get_editor_property("track_progress") >= 0.999 or (i > 0 and c.get_editor_property("track_progress") == 0.0):
            break
        c.interact(T.pc(0))


def s_empty():
    c = [c for c in carts(0) if c.get_name() == S["cart"]][0]
    c.set_editor_property("stored_ore_count", 0)
    S["q0"] = stone_quota()
    push_to_end(c)


def check_empty():
    c = [c for c in carts(0) if c.get_name() == S["cart"]][0]
    T.log("empty cart pushed: quota %s -> %s, progress %.2f" % (S["q0"], stone_quota(), c.get_editor_property("track_progress")))
    T.check("empty cart pushed to the end gives no quota", stone_quota() == S["q0"] and c.get_editor_property("track_progress") == 0.0, "")


def s_full():
    c = [c for c in carts(0) if c.get_name() == S["cart"]][0]
    c.add_ore(3)
    S["q1"] = stone_quota()
    push_to_end(c)


def check_full():
    T.log("cart with 3 ore pushed: quota %s -> %s" % (S["q1"], stone_quota()))
    T.check("cart with 3 ore gives 3 quota", stone_quota() == S["q1"] + 3, "")


steps = [(3.0, s_setup), (0.0, s_enter), (3.0, check_loaded("teleported in")), (0.0, s_fill), (1.0, check_filled),
         (0.0, s_leave), (3.0, check_unloaded), (0.0, s_enter), (3.5, check_loaded("back inside")), (0.0, check_restored),
         (0.0, s_empty), (0.5, check_empty), (0.0, s_full), (0.5, check_full)]
T.run("f4_05_cave", steps)

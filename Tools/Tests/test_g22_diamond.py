# Rocket Yard - G-25: the cave diamond comes out with the plain pickaxe. 2 player PIE (listen server + 1 client).
# (G-22's 2D diamond screen is gone; the file keeps its name.)
# - A find that the wall marks as a diamond after the spawn is a diamond on both machines.
# - [E] on it is no blow: no session, no screen, no hit; the axe side does nothing either.
# - Each landed swing of the pick side is one blow, the rock shrinks on the client too, both machines play the effects.
# - Blows of two prisoners add up; the last one frees the diamond. It is offered once, to the one who struck last, and
#   keeping it puts one diamond in that player's hidden stash on the server. The find is gone.
# - A plain diamond vein is spent afterwards and pays once; more swings on the spent vein give nothing.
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


def stools(k):
    return spawn(k).get_tools_component()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def count(k, box, item_id):
    items = spawn(k).get_stash_component().get_editor_property(box)
    return sum(i.quantity for i in items if str(i.item_id) == item_id)


def node():
    return S["node"]


def on_server():
    return node() in T.actors(0, unreal.CaveWorkNode)


def on_client():
    found = [x for x in T.actors(1, unreal.CaveWorkNode) if (x.get_actor_location() - S["at"]).length() < 10]
    return found[0] if found else None


def hits():
    return node().get_editor_property("diamond_hits")


def need():
    return node().get_editor_property("diamond_max_hits")


def eye(p):
    for c in p.get_components_by_class(unreal.CameraComponent):
        if c.get_name() == "FirstPersonCamera":
            return c.get_world_location()
    return p.get_actor_location() + V(0, 0, 64)


def make(k, embedded):
    def f():
        p = spawn(k)
        loc = p.get_actor_location() + p.get_actor_forward_vector() * 190 - V(0, 0, 20)
        cls = unreal.CaveEmbeddedFindActor if embedded else unreal.CaveWorkNode
        n = unreal.RYTestLibrary.spawn_actor_for_test(T.world(0), cls, loc, unreal.Rotator(0, 0, 0))
        T.check("a diamond to work on spawned", n is not None)
        if embedded:
            n.set_editor_property("find_kind", unreal.CaveEmbeddedFindKind.DIAMOND_CLUSTER)  # after the spawn, like the wall does
        else:
            n.set_editor_property("vein_mode", unreal.CaveVeinMode.PRECISION_DIAMOND)
        S["node"] = n
        S["at"] = n.get_actor_location()
        S["diamonds"] = [count(0, "secret_stash", "Diamond"), count(1, "secret_stash", "Diamond")]
    return f


def beside(k, other):
    """Puts player k next to player other, so both reach the diamond"""
    def f():
        o = spawn(other)
        unreal.RYTestLibrary.move_later(spawn(k), o.get_actor_location() + o.get_actor_right_vector() * 110, 0.0)
    return f


def aim(k):
    """The player's own view turns to the diamond (the server gets the control rotation from there)"""
    return lambda: T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye(T.pawn(k)), S["at"]))


def equip(k):
    return lambda: later(stools(k), "Server_EquipToolSlot 1")


def side_to(k, axe):
    def f():
        if stools(k).get_editor_property("pick_axe_in_axe_mode") != axe:
            later(stools(k), "Server_FlipPickAxeMode")
    return f


def blow(k):
    """One swing as the server gets it: stamina, pace and the landing trace are its own"""
    return [(0.0, aim(k)), (0.3, lambda: later(stools(k), "Server_SwingTool")), (0.8, lambda: None)]


def interact(k):
    return lambda: later(node(), "Interact %s" % spc(k).get_path_name())


def prompt(k):
    w = T.pc(k).get_top_window()
    return w if w and w.get_class().get_name().startswith("WBP_ChoicePrompt") else None


def c_kind():
    T.check("marked as a diamond after the spawn: the server treats it as one",
            node().get_editor_property("vein_mode") == unreal.CaveVeinMode.PRECISION_DIAMOND)
    c = on_client()
    T.check("the client sees a diamond too", c is not None and c.get_editor_property("find_kind") == unreal.CaveEmbeddedFindKind.DIAMOND_CLUSTER)


def c_no_session():
    T.check("[E] is no blow: no dig, no window, no hit", hits() == 0 and not node().is_tactile_dig()
            and not node().get_editor_property("is_being_mined") and T.pc(1).get_open_window_count() == 0, "%d hits" % hits())


def c_axe():
    T.check("the axe side does nothing to a diamond", hits() == 0, "%d hits" % hits())


def c_one():
    c = on_client()
    T.check("one landed swing is one blow", hits() == 1, "%d hits" % hits())
    T.check("the client has the same count", c is not None and c.get_editor_property("diamond_hits") == 1)
    T.check("the rock shrank on the client", c is not None and c.get_editor_property("station_mesh").get_editor_property("relative_scale3d").x < 1.24)
    T.check("both machines played the blow", node().get_editor_property("local_strike_fx") == 1 and c is not None and c.get_editor_property("local_strike_fx") == 1)


def c_almost():
    T.check("the blows of both prisoners add up, the diamond still sits in the rock", on_server() and hits() == need() - 1, "%d / %d" % (hits(), need()))


def c_free():
    T.check("the last blow freed it: the find is gone on the server", not on_server())
    T.check("and on the client", on_client() is None)
    T.check("only the one who struck last is asked", prompt(1) is not None and prompt(0) is None)


def c_kept():
    T.check("kept: one diamond in the client's hidden stash (server), none for the host",
            count(1, "secret_stash", "Diamond") == S["diamonds"][1] + 1 and count(0, "secret_stash", "Diamond") == S["diamonds"][0])


def c_spent():
    T.check("the plain vein is spent after the last blow", on_server() and node().get_editor_property("is_depleted"))


def c_no_second():
    T.check("a swing on the spent vein gives nothing", prompt(0) is None and count(0, "secret_stash", "Diamond") == S["diamonds"][0] + 1,
            "%d -> %d" % (S["diamonds"][0], count(0, "secret_stash", "Diamond")))


steps = [(3.0, make(1, True)), (1.0, c_kind), (0.2, beside(0, 1)), (0.5, equip(1)), (0.0, equip(0)), (0.5, side_to(0, False)),
         (0.2, interact(1)), (0.6, c_no_session), (0.0, side_to(1, True)), (0.5, lambda: None)]
steps += blow(1) + [(0.0, c_axe), (0.0, side_to(1, False)), (0.5, lambda: None)]
steps += blow(1) + [(0.0, c_one), (0.0, lambda: T.shot(1, "diamond_blow"))]
steps += blow(0) * 3 + blow(1) * 3 + [(0.0, c_almost)] + blow(1) + [(0.3, c_free)]
steps += [("until", 5.0, lambda: prompt(1) is not None, "the keep-or-hand-over question is up"),
          (0.4, lambda: later(prompt(1), "ChooseStealToStash")), (1.0, c_kept)]
# the host on a plain diamond vein
steps += [(0.3, make(0, False)), (0.5, lambda: None)] + blow(0) * 8  # DiamondMaxHits
steps += [(0.0, c_spent), ("until", 5.0, lambda: prompt(0) is not None, "host question up"),
          (0.4, lambda: later(prompt(0), "ChooseStealToStash")), (1.0, lambda: None)] + blow(0) + [(0.0, c_no_second)]
T.run("g22_diamond", steps)

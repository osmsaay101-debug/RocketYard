# F7-01 - night close-ups of the objects whose AI atlases were de-lit (rocket, ships, guard), with the player's
# flashlight on, so before/after pictures show whether a shadow painted into the texture still sits next to the shadow
# the game draws ("double shadow"). Rocket and guard: the player stands next to them with the flashlight on. Ships:
# a scene capture from the sea (out of the flashlight's reach, lit by the moon and the boats' own lights).
# Run with PIE_PLAYERS=2 (the flashlight's shadow is the local player's only).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
# shot name: start of the static mesh name (the first actor showing it is taken), distance factor of its size.
# The finished rocket is hidden until the last stage; for its picture it is shown on the host only (no game state changes).
TARGETS = [("rocket", "SM_Rocket_F", 0.9), ("boat_antique", "SM_Boat_Antique", 0.7), ("boat_rich", "SM_Boat_Rich", 0.7),
           ("boat_casino", "SM_Boat_Casino", 0.7), ("boat_weed", "SM_Boat_Weed", 0.7),
           ("boat_blackmarket", "SM_Boat_BlackMarket", 0.7), ("guard_ship", "SM_Boat_GuardShip", 0.6)]
S = {}


def find_mesh(mesh_name):
    for a in T.actors(0, unreal.Actor):
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            m = c.get_editor_property("static_mesh")
            if m and m.get_name().startswith(mesh_name) and c.is_visible():
                if a.get_editor_property("hidden"):
                    a.set_actor_hidden_in_game(False)
                return a, c
    return None, None


def frame(mesh_name, k):
    """the player stands at the object's island-centre side, size x (1 + k) from its middle (rocket)"""
    a, c = find_mesh(mesh_name)
    if not c:
        T.check("found " + mesh_name, False)
        return None
    origin, ext = a.get_actor_bounds(False)
    size = max(ext.x, ext.y, ext.z)
    to_centre = V(-origin.x, -origin.y, 0.0)
    to_centre = to_centre.normal() if to_centre.length() > 1 else V(1, 0, 0)
    eye = origin + to_centre * (size * (1.0 + k)) + V(0, 0, max(150.0, ext.z * 0.4))
    return eye, origin


def capture_from_sea(name, mesh_name):
    """ships: a scene capture 11 m off the hull on the sea side (away from the island), lit by the night only"""
    def f():
        a, c = find_mesh(mesh_name)
        if not c:
            T.check("found " + mesh_name, False)
            return
        origin, ext = a.get_actor_bounds(False)
        away = V(origin.x, origin.y, 0.0)
        away = away.normal() if away.length() > 1 else V(1, 0, 0)
        side = abs(away.x) * ext.x + abs(away.y) * ext.y
        eye = origin + away * (side + 1100.0) + V(0, 0, ext.z * 0.6 + 100.0)
        T.capture(0, eye, origin + V(0, 0, ext.z * 0.2), name)
    return f


def flashlight_on():
    tools = T.pawn(0).get_editor_property("tools_component")
    if not tools.get_editor_property("flashlight_on"):
        tools.server_toggle_flashlight()


def shoot(name, mesh_name, k):
    def f():
        fr = frame(mesh_name, k)
        if not fr:
            return
        eye, target = fr
        pawn = T.pawn(0)
        unreal.RYTestLibrary.move_later(pawn, eye - V(0, 0, 60), 0.0)
        T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, target))
        S[name] = (eye, target)
    return f


def aim(name):
    def f():
        if name in S:
            eye = T.pawn(0).get_actor_location() + V(0, 0, 60)
            T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, S[name][1]))
    return f


def guard():
    g = T.actors(0, unreal.AI_GuardPatrol)
    if not g:
        T.check("a guard", False)
        return
    g = g[0]
    g.set_editor_property("custom_time_dilation", 0.0)  # stands still for the picture
    loc = g.get_actor_location()
    eye = loc + g.get_actor_forward_vector() * 260 + V(0, 0, 40)
    unreal.RYTestLibrary.move_later(T.pawn(0), eye - V(0, 0, 60), 0.0)
    S["guard"] = (eye, loc + V(0, 0, 20))


steps = [(3.0, lambda: T.pawn(0).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)),
         (0.2, lambda: T.gm().advance_phase()), (0.5, lambda: T.gm().advance_phase()),
         (3.0, lambda: T.check("night", "NIGHT" in str(T.gs(0).get_editor_property("current_phase")))),
         (0.5, flashlight_on)]
for name, mesh, k in TARGETS:
    if name == "rocket":
        steps += [(0.5, shoot(name, mesh, k)), (1.5, aim(name)), (1.2, (lambda n: lambda: T.shot(0, n))(name))]
    else:
        steps += [(1.0, capture_from_sea(name, mesh))]
steps += [(0.5, guard), (1.0, aim("guard")), (1.0, lambda: T.shot(0, "guard"))]
steps += [(0.5, lambda: T.check("flashlight on", T.pawn(0).get_editor_property("tools_component").get_editor_property("flashlight_on"))),
          (2.0, lambda: None)]
T.run("f7_01_night_atlas", steps)

# F2-12 - Night screenshots of the places a player has to find at night: along the pier, the boats on both
# sides of it, the guard ship and the rocket site. Every view is shot twice in the same spot: once with the
# NightGuide_* lanterns hidden (before) and once with them shown (after). Also counts the lights by mobility: the
# lanterns must not add any light (movable 72 and stationary 8 before F2-12).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
TAG = "night"
V = unreal.Vector

# (name, where the player stands, what they look at)
VIEWS = [
    ("pier", V(15650, -14900, 450), V(21500, -14900, 260)),
    ("boats_from_pier_end", V(23350, -14900, 450), V(19000, -14900, 260)),
    ("boats_from_shore", V(15350, -14450, 450), V(19500, -14700, 260)),
    ("guard_ship", V(3100, -6800, 450), V(5650, -6800, 250)),
    ("rocket_site", V(-900, 10000, 450), V(-1800, 10000, 300)),
]


def count_lights():
    # F5-11 boats add their own night-look lights (NightLookLight*); F5-12 makes the strip club's 4 lights movable (they
    # sail with it). Neither is a lantern: the lanterns must add no light, so the map's other lights stay 80.
    movable = stationary = static = 0
    lantern_lights = 0
    for a in T.actors(0, unreal.Actor):
        comps = [c for c in a.get_components_by_class(unreal.LightComponent) if not c.get_name().startswith("NightLookLight")]
        if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh and \
                a.static_mesh_component.static_mesh.get_name().startswith("SM_NightGuide"):
            lantern_lights += len(comps)
        for c in comps:
            m = c.get_editor_property("mobility")
            if m == unreal.ComponentMobility.MOVABLE:
                movable += 1
            elif m == unreal.ComponentMobility.STATIONARY:
                stationary += 1
            else:
                static += 1
    T.log("lights (%s): movable %d, stationary %d, static %d" % (TAG, movable, stationary, static))
    # F7-07 removed 19 of them (light clusters merged); the check is that the lanterns still add none
    T.check("no light added: at most the 80 lights from before F2-12 (72 movable + 8 stationary), none on a lantern",
            movable + stationary + static <= 80 and lantern_lights == 0,
            "movable %d, stationary %d, static %d, on lanterns %d" % (movable, stationary, static, lantern_lights))
    S["guides"] = [a for a in T.actors(0, unreal.StaticMeshActor) if a.static_mesh_component.static_mesh and
                   a.static_mesh_component.static_mesh.get_name() in ("SM_NightGuide_LanternPost",) or
                   (a.static_mesh_component.get_material(1) and a.static_mesh_component.get_material(1).get_name() == "M_NightGuide_Glow")]
    T.check("night guide lanterns on the map", len(S["guides"]) >= 30, "%d" % len(S["guides"]))


S = {}


def show_guides(on):
    def f():
        for a in S["guides"]:
            a.set_actor_hidden_in_game(not on)
    return f


def go(view):
    name, stand, target = view

    def f():
        pawn = G.get_player_controller(T.world(0), 0).get_controlled_pawn()
        pawn.admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
        unreal.RYTestLibrary.move_later(pawn, stand, 0.0)
        T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(stand, target))
    return f


def aim(view):
    name, stand, target = view

    def f():
        eye = T.pawn(0).get_actor_location() + V(0, 0, 60)
        T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, target))
    return f


steps = [(3.0, count_lights), (0.2, lambda: T.gm().advance_phase()), (0.5, lambda: T.gm().advance_phase()),
         (3.0, lambda: T.check("night", "NIGHT" in str(T.gs(0).get_editor_property("current_phase"))))]
for v in VIEWS:
    steps += [(0.5, go(v)), (1.5, aim(v)), (0.2, show_guides(False)), (1.0, (lambda n: lambda: T.shot(0, "%s_before" % n))(v[0])),
              (0.5, show_guides(True)), (1.0, (lambda n: lambda: T.shot(0, "%s_after" % n))(v[0]))]
steps += [(2.0, lambda: None)]
T.run("f2_12_night_views", steps)

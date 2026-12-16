# F7-07 - counts every light of the night island (placed light actors and the lights inside game actors: boats, gate,
# guards, players) by mobility and by shadow, writes the full list to lights.tsv, and shoots the five F2-12 night views
# so before/after pictures can be compared. The sun and moon (directional lights) are not counted.
# Target: fewer than 20 movable lights and fewer than 8 shadow-casting ones. Run with PIE_PLAYERS=2.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
MAX_MOVABLE, MAX_SHADOW = 20, 8

# (name, where the player stands, what they look at): the F2-12 views first
VIEWS = [
    ("pier", V(15650, -14900, 450), V(21500, -14900, 260)),
    ("boats_from_pier_end", V(23350, -14900, 450), V(19000, -14900, 260)),
    ("boats_from_shore", V(15350, -14450, 450), V(19500, -14700, 260)),
    ("guard_ship", V(3100, -6800, 450), V(5650, -6800, 250)),
    ("rocket_site", V(-900, 10000, 450), V(-1800, 10000, 300)),
]
S = {}


def owner_label(c):
    a = c.get_owner()
    return (a.get_actor_label() if hasattr(a, "get_actor_label") else a.get_name()) if a else "-"


def radius(c):
    try:
        return c.get_editor_property("attenuation_radius")
    except Exception:
        return 0.0


def count_lights():
    # every light component counts, also one that is switched off right now (it may be lit at another time)
    rows, movable, shadow, total, lit = [], 0, 0, 0, 0
    for a in T.actors(0, unreal.Actor):
        for c in a.get_components_by_class(unreal.LightComponent):
            if isinstance(c, unreal.DirectionalLightComponent):
                continue  # sun and moon
            total += 1
            lit += c.is_visible() and c.get_editor_property("intensity") > 0.0
            m = T.ename(c.get_editor_property("mobility"))
            sh = bool(c.get_editor_property("cast_shadows"))
            movable += m == "MOVABLE"
            shadow += sh
            loc = c.get_world_location()
            rows.append("\t".join([owner_label(c), a.get_class().get_name(), c.get_name(), c.get_class().get_name(), m,
                                   "shadow" if sh else "-", "%.0f" % c.get_editor_property("intensity"),
                                   "%.0f" % radius(c),
                                   "%.0f %.0f %.0f" % (loc.x, loc.y, loc.z)]))
    with open(os.path.join(T.CTX["out"], "lights.tsv"), "w", encoding="utf-8") as f:
        f.write("owner\tactor class\tcomponent\ttype\tmobility\tshadow\tintensity\tradius\tlocation\n" + "\n".join(sorted(rows)) + "\n")
    T.log("lights: %d (lit at night %d), movable %d, shadow-casting %d" % (total, lit, movable, shadow))
    T.check("fewer than %d movable lights" % MAX_MOVABLE, movable < MAX_MOVABLE, "%d" % movable)
    T.check("fewer than %d shadow-casting lights" % MAX_SHADOW, shadow < MAX_SHADOW, "%d" % shadow)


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


steps = [(3.0, lambda: None), (0.2, lambda: T.gm().advance_phase()), (0.5, lambda: T.gm().advance_phase()),
         (3.0, lambda: T.check("night", "NIGHT" in str(T.gs(0).get_editor_property("current_phase")))), (0.5, count_lights)]
for v in VIEWS:
    steps += [(0.5, go(v)), (1.5, aim(v)), (1.2, (lambda n: lambda: T.shot(0, n))(v[0]))]
steps += [(2.0, lambda: None)]
T.run("f7_07_lights", steps)

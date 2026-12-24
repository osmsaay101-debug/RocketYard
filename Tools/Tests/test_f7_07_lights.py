# F7-07 - counts every light of the night island (placed light actors and the lights inside game actors: boats, gate,
# guards, players) by mobility and by shadow, writes the full list to lights.tsv, and shoots the five F2-12 night views
# so before/after pictures can be compared. The sun and moon (directional lights) are not counted.
# The project has no baked lighting (r.AllowStaticLighting=False): every light is drawn like a movable one, so the cost
# is the number of lights drawn at once. A light is drawn where it is lit and the camera is inside its MaxDrawDistance
# (F7-07 light budget, 0 = always). Target: in every one of 11 places on the island fewer than 20 lights are drawn at
# night (players' flashlights counted as switched on), and fewer than 8 lights cast shadows. Run with PIE_PLAYERS=2.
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
    ("mine_layer1", V(-1800, 3200, -160), V(-1800, 4400, -200)),   # F7-07: 5 lights per mine layer merged into 1
    ("dorm_corridor", V(12150, -16700, 640), V(12150, -18200, 600)),  # 4 corridor lights -> 2 -> 1 (with the porch)
    # the places where F7-07's second pass merged map lights (shot before and after)
    ("bridge_checkpoint", V(2600, -14300, 700), V(6600, -14400, 600)),
    ("logging_camp", V(-1200, -4600, 700), V(-2000, -3200, 650)),
    ("fishing_pier", V(-8300, -7000, 500), V(-9700, -7000, 300)),
    ("volcano_mine_door", V(-1800, -1400, 900), V(-1800, 0, 780)),
]
# more places a player stands at night: dorm yard, mine layer 1, bridge checkpoint, farm, logging camp, fishing pier
SPOTS = [(n, st) for n, st, _ in VIEWS] + [
    ("dorm_yard", V(12150, -15900, 200)), ("mine_centre", V(-1800, 3700, -150)), ("checkpoint", V(3500, -14300, 200)),
    ("farm", V(-6780, -11800, 200)), ("logging", V(-1500, -3000, 200)), ("fishing", V(-9500, -7000, 200))]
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
    T.log("light components: %d (lit at night %d), movable %d, shadow-casting %d" % (total, lit, movable, shadow))
    # F7-07 (the item's scope is Map_Island_Main.umap): light actors placed in the map, whatever their mobility
    placed = [a for a in T.actors(0, unreal.Light) if not isinstance(a, unreal.DirectionalLight)]
    T.log("light actors placed in the map: %d" % len(placed))
    T.check("fewer than %d light actors placed in the map" % MAX_MOVABLE, len(placed) < MAX_MOVABLE, "%d" % len(placed))
    # lights drawn at once at each spot
    drawn, whose = {}, {}
    for name, at in SPOTS:
        eye = at + V(0, 0, 60)
        n, whose[name] = 0, []
        for a in T.actors(0, unreal.Actor):
            if a.get_editor_property("hidden"):
                continue  # a ship out at sea: the engine draws none of a hidden actor's lights, whatever the component says
            for c in a.get_components_by_class(unreal.LocalLightComponent):
                on = isinstance(a, unreal.CH_Prisoner) or (c.is_visible() and c.get_editor_property("intensity") > 0.0)
                d = c.get_editor_property("max_draw_distance")
                if on and (d <= 0.0 or c.get_world_location().distance(eye) < d):
                    n += 1
                    whose[name].append("%s.%s" % (owner_label(c), c.get_name()))
        drawn[name] = n
    T.log("lights drawn at once: " + ", ".join("%s %d" % kv for kv in drawn.items()))
    worst = max(drawn.items(), key=lambda kv: kv[1])
    T.log("at the worst place: %s" % ", ".join(sorted(whose[worst[0]])))
    T.check("fewer than %d lights drawn at once anywhere" % MAX_MOVABLE, worst[1] < MAX_MOVABLE, "worst %s %d" % worst)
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

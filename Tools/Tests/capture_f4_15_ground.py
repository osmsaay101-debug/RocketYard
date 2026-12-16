# F4-15 - Ground textures seen from high up (tiling grid) and from medium height: whole island, the farm, a pier.
# VIEW_LABEL=before|after names the files.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector
LABEL = os.environ.get("VIEW_LABEL", "run")


def find_mesh_actor(world, mesh_part):
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        m = a.static_mesh_component.static_mesh
        if m and mesh_part in m.get_name():
            return a
    return None


def shots():
    w = T.world(0)
    hide = [T.pawn(0), T.pawn(1)]
    T.capture(0, V(-1700, -42000, 24000), V(-1700, -3000, 0), "%s_island_high" % LABEL, hide)
    T.capture(0, V(-1700, -1000, 42000), V(-1600, -1000, 0), "%s_island_top" % LABEL, hide)
    T.capture(0, V(-8000, -12000, 7000), V(-3000, -4000, 200), "%s_grass_medium" % LABEL, hide)
    T.capture(0, V(-4200, -6200, 650), V(-2600, -3600, 120), "%s_grass_low" % LABEL, hide)
    T.capture(0, V(-3000, -5000, 2600), V(-3000, -1000, 100), "%s_grass_2600" % LABEL, hide)
    # actors whose material is one of the ground materials
    want = {"M_Wood_Tex": None, "M_Farm_SoilFurrow": None, "M_Sand_Tex": None}
    for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Actor):
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            for i in range(c.get_num_materials()):
                m = c.get_material(i)
                n = m.get_name() if m else ""
                if n in want and want[n] is None and c.get_world_location().length() > 1.0:
                    want[n] = c
    for n, c in want.items():
        if c:
            o, e = c.get_owner().get_actor_bounds(False)
            T.log("%s on %s at %s (extent %s)" % (n, c.get_owner().get_name(), o, e))
            r = min(max(e.x, e.y, 600.0), 6000.0)
            T.capture(0, V(o.x - r * 1.2, o.y - r * 1.2, o.z + e.z + r * 0.8), o, "%s_%s" % (LABEL, n), hide)
    plots = T.actors(0, unreal.FarmCropPlot)
    if plots:
        c = plots[0].get_actor_location()
        T.log("farm plot at %s" % c)
        T.capture(0, V(c.x - 2500, c.y - 2500, c.z + 2200), c, "%s_farm" % LABEL, hide)
    soil = find_mesh_actor(w, "OrganicSoilField")
    if soil:
        c = soil.get_actor_location()
        T.log("soil field at %s" % c)
        T.capture(0, V(c.x - 1500, c.y - 1500, c.z + 1500), c, "%s_soil" % LABEL, hide)
    for part in ("Pier", "Dock", "Jetty"):
        pier = find_mesh_actor(w, part)
        if pier:
            c = pier.get_actor_location()
            T.log("%s at %s (%s)" % (part, c, pier.static_mesh_component.static_mesh.get_name()))
            T.capture(0, V(c.x - 900, c.y - 900, c.z + 700), c, "%s_wood_pier" % LABEL, hide)
            break


T.run("f4_15_ground_" + LABEL, [(4.0, shots), (1.5, lambda: None)])

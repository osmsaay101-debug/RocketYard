"""G-30: the dorm island costs less to draw and looks the same from near by.

  lods   plants and cliffs get their hand-made far copies (SourceArt/Art/DormIsland/LOD), props one more light step
  map    small things stop being drawn where they would be a few pixels, wind stops far away, plants thin out with distance

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/optimize_dorm_g30.py lods [mesh names]"   (then `map`)

Run it again after place_dorm_island_g29.py `import` or `map`, which put the first LODs and distances back.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_dorm_island_g29 as g29                                               # noqa: E402

base, V, EAL, DEST = g29.base, unreal.Vector, unreal.EditorAssetLibrary, g29.DEST
SRC = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../SourceArt/Art/DormIsland/LOD"))
# metres (at a 90 degree view) from which LOD 1, 2 and 3 are used; metres where the wind stops; LODs from which no shadow is cast
PLANTS = {"PalmA": ((12, 28, 75), 70, 9), "PalmB": ((12, 28, 75), 70, 9), "PalmYoung": ((7, 14, 30), 40, 9), "SeaTree": ((11, 26, 75), 70, 9),
          "ShoreBush": ((5, 10, 24), 30, 3), "Fern": ((4, 7, 15), 20, 2), "GrassTuftA": ((4, 7, 15), 18, 0), "GrassTuftB": ((4, 7, 15), 18, 0),
          "BeachGrass": ((5, 9, 18), 22, 0), "BeachVine": ((5, 9, 18), 18, 0)}
# G-187, the yard (import_dorm_garden_g187.py)
PLANTS.update({"Garden_" + k: v for k, v in {
    "TyreA": ((6, 12, 26), 25, 3), "TyreB": ((6, 12, 26), 25, 3), "Drum": ((6, 12, 26), 25, 3), "PalletBox": ((6, 12, 26), 25, 3), "WildTuft": ((5, 9, 18), 18, 2),
    "BedA": ((8, 15, 34), 25, 3), "BedB": ((8, 15, 34), 25, 3), "Hedge": ((8, 15, 34), 20, 9), "IvyA": ((8, 15, 34), 20, 3), "IvyB": ((8, 15, 34), 20, 3)}.items()})
CLIFF_FAR = 62.0                                                                  # metres from the middle of a piece
SOWN_FAR = {"GrassTuftA": 5500, "GrassTuftB": 3800, "BeachGrass": 6500, "Fern": 7000, "Rock_Pebbles": 4500, "SeaWrack": 5500, "BeachVine": 6500}
SMALL = 170.0                                                                     # a thing is drawn up to this many times its radius


def log(m):
    unreal.log_warning("VV [G30] " + m)


def radius(mesh):
    return mesh.get_bounds().sphere_radius


def screen(mesh, metres):
    return min(2.0, 16.0 / 9.0 * radius(mesh) / (metres * 100.0))


def do_lods(names):
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)

    def reduce(mesh, steps):
        o = unreal.StaticMeshReductionOptions()
        o.auto_compute_lod_screen_size = False
        o.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in steps]
        sm.set_lods(mesh, o)

    def finish(mesh, mats, screens, dark=9):
        n = sm.get_lod_count(mesh)
        for i in range(n):
            for s in range(mesh.get_num_sections(i)):
                sm.enable_section_cast_shadow(mesh, i < dark, i, s)
        sm.set_lod_screen_sizes(mesh, screens[:n])
        if len(mesh.static_materials) != mats:
            log("CHECK %s has %d material slots, had %d" % (mesh.get_name(), len(mesh.static_materials), mats))
        EAL.save_asset(mesh.get_path_name().split(".")[0], only_if_is_dirty=False)
        log("%s R %.1f m, tris %s, screen %s" % (mesh.get_name(), radius(mesh) / 100, [mesh.get_num_triangles(i) for i in range(n)], [round(q, 3) for q in sm.get_lod_screen_sizes(mesh)]))

    def far(mesh, lod):
        f = "%s/%s_LOD%d.fbx" % (SRC, mesh.get_name(), lod)
        if sm.import_lod(mesh, lod, f) != lod:
            log("CHECK import failed %s" % f)

    for short, (dist, _, dark) in PLANTS.items():
        if names and "SM_Dorm_" + short not in names:
            continue
        mesh = unreal.load_asset(DEST + "/SM_Dorm_" + short)
        mats, mat = len(mesh.static_materials), mesh.get_material(0)
        s = [1.0] + [screen(mesh, d) for d in dist]
        s[0] = max(1.0, s[1] + 0.1)
        reduce(mesh, ((1.0, s[0]), (0.6, s[1])))
        far(mesh, 2)
        far(mesh, 3)
        mesh.set_material(0, mat)
        finish(mesh, mats, s, dark)
    for n in g29.CLIFFS:
        if names and n not in names:
            continue
        mesh = unreal.load_asset(DEST + "/" + n)
        mats, mat = len(mesh.static_materials), mesh.get_material(0)
        reduce(mesh, ((1.0, 1.0),))
        far(mesh, 1)
        mesh.set_material(0, mat)
        finish(mesh, mats, [2.0, screen(mesh, CLIFF_FAR)])
    for path in EAL.list_assets(DEST, recursive=False):
        mesh = unreal.load_asset(path.split(".")[0])
        n = mesh.get_name() if isinstance(mesh, unreal.StaticMesh) else ""
        if not n.startswith("SM_Dorm_") or n[8:] in PLANTS or (names and n not in names) or not 3 <= mesh.get_num_lods() <= 4 or mesh.get_num_triangles(0) < 2500 or len(mesh.static_materials) != 1:
            continue
        steps = ((1.0, 1.0), (0.45, 0.30), (0.15, 0.11), (0.045, 0.045))
        reduce(mesh, steps)
        finish(mesh, 1, [s for _, s in steps])


def do_map(_):
    sub, world = base.load()
    n = dict(cull=0, wind=0)
    for a in sub.get_all_level_actors():
        p = a.get_actor_location()
        if isinstance(a, unreal.InstancedFoliageActor) or not (7000 < p.x < 20000 and -21500 < p.y < -11000):
            continue
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            m = c.static_mesh
            if not m:
                continue
            short = m.get_name()[8:]
            if short in PLANTS:
                c.set_editor_property("world_position_offset_disable_distance", int(PLANTS[short][1] * 100))
                n["wind"] += 1
            r = radius(m) * max(abs(q) for q in c.get_world_scale().to_tuple())
            if isinstance(a, unreal.StaticMeshActor) and m.get_path_name().startswith(DEST) and r < 130.0 and not c.get_editor_property("ld_max_draw_distance"):
                c.set_editor_property("ld_max_draw_distance", max(4500.0, r * SMALL))
                n["cull"] += 1
    for name, d in SOWN_FAR.items():
        f = unreal.load_asset(DEST + "/Foliage/FT_" + name)
        f.set_editor_property("cull_distance", unreal.Int32Interval(int(d * 0.45), d))   # they go one by one, not all at a line
        if name in PLANTS:
            f.set_editor_property("world_position_offset_disable_distance", int(PLANTS[name][1] * 100))
        EAL.save_asset(DEST + "/Foliage/FT_" + name, only_if_is_dirty=False)
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.InstancedFoliageActor):
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            name = c.static_mesh.get_name()[8:]
            d = SOWN_FAR.get(name)
            if d:
                c.set_editor_property("instance_start_cull_distance", int(d * 0.45))
                c.set_editor_property("instance_end_cull_distance", d)
                if name in PLANTS:
                    c.set_editor_property("world_position_offset_disable_distance", int(PLANTS[name][1] * 100))
    log("%s, saved %s" % (n, unreal.EditorLoadingAndSavingUtils.save_map(world, base.MAP)))


if __name__ == "__main__":
    args = sys.argv[1:]
    {"lods": do_lods, "map": do_map}[next(a for a in args if a in ("lods", "map"))]([a for a in args if a.startswith("SM_")])

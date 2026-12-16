# F4-14 - Ore shrinks on the client as it is hit; the mine makes no point light per cell.
# The server hits the first ore boulder of the voxel mine twice (HandlePickaxeHit on OreBlockISM, as a pickaxe does).
# After each hit the boulder's scale must drop on the server and, through replicated CellHealth, on the client.
# Then both worlds are searched for point lights on the mine grid (there used to be one per finished shoring cell).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
GRID = 9
SLICES = 4


def grid(k):
    gs = T.actors(k, unreal.VoxelMineGrid)
    return gs[0] if gs else None


def ore_cells(g):
    """Ore cells that have a visible boulder, in cell index order (the order of OreBlockISM's instances)."""
    out = []
    for s in range(SLICES):
        for y in range(GRID):
            for x in range(GRID):
                if g.is_cell_ore_at(s, x, y):
                    sc = g.get_ore_instance_scale_at(s, x, y)
                    if sc > 0:
                        out.append(((s, x, y), sc))
    return out


def s_setup():
    g0, g1 = grid(0), grid(1)
    T.check("voxel mine on server and client", g0 is not None and g1 is not None)
    cells = ore_cells(g0)
    T.check("server has ore boulders", len(cells) > 0, "%d" % len(cells))
    S["cell"] = cells[0][0]
    S["scales"] = [(g0.get_ore_instance_scale_at(*S["cell"]), g1.get_ore_instance_scale_at(*S["cell"]))]
    T.log("cell %s scale server %.3f client %.3f" % (S["cell"], S["scales"][0][0], S["scales"][0][1]))


def hit():
    g0 = grid(0)
    ism = g0.get_editor_property("ore_block_ism")
    cells = ore_cells(g0)
    idx = [c for c, _ in cells].index(S["cell"])
    g0.handle_pickaxe_hit(T.pawn(0), ism, idx, g0.get_actor_location())


def record():
    S["scales"].append((grid(0).get_ore_instance_scale_at(*S["cell"]), grid(1).get_ore_instance_scale_at(*S["cell"])))
    T.log("after hit %d: server %.3f client %.3f" % (len(S["scales"]) - 1, S["scales"][-1][0], S["scales"][-1][1]))


def check_shrink():
    sc = S["scales"]
    for i in range(1, len(sc)):
        T.check("hit %d: boulder shrank on the server" % i, sc[i][0] < sc[i - 1][0] - 1e-3, "%.3f -> %.3f" % (sc[i - 1][0], sc[i][0]))
        T.check("hit %d: boulder shrank on the client" % i, sc[i][1] < sc[i - 1][1] - 1e-3, "%.3f -> %.3f" % (sc[i - 1][1], sc[i][1]))
        T.check("hit %d: client scale matches the server" % i, abs(sc[i][1] - sc[i][0]) < 1e-3, "%.3f vs %.3f" % (sc[i][1], sc[i][0]))
    for k in (0, 1):
        g = grid(k)
        n = len(g.get_components_by_class(unreal.PointLightComponent))
        T.check("%s: no point light on the mine grid" % ("server" if k == 0 else "client"), n == 0, "%d" % n)


T.run("f4_14_ore", [(3.0, s_setup), (0.2, hit), (1.5, record), (0.2, hit), (1.5, record), (0.2, check_shrink)])

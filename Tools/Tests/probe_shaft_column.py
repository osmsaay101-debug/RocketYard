# F4-H1 probe: everything a rider's capsule would hit going up the dug mine shaft, with the cave interior loaded.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector


def s_in():
    p = T.actors(0, unreal.CaveEntrancePortalActor)[0]
    unreal.RYTestLibrary.move_later(T.pawn(0), p.get_actor_location() + p.get_actor_forward_vector() * 900.0 + V(0, 0, 150), 0.0)


def s_dig():
    g = T.actors(0, unreal.VoxelMineGrid)[0]
    for z in (-50, -130, -210, -300, -390, -470):
        for x, y in ((0, 0), (70, 70), (70, -70), (-70, 70), (-70, -70), (0, 95), (0, -95), (95, 0), (-95, 0)):
            g.debug_pickaxe_carve_at_local(T.pawn(0), V(x, y, z))


def probe():
    e = T.actors(0, unreal.MineElevator)[0]
    c = e.get_actor_location()
    ignore = [T.pawn(0), T.pawn(1), e] + list(T.actors(0, unreal.VoxelMineGrid))
    seen = {}
    for dx in (-90, -45, 0, 45, 90):
        for dy in (-90, -45, 0, 45, 90):
            hits = unreal.SystemLibrary.capsule_trace_multi(T.world(0), V(c.x + dx, c.y + dy, -700), V(c.x + dx, c.y + dy, 900), 34.0, 88.0,
                                                            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore, unreal.DrawDebugTrace.NONE, True)
            for h in hits or []:
                t = h.to_tuple()
                a, comp = t[9], t[10]
                key = (a.get_name() if a else None, comp.get_name() if comp else None)
                lvl = a.get_outer().get_outer().get_name() if a else "?"
                mesh = comp.static_mesh.get_name() if comp and hasattr(comp, "static_mesh") and comp.static_mesh else ""
                seen.setdefault(key, []).append((dx, dy, round(t[4].z), lvl, mesh))
                break
    for k, v in seen.items():
        T.log("blocker %s %s level %s: %d of 25 columns, z %s" % (k, v[0][4], v[0][3], len(v), sorted(set(x[2] for x in v))[:6]))
    T.log("columns with no blocker: %d of 25" % (25 - sum(len(v) for v in seen.values())))


T.run("probe_shaft_column", [(3.0, s_in), (0.5, s_dig), (2.0, probe)])

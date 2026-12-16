# F4-H1 probe: where the cave interior's central hall has collision over the mine shaft footprint.
# The interior is loaded, then a line is traced up through the hall component only, on a 20 cm grid.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector


def s_in():
    p = T.actors(0, unreal.CaveEntrancePortalActor)[0]
    unreal.RYTestLibrary.move_later(T.pawn(0), p.get_actor_location() + p.get_actor_forward_vector() * 900.0 + V(0, 0, 150), 0.0)


def probe():
    hall = [a for a in T.actors(0, unreal.StaticMeshActor) if a.static_mesh_component.static_mesh and "CentralHall" in a.static_mesh_component.static_mesh.get_name()]
    e = T.actors(0, unreal.MineElevator)[0]
    c = e.get_actor_location()
    T.log("halls %s elevator %s" % ([(h.get_name(), h.get_actor_location()) for h in hall], c))
    ignore = [a for a in T.actors(0, unreal.Actor) if a != hall[0]]
    rows = []
    zs = set()
    for dy in range(180, -181, -20):
        row = ""
        for dx in range(-180, 181, 20):
            ok, hit = False, None
            hits = unreal.SystemLibrary.line_trace_multi(T.world(0), V(c.x + dx, c.y + dy, -900), V(c.x + dx, c.y + dy, 600),
                                                         unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore, unreal.DrawDebugTrace.NONE, True)
            for h in hits or []:
                t = h.to_tuple()
                if t[9] == hall[0]:
                    ok = True
                    zs.add(round(t[4].z))
                    break
            row += "#" if ok else "."
        rows.append(row)
    T.log("hall collision over the shaft (x -180..180 left to right, y +180 top), # = hit:")
    for r in rows:
        T.log("  " + r)
    T.log("hit heights %s" % sorted(zs)[:30])


T.run("probe_hall_grid", [(3.0, s_in), (3.0, probe)])

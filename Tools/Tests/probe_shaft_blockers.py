# Probe: what blocks the mine shaft above the elevator cage, before and after the cave interior level is loaded.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector


def probe(tag):
    def go():
        w = T.world(0)
        p = T.actors(0, unreal.CaveEntrancePortalActor)[0]
        T.log("%s: interior loaded on server %s" % (tag, p.is_interior_loaded_on_server()))
        for (x, y) in ((-1845, 3655), (-1755, 3745), (-1800, 3700)):
            hits = unreal.SystemLibrary.capsule_trace_multi(w, V(x, y, -150), V(x, y, 700), 34.0, 88.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                            False, [T.pawn(0)], unreal.DrawDebugTrace.NONE, True)
            for h in hits or []:
                t = h.to_tuple()
                a = t[9] if len(t) > 9 else None
                comp = t[10] if len(t) > 10 else None
                lvl = a.get_outer().get_outer().get_name() if a else "?"
                T.log("  %s (%d,%d): hit z %.0f %s [%s] level %s blocking %s" % (tag, x, y, t[4].z, a.get_actor_label() if a else None,
                      comp.get_name() if comp else None, lvl, t[0]))
    return go


def s_in():
    p = T.actors(0, unreal.CaveEntrancePortalActor)[0]
    loc = p.get_actor_location() + p.get_actor_forward_vector() * 900.0 + V(0, 0, 150)
    unreal.RYTestLibrary.move_later(T.pawn(0), loc, 0.0)


T.run("probe_shaft", [(3.0, probe("before")), (0.0, s_in), (3.0, probe("after interior load"))])

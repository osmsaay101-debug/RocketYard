# F5-12 probe: each voyaging boat's mooring and its trip path sampled for land and pier under the hull
import os, sys, math, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector


def owners():
    return list(T.actors(0, unreal.PirateBoatBase)) + list(T.actors(0, unreal.GuardShipBase))


def hits_at(world, x, y, top, bottom):
    out = []
    for h in (unreal.SystemLibrary.line_trace_multi(world, V(x, y, top), V(x, y, bottom), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True) or []):
        t = h.to_tuple()
        a, c = t[9], t[10]
        mesh = c.static_mesh.get_name() if c and hasattr(c, "static_mesh") and c.static_mesh else (c.get_name() if c else "?")
        out.append((a.get_name() if a else "?", mesh, round(t[4].z)))
    return out


def f():
    world = T.world(0)
    water = unreal.SeaWaterLibrary.get_sea_level_z(world)
    T.log("sea level %.1f" % water)
    for o in owners():
        v = o.voyage
        lead = v.get_lead_boat_actor()
        mt = v.get_moored_transform()
        m = mt.translation
        mesh = lead.static_mesh_component.static_mesh.get_name() if lead and isinstance(lead, unreal.StaticMeshActor) else "?"
        orig, ext = lead.get_actor_bounds(False) if lead else (V(), V())
        T.log("BOAT %s state %s mesh %s moored (%d,%d,%d) yaw %.0f bounds ext (%d,%d,%d)" % (o.get_name(), T.ename(v.get_voyage_state()), mesh, m.x, m.y, m.z, mt.rotation.rotator().yaw, ext.x, ext.y, ext.z))
        for arriving in (True, False):
            for i in range(0, 11):
                p = v.get_path_pose(arriving, i / 10.0)
                l = p.translation
                hs = hits_at(world, l.x, l.y, water + 3000, water - 400)
                T.log("  %s a=%.1f (%d,%d) yaw %.0f hits %s" % ("ARR" if arriving else "LEA", i / 10.0, l.x, l.y, p.rotation.rotator().yaw, hs[:4]))
    T.check("probe", True)


T.run("probe_f5_12_routes", [(3.0, f)])

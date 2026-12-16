import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector
def go():
    w = T.world(0)
    for x, y in ((3000, -14400), (2000, -15000), (1000, -14000), (2500, -16500), (0, -15500), (-1500, -14500)):
        s = V(x, y, 5000)
        hits = unreal.SystemLibrary.line_trace_multi(w, s, V(x, y, -5000), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        for h in (hits or [])[:2]:
            t = h.to_tuple()
            c = t[10]
            mats = [c.get_material(i).get_path_name() for i in range(c.get_num_materials()) if c.get_material(i)]
            T.log("PT %d,%d hit z %.0f actor %s mesh %s mats %s" % (x, y, t[4].z, t[9].get_name(), c.static_mesh.get_name() if hasattr(c, "static_mesh") and c.static_mesh else None, mats))
    for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.StaticMeshActor):
        m = a.static_mesh_component.static_mesh
        if m and ("Dorm" in m.get_name() and ("Grass" in m.get_name() or "Ground" in m.get_name() or "Island" in m.get_name())):
            o, e = a.get_actor_bounds(False)
            mats = [a.static_mesh_component.get_material(i) for i in range(a.static_mesh_component.get_num_materials())]
            T.log("ACT %s mesh %s at %s ext %s mats %s" % (a.get_name(), m.get_name(), o, e, [x.get_path_name() if x else None for x in mats]))
            for fx, fy in ((0, 0), (0.5, 0.5), (-0.5, 0.3), (0.3, -0.6)):
                s = V(o.x + fx * e.x, o.y + fy * e.y, o.z + e.z + 3000)
                hits = unreal.SystemLibrary.line_trace_multi(w, s, V(s.x, s.y, s.z - 20000), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
                for h in (hits or [])[:3]:
                    t = h.to_tuple()
                    c = t[10]
                    mat = None
                    try:
                        mat = c.get_material(0).get_path_name()
                    except Exception:
                        pass
                    T.log("  hit at %s actor %s comp %s mat0 %s" % (t[4], t[9].get_name() if t[9] else None, c.get_name() if c else None, mat))
T.run("probe_dorm_ground", [(3.0, go), (0.5, lambda: None)])

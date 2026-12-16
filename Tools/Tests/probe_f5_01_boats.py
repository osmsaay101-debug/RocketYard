# F5-01 probe: boat models near the dorm pier, the GuardShip actor, the night traders
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

def s():
    for b in T.actors(0, unreal.PirateBoatBase):
        l = b.get_actor_location()
        T.log("TRADER %s (%.0f,%.0f,%.0f) yaw %.0f" % (b.get_name(), l.x, l.y, l.z, b.get_actor_rotation().yaw))
    for a in T.actors(0, unreal.Actor):
        tags = [str(t) for t in a.tags]
        n = a.get_name()
        mesh = ""
        if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh:
            mesh = a.static_mesh_component.static_mesh.get_name()
        if "GuardShip" in tags or "Guard" in n and "Ship" in n or any(k in mesh.lower() for k in ("boat", "ship", "yacht", "tekne")):
            l = a.get_actor_location()
            o, e = a.get_actor_bounds(False)
            T.log("ACTOR %s mesh %s tags %s (%.0f,%.0f,%.0f) yaw %.0f ext (%.0f,%.0f,%.0f) mob %s" % (n, mesh, tags, l.x, l.y, l.z, a.get_actor_rotation().yaw, e.x, e.y, e.z,
                  a.root_component.mobility if a.root_component else None))
    T.check("listed", True)

T.run("probe_f5_01_boats", [(3.0, s)])

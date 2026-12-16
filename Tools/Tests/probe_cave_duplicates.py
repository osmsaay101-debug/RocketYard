# F4-H1 probe: which meshes of the cave interior level have a twin (same mesh, same world place) in Map_Island_Main.
# The interior is loaded by teleporting the host inside; every static mesh component of each level is compared.
import os, sys, json, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector
OUT = os.environ.get("CAVE_DUP_OUT", "")


def level_of(a):
    return a.get_outer().get_outer().get_name()


def comps(world):
    rows = []
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor):
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            m = c.static_mesh
            if not m:
                continue
            t = c.get_world_transform()
            rows.append({"level": level_of(a), "actor": a.get_name(), "label": a.get_actor_label() if hasattr(a, "get_actor_label") else a.get_name(),
                         "class": a.get_class().get_name(), "comp": c.get_name(), "mesh": m.get_path_name(),
                         "loc": [t.translation.x, t.translation.y, t.translation.z], "rot": [t.rotation.rotator().roll, t.rotation.rotator().pitch, t.rotation.rotator().yaw],
                         "scale": [t.scale3d.x, t.scale3d.y, t.scale3d.z], "coll": str(c.get_collision_enabled())})
    return rows


def s_in():
    p = T.actors(0, unreal.CaveEntrancePortalActor)[0]
    unreal.RYTestLibrary.move_later(T.pawn(0), p.get_actor_location() + p.get_actor_forward_vector() * 900.0 + V(0, 0, 150), 0.0)


def probe():
    rows = comps(T.world(0))
    levels = sorted(set(r["level"] for r in rows))
    T.log("levels: %s" % levels)
    inner = [r for r in rows if "Cave_Interior" in r["level"]]
    outer = [r for r in rows if "Cave_Interior" not in r["level"]]
    dup, uniq = [], []
    for r in inner:
        twin = None
        for o in outer:
            if o["mesh"] != r["mesh"]:
                continue
            if max(abs(a - b) for a, b in zip(o["loc"], r["loc"])) < 5.0:
                twin = o
                break
        (dup if twin else uniq).append((r, twin))
    T.log("interior meshes %d: twins in main %d, unique %d" % (len(inner), len(dup), len(uniq)))
    for r, o in dup:
        T.log("  DUP %s [%s] %s -> main %s" % (r["actor"], r["class"], r["mesh"].split(".")[-1], o["actor"]))
    for r, _ in uniq:
        T.log("  UNIQ %s [%s] %s at %s" % (r["actor"], r["class"], r["mesh"].split(".")[-1], [round(v) for v in r["loc"]]))
    if OUT:
        json.dump({"dup": [[r, o] for r, o in dup], "uniq": [r for r, _ in uniq]}, open(OUT, "w"), indent=1)


T.run("probe_cave_dup", [(3.0, s_in), (3.0, probe)])

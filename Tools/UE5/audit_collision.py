"""List static meshes that have no collision (F1-16).

Run as a commandlet (no window):
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/audit_collision.py -unattended -nullrhi

A mesh has "no collision" when it has 0 simple primitives (box, sphere, capsule, convex) and its
collision complexity is not "complex as simple". Such a mesh blocks nothing, whatever its component says.
For each one the report lists its size and how many placed components in Map_Island_Main use it with
collision enabled (those are the ones players walk through).
Writes Saved/CollisionAudit/collision_report.json and .txt.
"""
import json
import os

import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
ROOT = "/Game"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
WATCH_WORDS = ("rail", "korkuluk", "bridge", "fence", "handrail", "barrier")
OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "CollisionAudit")
os.makedirs(OUT, exist_ok=True)


def enum_name(v):
    """'<CollisionEnabled.NO_COLLISION: 0>' -> 'NO_COLLISION'."""
    return str(v).split(".")[-1].split(":")[0].strip("<> ")


def simple_count(mesh):
    """Number of simple collision primitives (box, sphere, capsule, convex) in the mesh's body setup."""
    bs = mesh.get_editor_property("body_setup")
    if bs is None:
        return 0
    g = bs.get_editor_property("agg_geom")
    n = 0
    for prop in ("box_elems", "sphere_elems", "sphyl_elems", "convex_elems", "tapered_capsule_elems", "level_set_elems"):
        try:
            n += len(g.get_editor_property(prop))
        except Exception:
            pass
    return n


def complexity(mesh):
    bs = mesh.get_editor_property("body_setup")
    if bs is None:
        return "NO_BODY_SETUP"
    return enum_name(bs.get_editor_property("collision_trace_flag"))


def tris(mesh):
    try:
        return mesh.get_num_triangles(0)
    except Exception:
        return -1


def main():
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    flt = unreal.ARFilter(class_paths=[unreal.TopLevelAssetPath("/Script/Engine", "StaticMesh")], package_paths=[ROOT], recursive_paths=True)
    meshes = {}
    for ad in reg.get_assets(flt):
        path = str(ad.package_name)
        if path.startswith(("/Game/Developers", "/Game/__ExternalActors__")):
            continue
        m = unreal.load_asset(path)
        if not isinstance(m, unreal.StaticMesh):
            continue
        simple = simple_count(m)
        cx = complexity(m)
        low = path.lower()
        if any(w in low for w in WATCH_WORDS):
            unreal.log("COLL watch %s simple %d %s" % (path, simple, cx))
        if simple == 0 and "USE_COMPLEX_AS_SIMPLE" not in cx:
            b = m.get_bounding_box()
            size = b.max - b.min
            meshes[path] = {"mesh": m.get_name(), "path": path, "complexity": cx, "tris": tris(m),
                            "size_cm": [round(size.x), round(size.y), round(size.z)], "uses": 0, "uses_collision_on": 0, "actors": []}

    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    for a in eas.get_all_level_actors():
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            sm = c.static_mesh
            if sm is None:
                continue
            p = sm.get_path_name().split(".")[0]
            if p not in meshes:
                continue
            row = meshes[p]
            row["uses"] += 1
            ce = enum_name(c.get_collision_enabled())
            if ce != "NO_COLLISION":
                row["uses_collision_on"] += 1
            if len(row["actors"]) < 4:
                row["actors"].append("%s/%s(%s)" % (a.get_actor_label(), c.get_name(), ce))

    rows = sorted(meshes.values(), key=lambda r: (-r["uses_collision_on"], r["path"]))
    with open(os.path.join(OUT, "collision_report.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1)
    with open(os.path.join(OUT, "collision_report.txt"), "w", encoding="utf-8") as f:
        f.write("%d static meshes without collision\n" % len(rows))
        for r in rows:
            f.write("%-44s %-22s tris %6d size %-18s uses %3d (collision on %3d) %s | %s\n" % (
                r["mesh"], r["complexity"], r["tris"], r["size_cm"], r["uses"], r["uses_collision_on"], r["path"], "; ".join(r["actors"])))
    unreal.log("COLL done: %d meshes without collision -> %s" % (len(rows), OUT))


main()

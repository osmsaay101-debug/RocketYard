# F4 phase exit test 2 helper - measures walking path lengths on the main island between the quota box, the
# prisoners' start, the woods, the mine elevator, the cornfield and the shore (fishing), for the quota time budget.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector


def path_len(w, a, b):
    p = unreal.NavigationSystemV1.find_path_to_location_synchronously(w, a, b)
    if p and p.path_points and len(p.path_points) > 1 and p.is_valid() and not p.is_partial():
        pts = list(p.path_points)
        return sum((pts[i + 1] - pts[i]).length() for i in range(len(pts) - 1)), True
    return (b - a).length(), False


def go():
    w = T.world(0)
    box = T.actors(0, unreal.QuotaDropoffActor)
    T.log("quota boxes: %s" % [(b.get_name(), b.get_actor_location()) for b in box])
    start = T.pawn(0).get_actor_location()
    sites = {"start": start}
    if box:
        sites["quota_box"] = box[0].get_actor_location()
    trees = T.actors(0, unreal.ChoppableTree)
    if box and trees:
        b = box[0].get_actor_location()
        ts = sorted(trees, key=lambda t: (t.get_actor_location() - b).length())
        sites["tree_nearest"] = ts[0].get_actor_location()
        sites["tree_10th"] = ts[min(9, len(ts) - 1)].get_actor_location()
        T.log("trees %d; within 30 m of nearest tree: %d" % (len(ts), len([t for t in ts if (t.get_actor_location() - ts[0].get_actor_location()).length() < 3000])))
    el = T.actors(0, unreal.MineElevator)
    if el:
        sites["mine_elevator"] = el[0].get_actor_location()
    corn = T.actors(0, unreal.CornStalkHarvestActor)
    if corn and box:
        b = box[0].get_actor_location()
        cs = sorted(corn, key=lambda t: (t.get_actor_location() - b).length())
        sites["corn_nearest"] = cs[0].get_actor_location()
        sites["corn_30th"] = cs[min(29, len(cs) - 1)].get_actor_location()
        T.log("corn stalks %d; mean spacing of the 30 nearest: %.0f cm" % (len(cs), sum((cs[i + 1].get_actor_location() - cs[i].get_actor_location()).length() for i in range(29)) / 29.0))
    for cls in ("FishingSpot", "SeaWaterVolume"):
        c = getattr(unreal, cls, None)
        if c:
            a = T.actors(0, c)
            T.log("%s: %d" % (cls, len(a)))
    names = list(sites.keys())
    for n in names:
        T.log("SITE %s %s" % (n, sites[n]))
    if "quota_box" in sites:
        for n in names:
            if n != "quota_box":
                d, ok = path_len(w, sites["quota_box"], sites[n])
                T.log("PATH quota_box -> %s: %.0f m (%s)" % (n, d / 100.0, "navmesh" if ok else "straight line"))
    mv = T.pawn(0).character_movement
    T.log("walk speed %.0f" % mv.max_walk_speed)


T.run("probe_f4_exit_distances", [(3.0, go), (0.5, lambda: None)])

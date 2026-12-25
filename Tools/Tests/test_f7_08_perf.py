# F7-08 - Guard sight scans and item drops leave no trace in the frame time (Unreal Insights).
# Run with an Insights trace (see Tools/Tests/f7_08_analyze.py, which runs this test and reads the trace):
#   PIE_EXTRA_ARGS="-trace=default,cpu,frame,loadtime,region -tracefile=<file> -statnamedevents"
# Three timing regions:
#   F7_08_ScanEveryFrame  every guard scans every frame (SightScanInterval 0, how the guard worked before F7-08)
#   F7_08_ScanInterval    the F7-08 setting (SightScanInterval 0.2 s)
#   F7_08_Drops           24 items are dropped next to both players (authored fish/boot/necklace meshes and shapes)
# Both prisoners stand a few metres in front of the nearest guards, so the guards really look at them.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
DROPS = [("FishMeat", "Balık Eti"), ("Tallow", "İç Yağı"), ("YellowBoot", "Sarı Çizme"), ("GoldNecklace", "Altın Kolye"),
         ("Mackerel_Fish", "Uskumru"), ("Snapper_Fish", "Mercan Balığı"), ("Wood", "Odun"), ("Stone", "Tas")]


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    return found[0] if found else None


def guards():
    return T.actors(0, unreal.AI_GuardPatrol)


def set_interval(v):
    for g in guards():
        g.set_editor_property("sight_scan_interval", v)


def place_in_front(prisoner, guard, dist, side):
    loc = guard.get_actor_location() + guard.get_actor_forward_vector() * dist + guard.get_actor_right_vector() * side + unreal.Vector(0, 0, 20)
    unreal.RYTestLibrary.move_later(prisoner, loc, 0.0)
    return loc


def s_setup():
    gs = guards()
    T.check("guards are in the map", len(gs) > 0, "count=%d" % len(gs))
    S["count"] = len(gs)
    me = T.pawn(0)
    near = sorted(gs, key=lambda g: (g.get_actor_location() - me.get_actor_location()).length())
    a = place_in_front(T.pawn(0), near[0], 500.0, -80.0)
    b_guard = near[1] if len(near) > 1 else near[0]
    b = place_in_front(server_copy_of_client(), b_guard, 500.0, 80.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), b, 0.0)
    S["drop_at"] = (a, b)
    T.log("%d guards; prisoners placed 5 m in front of %s and %s" % (len(gs), near[0].get_name(), b_guard.get_name()))


def s_before_begin():
    set_interval(0.0)
    unreal.RYTestLibrary.trace_region("F7_08_ScanEveryFrame", True)


def s_before_end():
    unreal.RYTestLibrary.trace_region("F7_08_ScanEveryFrame", False)


def s_after_begin():
    set_interval(0.2)
    T.check("every guard uses the 0.2 s scan interval", all(abs(g.get_editor_property("sight_scan_interval") - 0.2) < 1e-4 for g in guards()), "")
    unreal.RYTestLibrary.trace_region("F7_08_ScanInterval", True)


def s_after_end():
    unreal.RYTestLibrary.trace_region("F7_08_ScanInterval", False)


def s_drops_begin():
    unreal.RYTestLibrary.trace_region("F7_08_Drops", True)
    S["dropped"] = 0


def drop(i):
    def go():
        item_id, name = DROPS[i % len(DROPS)]
        base = S["drop_at"][i % 2]
        loc = base + unreal.Vector(120 + 15 * (i // 2), 40 * ((i % 3) - 1), 60)
        item = unreal.InventoryItemData(item_id=item_id, display_name=name)
        if unreal.RYTestLibrary.drop_item_for_test(T.world(0), item, loc):
            S["dropped"] += 1
    return go


def s_drops_end():
    unreal.RYTestLibrary.trace_region("F7_08_Drops", False)
    T.check("24 items were dropped", S["dropped"] == 24, "dropped=%d" % S["dropped"])
    client_items = T.actors(1, unreal.ItemPickupActor)
    T.check("the client sees the dropped items", len(client_items) >= 24, "client pickups=%d" % len(client_items))
    meshes = sorted({c.static_mesh.get_name() for a in client_items for c in a.get_components_by_class(unreal.StaticMeshComponent) if c.static_mesh})
    T.log("client pickup meshes: %s" % meshes)
    T.check("authored drop meshes arrived on the client (streamed)", any(m.startswith("SM_Item_") or m.startswith("SM_Catch_") or m.startswith("SM_Fish_") for m in meshes), str(meshes))


steps = [(4.0, s_setup), (3.0, s_before_begin), (8.0, s_before_end), (0.5, s_after_begin), (8.0, s_after_end), (0.5, s_drops_begin)]
for i in range(24):
    steps.append((0.25, drop(i)))
steps += [(3.0, s_drops_end), (0.5, lambda: T.shot(1, "client_drops"))]

T.run("f7_08_perf", steps)

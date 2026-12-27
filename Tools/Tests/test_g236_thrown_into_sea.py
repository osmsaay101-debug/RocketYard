# G-236 - what somebody throws or lets go into the sea is gone, on both machines; it never comes back onto the pier.
#   1 host and guest throw a log (then a fish) from the edge of the pier: it sinks and is gone, nothing lies on the pier
#   2 both let one fall over the edge with the drop key; 3 thrown onto the planks it stays there
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g236_thrown_into_sea.py
import math, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, M, SEA = unreal.Vector, unreal.RYTestLibrary, unreal.MathLibrary, unreal.SeaWaterLibrary
CAT = unreal.ItemCategory
WHO = ("host", "guest")
S = {}


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def floor(x, y, z):
    """Top of what stands there below z, and whose mesh it is"""
    hit = unreal.SystemLibrary.line_trace_single(T.world(0), V(x, y, z), V(x, y, z - 4000), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    if not t or not t[0]:
        return None, ""
    c = t[10]
    mesh = c.get_editor_property("static_mesh") if isinstance(c, unreal.StaticMeshComponent) else None
    return t[4].z, mesh.get_name() if mesh else ""


def find_edge():
    """A place on the planks of the pier with deep water before it"""
    pier = [c for a in T.actors(0, unreal.StaticMeshActor) for c in [a.static_mesh_component] if c.get_editor_property("static_mesh") and c.get_editor_property("static_mesh").get_name() == "SM_Fish_GrandPier"][0]
    mid, half, _ = unreal.SystemLibrary.get_component_bounds(pier)
    sea = SEA.get_sea_level_z(T.world(0))
    top = mid.z + half.z + 300
    found = []
    for sx in range(-9, 10):
        for sy in range(-9, 10):
            x, y = mid.x + half.x * sx / 9.0, mid.y + half.y * sy / 9.0
            z, name = floor(x, y, top)
            if z is None or name != "SM_Fish_GrandPier":
                continue
            for a in range(0, 360, 45):
                w = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
                out = [floor(x + w.x * m, y + w.y * m, top)[0] for m in range(120, 1000, 80)]
                ok = all(f is None or f < sea - 150 for f in out)
                beside = [floor(x - w.y * m, y + w.x * m, top) for m in (-80, 90, 170)]  # not at a corner: a log would tip over the side
                if ok and all(b[1] == "SM_Fish_GrandPier" and abs(b[0] - z) < 5 for b in beside):
                    found.append((z, x, y, w))
    T.check("an edge with deep water before it", len(found) > 0, "%d, sea %.0f" % (len(found), sea))
    z, x, y, S["way"] = min(found, key=lambda f: f[0])
    S["edge"] = V(x, y, z)
    S["side"] = V(-S["way"].y, S["way"].x, 0)
    T.log("edge %s way %s" % (S["edge"], S["way"]))


def stand():
    for k in (0, 1):
        at = S["edge"] + S["side"] * (90 * k) + V(0, 0, 97)
        L.move_later(srv(k), at, 0.0)
        if k:
            L.move_later(T.pawn(k), at, 0.0)
        L.call_later(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 0", 0.0)
    S["old"] = [set(p.get_path_name() for p in T.actors(k, unreal.CaveOddity)) for k in (0, 1)]


def new(k):
    return [p for p in T.actors(k, unreal.CaveOddity) if p.get_path_name() not in S["old"][k]]


def aim(pitch, back=False):
    yaw = math.degrees(math.atan2(S["way"].y, S["way"].x)) + (180 if back else 0)
    for k in (0, 1):
        T.pc(k).set_control_rotation(unreal.Rotator(roll=0, pitch=pitch, yaw=yaw))


def give(iid):
    for k in (0, 1):
        it = unreal.InventoryItemData()
        for n, v in dict(item_id=iid, display_name=iid, category=CAT.LEGAL_QUOTA, quantity=1, base_value=10, quota_value=1).items():
            it.set_editor_property(n, v)
        srv(k).get_stash_component().add_legal_item(it)


def held(name):
    T.check(name + ": each has one in his hands", all(srv(k).get_carry_component().get_carried_actor() for k in (0, 1)))


def do(call):
    for k in (0, 1):
        L.call_later(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerCarry), call, 0.0)


def gone(name):
    for k in (0, 1):
        left = new(k)
        T.check("%s, %s's screen: gone" % (name, WHO[k]), not left, [str(p.get_actor_location()) for p in left])


def flew(name):
    """A thrown one has left the edge; one that was only let go lies or falls right before the feet"""
    far = [(p.get_actor_location() - S["edge"]).length_2d() if hasattr(unreal.Vector, "length_2d") else math.hypot(p.get_actor_location().x - S["edge"].x - S["side"].x * 45, p.get_actor_location().y - S["edge"].y - S["side"].y * 45) for p in new(0)]
    T.check(name + ": both really fly, though they stand side by side", len(far) == 2 and min(far) > 250, far)


def stays():
    for k in (0, 1):
        left = new(k)
        T.check("onto the planks, %s's screen: both lie there" % WHO[k], len(left) == 2 and all(p.get_actor_location().z > S["edge"].z - 20 for p in left), [str(p.get_actor_location()) for p in left])


THROW, DROP = "Server_ThrowHeld 0.6", "Server_DropHeld"
steps = [(1.0, find_edge), (0.2, stand), (1.5, lambda: aim(5))]
for iid, call, name in (("Wood", THROW, "a log thrown"), ("Fish", THROW, "a fish thrown"), ("Fish", DROP, "a fish let go")):
    steps += [(0.5, lambda i=iid: give(i)), (1.5, lambda n=name: held(n)), (0.1, lambda c=call: do(c)), (0.55, lambda n=name, c=call: flew(n) if c == THROW else None), (0.5, lambda n=name: T.shot(0, n.replace(" ", "_"))), (8.0, lambda n=name: gone(n))]
steps += [(0.3, lambda: aim(-65, True)), (0.5, lambda: give("Wood")), (1.5, lambda: held("a log")), (0.1, lambda: do(THROW))] + [(8.0, stays)]
T.run("g236_thrown_into_sea", steps)

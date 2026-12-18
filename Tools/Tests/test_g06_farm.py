# Rocket Yard - G-06 farm: a compact cornfield inside the ring fence, the buildings outside it, no idle ticks, and the
# GPU corn wind fed with every prisoner's place on every machine. 2 player PIE.
# - The corn (DenseCornISM) stands inside the fence (48 x 52 m) and the manager's 46 x 50 m, fewer clusters than the
#   old 66 x 68 m field, the same on the client; nothing grows on the shed, the hay cart, the water tank or the
#   scarecrow (all outside the fence) or in the secret clearing.
# - Ripe stalks and unpicked weeds do not tick; a picked cob ticks (server) until it regrows.
# - MPC_Farm: Player0..1 follow the two prisoners on the server and on the client; a picked cob sets HarvestPulse on
#   both machines (the corn shakes there).
# - The corn material moves the corn (WPO) and parts it around the player: pictures from the eye of a prisoner
#   standing in the field, from above, and an outside view of the fence and the buildings.
# Run: Tools/Tests/run_pie_test.sh Tools/Tests/test_g06_farm.py
import os, sys, math, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

# G-22: a thief mole (chance 20%) would open its task screen in the middle of this test: it waits for ever here
unreal.get_default_object(unreal.FarmMole).set_editor_property("ambush_seconds", 100000.0)

V = unreal.Vector
FENCE = (-9426, -4591, -14008, -8773)     # x min, x max, y min, y max of SM_Farm_OrganicFence
OLD_CLUSTERS = 2425                        # 66 x 68 m at 136 cm, before G-06 (an upper bound)
MPC = "/Game/Art/MapOverhaul/Farm/MPC_Farm"
S = {}


def field(k):
    return T.actors(k, unreal.DenseCornfieldManager)[0]


def mpc_vec(k, name):
    return unreal.MaterialLibrary.get_vector_parameter_value(T.world(k), unreal.load_asset(MPC), name)


def buildings():
    out = {}
    for a in T.actors(0, unreal.StaticMeshActor):
        lab = a.get_actor_label() if hasattr(a, "get_actor_label") else a.get_name()
        for key in ("WorkFarm_Shed", "WorkFarm_HayCart_01", "Farm_Detailed_WaterTank", "Farm_Detailed_Scarecrow"):
            if lab == key or a.get_name().startswith(key):
                out[key] = a
    return out


def s_setup():
    for k in (0, 1):
        T.pawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)


def c_layout():
    counts = []
    for k in (0, 1):
        ism = field(k).get_editor_property("dense_corn_ism")
        n = ism.get_instance_count()
        counts.append(n)
        pts = [ism.get_instance_transform(i, True).translation for i in range(n)]
        out = [p for p in pts if not (FENCE[0] < p.x < FENCE[1] and FENCE[2] < p.y < FENCE[3])]
        T.check("%s: %d corn clusters (old field up to %d), all inside the fence (%d outside)" % (T.side(k), n, OLD_CLUSTERS, len(out)),
                0 < n < OLD_CLUSTERS * 0.62 and not out)
        if k == 0:
            S["pts"] = pts
    T.check("the client grows the same field (%d / %d)" % (counts[0], counts[1]), counts[0] == counts[1])
    b = buildings()
    T.check("the shed, hay cart, water tank and scarecrow are on the map (%s)" % sorted(b), len(b) == 4)
    for key, a in b.items():
        o, e = a.get_actor_bounds(False)
        inside_fence = FENCE[0] < o.x < FENCE[1] and FENCE[2] < o.y < FENCE[3]
        near = [p for p in S["pts"] if abs(p.x - o.x) < e.x + 60 and abs(p.y - o.y) < e.y + 60]
        T.check("%s stands outside the fence, no corn on it (%d clusters)" % (key, len(near)), not inside_fence and not near)
    near_secret = [p for p in S["pts"] if (p.x + 6800) ** 2 + (p.y + 11800) ** 2 < 450 ** 2]
    T.check("the secret clearing stays open (%d clusters)" % len(near_secret), not near_secret)


def c_ticks():
    stalks = T.actors(0, unreal.CornStalkHarvestActor)
    weeds = T.actors(0, unreal.ContrabandWeedPickup)
    ripe_ticking = [s for s in stalks if s.get_editor_property("has_ripe_cob") and s.is_actor_tick_enabled()]
    weed_ticking = [w for w in weeds if not w.get_editor_property("is_harvested") and w.is_actor_tick_enabled()]
    T.check("%d ripe stalks, none ticks (%d)" % (len(stalks), len(ripe_ticking)), stalks and not ripe_ticking)
    T.check("%d weeds, none ticks while unpicked (%d)" % (len(weeds), len(weed_ticking)), weeds and not weed_ticking)
    cli_ticking = [s for s in T.actors(1, unreal.CornStalkHarvestActor) if s.is_actor_tick_enabled()]
    T.check("client: no corn stalk ticks (%d)" % len(cli_ticking), not cli_ticking)


def s_into_field():
    c = field(0).get_actor_location()
    S["spot"] = V(c.x + 600, c.y - 900, 0)
    for k, dx in ((0, 0), (1, 260)):
        p = V(S["spot"].x + dx, S["spot"].y, 0)
        hit = unreal.SystemLibrary.line_trace_single(T.world(0), V(p.x, p.y, 2000), V(p.x, p.y, -500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
        z = hit.to_tuple()[4].z if hit else 480
        T.pawn(k).set_actor_location(V(p.x, p.y, z + 100), False, True) if k == 0 else unreal.RYTestLibrary.move_later(T.pawn(1), V(p.x, p.y, z + 100), 0.0)


def c_mpc():
    for k in (0, 1):
        got = [mpc_vec(k, "Player%d" % i) for i in range(8)]
        used = [g for g in got if g.a > 0.5]
        pawns = [T.pawn(0).get_actor_location(), T.pawn(1).get_actor_location()] if k == 0 else \
                [p.get_actor_location() for p in T.actors(1, unreal.CH_Prisoner)]
        ok = len(used) == 2 and all(min((V(u.r, u.g, u.b) - p).length() for u in used) < 60 for p in pawns)
        T.check("%s: MPC_Farm has the 2 prisoners' places %s" % (T.side(k), [(round(u.r), round(u.g)) for u in used]), ok)


def s_pick():
    stalks = [s for s in T.actors(0, unreal.CornStalkHarvestActor) if s.get_editor_property("has_ripe_cob")]
    me = T.pawn(0)
    s = min(stalks, key=lambda x: (x.get_actor_location() - me.get_actor_location()).length())
    S["stalk"] = s
    me.set_actor_location(s.get_actor_location() + V(-110, 0, 90), False, True)
    s.interact(T.pc(0))
    tools = me.get_tools_component()
    tools.set_editor_property("harvest_click_min_interval", 0.0)
    for b in list(tools.get_harvest_sequence()):
        tools.server_harvest_click(bool(b))


def c_pulse():
    s = S["stalk"]
    T.check("the cob was picked (ripe %s)" % s.get_editor_property("has_ripe_cob"), not s.get_editor_property("has_ripe_cob"))
    T.check("server: the picked stalk ticks while it regrows", s.is_actor_tick_enabled())
    loc = s.get_actor_location()
    for k in (0, 1):
        p = mpc_vec(k, "HarvestPulse")
        T.check("%s: HarvestPulse at the picked stalk (%d, %d) t=%.1f" % (T.side(k), p.r, p.g, p.a), (V(p.r, p.g, p.b) - loc).length() < 5 and p.a > 0)


def s_shots():
    me = T.pawn(0)
    eye = me.get_actor_location() + V(0, 0, 70)
    T.capture(0, eye + V(-30, 0, 0), eye + V(600, 80, -40), "fp_in_corn_server", hide=[me])
    T.capture(0, eye + V(-30, 0, 0), eye + V(80, 0, -260), "fp_feet_in_corn_server", hide=[me])
    c = field(0).get_actor_location()
    T.capture(1, V(c.x + 5200, c.y + 4200, c.z + 2600), V(c.x, c.y, c.z), "farm_outside_client")
    T.capture(0, V(c.x, c.y - 300, c.z + 6200), V(c.x, c.y, c.z), "farm_above_server")


def s_shots2():
    me = T.pawn(0)
    eye = me.get_actor_location() + V(0, 0, 70)
    T.capture(0, eye + V(-30, 0, 0), eye + V(600, 80, -40), "fp_in_corn_server_later", hide=[me])


steps = [(4.0, s_setup), (0.5, c_layout), (0.3, c_ticks), (0.3, s_into_field), (1.5, c_mpc), (0.3, s_pick), (0.5, c_pulse),
         (1.0, s_shots), (1.3, s_shots2), (1.0, lambda: None)]
T.run("g06_farm", steps)

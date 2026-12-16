# F4-04 - Riding the mine elevator: no jitter and no pull-back, on the host and on the client.
# The shaft is dug two cells deep (the cage follows the dug depth), both prisoners stand in the cage, and the cage
# goes up to the surface and back down. Every frame, in both worlds, each prisoner's height above the cage floor and
# its sideways position in the cage are recorded. Standing still in a moving cage, both must stay constant.
# F4_04_LABEL=before|after only names the run.
import os, sys, json, math, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

LABEL = os.environ.get("F4_04_LABEL", "run")
S = {"rec": {0: [], 1: []}, "phase": None, "clock": 0.0}


def grid(k):
    gs = T.actors(k, unreal.VoxelMineGrid)
    return gs[0] if gs else None


def elevator(k):
    es = T.actors(k, unreal.MineElevator)
    return es[0] if es else None


def prisoners(k):
    return sorted(T.actors(k, unreal.CH_Prisoner), key=lambda a: a.player_state.get_player_name() if a.player_state else "")


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    return found[0] if found else None


def per_tick(dt):
    S["clock"] += dt
    if not S["phase"]:
        return
    for k in (0, 1):
        e = elevator(k)
        if not e:
            continue
        # F4-H1: is the cave interior level (the hall around the top of the shaft) loaded in this world during the ride?
        portals = T.actors(k, unreal.CaveEntrancePortalActor)
        if portals and S["phase"] in ("up", "down"):
            S.setdefault("interior", {0: [], 1: []})[k].append(
                portals[0].is_interior_loaded_on_server() if k == 0 else portals[0].is_interior_loaded_on_this_client())
        cz = e.get_editor_property("cage_mesh").get_world_location().z
        el = e.get_actor_location()
        for p in prisoners(k):
            l = p.get_actor_location()
            S["rec"][k].append((S["clock"], S["phase"], p.player_state.get_player_name() if p.player_state else p.get_name(),
                                l.z - cz, l.x - el.x, l.y - el.y, cz))


def s_setup():
    unreal.register_slate_post_tick_callback(per_tick)
    e, g = elevator(0), grid(0)
    T.check("map has the mine elevator and grid", e is not None and g is not None, "")
    T.log("[%s] elevator at %s, dug %.0f, target cage z %.0f" % (LABEL, e.get_actor_location(), e.get_editor_property("dug_depth_cm"), e.get_editor_property("target_cage_z")))
    # Dig the shaft two cells deep (the same server path as pickaxe hits); the cage lowers onto the dug floor
    pts = []
    for z in (-50, -130, -210, -300, -390, -470):
        for x, y in ((0, 0), (70, 70), (70, -70), (-70, 70), (-70, -70), (0, 95), (0, -95), (95, 0), (-95, 0)):
            pts.append((x, y, z))
    for p in pts:
        g.debug_pickaxe_carve_at_local(T.pawn(0), unreal.Vector(*p))


def s_board():
    e = elevator(0)
    T.log("[%s] dug %.0f, target cage z %.0f, cage at %.0f" % (LABEL, e.get_editor_property("dug_depth_cm"), e.get_editor_property("target_cage_z"),
                                                            e.get_editor_property("cage_mesh").get_editor_property("relative_location").z))
    floor = e.get_editor_property("cage_mesh").get_world_location().z + 24.5
    c = e.get_actor_location()
    a = unreal.Vector(c.x + 45, c.y + 45, floor + 100.0)
    b = unreal.Vector(c.x - 45, c.y - 45, floor + 100.0)
    unreal.RYTestLibrary.move_later(T.pawn(0), a, 0.0)
    unreal.RYTestLibrary.move_later(server_copy_of_client(), b, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), b, 0.0)


def phase(name, floor=None):
    def go():
        S["phase"] = name
        if floor is not None:
            elevator(0).command_move_to_floor(floor)
    return go


def check():
    out = T.CTX.get("out")
    if out:
        json.dump(S["rec"], open(os.path.join(out, "ride_%s.json" % LABEL), "w"))
    for k in (0, 1):
        il = S.get("interior", {}).get(k, [])
        T.log("[%s] %s: cave interior loaded in %d of %d ride frames" % (LABEL, T.side(k), sum(il), len(il)))
        T.check("[%s] %s: the cave interior was loaded for the whole ride" % (LABEL, T.side(k)), bool(il) and all(il), "%d/%d" % (sum(il), len(il)))
    for k in (0, 1):
        rec = S["rec"][k]
        moving = [r for r in rec if r[1] in ("up", "down")]
        if not moving:
            T.check("%s: recorded the ride" % T.side(k), False, "")
            continue
        cz = [r[6] for r in moving]
        T.log("[%s] %s: cage went from %.0f to %.0f (min %.0f, max %.0f)" % (LABEL, T.side(k), cz[0], cz[-1], min(cz), max(cz)))
        T.check("[%s] %s: the cage moved (>= 400 cm)" % (LABEL, T.side(k)), max(cz) - min(cz) >= 400.0, "%.0f" % (max(cz) - min(cz)))
        for who in sorted(set(r[2] for r in moving)):
            mine = [r for r in moving if r[2] == who]
            hz = [r[3] for r in mine]
            steps = [abs(hz[i + 1] - hz[i]) for i in range(len(hz) - 1)]
            xy = [(r[4], r[5]) for r in mine]
            drift = max(math.hypot(x - xy[0][0], y - xy[0][1]) for x, y in xy)
            T.log("[%s] %s sees %s: height above cage %.1f..%.1f, worst frame jump %.2f cm, sideways drift %.1f cm" % (
                LABEL, T.side(k), who[-6:], min(hz), max(hz), max(steps), drift))
            T.check("[%s] %s sees %s ride without jitter (height above cage varies < 3 cm)" % (LABEL, T.side(k), who[-6:]),
                    max(hz) - min(hz) < 3.0, "%.1f cm" % (max(hz) - min(hz)))
            T.check("[%s] %s sees %s not pulled back (sideways drift < 5 cm)" % (LABEL, T.side(k), who[-6:]), drift < 5.0, "%.1f cm" % drift)


steps = [(3.0, s_setup), (5.0, s_board), (2.0, phase("still")), (1.0, phase("up", 0)), (4.0, phase("stop")), (1.0, phase("down", 1)),
         (4.0, phase("stop2")), (0.5, check)]
T.run("f4_04_elevator", steps)

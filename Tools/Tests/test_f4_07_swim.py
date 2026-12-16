# F4-07 - A prisoner who falls into the sea swims and gets out on the shore; the other player sees it.
# Both prisoners are put in deep water off the west beach (the client 1.2 m further out). Checked in both worlds:
# movement mode Swimming, the other one's animation state Swim, head above the surface (no oxygen loss), stamina
# draining. The client jumps at the surface (a jump out of the water), falls back and swims again. Then both swim
# east to the beach and walk out (mode Walking, on dry land), and the other player sees them on land.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
S = {"clock": 0.0, "rec": [], "drive": False, "spot": None}


def server_copy(k):
    if k == 0:
        return T.pawn(0)
    name = T.pawn(1).player_state.get_player_name()
    return [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name][0]


def copy_in(world_k, of_k):
    """The prisoner of player of_k as seen in world world_k."""
    if world_k == of_k:
        return T.pawn(world_k)
    if world_k == 0:
        return server_copy(1)
    name = T.pawn(0).player_state.get_player_name()
    return [a for a in T.actors(1, unreal.CH_Prisoner) if a != T.pawn(1) and a.player_state and a.player_state.get_player_name() == name][0]


def mode(p):
    return p.get_character_movement().movement_mode.name


def anim(p):
    inst = p.mesh.get_anim_instance()
    return inst.get_anim_state().name if inst else None


def trace_down(x, y):
    hit = unreal.SystemLibrary.line_trace_single(T.world(0), V(x, y, 3000), V(x, y, -2500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [], unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else None


def per_tick(dt):
    S["clock"] += dt
    if S["drive"]:
        for k in (0, 1):
            T.pawn(k).add_movement_input(V(1, 0, 0), 1.0, False)
    if S.get("rec_on"):
        row = {"t": S["clock"], "phase": S.get("phase")}
        for w in (0, 1):
            for of in (0, 1):
                p = copy_in(w, of)
                row["%d_%d" % (w, of)] = (mode(p), anim(p), p.get_actor_location().z, p.get_actor_location().x)
        row["stamina"] = [server_copy(k).get_stamina_component().get_current_stamina() for k in (0, 1)]
        S["rec"].append(row)


def s_setup():
    unreal.register_slate_post_tick_callback(per_tick)
    y = -7000.0
    last = None
    for i in range(140):
        x = -5000.0 - i * 50.0
        z = trace_down(x, y)
        if z is not None and z > 110.0:
            last = (x, z)
        elif last is not None and (z is None or z < 70.0):
            break
    S["shore_x"] = last[0]
    wx = last[0] - 900.0
    T.log("beach edge at x %.0f (ground %.0f); sea floor at x %.0f: %.0f; water surface there %s" % (
        last[0], last[1], wx, trace_down(wx, y) or -9999, unreal.SeaWaterLibrary.get_water_surface_at(T.world(0), V(wx, y, 0))))
    S["water"] = {0: V(wx, y + 250, 20.0), 1: V(wx - 120, y - 250, 20.0)}
    for k in (0, 1):
        S["oxygen0_%d" % k] = server_copy(k).get_stash_component().get_editor_property("current_oxygen")
        unreal.RYTestLibrary.move_later(server_copy(k), S["water"][k], 0.0)
        if k == 1:
            unreal.RYTestLibrary.move_later(T.pawn(1), S["water"][1], 0.0)
        T.pc(k).set_control_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    S["rec_on"] = True
    S["phase"] = "in water"


def check_in_water():
    for w in (0, 1):
        for of in (0, 1):
            p = copy_in(w, of)
            T.check("%s sees %s swimming (mode %s)" % (T.side(w), "itself" if w == of else T.side(of), mode(p)), mode(p) == "MOVE_SWIMMING", "")
            if w != of:
                T.check("%s sees %s's swim animation" % (T.side(w), T.side(of)), anim(p) == "SWIM", str(anim(p)))
    for k in (0, 1):
        p = T.pawn(k)
        cam = p.get_editor_property("first_person_camera").get_world_location().z
        T.log("%s floats: centre z %.1f, camera z %.1f (surface 65)" % (T.side(k), p.get_actor_location().z, cam))
        T.check("%s floats with the head above the water" % T.side(k), cam > 70.0, "camera z %.1f" % cam)
        sp = server_copy(k)
        T.check("%s is not under water (no oxygen loss)" % T.side(k), not sp.get_stash_component().get_editor_property("is_underwater"), "")
    S["stamina_in"] = [server_copy(k).get_stamina_component().get_current_stamina() for k in (0, 1)]


def s_jump():
    S["phase"] = "water jump"
    T.pawn(1).jump()
    unreal.RYTestLibrary.call_later(T.pawn(1), "StopJumping", 0.2)


def check_jump():
    rows = [r for r in S["rec"] if r["phase"] == "water jump"]
    modes = [r["1_1"][0] for r in rows]
    top = max(r["1_1"][2] for r in rows)
    T.log("client water jump: modes %s, highest centre z %.0f" % (sorted(set(modes)), top))
    T.check("the client jumps out of the water at the surface (rises over 1 m above it)", "MOVE_FALLING" in modes and top > 165.0, "top %.0f" % top)
    T.check("the client falls back and swims again", modes[-1] == "MOVE_SWIMMING", modes[-1])
    T.check("the host sees the client's jump", max(r["0_1"][2] for r in rows) > 165.0, "")


def s_swim():
    S["phase"] = "swim to shore"
    S["drive"] = True


def on_land():
    return all(mode(T.pawn(k)) == "MOVE_WALKING" and T.pawn(k).get_actor_location().x > S["shore_x"] - 100 for k in (0, 1))


def check_shore():
    S["drive"] = False
    rows = [r for r in S["rec"] if r["phase"] == "swim to shore"]
    for k in (0, 1):
        sw = [r for r in rows if r["%d_%d" % (k, k)][0] == "MOVE_SWIMMING"]
        p = T.pawn(k)
        T.log("%s: swam %.1f s, now %s at x %.0f z %.0f" % (T.side(k), (sw[-1]["t"] - sw[0]["t"]) if sw else 0.0, mode(p), p.get_actor_location().x, p.get_actor_location().z))
        T.check("%s swam to the beach and walked out onto dry land" % T.side(k), mode(p) == "MOVE_WALKING" and not unreal.SeaWaterLibrary.is_point_in_water(T.world(k), p.get_actor_location()), "")
        o = 1 - k
        other_view = copy_in(o, k)
        T.check("%s sees %s on land, walking" % (T.side(o), T.side(k)), mode(other_view) == "MOVE_WALKING" and anim(other_view) in ("LOCOMOTION", "LAND"),
                "%s %s" % (mode(other_view), anim(other_view)))
        seen = set(r["%d_%d" % (o, k)][1] for r in rows)
        T.check("%s saw %s swim then walk (Swim and Locomotion animation states)" % (T.side(o), T.side(k)), "SWIM" in seen and "LOCOMOTION" in seen, str(sorted(seen)))
    st = [server_copy(k).get_stamina_component().get_current_stamina() for k in (0, 1)]
    for k in (0, 1):
        T.log("%s stamina: %.1f in the water -> %.1f on the beach" % (T.side(k), S["stamina_in"][k], min(r["stamina"][k] for r in rows)))
        T.check("%s: swimming used stamina" % T.side(k), min(r["stamina"][k] for r in rows) < S["stamina_in"][k] - 8.0, "")


steps = [(3.0, s_setup), (2.0, check_in_water), (0.5, s_jump), (2.5, check_jump), (0.0, s_swim),
         ("until", 40.0, on_land, "both on the beach"), (1.0, check_shore)]
T.run("f4_07_swim", steps)

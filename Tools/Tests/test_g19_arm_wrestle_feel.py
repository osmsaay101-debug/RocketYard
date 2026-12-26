# Rocket Yard - G-19: arm wrestling "feel" (the golden sample for the minigames). 2 player PIE (listen server + client).
# - At the table the first-person tool / arm is put away for the player (the table's arm is "my arm") and comes back
#   after the match.
# - Waiting: the waiting body leans in on every machine and its animated right arm is hidden (the table draws it).
# - The match: a 3-2-1 countdown on the HUD state, the host presses at ~6.7/s and the client at ~2.2/s through the real
#   input path; both feel their presses (camera kick + creak counter); both bodies lean on both machines (lean
#   degrees and the mesh rotation away from the character's own base rotation); the hands tilt with the balance.
# - The end: the winner slams the loser's hand on the table on both machines (slam counter), then every body mesh is
#   back exactly on the character's own base offset, the right arm is shown again, the money is as in G-17.
# - G-20: both sit on their stools in the sitting pose on both machines (lean from the hips); afterwards both stand
#   up again on every machine.
# Screenshots: the host's first-person view (editor viewport) mid-struggle and at the slam, the client's first-person
# view (scene capture from the client's camera), and an onlooker's side view of both machines.
import os, sys, time, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {"lean_max": [[0.0, 0.0], [0.0, 0.0]], "mesh_rot_max": [[0.0, 0.0], [0.0, 0.0]], "tilt_ok": [0, 0], "tilt_n": [0, 0],
     "count_seen": set(), "last_press": 0.0, "n": 0, "mid_done": False, "tilt_vals": [[], []],
     "real_z0": {}, "real_move": [0.0, 0.0], "vis_bounce": [0.0, 0.0]}


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def table(k):
    t0 = T.actors(0, unreal.ArmWrestleTable)[0]
    if k == 0:
        return t0
    return min(T.actors(k, unreal.ArmWrestleTable), key=lambda a: (a.get_actor_location() - t0.get_actor_location()).length())


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def coins(p):
    return p.get_stash_component().get_editor_property("personal_black_market_coins")


def prop(obj, name):
    return obj.get_editor_property(name)


def off_end(pawn, side):
    t = table(0)
    sign = -1 if side == 0 else 1
    pawn.set_actor_location(t.get_actor_location() + t.get_actor_forward_vector() * (sign * 190) + V(0, 0, 100), False, True)


def rot_delta(a, b):
    """largest axis difference of two rotators, degrees"""
    return max(abs((a.pitch - b.pitch + 180) % 360 - 180), abs((a.yaw - b.yaw + 180) % 360 - 180), abs((a.roll - b.roll + 180) % 360 - 180))


REF = {}


def remember_bases():
    """every body's own mesh offset before the table touches it (the lean also goes into the character's base offset
    while posed, so the reference is taken here)"""
    for k in (0, 1):
        for p in T.actors(k, unreal.CH_Prisoner):
            REF[(k, p.get_name())] = (p.get_base_translation_offset(), p.get_base_rotation_offset())


def mesh_off(pawn, k):
    """(location offset cm, rotation offset deg) of the body mesh from its own offset before the match"""
    m = pawn.get_editor_property("mesh")
    loc = m.get_editor_property("relative_location")
    rot = m.get_editor_property("relative_rotation")
    bl, br = REF.get((k, pawn.get_name()), (pawn.get_base_translation_offset(), pawn.get_base_rotation_offset()))
    return (loc - bl).length(), rot_delta(rot, br)


def base_off(pawn, k):
    """how far the character's base mesh offset is from the one before the match"""
    bl, br = REF.get((k, pawn.get_name()), (pawn.get_base_translation_offset(), pawn.get_base_rotation_offset()))
    return (pawn.get_base_translation_offset() - bl).length(), rot_delta(pawn.get_base_rotation_offset(), br)


def arm_hidden(pawn, bone="RightArm"):
    return pawn.get_editor_property("mesh").is_bone_hidden_by_name(bone)


def hidden_comps(k):
    """per body on machine k: the names of its primitive components hidden in game (the table must give back exactly
    what it hid with the arms: tool, reel, upgrades)"""
    out = {}
    for p in T.actors(k, unreal.CH_Prisoner):
        out[p.get_name()] = sorted(c.get_name() for c in p.get_components_by_class(unreal.PrimitiveComponent)
                                   if c.get_editor_property("hidden_in_game"))
    return out


def part(k, name):
    for c in table(k).get_components_by_class(unreal.StaticMeshComponent):
        if c.get_name() == name:
            return c
    return None


def part_z(k, name):
    c = part(k, name)
    return c.get_editor_property("relative_location").z if c else None


def sample_table(k):
    """the real top (collision) must never move; the drawn top bounces"""
    real, vis = part_z(k, "TableMesh"), part_z(k, "TableTopVisual")
    if real is not None and k in S["real_z0"]:
        S["real_move"][k] = max(S["real_move"][k], abs(real - S["real_z0"][k]))
    if real is not None and vis is not None:
        S["vis_bounce"][k] = max(S["vis_bounce"][k], abs(vis - real))


def anim_state(p):
    ai = p.get_editor_property("mesh").get_anim_instance() if p else None
    return str(ai.get_anim_state()) if ai else "none"


def seated_at(k, p, side):
    seat = table(k).get_side_seat(side)
    root = p.get_editor_property("root_component") if p else None
    return (p is not None and seat is not None and p.is_seated() and root.get_attach_parent() == seat
            and "SIT_STOOL" in anim_state(p).upper())


def view_meshes_hidden(k):
    """first-person meshes under the local camera that are hidden in game (the stowed tool / arm)"""
    p = T.pawn(k)
    out = {}
    for c in p.get_components_by_class(unreal.StaticMeshComponent):
        n = c.get_name()
        if n in ("EquippedToolMesh", "FirstPersonArmMesh"):
            out[n] = c.get_editor_property("hidden_in_game")
    return out


# ------------------------------------------------------------------ shots

def fp_client(name):
    """the client's first-person view: a capture from its camera (its own body hidden, as in first person)"""
    pcm = T.pc(1).player_camera_manager
    loc = pcm.get_camera_location()
    rot = pcm.get_camera_rotation()
    fwd = unreal.MathLibrary.get_forward_vector(rot)
    T.capture(1, loc, loc + fwd * 100.0, name, hide=[T.pawn(1)])


def side_view(k, name, dist=300, height=200, along=110):
    """an onlooker beside the platform, a little towards side B (clear of the yard post in line with the table)"""
    t = table(k)
    right = unreal.MathLibrary.get_right_vector(t.get_actor_rotation())
    eye = t.get_actor_location() + right * dist + t.get_actor_forward_vector() * along + V(0, 0, height)
    T.capture(k, eye, t.get_actor_location() + V(0, 0, 120), name)


# ------------------------------------------------------------------ steps

def s_setup():
    off_end(spawn(0), 0)
    off_end(spawn(1), 1)
    for k in (0, 1):
        spawn(k).get_stash_component().add_personal_coins(200)
    S["c0"] = coins(spawn(0))
    S["c1"] = coins(spawn(1))
    S["fp_before"] = view_meshes_hidden(0)
    remember_bases()
    S["hidden_before"] = [hidden_comps(k) for k in (0, 1)]
    for k in (0, 1):
        S["real_z0"][k] = part_z(k, "TableMesh")
    table(0).interact(spc(0))


def c_waiting():
    t0, t1 = table(0), table(1)
    T.check("host waits at side A", t0.is_waiting_for_opponent() and t0.get_side_of(spawn(0)) == 0)
    T.check("host's first-person tool / arm put away at the table", prop(t0, "local_stowed_view_meshes") > 0,
            "stowed %d, before %s, now %s" % (prop(t0, "local_stowed_view_meshes"), S["fp_before"], view_meshes_hidden(0)))
    host_on_client = t1.get_side_prisoner(0)
    T.check("client: the waiting host's body is posed (lean + table arm)", t1.is_body_posed(0) and t1.get_local_lean_degrees(0) > 0.9,
            "lean %.1f" % t1.get_local_lean_degrees(0))
    T.check("client: the waiting host's animated arms are hidden (the table draws them)",
            host_on_client is not None and arm_hidden(host_on_client) and arm_hidden(host_on_client, "LeftArm"))
    T.check("G-20: the waiting host sits on stool A in the sitting pose (server and client)",
            seated_at(0, spawn(0), 0) and seated_at(1, host_on_client, 0), "%s / %s" % (anim_state(spawn(0)), anim_state(host_on_client)))
    side_view(1, "g19_waiting_client_side")
    table(0).interact(spc(1))


def both_on():
    return table(0).is_fight_on() and table(1).is_fight_on() and table(1).get_side_prisoner(0) is not None


def c_countdown():
    T.log("view pitch at the start: host %.1f, client %.1f (server's record of the client %.1f)" % (
        T.pc(0).get_control_rotation().pitch, T.pc(1).get_control_rotation().pitch, spc(1).get_control_rotation().pitch))
    for k in (0, 1):
        c = table(k).get_local_countdown()
        if c:
            S["count_seen"].add(c)
    T.log("countdown seen at start: %s" % sorted(S["count_seen"]))
    T.shot(0, "g19_host_fp_countdown")


def press_loop():
    """runs every frame until the match is over: presses through the real client path, samples the feel.
    Phase 'surge': the host presses at ~6.7/s (a surge) while the client braces (RMB held). Phase 'pause': the host
    stops; when the host's surge has ended (replicated), the client lets go of the brace and presses: a counter-move.
    Phase 'fight': the host presses at ~6.7/s and the client at ~2.2/s until the pin."""
    t0 = table(0)
    now = time.time()
    ph = S.setdefault("phase", "surge")
    if ph == "surge" and S["n"] == 2:
        later(tactile(1), "Debug_LocalInput 2", 0.0)          # the client braces
        S["n"] += 1
    if ph == "surge" and S["n"] >= 12:
        S["phase"], S["pause_t"] = "pause", now
    if S.get("phase") == "pause":
        if not t0.is_surging(spawn(0)) and not S.get("countered"):
            S["countered"] = True
            later(tactile(1), "Debug_LocalInput 3", 0.0)      # let go of the brace...
            later(tactile(1), "Debug_LocalInput 0", 0.04)     # ...and strike as the surge ends
            later(tactile(1), "Debug_LocalInput 1", 0.09)
        if now - S["pause_t"] > 1.4:
            S["phase"] = "fight"
        ph = "pause"
    if not S.get("counter_shot") and prop(t0, "local_counters_seen") > 0:
        S["counter_shot"] = True
        T.shot(0, "g19_host_fp_counter")
    if ph != "pause" and t0.is_fight_on() and now - S["last_press"] >= 0.15:
        S["last_press"] = now
        S["n"] += 1
        later(tactile(0), "Debug_LocalInput 0", 0.0)          # the host: ~6.7 presses a second
        later(tactile(0), "Debug_LocalInput 1", 0.05)
        if ph == "fight" and S["n"] % 3 == 0:                 # the client: ~2.2 presses a second
            later(tactile(1), "Debug_LocalInput 0", 0.0)
            later(tactile(1), "Debug_LocalInput 1", 0.05)
    for k in (0, 1):
        t = table(k)
        c = t.get_local_countdown()
        if c:
            S["count_seen"].add(c)
        if not t.is_fight_on():
            continue
        for side in (0, 1):
            S["lean_max"][k][side] = max(S["lean_max"][k][side], t.get_local_lean_degrees(side))
            p = t.get_side_prisoner(side)
            if p is not None:
                S["mesh_rot_max"][k][side] = max(S["mesh_rot_max"][k][side], mesh_off(p, k)[1])
        a = t.get_side_prisoner(0)
        if a is not None:
            bal = t.get_balance_for(a)
            tilt = prop(t, "local_arm_tilt")
            S["tilt_vals"][k].append(tilt)
            if abs(bal) > 0.15:
                S["tilt_n"][k] += 1
                S["tilt_ok"][k] += 1 if (tilt > 0) == (bal > 0) else 0
    for k in (0, 1):
        sample_table(k)
    if not S["mid_done"] and S["n"] >= 14 and t0.is_fight_on():
        S["mid_done"] = True
        S["feel_mid"] = [unreal.RYTactileFX.is_feel_running(T.pawn(k)) for k in (0, 1)]
        S["free_mid"] = [[any(c.get_name() == "ArmRig%s2" % s and c.is_visible() for c in table(k).get_components_by_class(unreal.PoseableMeshComponent)) for s in "AB"] for k in (0, 1)]
        S["seated_mid"] = [[seated_at(k, table(k).get_side_prisoner(s), s) for s in (0, 1)] for k in (0, 1)]
        T.shot(0, "g19_host_fp_mid")
        side_view(1, "g19_mid_client_side")
        side_view(0, "g19_mid_server_side", 260, 170)
        fp_client("g19_client_fp_mid")
    return (not t0.is_fight_on()) and not t0.is_table_free()


def cap_slam():
    T.shot(0, "g19_host_fp_slam")
    fp_client("g19_client_fp_slam")
    side_view(0, "g19_slam_server_side", 260, 170)
    S["slams_at_cap"] = [prop(table(k), "local_slams_seen") for k in (0, 1)]


def slam_watch():
    for k in (0, 1):
        sample_table(k)
    S.setdefault("over_t", time.time())
    # the picture stalls a frame; with lag (-PktLag) the guest sees the slam later, and that frame must not be the one
    return time.time() - S["over_t"] >= (0.8 if "PktLag" in unreal.SystemLibrary.get_command_line() else 0.18)


def watch_clear():
    for k in (0, 1):
        sample_table(k)
    return table(0).is_table_free() and table(1).is_table_free()


def c_result():
    t0 = table(0)
    T.log("lean max (deg) %s, mesh rot max %s, tilt %s/%s, countdown %s" % (
        S["lean_max"], S["mesh_rot_max"], S["tilt_ok"], S["tilt_n"], sorted(S["count_seen"])))
    T.check("a 3-2-1 countdown showed when the hands locked", len(S["count_seen"]) >= 2, "%s" % sorted(S["count_seen"]))
    T.check("the feel layer ran during the match on both machines", S.get("feel_mid") == [True, True], "%s" % S.get("feel_mid"))
    T.check("the feel layer ended by itself after the match (no endless shake)",
            not any(unreal.RYTactileFX.is_feel_running(T.pawn(k)) for k in (0, 1)),
            "%s" % [unreal.RYTactileFX.is_feel_running(T.pawn(k)) for k in (0, 1)])
    T.check("both free hands grip their pegs mid-match on both machines", S.get("free_mid") == [[True, True], [True, True]], "%s" % S.get("free_mid"))
    T.check("G-20: both sit on their stools in the sitting pose mid-match on both machines",
            S.get("seated_mid") == [[True, True], [True, True]], "%s" % S.get("seated_mid"))
    for k, who in ((0, "server"), (1, "client")):
        T.check("%s: the real table top (BlockAll) never moved; the drawn top bounced on the slam" % who,
                S["real_move"][k] < 0.01 and S["vis_bounce"][k] > 0.5, "real %.3f cm, drawn %.1f cm" % (S["real_move"][k], S["vis_bounce"][k]))
        after = hidden_comps(k)
        T.check("%s: every body's hidden components are exactly as before (nothing left hidden)" % who,
                after == S["hidden_before"][k], "before %s, after %s" % (S["hidden_before"][k], after))
    T.check("the client's counter-move (brace through the surge, strike as it ends) showed on both machines",
            prop(table(0), "local_counters_seen") >= 1 and prop(table(1), "local_counters_seen") >= 1,
            "server %d, client %d" % (prop(table(0), "local_counters_seen"), prop(table(1), "local_counters_seen")))
    for k, who in ((0, "server"), (1, "client")):
        t = table(k)
        for side in (0, 1):
            T.check("%s: side %s's body leaned during the match" % (who, "AB"[side]),
                    S["lean_max"][k][side] > 5.0 and S["mesh_rot_max"][k][side] > 4.0,
                    "lean %.1f, mesh rot %.1f" % (S["lean_max"][k][side], S["mesh_rot_max"][k][side]))
        n, ok = S["tilt_n"][k], S["tilt_ok"][k]
        T.check("%s: the hands tilt with the server's balance" % who, n > 0 and ok >= 0.8 * n, "%d/%d" % (ok, n))
        tv = S["tilt_vals"][k]
        T.check("%s: the tilt moves smoothly (no frame jumps over 25 deg)" % who,
                len(tv) > 10 and max(abs(tv[i + 1] - tv[i]) for i in range(len(tv) - 1)) < 25.0,
                "max step %.1f" % (max(abs(tv[i + 1] - tv[i]) for i in range(len(tv) - 1)) if len(tv) > 1 else -1))
        T.check("%s: the pin was slammed on the table" % who, prop(t, "local_slams_seen") >= 1, "slams %d" % prop(t, "local_slams_seen"))
        T.check("%s: the local player felt their presses" % who, prop(t, "local_presses_felt") > 3, "%d" % prop(t, "local_presses_felt"))
        T.check("%s: side A (the host) won" % who, t.get_last_winner_side() == 0)
    # restore: every body on both machines is back on its own base offset, arm shown
    for k, who in ((0, "server"), (1, "client")):
        pawns = [p for p in T.actors(k, unreal.CH_Prisoner)]
        for p in pawns:
            dl, dr = mesh_off(p, k)
            bl, br = base_off(p, k)
            T.check("%s: %s's body mesh and base offset are back exactly" % (who, p.get_name()), dl < 0.01 and dr < 0.01 and bl < 0.01 and br < 0.01, "mesh %.3f cm %.3f deg, base %.3f cm %.3f deg" % (dl, dr, bl, br))
            T.check("%s: %s's arms are shown again" % (who, p.get_name()), not arm_hidden(p) and not arm_hidden(p, "LeftArm"))
            T.check("%s: %s stood up again (not seated, standing pose)" % (who, p.get_name()),
                    not p.is_seated() and "SIT" not in anim_state(p).upper(), anim_state(p))
        for side in (0, 1):
            T.check("%s: nothing left posed for side %s" % (who, "AB"[side]), not table(k).is_body_posed(side) and table(k).get_local_lean_degrees(side) == 0.0)
    fp_after = view_meshes_hidden(0)
    T.check("host's first-person tool / arm came back after the match", fp_after == S["fp_before"], "before %s, after %s" % (S["fp_before"], fp_after))
    T.check("G-17 money unchanged: the winner took both stakes (+$50 net)", coins(spawn(0)) - S["c0"] == 50, "host %+d" % (coins(spawn(0)) - S["c0"]))
    T.check("G-17 money unchanged: the loser lost $50", coins(spawn(1)) - S["c1"] == -50, "client %+d" % (coins(spawn(1)) - S["c1"]))


steps = [
    (3.0, s_setup), (2.2, c_waiting),
    ("until", 5.0, both_on, "the match started on both machines"),
    (0.05, c_countdown), ("until", 4.0, lambda: not table(0).is_counting(), "count over"),
    ("until", 20.0, press_loop, "the match is over (a pin)"),
    ("until", 2.0, slam_watch, "0.18 s after the pin (sampling the bounce)"),
    (0.0, cap_slam),
    ("until", 12.0, watch_clear, "the table cleared"),
    (1.2, c_result),
]
T.run("g19_arm_wrestle_feel", steps)

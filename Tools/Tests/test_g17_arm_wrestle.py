# Rocket Yard - G-17 / G-20: arm wrestling is a two-player sit-down table. 2 player PIE (listen server + 1 client).
# - G-20: no ring / platform: a table with a stool on each side (A at -X, B at +X, side-coloured cushions); there is
#   no NPC champion.
# - The host takes a side ([E]): the server sits the host on side A's stool facing side B (the character's replicated
#   seat: attached to the stool, the sitting pose on both machines) and the host waits; no money
#   is taken while waiting (both stakes go in when the match starts). Alone, no match ever starts (the old Iri Kemal
#   sat down after 6 s); stepping back costs nothing.
# - A stale waiting side is freed before anyone joins against it: the host waits, is moved off the platform, and the
#   client joins in the same frame (before the table's tick): no match, nobody pays, the host's side is freed, the
#   client just takes a side and waits. Getting up puts the player on his feet behind the stool (not seated, not in
#   the table).
# - The host takes a side again, then the client joins: the client is seated on side B. Both pawns sit on opposite
#   stools facing each other, in the sitting pose, on the server and on the client (the client's own view too).
# - A match plays out from real inputs (Debug_LocalInput: the host presses at ~6.7/s, the client at ~2/s): the host's
#   surge and the leaning arms show on both machines, the host pins the client and takes both stakes (+$50 net),
#   the client loses $50; both sessions end, both stand up on both machines and nobody is left inside the table.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {"surge_srv": False, "surge_cli": False, "tilt_ok": [0, 0], "tilt_n": [0, 0], "tick": 0}


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def spc(k):
    """The server's controller of player k (0 host, 1 client)."""
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    """The server's pawn of player k."""
    return spc(k).get_controlled_pawn()


def table(k):
    t0 = T.actors(0, unreal.ArmWrestleTable)[0]
    if k == 0:
        return t0
    return min(T.actors(k, unreal.ArmWrestleTable), key=lambda a: (a.get_actor_location() - t0.get_actor_location()).length())


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def station(k):
    t = tactile(k)
    return t.get_active_station() if t else None


def coins(p):
    return p.get_stash_component().get_editor_property("personal_black_market_coins")


def yaw_diff(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


def dist2d(a, b):
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5


def seat_of(k, pawn):
    """the scene component pawn (in world k) is attached to, or None"""
    root = pawn.get_editor_property("root_component") if pawn else None
    return root.get_attach_parent() if root else None


def anim_state(p):
    ai = p.get_editor_property("mesh").get_anim_instance() if p else None
    return str(ai.get_anim_state()) if ai else "none"


def at_side(k, pawn, side, tol=30.0):
    """pawn (in world k) sits on the side's stool (attached to its seat, over it) and faces the other side"""
    t = table(k)
    if pawn is None:
        return False
    seat = t.get_side_seat(side)
    return (seat is not None and seat_of(k, pawn) == seat and pawn.is_seated()
            and dist2d(pawn.get_actor_location(), seat.get_world_location()) < tol
            and yaw_diff(pawn.get_actor_rotation().yaw, t.get_side_facing_yaw(side)) < 12.0)


def sitting_pose(p):
    return "SIT_STOOL" in anim_state(p).upper()


def where(k, pawn, side):
    t = table(k)
    if pawn is None:
        return "no pawn"
    seat = t.get_side_seat(side)
    return "at %s (seat %s), attached to %s, seated %s, yaw %.1f (want %.1f), anim %s" % (
        pawn.get_actor_location(), seat.get_world_location() if seat else None,
        seat_of(k, pawn).get_name() if seat_of(k, pawn) else None, pawn.is_seated(),
        pawn.get_actor_rotation().yaw, t.get_side_facing_yaw(side), anim_state(pawn))


def stood_up(k, pawn):
    """pawn (in world k) is on its feet again: not seated, not attached, the capsule collides, not in the table"""
    if pawn is None:
        return False
    t = table(k)
    cap = pawn.get_editor_property("capsule_component")
    d = dist2d(pawn.get_actor_location(), t.get_actor_location())
    return (not pawn.is_seated() and seat_of(k, pawn) is None and not sitting_pose(pawn) and d > 85.0
            and "QUERY_AND_PHYSICS" in str(cap.get_collision_enabled()).upper())


def up_info(k, pawn):
    if pawn is None:
        return "no pawn"
    t = table(k)
    return "seated %s, attached %s, anim %s, %.0f cm from the table centre, collision %s" % (
        pawn.is_seated(), seat_of(k, pawn), anim_state(pawn), dist2d(pawn.get_actor_location(), t.get_actor_location()),
        pawn.get_editor_property("capsule_component").get_collision_enabled())


BONES = ("Hips", "Spine2", "Head", "RightArm", "LeftArm", "RightForeArm", "LeftUpLeg", "LeftLeg", "LeftFoot")


def log_bones(k, pawn, side):
    """where the seated pose puts the body, in the seat's frame (x forward to the table, z up from the floor)"""
    seat = table(k).get_side_seat(side)
    if pawn is None or seat is None:
        return
    m = pawn.get_editor_property("mesh")
    o = seat.get_world_location()
    f = seat.get_forward_vector()
    out = []
    for b in BONES:
        w = m.get_socket_location(b)
        d = w - o
        out.append("%s(%.0f,%.0f,%.0f)" % (b, d.x * f.x + d.y * f.y, -d.x * f.y + d.y * f.x, d.z))
    T.log("%s seated bones (seat frame): %s" % (T.side(k), " ".join(out)))


def arm_parts(k):
    """G-32: per side the clasped right arm, the open right arm, the left arm on the peg"""
    parts = [c for c in table(k).get_components_by_class(unreal.PoseableMeshComponent) if c.get_name().startswith("ArmRig")]
    return sorted(parts, key=lambda c: c.get_name())


def arms_visible(k):
    return [c.is_visible() for c in arm_parts(k)]


def has_part(k, name):
    return any(c.get_name() == name for c in table(k).get_components_by_class(unreal.SceneComponent))


def off_end(pawn, side):
    """Stand pawn on the ground off the platform at the side's open end (A: -X, B: +X)"""
    t = table(0)
    sign = -1 if side == 0 else 1
    pawn.set_actor_location(t.get_actor_location() + t.get_actor_forward_vector() * (sign * 190) + V(0, 0, 100), False, True)


# ------------------------------------------------------------------ alone at the table

def s_setup():
    t = table(0)
    T.check("the table and both stools are built on both machines (drum, stools, elbow pads, pegs, seats)",
            all(has_part(k, n) for k in (0, 1) for n in ("TableMesh", "StoolSeatA", "StoolSeatB", "ElbowPadA", "ElbowPadB",
                                                          "GripPegA", "GripPegB", "SeatA", "SeatB")))
    T.check("G-20: no ring any more (no platform, posts, ropes, floor pads)",
            not any(has_part(k, n) for k in (0, 1) for n in ("PlatformBase", "PlatformMat", "Post0", "Rope0", "Trim0", "FloorPadA")))
    top = [c for c in t.get_components_by_class(unreal.StaticMeshComponent) if c.get_name() == "TableMesh"][0]
    h = top.get_world_location().z + top.static_mesh.get_bounding_box().max.z - t.get_actor_location().z
    T.check("G-20: a sit-down table (top %.0f cm above the ground)" % h, 55.0 < h < 62.0)
    T.check("no NPC champion at the table (no skeletal mesh on it)",
            len(t.get_components_by_class(unreal.SkeletalMeshComponent)) == 0)
    off_end(spawn(0), 0)
    off_end(spawn(1), 1)
    for k in (0, 1):
        spawn(k).get_stash_component().add_personal_coins(200)
    S["c0"] = coins(spawn(0))
    S["c1"] = coins(spawn(1))
    t.interact(spc(0))
    T.log("host took side %d" % t.get_side_of(spawn(0)))


def c_alone():
    t = table(0)
    T.check("alone: the host waits for an opponent (server)", t.is_waiting_for_opponent() and not t.is_fight_on())
    T.check("alone: the client sees the table waiting (replicated)", table(1).is_waiting_for_opponent())
    T.check("the host took side A (nearest free side)", t.get_side_of(spawn(0)) == 0)
    T.check("the host is in the arm wrestle session", station(0) == table(0))
    T.check("waiting takes no money (the stakes go in when the match starts)", coins(spawn(0)) == S["c0"], "coins %d -> %d" % (S["c0"], coins(spawn(0))))
    T.check("server: the host sits on side A's stool facing side B", at_side(0, spawn(0), 0), where(0, spawn(0), 0))
    T.check("server: the host plays the sitting pose", sitting_pose(spawn(0)), anim_state(spawn(0)))
    T.check("host's view turned to the other side", yaw_diff(T.pc(0).get_control_rotation().yaw, t.get_side_facing_yaw(0)) < 5.0,
            "control yaw %.1f" % T.pc(0).get_control_rotation().yaw)
    host_on_client = table(1).get_side_prisoner(0)
    T.check("client: sees the host seated on side A's stool facing B", host_on_client is not None and host_on_client != T.pawn(1)
            and at_side(1, host_on_client, 0, 40.0), where(1, host_on_client, 0))
    T.check("client: sees the host in the sitting pose (replicated seat)", host_on_client is not None and sitting_pose(host_on_client),
            anim_state(host_on_client))
    log_bones(1, host_on_client, 0)
    for k, who in ((0, "host"), (1, "client")):
        vis = arms_visible(k)
        T.check("%s: only side A's arm is up on the table while waiting" % who,
                vis == [False, True, True, False, False, False], "%s" % vis)


def c_still_alone():
    t = table(0)
    T.check("alone for 9 s: still no match (no NPC sits down)", t.is_waiting_for_opponent() and not t.is_fight_on()
            and table(1).is_waiting_for_opponent())
    T.check("alone: the host is still in the session at the table", station(0) == table(0))
    T.check("alone: still no money taken", coins(spawn(0)) == S["c0"])
    later(tactile(0), "Debug_LocalInput 4", 0.0)  # step back


def c_cancelled():
    T.check("stepping back while waiting frees the table (both machines)", table(0).is_table_free() and table(1).is_table_free())
    T.check("getting up: the host stands behind the stool (server)", stood_up(0, spawn(0)), up_info(0, spawn(0)))
    host_on_client = [p for p in T.actors(1, unreal.CH_Prisoner) if p != T.pawn(1)]
    T.check("getting up: the client sees the host standing again", len(host_on_client) == 1 and stood_up(1, host_on_client[0]),
            up_info(1, host_on_client[0]) if host_on_client else "none")
    T.check("stepping back ends the session", station(0) is None)
    T.check("stepping back costs nothing", coins(spawn(0)) == S["c0"], "coins %d (start %d)" % (coins(spawn(0)), S["c0"]))


def s_rejoin():
    off_end(spawn(0), 0)
    table(0).interact(spc(0))


# ------------------------------------------------------------------ a stale waiting side (fix: nobody pays for it)

def s_stale_join():
    t = table(0)
    T.check("stale case: the host waits on side A", t.is_waiting_for_opponent() and t.get_side_of(spawn(0)) == 0)
    # the host leaves the platform and the client presses [E] in the same frame, before the table's own tick or the
    # tactile range check could notice
    far = t.get_actor_location() + unreal.MathLibrary.get_right_vector(t.get_actor_rotation()) * 900 + V(0, 0, 150)
    spawn(0).set_actor_location(far, False, True)
    off_end(spawn(1), 1)
    t.interact(spc(1))
    T.check("stale case: no match starts against a player who left", not t.is_fight_on() and t.is_waiting_for_opponent())
    T.check("stale case: the gone host's side was freed", t.get_side_of(spawn(0)) == -1)
    T.check("stale case: the client took a side and waits", t.get_side_of(spawn(1)) != -1)
    T.check("stale case: nobody paid anything", coins(spawn(0)) == S["c0"] and coins(spawn(1)) == S["c1"],
            "host %+d, client %+d" % (coins(spawn(0)) - S["c0"], coins(spawn(1)) - S["c1"]))


def c_stale_after():
    T.check("stale case: the host's session ended", station(0) is None)
    T.check("stale case: the client is in the session, waiting (client view)", station(1) == table(1) and table(1).is_waiting_for_opponent())
    later(tactile(1), "Debug_LocalInput 4", 0.0)  # the client steps back too


def c_stale_cleared():
    T.check("stale case: the table is free again, money unchanged", table(0).is_table_free() and coins(spawn(0)) == S["c0"]
            and coins(spawn(1)) == S["c1"])


def s_client_joins():
    T.check("the host waits again on side A", table(0).is_waiting_for_opponent() and table(0).get_side_of(spawn(0)) == 0)
    table(0).interact(spc(1))


# ------------------------------------------------------------------ face to face

def both_placed():
    host_on_client = table(1).get_side_prisoner(0)
    return (table(0).is_fight_on() and table(1).is_fight_on()
            and at_side(0, spawn(0), 0) and at_side(0, spawn(1), 1)
            and at_side(1, host_on_client, 0, 40.0) and at_side(1, T.pawn(1), 1, 40.0))


def c_facing():
    t = table(0)
    T.check("the second player started the match (server)", t.is_fight_on())
    T.check("the client took side B", t.get_side_of(spawn(1)) == 1 and table(1).get_side_of(T.pawn(1)) == 1)
    T.check("the client is in the arm wrestle session", station(1) == table(1))
    for k, who in ((0, "server"), (1, "client")):
        a = table(k).get_side_prisoner(0)
        b = table(k).get_side_prisoner(1)
        T.check("%s: side A pawn seated on its stool facing B" % who, at_side(k, a, 0, 40.0), where(k, a, 0))
        T.check("%s: side B pawn seated on its stool facing A" % who, at_side(k, b, 1, 40.0), where(k, b, 1))
        T.check("%s: both play the sitting pose" % who, a is not None and b is not None and sitting_pose(a) and sitting_pose(b),
                "%s / %s" % (anim_state(a), anim_state(b)))
        if a is not None and b is not None:
            pa, pb = a.get_actor_location(), b.get_actor_location()
            d = dist2d(pa, pb)
            ab = V(pb.x - pa.x, pb.y - pa.y, 0) * (1.0 / max(d, 1.0))
            fa = a.get_actor_forward_vector()
            fb = b.get_actor_forward_vector()
            T.check("%s: the two face each other across the table" % who,
                    ab.x * fa.x + ab.y * fa.y > 0.95 and -(ab.x * fb.x + ab.y * fb.y) > 0.95 and 70.0 < d < 160.0,
                    "distance %.0f" % d)
        vis = arms_visible(k)
        T.check("%s: both arms and the clasped fists are on the table" % who, vis == [True, False, True, True, False, True], "%s" % vis)
    T.check("client's own view turned to the host's side", yaw_diff(T.pc(1).get_control_rotation().yaw, table(1).get_side_facing_yaw(1)) < 5.0,
            "control yaw %.1f" % T.pc(1).get_control_rotation().yaw)
    T.check("both stakes are on the table", coins(spawn(0)) == S["c0"] - 50 and coins(spawn(1)) == S["c1"] - 50,
            "host %d, client %d" % (coins(spawn(0)) - S["c0"], coins(spawn(1)) - S["c1"]))


def fp_client(name):
    """the client's first-person view: a capture from its camera (its own body hidden, as in first person)"""
    pcm = T.pc(1).player_camera_manager
    loc = pcm.get_camera_location()
    fwd = unreal.MathLibrary.get_forward_vector(pcm.get_camera_rotation())
    T.capture(1, loc, loc + fwd * 100.0, name, hide=[T.pawn(1)])


def capture():
    for k in (0, 1):
        t = table(k)
        right = unreal.MathLibrary.get_right_vector(t.get_actor_rotation())
        eye = t.get_actor_location() + right * 200 - t.get_actor_forward_vector() * 50 + V(0, 0, 150)
        T.capture(k, eye, t.get_actor_location() + V(0, 0, 70), "g17_both_seated_" + T.side(k))
    T.shot(0, "g17_host_fp_seated")
    fp_client("g17_client_fp_seated")
    log_bones(0, table(0).get_side_prisoner(1), 1)


# ------------------------------------------------------------------ the match

def fight_tick():
    S["tick"] += 1
    if table(0).is_fight_on():
        later(tactile(0), "Debug_LocalInput 0", 0.0)          # the host: ~6.7 presses a second
        later(tactile(0), "Debug_LocalInput 1", 0.05)
        if S["tick"] % 3 == 0:                                # the client: ~2.2 presses a second, from its machine
            later(tactile(1), "Debug_LocalInput 0", 0.0)
            later(tactile(1), "Debug_LocalInput 1", 0.05)
    if table(0).is_surging(spawn(0)):
        S["surge_srv"] = True
    host_on_client = table(1).get_side_prisoner(0)
    if host_on_client is not None and table(1).is_surging(host_on_client):
        S["surge_cli"] = True
    for k in (0, 1):
        side_a = table(k).get_side_prisoner(0)
        if side_a is None or not table(k).is_fight_on():
            continue
        bal = table(k).get_balance_for(side_a)
        tilt = table(k).get_editor_property("local_arm_tilt")
        if abs(bal) > 0.15:
            S["tilt_n"][k] += 1
            S["tilt_ok"][k] += 1 if (tilt > 0) == (bal > 0) else 0
    if S["tick"] == 20:
        capture_mid()


def capture_mid():
    t = table(1)
    right = unreal.MathLibrary.get_right_vector(t.get_actor_rotation())
    T.capture(1, t.get_actor_location() + right * 260 + V(0, 0, 190), t.get_actor_location() + V(0, 0, 110), "g17_match_client")


def c_result():
    T.log("surge seen: server %s, client %s; tilt %s/%s" % (S["surge_srv"], S["surge_cli"], S["tilt_ok"], S["tilt_n"]))
    T.check("the host's steady pushing showed as a surge on the server", S["surge_srv"])
    T.check("the client saw the host's surge (replicated)", S["surge_cli"])
    for k, who in ((0, "server"), (1, "client")):
        n, ok = S["tilt_n"][k], S["tilt_ok"][k]
        T.check("%s: the arms lean with the server's balance" % who, n > 0 and ok >= 0.8 * n, "%d/%d" % (ok, n))
        T.check("%s: side A (the host) won the match" % who, table(k).get_last_winner_side() == 0, "winner %d" % table(k).get_last_winner_side())
    T.check("the winner took both stakes (+$50 net)", coins(spawn(0)) - S["c0"] == 50, "host %+d" % (coins(spawn(0)) - S["c0"]))
    T.check("the loser lost the $50 stake", coins(spawn(1)) - S["c1"] == -50, "client %+d" % (coins(spawn(1)) - S["c1"]))
    T.check("both sessions ended", station(0) is None and station(1) is None)
    vis0, vis1 = arms_visible(0), arms_visible(1)
    T.check("the arms left the table on both machines", not any(vis0) and not any(vis1), "%s %s" % (vis0, vis1))
    for k, who in ((0, "server"), (1, "client")):
        for p in T.actors(k, unreal.CH_Prisoner):
            T.check("%s: %s stood up from the stool, clear of the table" % (who, p.get_name()), stood_up(k, p), up_info(k, p))
    T.shot(0, "g17_host_after_up")


FIGHT = [(0.15, fight_tick)] * 80

steps = [
    (3.0, s_setup), (1.0, c_alone), (8.0, c_still_alone), (1.0, c_cancelled),
    (1.2, s_rejoin), (0.8, s_stale_join), (0.6, c_stale_after), (1.0, c_stale_cleared),
    (1.2, s_rejoin), (1.2, s_client_joins),
    ("until", 4.0, both_placed, "both pawns seated on their stools on both machines"),
    (0.3, c_facing), (0.2, capture),
] + FIGHT + [
    ("until", 16.0, lambda: table(0).is_table_free() and table(1).is_table_free(), "the match ended and the table cleared"),
    (0.8, c_result),
]
T.run("g17_arm_wrestle", steps)

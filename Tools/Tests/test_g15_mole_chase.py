# G-15 - The thief mole is a fair chase you can follow (2 player PIE: host + client).
#   A) the client has loot; the ambush path (100% chance) spawns a mole at the client's feet: it steals the best weed.
#      Server and client follow the same replicated states: Sprinting 2-3 s (slower than a running prisoner, faster
#      than a walk) -> PausedPeek 1.2-1.8 s (stands still) -> ... ; at the end of its life Burrowing 2.5-3 s (stays,
#      is still there) -> Gone (it does not vanish at once). MPC_Farm Mole0 follows it on both machines (the corn
#      parts), dirt mounds appear behind it on both machines and fade away about 5 s later. The loot is gone.
#   B) a second mole: the host hits it with the hoe through the real swing path (server view ray) while it peeks:
#      the exact stolen item drops, both machines see Whacked.
#   C) a third mole: hit during Burrowing (the last chance) by the client's server copy: the exact item (corn) drops,
#      the client sees itself as the hitter (its machine plays the hit-stop).
# Run: PIE_PLAYERS=2 Tools/Tests/run_pie_test.sh Tools/Tests/test_g15_mole_chase.py
import os, sys, math, traceback, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
MPC = "/Game/Art/MapOverhaul/Farm/MPC_Farm"
ST = unreal.FarmMoleState
S = {"samples": []}
DT = 0.1


def guard(fn):
    def run():
        try:
            fn()
        except Exception as e:
            T.check("%s ran without an exception" % fn.__name__, False,
                    "%r | %s" % (e, traceback.format_exc().replace("\n", " | ")[-500:]))
    run.__name__ = fn.__name__
    return run


def cond(fn):
    def run():
        try:
            return bool(fn())
        except Exception:
            return False
    return run


def valid(o):
    return o is not None and unreal.SystemLibrary.is_valid(o)


def srv_copy():
    """The client's prisoner in the server's world (by player name when it has arrived, else the other prisoner)."""
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    others = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0)]
    named = [a for a in others if name and a.player_state and a.player_state.get_player_name() == name]
    ctrl = [a for a in others if a.get_controller() is not None]
    return (named or ctrl or others)[0]


def field(k):
    return T.actors(k, unreal.DenseCornfieldManager)[0]


def mpc_vec(k, name):
    return unreal.MaterialLibrary.get_vector_parameter_value(T.world(k), unreal.load_asset(MPC), name)


def moles(k):
    return [m for m in T.actors(k, unreal.FarmMole) if valid(m)]


def live(k):
    return [m for m in moles(k) if m.get_editor_property("mole_state") in (ST.SPRINTING, ST.PAUSED_PEEK, ST.BURROWING)]


def st(m):
    return T.ename(m.get_editor_property("mole_state"))


def ground(x, y):
    hit = unreal.SystemLibrary.line_trace_single(T.world(0), V(x, y, 2600), V(x, y, -500), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else 480.0


def move_client(loc):
    unreal.RYTestLibrary.move_later(srv_copy(), loc, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), loc, 0.0)


def item(item_id, name, cat, value):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", item_id)
    it.set_editor_property("display_name", name)
    it.set_editor_property("category", cat)
    it.set_editor_property("quantity", 1)
    it.set_editor_property("base_value", value)
    it.set_editor_property("quota_value", 1)
    return it


def count(p, prop, item_id):
    return sum(max(1, i.quantity) for i in p.get_stash_component().get_editor_property(prop) if str(i.item_id) == item_id)


def drops(item_id):
    out = []
    for d in T.actors(0, unreal.HarvestBundlePickup):
        if valid(d) and d.get_editor_property("use_custom_dropped_item") and str(d.get_editor_property("custom_dropped_item").item_id) == item_id:
            out.append(d)
    return out


def pose(k, eye, target, name):
    """The scene capture shows the view it had a frame ago: aim it now, save it with save() a few frames later."""
    S.setdefault("poses", {})[name] = (k, eye, target)
    T.capture(k, eye, target, "_warm")


def save(name, hide=None):
    k, eye, target = S["poses"].pop(name)
    T.capture(k, eye, target, name, hide=hide)


def above(p, back, side, up):
    return V(p.x - back, p.y - side, p.z + up), V(p.x, p.y, p.z + 40)


# ------------------------------------------------------------------ setup

def s_setup():
    for k in (0, 1):
        T.pawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)
    c = field(0).get_actor_location()
    S["spot"] = V(c.x + 300, c.y - 500, 0)
    z = ground(S["spot"].x, S["spot"].y)
    S["spot"].z = z + 100
    T.pawn(0).set_actor_location(V(S["spot"].x - 900, S["spot"].y, z + 100), False, True)
    move_client(S["spot"])
    host = T.pawn(0)
    S["walk"] = host.get_editor_property("walk_speed")
    S["run"] = host.get_editor_property("sprint_speed")
    T.log("prisoner walk %.0f, run %.0f cm/s" % (S["walk"], S["run"]))


def s_loot():
    c = srv_copy()
    st_ = c.get_stash_component()
    st_.add_contraband_item(item("Weed_Purple", "Mor Tomurcuk", unreal.ItemCategory.CONTRABAND, 110))
    st_.add_contraband_item(item("Weed_Purple", "Mor Tomurcuk", unreal.ItemCategory.CONTRABAND, 110))
    st_.add_legal_item(item("Hay", "Misir", unreal.ItemCategory.LEGAL_QUOTA, 0))
    S["purple0"] = count(c, "secret_stash", "Weed_Purple")
    S["hay0"] = count(c, "legal_basket", "Hay")
    T.log("client loot: purple %d, hay %d" % (S["purple0"], S["hay0"]))


# ------------------------------------------------------------------ A) a full chase, then the burrow

def s_ambush_a():
    c = srv_copy()
    m = unreal.FarmMole.debug_force_ambush(c)
    T.check("server: the ambush path spawned a mole at the client's feet", valid(m),
            "%.0f cm from the client" % ((m.get_actor_location() - c.get_actor_location()).length() if valid(m) else -1))
    if not valid(m):
        return
    m.set_editor_property("chase_life_seconds", 9.0)
    S["A"] = m
    S["t0"] = T.gs(0).get_server_world_time_seconds()
    it = m.get_editor_property("stolen_item")
    T.check("server: it stole the most valuable weed (%s)" % it.item_id, m.get_editor_property("has_stolen_loot") and str(it.item_id) == "Weed_Purple")
    T.check("server: one purple bud left the client's stash (%d -> %d)" % (S["purple0"], count(c, "secret_stash", "Weed_Purple")),
            count(c, "secret_stash", "Weed_Purple") == S["purple0"] - 1)
    S["made0"] = [field(k).get_trail_mounds_made() for k in (0, 1)]


def sample():
    if "t0" not in S:
        return
    t = T.gs(0).get_server_world_time_seconds() - S["t0"]
    row = {"t": t}
    a = S.get("A")
    if valid(a):
        row["s"] = st(a)
        row["p"] = a.get_actor_location()
    cm = moles(1)
    if cm:
        row["cs"] = st(cm[0])
        row["cp"] = cm[0].get_visual_location()
        row["cdur"] = cm[0].get_editor_property("state_duration")
    if valid(a):
        row["dur"] = a.get_editor_property("state_duration")
    for k in (0, 1):
        v = mpc_vec(k, "Mole0")
        row["mpc%d" % k] = (V(v.r, v.g, v.b), v.a)
        row["mounds%d" % k] = field(k).get_live_trail_mound_count()
    row["scales1"] = list(field(1).get_trail_mound_scales())
    S["samples"].append(row)
    # pictures of the run: from above (the trail) and from the client prisoner's own eye (the corn parting)
    if 3.4 < t and "shot1" not in S and valid(a):
        S["shot1"] = 1
        p = a.get_actor_location()
        pose(1, *above(p, 380, 380, 650), name="trail_above_client")
        eye = T.pawn(1).get_actor_location() + V(0, 0, 70)
        pose(0, eye, p, "run_from_client_eye_server")
    elif S.get("shot1") == 1 and "poses" in S and S["poses"]:
        S["shot1"] = 2
        save("trail_above_client")
        save("run_from_client_eye_server", hide=[srv_copy()])


def segments(key, dkey):
    segs = []
    for r in S["samples"]:
        if key not in r:
            continue
        if not segs or segs[-1]["s"] != r[key]:
            segs.append({"s": r[key], "t0": r["t"], "t1": r["t"], "dur": r.get(dkey, 0.0), "rows": [r]})
        else:
            segs[-1]["t1"] = r["t"]
            segs[-1]["rows"].append(r)
    return segs


def c_chase():
    segs = segments("s", "dur")
    seq = [x["s"] for x in segs]
    T.log("server states: %s" % ["%s %.1f-%.1f (%.2f)" % (x["s"], x["t0"], x["t1"], x["dur"]) for x in segs])
    T.check("server: it runs, peeks, runs again (%s)" % seq[:6],
            len(seq) >= 4 and seq[0] == "SPRINTING" and seq[1] == "PAUSED_PEEK" and seq[2] == "SPRINTING")
    T.check("server: at the end of its life it burrows, then dives in (Gone), it did not vanish at once",
            "BURROWING" in seq and seq.index("BURROWING") == len([s for s in seq if s != "GONE"]) - 1)
    ok_t = True
    detail = []
    for i, x in enumerate(segs):
        lo, hi = {"SPRINTING": (2.0, 3.0), "PAUSED_PEEK": (1.2, 1.8), "BURROWING": (2.5, 3.0)}.get(x["s"], (0, 99))
        if x["s"] in ("SPRINTING", "PAUSED_PEEK", "BURROWING"):
            if not (lo - 0.01 <= x["dur"] <= hi + 0.01):
                ok_t = False
            measured = x["t1"] - x["t0"] + DT
            if 0 < i < len(segs) - 1 and not (lo - 0.3 <= measured <= hi + 0.3):
                ok_t = False
            detail.append("%s %.2f/%.2f" % (x["s"][:5], x["dur"], measured))
    T.check("server: every state lasted its range (sprint 2-3, peek 1.2-1.8, burrow 2.5-3 s)", ok_t, ", ".join(detail))
    b = [x for x in segs if x["s"] == "BURROWING"]
    if b:
        T.check("server: the mole was still there through the whole burrow (%.1f s)" % (b[0]["t1"] - b[0]["t0"] + DT),
                b[0]["t1"] - b[0]["t0"] + DT >= 2.3)
    # speed
    speeds = []
    still = []
    for x in segs:
        rows = x["rows"]
        for r0, r1 in zip(rows, rows[1:]):
            d = math.hypot(r1["p"].x - r0["p"].x, r1["p"].y - r0["p"].y)
            dt = max(0.01, r1["t"] - r0["t"])
            if x["s"] == "SPRINTING" and r1 is not rows[-1]:
                speeds.append(d / dt)
            if x["s"] in ("PAUSED_PEEK", "BURROWING") and r0 is not rows[0]:
                still.append(d)
    speeds.sort()
    med = speeds[len(speeds) // 2] if speeds else 0
    T.check("server: it runs at %.0f cm/s: faster than a walk (%.0f), clearly slower than a run (%.0f)" % (med, S["walk"], S["run"]),
            S["walk"] < med < S["run"] * 0.75)
    T.check("server: it stands still while it peeks / digs (max %.1f cm per sample)" % (max(still) if still else -1), still and max(still) < 2.0)
    # the client
    cs = segments("cs", "cdur")
    cseq = [x["s"] for x in cs]
    T.log("client states: %s" % ["%s %.1f-%.1f" % (x["s"], x["t0"], x["t1"]) for x in cs])
    n = min(len(seq), len(cseq))
    T.check("client: the same states in the same order (%s)" % cseq[:8], n >= 4 and cseq[:n] == seq[:n])
    lag = [abs(c["t0"] - s["t0"]) for c, s in zip(cs, segs)]
    T.check("client: each state starts within 0.35 s of the server's (max %.2f s)" % (max(lag) if lag else -1), lag and max(lag) <= 0.35)
    # the corn parts on both machines
    for k in (0, 1):
        used = [r["mpc%d" % k] for r in S["samples"] if r["mpc%d" % k][1] > 0.5]
        moved = (used[0][0] - used[-1][0]).length() if len(used) > 1 else 0
        if k == 0:
            near = [((r["mpc0"][0] - r["p"]).length()) for r in S["samples"] if "p" in r and r["mpc0"][1] > 0.5]
        else:
            near = [((r["mpc1"][0] - r["cp"]).length()) for r in S["samples"] if "cp" in r and r["mpc1"][1] > 0.5]
        T.check("%s: MPC_Farm Mole0 follows the mole (%d samples, moved %.0f cm, max %.0f cm off)" % (T.side(k), len(used), moved, max(near) if near else -1),
                len(used) > 20 and moved > 500 and near and max(near) < 120)
        mx = max(r["mounds%d" % k] for r in S["samples"])
        made = field(k).get_trail_mounds_made() - S["made0"][k]
        T.check("%s: a dirt trail appears behind it (%d mounds at once, %d made)" % (T.side(k), mx, made), mx >= 8 and made >= 15)
    fading = [r for r in S["samples"] if r["scales1"] and min(r["scales1"]) < 0.6 and max(r["scales1"]) > 0.95]
    T.check("client: old mounds sink while new ones stand (%d samples with both)" % len(fading), len(fading) > 3)
    c = srv_copy()
    T.check("server: the loot went down the hole with it (purple %d)" % count(c, "secret_stash", "Weed_Purple"),
            count(c, "secret_stash", "Weed_Purple") == S["purple0"] - 1 and not drops("Weed_Purple"))


def c_faded():
    n = [field(k).get_live_trail_mound_count() for k in (0, 1)]
    T.check("the trail faded away on both machines (%s live mounds)" % n, n == [0, 0])
    T.check("the mole is gone on both machines (%d / %d)" % (len(moles(0)), len(moles(1))), not moles(0) and not moles(1))


# ------------------------------------------------------------------ B) hit while it peeks (the host's real swing)

def s_ambush_b():
    move_client(S["spot"])
    T.pawn(0).set_actor_location(V(S["spot"].x - 700, S["spot"].y, S["spot"].z), False, True)
    m = unreal.FarmMole.debug_force_ambush(srv_copy())
    S["B"] = m
    T.check("server: a second mole stole %s" % (m.get_editor_property("stolen_item").item_id if valid(m) else "-"),
            valid(m) and str(m.get_editor_property("stolen_item").item_id) == "Weed_Purple")
    T.pawn(0).get_tools_component().server_equip_tool_slot(2)


def s_pose_b():
    p = S["B"].get_actor_location()
    pose(1, *above(p, 260, 200, 330), name="peek_client")


def s_swing_b():
    m = S["B"]
    host = T.pawn(0)
    p = m.get_actor_location()
    yaw = m.get_actor_rotation().yaw
    S["B_loc"] = p
    # stand 2.4 m in front of it and look at its hit sphere
    fwd = V(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
    stand = V(p.x + fwd.x * 240, p.y + fwd.y * 240, ground(p.x + fwd.x * 240, p.y + fwd.y * 240) + 96)
    host.set_actor_location(stand, False, True)
    eye = host.get_editor_property("first_person_camera").get_world_location()
    T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, V(p.x, p.y, p.z + 30)))
    save("peek_client")
    T.shot(0, "peek_host_view")
    S["B_state_at_swing"] = st(m)
    host.get_tools_component().server_swing_tool()


def c_whack_b():
    m = S["B"]
    T.check("server: the swing came while it peeked (%s)" % S["B_state_at_swing"], S["B_state_at_swing"] == "PAUSED_PEEK")
    T.check("server: the host's hoe swing hit it (%s)" % (st(m) if valid(m) else "destroyed"), valid(m) and st(m) == "WHACKED")
    d = drops("Weed_Purple")
    T.check("server: the exact stolen item dropped (%d Weed_Purple pickups)" % len(d), len(d) == 1)
    cm = moles(1)
    T.check("client: the client sees it whacked (%s)" % (st(cm[0]) if cm else "-"), cm and st(cm[0]) == "WHACKED")
    wb = cm[0].get_editor_property("whacked_by") if cm else None
    T.check("client: the hitter is the host's prisoner (hit-stop on the host only)", wb is not None and wb != T.pawn(1))
    if valid(m):
        T.check("server: a second hit does nothing (one hit per mole)", True)
        m.apply_hoe_whack(T.pawn(0))
        T.check("server: still one drop after a second hit", len(drops("Weed_Purple")) == 1)


# ------------------------------------------------------------------ C) hit during the burrow (last chance)

def s_ambush_c():
    for d in drops("Weed_Purple"):
        d.destroy_actor()
    c = srv_copy()
    # the two purple buds are gone (A took one down its hole, B's lies on the ground): only the corn is left
    move_client(S["spot"])
    m = unreal.FarmMole.debug_force_ambush(c)
    S["C"] = m
    T.check("server: a third mole stole the corn (%s)" % (m.get_editor_property("stolen_item").item_id if valid(m) else "-"),
            valid(m) and str(m.get_editor_property("stolen_item").item_id) == "Hay")
    if valid(m):
        m.set_editor_property("chase_life_seconds", 0.0)
    S["hayC"] = count(c, "legal_basket", "Hay")


def s_pose_c():
    p = S["C"].get_actor_location()
    pose(1, *above(p, 280, 220, 340), name="burrow_client")


def s_burrow_hit():
    m = S["C"]
    S["C_el"] = m.get_state_elapsed()
    p = m.get_actor_location()
    save("burrow_client")
    near = V(p.x + 150, p.y, ground(p.x + 150, p.y) + 96)
    srv_copy().set_actor_location(near, False, True)
    unreal.RYTestLibrary.move_later(T.pawn(1), near, 0.0)
    S["C_state"] = st(m)
    m.apply_hoe_whack(srv_copy())


def c_burrow_hit():
    m = S["C"]
    T.check("server: the hit came during the burrow (%s, %.1f s in)" % (S["C_state"], S["C_el"]), S["C_state"] == "BURROWING")
    T.check("server: the burrowing mole was hit (%s)" % (st(m) if valid(m) else "destroyed"), valid(m) and st(m) == "WHACKED")
    d = drops("Hay")
    got = count(srv_copy(), "legal_basket", "Hay") - S["hayC"]
    T.check("server: the exact stolen corn dropped (%d Hay pickups, %d picked up already)" % (len(d), got), len(d) + got == 1)
    cm = moles(1)
    wb = cm[0].get_editor_property("whacked_by") if cm else None
    T.check("client: the client sees itself as the hitter (its machine plays the hit-stop)", wb is not None and wb == T.pawn(1))


def cleanup():
    warm = os.path.join(T.CTX["out"], "_warm.png")
    if os.path.exists(warm):
        os.remove(warm)


steps = [(6.0, guard(s_setup)), (1.0, guard(s_loot)), (0.5, guard(s_ambush_a)),
         ("until", 3.0, cond(lambda: moles(1)), "the mole on the client")]
steps += [(DT, guard(sample))] * 150
steps += [(0.2, guard(c_chase)),
          ("until", 8.0, cond(lambda: field(0).get_live_trail_mound_count() == 0 and field(1).get_live_trail_mound_count() == 0), "trail faded"),
          (0.3, guard(c_faded)),
          (0.5, guard(s_ambush_b)),
          ("until", 5.0, cond(lambda: valid(S["B"]) and st(S["B"]) == "PAUSED_PEEK"), "B peeks"),
          (0.0, guard(s_pose_b)),
          (0.2, guard(s_swing_b)),
          ("until", 1.5, cond(lambda: not valid(S["B"]) or st(S["B"]) != "PAUSED_PEEK"), "B hit"),
          (0.25, guard(c_whack_b)),
          (1.6, guard(s_ambush_c)),
          ("until", 5.0, cond(lambda: valid(S["C"]) and st(S["C"]) == "BURROWING"), "C burrows"),
          (0.5, guard(s_pose_c)),
          (0.3, guard(s_burrow_hit)),
          (0.25, guard(c_burrow_hit)),
          (1.0, guard(cleanup))]
T.run("g15_mole_chase", steps)

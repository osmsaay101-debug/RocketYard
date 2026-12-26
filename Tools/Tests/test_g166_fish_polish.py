# G-166 - fishing, put right (host and guest).
#   1 a fish on the ground is taken with [E], two slaps make it a whole fish; the line in the HUD names the average weight, never its own
#   2 [E] lays it onto the scale and takes it off; the display shows its weight on both machines, afterwards the line does too
#   3 a worn boot comes off with [Q] although the rod is in the hand
#   4 a fish that is reeled in never swims below the ground
#   5 the scalpel: the belly is cut, an organ is pushed aside, the gem is taken
# G-177 - the left button slaps, and only it: [E] does nothing to the fish in the hands; whoever goes on clicking after the second slap has one
#   fish in his hands and no scalpel; the guest opens a fish too (its actor reaches his machine after his session does); a boot comes straight in
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g166_fish_polish.py
import os, sys, time, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, M = unreal.Vector, unreal.RYTestLibrary, unreal.MathLibrary
WHO = ("host", "guest")
S = {"fish": {}, "next": 0.0, "who": 0, "gone": {}, "most": {0: 0, 1: 0}}


def server_pawn(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def scale(k=0):
    return T.actors(k, unreal.FishScale)[0]


def aim(k, at):
    me = T.pawn(k)
    eye = me.get_component_by_class(unreal.CameraComponent).get_world_location()
    T.pc(k).set_control_rotation(M.find_look_at_rotation(eye, at))


def use(k):
    L.press_use_key(T.pawn(k).get_component_by_class(unreal.COMP_PrisonerInteraction))


def click(k):
    L.press_primary_use_later(T.pawn(k), True)
    L.press_primary_use_later(T.pawn(k), False)


def in_hands(k):
    """The fish one sees in the hands of player k on his own machine: wriggling ones and whole ones"""
    me = T.pawn(k)
    wild = [f for f in T.actors(k, unreal.CaughtSeaActor) if f.get_editor_property("holding_prisoner") == me
            and f.get_editor_property("catch_mesh").is_visible() and not f.get_editor_property("hidden")]
    return len(wild) + (1 if isinstance(me.get_carried_actor(), unreal.CaveOddity) else 0)


def line(k):
    return T.text(k, "Txt_FishWeight") if T.shown(k, "Txt_FishWeight") else ""


def every(seconds):
    if time.time() < S["next"]:
        return False
    S["next"] = time.time() + seconds
    return True


def pan():
    return scale().get_actor_location() + V(0, 0, 78)


def s_places():
    s = scale()
    S["front"], S["right"] = s.get_actor_right_vector(), s.get_actor_forward_vector()
    for k in (0, 1):
        L.move_later(server_pawn(k), s.get_actor_location() + S["front"] * 105 + S["right"] * (-32 + 64 * k) + V(0, 0, 97), 0.0)


def s_fish():
    s = scale()
    for k in (0, 1):
        S["fish"][k] = L.spawn_live_fish_for_test(server_pawn(k), s.get_actor_location() + S["front"] * 215 + S["right"] * (-70 + 140 * k) + V(0, 0, 25))


def taken():
    held = [f.get_catch_state() == unreal.CaughtSeaState.HELD_IN_HAND for f in S["fish"].values()]
    if not all(held):
        go = every(0.6)
        for k in (0, 1):
            if not held[k]:
                aim(k, S["fish"][k].get_actor_location())
                if go:
                    use(k)
    return all(held)


def c_alive():
    for k in (0, 1):
        T.check("%s: [E] takes the fish off the ground" % WHO[k], S["fish"][k].get_catch_state() == unreal.CaughtSeaState.HELD_IN_HAND)
        T.check("%s: the line names only the average" % WHO[k], "Ort. ~0,8 kg" in line(k), line(k))
        L.press_interact_later(T.pawn(k))


def s_ask():
    for k in (0, 1):
        use(k)


def c_unslapped():
    for k in (0, 1):
        f = S["fish"][k]
        T.check("%s: [E] does not slap the fish in his hands" % WHO[k], in_hands(k) == 1 and f.get_catch_state() == unreal.CaughtSeaState.HELD_IN_HAND and f.get_slaps_remaining() == 2,
                "%d slaps left, sees %d fish" % (f.get_slaps_remaining(), in_hands(k)))


def slapped():
    """Both click as fast as they can, and once or twice more when the fish is out already"""
    now, go = time.time(), every(0.08)
    for k in (0, 1):
        S["most"][k] = max(S["most"][k], in_hands(k))
        if unreal.SystemLibrary.is_valid(S["fish"][k]):
            if go:
                click(k)
        elif k not in S["gone"]:
            S["gone"][k] = now
            click(k)
        elif go and now - S["gone"][k] < 0.2:
            click(k)
    return len(S["gone"]) == 2 and now - max(S["gone"].values()) > 0.6


def c_whole():
    for k in (0, 1):
        T.check("%s: slapped, a whole fish lies in the hands" % WHO[k], "Ort. ~0,8 kg" in line(k), line(k))
        T.check("%s: one fish and never two" % WHO[k], in_hands(k) == 1 and S["most"][k] == 1, "now %d, most %d" % (in_hands(k), S["most"][k]))
        T.check("%s: one click too many brings no scalpel" % WHO[k], not T.actors(k, unreal.FishSurgery))


def lay(k):
    def f():
        if scale().get_kg() > 0.0:
            return True
        aim(k, pan())
        if every(0.8):
            use(k)
        return False
    return f


def c_weighed(k, want=None):
    def f():
        kg = scale().get_kg()
        text = ("%.2f" % kg).replace(".", ",")
        shows = [scale(w).get_figures() for w in (0, 1)]
        T.check("%s's fish: %s on both displays" % (WHO[k], text), kg > 0.0 and shows == [text, text] and abs(scale(1).get_kg() - kg) < 0.001 and (want is None or abs(kg - want) < 0.005), "%s want %s" % (shows, want))
        S["kg"] = text
        if k == 1:
            f2, r = S["front"], S["right"]
            at = scale().get_actor_location()
            T.capture(0, at + f2 * 130 + r * 25 + V(0, 0, 165), at + V(0, 0, 88), "scale", hide=T.actors(0, unreal.CH_Prisoner))
            T.capture(0, at + f2 * 330 + r * 60 + V(0, 0, 170), at + r * 60 + V(0, 0, 110), "both", hide=T.actors(0, unreal.CH_Prisoner))
    return f


def off(k):
    def f():
        if scale().get_kg() <= 0.0:
            return True
        aim(k, pan())
        if every(0.8):
            use(k)
        return False
    return f


def c_known(k, heavy=False):
    def f():
        T.check("%s: after weighing the line knows it" % WHO[k], ("%s kg (Ort. 0,8)" % S["kg"]) in line(k), line(k))
        if k == 1 or heavy:
            T.shot(0, "hud_%d" % k)
    return f


def put_down(k):
    def f():
        if not line(k):
            return True
        aim(k, T.pawn(k).get_actor_location() + S["front"] * 90 + S["right"] * (-60 + 120 * k) + V(0, 0, -97))
        if every(0.8):
            use(k)
        return False
    return f


def s_boot():
    p = server_pawn(1)
    p.get_component_by_class(unreal.COMP_PrisonerTools).server_equip_tool_slot(3)
    L.put_boot_on_for_test(p)


def c_boot():
    T.check("guest: one boot makes him slow", L.get_junk_pace_for_test(T.pawn(1)) < 0.95, L.get_junk_pace_for_test(T.pawn(1)))
    L.press_drop_key_later(T.pawn(1))


def c_barefoot():
    T.check("guest: [Q] takes it off, the rod in his hand", L.get_junk_pace_for_test(T.pawn(1)) == 1.0 and L.get_junk_pace_for_test(server_pawn(1)) == 1.0 and T.pawn(1).get_component_by_class(unreal.COMP_PrisonerTools).get_equipped_tool_slot() == 3
            if hasattr(unreal.COMP_PrisonerTools, "get_equipped_tool_slot") else L.get_junk_pace_for_test(T.pawn(1)) == 1.0 and L.get_junk_pace_for_test(server_pawn(1)) == 1.0)


def ground(p):
    h = unreal.SystemLibrary.line_trace_single(T.world(0), V(p.x, p.y, 700), V(p.x, p.y, 20), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    return h.to_tuple()[4].z if h else None


def s_shore():
    """Where one fishes: the last dry place in each direction, the end of the pier too, and open water 14 m further out"""
    s, S["stands"] = scale().get_actor_location(), []
    for turn in range(100, 260, 20):
        d = M.get_forward_vector(unreal.Rotator(yaw=turn))
        dry = [r for r in range(100, 3400, 25) if (ground(s + d * r) or 0) > 80.0]
        if dry and dry[-1] < 3300 and ground(s + d * (dry[-1] + 1400)) is None:
            stand, hook = s + d * (dry[-1] - 40), s + d * (dry[-1] + 1400)
            S["stands"].append((turn, dry[-1], V(stand.x, stand.y, ground(stand) + 97.0), V(hook.x, hook.y, 64.0)))
    S["at"] = None
    S["spot"] = S["stands"][len(S["stands"]) // 2] if S["stands"] else None
    T.check("there are places to fish from", len(S["stands"]) >= 3, len(S["stands"]))


def swum():
    if not every(0.6):
        return False
    me = server_pawn(0)
    if S["at"]:
        turn, r, stand, hook = S["at"]
        got = L.swim_for_test(me, hook)
        T.check("reeled in at the shore, %d deg, %d cm: above the ground, no jumps" % (turn, r), got.x > 5.0 and got.z < 45.0,
                "ground at %.0f, least %.1f above it, longest step %.1f" % (stand.z - 97, got.x, got.z))
    S["at"] = S["stands"].pop(0) if S["stands"] else None
    if S["at"]:
        L.move_later(me, S["at"][2], 0.0)
    return S["at"] is None


def s_gem_fish(k):
    def f():
        S["who"] = k
        L.give_fish_for_test(server_pawn(k), "Mackerel", 1.37, True)
    return f


def surgery():
    """The one before the feet of player S["who"], on his own machine"""
    me = T.pawn(S["who"]).get_actor_location()
    a = sorted(T.actors(S["who"], unreal.FishSurgery), key=lambda s: (s.get_actor_location().x - me.x) ** 2 + (s.get_actor_location().y - me.y) ** 2)
    return a[0] if a else None


def begun():
    if surgery():
        return True
    k = S["who"]
    aim(k, T.pawn(k).get_actor_location() + S["front"] * 90 + V(0, 0, -97))
    if every(1.0):
        click(k)
    return False


def hand(x, y, press=-1):
    surgery().debug_hand(T.pawn(S["who"]), unreal.Vector2D(x, y), press)


def s_cut():
    k = S["who"]
    T.check("%s: the fish lies there and he looks into its belly" % WHO[k], len(inside(False)) > 0 and bool(T.actors(0, unreal.FishSurgery)), "%d organs" % len(inside(False)))
    S["x"] = -9.4
    hand(-9.4, 0.0)


def cut():
    if every(0.1):
        if S["x"] == -9.4:
            hand(-9.4, 0.0, 1)
        S["x"] += 0.7
        hand(min(S["x"], 9.6), 0.0)
    return S["x"] > 12.0


def inside(gems):
    return surgery().debug_inside(T.pawn(S["who"]), gems) if surgery() else []


def c_cut():
    hand(9.4, 0.0, 0)
    T.log("organs %s" % [(round(o.x, 1), round(o.y, 1), int(o.z), int(o.w)) for o in inside(False)])
    T.log("gems %s" % [(round(o.x, 1), round(o.y, 1), int(o.z), int(o.w)) for o in inside(True)])
    S["plan"], S["aside"], S["tries"], S["had"] = [], False, 0, len(inside(True))


def gem_out():
    """One movement of the hand after the other: push the first organ aside, throw out what still lies on the gem, take the gem"""
    if not surgery():
        return True
    if not every(0.15):
        return False
    if S["plan"]:
        hand(*S["plan"].pop(0))
        return False
    organs, gems = inside(False), inside(True)
    if S.get("pushed"):
        i, y = S.pop("pushed")
        T.check("%s: an organ stays at the belly's edge" % WHO[S["who"]], abs(organs[i].y - y) < 0.8 and organs[i].w == 0, "%.1f, wanted %.1f, out %d" % (organs[i].y, y, organs[i].w))
        S["aside"] = True
    left = [g for g in gems if g.w == 0]
    if not left or S["tries"] > 25:
        return True
    S["tries"] += 1
    if not S["aside"]:
        # the hand takes whatever lies on top: one whose middle nothing covers, not the green one
        free = [j for j in range(len(organs)) if organs[j].z % 100 != 7 and abs(organs[j].x) < 6.0
                and not any(q.z // 100 > organs[j].z // 100 and q.w == 0 and abs(q.x - organs[j].x) < 3.2 and abs(q.y - organs[j].y) < 2.4 for q in organs)]
        i = max(free or [j for j in range(len(organs)) if organs[j].z % 100 != 7], key=lambda j: organs[j].z // 100)
        o = organs[i]
        y = (3.9 if abs(o.x) < 4.0 else 3.1) * (1 if o.y >= 0 else -1)     # the belly is narrower at its ends
        S["pushed"] = (i, y)
        S["plan"] = [(o.x, o.y, 1), (o.x, (o.y + y) / 2), (o.x, y), (o.x, y, 0)]
        return False
    g = left[0]
    if g.z > 0:
        T.log("the gem lies bare after %d movements" % S["tries"])
        S["plan"] = [(g.x, g.y, 1), (g.x, g.y, 0)]
        return False
    x, y = g.x, g.y
    for o in organs:                                                       # not onto the green one
        if o.z % 100 == 7 and o.w == 0 and abs(o.x - x) < 1.5 and abs(o.y - y) < 1.5:
            x += 1.6 if x >= o.x else -1.6
    out = 9.2 if y >= 0 else -9.2
    S["plan"] = [(x, y, 1), (x, y + out * 0.4), (x, out), (x, out * 1.02, 0)]
    return False


def c_gem():
    T.check("%s: the gem lay bare and was taken" % WHO[S["who"]], S["had"] > 0 and (not surgery() or all(g.w == 1 for g in inside(True))), "%d gems, %d movements" % (S["had"], S["tries"]))
    T.shot(S["who"], "surgery")


def bobber(k):
    """The guest's bobber as machine k knows it"""
    me = T.pawn(1) if k else server_pawn(1)
    return next((b for b in T.actors(k, unreal.FishingBobber) if b.get_editor_property("caster_prisoner") == me), None)


def s_to_shore():
    S["pull"], S["t"], S["way"], S["casts"] = "start", 0.0, [], 0
    server_pawn(1).get_component_by_class(unreal.COMP_PrisonerTools).server_equip_tool_slot(3)
    for p in (server_pawn(1), T.pawn(1)):
        L.move_later(p, S["spot"][2], 0.0)


def boot_in():
    """The guest throws, strikes at the bite and then only holds the button, his look straight ahead"""
    now, mine, srv = time.time(), bobber(1), bobber(0)
    state = mine.get_editor_property("bobber_state").name if mine else None
    if S["pull"] == "start":
        T.pc(1).set_control_rotation(unreal.Rotator(yaw=S["spot"][0], pitch=-8.0))
        L.press_primary_use_later(T.pawn(1), True)
        S["pull"], S["t"], S["casts"] = "charge", now, S["casts"] + 1
    elif S["pull"] == "charge" and now - S["t"] > 0.45:
        L.press_primary_use_later(T.pawn(1), False)
        S["pull"], S["t"], S["before"] = "wait", now, len(T.actors(0, unreal.CaveOddity))
    elif S["pull"] == "wait":
        if srv:
            srv.debug_force_catch(2)
        if state == "BITING":
            L.press_primary_use_later(T.pawn(1), True)
            S["pull"], S["t"] = "reel", now
        elif mine is None and now - S["t"] > 2.0 and S["casts"] < 4:
            S["pull"] = "start"
    elif S["pull"] == "reel":
        if srv is None:
            L.press_primary_use_later(T.pawn(1), False)
            S["took"] = now - S["t"]
            return True
        if state == "REELING":
            at = mine.get_actor_location()
            S["way"].append((mine.get_editor_property("reel_progress"), at.x, at.y, max(abs(b.get_editor_property(n)) for b in (mine, srv) for n in ("fish_pull", "line_tension"))))
    return False


def c_boot_in():
    way = [w for w in S["way"] if 0.02 < w[0] < 0.95]
    off = 999.0
    if len(way) > 10:
        (_, ax, ay, _), (_, bx, by, _) = way[0], way[-1]
        long = max(1.0, ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5)
        off = max(abs((bx - ax) * (w[2] - ay) - (by - ay) * (w[1] - ax)) / long for w in way)
    T.check("guest: a boot comes straight in while he holds the button", off < 40.0, "%.1f s, %d places, %.1f cm beside the line" % (S["took"], len(way), off))
    T.check("guest: it does not pull and the line never tightens", S["way"] and max(w[3] for w in S["way"]) < 0.01, "most %.3f" % max([w[3] for w in S["way"]] or [9.0]))
    T.check("guest: the boot is ashore", len(T.actors(0, unreal.CaveOddity)) > S["before"], "%d before, %d now" % (S["before"], len(T.actors(0, unreal.CaveOddity))))


def scalpel(k):
    return [("until", 8.0, begun, "%s: the scalpel comes out" % WHO[k]), (1.5, s_cut), ("until", 12.0, cut, "the cut"), (1.0, c_cut), ("until", 30.0, gem_out, "to the gem"), (0.6, c_gem)]


steps = [(1.5, s_places), (1.5, s_fish), (1.5, lambda: None), ("until", 12.0, taken, "both hold a fish"), (0.6, c_alive), (0.5, s_ask), (0.5, c_unslapped),
         ("until", 10.0, slapped, "both slapped it"), (1.0, c_whole),
         ("until", 8.0, lay(0), "host lays it on the scale"), (2.2, c_weighed(0)), ("until", 8.0, off(0), "host takes it off"), (0.8, c_known(0)),
         ("until", 8.0, lay(1), "guest lays it on the scale"), (2.2, c_weighed(1)), ("until", 8.0, off(1), "guest takes it off"), (0.8, c_known(1)),
         ("until", 8.0, put_down(0), "host puts it down"), ("until", 8.0, put_down(1), "guest puts it down"),
         (0.5, s_boot), (0.8, c_boot), (0.8, c_barefoot), (0.2, s_shore), ("until", 15.0, swum, "every place"), (0.1, s_places), (1.0, lambda: None),
         (0.3, s_gem_fish(0)), (1.0, lambda: None), ("until", 8.0, lay(0), "host lays the known one on"), (2.2, c_weighed(0, 1.37)), ("until", 8.0, off(0), "host takes the known one"), (0.8, c_known(0, True))]
steps += scalpel(0) + [(0.3, s_gem_fish(1)), (1.0, lambda: None)] + scalpel(1)
steps += [(0.5, s_to_shore), (1.5, lambda: None), ("until", 40.0, boot_in, "the guest reels a boot in"), (1.0, c_boot_in)]
T.run("g166_fish_polish", steps)

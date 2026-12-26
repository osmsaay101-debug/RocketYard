# G-169 - Nobody gets below the island, and the shark keeps swimmers from leaving it.
# The guest is put below the ground of the main island: the server brings him up again; the host in the mine behind the portal is left alone, and
# from below his feet he comes back to where he stood. Then both are put out to sea at once: each gets a shark of his own. The host turns back and it
# leaves him; the guest swims on, is charged, bitten (both players see him in its jaws) and wakes up in the dorm. What he carried is back on dry ground.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
S = {"clock": 0.0, "swims": {}, "rec": [], "shot": set(), "sea": False}
LEGAL = [("mine hall", V(-1800, 3700, 290)), ("mine tunnel", V(-1800, 1500, 280)), ("crystal chamber", V(-1800, 7400, 200)), ("silo workshop", V(-1800, 9900, 220)),
         ("side hall of the silo", V(-600, 10000, 225)), ("a dive at the dorm's beach", V(17600, -17500, -200)),
         ("crater", V(-1500, 9700, 220)), ("day's mine", V(-1843, 0, -1200)), ("fishing pier", V(-10400, -7000, 330)), ("under the fishing pier", V(-10400, -7000, 20)),
         ("under the bridge", V(6300, -14400, 20)), ("dorm pier", V(19300, -14900, 330)), ("below the dorm pier", V(19300, -14900, 20)), ("guard ship", V(5500, -6700, 400)),
         ("sea west", V(-13000, -7000, 20)), ("a dive before the beach", V(-11200, -7000, -150))]
BELOW = [("under the west of the main island", V(-9000, -9500, 150)), ("under its south", V(3000, -10000, -80)), ("under the dorm island", V(12000, -16500, 100)),
         ("under the sea floor before its beach", V(16800, -18900, -700)), ("under the slope north of the main island", V(-1800, 15600, -900))]
SWIMS = [("fishing pier, 10 m beyond its end", V(-11650, -7000, 20)), ("seaward side of the guard ship, 8 m off", V(7500, -6700, 20)), ("strait", V(6500, -13000, 20)),
         ("under the bridge", V(6300, -14400, 20)), ("dorm pier, 10 m beyond its end", V(20500, -14900, 20)), ("beside the dorm pier", V(17500, -13800, 20)),
         ("round the south of the dorm island", V(12000, -21300, 20)), ("off the west beach", V(-11500, -10000, 20))]


def island():
    return next(i for i in unreal.ObjectIterator(unreal.RYIslandSafety) if i.get_world() == T.world(0))


def copy_in(w, of):
    """The prisoner of player `of` as world w has it"""
    if w == of:
        return T.pawn(w)
    name = T.pawn(of).player_state.get_player_name()
    return next((a for a in T.actors(w, unreal.CH_Prisoner) if a != T.pawn(w) and a.player_state and a.player_state.get_player_name() == name), None)


def move(of, at):
    unreal.RYTestLibrary.move_later(copy_in(0, of), at, 0.0)
    if of == 1:
        unreal.RYTestLibrary.move_later(T.pawn(1), at, 0.0)


def shark_of(w, of):
    him = copy_in(w, of)
    return next((s for s in T.actors(w, unreal.OpenSeaShark) if him and s.get_prey() == him), None)


def flat(a, b):
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5


def per_tick(dt):
    S["clock"] += dt
    if not S["sea"] or len(T.worlds()) < 2:
        return
    for k, way in S["swims"].items():
        T.pawn(k).add_movement_input(way, 1.0, False)
    row = {"t": S["clock"]}
    for of in (0, 1):
        for w in (0, 1):
            s, p = shark_of(w, of), copy_in(w, of)
            row["%d_%d" % (w, of)] = (T.ename(s.get_phase()) if s else None, s.get_actor_location() if s else None, p.get_actor_location() if p else V(0, 0, 0), bool(p and p.is_seated()))
    S["rec"].append(row)
    if S["clock"] >= S.get("say", 0):
        S["say"] = S["clock"] + 1.0
        for of in (1, 0):
            T.log("%.1f s %s: %s" % (S["clock"] - S["sea_at"], T.side(of), " | ".join("%s %s %s, %.0f from the shore, its shark %s" % (
                T.side(w), [round(v) for v in row["%d_%d" % (w, of)][2].to_tuple()], getattr(getattr(copy_in(w, of), "character_movement", None), "movement_mode", None),
                island().get_shore_distance(row["%d_%d" % (w, of)][2]), row["%d_%d" % (w, of)][0]) for w in (0, 1))))
    age = lambda phase: S["clock"] - next((r["t"] for r in S["rec"] if r["1_1"][0] == phase), S["clock"])
    if row["1_1"][0] == "CIRCLING" and age("CIRCLING") > 3.4 and "circling" not in S["shot"]:
        S["shot"].add("circling")
        eye = T.pawn(1).get_editor_property("first_person_camera").get_world_location()
        T.capture(1, eye + V(0, 0, 25), row["1_1"][1] + V(0, 0, 60), "circling_as_the_guest_sees_it", hide=[T.pawn(1)] + list(T.actors(1, unreal.ItemPickupActor)))
    if row["1_1"][0] == "BITING" and age("BITING") > 0.12 and "bite" not in S["shot"]:
        S["shot"].add("bite")
        s = shark_of(1, 1)
        T.capture(1, s.get_actor_location() + s.get_actor_forward_vector() * 420 + s.get_actor_right_vector() * 420 + V(0, 0, 210), s.get_actor_location() + s.get_actor_forward_vector() * 90, "bite_from_the_side")


def s_places():
    unreal.register_slate_post_tick_callback(per_tick)
    isl = island()
    for w in (0, 1):
        beds = [m.get_name() for m in (a.static_mesh_component.static_mesh for a in T.actors(w, unreal.StaticMeshActor)) if m and m.get_name() in ("SM_DormIsland_Seabed", "SM_Nature_Seabed_Slope")]
        T.check("%s: the sea floor is laid out" % T.side(w), len(beds) == 2, str(beds))
    for name, at in LEGAL:
        T.check("legal: " + name, not isl.is_below_island(at), "")
    for name, at in BELOW:
        T.check("below: " + name, isl.is_below_island(at), "")
    for name, at in SWIMS:
        d = isl.get_shore_distance(at)
        if "guard ship" in name:
            continue  # she is still sailing in: c_ship
        T.check("free of the shark: " + name, 0 <= d < 2000, "%.0f cm from the shore" % d)
    S["back0"] = isl.get_times_put_back()
    S["below"] = BELOW[0][1]
    move(0, LEGAL[0][1])
    move(1, S["below"])


def put_back():
    return island().get_times_put_back() > S["back0"]


def c_back():
    for w in (0, 1):
        p = copy_in(w, 1)
        at = p.get_actor_location()
        T.check("%s: the guest stands on the island again" % T.side(w), at.z > 250 and flat(at, S["below"]) < 2500 and p.character_movement.movement_mode.name == "MOVE_WALKING",
                "%.0f %.0f %.0f %s" % (at.x, at.y, at.z, p.character_movement.movement_mode.name))
    T.check("he was put back once", island().get_times_put_back() == S["back0"] + 1, "%d" % (island().get_times_put_back() - S["back0"]))
    T.check("the host in the mine is left alone", flat(T.pawn(0).get_actor_location(), LEGAL[0][1]) < 150, str(T.pawn(0).get_actor_location()))
    S["stood"] = V(-9000, -9500, 460)
    move(0, S["stood"])
    # Something in the guest's hands, on dry ground
    p = copy_in(0, 1)
    S["thing"] = unreal.RYTestLibrary.spawn_actor_for_test(p, unreal.ItemPickupActor, p.get_actor_location() + p.get_actor_forward_vector() * 90, unreal.Rotator(0, 0, 0))
    p.get_carry_component().server_attach_carried_actor(S["thing"])


def s_host_below():
    S["stood"] = T.pawn(0).get_actor_location()
    S["dry"] = copy_in(0, 1).get_actor_location()
    T.check("the guest carries something", copy_in(0, 1).get_carry_component().get_carried_actor() == S["thing"], "")
    S["back0"] = island().get_times_put_back()
    move(0, V(S["stood"].x + 300, S["stood"].y, 150))


def c_host_back():
    at = T.pawn(0).get_actor_location()
    T.check("the host is back where he stood", flat(at, S["stood"]) < 60 and abs(at.z - S["stood"].z) < 60, "%.0f cm off" % flat(at, S["stood"]))
    # Out to sea, both at once
    isl = island()
    for k, at, way, far in ((1, V(-10700, -7000, 20), V(-1, 0, 0), 2750), (0, V(-11500, -12000, 20), V(-1, 0, 0), 2700)):
        while isl.get_shore_distance(at) < far:
            at = at + way * 50
        T.log("%s goes to sea at %.0f %.0f, %.0f cm from the shore" % (T.side(k), at.x, at.y, isl.get_shore_distance(at)))
        move(k, at)
    S["sea_at"] = S["clock"]
    S["swims"] = {1: V(-1, 0, 0)}
    S["sea"] = True


def two_sharks():
    return all(len(T.actors(w, unreal.OpenSeaShark)) == 2 for w in (0, 1))


def c_two():
    T.check("each has a shark of his own, on both machines", two_sharks(), str([len(T.actors(w, unreal.OpenSeaShark)) for w in (0, 1)]))


def s_host_home():
    S["swims"][0] = V(1, 0, 0)


def guest_ashore():
    last = S["rec"][-1]
    return any(r["0_1"][0] == "BITING" for r in S["rec"]) and not last["0_1"][3] and not last["1_1"][3] and last["1_1"][0] != "BITING"


def c_guest():
    S["swims"].pop(1, None)
    rec = S["rec"]
    for w in (0, 1):
        key = "%d_1" % w
        phases = [p for p, before in zip([r[key][0] for r in rec], [None] + [r[key][0] for r in rec]) if p and p != before]
        T.check("%s: the shark circles, charges, bites and leaves" % T.side(w), phases[:4] == ["CIRCLING", "CHARGING", "BITING", "LEAVING"], str(phases))
        when = {p: next((r["t"] for r in rec if r[key][0] == p), 0) - S["sea_at"] for p in ("CIRCLING", "CHARGING", "BITING", "LEAVING")}
        T.log("%s: %s" % (T.side(w), {k: round(v, 1) for k, v in when.items()}))
        bites = [r for r in rec if r[key][0] == "BITING"]
        T.check("%s: he is in its jaws" % T.side(w), len([r for r in bites if r[key][3]]) > 0.8 * len(bites) > 0, "%d of %d" % (len([r for r in bites if r[key][3]]), len(bites)))
        if not bites:
            continue
        off = max(flat(r[key][1], r[key][2]) for r in bites[3:]) if len(bites) > 3 else 9999
        T.check("%s: the shark is at him while it bites" % T.side(w), off < 420, "%.0f cm" % off)
        at = copy_in(w, 1).get_actor_location()
        T.check("%s: he is in the dorm" % T.side(w), flat(at, bites[0][key][2]) > 5000 and not island().is_below_island(at) and copy_in(w, 1).character_movement.movement_mode.name == "MOVE_WALKING",
                "%.0f %.0f %.0f" % (at.x, at.y, at.z))
    fins = [r["1_1"][1].z for r in rec if r["1_1"][0] == "CIRCLING"][-20:]
    T.check("the guest sees its fin over the water", fins and max(fins) > 0 and max(fins) < 20, "middle of its body at z %s" % ([round(z) for z in fins[-3:]]))
    apart = [r["0_1"][1].distance(r["1_1"][1]) for r in rec if r["0_1"][0] == r["1_1"][0] == "CIRCLING"][5:]
    T.check("it swims the same way on both machines", apart and max(apart) < 200, "at most %.0f cm apart" % (max(apart) if apart else -1))
    thing = S["thing"]
    T.check("what he carried lies on dry ground", unreal.SystemLibrary.is_valid(thing) and not thing.get_attach_parent_actor() and flat(thing.get_actor_location(), S["dry"]) < 600
            and thing.get_actor_location().z > 100 and not island().is_below_island(thing.get_actor_location()),  # it may roll down the slope a little
           
            str(thing.get_actor_location()) if unreal.SystemLibrary.is_valid(thing) else "gone")


def no_shark():
    return not any(T.actors(w, unreal.OpenSeaShark) for w in (0, 1))


def c_ship():
    """Beside the moored guard ship one swims in peace; while she sails in, the same spot is open sea"""
    state = T.ename(T.actors(0, unreal.GuardShipBase)[0].voyage.get_voyage_state())
    for name, at in SWIMS:
        if "guard ship" in name:
            d = island().get_shore_distance(at)
            T.log("the guard ship is %s, %s: %.0f cm" % (state, name, d))
            if state == "DOCKED":
                T.check("free of the shark: " + name, 0 <= d < 2000, "%.0f cm from the shore" % d)


def c_host():
    S["sea"] = False
    rec = S["rec"]
    phases = [p for p, before in zip([r["0_0"][0] for r in rec], [None] + [r["0_0"][0] for r in rec]) if p and p != before]
    T.check("the host turns back and it leaves him alone", phases == ["CIRCLING", "LEAVING"], str(phases))
    T.check("nobody touched him", not any(r["0_0"][3] for r in rec) and T.pawn(0).character_movement.movement_mode.name in ("MOVE_SWIMMING", "MOVE_WALKING", "MOVE_FALLING")
            and flat(T.pawn(0).get_actor_location(), S["stood"]) < 6000, "%s %s" % (T.pawn(0).get_actor_location(), T.pawn(0).character_movement.movement_mode.name))
    c_ship()
    T.check("no shark is left on either machine", no_shark(), "")
    T.check("nobody else was put back", island().get_times_put_back() == S["back0"] + 1, "%d" % island().get_times_put_back())


steps = [(4.0, s_places), ("until", 5.0, put_back, "the guest is put back"), (1.5, c_back), (2.0, s_host_below), ("until", 5.0, put_back, "the host is put back"),
         (0.7, c_host_back), ("until", 6.0, two_sharks, "two sharks"), (0.3, c_two), (2.5, s_host_home), ("until", 30.0, guest_ashore, "the guest is bitten and let go"),
         (1.5, c_guest), ("until", 25.0, no_shark, "all sharks gone"), (0.3, c_host)]
T.run("g169_sea", steps)

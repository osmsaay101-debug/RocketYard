# G-14 - The finished rocket is a room of its own: [E] at the rocket's door (or at the console) teleports the
# prisoner into the cabin room high above the silo, [E] at the cabin's door puts him back next to the console,
# [E] on a chair seats him (boards). The server checks the distance it measures and a per-player rate.
#   1) before the rocket is finished: no cabin spot is usable (server and client, each machine has its own spots)
#   2) rocket finished (5 parts on the server), 4 seats: door, exit and the first 4 chairs are usable, the rest not
#   3) host [E] at the rocket door -> in the cabin (server and client's world), screenshot cabin_inside
#   4) client [E] 30 m away -> still outside; [E] at the console -> in the cabin
#   5) client [E] at the exit right after entering -> still inside (rate); after the interval -> outside at the console
#   6) host sits in chair 2; client asks for chair 2 too -> gets another free chair; seated host cannot get out
#   7) launch: the cabin climbs with the rocket on both machines and both passengers ride up in their chairs
# Not tested here: "unseated in the cabin at launch is put outside" needs a third player (both are seated for 7).
import os, sys, math, traceback, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector
G = unreal.GameplayStatics
MAX_SPOTS = 14          # 2 doors + up to 10 chairs (+ room to spare)
SEAT_CAPACITY = 4
HOST_SEAT = 2
RATE_TEST_INTERVAL = 2.0  # wide window for the rate check, so a slow frame cannot let the second [E] through


# ------------------------------------------------------------------ safety wrappers

def guard(fn):
    """A step that raises records a failed check instead of stopping the whole run."""
    def run():
        try:
            fn()
        except Exception as e:
            T.check("%s ran without an exception" % fn.__name__, False,
                    "%r | %s" % (e, traceback.format_exc().replace("\n", " | ")[-400:]))
    run.__name__ = fn.__name__
    return run


def cond(fn):
    """An 'until' condition that raises counts as not met (the error is logged once)."""
    def run():
        try:
            return bool(fn())
        except Exception as e:
            msg = "%s: %r" % (fn.__name__, e)
            if S.get("cond_err") != msg:
                S["cond_err"] = msg
                T.log("condition error " + msg)
            return False
    run.__name__ = fn.__name__
    return run


def prop(obj, *names):
    """First readable property of names (UE strips the b of bools: bHasLaunched -> has_launched)."""
    last = None
    for n in names:
        try:
            return obj.get_editor_property(n)
        except Exception as e:
            last = e
    raise AttributeError("%s has none of %s (%r)" % (obj.get_name() if obj else None, names, last))


# ------------------------------------------------------------------ lookups

def site(k):
    found = T.actors(k, unreal.RocketSiteBase)
    if not found:
        raise RuntimeError("no RocketSiteBase in the %s world" % T.side(k))
    return found[0]


def spots(k):
    st = site(k)
    out = []
    for i in range(MAX_SPOTS):
        d = st.get_cabin_spot(i)
        if d is None:
            break
        out.append(d)
    return out


def kind(d):
    return T.ename(d.get_spot())


def chair_spot(k, seat):
    for d in spots(k)[2:]:
        if kind(d) == "SEAT" and d.get_seat_index() == seat:
            return d
    return None


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    live = [a for a in found if a.get_controller() is not None]
    return (live or found or [None])[0]


def client_ctrl():
    c = server_copy_of_client()
    ctrl = c.get_controller() if c else None
    return ctrl or G.get_player_controller(T.world(0), 1)


def host_in_client():
    """The host's prisoner as the client's world sees it."""
    me = T.pawn(0)
    name = me.player_state.get_player_name() if me and me.player_state else None
    others = [a for a in T.actors(1, unreal.CH_Prisoner) if a != T.pawn(1)]
    named = [a for a in others if a.player_state and a.player_state.get_player_name() == name]
    return (named or others or [None])[0]


def host_on(k):
    return T.pawn(0) if k == 0 else host_in_client()


def client_on(k):
    return server_copy_of_client() if k == 0 else T.pawn(1)


def prisoners(k):
    return [a for a in T.actors(k, unreal.CH_Prisoner) if a.player_state is not None]


def seat_of(k, p):
    if p is None or p.root_component is None:
        return -1
    parent = p.root_component.get_attach_parent()
    st = site(k)
    for i in range(10):
        if parent is not None and st.get_seat_component(i) == parent:
            return i
    return -1


def in_cabin(k, p):
    return p is not None and site(k).is_in_cabin(p)


def dist(a, b):
    return (a - b).length()


def where(k, p):
    """Short text: location of p and its distance to the cabin centre of world k."""
    if p is None:
        return "%s: pawn not found" % T.side(k)
    loc = p.get_actor_location()
    return "%s: %s at (%.0f, %.0f, %.0f), %.0f cm from the cabin centre" % (
        T.side(k), p.get_name(), loc.x, loc.y, loc.z, dist(loc, site(k).get_cabin_location()))


def interact(target, controller, delay=0.0):
    """[E] through the real server path: the target's Interact with the controller, on a later server tick."""
    unreal.RYTestLibrary.call_later(target, "Interact %s" % controller.get_path_name(), delay)


def move_client(loc):
    """Moves the client's prisoner on both machines (else the client's own moves pull it back)."""
    unreal.RYTestLibrary.move_later(server_copy_of_client(), loc, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), loc, 0.0)


def beside(spot_loc, toward, z, gap=60.0):
    """A standing point `gap` cm from spot_loc, on the side of `toward` (horizontal), at height z."""
    dx, dy = toward.x - spot_loc.x, toward.y - spot_loc.y
    n = math.sqrt(dx * dx + dy * dy) or 1.0
    return V(spot_loc.x + dx / n * gap, spot_loc.y + dy / n * gap, z)


def stage_ready(k):
    s = site(k).get_editor_property("current_stage")
    return str(s).upper().endswith("READY_TO_LAUNCH") or "READY_TO_LAUNCH" in str(s).upper() or int(s.value) == 5


def launched(k):
    return bool(prop(site(k), "has_launched", "b_has_launched"))


# ------------------------------------------------------------------ 1) before the rocket is finished

def s_before():
    for k in (0, 1):
        st = site(k)
        sp = spots(k)
        T.log("%s: stage %s, %d cabin spots, cabin at %s" % (T.side(k), st.get_editor_property("current_stage"), len(sp), st.get_cabin_location()))
        n_world = len(T.actors(k, unreal.RocketCabinDoor))
        T.check("%s: the site spawned its own cabin spots (door, exit, chairs)" % T.side(k),
                len(sp) >= 3 and n_world == len(sp), "get_cabin_spot gives %d, RocketCabinDoor actors in this world %d" % (len(sp), n_world))
        order = [kind(d) for d in sp]
        seats_ok = all(kind(d) == "SEAT" and d.get_seat_index() == i - 2 for i, d in enumerate(sp) if i >= 2)
        T.check("%s: spot 0 is the rocket door, 1 the cabin door, 2.. chairs with seat index i-2" % T.side(k),
                len(order) >= 3 and order[0] == "ENTER" and order[1] == "EXIT" and seats_ok,
                "%s, seat indexes %s" % (order, [d.get_seat_index() for d in sp]))
        T.check("%s: the rocket is not finished yet" % T.side(k), not stage_ready(k), str(st.get_editor_property("current_stage")))
        usable = [i for i, d in enumerate(sp) if d.is_usable()]
        T.check("%s: before the rocket is finished no cabin spot is usable" % T.side(k), not usable, "usable: %s" % usable)
        if k == 0:
            S["use_dist"] = float(st.get_editor_property("cabin_use_distance"))
            S["interval"] = float(st.get_editor_property("cabin_use_interval"))
            S["cabin0"] = st.get_cabin_location()
            T.log("server: cabin_use_distance %.0f cm, cabin_use_interval %.2f s" % (S["use_dist"], S["interval"]))
            T.check("server: cabin_use_distance and cabin_use_interval are positive",
                    S["use_dist"] > 0 and S["interval"] > 0, "%.0f cm, %.2f s" % (S["use_dist"], S["interval"]))
            T.check("server: the cabin room is far from the island (high above the silo)",
                    S["cabin0"].z - st.get_actor_location().z > 10000, "cabin z %.0f, console z %.0f" % (S["cabin0"].z, st.get_actor_location().z))
    # the console must not take the client in yet either (it opens the assembly screen instead)
    T.check("server: a cabin [E] before the rocket is finished does nothing",
            not site(0).enter_cabin(T.pc(0)) and not in_cabin(0, T.pawn(0)), where(0, T.pawn(0)))


# ------------------------------------------------------------------ 2) rocket finished

def s_finish_rocket():
    st = site(0)
    for _ in range(5):
        st.deliver_rocket_part(T.pc(0), "x")
    T.log("seats for this session: %d; using %d for the test" % (st.get_editor_property("max_seat_capacity"), SEAT_CAPACITY))
    st.upgrade_seat_capacity(SEAT_CAPACITY)
    st.set_editor_property("launch_countdown_remaining", 60.0)   # nobody is seated yet; the clock starts with the first passenger
    T.check("rocket finished on the server", stage_ready(0), str(st.get_editor_property("current_stage")))


def open_state(k):
    """(ok, detail): door and exit usable, chairs usable exactly below the seat capacity."""
    st = site(k)
    cap = int(st.get_editor_property("max_seat_capacity"))
    sp = spots(k)
    bad = []
    for i, d in enumerate(sp):
        want = True if i < 2 else d.get_seat_index() < cap
        if d.is_usable() != want:
            bad.append("%d(%s seat %d usable=%s want %s)" % (i, kind(d), d.get_seat_index(), d.is_usable(), want))
    return (len(sp) >= 3 and not bad, "capacity %d, %d spots, wrong: %s" % (cap, len(sp), ", ".join(bad) or "-"))


def c_spots_open():
    for k in (0, 1):
        ok, detail = open_state(k)
        T.check("%s: rocket finished -> door, exit and the first max_seat_capacity chairs usable, the others not" % T.side(k), ok, detail)
        T.check("%s: seat capacity is %d" % (T.side(k), SEAT_CAPACITY),
                int(site(k).get_editor_property("max_seat_capacity")) == SEAT_CAPACITY, str(site(k).get_editor_property("max_seat_capacity")))
        T.check("%s: the rocket is finished on this machine" % T.side(k), stage_ready(k), str(site(k).get_editor_property("current_stage")))
    # prompts (InteractableInterface GetInteractPrompt); skipped if Python does not expose it on the actor
    try:
        sp = spots(1)
        texts = [str(sp[0].get_interact_prompt()), str(sp[1].get_interact_prompt()), str(sp[2].get_interact_prompt())]
        T.check("client: the door, exit and chair spots show an [E] prompt", all(t.startswith("[E]") for t in texts) and len(set(texts)) == 3,
                " / ".join(texts))
    except AttributeError as e:
        T.log("prompt check skipped (get_interact_prompt not callable from Python): %r" % e)


# ------------------------------------------------------------------ 3) host enters through the rocket door

def s_host_to_door():
    st = site(0)
    door = st.get_cabin_spot(0)
    if door is None:
        T.check("server: the rocket door spot exists", False)
        return
    dl, c = door.get_actor_location(), st.get_actor_location()
    stand = beside(dl, c, dl.z - 30.0, 100.0)
    T.pawn(0).set_actor_location(stand, False, True)
    T.log("host stands %.0f cm from the rocket door, %.0f cm from the console (use distance %.0f)" % (
        dist(stand, dl), dist(stand, c), S["use_dist"]))
    S["host_outside"] = stand
    interact(door, T.pc(0), 0.1)


def c_host_in():
    hs = T.pawn(0)
    T.check("server: host [E] at the rocket door -> he is in the cabin room", in_cabin(0, hs), where(0, hs))
    T.check("server: the host moved far from the pad (teleported, not walked)",
            hs is not None and dist(hs.get_actor_location(), S["host_outside"]) > 10000, where(0, hs))
    hc = host_in_client()
    T.check("client: the host's prisoner is in the cabin room in the client's world too", in_cabin(1, hc), where(1, hc))
    T.check("server: the client is still outside", not in_cabin(0, server_copy_of_client()), where(0, server_copy_of_client()))
    T.shot(0, "cabin_inside")


# ------------------------------------------------------------------ 4) distance check, then the console as the door

def s_client_far():
    st = site(0)
    S["far"] = st.get_actor_location() + st.get_actor_forward_vector() * 3000.0 + V(0, 0, 100)
    move_client(S["far"])


def s_client_far_interact():
    st = site(0)
    cp = server_copy_of_client()
    loc = cp.get_actor_location()
    d_console, d_door = dist(loc, st.get_actor_location()), dist(loc, st.get_cabin_spot(0).get_actor_location())
    S["far_detail"] = "client %.0f cm from the console, %.0f cm from the door (use distance %.0f)" % (d_console, d_door, S["use_dist"])
    T.check("server: the client really stands out of reach of the console and the door",
            d_console > S["use_dist"] and d_door > S["use_dist"], S["far_detail"])
    interact(st, client_ctrl(), 0.0)              # the console
    interact(st.get_cabin_spot(0), client_ctrl(), 0.0)   # and the door spot itself


def c_client_far():
    cp = server_copy_of_client()
    T.check("server: [E] from 30 m away does not take the client in", not in_cabin(0, cp), "%s; %s" % (S.get("far_detail"), where(0, cp)))


def s_client_console():
    c = site(0).get_actor_location()
    S["client_console"] = c + V(0, 150, 100)
    move_client(S["client_console"])


def s_client_console_interact():
    st = site(0)
    cp = server_copy_of_client()
    d = dist(cp.get_actor_location(), st.get_actor_location())
    S["console_detail"] = "client %.0f cm from the console, %.0f cm from the door" % (d, dist(cp.get_actor_location(), st.get_cabin_spot(0).get_actor_location()))
    T.check("server: the client stands next to the console", d <= S["use_dist"], S["console_detail"])
    # wider rate window for step 5 (restored after the exit)
    st.set_editor_property("cabin_use_interval", RATE_TEST_INTERVAL)
    interact(st, client_ctrl(), 0.0)


def client_in_server():
    return in_cabin(0, server_copy_of_client())


def client_in_own_world():
    return in_cabin(1, T.pawn(1))


# ------------------------------------------------------------------ 5) rate check on the exit door

def s_rate_try():
    cp = server_copy_of_client()
    T.check("server: [E] at the console -> the client is in the cabin room", in_cabin(0, cp), "%s; %s" % (S.get("console_detail"), where(0, cp)))
    exit_spot = site(0).get_cabin_spot(1)
    el = exit_spot.get_actor_location()
    stand = beside(el, site(0).get_cabin_location(), cp.get_actor_location().z, 80.0)
    S["exit_stand"] = stand
    S["exit_detail"] = "client stands %.0f cm from the exit door" % dist(stand, el)
    move_client(stand)
    interact(exit_spot, client_ctrl(), 0.15)   # well inside the rate window after entering


def c_rate_blocked():
    cp = server_copy_of_client()
    T.check("server: a second [E] right after entering (inside %.1f s) is refused -> still in the cabin" % RATE_TEST_INTERVAL,
            in_cabin(0, cp), "%s; %s" % (S.get("exit_detail"), where(0, cp)))
    T.check("server: the client stands within reach of the exit door (so the refusal is the rate, not the distance)",
            cp is not None and dist(cp.get_actor_location(), site(0).get_cabin_spot(1).get_actor_location()) <= S["use_dist"], S.get("exit_detail"))
    T.check("client: the client sees himself in the cabin room in his own world", client_in_own_world(), where(1, T.pawn(1)))


def s_rate_retry():
    interact(site(0).get_cabin_spot(1), client_ctrl(), 0.0)


def client_out_server():
    return not in_cabin(0, server_copy_of_client())


def client_out_own_world():
    return not in_cabin(1, T.pawn(1))


def c_exited():
    st = site(0)
    st.set_editor_property("cabin_use_interval", S["interval"])
    cp = server_copy_of_client()
    d = dist(cp.get_actor_location(), st.get_actor_location()) if cp else -1
    T.check("server: after the rate interval [E] at the exit door works -> outside next to the console",
            not in_cabin(0, cp) and 0 <= d < S["use_dist"], "%.0f cm from the console; %s" % (d, where(0, cp)))
    me = T.pawn(1)
    d1 = dist(me.get_actor_location(), site(1).get_actor_location()) if me else -1
    T.check("client: in his own world the client is outside next to the console too",
            not in_cabin(1, me) and 0 <= d1 < S["use_dist"] + 100, "%.0f cm from the console; %s" % (d1, where(1, me)))


def s_client_reenter():
    interact(site(0), client_ctrl(), 0.0)


# ------------------------------------------------------------------ 6) chairs

def s_host_seat():
    T.check("server: the client is back in the cabin for the seat test", client_in_server(), where(0, server_copy_of_client()))
    st = site(0)
    st.set_editor_property("launch_countdown_remaining", 60.0)   # the clock starts now; leave room for the checks
    spot = chair_spot(0, HOST_SEAT)
    if spot is None:
        T.check("server: chair spot for seat %d exists" % HOST_SEAT, False)
        return
    S["chair_spot_loc"] = spot.get_actor_location()
    hs = T.pawn(0)
    stand = beside(S["chair_spot_loc"], st.get_cabin_location(), hs.get_actor_location().z, 60.0)
    hs.set_actor_location(stand, False, True)
    T.log("host stands %.0f cm from chair %d's spot" % (dist(stand, S["chair_spot_loc"]), HOST_SEAT))
    interact(spot, T.pc(0), 0.1)


def host_seated_server():
    return seat_of(0, T.pawn(0)) == HOST_SEAT


def host_seated_client():
    return seat_of(1, host_in_client()) == HOST_SEAT


def c_host_seated():
    hs = T.pawn(0)
    T.check("server: host [E] on chair %d -> sits in chair %d" % (HOST_SEAT, HOST_SEAT), seat_of(0, hs) == HOST_SEAT,
            "attached to seat %d; %s" % (seat_of(0, hs), where(0, hs)))
    hc = host_in_client()
    T.check("client: the host sits in chair %d in the client's world too" % HOST_SEAT, seat_of(1, hc) == HOST_SEAT,
            "attached to seat %d; %s" % (seat_of(1, hc), where(1, hc)))
    T.check("server: the host is a passenger and the launch clock runs",
            len(site(0).get_editor_property("seated_prisoners")) == 1 and bool(prop(site(0), "launch_countdown_active", "b_launch_countdown_active")),
            "%d seated" % len(site(0).get_editor_property("seated_prisoners")))


def s_client_seat():
    st = site(0)
    cp = server_copy_of_client()
    stand = beside(S["chair_spot_loc"], st.get_cabin_location(), cp.get_actor_location().z, 60.0)
    move_client(stand)
    interact(chair_spot(0, HOST_SEAT), client_ctrl(), 0.15)


def client_seated_server():
    return seat_of(0, server_copy_of_client()) >= 0


def client_seated_client():
    return seat_of(1, T.pawn(1)) >= 0


def c_client_seated():
    cp = server_copy_of_client()
    s0 = seat_of(0, cp)
    T.check("server: client [E] on the taken chair %d -> sits in another free chair" % HOST_SEAT, s0 >= 0 and s0 != HOST_SEAT,
            "client in seat %d, host in seat %d" % (s0, seat_of(0, T.pawn(0))))
    T.check("server: the client's chair is within the seat capacity", 0 <= s0 < SEAT_CAPACITY, str(s0))
    s1 = seat_of(1, T.pawn(1))
    T.check("client: in his own world the client sits in the same chair (%d)" % s0, s1 == s0, "client world seat %d" % s1)
    n = len(site(0).get_editor_property("seated_prisoners"))
    T.check("server: two passengers", n == 2, str(n))


def s_host_exit_try():
    st = site(0)
    exit_spot = st.get_cabin_spot(1)
    d = dist(T.pawn(0).get_actor_location(), exit_spot.get_actor_location())
    S["host_exit_detail"] = "seated host is %.0f cm from the exit door (use distance %.0f)" % (d, S["use_dist"])
    T.log(S["host_exit_detail"])
    interact(exit_spot, T.pc(0), 0.0)
    S["host_exit_direct"] = st.exit_cabin(T.pc(0))   # the rule itself, without distance or rate


def c_host_stays():
    hs = T.pawn(0)
    T.check("server: exit_cabin refuses a seated passenger", S.get("host_exit_direct") is False, repr(S.get("host_exit_direct")))
    T.check("server: seated host [E] at the exit door -> still in the cabin, still in chair %d" % HOST_SEAT,
            in_cabin(0, hs) and seat_of(0, hs) == HOST_SEAT, "%s; seat %d; %s" % (S.get("host_exit_detail"), seat_of(0, hs), where(0, hs)))


# ------------------------------------------------------------------ 7) launch

def s_launch():
    S["cz0"] = {k: site(k).get_cabin_location().z for k in (0, 1)}
    S["pz0"] = {k: {p.get_name(): p.get_actor_location().z for p in prisoners(k)} for k in (0, 1)}
    T.log("before launch: cabin z server %.0f client %.0f" % (S["cz0"][0], S["cz0"][1]))
    site(0).set_editor_property("launch_countdown_remaining", 3.0)


def launched_server():
    return launched(0)


def launched_client():
    return launched(1)


def c_flying():
    for k in (0, 1):
        st = site(k)
        cdz = st.get_cabin_location().z - S["cz0"][k]
        T.check("%s: the cabin room climbed %.0f cm with the rocket" % (T.side(k), cdz), cdz > 500)
        ps = prisoners(k)
        T.check("%s: two prisoners on this machine" % T.side(k), len(ps) == 2, str(len(ps)))
        for p in ps:
            dz = p.get_actor_location().z - S["pz0"][k].get(p.get_name(), p.get_actor_location().z)
            i = seat_of(k, p)
            seat = st.get_seat_component(i) if i >= 0 else None
            off = dist(p.get_actor_location(), seat.get_world_location()) if seat else -1
            T.check("%s: %s rose %.0f cm (cabin %.0f) and is still in chair %d (%.0f cm from it)" % (T.side(k), p.get_name(), dz, cdz, i, off),
                    abs(dz - cdz) < 100 and i >= 0 and 0 <= off < 150 and in_cabin(k, p))
        usable = [i for i, d in enumerate(spots(k)) if d.is_usable()]
        T.check("%s: after launch no cabin spot is usable" % T.side(k), not usable, "usable: %s" % usable)
    T.shot(0, "cabin_launch")


steps = [
    (3.0, guard(s_before)),
    (0.5, guard(s_finish_rocket)),
    ("until", 10.0, cond(lambda: open_state(1)[0]), "client cabin spots open"),
    (0.3, guard(c_spots_open)),
    # 3) host through the rocket door
    (0.3, guard(s_host_to_door)),
    ("until", 5.0, cond(lambda: in_cabin(0, T.pawn(0))), "host in cabin (server)"),
    ("until", 5.0, cond(lambda: in_cabin(1, host_in_client())), "host in cabin (client world)"),
    (0.8, guard(c_host_in)),
    # 4) distance, then the console
    (0.3, guard(s_client_far)),
    (0.5, guard(s_client_far_interact)),
    (0.6, guard(c_client_far)),
    (0.2, guard(s_client_console)),
    (0.5, guard(s_client_console_interact)),
    ("until", 3.0, cond(client_in_server), "client in cabin (server)"),
    # 5) rate on the exit door
    (0.0, guard(s_rate_try)),
    ("until", 3.0, cond(client_in_own_world), "client in cabin (own world)"),
    (0.6, guard(c_rate_blocked)),
    (RATE_TEST_INTERVAL, guard(s_rate_retry)),
    ("until", 3.0, cond(client_out_server), "client out of the cabin (server)"),
    ("until", 3.0, cond(client_out_own_world), "client out of the cabin (own world)"),
    (0.3, guard(c_exited)),
    (1.0, guard(s_client_reenter)),
    ("until", 3.0, cond(client_in_server), "client back in the cabin (server)"),
    ("until", 3.0, cond(client_in_own_world), "client back in the cabin (own world)"),
    # 6) chairs
    (1.0, guard(s_host_seat)),
    ("until", 3.0, cond(host_seated_server), "host seated (server)"),
    ("until", 4.0, cond(host_seated_client), "host seated (client world)"),
    (0.3, guard(c_host_seated)),
    (0.3, guard(s_client_seat)),
    ("until", 3.0, cond(client_seated_server), "client seated (server)"),
    ("until", 4.0, cond(client_seated_client), "client seated (own world)"),
    (0.3, guard(c_client_seated)),
    (1.0, guard(s_host_exit_try)),
    (0.8, guard(c_host_stays)),
    # 7) launch
    (0.3, guard(s_launch)),
    ("until", 8.0, cond(launched_server), "launched (server)"),
    ("until", 4.0, cond(launched_client), "launched (client)"),
    (5.0, guard(c_flying)),
]

T.run("g14_rocket_cabin", steps)

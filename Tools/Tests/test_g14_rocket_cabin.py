# OUT OF DATE, does not run any more: the cabin room and its spots are gone since G-53, [E] at the console since G-269. The way through the rocket is
# tried by test_g216_rocket_delivery.py, chairs and the red button by test_f5_05_rocket_seat.py.
# G-14 - The finished rocket is a room of its own: [E] at the rocket's door (or at the console) teleports the
# prisoner into the cabin room high above the silo, [E] at the cabin's door puts him back next to the console,
# [E] on a chair seats him (boards). The server checks the distance it measures and a per-player rate.
#   1) before the rocket is finished: no cabin spot is usable (server and client, each machine has its own spots);
#      spot order: 0 rocket door, 1 cabin hatch, 2 the cabin console's launch button, 3.. chairs (seat index i-3)
#   2) rocket finished (5 parts on the server), 4 seats: door, hatch, button and the first 4 chairs usable, the rest not
#   3) host [E] at the rocket door -> in the cabin (server and client's world), screenshot cabin_inside
#   4) client [E] 30 m away -> still outside; [E] at the console -> in the cabin
#   5) client [E] at the exit right after entering -> still inside (rate); after the interval -> outside at the console
#   6) nobody seated: [E] on the launch button starts nothing. Host sits in chair 2 (boarding starts no clock);
#      a countdown is cancelled when the last passenger stands up ([E] at the hatch while seated only stands him up);
#      client asks for chair 2 -> another free chair; client stands up from his chair ([E] on it), walks, sits again;
#      a "yes" from the client at the back of the cabin (out of reach of the button) starts nothing
#   7) host [E] on the launch button -> "are you sure?" window (screenshot launch_confirm) -> confirm() -> the
#      countdown runs launch_confirm_delay s -> launch: the cabin climbs with the rocket on both machines and both
#      passengers ride up in their chairs
# Not tested here: "unseated in the cabin at launch is put outside" needs a third player (both are seated for 7).
import os, sys, math, traceback, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector
G = unreal.GameplayStatics
MAX_SPOTS = 16          # door, hatch, launch button + up to 10 chairs (+ room to spare)
LAUNCH_SPOT = 2         # the cabin console's launch button
FIRST_CHAIR = 3         # chair spot i has seat index i - 3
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
    for d in spots(k)[FIRST_CHAIR:]:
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
        T.check("%s: the site spawned its own cabin spots (door, hatch, launch button, chairs)" % T.side(k),
                len(sp) >= FIRST_CHAIR + 1 and n_world == len(sp), "get_cabin_spot gives %d, RocketCabinDoor actors in this world %d" % (len(sp), n_world))
        order = [kind(d) for d in sp]
        seats_ok = all(kind(d) == "SEAT" and d.get_seat_index() == i - FIRST_CHAIR for i, d in enumerate(sp) if i >= FIRST_CHAIR)
        T.check("%s: spot 0 is the rocket door, 1 the cabin hatch, 2 the launch button, 3.. chairs with seat index i-3" % T.side(k),
                len(order) > FIRST_CHAIR and order[:FIRST_CHAIR] == ["ENTER", "EXIT", "LAUNCH"] and seats_ok,
                "%s, seat indexes %s" % (order, [d.get_seat_index() for d in sp]))
        if k == 0 and len(sp) > LAUNCH_SPOT:
            # the button sits above the cabin console, at the front of the room (the hatch is at the back)
            st_cab = st.get_cabin_location()
            T.log("server: launch button %.0f cm from the cabin centre, %.0f cm from the hatch" % (
                dist(sp[LAUNCH_SPOT].get_actor_location(), st_cab), dist(sp[LAUNCH_SPOT].get_actor_location(), sp[1].get_actor_location())))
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
    T.check("rocket finished on the server", stage_ready(0), str(st.get_editor_property("current_stage")))


def open_state(k):
    """(ok, detail): door, hatch and launch button usable, chairs usable exactly below the seat capacity."""
    st = site(k)
    cap = int(st.get_editor_property("max_seat_capacity"))
    sp = spots(k)
    bad = []
    for i, d in enumerate(sp):
        want = True if kind(d) != "SEAT" else d.get_seat_index() < cap
        if d.is_usable() != want:
            bad.append("%d(%s seat %d usable=%s want %s)" % (i, kind(d), d.get_seat_index(), d.is_usable(), want))
    return (len(sp) > FIRST_CHAIR and not bad, "capacity %d, %d spots, wrong: %s" % (cap, len(sp), ", ".join(bad) or "-"))


def c_spots_open():
    for k in (0, 1):
        ok, detail = open_state(k)
        T.check("%s: rocket finished -> door, hatch, launch button and the first max_seat_capacity chairs usable, the others not" % T.side(k), ok, detail)
        T.check("%s: seat capacity is %d" % (T.side(k), SEAT_CAPACITY),
                int(site(k).get_editor_property("max_seat_capacity")) == SEAT_CAPACITY, str(site(k).get_editor_property("max_seat_capacity")))
        T.check("%s: the rocket is finished on this machine" % T.side(k), stage_ready(k), str(site(k).get_editor_property("current_stage")))
    # prompts (InteractableInterface GetInteractPrompt); skipped if Python does not expose it on the actor
    try:
        sp = spots(1)
        texts = [str(sp[i].get_interact_prompt()) for i in range(FIRST_CHAIR + 1)]
        T.check("client: the door, hatch, launch button and chair spots show an [E] prompt",
                all(t.startswith("[E]") for t in texts) and len(set(texts)) == FIRST_CHAIR + 1, " / ".join(texts))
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


def s_client_panel():
    # The finished rocket's console opens the rocket screen (extra seats), it no longer takes you in
    st = site(0)
    unreal.GameplayStatics.get_game_state(T.world(0)).set_editor_property("shared_vault_coins", 1000)
    S["cap_before"] = st.get_editor_property("max_seat_capacity")
    interact(st, client_ctrl(), 0.0)


def client_panel():
    w = T.pc(1).get_top_window()
    return w if w and "RocketAssembly" in w.get_class().get_name() else None


def s_buy_seat():
    # The real button path: the client's rocket screen sends Server_InstallRocketSeat. Python's script guard would run
    # the RPC locally, so the call goes through RYTestLibrary.call_later (a later world tick, sent like a click)
    w = client_panel()
    T.log("buy a seat: rocket screen %s, capacity now %d" % (w.get_name() if w else None, site(0).get_editor_property("max_seat_capacity")))
    if w:
        unreal.RYTestLibrary.call_later(w, "InstallExtraSeat", 0.0)


def c_bought_two():
    st = site(0)
    cap = st.get_editor_property("max_seat_capacity")
    T.check("server: two extra seats bought one after the other on the finished rocket (%d -> %d)" % (S["cap_before"], cap),
            cap == S["cap_before"] + 2, "vault now %d" % unreal.GameplayStatics.get_game_state(T.world(0)).get_editor_property("shared_vault_coins"))
    T.check("server: the console did not take the client in", not in_cabin(0, server_copy_of_client()), where(0, server_copy_of_client()))
    T.check("client: the new chairs show in the client's world", site(1).get_editor_property("max_seat_capacity") == cap,
            str(site(1).get_editor_property("max_seat_capacity")))
    w = client_panel()
    if w:
        w.close_assembly_ui()


def s_client_console_interact():
    st = site(0)
    cp = server_copy_of_client()
    door = st.get_cabin_spot(0)
    d = dist(cp.get_actor_location(), door.get_actor_location())
    S["console_detail"] = "client %.0f cm from the rocket door, %.0f cm from the console" % (d, dist(cp.get_actor_location(), st.get_actor_location()))
    T.check("server: the client stands next to the rocket door", d <= S["use_dist"], S["console_detail"])
    # wider rate window for step 5 (restored after the exit)
    st.set_editor_property("cabin_use_interval", RATE_TEST_INTERVAL)
    interact(door, client_ctrl(), 0.0)


def client_in_server():
    return in_cabin(0, server_copy_of_client())


def client_in_own_world():
    return in_cabin(1, T.pawn(1))


# ------------------------------------------------------------------ 5) rate check on the exit door

def s_rate_try():
    cp = server_copy_of_client()
    T.check("server: [E] at the rocket door -> the client is in the cabin room", in_cabin(0, cp), "%s; %s" % (S.get("console_detail"), where(0, cp)))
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
    interact(site(0).get_cabin_spot(0), client_ctrl(), 0.0)


# ------------------------------------------------------------------ helpers for steps 6 and 7

def countdown_on(k=0):
    return bool(prop(site(k), "launch_countdown_active", "b_launch_countdown_active"))


def seated_names():
    return [ps.get_player_name() for ps in site(0).get_editor_property("seated_prisoners") if ps]


def walking_mode(p):
    return str(p.character_movement.movement_mode) if p and p.character_movement else "none"


def can_walk(p):
    return p is not None and p.character_movement is not None and p.character_movement.movement_mode != unreal.MovementMode.MOVE_NONE


def confirm_window():
    """The host's 'are you sure?' window (top window of the K2 controller, else any one in the viewport)."""
    w = T.pc(0).get_top_window()
    if w and w.get_class().get_name().startswith("WBP_RocketLaunchConfirm"):
        return w
    cls = getattr(unreal, "WBP_RocketLaunchConfirm", None)
    if cls is not None:
        for x in unreal.ObjectIterator(cls):
            try:
                if x.get_owning_player() == T.pc(0) and x.is_in_viewport():
                    return x
            except Exception:
                pass
    return None


def stand_beside(p, spot, gap=60.0):
    """A standing point next to a spot, on the cabin-centre side, at p's current height."""
    return beside(spot.get_actor_location(), site(0).get_cabin_location(), p.get_actor_location().z, gap)


# ------------------------------------------------------------------ 6a) launch button with nobody seated

def s_launch_nobody():
    T.check("server: the client is back in the cabin for the seat test", client_in_server(), where(0, server_copy_of_client()))
    st = site(0)
    button = st.get_cabin_spot(LAUNCH_SPOT)
    hs = T.pawn(0)
    stand = stand_beside(hs, button, 80.0)
    hs.set_actor_location(stand, False, True)
    S["nobody_detail"] = "host %.0f cm from the launch button, %d seated" % (dist(stand, button.get_actor_location()), len(seated_names()))
    T.log(S["nobody_detail"])
    interact(button, T.pc(0), 0.1)


def c_launch_nobody():
    T.check("server: nobody seated -> [E] on the launch button starts no countdown", not countdown_on(0), S.get("nobody_detail"))
    w = confirm_window()
    T.check("host: nobody seated -> no 'are you sure?' window opens", w is None, w.get_name() if w else "-")


# ------------------------------------------------------------------ 6b) host sits; boarding starts no clock

def s_host_seat():
    st = site(0)
    spot = chair_spot(0, HOST_SEAT)
    if spot is None:
        T.check("server: chair spot for seat %d exists" % HOST_SEAT, False)
        return
    S["chair_spot_loc"] = spot.get_actor_location()
    hs = T.pawn(0)
    stand = stand_beside(hs, spot, 60.0)
    hs.set_actor_location(stand, False, True)
    T.log("host stands %.0f cm from chair %d's spot" % (dist(stand, S["chair_spot_loc"]), HOST_SEAT))
    interact(spot, T.pc(0), 0.1)


def host_seated_server():
    return seat_of(0, T.pawn(0)) == HOST_SEAT


def host_seated_client():
    return seat_of(1, host_in_client()) == HOST_SEAT


def host_standing_server():
    return seat_of(0, T.pawn(0)) < 0


def c_host_seated():
    hs = T.pawn(0)
    T.check("server: host [E] on chair %d -> sits in chair %d" % (HOST_SEAT, HOST_SEAT), seat_of(0, hs) == HOST_SEAT,
            "attached to seat %d; %s" % (seat_of(0, hs), where(0, hs)))
    hc = host_in_client()
    T.check("client: the host sits in chair %d in the client's world too" % HOST_SEAT, seat_of(1, hc) == HOST_SEAT,
            "attached to seat %d; %s" % (seat_of(1, hc), where(1, hc)))
    n = len(seated_names())
    T.check("server: the host is a passenger, but boarding starts no launch countdown", n == 1 and not countdown_on(0),
            "%d seated, countdown active %s" % (n, countdown_on(0)))


# ------------------------------------------------------------------ 6c) the last passenger standing up cancels a countdown

def s_cancel_setup():
    st = site(0)
    S["cancel_started"] = st.start_launch_countdown(30.0)
    S["cancel_active"] = countdown_on(0)
    exit_spot = st.get_cabin_spot(1)
    d_exit = dist(T.pawn(0).get_actor_location(), exit_spot.get_actor_location())
    # [E] at the hatch while seated only stands up; the seated host must be in reach of it (else use his chair)
    if d_exit <= S["use_dist"] - 10.0:
        S["stand_via"], target = "the cabin hatch", exit_spot
    else:
        S["stand_via"], target = "his chair", chair_spot(0, HOST_SEAT)
    S["stand_detail"] = "seated host %.0f cm from the hatch; stands up via %s" % (d_exit, S["stand_via"])
    T.log(S["stand_detail"])
    interact(target, T.pc(0), 0.1)


def c_cancelled():
    T.check("server: start_launch_countdown(30) starts a countdown (test set-up)", S.get("cancel_started") is True and S.get("cancel_active"),
            "returned %r, active %r" % (S.get("cancel_started"), S.get("cancel_active")))
    hs = T.pawn(0)
    me = hs.player_state.get_player_name() if hs and hs.player_state else None
    T.check("server: seated host [E] at %s -> stands up, stays in the cabin" % S.get("stand_via"),
            seat_of(0, hs) < 0 and in_cabin(0, hs) and me not in seated_names(), "%s; %s" % (S.get("stand_detail"), where(0, hs)))
    T.check("server: the host can walk again", can_walk(hs), walking_mode(hs))
    T.check("server: the last passenger stood up -> the countdown is cancelled", not countdown_on(0),
            "active %s, %d seated" % (countdown_on(0), len(seated_names())))
    if countdown_on(0):
        # keep the 30 s test countdown from launching the rocket in the middle of the next steps
        try:
            site(0).set_editor_property("launch_countdown_active", False)
            T.log("test countdown switched off by hand (the cancel did not happen)")
        except Exception as e:
            site(0).set_editor_property("launch_countdown_remaining", 600.0)
            T.log("could not switch the countdown off (%r); pushed it to 600 s" % e)


def s_host_resit():
    spot = chair_spot(0, HOST_SEAT)
    hs = T.pawn(0)
    hs.set_actor_location(stand_beside(hs, spot, 60.0), False, True)
    interact(spot, T.pc(0), 0.1)


def c_host_resat():
    T.check("server: the host sits in chair %d again" % HOST_SEAT, seat_of(0, T.pawn(0)) == HOST_SEAT and len(seated_names()) == 1,
            "seat %d, %d seated" % (seat_of(0, T.pawn(0)), len(seated_names())))
    T.check("server: sitting down again starts no countdown", not countdown_on(0))


# ------------------------------------------------------------------ 6d) client asks for the taken chair

def s_client_seat():
    cp = server_copy_of_client()
    spot = chair_spot(0, HOST_SEAT)
    move_client(stand_beside(cp, spot, 60.0))
    interact(spot, client_ctrl(), 0.15)


def client_seated_server():
    return seat_of(0, server_copy_of_client()) >= 0


def client_seated_client():
    return seat_of(1, T.pawn(1)) >= 0


def client_standing_server():
    return seat_of(0, server_copy_of_client()) < 0


def client_standing_client():
    return seat_of(1, T.pawn(1)) < 0


def c_client_seated():
    cp = server_copy_of_client()
    s0 = seat_of(0, cp)
    S["client_seat"] = s0
    T.check("server: client [E] on the taken chair %d -> sits in another free chair" % HOST_SEAT, s0 >= 0 and s0 != HOST_SEAT,
            "client in seat %d, host in seat %d" % (s0, seat_of(0, T.pawn(0))))
    T.check("server: the client's chair is within the seat capacity", 0 <= s0 < SEAT_CAPACITY, str(s0))
    s1 = seat_of(1, T.pawn(1))
    T.check("client: in his own world the client sits in the same chair (%d)" % s0, s1 == s0, "client world seat %d" % s1)
    n = len(seated_names())
    T.check("server: two passengers and still no countdown (boarding never starts it)", n == 2 and not countdown_on(0),
            "%d seated, countdown active %s" % (n, countdown_on(0)))


# ------------------------------------------------------------------ 6e) client stands up, a far "yes" does nothing, sits again

def s_client_stand():
    spot = chair_spot(0, S.get("client_seat", 0))
    T.log("client stands up via chair %d's spot (%.0f cm away)" % (
        S.get("client_seat", -1), dist(server_copy_of_client().get_actor_location(), spot.get_actor_location())))
    interact(spot, client_ctrl(), 0.0)


def c_client_stood():
    cp = server_copy_of_client()
    name = cp.player_state.get_player_name() if cp and cp.player_state else None
    T.check("server: seated client [E] on his chair -> stands up and is no passenger any more",
            seat_of(0, cp) < 0 and name not in seated_names(), "seat %d, seated %s" % (seat_of(0, cp), seated_names()))
    T.check("server: the client can walk again (movement mode not NONE)", can_walk(cp), walking_mode(cp))
    T.check("server: the client is still in the cabin", in_cabin(0, cp), where(0, cp))
    me = T.pawn(1)
    T.check("client: in his own world the client stands, can walk and is in the cabin",
            seat_of(1, me) < 0 and can_walk(me) and in_cabin(1, me), "seat %d, %s; %s" % (seat_of(1, me), walking_mode(me), where(1, me)))
    T.check("server: the host still sits, one passenger, no countdown",
            seat_of(0, T.pawn(0)) == HOST_SEAT and len(seated_names()) == 1 and not countdown_on(0), str(seated_names()))


def s_client_to_back():
    st = site(0)
    cp = server_copy_of_client()
    S["back"] = stand_beside(cp, st.get_cabin_spot(1), 80.0)   # at the hatch, the far end from the console
    move_client(S["back"])


def s_confirm_far():
    st = site(0)
    cp = server_copy_of_client()
    d = dist(cp.get_actor_location(), st.get_cabin_spot(LAUNCH_SPOT).get_actor_location())
    S["far_confirm_detail"] = "client %.0f cm from the launch button (use distance %.0f), in cabin %s, %d seated" % (
        d, S["use_dist"], in_cabin(0, cp), len(seated_names()))
    T.check("server: the client stands in the cabin but out of reach of the launch button",
            in_cabin(0, cp) and d > S["use_dist"], S["far_confirm_detail"])
    # confirm_launch is not a UFUNCTION: its RPC, called on the server for the client's controller, runs it there
    client_ctrl().server_confirm_rocket_launch(st)


def c_confirm_far():
    T.check("server: a 'yes' from the back of the cabin (out of reach of the button) starts no countdown",
            not countdown_on(0), S.get("far_confirm_detail"))


def s_client_resit():
    cp = server_copy_of_client()
    move_client(stand_beside(cp, chair_spot(0, S.get("client_seat", 0)), 60.0))
    interact(chair_spot(0, S.get("client_seat", 0)), client_ctrl(), 0.3)


def c_client_resat():
    s0 = seat_of(0, server_copy_of_client())
    T.check("server: the client sits down again (chair %d)" % s0, s0 >= 0 and s0 != HOST_SEAT and len(seated_names()) == 2,
            "seat %d, seated %s" % (s0, seated_names()))
    T.check("client: in his own world he sits in chair %d too" % s0, seat_of(1, T.pawn(1)) == s0, str(seat_of(1, T.pawn(1))))
    T.check("server: still no countdown with two passengers seated", not countdown_on(0))


# ------------------------------------------------------------------ 7) the launch button, "are you sure?", lift-off

def s_host_launch():
    st = site(0)
    d = dist(T.pawn(0).get_actor_location(), st.get_cabin_spot(LAUNCH_SPOT).get_actor_location())
    S["launch_detail"] = "seated host %.0f cm from the launch button (use distance %.0f)" % (d, S["use_dist"])
    T.log(S["launch_detail"])
    interact(st.get_cabin_spot(LAUNCH_SPOT), T.pc(0), 0.0)


def c_confirm_open():
    w = confirm_window()
    T.check("host: [E] on the launch button opens the 'are you sure?' window (WBP_RocketLaunchConfirm)", w is not None,
            "%s; top window %s" % (S.get("launch_detail"), T.pc(0).get_top_window().get_class().get_name() if T.pc(0).get_top_window() else None))
    T.check("server: the question alone starts no countdown", not countdown_on(0))
    T.shot(0, "launch_confirm")


def s_confirm():
    st = site(0)
    S["delay"] = float(st.get_editor_property("launch_confirm_delay"))
    S["cz0"] = {k: site(k).get_cabin_location().z for k in (0, 1)}
    S["pz0"] = {k: {p.get_name(): p.get_actor_location().z for p in prisoners(k)} for k in (0, 1)}
    T.log("before launch: cabin z server %.0f client %.0f, launch_confirm_delay %.1f s" % (S["cz0"][0], S["cz0"][1], S["delay"]))
    w = confirm_window()
    if w is not None and hasattr(w, "confirm"):
        S["confirm_via"] = "the window's confirm()"
        w.confirm()
    else:
        S["confirm_via"] = "server_confirm_rocket_launch on the host's controller (window not reachable)"
        T.pc(0).server_confirm_rocket_launch(st)
    T.log("answered yes via " + S["confirm_via"])


def c_countdown():
    st = site(0)
    left = float(st.get_editor_property("launch_countdown_remaining"))
    T.check("server: 'yes' (%s) -> the countdown runs with about launch_confirm_delay (%.1f s)" % (S.get("confirm_via"), S.get("delay", -1)),
            countdown_on(0) and S["delay"] - 1.5 <= left <= S["delay"] + 0.01, "active %s, %.2f s left" % (countdown_on(0), left))
    T.check("host: the 'are you sure?' window closed after the answer", confirm_window() is None)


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
    (0.5, guard(s_client_panel)),
    ("until", 3.0, cond(lambda: client_panel() is not None), "rocket screen open on the client"),
    (0.3, guard(lambda: T.check("client: [E] on the finished rocket's console opens the rocket screen (seats)", client_panel() is not None,
                                str(T.pc(1).get_top_window())))),
    (0.0, guard(s_buy_seat)),
    (0.8, guard(s_buy_seat)),
    (1.0, guard(c_bought_two)),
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
    # 6a) launch button with nobody seated
    (1.0, guard(s_launch_nobody)),
    (0.8, guard(c_launch_nobody)),
    # 6b) host sits, no clock
    (0.3, guard(s_host_seat)),
    ("until", 3.0, cond(host_seated_server), "host seated (server)"),
    ("until", 4.0, cond(host_seated_client), "host seated (client world)"),
    (0.3, guard(c_host_seated)),
    # 6c) a countdown, the only passenger stands up -> cancelled; he sits again
    (1.0, guard(s_cancel_setup)),
    ("until", 3.0, cond(host_standing_server), "host stood up (server)"),
    (0.3, guard(c_cancelled)),
    (1.0, guard(s_host_resit)),
    ("until", 3.0, cond(host_seated_server), "host seated again (server)"),
    ("until", 4.0, cond(host_seated_client), "host seated again (client world)"),
    (0.3, guard(c_host_resat)),
    # 6d) client asks for the taken chair
    (0.3, guard(s_client_seat)),
    ("until", 3.0, cond(client_seated_server), "client seated (server)"),
    ("until", 4.0, cond(client_seated_client), "client seated (own world)"),
    (0.3, guard(c_client_seated)),
    # 6e) client stands up, a far "yes", sits again
    (1.0, guard(s_client_stand)),
    ("until", 3.0, cond(client_standing_server), "client stood up (server)"),
    ("until", 4.0, cond(client_standing_client), "client stood up (own world)"),
    (0.3, guard(c_client_stood)),
    (0.2, guard(s_client_to_back)),
    (0.5, guard(s_confirm_far)),
    (0.5, guard(c_confirm_far)),
    (0.5, guard(s_client_resit)),
    ("until", 3.0, cond(client_seated_server), "client seated again (server)"),
    ("until", 4.0, cond(client_seated_client), "client seated again (own world)"),
    (0.3, guard(c_client_resat)),
    # 7) launch button -> "are you sure?" -> yes -> lift-off
    (1.0, guard(s_host_launch)),
    ("until", 4.0, cond(lambda: confirm_window() is not None), "confirm window open (host)"),
    (0.5, guard(c_confirm_open)),
    (0.5, guard(s_confirm)),
    (0.3, guard(c_countdown)),
    ("until", 12.0, cond(launched_server), "launched (server)"),
    ("until", 4.0, cond(launched_client), "launched (client)"),
    (5.0, guard(c_flying)),
]

T.run("g14_rocket_cabin", steps)

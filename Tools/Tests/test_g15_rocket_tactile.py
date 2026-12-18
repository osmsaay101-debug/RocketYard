# G-15 - The rocket is put together with the hands at the rig next to the console (a tactile session), not in a
# 2D panel. The client works, the server judges with its own view of the client and its own clock.
#   1) the client's [E] at the site with the frame ready starts a session (no panel); the host's [E] while the
#      client works is refused (one pair of hands at the rig); the client holds the wrench
#   2) bolts: a press aimed at the glowing bolt turns it (the client's world sinks it); a press aimed away does
#      nothing; a turn too soon after the last strips the thread (counter back to 0); 4 bolts one by one -> weld
#   3) weld (the seam is a curved spline on the plate): holding on one spot lays at most one bead, then overheats (no progress); released it cools; aiming
#      off the seam cuts the arc; holding while the aim moves along the beads lays them on the server, the client
#      sees the beads and the arc light, and the last bead fits the frame (stage 1); the session ends
#   4) fuel tanks (stage 2 -> 3): bolts again, then holding on the filler neck pumps (the client's gauge needle
#      climbs), past FuelMax the tank spills (reset), released in the green band the step is done (stage 3)
#   5) a worker who does nothing at the rig past RigIdleTimeout is sent away (the rig is free again)
import os, sys, traceback, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector
ACT = {"Press": 0, "Release": 1, "Cancel": 4}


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


def site(k=0):
    return T.actors(k, unreal.RocketSiteBase)[0]


def gs(k=0):
    return unreal.GameplayStatics.get_game_state(T.world(k))


def srv_copy():
    me = T.pawn(1)
    name = me.player_state.get_player_name()
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    live = [a for a in found if a.get_controller() is not None]
    return (live or found)[0]


def client_ctrl():
    return srv_copy().get_controller()


def tactile(p):
    return p.get_tactile_component() if p else None


def stage(k=0):
    return int(site(k).get_editor_property("current_stage").value)


def members():
    return sorted([getattr(unreal.RocketStage, n) for n in dir(unreal.RocketStage) if n.startswith("STAGE")], key=lambda e: e.value)


def give_part(pid):
    owned = list(gs(0).get_editor_property("rocket_parts_owned"))
    owned.append(pid)
    gs(0).set_editor_property("rocket_parts_owned", owned)


def fld(p, *names):
    for n in names:
        try:
            return p.get_editor_property(n)
        except Exception:
            pass
    return None


def prog(k=0):
    """The client's progress as the world k sees it (k=1: replicated to the client)."""
    ps = srv_copy().player_state if k == 0 else T.pawn(1).player_state
    p = site(k).get_assembly_progress_for(ps)
    if p is None:
        return {"step": 0, "bolts": 0, "bead": 0, "weld": "IDLE", "fuel": 0.0, "pumping": False, "strip": 0, "overflow": 0, "overheat": 0, "miss": 0}
    return {"step": p.step_index, "bolts": p.bolts_done, "bead": p.weld_bead, "weld": T.ename(p.weld_state), "fuel": round(p.fuel, 2),
            "pumping": bool(fld(p, "pumping", "b_pumping")), "strip": p.strip_count, "overflow": p.overflow_count,
            "overheat": p.overheat_count, "miss": p.miss_count}


def server_session():
    t = tactile(srv_copy())
    return t is not None and t.get_active_station() == site(0)


def client_session():
    t = tactile(T.pawn(1))
    return t is not None and t.get_active_station() == site(1)


def move_client(loc):
    unreal.RYTestLibrary.move_later(srv_copy(), loc, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), loc, 0.0)


def interact(controller):
    unreal.RYTestLibrary.call_later(site(0), "Interact %s" % controller.get_path_name(), 0.0)


def client_input(action, delay=0.0):
    """The client's own path: Debug_LocalInput runs LocalHandleInput on the client, which sends the RPC."""
    unreal.RYTestLibrary.call_later(tactile(T.pawn(1)), "Debug_LocalInput %d" % ACT[action], delay)


def aim_at(target):
    """Turns the client's view to target: the client's own controller and the server's copy of it (the server judges
    with its copy). The rotation is worked out from the server's own camera position."""
    cp = srv_copy()
    view = tactile(cp).get_aim().view_loc
    rot = unreal.MathLibrary.find_look_at_rotation(view, target)
    cp.get_controller().set_control_rotation(rot)
    T.pc(1).set_control_rotation(rot)
    S["last_aim"] = target


def aim_fn(target_fn):
    return lambda: aim_at(target_fn())


def press():
    client_input("Press")


def release():
    client_input("Release")


def bolt(i):
    return site(0).get_bolt_location(i)


def bead(i):
    return site(0).get_weld_bead_location(i)


def nozzle():
    return site(0).get_fuel_nozzle_location()


def rig_normal():
    a, b = bead(0), bead(site(0).get_weld_bead_count() - 1)
    d = V(b.x - a.x, b.y - a.y, 0.0)
    n = V(-d.y, d.x, 0.0)
    ln = (n.x * n.x + n.y * n.y) ** 0.5
    return V(n.x / ln, n.y / ln, 0.0)


def rig_mid():
    return bead(site(0).get_weld_bead_count() // 2)


def snap(k, name, eye_dist=115.0, up=25.0, look=None):
    n = rig_normal()
    m = look or rig_mid()
    eye = V(m.x + n.x * eye_dist, m.y + n.y * eye_dist, m.z + up)
    T.capture(k, eye, m, name, hide=T.actors(k, unreal.CH_Prisoner))


def snap_context(k, name):
    """The rig beside the console, as a player coming up to the console sees it."""
    st = site(k)
    f = st.get_actor_forward_vector()
    loc = st.get_actor_location()
    eye = V(loc.x + f.x * 330.0, loc.y + f.y * 330.0, loc.z + 190.0)
    m = rig_mid()
    look = V((loc.x + m.x) * 0.5, (loc.y + m.y) * 0.5, loc.z + 100.0)
    T.capture(k, eye, look, name, hide=T.actors(k, unreal.CH_Prisoner))


def expect(label, **want):
    def f():
        p = prog(0)
        ok = all(p[k] == v for k, v in want.items())
        T.check("%s %s" % (label, {k: p[k] for k in want}), ok, str(p))
    f.__name__ = "expect"
    return f


# ------------------------------------------------------------------ 1) the session

def s_setup():
    site(0).set_editor_property("current_stage", members()[0])
    give_part("RocketFrame")
    n, m = rig_normal(), rig_mid()
    S["stand"] = V(m.x + n.x * 130.0, m.y + n.y * 130.0, site(0).get_actor_location().z + 100.0)
    T.log("rig mid %s, normal %s, the client stands at %s" % (m, n, S["stand"]))
    move_client(S["stand"])
    # the host stands by the console too, for the 'busy' check
    host = T.pawn(0)
    host.set_actor_location(site(0).get_actor_location() + site(0).get_actor_forward_vector() * 170.0 + V(0, 0, 100), False, True)


def s_begin():
    interact(client_ctrl())


def c_begin():
    T.check("server: the client's [E] with the frame ready started a tactile session at the rig", server_session())
    T.check("client: the client's world sees the session", client_session())
    T.check("server: the rig shows the client's progress (rig player)", site(0).get_rig_player() == srv_copy().player_state)
    w = T.pc(1).get_top_window()
    T.check("client: no 2D assembly panel opened", not (w and "RocketAssembly" in w.get_class().get_name()), str(w))
    T.check("client: walking is off while working", T.pc(1).is_move_input_ignored())
    T.check("client: the wrench is in the client's hands", tactile(T.pawn(1)).is_holding_prop())
    T.check("server: frame steps start at the bolts", prog(0)["step"] == 0, str(prog(0)))
    interact(T.pc(0))  # the host tries the rig while the client works there


def dist(a, b):
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2) ** 0.5


def chord_point(i):
    """Bead i's spot on the straight line between the seam's two ends (where a straight seam would put it)."""
    n = site(0).get_weld_bead_count()
    a, b, t = bead(0), bead(n - 1), i / float(n - 1)
    return V(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t)


def c_seam_spline():
    st = site(0)
    sp = st.get_editor_property("weld_seam_spline")
    T.check("the weld seam is a spline on the rig (%s, %d points)" % (sp, sp.get_number_of_spline_points() if sp else 0),
            sp is not None and sp.get_number_of_spline_points() >= 3)
    n, ln = st.get_weld_bead_count(), sp.get_spline_length()
    T.check("the seam's length is the spline's (%.1f / %.1f cm)" % (st.get_weld_seam_length(), ln), abs(st.get_weld_seam_length() - ln) < 0.1)
    errs = [dist(bead(i), sp.get_location_at_distance_along_spline(i * ln / (n - 1), unreal.SplineCoordinateSpace.WORLD)) for i in range(n)]
    T.check("every bead sits on the spline, evenly along it (worst %.2f cm)" % max(errs), max(errs) < 0.5)
    bend = max(dist(bead(i), chord_point(i)) for i in range(n))
    T.check("the seam curves: a bead lies %.1f cm off the straight line between the ends" % bend, bend > 6.5)
    S["bend6"] = dist(bead(6), chord_point(6))


def c_busy():
    T.check("server: the host's [E] while the client works starts no second session", tactile(T.pawn(0)).get_active_station() is None)
    c_seam_spline()
    snap(1, "rig_start")
    snap_context(1, "rig_context")


# ------------------------------------------------------------------ 2) bolts

def tap(aim_target_fn, gap=0.08):
    return [(0.0, guard(aim_fn(aim_target_fn))), (0.1, guard(press)), (gap, guard(release))]


def c_bolt_visual():
    sink = site(1).get_bolt_sink_visual(0)
    T.check("client: bolt 0 is screwed in on the client's rig (sink %.2f)" % sink, sink > 0.8)
    T.check("client: the progress replicated to the client (bolts 1)", prog(1)["bolts"] == 1, str(prog(1)))


def aim_away():
    b = bolt(0)
    return V(b.x, b.y, b.z + 70.0)


def c_strip_visual():
    sink = site(1).get_bolt_sink_visual(0)
    T.check("client: after the strip bolt 0 popped back out on the client (sink %.2f)" % sink, sink < 0.3)


def c_all_bolts_visual():
    sinks = [round(site(1).get_bolt_sink_visual(i), 2) for i in range(4)]
    T.check("client: all four bolts are in on the client's rig %s" % sinks, all(s > 0.8 for s in sinks))


def bolt_steps():
    st = []
    st += tap(lambda: bolt(0)) + [(0.5, expect("a press on the glowing bolt turned it:", bolts=1, strip=0))]
    st += [(0.3, guard(c_bolt_visual))]
    st += tap(aim_away) + [(0.4, expect("a press aimed 70 cm away from the bolt does nothing (server aim):", bolts=1, miss=1))]
    st += [(0.3, lambda: None)] + tap(lambda: bolt(1))
    # the next turn only ~0.15 s after the last: the thread strips
    st += [(0.0, guard(aim_fn(lambda: bolt(2)))), (0.06, guard(press)), (0.05, guard(release))]
    st += [(0.4, expect("a turn sooner than BoltMinInterval strips the thread, back to 0:", bolts=0, strip=1))]
    st += [(0.6, guard(c_strip_visual))]
    for i in range(4):
        st += [(0.5, lambda: None)] + tap(lambda i=i: bolt(i))
    st += [(0.5, expect("4 bolts one by one: on to the weld", step=1, bolts=0))]
    st += [(0.5, guard(c_all_bolts_visual)), (0.0, guard(lambda: snap(1, "bolts_done")))]
    return st


# ------------------------------------------------------------------ 3) weld

def c_overheat():
    p = prog(0)
    T.check("weld: held on one spot the arc lays one bead (forward only), then the seam overheats %s" % {k: p[k] for k in ("bead", "weld", "overheat")},
            p["bead"] <= 1 and p["weld"] == "OVERHEATED" and p["overheat"] == 1, str(p))
    S["bead_after_overheat"] = p["bead"]
    snap(1, "weld_overheat")


def c_overheat_stalls():
    p = prog(0)
    T.check("weld: overheated, more holding lays nothing", p["bead"] == S["bead_after_overheat"] and p["weld"] == "OVERHEATED", str(p))


def c_cooled():
    T.check("weld: released, the seam cooled down (idle)", prog(0)["weld"] == "IDLE", str(prog(0)))


def off_seam():
    m = rig_mid()
    return V(m.x, m.y, m.z + 60.0)


def c_cut():
    p = prog(0)
    T.check("weld: aiming 60 cm off the seam cuts the arc, no bead", p["weld"] == "CUT" and p["bead"] == S["bead_after_overheat"], str(p))


def c_chord():
    p = prog(0)
    T.check("weld: the torch %.1f cm off the curve (on the straight line between the ends) lays no bead (%d -> %d)"
            % (S["bend6"], S["chord_from"], p["bead"]), S["bend6"] > 6.0 and p["bead"] == S["chord_from"] and p["bead"] == 6, str(p))


def c_weld_mid():
    p = prog(0)
    T.check("weld: the server laid beads while the aim moved along the seam (bead %d)" % p["bead"], p["bead"] >= 6 and p["weld"] == "ARC", str(p))
    T.check("client: the client's rig shows the beads (%d) and the arc light" % site(1).get_weld_beads_visual(),
            site(1).get_weld_beads_visual() >= 5 and site(1).is_weld_arc_visual())
    T.check("server: the host's world shows the arc too", site(0).is_weld_arc_visual())
    snap(1, "weld_arc_client", look=bead(p["bead"]))
    snap(0, "weld_arc_host_sees", look=bead(p["bead"]))


def c_frame_done():
    T.check("weld: the last bead fitted the frame (stage %d)" % stage(), stage() == 1)
    T.check("the team's frame part was used up", "RocketFrame" not in [str(x) for x in gs(0).get_editor_property("rocket_parts_owned")])
    T.check("client: sees stage 1", stage(1) == 1)
    T.check("server: the session ended with the part fitted", not server_session())


def c_frame_client_end():
    T.check("client: the session ended in the client's world, walking on again", not client_session() and not T.pc(1).is_move_input_ignored())


def weld_steps():
    st = []
    # overheat: press on bead 0 and do not move
    st += [(0.2, guard(aim_fn(lambda: bead(0)))), (0.1, guard(press)), (1.9, guard(c_overheat)), (0.5, guard(c_overheat_stalls))]
    st += [(0.0, guard(release)), (1.4, guard(c_cooled))]
    # cut: hold off the seam
    st += [(0.0, guard(aim_fn(off_seam))), (0.1, guard(press)), (0.5, guard(c_cut)), (0.0, guard(release))]
    # the sweep: from the last bead laid along the seam, 0.2 s a bead
    def sweep():
        out = [(0.4, guard(lambda: aim_at(bead(max(0, S["bead_after_overheat"] - 1))))), (0.1, guard(press))]
        start = max(0, S.get("bead_after_overheat", 2) - 1)
        for i in range(start, 12):
            out += [(0.2, guard(lambda i=i: aim_at(bead(i))))]
            if i == 5:
                # the torch on the straight line instead of the curved seam: no bead there
                out += [(0.2, guard(lambda: S.update(chord_from=prog(0)["bead"]))), (0.0, guard(lambda: aim_at(chord_point(6)))),
                        (0.3, guard(c_chord))]
            if i == 7:
                out += [(0.0, guard(c_weld_mid))]
        out += [(0.6, lambda: None), (0.0, guard(release))]
        return out
    S["sweep"] = sweep
    return st


# ------------------------------------------------------------------ 4) fuel

def s_to_stage2():
    site(0).set_editor_property("current_stage", members()[2])
    give_part("FuelTanks")


def c_session2():
    T.check("server: [E] again with the fuel tanks ready: a new session", server_session())


def c_pumping():
    p = prog(0)
    needle = site(1).get_fuel_needle_visual()
    T.check("fuel: holding on the filler neck pumps (server fuel %.2f)" % p["fuel"], p["pumping"] and 0.3 <= p["fuel"] <= 0.7, str(p))
    T.check("client: the client's gauge needle climbs (%.0f deg)" % needle, needle > -120.0 + 240.0 * 0.25)
    snap(1, "fuel_pumping", eye_dist=95.0, look=site(0).get_fuel_nozzle_location() + V(0, 0, 35))


def c_overflow():
    p = prog(0)
    T.check("fuel: held past FuelMax the tank spilled and reset", p["overflow"] == 1 and p["fuel"] < 0.2 and not p["pumping"], str(p))


def c_nozzle_miss():
    p = prog(0)
    T.check("fuel: a press aimed away from the filler neck pumps nothing", not p["pumping"] and p["miss"] >= 1 and p["fuel"] < 0.2, str(p))


def c_slipped():
    p = prog(0)
    T.check("fuel: turning right away from the tank while pumping pulls the hose out (fuel kept %.2f)" % p["fuel"],
            not p["pumping"] and 0.05 <= p["fuel"] <= 0.4, str(p))


def s_fill_to_band():
    # hold just long enough to end in the middle of the green band from what is in the tank now
    st = site(0)
    mid = (st.get_editor_property("fuel_min") + st.get_editor_property("fuel_max")) * 0.5
    hold = max(0.3, (mid - prog(0)["fuel"]) / st.get_editor_property("fuel_per_second"))
    T.log("fuel %.2f, holding %.2f s to reach %.3f" % (prog(0)["fuel"], hold, mid))
    press()
    client_input("Release", hold)


def c_fuel_done():
    T.check("fuel: released in the green band, the fuel tanks are fitted (stage %d)" % stage(), stage() == 3)
    T.check("client: sees stage 3", stage(1) == 3)
    snap(1, "rig_after_fuel")


def s_idle_setup():
    # the next part ready, a short idle limit: a worker who does nothing loses the rig
    site(0).set_editor_property("rig_idle_timeout", 1.5)
    give_part(str(site(0).get_next_part_id()))
    interact(client_ctrl())


def c_idle_ended():
    T.check("server: a worker idle past RigIdleTimeout is sent away from the rig (session over, rig free)",
            not server_session() and site(0).get_editor_property("current_stage") == members()[3])


def fuel_steps():
    st = [(0.3, guard(s_to_stage2)), (0.5, guard(s_begin)), ("until", 3.0, cond(server_session), "second session"), (0.3, guard(c_session2))]
    for i in range(4):
        st += [(0.5, lambda: None)] + tap(lambda i=i: bolt(i))
    st += [(0.5, expect("fuel tanks: 4 bolts, on to the fuel", step=1))]
    # overflow
    st += [(0.0, guard(aim_fn(nozzle))), (0.1, guard(press)), (2.0, guard(c_pumping)), (2.3, guard(release)), (0.5, guard(c_overflow))]
    # aimed away
    st += [(0.0, guard(aim_fn(aim_away))), (0.1, guard(press)), (0.8, guard(release)), (0.3, guard(c_nozzle_miss))]
    # the hose slips out when the player looks away while pumping
    st += [(0.0, guard(aim_fn(nozzle))), (0.1, guard(press)), (0.6, guard(aim_fn(aim_away))), (0.4, guard(c_slipped)), (0.0, guard(release))]
    # into the band from what is left in the tank
    st += [(0.3, guard(aim_fn(nozzle))), (0.1, guard(s_fill_to_band)), (4.5, guard(c_fuel_done))]
    # 5) idle at the rig
    st += [(0.5, guard(s_idle_setup)), ("until", 3.0, cond(server_session), "idle session"),
           (0.0, guard(lambda: T.check("server: [E] with the next part ready started a session (idle test)", server_session()))),
            ("until", 4.0, cond(lambda: not server_session()), "idle session ended"), (0.2, guard(c_idle_ended))]
    return st


steps = [(3.0, guard(s_setup)), (1.0, guard(s_begin)),
         ("until", 3.0, cond(client_session), "session on the client"), (0.4, guard(c_begin)), (0.6, guard(c_busy))]
steps += bolt_steps()
steps += weld_steps()
steps += [(0.0, lambda: None)]
WELD_AT = len(steps)


def expand_sweep():
    # the sweep starts from the bead the overheat left; built when it is known
    seq = S["sweep"]()
    T.ST["steps"][T.ST["i"]:T.ST["i"]] = seq


steps += [(0.0, guard(expand_sweep)), (0.8, guard(c_frame_done)), ("until", 3.0, cond(lambda: not client_session()), "frame session ended"),
          (0.2, guard(c_frame_client_end))]
steps += fuel_steps()
T.run("g15_rocket_tactile", steps)

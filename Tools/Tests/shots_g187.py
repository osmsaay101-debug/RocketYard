# G-187 - pictures of the dorm yard and of every ship out of the real game (own window, host alone), and what a frame costs there.
#   The camera stands at eye height at the places one walks to: the yard's corners and paths, the ways of SourceArt/Art/Ships/G50/*.json.
#   G187="<name>[;day][;night][;ships][;guard][;time][;only=a,b]"  bash Tools/Tests/run_shots_g187.sh       -> Saved/PieTests/g187_<name>/*.png, results.txt
import json, math, os, shutil, sys, glob, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
WORDS = os.environ.get("G187", "now;day;night;ships;guard").split(";")
OPT = dict(w.split("=", 1) for w in WORDS if "=" in w)
OUT = os.path.join(ROOT, "Saved", "PieTests", "g187_" + WORDS[0])
RAW = os.path.join(ROOT, "Saved", "Screenshots", "WindowsEditor")
shutil.rmtree(OUT, True)
shutil.rmtree(RAW, True)
os.makedirs(OUT)
V, G, L = unreal.Vector, unreal.GameplayStatics, unreal.RYTestLibrary
YARD = {                                                                  # eye, what it looks at
    "door": ((12690, -16250, 610), (12500, -14300, 560)), "gate": ((13350, -15650, 610), (11300, -16100, 560)),
    "court": ((11700, -15700, 610), (13100, -14300, 560)), "mid": ((11250, -15800, 610), (9200, -17000, 540)),
    "pitch_s": ((10700, -15200, 610), (9300, -18400, 500)), "pitch_n": ((9000, -18300, 610), (10700, -15200, 560)),
    "gym": ((11150, -16900, 610), (12000, -17800, 500)), "west": ((10200, -14850, 610), (8800, -14450, 540)),
    "canteen": ((12000, -15300, 610), (10700, -14400, 560)), "side_w": ((11850, -16500, 610), (11850, -18500, 540)),
    "back": ((11950, -18470, 610), (13500, -18480, 560)), "side_e": ((13420, -18400, 610), (13420, -16400, 560)),
    "corner_ne": ((12100, -15900, 610), (13500, -14200, 540)), "corridor": ((12690, -16500, 610), (12690, -18300, 580)),
    "above": ((13900, -13600, 1900), (11000, -16700, 440)), "above_w": ((8300, -18900, 2000), (11200, -16000, 440)),
}
TIMED = ("door", "mid", "pitch_n", "canteen", "above")
HULL = {"SM_Boat_Rich": "Mafia", "SM_Boat_Weed": "Stoner", "SM_Boat_Antique": "Drunkard", "SM_Boat_StripClub_Hull": "Club",
        "SM_Boat_BlackMarket": "BlackMarket", "SM_Boat_Casino": "Casino", "SM_Boat_GuardShip": "GuardShip"}
S = {"t": 0.0, "todo": [], "names": [], "samples": None, "cam": None}


def log(m):
    unreal.log_warning("VV " + m)
    open(os.path.join(OUT, "results.txt"), "a", encoding="utf-8").write(m + "\n")


def world():
    for w in unreal.ObjectIterator(unreal.World):
        if w.get_name() != "Default__World" and G.get_player_controller(w, 0):
            return w


def pc():
    return G.get_player_controller(world(), 0)


def cmd(c):
    unreal.SystemLibrary.execute_console_command(world(), c)


def setup():
    for c in ("t.MaxFPS 0", "r.VSync 0", "DisableAllScreenMessages"):
        cmd(c)
    p = pc().get_controlled_pawn()
    p.admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    pc().set_ignore_look_input(True)
    pc().set_ignore_move_input(True)
    G.get_game_mode(world()).set_editor_property("phase_timer_frozen", True)
    S["cam"] = L.spawn_actor_for_test(p, unreal.CameraActor, V(12000, -15400, 700), unreal.Rotator())
    c = S["cam"].camera_component
    c.set_editor_property("constrain_aspect_ratio", False)
    c.set_field_of_view(90)
    pc().set_view_target_with_blend(S["cam"])
    unreal.WidgetLayoutLibrary.remove_all_widgets(world())


def preset(name):
    for a in G.get_all_actors_of_class(world(), unreal.IslandAtmosphereController):
        a.set_editor_property("preview_preset", getattr(unreal.IslandAtmospherePreset, name))
        a.set_editor_property("transition_speed", 5.0)


def eye(at, to, fov=90):
    S["cam"].set_actor_location_and_rotation(at, unreal.MathLibrary.find_look_at_rotation(at, to), False, True)
    S["cam"].camera_component.set_field_of_view(fov)


def shot(name):
    S["names"].append(name)
    cmd("shot")


def begin():
    S["samples"] = []


def end(name):
    s, S["samples"] = S["samples"], None
    fr = sorted(x[0] for x in s)
    log("time %-18s %d frames, middle %.2f ms, p95 %.2f, GPU %.2f" % (name, len(s), fr[len(fr) // 2], fr[int(len(fr) * 0.95)], sorted(x[1] for x in s)[len(s) // 2]))


def add(wait, fn, *a):
    S["todo"].append((wait, fn, a))


def view(name, at, to, timed=False):
    if "only" in OPT and not any(o in name for o in OPT["only"].split(",")):
        return
    add(0.1, eye, V(*at), V(*to))
    add(1.6, shot, name)
    if timed and "time" in WORDS:
        add(0.5, begin)
        add(3.0, end, name)
    add(0.3, lambda: None)


# -- ships
def ships():
    out = {}
    for cls in (unreal.PirateBoatBase, unreal.BlackMarketShipBase, unreal.CasinoShipBase, unreal.GuardShipBase):
        for o in G.get_all_actors_of_class(world(), cls):
            lead = o.voyage.get_lead_boat_actor()
            if lead and lead.static_mesh_component.static_mesh.get_name() in HULL:
                out[HULL[lead.static_mesh_component.static_mesh.get_name()]] = o
    return out


def call(names):
    al = ships()
    for i, n in enumerate(names):
        al[n].voyage.set_editor_property("arrive_seconds", 1.0)
        al[n].voyage.set_berth(i)
    L.call_boats_for_test(G.get_game_mode(world()), [{"Club": "Dancer"}.get(n, n) for n in names])


def floor(p, z):
    hit = unreal.SystemLibrary.line_trace_single(world(), V(p.x, p.y, z + 95), V(p.x, p.y, z - 160), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit and hit.to_tuple()[0] else z


def aboard(n):
    """the ways drawn for berth 0, from the first point on the deck; a picture at every place 2.5 m from the others, both ways"""
    d = json.load(open(os.path.join(ROOT, "SourceArt", "Art", "Ships", "G50", n + ".json"), encoding="utf-8"))
    t = ships()[n].voyage.get_lead_boat_actor().get_actor_transform()
    flat = unreal.Transform(t.translation, t.rotation.rotator(), V(1, 1, 1))
    seen, k = [], 0
    lead = ships()[n].voyage.get_lead_boat_actor().get_actor_location()
    out = lambda a: view("%s_out%d" % (n, a), tuple((flat.transform_location(V((-700, 700)[a], 1500 if n != "GuardShip" else 1700, 620))).to_tuple()), (lead.x, lead.y, lead.z + 250))
    for w, q in d["walks"].items():
        if q["must_fail"] or w.startswith(("slot_", "blackjack_", "roulette_")):
            continue
        pts, z, way = [V(x, y, 0) for x, y in q["pts"]], None, []
        for a, b in zip(pts, pts[1:]):
            m = max(1, int((b - a).length() / 20))
            for i in range(m):
                p = flat.transform_location(a + (b - a) * (i / m))
                z = floor(p, 155.0 if z is None else z)
                way.append(V(p.x, p.y, z))
        p = flat.transform_location(pts[-1])
        way.append(V(p.x, p.y, floor(p, z)))
        for i in range(len(way) - 1, 15, -1):                               # the end of the way first
            at = way[i] + V(0, 0, 160)
            if any((at - s).length() < 330 for s in seen):
                continue
            seen.append(at)
            back = way[max(0, i - 14)] + V(0, 0, 115)
            ahead = at + (at - back)
            view("%s_%s_%02d_back" % (n, w, k), at.to_tuple(), back.to_tuple())
            view("%s_%s_%02d_on" % (n, w, k), at.to_tuple(), (ahead.x, ahead.y, at.z - 45))
            k += 1
    out(0)
    out(1)
    log("%s: %d places" % (n, k))


def night():
    gm = G.get_game_mode(world())
    gm.advance_phase()
    gm.advance_phase()


def yard(tag):
    for n, (a, b) in YARD.items():
        view("%s_%s" % (tag, n), a, b, n in TIMED)


def then(fn, *a):
    """steps that are only known once the ship is there go before what is still to come"""
    rest, S["todo"] = S["todo"], []
    fn(*a)
    S["todo"] += rest


def done():
    unreal.unregister_slate_post_tick_callback(S["handle"])
    files = sorted(glob.glob(RAW + "/*.png"))
    log("%d pictures of %d" % (len(files), len(S["names"])))
    for f, n in zip(files, S["names"]):
        shutil.move(f, os.path.join(OUT, n + ".png"))
    unreal.SystemLibrary.quit_game(world(), None, unreal.QuitPreference.QUIT, False)


add(12.0, setup)
add(4.0, lambda: None)
if "day" in WORDS:
    add(0.0, preset, "DAY_MORNING")
    add(4.0, lambda: then(lambda: [view("morning_" + n, *YARD[n]) for n in ("door", "pitch_s", "canteen", "side_e")]))
    add(0.0, preset, "DAY_NOON")
    add(4.0, lambda: then(yard, "noon"))
if "guard" in WORDS:
    add(6.0, lambda: then(aboard, "GuardShip"))
    add(0.0, preset, "AUTO_RUNTIME")
if "night" in WORDS or "ships" in WORDS:
    add(0.0, preset, "AUTO_RUNTIME")
    add(0.0, night)
    add(14.0, lambda: None)
if "night" in WORDS:
    add(0.0, lambda: then(yard, "night"))
if "ships" in WORDS:
    for pair in (("Mafia",), ("Drunkard",), ("Stoner",), ("Club",), ("BlackMarket",), ("Casino",)):
        if "ship" in OPT and pair[0] not in OPT["ship"].split(","):
            continue
        add(0.0, L.call_boats_for_test, None, [])
        S["todo"][-1] = (0.0, lambda: L.call_boats_for_test(G.get_game_mode(world()), []), ())
        add(9.0, call, pair)
        add(9.0, lambda p=pair: then(lambda: [aboard(n) for n in p]))
add(2.0, done)


def tick(dt):
    if S["samples"] is not None:
        S["samples"].append((dt * 1000.0, L.get_unit_times_ms().w))
    S["t"] += dt
    S["way"] = S.get("way", 0.0) + dt
    if S["way"] > 6.0 and S["cam"]:                                          # does the yard's guard still get about?
        S["way"] = 0.0
        g = [a for a in G.get_all_actors_of_class(world(), unreal.AI_GuardPatrol) if a.get_actor_location().x > 8000]
        log("guard " + " ".join("%.0f,%.0f" % (a.get_actor_location().x, a.get_actor_location().y) for a in g))
    if S["todo"] and S["t"] >= S["todo"][0][0]:
        S["t"] = 0.0
        _, fn, a = S["todo"].pop(0)
        try:
            fn(*a)
        except Exception as e:
            log("ERROR %s: %s" % (getattr(fn, "__name__", "?"), e))


S["handle"] = unreal.register_slate_post_tick_callback(tick)

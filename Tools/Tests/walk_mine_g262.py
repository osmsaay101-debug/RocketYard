# G-261, G-262 - pictures of the mine's mouth and how bright the picture is on the way in and out, from the real game (no window, host alone).
#   The camera goes at a runner's pace along the middle of the way in, from the yard before the mouth to the wall of the last room, and back again.
#   G262="<name>[;old][;norock][;night][;mouth][;walk]"  bash Tools/Tests/run_walk_mine_g262.sh     -> Saved/PieTests/g262_<name>/*.png, walk.txt
#   old = without the mine's steady eye at the mouth and with the old beginning of the darkening; norock = without the rock over the mouth
import glob
import os
import shutil

import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
WORDS = os.environ.get("G262", "now;mouth;walk").split(";")
OUT = os.path.join(ROOT, "Saved", "PieTests", "g262_" + WORDS[0])
RAW = os.path.join(ROOT, "Saved", "Screenshots", "WindowsEditor")
shutil.rmtree(OUT, True)
shutil.rmtree(RAW, True)
os.makedirs(OUT)
V, G, L = unreal.Vector, unreal.GameplayStatics, unreal.RYTestLibrary
X, FROM, TO, PACE, EVERY = -1800.0, -900.0, 7800.0, 500.0, 100.0                       # cm, cm/s; a picture every so many cm
FLOOR = [(-900, 535), (484, 540), (2532, 260), (4900, 260), (5930, 120), (9000, 120)]
MOUTH = {"front_far": ((-1800, -2300, 650), (-1800, 300, 900)), "front": ((-1800, -1000, 700), (-1800, 300, 850)), "left": ((-2550, -1100, 700), (-1800, 350, 800)),
         "right": ((-1050, -1100, 700), (-1800, 350, 800)), "side_l": ((-2450, -600, 705), (-1700, 350, 850)), "side_r": ((-1150, -600, 705), (-1900, 350, 850)),
         "near": ((-1800, -330, 705), (-1800, 600, 950)), "above": ((-2700, -1500, 1500), (-1800, 400, 850)), "bank_l": ((-3300, -900, 1100), (-1800, 300, 950)),
         "bank_r": ((-300, -900, 1100), (-1800, 300, 950)), "back": ((-2500, 1500, 2050), (-1800, -300, 1000)), "out": ((-1800, 700, 660), (-1800, -900, 700))}
S = {"t": 0.0, "todo": [], "names": [], "cam": None, "y": None, "way": 1, "next": 0.0}


def log(m, name="results.txt"):
    unreal.log_warning("VV " + m)
    open(os.path.join(OUT, name), "a", encoding="utf-8").write(m + "\n")


def world():
    for w in unreal.ObjectIterator(unreal.World):
        if w.get_name() != "Default__World" and G.get_player_controller(w, 0):
            return w


def cmd(c):
    unreal.SystemLibrary.execute_console_command(world(), c)


def one(cls):
    return G.get_all_actors_of_class(world(), cls)[0]


def eyes(actor):
    return {c.get_name(): c for c in actor.get_components_by_class(unreal.PostProcessComponent)}


def setup():
    for c in ("t.MaxFPS 60", "r.VSync 0", "DisableAllScreenMessages"):
        cmd(c)
    pc = G.get_player_controller(world(), 0)
    p = pc.get_controlled_pawn()
    p.admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
    pc.set_ignore_look_input(True)
    pc.set_ignore_move_input(True)
    G.get_game_mode(world()).set_editor_property("phase_timer_frozen", True)
    S["cam"] = L.spawn_actor_for_test(p, unreal.CameraActor, V(X, FROM, 700), unreal.Rotator())
    S["cam"].camera_component.set_editor_property("constrain_aspect_ratio", False)
    S["cam"].camera_component.set_field_of_view(90)
    pc.set_view_target_with_blend(S["cam"])
    unreal.WidgetLayoutLibrary.remove_all_widgets(world())
    rocks = [a for a in G.get_all_actors_of_class(world(), unreal.StaticMeshActor)
             if a.static_mesh_component.static_mesh and a.static_mesh_component.static_mesh.get_name() == "SM_Nature_MineMouth"]
    log("the rock is on the map" if rocks else "the rock is NOT on the map")
    if "norock" in WORDS:
        for a in rocks:
            a.set_actor_hidden_in_game(True)
    cave = one(unreal.DailyCave)
    if abs(cave.get_actor_location().x - X) < 200:                                  # the elevator in the middle of the hall would stand before the eye
        for c in cave.get_components_by_class(unreal.StaticMeshComponent):
            c.set_visibility(False)
    portal = one(unreal.CaveEntrancePortalActor)
    log("eyes: %s %s, darkening %s" % (sorted(eyes(portal)), sorted(eyes(cave)), portal.get_editor_property("darken_range")))
    if "old" in WORDS:
        eyes(portal)["MineEye"].set_editor_property("enabled", False)
        portal.set_editor_property("darken_range", unreal.Vector2D(150, 1500))


def preset(name):
    a = one(unreal.IslandAtmosphereController)
    a.set_editor_property("preview_preset", getattr(unreal.IslandAtmospherePreset, name))
    a.set_editor_property("transition_speed", 5.0)


def eye(at, to):
    S["cam"].set_actor_location_and_rotation(V(*at), unreal.MathLibrary.find_look_at_rotation(V(*at), V(*to)), False, True)


def shot(name):
    S["names"].append(name)
    cmd("shot")


def height(y):
    for (a, p), (b, q) in zip(FLOOR, FLOOR[1:]):
        if y <= b:
            return p + (q - p) * (max(y, a) - a) / (b - a) + 160.0


def stand(y, way):
    eye((X, y, height(y)), (X, y + 100 * way, height(y)))


def start(way):
    S["way"], S["y"] = way, FROM if way > 0 else TO
    S["next"] = S["y"]
    stand(S["y"], way)


def walk(dt):
    y, way = S["y"] + S["way"] * PACE * min(dt, 0.05), S["way"]
    S["y"] = y
    stand(y, way)
    if (y - S["next"]) * way >= 0:
        S["next"] += EVERY * way
        n = "%s_%04d" % ("in" if way > 0 else "out", len(S["names"]))
        portal, cave = one(unreal.CaveEntrancePortalActor), one(unreal.DailyCave)
        e = eyes(portal)
        log("%s|%.0f|%.3f|%.3f|%.3f" % (n, y, portal.get_cave_air(V(X, y, height(y))), eyes(cave)["SteadyEye"].blend_weight,
                                        e["MineEye"].blend_weight if e["MineEye"].enabled else 0.0), "walk.txt")
        shot(n)
    if (TO - y if way > 0 else y - FROM) <= 0:
        S["y"] = None


def done():
    unreal.unregister_slate_post_tick_callback(S["handle"])
    files = sorted(glob.glob(RAW + "/*.png"))
    log("%d pictures of %d" % (len(files), len(S["names"])))
    for f, n in zip(files, S["names"]):
        shutil.move(f, os.path.join(OUT, n + ".png"))
    unreal.SystemLibrary.quit_game(world(), None, unreal.QuitPreference.QUIT, False)


def places():
    """the cave's part of the air where the walk does not come: down the elevator, across the hall, out to the silo, on the mountain over the mouth"""
    portal, cage = one(unreal.CaveEntrancePortalActor), one(unreal.DailyCave).get_actor_location()
    air = lambda x, y, z: portal.get_cave_air(V(x, y, z))
    log("elevator, 420 .. -480 cm: " + " ".join("%.2f" % air(cage.x, cage.y, z) for z in range(420, -481, -100)))
    log("hall, x -2700 .. -900: " + " ".join("%.2f" % air(x, 3700, 420) for x in range(-2700, -899, 200)))
    log("to the silo, y 7800 .. 9400: " + " ".join("%.2f" % air(X, y, 280) for y in range(7800, 9401, 200)))
    log("on the rock over the mouth, y -200 .. 1400: " + " ".join("%.2f" % air(X, y, 1500 + y * 0.3) for y in range(-200, 1401, 400)))


def add(wait, fn, *a):
    S["todo"].append((wait, fn, a))


add(12.0, setup)
add(1.0, preset, "NIGHT_MOON" if "night" in WORDS else "DAY_NOON")
add(6.0, places)
if "mouth" in WORDS:
    for k, (at, to) in MOUTH.items():
        add(0.1, eye, at, to)
        add(3.0, shot, k)
        add(0.4, lambda: None)
if "walk" in WORDS:
    for w in (1, -1):
        add(0.1, stand, FROM if w > 0 else TO, w)
        add(5.0, start, w)
        add(0.5, lambda: None)
add(2.0, done)


def tick(dt):
    if S["y"] is not None:
        return walk(dt)
    S["t"] += dt
    if S["todo"] and S["t"] >= S["todo"][0][0]:
        S["t"] = 0.0
        _, fn, a = S["todo"].pop(0)
        try:
            fn(*a)
        except Exception as e:
            log("ERROR %s: %s" % (getattr(fn, "__name__", "?"), e))


S["handle"] = unreal.register_slate_post_tick_callback(tick)

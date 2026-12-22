"""G-50: pictures, drawing time and walk check of the ships at their berth, without opening the game. Nothing is saved.

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> [out=<folder>] [ships=Mafia,Club] [time=1] [walk=1] [dump=1] [night=1] [pics=all]"

Timed views (same cameras before and after the new models): pier, sea, deck of every ship.
More views come from SourceArt/Art/Ships/G50/<Ship>.json: the first walk's end (the customer's eyes on the trader) and "shots" {name: [eye, target, fov]} in the frame, cm.
"""
import json
import math
import os
import sys
import time

import unreal

sys.path.insert(0, os.path.join(unreal.SystemLibrary.get_project_directory(), "Tools", "UE5"))
import import_ship_interiors_g09 as old  # noqa: E402

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
KEY = {"Mafia": "Rich", "Stoner": "Weed", "Drunkard": "Antique", "BlackMarket": "BlackMarket", "Casino": "Casino", "Club": "StripClub", "GuardShip": None}
EXTRA = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ships_g50.json"), encoding="utf8"))   # next to this script: old models are timed in another checkout
SHIFT, LAMP = EXTRA.get("mooring_shift", {}), EXTRA["lamp_scale"]
SRC = old.ROOT + "SourceArt/Art/Ships/G50/"
V, R = unreal.Vector, unreal.Rotator


def log(m):
    unreal.log_warning("VV [G50] " + m)


unreal.EditorLoadingAndSavingUtils.load_map(old.MAP)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = old.actors()
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
L = old.by_label()
if "dump" in opt:
    hulls = {}
    for a in actors.get_all_level_actors():
        m = a.get_component_by_class(unreal.StaticMeshComponent)
        n = m.static_mesh.get_name() if m and m.static_mesh else ""
        if n.startswith("SM_Boat_"):
            hulls[a.get_actor_label()] = a
    spots = [(k, a.get_actor_location(), a.get_actor_bounds(False)[1]) for k, a in hulls.items()]
    for a in actors.get_all_level_actors():
        l = a.get_actor_location()
        near = [k for k, p, e in spots if abs(l.x - p.x) < e.x + 700 and abs(l.y - p.y) < e.y + 700]
        if not near:
            continue
        m = a.get_component_by_class(unreal.MeshComponent)
        mesh = (m.static_mesh if isinstance(m, unreal.StaticMeshComponent) else m.get_editor_property("skeletal_mesh_asset") if isinstance(m, unreal.SkeletalMeshComponent) else None) if m else None
        o, e = a.get_actor_bounds(False)
        r, s = a.get_actor_rotation(), a.get_actor_scale3d()
        log("DD %s | %s | %s | at %.0f %.0f %.0f | rot %.1f %.1f %.1f | scale %.2f %.2f %.2f | mid %.0f %.0f %.0f ext %.0f %.0f %.0f | %s | tags %s | near %s | over %s" % (
            a.get_actor_label(), a.get_class().get_name(), mesh.get_path_name() if mesh else "-", l.x, l.y, l.z, r.roll, r.pitch, r.yaw, s.x, s.y, s.z,
            o.x, o.y, o.z, e.x, e.y, e.z, m.get_collision_profile_name() if m else "", [str(t) for t in a.tags], near,
            [i for i, q in enumerate(m.get_editor_property("override_materials")) if q] if m else ""))

cap = actors.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
RL = unreal.RenderingLibrary
big = RL.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = big
if "night" in opt:
    for a in actors.get_all_level_actors():
        if isinstance(a, unreal.DirectionalLight):
            a.light_component.set_intensity(0.12)
        if isinstance(a, unreal.SkyLight):
            a.light_component.set_intensity(0.25)


def shoot(name, eye, at, fov, timed):
    cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, at), False, False)
    c.fov_angle = fov
    for _ in range(12):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    best = 0.0
    if timed:
        runs = []
        for _ in range(3):
            RL.read_render_target_pixel(world, big, 0, 0)
            t = time.perf_counter()
            for _ in range(15):
                c.capture_scene()
            RL.read_render_target_pixel(world, big, 0, 0)
            runs.append((time.perf_counter() - t) / 15 * 1000)
        best = min(runs)
    if "out" in opt:
        for _ in range(10):
            c.capture_scene()
        RL.export_render_target(world, big, opt["out"], name + ".png")
    return best


def pose(mesh, clip, where):
    """A body in the middle of its idle: the commandlet has no running animation."""
    a = actors.spawn_actor_from_class(unreal.SkeletalMeshActor, where.translation, where.rotation.rotator())
    k = a.skeletal_mesh_component
    k.set_skinned_asset_and_update(mesh)
    if clip:
        k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        k.set_update_animation_in_editor(True)
        k.override_animation_data(clip, True, False, clip.get_play_length() * 0.4, 1.0)
        k.set_skinned_asset_and_update(None)          # setting the mesh again poses the bones: nothing ticks here
        k.set_skinned_asset_and_update(mesh)
    return a


def walk(pts, r=34.0, half=88.0, step=45.0):
    """The character's capsule along pts, 5 cm at a time: up a step of 45 at most, a floor is what the engine calls walkable (impact normal)."""
    def sweep(a, b):
        h = unreal.SystemLibrary.capsule_trace_single_by_profile(world, a, b, r, half, "Pawn", False, [], unreal.DrawDebugTrace.NONE, True)
        t = h.to_tuple() if h else None
        return t if t and t[0] else None
    z, last, rows, floor = 155.0 + half + 2, None, [], 155.0
    x = y = 0
    for p, q in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 5))
        for i in range(n + 1):
            x, y = p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n
            up = 0.0
            if last:
                for up in (0.0, 8.0, 20.0, 32.0, step):
                    h = sweep(V(last[0], last[1], z + up), V(x, y, z + up))
                    if not h:
                        break
                else:
                    who = [v for v in h if isinstance(v, unreal.Actor)]
                    m = who[0].get_component_by_class(unreal.StaticMeshComponent) if who else None
                    return False, rows, "stopped at %.0f %.0f feet %.0f by %s at height %.0f" % (x, y, z - half, m.static_mesh.get_name() if m and m.static_mesh else who, h[5].z)
            h = sweep(V(x, y, z + up), V(x, y, z - 400))
            if not h:
                return False, rows, "no floor at %.0f %.0f (feet %.0f)" % (x, y, z - half - 2)
            if h[5].z > floor + step:
                return False, rows, "too high: %.0f over %.0f at %.0f %.0f" % (h[5].z, floor, x, y)
            if h[7].z > 0.71:
                floor = h[5].z
            if last and z - h[4].z > 62:
                return False, rows, "fell %.0f cm at %.0f %.0f" % (z - h[4].z, x, y)
            z, last = h[4].z + 2, (x, y)
            if not rows or math.hypot(x - rows[-1][0], y - rows[-1][1]) > 40:
                rows.append((round(x), round(y), round(z - half - 2)))
    return True, rows, "arrived at %.0f %.0f, feet %.0f" % (x, y, z - half - 2)


def berth_route(ship, pts, berth, must_fail):
    """The route's first part leads in from the pier. At the other berth the pier is on the other side, the rooms stay where they are."""
    if ship in ("Casino", "Club", "GuardShip") or berth == 0:
        return pts
    if must_fail:
        return [] if ship == "BlackMarket" else [(x, -y) for x, y in pts]
    if ship == "BlackMarket":
        return [(390, -690), (390, -250)] + [p for p in pts if p[1] < 100][1 if pts[2][1] == -220 else 0:]
    k = max(i for i, p in enumerate(pts) if i < 3 and p[1] >= 200)
    return [(x, -y) for x, y in pts[:k + 1]] + pts[k + 1:]


def moor_guard(new_model):
    """The guard ship lies free in the water: the map's actor, moved as the game does it, and its ladder."""
    a = L["GuardShip"]
    t = a.get_actor_transform()
    flat = unreal.Transform(t.translation, t.rotation.rotator(), V(1, 1, 1))
    T = unreal.Transform(flat.transform_location(V(*SHIFT.get("GuardShip", (0, 0, 0)))), t.rotation.rotator(), t.scale3d)
    a.set_actor_transform(T, False, True)
    for q in ("NightGuide_GuardShip_2", "NightGuide_GuardShip_3"):
        if new_model and q in L:
            L[q].set_actor_location(V(0, 0, -9000), False, True)
    return T, [old.spawn(old.DEST + "/SM_Ship_Guard_Boarding", T)] if new_model else []


total, count = 0.0, 0
for ship in opt.get("ships", ",".join(k for k in KEY if KEY[k])).split(","):
    guard = ship == "GuardShip"
    d = {"berths": [0], "boarding_x_frame": -5} if guard else old.NUM["ships"][KEY[ship]]
    f = SRC + ship + ".json"
    new_model = "old" not in opt and os.path.exists(f)
    j = json.load(open(f, encoding="utf8")) if new_model else {}
    for berth in (d["berths"] if "walk" in opt else d["berths"][:1]):
        if guard:
            T, made = moor_guard(new_model)
        else:
            made = old.moor(KEY[ship], berth, L)
            T = old.berth_pose(KEY[ship], berth)
        flat = unreal.Transform(T.translation, T.rotation.rotator(), V(1, 1, 1))
        P = lambda p: flat.transform_location(V(*p))
        if new_model:
            for a in list(made):
                if "Counter" in a.static_mesh_component.static_mesh.get_name():
                    made.remove(a)
                    actors.destroy_actor(a)
            for m in j["culls"]:
                if m.startswith("SM_Ship_") and not m.endswith(("_Boarding", "_BoardingLeft", "_NightKit")):
                    made.append(old.spawn(old.DEST + "/" + m, T))
            for q in j["lights"]:
                a = actors.spawn_actor_from_class(unreal.PointLight, P(q["at"]))
                k = a.get_component_by_class(unreal.PointLightComponent)
                k.set_mobility(unreal.ComponentMobility.MOVABLE)
                k.set_editor_properties(dict(intensity_units=unreal.LightUnits.LUMENS, intensity=float(q["lumens"]) * LAMP.get(ship, LAMP["default"]), attenuation_radius=float(q["radius"]), cast_shadows=False))
                k.set_light_color(unreal.LinearColor(*q["color"]))
                made.append(a)
            body, idle = ("/Game/Art/Characters/G50/" + n % ship for n in ("SK_Trader_%s", "Anim_Trader_%s_Idle"))
            if j.get("trader") and old.EAL.does_asset_exist(body):
                for t in [j["trader"]] + [j[q] for q in ("dealer0", "dealer1") if q in j]:
                    made.append(pose(unreal.load_asset(body), unreal.load_asset(idle), unreal.Transform(P(t["feet"]), R(0, 0, T.rotation.rotator().yaw + t["yaw"] - 90), V(1, 1, 1))))
            gone = tuple(EXTRA.get("hidden_riders", {}).get(ship, []))      # what the game hides on the new deck: the old lamps and barman
            for a in actors.get_all_level_actors() if gone and not guard else []:
                m = a.get_component_by_class(unreal.MeshComponent)
                mesh = (m.static_mesh if isinstance(m, unreal.StaticMeshComponent) else m.get_editor_property("skeletal_mesh_asset") if isinstance(m, unreal.SkeletalMeshComponent) else None) if m else None
                key = "Light" if isinstance(a, unreal.Light) else mesh.get_name() if mesh else ""
                if a not in made and key.startswith(gone) and a.get_actor_label().startswith("Dorm_Boat"):
                    a.set_actor_location(V(0, 0, -9000), False, True)
        s = 1 if berth == 0 else -1                    # +1: the pier is on the hull's +y
        if "walk" in opt:
            for name, w in j.get("walks", {}).items():
                way = berth_route(ship, w["pts"], berth, w["must_fail"])
                if not way:
                    continue
                pts = [P((x, y, 0)) for x, y in way]
                route = ([] if guard else [(pts[0].x, -14900)]) + [(p.x, p.y) for p in pts]
                ok, rows, text = walk(route)
                good = ok != w["must_fail"]
                log("%s berth %d %s: %s %s" % (ship, berth, name, "OK" if good else "*** WRONG", text))
                if not good:
                    p = flat.inverse_transform_location(V(rows[-1][0], rows[-1][1], 0)) if rows else V(0, 0, 0)
                    log("   in the frame %.0f %.0f; last steps %s" % (p.x, p.y, " ".join("%d" % r[2] for r in rows[-12:])))
        elif "time" in opt or "out" in opt:
            z = T.translation.z
            views = {"pier": (P((900, 1300 * s, 420)), P((-60, 0, 230)), 70, True), "sea": (P((-1300, -1500 * s, 560)), P((0, 0, 220)), 70, True),
                     "deck": (P((d["boarding_x_frame"], 60, 480)), P((-300, 0, 260)), 85, True)}
            for name, (eye, at, fov) in j.get("shots", {}).items():
                views[name] = (P(eye), P(at), fov, False)
            t = j.get("trader")
            if t:
                y = math.radians(t["yaw"])
                e = [t["feet"][0] + math.cos(y) * 215, t["feet"][1] + math.sin(y) * 215, t["feet"][2] + 162]
                views["trader"] = (P(e), P((t["feet"][0], t["feet"][1], t["feet"][2] + 125)), 80, False)
            for name, (eye, at, fov, timed) in views.items():
                ms = shoot("%s_%s" % (ship.lower(), name), eye, at, fov, timed and "time" in opt)
                if timed and "time" in opt:
                    total, count = total + ms, count + 1
                    log("%-12s %-6s %6.2f ms" % (ship, name, ms))
        if "tour" in opt:                              # what a visitor sees at the end of every route, looking back
            for name, w in j.get("walks", {}).items():
                pts = [P((x, y, 0)) for x, y in berth_route(ship, w["pts"], berth, w["must_fail"])]
                if w["must_fail"] or not pts:
                    continue
                ok, rows, text = walk(([] if guard else [(pts[0].x, -14900)]) + [(p.x, p.y) for p in pts])
                if len(rows) > 9:
                    e, q = rows[-1], rows[-9]
                    shoot("%s_tour_%s" % (ship.lower(), name), V(e[0], e[1], e[2] + 160), V(q[0], q[1], e[2] + 105), 90, False)
        for a in made:
            actors.destroy_actor(a)
if count:
    log("mean of %d views %6.2f ms" % (count, total / count))

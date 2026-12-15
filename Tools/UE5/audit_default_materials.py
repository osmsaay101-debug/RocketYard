"""Find meshes that show without a real material in Map_Island_Main (F1-15).

Run inside the editor (it quits itself):
  UnrealEditor.exe RocketYard.uproject -ExecCmds="py Tools/UE5/audit_default_materials.py" -RenderOffscreen -unattended -nosplash -nosound

What it does:
  1. Loads Map_Island_Main and scans every placed actor.
  2. Starts PIE, waits so runtime actors spawn, scans the PIE world too.
  3. Flags a static mesh component when it uses an engine mesh (/Engine/BasicShapes ...),
     has an empty material slot, or a material from /Engine/ (WorldGrid, DefaultMaterial, BasicShapeMaterial).
  4. Flags rock-like actors whose bottom floats more than FLOAT_CM above the highest ground under them.
  5. Takes a screenshot of each flagged actor and writes report.json + report.txt
     to Saved/MaterialAudit/<stamp>/.
Environment variable AUDIT_TAG (optional) is added to the folder name, e.g. "before" / "after".
"""
import json
import math
import os
import time
import traceback

import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
FLOAT_CM = 25.0
TRACE_VISIBILITY = getattr(unreal.TraceTypeQuery, "ECC_VISIBILITY", None) or unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
PIE_WAIT_S = 25.0
MAX_SHOTS = int(os.environ.get("AUDIT_MAX_SHOTS", "12"))
# Actors from the F1-15 list: always photographed in PIE, flagged or not.
WATCH_CLASSES = ("CaveCarvableWall", "CaveEmbeddedFindActor", "QuotaDropoffActor", "BridgeDetectorGate", "SmeltingFurnace", "RocketLaunchFXController", "AI_GuardPatrol", "VoxelMineGrid")
WATCH_WORDS = ("barrier", "bariyer", "weak", "detector", "smelt", "furnace", "quota")
# Fixed cameras on the F1-15 spots (eye, target), shot in noon light so before/after match.
SPOTS = [
    ("quota_wide", (2360, -14525, 900), (2960, -13925, 465)),
    ("quota_eye_150cm", (2760, -13925, 530), (2960, -13925, 470)),
    ("quota_eye_30cm", (2880, -13925, 530), (2960, -13925, 470)),
    ("quota_eye_side", (2960, -14105, 530), (2960, -13925, 470)),
    ("bridge_detector", (2900, -14700, 560), (3480, -14400, 500)),
    ("furnace_in_cave", (-1650, 4150, 520), (-1078, 4660, 450)),
    ("cave_hall", (-1800, 3100, 600), (-1800, 4300, 350)),
    ("cave_props", (-2465, 3050, 450), (-2465, 3435, 330)),
    ("dorm_stone_02", (14300, -14600, 420), (14743, -14094, 230)),
    ("dorm_stone_06", (15000, -17150, 420), (15410, -16693, 230)),
    ("dorm_barrier_north", (5200, -10500, 500), (6150, -9750, 100)),
    ("dorm_barrier_underbridge", (5300, -15000, 350), (6150, -14400, -100)),
]
LAUNCH_WAIT_S = 2.5
LAUNCH_SPOTS = [
    ("rocket_launch", (-1800, 5600, 1400), (-1800, 10000, 900)),
    ("rocket_launch_side", (1600, 10000, 1200), (-1800, 10000, 700)),
]
ROCK_WORDS = ("rock", "kaya", "boulder", "weakpoint", "weak_point", "stone")

TAG = os.environ.get("AUDIT_TAG", "")
STAMP = time.strftime("%Y%m%d_%H%M%S") + ("_" + TAG if TAG else "")
OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "MaterialAudit", STAMP).replace("\\", "/")
os.makedirs(OUT, exist_ok=True)

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
G = unreal.GameplayStatics
REPORT = {"stamp": STAMP, "editor": [], "pie": [], "floating": [], "errors": []}
LINES = []
ST = {"phase": "boot", "t": 0.0}


def log(msg):
    LINES.append(msg)
    unreal.log("AUDIT " + msg)


def path_of(obj):
    return obj.get_path_name() if obj else None


def bad_reasons(comp):
    reasons = []
    mesh = comp.static_mesh if hasattr(comp, "static_mesh") else None
    if mesh is None:
        return reasons
    mp = path_of(mesh)
    if mp.startswith("/Engine/"):
        reasons.append("engine mesh " + mp.split(".")[0])
    mats = list(comp.get_materials())
    if not mats:
        reasons.append("no material slots")
    for i, m in enumerate(mats):
        if m is None:
            reasons.append("slot %d empty" % i)
            continue
        p = path_of(m)
        base = m.get_base_material() if hasattr(m, "get_base_material") else None
        bp = path_of(base) or ""
        if p.startswith("/Engine/"):
            reasons.append("slot %d engine material %s" % (i, p.split(".")[-1]))
        elif bp.startswith("/Engine/"):
            reasons.append("slot %d based on engine %s" % (i, bp.split(".")[-1]))
    return reasons


def visible(comp):
    try:
        return comp.is_visible() and not comp.get_editor_property("hidden_in_game")
    except Exception:
        return True


def scan(world, actors, key):
    rows = []
    for a in actors:
        if a is None:
            continue
        comps = a.get_components_by_class(unreal.StaticMeshComponent)
        for c in comps:
            r = bad_reasons(c)
            if not r:
                continue
            if not visible(c):
                r = r + ["hidden at scan time"]
            o, ext = a.get_actor_bounds(False)
            rows.append({
                "actor": a.get_actor_label() if key == "editor" else a.get_name(),
                "class": a.get_class().get_name(),
                "component": c.get_name(),
                "mesh": path_of(c.static_mesh),
                "reasons": r,
                "loc": [round(o.x), round(o.y), round(o.z)],
                "extent": [round(ext.x), round(ext.y), round(ext.z)],
            })
    REPORT[key] = rows
    log("%s: %d flagged components" % (key, len(rows)))
    return rows


def floating(world, actors):
    out = []
    for a in actors:
        name = (a.get_actor_label() if hasattr(a, "get_actor_label") else a.get_name())
        low = (name + " " + a.get_class().get_name()).lower()
        if not any(wd in low for wd in ROCK_WORDS):
            continue
        o, ext = a.get_actor_bounds(False)
        if ext.z <= 1:
            continue
        bottom = o.z - ext.z
        # Ground under the centre and 4 points half-way to the edges; the highest one is where the
        # object would rest, so a stone on a slope that touches the ground on one side is not "floating".
        grounds = []
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            x, y = o.x + dx * ext.x * 0.5, o.y + dy * ext.y * 0.5
            hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, o.z + ext.z + 50.0), unreal.Vector(x, y, bottom - 5000.0),
                                                         TRACE_VISIBILITY, False, [a], unreal.DrawDebugTrace.NONE, True)
            h = hit.to_tuple() if hit else None
            if h and h[0]:
                grounds.append((h[4].z, h[9].get_name() if h[9] else None))
        if not grounds:
            out.append({"actor": name, "gap_cm": None, "loc": [round(o.x), round(o.y), round(bottom)]})
            continue
        gz, gname = max(grounds)
        gap = bottom - gz
        if gap > FLOAT_CM:
            out.append({"actor": name, "gap_cm": round(gap), "loc": [round(o.x), round(o.y), round(bottom)], "ground_actor": gname})
    REPORT["floating"] = out
    log("floating rock-like actors: %d" % len(out))
    return out


def spawn_capture():
    cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 5000))
    cap.set_actor_label("AUDIT_Capture")
    cap.tags = [unreal.Name("AuditCapture")]
    cc = cap.capture_component2d
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    if cap.root_component:
        cap.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)


def shot(world, loc, ext, name):
    caps = list(G.get_all_actors_with_tag(world, "AuditCapture"))
    if not caps:
        return
    c = caps[0]
    r = max(80.0, math.sqrt(ext[0] ** 2 + ext[1] ** 2 + ext[2] ** 2))
    t = unreal.Vector(*loc)
    e = unreal.Vector(loc[0] - r * 1.6, loc[1] - r * 1.6, loc[2] + r * 1.1)
    c.set_actor_location_and_rotation(e, unreal.MathLibrary.find_look_at_rotation(e, t), False, True)
    rt = unreal.RenderingLibrary.create_render_target2d(world, 960, 540, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc = c.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("fov_angle", 60.0)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    for _ in range(3):
        cc.capture_scene()
    unreal.RenderingLibrary.export_render_target(world, rt, OUT, name + ".png")


def safe(s):
    return "".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in s)[:60]


def shots(world, rows, prefix):
    seen = set()
    n = 0
    for row in rows:
        key = (row["actor"], row["mesh"])
        if key in seen:
            continue
        seen.add(key)
        if n >= MAX_SHOTS:
            break
        name = "%s_%02d_%s" % (prefix, n, safe(row["actor"]))
        shot(world, row["loc"], row["extent"], name)
        row["shot"] = name + ".png"
        n += 1


def watch(world, actors):
    rows = []
    for a in actors:
        cls = a.get_class().get_name()
        low = (a.get_name() + " " + cls).lower()
        if not (any(c in cls for c in WATCH_CLASSES) or any(wd in low for wd in WATCH_WORDS)):
            continue
        o, ext = a.get_actor_bounds(False)
        mats = []
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            if c.static_mesh is None:
                continue
            mats.append("%s:%s[%s]%s" % (c.get_name(), c.static_mesh.get_name(), ",".join((m.get_name() if m else "None") for m in c.get_materials()), "" if visible(c) else "(hidden)"))
        name = "watch_%02d_%s" % (len(rows), safe(a.get_name()))
        if len(rows) < MAX_SHOTS:
            shot(world, [o.x, o.y, o.z], [ext.x, ext.y, ext.z], name)
        rows.append({"actor": a.get_name(), "class": cls, "loc": [round(o.x), round(o.y), round(o.z)], "extent": [round(ext.x), round(ext.y), round(ext.z)], "meshes": mats, "shot": name + ".png"})
    REPORT["watch"] = rows
    log("watched actors: %d" % len(rows))


def spots(world, actors):
    # Hidden-until-used parts (rocket flame, guard taser) are shown just for the photo.
    for a in actors:
        cls = a.get_class().get_name()
        if cls.startswith("RocketLaunchFXController") or cls.startswith("AI_GuardPatrol"):
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                if c.get_name().startswith(("Flame", "Taser")):
                    c.set_visibility(True)
    for name, eye, target in SPOTS:
        shot_at(world, eye, target, "spot_" + name)
    guards = [a for a in actors if a.get_class().get_name().startswith("AI_GuardPatrol")]
    for i, g in enumerate(guards[:1]):
        comps = [c for c in g.get_components_by_class(unreal.StaticMeshComponent) if c.get_name().startswith("Taser")]
        if comps:
            o = comps[0].get_world_location()
            shot_at(world, (o.x - 45, o.y - 45, o.z + 12), (o.x, o.y, o.z), "spot_taser")
    walk_into_quota(world, actors)
    log("spot shots done")


def walk_into_quota(world, actors):
    """Push the local prisoner into the quota bin from 4 sides (sweep stops at the bin) and shoot from his camera."""
    pawn = G.get_player_pawn(world, 0)
    bins = [a for a in actors if a.get_class().get_name().startswith("QuotaDropoffActor")]
    if not pawn or not bins:
        log("walk-in test skipped (pawn %s, bins %d)" % (bool(pawn), len(bins)))
        return
    o, e = bins[0].get_actor_bounds(False)
    cam = pawn.get_component_by_class(unreal.CameraComponent)
    z = pawn.get_actor_location().z
    for name, dx, dy in (("px", -1, 0), ("nx", 1, 0), ("py", 0, -1), ("ny", 0, 1)):
        start = unreal.Vector(o.x + dx * 320.0, o.y + dy * 320.0, max(z, o.z - e.z + 95.0))
        pawn.set_actor_location(start, False, True)
        pawn.set_actor_location(unreal.Vector(o.x, o.y, start.z), True, True)
        stop = pawn.get_actor_location()
        dist = math.hypot(stop.x - o.x, stop.y - o.y)
        if cam:
            eye = cam.get_world_location()
            target = unreal.Vector(o.x, o.y, eye.z - 20.0)
        else:
            eye = unreal.Vector(stop.x, stop.y, stop.z + 65.0)
            target = unreal.Vector(o.x, o.y, eye.z - 20.0)
        shot_at(world, (eye.x, eye.y, eye.z), (target.x, target.y, target.z), "spot_quota_walkin_" + name, hide=[pawn])
        REPORT.setdefault("walkin", []).append({"side": name, "stop_dist_cm": round(dist), "eye": [round(eye.x), round(eye.y), round(eye.z)]})
        log("walk-in %s: stopped %.0f cm from bin centre" % (name, dist))


def shot_at(world, eye, target, name, hide=None):
    caps = list(G.get_all_actors_with_tag(world, "AuditCapture"))
    if not caps:
        return
    c = caps[0]
    e = unreal.Vector(*eye)
    t = unreal.Vector(*target)
    c.set_actor_location_and_rotation(e, unreal.MathLibrary.find_look_at_rotation(e, t), False, True)
    rt = unreal.RenderingLibrary.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc = c.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("fov_angle", 90.0 if hide else 70.0)
    cc.set_editor_property("hidden_actors", list(hide or []))
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    for _ in range(3):
        cc.capture_scene()
    unreal.RenderingLibrary.export_render_target(world, rt, OUT, name + ".png")
    cc.set_editor_property("hidden_actors", [])


def finish():
    with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as f:
        json.dump(REPORT, f, indent=1)
    lines = []
    for key in ("editor", "pie"):
        lines.append("== %s (%d)" % (key, len(REPORT[key])))
        for r in REPORT[key]:
            lines.append("%-40s %-28s %-24s %s @ %s" % (r["actor"], r["class"], r["component"], "; ".join(r["reasons"]), r["loc"]))
    lines.append("== watch (%d)" % len(REPORT.get("watch", [])))
    for r in REPORT.get("watch", []):
        lines.append("%-34s %-26s @ %s ext %s | %s" % (r["actor"], r["class"], r["loc"], r["extent"], " ; ".join(r["meshes"])))
    lines.append("== floating (%d)" % len(REPORT["floating"]))
    for r in REPORT["floating"]:
        lines.append("%-40s gap %s cm @ %s" % (r["actor"], r["gap_cm"], r["loc"]))
    lines.append("== errors (%d)" % len(REPORT["errors"]))
    lines.extend(REPORT["errors"])
    with open(os.path.join(OUT, "report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines + ["", "log:"] + LINES))
    unreal.log("AUDIT done -> " + OUT)


def quit_editor():
    unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")


def tick(dt):
    global HANDLE
    try:
        ST["t"] += dt
        if ST["phase"] == "boot" and ST["t"] > 6.0:
            les.editor_request_begin_play()
            ST["phase"], ST["t"] = "pie", 0.0
        elif ST["phase"] == "pie" and ST["t"] > PIE_WAIT_S - 8.0 and not ST.get("noon"):
            ST["noon"] = True
            ws = list(unreal.EditorLevelLibrary.get_pie_worlds(False))
            for w in ws:
                for a in G.get_all_actors_of_class(w, unreal.Actor):
                    if a.get_class().get_name().startswith("IslandAtmosphereController"):
                        a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
                        log("noon preset on " + a.get_name())
        elif ST["phase"] == "pie" and ST["t"] > PIE_WAIT_S:
            ws = list(unreal.EditorLevelLibrary.get_pie_worlds(False))
            if not ws:
                REPORT["errors"].append("PIE did not start")
            else:
                w = ws[0]
                acts = list(G.get_all_actors_of_class(w, unreal.Actor))
                rows = scan(w, acts, "pie")
                fl = floating(w, acts)
                shots(w, rows, "pie")
                watch(w, acts)
                spots(w, acts)
                for i, r in enumerate(fl):
                    shot(w, r["loc"], [150, 150, 150], "float_%02d_%s" % (i, safe(r["actor"])))
                for a in acts:
                    if a.get_class().get_name().startswith("RocketLaunchFXController"):
                        a.trigger_rocket_launch()
                        log("rocket launch triggered for the photo")
                ST["world"] = w
            ST["phase"], ST["t"] = "launch", 0.0
        elif ST["phase"] == "launch" and ST["t"] > LAUNCH_WAIT_S:
            w = ST.get("world")
            if w:
                for name, eye, target in LAUNCH_SPOTS:
                    shot_at(w, eye, target, "spot_" + name)
            ST["phase"] = "done"
        elif ST["phase"] == "done":
            ST["phase"] = "quit"
            finish()
            unreal.unregister_slate_post_tick_callback(HANDLE)
            quit_editor()
    except Exception:
        REPORT["errors"].append(traceback.format_exc().replace("\n", " | ")[-500:])
        ST["phase"] = "done"


HANDLE = None
try:
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    world = unreal.EditorLevelLibrary.get_editor_world()
    scan(world, list(eas.get_all_level_actors()), "editor")
    spawn_capture()
    HANDLE = unreal.register_slate_post_tick_callback(tick)
except Exception:
    REPORT["errors"].append("setup: " + traceback.format_exc().replace("\n", " | ")[-500:])
    finish()
    quit_editor()

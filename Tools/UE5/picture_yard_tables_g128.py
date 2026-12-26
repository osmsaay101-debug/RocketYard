"""G-128: the card table and the okey table where the game puts them (in the yard), without opening the game. Nothing is saved.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering
      -script="Tools/UE5/picture_yard_tables_g128.py out=<folder> [day=1] [fit=1] [time=1] [only=okey,cards,yard,close]"

Pictures: from a stool as the player sees it (the view that stands still), both tables from the yard and what stands on them from near.
fit: for every stool of both tables, is the seat free and where does ASeatedGameTable::StandUp put a player who gets up.
time: views of the yard and from a stool, with and without the tables.
view=x,z,pitch,fov: tries another view from the stools.
"""
import sys
import time

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT = opt.get("out", unreal.SystemLibrary.get_project_directory() + "Saved/G128")
TABLES = {"cards": (unreal.PistiTable, unreal.Vector(1900.0, 530.0, 1.6), 7.0), "okey": (unreal.OkeyTable, unreal.Vector(1900.0, 160.0, 1.6), -9.0)}  # YardSpot, SpawnForCellblock
STOOL = 88.0                                                                # ASeatedGameTable
VIEW = dict.fromkeys(("cards", "okey"), (-20.0, 146.0, -42.0, 78.0))        # SeatEye x and z, SeatViewPitch, SeatFov (G-214)
TOP = (30.0, 188.0, -70.0, 78.0)                                            # TopEye x and z, TopPitch, TopFov: [Tab] held
if "view" in opt:
    VIEW = dict.fromkeys(VIEW, tuple(float(v) for v in opt["view"].split(",")))
SPOTS = ((-52, 0), (0, 72), (0, -72), (-45, 60), (-45, -60), (-80, 0), (-20, 105), (-20, -105))   # StandUp
HALF, RADIUS = 88.0, 34.0
ONLY = opt.get("only", "okey,cards,yard,close").split(",")
V, R, ML, RL = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.RenderingLibrary
STATIC = [unreal.ObjectTypeQuery.ECC_WORLD_STATIC]


def log(m):
    unreal.log_warning("VV [G128] " + m)


unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
house = None
for a in actors.get_all_level_actors():
    if isinstance(a, unreal.IslandAtmosphereController):
        a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON if "day" in opt else unreal.IslandAtmospherePreset.NIGHT_MOON)
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        if c.static_mesh and c.static_mesh.get_name() == "SM_Dorm_Cellblock":
            house = c.get_world_transform()
table, base, yaw = {}, {}, {}
for name, (cls, spot, askew) in TABLES.items():
    at = ML.transform_location(house, spot)
    hit = unreal.SystemLibrary.line_trace_single_for_objects(world, at + V(0, 0, 100), at - V(0, 0, 100), STATIC, False, [], unreal.DrawDebugTrace.NONE, True)
    ground = hit.to_tuple()[5].z if hit and hit.to_tuple()[0] else at.z
    base[name], yaw[name] = V(at.x, at.y, ground), house.rotation.rotator().yaw + askew
    table[name] = actors.spawn_actor_from_class(cls, base[name], R(yaw=yaw[name]))
    log(f"{name} at {at.x:.0f} {at.y:.0f}, ground {ground:.2f} (house {at.z:.2f}), yaw {yaw[name]:.0f}")


def frame(name, seat):
    turn = R(yaw=yaw[name] - 90.0 * seat)
    return ML.get_forward_vector(turn), ML.get_right_vector(turn)


def blockers(at, radius, half):
    names = set()
    for c in unreal.SystemLibrary.capsule_overlap_components(world, at, radius, half, STATIC, None, []) or []:
        if c.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN) == unreal.CollisionResponseType.ECR_BLOCK:
            m = getattr(c, "static_mesh", None)
            names.add(m.get_name() if m else c.get_name())
    return sorted(names)


if "fit" in opt:
    TRACE, bad = unreal.TraceTypeQuery.ECC_VISIBILITY, 0
    for name in TABLES:
        for seat in range(4):
            fwd, right = frame(name, seat)
            stool = base[name] - fwd * STOOL
            body, place = blockers(stool + V(0, 0, 75), 20.0, 40.0), None
            for x, y in SPOTS:
                over = stool + fwd * float(x) + right * float(y) + V(0, 0, HALF)
                hit = unreal.SystemLibrary.line_trace_single(world, over, over - V(0, 0, HALF + 40), TRACE, False, [], unreal.DrawDebugTrace.NONE, True)
                g = hit.to_tuple() if hit else None
                if not g or not g[0] or g[1] or g[7].z < 0.7:
                    continue
                at = g[5] + V(0, 0, HALF + 3)
                full = blockers(at, RADIUS, HALF)
                wall = unreal.SystemLibrary.line_trace_single_for_objects(world, stool + V(0, 0, 112), V(at.x, at.y, stool.z + 112), STATIC, False, [], unreal.DrawDebugTrace.NONE, True)
                if not full and not (wall and wall.to_tuple()[0]):
                    place = (x, y, round(at.z - HALF - base[name].z, 1))
                    break
                log(f"   {name} stool {seat}: spot {x},{y} no: {full} {'wall' if wall else ''}")
            bad += place is None or bool(body)
            log(f"{name} stool {seat}: body {'free' if not body else body}, gets up at {place}")
    log("fit " + ("OK" if not bad else "BAD"))

cap = actors.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
target = RL.create_render_target2d(world, 1920, 1080, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = target
unreal.AutomationLibrary.finish_loading_before_screenshot()


def look(eye, turn, fov=90.0, times=12):
    cap.set_actor_location_and_rotation(eye, turn, False, False)
    c.fov_angle = fov
    for _ in range(times):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()


def shoot(name, eye, turn, fov=90.0):
    look(eye, turn, fov)
    for _ in range(25):                                      # the eye gets used to the dark
        c.capture_scene()
    RL.export_render_target(world, target, OUT, name + ".png")
    log("picture " + name)


def stool_view(name, seat, view=None):
    fwd, right = frame(name, seat)
    x, z, pitch, fov = view or VIEW[name]
    return base[name] - fwd * STOOL + fwd * x + V(0, 0, z), R(pitch=pitch, yaw=yaw[name] - 90.0 * seat), fov


def to(eye, target):
    return eye, ML.find_look_at_rotation(eye, target)


middle = (base["cards"] + base["okey"]) * 0.5
YARD = to(middle + V(40, 420, 165), middle + V(0, 0, 45))
DOOR = to(V(12150, -16250, 610), middle + V(0, 0, 60))
if "okey" in ONLY:
    t = table["okey"]
    for seat in range(4):                                                   # G-207, G-208: 101 from all four stools, and from above
        t.lay_out_for_picture(True, 4, 30, seat, 5)
        shoot("okey_101_seat%d" % seat, *stool_view("okey", seat))
        shoot("okey_101_top%d" % seat, *stool_view("okey", seat, TOP))
    for shot, args in (("okey_101_full_rack", (True, 4, 0, 0, 7)), ("okey_plain_seat0", (False, 4, 26, 0, 3)), ("okey_plain_seat2", (False, 4, 9, 2, 8)), ("okey_two", (False, 2, 24, 0, 12)), ("okey_101_all", (True, 4, 60, 0, 21)), ("okey_101_all2", (True, 4, 70, 1, 34)), ("okey_101_two", (True, 2, 36, 0, 12))):
        t.lay_out_for_picture(*args)
        shoot(shot, *stool_view("okey", args[3]))
if "cards" in ONLY:
    t = table["cards"]
    for shot, args in (("pisti_seat0", (False, 2, 9, 0, 4)), ("pisti_four_seat1", (False, 4, 18, 1, 6)), ("batak_seat0", (True, 4, 19, 0, 5)), ("batak_seat2", (True, 4, 2, 2, 9)),
                       ("bury_three", (True, 3, 0, int(opt.get("seat", 2)), 5, 0)), ("bury_three_2", (True, 3, 0, int(opt.get("seat", 2)), 5, 2)), ("bury_four_played", (True, 4, 14, 3, 5, 4))):
        t.lay_out_for_picture(*args)
        shoot(shot, *stool_view("cards", args[3]))
        if shot in ("pisti_four_seat1", "batak_seat0"):
            shoot(shot + "_top", *stool_view("cards", args[3], TOP))
if "yard" in ONLY:
    table["okey"].lay_out_for_picture(True, 4, 30, 0, 5)
    table["cards"].lay_out_for_picture(False, 4, 18, 1, 6)
    shoot("yard_tables", *YARD, 70.0)
    shoot("yard_from_door", *DOOR, 80.0)
if "close" in ONLY:
    for name in TABLES:
        fwd, right = frame(name, 0)
        eye = base[name] - fwd * 92.0 + right * 62.0 + V(0, 0, 100)
        shoot("close_" + name, *to(eye, base[name] - fwd * 26.0 + right * 32.0 + V(0, 0, 61)), 42.0)

if "time" in opt:
    for view, (eye, turn, fov) in (("yard", (*YARD, 80.0)), ("door", (*DOOR, 90.0)), ("stool", stool_view("okey", 0))):
        best = {True: 1e9, False: 1e9}
        for hidden in (True, False, True, False):
            for t in table.values():
                for m in t.get_components_by_class(unreal.StaticMeshComponent):
                    m.set_visibility(not hidden)
            look(eye, turn, fov, 30)
            for _ in range(6):
                s = time.perf_counter()
                for _ in range(20):
                    c.capture_scene()
                RL.read_render_target_pixel(world, target, 0, 0)            # waits for the picture card
                best[hidden] = min(best[hidden], (time.perf_counter() - s) / 20 * 1000)
        log(f"time {view}: without {best[True]:.2f} ms, with the tables {best[False]:.2f} ms")
for a in [cap] + list(table.values()):
    actors.destroy_actor(a)
log("done")

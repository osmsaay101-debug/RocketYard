"""
G-70: pictures of the wall round the dorm island, and proof of where one can get through it. The map is not saved.

  walk            a crouched prisoner is walked over a 25 cm grid from the yard: where can he get to with the hole shut, and with the hole open?
  out=<folder>    pictures (only=a,b picks some)

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/check_dorm_wall_g70.py walk out=C:/..."
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
unreal.EditorLoadingAndSavingUtils.load_map(opt.get("map", "/Game/Maps/Main/Map_Island_Main"))
W = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
V, SL = unreal.Vector, unreal.SystemLibrary
say = lambda m: unreal.log_warning("VV [G70] " + m)
hole = next(a for a in EAS.get_all_level_actors() if a.get_actor_label().endswith("_Hole"))
H = unreal.MathLibrary.transform_location(hole.get_actor_transform(), V(-75, 0, 0))
say("hole at %.0f %.0f %.0f" % H.to_tuple())


def walk():
    from collections import deque
    body = unreal.get_default_object(unreal.load_class(None, "/Script/RocketYard.CH_Prisoner"))
    rad = body.capsule_component.get_editor_property("capsule_radius")
    half = body.get_editor_property("crouched_half_height") if hasattr(body, "crouched_half_height") else float(opt.get("half", 60))
    say("radius %.0f crouched height %.0f" % (rad, half * 2))
    no, none = unreal.DrawDebugTrace.NONE, []
    G, X0, Y0, NX, NY = 25.0, H.x - 25 * 158, -19800.0, 250, 246                 # columns run through the middle of the hole
    at = lambda i, j: (X0 + G * i, Y0 + G * j)
    ground = {}

    def floor(i, j, z):
        """ground under a crouched prisoner who comes from height z"""
        k = (i, j)
        if k not in ground:
            x, y = at(i, j)
            q = []                                                              # a body rests on the highest edge under it
            for dx, dy in ((0, 0), (15, 0), (-15, 0), (0, 15), (0, -15)):
                h = SL.line_trace_single_by_profile(W, V(x + dx, y + dy, z + 100), V(x + dx, y + dy, z - 200), "Pawn", False, none, no, True)
                q += [h.to_tuple()[4].z] if h else []
            ground[k] = max(q) if q else None
        return ground[k]

    def flood(shut):
        si, sj = round((13000 - X0) / G), round((-17000 - Y0) / G)
        ground.clear()
        seen, q = {(si, sj): 0}, deque([(si, sj)])
        floor(si, sj, 450)
        while q:
            i, j = q.popleft()
            x, y = at(i, j)
            z = ground[(i, j)]
            for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if (a, b) in seen or not (0 <= a < NX and 0 <= b < NY):
                    continue
                u, v = at(a, b)
                if -14720 < v < -14080 and (x - 8780) * (u - 8780) <= 0:         # the bridge gate has its own guard
                    continue
                if shut and abs(u - H.x) < 90 and (y - H.y) * (v - H.y) <= 0:
                    continue
                f = floor(a, b, z)
                if f is None or abs(f - z) > 45:
                    continue
                up = max(z, f)                                                  # along the slope, or up the step first
                if all(SL.capsule_trace_single_by_profile(W, V(x, y, p + half + 3), V(u, v, r + half + 3), rad, half, "Pawn", False, none, no, True) for p, r in ((z, f), (up, up))):
                    continue
                seen[(a, b)] = 1
                q.append((a, b))
        return seen
    out = lambda i, j: (lambda x, y: x < 8740 or x > 13590 or y < -18590 or y > -14080)(*at(i, j))
    for name, shut in (("shut", True), ("open", False)):
        s = flood(shut)
        far = [at(*k) for k in s if out(*k)]
        alley = [at(*k) for k in s if abs(at(*k)[0] - 12150) < 15 and at(*k)[1] < -18400 and not out(*k)]
        say("hole %s: %d places inside, %d outside, in front of the dorm's hole %d" % (name, len(s) - len(far), len(far), len(alley)))
        if far:
            say("   outside x %.0f..%.0f y %.0f..%.0f" % (min(p[0] for p in far), max(p[0] for p in far), min(p[1] for p in far), max(p[1] for p in far)))
    for j in range(NY - 1, -1, -1):                                               # map of the alley behind the dorm: . reached, # not
        if -18900 < at(0, j)[1] < -18330:
            say("%6.0f %s" % (at(0, j)[1], "".join("." if (i, j) in s else "#" for i in range(NX) if 11500 < at(i, j)[0] < 13700)))
    for off in (-20, -10, 0, 10, 20):                                             # straight through the hole
        r = [bool(SL.capsule_trace_single_by_profile(W, V(H.x + off, H.y + 95, H.z + h + 8), V(H.x + off, H.y - 110, H.z + h + 8), rad, h, "Pawn", False, none, no, True)) for h in (half, 90.0)]
        say("   through %+d cm: crouched %s, standing %s" % (off, *("blocked" if q else "free" for q in r)))
    # the real actor of the game, as the server puts it there (it starts covered)
    T = hole.get_actor_transform()
    sheet = EAS.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.DormWallSheet"), unreal.MathLibrary.transform_location(T, V(-75, 15, 0)), unreal.Rotator(0, 0, hole.get_actor_rotation().yaw + 90))
    m = sheet.get_component_by_class(unreal.StaticMeshComponent)
    o, e = sheet.get_actor_bounds(False)
    say("sheet %s, middle %s, half size %s" % (m.static_mesh.get_name() if m.static_mesh else "WITHOUT MESH", [round(q) for q in o.to_tuple()], [round(q) for q in e.to_tuple()]))
    for a, b in ((95, -110), (-110, 95)):
        say("   covered, from y %+d: %s" % (a, "blocked" if SL.capsule_trace_single_by_profile(W, V(H.x, H.y + a, H.z + half + 8), V(H.x, H.y + b, H.z + half + 8), rad, half, "Pawn", False, none, no, True) else "FREE"))
    EAS.destroy_actor(sheet)


VIEWS = {
    "yard": ((12950, -14700, 610), (9300, -17600, 520), 90, 0),
    "south": ((13250, -17950, 600), (12300, -18600, 560), 80, 0),
    "alley": ((13050, -18465, 590), (12000, -18500, 540), 80, 0),
    "open": ((12800, -18410, 560), (12470, -18560, 510), 85, 1),
    "openout": ((12700, -18950, 600), (12450, -18540, 540), 80, 1),
    "covered": ((12640, -18395, 555), (12470, -18560, 515), 90, 0),
    "openin": ((12640, -18395, 555), (12470, -18560, 515), 90, 1),
    "close": ((9700, -18150, 600), (9950, -18550, 640), 85, 0),
    "corner": ((12800, -14900, 620), (13550, -14120, 700), 80, 0),
    "gate": ((9650, -14900, 600), (8780, -14350, 560), 85, 0),
    "bridge": ((7600, -14400, 760), (9400, -15300, 560), 90, 0),
    "air": ((16500, -20500, 3600), (11800, -16600, 300), 60, 0),
    "pier": ((16200, -15200, 420), (13000, -15900, 520), 80, 0),
    "wire": ((11900, -14500, 760), (11300, -14130, 900), 65, 0),
}


def pictures():
    cap = EAS.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    RL = unreal.RenderingLibrary
    rt = RL.create_render_target2d(W, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    fill = EAS.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 3000), unreal.Rotator(0, -40, float(opt.get("fillyaw", 130))))        # no sky light in a commandlet: lighten the shadows for the picture
    k = fill.light_component
    k.set_mobility(unreal.ComponentMobility.MOVABLE)
    k.set_cast_shadows(False)
    k.set_editor_property("forward_shading_priority", -1)
    k.set_editor_property("atmosphere_sun_light", False)
    k.set_intensity(float(opt.get("fill", 1.2)))
    k.set_light_color(unreal.LinearColor(0.62, 0.78, 1.0, 1.0))
    sheet = EAS.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0))
    sheet.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    sheet.static_mesh_component.set_static_mesh(unreal.load_asset("/Game/Art/DormIsland/SM_Dorm_WallSheet"))
    T = hole.get_actor_transform()
    for n, (a, b, fov, free) in VIEWS.items():
        if "only" in opt and n not in opt["only"].split(","):
            continue
        p = unreal.MathLibrary.transform_location(T, V(80 if free else -75, 15, 4 if free else 0))
        sheet.set_actor_location_and_rotation(p, unreal.Rotator(0, 3 if free else 0, hole.get_actor_rotation().yaw), False, False)
        a, b = V(*a), V(*b)
        cap.set_actor_location_and_rotation(a, unreal.MathLibrary.find_look_at_rotation(a, b), False, False)
        c.fov_angle, c.texture_target = fov, rt
        for _ in range(6):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(14):
            c.capture_scene()
        RL.export_render_target(W, rt, opt["out"], "w_%s.png" % n)
    say("pictures done")


if "walk" in sys.argv:
    walk()
if "out" in opt:
    pictures()

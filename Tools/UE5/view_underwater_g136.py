"""G-136: pictures of the sea from inside, with and without what URYUnderwaterView shows; measures it too. Saves nothing.
  ... out=<folder> [places=pier,shore,bridge,dorm,open,deep_beach,deep_cliff,deep_strait,deep_west,deep_north,deep_east,posts] [night=0,1] [mat=0,1] [views=land,up,out] [clock=<s>] [cost] [bare]
  bare: without the sea floor that URYIslandSafety lays out when the level begins (G-169)
"""
import math, os, sys, time, unreal
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
V, R, RL, M, S = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary, unreal.MathLibrary, unreal.SystemLibrary
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
unreal.AutomationLibrary.finish_loading_before_screenshot()    # until the big meshes are built no line hits them
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for path in () if "bare" in sys.argv else ("/Game/Art/DormIsland/SM_DormIsland_Seabed", "/Game/Art/MainIsland/Nature/SM_Nature_Seabed_Slope"):
    A.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0)).static_mesh_component.set_static_mesh(unreal.load_asset(path))
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt
SEA = unreal.SeaWaterLibrary.get_sea_level_z(world)


def say(m):
    unreal.log_warning("VV " + m)


def light(night):
    """As IslandAtmosphereController has it in the morning and at night"""
    for a in A.get_all_level_actors():
        if isinstance(a, unreal.DirectionalLight):
            moon = a.actor_has_tag("MoonLight")
            a.light_component.set_intensity((1.55 if moon else 0.0) if night else (0.0 if moon else 3.8))
            a.set_actor_rotation((R(pitch=-44, yaw=130) if moon else R(pitch=16, yaw=25)) if night else R(pitch=-40, yaw=-100), False)
        if isinstance(a, unreal.SkyLight):
            a.light_component.set_intensity(0.26 if night else 0.9)
            a.light_component.recapture_sky()
    if mid:
        mid.set_scalar_parameter_value("Light", 0.0 if night else 1.0)


vol, mid = A.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0)), None
vol.set_editor_property("unbound", True)
vol.set_editor_property("priority", 100.0)
vol.set_editor_property("enabled", False)
view = unreal.load_asset("/Game/Art/VFX/Water/M_UnderwaterView")
mid = M.create_dynamic_material_instance(world, view) if hasattr(M, "create_dynamic_material_instance") else unreal.MaterialLibrary.create_dynamic_material_instance(world, view)
mid.set_scalar_parameter_value("SurfaceZ", SEA)
for k in ("Reach", "Night", "Rays", "Wobble"):
    if k in opt:
        mid.set_scalar_parameter_value(k, float(opt[k]))
st = vol.get_editor_property("settings")
blend = [unreal.WeightedBlendable(weight=1.0, object=m) for m in (mid, unreal.load_asset("/Game/Art/VFX/Water/M_UnderwaterHush"))]
st.set_editor_property("weighted_blendables", unreal.WeightedBlendables(array=blend))
vol.set_editor_property("settings", st)


def trace(a, b):
    h = S.line_trace_single(world, V(*a), V(*b), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    return h.to_tuple() if h else None


def open_water(x, y, z, roof=3000.0):
    if not unreal.SeaWaterLibrary.is_point_in_water(world, V(x, y, z)) or trace((x, y, roof), (x, y, z)):
        return False
    return not any(trace((x, y, z), (x + 160 * math.cos(i * math.pi / 4), y + 160 * math.sin(i * math.pi / 4), z)) for i in range(8))


def why(x, y, z, roof):
    h = trace((x, y, roof), (x, y, z))
    side = [trace((x, y, z), (x + 160 * math.cos(i * math.pi / 4), y + 160 * math.sin(i * math.pi / 4), z)) for i in range(8)]
    side = {s[9].get_actor_label() for s in side if s}
    return "%s%s%s" % ("" if unreal.SeaWaterLibrary.is_point_in_water(world, V(x, y, z)) else "dry ", "%s at %.0f" % (h[9].get_actor_label(), h[5].z) if h else "open", " beside %s" % side if side else "")


def beside(to, out, z, back=150.0, roof=3000.0):
    """The first open water on the way out from `to`, and a little further"""
    n = math.hypot(*out)
    dx, dy = out[0] / n, out[1] / n
    for i in range(0, 90):
        x, y = to[0] + dx * i * 60, to[1] + dy * i * 60
        if open_water(x, y, z, roof) and open_water(x + dx * back, y + dy * back, z, roof):
            return x + dx * back, y + dy * back, z
    return None


def shot(name, eye, yaw, pitch, fov=90):
    cap.set_actor_location_and_rotation(V(*eye), R(pitch=pitch, yaw=yaw), False, False)
    c.fov_angle = fov
    for _ in range(6):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        c.capture_scene()
    if "out" in opt:
        RL.export_render_target(world, rt, opt["out"], name + ".png")


# what it stands before, the way out to the sea, the height of the eye, the highest thing over it
PLACES = {"pier": ((-10500, -7000), (-1, 0), -40, 3000), "shore": ((-8600, -9500), (-1, -0.2), -90, 3000), "bridge": ((5600, -14400), (0, 1), -110, 3000),
          "dorm": ((16500, -14950), (0, 1), -60, 3000), "open": ((-14500, -9500), (-1, 0), -230, 3000),
          # G-169, G-174: from as deep as he can dive (the eye 360 - 64 below the surface), before the open lower edges of the islands
          "deep_beach": ((16500, -16500), (1, 0), -231, 3000), "deep_cliff": ((10500, -19000), (0, -1), -231, 3000), "deep_strait": ((8200, -13200), (-1, 0), -231, 3000),
          "deep_west": ((-9000, -11000), (-1, 0), -231, 3000), "deep_north": ((-1800, 15200), (0, 1), -231, 3000), "deep_east": ((5600, -1200), (1, 0), -231, 3000),
          "posts": ((6600, -14100), (0, 1), -190, 3000)}
EYES = {}
for n, (to, way, z, roof) in PLACES.items():
    e = beside(to, way, z, 150.0, roof)
    if not e:
        say("%s: no open water\n  %s" % (n, "\n  VV ".join("%d %d: %s" % (to[0] + way[0] * d, to[1] + way[1] * d, why(to[0] + way[0] * d, to[1] + way[1] * d, z, roof)) for d in range(0, 3000, 500))))
        continue
    yaw = math.degrees(math.atan2(to[1] - e[1], to[0] - e[0]))
    EYES[n] = (e, yaw)
    bed = trace(e, (e[0], e[1], -2500))
    ahead = trace(e, (e[0] + 4000 * math.cos(math.radians(yaw)), e[1] + 4000 * math.sin(math.radians(yaw)), e[2]))
    say("%-7s eye %6.0f %6.0f %5.0f  bed %s  ahead %s" % (n, *e, "%.0f" % bed[5].z if bed else "none", "%.0f cm" % ahead[3] if ahead else "nothing"))


def pictures():
    os.makedirs(opt["out"], exist_ok=True)
    for night in [int(i) for i in opt.get("night", "0,1").split(",")]:
        light(night)
        for n in opt.get("places", ",".join(PLACES)).split(","):
            if n not in EYES:
                continue
            e, yaw = EYES[n]
            for v, (turn, pitch) in {"land": (0, 4), "up": (25, 58), "out": (180, -28)}.items():
                if v not in opt.get("views", "land,up,out").split(","):
                    continue
                for on in [int(i) for i in opt.get("mat", "0,1").split(",")]:
                    vol.set_editor_property("enabled", bool(on))
                    shot("%s_%s_%s_%s" % (n, v, "night" if night else "day", "new" if on else "old"), e, yaw + turn, pitch)
        say("done, night %d" % night)


def cost(n=80):
    big = RL.create_render_target2d(world, 1920, 1080, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = big
    light(0)
    for place in ("pier", "open"):
        e, yaw = EYES[place]
        for name, on in (("without", False), ("with", True), ("without again", False), ("with again", True)):
            vol.set_editor_property("enabled", on)
            shot("", e, yaw, 15)
            best = 1e9
            for _ in range(6):
                RL.read_render_target_pixel(world, big, 0, 0)
                t = time.perf_counter()
                for _ in range(n):
                    c.capture_scene()
                RL.read_render_target_pixel(world, big, 0, 0)
                best = min(best, (time.perf_counter() - t) / n * 1000)
            say("cost %-5s %-14s 1080p %6.2f ms" % (place, name, best))


if "out" in opt:
    pictures()
if "cost" in sys.argv[1:]:
    opt.pop("out", None)
    cost()

"""
G-120: the solitary cell's lock and the rocket rig, made by Tools/Blender/build_tactile_props_g120.py. The classes place the models
themselves (ASolitaryCell, ASolitaryLockView, ARocketSiteBase), nothing is changed on the map.

  import          textures, materials and meshes from SourceArt/Art/Tactile (only=SM_Rig_Bolt,.. imports only those meshes)
  look out=C:/..  pictures from the player's close-up views with the real actors, and the triangle counts (shots=3_bolts,.. fill=0.25: the extra light, lamp=20: that of ASolitaryLockView, night=1)

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_tactile_props_g120.py import"
"""
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_roadside_g36 as g36  # noqa: E402

V, R, T, M, RL = unreal.Vector, unreal.Rotator, unreal.Transform, unreal.MathLibrary, unreal.RenderingLibrary
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
DEST = "/Game/Art/Tactile"
SETS = ("Lock", "Rig")
SMALL, NEAR = ((1.0, 1.0), (0.45, 0.10), (0.15, 0.03)), ((1.0, 1.0), (0.45, 0.32), (0.15, 0.10))
LODS = {"SM_Rig_Frame": NEAR, "SM_Rig_WeldPlates": NEAR, "SM_Rig_GaugeMark": g36.NO_LOD}
LOCK = ("Case", "Housing", "Plug", "KeyPin", "DriverPin", "Spring", "Pick", "PickTip", "Wrench")
RIG = ("Frame", "BoltSeat", "Bolt", "Spanner", "WeldPlates", "Bead", "Torch", "GaugeMark", "Needle", "PumpHandle")
g36.SRC, g36.MATS, g36.TEXS = g36.ROOT + "SourceArt/Art/Tactile/", DEST + "/Materials", DEST + "/Textures"
g36.MESHES = {n: (DEST, LODS.get(n, SMALL), None) for n in ["SM_Lock_" + k for k in LOCK] + ["SM_Rig_" + k for k in RIG]}
g36.SETS = ()
g36.OTHER = {"M_Tactile_" + s: g36.MATS + "/MI_Tactile_" + s for s in SETS}


def say(m):
    unreal.log_warning("VV " + m)


class InPlace:
    """The classes hold the meshes: they are written over and never deleted (deleting them stops the editor)"""

    def __getattr__(self, name):
        return (lambda path: True) if name == "delete_asset" else getattr(unreal.EditorAssetLibrary, name)


def do_import():
    g36.EAL = InPlace()
    only = opt["only"].split(",") if opt.get("only") else None
    for s in SETS if not only else ():
        g36.instance("MI_Tactile_" + s, unreal.load_asset(g36.DORM + "M_Dorm_Baked"), {k: g36.texture("T_Tactile_%s_%s" % (s, k)) for k in ("BC", "N", "ORM")})
    g36.do_import(only or list(g36.MESHES))


# -- pictures; the numbers are those of SolitaryLockView.cpp and RocketAssemblyRig.cpp -------------------------------------
UNIT, SHEAR_Z = 0.027, 2.9
BOLTS, SEAM, GAUGE, PUMP = V(3, 62, 112), V(3.4, 0, 115), V(5, -64, 114), V(16, -64, 98)
SPOTS = ((-14, 14), (14, 14), (14, -14), (-14, -14))
PINS = (50, 62, 44, 57, 66)                                                        # how long they are; one is at the line at 88 - its length


def seam_y(x):
    u = max(0.0, min(1.0, (x / 26 + 1) / 2))
    return (4.7 * math.sin(u * 8.4 + 0.3) + math.sin(u * 17 + 1.3)) * max(0.0, math.sin(math.pi * u)) ** 0.6


class Parts:
    """The components of an actor by their names"""

    def __init__(self, actor):
        self.all = {c.get_name(): c for c in actor.get_components_by_class(unreal.SceneComponent)}

    def put(self, name, at=V(0, 0, 0), roll=0.0, pitch=0.0, scale=V(1, 1, 1)):
        c = self.all[name]
        c.set_relative_transform(T(at, R(pitch=pitch, roll=roll), scale), False, True)
        c.set_visibility(True)
        return c


def lock_show(view, lifts, pick, up=0.0, tension=0.0):
    """ASolitaryLockView::Show with the pins lifted so far (steps) and the pick, up so far, under one of them"""
    p, x_of = Parts(view), lambda i: 2.6 + 78 * UNIT * i
    p.put("PlugRoot", roll=tension)
    for i, (n, up) in enumerate(zip(PINS, lifts)):
        low, roof = SHEAR_Z + (up - 88) * UNIT, SHEAR_Z + 128 * UNIT
        top = low + n * UNIT
        p.put("KeyPin_%d" % i, V(x_of(i), 0, low), scale=V(1, 1, n * UNIT / 1.5))
        p.put("DriverPin_%d" % i, V(x_of(i), 0, top + 0.02))
        p.put("Spring_%d" % i, V(x_of(i), 0, top + 1.674), scale=V(1, 1, (roof - top - 1.674) / 1.6))
    x, low = x_of(pick), SHEAR_Z + (up - 88) * UNIT
    for m in ("Pick", "PickTip"):
        p.put(m, V(x, 0, low - 0.05), pitch=math.degrees(math.atan2(low - 0.25, 15)))


def rig_show(site, task, glow):
    """ARocketSiteBase::DrawRig in the middle of one task: bolts, seam or gauge"""
    p = Parts(site)
    for name in ("WorkSpanner", "WorkTorch"):
        p.all[name].set_visibility(False)
    done = {"bolts": (1.0, 0.45, 0.0, 0.0)}.get(task, (1.0,) * 4)
    for i, (x, y) in enumerate(SPOTS):
        out = 5.4 + (0.6 - 5.4) * done[i]
        p.put("BoltSeat_%d" % i, BOLTS + V(0, -x, y))
        p.put("RigBolt_%d" % i, BOLTS + V(out, -x, y), roll=-30.0 * i)
        if task == "bolts" and i == 1:
            p.put("WorkSpanner", BOLTS + V(out + 1.7, -x, y), roll=-50)
    p.put("WeldPlates", SEAM)
    beads = {"bolts": 0, "seam": 13}.get(task, 26)
    for i in range(26):
        x = -26 + 52 * i / 25
        c = p.put("SeamBead_%d" % i, SEAM + V(0, -x, seam_y(x)), roll=math.degrees(math.atan((seam_y(x + 0.3) - seam_y(x - 0.3)) / 0.6)), scale=V(1, 1, 1) * (1.08 if i % 3 == 1 else 1.0))
        c.set_visibility(i < beads)
        c.set_editor_property("override_materials", [])
        heat = 1.0 - (beads - 1 - i) * 0.14
        if task == "seam" and i < beads and heat > 0.03:                           # RocketRig::HotColor and ShowBeadHeat
            red, orange, white = (0.75, 0.05, 0.01), (1.0, 0.32, 0.05), (1.0, 0.85, 0.6)
            a, b, k = (red, orange, heat * 2) if heat < 0.5 else (orange, white, heat * 2 - 1)
            m = c.create_dynamic_material_instance(0, glow)
            m.set_vector_parameter_value("Color", unreal.LinearColor(*[u + (v - u) * k for u, v in zip(a, b)]))
            m.set_scalar_parameter_value("Glow", 0.6 + 7 * heat * heat)
    if task == "seam":
        x = -26 + 52 * beads / 25
        p.put("WorkTorch", SEAM + V(1.6, -x, seam_y(x)))
    dial = lambda at: -(at - 0.5) * 240
    for i in range(7):
        p.put("BandMark_%d" % i, V(5.6, -64, 128), roll=dial(0.62 + 0.16 * (i + 0.5) / 7))
    p.put("DialNeedle", V(6.4, -64, 128), roll=dial(0.70 if task == "gauge" else 0.0))
    p.put("PumpHandle", PUMP - V(0, 0, 4.0 if task == "gauge" else 0.0))


def count():
    """Triangles and slots of everything new, and of what is on the screen together"""
    sm, tris = g36.editor(), {}
    for n in g36.MESHES:
        mesh = unreal.load_asset(DEST + "/" + n)
        lods = [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))]
        tris[n] = lods[0]
        say("%s: triangles %s, slots %d" % (n, lods, len(mesh.static_materials)))
    say("lock cut open: %d triangles in 20 parts" % (sum(tris["SM_Lock_" + k] for k in ("Housing", "Plug", "Wrench", "Pick", "PickTip")) + 5 * sum(tris["SM_Lock_" + k] for k in ("KeyPin", "DriverPin", "Spring"))))
    say("rig, all of it: %d triangles" % (sum(tris["SM_Rig_" + k] for k in ("Frame", "WeldPlates", "Needle", "PumpHandle", "Spanner", "Torch")) + 4 * (tris["SM_Rig_Bolt"] + tris["SM_Rig_BoltSeat"])
                                          + 26 * tris["SM_Rig_Bead"] + 7 * tris["SM_Rig_GaugeMark"]))


def look(out):
    """The real actors, set by hand to a moment of the work; the map is not saved"""
    unreal.EditorLoadingAndSavingUtils.load_map(g36.MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    count()
    site = next(a for a in sub.get_all_level_actors() if isinstance(a, unreal.RocketSiteBase))
    cell = sub.spawn_actor_from_class(unreal.SolitaryCell, V(12000, -16772, 446))   # ASolitaryCell::DoorHinge: the game mode spawns it
    c = Parts(cell)
    c.put("DoorMesh")                                                              # shut
    case = c.put("LockCase", V(-21, -110, 108))
    at = case.get_world_transform()
    stats = unreal.get_default_object(unreal.GameplayStatics)                      # the class is NotPlaceable, the editor's own spawn refuses it
    view = stats.call_method("BeginDeferredActorSpawnFromClass", (world, unreal.SolitaryLockView, at))
    stats.call_method("FinishSpawningActor", (view, at))
    if opt.get("night"):                                                           # as IslandAtmosphereController has it
        for a in sub.get_all_level_actors():
            if isinstance(a, unreal.DirectionalLight):
                a.light_component.set_intensity(1.55 if a.actor_has_tag("MoonLight") else 0.0)
            elif isinstance(a, unreal.SkyLight):
                a.light_component.set_intensity(0.26)
    rig = Parts(site).all["RigRoot"].get_world_transform()
    glow = unreal.load_asset("/Game/Art/Ships/Shared/M_BoatGlow")
    say("lock at %s, rig at %s" % (at.translation, rig.translation))
    lamp = sub.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 0))         # the commandlet has hardly any light from the sky
    lamp.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    lamp.light_component.set_intensity(float(opt.get("fill", "0.25")))
    lamp.light_component.set_cast_shadows(False)
    lamp.light_component.set_editor_property("atmosphere_sun_light", False)
    bulb = sub.spawn_actor_from_class(unreal.PointLight, M.transform_location(at, V(-9, 30, 20)))   # ASolitaryLockView::WorkLight
    bulb.point_light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    bulb.point_light_component.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    bulb.point_light_component.set_editor_property("attenuation_radius", 80.0)
    bulb.point_light_component.set_cast_shadows(False)
    bulb.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.86, 0.68))
    cap = sub.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    rt = RL.create_render_target2d(world, 1440, 810, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    closed = lambda: None
    rest, near = (0, 0, 4, 0, 0), (88 - PINS[0], 0, 88 - PINS[2] - 3, 0, 0)
    eye, to = V(-3.5, 37, 8.5), V(6.4, 0, 1.9)
    shots = (("door", at, closed, V(-150, 60, 55), V(10, -10, -10), 80), ("1_lock_start", at, lambda: lock_show(view, rest, 2), eye, to, 39),
             ("2_lock_near", at, lambda: lock_show(view, near, 2, near[2], 2.9), eye, to, 39), ("rig", rig, lambda: rig_show(site, "gauge", glow), V(230, -50, 165), V(0, 0, 90), 75),
             ("3_bolts", rig, lambda: rig_show(site, "bolts", glow), V(68, 54, 121), BOLTS, 60), ("4_seam", rig, lambda: rig_show(site, "seam", glow), V(62, -7, 124), SEAM, 60),
             ("5_gauge", rig, lambda: rig_show(site, "gauge", glow), V(98, -55, 122), GAUGE, 60))
    only = opt.get("shots", "").split(",") if opt.get("shots") else None
    for name, base, build, eye, to, fov in shots:
        if only and name not in only:
            continue
        build()
        bulb.point_light_component.set_intensity(float(opt.get("lamp", "20")) if "lock" in name else 0.0)
        for x in view.get_components_by_class(unreal.StaticMeshComponent):         # the cut lock stands where the closed one hangs
            x.set_visibility("lock" in name)
        case.set_visibility(name == "door")
        a, b = M.transform_location(base, eye), M.transform_location(base, to)
        turn = M.find_look_at_rotation(a, b)
        cap.set_actor_location_and_rotation(a, turn, False, False)
        lamp.set_actor_rotation(R(pitch=turn.pitch - 35, yaw=turn.yaw + 25), False)
        c.fov_angle = fov
        for _ in range(6):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(10):
            c.capture_scene()
        RL.export_render_target(world, rt, out, name + ".png")
        say("picture " + name)


if "import" in sys.argv[1:]:
    do_import()
if "look" in sys.argv[1:]:
    look(opt["out"])

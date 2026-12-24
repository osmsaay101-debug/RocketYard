"""
G-120: the solitary cell's lock and the rocket rig, made by Tools/Blender/build_tactile_props_g120.py. The classes place the models
themselves (ASolitaryCell, ASolitaryLockView, ARocketSiteBase), nothing is changed on the map.

  import          textures, materials and meshes from SourceArt/Art/Tactile (only=SM_Rig_Bolt,.. imports only those meshes)
  look out=C:/..  pictures from the player's close-up views, with plain actors standing where the classes put the parts (shots=lock,seam)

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
BOLTS, SEAM, GAUGE, DIAL, PUMP = V(3, 62, 112), V(3.4, 0, 115), V(5, -64, 114), V(5.6, -64, 128), V(16, -64, 98)
SPOTS = ((-14, 14), (14, 14), (14, -14), (-14, -14))


def seam_y(x):
    u = max(0.0, min(1.0, (x / 26 + 1) / 2))
    return (4.7 * math.sin(u * 8.4 + 0.3) + math.sin(u * 17 + 1.3)) * max(0.0, math.sin(math.pi * u)) ** 0.6


class Stage:
    """Plain actors in the space of one place"""

    def __init__(self, base):
        self.base, self.made = base, []
        self.sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    def put(self, mesh, at=V(0, 0, 0), roll=0.0, pitch=0.0, scale=V(1, 1, 1)):
        t = M.compose_transforms(T(at, R(pitch=pitch, roll=roll), scale), self.base)
        a = self.sub.spawn_actor_from_class(unreal.StaticMeshActor, t.translation, t.rotation.rotator())
        a.set_actor_scale3d(t.scale3d)
        c = a.static_mesh_component
        c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        c.set_static_mesh(unreal.load_asset(DEST + "/" + mesh))
        self.made.append(a)
        return c

    def world(self, p):
        return M.transform_location(self.base, p)

    def clear(self):
        for a in self.made:
            self.sub.destroy_actor(a)
        self.made = []


def lock_open(s, turn=0.0):
    """Two pins set, the third at the line, the others at rest; turned: all of them set"""
    s.put("SM_Lock_Housing")
    for m in ("SM_Lock_Plug", "SM_Lock_Wrench"):
        s.put(m, roll=turn)
    a = math.radians(turn)
    for i, n in enumerate((50, 62, 44, 57, 66)):
        up = 88 - n if i < 3 or turn else 0
        low, x, roof = SHEAR_Z + (up - 88) * UNIT, 2.6 + 78 * UNIT * i, SHEAR_Z + 128 * UNIT
        top = low + n * UNIT
        s.put("SM_Lock_KeyPin", V(x, -low * math.sin(-a), low * math.cos(a)), roll=turn, scale=V(1, 1, n * UNIT / 1.5))
        s.put("SM_Lock_DriverPin", V(x, 0, top + 0.02))
        s.put("SM_Lock_Spring", V(x, 0, top + 1.674), scale=V(1, 1, (roof - top - 1.674) / 1.6))
        if i == 2 and not turn:
            for m in ("SM_Lock_Pick", "SM_Lock_PickTip"):
                s.put(m, V(x, 0, low - 0.05), pitch=math.degrees(math.atan2(low - 0.25, 15)))


def rig(s, glow):
    s.put("SM_Rig_Frame")
    s.put("SM_Rig_WeldPlates", SEAM)
    for i, (x, y) in enumerate(SPOTS):
        out = 0.6 if i == 0 else 3.0 if i == 1 else 5.4
        s.put("SM_Rig_BoltSeat", BOLTS + V(0, -x, y))
        s.put("SM_Rig_Bolt", BOLTS + V(out, -x, y), roll=-30.0 * i)
        if i == 1:
            s.put("SM_Rig_Spanner", BOLTS + V(out + 1.7, -x, y), roll=-50)
    for i in range(16):
        x = -26 + 52 * i / 25
        c = s.put("SM_Rig_Bead", SEAM + V(0, -x, seam_y(x)), roll=math.degrees(math.atan((seam_y(x + 0.3) - seam_y(x - 0.3)) / 0.6)))
        heat = 1.0 - (15 - i) * 0.14
        if heat > 0.03 and glow:                                                   # RocketRig::HotColor and ShowBeadHeat
            red, orange, white = (0.75, 0.05, 0.01), (1.0, 0.32, 0.05), (1.0, 0.85, 0.6)
            p, q, k = (red, orange, heat * 2) if heat < 0.5 else (orange, white, heat * 2 - 1)
            m = c.create_dynamic_material_instance(0, glow)
            m.set_vector_parameter_value("Color", unreal.LinearColor(*[a + (b - a) * k for a, b in zip(p, q)]))
            m.set_scalar_parameter_value("Glow", 0.6 + 7 * heat * heat)
    x = -26 + 52 * 16 / 25
    s.put("SM_Rig_Torch", SEAM + V(1.6, -x, seam_y(x)))
    for i in range(7):
        s.put("SM_Rig_GaugeMark", DIAL, roll=-(0.62 + 0.16 * (i + 0.5) / 7 - 0.5) * 240)
    s.put("SM_Rig_Needle", DIAL + V(0.8, 0, 0), roll=-(0.68 - 0.5) * 240)
    s.put("SM_Rig_PumpHandle", PUMP)


def look(out):
    unreal.EditorLoadingAndSavingUtils.load_map(g36.MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    acts = sub.get_all_level_actors()
    cell = next(a for a in acts if isinstance(a, unreal.SolitaryCell))
    site = next(a for a in acts if isinstance(a, unreal.RocketSiteBase))
    door = next(c for c in cell.get_components_by_class(unreal.StaticMeshComponent) if c.get_name() == "DoorMesh")
    door.set_relative_location(V(0, 0, 0), False, True)                            # shut
    d = door.get_world_transform()
    say("door at %s, rocket at %s" % (d.translation, site.get_actor_location()))
    for c in cell.get_components_by_class(unreal.StaticMeshComponent):
        if c.get_name() == "LockCase":
            c.set_visibility(False)
    for c in site.get_components_by_class(unreal.PrimitiveComponent):              # the rig the class already has
        p = c
        while p and p.get_name() != "RigRoot":
            p = p.get_attach_parent()
        if p:
            c.set_visibility(False)
    lock = Stage(M.compose_transforms(T(V(-21, -120, 108), R(), V(1, 1, 1)), d))
    bench = Stage(M.compose_transforms(T(V(20, -175, 0), R(yaw=25), V(1, 1, 1)), site.get_actor_transform()))
    glow = unreal.load_asset(opt.get("glow", "/Game/Art/Ships/Shared/M_BoatGlow"))
    cap = sub.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    rt = RL.create_render_target2d(world, 1440, 810, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    case, opened, turned, whole = (lambda: lock.put("SM_Lock_Case")), (lambda: lock_open(lock)), (lambda: lock_open(lock, 90.0)), (lambda: rig(bench, glow))
    shots = (("door", lock, case, V(-150, 60, 55), V(10, -10, -10), 80), ("lock_case", lock, case, V(-30, 28, 14), V(6, 0, 1), 45), ("lock", lock, opened, V(-3.5, 37, 8.5), V(6.4, 0, 1.9), 39),
             ("lock_turned", lock, turned, V(-3.5, 37, 8.5), V(6.4, 0, 1.9), 39), ("rig", bench, whole, V(230, -50, 165), V(0, 0, 90), 75), ("bolts", bench, whole, V(68, 54, 121), BOLTS, 60),
             ("seam", bench, whole, V(62, -7, 124), SEAM, 60), ("gauge", bench, whole, V(98, -55, 122), GAUGE, 60))
    only = opt.get("shots", "").split(",") if opt.get("shots") else None
    for name, stage, build, eye, to, fov in shots:
        if only and name not in only:
            continue
        build()
        a, b = stage.world(eye), stage.world(to)
        cap.set_actor_location_and_rotation(a, M.find_look_at_rotation(a, b), False, False)
        c.fov_angle = fov
        for _ in range(6):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(10):
            c.capture_scene()
        RL.export_render_target(world, rt, out, name + ".png")
        say("picture " + name)
        stage.clear()


if "import" in sys.argv[1:]:
    do_import()
if "look" in sys.argv[1:]:
    look(opt["out"])

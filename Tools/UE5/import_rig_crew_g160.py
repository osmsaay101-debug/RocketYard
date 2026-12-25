"""
G-160: the lever beside the rocket rig and the tin cans on it, made by Tools/Blender/build_rig_crew_g160.py (-- q=0.5: 1024 textures). The
classes place the models themselves (ARocketRigHelper, ARocketSiteBase), nothing is changed on the map.

  import          textures, material and meshes from SourceArt/Art/Tactile (only=SM_Rig_TinCan,.. imports only those meshes)
  look out=C:/..  pictures from the players' close-up views with the real actors, and the triangle counts (shots=rig,lever,.. fill=0.25: the extra light)

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_rig_crew_g160.py import"
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_roadside_g36 as g36  # noqa: E402

V, R, T, M, RL = unreal.Vector, unreal.Rotator, unreal.Transform, unreal.MathLibrary, unreal.RenderingLibrary
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
DEST = "/Game/Art/Tactile"
SMALL, NEAR = ((1.0, 1.0), (0.45, 0.10), (0.15, 0.03)), ((1.0, 1.0), (0.45, 0.32), (0.15, 0.10))
CREW = {"LeverStand": NEAR, "LeverArm": SMALL, "LeverWeight": SMALL, "CanLine": SMALL, "TinCan": ((1.0, 1.0), (0.4, 0.09), (0.12, 0.03))}
g36.SRC, g36.MATS, g36.TEXS = g36.ROOT + "SourceArt/Art/Tactile/", DEST + "/Materials", DEST + "/Textures"
g36.MESHES = {"SM_Rig_" + k: (DEST, lods, None) for k, lods in CREW.items()}
g36.SETS = ()
g36.OTHER = {"M_Tactile_Crew": g36.MATS + "/MI_Tactile_Crew"}


def say(m):
    unreal.log_warning("VV " + m)


class InPlace:
    """The classes hold the meshes: they are written over and never deleted (deleting them stops the editor)"""

    def __getattr__(self, name):
        return (lambda path: True) if name == "delete_asset" else getattr(unreal.EditorAssetLibrary, name)


def do_import():
    g36.EAL = InPlace()
    only = opt["only"].split(",") if opt.get("only") else None
    if not only:
        g36.instance("MI_Tactile_Crew", unreal.load_asset(g36.DORM + "M_Dorm_Baked"), {k: g36.texture("T_Tactile_Crew_" + k) for k in ("BC", "N", "ORM")})
    g36.do_import(only or list(g36.MESHES))


# -- pictures; the numbers are those of RocketAssemblyRig.cpp and RocketRigHelper.cpp -----------------------------------------
PLACE = V(13, -112, 0)                                                             # ARocketRigHelper::PlaceAtRig


def parts(actor):
    return {c.get_name(): c for c in actor.get_components_by_class(unreal.SceneComponent)}


def look(out):
    """The real actors, set by hand to a moment of the work; the map is not saved"""
    unreal.EditorLoadingAndSavingUtils.load_map(g36.MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    sm = g36.editor()
    for n in g36.MESHES:
        mesh = unreal.load_asset(DEST + "/" + n)
        say("%s: triangles %s, slots %d" % (n, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], len(mesh.static_materials)))
    site = next(a for a in sub.get_all_level_actors() if isinstance(a, unreal.RocketSiteBase))
    of_site = parts(site)
    say("cans on the site: %s" % sorted(n for n in of_site if "Can" in n))
    rig = of_site["RigRoot"].get_world_transform()
    at = M.compose_transforms(T(PLACE, R(), V(1, 1, 1)), rig)
    stats = unreal.get_default_object(unreal.GameplayStatics)                      # the class is NotPlaceable, the editor's own spawn refuses it
    lever = stats.call_method("BeginDeferredActorSpawnFromClass", (world, unreal.RocketRigHelper, at))
    stats.call_method("FinishSpawningActor", (lever, at))
    of_lever = parts(lever)
    say("rig at %s, lever at %s" % (rig.translation, lever.get_actor_location()))

    def lean(degrees):
        of_lever["LeverArm"].set_relative_rotation(R(roll=-degrees), False, True)  # ARocketRigHelper::UpdateLever
        of_lever["LeverWeight"].set_relative_rotation(R(roll=0.8 * degrees), False, True)

    lamp = sub.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 0))         # the commandlet has hardly any light from the sky
    lamp.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    lamp.light_component.set_intensity(float(opt.get("fill", "0.25")))
    lamp.light_component.set_cast_shadows(False)
    lamp.light_component.set_editor_property("atmosphere_sun_light", False)
    cap = sub.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    rt = RL.create_render_target2d(world, 1440, 810, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    shots = (("rig", rig, 0, V(260, -110, 170), V(0, -40, 85), 75), ("side", rig, 0, V(150, -300, 150), V(0, -100, 70), 70), ("foot", at, 0, V(95, -70, 60), V(0, 0, 25), 60),
             ("lever", at, 0, V(94, 4, 153), V(-4, 14, 108), 76), ("lever_right", at, 21, V(94, 4, 153), V(-4, 14, 108), 76), ("lever_left", at, -34, V(94, 4, 153), V(-4, 14, 108), 76),
             ("bolts", rig, 0, V(68, 54, 121), V(3, 62, 112), 64), ("seam", rig, 0, V(62, -7, 124), V(3.4, 0, 115), 64), ("gauge", rig, 0, V(98, -55, 122), V(5, -64, 114), 64))
    only = opt.get("shots", "").split(",") if opt.get("shots") else None
    for name, base, degrees, eye, to, fov in shots:
        if only and name not in only:
            continue
        lean(degrees)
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

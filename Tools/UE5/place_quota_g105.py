"""
G-105: the new place where the daily quota is handed in, and the roof over the tool bench, both in front of the x-ray building.

  import          textures, material and meshes from SourceArt/Art/MainIsland/Roadside (made by Tools/Blender/build_quota_station_g105.py)
  map             moves K1_QuotaDropoff_Main to its new place and takes the plants out from under both floors, then saves the map
  look out=C:/..  the same without saving, the ground under both floors, and pictures (night=1: in the dark)

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/place_quota_g105.py import"
"""
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_roadside_g36 as g36  # noqa: E402

V, R, M, RL = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.RenderingLibrary
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
MAP = g36.MAP
PROPS = "/Game/Art/Props/Gameplay"
STAND = tuple(float(x) for x in opt.get("stand", "2735,-14770,400,105").split(","))    # x, y, z, yaw: south of the entry, its front to the road and to the sun
KINDS = ("Wood", "Stone", "Corn", "Fish")
NEAR = ((1.0, 1.0), (0.45, 0.32), (0.15, 0.10))
g36.MESHES = {"SM_QuotaStation": (PROPS, ((1.0, 1.0), (0.5, 0.45), (0.2, 0.18)), None), "SM_ToolBenchShelter": (PROPS, ((1.0, 1.0), (0.5, 0.45), (0.2, 0.18)), None)}
g36.MESHES.update({"SM_QuotaPile_%s_%d" % (k, n): (PROPS, NEAR, None) for k in KINDS for n in (1, 2, 3)})
g36.SETS = ("Quota",)
g36.OTHER = {}
FLOOR = {"stand": (90, 236), "bench": (90, 126)}                                    # half the depth and half the width of the planks, cm


def say(m):
    unreal.log_warning("VV " + m)


class InPlace:
    """The actors' classes hold the meshes: they are written over and never deleted (deleting them stops the editor)"""

    def __getattr__(self, name):
        return (lambda path: True) if name == "delete_asset" else getattr(unreal.EditorAssetLibrary, name)


def do_import():
    g36.EAL = InPlace()
    tex = {k: g36.texture("T_Road_Quota_" + k) for k in ("BC", "N", "ORM")}
    g36.instance("MI_Road_Quota", unreal.load_asset(g36.DORM + "M_Dorm_Baked"), tex)
    g36.do_import(opt["only"].split(",") if opt.get("only") else list(g36.MESHES))


def bench_place():
    """AToolBench::Spot and SpotYaw: the game mode puts it there, it is not in the map"""
    return tuple(float(x) for x in opt.get("bench", "2960,-13930,409,160").split(","))


def inside(p, place, half, more=42.0):
    """Is this point of the ground under the floor, or so close that a tuft there would lean over it?"""
    a = math.radians(place[3])
    dx, dy = p.x - place[0], p.y - place[1]
    return abs(dx * math.cos(a) + dy * math.sin(a)) < half[0] + more and abs(-dx * math.sin(a) + dy * math.cos(a)) < half[1] + more


def change_map(world):
    acts = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    box = next(a for a in acts if a.get_actor_label() == "K1_QuotaDropoff_Main")
    box.set_actor_location_and_rotation(V(*STAND[:3]), R(yaw=STAND[3]), False, True)
    mesh = box.get_component_by_class(unreal.StaticMeshComponent)
    mesh.set_static_mesh(unreal.load_asset(PROPS + "/SM_QuotaStation"))
    mesh.set_editor_property("override_materials", [])
    places = ((STAND, FLOOR["stand"]), (bench_place(), FLOOR["bench"]))
    under = lambda t: any(inside(t.translation, p, h) for p, h in places)
    before, gone = plants(world), 0
    for mesh in {mesh for mesh, spots in before.values() if any(under(t) for t in spots)}:
        for kind in foliage_types(mesh):                                           # several types can have the same mesh, each with a component of its own
            had = {k: v for k, v in plants(world).items() if v[0] == mesh}
            unreal.InstancedFoliageActor.remove_all_instances(world, kind)
            left = plants(world)
            its = [t for k, (_, spots) in had.items() if k not in left for t in spots]
            keep = [t for t in its if not under(t)]
            if keep:
                unreal.InstancedFoliageActor.add_instances(world, kind, keep)
            if its:
                say("%s of %s: %d before, %d taken out" % (mesh.get_name(), kind.get_name(), len(its), len(its) - len(keep)))
            gone += len(its) - len(keep)
    count = lambda all_: sum(len(spots) for _, spots in all_.values())
    now = plants(world)
    if count(now) != count(before) - gone or any(under(t) for _, spots in now.values() for t in spots):
        raise RuntimeError("the plants do not add up (%d before, %d taken out, %d now), nothing is saved" % (count(before), gone, count(now)))
    say("%d plants out from under the floors" % gone)
    return box


def plants(world):
    """{component: (mesh, where its plants stand)} of all the foliage of the map; without the empty ones"""
    out = {}
    for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.InstancedFoliageActor):
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            if c.static_mesh and c.get_instance_count():
                out[c.get_path_name()] = (c.static_mesh, [c.get_instance_transform(i, True) for i in range(c.get_instance_count())])
    return out


def foliage_types(mesh):
    for d in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_class(unreal.TopLevelAssetPath("/Script/Foliage", "FoliageType_InstancedStaticMesh"), True):
        d.get_asset()
    return [f for f in unreal.ObjectIterator(unreal.FoliageType_InstancedStaticMesh) if f.get_editor_property("mesh") == mesh and not f.get_name().startswith("Default__")]


def ground(world, name, place, half, ignore):
    a, zs = math.radians(place[3]), []
    for i in range(-2, 3):
        for j in range(-5, 6):
            u, v = half[0] * i / 2, half[1] * j / 5
            x, y = place[0] + u * math.cos(a) - v * math.sin(a), place[1] + u * math.sin(a) + v * math.cos(a)
            h = unreal.SystemLibrary.line_trace_single(world, V(x, y, 900), V(x, y, 0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore, unreal.DrawDebugTrace.NONE, True)
            if h:
                zs.append(h.to_tuple()[4].z)
    say("%s: ground under the floor %.0f..%.0f (%d points), middle %.1f; it stands at %.0f" % (name, min(zs), max(zs), len(zs), (min(zs) + max(zs)) / 2, place[2]) if zs else name + ": NO GROUND FOUND")


def look(world, out):
    A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    box = change_map(world)
    b = bench_place()
    bench = A.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.ToolBench"), V(*b[:3]), R(yaw=b[3]))
    heaps = [c for c in box.get_components_by_class(unreal.StaticMeshComponent) if c.get_name().startswith("Heap")]

    def fill(steps):
        for c, k, n in zip(sorted(heaps, key=lambda c: KINDS.index(c.get_name()[4:])), KINDS, steps):
            c.set_static_mesh(unreal.load_asset(PROPS + "/SM_QuotaPile_%s_%d" % (k, n)) if n else None)
            c.set_visibility(n > 0)
    for act in (box, bench):                                                       # does anything else stand in it?
        for a in A.get_all_level_actors():
            o, e = a.get_actor_bounds(True)
            p, q = act.get_actor_bounds(True)
            if a not in (box, bench) and max(e.x, e.y) < 1500 and e.x > 0 and all(abs(getattr(o, k) - getattr(p, k)) < getattr(e, k) + getattr(q, k) for k in "xyz"):
                say("%s: box touches the box of %s" % (act.get_actor_label(), a.get_actor_label()))
    if opt.get("sun"):                                                             # pitch,yaw of the light as IslandAtmosphereController turns it
        for a in A.get_all_level_actors():
            if isinstance(a, unreal.DirectionalLight) and a.light_component.intensity > 0.5:
                a.set_actor_rotation(R(pitch=float(opt["sun"].split(",")[0]), yaw=float(opt["sun"].split(",")[1])), False)
    if opt.get("night"):
        for a in A.get_all_level_actors():
            if isinstance(a, unreal.DirectionalLight):                             # as IslandAtmosphereController has it at night
                moon = a.actor_has_tag("MoonLight")
                a.light_component.set_intensity(1.55 if moon else 0.0)
                a.set_actor_rotation(R(pitch=-44, yaw=130) if moon else R(pitch=16, yaw=25), False)
                say("light %s" % a.get_actor_label())
            if isinstance(a, unreal.SkyLight):
                a.light_component.set_intensity(0.26)
    cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    rt = RL.create_render_target2d(world, 1440, 800, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    full = (3, 3, 3, 3)
    shots = (("road", (1900, -13700, 590), (3000, -14350, 480), 78, full), ("yard", (2250, -14200, 585), (3000, -14330, 480), 100, full),
             ("stand", (2650, -14380, 575), (2750, -14810, 500), 85, full), ("stand_near", (2700, -14580, 575), (2760, -14800, 460), 95, full),
             ("stand_half", (2900, -14420, 575), (2750, -14810, 490), 80, (1, 2, 1, 2)), ("stand_empty", (2560, -14480, 575), (2750, -14810, 490), 85, (0, 0, 0, 0)),
             ("bench", (2660, -13820, 575), (2960, -13930, 490), 80, full), ("bench_road", (2380, -13800, 585), (2960, -13930, 480), 70, full),
             ("from_entry", (3130, -14330, 575), (2650, -14600, 470), 100, full), ("stand_back", (2500, -15150, 600), (2750, -14810, 480), 80, full),
             ("bench_back", (3280, -13700, 600), (2960, -13930, 480), 75, full), ("top", (2800, -14300, 1900), (2801, -14300, 0), 70, full))
    only = opt.get("shots", "").split(",") if opt.get("shots") else None
    for name, eye, to, fov, steps in shots:
        if only and name not in only:
            continue
        fill(steps)
        cap.set_actor_location_and_rotation(V(*eye), M.find_look_at_rotation(V(*eye), V(*to)), False, False)
        c.fov_angle = fov
        for _ in range(6):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            c.capture_scene()
        RL.export_render_target(world, rt, out, name + ".png")
        say("picture " + name)
    ground(world, "stand", STAND, FLOOR["stand"], [box, bench])                    # the world answers traces only after it has been drawn
    ground(world, "bench", b, FLOOR["bench"], [box, bench])


def main():
    if "import" in sys.argv[1:]:
        do_import()
        return
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if "map" in sys.argv[1:]:
        change_map(world)
        say("saved %s" % unreal.EditorLoadingAndSavingUtils.save_map(world, MAP))
    elif "look" in sys.argv[1:]:
        look(world, opt["out"])


main()

"""
G-46: the daily cave (cage, cart, scale) takes the place of the old block mine under the hall of the volcano.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_daily_cave_g46.py"

Can run again: it finds its own actor by its label. Saves Map_Island_Main and Map_Cave_Interior.
"""
import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
HALL = unreal.Vector(-1800, 3700, 260)                                             # middle of the shaft on the hall's floor
RISE = 800                                                                          # FDailyCaveLayout::StationZ
LABEL = "K3_DailyCave"
SECOND_ARCH = "Cave_TimberArch_2b"
GONE = ("K1_MineElevator_", "K1_VoxelMineGrid_", "K1_MineLayerLight_", "CaveMinecart", "Cave_Rail_Hall_2")
# actor of the hall: what changes (the station's deck reaches 6.4 m from the shaft towards the entrance)
HALL_PROPS = {
    "Cave_TimberArch_2": dict(at=(-1800, 3600, 260), scale=(1.0, 1.0, 1.12)),       # over the taller cage; carries the winch together with a second one
    "Cave_Rail_Hall_1": dict(at=(-1800, 2776, 260), scale=(0.93, 1.0, 1.0)),       # ends at the deck
    "Cave_Rail_Hall_3": dict(at=(-1800, 4145, 260)),
    "Cave_RockPillar_3": dict(at=(-1290, 3720, 260)),
    "Cave_CrateStack_5": dict(at=(-1330, 4000, 260)),
    "Cave_FloorBoulders_3": dict(at=(-1100, 3420, 260)),
    "Cave_FloorBoulders_4": dict(at=(-1190, 3640, 260)),
}
# the cave is wider than the old shaft: no sea water inside x -5600..2000, y -3600..11200 (all of it is land, 3 m and more over the sea)
X0, X1, Y0, Y1, FAR = -5600.0, 2000.0, -3600.0, 11200.0, 150000.0
SEA = {"SeaWater_West": (-FAR, X0, -FAR, FAR), "SeaWater_East": (X1, FAR, -FAR, FAR), "SeaWater_South": (X0, X1, -FAR, Y0), "SeaWater_North": (X0, X1, Y1, FAR)}


def log(m):
    unreal.log_warning("VV [G46] " + m)


unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
packages = {}
seen = set()
cave = None
for a in sub.get_all_level_actors():
    label = a.get_actor_label()
    if label == LABEL:
        cave = a
        continue
    if label.startswith(GONE):
        packages[a.get_outermost().get_name()] = a.get_outermost()
        log("removed %s (%s)" % (label, a.get_class().get_name()))
        sub.destroy_actor(a)
        continue
    if label == SECOND_ARCH:
        seen.add(label)
    if label == "Cave_TimberArch_2":
        arch = a
    if label in HALL_PROPS:
        a.modify()
        want = HALL_PROPS[label]
        if "at" in want:
            a.set_actor_location(unreal.Vector(*want["at"]), False, True)
        if "scale" in want:
            a.set_actor_scale3d(unreal.Vector(*want["scale"]))
        packages[a.get_outermost().get_name()] = a.get_outermost()
        seen.add(label)
    if label in SEA:
        a.modify()
        x0, x1, y0, y1 = SEA[label]
        a.set_actor_location(unreal.Vector((x0 + x1) / 2, (y0 + y1) / 2, a.get_actor_location().z), False, True)
        box = a.get_editor_property("water_box")
        box.modify()
        box.set_box_extent(unreal.Vector((x1 - x0) / 2, (y1 - y0) / 2, box.get_unscaled_box_extent().z), False)
        seen.add(label)
if SECOND_ARCH not in seen:
    b = sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(-1800, 3800, 260), arch.get_actor_rotation())    # copying the first one crashes the commandlet
    b.set_actor_label(SECOND_ARCH)
    b.set_folder_path("WorkZones/Mine")
    b.set_actor_scale3d(arch.get_actor_scale3d())
    old, new = arch.static_mesh_component, b.static_mesh_component
    new.set_static_mesh(old.static_mesh)
    for k in ("ld_max_draw_distance", "cast_shadow"):
        new.set_editor_property(k, old.get_editor_property(k))
    packages[b.get_outermost().get_name()] = b.get_outermost()
    log("second timber frame in %s" % b.get_outermost().get_name())
missing = (set(HALL_PROPS) | set(SEA)) - seen
if missing:
    raise RuntimeError("not found: %s" % sorted(missing))
if not cave:
    cave = sub.spawn_actor_from_class(unreal.DailyCave, HALL, unreal.Rotator(0, 0, 0))
    cave.set_actor_label(LABEL)
    cave.set_folder_path("WorkZones/Mine")
cave.modify()
cave.set_actor_location_and_rotation(HALL - unreal.Vector(0, 0, RISE), unreal.Rotator(roll=0, pitch=0, yaw=-90), False, True)   # the cage opens towards the entrance
cave.set_editor_property("station_in_room", True)
cave.set_editor_property("elevator_skips_day", False)
packages[cave.get_outermost().get_name()] = cave.get_outermost()
log("cave at %s in %s" % (cave.get_actor_location(), cave.get_outermost().get_name()))
log("saved %s: %s" % (sorted(packages), unreal.EditorLoadingAndSavingUtils.save_packages(list(packages.values()), False)))

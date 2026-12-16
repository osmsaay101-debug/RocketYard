"""
F4-06: real sea water for Map_Island_Main.

The sea is four ASeaWaterVolume boxes whose top is the ocean surface (Z=65, the Ocean_Water plane). Together they
cover the whole sea except one dry pocket in the middle of the island: the volcano mine, the cave and the secret
passage, which go below sea level but are not water. Every water check in the game (fishing bobber, fish flopping
back to the sea, oxygen, the ambience) asks USeaWaterLibrary, which reads these boxes.

The script also checks that the dry pocket is inland: it samples the ground along the pocket's border and logs the
lowest point, which must be above the sea surface (otherwise real sea would be left out).

Re-running it is safe: earlier SeaWater_* actors are removed first.
Run as a commandlet:
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/place_sea_water_volumes.py
"""
import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
SURFACE_Z = 65.0
BOTTOM_Z = -3000.0
FAR = 150000.0
# The dry pocket (mine shaft and rooms, cave tunnel and chambers, the secret passage to the crater)
POCKET = (-3600.0, 0.0, 0.0, 11200.0)  # x0, x1, y0, y1
FOLDER = "Water"
V = unreal.Vector


def log(msg):
    unreal.log_warning("VV [SEAWATER] " + msg)


def boxes():
    x0, x1, y0, y1 = POCKET
    return {
        "SeaWater_West": (-FAR, x0, -FAR, FAR),
        "SeaWater_East": (x1, FAR, -FAR, FAR),
        "SeaWater_South": (x0, x1, -FAR, y0),
        "SeaWater_North": (x0, x1, y1, FAR),
    }


def ground_z(world, x, y):
    hit = unreal.SystemLibrary.line_trace_single(world, V(x, y, 4000), V(x, y, -2000), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 False, [], unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else None


def run():
    ls = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ac = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ls.load_level(MAP)
    for a in ac.get_all_level_actors():
        if a.get_actor_label().startswith("SeaWater_"):
            ac.destroy_actor(a)
    cls = unreal.load_class(None, "/Script/RocketYard.SeaWaterVolume")
    for name, (x0, x1, y0, y1) in boxes().items():
        c = V((x0 + x1) / 2, (y0 + y1) / 2, (SURFACE_Z + BOTTOM_Z) / 2)
        a = ac.spawn_actor_from_class(cls, c, unreal.Rotator(0, 0, 0))
        a.set_actor_label(name)
        a.set_folder_path(FOLDER)
        box = a.get_editor_property("water_box")
        box.set_box_extent(V((x1 - x0) / 2, (y1 - y0) / 2, (SURFACE_Z - BOTTOM_Z) / 2), False)
        log("%s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (name, x0, x1, y0, y1, BOTTOM_Z, SURFACE_Z))

    world = unreal.EditorLevelLibrary.get_editor_world()
    x0, x1, y0, y1 = POCKET
    lowest = None
    n = 0
    for i in range(41):
        f = i / 40.0
        for (x, y) in ((x0 + (x1 - x0) * f, y0), (x0 + (x1 - x0) * f, y1), (x0, y0 + (y1 - y0) * f), (x1, y0 + (y1 - y0) * f)):
            z = ground_z(world, x, y)
            n += 1
            if z is not None and (lowest is None or z < lowest[2]):
                lowest = (x, y, z)
    log("pocket border: %d samples, lowest ground %s (sea surface %.0f) -> %s" % (
        n, lowest, SURFACE_Z, "OK inland" if lowest and lowest[2] > SURFACE_Z else "CHECK: sea inside the pocket"))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("saved " + MAP)


run()

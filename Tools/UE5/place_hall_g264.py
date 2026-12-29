"""
G-264, G-266: the first hall of the mine. The elevator goes from the middle to the left side, everything else to the edges; a straight way runs from
the mouth through the middle to the tunnel at the back.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_mine_g37.py import SM_Cave_CentralHall SM_Cave_RailBend"
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_elevator_g45.py SM_CaveCage SM_CaveStation_Deck"
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_hall_g264.py"

Can run again: every place below is absolute. Saves the maps that hold the actors. The rack with the pick and the lamp: DT_ToolStands, row Mine.
"""
import unreal

MAP, ART = "/Game/Maps/Main/Map_Island_Main", "/Game/Art/Cave/"
FLOOR = 260.0
SHAFT = (-2490.0, 3712.0)                                                           # middle of the hole in the hall's floor (move_hall_shaft_g264.py)
RISE = 800.0                                                                        # FDailyCaveLayout::StationZ
WAY = (-2060.0, -1540.0)                                                            # x: free from the entrance to the tunnel (the tuktuk is 1.5 m wide)
# label: x, y, and the scale where it changes
PLACES = {
    "Cave_TimberArch_1": (-1799, 2690),
    "Cave_TimberArch_2": (-2490, 3612, (1.0, 1.16, 1.12)),                          # over the cage; carry the winch
    "Cave_TimberArch_2b": (-2490, 3812, (1.0, 1.16, 1.12)),
    "Cave_TimberArch_3": (-1799, 4720),
    "Cave_RockPillar_1": (-820, 2780), "Cave_RockPillar_2": (-2860, 2800), "Cave_RockPillar_3": (-760, 3640), "Cave_RockPillar_4": (-760, 4180), "Cave_RockPillar_5": (-2800, 4700),
    "Cave_Stalagmite_1": (-900, 3080), "Cave_Stalagmite_2": (-2870, 4280), "Cave_Stalagmite_3": (-2560, 4760), "Cave_Stalagmite_4": (-880, 3910),
    "Cave_FloorBoulders_1": (-900, 2930), "Cave_FloorBoulders_2": (-790, 3350), "Cave_FloorBoulders_3": (-2800, 4470), "Cave_FloorBoulders_4": (-700, 3060),
    "Cave_FloorBoulders_5": (-2850, 4080), "Cave_FloorBoulders_7": (-2400, 4790),
    "Cave_CrateStack_7": (-2440, 4600),
    "Cave_LanternPost_3": (-990, 3180), "Cave_LanternPost_4": (-2690, 2870), "Cave_LanternPost_5": (-2130, 4060), "Cave_LanternPost_6": (-920, 4060), "Cave_LanternPost_7": (-2600, 4420),
}
LAMP_Z = 495.0                                                                      # Cave_Light_n hangs at Cave_LanternPost_n
BEND = (-1800.0, 2497.0)                                                            # from here the rails turn towards the cage
X1, Y0, Y1, FAR = 2000.0, -3600.0, 11200.0, 150000.0                                # G-46: no sea water inside x X0..2000, y -3600..11200
X0 = -6150.0                                                                        # was -5600: the mine reaches 6.9 m further west now


def log(m):
    unreal.log_warning("VV [G264] " + m)


unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actors = {a.get_actor_label(): a for a in sub.get_all_level_actors()}
packages = {}


def move(label, x, y, z=FLOOR, yaw=None, scale=None):
    a = actors.get(label)
    if not a:
        raise RuntimeError("not found: " + label)
    a.modify()
    a.set_actor_location(unreal.Vector(x, y, z), False, True)
    if yaw is not None:
        a.set_actor_rotation(unreal.Rotator(roll=0, pitch=0, yaw=yaw), True)
    if scale:
        a.set_actor_scale3d(unreal.Vector(*scale))
    packages[a.get_outermost().get_name()] = a.get_outermost()
    return a


# the ground must be land all the way before the sea is taken away
sea = actors["SeaWater_West"]
box = sea.get_editor_property("water_box")
top = sea.get_actor_location().z + box.get_scaled_box_extent().z
low = []
for i in range(0, 23):
    for x in (-6150.0, -6000.0, -5800.0, -5600.0):
        y = min(Y0 + i * 700.0, Y1)
        hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 6000), unreal.Vector(x, y, -3000), unreal.TraceTypeQuery.ECC_VISIBILITY, True, [], unreal.DrawDebugTrace.NONE, False)
        # no answer = the west side of the volcano, which has no collision; its model lies 10 m and more over the sea there (measured in Blender)
        z = hit.to_tuple()[4].z if hit else 1000.0
        if z < top + 20.0:
            low.append((round(x), round(y), round(z)))
log("sea at %.0f; low ground: %s" % (top, low))
if low:
    log("the sea stays where it is")
else:
    for label, (x0, x1, y0, y1) in {"SeaWater_West": (-FAR, X0, -FAR, FAR), "SeaWater_South": (X0, X1, -FAR, Y0), "SeaWater_North": (X0, X1, Y1, FAR)}.items():
        a = actors[label]
        move(label, (x0 + x1) / 2, (y0 + y1) / 2, a.get_actor_location().z)
        box = a.get_editor_property("water_box")
        box.modify()
        box.set_box_extent(unreal.Vector((x1 - x0) / 2, (y1 - y0) / 2, box.get_unscaled_box_extent().z), False)

for label, p in PLACES.items():
    move(label, p[0], p[1], scale=p[2] if len(p) > 2 else None)
    if label.startswith("Cave_LanternPost_"):
        move(label.replace("LanternPost", "Light"), p[0], p[1], LAMP_Z)
move("K3_DailyCave", SHAFT[0], SHAFT[1], FLOOR - RISE, -91.0)                       # the cage opens towards the entrance
rail = move("Cave_Rail_Hall_1", BEND[0], BEND[1], FLOOR, 90.0, (1.0, 1.0, 1.0)).static_mesh_component
rail.set_static_mesh(unreal.load_asset(ART + "SM_Cave_RailBend"))
for label, a in actors.items():
    if label.startswith("Cave_Rail_"):                                             # they lie in the way of the tuktuk; nobody has to step onto a rail
        a.modify()
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        packages[a.get_outermost().get_name()] = a.get_outermost()

# what stands in the way, or in the cage
SOLID = {"StaticMeshActor", "SmeltingFurnace", "MineOreNode"}
for label, a in sorted(actors.items()):
    kind = a.get_class().get_name()
    if kind not in SOLID or label.startswith(("Cave_Rail_", "Cave_CentralHall", "Cave_TunnelWide", "Cave_TimberArch", "G34_", "Cave_Crystal", "Cave_Entrance", "Cave_Mouth", "Cave_Chamber")):
        continue
    o, e = a.get_actor_bounds(True)
    if o.y + e.y < 2400 or o.y - e.y > 5100 or o.z - e.z > 900 or o.z + e.z < 200:
        continue
    if o.x + e.x > WAY[0] and o.x - e.x < WAY[1]:
        log("IN THE WAY: %s x %.0f..%.0f y %.0f..%.0f" % (label, o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y))
    if o.x + e.x > -2790 and o.x - e.x < -2190 and o.y + e.y > 3542 and o.y - e.y < 3882:
        log("IN THE CAGE: %s x %.0f..%.0f y %.0f..%.0f" % (label, o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y))
log("saved %s: %s" % (sorted(packages), unreal.EditorLoadingAndSavingUtils.save_packages(list(packages.values()), False)))

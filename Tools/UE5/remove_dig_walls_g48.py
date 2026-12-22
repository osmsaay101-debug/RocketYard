"""
G-48: takes the seven diggable walls out of the volcano's rooms and sets the plain rock walls of the crystal chamber.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/remove_dig_walls_g48.py"

Can run again. Opens and saves only Map_Cave_Interior (the level streamed into the main map).
"""
import unreal

LEVEL, MESH, LABEL = "/Game/Maps/TestMaps/Map_Cave_Interior", "/Game/Art/Cave/SM_Cave_ChamberWalls", "Cave_ChamberWalls"


def log(m):
    unreal.log_warning("VV [G48] " + m)


unreal.EditorLoadingAndSavingUtils.load_map(LEVEL)
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
room = wall = None
for a in sub.get_all_level_actors():
    if isinstance(a, unreal.CaveCarvableWall):
        log("removed %s" % a.get_actor_label())
        sub.destroy_actor(a)
    elif a.get_actor_label() == "Cave_CrystalChamber":
        room = a
    elif a.get_actor_label() == LABEL:
        wall = a
if not wall:
    wall = sub.spawn_actor_from_class(unreal.StaticMeshActor, room.get_actor_location(), room.get_actor_rotation())
    wall.set_actor_label(LABEL)
    wall.set_folder_path(room.get_folder_path())
wall.modify()
wall.set_actor_transform(room.get_actor_transform(), False, True)
old, new = room.static_mesh_component, wall.static_mesh_component
new.set_static_mesh(unreal.load_asset(MESH))
new.set_mobility(old.get_editor_property("mobility"))
for k in ("ld_max_draw_distance", "cast_shadow"):
    new.set_editor_property(k, old.get_editor_property(k))
new.set_collision_profile_name(old.get_collision_profile_name())
log("wall at %s, collision %s" % (wall.get_actor_location(), new.get_collision_profile_name()))
log("saved %s: %s" % (LEVEL, unreal.EditorLoadingAndSavingUtils.save_packages([wall.get_outermost()], False)))

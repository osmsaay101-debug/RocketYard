"""
G-298: the lamp in the farm hut. The lantern itself is part of SM_Farm_Shed (build_workzones_g35_farm.py, Shed); here is only its light.
It carries no "NightLamp" tag: the hut has no window worth the name, so it must burn by day too. No shadows, a short reach, gone from far away.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_places_g298.py"
Can run again: an old light of the same name goes first. Saves Map_Island_Main.
"""
import unreal

V = unreal.Vector
MAP = "/Game/Maps/Main/Map_Island_Main"
NAME, SHED = "WorkFarm_ShedLight", "SM_Farm_Shed"
SPOT = V(-150, 0, 228)          # in the hut's own space, below the lantern's glass
POWER, REACH = 900.0, 620.0


def log(m):
    unreal.log_warning("VV [G298] " + m)


unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
shed = None
for a in sub.get_all_level_actors():
    c = a.get_component_by_class(unreal.StaticMeshComponent) if isinstance(a, unreal.StaticMeshActor) else None
    if a.get_actor_label() == NAME:
        sub.destroy_actor(a)
    elif c and c.static_mesh and c.static_mesh.get_name() == SHED:
        shed = a
at = unreal.MathLibrary.transform_location(shed.get_actor_transform(), SPOT)
lamp = sub.spawn_actor_from_class(unreal.PointLight, at)
lamp.set_actor_label(NAME)
lamp.set_folder_path(shed.get_folder_path())
c = lamp.point_light_component
c.set_mobility(unreal.ComponentMobility.MOVABLE)
for k, v in (("intensity_units", unreal.LightUnits.CANDELAS), ("light_color", unreal.Color(r=255, g=186, b=112, a=255)), ("intensity", POWER / 100.0), ("attenuation_radius", REACH),
             ("source_radius", 5.0), ("cast_shadows", False), ("specular_scale", 0.25), ("max_draw_distance", 4000.0), ("max_distance_fade_range", 800.0)):
    c.set_editor_property(k, v)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
log("%s at %s, level %s, map saved: %s" % (NAME, at, lamp.get_outermost().get_name(), unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)))

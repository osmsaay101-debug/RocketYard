"""G-53: the new rocket on the map. ARocketSiteBase brings the scrap rocket, its pad and its lamps itself, so the old models
(SM_Rocket_Flyer, SM_Rocket_LaunchPad) go, and the site stands where the console is instead of at the map's origin.

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -nullrhi -script="<this file>"
"""
import unreal

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sites = 0
for a in actors.get_all_level_actors():
    if isinstance(a, unreal.StaticMeshActor):
        m = a.static_mesh_component.static_mesh
        if m and m.get_name() in ("SM_Rocket_Flyer", "SM_Rocket_LaunchPad"):
            unreal.log_warning("G53 removed %s (%s)" % (a.get_actor_label(), m.get_name()))
            actors.destroy_actor(a)
    elif isinstance(a, unreal.RocketSiteBase):
        a.set_actor_location_and_rotation(unreal.Vector(-1800, 9560, 120), unreal.Rotator(yaw=-90), False, True)
        sites += 1
unreal.log_warning("G53 sites %d saved %s" % (sites, unreal.EditorLoadingAndSavingUtils.save_current_level()))

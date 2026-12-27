"""
G-216: the silo's floor in Map_Island_Main without the old scaffolds and machines (SM_RocketSilo_Floor, Tools/Blender/build_rocket_delivery_g216.py).
Only the mesh of the actor RocketSilo_Workshop is changed. Can run again.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_rocket_floor_g216.py"
"""
import unreal

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
floor, n = unreal.load_asset("/Game/Art/RocketSilo/SM_RocketSilo_Floor"), 0
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if a.get_actor_label() == "RocketSilo_Workshop":
        c = a.static_mesh_component
        unreal.log_warning("VV was %s, profile %s, overrides %d" % (c.static_mesh.get_name(), c.get_collision_profile_name(), len(c.get_editor_property("override_materials"))))
        if c.static_mesh != floor:
            a.modify()
            c.set_static_mesh(floor)
            c.set_editor_property("override_materials", [])
            n += 1
unreal.log_warning("VV changed %d, saved %s" % (n, unreal.EditorLoadingAndSavingUtils.save_current_level() if n else "-"))

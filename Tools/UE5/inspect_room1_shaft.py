import unreal

def run():
    ls = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ac = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ls.load_level("/Game/Maps/TestMaps/Map_Cave_Interior")
    for a in ac.get_all_level_actors():
        lbl = a.get_actor_label()
        loc = a.get_actor_location()
        rot = a.get_actor_rotation()
        sc = a.get_actor_scale3d()
        sm_name = None
        smc = a.get_component_by_class(unreal.StaticMeshComponent)
        if smc and smc.static_mesh:
            sm_name = smc.static_mesh.get_name()
        # Print anything near local X=2900 (Room 1 center) or CentralHall
        if (sm_name and "CentralHall" in sm_name) or (abs(loc.x - 2900.0) < 900.0 and abs(loc.y) < 900.0):
            print(f"[CAVE_R1] {lbl} mesh={sm_name} loc=({loc.x:.0f},{loc.y:.0f},{loc.z:.0f}) rot=({rot.roll:.0f},{rot.pitch:.0f},{rot.yaw:.0f}) sc=({sc.x:.2f},{sc.y:.2f},{sc.z:.2f})")

if __name__ == "__main__":
    run()

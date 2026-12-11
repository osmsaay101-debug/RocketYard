import unreal

def run():
    ls = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ac = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ls.load_level("/Game/Maps/Main/Map_Island_Main")
    for a in ac.get_all_level_actors():
        lbl = a.get_actor_label()
        if any(k in lbl.lower() for k in ("ocean", "water", "sea")):
            loc = a.get_actor_location()
            sc = a.get_actor_scale3d()
            smc = a.get_component_by_class(unreal.StaticMeshComponent)
            sm = smc.static_mesh.get_path_name() if (smc and smc.static_mesh) else None
            print(f"[OCEAN] {lbl} cls={a.get_class().get_name()} loc=({loc.x:.0f},{loc.y:.0f},{loc.z:.0f}) sc=({sc.x:.1f},{sc.y:.1f},{sc.z:.1f}) sm={sm}")

if __name__ == "__main__":
    run()

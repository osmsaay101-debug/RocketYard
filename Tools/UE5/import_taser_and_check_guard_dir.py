import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    # 1) Import SM_Tool_Taser
    taser_fbx = os.path.join(CONTENT_DIR, "Art", "Tools", "SM_Tool_Taser.fbx")
    t = unreal.AssetImportTask()
    t.filename = taser_fbx
    t.destination_path = "/Game/Art/Tools"
    t.destination_name = "SM_Tool_Taser"
    t.replace_existing = True
    t.automated = True
    t.save = False
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_animations = False
    opts.import_materials = True
    opts.import_textures = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    t.options = opts
    asset_tools.import_asset_tasks([t])

    sm = unreal.EditorAssetLibrary.load_asset("/Game/Art/Tools/SM_Tool_Taser")
    if sm:
        unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
        print(f"[TASER_UE5_OK] {sm.get_path_name()} bounds={sm.get_bounding_box()}")

    # 2) Import SFX_Guard_Taser
    sfx_wav = os.path.join(CONTENT_DIR, "Audio", "Environment", "SFX_Guard_Taser.wav")
    st = unreal.AssetImportTask()
    st.filename = sfx_wav
    st.destination_path = "/Game/Audio/Environment"
    st.destination_name = "SFX_Guard_Taser"
    st.replace_existing = True
    st.automated = True
    st.save = True
    asset_tools.import_asset_tasks([st])
    sfx = unreal.EditorAssetLibrary.load_asset("/Game/Audio/Environment/SFX_Guard_Taser")
    if sfx:
        unreal.EditorAssetLibrary.save_asset(sfx.get_path_name(), only_if_is_dirty=False)
        print(f"[TASER_SFX_UE5_OK] {sfx.get_path_name()}")

    # 3) Diagnose Guard's current RelativeRotation on Map_Island_Main + SK_Guard_AccuRIG forward axis!
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sys = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sys.load_level("/Game/Maps/Main/Map_Island_Main")
    for a in actor_sys.get_all_level_actors():
        if a.get_class().get_name() == "AI_GuardPatrol":
            smc = a.get_component_by_class(unreal.SkeletalMeshComponent)
            r = smc.get_relative_rotation()
            # Check world-space bone positions of foot_l vs ball_l when actor rot=0
            f_loc = smc.get_socket_location("foot_l")
            b_loc = smc.get_socket_location("ball_l")
            d = b_loc - f_loc
            print(f"[GUARD_DIR] {a.get_actor_label()}: actorRot={a.get_actor_rotation()} meshRelRot=(roll={r.roll:.1f}, pitch={r.pitch:.1f}, yaw={r.yaw:.1f}) foot->ball=({d.x:.1f},{d.y:.1f},{d.z:.1f})")
            break


if __name__ == "__main__":
    run()

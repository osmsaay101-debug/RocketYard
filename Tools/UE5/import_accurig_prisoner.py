import os
import unreal

ACC_DIR = os.path.join(unreal.Paths.project_content_dir(), "Art", "Characters", "AccuRIG")
UE_ACC = "/Game/Art/Characters/AccuRIG"


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = unreal.EditorAssetLibrary.load_asset("/Game/Art/Characters/Rigged/M_SK_Prisoner_V2")

    # 1) Import AccuRIG 118-bone UE5 SkeletalMesh
    sk_fbx = os.path.join(ACC_DIR, "SK_Prisoner_AccuRIG.fbx")
    t = unreal.AssetImportTask()
    t.filename = sk_fbx
    t.destination_path = UE_ACC
    t.destination_name = "SK_Prisoner_AccuRIG"
    t.replace_existing = True
    t.automated = True
    t.save = False
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    opts.create_physics_asset = True
    t.options = opts
    asset_tools.import_asset_tasks([t])

    sk = unreal.EditorAssetLibrary.load_asset(f"{UE_ACC}/SK_Prisoner_AccuRIG")
    if not sk:
        raise RuntimeError("Failed to import SK_Prisoner_AccuRIG")

    if mat:
        old_mats = list(sk.get_editor_property("materials") or [])
        new_mats = []
        for om in old_mats:
            s = unreal.SkeletalMaterial()
            s.set_editor_property("material_interface", mat)
            s.set_editor_property("material_slot_name", om.get_editor_property("material_slot_name"))
            new_mats.append(s)
        sk.set_editor_property("materials", new_mats)
        sk.modify()
    unreal.EditorAssetLibrary.save_asset(sk.get_path_name(), only_if_is_dirty=False)

    skeleton = sk.get_editor_property("skeleton")
    if skeleton:
        unreal.EditorAssetLibrary.save_asset(skeleton.get_path_name(), only_if_is_dirty=False)

    # 2) Import Idle, Walk, Run, Jump, Carry & Shove Animations onto SK_Prisoner_AccuRIG_Skeleton
    imported = []
    for suffix in ("Idle", "Walk", "Run", "Jump", "Carry", "Shove"):
        anim_name = f"Anim_Prisoner_AccuRIG_{suffix}"
        anim_fbx = os.path.join(ACC_DIR, f"{anim_name}.fbx")
        if not os.path.exists(anim_fbx):
            continue
        at = unreal.AssetImportTask()
        at.filename = anim_fbx
        at.destination_path = UE_ACC
        at.destination_name = anim_name
        at.replace_existing = True
        at.automated = True
        at.save = False
        aopts = unreal.FbxImportUI()
        aopts.import_mesh = False
        aopts.import_as_skeletal = False
        aopts.import_animations = True
        aopts.import_materials = False
        aopts.import_textures = False
        aopts.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        aopts.skeleton = skeleton
        at.options = aopts
        asset_tools.import_asset_tasks([at])

        a_obj = unreal.EditorAssetLibrary.load_asset(f"{UE_ACC}/{anim_name}")
        if a_obj:
            unreal.EditorAssetLibrary.save_asset(a_obj.get_path_name(), only_if_is_dirty=False)
            imported.append(anim_name)

    slot0 = sk.get_editor_property("materials")[0].get_editor_property("material_interface")
    print(f"[ACCURIG_UE5_OK] SK_Prisoner_AccuRIG (mat={slot0.get_name() if slot0 else None}) + {len(imported)} anims ({imported}) saved!")


if __name__ == "__main__":
    run()

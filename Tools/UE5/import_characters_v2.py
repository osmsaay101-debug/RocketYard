import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
RIGGED_DIR = os.path.join(CONTENT_DIR, "Art", "Characters", "Rigged")
TEX_DIR = os.path.join(CONTENT_DIR, "Art", "Characters", "Textures")

UE_RIGGED = "/Game/Art/Characters/Rigged"
UE_TEX = "/Game/Art/Characters/Textures"

CHARS = [
    ("SK_Prisoner_V2", "Anim_Prisoner_V2"),
    ("SK_Guard_V2",    "Anim_Guard_V2"),
]


def import_textures(asset_tools):
    tasks = []
    for sk_name, _ in CHARS:
        for tag in ("BaseColor", "ORM", "Normal"):
            p = os.path.join(TEX_DIR, f"T_{sk_name}_{tag}.png")
            if not os.path.exists(p):
                continue
            t = unreal.AssetImportTask()
            t.filename = p
            t.destination_path = UE_TEX
            t.destination_name = f"T_{sk_name}_{tag}"
            t.replace_existing = True
            t.automated = True
            t.save = False
            tasks.append(t)
    if tasks:
        asset_tools.import_asset_tasks(tasks)

    for sk_name, _ in CHARS:
        bc = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{sk_name}_BaseColor")
        if bc:
            bc.set_editor_property("srgb", True)
            unreal.EditorAssetLibrary.save_asset(bc.get_path_name(), only_if_is_dirty=False)
        orm = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{sk_name}_ORM")
        if orm:
            orm.set_editor_property("srgb", False)
            orm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            unreal.EditorAssetLibrary.save_asset(orm.get_path_name(), only_if_is_dirty=False)
        nrm = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{sk_name}_Normal")
        if nrm:
            nrm.set_editor_property("srgb", False)
            nrm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            unreal.EditorAssetLibrary.save_asset(nrm.get_path_name(), only_if_is_dirty=False)


def build_pbr_mat(asset_tools, mat_factory, mel, sk_name):
    mat_name = f"M_{sk_name}"
    mat_path = f"{UE_RIGGED}/{mat_name}"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if mat:
        # Already exists (may be referenced by C++ CDO) -> just ensure flags & recompile!
        mat.set_editor_property("two_sided", True)
        mat.set_editor_property("used_with_skeletal_mesh", True)
        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(mat_path, only_if_is_dirty=False)
        return mat

    mat = asset_tools.create_asset(mat_name, UE_RIGGED, unreal.Material, mat_factory)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    bc = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{sk_name}_BaseColor")
    orm = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{sk_name}_ORM")
    nrm = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{sk_name}_Normal")

    if bc:
        n_bc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -200)
        n_bc.texture = bc
        mel.connect_material_property(n_bc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    if orm:
        n_orm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 60)
        n_orm.texture = orm
        n_orm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
        mel.connect_material_property(n_orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(n_orm, "B", unreal.MaterialProperty.MP_METALLIC)
    if nrm:
        n_nrm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 320)
        n_nrm.texture = nrm
        n_nrm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_property(n_nrm, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat_path, only_if_is_dirty=False)
    return mat


def import_skeletal_and_anims(asset_tools, sk_name, anim_prefix, mat):
    # 1) Import SkeletalMesh
    sk_fbx = os.path.join(RIGGED_DIR, f"{sk_name}.fbx")
    t = unreal.AssetImportTask()
    t.filename = sk_fbx
    t.destination_path = UE_RIGGED
    t.destination_name = sk_name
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

    sk = unreal.EditorAssetLibrary.load_asset(f"{UE_RIGGED}/{sk_name}")
    if not sk:
        raise RuntimeError(f"Failed to import SkeletalMesh {sk_name}")

    # Assign our clean PBR material properly by rebuilding the FSkeletalMaterial array!
    if mat:
        old_mats = list(sk.get_editor_property("materials") or [])
        new_mats = []
        if old_mats:
            for om in old_mats:
                sm_slot = unreal.SkeletalMaterial()
                sm_slot.set_editor_property("material_interface", mat)
                sm_slot.set_editor_property("material_slot_name", om.get_editor_property("material_slot_name"))
                new_mats.append(sm_slot)
        else:
            sm_slot = unreal.SkeletalMaterial()
            sm_slot.set_editor_property("material_interface", mat)
            new_mats.append(sm_slot)
        sk.set_editor_property("materials", new_mats)
        sk.modify()
    unreal.EditorAssetLibrary.save_asset(sk.get_path_name(), only_if_is_dirty=False)

    skeleton = sk.get_editor_property("skeleton")
    if skeleton:
        unreal.EditorAssetLibrary.save_asset(skeleton.get_path_name(), only_if_is_dirty=False)

    # 2) Import Idle / Walk / Run AnimSequences bound to this skeleton
    imported_anims = []
    for anim_suffix in ("Idle", "Walk", "Run"):
        anim_name = f"{anim_prefix}_{anim_suffix}"
        anim_fbx = os.path.join(RIGGED_DIR, f"{anim_name}.fbx")
        if not os.path.exists(anim_fbx):
            continue
        at = unreal.AssetImportTask()
        at.filename = anim_fbx
        at.destination_path = UE_RIGGED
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

        a_asset = unreal.EditorAssetLibrary.load_asset(f"{UE_RIGGED}/{anim_name}")
        if a_asset:
            unreal.EditorAssetLibrary.save_asset(a_asset.get_path_name(), only_if_is_dirty=False)
            imported_anims.append(anim_name)

    print(f"[UE5_CHAR_OK] {sk_name} + Skeleton + {len(imported_anims)} anims ({imported_anims}) + {mat.get_name()} saved!")


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary

    import_textures(asset_tools)
    for sk_name, anim_prefix in CHARS:
        mat = build_pbr_mat(asset_tools, mat_factory, mel, sk_name)
        import_skeletal_and_anims(asset_tools, sk_name, anim_prefix, mat)

    print("[UE5_CHARS_ALL_DONE] Slim Prisoner V2 & Chubby Guard V2 ready in /Game/Art/Characters/Rigged/")


if __name__ == "__main__":
    run()

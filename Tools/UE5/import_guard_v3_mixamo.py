"""Import watertight SK_Guard_V3_Clean, baked 2K PBR textures, M_SK_Guard_V3 material,
and In-Place Mixamo Idle / Walk / Run animations into UE5.
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
RIG_DIR = os.path.join(CONTENT_DIR, "Art", "Characters", "Rigged")
TEX_DIR = os.path.join(CONTENT_DIR, "Art", "Characters", "Textures")
UE_RIG = "/Game/Art/Characters/Rigged"
UE_TEX = "/Game/Art/Characters/Textures"


def import_tex(asset_tools, name, srgb=True):
    p = os.path.join(TEX_DIR, f"{name}.png")
    t = unreal.AssetImportTask()
    t.filename = p
    t.destination_path = UE_TEX
    t.destination_name = name
    t.replace_existing = True
    t.automated = True
    t.save = False
    asset_tools.import_asset_tasks([t])
    tex = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/{name}")
    if tex:
        tex.set_editor_property("srgb", srgb)
        if not srgb and "Normal" in name:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
    return tex


def build_material(bc, nm, orm):
    mat_path = f"{UE_RIG}/M_SK_Guard_V3"
    if unreal.EditorAssetLibrary.does_asset_exist(mat_path):
        unreal.EditorAssetLibrary.delete_asset(mat_path)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset("M_SK_Guard_V3", UE_RIG, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary

    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("b_used_with_skeletal_mesh", True) if hasattr(mat, "b_used_with_skeletal_mesh") else None
    try:
        mat.set_editor_property("used_with_skeletal_mesh", True)
    except Exception:
        pass

    if bc:
        n_bc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -180)
        n_bc.texture = bc
        mel.connect_material_property(n_bc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    if nm:
        n_nm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 80)
        n_nm.texture = nm
        n_nm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_property(n_nm, "RGB", unreal.MaterialProperty.MP_NORMAL)
    if orm:
        n_orm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 320)
        n_orm.texture = orm
        n_orm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        mel.connect_material_property(n_orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
        mel.connect_material_property(n_orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(n_orm, "B", unreal.MaterialProperty.MP_METALLIC)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    return mat


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    # 1) Import 2K PBR baked textures & build M_SK_Guard_V3
    bc = import_tex(asset_tools, "T_SK_Guard_V3_BaseColor", srgb=True)
    nm = import_tex(asset_tools, "T_SK_Guard_V3_Normal", srgb=False)
    orm = import_tex(asset_tools, "T_SK_Guard_V3_ORM", srgb=False)
    mat = build_material(bc, nm, orm)

    # 2) Import SK_Guard_V3_Clean SkeletalMesh
    sk_fbx = os.path.join(RIG_DIR, "SK_Guard_V3_Clean.fbx")
    t = unreal.AssetImportTask()
    t.filename = sk_fbx
    t.destination_path = UE_RIG
    t.destination_name = "SK_Guard_V3_Clean"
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

    sk = unreal.EditorAssetLibrary.load_asset(f"{UE_RIG}/SK_Guard_V3_Clean")
    if not sk:
        raise RuntimeError("Failed to import SK_Guard_V3_Clean")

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

    # 3) Import Idle, Walk (Strut Walking), Run (Fast Run), Trip & StandUp onto SK_Guard_V3_Clean_Skeleton
    imported = []
    for suffix in ("Idle", "Walk", "Run", "Trip", "StandUp"):
        anim_name = f"Anim_Guard_V3_{suffix}"
        anim_fbx = os.path.join(RIG_DIR, f"{anim_name}.fbx")
        if not os.path.exists(anim_fbx):
            continue
        at = unreal.AssetImportTask()
        at.filename = anim_fbx
        at.destination_path = UE_RIG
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

        a_obj = unreal.EditorAssetLibrary.load_asset(f"{UE_RIG}/{anim_name}")
        if a_obj:
            unreal.EditorAssetLibrary.save_asset(a_obj.get_path_name(), only_if_is_dirty=False)
            imported.append(anim_name)

    slot0 = sk.get_editor_property("materials")[0].get_editor_property("material_interface")
    print(f"[GUARD_V3_UE5_OK] SK_Guard_V3_Clean (mat={slot0.get_name() if slot0 else None}) + {len(imported)} anims ({imported}) saved!")


if __name__ == "__main__":
    run()

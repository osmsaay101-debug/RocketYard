"""Headless UE 5.8 importer for Rocket Cabin Interior, Chair (+ Blue/Green Materials), ControlConsole, and ToiletChair."""

import os
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
ROCKET_YARD_ART = os.path.join(_RY_ROOT, "SourceArt", r"Art")
INTERIOR_SRC = os.path.join(ROCKET_YARD_ART, "Rocket", "Interior")
INTERIOR_TEX = os.path.join(INTERIOR_SRC, "Textures")
PROPS_SRC = os.path.join(ROCKET_YARD_ART, "Props")

DEST_INTERIOR = "/Game/Art/Rocket/Interior"
DEST_PROPS = "/Game/Art/Props"


def ensure_dir(content_path: str) -> None:
    if not unreal.EditorAssetLibrary.does_directory_exist(content_path):
        unreal.EditorAssetLibrary.make_directory(content_path)


def make_static_options(import_textures: bool = True) -> unreal.FbxImportUI:
    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = True
    ui.import_textures = import_textures
    ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    return ui


def import_fbx(asset_tools, fbx_path: str, dest_dir: str, asset_name: str, import_tex: bool) -> None:
    if not os.path.exists(fbx_path):
        unreal.log_error(f"[K3_CabinProps] Missing FBX: {fbx_path}")
        return
    t = unreal.AssetImportTask()
    t.filename = fbx_path
    t.destination_path = dest_dir
    t.destination_name = asset_name
    t.replace_existing = True
    t.automated = True
    t.save = True
    t.options = make_static_options(import_tex)
    asset_tools.import_asset_tasks([t])


def import_texture(asset_tools, png_path: str, dest_dir: str, tex_name: str) -> unreal.Texture2D | None:
    if not os.path.exists(png_path):
        unreal.log_error(f"[K3_CabinProps] Missing PNG: {png_path}")
        return None
    t = unreal.AssetImportTask()
    t.filename = png_path
    t.destination_path = dest_dir
    t.destination_name = tex_name
    t.replace_existing = True
    t.automated = True
    t.save = True
    asset_tools.import_asset_tasks([t])
    return unreal.EditorAssetLibrary.load_asset(f"{dest_dir}/{tex_name}")


def create_chair_variant_material(
    asset_tools,
    mat_name: str,
    dest_dir: str,
    base_tex: unreal.Texture2D,
    normal_tex: unreal.Texture2D | None,
) -> None:
    mat_path = f"{dest_dir}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(mat_path):
        unreal.EditorAssetLibrary.delete_asset(mat_path)

    mat_factory = unreal.MaterialFactoryNew()
    mat = asset_tools.create_asset(mat_name, dest_dir, unreal.Material, mat_factory)
    mel = unreal.MaterialEditingLibrary

    bc_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -160)
    bc_node.texture = base_tex
    bc_node.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
    mel.connect_material_property(bc_node, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    if normal_tex is not None:
        n_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 140)
        n_node.texture = normal_tex
        n_node.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_property(n_node, "RGB", unreal.MaterialProperty.MP_NORMAL)

    rough_node = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 40)
    rough_node.set_editor_property("r", 0.58)
    mel.connect_material_property(rough_node, "", unreal.MaterialProperty.MP_ROUGHNESS)

    metal_node = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, -40)
    metal_node.set_editor_property("r", 0.12)
    mel.connect_material_property(metal_node, "", unreal.MaterialProperty.MP_METALLIC)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log_warning(f"[K3_CabinProps] Created variant material {mat_path}")


def run_import() -> None:
    ensure_dir(DEST_INTERIOR)
    ensure_dir(DEST_PROPS)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    # 1. Cabin shell, Chair (single mesh), and Control Console
    import_fbx(asset_tools, os.path.join(INTERIOR_SRC, "SM_Rocket_CabinInterior.fbx"), DEST_INTERIOR, "SM_Rocket_CabinInterior", False)
    import_fbx(asset_tools, os.path.join(INTERIOR_SRC, "SM_Cabin_Chair.fbx"), DEST_INTERIOR, "SM_Cabin_Chair", True)
    import_fbx(asset_tools, os.path.join(INTERIOR_SRC, "SM_Cabin_ControlConsole.fbx"), DEST_INTERIOR, "SM_Cabin_ControlConsole", True)

    # 2. Blue & Green Chair Texture Variants + Materials sharing SM_Cabin_Chair mesh
    tex_blue = import_texture(asset_tools, os.path.join(INTERIOR_TEX, "T_SM_Cabin_Chair_Blue_BaseColor.png"), DEST_INTERIOR, "T_SM_Cabin_Chair_Blue_BaseColor")
    tex_green = import_texture(asset_tools, os.path.join(INTERIOR_TEX, "T_SM_Cabin_Chair_Green_BaseColor.png"), DEST_INTERIOR, "T_SM_Cabin_Chair_Green_BaseColor")
    tex_normal = unreal.EditorAssetLibrary.load_asset(f"{DEST_INTERIOR}/T_SM_Cabin_Chair_Normal")

    if tex_blue is not None:
        create_chair_variant_material(asset_tools, "M_SM_Cabin_Chair_Blue", DEST_INTERIOR, tex_blue, tex_normal)
    if tex_green is not None:
        create_chair_variant_material(asset_tools, "M_SM_Cabin_Chair_Green", DEST_INTERIOR, tex_green, tex_normal)

    # 3. Toilet Chair prop
    import_fbx(asset_tools, os.path.join(PROPS_SRC, "SM_Toilet_Chair.fbx"), DEST_PROPS, "SM_Toilet_Chair", True)

    unreal.EditorAssetLibrary.save_directory(DEST_INTERIOR, only_if_is_dirty=False, recursive=True)
    unreal.EditorAssetLibrary.save_directory(DEST_PROPS, only_if_is_dirty=False, recursive=True)

    for folder in (DEST_INTERIOR, DEST_PROPS):
        assets = unreal.EditorAssetLibrary.list_assets(folder, recursive=False, include_folder=False)
        unreal.log_warning(f"[K3_CabinProps] {folder}: {len(assets)} assets")
        for ap in assets:
            unreal.log_warning(f"  - {ap}")


if __name__ == "__main__":
    run_import()

import os
import unreal

TOOLS_DIR = os.path.join(unreal.Paths.project_content_dir(), "Art", "Tools")
TEX_DIR = os.path.join(TOOLS_DIR, "Textures")
UE_TOOLS = "/Game/Art/Tools"
UE_TEX = "/Game/Art/Tools/Textures"

TOOL_NAMES = [
    "SM_Tool_Flashlight",
    "SM_Tool_Hoe",
    "SM_Tool_FishingRod",
    "SM_Tool_PickAxe",
]


def import_textures(asset_tools):
    tasks = []
    for name in TOOL_NAMES:
        for tag in ("BaseColor", "ORM", "Normal"):
            png_path = os.path.join(TEX_DIR, f"T_{name}_{tag}.png")
            if not os.path.exists(png_path):
                continue
            t = unreal.AssetImportTask()
            t.filename = png_path
            t.destination_path = UE_TEX
            t.destination_name = f"T_{name}_{tag}"
            t.replace_existing = True
            t.automated = True
            t.save = False
            tasks.append(t)
    if tasks:
        asset_tools.import_asset_tasks(tasks)

    # Configure sRGB & Compression properly (ORM=Linear/Masks, Normal=Normalmap)
    for name in TOOL_NAMES:
        bc = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{name}_BaseColor")
        if bc:
            bc.set_editor_property("srgb", True)
            unreal.EditorAssetLibrary.save_asset(bc.get_path_name(), only_if_is_dirty=False)

        orm = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{name}_ORM")
        if orm:
            orm.set_editor_property("srgb", False)
            orm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            unreal.EditorAssetLibrary.save_asset(orm.get_path_name(), only_if_is_dirty=False)

        nrm = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{name}_Normal")
        if nrm:
            nrm.set_editor_property("srgb", False)
            nrm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            unreal.EditorAssetLibrary.save_asset(nrm.get_path_name(), only_if_is_dirty=False)


def build_pbr_material(asset_tools, mat_factory, mel, name):
    mat_name = f"M_{name}"
    mat_path = f"{UE_TOOLS}/{mat_name}"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if not mat:
        mat = asset_tools.create_asset(mat_name, UE_TOOLS, unreal.Material, mat_factory)
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", True)

    bc = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{name}_BaseColor")
    orm = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{name}_ORM")
    nrm = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/T_{name}_Normal")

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


def import_meshes(asset_tools, mat_map):
    tasks = []
    for name in TOOL_NAMES:
        fbx_path = os.path.join(TOOLS_DIR, f"{name}.fbx")
        if not os.path.exists(fbx_path):
            continue
        t = unreal.AssetImportTask()
        t.filename = fbx_path
        t.destination_path = UE_TOOLS
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        t.options = opts
        tasks.append(t)
    if tasks:
        asset_tools.import_asset_tasks(tasks)

    for name in TOOL_NAMES:
        sm = unreal.EditorAssetLibrary.load_asset(f"{UE_TOOLS}/{name}")
        mat = mat_map.get(name)
        if sm and mat:
            sm.set_material(0, mat)
            unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
            print(f"[UE5_TOOL_OK] {name} imported + PBR material {mat.get_name()} assigned & saved!")


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary

    import_textures(asset_tools)
    mat_map = {name: build_pbr_material(asset_tools, mat_factory, mel, name) for name in TOOL_NAMES}
    import_meshes(asset_tools, mat_map)
    print("[UE5_TOOLS_ALL_DONE] All 4 hand tools ready in /Game/Art/Tools/")


if __name__ == "__main__":
    run()

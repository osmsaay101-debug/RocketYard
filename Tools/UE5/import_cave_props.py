"""
Rocket Yard - Cave Props & Dig Blocks UE5 Importer
Imports all 12 stylized Hurda-Pop PBR assets into /Game/Art/CaveProps/
Does NOT touch Map_Island_Main.umap or any C++ files!
"""

import os
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
CAVE_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\CaveProps")
TEX_DISK  = os.path.join(CAVE_DISK, "Textures")
DEST_UE   = "/Game/Art/CaveProps"
TEX_UE    = f"{DEST_UE}/Textures"
MAT_UE    = f"{DEST_UE}/Materials"

MAT_SPECS = {
    "M_Cave_Dirt":         ("Cave_Dirt",         0.00, 0.00),
    "M_Cave_Rock":         ("Cave_Rock",         0.00, 0.00),
    "M_Cave_Bedrock":      ("Cave_Bedrock",      0.12, 0.00),
    "M_Cave_IronOre":      ("Cave_IronOre",      0.78, 0.00),
    "M_Cave_Gold":         ("Cave_Gold",         0.94, 0.00),
    "M_Cave_Diamond":      ("Cave_Diamond",      0.10, 0.45),
    "M_Cave_FoolsDiamond": ("Cave_FoolsDiamond", 0.05, 0.04),
    "M_Cave_RedMetal":     ("Cave_RedMetal",     0.42, 0.00),
    "M_Cave_GasTank":      ("Cave_GasTank",      0.45, 0.00),
    "M_Cave_OilCan":       ("Cave_OilCan",       0.52, 0.00),
    "M_Cave_TealMetal":    ("Cave_TealMetal",    0.38, 0.00),
    "M_Cave_DirtySteel":   ("Cave_DirtySteel",   0.82, 0.00),
}

MESH_MATS = {
    "SM_Cave_DigBlock_Dirt":    ["M_Cave_Dirt"],
    "SM_Cave_DigBlock_Rock":    ["M_Cave_Rock"],
    "SM_Cave_DigBlock_Bedrock": ["M_Cave_Bedrock"],
    "SM_Ore_IronChunk":         ["M_Cave_Rock", "M_Cave_IronOre"],
    "SM_Ore_GoldNugget":        ["M_Cave_Gold"],
    "SM_Ore_DiamondCluster":    ["M_Cave_Bedrock", "M_Cave_Diamond"],
    "SM_Prop_FoolsDiamond":     ["M_Cave_Bedrock", "M_Cave_FoolsDiamond"],
    "SM_Prop_RustyAirhorn":     ["M_Cave_RedMetal", "M_Cave_DirtySteel", "M_Cave_Gold"],
    "SM_Prop_HeliumCanister":   ["M_Cave_GasTank", "M_Cave_DirtySteel", "M_Cave_Gold", "M_Cave_RedMetal"],
    "SM_Prop_SlipperyOilCan":   ["M_Cave_OilCan", "M_Cave_DirtySteel", "M_Cave_Gold"],
    "SM_Prop_OldPrisonRadio":   ["M_Cave_TealMetal", "M_Cave_DirtySteel", "M_Cave_Gold", "M_Cave_RedMetal"],
    "SM_Prop_GoldenTooth":      ["M_Cave_Gold", "M_Cave_IronOre"],
}


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary

    # 1) Import all 36 1024px PBR textures
    tex_tasks = []
    for fname in sorted(os.listdir(TEX_DISK)):
        if not fname.lower().endswith(".png"):
            continue
        tname = os.path.splitext(fname)[0]
        tt = unreal.AssetImportTask()
        tt.filename = os.path.join(TEX_DISK, fname)
        tt.destination_path = TEX_UE
        tt.destination_name = tname
        tt.replace_existing = True
        tt.automated = True
        tt.save = False
        tex_tasks.append(tt)
    if tex_tasks:
        asset_tools.import_asset_tasks(tex_tasks)
    print(f"[CAVE] Imported {len(tex_tasks)} PBR textures into {TEX_UE}")

    # 2) Build all 12 PBR Materials
    built_mats = {}
    for mat_name, (prefix, metallic, emissive) in MAT_SPECS.items():
        bc_tex = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/T_{prefix}_BaseColor")
        rg_tex = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/T_{prefix}_Roughness")
        nm_tex = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/T_{prefix}_Normal")

        if rg_tex:
            rg_tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
            rg_tex.set_editor_property("srgb", False)
        if nm_tex:
            nm_tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            nm_tex.set_editor_property("srgb", False)

        mat_full = f"{MAT_UE}/{mat_name}"
        if unreal.EditorAssetLibrary.does_asset_exist(mat_full):
            unreal.EditorAssetLibrary.delete_asset(mat_full)
        mat = asset_tools.create_asset(mat_name, MAT_UE, unreal.Material, mat_factory)

        if bc_tex:
            bc_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -240)
            bc_n.texture = bc_tex
            mel.connect_material_property(bc_n, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
            if emissive > 0.0:
                em_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, -140)
                em_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, -80)
                em_c.set_editor_property("r", emissive)
                mel.connect_material_expressions(bc_n, "RGB", em_mul, "A")
                mel.connect_material_expressions(em_c, "", em_mul, "B")
                mel.connect_material_property(em_mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

        m_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 20)
        m_c.set_editor_property("r", metallic)
        mel.connect_material_property(m_c, "", unreal.MaterialProperty.MP_METALLIC)

        if rg_tex:
            rg_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 120)
            rg_n.texture = rg_tex
            rg_n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
            mel.connect_material_property(rg_n, "R", unreal.MaterialProperty.MP_ROUGHNESS)

        if nm_tex:
            nm_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 340)
            nm_n.texture = nm_tex
            nm_n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
            mel.connect_material_property(nm_n, "RGB", unreal.MaterialProperty.MP_NORMAL)

        mel.recompile_material(mat)
        built_mats[mat_name] = mat
    print(f"[CAVE] Built {len(built_mats)} PBR materials in {MAT_UE}")

    # 3) Import all 12 FBX meshes & bind materials
    for mesh_name, mat_list in MESH_MATS.items():
        fbx_path = os.path.join(CAVE_DISK, f"{mesh_name}.fbx")
        t = unreal.AssetImportTask()
        t.filename = fbx_path
        t.destination_path = DEST_UE
        t.destination_name = mesh_name
        t.replace_existing = True
        t.automated = True
        t.save = False
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.generate_lightmap_u_vs = True
        opts.static_mesh_import_data.auto_generate_collision = True
        t.options = opts
        asset_tools.import_asset_tasks([t])

        sm = unreal.EditorAssetLibrary.load_asset(f"{DEST_UE}/{mesh_name}")
        slots = sm.get_editor_property("static_materials")
        for i in range(len(slots)):
            mkey = mat_list[min(i, len(mat_list) - 1)]
            sm.set_material(i, built_mats[mkey])
        print(f"[CAVE MESH OK] {DEST_UE}/{mesh_name} ({len(slots)} mat slots)")

    unreal.EditorAssetLibrary.save_directory(DEST_UE, only_if_is_dirty=False, recursive=True)
    print("=== All 12 Cave Props & Dig Blocks Imported & Saved OK! ===")


if __name__ == "__main__":
    run()

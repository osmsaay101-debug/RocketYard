"""Import seamless soil PBR textures, build M_MineSoil_PBR (TwoSided=True),
re-parent M_MineBlock_Dirt & update SM_MineBlock_Dirt, and re-import flush SM_MineElevator_FloorHatch.
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
DISK_DIR = os.path.join(CONTENT_DIR, "Art", "MineElevator")
TEX_DISK_DIR = os.path.join(DISK_DIR, "Textures")

UE_DIR = "/Game/Art/MineElevator"
UE_TEX = f"{UE_DIR}/Textures"


def import_tex(asset_tools, filename, dest_name, srgb=True, is_normal=False):
    src_path = os.path.join(TEX_DISK_DIR, filename)
    if not os.path.exists(src_path):
        raise RuntimeError(f"Missing texture file: {src_path}")

    t = unreal.AssetImportTask()
    t.filename = src_path
    t.destination_path = UE_TEX
    t.destination_name = dest_name
    t.replace_existing = True
    t.automated = True
    t.save = False
    asset_tools.import_asset_tasks([t])

    tex = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/{dest_name}")
    if not tex:
        raise RuntimeError(f"Failed to load imported texture {UE_TEX}/{dest_name}")
    tex.set_editor_property("srgb", srgb)
    if is_normal:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
    return tex


def build_soil_pbr_material(asset_tools, bc, nm, rough):
    pbr_path = f"{UE_DIR}/M_MineSoil_PBR"
    mat = unreal.EditorAssetLibrary.load_asset(pbr_path)
    if mat and not isinstance(mat, unreal.Material):
        unreal.EditorAssetLibrary.delete_asset(pbr_path)
        mat = None
    if not mat:
        mat = asset_tools.create_asset("M_MineSoil_PBR", UE_DIR, unreal.Material, unreal.MaterialFactoryNew())

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", True)

    n_bc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -200)
    n_bc.texture = bc
    mel.connect_material_property(n_bc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    n_nm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 40)
    n_nm.texture = nm
    n_nm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
    mel.connect_material_property(n_nm, "RGB", unreal.MaterialProperty.MP_NORMAL)

    n_rg = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 280)
    n_rg.texture = rough
    n_rg.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    mel.connect_material_property(n_rg, "R", unreal.MaterialProperty.MP_ROUGHNESS)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    print(f"[SOIL_PBR_OK] Built {mat.get_path_name()} two_sided={mat.get_editor_property('two_sided')}")

    # Re-parent legacy MaterialInstanceConstant M_MineBlock_Dirt so any map/BP refs inherit M_MineSoil_PBR!
    inst_path = f"{UE_DIR}/M_MineBlock_Dirt"
    inst = unreal.EditorAssetLibrary.load_asset(inst_path)
    if inst and isinstance(inst, unreal.MaterialInstanceConstant):
        mel.set_material_instance_parent(inst, mat)
        mel.update_material_instance(inst)
        unreal.EditorAssetLibrary.save_asset(inst.get_path_name(), only_if_is_dirty=False)
        print(f"[DIRT_INST_REPARENT_OK] {inst.get_path_name()} -> M_MineSoil_PBR")

    # Also apply M_MineSoil_PBR to SM_MineBlock_Dirt (BedrockWallISM floor/walls)
    sm_dirt = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/SM_MineBlock_Dirt")
    if sm_dirt:
        slots = sm_dirt.get_editor_property("static_materials")
        for i in range(len(slots)):
            sm_dirt.set_material(i, mat)
        unreal.EditorAssetLibrary.save_asset(sm_dirt.get_path_name(), only_if_is_dirty=False)
        print(f"[BEDROCK_SM_MAT_OK] SM_MineBlock_Dirt assigned M_MineSoil_PBR ({len(slots)} slots)")

    return mat


def reimport_hatch(asset_tools):
    hatch_task = unreal.AssetImportTask()
    hatch_task.filename = os.path.join(DISK_DIR, "SM_MineElevator_FloorHatch.fbx")
    hatch_task.destination_path = UE_DIR
    hatch_task.destination_name = "SM_MineElevator_FloorHatch"
    hatch_task.replace_existing = True
    hatch_task.automated = True
    hatch_task.save = False

    hatch_opts = unreal.FbxImportUI()
    hatch_opts.import_mesh = True
    hatch_opts.import_as_skeletal = False
    hatch_opts.import_animations = False
    hatch_opts.import_materials = False
    hatch_opts.import_textures = False
    hatch_opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    hatch_opts.static_mesh_import_data.combine_meshes = True
    hatch_opts.static_mesh_import_data.auto_generate_collision = True
    hatch_task.options = hatch_opts

    asset_tools.import_asset_tasks([hatch_task])

    sm_hatch = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/SM_MineElevator_FloorHatch")
    if not sm_hatch:
        raise RuntimeError("Failed to load SM_MineElevator_FloorHatch")

    cage_mat = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_MineElevator_Cage")
    steel_mat = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_Shaft_Steel") or cage_mat
    hazard_mat = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_Shaft_Hazard") or cage_mat

    h_slots = sm_hatch.get_editor_property("static_materials")
    for i, smat in enumerate(h_slots):
        slot_name = str(smat.get_editor_property("material_slot_name")).lower()
        mat_to_use = hazard_mat if ("hazard" in slot_name or i == 1) else steel_mat
        if mat_to_use:
            sm_hatch.set_material(i, mat_to_use)

    bs = sm_hatch.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        agg = bs.get_editor_property("agg_geom")
        if agg:
            for attr in ("sphere_elems", "sphyl_elems", "convex_elems"):
                if hasattr(agg, attr):
                    agg.set_editor_property(attr, [])
            box = unreal.KBoxElem()
            box.set_editor_property("center", unreal.Vector(71.0, 0.0, 3.0))
            box.set_editor_property("rotation", unreal.Rotator(0.0, 0.0, 0.0))
            box.set_editor_property("x", 142.0)
            box.set_editor_property("y", 142.0)
            box.set_editor_property("z", 6.5)
            agg.set_editor_property("box_elems", [box])
            bs.set_editor_property("agg_geom", agg)
        bs.modify()

    unreal.EditorAssetLibrary.save_asset(sm_hatch.get_path_name(), only_if_is_dirty=False)
    print(f"[HATCH_REIMPORT_OK] {sm_hatch.get_path_name()}")


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    bc = import_tex(asset_tools, "T_MineSoil_BaseColor.png", "T_MineSoil_BaseColor", True, False)
    nm = import_tex(asset_tools, "T_MineSoil_Normal.png", "T_MineSoil_Normal", False, True)
    rg = import_tex(asset_tools, "T_MineSoil_Roughness.png", "T_MineSoil_Roughness", False, False)
    build_soil_pbr_material(asset_tools, bc, nm, rg)
    reimport_hatch(asset_tools)


if __name__ == "__main__":
    run()

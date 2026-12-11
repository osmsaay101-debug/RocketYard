"""Import all 8 Mine Elevator & Modular Wooden Shaft meshes, 2K PBR cage textures,
M_MineElevator_Cage, M_Shaft_GhostPreview, and 3 Mine Elevator SFX into UE5.
"""

import os
import shutil
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
DISK_DIR = os.path.join(CONTENT_DIR, "Art", "MineElevator")
TEX_DISK_DIR = os.path.join(DISK_DIR, "Textures")
AUDIO_DISK_DIR = os.path.join(CONTENT_DIR, "Audio", "Environment")

UE_DIR = "/Game/Art/MineElevator"
UE_TEX = f"{UE_DIR}/Textures"
UE_AUDIO = "/Game/Audio/Environment"

TRIPO_TEX_SRC = r"C:\Users\Taha\Downloads\Compressed\elevator\tripo_convert_2c7ed99d-c2e6-44c4-aba5-c8dc399ed99d.fbm"


def import_tex(asset_tools, src_file, dest_name, srgb=True, is_normal=False):
    os.makedirs(TEX_DISK_DIR, exist_ok=True)
    ext = os.path.splitext(src_file)[1]
    local_copy = os.path.join(TEX_DISK_DIR, f"{dest_name}{ext}")
    shutil.copy2(src_file, local_copy)

    t = unreal.AssetImportTask()
    t.filename = local_copy
    t.destination_path = UE_TEX
    t.destination_name = dest_name
    t.replace_existing = True
    t.automated = True
    t.save = False
    asset_tools.import_asset_tasks([t])

    tex = unreal.EditorAssetLibrary.load_asset(f"{UE_TEX}/{dest_name}")
    if tex:
        tex.set_editor_property("srgb", srgb)
        if is_normal:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
    return tex


def build_cage_material(bc, nm, rough, metal):
    mat_path = f"{UE_DIR}/M_MineElevator_Cage"
    if unreal.EditorAssetLibrary.does_asset_exist(mat_path):
        unreal.EditorAssetLibrary.delete_asset(mat_path)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset("M_MineElevator_Cage", UE_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("two_sided", True)

    if bc:
        n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -200)
        n.texture = bc
        mel.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    if nm:
        n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 40)
        n.texture = nm
        n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
    if rough:
        n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 260)
        n.texture = rough
        n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        mel.connect_material_property(n, "R", unreal.MaterialProperty.MP_ROUGHNESS)
    if metal:
        n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 460)
        n.texture = metal
        n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        mel.connect_material_property(n, "R", unreal.MaterialProperty.MP_METALLIC)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    return mat


def build_ghost_material():
    """Translucent Rocket-Teal/Mustard preview material for unbuilt wooden shaft timber pieces."""
    mat_path = f"{UE_DIR}/M_Shaft_GhostPreview"
    if unreal.EditorAssetLibrary.does_asset_exist(mat_path):
        unreal.EditorAssetLibrary.delete_asset(mat_path)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset("M_Shaft_GhostPreview", UE_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)

    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -120)
    col.set_editor_property("constant", unreal.LinearColor(0.24, 0.72, 0.68, 1.0))  # Rocket Teal hologram tint
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 60)
    em.set_editor_property("constant", unreal.LinearColor(0.18, 0.55, 0.50, 1.0))
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    op = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 220)
    op.set_editor_property("r", 0.30)
    mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    return mat


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    # 1) Cage PBR Textures & Material (new 4-button elevator)
    bc = import_tex(asset_tools, os.path.join(TRIPO_TEX_SRC, "elevator_basecolor.jpg"), "T_MineCage_BaseColor", True, False)
    nm = import_tex(asset_tools, os.path.join(TRIPO_TEX_SRC, "elevator_normal.jpg"), "T_MineCage_Normal", False, True)
    rough = import_tex(asset_tools, os.path.join(TRIPO_TEX_SRC, "elevator_roughness.jpg"), "T_MineCage_Roughness", False, False)
    metal = import_tex(asset_tools, os.path.join(TRIPO_TEX_SRC, "elevator_metallic.jpg"), "T_MineCage_Metallic", False, False)
    cage_mat = build_cage_material(bc, nm, rough, metal)
    build_ghost_material()

    # 2) Import all 8 StaticMeshes
    mesh_specs = [
        # (name, import_mats, use_complex_collision)
        ("SM_MineElevator_Cage",  False, True),   # Walkable interior -> ComplexAsSimple!
        ("SM_MineWinch_Frame",    True,  True),
        ("SM_MineWinch_Pulley",   True,  False),
        ("SM_MineWinch_Cable",    True,  False),
        ("SM_ShaftTimber_Post",   True,  False),
        ("SM_ShaftTimber_Beam",   True,  False),
        ("SM_ShaftTimber_XBrace", True,  False),
        ("SM_ShaftTimber_Ladder",   True,  True),
        ("SM_ShaftRock_Plug",       True,  False),
        ("SM_MineBlock_Dirt",       True,  False),
        ("SM_MineBlock_Ore",        True,  False),
        ("SM_MineBlock_TimberFrame",True,  False),
        ("SM_Ocean_WithMineCutout", False, False),
        ("SM_ElevatorBtn_Up1",      True,  False),
        ("SM_ElevatorBtn_Down1",    True,  False),
        ("SM_ElevatorBtn_UpTop",    True,  False),
        ("SM_ElevatorBtn_DownBot",  True,  False),
    ]
    imported = []
    for name, imp_mats, complex_col in mesh_specs:
        fbx = os.path.join(DISK_DIR, f"{name}.fbx")
        t = unreal.AssetImportTask()
        t.filename = fbx
        t.destination_path = UE_DIR
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_animations = False
        opts.import_materials = imp_mats
        opts.import_textures = False
        opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.auto_generate_collision = (not complex_col)
        t.options = opts
        asset_tools.import_asset_tasks([t])

        sm = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/{name}")
        if sm:
            if name == "SM_MineElevator_Cage" and cage_mat:
                slots = sm.get_editor_property("static_materials")
                for i in range(len(slots)):
                    sm.set_material(i, cage_mat)
            if complex_col:
                bs = sm.get_editor_property("body_setup")
                if bs:
                    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            elif name in ("SM_MineBlock_Dirt", "SM_MineBlock_Ore"):
                # Exact 260x260x260cm simple Box collision while visual rock overlaps to 306cm for zero gaps!
                bs = sm.get_editor_property("body_setup")
                if bs:
                    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
                    agg = bs.get_editor_property("agg_geom")
                    if agg:
                        for attr in ("sphere_elems", "sphyl_elems", "convex_elems"):
                            if hasattr(agg, attr):
                                agg.set_editor_property(attr, [])
                        box = unreal.KBoxElem()
                        box.set_editor_property("center", unreal.Vector(0.0, 0.0, 0.0))
                        box.set_editor_property("rotation", unreal.Rotator(0.0, 0.0, 0.0))
                        box.set_editor_property("x", 260.0)
                        box.set_editor_property("y", 260.0)
                        box.set_editor_property("z", 260.0)
                        agg.set_editor_property("box_elems", [box])
                        bs.set_editor_property("agg_geom", agg)
                    bs.modify()
            unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
            imported.append(name)

    # 3) Import Mine Elevator & Rock Digging SFX
    sfx_ok = []
    for sfx_name in ("SFX_Mine_WinchMove", "SFX_Mine_TimberHammer", "SFX_Mine_ElevatorBell", "SFX_Mine_PickHit", "SFX_Mine_RockBreak"):
        wav = os.path.join(AUDIO_DISK_DIR, f"{sfx_name}.wav")
        if os.path.exists(wav):
            st = unreal.AssetImportTask()
            st.filename = wav
            st.destination_path = UE_AUDIO
            st.destination_name = sfx_name
            st.replace_existing = True
            st.automated = True
            st.save = True
            asset_tools.import_asset_tasks([st])
            sfx_ok.append(sfx_name)

    unreal.EditorAssetLibrary.save_directory(UE_DIR, only_if_is_dirty=False, recursive=True)
    print(f"[MINE_KIT_UE5_OK] {len(imported)} meshes ({imported}) + {len(sfx_ok)} SFX ({sfx_ok}) saved!")


if __name__ == "__main__":
    run()

"""
Import SK_ClubBartender + Anim_ClubBartender_Idle + 2K PBR textures/material
(with used_with_skeletal_mesh=True) into /Game/Art/Characters/ClubBartender/
and place Dorm_Boat_StripClub_Bartender dead-center inside the 1.12m bartender
standing aisle behind the VIP Club Yacht bar in /Game/Maps/Main/Map_Island_Main.
"""
import os
import unreal

ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
EDITOR_ASSET = unreal.EditorAssetLibrary
MAT_EDIT = unreal.MaterialEditingLibrary

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
SRC_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\ClubBartender")
TEX_SRC = os.path.join(SRC_DIR, "Textures")

PKG_ROOT = "/Game/Art/Characters/ClubBartender"
PKG_TEX = f"{PKG_ROOT}/Textures"
MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def import_texture(filepath, dest_path, asset_name, srgb=True, is_normal=False):
    task = unreal.AssetImportTask()
    task.filename = filepath
    task.destination_path = dest_path
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    ASSET_TOOLS.import_asset_tasks([task])
    tex = unreal.load_asset(f"{dest_path}/{asset_name}")
    if tex:
        tex.set_editor_property("srgb", srgb)
        if is_normal:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        EDITOR_ASSET.save_loaded_asset(tex)
        unreal.log(f"[TEX] Imported {dest_path}/{asset_name}")
    return tex


def make_pbr_material(tex_bc, tex_m, tex_r, tex_n):
    mat_path = f"{PKG_ROOT}/M_ClubBartender_PBR"
    if EDITOR_ASSET.does_asset_exist(mat_path):
        mat = unreal.load_asset(mat_path)
        MAT_EDIT.delete_all_material_expressions(mat)
    else:
        mat = ASSET_TOOLS.create_asset("M_ClubBartender_PBR", PKG_ROOT, unreal.Material, unreal.MaterialFactoryNew())

    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    if tex_bc:
        n_bc = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -240)
        n_bc.texture = tex_bc
        n_bc.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
        MAT_EDIT.connect_material_property(n_bc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    if tex_m:
        n_m = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -20)
        n_m.texture = tex_m
        n_m.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        MAT_EDIT.connect_material_property(n_m, "R", unreal.MaterialProperty.MP_METALLIC)
    if tex_r:
        n_r = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 180)
        n_r.texture = tex_r
        n_r.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        MAT_EDIT.connect_material_property(n_r, "R", unreal.MaterialProperty.MP_ROUGHNESS)
    if tex_n:
        n_n = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 380)
        n_n.texture = tex_n
        n_n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        MAT_EDIT.connect_material_property(n_n, "RGB", unreal.MaterialProperty.MP_NORMAL)

    MAT_EDIT.recompile_material(mat)
    EDITOR_ASSET.save_loaded_asset(mat)
    unreal.log(f"[MAT] Built {mat_path} (used_with_skeletal_mesh=True)")
    return mat


def main():
    tex_bc = import_texture(os.path.join(TEX_SRC, "T_ClubBartender_BC.jpg"), PKG_TEX, "T_ClubBartender_BC", srgb=True)
    tex_m = import_texture(os.path.join(TEX_SRC, "T_ClubBartender_M.jpg"), PKG_TEX, "T_ClubBartender_M", srgb=False)
    tex_r = import_texture(os.path.join(TEX_SRC, "T_ClubBartender_R.jpg"), PKG_TEX, "T_ClubBartender_R", srgb=False)
    tex_n = import_texture(os.path.join(TEX_SRC, "T_ClubBartender_N.jpg"), PKG_TEX, "T_ClubBartender_N", srgb=False, is_normal=True)
    mat = make_pbr_material(tex_bc, tex_m, tex_r, tex_n)

    # Import SkeletalMesh
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = True
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    opts.skeletal_mesh_import_data.import_uniform_scale = 1.0
    opts.skeletal_mesh_import_data.convert_scene = True

    task = unreal.AssetImportTask()
    task.filename = os.path.join(SRC_DIR, "SK_ClubBartender.fbx")
    task.destination_path = PKG_ROOT
    task.destination_name = "SK_ClubBartender"
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = opts
    ASSET_TOOLS.import_asset_tasks([task])

    sk_mesh = unreal.load_asset(f"{PKG_ROOT}/SK_ClubBartender")
    if not sk_mesh:
        unreal.log_error("[ERR] Failed to import SK_ClubBartender!")
        return

    # Properly bind M_ClubBartender_PBR via fresh SkeletalMaterial entries
    new_mats = []
    for sm in list(sk_mesh.get_editor_property("materials")):
        nsm = unreal.SkeletalMaterial()
        nsm.set_editor_property("material_interface", mat)
        nsm.set_editor_property("material_slot_name", sm.get_editor_property("material_slot_name"))
        new_mats.append(nsm)
    sk_mesh.set_editor_property("materials", new_mats)
    EDITOR_ASSET.save_loaded_asset(sk_mesh)
    skeleton = sk_mesh.get_editor_property("skeleton")
    unreal.log(f"[SK] Imported SK_ClubBartender skeleton={skeleton.get_name() if skeleton else 'NONE'}")

    # Import Animation
    a_opts = unreal.FbxImportUI()
    a_opts.import_mesh = False
    a_opts.import_as_skeletal = False
    a_opts.import_animations = True
    a_opts.import_materials = False
    a_opts.import_textures = False
    a_opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
    a_opts.skeleton = skeleton
    a_opts.anim_sequence_import_data.import_uniform_scale = 1.0
    a_opts.anim_sequence_import_data.convert_scene = True

    a_task = unreal.AssetImportTask()
    a_task.filename = os.path.join(SRC_DIR, "Anim_ClubBartender_Idle.fbx")
    a_task.destination_path = PKG_ROOT
    a_task.destination_name = "Anim_ClubBartender_Idle"
    a_task.automated = True
    a_task.replace_existing = True
    a_task.save = True
    a_task.options = a_opts
    ASSET_TOOLS.import_asset_tasks([a_task])

    anim_seq = unreal.load_asset(f"{PKG_ROOT}/Anim_ClubBartender_Idle")
    if anim_seq:
        unreal.log(f"[ANIM] Imported Anim_ClubBartender_Idle len={anim_seq.get_play_length():.2f}s")

    # Place behind the VIP Club bar counter in Map_Island_Main!
    lvl_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    lvl_sub.load_level(MAP_PATH)

    for a in list(actor_sub.get_all_level_actors()):
        if a.get_actor_label() == "Dorm_Boat_StripClub_Bartender":
            actor_sub.destroy_actor(a)

    # Exact center of the 1.12m bartender standing aisle behind the VIP bar counter:
    # Yacht origin = (22350, -14090, -58), Aisle local = (-248, 0, +274) -> World = (22102, -14090, 216.0)
    bar_pos = unreal.Vector(22102.0, -14090.0, 216.0)
    rot = unreal.Rotator()
    rot.pitch = 0.0
    rot.yaw = -90.0  # Faces +X (straight over the bar counter toward the dance stage & VIP guests!)
    rot.roll = 0.0

    b_actor = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, bar_pos, rot)
    b_actor.set_actor_label("Dorm_Boat_StripClub_Bartender")
    smc = b_actor.skeletal_mesh_component
    smc.set_skinned_asset_and_update(sk_mesh)
    for i in range(max(1, smc.get_num_materials())):
        smc.set_material(i, mat)

    if anim_seq:
        smc.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        ad = smc.get_editor_property("animation_data")
        ad.set_editor_property("anim_to_play", anim_seq)
        ad.set_editor_property("saved_looping", True)
        ad.set_editor_property("saved_playing", True)
        ad.set_editor_property("saved_play_rate", 1.0)
        smc.set_editor_property("animation_data", ad)
        smc.override_animation_data(anim_seq, is_looping=True, is_playing=True, position=0.0, play_rate=1.0)

    smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    orig, ext = b_actor.get_actor_bounds(False)
    unreal.log(f"[PLACED] Dorm_Boat_StripClub_Bartender at ({bar_pos.x:.0f},{bar_pos.y:.0f},{bar_pos.z:.0f}) boundsZ=[{orig.z-ext.z:.0f}..{orig.z+ext.z:.0f}]")

    lvl_sub.save_current_level()
    unreal.log("[DONE] Map_Island_Main saved with animated VIP Club Bartender!")


if __name__ == "__main__":
    main()

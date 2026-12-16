"""
Import SK_ClubDancer (SkeletalMesh + Skeleton + 2K PBR textures/material) and
Anim_ClubDancer_PoleDance (603-frame seamless loop AnimSequence) into
/Game/Art/Characters/ClubDancer/ and place the animated dancing Showgirl
right on the VIP Club Yacht's circular dance stage pole in /Game/Maps/Main/Map_Island_Main.
"""
import os
import unreal

ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
EDITOR_ASSET = unreal.EditorAssetLibrary
MAT_EDIT = unreal.MaterialEditingLibrary

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
SRC_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\ClubDancer")
TEX_SRC = os.path.join(SRC_DIR, "Textures")

PKG_ROOT = "/Game/Art/Characters/ClubDancer"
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


def make_dancer_material(tex_bc, tex_m, tex_r, tex_n):
    mat_path = f"{PKG_ROOT}/M_ClubDancer_PBR"
    if EDITOR_ASSET.does_asset_exist(mat_path):
        mat = unreal.load_asset(mat_path)
        MAT_EDIT.delete_all_material_expressions(mat)
    else:
        mat = ASSET_TOOLS.create_asset("M_ClubDancer_PBR", PKG_ROOT, unreal.Material, unreal.MaterialFactoryNew())

    mat.set_editor_property("two_sided", True)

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
    unreal.log(f"[MAT] Built {mat_path}")
    return mat


def import_skeletal_mesh(fbx_path, dest_path, asset_name):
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
    task.filename = fbx_path
    task.destination_path = dest_path
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = opts
    ASSET_TOOLS.import_asset_tasks([task])

    sk = unreal.load_asset(f"{dest_path}/{asset_name}")
    if sk:
        skel = sk.get_editor_property("skeleton")
        b = sk.get_bounds()
        unreal.log(f"[SK] Imported {asset_name} skeleton={skel.get_name() if skel else 'NONE'} ext=({b.box_extent.x:.1f},{b.box_extent.y:.1f},{b.box_extent.z:.1f})cm")
    return sk


def import_animation(fbx_path, dest_path, asset_name, skeleton):
    opts = unreal.FbxImportUI()
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
    opts.skeleton = skeleton
    opts.anim_sequence_import_data.import_uniform_scale = 1.0
    opts.anim_sequence_import_data.convert_scene = True

    task = unreal.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = dest_path
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = opts
    ASSET_TOOLS.import_asset_tasks([task])

    anim = unreal.load_asset(f"{dest_path}/{asset_name}")
    if anim:
        unreal.log(f"[ANIM] Imported {asset_name} len={anim.get_play_length():.2f}s")
    return anim


def main():
    # 1. Textures & PBR Material
    tex_bc = import_texture(os.path.join(TEX_SRC, "T_ClubDancer_BC.jpg"), PKG_TEX, "T_ClubDancer_BC", srgb=True)
    tex_m = import_texture(os.path.join(TEX_SRC, "T_ClubDancer_M.jpg"), PKG_TEX, "T_ClubDancer_M", srgb=False)
    tex_r = import_texture(os.path.join(TEX_SRC, "T_ClubDancer_R.jpg"), PKG_TEX, "T_ClubDancer_R", srgb=False)
    tex_n = import_texture(os.path.join(TEX_SRC, "T_ClubDancer_N.jpg"), PKG_TEX, "T_ClubDancer_N", srgb=False, is_normal=True)
    mat = make_dancer_material(tex_bc, tex_m, tex_r, tex_n)

    # 2. Import SkeletalMesh + bind PBR material
    sk_mesh = import_skeletal_mesh(os.path.join(SRC_DIR, "SK_ClubDancer.fbx"), PKG_ROOT, "SK_ClubDancer")
    if not sk_mesh:
        unreal.log_error("[ERR] Failed to import SK_ClubDancer!")
        return

    mats = sk_mesh.get_editor_property("materials")
    for i in range(len(mats)):
        mats[i].set_editor_property("material_interface", mat)
    sk_mesh.set_editor_property("materials", mats)
    EDITOR_ASSET.save_loaded_asset(sk_mesh)

    skeleton = sk_mesh.get_editor_property("skeleton")

    # 3. Import 603-frame seamless loop Pole Dance AnimSequence
    anim_seq = import_animation(
        os.path.join(SRC_DIR, "Anim_ClubDancer_PoleDance.fbx"),
        PKG_ROOT,
        "Anim_ClubDancer_PoleDance",
        skeleton,
    )
    if not anim_seq:
        unreal.log_error("[ERR] Failed to import Anim_ClubDancer_PoleDance!")
        return

    # 4. Load Map_Island_Main and place the dancing Showgirl right on the Yacht Dance Pole!
    lvl_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    lvl_sub.load_level(MAP_PATH)

    for a in list(actor_sub.get_all_level_actors()):
        if a.get_actor_label() == "Dorm_Boat_StripClub_Dancer":
            actor_sub.destroy_actor(a)

    # Exact center of the circular illuminated stage & chrome dance pole on Dorm_Boat_StripClub:
    # Yacht origin = (22350, -14090, -58), Pole local = (+255, 0, +306.5) -> World = (22605, -14090, 248.5)
    pole_world = unreal.Vector(22605.0, -14090.0, 248.5)
    rot = unreal.Rotator()
    rot.pitch = 0.0
    rot.yaw = -90.0   # Face toward pier / boarding side so player sees her clearly walking up!
    rot.roll = 0.0

    dancer_actor = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, pole_world, rot)
    dancer_actor.set_actor_label("Dorm_Boat_StripClub_Dancer")
    smc = dancer_actor.skeletal_mesh_component
    smc.set_skinned_asset_and_update(sk_mesh)
    smc.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)

    anim_data = smc.get_editor_property("animation_data")
    anim_data.set_editor_property("anim_to_play", anim_seq)
    anim_data.set_editor_property("saved_looping", True)
    anim_data.set_editor_property("saved_playing", True)
    anim_data.set_editor_property("saved_play_rate", 1.0)
    smc.set_editor_property("animation_data", anim_data)

    # Also call play_animation so editor viewport previews immediately
    smc.override_animation_data(anim_seq, is_looping=True, is_playing=True, position=0.0, play_rate=1.0)
    smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

    orig, ext = dancer_actor.get_actor_bounds(False)
    unreal.log(f"[PLACED] Dorm_Boat_StripClub_Dancer at ({pole_world.x:.0f},{pole_world.y:.0f},{pole_world.z:.1f}) boundsZ=[{orig.z-ext.z:.0f}..{orig.z+ext.z:.0f}]")

    lvl_sub.save_current_level()
    unreal.log("[DONE] Map_Island_Main saved with animated VIP Club Dancer!")


if __name__ == "__main__":
    main()

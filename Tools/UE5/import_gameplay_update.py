"""Import the reaction clips and gameplay props built by Tools/Blender/build_reaction_anims.py and build_gameplay_props.py.
SM_SolitaryDoor has its own script: import_solitary_door_g301.py.

Run with the editor closed:
UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/import_gameplay_update.py
"""

import os
import unreal

LIB = unreal.EditorAssetLibrary
CONTENT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
RIG = "Art/Characters/Rigged"
PROPS = "Art/Props/Gameplay"
MATERIAL_DIRS = ("/Game/Art/DormIsland/Materials", "/Game/Art/Security")
CLIPS = {
    "SK_Prisoner_V3_Clean_Skeleton": [
        "Anim_Prisoner_V3_Tased_Fall", "Anim_Prisoner_V3_Tased_Loop", "Anim_Prisoner_V3_Tased_GetUp",
        "Anim_Prisoner_V3_HandsUp", "Anim_Prisoner_V3_ToolSwing"],
    "SK_Guard_V3_Clean_Skeleton": [
        "Anim_Guard_V3_Tase", "Anim_Guard_V3_Search", "Anim_Guard_V3_Point", "Anim_Guard_V3_Inspect", "Anim_Guard_V3_Watch"],
}
MESHES = ["SM_TradeCrate", "SM_QuotaBin", "SM_CashWad", "SM_WashedBarrel", "SM_ArmWrestleTable"]


def import_fbx(folder, name, skeleton=None):
    opts = unreal.FbxImportUI()
    opts.import_as_skeletal = opts.import_materials = opts.import_textures = False
    opts.import_mesh = skeleton is None
    opts.import_animations = skeleton is not None
    if skeleton:
        opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        opts.skeleton = skeleton
    else:
        opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.auto_generate_collision = False
    task = unreal.AssetImportTask()
    task.filename = os.path.join(CONTENT, folder, f"{name}.fbx")
    task.destination_path = f"/Game/{folder}"
    task.destination_name = name
    task.replace_existing = task.automated = True
    task.save = False
    task.options = opts
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = LIB.load_asset(f"/Game/{folder}/{name}")
    if not task.get_editor_property("imported_object_paths") or not asset:
        raise RuntimeError(f"Import failed: {name}")
    return asset


def find_material(slot):
    for folder in MATERIAL_DIRS:
        if LIB.does_asset_exist(f"{folder}/{slot}"):
            return LIB.load_asset(f"{folder}/{slot}")
    raise RuntimeError(f"No material for slot {slot}")


for skeleton_name, names in CLIPS.items():
    skeleton = LIB.load_asset(f"/Game/{RIG}/{skeleton_name}")
    for name in names:
        clip = import_fbx(RIG, name, skeleton)
        LIB.save_asset(f"/Game/{RIG}/{name}", only_if_is_dirty=False)
        unreal.log(f"VV [CLIP_OK] {name} {clip.get_play_length():.2f}s")

mesh_tools = unreal.EditorStaticMeshLibrary  # works in a commandlet, unlike the StaticMeshEditorSubsystem
for name in MESHES:
    mesh = import_fbx(PROPS, name)
    for i, slot in enumerate(mesh.static_materials):
        mesh.set_material(i, find_material(str(slot.material_slot_name)))
    mesh_tools.remove_collisions(mesh)
    mesh_tools.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
    # None of the props simulate physics, so the render mesh itself serves as collision
    mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    LIB.save_asset(f"/Game/{PROPS}/{name}", only_if_is_dirty=False)
    box = mesh.get_bounding_box()
    unreal.log(f"VV [PROP_OK] {name} {box.min.to_tuple()} {box.max.to_tuple()} slots={len(mesh.static_materials)}")

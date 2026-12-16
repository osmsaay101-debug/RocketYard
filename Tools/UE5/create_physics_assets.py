"""F3-05: capsule physics assets for the V3 characters (ragdoll and hit zones), assigned to their skeletal meshes.

UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/create_physics_assets.py
Creates PHYS_Prisoner_V3 and PHYS_Guard_V3 next to the meshes, replacing earlier versions.
"""
import unreal

RIG = "/Game/Art/Characters/Rigged"
lib = unreal.EditorAssetLibrary
sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)

for mesh_name, phys_name in (("SK_Prisoner_V3_Clean", "PHYS_Prisoner_V3"), ("SK_Guard_V3_Clean", "PHYS_Guard_V3")):
    mesh = lib.load_asset(f"{RIG}/{mesh_name}")
    target = f"{RIG}/{phys_name}"
    if lib.does_asset_exist(target):
        mesh.set_editor_property("physics_asset", None)
        lib.delete_asset(target)
    pa = sub.create_physics_asset(mesh, True)
    if not pa:
        raise RuntimeError(f"physics asset not created for {mesh_name}")
    made = pa.get_path_name().split(".")[0]
    if made != target:
        lib.rename_asset(made, target)
        pa = lib.load_asset(target)
    sub.assign_physics_asset(mesh, pa)
    lib.save_asset(target, only_if_is_dirty=False)
    lib.save_asset(f"{RIG}/{mesh_name}", only_if_is_dirty=False)
    unreal.log(f"VV [PHYS_OK] {phys_name} -> {mesh_name}: {lib.load_asset(f'{RIG}/{mesh_name}').get_editor_property('physics_asset').get_path_name()}")

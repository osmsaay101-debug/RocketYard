# G-88: the four-slot quota strip of the HUD and its fish picture.
#   in:  Content/UI/CustomHUD/T_CHUD_QuotaBar.png (528x57, a slot for each row of DT_DailyQuotas), T_CHUD_IconFish.png
#   run: UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_quota_strip_g88.py"
#   see: UnrealEditor RocketYard.uproject "-ExecutePythonScript=Tools/UE5/import_quota_strip_g88.py shot=<folder>" -RenderOffscreen -unattended
#        (a commandlet has no Slate) draws the HUD to <folder>/quota_*.png, each product with an amount of its own; imports nothing
import sys
import unreal

DEST = "/Game/UI/CustomHUD"
LIB = unreal.EditorAssetLibrary


def bring(name):
    task = unreal.AssetImportTask()
    for key, value in (("filename", unreal.Paths.project_content_dir() + "UI/CustomHUD/%s.png" % name), ("destination_path", DEST),
                       ("destination_name", name), ("automated", True), ("replace_existing", True), ("save", False)):
        task.set_editor_property(key, value)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = unreal.load_asset("%s/%s" % (DEST, name))
    for key, value in (("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI), ("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON),
                       ("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS), ("never_stream", True), ("srgb", True)):
        texture.set_editor_property(key, value)  # as every other picture of this HUD
    LIB.save_loaded_asset(texture, False)


def shoot(folder):
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    rows = unreal.DataTableFunctionLibrary
    table = unreal.load_asset("/Game/Data/DT_DailyQuotas")
    ids = [str(x) for x in rows.get_data_table_column_as_string(table, "ResourceId")]
    base = [int(x) for x in rows.get_data_table_column_as_string(table, "BaseTargetAmount")]
    unreal.log_warning("VV the quota asks for %s" % list(zip(ids, base)))
    for name, given in (("quota_some", [12, 7, 30, 4]), ("quota_big", [140, 65, 75, 60])):
        quotas = []
        for i, key in enumerate(ids):
            entry = unreal.ResourceQuotaEntry()
            entry.set_editor_property("resource_id", key)
            entry.set_editor_property("current_amount", given[i])
            entry.set_editor_property("target_amount", base[i] if name == "quota_some" else given[i] + 100)
            quotas.append(entry)
        quotas.reverse()  # every amount has to find its own slot, whatever the order
        unreal.log_warning("VV %s %s" % (name, unreal.RocketYardUIShot.capture_quotas(world, quotas, folder, name + ".png")))


shots = [arg[5:] for arg in sys.argv[1:] if arg.startswith("shot=")]
if shots:
    try:
        shoot(shots[0])
    finally:
        unreal.SystemLibrary.quit_editor()
else:
    for n in ("T_CHUD_QuotaBar", "T_CHUD_IconFish"):
        bring(n)

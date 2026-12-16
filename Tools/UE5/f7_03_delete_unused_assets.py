# F7-03/F7-04 - deletes the assets listed in Saved/AssetAudit/delete_list.json (made from audit_asset_references.py:
# nothing references them, no code path names them). Refuses any asset that something outside the list still references.
# UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<abs>/Tools/UE5/f7_03_delete_unused_assets.py" -unattended -nullrhi -nosplash
import json, os, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
LIST = os.path.join(ROOT, "Saved", "AssetAudit", "delete_list.json")
OUT = os.path.join(ROOT, "Saved", "AssetAudit", "delete_result.txt")
todo = json.load(open(LIST))
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.search_all_assets(True)
opt = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True,
                                            include_searchable_names=False, include_soft_management_references=True,
                                            include_hard_management_references=True)
lines, blocked = [], []
for p in todo:
    refs = [str(r) for r in (reg.get_referencers(p, opt) or []) if str(r) != p and str(r) not in todo]
    if refs:
        blocked.append(p)
        lines.append("BLOCKED %s  <- %s" % (p, refs[:3]))
deleted = 0
for p in todo:
    if p in blocked:
        continue
    if unreal.EditorAssetLibrary.does_asset_exist(p) and unreal.EditorAssetLibrary.delete_asset(p):
        deleted += 1
        lines.append("deleted " + p)
    else:
        lines.append("FAILED " + p)
# empty folders left behind
for folder in sorted({p.rsplit("/", 1)[0] for p in todo}, key=len, reverse=True):
    if unreal.EditorAssetLibrary.does_directory_exist(folder) and not unreal.EditorAssetLibrary.list_assets(folder, True, False):
        unreal.EditorAssetLibrary.delete_directory(folder)
        lines.append("removed empty folder " + folder)
lines.append("RESULT deleted %d / %d, blocked %d" % (deleted, len(todo), len(blocked)))
open(OUT, "w").write("\n".join(lines) + "\n")

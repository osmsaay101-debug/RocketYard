# F7-03 - loads every /Game asset and every map once; the commandlet log then shows any missing import
# ("Failed import", "Can't find file", "Missing") a deleted asset left behind. Writes Saved/AssetAudit/missing_check.txt.
import os, unreal
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.search_all_assets(True)
paths = sorted({str(a.package_name) for a in reg.get_assets_by_path("/Game", recursive=True)})
failed = []
for p in paths:
    if not unreal.EditorAssetLibrary.load_asset(p):
        failed.append(p)
open(os.path.join(ROOT, "Saved", "AssetAudit", "missing_check.txt"), "w").write(
    "loaded %d packages, failed %d\n%s\n" % (len(paths) - len(failed), len(failed), "\n".join(failed)))

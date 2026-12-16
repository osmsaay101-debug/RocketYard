# F7-03/F7-04 - lists every /Game asset nobody uses. Run as a commandlet:
#   UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/audit_asset_references.py" -unattended -nullrhi -nosplash
# An asset counts as used when another asset references it (hard or soft), or when its path appears in the C++ source,
# Config or Python tools (the game builds some paths at run time), or when it is a map. Writes Saved/AssetAudit/unreferenced.json
# with each unused asset, its class and the folder group. Redirectors are listed separately.
import json, os, re, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
OUT = os.path.join(ROOT, "Saved", "AssetAudit")
os.makedirs(OUT, exist_ok=True)

reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.search_all_assets(True)
assets = reg.get_assets_by_path("/Game", recursive=True)

# Paths written as text in code, config and tools: "/Game/Art/X/SM_Y.SM_Y", "/Game/Art/X/SM_Y" or a folder "/Game/Art/X/"
text_refs = set()
text_folders = set()
pat = re.compile(r"/Game/[A-Za-z0-9_/\-\.]+")
for top in ("Source", "Config", "Tools", "Plugins"):
    base = os.path.join(ROOT, top)
    for d, _, files in os.walk(base):
        if "Work" in d.split(os.sep) or "__pycache__" in d:
            continue
        for f in files:
            if not f.endswith((".cpp", ".h", ".ini", ".py", ".cs")):
                continue
            try:
                txt = open(os.path.join(d, f), encoding="utf-8", errors="ignore").read()
            except Exception:
                continue
            for m in pat.findall(txt):
                p = m.rstrip(".").split(".")[0]
                text_refs.add(p)
                text_folders.add(p.rstrip("/"))

deps_opt = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True,
                                                 include_searchable_names=False, include_soft_management_references=True,
                                                 include_hard_management_references=True)
unused, redirectors, used_by_text = [], [], 0
all_refs = {}
for a in assets:
    pkg = str(a.package_name)
    cls = str(a.asset_class_path.asset_name)
    if cls == "ObjectRedirector":
        redirectors.append(pkg)
        continue
    if cls in ("World", "MapBuildDataRegistry"):
        continue
    refs = reg.get_referencers(a.package_name, deps_opt) or []
    refs = [str(r) for r in refs if str(r) != pkg]
    all_refs[pkg] = {"class": cls, "referencers": refs, "in_text": pkg in text_refs}
    if refs:
        continue
    if pkg in text_refs or any(pkg.startswith(f + "/") for f in text_folders if f.count("/") >= 3 and f not in text_refs):
        used_by_text += 1
        continue
    parts = pkg.split("/")
    unused.append({"package": pkg, "class": cls, "group": "/".join(parts[2:4]) if len(parts) > 3 else parts[2]})

groups = {}
for u in unused:
    groups[u["group"]] = groups.get(u["group"], 0) + 1
json.dump(all_refs, open(os.path.join(OUT, "referencers.json"), "w"), indent=1)
json.dump({"unused": unused, "redirectors": redirectors, "groups": groups, "assets": len(assets), "used_only_by_text": used_by_text},
          open(os.path.join(OUT, "unreferenced.json"), "w"), indent=1)
unreal.log("RYAUDIT assets=%d unused=%d redirectors=%d text-only=%d groups=%s" % (len(assets), len(unused), len(redirectors), used_by_text,
                                                                                 sorted(groups.items(), key=lambda x: -x[1])[:15]))

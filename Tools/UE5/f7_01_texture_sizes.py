# F7-01 - no texture is built larger than 2048: every /Game texture whose source is over 2048 gets MaxTextureSize 2048
# (the source file stays, so it can go back up later). Run with --check to only report.
# UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<abs>/Tools/UE5/f7_01_texture_sizes.py [--check]" -unattended -nullrhi -nosplash
import os, sys, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
CHECK = "--check" in " ".join(sys.argv)
LIMIT = 2048
EAL = unreal.EditorAssetLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.search_all_assets(True)


def built_size(t):
    """the size the texture is cooked at: the source size, mips dropped for LODBias and until MaxTextureSize fits
    (a null-RHI commandlet builds no resource, so blueprint_get_size_x gives the source size)"""
    w, h = t.blueprint_get_size_x(), t.blueprint_get_size_y()
    cap = t.get_editor_property("max_texture_size")
    for _ in range(max(0, t.get_editor_property("lod_bias"))):
        if max(w, h) > 1:
            w, h = max(1, w // 2), max(1, h // 2)
    while cap > 0 and max(w, h) > cap:
        w, h = max(1, w // 2), max(1, h // 2)
    return w, h


lines, over, changed, texels_before, texels_after = [], [], 0, 0, 0
for a in reg.get_assets_by_path("/Game", recursive=True):
    if str(a.asset_class_path.asset_name) != "Texture2D":
        continue
    path = str(a.package_name)
    t = EAL.load_asset(path)
    w, h = built_size(t)
    cap = t.get_editor_property("max_texture_size")
    texels_before += w * h
    if max(w, h) > LIMIT:
        if not CHECK:
            t.set_editor_property("max_texture_size", LIMIT)
            EAL.save_asset(path, only_if_is_dirty=False)
            changed += 1
            w2, h2 = built_size(t)
            lines.append("capped %s %dx%d -> %dx%d" % (path, w, h, w2, h2))
            w, h = w2, h2
        else:
            over.append(path)
            lines.append("OVER %s %dx%d (max size %d)" % (path, w, h, cap))
    texels_after += w * h
lines.insert(0, "textures over %d now: %d, capped this run: %d, megatexels %.0f -> %.0f" % (
    LIMIT, len(over), changed, texels_before / 1e6, texels_after / 1e6))
lines.append("RESULT %s" % ("PASS" if not over else "FAIL"))
out = os.path.join(ROOT, "Saved", "AssetAudit", "f7_01_sizes_%s.txt" % ("check" if CHECK else "apply"))
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(lines) + "\n")

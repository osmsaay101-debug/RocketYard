# F7-06 - every texture under /Game/UI becomes a UI texture: TEXTUREGROUP_UI, no mipmaps, never streamed,
# UserInterface2D compression (no block artifacts; non power-of-two sizes are fine without mips). The misleading
# T_UI_IB_SlotNormal (a slot frame, not a normal map) is renamed T_UI_IB_SlotIdle. Run with --check to only report.
# UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<abs>/Tools/UE5/f7_06_ui_textures.py [--check]" -unattended -nullrhi -nosplash
import os, sys, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
CHECK = "--check" in " ".join(sys.argv)
EAL = unreal.EditorAssetLibrary
RENAMES = {"/Game/UI/Theme/IronBrass/T_UI_IB_SlotNormal": "/Game/UI/Theme/IronBrass/T_UI_IB_SlotIdle"}

lines = []
if not CHECK:
    for old, new in RENAMES.items():
        if EAL.does_asset_exist(old):
            lines.append("rename %s -> %s: %s" % (old, new, EAL.rename_asset(old, new)))

reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.search_all_assets(True)
pot = lambda v: v > 0 and (v & (v - 1)) == 0
bad, fixed, npot, total = [], 0, 0, 0
for a in reg.get_assets_by_path("/Game/UI", recursive=True):
    if str(a.asset_class_path.asset_name) != "Texture2D":
        continue
    total += 1
    t = EAL.load_asset(str(a.package_name))
    w, h = t.blueprint_get_size_x(), t.blueprint_get_size_y()
    is_npot = not (pot(w) and pot(h))
    npot += is_npot
    want = {"lod_group": unreal.TextureGroup.TEXTUREGROUP_UI,
            "mip_gen_settings": unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
            "never_stream": True,
            "compression_settings": unreal.TextureCompressionSettings.TC_EDITOR_ICON}
    wrong = [k for k, v in want.items() if t.get_editor_property(k) != v]
    if "SlotNormal" in t.get_name() or "_Normal" in t.get_name():
        wrong.append("misleading name")
    if wrong and not CHECK:
        for k, v in want.items():
            t.set_editor_property(k, v)
        EAL.save_asset(str(a.package_name), only_if_is_dirty=False)
        fixed += 1
        wrong = [w_ for w_ in wrong if w_ == "misleading name"]
    if wrong:
        bad.append("%s %dx%d %s" % (a.package_name, w, h, wrong))
lines.append("UI textures: %d (non power of two: %d), changed now: %d, still wrong: %d" % (total, npot, fixed, len(bad)))
lines += ["  WRONG " + b for b in bad]
lines.append("RESULT %s" % ("PASS" if not bad else "FAIL"))
out = os.path.join(ROOT, "Saved", "AssetAudit", "f7_06_%s.txt" % ("check" if CHECK else "apply"))
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(lines) + "\n")

"""G-274: the uncle of the club ship on the shared body.

  clips   Anim_Club_Dayi_{Dance,Walk,Thanks,Bow}.fbx (Tools/Blender/fix_dayi_clips_g274.py) over the assets of the same name
  clean   his old mesh of his own, its material and textures are deleted, if nothing refers to them any more

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_dayi_g274.py clips clean"
His parts and his row come in with import_avatar_g161.py body Top_Dayi Pants_Dayi Hair_Dayi Moustache_Dayi Extra_DayiProp tables.
"""
import os
import sys

import unreal

want = sys.argv[1:]
sys.argv = ["", "none"]                                                    # the clips of G-167 stay as they are, only the function is wanted
sys.path.insert(0, os.path.join(unreal.SystemLibrary.get_project_directory(), "Tools", "UE5"))
import import_clips_g167 as C  # noqa: E402

G = "/Game/Art/Characters/G50/"
OLD = [G + "SK_Club_Dayi", G + "MI_Club_Dayi"] + [G + "Textures/T_Club_Dayi_" + k for k in ("BC", "N", "ORM")]


def log(m):
    unreal.log_warning("VV [G274] " + m)


if "clips" in want:
    for n in ("Dance", "Walk", "Thanks", "Bow"):
        log(C.bring("G50", "Anim_Club_Dayi_" + n))
if "clean" in want:
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    reg.search_all_assets(True)
    q = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
    users = {p: [str(r) for r in reg.get_referencers(p, q) or [] if str(r) not in OLD] for p in OLD if C.EAL.does_asset_exist(p)}
    for p, u in users.items():
        log("%s is used by %s" % (p, u))
    if not any(users.values()):
        for p in users:
            log("deleted %s: %s" % (p, C.EAL.delete_asset(p)))
log("zz")

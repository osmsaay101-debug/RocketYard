"""G-167: the clips of the shared body (Tools/Blender/fix_clips_g167.py) over the assets of the same name: Rigged/Anim_Prisoner_V3_*, Avatar/Anim_Av_Guard_*, G50/Anim_Trader_*.
Notifies, rate, root motion and additive settings stay as they are; length and notifies are compared with what was there.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_clips_g167.py [Run Guard_Walk Trader_Mafia_Idle ...]"      no name: all
"""
import glob
import os
import sys

import unreal

EAL, AL = unreal.EditorAssetLibrary, unreal.AnimationLibrary
SRC, GAME = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/Characters/", "/Game/Art/Characters/"
SKEL = unreal.load_asset(GAME + "Rigged/SK_Prisoner_V3_Clean").get_editor_property("skeleton")
KINDS = (("Rigged", "Anim_Prisoner_V3_", ""), ("Avatar", "Anim_Av_Guard_", "Guard_"), ("G50", "Anim_Trader_", "Trader_"))
KEEP = ("enable_root_motion", "rate_scale", "additive_anim_type", "interpolation")


def events(a):
    return [(str(e.get_editor_property("notify_name")), round(AL.get_anim_notify_event_trigger_time(e), 3)) for e in AL.get_animation_notify_events(a)]


def bring(folder, name):
    p = GAME + folder + "/" + name
    old = unreal.load_asset(p) if EAL.does_asset_exist(p) else None
    if old and old.get_editor_property("skeleton") != SKEL:
        return "FAILED %s: another skeleton" % name
    was, t0 = (events(old), old.get_play_length()) if old else ([], 0)
    keep = {k: old.get_editor_property(k) for k in KEEP} if old else {}
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = False, False, True, False, False
    o.mesh_type_to_import, o.skeleton = unreal.FBXImportType.FBXIT_ANIMATION, SKEL
    o.automated_import_should_detect_type = False
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = SRC + folder + "/" + name + ".fbx", GAME + folder, name
    t.replace_existing = t.automated = True
    t.save, t.options = False, o
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    a = unreal.load_asset(p)
    if not a or not t.get_editor_property("imported_object_paths"):
        return "FAILED " + name
    for k, v in keep.items():
        a.set_editor_property(k, v)
    now = events(a)
    EAL.save_loaded_asset(a, only_if_is_dirty=False)
    return "%s %.3f s%s%s%s" % (name, a.get_play_length(), "" if abs(a.get_play_length() - t0) < .002 else " LENGTH WAS %.3f" % t0, " notifies %s" % now if now else "", " NOTIFIES WERE %s" % was if was != now else "")


bad = n = 0
for folder, start, tag in KINDS:
    for f in sorted(glob.glob(SRC + folder + "/" + start + "*.fbx")):
        name = os.path.basename(f)[:-4]
        if sys.argv[1:] and tag + name[len(start):] not in sys.argv[1:]:
            continue
        r = bring(folder, name)
        n, bad = n + 1, bad + r.startswith("FAILED")
        unreal.log_warning("VV [G167] " + r)
unreal.log_warning("VV [G167] zz %d clips, %d failed" % (n, bad))

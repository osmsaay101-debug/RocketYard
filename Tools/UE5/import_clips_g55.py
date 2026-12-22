"""G-55: the prisoner's clips from SourceArt (Tools/Blender/refresh_clips_g55.py) over the assets of the same name, notifies kept.
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_clips_g55.py [Run Walk ...]"
"""
import glob
import os
import sys

import unreal

EAL, AL = unreal.EditorAssetLibrary, unreal.AnimationLibrary
RIG = "/Game/Art/Characters/Rigged"
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/Characters/Rigged/"
SKEL = unreal.load_asset(RIG + "/SK_Prisoner_V3_Clean").get_editor_property("skeleton")
files = [f for f in sorted(glob.glob(SRC + "Anim_Prisoner_V3_*.fbx")) if not sys.argv[1:] or os.path.basename(f)[17:-4] in sys.argv[1:]]
bad = 0
for f in files:
    n = os.path.basename(f)[:-4]
    p = RIG + "/" + n
    old = unreal.load_asset(p) if EAL.does_asset_exist(p) else None
    was = [(str(e.get_editor_property("notify_name")), round(AL.get_anim_notify_event_trigger_time(e), 3)) for e in AL.get_animation_notify_events(old)] if old else []
    keep = {k: old.get_editor_property(k) for k in ("enable_root_motion", "rate_scale", "additive_anim_type")} if old else {"enable_root_motion": False}
    t0 = old.get_play_length() if old else 0
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = False, False, True, False, False
    o.mesh_type_to_import, o.skeleton = unreal.FBXImportType.FBXIT_ANIMATION, SKEL
    o.automated_import_should_detect_type = False
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = f, RIG, n
    t.replace_existing = t.automated = True
    t.save, t.options = False, o
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    a = unreal.load_asset(p)
    if not a or not t.get_editor_property("imported_object_paths"):
        unreal.log_warning("VV [G55] FAILED " + n)
        bad += 1
        continue
    for k, v in keep.items():
        a.set_editor_property(k, v)
    now = [(str(e.get_editor_property("notify_name")), round(AL.get_anim_notify_event_trigger_time(e), 3)) for e in AL.get_animation_notify_events(a)]
    EAL.save_loaded_asset(a, only_if_is_dirty=False)
    unreal.log_warning("VV [G55] %s %.2f -> %.2f s%s%s" % (n, t0, a.get_play_length(), " notifies %s" % now if now else "", " NOTIFIES CHANGED from %s" % was if was != now else ""))
unreal.log_warning("VV [G55] %d clips, %d failed" % (len(files), bad))

"""G-85: the three clips of the prisoner with the sickle (Tools/Blender/build_sickle_anims_g85.py). Safe to run again.
Both swings get the RY Tool Contact notify where the blade meets the corn (UCOMP_Sickle::MeetsAt).
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_sickle_anims_g85.py"
"""
import os

import unreal

RIG = "/Game/Art/Characters/Rigged"
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/Characters/Rigged/"
SKEL = unreal.load_asset(RIG + "/SK_Prisoner_V3_Clean").get_editor_property("skeleton")
CLIPS = {"Anim_Prisoner_V3_Sickle_Hold": 2.6, "Anim_Prisoner_V3_Sickle_Swing": 0.8, "Anim_Prisoner_V3_Sickle_Swing_B": 0.8}
CONTACT, TRACK = 0.30, "ToolContact"
AL = unreal.AnimationLibrary
bad = 0
for n, seconds in CLIPS.items():
    if not os.path.exists(SRC + n + ".fbx"):
        unreal.log_warning("VV [G85] MISSING " + SRC + n + ".fbx")
        bad += 1
        continue
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = False, False, True, False, False
    o.mesh_type_to_import, o.skeleton = unreal.FBXImportType.FBXIT_ANIMATION, SKEL
    o.automated_import_should_detect_type = False
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = SRC + n + ".fbx", RIG, n
    t.replace_existing = t.automated = True
    t.save, t.options = False, o
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    a = unreal.load_asset(RIG + "/" + n)
    if not a or not t.get_editor_property("imported_object_paths"):
        unreal.log_warning("VV [G85] FAILED " + n)
        bad += 1
        continue
    a.set_editor_property("enable_root_motion", False)
    hits = []
    if "Swing" in n:
        if AL.is_valid_anim_notify_track_name(a, TRACK):
            AL.remove_animation_notify_events_by_track(a, TRACK)
        else:
            AL.add_animation_notify_track(a, TRACK)
        AL.add_animation_notify_event(a, TRACK, CONTACT, unreal.RYAnimNotify_ToolContact)
        hits = [round(AL.get_anim_notify_event_trigger_time(e), 3) for e in AL.get_animation_notify_events(a)]
    unreal.EditorAssetLibrary.save_loaded_asset(a, only_if_is_dirty=False)
    ok = abs(a.get_play_length() - seconds) < 0.002 and a.get_editor_property("skeleton") == SKEL and hits == ([CONTACT] if "Swing" in n else [])
    bad += 0 if ok else 1
    unreal.log_warning("VV [G85] %s %.3f s, %d frames, contact %s%s" % (n, a.get_play_length(), AL.get_num_frames(a), hits, "" if ok else "  WRONG"))
unreal.log_warning("VV [G85] %d clips, %d bad" % (len(CLIPS), bad))

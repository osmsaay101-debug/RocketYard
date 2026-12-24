"""G-124: the clips of the gym equipment (Tools/Blender/build_gym_anims_g124.py). Safe to run again.
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_gym_anims_g124.py"
"""
import os
import time

import unreal

RIG = "/Game/Art/Characters/Rigged"
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/Characters/Rigged/"
SKEL = unreal.load_asset(RIG + "/SK_Prisoner_V3_Clean").get_editor_property("skeleton")
CLIPS = {"PullUp": 30, "Dips": 30, "Bench": 30, "DumbbellHold": 60, "Curl": 36, "PunchR": 14, "PunchL": 14}  # frames at 30 a second
bad = 0
for short, frames in CLIPS.items():
    n = "Anim_Prisoner_V3_Gym_" + short
    if not os.path.exists(SRC + n + ".fbx"):
        unreal.log_warning("VV [G124] MISSING " + SRC + n + ".fbx")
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
        unreal.log_warning("VV [G124] FAILED " + n)
        bad += 1
        continue
    a.set_editor_property("enable_root_motion", False)
    began = time.time()
    saved = unreal.EditorAssetLibrary.save_loaded_asset(a, only_if_is_dirty=False)
    disk = unreal.SystemLibrary.get_project_directory() + "Content/Art/Characters/Rigged/" + n + ".uasset"
    saved = saved and os.path.getmtime(disk) > began - 2                                           # a file another editor holds open is not written
    ok = saved and abs(a.get_play_length() - frames / 30.0) < 0.002 and a.get_editor_property("skeleton") == SKEL
    bad += 0 if ok else 1
    unreal.log_warning("VV [G124] %s %.3f s, %d frames%s" % (n, a.get_play_length(), unreal.AnimationLibrary.get_num_frames(a), "" if ok else "  WRONG" if saved else "  NOT SAVED"))
unreal.log_warning("VV [G124] %d clips, %d bad" % (len(CLIPS), bad))

"""G-363: the clips of the ring on the club ship: boxing (Tools/Blender/build_box_anims_g363.py) and the dancer with the round card
(Tools/Blender/dancer_clips_g284.py -- Card CardWalk). Safe to run again.
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_box_clips_g363.py"
"""
import os
import time

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
CH = "/Game/Art/Characters"
# folder, skeletal mesh whose skeleton it is, start of the name, {clip: frames at 30 a second}
SETS = ((CH + "/Rigged", CH + "/Rigged/SK_Prisoner_V3_Clean", "Anim_Prisoner_V3_Box_", {"Guard": 30, "PunchR": 14, "PunchL": 14, "Block": 30, "Stance": 18, "Count": 30}),
        (CH + "/G50", CH + "/G50/SK_Club_Dancer", "Anim_Club_Dancer_", {"Card": 60, "CardWalk": 45}))
bad = total = 0
for dest, body, start, clips in SETS:
    src, skel = ROOT + "SourceArt/Art/Characters/" + dest.rsplit("/", 1)[1] + "/", unreal.load_asset(body).get_editor_property("skeleton")
    for short, frames in clips.items():
        n = start + short
        total += 1
        if not os.path.exists(src + n + ".fbx"):
            unreal.log_warning("VV [G363] MISSING " + src + n + ".fbx")
            bad += 1
            continue
        o = unreal.FbxImportUI()
        o.automated_import_should_detect_type = False
        o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = False, False, True, False, False
        o.mesh_type_to_import, o.skeleton = unreal.FBXImportType.FBXIT_ANIMATION, skel
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = src + n + ".fbx", dest, n
        t.replace_existing = t.automated = True
        t.save, t.options = False, o
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        a = unreal.load_asset(dest + "/" + n)
        if not a or not t.get_editor_property("imported_object_paths"):
            unreal.log_warning("VV [G363] FAILED " + n)
            bad += 1
            continue
        a.set_editor_property("enable_root_motion", False)
        began = time.time()
        saved = unreal.EditorAssetLibrary.save_loaded_asset(a, only_if_is_dirty=False)
        disk = ROOT + "Content" + dest[len("/Game"):] + "/" + n + ".uasset"
        saved = saved and os.path.getmtime(disk) > began - 2                                       # a file another editor holds open is not written
        ok = saved and abs(a.get_play_length() - frames / 30.0) < 0.002 and a.get_editor_property("skeleton") == skel
        bad += 0 if ok else 1
        h = unreal.AnimationLibrary.get_bone_pose_for_time(a, "Hips", 0., False).translation
        unreal.log_warning("VV [G363] %s %.3f s, %d frames, hips at (%.1f, %.1f, %.1f)%s" % (n, a.get_play_length(), unreal.AnimationLibrary.get_num_frames(a), h.x, h.y, h.z, "" if ok else "  WRONG" if saved else "  NOT SAVED"))
unreal.log_warning("VV [G363] %d clips, %d bad" % (total, bad))

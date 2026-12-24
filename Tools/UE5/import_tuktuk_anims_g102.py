"""G-102: the three sitting clips of the tuktuk (Tools/Blender/build_tuktuk_anims_g102.py). Safe to run again.
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_tuktuk_anims_g102.py"
"""
import os

import unreal

RIG = "/Game/Art/Characters/Rigged"
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/Characters/Rigged/"
SKEL = unreal.load_asset(RIG + "/SK_Prisoner_V3_Clean").get_editor_property("skeleton")
CLIPS = {"Anim_Prisoner_V3_Sit_Drive": 8.0, "Anim_Prisoner_V3_Sit_RideFront": 8.0, "Anim_Prisoner_V3_Sit_RideBack": 8.0}
bad = 0
for n, seconds in CLIPS.items():
    if not os.path.exists(SRC + n + ".fbx"):
        unreal.log_warning("VV [G102] MISSING " + SRC + n + ".fbx")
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
        unreal.log_warning("VV [G102] FAILED " + n)
        bad += 1
        continue
    a.set_editor_property("enable_root_motion", False)
    unreal.EditorAssetLibrary.save_loaded_asset(a, only_if_is_dirty=False)
    ok = abs(a.get_play_length() - seconds) < 0.002 and a.get_editor_property("skeleton") == SKEL
    bad += 0 if ok else 1
    unreal.log_warning("VV [G102] %s %.3f s, %d frames%s" % (n, a.get_play_length(), unreal.AnimationLibrary.get_num_frames(a), "" if ok else "  WRONG"))
unreal.log_warning("VV [G102] %d clips, %d bad" % (len(CLIPS), bad))

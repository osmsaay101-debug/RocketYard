# F7-04 - proves the import tools can read the raw files from SourceArt/: imports one mesh, one texture and one sound
# with the same AssetImportTask the import scripts use, into a throwaway folder, checks them, then deletes the folder.
# UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<abs>/Tools/UE5/f7_04_import_check.py" -unattended -nullrhi -nosplash
import os, unreal

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SRC = os.path.join(ROOT, "SourceArt")
DEST = "/Game/__F7_04_ImportCheck"
files = [os.path.join(SRC, "Art", "Ships", "Boat_Casino", "SM_Boat_Casino_Games.fbx"),
         os.path.join(SRC, "Art", "Textures", "T_OreCrystal.png"),
         os.path.join(SRC, "Audio", "Player", "SFX_Player_LandHard.wav")]
results = []
tasks = []
for f in files:
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", f)
    t.set_editor_property("destination_path", DEST)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", False)
    t.set_editor_property("replace_existing", True)
    tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for f, t in zip(files, tasks):
    paths = list(t.get_editor_property("imported_object_paths") or [])
    results.append("%s  %s -> %s" % ("PASS" if (os.path.exists(f) and paths) else "FAIL", os.path.relpath(f, ROOT), paths[:1]))
unreal.EditorAssetLibrary.delete_directory(DEST)
results.append("throwaway folder removed: %s" % (not unreal.EditorAssetLibrary.does_directory_exist(DEST)))
ok = all(r.startswith("PASS") for r in results[:-1])
results.append("RESULT %s" % ("PASS" if ok else "FAIL"))
out = os.path.join(ROOT, "Saved", "AssetAudit", "f7_04_import_check.txt")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(results) + "\n")
for r in results:
    unreal.log("RYIMPORT " + r)

"""
G-273: the naked shape under the club's dancer, from Unreal's own MetaHuman body model (offline; plugin MetaHumanCharacter). Measurements of a tall fashion
model and an invented face: the average face of the model with its landmarks moved by hand. Not part of the game: run it in an empty project of its own whose
.uproject enables MetaHumanCharacter, PythonScriptPlugin and EditorScriptingUtilities.

  set OUT=<folder>
  UnrealEditor-Cmd.exe <empty project>.uproject -ExecutePythonScript=<this file> -RenderOffscreen -unattended -nosplash        (not -run=pythonscript)

Writes <OUT>/Dancer_FullBody.fbx and landmarks_after.json = SourceArt/Art/Characters/G50/Base/Club_Dancer_Base.fbx and Club_Dancer_Landmarks.json.
"""
import json
import os

import unreal

OUT = os.environ["OUT"]
BODY = {"Height": 177, "Masculine/Feminine": 1.6, "Fat": -.9, "Muscularity": .1, "Chest": 90, "Underbust": 75, "Waist": 65, "Hip": 93, "High Hip": 82, "Inseam": 84, "Neck": 31, "Neck Length": 9,
        "Thigh": 53, "Knee": 34.5, "Calf": 34, "Bicep": 25, "Forearm": 22.5, "Wrist": 14.5, "Across Shoulder": 35}                                       # centimetres
# landmark (one or a left and right pair): how far it moves, centimetres; the right one mirrored
FACE = {(28, 1): (-.75, 0, .1), (43, 63): (-.70, -.1, .15), (21, 55): (-.45, 0, 0), (30, 3): (-.45, 0, .2), (23, 66): (0, .18, .10), (41, 58): (0, .25, .12), (29, 2): (-.32, -.28, 0),
        (20, 44): (0, .04, .30), (37, 53): (0, 0, -.20), (18, 22): (.26, 0, .22), (36, 52): (0, 0, .36), (35, 51): (.03, 0, .40), (24, 77): (.05, -.10, .12), (26, 10): (0, -.15, .36),
        (25, 78): (.05, -.05, .42), (45, 67): (-.46, 0, .05), (31, 47): (0, .24, .30), (16, 9): (0, .22, -.24), (32, 48): (.26, -.04, .26), (17, 11): (0, -.05, 0),
        (62,): (0, -.05, .22), (8,): (0, 0, .28), (64,): (0, -.28, .18), (65,): (0, 0, .12), (6,): (0, -.12, 0), (5,): (0, .26, .26), (4,): (0, .24, -.24), (59,): (0, -.22, 0), (50,): (0, .05, 0)}

sub, lib = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem), unreal.EditorAssetLibrary
if lib.does_asset_exist("/Game/Dancer"):
    lib.delete_asset("/Game/Dancer")
ch = unreal.AssetToolsHelpers.get_asset_tools().create_asset("Dancer", "/Game", unreal.MetaHumanCharacter, unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))
sub.try_add_object_to_edit(ch)
for _ in range(2):                                                                                   # the measurements pull at each other
    new = []
    for c in sub.get_body_constraints(character=ch, scale_measurement_ranges_with_height=False):
        if str(c.name) in BODY:
            c.is_active, c.target_measurement = True, float(BODY[str(c.name)])
        new.append(c)
    sub.set_body_constraints(character=ch, body_constraints=new)
sub.commit_body_state(character=ch)
where, by = [], []
for pair, (x, y, z) in FACE.items():
    for side, n in enumerate(pair):
        where.append(n)
        by.append(unreal.Vector(-x if side else x, y, z))
sub.translate_face_landmarks(character=ch, landmark_indices=where, deltas=by)
sub.commit_face_state(character=ch)
json.dump([[v.x, v.y, v.z] for v in sub.get_face_landmarks(character=ch)], open(os.path.join(OUT, "landmarks_after.json"), "w"))

p = unreal.MetaHumanGeometryExportParams()
p.project_path = "/Game/geo"
p.head_skeletal_mesh = p.body_skeletal_mesh = p.full_body_skeletal_mesh = p.overwrite_existing_assets = True
unreal.MetaHumanCharacterExportBlueprintLibrary.export_geometry(ch, p)
for path in lib.list_assets("/Game", True):
    o = unreal.load_asset(path)
    if isinstance(o, unreal.SkeletalMesh):
        t = unreal.AssetExportTask()
        t.object, t.filename = o, os.path.join(OUT, o.get_name() + ".fbx")
        t.automated, t.replace_identical, t.prompt = True, True, False
        t.options = unreal.FbxExportOption()
        t.options.level_of_detail = t.options.export_morph_targets = False
        unreal.Exporter.run_asset_export_task(t)
unreal.SystemLibrary.quit_editor()

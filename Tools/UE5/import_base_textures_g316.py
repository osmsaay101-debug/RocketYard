"""G-316: puts the redrawn first-week textures (Tools/Textures/gen_base_textures_g316.py) over the old
ones, keeps each texture's own settings, caps two needlessly huge normal maps, and saves the player
controller blueprint again so it drops its links to the deleted 2D windows.

UnrealEditor-Cmd <uproject> -run=pythonscript -nullrhi -unattended -script=Tools/UE5/import_base_textures_g316.py
"""
import os
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(ROOT, "SourceArt", "Art", "DormIsland", "Textures")
DEST = "/Game/Art/DormIsland/Textures"
NAMES = ["T_Dorm_WoodWorn_BC", "T_Dorm_WoodWorn_N", "T_Dorm_WoodWorn_R",
         "T_Dorm_RustyIron_BC", "T_Dorm_RustyIron_N", "T_Dorm_RustyIron_R",
         "T_Dorm_Galvanized_BC", "T_Dorm_Galvanized_N", "T_Dorm_Galvanized_R",
         "T_Dorm_ConcreteFloor_BC", "T_Dorm_ConcretePeeling_BC"]
CAPS = {"/Game/Art/Props/T_SM_Toilet_Chair_Normal": 1024,
        "/Game/Art/Rocket/Interior/T_SM_Cabin_ControlConsole_Normal": 2048}

eal = unreal.EditorAssetLibrary
tasks = []
before = {}
for n in NAMES:
    t = eal.load_asset(f"{DEST}/{n}")
    before[n] = (t.get_editor_property("srgb"), t.get_editor_property("compression_settings")) if t else None
    task = unreal.AssetImportTask()
    task.filename = os.path.join(SRC, n + ".png")
    task.destination_path = DEST
    task.destination_name = n
    task.replace_existing = True
    task.automated = True
    task.save = False
    tasks.append(task)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for n in NAMES:
    t = eal.load_asset(f"{DEST}/{n}")
    if before[n]:
        t.set_editor_property("srgb", before[n][0])
        t.set_editor_property("compression_settings", before[n][1])
    eal.save_loaded_asset(t, False)
    unreal.log(f"G316 TEX {n} {t.blueprint_get_size_x()}x{t.blueprint_get_size_y()} srgb={t.get_editor_property('srgb')} {t.get_editor_property('compression_settings')}")
for p, cap in CAPS.items():
    t = eal.load_asset(p)
    if t:
        t.set_editor_property("max_texture_size", cap)
        eal.save_loaded_asset(t, False)
        unreal.log(f"G316 CAP {p} {cap}")
bp = eal.load_asset("/Game/Blueprints/Player/BP_PrisonerController_K2")
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
eal.save_loaded_asset(bp, False)
unreal.log("G316 BP saved")
for p in ("/Game/Blueprints/Core/BP_GM_PrisonIsland_MVP", "/Game/Blueprints/Core/BP_GM_MainMenu_K2", "/Game/Blueprints/Core/BP_PC_MainMenu_K2"):
    unreal.log(f"G316 LOAD {p} {eal.load_asset(p) is not None}")

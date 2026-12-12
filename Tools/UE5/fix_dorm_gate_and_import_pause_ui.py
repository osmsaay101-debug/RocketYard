"""
1. Fixes SM_DormBridgeGate_Frame / DoorL / DoorR collision: removes auto-generated convex hull
   (which sealed the archway doorway solid!) and sets CTF_USE_COMPLEX_AS_SIMPLE so players walk
   freely through the open 560cm bridge doorway while pillars & closed bars still collide cleanly.
2. Imports T_UI_PauseCardBg & T_UI_PauseDivider into /Game/UI/Theme/ConceptC/.
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
UI_DISK = os.path.join(CONTENT_DIR, "UI", "Theme", "ConceptC")
UE_SEC = "/Game/Art/Security"
UE_UI = "/Game/UI/Theme/ConceptC"


def fix_gate_collision():
    sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for name in ("SM_DormBridgeGate_Frame", "SM_DormBridgeGate_DoorL", "SM_DormBridgeGate_DoorR"):
        path = f"{UE_SEC}/{name}"
        sm = unreal.EditorAssetLibrary.load_asset(path)
        if not sm:
            raise RuntimeError(f"Missing mesh: {path}")
        if sm_sub:
            sm_sub.remove_collisions(sm)
        bs = sm.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
        print(f"[GATE_COL_FIXED] {name} -> CTF_USE_COMPLEX_AS_SIMPLE (convex cleared)")


def import_pause_textures():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []
    for name in ("T_UI_PauseCardBg", "T_UI_PauseDivider"):
        png = os.path.join(UI_DISK, f"{name}.png")
        if not os.path.exists(png):
            raise RuntimeError(f"Missing PNG: {png}")
        t = unreal.AssetImportTask()
        t.filename = png
        t.destination_path = UE_UI
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        tasks.append(t)

    asset_tools.import_asset_tasks(tasks)

    for name in ("T_UI_PauseCardBg", "T_UI_PauseDivider"):
        tex = unreal.EditorAssetLibrary.load_asset(f"{UE_UI}/{name}")
        if not tex:
            raise RuntimeError(f"Failed to load {UE_UI}/{name}")
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("srgb", True)
        unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
        print(f"[PAUSE_TEX_OK] {tex.get_path_name()}")


def run():
    fix_gate_collision()
    import_pause_textures()
    print("[GATE_AND_PAUSE_ASSETS_OK]")


if __name__ == "__main__":
    run()

"""Import SFX_DormRadio_Track.wav (looping SoundWave) + SM_PrisonRadio + SM_CellNumberPlaque
with Hurda-Pop materials into UE5.
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
DORM_DIR = os.path.join(CONTENT_DIR, "Art", "DormIsland")
AUDIO_DIR = os.path.join(CONTENT_DIR, "Audio", "Environment")
UE_DORM = "/Game/Art/DormIsland"
UE_AUDIO = "/Game/Audio/Environment"


def make_mat(at, name, color, metallic=0.0, roughness=0.75, emissive=None):
    path = f"{UE_DORM}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.EditorAssetLibrary.load_asset(path)
    mat = at.create_asset(name, UE_DORM, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -140)
    c.set_editor_property("constant", unreal.LinearColor(*color))
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    m = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 40)
    m.set_editor_property("r", metallic)
    mel.connect_material_property(m, "", unreal.MaterialProperty.MP_METALLIC)
    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 140)
    r.set_editor_property("r", roughness)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    if emissive:
        e = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 260)
        e.set_editor_property("constant", unreal.LinearColor(*emissive))
        mel.connect_material_property(e, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    return mat


def import_mesh(at, name, mat_map):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(DORM_DIR, f"{name}.fbx")
    task.destination_path = UE_DORM
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = False
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = True
    task.options = opts
    at.import_asset_tasks([task])

    sm = unreal.EditorAssetLibrary.load_asset(f"{UE_DORM}/{name}")
    if not sm:
        raise RuntimeError(f"Failed to import {name}")
    slots = list(sm.get_editor_property("static_materials") or [])
    for idx, s in enumerate(slots):
        sname = str(s.get_editor_property("material_slot_name"))
        m = mat_map.get(sname)
        if m:
            sm.set_material(idx, m)
    sm.modify()
    unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
    unreal.log(f"[DORM_RADIO_UE5_OK] {name} slots={len(slots)}")


def run():
    at = unreal.AssetToolsHelpers.get_asset_tools()

    # 1) Import WAV track as looping SoundWave
    wt = unreal.AssetImportTask()
    wt.filename = os.path.join(AUDIO_DIR, "SFX_DormRadio_Track.wav")
    wt.destination_path = UE_AUDIO
    wt.destination_name = "SFX_DormRadio_Track"
    wt.replace_existing = True
    wt.automated = True
    wt.save = False
    at.import_asset_tasks([wt])

    sw = unreal.EditorAssetLibrary.load_asset(f"{UE_AUDIO}/SFX_DormRadio_Track")
    if sw:
        sw.set_editor_property("looping", True)
        unreal.EditorAssetLibrary.save_asset(sw.get_path_name(), only_if_is_dirty=False)
        unreal.log("[DORM_RADIO_WAV_OK] SFX_DormRadio_Track imported (looping=True)")
    else:
        raise RuntimeError("Failed to import SFX_DormRadio_Track.wav")

    # 2) Materials & Meshes
    mat_map = {
        "M_Radio_Stand":        make_mat(at, "M_Radio_Stand",        (0.28, 0.22, 0.16, 1.0), 0.35, 0.78),
        "M_Radio_Body":         make_mat(at, "M_Radio_Body",         (0.24, 0.56, 0.54, 1.0), 0.25, 0.58),
        "M_Radio_Grille":       make_mat(at, "M_Radio_Grille",       (0.12, 0.11, 0.10, 1.0), 0.75, 0.45),
        "M_Radio_Chrome":       make_mat(at, "M_Radio_Chrome",       (0.78, 0.80, 0.82, 1.0), 0.90, 0.25),
        "M_Radio_Dial":         make_mat(at, "M_Radio_Dial",         (0.95, 0.78, 0.28, 1.0), 0.05, 0.30, (1.8, 1.35, 0.35, 1.0)),
        "M_CellPlaque_Steel":   make_mat(at, "M_CellPlaque_Steel",   (0.14, 0.15, 0.16, 1.0), 0.72, 0.50),
        "M_CellPlaque_Mustard": make_mat(at, "M_CellPlaque_Mustard", (0.86, 0.68, 0.16, 1.0), 0.30, 0.55),
    }
    import_mesh(at, "SM_PrisonRadio", mat_map)
    import_mesh(at, "SM_CellNumberPlaque", mat_map)
    unreal.log("[DORM_RADIO_ALL_IMPORTED]")


if __name__ == "__main__":
    run()

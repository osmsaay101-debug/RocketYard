"""Import SFX_DormRadio_Track.wav as a looping SoundWave. The radio and the number signs: import_dorm_cell_props_g47.py (G-60, G-62)."""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
AUDIO_DIR = os.path.join(CONTENT_DIR, "Audio", "Environment")
UE_AUDIO = "/Game/Audio/Environment"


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
    unreal.log("[DORM_RADIO_ALL_IMPORTED]")


if __name__ == "__main__":
    run()

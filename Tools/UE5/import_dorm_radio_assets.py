"""Import SFX_DormRadio_Track.wav as a looping SoundWave. The radio and the number signs: import_dorm_cell_props_g47.py (G-60, G-62)."""

import os
import unreal

AUDIO_DIR = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", "Audio", "Dorm")   # the track of G-307
UE_AUDIO = "/Game/Audio/Environment"


def run():
    at = unreal.AssetToolsHelpers.get_asset_tools()

    old = unreal.EditorAssetLibrary.load_asset(f"{UE_AUDIO}/SFX_DormRadio_Track")
    keep = {k: old.get_editor_property(k) for k in ("sound_class_object", "volume", "pitch")} if old else {}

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
        for k, v in keep.items():
            sw.set_editor_property(k, v)
        unreal.log_warning("VV [G307] %.3f s, class %s, volume %s" % (sw.get_editor_property("duration"), keep.get("sound_class_object"), keep.get("volume")))
        unreal.EditorAssetLibrary.save_asset(sw.get_path_name(), only_if_is_dirty=False)
        unreal.log("[DORM_RADIO_WAV_OK] SFX_DormRadio_Track imported (looping=True)")
    else:
        raise RuntimeError("Failed to import SFX_DormRadio_Track.wav")
    unreal.log("[DORM_RADIO_ALL_IMPORTED]")


if __name__ == "__main__":
    run()

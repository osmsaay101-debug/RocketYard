"""G-47: import the dorm body clips and sounds.

Clips  (Tools/Blender/build_dorm_anims_g47.py)  -> /Game/Art/Characters/Rigged, on the V3 skeleton, root motion off
Sounds (Tools/Audio/make_dorm_sounds_g47.py)    -> /Game/Audio/Dorm, the running tap loops

UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_dorm_anims_sounds_g47.py [names]"
With names only those: clips (Anim_Prisoner_V3_Sit_Rocket, G-53) and sounds (SFX_Dorm_PaperRoll, G-57).
"""

import glob
import os
import sys

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
RIG_DIR = os.path.join(ROOT, "SourceArt", "Art", "Characters", "Rigged")
WAV_DIR = os.path.join(ROOT, "SourceArt", "Audio", "Dorm")
UE_RIG = "/Game/Art/Characters/Rigged"
UE_AUDIO = "/Game/Audio/Dorm"
CLIPS = tuple(n for n in sys.argv[1:] if n.startswith("Anim_")) or ("Anim_Prisoner_V3_Sit_Toilet", "Anim_Prisoner_V3_Lie_Bed")

lib = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()


def task(path, folder, name, options=None):
    t = unreal.AssetImportTask()
    t.filename = path
    t.destination_path = folder
    t.destination_name = name
    t.replace_existing = True
    t.automated = True
    t.save = False
    if options:
        t.options = options
    return t


def import_clips():
    skeleton = lib.load_asset(f"{UE_RIG}/SK_Prisoner_V3_Clean_Skeleton")
    for name in CLIPS:
        opts = unreal.FbxImportUI()
        opts.import_mesh = False
        opts.import_as_skeletal = False
        opts.import_animations = True
        opts.import_materials = False
        opts.import_textures = False
        opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        opts.skeleton = skeleton
        t = task(os.path.join(RIG_DIR, name + ".fbx"), UE_RIG, name, opts)
        tools.import_asset_tasks([t])
        if not t.get_editor_property("imported_object_paths"):
            raise RuntimeError(f"Import failed: {name}")
        anim = lib.load_asset(f"{UE_RIG}/{name}")
        anim.set_editor_property("enable_root_motion", False)
        lib.save_asset(f"{UE_RIG}/{name}", only_if_is_dirty=False)
        hips = unreal.AnimationLibrary.get_bone_pose_for_time(anim, "Hips", 0.0, False)
        unreal.log_warning(f"VV [DORM_ANIM_OK] {name} {anim.get_play_length():.2f} s, hips at {hips.translation}, "
                           f"skeleton {anim.get_editor_property('skeleton').get_name() if anim.get_editor_property('skeleton') else None}")


def import_sounds():
    files = sorted(glob.glob(os.path.join(WAV_DIR, "SFX_Dorm_*.wav")))
    files = [f for f in files if len(sys.argv) < 2 or os.path.splitext(os.path.basename(f))[0] in sys.argv[1:]]
    names = [os.path.splitext(os.path.basename(f))[0] for f in files]
    tools.import_asset_tasks([task(f, UE_AUDIO, n) for f, n in zip(files, names)])
    for n in names:
        wave = lib.load_asset(f"{UE_AUDIO}/{n}")
        if not isinstance(wave, unreal.SoundWave):
            raise RuntimeError(f"Import failed: {n}")
        wave.set_editor_property("looping", n.endswith("_Loop"))
        lib.save_asset(f"{UE_AUDIO}/{n}", only_if_is_dirty=False)
        unreal.log_warning(f"VV [DORM_SOUND_OK] {n} {wave.get_editor_property('duration'):.2f} s, channels "
                           f"{wave.get_editor_property('num_channels')}, looping {wave.get_editor_property('looping')}")


if __name__ == "__main__":
    names = sys.argv[1:]
    if not names or any(n.startswith("Anim_") for n in names):
        import_clips()
    if not names or any(n.startswith("SFX_") for n in names):
        import_sounds()

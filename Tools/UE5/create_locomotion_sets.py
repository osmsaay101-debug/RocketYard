"""F3-01/F3-02: creates the locomotion blend sets (BS_*_Locomotion) used by the native ABP_* graphs.

Speed 0 means "measure from the clip at spawn": the graph reads the planted-foot speed and the touch-down
phases from the animation itself, so the blend never slides. The measured values are logged here.
Run: UnrealEditor-Cmd <uproject> -run=pythonscript -script=<this file>
"""
import unreal

L = unreal.EditorAssetLibrary
DIR = "/Game/Art/Characters/Animation"
RIG = "/Game/Art/Characters/Rigged/"

SETS = {
    # (clip, max play rate): the walk clips are slow strolls, so they may speed up before the run takes over
    "BS_Prisoner_Locomotion": ("Anim_Prisoner_V3_Idle", [("Anim_Prisoner_V3_Walk", 1.35), ("Anim_Prisoner_V3_Run", 1.0)]),
    "BS_Guard_Locomotion": ("Anim_Guard_V3_Idle", [("Anim_Guard_V3_Walk", 1.6), ("Anim_Guard_V3_Run", 1.0)]),
}


def log(msg):
    unreal.log_warning("VV [LOCO] " + msg)


def main():
    if not L.does_directory_exist(DIR):
        L.make_directory(DIR)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    for name, (idle, moving) in SETS.items():
        path = DIR + "/" + name
        if L.does_asset_exist(path):
            asset = L.load_asset(path)
        else:
            asset = tools.create_asset(name, DIR, unreal.RYLocomotionBlendSet, unreal.DataAssetFactory())
        asset.set_editor_property("idle", L.load_asset(RIG + idle))
        samples = []
        for clip, rate in moving:
            sample = unreal.RYLocomotionSample()
            sample.set_editor_property("anim", L.load_asset(RIG + clip))
            sample.set_editor_property("speed", 0.0)
            sample.set_editor_property("max_play_rate", rate)
            samples.append(sample)
        asset.set_editor_property("moving", samples)
        L.save_asset(path, only_if_is_dirty=False)
        for clip, _ in moving:
            st = unreal.RYLocomotionBlendSet.measure_stride(L.load_asset(RIG + clip), "LeftFoot", "RightFoot")
            log("%s %s speed=%.1f left=%.3f right=%.3f valid=%s" % (name, clip, st.speed, st.left_plant_phase, st.right_plant_phase, st.valid))
    log("DONE")


main()

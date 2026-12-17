"""
G-05 (idempotent). Puts the RY Tool Contact notify on the dig clip, at the moment the pick lands (frame 11 of 30 fps,
the "down" key in Tools/Blender/build_missing_anims.py build_dig). COMP_PrisonerTools plays this clip for the pickaxe
with its spike forward and times the blow from this notify. Run as a commandlet:
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/add_dig_contact_notify.py
"""
import unreal

DIG = "/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Dig"
CONTACT_TIME = 11.0 / 30.0

lib = unreal.EditorAssetLibrary
AL = unreal.AnimationLibrary
anim = lib.load_asset(DIG)
if not anim:
    unreal.log_error("VV [G05_DIG_FAIL] %s not found" % DIG)
else:
    if AL.is_valid_anim_notify_track_name(anim, "ToolContact"):
        AL.remove_animation_notify_events_by_track(anim, "ToolContact")
    else:
        AL.add_animation_notify_track(anim, "ToolContact")
    AL.add_animation_notify_event(anim, "ToolContact", CONTACT_TIME, unreal.RYAnimNotify_ToolContact)
    lib.save_asset(DIG, only_if_is_dirty=False)
    unreal.log_warning("VV [G05_DIG_OK] length=%.3f notifies=%d contact=%.3f" % (
        AL.get_sequence_length(anim), len(AL.get_animation_notify_events(anim)), CONTACT_TIME))

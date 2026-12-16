"""
F3-10 audio setup (idempotent). Run as a commandlet after Tools/Audio/generate_footsteps.py:
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/import_footsteps.py

  /Game/Audio/Player/Footsteps/SFX_Step_<Surface>_0n   footstep sounds (5 surfaces x 4)
  /Game/Audio/Player/Footsteps/ATT_Footsteps          distance falloff (heard to about 20 m)
  /Game/Audio/Player/Footsteps/DA_Footsteps           URYFootstepSet: which words in a material/mesh name mean which ground
  Anim_Prisoner_V3_ToolSwing                          gets the RY Tool Contact notify at the blow (frame 8 of 16, 0.233 s;
                                                      the right hand stops moving down there, measured from the FBX)
"""
import os
import unreal

DEST = "/Game/Audio/Player/Footsteps"
SRC = os.path.join(unreal.Paths.project_content_dir(), "Audio", "Player", "Footsteps")
SWING = "/Game/Art/Characters/Rigged/Anim_Prisoner_V3_ToolSwing"
CONTACT_TIME = 7.0 / 30.0

# Checked in this order, first match wins. Words are looked for in the stepped-on material's name, then the mesh's,
# the physical material's and the actor's.
SURFACES = [
    ("Wood", 1.0, ["wood", "pier", "plank", "teak", "deck", "gangplank", "boat", "timber", "crate", "cabin", "shack"]),
    ("Metal", 0.9, ["metal", "iron", "steel", "rust", "brass", "cage", "grate", "rocket", "elevator", "container", "launchpad"]),
    ("Grass", 0.8, ["grass", "lawn", "meadow", "hay", "straw", "field", "soil", "bush"]),
    ("Sand", 0.8, ["sand", "beach", "dune", "shore", "dirt", "road", "gravel", "mud"]),
    ("Stone", 0.9, ["concrete", "stone", "rock", "cliff", "cave", "volcano", "brick", "tile"]),
]

tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.EditorAssetLibrary

tasks = []
for name, _, _ in SURFACES:
    for i in range(1, 5):
        t = unreal.AssetImportTask()
        t.filename = os.path.join(SRC, "SFX_Step_%s_%02d.wav" % (name, i))
        t.destination_path = DEST
        t.destination_name = "SFX_Step_%s_%02d" % (name, i)
        t.replace_existing = True
        t.automated = True
        t.save = False
        tasks.append(t)
tools.import_asset_tasks(tasks)

att_path = DEST + "/ATT_Footsteps"
att = lib.load_asset(att_path) if lib.does_asset_exist(att_path) else tools.create_asset("ATT_Footsteps", DEST, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
s = att.get_editor_property("attenuation")
s.set_editor_property("attenuate", True)
s.set_editor_property("spatialize", True)
s.set_editor_property("attenuation_shape_extents", unreal.Vector(200.0, 0.0, 0.0))
s.set_editor_property("falloff_distance", 1800.0)
att.set_editor_property("attenuation", s)
lib.save_asset(att_path, only_if_is_dirty=False)

da_path = DEST + "/DA_Footsteps"
if lib.does_asset_exist(da_path):
    da = lib.load_asset(da_path)
else:
    f = unreal.DataAssetFactory()
    f.set_editor_property("data_asset_class", unreal.RYFootstepSet)
    da = tools.create_asset("DA_Footsteps", DEST, unreal.RYFootstepSet, f)
entries = []
for name, vol, words in SURFACES:
    e = unreal.RYFootstepSurface()
    e.set_editor_property("name", name)
    e.set_editor_property("keywords", words)
    e.set_editor_property("volume", vol)
    e.set_editor_property("sounds", [lib.load_asset("%s/SFX_Step_%s_%02d" % (DEST, name, i)) for i in range(1, 5)])
    entries.append(e)
da.set_editor_property("surfaces", entries)
da.set_editor_property("default_surface", "Stone")
da.set_editor_property("attenuation", att)
lib.save_asset(da_path, only_if_is_dirty=False)
for i in range(1, 5):
    for name, _, _ in SURFACES:
        lib.save_asset("%s/SFX_Step_%s_%02d" % (DEST, name, i), only_if_is_dirty=False)

anim = lib.load_asset(SWING)
AL = unreal.AnimationLibrary
if AL.is_valid_anim_notify_track_name(anim, "ToolContact"):
    AL.remove_animation_notify_events_by_track(anim, "ToolContact")
else:
    AL.add_animation_notify_track(anim, "ToolContact")
AL.add_animation_notify_event(anim, "ToolContact", CONTACT_TIME, unreal.RYAnimNotify_ToolContact)
lib.save_asset(SWING, only_if_is_dirty=False)
unreal.log_warning("VV [F310_OK] sounds=%d surfaces=%d notifies=%d contact=%.3f" % (len(tasks), len(entries), len(AL.get_animation_notify_events(anim)), CONTACT_TIME))

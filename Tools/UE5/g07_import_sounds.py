# G-07: brings the natural sounds from SourceArt/Audio (Tools/Audio/g07_build_sounds.py, g07_manifest.json) into
# /Game/Audio and builds what plays them:
#   SC_<name>        Random (without replacement) -> Modulator cue over SFX_<name> and SFX_<name>_02.. (3D, attenuated)
#   ATT_ToolHits     tool hits, splashes, lock clicks: heard to ~27 m
#   ATT_LoudEvents   a tree falling, a rock breaking, a taser: heard to ~45 m
#   ATT_Door         the solitary cell door: heard to ~22 m
#   SCON_ToolHits    at most 4 tool hits at once (8 players chopping); the farthest is cut first
#   SCON_Footsteps   at most 4 footsteps at once, set on every SFX_Step_* wave
# DA_Footsteps gets every SFX_Step_<Surface>_0n of each surface. Existing asset names are kept, so the map's references stay.
# Run: UnrealEditor.exe RocketYard.uproject "-ExecCmds=py <this file>" -unattended -RenderOffscreen -nosplash -nosound
import json
import os
import re

import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "SourceArt", "Audio")
ENV = "/Game/Audio/Environment"
STEPS = "/Game/Audio/Player/Footsteps"

tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.EditorAssetLibrary
AT = unreal.RYAudioToolsLibrary

# Settings a re-import must not lose (the beds loop, the map's campfire is attenuated...)
KEEP = ("looping", "attenuation_settings", "sound_class_object", "volume", "pitch", "virtualization_mode", "sound_submix_object")

manifest = json.load(open(os.path.join(SRC, "g07_manifest.json"), encoding="utf-8"))
tasks, kept = [], {}
for entry in manifest:
    rel = entry["file"].replace("\\", "/")
    folder, name = os.path.split(rel)
    name = os.path.splitext(name)[0]
    dest = "/Game/Audio/" + folder
    path = dest + "/" + name
    if lib.does_asset_exist(path):
        old = lib.load_asset(path)
        kept[path] = {k: old.get_editor_property(k) for k in KEEP}
    t = unreal.AssetImportTask()
    t.filename = os.path.join(SRC, rel)
    t.destination_path = dest
    t.destination_name = name
    t.replace_existing = True
    t.automated = True
    t.save = False
    tasks.append(t)
tools.import_asset_tasks(tasks)

waves = {}
for t in tasks:
    path = t.destination_path + "/" + t.destination_name
    w = lib.load_asset(path)
    if not w:
        raise RuntimeError("import failed: " + t.filename)
    for k, v in kept.get(path, {}).items():
        w.set_editor_property(k, v)
    if t.destination_name.startswith("AMB_"):
        w.set_editor_property("looping", True)
    waves[path] = w
# Chosen by ear: the out-of-stamina breath plays very quietly (the file stays at -2 dBFS)
WAVE_VOLUME = {"/Game/Audio/Player/SFX_Player_ExhaustedBreath": 0.25}
for path, vol in WAVE_VOLUME.items():
    if path in waves:
        waves[path].set_editor_property("volume", vol)
unreal.log_warning("G07IMPORT imported=%d kept_settings=%d" % (len(waves), len(kept)))


def make(name, folder, cls, factory):
    path = folder + "/" + name
    return lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name, folder, cls, factory)


def attenuation(name, extent, falloff):
    att = make(name, ENV, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    s = att.get_editor_property("attenuation")
    s.set_editor_property("attenuate", True)
    s.set_editor_property("spatialize", True)
    s.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND)
    s.set_editor_property("attenuation_shape", unreal.AttenuationShape.SPHERE)
    s.set_editor_property("attenuation_shape_extents", unreal.Vector(extent, 0.0, 0.0))
    s.set_editor_property("falloff_distance", falloff)
    s.set_editor_property("d_b_attenuation_at_max", -45.0)  # natural fade, still audible across a work area
    att.set_editor_property("attenuation", s)
    return att


def concurrency(name, folder):
    con = make(name, folder, unreal.SoundConcurrency, unreal.SoundConcurrencyFactory())
    c = con.get_editor_property("concurrency")
    c.set_editor_property("max_count", 4)
    c.set_editor_property("limit_to_owner", False)
    c.set_editor_property("resolution_rule", unreal.MaxConcurrentResolutionRule.STOP_FARTHEST_THEN_OLDEST)
    con.set_editor_property("concurrency", c)
    return con


att_tool = attenuation("ATT_ToolHits", 300.0, 2400.0)
att_loud = attenuation("ATT_LoudEvents", 500.0, 4000.0)
att_door = attenuation("ATT_Door", 200.0, 2000.0)
con_tool = concurrency("SCON_ToolHits", ENV)
con_steps = concurrency("SCON_Footsteps", STEPS)

# cue: (waves it picks from, attenuation, concurrency, pitch range)
CUES = {
    "Wood_Chop": ("SFX_Wood_Chop", att_tool, con_tool, (0.94, 1.06)),
    "Mine_PickHit": ("SFX_Mine_PickHit", att_tool, con_tool, (0.94, 1.06)),
    "Farm_Hoe": ("SFX_Farm_Hoe", att_tool, con_tool, (0.94, 1.06)),
    "Fish_Splash": ("SFX_Fish_Splash", att_tool, con_tool, (0.95, 1.05)),
    "Mole_Whack": ("SFX_Mole_Whack", att_tool, con_tool, (0.94, 1.06)),
    "Tree_Fall": ("SFX_Tree_Fall", att_loud, None, (0.97, 1.03)),
    "Mine_RockBreak": ("SFX_Mine_RockBreak", att_loud, con_tool, (0.95, 1.05)),
    "Guard_Taser": ("SFX_Guard_Taser", att_loud, None, (0.96, 1.04)),
    "Cell_LockUp": ("SFX_Cell_LockUp", att_door, None, (0.97, 1.03)),
    "Cell_DoorOpen": ("SFX_Cell_DoorOpen", att_door, None, (0.97, 1.03)),
    "Cell_LockPick": ("SFX_Cell_LockPick", att_tool, con_tool, (0.93, 1.07)),
}

env_names = [str(a).split(".")[-1] for a in lib.list_assets(ENV, recursive=False, include_folder=False)]
built = []
for cue_name, (stem, att, con, (pmin, pmax)) in CUES.items():
    pat = re.compile(r"^%s(_0\d)?$" % re.escape(stem))
    names = sorted(n for n in env_names if pat.match(n))
    variants = [lib.load_asset(ENV + "/" + n) for n in names]
    variants = [v for v in variants if isinstance(v, unreal.SoundWave)]
    if len(variants) < 2:
        raise RuntimeError("%s: only %d variants" % (cue_name, len(variants)))
    cue = make("SC_" + cue_name, ENV, unreal.SoundCue, unreal.SoundCueFactoryNew())
    if not AT.build_variation_cue(cue, variants, att, con, pmin, pmax, 0.9, 1.0):
        raise RuntimeError("cue not built: " + cue_name)
    cls = variants[0].get_editor_property("sound_class_object")
    if cls:
        cue.set_editor_property("sound_class_object", cls)
    for v in variants:
        AT.set_sound_concurrency(v, con)
    built.append(cue)
    unreal.log_warning("G07CUE SC_%s %d variants: %s" % (cue_name, len(variants), AT.describe_cue(cue)))

# Footsteps: every variant of every surface, at most 4 at once
da = lib.load_asset(STEPS + "/DA_Footsteps")
step_names = [str(a).split(".")[-1] for a in lib.list_assets(STEPS, recursive=False, include_folder=False)]
# Chosen by ear: these grounds play quieter (the files stay at -2 dBFS)
SURFACE_VOLUME = {"Metal": 0.65, "Grass": 0.55}
surfaces = list(da.get_editor_property("surfaces"))
for e in surfaces:
    surf = str(e.get_editor_property("name"))
    if surf in SURFACE_VOLUME:
        e.set_editor_property("volume", SURFACE_VOLUME[surf])
    names = sorted(n for n in step_names if re.match(r"^SFX_Step_%s_0\d$" % re.escape(surf), n))
    sounds = [lib.load_asset(STEPS + "/" + n) for n in names]
    for s in sounds:
        AT.set_sound_concurrency(s, con_steps)
    e.set_editor_property("sounds", sounds)
    unreal.log_warning("G07STEPS %s %d" % (surf, len(sounds)))
da.set_editor_property("surfaces", surfaces)

saved = 0
for folder in ("/Game/Audio/Environment", "/Game/Audio/Player"):
    for a in lib.list_assets(folder, recursive=True, include_folder=False):
        if lib.save_asset(str(a).split(".")[0], only_if_is_dirty=True):
            saved += 1
unreal.log_warning("G07IMPORT_OK cues=%d surfaces=%d saved=%d" % (len(built), len(surfaces), saved))
unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")

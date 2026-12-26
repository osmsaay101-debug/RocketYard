"""
G-179: both fields of the dorm yard by day with their boards, a dunk at the real hoop, its pose and the referee. Nothing is saved but pictures.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_fields_g179.py out=C:/... [only=hang,pose]"
"""
import os

exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "view_avatar_g161.py"), encoding="utf8").read().split('if __name__ == "__main__" and "sheet"')[0], "view_avatar_g161.py", "exec"))

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
for a in A.get_all_level_actors():
    if isinstance(a, unreal.IslandAtmosphereController):
        a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
    elif a.get_actor_label().startswith("Dorm_Boat"):
        a.set_is_temporarily_hidden_in_editor(True)
for cls, name in ((unreal.BasketballScoreboard, "spawn_for_court_picture"), (unreal.FootballScoreboard, "spawn_for_pitch_picture")):
    b = getattr(cls, name)(world, 8, 11)
    log("%s at %s" % (cls.__name__, b and b.get_actor_location()))

RING = V(12670, -14265, 450.2)
CLIPS = {n: unreal.load_asset(p) for n, p in (("dunk", RIG + "/Anim_Prisoner_V3_BallDunk"), ("lay", RIG + "/Anim_Prisoner_V3_BallLayup"), ("card", D + "/Anim_Av_Guard_Card"))}


def man(look, at, clip, seconds, yaw, mood=None):
    a = person(look, at, CLIPS[clip].get_path_name(), seconds / CLIPS[clip].get_play_length(), yaw)
    c = a.get_component_by_class(unreal.COMP_Avatar)
    if mood and c:
        c.freeze(mood, 1., 0.)
    return a


M = unreal.RYAvatarMood
man("Prisoner_2", RING + V(-3.25, -39.5, 139), "dunk", 1.05, 0, M.STRAIN)
man("Prisoner_3", RING + V(330, -260, 0), "dunk", 2.8, 180, M.ANGRY)
man("Prisoner_1", RING + V(-250, -120, 60), "lay", .6, -60)
man("Guard_2", RING + V(-420, -420, 0), "card", 1.2, 180)
VIEWS = {  # eye, target, fov
    "court": ((12670, -15480, 640), (12670, -14265, 600), 75),
    "board": ((12670, -14900, 600), (11850, -14800, 560), 70),
    "hang": ((12900, -14760, 640), (12670, -14290, 690), 55),
    "pose": ((13000, -14790, 570), (13000, -14525, 535), 55),
    "referee": ((12250, -15020, 570), (12250, -14685, 540), 50),
    "over": ((12670, -14810, 2300), (12671, -14800, 450), 60),
    "pitch": ((11500, -16950, 1500), (9800, -16930, 440), 80),
    "corner": ((9000, -18150, 900), (8900, -18500, 440), 60),
}
cam = Camera(1280, 720)
cam.rt = cam.c.texture_target
unreal.AutomationLibrary.finish_loading_before_screenshot()
for name, (e, t, fov) in VIEWS.items():
    if "only" in opt and name not in opt["only"].split(","):
        continue
    cam.look(V(*e), V(*t), fov)
    cam.shoot(None, 12)
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    cam.shoot(name, 25)

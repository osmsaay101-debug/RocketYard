"""G-274: the uncle of the club ship in the engine: beside other characters, his face, and a contact sheet per clip. Nothing is saved but pictures.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_dayi_g274.py out=C:/..."
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.SystemLibrary.get_project_directory(), "Tools", "UE5"))
import view_avatar_g161 as S  # noqa: E402

CLIP = "/Game/Art/Characters/G50/Anim_Club_Dayi_"
ME = "Club_Dayi"
S.studio()
only = S.opt["only"].split(",") if "only" in S.opt else None
if only:
    draw = S.line
    S.line = lambda n, *a, **k: draw(n, *a, **k) if n in only else None
S.line("dayi_group", [("Prisoner_3", "Idle", .1), ("Trader_Canteen", S.G50 + "/Anim_Trader_Canteen_Idle", .3), (ME, CLIP + "Dance", .02), ("Trader_Mafia", S.G50 + "/Anim_Trader_Mafia_Idle", .3), ("Prisoner_2", "Idle", .1)], step=140.)
S.line("dayi_turn", [(ME, CLIP + "Walk", .0)], w=900)
S.line("dayi_back", [(ME, CLIP + "Dance", .02)], w=900, eye=(-250, -900, 170))
for name, ts in (("Dance", (.0, .1, .2, .3, .4, .5, .6, .7, .8, .92)), ("Walk", (.0, .2, .4, .6, .8)), ("Thanks", (.05, .25, .4, .55, .7, .85)), ("Bow", (.05, .2, .35, .5, .65, .8, .95))):
    S.line("dayi_" + name.lower(), [(ME, CLIP + name, t) for t in ts], w=2400, h=700, step=165. if len(ts) > 6 else 230.)
c = S.Camera(800, 800)
for i, m in enumerate((unreal.RYAvatarMood.SMILE, unreal.RYAvatarMood.LAUGH)):
    a = S.person(ME, S.V(0, 0, 0), "Idle", .1)
    a.get_component_by_class(unreal.COMP_Avatar).freeze(m, .8, 0.)
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    c.look(S.V(70, 210, 150), S.V(1, 0, 138), 19, [a])
    c.shoot("dayi_face%d" % i, 10)
    S.A.destroy_actor(a)
S.log("zz")

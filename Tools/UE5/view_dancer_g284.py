"""G-284: the club's dancer in the engine: beside others, her face, and a sheet per clip. Nothing is saved but pictures.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_dancer_g284.py out=C:/... [only=group,face,dance,...]"
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.SystemLibrary.get_project_directory(), "Tools", "UE5"))
import view_avatar_g161 as S  # noqa: E402

CLIP, ME, dressed = S.G50 + "/Anim_Club_Dancer_", "Dancer", S.person


def person(look, at, clip=None, t=.4, yaw=0.):
    if look != ME:
        return dressed(look, at, clip, t, yaw)
    a = S.A.spawn_actor_from_class(unreal.SkeletalMeshActor, at, S.R(0, 0, yaw))
    k, m, s = a.skeletal_mesh_component, unreal.load_asset(S.G50 + "/SK_Club_Dancer"), unreal.load_asset(CLIP + clip)
    k.set_skinned_asset_and_update(m)
    k.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    k.set_update_animation_in_editor(True)
    k.override_animation_data(s, True, False, s.get_play_length() * t, 1.0)
    k.set_skinned_asset_and_update(None)
    k.set_skinned_asset_and_update(m)
    return a


S.person = person
S.studio()
only = S.opt["only"].split(",") if S.opt.get("only") else None
want = lambda n: not only or n in only
if want("group"):
    S.line("dancer_group", [("Prisoner_3", "Idle", .1), (ME, "Dance", 0.), ("Club_Dayi", S.G50 + "/Anim_Club_Dayi_Dance", .02), ("Prisoner_2", "Idle", .1)], w=1600, step=150.)
if want("traders"):                                                                                  # G-295: from the same game as those who sell
    tr = lambda n: ("Trader_" + n, "%s/Anim_Trader_%s_Idle" % (S.G50, n), .3)
    S.line("dancer_traders", [tr("BlackMarket"), tr("Mafia"), (ME, "Walk", .0), tr("Club"), tr("Canteen")], w=1600, step=140.)
if want("one"):
    S.line("dancer_front", [(ME, "Dance", .0)], w=900)
    S.line("dancer_back", [(ME, "Dance", .0)], w=900, eye=(-250, -900, 170))
for name, ts in (("Dance", (.0, .08, .17, .29, .41, .53, .60, .70, .84, .92)), ("Walk", (.0, .2, .4, .6, .8)), ("Thanks", (.05, .25, .4, .55, .7, .85)), ("Huff", (.05, .2, .4, .6, .75, .9)), ("Bored", (.0, .15, .35, .5, .7, .85))):
    if want(name.lower()):
        S.line("dancer_" + name.lower(), [(ME, name, t) for t in ts], w=2400, h=800, step=150. if len(ts) > 6 else 210.)
if want("face"):
    c = S.Camera(900, 900)
    a = person(ME, S.V(0, 0, 0), "Walk", .1)
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for i, e in enumerate((S.V(20, 210, 165), S.V(150, 150, 165))):
        c.look(e, S.V(0, 0, 146), 20, [a])
        c.shoot("dancer_face%d" % i, 10)
    b = person(ME, S.V(400, 0, 0), "Thanks", .25)                                                    # the eyes shut, in the middle of the bow
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    c.look(S.V(400, 210, 130), S.V(400, 20, 130), 22, [b])
    c.shoot("dancer_blink", 10)
S.log("zz")

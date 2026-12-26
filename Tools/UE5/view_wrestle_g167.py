"""
G-167: the arm wrestling table with two dressed bodies, from the chair (what a player sees of his own arms) and from the side. Nothing is saved.
  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> out=<folder>"
"""
import os
import sys

import unreal

HERE = unreal.SystemLibrary.get_project_directory() + "Tools/UE5/"
src = open(HERE + "view_avatar_g161.py", encoding="utf8").read().split("\nif __name__ ==")[0]
exec(compile(src, "view_avatar_g161", "exec"))
studio()
table = A.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.ArmWrestleTable"), V(0, 0, 0))
cdo = unreal.get_default_object(table.get_class())
eye_up, eye_on, pitch = (cdo.get_editor_property(n) for n in ("seated_eye_height", "seated_eye_forward", "side_view_pitch"))
x = cdo.get_editor_property("stool_distance") - cdo.get_editor_property("seat_hips_back")           # AArmWrestleTable::SideSeatLocal
at = [V(-x, 0, 0), V(x, 0, 0)]
log("seats %s eye %s" % (at, (eye_up, eye_on, pitch)))
men = [person(who, V(p.x, p.y, 0), "Sit_ArmWrestle" if unreal.load_asset(RIG + "/Anim_Prisoner_V3_Sit_ArmWrestle") else "ArmWrestle", .3, yaw - 90) for who, p, yaw in zip(("Prisoner_2", "Prisoner_6"), at, (0, 180))]
unreal.AutomationLibrary.finish_loading_before_screenshot()
bones = {}
for i, m in enumerate(men):
    k = m.skeletal_mesh_component
    bones[i] = {s: k.get_socket_location(b) for s, b in (("R", "RightArm"), ("L", "LeftArm"), ("H", "RightHand"), ("G", "LeftHand"))}
    log("man %d %s" % (i, {q: [round(c, 1) for c in (v.x, v.y, v.z)] for q, v in bones[i].items()}))
for m in men:                                                                  # as the game does: his own arms are not drawn at the table
    for b in ("RightArm", "LeftArm"):
        m.skeletal_mesh_component.hide_bone_by_name(b, unreal.PhysBodyOp.PBO_NONE)
wide, own = Camera(900, 620), Camera(960, 540)
for tilt, wait, name in ((0., False, "mid"), (75., False, "win"), (-75., False, "lose"), (0., True, "wait")):
    A.destroy_actor(table)                                                      # a new one each time: the world stands still, moved arms would not be drawn
    table = A.spawn_actor_from_class(unreal.load_class(None, "/Script/RocketYard.ArmWrestleTable"), V(0, 0, 0))
    table.preview_arms(tilt, wait, bones[0]["R"], bones[0]["L"])
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    wide.look(V(-30, 200, 150), V(0, 0, 88), 40, [table])
    wide.shoot("wr_%s_side" % name, 10)
    eye = V(at[0].x + eye_on, at[0].y, eye_up)
    turn = unreal.MathLibrary.get_forward_vector(R(0, pitch, 0))
    own.look(eye, eye + turn * 100, 90, [table])
    own.shoot("wr_%s_own" % name, 10)
log("DONE")

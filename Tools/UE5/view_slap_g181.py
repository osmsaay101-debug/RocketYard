"""
G-181: the two slaps for the wriggling fish, in his own view and on the body the others see. Saves nothing but the pictures.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_slap_g181.py shots=C:/... [kinds=MULLET,PUFFER]"

Room, lamps and the prisoner come from view_hands_g167.py.
"""
import os
import sys

import unreal

mine = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT = mine["shots"]
sys.argv = [sys.argv[0], "out=" + OUT, "w=960", "h=540"]
ROOT = unreal.SystemLibrary.get_project_directory()
g = {"__name__": "view"}
exec(compile(open(ROOT + "Tools/UE5/view_hands_g167.py", encoding="utf8").read(), "view_hands", "exec"), g)
A, V, R, c, cap, M, T, RL, world, rt = (g[k] for k in ("A", "V", "R", "c", "cap", "M", "T", "RL", "world", "rt"))
os.makedirs(OUT, exist_ok=True)
MOMENTS = [(0, -1), (0, .10), (0, .16), (0, .20), (0, .27), (0, .38), (1, .10), (1, .20), (1, .27), (1, .60)]
first = True


def picture(name):
    global first
    for _ in range(8 if first else 5):
        c.capture_scene()
    if first:
        first = False
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(10):
            c.capture_scene()
    RL.export_render_target(world, rt, OUT, name + ".png")


for kind in mine.get("kinds", "MULLET").split(","):
    fish = getattr(unreal.SeaCatchType, kind)
    for own in (True, False):
        for n, (index, at) in enumerate(MOMENTS):
            there = set(A.get_all_level_actors())
            m = g["Man"]("long")
            m.p.headlamp_mesh.set_visibility(False)
            eye = T.slap_view_for_test(m.p, fish, index, at, own)
            if own:
                cap.set_actor_location_and_rotation(eye.translation, eye.rotation.rotator(), False, False)
            else:
                place = V(135, 75, 135)
                cap.set_actor_location_and_rotation(place, M.find_look_at_rotation(place, V(25, 0, 105)), False, False)
            picture("%s_%s_%d" % (kind.lower(), "own" if own else "body", n))
            for a in set(A.get_all_level_actors()) - there:
                A.destroy_actor(a)
unreal.log_warning("VV done")

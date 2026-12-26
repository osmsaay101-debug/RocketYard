"""
G-198: the tuna on the back, as the others see it, for a slim, an ordinary and a fat prisoner. Saves nothing but the pictures.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_back_g198.py shots=C:/..."

Room, lamps and the prisoner come from view_hands_g167.py.
"""
import os
import sys

import unreal

mine = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT = mine["shots"]
sys.argv = [sys.argv[0], "out=" + OUT, "w=760", "h=860"]
g = {"__name__": "view"}
exec(compile(open(unreal.SystemLibrary.get_project_directory() + "Tools/UE5/view_hands_g167.py", encoding="utf8").read(), "view_hands", "exec"), g)
A, V, R, c, cap, M, T, RL, world, rt = (g[k] for k in ("A", "V", "R", "c", "cap", "M", "T", "RL", "world", "rt"))
os.makedirs(OUT, exist_ok=True)
first = True
g["WHO"]["fat"] = g["look"]("Top_PrisonTee", Weight=1., Belly=1.)
for who in mine.get("who", "long,fat").split(","):
    m = g["Man"](who)
    m.p.headlamp_mesh.set_visibility(False)
    unreal.log_warning("VV %s hangs: %s" % (who, T.hang_fish_for_test(m.p, unreal.SeaCatchType.TUNA)))
    middle = m.p.get_actor_location() + V(0, 0, 10)
    f, r = m.p.get_actor_forward_vector(), m.p.get_actor_right_vector()
    for name, way in (("back", f * -260), ("slant", f * -190 + r * 180), ("side", r * 260), ("front", f * 240 + r * 90)):
        eye = middle + way + V(0, 0, 35)
        cap.set_actor_location_and_rotation(eye, M.find_look_at_rotation(eye, middle), False, False)
        c.fov_angle = 48
        for _ in range(6):
            c.capture_scene()
        if first:
            first = False
            unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            c.capture_scene()
        RL.export_render_target(world, rt, OUT, "back_%s_%s.png" % (who, name))
    m.p.set_actor_location(V(0, 3000, 0), False, True)
unreal.log_warning("VV done")

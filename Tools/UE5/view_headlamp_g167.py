"""G-167: the headlamp on every head: bald, with each prisoner's hat and with the largest and smallest head. Saves nothing but pictures.
ue.sh ... view_headlamp_g167.py out=C:/..."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
__file__ = os.path.join(HERE, "view_avatar_g161.py")
exec(compile(open(__file__, encoding="utf8").read().split('if __name__ == "__main__" and "sheet"')[0], "view_avatar_g161.py", "exec"))
def bare(n, **shapes):
    q = mixed("Prisoner_%d" % n, **shapes)
    q["parts"] = [p for p in q["parts"] if not p.startswith("Hat_")]
    return q


CASES = ["Prisoner_%d" % i for i in range(1, 9)] + [bare(2), bare(4), bare(6), bare(7), bare(2, HeadSize=1., HeadWide=1.), mixed("Prisoner_2", HeadSize=-1., HeadWide=-1.)]
studio()
cam = Camera(1920, 620)
step = 52.
x0 = (len(CASES) - 1) * step / 2
for i, who in enumerate(CASES):
    p = A.spawn_actor_from_class(unreal.CH_Prisoner, V(x0 - i * step, 0, 88), R(0, 0, 90))
    ok = T.dress_for_test(p.get_editor_property("mesh"), *((who, row({})) if isinstance(who, str) else ("None", row(who))))
    log("%s dressed %s" % (who if isinstance(who, str) else "head %d" % i, ok))
unreal.AutomationLibrary.finish_loading_before_screenshot()
fov = 2 * unreal.MathLibrary.deg_atan((len(CASES) * step + 10) / 2 / 800.)
for tag, eye in (("front", V(0, 800, 175)), ("side", V(520, 610, 175)), ("back", V(0, -800, 190))):
    cam.look(eye, V(0, 0, 140), fov)
    cam.shoot("lamp_" + tag, 9)
log("done")

"""
G-167: every clip of the shared body in the engine, several moments side by side, seen from both sides. Nothing is saved but pictures.
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/view_clips_g167.py out=C:/... [only=Run,Walk] [who=Prisoner_2] [n=6] [close]"
"""
import os
import sys

sys.argv = [sys.argv[0]] + [a for a in sys.argv[1:]]
exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "view_avatar_g161.py"), encoding="utf8").read().split('if __name__ == "__main__" and "sheet"')[0], "view_avatar_g161.py", "exec"))

WHO, N = opt.get("who", "Prisoner_2"), int(opt.get("n", 6))
only = [c for c in opt.get("only", "").split(",") if c]


def clips():
    out = []
    for folder, start in ((RIG, "Anim_Prisoner_V3_"), (D, "Anim_Av_Guard_"), (G50, "Anim_Trader_")):
        for p in unreal.EditorAssetLibrary.list_assets(folder, False, False):
            n = p.split(".")[-1]
            if n.startswith(start):
                short = n[len("Anim_Prisoner_V3_"):] if start == "Anim_Prisoner_V3_" else n[len("Anim_"):].replace("Av_Guard", "Guard")
                if not only or short in only:
                    out.append((short, p.split(".")[0]))
    return sorted(out)


studio()
cam = Camera(1920, 520)
close = Camera(1920, 520)
for short, path in clips():
    who = "Guard_1" if short.startswith("Guard_") else "_".join(short.split("_")[:2]) if short.startswith("Trader_") else WHO
    s = unreal.load_asset(path)
    step = 130.
    x0 = (N - 1) * step / 2
    all_ = [person(who, V(x0 - i * step, 0, 0), path, (i + .1) / N) for i in range(N)]              # from left to right in the picture
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    span = N * step + 30
    fov = 2 * unreal.MathLibrary.deg_atan(span / 2 / 900.)
    for tag, eye in (("a", V(330, 850, 190)), ("b", V(-330, 850, 150))):
        cam.look(eye, V(0, 0, 78), fov)
        cam.shoot("%s__%s" % (short, tag), 9)
    log("CLIP %s %.2f s" % (short, s.get_play_length()))
    for a in all_:
        A.destroy_actor(a)
log("done")

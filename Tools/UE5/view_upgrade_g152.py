"""
G-152: pictures of the upgrade page in its states. Nothing is saved.

  UnrealEditor.exe RocketYard.uproject -ExecutePythonScript="Tools/UE5/view_upgrade_g152.py out=C:/... [only=pay,short]" -RenderOffscreen -unattended
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, ONLY = opt["out"], opt.get("only", "").split(",") if opt.get("only") else None
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
PICK, AXE, ROD, LAMP, BASKET, BAG = range(6)
SOME = [2, 1, 3, 1, 4, 2]                                                    # Pick, Axe, Rod, Lamp, Basket, Bag
# name: tool, levels, not owned, money, width, height
SHOTS = {
    "pay": (PICK, SOME, [], 640, 1920, 1080),
    "short": (AXE, SOME, [], 60, 1920, 1080),
    "last": (AXE, [2, 5, 3, 1, 4], [], 1240, 1920, 1080),
    "missing": (ROD, [2, 1, 1, 1, 1], [ROD, LAMP], 180, 1920, 1080),
    "rod": (ROD, SOME, [], 640, 1920, 1080),
    "lamp": (LAMP, SOME, [], 640, 1920, 1080),
    "basket": (BASKET, SOME, [], 640, 1920, 1080),
    "bag": (BAG, SOME, [], 640, 1920, 1080),
    "pick_l1": (PICK, [1] * 6, [], 0, 1920, 1080),
    "pick_l5": (PICK, [5] * 6, [], 0, 1920, 1080),
    "rod_l5": (ROD, [5] * 6, [], 0, 1920, 1080),
    "pay_720": (PICK, SOME, [], 640, 1280, 720),
    "rod_720": (ROD, SOME, [], 640, 1280, 720),
    "pay_wide": (PICK, SOME, [], 640, 2560, 1080),
    "pay_1610": (ROD, SOME, [], 640, 1728, 1080),
}

for _ in range(2):                                                          # the first round is for the textures to come in
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for name, (tool, levels, missing, money, w, h) in SHOTS.items():
        if ONLY is None or name in ONLY:
            ok = unreal.RocketYardUIShot.capture_upgrade_screen(world, tool, levels, missing, money, OUT, name + ".png", w, h)
            unreal.log_warning("VV %s %s" % (name, ok))
unreal.log_warning("VV done")

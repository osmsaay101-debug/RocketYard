"""
G-179: pictures of the match window, the line at the top of the screen and the board beside the basketball court. Nothing is saved but pictures.

  UnrealEditor.exe RocketYard.uproject -ExecutePythonScript="Tools/UE5/view_sports_ui_g179.py out=C:/..." -RenderOffscreen -unattended
"""
import sys

import unreal

OUT = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)["out"]
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
for _ in range(2):                                                          # the first round is for the textures to come in
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for i, name in enumerate(("window", "window_running", "hud_dunk", "hud_countdown")):
        unreal.log_warning("VV %s %s" % (name, unreal.RocketYardUIShot.capture_sports(world, i, OUT, name + ".png")))
unreal.log_warning("VV done")
unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")

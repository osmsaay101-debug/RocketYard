"""
G-182: the teapot and the four oralet jars at the front of the canteen's counter (Tools/Blender/build_oralet_g182.py). No map is opened. Can run again.

  /Game/Art/DormIsland/Canteen   SM_Canteen_Cay, _Kivi, _Oralet, _Muz, _Cilek, T_Canteen_Oralet_*, MI_Canteen_Oralet (of M_Canteen_Lit, as the other products)
Their places and colours: Content/Data/DT_Canteen.csv.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_oralet_g182.py"
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_roadside_g36 as g36  # noqa: E402

EAL, DEST = unreal.EditorAssetLibrary, "/Game/Art/DormIsland/Canteen"
NAMES = ["SM_Canteen_" + n for n in ("Cay", "Kivi", "Oralet", "Muz", "Cilek")]


class InPlace:
    """The canteen's class holds the meshes through its table: they are written over and never deleted"""

    def __getattr__(self, name):
        return (lambda path: True) if name == "delete_asset" else getattr(unreal.EditorAssetLibrary, name)


g36.SRC, g36.DEST, g36.MATS, g36.TEXS, g36.SETS, g36.EAL = g36.ROOT + "SourceArt/Art/DormIsland/Canteen/", DEST, DEST, DEST, (), InPlace()
g36.MESHES = {n: (DEST, ((1.0, 1.0), (0.45, 0.12), (0.15, 0.04)), None) for n in NAMES}
boxes = g36.SRC + "boxes_g36.json"
own = not os.path.exists(boxes)
if own:
    json.dump({}, open(boxes, "w"))
tex = {k: g36.texture("T_Canteen_Oralet_" + k) for k in ("BC", "N", "ORM")}
g36.instance("MI_Canteen_Oralet", unreal.load_asset(DEST + "/M_Canteen_Lit"), tex, {"SelfLight": 0.16})
g36.OTHER = {"M_Canteen_Oralet": DEST + "/MI_Canteen_Oralet"}
g36.do_import(NAMES)
if own:
    os.remove(boxes)
unreal.log_warning("VV [G182] DONE")

"""
G-362: imports the corn cart (Tools/Blender/build_corn_cart_g362.py): the cart, a roller, a wheel, the pipe and the husks it leaves behind.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_corn_cart_g362.py"

/Game/Art/Props/CornCart/SM_CornCart*, materials: instances of M_Goods_Baked, which may now be drawn as instances (husks, cobs in the cage).
"""
import os
import sys

import unreal

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_bag_shop_g238 as shop  # noqa: E402

CART = ("Art/Props/CornCart/", "/Game/Art/Props/CornCart", "")
shop.THINGS = {"CornCart": (CART, (0.10, 0.08, 0.04), 0.04, True), "CornCart_Roller": (CART, (0.07, 0.06, 0.05), 0.05, False), "CornCart_Wheel": (CART, (0.09, 0.06, 0.04), 0.04, False),
               "CornCart_Pipe": (CART, (0.09, 0.09, 0.10), 0.04, False), "CornCart_Husk": (CART, (0.0, 0.0, 0.0), 0.05, False)}
parent = unreal.load_asset(shop.PARENT)
if not parent.get_editor_property("used_with_instanced_static_meshes"):
    parent.set_editor_property("used_with_instanced_static_meshes", True)
    shop.MEL.recompile_material(parent)
    shop.log("instances allowed, saved %s" % shop.EAL.save_loaded_asset(parent, False))
for name in [a for a in sys.argv[1:] if a in shop.THINGS] or list(shop.THINGS):
    shop.model(name, shop.material(name, True))
shop.log("RESULT %s %s" % ("FAIL" if shop.BAD else "PASS", shop.BAD))

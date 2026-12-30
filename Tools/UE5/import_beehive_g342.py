"""
G-342: imports the wild beehive and the bee (Tools/Blender/build_beehive_g342.py).
Their sounds (SFX_Bee_Swarm_Loop, SFX_Bee_Hum) come in too once real recordings (G-345) lie in SourceArt/Audio/Environment; without them the bees are silent.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_beehive_g342.py"

/Game/Art/Props/Wild/SM_Wild_<Name>, materials: instances of M_Goods_Baked; /Game/Audio/Environment/SFX_Bee_*. The tables: import_tables_g238.py only=DT_Bees,DT_CaveOddities
"""
import os
import sys

import unreal

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_bag_shop_g238 as shop  # noqa: E402

WILD = ("Art/Props/Wild/", "/Game/Art/Props/Wild", "Wild_")
shop.THINGS = {"Beehive": (WILD, (0.10, 0.07, 0.03), 0.05, True), "Bee": (WILD, (0.10, 0.08, 0.03), 0.10, False)}

parent = unreal.load_asset(shop.PARENT)
flag = unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES                                      # the bees are drawn as one
if not shop.MEL.has_material_usage(parent, flag):
    shop.MEL.set_material_usage(parent, flag)
    shop.MEL.recompile_material(parent)
    shop.log("instances allowed in %s, saved %s" % (parent.get_name(), shop.EAL.save_loaded_asset(parent, False)))

for name in shop.THINGS:
    shop.model(name, shop.material(name, True))

for name in ("SFX_Bee_Swarm_Loop", "SFX_Bee_Hum"):
    if not os.path.isfile(shop.ROOT + "Audio/Environment/" + name + ".wav"):
        shop.log("%s: no recording yet" % name)
        continue
    wave = shop.task(shop.ROOT + "Audio/Environment/" + name + ".wav", "/Game/Audio/Environment", name)
    if wave:
        wave.set_editor_property("looping", name.endswith("Loop"))
        shop.log("%s %.2f s, looping %s, saved %s" % (name, wave.get_editor_property("duration"), wave.get_editor_property("looping"), shop.EAL.save_loaded_asset(wave, False)))
shop.log("RESULT %s %s" % ("FAIL" if shop.BAD else "PASS", shop.BAD))

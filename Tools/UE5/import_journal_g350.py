"""G-350: the rocket journal and its open page (Tools/Blender/build_journal_g350.py). Can run again. Not with -nullrhi: that hides errors in materials.

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_journal_g350.py"
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], "only-look"]                                              # the other script's tools, not its work
import import_intro_art_g309 as g309  # noqa: E402

le, TC = "Props/Letter/", unreal.TextureCompressionSettings
bc = g309.picture(le, "T_RocketJournal_BC", g309.LETTER, True, TC.TC_DEFAULT)
g309.picture(le, "T_Journal_Open", g309.LETTER, True, TC.TC_BC7, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, lod_group=unreal.TextureGroup.TEXTUREGROUP_UI, never_stream=True)
m = g309.fresh("M_RocketJournal", g309.LETTER)
g309.link(g309.node(m, "TextureSample", 0, texture=bc), "RGB", g309.P.MP_BASE_COLOR)
g309.link(g309.node(m, "Constant", 200, r=0.88), "", g309.P.MP_ROUGHNESS)
g309.link(g309.node(m, "Constant", 300, r=0.2), "", g309.P.MP_SPECULAR)
g309.dress(le, "SM_RocketJournal", g309.LETTER, g309.finish(m, "M_RocketJournal", g309.LETTER))
g309.say("journal done")

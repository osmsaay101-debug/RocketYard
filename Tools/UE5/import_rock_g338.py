"""
G-338, G-339: the new rock pictures (build_rock_tex_g338.py), the mountain's shader and the wall round the workshop's door.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_rock_g338.py [tex] [mats] [wall]"
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_mine_g37 as g37  # noqa: E402
import main_terrain_mat_g34 as land  # noqa: E402
import mine_rock_mat_g37 as rock  # noqa: E402

NATURE = "/Game/Art/MainIsland/Nature/"


def main():
    want = [a for a in sys.argv[1:] if a in ("tex", "mats", "wall")] or ["tex", "mats", "wall"]
    if "tex" in want:
        for k in ("BC", "N", "ORM"):
            g37.texture("T_Mine_Rock_" + k)
        src, dst = g37.SRC, g37.TEXS
        g37.SRC, g37.TEXS = src.replace("/Mine/", "/Nature/"), NATURE + "Textures"
        for k in ("BC", "N"):
            g37.texture("T_Main_Volcano_" + k)
        g37.SRC, g37.TEXS = src, dst
    if "mats" in want:
        land.renew(NATURE + "Materials/M_Main_Terrain")
        rock.build_all()
    if "wall" in want:
        import import_workshop_g267 as shop
        g37.MESHES = {n: shop.ROCK[n] for n in ("SM_Cave_WorkshopWall",)}
        g37.do_import(list(g37.MESHES))
    g37.log("G-338 done: %s" % want)


if __name__ == "__main__":
    main()

"""
G-52: rubber duck, garden gnome, mirror ball, bowling ball and golden toilet, from SourceArt/Art/CaveFinds (made by Tools/Blender/build_cave_finds_b_g52.py)
to /Game/Art/CaveFinds. The way in and the materials are those of import_cave_finds_a_g52.py.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_finds_b_g52.py [check] [SM_...]"
"""
import sys

import unreal

sys.path.insert(0, unreal.SystemLibrary.get_project_directory() + "Tools/UE5")
import import_cave_finds_a_g52 as a  # noqa: E402

# mesh: solids (centre, size | radius) that roll and fall well, screen sizes of the LODs
MESHES = {
    "SM_Find_Duck": ([("ball", (-3.5, 0, 9.0), 9.0), ("ball", (5.0, 0, 8.6), 8.6), ("ball", (6.2, 0, 20.0), 6.6)], (1.0, 0.18, 0.06)),
    "SM_Find_Gnome": ([("box", (0, 0, 2.6), (24, 25, 5.2)), ("box", (0, 0, 21), (21, 25, 32)), ("ball", (-0.5, 0, 38), 9.5), ("box", (-4.5, 0, 52), (8, 8, 18))], (1.0, 0.22, 0.07)),
    "SM_Find_Disco": ([("ball", (0, 0, 0), 21.8)], (1.0, 0.20, 0.07)),
    "SM_Find_Bowling": ([("ball", (0, 0, 0), 10.9)], (1.0, 0.12, 0.04)),
    "SM_Find_GoldToilet": ([("box", (0, 0, 16), (28, 22, 32)), ("box", (11.5, 0, 37), (46, 42, 9)), ("box", (-25.8, 0, 56), (19, 46, 41)), ("box", (-14, 0, 64), (7, 35, 46))], (1.0, 0.28, 0.09)),
}

if __name__ == "__main__":
    a.MESHES = MESHES
    if "check" not in sys.argv:
        a.meshes([n for n in sys.argv[1:] if n in MESHES])
    a.check()

"""
G-269: the panel beside the rocket and the lit glass of its lamps (Tools/Blender/build_rocket_panel_g269.py) to /Game/Art/Rocket/Panel.
It takes the place of /Game/Art/Props/Gameplay/SM_RocketConsole. No map is opened or saved.

  lamps      only the light of the lamps
  check      only sizes, triangles, LODs, slots, collision

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<project>/Tools/UE5/import_rocket_panel_g269.py"
"""
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = unreal.SystemLibrary.get_project_directory()
SRC, DEST = ROOT + "SourceArt/Art/Rocket/Panel/", "/Game/Art/Rocket/Panel"
LENS_GLOW = "/Game/Art/Ships/Shared/M_BoatGlow"
LAMPS = {"MI_RocketPanel_Green": ((0.03, 0.9, 0.08), 2.2), "MI_RocketPanel_Amber": ((1.0, 0.28, 0.01), 2.6)}
MESHES = {"SM_RocketPanel": ((1.0, 1.0), (0.50, 0.50), (0.20, 0.22), (0.07, 0.08)), "SM_RocketPanel_Lens": ((1.0, 1.0),)}
# where the panel stops one: middle and size (cm), its front looks along +X
BOXES = (
    ((-1, 0, 48), (82, 188, 104)),                                                 # the desk, what stands under it too: nobody crawls in
    ((-27, 0, 140), (24, 190, 100)),                                               # the board with the television
    ((-14, 100, 68), (22, 20, 136)),                                               # the pipes
    ((-14, -103, 50), (46, 24, 40)),                                               # the fuse box
)


def say(m):
    unreal.log_warning("VV [G269] " + m)


def kit():
    """The import of G-216, without its last lines, which do its own work: one way to bring in a baked set"""
    with open(os.path.join(HERE, "import_rocket_delivery_g216.py"), encoding="utf-8") as f:
        text = f.read()
    space = {"__name__": "g216", "__file__": __file__}
    exec(compile(text[:text.index("\ntodo = ")], "import_rocket_delivery_g216.py", "exec"), space)
    space["SRC"], space["DEST"] = SRC, DEST
    return space


def boxes_in(mesh):
    out = []
    for at, size in BOXES:
        e = unreal.KBoxElem()
        for k, v in (("center", unreal.Vector(*at)), ("x", size[0]), ("y", size[1]), ("z", size[2])):
            e.set_editor_property(k, v)
        out.append(e)
    agg = unreal.KAggregateGeom()
    agg.set_editor_property("box_elems", out)
    mesh.get_editor_property("body_setup").set_editor_property("agg_geom", agg)


def main():
    k = kit()
    sm = k["editor"]()
    if "check" not in sys.argv:
        if "lamps" not in sys.argv:
            k["material"]("RocketPanel", 2048, 1024)
        for n, (colour, glow) in LAMPS.items():
            path = DEST + "/Materials/" + n
            mi = unreal.load_asset(path) if k["EAL"].does_asset_exist(path) else k["TOOLS"].create_asset(n, DEST + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            k["MEL"].set_material_instance_parent(mi, unreal.load_asset(LENS_GLOW))
            k["MEL"].set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*colour, 1.0))
            k["MEL"].set_material_instance_scalar_parameter_value(mi, "Glow", glow)
            k["MEL"].update_material_instance(mi)
            k["save"](mi)
        for n, lods in MESHES.items() if "lamps" not in sys.argv else ():
            k["mesh_in"](sm, SRC, DEST, n, lods, lambda s: unreal.load_asset(k["GLOW"] if s.endswith("LampGlow") else DEST + "/Materials/MI_RocketPanel"))
        if "lamps" not in sys.argv:
            mesh = unreal.load_asset(DEST + "/SM_RocketPanel")
            boxes_in(mesh)
            k["save"](mesh)
    k["SETS"]["panel"] = ("RocketPanel", 2048, 1024, MESHES)
    k["check"]("panel")
    say("done")


main()

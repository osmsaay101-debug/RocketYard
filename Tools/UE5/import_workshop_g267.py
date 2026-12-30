"""
G-267, G-268: brings the hidden workshop of the mine into the project: its rock (build_workshop_rock_g268.py), what stands in it (build_workshop_props_g267.py)
and the drawings on its walls (draw_workshop_sheets_g267.py). The way of import_mine_g37.py. Then: place_workshop_g267.py

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_workshop_g267.py [rock] [props] [mats]"
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_mine_g37 as g37  # noqa: E402

ROCK = {
    "SM_Cave_WorkshopChamber": (g37.CAVE, g37.BIG, (-1235, -1740, -27, 2020, 1740, 780), "old"),
    "SM_Cave_WorkshopWall": (g37.CAVE, g37.BIG, (-360, -600, -100, 89, 720, 880), "self"),
    "SM_Cave_WorkshopDoor": (g37.CAVE, g37.ONE, (-64, -183, -74, 14, 181, 339), "self"),
    "SM_Cave_PassageThroat": (g37.CAVE, g37.ONE, (-165, -169, -12, -28, 180, 337), "self"),
    "SM_Cave_RubbleFrame": (g37.CAVE, g37.BIG, (-129, -519, -162, 345, 525, 586), "self"),
}
MID, SMALL = ((1.0, 1.0), (0.45, 0.35), (0.18, 0.12)), ((1.0, 1.0), (0.4, 0.15), (0.15, 0.06))
PROPS = {
    "SM_Shop_Bench": (g37.DEST, MID, (5, -114, 0, 102, 114, 150), "boxes"),
    "SM_Shop_BigWall": (g37.DEST, MID, (-83, -235, -7, 17, 236, 296), "boxes"),
    "SM_Shop_MapWall": (g37.DEST, MID, (-81, -173, -6, 6, 170, 255), "boxes"),
    "SM_Shop_Engine": (g37.DEST, MID, (-96, -61, -2, 108, 110, 295), "boxes"),
    "SM_Shop_Anvil": (g37.DEST, SMALL, (-27, -43, 0, 33, 27, 82), "boxes"),
    "SM_Shop_Scrap": (g37.DEST, MID, (-64, -113, -16, 84, 87, 154), "boxes"),
    "SM_Shop_Stove": (g37.DEST, SMALL, (-193, -31, 0, 49, 79, 263), "boxes"),
    "SM_Shop_Bed": (g37.DEST, SMALL, (-103, -55, 0, 103, 56, 24), "boxes"),
    "SM_Shop_CrateTable": (g37.DEST, SMALL, (-32, -42, 0, 32, 43, 62), "boxes"),
    "SM_Shop_GasLamp": (g37.DEST, SMALL, (-10, -12, 0, 12, 12, 50), "boxes"),
}
SHEETS = "M_Mine_WorkshopSheets"


def sheets():
    """Paper: the picture and nothing else"""
    tex, path = g37.texture("T_Mine_WorkshopSheets_BC"), g37.MATS + "/" + SHEETS
    if g37.EAL.does_asset_exist(path):
        return
    g = g37.Graph(SHEETS)
    g.out(g.node("TextureSample", texture=tex), "BASE_COLOR", "RGB")
    g.out(g.node("Constant", r=0.93), "ROUGHNESS")
    g.out(g.node("Constant", r=0.15), "SPECULAR")
    g.save()


def main():
    want = [a for a in sys.argv[1:] if a in ("rock", "props", "mats")] or ["rock", "mats", "props"]
    g37.SETS = ("Workshop",)
    g37.OTHER[SHEETS] = g37.MATS + "/" + SHEETS
    if "mats" in want:
        g37.do_materials(("Workshop",))
        sheets()
    g37.MESHES = dict(**(ROCK if "rock" in want else {}), **(PROPS if "props" in want else {}))
    if not g37.MESHES:
        return
    g37.do_import(list(g37.MESHES))
    boxes = json.load(open(g37.SRC + "boxes_g267.json"))
    for n in PROPS:
        if n in g37.MESHES:
            mesh = unreal.load_asset(g37.DEST + "/" + n)
            agg = unreal.KAggregateGeom()
            agg.set_editor_property("box_elems", g37.box_elems([(b[:3], b[3:6], b[6], b[7], b[8]) for b in boxes[n]]))
            mesh.get_editor_property("body_setup").set_editor_property("agg_geom", agg)
            g37.EAL.save_asset(g37.DEST + "/" + n, only_if_is_dirty=False)
            g37.log("%s has %d boxes" % (n, len(boxes[n])))


if __name__ == "__main__":
    main()

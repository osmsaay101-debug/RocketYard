"""
G-189: the plants are not in the game any more (the user did not want them), only SM_Dorm_WallLamp is.
G-187: brings the plants and the wall lamp of the dorm yard into the project (models: Tools/Blender/build_dorm_garden_g187.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_dorm_garden_g187.py [SM_ names]"

Changes no map. In Unreal the wall is at Y = 0 and Bed, Ivy and WallLamp reach to +Y. SM_Dorm_WallLamp_Glass has the origin of the
lamp and the material of the yard masts' glass: custom primitive data 0 is its brightness (0 = off).
Plants have wind: a placed one wants world_position_offset_disable_distance (optimize_dorm_g30.py `map` sets it from its PLANTS).
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import optimize_dorm_g30 as opt
import place_dorm_west_g27 as west

EAL, V, DEST = unreal.EditorAssetLibrary, unreal.Vector, west.DEST
P = "SM_Dorm_Garden_"
# wind: height in cm the bend is measured by, how far the top moves, how much the tips flutter. Tyre, drum and box share the
# material of their plants: the low numbers keep them still to the eye.
WIND = {"TyreA": (75, 0.8, 0.5), "TyreB": (75, 0.8, 0.5), "Drum": (120, 2.0, 0.6), "BedA": (100, 2.5, 0.8), "BedB": (100, 3.0, 0.8), "Hedge": (90, 0.5, 0.7),
        "IvyA": (320, 0.0, 0.9), "IvyB": (320, 0.0, 0.9), "PalletBox": (130, 1.8, 0.6), "WildTuft": (50, 4.0, 1.0)}
ROUND = lambda r, z0, z1: [(0, 0, z0, z1, 2 * r * a, 2 * r * b) for a, b in ((0.92, 0.40), (0.72, 0.72), (0.40, 0.92))]
EDGE = [(0, 81.5, -5, 14, 300, 16), (-141.5, 37, -5, 14, 16, 74), (141.5, 37, -5, 14, 16, 74)]
BOXES = {"TyreA": ROUND(53, -4, 32), "TyreB": ROUND(53, -4, 32), "Drum": ROUND(29.5, -4, 50), "PalletBox": [(0, 0, -5, 43, 121, 55)], "Hedge": [(0, 0, -5, 82, 200, 44)],
         "BedA": EDGE, "BedB": EDGE}                                                  # middle x, y, from z, to z, size x, y


def log(m):
    unreal.log_warning("VV [G187] " + m)


class NoList:
    """opt.do_lods also goes through every prop of the island when no far copy is asked for; not here"""
    def __getattr__(self, k):
        return getattr(EAL, k)

    def list_assets(self, *a, **k):
        return []


def boxes(mesh, rows):
    body, agg, elems = mesh.get_editor_property("body_setup"), unreal.KAggregateGeom(), []
    for x, y, z0, z1, sx, sy in rows:
        b = unreal.KBoxElem()
        b.set_editor_property("center", V(x, y, (z0 + z1) / 2.0))
        for k, v in (("x", sx), ("y", sy), ("z", z1 - z0)):
            b.set_editor_property(k, float(v))
        elems.append(b)
    agg.set_editor_property("box_elems", elems)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)


def glass(name):
    t, o = unreal.AssetImportTask(), unreal.FbxImportUI()
    t.filename, t.destination_path, t.destination_name = west.SRC + name + ".fbx", DEST, name
    t.replace_existing = t.automated = True
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    o.static_mesh_import_data.combine_meshes = True
    o.static_mesh_import_data.generate_lightmap_u_vs = False
    o.static_mesh_import_data.auto_generate_collision = False
    t.options = o
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    mesh = unreal.load_asset(DEST + "/" + name)
    mesh.set_material(0, unreal.load_asset(west.MATS + "/M_Dorm_YardMast_Glass"))
    SM().remove_collisions(mesh)
    EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False)


def SM():
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def main(only):
    unreal.load_module("StaticMeshEditor")
    want = lambda n: not only or n in only
    plants = [n for n in WIND if want(P + n)]
    solid = [n for n in (P + "Stones", "SM_Dorm_WallLamp") if want(n)]
    west.LAYOUT["meshes"] = {P + n: {"collision": "none", "lods": False, "parent": "M_Dorm_Foliage"} for n in plants}
    west.LAYOUT["meshes"].update({n: {"collision": "none"} for n in solid})
    west.do_import([P + n for n in plants] + solid)
    for n in plants:
        h, bend, flutter = WIND[n]
        west.instance("MI_Dorm_Garden_" + n, "M_Dorm_Foliage", {s: "T_Dorm_Garden_%s_%s" % (n, s) for s in ("BC", "N", "ORM")}, {"Height": h, "Bend": bend, "Flutter": flutter})
    if plants:
        opt.EAL = NoList()
        opt.do_lods([P + n for n in plants])
    for n in plants:
        if n in BOXES:
            mesh = unreal.load_asset(DEST + "/" + P + n)
            boxes(mesh, BOXES[n])
            EAL.save_asset(DEST + "/" + P + n, only_if_is_dirty=False)
    if want("SM_Dorm_WallLamp_Glass"):
        glass("SM_Dorm_WallLamp_Glass")
    for n in [P + n for n in plants] + solid + ["SM_Dorm_WallLamp_Glass"] * want("SM_Dorm_WallLamp_Glass"):
        mesh = unreal.load_asset(DEST + "/" + n)
        b = mesh.get_bounding_box()
        log("%s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f, tris %s, boxes %d, %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())], SM().get_simple_collision_count(mesh),
            [mesh.get_material(i).get_name() for i in range(len(mesh.static_materials))]))


main([a for a in sys.argv[1:] if a.startswith("SM_")])

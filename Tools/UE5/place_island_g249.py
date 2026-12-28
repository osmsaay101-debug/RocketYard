"""
G-249 … G-260: every change these items make to Map_Island_Main, and the assets they need. Can be run again on a newer map.

  assets  corn picture, night boat and trade tables, pier and shack models, tree pictures and far versions
  map     buoy ring, bushes, two trees, corn field, shack, the drunkard's boat

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_island_g249.py assets"      (then "... map")
"""
import json
import math
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
MAP = "/Game/Maps/Main/Map_Island_Main"
EAL, V = unreal.EditorAssetLibrary, unreal.Vector
DORM = "/Game/Art/DormIsland"


def log(m):
    unreal.log_warning("VV [G249] " + m)


def tables():
    data = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()) + "Data/"
    F = unreal.DataTableFunctionLibrary
    for name in ("DT_NightBoats", "DT_TradeGoods"):
        dt = EAL.load_asset("/Game/Data/" + name)
        ok = F.fill_data_table_from_csv_file(dt, data + name + ".csv")
        log("%s ok=%s saved=%s rows=%s" % (name, ok, EAL.save_loaded_asset(dt, False), [str(r) for r in F.get_data_table_row_names(dt)][:8]))


def assets():
    argv, sys.argv = sys.argv, sys.argv[:1]
    tables()
    import import_quota_strip_g88 as strip
    strip.bring("T_CHUD_IconCorn")
    import import_workzones_g35 as zones
    zones.do_import(["SM_Fish_GrandPier", "SM_Fish_BoatScrap"])
    import place_main_nature_g34 as nature
    nature.do_import(["TreeA", "TreeB", "TreeC"])
    import optimize_dorm_g30 as far
    far.base.import_textures(["T_Dorm_SeaTree_ORM"])
    far.do_lods(["SM_Dorm_SeaTree"])
    sys.argv = argv


def do_map():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    acts = {}
    for a in sub.get_all_level_actors():
        acts.setdefault(a.get_actor_label(), a)

    def still(label, mesh, loc, yaw=0.0, scale=V(1, 1, 1), folder="MainIsland"):
        a = sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, unreal.Rotator(yaw=yaw))
        a.set_actor_label(label)
        a.set_folder_path(folder)
        k = a.static_mesh_component
        k.set_static_mesh(unreal.load_asset(mesh))
        k.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        a.set_actor_scale3d(scale)
        return a

    for label in [n for n in acts if n.startswith("G260_") or n == "G251_BoatScrap"]:
        sub.destroy_actor(acts.pop(label))

    # G-259: the drunkard's boat at the pier and its trader; G-252: what stood in the hole in the corn
    gone = [n for n in ("Dorm_Boat_Antique_CoveNE", "K1_PirateBoat_Antique", "Farm_Detailed_SecretCrates", "Farm_Detailed_SecretLight") if n in acts]
    for label in gone:
        sub.destroy_actor(acts.pop(label))
    field = next(a for a in acts.values() if isinstance(a, unreal.DenseCornfieldManager))
    plain = unreal.get_default_object(field.get_class())
    field.set_editor_property("avoid_zones", [])
    field.set_editor_property("field_outline", plain.get_editor_property("field_outline"))

    # G-257: one walks through the small bushes
    bushes = 0
    for a in acts.values():
        if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh and a.static_mesh_component.static_mesh.get_name() in ("SM_Nature_Bush", "SM_Dorm_ShoreBush"):
            a.static_mesh_component.set_collision_profile_name("NoCollision")
            bushes += 1

    # G-255: the two trees somebody added to the yard are pictures only: now they are trees like the others
    trees = 0
    for label in ("Eklenen_Agac_1", "Eklenen_Agac_2"):
        old = acts.get(label)
        if not old or isinstance(old, unreal.ChoppableTree):
            continue
        at, yaw, size, folder, mesh = old.get_actor_location(), old.get_actor_rotation().yaw, old.get_actor_scale3d(), old.get_folder_path(), old.static_mesh_component.static_mesh
        sub.destroy_actor(old)
        a = sub.spawn_actor_from_class(unreal.ChoppableTree, at, unreal.Rotator())
        a.set_actor_label(label)
        a.set_folder_path(folder)
        k = a.get_editor_property("tree_mesh")
        k.set_static_mesh(mesh)
        k.set_relative_rotation(unreal.Rotator(yaw=yaw), False, False)
        k.set_relative_scale3d(size)
        trees += 1

    # G-251: in the bait shack
    hut = acts["WorkFish_BaitShack"]
    still("G251_BoatScrap", "/Game/Art/WorkZones/SM_Fish_BoatScrap", hut.get_actor_location(), hut.get_actor_rotation().yaw, hut.get_actor_scale3d(), str(hut.get_folder_path()))

    # G-260: the ring
    ring = json.load(open(os.path.join(HERE, "buoy_ring_g260.json")))
    sea, folder = acts["Dorm_StraitBuoy_N01"].get_actor_location().z, "MainIsland/BuoyRing"
    buoy, net = (acts[n].static_mesh_component.static_mesh.get_path_name().split(".")[0] for n in ("Dorm_StraitBuoy_N01", "Dorm_BuoyWire_N01"))
    long = unreal.load_asset(net).get_bounding_box()
    long = long.max.y - long.min.y
    for i, (p, q) in enumerate(zip(ring[:-1], ring[1:])):
        d = math.dist(p, q)
        a = still("G260_Net_%02d" % i, net, V((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, sea), math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) - 90.0, V(1, d / long, 1), folder)
        a.static_mesh_component.set_editor_property("cast_shadow", False)
        still("G260_Buoy_%02d" % i, buoy, V(p[0], p[1], sea), float(i * 53 % 360), V(1, 1, 1), folder)
    log("gone %s, bushes %d, trees %d, ring %d nets of %.0f cm, saved %s" % (gone, bushes, trees, len(ring) - 1, long, unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)))


if __name__ == "__main__":
    for word, job in (("assets", assets), ("map", do_map)):
        if word in " ".join(sys.argv[1:]).split():
            job()

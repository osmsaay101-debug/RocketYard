# G-79 - the load of the tuktuk is in the save. Two runs, one after the other:
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g79_tuktuk_save.py                                    (loads the bed, writes the save)
#   PIE_EXTRA_ARGS="-RYLoadSave" Tools/Tests/run_pie_test.sh Tools/Tests/test_g79_tuktuk_save.py       (opens the island from it)
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T


def f():
    t = T.actors(0, unreal.Tuktuk)
    if T.gm().was_loaded_from_save():
        T.check("the island was opened from the save, with the load on the bed (host and guest)", len(t) == 1 and [T.actors(k, unreal.Tuktuk)[0].count_load() for k in (0, 1)] == [15, 15],
                str([T.actors(k, unreal.Tuktuk)[0].count_load() for k in (0, 1)]))
        near = [o for o in T.actors(0, unreal.CaveOddity) if o.get_attach_parent_actor() is None]
        T.check("the two stones on the ground lie where they were", len(near) == 2 and all((o.get_actor_location() - t[0].get_actor_location()).length() < 400 for o in near), str([str(o.get_actor_location()) for o in near]))
        r = [t[0].get_actor_transform().inverse_transform_location(o.get_actor_location()) for o in T.actors(0, unreal.CaveOddity) if o.get_attach_parent_actor() == t[0]]
        T.check("the load lies between the boards", all(-175 < v.x < -18 and abs(v.y) < 72 and 60 < v.z < 190 for v in r), str(len(r)))
    else:
        T.check("a new island starts with an empty bed", t[0].count_load() == 0)
        t[0].debug_load("Wood", 9)
        t[0].debug_load("Hay", 6)
        for y in (-200, -260):
            it = unreal.InventoryItemData()
            for n, v in dict(item_id="Stone", display_name="Tas", quantity=1, quota_value=1).items():
                it.set_editor_property(n, v)
            unreal.RYTestLibrary.drop_item_for_test(T.world(0), it, t[0].get_actor_transform().transform_location(unreal.Vector(-60, y, 90)))


def g():
    if not T.gm().was_loaded_from_save():
        T.check("the save was written", T.gm().save_island_now())


T.run("g79_tuktuk_save", [(2.0, f), (3.0, g), (0.3, lambda: None)])

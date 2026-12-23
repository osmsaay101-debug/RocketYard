# G-79 - the load of the tuktuk is in the save. Two runs, one after the other:
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g79_tuktuk_save.py                                    (loads the bed, writes the save)
#   PIE_EXTRA_ARGS="-RYLoadSave" Tools/Tests/run_pie_test.sh Tools/Tests/test_g79_tuktuk_save.py       (opens the island from it)
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T


def f():
    t = T.actors(0, unreal.Tuktuk)
    if T.gm().was_loaded_from_save():
        T.check("the island was opened from the save, with the load on the bed (host and guest)", len(t) == 1 and [T.actors(k, unreal.Tuktuk)[0].count_load() for k in (0, 1)] == [27, 27],
                str([T.actors(k, unreal.Tuktuk)[0].count_load() for k in (0, 1)]))
    else:
        T.check("a new island starts with an empty bed", t[0].count_load() == 0)
        t[0].debug_load("Wood", 20)
        t[0].debug_load("Corn", 7)
        T.check("the save was written", T.gm().save_island_now())


T.run("g79_tuktuk_save", [(2.0, f), (0.5, lambda: None)])

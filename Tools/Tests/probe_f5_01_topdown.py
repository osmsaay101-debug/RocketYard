# F5-01 probe: top-down pictures around the dorm pier and the guard ship, to pick the sea lanes
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector

def cap():
    T.capture(0, V(20000, -14700, 30000), V(20000, -14699, 0), "pier_top")
    T.capture(0, V(5650, -6800, 30000), V(5650, -6799, 0), "guard_top")
    T.capture(0, V(10000, -8000, 90000), V(10000, -7999, 0), "island_top")
    T.check("captured", True)

T.run("probe_f5_01_topdown", [(3.0, cap), (1.0, lambda: None)])

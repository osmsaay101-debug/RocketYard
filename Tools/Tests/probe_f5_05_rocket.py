# F5-05 probe: picture of the finished rocket (shown) from the console side
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector
R = {}

def s():
    for a in T.actors(0, unreal.StaticMeshActor):
        m = a.static_mesh_component.static_mesh
        if m and m.get_name() == "SM_Rocket_Flyer":
            R["r"] = a
            a.set_actor_hidden_in_game(False)
    T.check("rocket", "r" in R)

def cap():
    c = R["r"].get_actor_location()
    T.capture(0, c + V(0, -1500, 700), c + V(0, 0, 600), "rocket_side")
    T.capture(0, c + V(900, -900, 1500), c + V(0, 0, 500), "rocket_high")

T.run("probe_f5_05_rocket", [(3.0, s), (1.0, cap), (1.0, lambda: None)])

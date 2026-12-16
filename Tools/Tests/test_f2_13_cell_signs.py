# F2-13 - The dorm cell numbers are sign models now: no TextRender actor left on the map, every cell has a
# number sign outside and inside, and they read from where a player stands (screenshots from the host's view).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics


def by_label(prefix):
    return sorted([a for a in T.actors(0, unreal.StaticMeshActor) if a.get_actor_label().startswith(prefix)],
                  key=lambda a: a.get_actor_label()) if hasattr(unreal.StaticMeshActor, "get_actor_label") else []


def s_count():
    tr = T.actors(0, unreal.TextRenderActor)
    T.check("no TextRender actor left on the map", len(tr) == 0, str([a.get_name() for a in tr]))
    signs = [a for a in T.actors(0, unreal.StaticMeshActor)
             if a.static_mesh_component.static_mesh and a.static_mesh_component.static_mesh.get_name().startswith("SM_CellNumber_")]
    names = sorted(a.static_mesh_component.static_mesh.get_name() for a in signs)
    T.check("16 cell number signs (01-08, outside and inside)", len(signs) == 16 and all(names.count("SM_CellNumber_%02d" % n) == 2 for n in range(1, 9)),
            "%d: %s" % (len(signs), names))
    S["signs"] = signs


S = {}


def look_at(sign, dist):
    p = T.pawn(0)
    f = sign.get_actor_forward_vector()
    target = sign.get_actor_location()
    stand = target + f * dist
    stand.z = target.z - 140.0
    unreal.RYTestLibrary.move_later(G.get_player_controller(T.world(0), 0).get_controlled_pawn(), stand, 0.0)
    rot = unreal.MathLibrary.find_look_at_rotation(stand + unreal.Vector(0, 0, 60), target)
    T.pc(0).set_control_rotation(rot)


def s_outside():
    sign = next(a for a in S["signs"] if a.static_mesh_component.static_mesh.get_name() == "SM_CellNumber_03" and a.get_actor_forward_vector().x < 0) \
        if any(a.get_actor_forward_vector().x < 0 for a in S["signs"]) else S["signs"][0]
    look_at(sign, 320.0)


def s_inside():
    ins = [a for a in S["signs"] if a.static_mesh_component.static_mesh.get_name() == "SM_CellNumber_03"]
    sign = [a for a in ins if a.get_actor_forward_vector().x > 0]
    look_at(sign[0] if sign else ins[-1], 200.0)


T.run("f2_13_cell_signs", [(3.0, s_count), (0.5, s_outside), (1.5, lambda: T.shot(0, "outside_cell_03")),
                           (1.0, s_inside), (1.5, lambda: T.shot(0, "inside_cell_03")), (1.5, lambda: None)])

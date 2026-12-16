# F4-H1 - Before/after pictures of the cave interior: the central hall around the mine shaft, the hall seen from the
# tunnel, and the shaft from above with the elevator cage. VIEW_LABEL=before|after names the files.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T
V = unreal.Vector
LABEL = os.environ.get("VIEW_LABEL", "run")


def s_in():
    p = T.actors(0, unreal.CaveEntrancePortalActor)[0]
    unreal.RYTestLibrary.move_later(T.pawn(0), p.get_actor_location() + p.get_actor_forward_vector() * 900.0 + V(0, 0, 150), 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), p.get_actor_location() + p.get_actor_forward_vector() * 900.0 + V(0, 140, 150), 0.0)


def s_dig():
    # Open the top of the shaft (as test_f4_04_elevator does) so the hole in the hall floor shows
    g = T.actors(0, unreal.VoxelMineGrid)[0]
    for z in (-50, -130):
        for x, y in ((0, 0), (70, 70), (70, -70), (-70, 70), (-70, -70), (0, 95), (0, -95), (95, 0), (-95, 0)):
            g.debug_pickaxe_carve_at_local(T.pawn(0), V(x, y, z))


def shots():
    e = T.actors(0, unreal.MineElevator)[0]
    c = e.get_actor_location()
    hide = [T.pawn(0), T.pawn(1)]
    T.capture(0, V(c.x + 700, c.y - 700, c.z + 420), V(c.x, c.y, c.z - 80), "%s_shaft_from_hall" % LABEL, hide)
    T.capture(0, V(c.x, c.y, c.z + 600), V(c.x + 1, c.y, c.z - 400), "%s_shaft_from_above" % LABEL, hide)
    T.capture(0, V(-1800, 2300, 520), V(-1800, 3700, 300), "%s_hall_from_tunnel" % LABEL, hide)
    T.capture(0, V(-1800, 1150, 700), V(-1800, 2400, 480), "%s_entrance_tunnel" % LABEL, hide)
    T.capture(0, V(-1800, 5000, 420), V(-1800, 7000, 200), "%s_crystal_chamber" % LABEL, hide)


T.run("f4_h1_views_" + LABEL, [(3.0, s_in), (2.0, shots), (0.0, s_dig), (2.0, lambda: T.capture(0, V(-1800 + 500, 3700 - 500, 600), V(-1800, 3700, 150), "%s_dug_shaft" % LABEL, [T.pawn(0), T.pawn(1)])), (1.0, lambda: None)])

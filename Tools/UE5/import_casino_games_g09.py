"""
G-09: the casino ship with its playable games.

  parts    SM_Casino_* (build_casino_games_g09.py) -> /Game/Art/Ships/Casino: the ships' materials, far versions, no collision; dice, stool: only those
  ship     SM_Boat_Casino and SM_Boat_Casino_Games over the old assets, with their collision boxes (the map is not touched)
  table    DT_ShipFits (all rows are written again; row "Casino" has three croupiers: dice, blackjack, roulette)

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_casino_games_g09.py parts ship table"

Needs MI_Ship_* and M_ShipGlass (import_ships_g50.py tex mat), which are in the project already.
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.SystemLibrary.get_project_directory(), "Tools", "UE5"))
import import_ships_g50 as ships  # noqa: E402  (do_mesh, do_table, slot_material)

old, EAL, MEL = ships.old, ships.EAL, ships.MEL
DEST = "/Game/Art/Ships/Casino"
# far versions: (share of the triangles, screen size); a thing 25 cm wide is 0.07 of the picture's height at 3.5 m
FAR = {"SM_Casino_SlotReel": ((1.0, 1.0), (0.45, 0.07), (0.15, 0.025)),
       "SM_Casino_WheelRotor": ((1.0, 1.0), (0.45, 0.25), (0.15, 0.10)),
       "SM_Casino_RouletteRotor": ((1.0, 1.0), (0.45, 0.12), (0.15, 0.045))}
MANY = ("SM_Casino_Chip_", "SM_Casino_Ball")                 # drawn by instanced components


def allow_instances(mesh):
    """The switch is on the base material; without it the instances would be grey in a packaged game."""
    use = unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
    for s in mesh.static_materials:
        base = s.material_interface.get_base_material()
        if not MEL.has_material_usage(base, use):
            MEL.set_material_usage(base, use)
            MEL.recompile_material(base)
            EAL.save_loaded_asset(base, only_if_is_dirty=False)
            ships.log("%s may be used by instances now: %s" % (base.get_name(), MEL.has_material_usage(base, use)))


def do_parts(only="SM_Casino_"):
    sm = old.subsystem()
    for n in json.load(open(ships.SRC + "CasinoGames.json", encoding="utf8"))["culls"]:
        if not n.startswith(only):
            continue
        path = DEST + "/" + n
        if EAL.does_asset_exist(path):                       # the old slots and far versions would stay
            was = unreal.load_asset(path)
            sm.remove_lods(was)
            was.set_editor_property("static_materials", [])
        mesh = old.mesh_task(ships.SRC + n + ".fbx", DEST, n)
        if not mesh:
            continue
        for i, s in enumerate(mesh.static_materials):
            mesh.set_material(i, ships.slot_material(str(s.material_slot_name)))
        if n in FAR:
            old.lods(sm, mesh, FAR[n])
        for i in range(sm.get_lod_count(mesh)):
            b = sm.get_lod_build_settings(mesh, i)
            b.set_editor_property("use_full_precision_u_vs", True)
            b.set_editor_property("generate_lightmap_u_vs", False)
            sm.set_lod_build_settings(mesh, i, b)
        sm.remove_collisions(mesh)
        bs = mesh.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)   # simple = nothing: hands and traces go through
        mesh.set_editor_property("body_setup", bs)
        if n.startswith(MANY):
            allow_instances(mesh)
        EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
        old.report(sm, mesh)


if __name__ == "__main__":
    steps = {"parts": do_parts, "dice": lambda: do_parts("SM_Casino_Die"), "stool": lambda: do_parts("SM_Casino_SlotStool"), "ship": lambda: ships.do_mesh(["Casino"]), "table": lambda: ships.do_table([])}
    for w in sys.argv[1:] or ["parts", "ship", "table"]:
        steps[w]()

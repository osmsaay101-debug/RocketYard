# G-15 - The art slots: with a mesh assigned (not left empty), every hand-worked station still comes up and runs.
#   The map is not touched: for the test only, the classes' defaults get engine meshes in their art slots, a fresh copy
#   of each station is spawned next to the host, and it ticks for a while on both machines. The defaults are put back
#   at the end. Checks: every copy spawned, is still alive after ticking, the client got it, and no Python error.
#   The fishing line's art is tried on a real cast (a bobber without a caster removes itself by design).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

CUBE = unreal.load_asset("/Engine/BasicShapes/Cube.Cube")
SPHERE = unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere")
CYL = unreal.load_asset("/Engine/BasicShapes/Cylinder.Cylinder")

ART = [
    (unreal.CaveWorkNode, {"crack_mark_mesh": CUBE, "lock_stone_mesh": SPHERE, "chisel_mesh": CYL}),
    (unreal.CookingSpot, {"meat_mesh": SPHERE}),
    (unreal.SolitaryCell, {"lock_body_mesh": CUBE, "pick_mesh": CYL}),
    (unreal.DiceDealer, {"die_mesh": CUBE}),
    (unreal.ArmWrestleTable, {"forearm_mesh": CYL}),
    (unreal.MineOreNode, {"vein_spot_mesh": SPHERE}),
    (unreal.ChoppableTree, {"notch_mesh": CUBE}),
    (unreal.SmeltingBellows, {"bellows_body_mesh": CUBE}),
    (unreal.SmeltingFurnace, {"molten_ingot_mesh": CUBE, "ember_glow_mesh": SPHERE}),
    (unreal.RocketSiteBase, {"rig_frame_mesh": CUBE, "bolt_panel_mesh": CUBE, "bolt_head_mesh": CYL, "weld_plate_mesh": CUBE,
                             "weld_bead_mesh": SPHERE, "fuel_tank_mesh": CYL, "gauge_dial_mesh": CYL, "gauge_needle_mesh": CUBE,
                             "wrench_prop_mesh": CUBE, "torch_prop_mesh": CYL, "hose_prop_mesh": CYL}),
]
S = {"saved": [], "spawned": []}


def s_assign():
    for cls, props in ART:
        cdo = unreal.get_default_object(cls)
        for k, v in props.items():
            try:
                S["saved"].append((cdo, k, cdo.get_editor_property(k)))
                cdo.set_editor_property(k, v)
            except Exception as e:
                T.check("%s.%s can be set as a default" % (cls.__name__, k), False, str(e))
    T.log("art slots set on %d classes" % len(ART))


def s_spawn():
    me = T.pawn(0)
    base = me.get_actor_location()
    fwd = me.get_actor_forward_vector()
    side = unreal.Vector(-fwd.y, fwd.x, 0)
    for i, (cls, _) in enumerate(ART):
        loc = base + fwd * (600.0 + 250.0 * (i // 4)) + side * (250.0 * (i % 4) - 375.0)
        a = unreal.RYTestLibrary.spawn_actor_for_test(me, cls, loc, unreal.Rotator(0, 0, 0))
        S["spawned"].append((cls, a, loc))
        T.check("%s with art assigned spawned" % cls.__name__, a is not None)


def c_alive():
    for cls, a, loc in S["spawned"]:
        if a is None:
            continue
        alive = a in T.actors(0, cls)
        T.check("%s with art assigned is still up after ticking" % cls.__name__, alive)
        rep = False
        try:
            rep = a.get_editor_property("replicates")
        except Exception:
            pass
        if rep:
            on_client = any((c.get_actor_location() - loc).length() < 300.0 for c in T.actors(1, cls))
            T.check("%s with art assigned reached the client" % cls.__name__, on_client)
    T.shot(0, "art_slots_host")


def s_restore():
    for cdo, k, v in S["saved"]:
        try:
            cdo.set_editor_property(k, v)
        except Exception:
            pass
    for _, a, _ in S["spawned"]:
        if a is not None:
            a.destroy_actor()
    T.log("defaults put back")


def s_fish():
    # the bobber only lives with a caster: the line art is tried on a real cast by the host
    cdo = unreal.get_default_object(unreal.FishingBobber)
    S["saved"].append((cdo, "line_segment_mesh", cdo.get_editor_property("line_segment_mesh")))
    cdo.set_editor_property("line_segment_mesh", CYL)
    me = T.pawn(0)
    unreal.RYTestLibrary.call_later(me.get_tools_component(), "Server_EquipToolSlot 3", 0.0)
    unreal.RYTestLibrary.call_later(me.get_tools_component(), "Server_CastFishingLine 0.6", 0.6)


def c_fish():
    bs = T.actors(0, unreal.FishingBobber)
    T.log("bobbers after the cast: %d" % len(bs))
    T.check("a cast line with the line art assigned comes up and draws (bobbers %d)" % len(bs), len(bs) >= 1)
    T.shot(0, "art_slots_fishing_line")


T.run("g15_art_slots", [(3.0, s_assign), (0.2, s_spawn), (4.0, c_alive), (0.2, s_fish), (2.5, c_fish), (0.5, s_restore)])

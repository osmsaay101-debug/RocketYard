# F5-08 - Fitting a rocket part takes its own steps from DT_RocketParts (at least two kinds a stage): bolts one by
# one, a weld held just long enough, fuel stopped before it overflows. The client's own assembly screen sends key
# presses and releases (over the network); the server times them on its own clock and fits the part itself.
# G-15: [E] at the site with a part ready now starts the hands-on rig session (test_g15_rocket_tactile); the screen's
# key path stays as a second judge, so this test opens the client's screen directly (the panel's own opener).
#   stage 1 (bolts, weld): bolts too fast strip -> start over; 4 bolts -> next step; weld too short / too long
#   -> not done; a good weld -> the part is fitted (stage 1), the team's part is used up
#   the old "part done" RPC is refused
#   stage 3 (bolts, fuel): overfilled tank spills (back to 0); two pumps that end in the band -> fitted (stage 3)
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector


def site(k=0):
    return T.actors(k, unreal.RocketSiteBase)[0]


def gs(k=0):
    return unreal.GameplayStatics.get_game_state(T.world(k))


def srv_copy():
    me = T.pawn(1)
    name = me.player_state.get_player_name()
    return [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name][0]


def stage(k=0):
    return int(site(k).get_editor_property("current_stage").value)


def members():
    return sorted([getattr(unreal.RocketStage, n) for n in dir(unreal.RocketStage) if n.startswith("STAGE")], key=lambda e: e.value)


def progress():
    r = site(0).get_assembly_progress_for(srv_copy().player_state)
    return r  # None when there is none


def prog_fields():
    p = progress()
    if p is None:
        return (0, 0, 0.0)
    return (p.step_index, p.bolts_done, round(p.fuel, 2))


def give_part(pid):
    owned = list(gs(0).get_editor_property("rocket_parts_owned"))
    owned.append(pid)
    gs(0).set_editor_property("rocket_parts_owned", owned)


def s_setup():
    T.check("steps from the table: frame = bolts + weld, fuel tanks = bolts + fuel",
            [str(x).split(".")[-1].split(":")[0] for x in unreal.RocketSiteBase.get_assembly_steps("RocketFrame")] == ["BOLT", "WELD"]
            and [str(x).split(".")[-1].split(":")[0] for x in unreal.RocketSiteBase.get_assembly_steps("FuelTanks")] == ["BOLT", "FUEL"],
            str([unreal.RocketSiteBase.get_assembly_steps(p) for p in ("RocketFrame", "FuelTanks")]))
    every = all(len(set(str(x) for x in unreal.RocketSiteBase.get_assembly_steps(p))) >= 2
                for p in ("RocketFrame", "TitaniumHull", "FuelTanks", "RocketEngine", "NavChip"))
    T.check("every stage has at least two different steps", every)
    site(0).set_editor_property("current_stage", members()[0])
    give_part("RocketFrame")
    spot = site(0).get_actor_location() + V(150, 0, 100)
    unreal.RYTestLibrary.move_later(srv_copy(), spot, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), spot, 0.0)


def s_open():
    # G-15: [E] begins the rig session now; the screen is opened on the client the way the panel opens itself
    T.pc(1).open_rocket_assembly(site(1))


def widget():
    for w in unreal.ObjectIterator(unreal.WBP_RocketAssemblyBase):
        try:
            if w.get_owning_player() == T.pc(1) and w.is_in_viewport():
                return w
        except Exception:
            pass
    return None


def c_open():
    S["w"] = widget()
    T.check("the client's assembly screen opened", S["w"] is not None)


def key(down):
    return lambda: unreal.RYTestLibrary.call_later(S["w"], "SetAssemblyKey %s" % ("true" if down else "false"), 0.0)


def tap():
    return [(0.0, key(True)), (0.08, key(False))]


def expect(label, want):
    def f():
        T.check("%s %s" % (label, prog_fields()), prog_fields() == want)
    return f


def s_cheat():
    srv_copy().get_controller().server_complete_rocket_assembly(site(0), "RocketFrame")


def c_stage1():
    T.check("a good weld: the server fitted the frame (stage %d)" % stage(), stage() == 1)
    T.check("the team's frame part was used up", "RocketFrame" not in [str(x) for x in gs(0).get_editor_property("rocket_parts_owned")])
    T.check("client sees stage 1", stage(1) == 1)


def s_to_stage2():
    site(0).set_editor_property("current_stage", members()[2])
    give_part("FuelTanks")


def c_stage3():
    T.check("fuel stopped in the band: the server fitted the fuel tanks (stage %d)" % stage(), stage() == 3)
    T.check("client sees stage 3", stage(1) == 3)


steps = [(3.0, s_setup), (1.0, s_open), (1.0, c_open)]
# stage 1, step 1: bolts
steps += tap() + [(0.4, expect("first bolt tightened: (step, bolts, fuel) =", (0, 1, 0.0)))]
# the second tap ~0.15 s after the first: over the 30 ms key filter, well under BoltMinInterval even with slow frames
steps += [(0.6, lambda: None)] + tap() + [(0.05, lambda: None)] + tap() + [(0.4, expect("bolts too fast strip, start over:", (0, 0, 0.0)))]
for i in range(4):
    steps += [(0.5, lambda: None)] + tap()
steps += [(0.5, expect("4 bolts one by one: on to the weld", (1, 0, 0.0)))]
# stage 1, step 2: weld
steps += [(0.0, key(True)), (0.4, key(False)), (0.5, expect("weld held 0.4 s: too short, not done", (1, 0, 0.0)))]
steps += [(0.0, key(True)), (2.4, key(False)), (0.5, expect("weld held 2.4 s: burnt, not done", (1, 0, 0.0)))]
steps += [(0.0, s_cheat), (0.5, lambda: T.check("the old 'part done' RPC is refused (stage %d)" % stage(), stage() == 0))]
steps += [(0.0, key(True)), (1.4, key(False)), (0.8, c_stage1)]
# stage 3: bolts, then fuel
steps += [(0.0, s_to_stage2), (0.6, lambda: None)]
for i in range(4):
    steps += [(0.5, lambda: None)] + tap()
steps += [(0.5, expect("fuel tanks: 4 bolts done, on to the fuel", (1, 0, 0.0)))]
steps += [(0.0, key(True)), (4.3, key(False)), (0.5, expect("pumped 4.3 s: the tank overflowed and spilled", (1, 0, 0.0)))]
steps += [(0.0, key(True)), (2.0, key(False)), (0.5, expect("pumped 2.0 s: half full", (1, 0, 0.5)))]
steps += [(0.0, key(True)), (1.5, key(False)), (0.8, c_stage3)]
T.run("f5_08_rocket_assembly", steps)

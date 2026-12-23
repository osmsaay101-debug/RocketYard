# G-74 - the player's volume stays as set when the camera fade at the mine's entrance ends, on the way in and out.
# Needs a sound device:  PIE_SOUND=1 Tools/Tests/run_pie_test.sh Tools/Tests/test_g74_volume.py
# RY_OLD=1 plays with the engine's own camera manager (the game before G-74): the checks fail then.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

SET = 0.05  # what the settings of this project copy hold, see run below
V = unreal.Vector

if os.environ.get("RY_OLD") == "1":
    for c in (unreal.PC_PrisonerController, unreal.PC_PrisonerController_K2):
        unreal.get_default_object(c).set_editor_property("player_camera_manager_class", unreal.PlayerCameraManager)


def volume(k):
    return unreal.RYTestLibrary.get_game_volume(T.pawn(k))


def expect(label):
    for k in (0, 1):
        v = volume(k)
        T.check("%s: %s plays at the set volume" % (label, T.side(k)), abs(v - SET) < 0.001, "volume=%.3f set=%.3f" % (v, SET))


def fades():
    return [int(T.actors(k, unreal.CaveEntrancePortalActor)[0].get_local_fade_count()) for k in (0, 1)]


def go(forward):
    p = T.actors(0, unreal.CaveEntrancePortalActor)[0]
    host = T.pawn(0)
    guest = [x for x in T.actors(0, unreal.CH_Prisoner) if x != host][0]
    to = p.get_actor_location() + p.get_actor_forward_vector() * forward + V(0, 0, 80)
    host.set_actor_location(to, False, True)
    guest.set_actor_location(to + V(0, 120, 0), False, True)


def outside():
    T.log("camera manager: %s" % T.pc(0).player_camera_manager.get_class().get_name())
    expect("before")
    go(-900.0)


def inside():
    T.check("the way in faded the picture", min(fades()) >= 1, str(fades()))
    expect("in the mine")
    T.CTX["fades"] = fades()
    go(-900.0)


def back():
    T.check("the way out faded the picture", all(a > b for a, b in zip(fades(), T.CTX["fades"])), str(fades()))
    expect("outside again")


T.run("g74_volume", [(2.0, outside), (2.0, lambda: go(200.0)), (2.5, inside), (2.5, back)])

"""
G-267, G-268: the former crystal chamber becomes the hidden workshop of the prisoners who were here before us, and the way to it starts closed.
Ores, crystals and their blue light go; the rock wall with the secret door stands at the tunnel's lower end, the old doorway at the back is an open passage;
workshop, drawings, rest corner and gas lamps are set. The stones in the tunnel (ACaveRubbleBlocker) and the bench for the tools (AToolBench) are not in the map:
the game mode puts them there, at their Spot. Models: import_workshop_g267.py. Needs the C++ of G-268 for the door's new model.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_workshop_g267.py"

Can run again (after tidy_mountain_cave_g49.py, which would put the door back at its old place). Saves Map_Island_Main and Map_Cave_Interior.
"""
import math
import os
import re

import unreal

MAP, INNER = "/Game/Maps/Main/Map_Island_Main", "Map_Cave_Interior"
CAVE, SHOP = "/Game/Art/Cave/", "/Game/Art/MainIsland/Mine/"
FOLDER = "WorkZones/Mine/Workshop"
DOOR, OLD_DOOR, FLOOR = (-1800.0, 5830.0, 120.0), (-1800.0, 8035.0, 120.0), 120.0
V, R = unreal.Vector, unreal.Rotator

GONE = ["K1_Room2_IronOre_%02d" % i for i in range(1, 7)] + ["Crystal_Glow_1", "Crystal_Glow_2", "Cave_LanternPost_9", "Cave_LanternPost_10", "Cave_Light_9", "Cave_Light_10", "Cave_FloorBoulders_10"]
# what stays of the chamber makes room for the way (1.6 m to each side of x = -1800), the bench and the drawings: x, y, yaw
MOVED = {"Cave_RockPillar_6": (-1120, 6270, 130), "Cave_RockPillar_8": (-1150, 7870, 64), "Cave_FloorBoulders_8": (-1330, 6130, 105), "Cave_FloorBoulders_9": (-2545, 6190, 35), "Cave_FloorBoulders_11": (-1370, 7985, 178),
         "Cave_FloorBoulders_12": (-2330, 7985, 8), "Cave_Stalagmite_5": (-2590, 6420, 130), "Cave_Stalagmite_6": (-1010, 6490, -105), "Cave_Stalagmite_7": (-2350, 7200, 59), "Cave_Stalagmite_8": (-2570, 7980, -160),
         "Cave_CrateStack_8": (-2420, 6290, 74)}
# the lantern of the tunnel stands before the stones now: x, y, z
TUNNEL = {"Cave_LanternPost_8": (-2060, 5060, 238), "Cave_Light_8": (-2030, 5040, 473), "Cave_AmbientFill_3": (-1800, 5000, 500)}
# mesh, x, y, yaw, how far it is drawn
THINGS = [("SM_Shop_BigWall", -1135, 7270, 180, 7000), ("SM_Shop_Bench", -1155, 7165, 180, 6000), ("SM_Shop_Anvil", -1400, 6690, 155, 5000), ("SM_Shop_Engine", -1345, 7690, 200, 7000), ("SM_Shop_Scrap", -1090, 6600, 172, 5000),
          ("SM_Shop_Stove", -2455, 6885, 8, 5000), ("SM_Shop_CrateTable", -2290, 6735, 18, 4000), ("SM_Shop_Bed", -2425, 6545, 8, 4000), ("SM_Shop_Bed", -2440, 7075, -8, 4000), ("SM_Shop_MapWall", -2395, 7690, -22, 7000)]
# gas lamps on the ground: x, y, strength, reach; none casts shadows: the bench and the drawings are easier to see without, and it is cheaper. With the lantern on the tool bench and the fill light that is six lights in the room
LAMPS = [(-1500, 7235, 12.0, 1150), (-2150, 6860, 9.5, 950), (-2195, 7560, 9.5, 950), (-1530, 6165, 8.0, 850)]
FILL, FILL_TUNNEL, POST_TUNNEL = 1.0, 2.6, 9.0                                      # judged with the mine's steady eye at 1.6 (DT_DailyCave EyeSetTo)


def log(m):
    unreal.log_warning("VV [G267] " + m)


sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def level(name):
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).set_current_level_by_name(name):
        raise RuntimeError("no level " + name)


def put(cls, label, at, yaw=0.0):
    a = sub.spawn_actor_from_class(cls, V(*at), R(roll=0, pitch=0, yaw=yaw))
    a.set_actor_label(label)
    a.set_folder_path(FOLDER)
    return a


def mesh(path, label, at, yaw=0.0, far=0.0, shadow=True):
    a = put(unreal.StaticMeshActor, label, at, yaw)
    sm = unreal.load_asset(path)
    if not sm:
        raise RuntimeError("no mesh " + path)
    c = a.static_mesh_component
    c.set_static_mesh(sm)
    c.set_editor_property("ld_max_draw_distance", float(far))
    c.set_editor_property("cast_shadow", shadow)
    return a


def light(label, at, power, reach, sample):
    a = put(unreal.PointLight, label, at)
    c, old = a.get_component_by_class(unreal.PointLightComponent), sample.get_component_by_class(unreal.PointLightComponent)
    c.set_mobility(old.get_editor_property("mobility"))
    for k in ("use_inverse_squared_falloff", "light_falloff_exponent", "intensity_units", "source_radius", "volumetric_scattering_intensity"):
        c.set_editor_property(k, old.get_editor_property(k))
    c.set_editor_property("light_color", unreal.Color(r=255, g=176, b=96, a=255))
    c.set_editor_property("intensity", power)
    c.set_editor_property("attenuation_radius", float(reach))
    c.set_editor_property("cast_shadows", False)
    c.set_editor_property("specular_scale", 0.06)                                        # the rock's puddles would mirror the lamps as white spots
    c.set_editor_property("max_draw_distance", 3600.0)
    c.set_editor_property("max_distance_fade_range", 700.0)
    return a


def change_map():
    """Everything that is done on the open map -> the changed packages; does not save"""
    packages = {}
    touch = lambda a: packages.setdefault(a.get_outermost().get_name(), a.get_outermost())
    seen = {}
    for a in sub.get_all_level_actors():
        label = a.get_actor_label()
        if label in GONE or str(a.get_folder_path()) == FOLDER or a.get_class() == unreal.CaveSecretDoor.static_class():
            touch(a)
            sub.destroy_actor(a)
            continue
        seen[label] = a
    must = list(MOVED) + list(TUNNEL) + ["Cave_CrystalChamber", "Secret_Light_Lantern", "Cave_AmbientFill_4"]
    missing = [n for n in must if n not in seen]
    if missing:
        raise RuntimeError("not found: %s" % missing)
    for n in must:
        seen[n].modify()
        touch(seen[n])
    for n, (x, y, yaw) in MOVED.items():
        seen[n].set_actor_location_and_rotation(V(x, y, FLOOR), R(roll=0, pitch=0, yaw=yaw), False, True)
    for n, at in TUNNEL.items():
        seen[n].set_actor_location(V(*at), False, True)
    seen["Secret_Light_Lantern"].set_actor_location(V(DOOR[0] - 205, DOOR[1] - 85, DOOR[2] + 165), False, True)       # what the crooked lantern gives
    room = seen["Cave_CrystalChamber"].static_mesh_component
    room.modify()
    room.set_static_mesh(unreal.load_asset(CAVE + "SM_Cave_WorkshopChamber"))
    room.set_editor_property("override_materials", [])
    for n, power in (("Cave_AmbientFill_4", FILL), ("Cave_AmbientFill_3", FILL_TUNNEL)):
        fill = seen[n].get_component_by_class(unreal.PointLightComponent)
        fill.modify()
        fill.set_editor_property("intensity", power)
        fill.set_editor_property("specular_scale", 0.06)
        fill.set_editor_property("light_color", unreal.Color(r=222, g=178, b=138, a=255))

    seen["Cave_Light_8"].get_component_by_class(unreal.PointLightComponent).set_editor_property("intensity", POST_TUNNEL)
    level(MAP.split("/")[-1])
    touch(put(unreal.CaveSecretDoor, "K3_SecretDoor", DOOR, -90))
    level(INNER)
    rocks = [mesh(CAVE + "SM_Cave_WorkshopWall", "Shop_DoorWall", DOOR, -90), mesh(CAVE + "SM_Cave_PassageThroat", "Shop_PassageThroat", OLD_DOOR, -90), mesh(CAVE + "SM_Cave_RubbleFrame", "Shop_RubbleFrame", (-1800, 5270, 208), 90)]    # as ACaveRubbleBlocker::Spot
    touch(rocks[0])
    for a in rocks:
        a.static_mesh_component.set_editor_property("cast_shadow_as_two_sided", True)
    count = {}
    for name, x, y, yaw, far in THINGS:
        count[name] = count.get(name, 0) + 1
        mesh(SHOP + name, "Shop_%s_%d" % (name[8:], count[name]), (x, y, FLOOR), yaw, far)
    for i, (x, y, power, reach) in enumerate(LAMPS):
        mesh(SHOP + "SM_Shop_GasLamp", "Shop_GasLamp_%d" % (i + 1), (x, y, FLOOR), 40 + 77 * i, 5000, False)
        light("Shop_Light_%d" % (i + 1), (x, y, FLOOR + 62), power, reach, seen["Cave_Light_8"])
    level(MAP.split("/")[-1])
    log("changed: %s" % sorted(packages))
    return packages


# -- for pictures only: what the game mode and the new C++ put there --------------------------------------------------
def settle(text, broken=()):
    """The heap of CaveRubbleBlocker.cpp: its table and the same rule how the stones lie -> [(kind, x, y, z, yaw, tilt, scale)]"""
    kinds = {k: (float(r), float(t)) for k, r, t in re.findall(r'TEXT\("(\w+)"\), ([\d.]+)f, ([\d.]+)f, \d', text)}
    rows = re.findall(r"\{ (\w+), (-?[\d.]+)f, (-?[\d.]+)f, (-?[\d.]+)f, (-?[\d.]+)f, ([\d.]+)f \}", text.split("RUBBLE BEGIN")[1].split("RUBBLE END")[0])
    out = []
    for i, r in enumerate(rows):
        k, (x, y, yaw, tilt, s) = r[0], map(float, r[1:])
        z = -0.14 * x
        for j, (k2, x2, y2, z2, _, _, s2) in enumerate(out):
            away = math.hypot(x - x2, y - y2) / (kinds[k][0] * s * 0.55 + kinds[k2][0] * s2)
            if j not in broken and away < 0.92:
                z = max(z, z2 + kinds[k2][1] * s2 * math.sqrt(1 - away * away))
        out.append((k, x, y, z, yaw, tilt, s))
    return [o for i, o in enumerate(out) if i not in broken]


def stand_ins(stones=True, door_open=0.0, broken=()):
    src = os.path.join(unreal.SystemLibrary.get_project_directory(), "Source", "RocketYard")
    if stones:
        base = unreal.Transform(V(-1800, 5270, 208), R(roll=0, pitch=0, yaw=90))
        for i, (k, x, y, z, yaw, tilt, s) in enumerate(settle(open(os.path.join(src, "Cave", "CaveRubbleBlocker.cpp"), encoding="utf-8").read(), broken)):
            a = mesh("/Game/Art/DailyCave/SM_BreakRock_" + k, "tmp_%d" % i, (0, 0, 0))
            a.set_actor_transform(unreal.MathLibrary.compose_transforms(unreal.Transform(V(x, y, z), R(roll=tilt * 0.6, pitch=tilt, yaw=yaw), V(s, s, s)), base), False, True)
    text = open(os.path.join(src, "WorkStations", "ToolBench.cpp"), encoding="utf-8").read()
    at = [float(q) for q in re.search(r"AToolBench::Spot\((-?[\d.]+)f, (-?[\d.]+)f, (-?[\d.]+)f\)", text).groups()]
    bench = mesh("/Game/Art/DailyCave/SM_PickBench", "tmp_bench", at, 180)
    lamp = put(unreal.PointLight, "tmp_benchlight", (0, 0, 0))
    lamp.set_actor_location(unreal.MathLibrary.transform_location(bench.get_actor_transform(), V(14, 66.5, 156)), False, True)
    c = lamp.point_light_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    for k, v in (("intensity_units", unreal.LightUnits.CANDELAS), ("intensity", 6.5), ("attenuation_radius", 360.0), ("cast_shadows", False)):
        c.set_editor_property(k, v)
    c.set_light_color(unreal.LinearColor(1.0, 0.62, 0.3))
    door = next(a for a in sub.get_all_level_actors() if a.get_class() == unreal.CaveSecretDoor.static_class())
    door.set_actor_hidden_in_game(True)                                             # its class may still be the old one: slab, lantern and lever as plain meshes
    door.set_is_temporarily_hidden_in_editor(True)
    for q in door.get_components_by_class(unreal.PrimitiveComponent):
        q.set_visibility(False)
    slab = min(1.0, door_open * 4) * -75, max(0.0, door_open - 0.25) / 0.75 * 365
    T = door.get_actor_transform()
    for name, at, yaw in (("SM_Cave_WorkshopDoor", (slab[0], slab[1], 0), 0), ("SM_SecretDoor_LampBracket", (6, -235, 185), 0), ("SM_SecretDoor_LampArm", (6, -235, 185), 0),
                          ("SM_SecretDoor_LeverBase", (-268, -236, 0), 180), ("SM_SecretDoor_LeverHandle", (-268, -236, 28), 180)):
        a = mesh(CAVE + name, "tmp_" + name, (0, 0, 0))
        a.set_actor_transform(unreal.MathLibrary.compose_transforms(unreal.Transform(V(*at), R(roll=0, pitch=0, yaw=yaw)), T), False, True)


def main():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    packages = change_map()
    log("saved: %s" % unreal.EditorLoadingAndSavingUtils.save_packages(list(packages.values()), False))


if __name__ == "__main__":
    main()

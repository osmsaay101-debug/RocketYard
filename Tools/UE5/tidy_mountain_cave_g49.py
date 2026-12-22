"""
G-49: the cave inside the mountain, from its mouth to the rocket. Takes out what older versions left (rubble, noise, gas, cube props, rails that
lead nowhere, lanterns inside the rock, the gate that sent players to the old place of the rocket), lights the rooms and sets the secret door and
its tunnel. Models: Tools/Blender/build_secret_passage_g49.py, build_secret_door_props_g49.py.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/tidy_mountain_cave_g49.py"

Can run again. Saves Map_Island_Main and Map_Cave_Interior.
"""
import math

import unreal

MAP, ART, LIFT = "/Game/Maps/Main/Map_Island_Main", "/Game/Art/Cave/", "/Game/Art/MineElevator/"
FOLDER = "WorkZones/Mine/SecretPassage"
DOOR = (-1800.0, 8035.0, 120.0)
GONE = (
    "Cave_RocketSiloExitPortal", "RocketSiloPassage_Glow", "CaveGasZone_CrystalVault", "GasZone_EerieGlow", "CaveNoiseManager", "CaveRubble_DeepConnector",
    "CaveProp_OldPrisonRadio", "CaveProp_SF6Canister", "Cave_Rail_Hall_3", "Cave_CrateStack_4", "Cave_CrateStack_5", "Cave_CrateStack_6", "Cave_CrateStack_9", "Cave_FloorBoulders_6",
    "VolcanoMine_SecretPassage", "VolcanoMine_SecretCrates", "VolcanoMine_SecretRubble", "VolcanoMine_Light_Sec_1", "VolcanoMine_Cart_Ext",
    "NightGuide_RocketPath_1", "NightGuide_RocketPath_2", "NightGuide_RocketPath_3", "RocketSilo_Light_Tunnel1")
# four rails of the same length from the mouth down to the hall (the last two lay in each other)
RAILS = {"Cave_Rail_Slope_%d" % (i + 1): (-1800, 749 + 499.5 * i, 506.7 - 69.7 * i) for i in range(4)}
LIGHTS = {"Cave_Light_": (6.0, 1050.0), "Cave_AmbientFill_": (0.35, 2000.0), "Crystal_Glow_": (3.0, 1100.0)}
# timber frames in the tunnel: middle on the floor and the way it runs there (degrees)
FRAMES = [((-1741, 8412), 59), ((-1688, 8650), 97), ((-1815, 8840), 135), ((-1893, 9010), 104)]


def log(m):
    unreal.log_warning("VV [G49] " + m)


unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
packages, seen = {}, set()
for a in sub.get_all_level_actors():
    label = a.get_actor_label()
    pack = a.get_outermost()
    if label in GONE or str(a.get_folder_path()) == FOLDER:
        packages[pack.get_name()] = pack
        if label in GONE:
            log("removed %s (%s)" % (label, a.get_class().get_name()))
        sub.destroy_actor(a)
        continue
    if label in RAILS:
        a.modify()
        a.set_actor_location(unreal.Vector(*RAILS[label]), False, True)
        a.set_actor_scale3d(unreal.Vector(0.84, 1, 1))
        packages[pack.get_name()] = pack
        seen.add(label)
    for start, (power, reach) in LIGHTS.items():
        if label.startswith(start):
            lc = a.get_component_by_class(unreal.PointLightComponent)
            lc.modify()
            lc.set_editor_property("intensity", power)
            lc.set_editor_property("attenuation_radius", reach)
            packages[pack.get_name()] = pack
            seen.add(start)
missing = (set(RAILS) | set(LIGHTS)) - seen
if missing:
    raise RuntimeError("not found: %s" % sorted(missing))


def put(cls, label, at, yaw=0.0, roll=0.0):
    a = sub.spawn_actor_from_class(cls, unreal.Vector(*at), unreal.Rotator(roll=roll, pitch=0, yaw=yaw))
    a.set_actor_label(label)
    a.set_folder_path(FOLDER)
    packages[a.get_outermost().get_name()] = a.get_outermost()
    return a


def mesh(path, label, at, yaw=0.0, scale=(1, 1, 1), far=0.0, shadow=True):
    a = put(unreal.StaticMeshActor, label, at, yaw)
    a.set_actor_scale3d(unreal.Vector(*scale))
    c = a.static_mesh_component
    sm = unreal.load_asset(path)
    if not sm:
        raise RuntimeError("no mesh " + path)
    c.set_static_mesh(sm)
    c.set_editor_property("ld_max_draw_distance", far)
    c.set_editor_property("cast_shadow", shadow)
    return a


def light(label, at, power, reach):
    a = put(unreal.PointLight, label, at)
    c = a.get_component_by_class(unreal.PointLightComponent)
    old = sample.get_component_by_class(unreal.PointLightComponent)
    c.set_mobility(old.get_editor_property("mobility"))
    for k in ("use_inverse_squared_falloff", "light_falloff_exponent", "intensity_units", "light_color", "cast_shadows", "source_radius", "volumetric_scattering_intensity", "specular_scale"):
        c.set_editor_property(k, old.get_editor_property(k))
    c.set_editor_property("intensity", power)
    c.set_editor_property("attenuation_radius", reach)
    c.set_editor_property("max_draw_distance", 3500.0)
    c.set_editor_property("max_distance_fade_range", 600.0)


sample = next(a for a in sub.get_all_level_actors() if a.get_actor_label() == "Cave_Light_9")
door = put(unreal.CaveSecretDoor, "K3_SecretDoor", DOOR, -90)
mesh(ART + "SM_Cave_SecretPassage", "Secret_Passage", DOOR, -90)
mesh(ART + "SM_Cave_MouthCollar", "Cave_MouthCollar", (-1800, 480, 540), 90)
clue = mesh(ART + "SM_SecretDoor_ClueBoard", "Secret_ClueBoard", (DOOR[0] + 262, DOOR[1] - 16, DOOR[2]), -90, far=3000.0)
for i, ((x, y), run) in enumerate(FRAMES):
    r = math.radians(run)
    sx, sy = -math.sin(r), math.cos(r)
    for k, s in enumerate((-1, 1)):
        mesh(LIFT + "SM_MineTimber_Post", "Secret_Post_%d%s" % (i + 1, "LR"[k]), (x + sx * 112 * s, y + sy * 112 * s, 245), run + 90 * k, (1, 1, 1.22), 3500.0)
    mesh(LIFT + "SM_MineTimber_Beam", "Secret_Beam_%d" % (i + 1), (x, y, 377), run + 90, (1.24, 1.15, 1), 3500.0)
    if i != 1:
        mesh(LIFT + "SM_MineTimber_Lamp", "Secret_Lamp_%d" % (i + 1), (x, y, 366), run, (1, 1, 1), 3000.0, False)
        light("Secret_Light_%d" % (i + 1), (x, y, 318), 2.2, 560.0)
light("Secret_Light_Lantern", (DOOR[0] + 40, DOOR[1] - 190, 330), 2.6, 850.0)                     # what the crooked lantern gives: shows the board, too
light("Secret_Light_Tunnel", (DOOR[0] - 20, DOOR[1] + 215, 300), 2.2, 480.0)
log("saved %s: %s" % (sorted(packages), unreal.EditorLoadingAndSavingUtils.save_packages(list(packages.values()), False)))

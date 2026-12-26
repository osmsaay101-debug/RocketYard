"""
G-117: the casino ship with one dice table and a blackjack table for eight, and cards that do not glare.

  import            SM_Boat_Casino and SM_Boat_Casino_Games (build_ship_casino_g50.py), DT_CasinoGames, DT_ShipFits
  look out=C:/..    pictures of the blackjack table at night with cards on it; nothing is saved
                    paper=0.6,0.3: these brightnesses of the cards, place after place; only=own,house: these views only
                    old=1: the table before G-117; needs the old M_PlayingCard and SM_Boat_Casino_Games in Content/_old_g117
                    lamps=C:/../Casino.json: the ship's lamps before G-169 from an older json, table lamps as they were then
                    only=hall,cash,lounge,outside: the rooms and the ship from the pier; time=1: how long one picture takes to draw

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/casino_tables_g117.py import"
"""
import json
import math
import os
import sys
import time

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_ships_g50 as ships  # noqa: E402
import ship_lamps_g169 as ship_lamps  # noqa: E402

old, EAL = ships.old, unreal.EditorAssetLibrary
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
V, R, RL = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary
KINDS = {"slot": "Slot", "wheel": "Wheel", "blackjack": "Blackjack", "roulette": "Roulette"}


def say(m):
    unreal.log_warning("VV [G117] " + m)


def ship():
    return json.load(open(ships.SRC + "Casino.json", encoding="utf8"))


def do_import():
    ships.do_mesh(["Casino"])
    ships.do_table([])
    d = ship()
    k = d["scale"]
    path = old.ROOT + "Content/Data/DT_CasinoGames.csv"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("---,Kind,Place,Yaw\n")
        for g in d["games"]:
            f.write('%s,%s,"(X=%.3f,Y=%.3f,Z=%.3f)",%.1f\n' % (g["name"], KINDS[g["kind"]], *[q / k for q in g["pos"]], g["yaw"]))
    dt = unreal.load_asset("/Game/Data/DT_CasinoGames")
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(dt, path)
    say("DT_CasinoGames ok=%s saved=%s" % (ok, EAL.save_loaded_asset(dt, False)))


def look(out):
    before = "old" in opt
    unreal.EditorLoadingAndSavingUtils.load_map(old.MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    A = old.actors()
    unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
    L = old.by_label()
    cap = A.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    rt = RL.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target = rt
    for a in A.get_all_level_actors():                                             # as IslandAtmosphereController has it at night
        if isinstance(a, unreal.PostProcessVolume):
            pp = a.get_editor_property("settings")
            say("%s unbound %s: %s" % (a.get_actor_label(), a.get_editor_property("unbound"), ["%s %s=%s" % (pp.get_editor_property("override_auto_exposure_" + q), q, pp.get_editor_property("auto_exposure_" + q))
                                                                                          for q in ("method", "bias", "min_brightness", "max_brightness", "low_percent", "high_percent")]))
        if isinstance(a, unreal.DirectionalLight):
            moon = a.actor_has_tag("MoonLight")
            a.light_component.set_intensity(1.55 if moon else 0.0)
            a.set_actor_rotation(R(pitch=-44, yaw=130) if moon else R(pitch=16, yaw=25), False)
        if isinstance(a, unreal.SkyLight):
            a.light_component.set_intensity(0.26)
    old.moor("Casino", 1, L)
    if before:
        L["Dorm_Boat_Casino_Games"].static_mesh_component.set_static_mesh(unreal.load_asset("/Game/_old_g117/SM_Boat_Casino_Games"))
    T = old.berth_pose("Casino", 1)
    deck = unreal.Transform(T.translation, T.rotation.rotator(), V(1, 1, 1))
    d = ship()
    lamps = json.load(open(old.ROOT + "Tools/UE5/ships_g50.json", encoding="utf8"))["lamp_scale"]["Casino"]

    def lamp(at, colour, lumens, radius, shine=1.0):
        a = A.spawn_actor_from_class(unreal.PointLight, at)
        k = a.get_component_by_class(unreal.PointLightComponent)
        k.set_mobility(unreal.ComponentMobility.MOVABLE)
        k.set_editor_properties(dict(intensity_units=unreal.LightUnits.LUMENS, intensity=lumens, attenuation_radius=radius, cast_shadows=False, specular_scale=shine))
        k.set_light_color(unreal.LinearColor(*colour))
    for q in (json.load(open(opt["lamps"], encoding="utf8")) if "lamps" in opt else d)["lights"]:
        ship_lamps.spawn(A, deck, q, lamps)
    for a in A.get_all_level_actors() if "lamps" not in opt else ():
        if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh and a.static_mesh_component.static_mesh.get_name().startswith("SM_Boat_Casino"):
            a.static_mesh_component.set_editor_property("cast_shadow_as_two_sided", True)
    shine = 1.0 if before else 0.15 if "lamps" in opt else 0.05

    def frame(at, yaw):
        return unreal.Transform(V(*at), R(0, 0, yaw), V(1, 1, 1)).multiply(deck)

    table = frame((-405, 262, 163) if before else [q for q in d["games"] if q["name"] == "blackjack"][0]["pos"], -90)
    lamp(table.transform_location(V(60, 40, 200) if before else V(80, 0, 205)), (1.0, 0.78, 0.42), 300, 450, shine)
    dice = frame(d["dealer0"]["feet"], d["dealer0"]["yaw"])
    lamp(dice.transform_location(V(60, 40, 200)), (1.0, 0.78, 0.42), 300, 450, shine)
    for t in (table, dice):
        w = t.rotation.rotator().yaw
        a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, t.translation, R(0, 0, w - 90))
        a.skeletal_mesh_component.set_skinned_asset_and_update(unreal.load_asset(ships.TRADERS + "/SK_Trader_Casino"))
    paper, card = unreal.load_asset("/Game/_old_g117/M_PlayingCard" if before else "/Game/Art/Props/Cards/MI_PlayingCard_Casino"), unreal.load_asset("/Game/Art/Props/Cards/SM_PlayingCard")
    size = 1.0 if before else 1.3
    papers, made = [float(q) for q in opt.get("paper", "0").split(",")], []

    def put(place, spot, yaw, number, glow, turned=False):
        """A card in the frame `place`; number 0..51"""
        q = unreal.Transform(V(*spot), R(roll=180 if turned else 0, pitch=0, yaw=yaw), V(size, size, size)).multiply(place)
        a = A.spawn_actor_from_class(unreal.StaticMeshActor, q.translation, q.rotation.rotator())
        k = a.static_mesh_component
        k.set_mobility(unreal.ComponentMobility.MOVABLE)
        k.set_static_mesh(card)
        a.set_actor_scale3d(V(size, size, size))
        m = k.create_dynamic_material_instance(0, paper)
        m.set_scalar_parameter_value("CardId", 255.0 if turned else float(number))
        m.set_scalar_parameter_value("Highlight", glow)
        if "paper" in opt:
            m.set_scalar_parameter_value("Brightness", papers[len(made) % len(papers)])
    angles = (-54, -18, 18, 54) if before else (-79, -53, -31, -10, 10, 31, 53, 79)
    hands = ((0, 12), (16, 34, 41), (22, 48), (9, 30, 13), (27, 5), (36, 49), (44, 2, 20), (51, 7))
    turn = 1 if before else 4
    for i, a in enumerate(angles):
        s, k = math.sin(math.radians(a)), math.cos(math.radians(a))
        x, y, yaw = (27 + 38 * k, 52 * s, math.degrees(math.atan2(-80 * s, -62 * k))) if before else (32 + 57 * k, 130 * s, math.degrees(math.atan2(-s, -k)))
        made = [0] * i
        mine = unreal.Transform(V(x, y, 95), R(0, 0, yaw), V(1, 1, 1)).multiply(table)
        step = 2.6 * size
        for j, n in enumerate(hands[i]):
            put(mine, (0, (j - (len(hands[i]) - 1) / 2) * step, 0.05 + 0.07 * j), 0, n, (0.34 if before else 1.0) if i == turn else 0.0)
    house = unreal.Transform(V(45 if before else 49, 0, 95), R(0, 0, 180), V(1, 1, 1)).multiply(table)
    put(house, (0, -3.9 * size, 0.05), 0, 24, 0.0)
    put(house, (0, 3.9 * size, 0.2), 0, 0, 0.0, True)

    def shoot(name, eye, at, fov):
        if "only" in opt and name.split("_", 1)[1] not in opt["only"].split(","):
            return
        cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, at), False, False)
        c.fov_angle = fov
        for _ in range(30):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(6):                                                         # no time passes here: only a cut lets the eye get used to the light, as it is in the game after a second
            c.set_editor_property("camera_cut_this_frame", True)
            c.capture_scene()
        RL.export_render_target(world, rt, out, name + ".png")
        runs = []
        for _ in range(3 if "time" in opt else 0):
            RL.read_render_target_pixel(world, rt, 0, 0)
            t = time.perf_counter()
            for _ in range(15):
                c.capture_scene()
            RL.read_render_target_pixel(world, rt, 0, 0)
            runs.append((time.perf_counter() - t) / 15 * 1000)
        say("picture %s%s" % (name, " %.1f ms" % min(runs) if runs else ""))
    P = lambda x, y, z: table.transform_location(V(x, y, z))
    stand = [(27 + 100 * math.cos(math.radians(a)), 118 * math.sin(math.radians(a))) if before else (20 + 152 * math.cos(math.radians(a)), 214 * math.sin(math.radians(a))) for a in angles]
    first, middle = stand[0], stand[turn]
    tag = "before_" if before else "after_"
    shoot(tag + "middle", P(*middle, 162), P(45, 0, 95), 90)
    shoot(tag + "end", P(*first, 162), P(60, 0, 95), 90)
    shoot(tag + "own", P(*middle, 162), P(middle[0] - 75, middle[1] * 0.6, 95), 50)
    shoot(tag + "house", P(*middle, 162), P(45, 0, 95), 32)
    shoot(tag + "end_house", P(*first, 162), P(45, 0, 95), 32)
    shoot(tag + "room", P(330, 150, 175), P(60, 0, 85), 85)
    shoot(tag + "hall", deck.transform_location(V(520, 0, 330)), deck.transform_location(V(-300, 0, 270)), 85)
    if "only" in opt:
        shoot(tag + "cash", deck.transform_location(V(-560, 60, 330)), deck.transform_location(V(-900, -20, 250)), 85)
        shoot(tag + "lounge", deck.transform_location(V(-90, 80, 600)), deck.transform_location(V(-800, -20, 500)), 85)
        shoot(tag + "outside", deck.transform_location(V(-300, -1500, 260)), deck.transform_location(V(-200, 0, 300)), 75)
    D = lambda x, y, z: dice.transform_location(V(x, y, z))
    if not before:                                                                 # 6 and 5 against 2 and 3, the stake and what the house adds
        for n, at, turn in (("Die", (104, -9, 97.3), R(180, 0, 20)), ("Die", (107, 8, 97.3), R(roll=0, pitch=-90, yaw=0)), ("DieHouse", (81, -8, 97.3), R(roll=0, pitch=90, yaw=0)), ("DieHouse", (79, 9, 97.3), R(roll=-90, pitch=0, yaw=25)),
                            ("Chip_50", (127, 0, 95), R(0, 0, 90)), ("Chip_50", (127, 4.3, 95), R(0, 0, 113))):
            q = unreal.Transform(V(*at), turn, V(1, 1, 1)).multiply(dice)
            a = A.spawn_actor_from_class(unreal.StaticMeshActor, q.translation, q.rotation.rotator())
            a.static_mesh_component.set_static_mesh(unreal.load_asset("/Game/Art/Ships/Casino/SM_Casino_" + n))
            if n.startswith("Die"):
                a.set_actor_scale3d(V(0.92, 0.92, 0.92))
        shoot(tag + "dice_lean", D(168, 0, 150), D(92, 0, 95), 90)
    shoot(tag + "dice", D(198, 0, 162), D(93, 0, 95), 90)


if __name__ == "__main__":
    if "import" in sys.argv[1:]:
        do_import()
    if "look" in sys.argv[1:]:
        look(opt["out"])

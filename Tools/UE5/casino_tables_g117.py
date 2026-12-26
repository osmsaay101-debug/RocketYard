"""
G-117: the casino ship with one dice table and a blackjack table for eight, and cards that do not glare.

  import            SM_Boat_Casino and SM_Boat_Casino_Games (build_ship_casino_g50.py), DT_CasinoGames, DT_ShipFits
  mat               M_Casino_Felt, the matt cloth and print of the tables (G-168)
  look out=C:/..    pictures of the tables at night, blackjack with cards on it; nothing is saved
                    paper=0.6,0.3: these brightnesses of the cards, place after place; only=own,house: these views only
                    felt=0: the ships' velvet on the tables as before G-168; beam=1: with the headlamp of whoever looks
                    old=1: the table before G-117; needs the old M_PlayingCard and SM_Boat_Casino_Games in Content/_old_g117
                    lamps=C:/../Casino.json: the ship's lamps before G-169 from an older json, table lamps as they were then
                    only=hall,cash,lounge,outside: the rooms and the ship from the pier; time=1: how long one picture takes to draw

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/casino_tables_g117.py import"
"""
import json
import math
import os
import sys
from types import SimpleNamespace
import time

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_ships_g50 as ships  # noqa: E402
import ship_lamps_g169 as ship_lamps  # noqa: E402

old, EAL, MEL = ships.old, unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
V, R, RL = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary
KINDS = {"slot": "Slot", "wheel": "Wheel", "blackjack": "Blackjack", "roulette": "Roulette"}
PARTS = "/Game/Art/Ships/Casino"
# G-168. In the ships' velvet (specular 0.32) every lamp was mirrored in the cloth, and the full ivory of the roulette numbers burnt out in the wide open eye of the night.
# Print is the most a white mark may have, Dye the most a strong colour may have (the red behind a number), Ground darkens the cloth, its green fields and everything else that is dark.
FELT = {"MacroAmt": 0.4, "RoughMin": 0.93, "Specular": 0.04, "Print": 0.38, "Dye": 0.18, "Ground": 0.5}
CLOTH = """
float Top = max(VC.r, max(VC.g, VC.b)), Low = min(VC.r, min(VC.g, VC.b));
float Gold = saturate(2.0 * (min(VC.r, VC.g) - VC.b) / max(Top, 0.001) - 0.5);      // stays gold instead of turning brown
float Green = saturate(2.0 * (VC.g - max(VC.r, VC.b)) / max(Top, 0.001) - 0.5);     // the field of the 0 belongs to the cloth
float Most = lerp(Print, Dye * lerp(1.0, 1.6, Gold), saturate((Top - Low) / max(Top, 0.001)));
float3 Col = BC * VC * min(1.0, Most / max(Top, 0.001)) * lerp(1.0, Ground, max(1.0 - smoothstep(0.15, 0.22, Top), Green));
Col *= 1.0 + ((M.r - 0.5) * 0.55 + (M2.b - 0.5) * 0.22) * MacroAmt;                // the slow tones of M_DormB_Master
Col *= lerp(float3(1, 1, 1), float3(1.05, 1.0, 0.90), (M.b - 0.5) * 2.0 * MacroAmt);
Rough = max(ORM.g, RoughMin); Occ = ORM.r * Shade;
return saturate(Col * lerp(0.45, 1.0, Shade));
"""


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


def do_mat():
    """M_Casino_Felt. ACasinoGame::UseFelt puts it on the tables in the game, so a new import of the models changes nothing."""
    P, path = unreal.MaterialProperty, PARTS + "/M_Casino_Felt"
    if EAL.does_asset_exist(path):                                                 # the games hold it open: only the text and the numbers change
        m = unreal.load_asset(path)
        top = MEL.get_material_property_input_node(m, P.MP_BASE_COLOR)
        top.set_editor_property("code", CLOTH.strip())
        for n in [*MEL.get_inputs_for_material_expression(m, top), MEL.get_material_property_input_node(m, P.MP_SPECULAR)]:
            if isinstance(n, unreal.MaterialExpressionScalarParameter):
                n.set_editor_property("default_value", FELT[str(n.get_editor_property("parameter_name"))])
    else:
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Casino_Felt", PARTS, unreal.Material, unreal.MaterialFactoryNew())
        kind, y = unreal.MaterialSamplerType, [-500]

        def node(cls, x, **props):
            n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y[0])
            y[0] += 150
            for k, v in props.items():
                n.set_editor_property(k, v)
            return n

        def picture(path, metres, sampler):                                       # the models' UVs are metres
            uv = node("TextureCoordinate", -1300, u_tiling=1.0 / metres, v_tiling=1.0 / metres)
            t = node("TextureSample", -900, texture=unreal.load_asset(path), sampler_type=sampler, sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
            assert MEL.connect_material_expressions(uv, "", t, "UVs")
            return t
        cloth, macro, vc = ships.G50 + "/Textures/T_ShipK_Fabric_", ships.DORM + "/Textures/T_DormB_Macro", node("VertexColor", -900)
        links = [("BC", picture(cloth + "BC", 0.6, kind.SAMPLERTYPE_COLOR), "RGB"), ("ORM", picture(cloth + "ORM", 0.6, kind.SAMPLERTYPE_MASKS), "RGB"), ("M", picture(macro, 7.7, kind.SAMPLERTYPE_MASKS), "RGB"),
                 ("M2", picture(macro, 1.9, kind.SAMPLERTYPE_MASKS), "RGB"), ("VC", vc, ""), ("Shade", vc, "A")]
        links += [(n, node("ScalarParameter", -900, parameter_name=n, default_value=v), "") for n, v in FELT.items() if n != "Specular"]
        F = unreal.CustomMaterialOutputType
        top, ins, outs = node("Custom", -400, code=CLOTH.strip(), output_type=F.CMOT_FLOAT3), [], []
        for name, _, _ in links:
            q = unreal.CustomInput()
            q.set_editor_property("input_name", name)
            ins.append(q)
        for name in ("Rough", "Occ"):
            q = unreal.CustomOutput()
            q.set_editor_properties({"output_name": name, "output_type": F.CMOT_FLOAT1})
            outs.append(q)
        top.set_editor_property("inputs", ins)
        top.set_editor_property("additional_outputs", outs)
        for name, src, pin in links:
            assert MEL.connect_material_expressions(src, pin, top, name), name
        for n, pin, prop in ((top, "return", P.MP_BASE_COLOR), (top, "Rough", P.MP_ROUGHNESS), (top, "Occ", P.MP_AMBIENT_OCCLUSION), (picture(cloth + "N", 0.6, kind.SAMPLERTYPE_NORMAL), "RGB", P.MP_NORMAL),
                             (node("ScalarParameter", -400, parameter_name="Specular", default_value=FELT["Specular"]), "", P.MP_SPECULAR)):
            assert MEL.connect_material_property(n, pin, prop), prop
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    say("M_Casino_Felt: %s; %d pixel instructions" % (FELT, MEL.get_statistics(m).num_pixel_shader_instructions))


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
    games, matt = L["Dorm_Boat_Casino_Games"].static_mesh_component, not before and opt.get("felt") != "0"
    if before:
        games.set_static_mesh(unreal.load_asset("/Game/_old_g117/SM_Boat_Casino_Games"))
    if matt:                                                                      # ACasinoGame::UseFelt
        games.set_material_by_name("ShipK_Fabric", unreal.load_asset(PARTS + "/M_Casino_Felt"))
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
    place = {g["name"]: frame(g["pos"], g["yaw"]) for g in d["games"]}
    roulette = place["roulette"]
    lamp(roulette.transform_location(V(60, 40, 200)), (1.0, 0.78, 0.42), 300, 450, shine)

    def part(where, name, at, yaw=0.0):
        """A moving part of a game (RouletteTable.cpp, PrizeWheel.cpp, SlotMachine.cpp)"""
        q = unreal.Transform(V(*at), R(0, 0, yaw), V(1, 1, 1)).multiply(where)
        k = A.spawn_actor_from_class(unreal.StaticMeshActor, q.translation, q.rotation.rotator()).static_mesh_component
        k.set_mobility(unreal.ComponentMobility.MOVABLE)
        k.set_static_mesh(unreal.load_asset(PARTS + "/SM_Casino_" + name))
        if matt and name.endswith("Rotor"):
            k.set_material_by_name("ShipK_Fabric", unreal.load_asset(PARTS + "/M_Casino_Felt"))
        return k
    rotors = [part(roulette, "RouletteRotor", (72, 0, 92)), part(place["wheel"], "WheelRotor", (24, 0, 142))]
    part(place["wheel"], "WheelFlap", (35, 0, 230))
    for i in (-1, 0, 1):
        part(place["slot_2"], "SlotReel", (33.5, 16.0 * i, 108))
    for n, at in (("Chip_10", (182, 14, 92.1)), ("Chip_50", (212, -13, 92.1)), ("Chip_100", (212, -13, 92.5)), ("Ball", (72, 19.2, 94.3))):
        part(roulette, n, at)
    for t in (table, dice, roulette):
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

    beam = A.spawn_actor_from_class(unreal.SpotLight, V(0, 0, 0))                   # the headlamp (CH_Prisoner)
    k = beam.get_component_by_class(unreal.SpotLightComponent)
    k.set_mobility(unreal.ComponentMobility.MOVABLE)
    k.set_editor_properties(dict(use_inverse_squared_falloff=False, light_falloff_exponent=6.0, intensity=24.0, attenuation_radius=1800.0, inner_cone_angle=18.0, outer_cone_angle=36.0, cast_shadows=False))
    k.set_light_color(unreal.LinearColor(1.0, 0.92, 0.74))
    k.set_visibility("beam" in opt)

    def shoot(name, eye, at, fov):
        if "only" in opt and name.split("_", 1)[1] not in opt["only"].split(","):
            return
        turn = unreal.MathLibrary.find_look_at_rotation(eye, at)
        cap.set_actor_location_and_rotation(eye, turn, False, False)
        beam.set_actor_location_and_rotation(eye + unreal.MathLibrary.greater_greater_vector_rotator(V(20, 0, 10), turn), turn, False, False)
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
    # G-168: as a player stands at them, and the numbers from near
    views = {}
    for name, where, eye, at, fov in (("roulette", roulette, (200, 118, 162), (195, 0, 92), 90), ("roulette_near", roulette, (200, 118, 162), (205, 0, 92), 40),
                                      ("roulette_top", roulette, (200, 95, 235), (200, 5, 92), 75), ("roulette_wheel", roulette, (150, 100, 165), (72, 0, 95), 55),
                                      ("wheel", place["wheel"], (200, 0, 150), (24, 0, 142), 75), ("slot", place["slot_2"], (150, 0, 150), (33, 0, 108), 70)):
        views[name] = (where.transform_location(V(*eye)), where.transform_location(V(*at)), fov)
        shoot(tag + name, *views[name])
    views.update(middle=(P(*middle, 162), P(45, 0, 95), 90), own=(P(*middle, 162), P(middle[0] - 75, middle[1] * 0.6, 95), 50), dice=(D(198, 0, 162), D(93, 0, 95), 90),
                 hall=(deck.transform_location(V(520, 0, 330)), deck.transform_location(V(-300, 0, 270)), 85))
    return SimpleNamespace(shoot=shoot, views=views, beam=k, games=games, rotors=rotors)


if __name__ == "__main__":
    if "import" in sys.argv[1:]:
        do_import()
    if "mat" in sys.argv[1:]:
        do_mat()
    if "look" in sys.argv[1:]:
        look(opt["out"])

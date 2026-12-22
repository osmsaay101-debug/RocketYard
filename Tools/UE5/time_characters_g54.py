"""G-54: drawing time and texture size of the characters, without opening the game. Nothing is saved.
A full round on the pier (8 prisoners, 2 guards) and the seven traders, seen close, from 11 m and from 35 m above (on the level a wall is in the way), each against the same empty view.
  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> [out=<folder>]"
"""
import sys
import time

import unreal

D, RIG = "/Game/Art/Characters/G50", "/Game/Art/Characters/Rigged"
OUT = [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("out=")]
V, R, RL = unreal.Vector, unreal.Rotator, unreal.RenderingLibrary
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
O = V(17700, -14900, 155)
cap = A.spawn_actor_from_class(unreal.SceneCapture2D, O)
c = cap.capture_component2d
c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
c.set_editor_property("always_persist_rendering_state", True)
rt = RL.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c.texture_target = rt


def ms(eye, at, fov):
    cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, at), False, False)
    c.fov_angle = fov
    for _ in range(12):
        c.capture_scene()
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    runs = []
    for _ in range(5):
        RL.read_render_target_pixel(world, rt, 0, 0)
        t = time.perf_counter()
        for _ in range(15):
            c.capture_scene()
        RL.read_render_target_pixel(world, rt, 0, 0)
        runs.append((time.perf_counter() - t) / 15 * 1000)
    return min(runs)


def rows():
    t = unreal.load_asset("/Game/Data/DT_CharacterLooks")
    names = [str(n) for n in unreal.DataTableFunctionLibrary.get_data_table_row_names(t)]
    col = unreal.DataTableFunctionLibrary.get_data_table_column_as_string(t, "Mesh")
    return {n: unreal.load_asset(b.split("'")[1] if "'" in b else b) for n, b in zip(names, col)}


looks = rows()
pris, guards = [m for n, m in looks.items() if n.startswith("Prisoner")], [m for n, m in looks.items() if n.startswith("Guard")]
assert pris and guards and all(pris + guards), looks
traders = [unreal.load_asset(D + "/SK_Trader_" + n) for n in ("Mafia", "Stoner", "Drunkard", "BlackMarket", "Casino", "Club", "GuardShip")]
VIEWS = (("near", V(0, 420, 130), 75), ("above", V(0, 330, 1100), 60), ("far", V(0, 900, 3400), 40))
empty = {n: ms(O + e, O + V(0, 0, 88), f) for n, e, f in VIEWS}
for title, crew in (("round (8 prisoners, 2 guards)", (pris * 8)[:8] + guards[:2]), ("7 traders", traders)):
    acts = []
    for i, m in enumerate(crew):
        a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, O + V((i - (len(crew) - 1) / 2) * 70, -60 * (i % 2), 0), R(0, 0, 0))
        a.skeletal_mesh_component.set_skinned_asset_and_update(m)
        acts.append(a)
    for n, e, f in VIEWS:
        t = ms(O + e, O + V(0, 0, 88), f)
        if OUT:
            RL.export_render_target(world, rt, OUT[0], "time_%s_%s.png" % (title.split()[-1].strip(')'), n))
        unreal.log_warning("VV %-30s %-7s %5.2f ms, empty %5.2f, characters %+5.2f" % (title, n, t, empty[n], t - empty[n]))
    for a in acts:
        A.destroy_actor(a)
total = 0
for m in {m.get_path_name(): m for m in pris + guards + traders}.values():
    own = 0
    for s in m.get_editor_property("materials"):
        if not isinstance(s.material_interface, unreal.MaterialInstanceConstant):       # the old V3 guard: his own material, not counted
            continue
        for t in unreal.MaterialEditingLibrary.get_material_instance_texture_parameter_value(s.material_interface, "BC"), \
                unreal.MaterialEditingLibrary.get_material_instance_texture_parameter_value(s.material_interface, "N"), \
                unreal.MaterialEditingLibrary.get_material_instance_texture_parameter_value(s.material_interface, "ORM"):
            if t:
                fmt = 1.0 if "NORMALMAP" in str(t.get_editor_property("compression_settings")) or (t.get_name().endswith("ORM") and t.blueprint_get_size_x() < 4096 and "G50" in t.get_path_name()) else .5
                own += t.blueprint_get_size_x() * t.blueprint_get_size_y() * fmt * 4 / 3 / 1048576
    total += own
    unreal.log_warning("VV %-24s textures about %5.1f MB at full size" % (m.get_name(), own))
unreal.log_warning("VV all characters: about %.0f MB if every one is seen up close (the engine streams smaller sizes otherwise)" % total)

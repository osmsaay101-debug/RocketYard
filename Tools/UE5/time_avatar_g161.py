"""G-161: drawing time of a full round of old characters (one mesh each) and of the new dressed bodies, each against the same empty pier. Nothing is saved.
  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="<this file> [out=<folder>]"
"""
import sys
import time

import unreal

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
    for _ in range(7):
        RL.read_render_target_pixel(world, rt, 0, 0)
        t = time.perf_counter()
        for _ in range(15):
            c.capture_scene()
        RL.read_render_target_pixel(world, rt, 0, 0)
        runs.append((time.perf_counter() - t) / 15 * 1000)
    return min(runs)


def old_rows():
    t = unreal.load_asset("/Game/Data/DT_CharacterLooks")
    names = [str(n) for n in unreal.DataTableFunctionLibrary.get_data_table_row_names(t)]
    col = unreal.DataTableFunctionLibrary.get_data_table_column_as_string(t, "Mesh")
    return {n: unreal.load_asset(b.split("'")[1] if "'" in b else b) for n, b in zip(names, col)}


looks = old_rows()
old = ([m for n, m in looks.items() if n.startswith("Prisoner")] * 8)[:8] + [m for n, m in looks.items() if n.startswith("Guard")][:2]
new = ["Prisoner_%d" % i for i in range(1, 9)] + ["Guard_1", "Guard_2"]
VIEWS = (("near", V(0, 420, 130), 75), ("8 m", V(0, 800, 260), 60), ("above", V(0, 330, 1100), 60), ("far", V(0, 900, 3400), 40))
for turn in range(2):                                       # twice: the laptop's speed wanders
    empty = {n: ms(O + e, O + V(0, 0, 88), f) for n, e, f in VIEWS}
    for title, crew in (("old", old), ("new", new)):
        acts = []
        for i, m in enumerate(crew):
            a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, O + V((i - (len(crew) - 1) / 2) * 70, -60 * (i % 2), 0), R(0, 0, 0))
            k = a.skeletal_mesh_component
            if isinstance(m, str):
                k.set_skinned_asset_and_update(unreal.load_asset("/Game/Art/Characters/Avatar/SK_Av_Body"))
                assert unreal.RYTestLibrary.dress_for_test(k, m, unreal.RYAvatarPresetRow()), m
            else:
                k.set_skinned_asset_and_update(m)
            acts.append(a)
        for n, e, f in VIEWS:
            t = ms(O + e, O + V(0, 0, 88), f)
            if OUT and turn:
                RL.export_render_target(world, rt, OUT[0], "time161_%s_%s.png" % (title, n.replace(" ", "")))
            unreal.log_warning("VV %d %s %-7s %5.2f ms, empty %5.2f, 10 characters %+5.2f" % (turn, title, n, t, empty[n], t - empty[n]))
        for a in acts:
            A.destroy_actor(a)

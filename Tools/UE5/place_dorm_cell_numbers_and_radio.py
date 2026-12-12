"""Place riveted numbered cell plaques (01..08) above every Dorm cell doorway
and place the interactive ADormRadioActor inside Cell #1!
"""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def run():
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sys = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sys.load_level(MAP_PATH)

    # Clean previous cell plaques / numbers / radio if re-running
    for a in list(actor_sys.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("Dorm_CellNum_", "Dorm_CellPlaque_", "K1_Dorm_Cell01_Radio")):
            actor_sys.destroy_actor(a)

    plaque_sm = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_CellNumberPlaque")
    radio_cls = unreal.load_class(None, "/Script/RocketYard.DormRadioActor")
    if not plaque_sm or not radio_cls:
        raise RuntimeError(f"Missing assets/class: plaque={plaque_sm}, radio_cls={radio_cls}")

    # Exact Cellblock transform from import_and_build_dorm_island.py
    CB_X = 10150.0
    CB_Y = -17200.0
    CB_Z = 445.0

    def cb_world(lx_m, ly_m, lz_m=0.0):
        return unreal.Vector(CB_X - ly_m * 100.0, CB_Y + lx_m * 100.0, CB_Z + lz_m * 100.0)

    cell_x_starts = [-8.4 + i * 4.0 for i in range(4)]
    cell_num = 1
    for side in (-1, 1):
        # side=-1 sits on +X world (east side of corridor), facing -X world (yaw = 180)
        # side=+1 sits on -X world (west side of corridor), facing +X world (yaw = 0)
        face_yaw = 180.0 if side == -1 else 0.0
        text_inward_m = 0.032 * (-side)  # 3.2cm toward corridor from plaque center

        for x0 in cell_x_starts:
            cx = x0 + 2.0
            py = side * 1.46
            pz = 2.40

            # 1) Riveted Steel & Mustard Plaque
            plaque = actor_sys.spawn_actor_from_class(
                unreal.StaticMeshActor,
                cb_world(cx, py, pz),
                unreal.Rotator(roll=0.0, pitch=0.0, yaw=face_yaw),
            )
            plaque.set_actor_label(f"Dorm_CellPlaque_{cell_num:02d}")
            plaque.set_folder_path("DormIsland/CellNumbers")
            plaque.static_mesh_component.set_static_mesh(plaque_sm)

            # 2) Crisp High-Contrast 3D Number ("01" .. "08")
            txt = actor_sys.spawn_actor_from_class(
                unreal.TextRenderActor,
                cb_world(cx, py + text_inward_m, pz),
                unreal.Rotator(roll=0.0, pitch=0.0, yaw=face_yaw),
            )
            txt.set_actor_label(f"Dorm_CellNum_{cell_num:02d}")
            txt.set_folder_path("DormIsland/CellNumbers")
            trc = txt.get_editor_property("text_render")
            trc.set_editor_property("text", f"{cell_num:02d}")
            trc.set_editor_property("world_size", 21.0)
            trc.set_editor_property("horizontal_alignment", unreal.HorizTextAligment.EHTA_CENTER)
            trc.set_editor_property("vertical_alignment", unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
            trc.set_editor_property("text_render_color", unreal.Color(r=242, g=204, b=64, a=255))

            cell_num += 1

    # 3) Place Interactive Retro Prison Radio inside Cell #1 (side=-1, x0=-8.4) right next to the bed!
    radio_loc = cb_world(-8.4 + 2.15, -4.85, 0.0)
    radio_rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=180.0)
    radio = actor_sys.spawn_actor_from_class(radio_cls, radio_loc, radio_rot)
    radio.set_actor_label("K1_Dorm_Cell01_Radio")
    radio.set_folder_path("DormIsland/Cell01")
    unreal.log(f"[DORM_RADIO_PLACED] K1_Dorm_Cell01_Radio at ({radio_loc.x:.0f}, {radio_loc.y:.0f}, {radio_loc.z:.0f})")

    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    unreal.log(f"[DORM_NUMBERS_RADIO_OK] Placed 8 cell plaques/numbers (01..08) + Cell 1 Radio! SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()

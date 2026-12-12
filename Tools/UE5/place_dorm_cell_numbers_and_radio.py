"""Place clearly visible numbered cell plaques (01..08) on the corridor side of every Dorm cell
doorway AND place ADormRadioActor directly in front of the mirror/sink inside Cell #1!
"""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def run():
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sys = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sys.load_level(MAP_PATH)

    # Clean previous cell plaques / numbers / radio
    for a in list(actor_sys.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("Dorm_CellNum_", "Dorm_CellPlaque_", "K1_Dorm_Cell01_Radio")):
            actor_sys.destroy_actor(a)

    plaque_sm = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_CellNumberPlaque")
    radio_cls = unreal.load_class(None, "/Script/RocketYard.DormRadioActor")
    if not plaque_sm or not radio_cls:
        raise RuntimeError(f"Missing assets/class: plaque={plaque_sm}, radio_cls={radio_cls}")

    # Read actual placed Dorm_Cellblock_Main and Dorm_Cell01_SinkMirror transforms from the level!
    cb_actor = None
    cell1_sink = None
    cell_sinks = {}
    for a in actor_sys.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl == "Dorm_Cellblock_Main":
            cb_actor = a
        elif lbl == "Dorm_Cell01_SinkMirror":
            cell1_sink = a
        if lbl.startswith("Dorm_Cell") and lbl.endswith("_SinkMirror"):
            cell_sinks[lbl] = a

    if cb_actor:
        cb_loc = cb_actor.get_actor_location()
        CB_X, CB_Y, CB_Z = cb_loc.x, cb_loc.y, cb_loc.z
        unreal.log(f"[DORM_REF] Dorm_Cellblock_Main at ({CB_X:.1f}, {CB_Y:.1f}, {CB_Z:.1f}), rot={cb_actor.get_actor_rotation()}")
    else:
        CB_X, CB_Y, CB_Z = 10150.0, -17200.0, 445.0

    # Local Cellblock meters (lx, ly, lz) -> World UU for yaw = +90 deg:
    # +X local -> +Y world; +Y local -> -X world
    def cb_world(lx_m, ly_m, lz_m=0.0):
        return unreal.Vector(CB_X - ly_m * 100.0, CB_Y + lx_m * 100.0, CB_Z + lz_m * 100.0)

    # Corridor walls sit at |ly| = 1.60m (half-thickness 0.12m -> corridor inner face at |ly| = 1.48m).
    # Place plaques cleanly on the CORRIDOR inner face (|ly| = 1.43m) and 3D text 5cm further into corridor (|ly| = 1.38m)!
    # Door openings are centered around x0 + 2.0m, lintel height ~2.38m.
    cell_x_starts = [-8.4 + i * 4.0 for i in range(4)]
    cell_num = 1
    for side in (-1, 1):
        # side=-1 -> +X world side of corridor, corridor is toward -X -> text front (+X) must face -X -> yaw = 180
        # side=+1 -> -X world side of corridor, corridor is toward +X -> text front (+X) must face +X -> yaw = 0
        # NOTE: In UE5, ATextRenderActor faces +X!
        face_yaw = 180.0 if side == -1 else 0.0
        plaque_y = side * 1.43
        text_y   = side * 1.37

        for x0 in cell_x_starts:
            cx = x0 + 2.0
            pz = 2.48

            # 1) Riveted Steel & Mustard Plaque
            plaque = actor_sys.spawn_actor_from_class(
                unreal.StaticMeshActor,
                cb_world(cx, plaque_y, pz),
                unreal.Rotator(roll=0.0, pitch=0.0, yaw=face_yaw),
            )
            plaque.set_actor_label(f"Dorm_CellPlaque_{cell_num:02d}")
            plaque.set_folder_path("DormIsland/CellNumbers")
            plaque.static_mesh_component.set_static_mesh(plaque_sm)
            plaque.set_actor_scale3d(unreal.Vector(1.0, 1.35, 1.35))

            # 2) Large High-Contrast 3D Number facing straight into the corridor ("01" .. "08")
            txt = actor_sys.spawn_actor_from_class(
                unreal.TextRenderActor,
                cb_world(cx, text_y, pz),
                unreal.Rotator(roll=0.0, pitch=0.0, yaw=face_yaw),
            )
            txt.set_actor_label(f"Dorm_CellNum_{cell_num:02d}")
            txt.set_folder_path("DormIsland/CellNumbers")
            trc = txt.get_editor_property("text_render")
            trc.set_editor_property("text", f"{cell_num:02d}")
            trc.set_editor_property("world_size", 32.0)
            trc.set_editor_property("horizontal_alignment", unreal.HorizTextAligment.EHTA_CENTER)
            trc.set_editor_property("vertical_alignment", unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
            trc.set_editor_property("text_render_color", unreal.Color(r=255, g=215, b=60, a=255))

            # Also put a second TextRender on the cell-interior side of the doorway so you see your cell # from inside too!
            txt_in = actor_sys.spawn_actor_from_class(
                unreal.TextRenderActor,
                cb_world(cx, side * 1.76, pz),
                unreal.Rotator(roll=0.0, pitch=0.0, yaw=(0.0 if side == -1 else 180.0)),
            )
            txt_in.set_actor_label(f"Dorm_CellNum_In_{cell_num:02d}")
            txt_in.set_folder_path("DormIsland/CellNumbers")
            trc_in = txt_in.get_editor_property("text_render")
            trc_in.set_editor_property("text", f"{cell_num:02d}")
            trc_in.set_editor_property("world_size", 28.0)
            trc_in.set_editor_property("horizontal_alignment", unreal.HorizTextAligment.EHTA_CENTER)
            trc_in.set_editor_property("vertical_alignment", unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
            trc_in.set_editor_property("text_render_color", unreal.Color(r=255, g=215, b=60, a=255))

            cell_num += 1

    # 3) Place compact Retro Prison Radio DIRECTLY on the metal shelf under the mirror inside Cell #1!
    if cell1_sink:
        sl = cell1_sink.get_actor_location()
        # SM_PrisonSinkMirror shelf top is at local Z=+125.8cm, X=+8.0cm (+Y world for yaw=90)
        radio_loc = unreal.Vector(sl.x, sl.y + 8.5, sl.z + 125.8)
        radio_rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0)
        unreal.log(f"[DORM_REF] Dorm_Cell01_SinkMirror at ({sl.x:.1f}, {sl.y:.1f}, {sl.z:.1f}) -> Radio on shelf at ({radio_loc.x:.1f}, {radio_loc.y:.1f}, {radio_loc.z:.1f})")
    else:
        radio_loc = cb_world(-8.4 + 0.20, -2.75, 1.258)
        radio_rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0)

    radio = actor_sys.spawn_actor_from_class(radio_cls, radio_loc, radio_rot)
    radio.set_actor_label("K1_Dorm_Cell01_Radio")
    radio.set_folder_path("DormIsland/Cell01")

    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    unreal.log(f"[DORM_FIX_OK] Updated 01..08 cell numbers (corridor + interior) + Radio in front of Cell 1 mirror! SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()

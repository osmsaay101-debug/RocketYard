"""Import detailed Concept C SM_MineFurnace (9 materials: stone, brick, iron, steel, wood, coal, ember, molten),
remove the old furnace + the Room 1 corner rock boulder shown in the user's screenshot,
and place the new Concept C Stone Blacksmith Forge cleanly in that exact corner facing the elevator!
"""

import os
import math
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
MINE_DIR = os.path.join(CONTENT_DIR, "Art", "MineElevator")
UE_MINE = "/Game/Art/MineElevator"
MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def make_mat(at, name, color, metallic=0.0, roughness=0.85, emissive=None):
    path = f"{UE_MINE}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    mat = at.create_asset(name, UE_MINE, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -140)
    c.set_editor_property("constant", unreal.LinearColor(*color))
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    m = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 40)
    m.set_editor_property("r", metallic)
    mel.connect_material_property(m, "", unreal.MaterialProperty.MP_METALLIC)
    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 140)
    r.set_editor_property("r", roughness)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    if emissive:
        e = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 260)
        e.set_editor_property("constant", unreal.LinearColor(*emissive))
        mel.connect_material_property(e, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    return mat


def run():
    at = unreal.AssetToolsHelpers.get_asset_tools()

    # 1) Build all 9 Concept C PBR materials
    mat_map = {
        "M_Furnace_Stone":   make_mat(at, "M_Furnace_Stone",   (0.30, 0.29, 0.28, 1.0), 0.04, 0.88),
        "M_Furnace_StoneDk": make_mat(at, "M_Furnace_StoneDk", (0.18, 0.19, 0.21, 1.0), 0.06, 0.92),
        "M_Furnace_Brick":   make_mat(at, "M_Furnace_Brick",   (0.36, 0.22, 0.14, 1.0), 0.02, 0.90),
        "M_Furnace_Iron":    make_mat(at, "M_Furnace_Iron",    (0.19, 0.18, 0.17, 1.0), 0.82, 0.44),
        "M_Furnace_Steel":   make_mat(at, "M_Furnace_Steel",   (0.46, 0.48, 0.52, 1.0), 0.88, 0.32),
        "M_Furnace_Wood":    make_mat(at, "M_Furnace_Wood",    (0.35, 0.21, 0.10, 1.0), 0.00, 0.86),
        "M_Furnace_Coal":    make_mat(at, "M_Furnace_Coal",    (0.05, 0.05, 0.05, 1.0), 0.08, 0.92),
        "M_Furnace_Ember":   make_mat(at, "M_Furnace_Ember",   (0.95, 0.36, 0.05, 1.0), 0.00, 0.40, (0.95, 0.30, 0.03, 1.0)),
        "M_Furnace_Molten":  make_mat(at, "M_Furnace_Molten",  (0.98, 0.62, 0.10, 1.0), 0.00, 0.30, (1.35, 0.68, 0.08, 1.0)),
    }

    # 2) Re-import SM_MineFurnace.fbx
    task = unreal.AssetImportTask()
    task.filename = os.path.join(MINE_DIR, "SM_MineFurnace.fbx")
    task.destination_path = UE_MINE
    task.destination_name = "SM_MineFurnace"
    task.replace_existing = True
    task.automated = True
    task.save = False
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = True
    task.options = opts
    at.import_asset_tasks([task])

    sm = unreal.EditorAssetLibrary.load_asset(f"{UE_MINE}/SM_MineFurnace")
    if not sm:
        raise RuntimeError("Failed to re-import SM_MineFurnace")

    slots = list(sm.get_editor_property("static_materials") or [])
    for idx, s in enumerate(slots):
        sname = str(s.get_editor_property("material_slot_name"))
        m = mat_map.get(sname)
        if m:
            sm.set_material(idx, m)
    sm.modify()
    unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
    unreal.log(f"[FURNACE_C_UE5_OK] SM_MineFurnace reimported with {len(slots)} materials!")

    # 3) Update Map_Island_Main: inspect Room 1 rocks near (-1800, 3700, 260), remove the rock behind crates & old furnace
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sys = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sys.load_level(MAP_PATH)

    elev_loc = unreal.Vector(-1800.0, 3700.0, 260.0)
    crate_loc = None
    removed_rocks = []
    target_rock_loc = None

    for a in list(actor_sys.get_all_level_actors()):
        lbl = a.get_actor_label()
        p = a.get_actor_location()
        dist2d = math.hypot(p.x - elev_loc.x, p.y - elev_loc.y)

        if lbl.startswith("K1_MineFurnace_"):
            actor_sys.destroy_actor(a)
            unreal.log(f"[FURNACE_C_MAP] Removed old furnace: {lbl}")
            continue

        if dist2d < 1100.0 and abs(p.z - elev_loc.z) < 400.0:
            sm_name = ""
            smc = a.get_component_by_class(unreal.StaticMeshComponent)
            if smc and smc.static_mesh:
                sm_name = smc.static_mesh.get_name()
            if "Crate" in lbl or "Crate" in sm_name:
                crate_loc = p
                unreal.log(f"[ROOM1_PROP] Crate: {lbl} ({sm_name}) at ({p.x:.0f}, {p.y:.0f}, {p.z:.0f})")
            elif any(k in (lbl + sm_name) for k in ("Boulder", "Rock", "Rubble", "Ore", "Pillar")) and "CentralHall" not in (lbl + sm_name):
                unreal.log(f"[ROOM1_ROCK] {lbl} ({sm_name}) at ({p.x:.0f}, {p.y:.0f}, {p.z:.0f})")
                # In the user's screenshot, the rock sits right-rear of the elevator (X > -1750, Y > 3500)
                if p.x > -1750.0 and p.y > 3500.0 and p.y < 4600.0:
                    if target_rock_loc is None or ("Boulder" in (lbl + sm_name) or "Rock" in (lbl + sm_name)):
                        target_rock_loc = unreal.Vector(p.x, p.y, elev_loc.z)
                    actor_sys.destroy_actor(a)
                    removed_rocks.append(lbl)

    unreal.log(f"[FURNACE_C_MAP] Removed {len(removed_rocks)} corner rock(s): {removed_rocks}")

    # Place Concept C Furnace exactly where the removed rock stood (or right behind the Room 1 crates), facing the elevator!
    if target_rock_loc is not None:
        place_loc = target_rock_loc
    elif crate_loc is not None:
        place_loc = unreal.Vector(crate_loc.x + 120.0, crate_loc.y + 180.0, elev_loc.z)
    else:
        place_loc = unreal.Vector(-1280.0, 4040.0, elev_loc.z)

    # Aim front (+X) of Concept C furnace directly toward the Mine Elevator!
    dx = elev_loc.x - place_loc.x
    dy = elev_loc.y - place_loc.y
    yaw_to_elev = math.degrees(math.atan2(dy, dx))

    furnace_cls = unreal.load_class(None, "/Script/RocketYard.SmeltingFurnace")
    furnace = actor_sys.spawn_actor_from_class(
        furnace_cls,
        place_loc,
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw_to_elev),
    )
    furnace.set_actor_label("K1_MineFurnace_Room1")
    furnace.set_folder_path("WorkZones/Mine/Smelting")
    unreal.log(f"[FURNACE_C_PLACED] K1_MineFurnace_Room1 at ({place_loc.x:.0f}, {place_loc.y:.0f}, {place_loc.z:.0f}), yaw={yaw_to_elev:.1f}")

    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    unreal.log(f"[FURNACE_C_ALL_OK] SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()

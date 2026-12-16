"""
Import SM_Boat_Casino_Games.fbx + build 13 PBR/Emissive casino materials in
/Game/Art/Ships/Boat_Casino/Materials/, bind them, and place Dorm_Boat_Casino_Games
at the EXACT Transform (location, rotation, scale) of Dorm_Boat_Casino_CoveN in
/Game/Maps/Main/Map_Island_Main, plus 3 warm chandelier PointLights.
"""
import unreal

ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
EDITOR_ASSET = unreal.EditorAssetLibrary
MAT_EDIT = unreal.MaterialEditingLibrary

_RY_ROOT = __import__("os").path.normpath(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", ".."))  # F7-04: repo root
FBX_PATH = __import__("os").path.join(_RY_ROOT, "SourceArt", r"Art\Ships\Boat_Casino\SM_Boat_Casino_Games.fbx")
PKG_ROOT = "/Game/Art/Ships/Boat_Casino"
PKG_MAT = f"{PKG_ROOT}/Materials"
MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def make_mat(name, bc, met, rgh, em=None, em_mult=0.0):
    path = f"{PKG_MAT}/{name}"
    if EDITOR_ASSET.does_asset_exist(path):
        mat = unreal.load_asset(path)
        MAT_EDIT.delete_all_material_expressions(mat)
    else:
        mat = ASSET_TOOLS.create_asset(name, PKG_MAT, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", True)

    c_bc = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -180)
    c_bc.constant = unreal.LinearColor(bc[0], bc[1], bc[2], 1.0)
    MAT_EDIT.connect_material_property(c_bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    c_m = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 0)
    c_m.r = float(met)
    MAT_EDIT.connect_material_property(c_m, "", unreal.MaterialProperty.MP_METALLIC)

    c_r = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 90)
    c_r.r = float(rgh)
    MAT_EDIT.connect_material_property(c_r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if em is not None and em_mult > 0.0:
        c_e = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 220)
        c_e.constant = unreal.LinearColor(em[0] * em_mult, em[1] * em_mult, em[2] * em_mult, 1.0)
        MAT_EDIT.connect_material_property(c_e, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    MAT_EDIT.recompile_material(mat)
    EDITOR_ASSET.save_loaded_asset(mat)
    return mat


def main():
    specs = {
        "MI_Casino_EmeraldFelt": ((0.025, 0.28, 0.11), 0.0,  0.88, None, 0.0),
        "MI_Casino_Mahogany":    ((0.20, 0.075, 0.035), 0.0, 0.36, None, 0.0),
        "MI_Casino_Brass":       ((0.82, 0.62, 0.20), 0.92,  0.24, None, 0.0),
        "MI_Casino_Chrome":      ((0.90, 0.92, 0.96), 1.0,   0.10, None, 0.0),
        "MI_Casino_DarkIron":    ((0.06, 0.06, 0.07), 0.80,  0.44, None, 0.0),
        "MI_Casino_Crimson":     ((0.62, 0.035, 0.055), 0.05, 0.38, None, 0.0),
        "MI_Casino_Ivory":       ((0.95, 0.93, 0.86), 0.0,   0.28, None, 0.0),
        "MI_Casino_ChipBlue":    ((0.07, 0.24, 0.78), 0.05,  0.34, None, 0.0),
        "MI_Casino_ChipGold":    ((0.94, 0.74, 0.14), 0.78,  0.24, None, 0.0),
        "MI_Casino_GlowGold":    ((1.0, 0.80, 0.30),  0.0,   0.22, (1.0, 0.74, 0.22), 2.2),
        "MI_Casino_GlowReel":    ((0.98, 0.96, 0.84), 0.0,   0.22, (1.0, 0.94, 0.76), 1.4),
        "MI_Casino_GlowRed":     ((1.0, 0.16, 0.14),  0.0,   0.22, (1.0, 0.14, 0.10), 2.2),
        "MI_Casino_LampEmerald": ((0.08, 0.72, 0.28), 0.0,   0.22, (0.08, 0.62, 0.24), 1.5),
    }
    mats = {k: make_mat(k, *v) for k, v in specs.items()}
    unreal.log(f"[MAT] Built {len(mats)} Casino Game materials")

    # Import SM_Boat_Casino_Games.fbx
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.import_uniform_scale = 1.0
    opts.static_mesh_import_data.convert_scene = True

    task = unreal.AssetImportTask()
    task.filename = FBX_PATH
    task.destination_path = PKG_ROOT
    task.destination_name = "SM_Boat_Casino_Games"
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = opts
    ASSET_TOOLS.import_asset_tasks([task])

    mesh = unreal.load_asset(f"{PKG_ROOT}/SM_Boat_Casino_Games")
    if not mesh:
        unreal.log_error("[ERR] Failed to import SM_Boat_Casino_Games")
        return

    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        sn = str(sm.material_slot_name)
        chosen = mats.get(sn)
        if not chosen:
            for k, v in mats.items():
                if k in sn or sn in k:
                    chosen = v
                    break
        if chosen:
            mesh.set_material(i, chosen)

    bs = mesh.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EDITOR_ASSET.save_loaded_asset(mesh)

    # Load Map_Island_Main & align Dorm_Boat_Casino_Games EXACTLY with Dorm_Boat_Casino_CoveN
    lvl_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    lvl_sub.load_level(MAP_PATH)

    casino_boat = None
    for a in list(actor_sub.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl == "Dorm_Boat_Casino_CoveN":
            casino_boat = a
        elif lbl.startswith("Dorm_Boat_Casino_Games") or lbl.startswith("Dorm_Boat_Casino_Lamp_"):
            actor_sub.destroy_actor(a)

    if not casino_boat:
        unreal.log_error("[ERR] Dorm_Boat_Casino_CoveN not found in Map_Island_Main!")
        return

    tf = casino_boat.get_actor_transform()
    loc = casino_boat.get_actor_location()
    rot = casino_boat.get_actor_rotation()
    scl = casino_boat.get_actor_scale3d()
    unreal.log(f"[BOAT] Dorm_Boat_Casino_CoveN loc=({loc.x:.0f},{loc.y:.0f},{loc.z:.0f}) rot=({rot.pitch:.1f},{rot.yaw:.1f},{rot.roll:.1f}) scale=({scl.x:.2f},{scl.y:.2f},{scl.z:.2f})")

    g_actor = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
    g_actor.set_actor_label("Dorm_Boat_Casino_Games")
    g_actor.set_actor_scale3d(scl)
    smc = g_actor.static_mesh_component
    smc.set_static_mesh(mesh)
    smc.set_mobility(unreal.ComponentMobility.STATIC)

    # Spawn 3 warm golden chandelier PointLights directly under the 3 emerald Tiffany shades
    for idx, lx_m in enumerate([-1.15, 0.15, 1.30]):
        w_pos = tf.transform_location(unreal.Vector(lx_m * 100.0, 0.0, 122.0))
        pl = actor_sub.spawn_actor_from_class(unreal.PointLight, w_pos, unreal.Rotator())
        pl.set_actor_label(f"Dorm_Boat_Casino_Lamp_{idx+1}")
        lc = pl.point_light_component
        lc.set_intensity(680.0)
        lc.set_light_color(unreal.LinearColor(1.0, 0.80, 0.44, 1.0))
        lc.set_attenuation_radius(560.0)
        lc.set_cast_shadows(False)

    # Log exact world coordinates of all 6 game tables + rear cashier for future interactive gameplay!
    stations = [
        ("Blackjack",     ( 130.0, -52.0, 82.0)),
        ("Roulette",      (  22.0, -52.0, 82.0)),
        ("Poker",         ( -48.0, -52.0, 82.0)),
        ("SlotMachines",  ( 130.0,  52.0, 82.0)),
        ("Craps",         (  22.0,  52.0, 82.0)),
        ("WheelOfFortune",( -48.0,  52.0, 82.0)),
        ("Cashier",       (-188.0,   0.0, 82.0)),
    ]
    for sname, lpos in stations:
        wp = tf.transform_location(unreal.Vector(*lpos))
        unreal.log(f"[STATION] {sname:15s} -> World=({wp.x:.1f}, {wp.y:.1f}, {wp.z:.1f})")

    lvl_sub.save_current_level()
    unreal.log("[DONE] Map_Island_Main saved with 6 Casino Table Games & Cashier!")


if __name__ == "__main__":
    main()

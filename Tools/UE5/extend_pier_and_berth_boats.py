"""
1. Imports SM_Boat_Gangplank.fbx into /Game/Art/DormIsland/ with ComplexAsSimple walkable collision + PBR mats.
2. Sets SM_Boat_Casino collision to ComplexAsSimple so players can walk right onto/into the enlarged Casino boat!
3. Extends Dorm_Pier_NightBoats (+7 chained SM_Dorm_WoodPier segments -> ~82m long pier into open sea).
4. Berths ALL 5 non-guard boats cleanly along the North & South sides of the extended pier:
   - North 1 (near):  Enlarged Casino Boat (3.20x) + walkable Boarding Gangplank Platform!
   - South 1 (near):  Rich Yacht (2.10x)
   - North 2 (mid):   Antique Boat (2.00x)
   - South 2 (mid):   Weed / Pirate Boat (1.80x)
   - North 3 (far):   BlackMarket Barge (1.55x) + Lantern Light
   - South 3 (far):   RESERVED OPEN BERTH (~26m clear water) for the upcoming Strip Club Boat + warm marker light!
"""

import os
import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
CONTENT_DIR = unreal.Paths.project_content_dir()
GANGPLANK_FBX = os.path.join(CONTENT_DIR, "Art", "DormIsland", "SM_Boat_Gangplank.fbx")
UE_DORM = "/Game/Art/DormIsland"


def ensure_pbr_mat(asset_tools, name, rgb, metallic, roughness):
    path = f"{UE_DORM}/{name}"
    mat = unreal.EditorAssetLibrary.load_asset(path)
    if not mat or not isinstance(mat, unreal.Material):
        mat = asset_tools.create_asset(name, UE_DORM, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    c_b = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -320, -120)
    c_b.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    mel.connect_material_property(c_b, "", unreal.MaterialProperty.MP_BASE_COLOR)

    c_m = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 0)
    c_m.set_editor_property("r", metallic)
    mel.connect_material_property(c_m, "", unreal.MaterialProperty.MP_METALLIC)

    c_r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 80)
    c_r.set_editor_property("r", roughness)
    mel.connect_material_property(c_r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    return mat


def set_complex_as_simple(sm_path):
    sm = unreal.EditorAssetLibrary.load_asset(sm_path)
    if sm and isinstance(sm, unreal.StaticMesh):
        body = sm.get_editor_property("body_setup")
        if body:
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
            unreal.log(f"[COLLISION_WALKABLE] {sm_path}")
    return sm


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    # 1. Import SM_Boat_Gangplank with ComplexAsSimple walkable collision
    mats = {
        "M_Gangplank_Wood":  ensure_pbr_mat(asset_tools, "M_Gangplank_Wood",  (0.18, 0.10, 0.05), 0.02, 0.84),
        "M_Gangplank_Iron":  ensure_pbr_mat(asset_tools, "M_Gangplank_Iron",  (0.08, 0.09, 0.11), 0.88, 0.38),
        "M_Gangplank_Brass": ensure_pbr_mat(asset_tools, "M_Gangplank_Brass", (0.62, 0.42, 0.12), 0.92, 0.28),
    }

    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False

    t = unreal.AssetImportTask()
    t.filename = GANGPLANK_FBX
    t.destination_path = UE_DORM
    t.destination_name = "SM_Boat_Gangplank"
    t.replace_existing = True
    t.automated = True
    t.save = False
    t.options = opts
    asset_tools.import_asset_tasks([t])

    sm_gangplank = set_complex_as_simple(f"{UE_DORM}/SM_Boat_Gangplank")
    if sm_gangplank:
        sm_mats = sm_gangplank.get_editor_property("static_materials")
        for idx, sm_m in enumerate(sm_mats):
            sname = str(sm_m.material_slot_name)
            for k, mobj in mats.items():
                if k in sname:
                    sm_gangplank.set_material(idx, mobj)
                    break
        unreal.EditorAssetLibrary.save_asset(sm_gangplank.get_path_name(), only_if_is_dirty=False)

    # 2. Make SM_Boat_Casino walkable (ComplexAsSimple) so players can walk onto/into it!
    set_complex_as_simple("/Game/Art/Ships/Boat_Casino/SM_Boat_Casino")

    # 3. Load Map_Island_Main
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    sm_pier = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_WoodPier")

    # Remove previous extension/gangplank/reserved actors if re-running
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("Dorm_Pier_Ext_") or lbl in ("Dorm_Boat_Casino_Gangplank", "Dorm_Pier_ReservedClub_Light"):
            unreal.EditorLevelLibrary.destroy_actor(a)

    # 4. Extend Dorm_Pier_NightBoats (base at X=15950, Y=-14900, Z=155) with 7 seamless segments along +X
    for i in range(1, 8):
        px = 15950.0 + i * 1030.0
        ext_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.StaticMeshActor,
            unreal.Vector(px, -14900.0, 155.0),
            unreal.Rotator(0.0, 0.0, 0.0),
        )
        if ext_actor:
            ext_actor.set_actor_label(f"Dorm_Pier_Ext_{i}")
            smc = ext_actor.get_component_by_class(unreal.StaticMeshComponent)
            if smc and sm_pier:
                smc.set_static_mesh(sm_pier)

    # 5. Spawn Walkable Boarding Gangplank bridging from Pier North Edge (Y=-15097) onto Enlarged Casino Boat (Y=-15560)
    if sm_gangplank:
        gp_actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.StaticMeshActor,
            unreal.Vector(17600.0, -15260.0, 162.0),
            unreal.Rotator(0.0, 0.0, 0.0),
        )
        if gp_actor:
            gp_actor.set_actor_label("Dorm_Boat_Casino_Gangplank")
            smc = gp_actor.get_component_by_class(unreal.StaticMeshComponent)
            if smc:
                smc.set_static_mesh(sm_gangplank)
                smc.set_collision_profile_name("BlockAll")

    # 6. Spawn subtle warm neon-magenta berth marker light on South Far End (Reserved for Strip Club Boat!)
    club_light = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight,
        unreal.Vector(22250.0, -14720.0, 290.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    if club_light:
        club_light.set_actor_label("Dorm_Pier_ReservedClub_Light")
        plc = club_light.get_component_by_class(unreal.PointLightComponent)
        if plc:
            plc.set_light_color(unreal.LinearColor(1.0, 0.20, 0.65, 1.0))
            plc.set_intensity(4500.0)
            plc.set_attenuation_radius(900.0)
            plc.set_cast_shadows(False)

    # 7. Position & Scale ALL 5 non-guard boats cleanly along North & South berths of the extended pier!
    #    Ocean_Water is at Z=65 -> keel at Z=38 sits naturally in the water with hull & deck proudly above water!
    #    NOTE: Use explicit .yaw property (unreal.Rotator(a,b,c) takes roll,pitch,yaw!)
    BOAT_BERTHS = {
        # North Side (Left walking out along +X):
        "Dorm_Boat_Casino_CoveN":             ((3.20, 3.20, 3.20), (17600.0, -15620.0, 38.0),  180.0),
        "Dorm_Boat_Antique_CoveNE":           ((2.00, 2.00, 2.00), (20250.0, -15560.0, 40.0),  180.0),
        "Dorm_Boat_BlackMarket":              ((1.55, 1.55, 1.55), (22600.0, -15760.0, 38.0),    0.0),
        "Dorm_Boat_BlackMarket_LanternLight": ((1.00, 1.00, 1.00), (22600.0, -15760.0, 530.0),   0.0),
        # South Side (Right walking out along +X):
        "Dorm_Boat_Rich_Docked":              ((2.10, 2.10, 2.10), (17500.0, -14220.0, 40.0),  180.0),
        "Dorm_Boat_Weed_CoveSE":              ((1.80, 1.80, 1.80), (19750.0, -14200.0, 40.0),  180.0),
        # South Far End (X=21100..23685, Y=-14700..-13200): WIDE OPEN RESERVED BERTH FOR STRIP CLUB BOAT!
    }

    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl in BOAT_BERTHS:
            sc, loc, yaw_deg = BOAT_BERTHS[lbl]
            r = unreal.Rotator()
            r.pitch = 0.0
            r.yaw = yaw_deg
            r.roll = 0.0
            a.set_actor_scale3d(unreal.Vector(sc[0], sc[1], sc[2]))
            a.set_actor_location(unreal.Vector(loc[0], loc[1], loc[2]), False, False)
            a.set_actor_rotation(r, False)

    unreal.EditorLevelLibrary.save_current_level()
    unreal.log("[PIER_EXTENDED_AND_BOATS_BERTHED_OK]")


if __name__ == "__main__":
    run()

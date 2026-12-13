"""
1. Dial down the VIP Club Yacht's 4 PointLights and soften neon/dance-floor emissives so the club glow is moody, not blinding.
2. Properly bind M_ClubDancer_PBR (with 2K BC/M/R/N textures) to SK_ClubDancer AND Dorm_Boat_StripClub_Dancer in Map_Island_Main.
"""
import unreal

EDITOR_ASSET = unreal.EditorAssetLibrary
MAT_EDIT = unreal.MaterialEditingLibrary
MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def soften_emissive_material(mat_path, base_rgb, metallic, roughness, em_rgb, em_mult):
    mat = unreal.load_asset(mat_path)
    if not mat:
        return
    MAT_EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", True)

    c_bc = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -180)
    c_bc.constant = unreal.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0)
    MAT_EDIT.connect_material_property(c_bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    c_met = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 0)
    c_met.r = float(metallic)
    MAT_EDIT.connect_material_property(c_met, "", unreal.MaterialProperty.MP_METALLIC)

    c_rgh = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 100)
    c_rgh.r = float(roughness)
    MAT_EDIT.connect_material_property(c_rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if em_rgb is not None and em_mult > 0.0:
        c_em = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 240)
        c_em.constant = unreal.LinearColor(em_rgb[0] * em_mult, em_rgb[1] * em_mult, em_rgb[2] * em_mult, 1.0)
        MAT_EDIT.connect_material_property(c_em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    MAT_EDIT.recompile_material(mat)
    EDITOR_ASSET.save_loaded_asset(mat)
    unreal.log(f"[MAT] Softened {mat_path} (emissive={em_mult})")


def main():
    # 1. Soften neon & dance-floor emissives so bloom doesn't wash out the deck
    pkg_mat = "/Game/Art/Ships/Boat_StripClub/Materials"
    soften_emissive_material(f"{pkg_mat}/MI_Club_NeonPink",    (1.0, 0.14, 0.65), 0.0, 0.25, (1.0, 0.12, 0.62), 2.6)
    soften_emissive_material(f"{pkg_mat}/MI_Club_NeonGold",    (1.0, 0.70, 0.18), 0.0, 0.25, (1.0, 0.66, 0.16), 2.2)
    soften_emissive_material(f"{pkg_mat}/MI_Club_NeonPurple",  (0.60, 0.15, 1.0), 0.0, 0.25, (0.58, 0.12, 1.0), 2.4)
    soften_emissive_material(f"{pkg_mat}/MI_Club_DanceFloor",  (0.86, 0.72, 0.92), 0.15, 0.18, (0.82, 0.52, 0.88), 0.9)
    soften_emissive_material(f"{pkg_mat}/MI_Club_BottleGreen", (0.08, 0.68, 0.20), 0.10, 0.14, (0.06, 0.55, 0.16), 0.55)
    soften_emissive_material(f"{pkg_mat}/MI_Club_BottleAmber", (0.88, 0.44, 0.05), 0.10, 0.14, (0.82, 0.38, 0.04), 0.55)
    soften_emissive_material(f"{pkg_mat}/MI_Club_BottleCyan",  (0.10, 0.72, 0.92), 0.10, 0.14, (0.08, 0.64, 0.88), 0.55)
    soften_emissive_material(f"{pkg_mat}/MI_Club_BottlePink",  (0.95, 0.16, 0.54), 0.10, 0.14, (0.92, 0.14, 0.50), 0.55)

    # 2. Properly bind M_ClubDancer_PBR to SK_ClubDancer (construct fresh SkeletalMaterial entries!)
    sk_mesh = unreal.load_asset("/Game/Art/Characters/ClubDancer/SK_ClubDancer")
    dancer_mat = unreal.load_asset("/Game/Art/Characters/ClubDancer/M_ClubDancer_PBR")
    if sk_mesh and dancer_mat:
        old_mats = list(sk_mesh.get_editor_property("materials"))
        new_mats = []
        for sm in old_mats:
            nsm = unreal.SkeletalMaterial()
            nsm.set_editor_property("material_interface", dancer_mat)
            nsm.set_editor_property("material_slot_name", sm.get_editor_property("material_slot_name"))
            new_mats.append(nsm)
        sk_mesh.set_editor_property("materials", new_mats)
        EDITOR_ASSET.save_loaded_asset(sk_mesh)
        check = sk_mesh.get_editor_property("materials")
        assigned = [m.get_editor_property("material_interface").get_name() if m.get_editor_property("material_interface") else "NONE" for m in check]
        unreal.log(f"[DANCER] SK_ClubDancer material slots -> {assigned}")

    # 3. Load Map_Island_Main, dial down the 4 yacht PointLights + reserved pier light, and apply material override on dancer actor
    lvl_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    lvl_sub.load_level(MAP_PATH)

    light_targets = {
        "Dorm_Boat_StripClub_Light_StagePink":   (850.0,  620.0),
        "Dorm_Boat_StripClub_Light_DiscoPurple": (600.0,  580.0),
        "Dorm_Boat_StripClub_Light_BarGold":     (750.0,  540.0),
        "Dorm_Boat_StripClub_Light_BowWarm":     (480.0,  520.0),
        "Dorm_Pier_ReservedClub_Light":          (650.0,  550.0),
    }

    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl in light_targets:
            inten, rad = light_targets[lbl]
            lc = a.get_component_by_class(unreal.PointLightComponent)
            if lc:
                lc.set_intensity(inten)
                lc.set_attenuation_radius(rad)
                lc.set_cast_shadows(False)
                unreal.log(f"[LIGHT] {lbl} -> intensity={inten}, radius={rad}")
        elif lbl == "Dorm_Boat_StripClub_Dancer" and dancer_mat:
            smc = a.get_component_by_class(unreal.SkeletalMeshComponent)
            if smc:
                num_slots = smc.get_num_materials()
                for i in range(max(1, num_slots)):
                    smc.set_material(i, dancer_mat)
                unreal.log(f"[DANCER] Applied M_ClubDancer_PBR directly to {num_slots} slot(s) on Dorm_Boat_StripClub_Dancer")

    lvl_sub.save_current_level()
    unreal.log("[DONE] Saved Map_Island_Main with toned-down club lights & colored Showgirl!")


if __name__ == "__main__":
    main()

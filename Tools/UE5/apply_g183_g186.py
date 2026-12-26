"""
G-183..G-186 tek seferlik headless UE5 asset & map güncellemesi:
  1. DT_OpenSeaShark, DT_FishFight, DT_CasinoRules CSV -> DataTable re-import
  2. M_Goods_Baked -> used_with_instanced_static_meshes = True (balık sepeti dokusu)
  3. Map_Island_Main.umap:
     - Balık iskelesindeki ip/halat korkuluk parçalarını tespit edip kaldır (G-184)
     - Koğuş 3 köşe projektör direğini parlamayacak ama avluyu rahat aydınlatacak ve
       koğuş arkasını karanlık bırakacak şekilde ayarla (G-186)

Çalıştırma:
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/apply_g183_g186.py"
"""
import os
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MAP = "/Game/Maps/Main/Map_Island_Main"


def log(msg):
    unreal.log_warning(f"VV [G183-186] {msg}")


def reimport_dt(asset_path, csv_rel):
    dt = unreal.load_asset(asset_path)
    csv_path = os.path.join(ROOT, csv_rel)
    if not dt:
        log(f"MISSING DT: {asset_path}")
        return False
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(dt, csv_path)
    saved = EAL.save_loaded_asset(dt, False)
    log(f"DT {asset_path} ok={ok} saved={saved}")
    return ok and saved


def fix_goods_baked_ism():
    path = "/Game/Art/Props/Goods/Materials/M_Goods_Baked"
    mat = unreal.load_asset(path)
    if not mat:
        log(f"MISSING MAT: {path}")
        return
    was = mat.get_editor_property("used_with_instanced_static_meshes")
    if not was:
        mat.set_editor_property("used_with_instanced_static_meshes", True)
        MEL.recompile_material(mat)
        saved = EAL.save_loaded_asset(mat, False)
        log(f"M_Goods_Baked used_with_instanced_static_meshes: {was} -> True (saved={saved})")
    else:
        log("M_Goods_Baked used_with_instanced_static_meshes already True")


def update_map():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    actors = sub.get_all_level_actors()

    pier_center = unreal.Vector(-9100.0, -7000.0, 200.0)
    removed_ropes = []
    for a in list(actors):
        label = a.get_actor_label()
        low = label.lower()
        loc = a.get_actor_location()
        # G-184: Fishing pier rope meshes
        if loc.distance(pier_center) < 4000.0 and any(k in low for k in ("rope", "halat", "cord", "ip_", "railing_rope")):
            removed_ropes.append(f"{label} @ ({loc.x:.0f},{loc.y:.0f},{loc.z:.0f})")
            sub.destroy_actor(a)
        # Also inspect static mesh asset name for pier ropes
        elif isinstance(a, unreal.StaticMeshActor) and loc.distance(pier_center) < 3500.0:
            sm = a.static_mesh_component.get_editor_property("static_mesh")
            sm_name = sm.get_name().lower() if sm else ""
            if any(k in sm_name for k in ("rope", "halat", "cord", "pierrope")):
                removed_ropes.append(f"{label} ({sm.get_name()}) @ ({loc.x:.0f},{loc.y:.0f},{loc.z:.0f})")
                sub.destroy_actor(a)

    log(f"Removed pier ropes ({len(removed_ropes)}): {removed_ropes}")

    # G-186: Tune the 3 dorm yard floodlight masts — soft, glare-free, shadows ON so back escape stays dark
    mast_tuning = {
        "G122_1_Light_YardMast": dict(lumens=5200.0, radius=3600.0, cone=64.0, inner=26.0, spec=0.20),
        "G122_2_Light_YardMast": dict(lumens=5200.0, radius=3600.0, cone=64.0, inner=26.0, spec=0.20),
        "G122_3_Light_YardMast": dict(lumens=6200.0, radius=3800.0, cone=66.0, inner=28.0, spec=0.20),
    }
    tuned = 0
    for a in sub.get_all_level_actors():
        label = a.get_actor_label()
        if label in mast_tuning and isinstance(a, unreal.Light):
            cfg = mast_tuning[label]
            k = a.light_component
            k.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
            k.set_intensity(cfg["lumens"])
            k.set_attenuation_radius(cfg["radius"])
            k.set_outer_cone_angle(cfg["cone"])
            k.set_inner_cone_angle(cfg["inner"])
            k.set_editor_property("specular_scale", cfg["spec"])
            k.set_cast_shadows(True)
            k.set_editor_property("source_radius", 28.0)
            tuned += 1
            log(f"Tuned {label}: lumens={cfg['lumens']} spec={cfg['spec']} cone={cfg['cone']} shadows=True")

    saved = unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)
    log(f"Map updated (masts tuned={tuned}, saved={saved})")


if __name__ == "__main__":
    reimport_dt("/Game/Data/DT_OpenSeaShark", "Content/Data/DT_OpenSeaShark.csv")
    reimport_dt("/Game/Data/DT_FishFight", "Content/Data/DT_FishFight.csv")
    reimport_dt("/Game/Data/DT_CasinoRules", "Content/Data/DT_CasinoRules.csv")
    fix_goods_baked_ism()
    update_map()
    log("DONE")

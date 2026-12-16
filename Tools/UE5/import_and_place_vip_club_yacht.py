"""
Import SM_Boat_StripClub_Hull, SM_Boat_StripClub_Interior, SM_Boat_StripClub_Gangplank
and 4K PBR textures into /Game/Art/Ships/Boat_StripClub/, build materials, set walkable
complex collision, and place the VIP Club Yacht + club lights at the South Far Berth
in /Game/Maps/Main/Map_Island_Main.
"""
import math
import os
import unreal

ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
EDITOR_ASSET = unreal.EditorAssetLibrary
MAT_EDIT = unreal.MaterialEditingLibrary

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
SRC_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Ships\Boat_StripClub")
TEX_SRC = os.path.join(SRC_DIR, "Textures")

PKG_ROOT = "/Game/Art/Ships/Boat_StripClub"
PKG_TEX = f"{PKG_ROOT}/Textures"
PKG_MAT = f"{PKG_ROOT}/Materials"
MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def import_texture(filepath, dest_path, asset_name, srgb=True, is_normal=False):
    task = unreal.AssetImportTask()
    task.filename = filepath
    task.destination_path = dest_path
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    ASSET_TOOLS.import_asset_tasks([task])
    tex = unreal.load_asset(f"{dest_path}/{asset_name}")
    if tex:
        tex.set_editor_property("srgb", srgb)
        if is_normal:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        EDITOR_ASSET.save_loaded_asset(tex)
        unreal.log(f"[TEX] Imported {dest_path}/{asset_name} (sRGB={srgb}, normal={is_normal})")
    return tex


def import_fbx_mesh(filepath, dest_path, asset_name):
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.import_uniform_scale = 1.0
    opts.static_mesh_import_data.convert_scene = True

    task = unreal.AssetImportTask()
    task.filename = filepath
    task.destination_path = dest_path
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = opts
    ASSET_TOOLS.import_asset_tasks([task])

    mesh = unreal.load_asset(f"{dest_path}/{asset_name}")
    if mesh:
        body_setup = mesh.get_editor_property("body_setup")
        if body_setup:
            body_setup.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        EDITOR_ASSET.save_loaded_asset(mesh)
        bounds = mesh.get_bounding_box()
        sz = bounds.max - bounds.min
        unreal.log(f"[MESH] Imported {asset_name} size=({sz.x:.1f}, {sz.y:.1f}, {sz.z:.1f})cm minZ={bounds.min.z:.1f} maxZ={bounds.max.z:.1f}")
    return mesh


def make_hull_pbr_material(tex_bc, tex_orm, tex_n):
    mat_path = f"{PKG_MAT}/M_Boat_StripClub_Hull"
    if EDITOR_ASSET.does_asset_exist(mat_path):
        mat = unreal.load_asset(mat_path)
        MAT_EDIT.delete_all_material_expressions(mat)
    else:
        mat = ASSET_TOOLS.create_asset("M_Boat_StripClub_Hull", PKG_MAT, unreal.Material, unreal.MaterialFactoryNew())

    mat.set_editor_property("two_sided", True)

    if tex_bc:
        n_bc = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -200)
        n_bc.texture = tex_bc
        n_bc.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
        MAT_EDIT.connect_material_property(n_bc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    if tex_orm:
        n_orm = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 40)
        n_orm.texture = tex_orm
        n_orm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        # glTF MetallicRoughness: G = Roughness, B = Metallic
        MAT_EDIT.connect_material_property(n_orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
        MAT_EDIT.connect_material_property(n_orm, "B", unreal.MaterialProperty.MP_METALLIC)

    if tex_n:
        n_norm = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 280)
        n_norm.texture = tex_n
        n_norm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        MAT_EDIT.connect_material_property(n_norm, "RGB", unreal.MaterialProperty.MP_NORMAL)

    MAT_EDIT.recompile_material(mat)
    EDITOR_ASSET.save_loaded_asset(mat)
    unreal.log(f"[MAT] Built {mat_path}")
    return mat


def make_solid_material(name, base_rgb, metallic=0.0, roughness=0.5, emissive_rgb=None, emissive_mult=0.0):
    mat_path = f"{PKG_MAT}/{name}"
    if EDITOR_ASSET.does_asset_exist(mat_path):
        mat = unreal.load_asset(mat_path)
        MAT_EDIT.delete_all_material_expressions(mat)
    else:
        mat = ASSET_TOOLS.create_asset(name, PKG_MAT, unreal.Material, unreal.MaterialFactoryNew())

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

    if emissive_rgb is not None and emissive_mult > 0.0:
        c_em = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 240)
        c_em.constant = unreal.LinearColor(
            emissive_rgb[0] * emissive_mult,
            emissive_rgb[1] * emissive_mult,
            emissive_rgb[2] * emissive_mult,
            1.0,
        )
        MAT_EDIT.connect_material_property(c_em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    MAT_EDIT.recompile_material(mat)
    EDITOR_ASSET.save_loaded_asset(mat)
    return mat


def build_club_materials():
    specs = {
        "MI_Club_DarkWood":     ((0.16, 0.08, 0.04), 0.0,  0.46, None, 0.0),
        "MI_Club_TeakDeck":     ((0.26, 0.13, 0.055), 0.0, 0.40, None, 0.0),
        "MI_Club_RedVelvet":    ((0.46, 0.025, 0.06), 0.0, 0.84, None, 0.0),
        "MI_Club_RedCarpet":    ((0.56, 0.02, 0.05), 0.0,  0.88, None, 0.0),
        "MI_Club_AntiqueBrass": ((0.78, 0.56, 0.20), 0.92, 0.26, None, 0.0),
        "MI_Club_DarkIron":     ((0.06, 0.065, 0.08), 0.82, 0.44, None, 0.0),
        "MI_Club_Chrome":       ((0.92, 0.94, 0.98), 1.0,  0.08, None, 0.0),
        "MI_Club_NeonPink":     ((1.0, 0.14, 0.65), 0.0,   0.20, (1.0, 0.12, 0.62), 9.0),
        "MI_Club_NeonGold":     ((1.0, 0.70, 0.18), 0.0,   0.20, (1.0, 0.66, 0.16), 7.5),
        "MI_Club_NeonPurple":   ((0.60, 0.15, 1.0), 0.0,   0.20, (0.58, 0.12, 1.0), 8.5),
        "MI_Club_DanceFloor":   ((0.92, 0.78, 0.96), 0.12, 0.14, (0.90, 0.60, 0.94), 3.0),
        "MI_Club_Glass":        ((0.80, 0.92, 0.98), 0.15, 0.08, (0.45, 0.62, 0.72), 0.3),
        "MI_Club_BottleGreen":  ((0.08, 0.68, 0.20), 0.10, 0.12, (0.06, 0.55, 0.16), 1.6),
        "MI_Club_BottleAmber":  ((0.88, 0.44, 0.05), 0.10, 0.12, (0.82, 0.38, 0.04), 1.6),
        "MI_Club_BottleCyan":   ((0.10, 0.72, 0.92), 0.10, 0.12, (0.08, 0.64, 0.88), 1.6),
        "MI_Club_BottlePink":   ((0.95, 0.16, 0.54), 0.10, 0.12, (0.92, 0.14, 0.50), 1.6),
    }
    mats = {}
    for name, (bc, met, rgh, em, em_m) in specs.items():
        mats[name] = make_solid_material(name, bc, met, rgh, em, em_m)
    unreal.log(f"[MAT] Built {len(mats)} club PBR/Emissive materials")
    return mats


def bind_materials_by_slot_name(mesh, mat_lookup, fallback_mat=None):
    mats = mesh.get_editor_property("static_materials")
    for i, sm in enumerate(mats):
        slot_name = str(sm.material_slot_name)
        chosen = mat_lookup.get(slot_name)
        if chosen is None:
            # Try substring match
            for k, v in mat_lookup.items():
                if k in slot_name or slot_name in k:
                    chosen = v
                    break
        if chosen is None:
            chosen = fallback_mat
        if chosen is not None:
            mesh.set_material(i, chosen)
    EDITOR_ASSET.save_loaded_asset(mesh)


def spawn_static_mesh(label, mesh, loc, rot_pyr, scale=(1.0, 1.0, 1.0)):
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    rot = unreal.Rotator()
    rot.pitch = float(rot_pyr[0])
    rot.yaw = float(rot_pyr[1])
    rot.roll = float(rot_pyr[2])
    actor = sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc), rot)
    actor.set_actor_label(label)
    actor.set_actor_scale3d(unreal.Vector(*scale))
    smc = actor.static_mesh_component
    smc.set_static_mesh(mesh)
    smc.set_mobility(unreal.ComponentMobility.STATIC)
    return actor


def spawn_point_light(label, loc, color_rgb, intensity, radius):
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = sub.spawn_actor_from_class(unreal.PointLight, unreal.Vector(*loc), unreal.Rotator())
    actor.set_actor_label(label)
    lc = actor.point_light_component
    lc.set_intensity(float(intensity))
    lc.set_light_color(unreal.LinearColor(color_rgb[0], color_rgb[1], color_rgb[2], 1.0))
    lc.set_attenuation_radius(float(radius))
    lc.set_cast_shadows(False)
    return actor


def main():
    # 1. Import 4K PBR textures & build Hull Material
    tex_bc = import_texture(os.path.join(TEX_SRC, "T_Boat_StripClub_BC.png"), PKG_TEX, "T_Boat_StripClub_BC", srgb=True, is_normal=False)
    tex_orm = import_texture(os.path.join(TEX_SRC, "T_Boat_StripClub_ORM.png"), PKG_TEX, "T_Boat_StripClub_ORM", srgb=False, is_normal=False)
    tex_n = import_texture(os.path.join(TEX_SRC, "T_Boat_StripClub_N.png"), PKG_TEX, "T_Boat_StripClub_N", srgb=False, is_normal=True)
    mat_hull = make_hull_pbr_material(tex_bc, tex_orm, tex_n)

    # 2. Build 16 Club PBR/Emissive materials
    club_mats = build_club_materials()

    # 3. Import the 3 FBX meshes & bind materials
    mesh_hull = import_fbx_mesh(os.path.join(SRC_DIR, "SM_Boat_StripClub_Hull.fbx"), PKG_ROOT, "SM_Boat_StripClub_Hull")
    mesh_int = import_fbx_mesh(os.path.join(SRC_DIR, "SM_Boat_StripClub_Interior.fbx"), PKG_ROOT, "SM_Boat_StripClub_Interior")
    mesh_gp = import_fbx_mesh(os.path.join(SRC_DIR, "SM_Boat_StripClub_Gangplank.fbx"), PKG_ROOT, "SM_Boat_StripClub_Gangplank")

    if mesh_hull:
        bind_materials_by_slot_name(mesh_hull, {}, fallback_mat=mat_hull)
    if mesh_int:
        bind_materials_by_slot_name(mesh_int, club_mats, fallback_mat=club_mats["MI_Club_DarkWood"])
    if mesh_gp:
        bind_materials_by_slot_name(mesh_gp, club_mats, fallback_mat=club_mats["MI_Club_DarkWood"])

    # 4. Load Map_Island_Main & place the VIP Club Yacht at the South Far Reserved Berth!
    lvl_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    lvl_sub.load_level(MAP_PATH)

    # Clean up any previous StripClub boat actors (idempotent)
    removed = 0
    for a in list(actor_sub.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("Dorm_Boat_StripClub"):
            actor_sub.destroy_actor(a)
            removed += 1
    if removed:
        unreal.log(f"[MAP] Removed {removed} existing Dorm_Boat_StripClub* actors")

    # South Far Berth coordinates:
    # Pier south edge Y = -14703, Pier deck Z = 155, Ocean_Water Z = 65
    # Yacht beam ~752cm (half-width ~376cm) -> Y = -14090 puts north gunwale at ~-14466 (237cm gap from pier)
    # Yacht keel Z = -58 puts flat teak deck (+274cm) at Z = 216cm (61cm above pier Z = 155 -> gentle 8.3 deg ramp!)
    yacht_loc = (22350.0, -14090.0, -58.0)
    yacht_rot = (0.0, 0.0, 0.0)  # Bow = +X (seaward), Stern = -X (facing island/pier approach)

    a_hull = spawn_static_mesh("Dorm_Boat_StripClub_Hull", mesh_hull, yacht_loc, yacht_rot)
    a_int = spawn_static_mesh("Dorm_Boat_StripClub_Interior", mesh_int, yacht_loc, yacht_rot)

    # Red-Carpeted Gangplank bridging Pier (Y=-14703, Z=155) -> Yacht Boarding Gate (X=22350+150=22500, Y=-14420, Z=216)
    # Gangplank in Blender runs along Y (-210cm to +210cm); pitch around X tilts +Y up!
    # Wait: in UE5 Roll rotates around X! Let's compute exact Roll so +Y rises from Z=155 to Z=216!
    # Let's check: in UE5, positive Roll rotates +Y toward -Z or +Z. To be 100% certain, we spawn with Yaw=90
    # so the gangplank's length runs along UE5 +X (Wait: local Y rotated by Yaw=90 -> world -X; Yaw=0 -> world Y).
    # Better: Yaw=0 keeps length along world Y; let's verify end Z after setting Roll and flip sign if needed!
    gp_x = 22500.0
    gp_y = -14540.0
    gp_z = 186.0
    ramp_deg = math.degrees(math.atan2(216.0 - 155.0, 380.0))  # ~9.1 deg
    a_gp = spawn_static_mesh("Dorm_Boat_StripClub_Gangplank", mesh_gp, (gp_x, gp_y, gp_z), (0.0, 0.0, -ramp_deg))

    # Verify gangplank slope: sample transform of local (0, +200, 0) (yacht end) vs (0, -200, 0) (pier end)
    tf = a_gp.get_actor_transform()
    p_pier = tf.transform_location(unreal.Vector(0.0, -200.0, 0.0))
    p_boat = tf.transform_location(unreal.Vector(0.0,  200.0, 0.0))
    if p_boat.z < p_pier.z:
        r = unreal.Rotator()
        r.pitch = 0.0
        r.yaw = 0.0
        r.roll = float(ramp_deg)
        a_gp.set_actor_rotation(r, False)
        tf = a_gp.get_actor_transform()
        p_pier = tf.transform_location(unreal.Vector(0.0, -200.0, 0.0))
        p_boat = tf.transform_location(unreal.Vector(0.0,  200.0, 0.0))
    unreal.log(f"[GANGPLANK] PierEnd=({p_pier.x:.0f},{p_pier.y:.0f},{p_pier.z:.0f}) -> BoatEnd=({p_boat.x:.0f},{p_boat.y:.0f},{p_boat.z:.0f})")

    # 5. Atmospheric VIP Club Lights on deck (no shadow-cast perf hit)
    # Remember: after -90 deg Z rotation, Blender Y -> UE5 -X (so stage Y=-2.55m -> X=+255cm, bar Y=+2.0m -> X=-200cm)
    spawn_point_light("Dorm_Boat_StripClub_Light_StagePink",   (22350.0 + 255.0, -14090.0, 440.0), (1.0, 0.18, 0.68), 6500.0, 950.0)
    spawn_point_light("Dorm_Boat_StripClub_Light_DiscoPurple", (22350.0 + 115.0, -14090.0, 480.0), (0.62, 0.20, 1.0), 4500.0, 850.0)
    spawn_point_light("Dorm_Boat_StripClub_Light_BarGold",     (22350.0 - 200.0, -14090.0, 390.0), (1.0, 0.72, 0.28), 5500.0, 750.0)
    spawn_point_light("Dorm_Boat_StripClub_Light_BowWarm",     (22350.0 + 620.0, -14090.0, 360.0), (1.0, 0.55, 0.72), 3200.0, 700.0)

    # Log final world bounds for verification
    for lbl, act in [("Hull", a_hull), ("Interior", a_int), ("Gangplank", a_gp)]:
        orig, ext = act.get_actor_bounds(False)
        unreal.log(f"[BOUNDS] {lbl}: center=({orig.x:.0f},{orig.y:.0f},{orig.z:.0f}) Z=[{orig.z-ext.z:.0f}..{orig.z+ext.z:.0f}] Y=[{orig.y-ext.y:.0f}..{orig.y+ext.y:.0f}]")

    lvl_sub.save_current_level()
    unreal.log("[DONE] Map_Island_Main saved with VIP Club Yacht!")


if __name__ == "__main__":
    main()

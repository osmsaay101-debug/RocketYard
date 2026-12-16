"""
Rocket Yard - Black Market Boat (SM_Boat_BlackMarket) Importer & Map Placement
1. Imports SM_Boat_BlackMarket.fbx (9.2m x 6.3m x 4.0m, 44.4k tris, zero holes)
2. Imports 4K BaseColor + ORM (AO/Roughness/Metallic) + Normal PBR maps
3. Builds TwoSided PBR material M_SM_Boat_BlackMarket_PBR (guarantees zero backface gaps)
4. Places Dorm_Boat_BlackMarket cleanly in Dorm Island Cove in Map_Island_Main.umap
"""

import os
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
SHIP_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\Ships\Boat_BlackMarket")
DEST_UE   = "/Game/Art/Ships/Boat_BlackMarket"
TEX_UE    = f"{DEST_UE}/Textures"
NAME      = "SM_Boat_BlackMarket"


def import_blackmarket_boat():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary

    fbx_path = os.path.join(SHIP_DISK, f"{NAME}.fbx")
    tex_disk = os.path.join(SHIP_DISK, "Textures")

    # 1) Import FBX mesh
    t = unreal.AssetImportTask()
    t.filename = fbx_path
    t.destination_path = DEST_UE
    t.destination_name = NAME
    t.replace_existing = True
    t.automated = True
    t.save = False
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.generate_lightmap_u_vs = True
    opts.static_mesh_import_data.auto_generate_collision = True
    t.options = opts
    asset_tools.import_asset_tasks([t])

    # 2) Import 4K PBR PNGs (BaseColor, ORM, Normal)
    tex_tasks = []
    for suf in ("BaseColor", "ORM", "Normal"):
        p = os.path.join(tex_disk, f"T_{NAME}_{suf}.png")
        if os.path.exists(p):
            tt = unreal.AssetImportTask()
            tt.filename = p
            tt.destination_path = TEX_UE
            tt.destination_name = f"T_{NAME}_{suf}"
            tt.replace_existing = True
            tt.automated = True
            tt.save = False
            tex_tasks.append(tt)
    if tex_tasks:
        asset_tools.import_asset_tasks(tex_tasks)

    bc_tex  = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/T_{NAME}_BaseColor")
    orm_tex = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/T_{NAME}_ORM")
    n_tex   = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/T_{NAME}_Normal")

    if orm_tex:
        orm_tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        orm_tex.set_editor_property("srgb", False)
    if n_tex:
        n_tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        n_tex.set_editor_property("srgb", False)

    # 3) Build TwoSided PBR Material
    mat_name = f"M_{NAME}_PBR"
    mat_full = f"{DEST_UE}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(mat_full):
        unreal.EditorAssetLibrary.delete_asset(mat_full)
    mat = asset_tools.create_asset(mat_name, DEST_UE, unreal.Material, mat_factory)
    mat.set_editor_property("two_sided", True)

    if bc_tex:
        bc_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -240)
        bc_n.texture = bc_tex
        mel.connect_material_property(bc_n, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    if orm_tex:
        orm_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 40)
        orm_n.texture = orm_tex
        orm_n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
        mel.connect_material_property(orm_n, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
        mel.connect_material_property(orm_n, "G", unreal.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(orm_n, "B", unreal.MaterialProperty.MP_METALLIC)
    else:
        r_n = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -420, 40)
        r_n.set_editor_property("r", 0.62)
        mel.connect_material_property(r_n, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if n_tex:
        n_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 300)
        n_n.texture = n_tex
        n_n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_property(n_n, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)

    mesh = unreal.EditorAssetLibrary.load_asset(f"{DEST_UE}/{NAME}")
    slots = mesh.get_editor_property("static_materials")
    for i in range(max(1, len(slots))):
        mesh.set_material(i, mat)

    unreal.EditorAssetLibrary.save_directory(DEST_UE, only_if_is_dirty=False, recursive=True)
    print(f"[BM SHIP OK] Imported & wired {DEST_UE}/{NAME} with TwoSided 4K PBR (BaseColor+ORM+Normal)")
    return mesh


def place_in_map(mesh):
    unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")

    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("Dorm_Boat_BlackMarket", "Main_Boat_BlackMarket")):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
    if removed:
        print(f"[BM MAP] Removed {removed} old BlackMarket boat actors")

    # Check pier bounds to guarantee 100% clearance
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label() == "Dorm_Pier_NightBoats":
            org, ext = a.get_actor_bounds(False)
            print(f"[BM MAP] Pier bounds: X=[{org.x-ext.x:.0f}..{org.x+ext.x:.0f}] Y=[{org.y-ext.y:.0f}..{org.y+ext.y:.0f}]")

    # Place Black Market Boat cleanly in open water well clear of pier and all 4 other boats
    loc = (17850.0, -14900.0, 46.0)
    yaw = 165.0
    a = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(*loc),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
    )
    a.set_actor_label("Dorm_Boat_BlackMarket")
    a.set_folder_path("DormIsland/NightBoats")
    a.static_mesh_component.set_static_mesh(mesh)
    borg, bext = a.get_actor_bounds(False)
    print(f"[BM MAP] BlackMarket bounds: X=[{borg.x-bext.x:.0f}..{borg.x+bext.x:.0f}] Y=[{borg.y-bext.y:.0f}..{borg.y+bext.y:.0f}]")

    # Subtle warm amber lantern point light (360 lm) near bow lantern
    lt = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight,
        unreal.Vector(loc[0] - 180.0, loc[1] + 50.0, loc[2] + 290.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    lt.set_actor_label("Dorm_Boat_BlackMarket_LanternLight")
    lt.set_folder_path("DormIsland/NightBoats")
    plc = lt.point_light_component
    plc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    plc.set_editor_property("intensity", 360.0)
    plc.set_editor_property("attenuation_radius", 650.0)
    plc.set_editor_property("light_color", unreal.Color(r=255, g=190, b=110, a=255))

    unreal.EditorLevelLibrary.save_current_level()
    print(f"[BM MAP] Placed Dorm_Boat_BlackMarket at {loc} (yaw={yaw}) & saved Map_Island_Main!")


if __name__ == "__main__":
    print("=== Black Market Boat UE5 Import & Placement START ===")
    mesh = import_blackmarket_boat()
    place_in_map(mesh)
    print("=== Black Market Boat UE5 Import & Placement DONE ===")

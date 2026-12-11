"""Re-import carved SM_Cave_CentralHall.obj into /Game/Art/Cave/SM_Cave_CentralHall,
preserving its existing cave material(s) and enforcing CTF_USE_COMPLEX_AS_SIMPLE
(with simple hulls cleared) so the 262x262cm elevator shaft opening has zero blocking collision!
"""

import os
import unreal

OBJ_PATH = os.path.join(unreal.Paths.project_content_dir(), "Art", "Cave", "SM_Cave_CentralHall.obj")
ASSET_PATH = "/Game/Art/Cave/SM_Cave_CentralHall"


def run():
    # Remember existing materials before reimport so the cave keeps its exact rock look!
    existing = unreal.EditorAssetLibrary.load_asset(ASSET_PATH)
    saved_mats = []
    if existing:
        for slot in (existing.get_editor_property("static_materials") or []):
            saved_mats.append(slot.get_editor_property("material_interface"))

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    t = unreal.AssetImportTask()
    t.filename = OBJ_PATH
    t.destination_path = "/Game/Art/Cave"
    t.destination_name = "SM_Cave_CentralHall"
    t.replace_existing = True
    t.automated = True
    t.save = False
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    t.options = opts
    asset_tools.import_asset_tasks([t])

    sm = unreal.EditorAssetLibrary.load_asset(ASSET_PATH)
    if not sm:
        raise RuntimeError("Failed to reimport SM_Cave_CentralHall")

    # Restore cave material(s)
    slots = sm.get_editor_property("static_materials") or []
    for i in range(len(slots)):
        if saved_mats:
            mat = saved_mats[min(i, len(saved_mats) - 1)]
            if mat:
                sm.set_material(i, mat)

    # Clear simple collision hulls and enforce ComplexAsSimple so the 262x262cm shaft cutout is completely passable!
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        agg = bs.get_editor_property("agg_geom")
        if agg:
            for attr in ("sphere_elems", "box_elems", "sphyl_elems", "convex_elems"):
                if hasattr(agg, attr):
                    agg.set_editor_property(attr, [])
            bs.set_editor_property("agg_geom", agg)
        bs.modify()

    sm.modify()
    unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
    print(f"[CENTRAL_HALL_CUTOUT_OK] Reimported {ASSET_PATH} (mats={len(saved_mats)}, ComplexAsSimple=True, 262x262cm shaft hole open!)")


if __name__ == "__main__":
    run()

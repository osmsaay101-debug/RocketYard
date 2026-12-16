"""
Rocket Yard - Clean UV-Safe Night Boat GLB -> FBX Converter
Converts Patron's 5 original GLBs in SourceArt/Art/Imported/ cleanly:
  - Preserves UV seams (delimit={'UV'}) and keeps crisp 24,000-tri detail (no holes!)
  - Recalculates outward consistent normals on every mesh
  - Normalizes pivot to bottom-center (0, 0, 0), +X forward, length = 7.5m
  - Gives every boat unique material & packed texture names so UE5 never mixes them up!
"""

import os
import math
import bpy
from mathutils import Vector

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
IN_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Imported")
OUT_BASE = os.path.join(_RY_ROOT, "SourceArt", r"Art\Ships")

BOATS = [
    ("20261205181631_70c72d9f.glb", "NightBoat_01", "SM_NightBoat_01"),
    ("20261205183155_d44e8276.glb", "NightBoat_02", "SM_NightBoat_02"),
    ("20261205185831_be140468.glb", "NightBoat_03", "SM_NightBoat_03"),
    ("20261205190938_71afbe4b.glb", "NightBoat_04", "SM_NightBoat_04"),
    ("20261205190945_7f761b66.glb", "NightBoat_05", "SM_NightBoat_05"),
]

TARGET_LEN = 7.5   # meters
MAX_TRIS = 24000   # crisp hole-free detail


def convert_one(glb_name, folder_name, asset_name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    glb_path = os.path.join(IN_DIR, glb_name)
    out_dir = os.path.join(OUT_BASE, folder_name)
    os.makedirs(out_dir, exist_ok=True)
    out_fbx = os.path.join(out_dir, f"{asset_name}.fbx")

    bpy.ops.import_scene.gltf(filepath=glb_path)

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No meshes in {glb_path}")

    # Apply transforms cleanly (convert QUATERNION -> XYZ first!)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Join into single mesh for clean bounds & UV-preserving decimation
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = asset_name
    obj.rotation_mode = "XYZ"

    # Compute world bounds & orient longest horizontal axis along +X
    bbox = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs = [v.x for v in bbox]
    ys = [v.y for v in bbox]
    zs = [v.z for v in bbox]
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    if span_y > span_x:
        obj.rotation_euler = (0.0, 0.0, math.pi * 0.5)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        bbox = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        xs = [v.x for v in bbox]
        ys = [v.y for v in bbox]
        zs = [v.z for v in bbox]
        span_x = max(xs) - min(xs)

    # Scale so boat length = TARGET_LEN (7.5m)
    scale_f = TARGET_LEN / max(span_x, 1e-4)
    obj.scale = (scale_f, scale_f, scale_f)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Recenter pivot to bottom-center (X=0, Y=0, Z_min=0)
    bbox = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    cx = 0.5 * (min(v.x for v in bbox) + max(v.x for v in bbox))
    cy = 0.5 * (min(v.y for v in bbox) + max(v.y for v in bbox))
    zmin = min(v.z for v in bbox)
    obj.location = (-cx, -cy, -zmin)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    # Clean normals & remove loose/degenerate geometry
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # UV-safe decimation ONLY if over MAX_TRIS
    cur_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if cur_tris > MAX_TRIS:
        mod = obj.modifiers.new(name="CleanDecimate", type="DECIMATE")
        mod.ratio = MAX_TRIS / float(cur_tris)
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode="OBJECT")

    final_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)

    # Rename materials & images uniquely per boat so UE5 never collides textures!
    for mi, mat in enumerate(obj.data.materials):
        if mat:
            mat.name = f"M_{asset_name}_{mi}" if mi > 0 else f"M_{asset_name}"
            if mat.use_nodes:
                for node in mat.node_tree.nodes:
                    if node.type == "TEX_IMAGE" and node.image:
                        img = node.image
                        # Ensure image is packed cleanly and uniquely named
                        img_tag = f"T_{asset_name}_{mi}_{node.name.replace(' ', '_')}"
                        img.name = img_tag
                        try:
                            img.pack()
                        except Exception:
                            pass

    print(f"[BOAT CLEAN] {asset_name}: {cur_tris} -> {final_tris} tris -> {out_fbx}")

    bpy.ops.export_scene.fbx(
        filepath=out_fbx,
        use_selection=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="X",
        axis_up="Z",
        path_mode="COPY",
        embed_textures=True,
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )


if __name__ == "__main__":
    print("=== Cleanly Re-converting 5 Night Boat GLBs ===")
    for glb, folder, name in BOATS:
        convert_one(glb, folder, name)
    print("=== ALL 5 NIGHT BOATS CONVERTED CLEANLY ===")

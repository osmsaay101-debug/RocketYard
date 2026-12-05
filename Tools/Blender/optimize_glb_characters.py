"""Optimize high-poly GLB character models into UE 5.8 / Mixamo ready FBXs."""

import os
import bpy
from mathutils import Vector

RAW_DIR = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\Characters\Raw"
OUT_DIR = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\Characters"
TEX_DIR = os.path.join(OUT_DIR, "Textures")

TARGET_HEIGHT_M = 1.55
TARGET_TRIS = 20000
TARGET_TEX_SIZE = 1024


def classify_slot(img_name: str) -> str:
    low = img_name.lower()
    if "normal" in low:
        return "Normal"
    if "metallic" in low or "roughness" in low:
        return "ORM"
    return "BaseColor"


def orange_pixel_ratio(img: bpy.types.Image) -> float:
    """Measure fraction of bright orange jumpsuit pixels in BaseColor texture."""
    # Ensure pixels are loaded
    w, h = img.size[0], img.size[1]
    if w == 0 or h == 0:
        return 0.0
    pix = img.pixels[:]
    total_floats = len(pix)
    stride = 4 * 32  # sample every 32nd pixel
    orange_hits = 0
    non_bg_hits = 0
    for idx in range(0, total_floats - 3, stride):
        r, g, b = pix[idx], pix[idx + 1], pix[idx + 2]
        # Skip near-black UV padding
        if r + g + b < 0.08:
            continue
        non_bg_hits += 1
        if r > 0.50 and 0.10 < g < 0.55 and b < 0.22 and (r - b) > 0.35:
            orange_hits += 1
    if non_bg_hits == 0:
        return 0.0
    return orange_hits / non_bg_hits


def inspect_orange_scores(glb_files: list) -> list:
    scores = []
    for path in glb_files:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=path)
        best_ratio = 0.0
        for img in bpy.data.images:
            if classify_slot(img.name) == "BaseColor":
                if img.size[0] > 512:
                    img.scale(512, 512)
                best_ratio = max(best_ratio, orange_pixel_ratio(img))
        scores.append((path, best_ratio))
        print(f"[Detect] {os.path.basename(path)} -> orange_ratio={best_ratio:.4f}")
    return scores


def world_bounds(obj: bpy.types.Object) -> tuple:
    mw = obj.matrix_world
    min_c = Vector((1e9, 1e9, 1e9))
    max_c = Vector((-1e9, -1e9, -1e9))
    for v in obj.data.vertices:
        w = mw @ v.co
        min_c.x = min(min_c.x, w.x)
        min_c.y = min(min_c.y, w.y)
        min_c.z = min(min_c.z, w.z)
        max_c.x = max(max_c.x, w.x)
        max_c.y = max(max_c.y, w.y)
        max_c.z = max(max_c.z, w.z)
    return min_c, max_c


def optimize_one(glb_path: str, asset_name: str) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    bpy.ops.import_scene.gltf(filepath=glb_path)

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()

    obj = bpy.context.active_object
    obj.name = asset_name
    obj.data.name = f"{asset_name}_Mesh"

    # Rename materials cleanly for UE 5.8
    for idx, mat in enumerate(obj.data.materials):
        if mat is not None:
            mat.name = f"M_{asset_name}" if idx == 0 else f"M_{asset_name}_{idx}"

    # Scale uniformly to TARGET_HEIGHT_M (1.55m) and center X/Y at 0, ground Z at 0
    min_c, max_c = world_bounds(obj)
    cur_h = max(0.001, max_c.z - min_c.z)
    scale_f = TARGET_HEIGHT_M / cur_h
    obj.scale = (scale_f, scale_f, scale_f)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    min_c, max_c = world_bounds(obj)
    cx = 0.5 * (min_c.x + max_c.x)
    cy = 0.5 * (min_c.y + max_c.y)
    obj.location = (-cx, -cy, -min_c.z)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    # Decimate triangles down to ~TARGET_TRIS
    before_tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    if before_tris > TARGET_TRIS:
        mod = obj.modifiers.new("Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = TARGET_TRIS / float(before_tris)
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="Decimate")

    after_tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    after_verts = len(obj.data.vertices)
    min_f, max_f = world_bounds(obj)
    dims = max_f - min_f

    # Resize textures to 1024x1024, save PNGs, and pack for FBX embed
    os.makedirs(TEX_DIR, exist_ok=True)
    for img in bpy.data.images:
        if img.size[0] == 0 or img.size[1] == 0:
            continue
        if img.size[0] > TARGET_TEX_SIZE or img.size[1] > TARGET_TEX_SIZE:
            img.scale(TARGET_TEX_SIZE, TARGET_TEX_SIZE)
        slot = classify_slot(img.name)
        tex_path = os.path.join(TEX_DIR, f"T_{asset_name}_{slot}.png")
        img.file_format = "PNG"
        img.filepath_raw = tex_path
        img.save()
        img.pack()

    os.makedirs(OUT_DIR, exist_ok=True)
    fbx_path = os.path.join(OUT_DIR, f"{asset_name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=False,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        path_mode="COPY",
        embed_textures=True,
        add_leaf_bones=False,
    )
    fbx_size = os.path.getsize(fbx_path)
    print(
        f"[Optimized] {os.path.basename(glb_path)} -> {asset_name}.fbx | "
        f"Tris: {before_tris} -> {after_tris} (Verts: {after_verts}) | "
        f"Dims(m): ({dims.x:.3f}, {dims.y:.3f}, {dims.z:.3f}) | "
        f"FBX Size: {fbx_size} bytes"
    )


def main() -> None:
    glb_files = sorted(
        os.path.join(RAW_DIR, f)
        for f in os.listdir(RAW_DIR)
        if f.lower().endswith(".glb")
    )
    if len(glb_files) != 2:
        raise RuntimeError(f"Expected 2 GLB files in {RAW_DIR}, found {len(glb_files)}")

    scores = inspect_orange_scores(glb_files)
    scores.sort(key=lambda item: item[1], reverse=True)
    orange_path, orange_score = scores[0]
    striped_path, striped_score = scores[1]
    if abs(orange_score - striped_score) < 0.05:
        raise RuntimeError(
            f"Could not distinguish Orange vs Striped clearly: {orange_score:.4f} vs {striped_score:.4f}"
        )

    optimize_one(orange_path, "SM_Prisoner_Orange")
    optimize_one(striped_path, "SM_Prisoner_Striped")


if __name__ == "__main__":
    main()

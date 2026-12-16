"""Optimize a rocket construction-stage GLB (~25k tris, pad-aligned scale, unique 2048px textures) and export FBX."""

import os
import sys
import bpy
from mathutils import Vector

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
ROCKET_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Rocket")
TEX_DIR = os.path.join(ROCKET_DIR, "Textures")

TARGET_PAD_WIDTH_X = 5.42
TARGET_TRIS = 25000
TARGET_TEX_SIZE = 2048


def parse_args() -> tuple[str, str]:
    if "--" in sys.argv:
        idx = sys.argv.index("--")
        args = sys.argv[idx + 1 :]
        if len(args) >= 2:
            return args[0], args[1]
    raise RuntimeError("Usage: blender --background --python build_rocket_stage.py -- <glb_path> <stage_name>")


def classify_slot(img_name: str) -> str:
    low = img_name.lower()
    if "normal" in low:
        return "Normal"
    if "metallic" in low or "roughness" in low:
        return "ORM"
    return "BaseColor"


def world_verts(obj: bpy.types.Object) -> list[Vector]:
    mw = obj.matrix_world
    return [mw @ v.co for v in obj.data.vertices]


def main() -> None:
    glb_path, stage_name = parse_args()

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
    obj.name = stage_name
    obj.data.name = f"{stage_name}_Mesh"

    for idx, mat in enumerate(obj.data.materials):
        if mat is not None:
            mat.name = f"M_{stage_name}" if idx == 0 else f"M_{stage_name}_{idx}"

    # Align uniformly by stone pad X width (bottom 15% Z) so all stages match SM_Rocket_Full pad footprint
    verts = world_verts(obj)
    min_z = min(v.z for v in verts)
    max_z = max(v.z for v in verts)
    z_thresh = min_z + 0.15 * max(0.001, max_z - min_z)
    base_xs = [v.x for v in verts if v.z <= z_thresh]
    pad_w = max(0.001, max(base_xs) - min(base_xs))
    sc = TARGET_PAD_WIDTH_X / pad_w
    obj.scale = (sc, sc, sc)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    verts = world_verts(obj)
    mn = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
    mx = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
    obj.location = (-0.5 * (mn.x + mx.x), -0.5 * (mn.y + mx.y), -mn.z)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    before_tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    if before_tris > TARGET_TRIS:
        mod = obj.modifiers.new("Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = TARGET_TRIS / float(before_tris)
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="Decimate")

    after_tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    verts = world_verts(obj)
    mn_f = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
    mx_f = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
    dims = mx_f - mn_f
    print(f"[{stage_name}] Tris: {before_tris} -> {after_tris}, Dims(m): ({dims.x:.2f}, {dims.y:.2f}, {dims.z:.2f})")

    os.makedirs(TEX_DIR, exist_ok=True)
    for img in bpy.data.images:
        if img.size[0] == 0 or img.size[1] == 0:
            continue
        if img.size[0] > TARGET_TEX_SIZE or img.size[1] > TARGET_TEX_SIZE:
            img.scale(TARGET_TEX_SIZE, TARGET_TEX_SIZE)
        slot = classify_slot(img.name)
        tex_name = f"T_{stage_name}_{slot}"
        tex_path = os.path.join(TEX_DIR, f"{tex_name}.png")
        img.name = tex_name
        img.file_format = "PNG"
        img.filepath_raw = tex_path
        img.save()
        img.pack()

    os.makedirs(ROCKET_DIR, exist_ok=True)
    fbx_path = os.path.join(ROCKET_DIR, f"{stage_name}.fbx")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        path_mode="COPY",
        embed_textures=True,
        add_leaf_bones=False,
    )
    print(f"[Exported] {fbx_path} ({os.path.getsize(fbx_path)} bytes)")


if __name__ == "__main__":
    main()

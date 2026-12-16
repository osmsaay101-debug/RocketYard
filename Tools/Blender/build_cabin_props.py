"""Optimize cabin chair (1 mesh + Blue/Green texture variants), control console, and toilet chair."""

import colorsys
import glob
import math
import os
import bpy
from mathutils import Vector

DOWNLOADS_DIR = r"c:\Users\Taha\Downloads"
_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
INTERIOR_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Rocket\Interior")
INTERIOR_TEX_DIR = os.path.join(INTERIOR_DIR, "Textures")
PROPS_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Props")
PROPS_TEX_DIR = os.path.join(PROPS_DIR, "Textures")
SCRATCH_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch"


def find_download(keyword: str) -> str:
    for p in glob.glob(os.path.join(DOWNLOADS_DIR, "*.glb")):
        if keyword.lower() in os.path.basename(p).lower():
            return p
    raise FileNotFoundError(f"Could not find .glb matching '{keyword}' in {DOWNLOADS_DIR}")


def classify_slot(img_name: str) -> str:
    low = img_name.lower()
    if "normal" in low:
        return "Normal"
    if "metallic" in low or "roughness" in low:
        return "ORM"
    return "BaseColor"


def world_bounds(obj: bpy.types.Object) -> tuple[Vector, Vector]:
    mw = obj.matrix_world
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for v in obj.data.vertices:
        w = mw @ v.co
        mn.x = min(mn.x, w.x); mn.y = min(mn.y, w.y); mn.z = min(mn.z, w.z)
        mx.x = max(mx.x, w.x); mx.y = max(mx.y, w.y); mx.z = max(mx.z, w.z)
    return mn, mx


def process_glb_prop(
    glb_path: str,
    asset_name: str,
    out_dir: str,
    tex_dir: str,
    target_tris: int,
    target_tex_size: int,
    scale_axis: str,
    target_size_m: float,
    rot_z_deg: float = 90.0,
) -> tuple[str, dict[str, str]]:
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

    for idx, mat in enumerate(obj.data.materials):
        if mat is not None:
            mat.name = f"M_{asset_name}" if idx == 0 else f"M_{asset_name}_{idx}"

    obj.rotation_mode = "XYZ"
    if abs(rot_z_deg) > 0.01:
        obj.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    mn, mx = world_bounds(obj)
    dims = mx - mn
    cur_span = {"X": dims.x, "Y": dims.y, "Z": dims.z}[scale_axis]
    sc = target_size_m / max(0.001, cur_span)
    obj.scale = (sc, sc, sc)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    mn, mx = world_bounds(obj)
    obj.location = (-0.5 * (mn.x + mx.x), -0.5 * (mn.y + mx.y), -mn.z)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    before_tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    if before_tris > target_tris:
        mod = obj.modifiers.new("Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = target_tris / float(before_tris)
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="Decimate")

    # Ensure outward consistent normals so zero backface triangular holes appear in UE5
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    after_tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    mn_f, mx_f = world_bounds(obj)
    dims_f = mx_f - mn_f
    print(f"[{asset_name}] Tris: {before_tris} -> {after_tris}, Dims(m): ({dims_f.x:.3f}, {dims_f.y:.3f}, {dims_f.z:.3f})")

    os.makedirs(tex_dir, exist_ok=True)
    saved_tex = {}
    for img in bpy.data.images:
        if img.size[0] == 0 or img.size[1] == 0:
            continue
        if img.size[0] > target_tex_size or img.size[1] > target_tex_size:
            img.scale(target_tex_size, target_tex_size)
        slot = classify_slot(img.name)
        tex_name = f"T_{asset_name}_{slot}"
        tex_path = os.path.join(tex_dir, f"{tex_name}.png")
        img.name = tex_name
        img.file_format = "PNG"
        img.filepath_raw = tex_path
        img.save()
        img.pack()
        saved_tex[slot] = tex_path

    os.makedirs(out_dir, exist_ok=True)
    fbx_path = os.path.join(out_dir, f"{asset_name}.fbx")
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
    return fbx_path, saved_tex


def recolor_yellow_chair_texture(src_png: str, out_png: str, target_h: float, sat_mult: float, val_mult: float) -> None:
    """Shift ONLY warm yellow plastic pixels in BaseColor PNG to target hue while preserving metal brackets & patches."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    img = bpy.data.images.load(src_png)
    pix = list(img.pixels[:])
    total = len(pix)
    changed = 0
    for i in range(0, total, 4):
        r, g, b, a = pix[i], pix[i + 1], pix[i + 2], pix[i + 3]
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        # Yellow plastic range (~33..68 deg hue), excluding red strap (<32 deg), rust (low v/s or <33 deg), teal patch (>75 deg)
        if 0.092 <= h <= 0.190 and s >= 0.24 and v >= 0.18:
            # Smooth feather at borders to keep edges natural
            w_lo = min(1.0, (h - 0.092) / 0.015)
            w_hi = min(1.0, (0.190 - h) / 0.015)
            w_sat = min(1.0, (s - 0.24) / 0.10)
            w = min(w_lo, w_hi, w_sat)
            new_s = max(0.0, min(0.88, s * sat_mult))
            new_v = max(0.0, min(1.0, v * val_mult))
            nr, ng, nb = colorsys.hsv_to_rgb(target_h, new_s, new_v)
            pix[i] = r * (1.0 - w) + nr * w
            pix[i + 1] = g * (1.0 - w) + ng * w
            pix[i + 2] = b * (1.0 - w) + nb * w
            changed += 1

    img.pixels.foreach_set(pix)
    img.file_format = "PNG"
    img.filepath_raw = out_png
    img.save()
    print(f"[Recolor] {os.path.basename(out_png)}: shifted {changed}/{total // 4} pixels")


def render_verifications(chair_fbx: str, blue_tex: str, green_tex: str, console_fbx: str) -> None:
    os.makedirs(SCRATCH_DIR, exist_ok=True)

    # 1. Three chair variants side-by-side (Yellow, Blue, Green)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 650
    world = bpy.data.worlds.new("W")
    scene.world = world
    bg = world.node_tree.nodes.get("Background") if world.node_tree else None
    if bg:
        bg.inputs[0].default_value = (0.22, 0.25, 0.30, 1.0)
        bg.inputs[1].default_value = 1.2

    bpy.ops.import_scene.fbx(filepath=chair_fbx)
    base_chair = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    base_chair.location = (0.0, -0.85, 0.0)

    for idx, (label, tex_path, py) in enumerate([("Blue", blue_tex, 0.0), ("Green", green_tex, 0.85)]):
        dup = base_chair.copy()
        dup.data = base_chair.data.copy()
        bpy.context.collection.objects.link(dup)
        dup.location = (0.0, py, 0.0)
        mat_copy = dup.data.materials[0].copy()
        mat_copy.name = f"M_Preview_{label}"
        dup.data.materials[0] = mat_copy
        for node in mat_copy.node_tree.nodes:
            if node.type == "TEX_IMAGE" and "normal" not in (node.image.name.lower() if node.image else ""):
                node.image = bpy.data.images.load(tex_path)
                break

    bpy.ops.object.light_add(type="SUN", location=(4.0, -2.0, 6.0), rotation=(math.radians(48), 0.0, math.radians(-110)))
    bpy.context.active_object.data.energy = 3.5
    bpy.ops.object.camera_add(location=(2.8, 0.0, 0.72), rotation=(math.radians(82), 0.0, math.radians(90)))
    cam = bpy.context.active_object
    cam.data.lens = 35.0
    scene.camera = cam
    scene.render.filepath = os.path.join(SCRATCH_DIR, "chair_color_variants_verify.png")
    bpy.ops.render.render(write_still=True)

    # 2. Full assembled cabin interior + 8 chairs + console
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    world = bpy.data.worlds.new("Sky")
    scene.world = world
    bg = world.node_tree.nodes.get("Background") if world.node_tree else None
    if bg:
        bg.inputs[0].default_value = (0.35, 0.72, 0.98, 1.0)
        bg.inputs[1].default_value = 1.6

    cabin_fbx = os.path.join(INTERIOR_DIR, "SM_Rocket_CabinInterior.fbx")
    bpy.ops.import_scene.fbx(filepath=cabin_fbx)
    bpy.ops.import_scene.fbx(filepath=console_fbx)
    cons = [o for o in bpy.context.selected_objects if o.type == "MESH"][0]
    cons.rotation_mode = "XYZ"
    cons.location = (2.78, 0.0, 0.0)
    cons.rotation_euler = (0.0, 0.0, math.radians(180.0))

    bpy.ops.import_scene.fbx(filepath=chair_fbx)
    c_proto = [o for o in bpy.context.selected_objects if o.type == "MESH"][0]
    m_yellow = c_proto.data.materials[0]
    m_blue = m_yellow.copy()
    for n in m_blue.node_tree.nodes:
        if n.type == "TEX_IMAGE" and "normal" not in (n.image.name.lower() if n.image else ""):
            n.image = bpy.data.images.load(blue_tex); break
    m_green = m_yellow.copy()
    for n in m_green.node_tree.nodes:
        if n.type == "TEX_IMAGE" and "normal" not in (n.image.name.lower() if n.image else ""):
            n.image = bpy.data.images.load(green_tex); break

    seat_specs = [
        (-2.40, -1.05, m_yellow), (-1.10, -1.05, m_blue), (0.20, -1.05, m_green), (1.50, -1.05, m_yellow),
        (-2.40,  1.05, m_blue),   (-1.10,  1.05, m_green), (0.20,  1.05, m_yellow), (1.50,  1.05, m_blue),
    ]
    c_proto.location = (seat_specs[0][0], seat_specs[0][1], 0.0)
    c_proto.data.materials[0] = seat_specs[0][2]
    for sx, sy, mat in seat_specs[1:]:
        d = c_proto.copy()
        d.data = c_proto.data.copy()
        bpy.context.collection.objects.link(d)
        d.location = (sx, sy, 0.0)
        d.data.materials[0] = mat

    for lx in (-1.05, 1.15):
        for ly in (-1.0, 1.0):
            bpy.ops.object.light_add(type="POINT", location=(lx, ly, 2.25))
            lt = bpy.context.active_object.data
            lt.energy = 120.0
            lt.color = (1.0, 0.78, 0.45)

    bpy.ops.object.camera_add(location=(-3.25, 0.0, 1.48), rotation=(math.radians(88.0), 0.0, math.radians(-90.0)))
    cam = bpy.context.active_object
    cam.data.lens = 18.0
    scene.camera = cam
    scene.render.filepath = os.path.join(SCRATCH_DIR, "cabin_assembled_verify.png")
    bpy.ops.render.render(write_still=True)


def main() -> None:
    yellow_glb = find_download("sar")
    toilet_glb = find_download("tuvalet")
    console_glb = find_download("konsol")

    chair_fbx, chair_tex = process_glb_prop(
        yellow_glb, "SM_Cabin_Chair", INTERIOR_DIR, INTERIOR_TEX_DIR,
        target_tris=12000, target_tex_size=1024, scale_axis="Z", target_size_m=0.95, rot_z_deg=90.0
    )
    blue_tex = os.path.join(INTERIOR_TEX_DIR, "T_SM_Cabin_Chair_Blue_BaseColor.png")
    green_tex = os.path.join(INTERIOR_TEX_DIR, "T_SM_Cabin_Chair_Green_BaseColor.png")
    recolor_yellow_chair_texture(chair_tex["BaseColor"], blue_tex, target_h=0.597, sat_mult=1.18, val_mult=0.72)
    recolor_yellow_chair_texture(chair_tex["BaseColor"], green_tex, target_h=0.375, sat_mult=1.08, val_mult=0.76)

    console_fbx, _ = process_glb_prop(
        console_glb, "SM_Cabin_ControlConsole", INTERIOR_DIR, INTERIOR_TEX_DIR,
        target_tris=12000, target_tex_size=2048, scale_axis="Y", target_size_m=2.35, rot_z_deg=90.0
    )

    process_glb_prop(
        toilet_glb, "SM_Toilet_Chair", PROPS_DIR, PROPS_TEX_DIR,
        target_tris=12000, target_tex_size=1024, scale_axis="Z", target_size_m=0.95, rot_z_deg=90.0
    )

    render_verifications(chair_fbx, blue_tex, green_tex, console_fbx)


if __name__ == "__main__":
    main()

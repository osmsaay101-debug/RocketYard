import os
import math
import bpy
import bmesh
import mathutils

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Tools")
TEX_DIR = os.path.join(OUT_DIR, "Textures")
PREVIEW_PATH = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\tools_preview.png"

os.makedirs(TEX_DIR, exist_ok=True)

TOOLS = [
    {
        "name": "SM_Tool_Flashlight",
        "glb": r"c:\Users\Taha\Downloads\176e9c8748644a88733f23b1e89941a1.glb",
        "target_h": 0.34,
        "yaw_deg": 0.0,
        "target_tris": 3800,
    },
    {
        "name": "SM_Tool_Hoe",
        "glb": r"c:\Users\Taha\Downloads\20261209190823_925a034b.glb",
        "target_h": 1.20,
        "yaw_deg": 90.0,   # Rotate blade from -Y to +X
        "target_tris": 3800,
    },
    {
        "name": "SM_Tool_FishingRod",
        "glb": r"c:\Users\Taha\Downloads\f82e3bb2a5cbdf4fba25dc37b6af549d.glb",
        "target_h": 1.65,
        "yaw_deg": 0.0,
        "target_tris": 4200,
    },
    {
        "name": "SM_Tool_PickAxe",
        "glb": r"c:\Users\Taha\Downloads\20261209191824_334d8c70.glb",
        "target_h": 0.88,
        "yaw_deg": 0.0,
        "target_tris": 4000,
    },
]


def save_texture(img, out_path, max_size=2048):
    if img.size[0] > max_size or img.size[1] > max_size:
        img.scale(max_size, max_size)
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()


def find_upstream_image(sock, visited=None):
    if visited is None:
        visited = set()
    if not sock or not sock.is_linked:
        return None
    node = sock.links[0].from_node
    if node in visited:
        return None
    visited.add(node)
    if node.type == "TEX_IMAGE" and node.image:
        return node.image
    for inp in node.inputs:
        im = find_upstream_image(inp, visited)
        if im:
            return im
    return None


def extract_pbr_textures(obj, tool_name):
    saved = {}
    # 1) Read directly from Principled BSDF socket links (works regardless of image naming!)
    for mat in obj.data.materials:
        if not mat or not mat.use_nodes:
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        bc_im = find_upstream_image(bsdf.inputs.get("Base Color"))
        orm_im = find_upstream_image(bsdf.inputs.get("Roughness")) or find_upstream_image(bsdf.inputs.get("Metallic"))
        nrm_im = find_upstream_image(bsdf.inputs.get("Normal"))
        for tag, im in (("BaseColor", bc_im), ("ORM", orm_im), ("Normal", nrm_im)):
            if im and tag not in saved and im.size[0] > 0:
                out_path = os.path.join(TEX_DIR, f"T_{tool_name}_{tag}.png")
                save_texture(im, out_path, max_size=2048)
                saved[tag] = out_path
    # 2) Fallback by image name if anything missed
    for im in bpy.data.images:
        if im.size[0] == 0 or im.size[1] == 0:
            continue
        lname = im.name.lower()
        if "normal" in lname or "nrm" in lname:
            tag = "Normal"
        elif "rough" in lname or "metal" in lname or "orm" in lname:
            tag = "ORM"
        else:
            tag = "BaseColor"
        if tag not in saved:
            out_path = os.path.join(TEX_DIR, f"T_{tool_name}_{tag}.png")
            save_texture(im, out_path, max_size=2048)
            saved[tag] = out_path
    return saved


def process_one(cfg):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=cfg["glb"])

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh found in {cfg['glb']}")

    # Join if multiple meshes
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = cfg["name"]

    # Detach parent & bake world transform directly into bmesh
    world_mat = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world = mathutils.Matrix.Identity(4)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.transform(bm, matrix=world_mat, verts=bm.verts)

    if abs(cfg["yaw_deg"]) > 0.01:
        rot_m = mathutils.Matrix.Rotation(math.radians(cfg["yaw_deg"]), 4, "Z")
        bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts)

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cur_h = max(zs) - min(zs)
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    zmin = min(zs)
    scale = cfg["target_h"] / max(cur_h, 1e-4)

    # Translate to bottom-center (0,0,0) and scale to target UE5 meters
    t_mat = mathutils.Matrix.Translation((-cx, -cy, -zmin))
    s_mat = mathutils.Matrix.Scale(scale, 4)
    bmesh.ops.transform(bm, matrix=s_mat @ t_mat, verts=bm.verts)
    bm.to_mesh(obj.data)
    bm.free()

    # Decimate cleanly to target triangle budget while preserving UVs
    cur_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if cur_tris > cfg["target_tris"]:
        mod = obj.modifiers.new(name="Decimate", type="DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = float(cfg["target_tris"]) / float(cur_tris)
        mod.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)

    final_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    tex_map = extract_pbr_textures(obj, cfg["name"])

    fbx_path = os.path.join(OUT_DIR, f"{cfg['name']}.fbx")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        axis_forward="X",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
    )
    print(f"[TOOL_OK] {cfg['name']}: {cur_tris} -> {final_tris} tris, H={cfg['target_h']:.2f}m, textures={list(tex_map.keys())}")


def render_lineup_preview():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    xs = [-1.05, -0.35, 0.35, 1.05]
    for cfg, xoff in zip(TOOLS, xs):
        fbx_path = os.path.join(OUT_DIR, f"{cfg['name']}.fbx")
        bpy.ops.import_scene.fbx(filepath=fbx_path)
        obj = bpy.context.selected_objects[0]
        obj.location.x = xoff
        # Apply extracted BaseColor for preview
        bc_path = os.path.join(TEX_DIR, f"T_{cfg['name']}_BaseColor.png")
        if os.path.exists(bc_path):
            mat = bpy.data.materials.new(f"M_{cfg['name']}")
            mat.use_nodes = True
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            tex_node = mat.node_tree.nodes.new("ShaderNodeTexImage")
            tex_node.image = bpy.data.images.load(bc_path)
            mat.node_tree.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
            obj.data.materials.clear()
            obj.data.materials.append(mat)

    # Studio lighting
    sun_d = bpy.data.lights.new("Sun", type="SUN")
    sun_d.energy = 3.0
    sun = bpy.data.objects.new("Sun", sun_d)
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler = (0.7, 0.2, 0.5)

    world = bpy.data.worlds.new("W")
    bpy.context.scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.87, 0.90, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.8

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 2.8
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    cam.location = (0.0, -4.0, 0.85)
    cam.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bpy.context.scene.camera = cam

    bpy.context.scene.render.engine = "BLENDER_WORKBENCH"
    bpy.context.scene.display.shading.color_type = "TEXTURE"
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = PREVIEW_PATH
    bpy.ops.render.render(write_still=True)
    print(f"[PREVIEW_OK] {PREVIEW_PATH}")


if __name__ == "__main__":
    for cfg in TOOLS:
        process_one(cfg)
    render_lineup_preview()

"""
Models a sturdy, walkable wooden & iron boarding gangplank platform (SM_Boat_Gangplank.fbx)
to bridge from Dorm_Pier_NightBoats right onto the enlarged Casino boat deck.
Dimensions: 4.2m long (along -Y from pier to boat), 2.1m wide (along X), deck top at Z=0.08m.
"""

import os
import bpy
import bmesh

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\DormIsland")
os.makedirs(OUT_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, rgb, metallic=0.1, roughness=0.75):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def add_box(parts, mat, loc, size, rot=(0, 0, 0), bevel=0.012):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.2), segments=2, affect='EDGES')
        bm.to_mesh(obj.data)
        bm.free()
    obj.data.materials.append(mat)
    parts.append(obj)
    return obj


def run():
    clear_scene()
    m_wood  = make_mat("M_Gangplank_Wood",  (0.26, 0.16, 0.09), metallic=0.02, roughness=0.82)
    m_iron  = make_mat("M_Gangplank_Iron",  (0.14, 0.16, 0.18), metallic=0.88, roughness=0.40)
    m_brass = make_mat("M_Gangplank_Brass", (0.68, 0.48, 0.18), metallic=0.92, roughness=0.30)

    parts = []
    # Main longitudinal dark-iron I-beam stringers (length 4.2m along Y from -2.1 to +2.1)
    for sx in [-0.96, 0.0, 0.96]:
        add_box(parts, m_iron, (sx, 0.0, -0.05), (0.11, 4.20, 0.14), bevel=0.01)

    # 18 heavy anti-slip wooden deck planks across X (2.10m wide)
    num_planks = 18
    for i in range(num_planks):
        py = -1.98 + i * (3.96 / (num_planks - 1))
        add_box(parts, m_wood, (0.0, py, 0.045), (2.10, 0.19, 0.065), bevel=0.008)

    # Angled smooth entry/exit iron ramp lips at both ends (Y = ±2.18) so player walks seamlessly without stumbling
    add_box(parts, m_iron, (0.0,  2.22, 0.015), (2.06, 0.34, 0.045), rot=( 0.22, 0, 0), bevel=0.008)
    add_box(parts, m_iron, (0.0, -2.22, 0.015), (2.06, 0.34, 0.045), rot=(-0.22, 0, 0), bevel=0.008)

    # Side safety handrails (left & right along X = ±1.02)
    for sx in [-1.02, 1.02]:
        for py in [-1.85, -0.62, 0.62, 1.85]:
            add_box(parts, m_iron, (sx, py, 0.56), (0.08, 0.08, 1.02), bevel=0.01)
            add_box(parts, m_brass, (sx, py, 1.08), (0.10, 0.10, 0.05), bevel=0.008)
        # Top & mid horizontal rails
        add_box(parts, m_wood, (sx, 0.0, 1.02), (0.075, 3.82, 0.07), bevel=0.01)
        add_box(parts, m_iron, (sx, 0.0, 0.54), (0.055, 3.76, 0.055), bevel=0.008)

    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    merged = bpy.context.active_object
    merged.name = "SM_Boat_Gangplank"
    for poly in merged.data.polygons:
        poly.use_smooth = False

    out_path = os.path.join(OUT_DIR, "SM_Boat_Gangplank.fbx")
    bpy.ops.export_scene.fbx(
        filepath=out_path,
        use_selection=True,
        global_scale=1.0,
        apply_scale_options='FBX_SCALE_ALL',
        add_leaf_bones=False,
    )
    print(f"[GANGPLANK_FBX_OK] {out_path} (verts={len(merged.data.vertices)})")


if __name__ == "__main__":
    run()

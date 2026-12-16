"""Build inset SM_MineBlock_TimberFrame.fbx so wooden mine shoring posts, overhead beams,
knee braces, and iron corner brackets sit cleanly INSIDE the 260cm voxel cube (never buried
inside neighboring hand-dug rock outcrops).

Run: blender -b -P build_mine_timber_frame.py
"""

import math
import os
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator")
OUT_FBX = os.path.join(OUT_DIR, "SM_MineBlock_TimberFrame.fbx")


def make_mat(name, color, metallic=0.0, roughness=0.85):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return m


def add_box(parts, loc, dim, rot_deg, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.scale = dim
    o.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    parts.append(o)


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)

    # Preserve exact material slot names used in UE5
    m_wood = make_mat("M_MineSupport_Wood", (0.34, 0.20, 0.09, 1.0), metallic=0.0, roughness=0.86)
    m_iron = make_mat("M_MineSupport_Iron", (0.16, 0.15, 0.14, 1.0), metallic=0.78, roughness=0.52)
    m_wdk  = make_mat("M_MineSupport_WoodDk", (0.23, 0.13, 0.06, 1.0), metallic=0.0, roughness=0.90)

    parts = []

    # Cube is 2.60m (-1.30 .. +1.30). Neighboring hand-dug rocks protrude ~14-18cm inward.
    # Inset posts to +/-0.94m (36cm inside cube face!) and top beams to +0.92m (38cm below top!)
    # Clear walkable interior: ~1.70m wide x ~2.02m high!
    H_XY = 0.94
    Z_BOT = -1.16
    Z_TOP = 0.92
    POST_H = Z_TOP - Z_BOT
    POST_CZ = (Z_BOT + Z_TOP) * 0.5
    POST_W = 0.18

    # 1) 4 Vertical Corner Posts + Base Footings + Iron Collar Brackets
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            px, py = sx * H_XY, sy * H_XY
            add_box(parts, (px, py, POST_CZ), (POST_W, POST_W, POST_H), (0, 0, 0), m_wood)
            # Chunky wooden base footing block on floor
            add_box(parts, (px, py, Z_BOT + 0.05), (POST_W + 0.08, POST_W + 0.08, 0.10), (0, 0, 0), m_wdk)
            # Rusty iron strap collars near top & mid-height
            add_box(parts, (px, py, Z_TOP - 0.12), (POST_W + 0.03, POST_W + 0.03, 0.09), (0, 0, 0), m_iron)
            add_box(parts, (px, py, POST_CZ),      (POST_W + 0.025, POST_W + 0.025, 0.07), (0, 0, 0), m_iron)

    # 2) 4 Overhead Perimeter Beams (thick mine crossbeams)
    SPAN = (H_XY * 2.0) + POST_W
    BEAM_Z = Z_TOP + 0.02
    BEAM_W = 0.18
    BEAM_H = 0.20

    add_box(parts, (0.0, -H_XY, BEAM_Z), (SPAN, BEAM_W, BEAM_H), (0, 0, 0), m_wood)
    add_box(parts, (0.0,  H_XY, BEAM_Z), (SPAN, BEAM_W, BEAM_H), (0, 0, 0), m_wood)
    add_box(parts, (-H_XY, 0.0, BEAM_Z), (BEAM_W, SPAN, BEAM_H), (0, 0, 0), m_wood)
    add_box(parts, ( H_XY, 0.0, BEAM_Z), (BEAM_W, SPAN, BEAM_H), (0, 0, 0), m_wood)

    # 3) 2 Overhead Center Ceiling Lagging Planks (makes ceiling shoring unmistakable!)
    add_box(parts, (0.0, -0.32, BEAM_Z + 0.08), (SPAN - 0.08, 0.16, 0.07), (0, 0, 0), m_wdk)
    add_box(parts, (0.0,  0.32, BEAM_Z + 0.08), (SPAN - 0.08, 0.16, 0.07), (0, 0, 0), m_wdk)

    # 4) 8 Diagonal 45-deg Corner Knee Braces (2 per corner, classic mine tunnel timber arch)
    BRACE_LEN = 0.56
    BRACE_T = 0.12
    BRACE_Z = Z_TOP - 0.26
    OFF = H_XY - 0.24
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            # Brace along X beam
            add_box(parts, (sx * OFF, sy * H_XY, BRACE_Z), (BRACE_LEN, BRACE_T, BRACE_T), (0, sx * 45.0, 0), m_wdk)
            # Brace along Y beam
            add_box(parts, (sx * H_XY, sy * OFF, BRACE_Z), (BRACE_T, BRACE_LEN, BRACE_T), (-sy * 45.0, 0, 0), m_wdk)

    # Join & Export
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = "SM_MineBlock_TimberFrame"
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    bpy.ops.export_scene.fbx(
        filepath=OUT_FBX,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )
    print(f"[TIMBER_INSET_OK] {OUT_FBX} dims={tuple(round(x,3) for x in obj.dimensions)} faces={len(obj.data.polygons)}")


if __name__ == "__main__":
    run()

"""G-42: Stylized PBR Snare Drum ("Trampet") generator for Blender 5.3.
Exports SM_Prop_SnareDrum.fbx (~38 cm diameter, 18 cm tall, origin at bottom center)
with glossy crimson shell, chrome hoops/lugs/tension rods, creamy drumhead,
underside snare wires, and two angled wooden drumsticks resting on top.
"""
import math
import os
import bpy
import bmesh
from mathutils import Matrix, Vector

OUT_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch"
os.makedirs(OUT_DIR, exist_ok=True)
OUT_FBX = os.path.join(OUT_DIR, "SM_Prop_SnareDrum.fbx")

# Reset scene
bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color, metallic=0.0, roughness=0.45):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


mat_shell = make_mat("M_Snare_RedShell", (0.68, 0.06, 0.06), metallic=0.72, roughness=0.26)
mat_stripe = make_mat("M_Snare_GoldStripe", (0.85, 0.62, 0.16), metallic=0.88, roughness=0.25)
mat_chrome = make_mat("M_Snare_Chrome", (0.86, 0.88, 0.90), metallic=0.95, roughness=0.18)
mat_head = make_mat("M_Snare_Head", (0.93, 0.89, 0.78), metallic=0.0, roughness=0.62)
mat_head_ring = make_mat("M_Snare_HeadRing", (0.12, 0.12, 0.13), metallic=0.0, roughness=0.75)
mat_wood = make_mat("M_Snare_Drumstick", (0.76, 0.56, 0.34), metallic=0.0, roughness=0.52)
mat_tip = make_mat("M_Snare_StickTip", (0.92, 0.84, 0.68), metallic=0.0, roughness=0.45)

created = []


def add_obj(name, mesh, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    created.append(obj)
    return obj


def make_cylinder(name, radius, height, segs, mat, loc=(0, 0, 0), rot=(0, 0, 0), cap=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=cap,
        cap_tris=False,
        segments=segs,
        radius1=radius,
        radius2=radius,
        depth=height,
    )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return add_obj(name, mesh, mat, loc=loc, rot=rot)


def make_ring_hoop(name, inner_r, outer_r, height, segs, mat, z_center, bevel_w=0.0025):
    bm = bmesh.new()
    half_h = height * 0.5
    profile = [
        (inner_r, -half_h),
        (outer_r, -half_h),
        (outer_r, half_h),
        (inner_r, half_h),
    ]
    rings = []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        verts = [bm.verts.new((r * ca, r * sa, z_center + z)) for (r, z) in profile]
        rings.append(verts)
    for i in range(segs):
        a = rings[i]
        b = rings[(i + 1) % segs]
        for j in range(4):
            jn = (j + 1) % 4
            bm.faces.new((a[j], b[j], b[jn], a[jn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel_w > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_w, segments=2, affect='EDGES', clamp_overlap=True)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return add_obj(name, mesh, mat)


# Dimensions in meters (UE imports 1m = 100cm -> 0.19m radius = 38cm diameter, 0.18m tall)
R = 0.190
H = 0.165
Z_BASE = 0.012  # slight lift from bottom hoop

# 1. Main glossy crimson shell
make_cylinder("Shell", R, H, 40, mat_shell, loc=(0, 0, Z_BASE + H * 0.5), cap=False)
# Decorative gold center stripe
make_cylinder("ShellStripe", R + 0.0025, 0.018, 40, mat_stripe, loc=(0, 0, Z_BASE + H * 0.5), cap=False)
# Small air vent grommet
make_cylinder("AirVent", 0.009, 0.010, 16, mat_stripe, loc=(R + 0.002, 0, Z_BASE + H * 0.58), rot=(0, math.pi * 0.5, 0))

# 2. Top batter drumhead + subtle dark logo ring
make_cylinder("TopHead", R - 0.002, 0.006, 40, mat_head, loc=(0, 0, Z_BASE + H - 0.004))
make_ring_hoop("TopHeadRing", R - 0.052, R - 0.044, 0.002, 36, mat_head_ring, Z_BASE + H + 0.0002, bevel_w=0.0)
# Bottom resonant head
make_cylinder("BottomHead", R - 0.002, 0.005, 40, mat_head, loc=(0, 0, Z_BASE + 0.004))

# 3. Chrome bevelled top and bottom hoops (rims)
make_ring_hoop("TopHoop", R - 0.006, R + 0.0085, 0.024, 40, mat_chrome, Z_BASE + H + 0.006, bevel_w=0.0025)
make_ring_hoop("BottomHoop", R - 0.006, R + 0.0085, 0.020, 40, mat_chrome, Z_BASE - 0.002, bevel_w=0.0025)

# 4. 8 Chrome tension lugs + flange ears + tension rods
num_lugs = 8
for i in range(num_lugs):
    ang = 2.0 * math.pi * i / num_lugs
    ca, sa = math.cos(ang), math.sin(ang)
    # Lug body
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((0.020, 0.026, 0.056, 1.0)))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.004, segments=2, affect='EDGES', clamp_overlap=True)
    lmesh = bpy.data.meshes.new(f"Lug_{i}")
    bm.to_mesh(lmesh)
    bm.free()
    add_obj(f"Lug_{i}", lmesh, mat_chrome, loc=((R + 0.009) * ca, (R + 0.009) * sa, Z_BASE + H * 0.5), rot=(0, 0, ang))

    # Top hoop ear + bottom hoop ear
    for ez in (Z_BASE + H + 0.009, Z_BASE - 0.003):
        make_cylinder(f"Ear_{i}_{ez:.2f}", 0.008, 0.012, 12, mat_chrome,
                      loc=((R + 0.014) * ca, (R + 0.014) * sa, ez))

    # Vertical tension rod
    make_cylinder(f"Rod_{i}", 0.0032, H + 0.022, 10, mat_chrome,
                  loc=((R + 0.014) * ca, (R + 0.014) * sa, Z_BASE + H * 0.5 + 0.003))

# 5. Underside snare strainer wires
for s in range(-3, 4):
    wy = s * 0.011
    make_cylinder(f"SnareWire_{s}", 0.0014, (R - 0.012) * 1.9, 8, mat_chrome,
                  loc=(0, wy, Z_BASE - 0.002), rot=(0, math.pi * 0.5, 0))

# 6. Throw-off lever (side snare switch)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((0.022, 0.032, 0.068, 1.0)))
bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.003, segments=2, affect='EDGES', clamp_overlap=True)
tmesh = bpy.data.meshes.new("ThrowOff")
bm.to_mesh(tmesh)
bm.free()
add_obj("ThrowOff", tmesh, mat_chrome, loc=(-(R + 0.014), 0, Z_BASE + H * 0.52))


# 7. Two angled wooden drumsticks resting on top of the drumhead
def make_drumstick(idx, center_xy, yaw_deg, tilt_z_offset=0.0):
    bm = bmesh.new()
    length = 0.38
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=14,
        radius1=0.0085, radius2=0.0050, depth=length
    )
    smesh = bpy.data.meshes.new(f"Stick_{idx}")
    bm.to_mesh(smesh)
    bm.free()
    yaw = math.radians(yaw_deg)
    z_pos = Z_BASE + H + 0.011 + tilt_z_offset
    stick = add_obj(f"Stick_{idx}", smesh, mat_wood,
                    loc=(center_xy[0], center_xy[1], z_pos),
                    rot=(math.pi * 0.5, 0.0, yaw))
    # Tip sphere
    bm_t = bmesh.new()
    bmesh.ops.create_uvsphere(bm_t, u_segments=12, v_segments=8, radius=0.0075)
    tmesh = bpy.data.meshes.new(f"StickTip_{idx}")
    bm_t.to_mesh(tmesh)
    bm_t.free()
    dx = -math.sin(yaw) * (length * 0.5 + 0.003)
    dy = math.cos(yaw) * (length * 0.5 + 0.003)
    add_obj(f"StickTip_{idx}", tmesh, mat_tip, loc=(center_xy[0] + dx, center_xy[1] + dy, z_pos))
    return stick


make_drumstick(0, (-0.025, 0.015), -26.0, 0.006)
make_drumstick(1, (0.030, -0.010), 22.0, 0.020)

# Join all objects into one clean StaticMesh
bpy.ops.object.select_all(action='DESELECT')
for o in created:
    o.select_set(True)
bpy.context.view_layer.objects.active = created[0]
bpy.ops.object.join()
drum = bpy.context.active_object
drum.name = "SM_Prop_SnareDrum"

# Ensure origin is strictly at bottom center (min Z = 0)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
min_z = min(v.co.z for v in drum.data.vertices)
for v in drum.data.vertices:
    v.co.z -= min_z

# Smart UV unwrap so UE5 lightmaps/textures are clean
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
bpy.ops.object.mode_set(mode='OBJECT')

# Export FBX
bpy.ops.export_scene.fbx(
    filepath=OUT_FBX,
    use_selection=True,
    object_types={'MESH'},
    apply_scale_options='FBX_SCALE_ALL',
    axis_forward='-Y',
    axis_up='Z',
    mesh_smooth_type='FACE',
)
print(f"EXPORTED: {OUT_FBX} verts={len(drum.data.vertices)} tris={sum(len(p.vertices)-2 for p in drum.data.polygons)}")

"""Stylized Miner's Headlamp ("Kafa Isigi") generator for Blender 5.3.
Exports SM_Tool_Headlamp.fbx (origin at head center, lamp housing facing +X forehead)
with dark elastic strap, top strap, weathered iron/brass casing, and glowing warm lens.
"""
import math
import os
import bpy
import bmesh
from mathutils import Matrix

OUT_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch"
os.makedirs(OUT_DIR, exist_ok=True)
OUT_FBX = os.path.join(OUT_DIR, "SM_Tool_Headlamp.fbx")

bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color, metallic=0.0, roughness=0.5, emissive=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emissive > 0.0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emissive
    return mat


mat_strap = make_mat("M_Headlamp_Strap", (0.10, 0.11, 0.12), metallic=0.0, roughness=0.82)
mat_body = make_mat("M_Headlamp_Iron", (0.20, 0.22, 0.24), metallic=0.82, roughness=0.38)
mat_brass = make_mat("M_Headlamp_Brass", (0.78, 0.58, 0.22), metallic=0.90, roughness=0.28)
mat_lens = make_mat("M_Headlamp_Lens", (1.0, 0.93, 0.72), metallic=0.0, roughness=0.12, emissive=4.5)

created = []


def add_obj(name, mesh, mat, loc=(0, 0, 0), rot=(0, 0, 0)):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    created.append(obj)
    return obj


# 1. Elastic forehead strap band (elliptical ring around head: rx=0.112m, ry=0.102m, h=0.028m)
bm = bmesh.new()
segs = 36
rx_in, ry_in = 0.105, 0.096
rx_out, ry_out = 0.114, 0.105
hh = 0.015
rings = []
for i in range(segs):
    a = 2.0 * math.pi * i / segs
    ca, sa = math.cos(a), math.sin(a)
    rings.append([
        bm.verts.new((rx_in * ca, ry_in * sa, -hh)),
        bm.verts.new((rx_out * ca, ry_out * sa, -hh)),
        bm.verts.new((rx_out * ca, ry_out * sa, hh)),
        bm.verts.new((rx_in * ca, ry_in * sa, hh)),
    ])
for i in range(segs):
    a, b = rings[i], rings[(i + 1) % segs]
    for j in range(4):
        jn = (j + 1) % 4
        bm.faces.new((a[j], b[j], b[jn], a[jn]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
mesh_strap = bpy.data.meshes.new("HeadStrap")
bm.to_mesh(mesh_strap)
bm.free()
add_obj("HeadStrap", mesh_strap, mat_strap)

# 2. Forehead mounting bracket plate (+X front)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((0.022, 0.072, 0.044, 1.0)))
bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.004, segments=2, affect='EDGES', clamp_overlap=True)
m_plate = bpy.data.meshes.new("MountPlate")
bm.to_mesh(m_plate)
bm.free()
add_obj("MountPlate", m_plate, mat_body, loc=(0.118, 0.0, 0.0))

# 3. Cylindrical rugged lamp housing pointing +X
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24, radius1=0.028, radius2=0.034, depth=0.046)
m_house = bpy.data.meshes.new("LampHousing")
bm.to_mesh(m_house)
bm.free()
add_obj("LampHousing", m_house, mat_body, loc=(0.145, 0.0, 0.0), rot=(0.0, math.pi * 0.5, 0.0))

# 4. Brass bezel rim around the front lens
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24, radius1=0.036, radius2=0.036, depth=0.012)
m_bezel = bpy.data.meshes.new("BrassBezel")
bm.to_mesh(m_bezel)
bm.free()
add_obj("BrassBezel", m_bezel, mat_brass, loc=(0.168, 0.0, 0.0), rot=(0.0, math.pi * 0.5, 0.0))

# 5. Glowing lens glass
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24, radius1=0.029, radius2=0.029, depth=0.006)
m_lens = bpy.data.meshes.new("LampLens")
bm.to_mesh(m_lens)
bm.free()
add_obj("LampLens", m_lens, mat_lens, loc=(0.173, 0.0, 0.0), rot=(0.0, math.pi * 0.5, 0.0))

# 6. Rear battery pack on back of strap (-X)
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((0.026, 0.068, 0.042, 1.0)))
bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.004, segments=2, affect='EDGES', clamp_overlap=True)
m_bat = bpy.data.meshes.new("BatteryPack")
bm.to_mesh(m_bat)
bm.free()
add_obj("BatteryPack", m_bat, mat_body, loc=(-0.118, 0.0, 0.0))

# Join into one mesh
bpy.ops.object.select_all(action='DESELECT')
for o in created:
    o.select_set(True)
bpy.context.view_layer.objects.active = created[0]
bpy.ops.object.join()
lamp = bpy.context.active_object
lamp.name = "SM_Tool_Headlamp"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.export_scene.fbx(
    filepath=OUT_FBX,
    use_selection=True,
    object_types={'MESH'},
    apply_scale_options='FBX_SCALE_ALL',
    axis_forward='-Y',
    axis_up='Z',
    mesh_smooth_type='FACE',
)
print(f"EXPORTED: {OUT_FBX} verts={len(lamp.data.vertices)} tris={sum(len(p.vertices)-2 for p in lamp.data.polygons)}")

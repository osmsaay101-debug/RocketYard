"""
Rocket Yard - High-Detail Dorm Island Security Kit (v2 — Cellblock Quality!)
Matches the final Cellblock's architectural detail & 1024px PBR materials:
  1. SM_GuardCheckpointBuilding (6.8m x 7.6m x 4.2m: concrete peeling-plaster guard building at Main Island
                                 end of bridge, containing full Hurda-Pop X-Ray Detector arch, inspection table,
                                 enclosed guard booth w/ barred observation window, desk, CRT monitor, corrugated roof,
                                 pipes, electrical box, signage & cage lamps!)
  2. SM_BridgeCageSection       (6.2m x 5.6m x 3.2m: riveted I-beam girders, diagonal X-truss bracing,
                                 diamond wire mesh panels, trapezoidal overhead steel arch trusses,
                                 corrugated roof shelter strips, conduit pipes & hanging cage lamp!)
  3. SM_PrisonFenceSection      (4.0m x 3.25m: beveled concrete Jersey-barrier base, flanged H-beam posts w/ baseplates,
                                 angled steel frame, diamond crisscross wire mesh, Y-outriggers & 3D helical razor-wire coils!)
  4. SM_PrisonFenceHole         (4.0m x 3.25m: same heavy prison fence with jagged peeled-out diamond mesh tear!)
  5. SM_SeaBuoy                 (floating yellow/red steel strait buoy)
"""

import os
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\DormIsland")
os.makedirs(OUT_DIR, exist_ok=True)


def hex_to_linear(h):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def s2l(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (s2l(r), s2l(g), s2l(b), 1.0)


MAT_SPECS = {
    "M_Dorm_Concrete":        ("#7E7B74", 0.02, 0.86, 0.0),
    "M_Dorm_ConcretePeeling": ("#76726A", 0.02, 0.88, 0.0),
    "M_Dorm_ConcreteDark":    ("#5E5C56", 0.02, 0.88, 0.0),
    "M_Dorm_RustyIron":       ("#5A463B", 0.72, 0.68, 0.0),
    "M_Dorm_DirtySteel":      ("#6F7679", 0.65, 0.58, 0.0),
    "M_Dorm_RoofTeal":        ("#3E9B95", 0.45, 0.62, 0.0),
    "M_Dorm_CorrugatedOrg":   ("#D96B27", 0.40, 0.65, 0.0),
    "M_Dorm_BarrelYellow":    ("#E2B82E", 0.38, 0.60, 0.0),
    "M_Dorm_StopRed":         ("#C83228", 0.35, 0.62, 0.0),
    "M_Dorm_CobaltBlue":      ("#2D5DA1", 0.40, 0.62, 0.0),
    "M_Dorm_WoodWorn":        ("#7A583A", 0.00, 0.84, 0.0),
    "M_Dorm_Mirror":          ("#9FB0B5", 0.88, 0.16, 0.0),
    "M_Dorm_LampGlow":        ("#FFBA66", 0.00, 0.35, 1.4),
    "M_Dorm_Embers":          ("#FF5A1F", 0.00, 0.70, 2.2),
}


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_mat(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    hex_col, metallic, roughness, emission = MAT_SPECS[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    col = hex_to_linear(hex_col)
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


class MeshBuilder:
    def __init__(self, name, uv_cube_size=2.4):
        self.name = name
        self.uv_cube_size = uv_cube_size
        self.bm = bmesh.new()
        self.mat_names = []
        self.mat_index = {}

    def _mat_idx(self, mat_name):
        if mat_name not in self.mat_index:
            self.mat_index[mat_name] = len(self.mat_names)
            self.mat_names.append(mat_name)
        return self.mat_index[mat_name]

    def _assign_mat(self, faces, mat_name, smooth=False):
        idx = self._mat_idx(mat_name)
        for f in faces:
            if f.is_valid:
                f.material_index = idx
                f.smooth = smooth

    def add_box(self, center, size, mat_name, rot=(0.0, 0.0, 0.0), bevel=0.0):
        sx, sy, sz = size
        ret = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = ret["verts"]
        mat_scale = Matrix.Diagonal((sx, sy, sz, 1.0))
        mat_rot = Euler(rot, "XYZ").to_matrix().to_4x4()
        mat_trans = Matrix.Translation(Vector(center))
        bmesh.ops.transform(self.bm, matrix=mat_trans @ mat_rot @ mat_scale, verts=verts)
        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        if bevel > 0.0:
            edges = list({e for f in faces for e in f.edges})
            res = bmesh.ops.bevel(
                self.bm, geom=edges, offset=bevel, segments=1,
                affect="EDGES", clamp_overlap=True
            )
            faces = [f for f in (set(faces) | set(res.get("faces", []))) if f.is_valid]
            verts = [v for v in (set(verts) | set(res.get("verts", []))) if v.is_valid]
        self._assign_mat(faces, mat_name)
        return verts

    def add_cylinder(self, center, radius, depth, mat_name, segments=10, rot=(0.0, 0.0, 0.0),
                     radius2=None, cap_ends=True, smooth=True):
        r2 = radius if radius2 is None else radius2
        ret = bmesh.ops.create_cone(
            self.bm, cap_ends=cap_ends, cap_tris=False, segments=segments,
            radius1=radius, radius2=r2, depth=depth
        )
        verts = ret["verts"]
        mat_rot = Euler(rot, "XYZ").to_matrix().to_4x4()
        mat_trans = Matrix.Translation(Vector(center))
        bmesh.ops.transform(self.bm, matrix=mat_trans @ mat_rot, verts=verts)
        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        self._assign_mat(faces, mat_name, smooth=smooth)
        return verts

    def add_tube(self, p0, p1, radius, mat_name, segments=6):
        v0, v1 = Vector(p0), Vector(p1)
        diff = v1 - v0
        length = diff.length
        if length < 1e-4:
            return
        mid = (v0 + v1) * 0.5
        quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
        ret = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=radius, radius2=radius, depth=length + radius * 0.25
        )
        verts = ret["verts"]
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation(mid) @ quat.to_matrix().to_4x4(), verts=verts)
        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        self._assign_mat(faces, mat_name, smooth=True)

    def add_corrugated_panel(self, center, length_x, width_y, thickness, ridges, mat_name, rot=(0.0, 0.0, 0.0)):
        self.add_box(center, (length_x, width_y, thickness), mat_name, rot=rot)
        mat_rot = Euler(rot, "XYZ").to_matrix()
        step = width_y / max(ridges, 1)
        for i in range(ridges):
            ly = -width_y * 0.5 + (i + 0.5) * step
            world_pos = Vector(center) + mat_rot @ Vector((0.0, ly, thickness * 0.65))
            self.add_box(world_pos, (length_x * 0.99, step * 0.42, thickness * 0.75), mat_name, rot=rot)

    def add_razor_coil(self, x0, x1, y_center, z_center, radius=0.22, turns=10, mat_name="M_Dorm_DirtySteel"):
        """3D helical concertina razor wire coil along X."""
        steps = turns * 6
        pts = []
        for i in range(steps + 1):
            t = i / steps
            ang = t * turns * math.pi * 2.0
            px = x0 + (x1 - x0) * t
            py = y_center + math.cos(ang) * radius
            pz = z_center + math.sin(ang) * radius
            pts.append((px, py, pz))
        for i in range(len(pts) - 1):
            self.add_tube(pts[i], pts[i + 1], 0.011, mat_name, segments=5)

    def finalize_and_export(self, filepath):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        for mname in self.mat_names:
            obj.data.materials.append(get_or_create_mat(mname))

        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.cube_project(cube_size=self.uv_cube_size)
        bpy.ops.object.mode_set(mode="OBJECT")

        tri_count = sum(len(p.vertices) - 2 for p in mesh.polygons)
        print(f"[EXPORT] {self.name}: {tri_count} tris, {len(self.mat_names)} mats -> {filepath}")

        bpy.ops.export_scene.fbx(
            filepath=filepath,
            use_selection=True,
            apply_scale_options="FBX_SCALE_UNITS",
            axis_forward="X",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_mesh_modifiers=True,
            add_leaf_bones=False,
            bake_anim=False,
        )
        return tri_count


# ---------------------------------------------------------------------------
# 1. SM_GuardCheckpointBuilding (Concrete Guard Building w/ X-Ray Detector INSIDE!)
# ---------------------------------------------------------------------------
def build_guard_checkpoint():
    reset_scene()
    mb = MeshBuilder("SM_GuardCheckpointBuilding", uv_cube_size=4.5)

    # Footprint: X = -3.4 .. +3.4 (6.8m long along bridge axis), Y = -3.0 .. +4.4 (7.4m wide)
    # Bridge centerline is Y = 0.0!
    #   - Screening Tunnel / X-Ray Hall: Y = -2.8 .. +1.2 (4.0m wide, centered near bridge Y=0)
    #     * Entry archway on -X (Main Island side): Y = -1.6 .. +0.8 (2.4m wide x 2.65m tall)
    #     * Exit archway on +X (Bridge side):       Y = -2.4 .. +1.0 (3.4m wide x 2.75m tall -> joins bridge cage!)
    #   - Enclosed Guard Booth:          Y = +1.2 .. +4.4 (3.2m x 6.4m) with barred observation window facing X-Ray!
    X_MIN, X_MAX = -3.4, 3.4
    Y_MIN, Y_MAX = -3.0, 4.4
    WALL_H = 3.45
    WT = 0.24

    # 1) Deep Concrete Foundation Slab (top Z=0.0, skirt down to -1.2m so zero floating on shore slope!)
    mb.add_box((0.0, 0.70, -0.60), (7.2, 7.8, 1.20), "M_Dorm_ConcreteDark", bevel=0.05)
    # Interior concrete walkway & threshold ramps
    mb.add_box((-3.85, -0.4, -0.14), (1.1, 3.2, 0.24), "M_Dorm_ConcreteDark", rot=(0.0, -0.22, 0.0), bevel=0.02)

    # 2) Outer Side Walls: -Y (screening outer wall) & +Y (guard booth outer wall)
    # -Y wall (Y = -2.88) with high barred window
    mb.add_box((0.0, Y_MIN + WT * 0.5, 1.15), (6.8, WT, 2.30), "M_Dorm_ConcretePeeling")
    mb.add_box((0.0, Y_MIN + WT * 0.5, 3.22), (6.8, WT, 0.46), "M_Dorm_Concrete")
    mb.add_box((-2.1, Y_MIN + WT * 0.5, 2.65), (2.6, WT, 0.70), "M_Dorm_Concrete")
    mb.add_box((2.1, Y_MIN + WT * 0.5, 2.65), (2.6, WT, 0.70), "M_Dorm_ConcretePeeling")
    # High window bars on -Y wall
    mb.add_box((0.0, Y_MIN + 0.08, 2.28), (1.72, 0.34, 0.09), "M_Dorm_ConcreteDark", bevel=0.015)
    for i in range(6):
        mb.add_cylinder((-0.65 + i * 0.26, Y_MIN + WT * 0.5, 2.65), 0.022, 0.70, "M_Dorm_RustyIron", segments=8)

    # +Y outer guard booth wall (Y = +4.28) with guard side window & electrical panel
    mb.add_box((0.0, Y_MAX - WT * 0.5, 0.65), (6.8, WT, 1.30), "M_Dorm_Concrete")
    mb.add_box((0.0, Y_MAX - WT * 0.5, 3.00), (6.8, WT, 0.90), "M_Dorm_ConcretePeeling")
    mb.add_box((-2.2, Y_MAX - WT * 0.5, 1.92), (2.4, WT, 1.25), "M_Dorm_Concrete")
    mb.add_box((2.2, Y_MAX - WT * 0.5, 1.92), (2.4, WT, 1.25), "M_Dorm_Concrete")
    # Barred guard booth exterior window
    mb.add_box((0.0, Y_MAX - 0.08, 1.28), (2.15, 0.36, 0.10), "M_Dorm_ConcreteDark", bevel=0.015)
    for i in range(7):
        mb.add_cylinder((-0.84 + i * 0.28, Y_MAX - WT * 0.5, 1.92), 0.022, 1.25, "M_Dorm_RustyIron", segments=8)
    # Exterior fuse box + conduit pipes on +Y wall
    mb.add_box((-2.1, Y_MAX + 0.14, 1.45), (0.65, 0.26, 0.82), "M_Dorm_DirtySteel", bevel=0.02)
    mb.add_box((-2.1, Y_MAX + 0.28, 1.56), (0.40, 0.04, 0.16), "M_Dorm_BarrelYellow")
    mb.add_cylinder((-2.6, Y_MAX + 0.12, 1.85), 0.055, 3.4, "M_Dorm_RustyIron", segments=8)

    # 3) Front Wall (-X = -3.4, Main Island Entry Face) with Steel Archway, Canopy & "X-RAY / CHECKPOINT" Sign
    fx = X_MIN + WT * 0.5
    # Left of entry (-3.0 .. -1.6) & Right of entry (+0.8 .. +4.4)
    mb.add_box((fx, -2.30, WALL_H * 0.5), (WT, 1.40, WALL_H), "M_Dorm_ConcretePeeling")
    mb.add_box((fx, 2.60, WALL_H * 0.5), (WT, 3.60, WALL_H), "M_Dorm_Concrete")
    mb.add_box((fx, -0.40, 3.05), (WT, 2.40, 0.80), "M_Dorm_Concrete")
    # Heavy steel entry doorway frame
    mb.add_box((fx - 0.04, -1.64, 1.325), (0.34, 0.16, 2.65), "M_Dorm_RustyIron", bevel=0.02)
    mb.add_box((fx - 0.04, 0.84, 1.325), (0.34, 0.16, 2.65), "M_Dorm_RustyIron", bevel=0.02)
    mb.add_box((fx - 0.04, -0.40, 2.68), (0.36, 2.68, 0.18), "M_Dorm_RustyIron", bevel=0.02)
    # Corrugated Orange Entry Canopy projecting -1.4m toward Main Island
    mb.add_corrugated_panel((X_MIN - 0.72, -0.40, 2.86), 1.55, 3.30, 0.06, 9, "M_Dorm_CorrugatedOrg", rot=(0.0, -0.18, 0.0))
    for sy in (-1.85, 1.05):
        mb.add_box((X_MIN - 0.62, sy, 2.38), (1.28, 0.08, 0.08), "M_Dorm_RustyIron", rot=(0.0, 0.56, 0.0))
    # Crooked Hurda-Pop "CHECKPOINT" sign above canopy
    mb.add_box((X_MIN - 0.12, 0.60, 3.65), (0.10, 4.20, 0.72), "M_Dorm_StopRed", rot=(-0.025, 0.0, 0.0), bevel=0.02)
    mb.add_box((X_MIN - 0.18, 0.60, 3.65), (0.06, 3.85, 0.50), "M_Dorm_BarrelYellow", rot=(-0.025, 0.0, 0.0))
    for ix in range(7):
        mb.add_box((X_MIN - 0.22, -0.90 + ix * 0.50, 3.65), (0.04, 0.22, 0.28), "M_Dorm_RustyIron", rot=(-0.025, 0.0, 0.0))
    # Front security porch lamp
    mb.add_box((X_MIN - 0.14, 1.35, 2.38), (0.20, 0.20, 0.24), "M_Dorm_RustyIron", bevel=0.02)
    mb.add_cylinder((X_MIN - 0.22, 1.35, 2.36), 0.075, 0.18, "M_Dorm_LampGlow", segments=8)

    # 4) Back Wall (+X = +3.4, Bridge Connection Face) with Wide Open Bridge Portal
    bx = X_MAX - WT * 0.5
    mb.add_box((bx, -2.65, WALL_H * 0.5), (WT, 0.70, WALL_H), "M_Dorm_Concrete")
    mb.add_box((bx, 2.75, WALL_H * 0.5), (WT, 3.30, WALL_H), "M_Dorm_ConcretePeeling")
    mb.add_box((bx, -0.60, 3.12), (WT, 3.40, 0.66), "M_Dorm_Concrete")
    mb.add_box((bx + 0.04, -2.32, 1.40), (0.34, 0.16, 2.80), "M_Dorm_DirtySteel", bevel=0.02)
    mb.add_box((bx + 0.04, 1.12, 1.40), (0.34, 0.16, 2.80), "M_Dorm_DirtySteel", bevel=0.02)
    mb.add_box((bx + 0.04, -0.60, 2.82), (0.36, 3.64, 0.18), "M_Dorm_DirtySteel", bevel=0.02)

    # 5) Interior Partition Wall separating Screening Hall & Guard Booth (Y = +1.2)
    #    - Concrete waist wall (Z = 0..1.15) + Wide Barred Observation Window looking at X-Ray + Guard Door at X=-2.2!
    py = 1.20
    mb.add_box((0.65, py, 0.58), (5.20, 0.20, 1.16), "M_Dorm_ConcretePeeling")
    mb.add_box((0.0, py, 2.98), (6.50, 0.20, 0.94), "M_Dorm_Concrete")
    mb.add_box((2.75, py, 1.85), (1.00, 0.20, 1.40), "M_Dorm_Concrete")
    mb.add_box((-2.95, py, 1.85), (0.70, 0.20, 1.40), "M_Dorm_Concrete")
    # Observation window counter ledge & bars (X = -1.2 .. +2.2, Z = 1.16 .. 2.50)
    mb.add_box((0.50, py, 1.18), (3.45, 0.42, 0.08), "M_Dorm_WoodWorn", bevel=0.015)
    for i in range(9):
        mb.add_cylinder((-1.0 + i * 0.375, py, 1.84), 0.020, 1.32, "M_Dorm_RustyIron", segments=8)
    # Guard Booth Interior Desk + Chunky CRT Security Monitor + Alarm Console!
    mb.add_box((0.50, 1.75, 0.42), (2.40, 0.72, 0.84), "M_Dorm_WoodWorn", bevel=0.02)
    # CRT Monitor facing guard inside booth
    mb.add_box((0.20, 1.70, 1.06), (0.48, 0.46, 0.42), "M_Dorm_DirtySteel", bevel=0.02)
    mb.add_box((0.20, 1.94, 1.07), (0.36, 0.03, 0.28), "M_Dorm_RoofTeal")  # Glowing green/teal X-ray screen
    # Red emergency alarm button box on desk
    mb.add_box((1.05, 1.65, 0.92), (0.34, 0.28, 0.16), "M_Dorm_RustyIron", bevel=0.01)
    mb.add_cylinder((1.05, 1.65, 1.02), 0.06, 0.06, "M_Dorm_StopRed", segments=10)

    # 6) HIGH-DETAIL HURDA-POP X-RAY DETECTOR ARCH INSIDE THE SCREENING HALL (X = 0.35, Y = -0.55)
    #    - Walk-through passage Y = -1.55 .. +0.45 (2.0m wide x 2.40m tall!)
    #    - Flanking conveyor/tray inspection bench on -Y side (Y = -2.65 .. -1.65)
    dx_pos = 0.35
    dy_cen = -0.55
    for sy in (dy_cen - 1.05, dy_cen + 1.05):
        mb.add_box((dx_pos, sy, 1.24), (0.76, 0.26, 2.48), "M_Dorm_DirtySteel", bevel=0.025)
        mb.add_box((dx_pos - 0.39, sy, 1.24), (0.04, 0.18, 2.05), "M_Dorm_BarrelYellow")
        mb.add_box((dx_pos + 0.39, sy, 1.24), (0.04, 0.18, 2.05), "M_Dorm_BarrelYellow")
        mb.add_box((dx_pos, sy + (0.14 if sy < dy_cen else -0.14), 1.24), (0.46, 0.04, 1.95), "M_Dorm_RustyIron")
    # Overhead X-Ray electronic housing + status lights + power cable to ceiling
    mb.add_box((dx_pos, dy_cen, 2.66), (0.88, 2.55, 0.44), "M_Dorm_DirtySteel", bevel=0.03)
    mb.add_box((dx_pos - 0.45, dy_cen, 2.66), (0.04, 2.00, 0.24), "M_Dorm_StopRed")
    mb.add_box((dx_pos + 0.45, dy_cen, 2.66), (0.04, 2.00, 0.24), "M_Dorm_StopRed")
    mb.add_cylinder((dx_pos, dy_cen - 0.72, 2.96), 0.11, 0.18, "M_Dorm_Embers", segments=10)
    mb.add_cylinder((dx_pos, dy_cen + 0.72, 2.96), 0.11, 0.18, "M_Dorm_RoofTeal", segments=10)
    mb.add_cylinder((dx_pos, dy_cen, 3.16), 0.04, 0.55, "M_Dorm_RustyIron", segments=8)  # Power conduit to roof
    # Side steel contraband inspection table / tray bench (seals the -Y gap beside X-Ray!)
    mb.add_box((dx_pos, -2.25, 0.44), (1.85, 0.92, 0.88), "M_Dorm_DirtySteel", bevel=0.02)
    mb.add_box((dx_pos, -2.25, 0.90), (1.72, 0.80, 0.06), "M_Dorm_RustyIron")

    # 7) Exterior Concrete Corner Buttresses + Overhead Pipes + Hanging Cage Lamps
    for cx in (X_MIN - 0.10, X_MAX + 0.10):
        for cy in (Y_MIN - 0.10, Y_MAX + 0.10):
            mb.add_box((cx, cy, 1.72), (0.42, 0.42, 3.44), "M_Dorm_ConcreteDark", bevel=0.03)
            mb.add_box((cx, cy, 2.95), (0.48, 0.48, 0.10), "M_Dorm_RustyIron")
    # Hanging cage lamps inside screening hall & guard booth
    for lx, ly in ((-1.4, -0.55), (1.9, -0.55), (0.3, 2.65)):
        mb.add_cylinder((lx, ly, 3.22), 0.024, 0.40, "M_Dorm_RustyIron", segments=6)
        mb.add_cylinder((lx, ly, 2.98), 0.22, 0.10, "M_Dorm_DirtySteel", segments=10, radius2=0.10)
        mb.add_cylinder((lx, ly, 2.88), 0.09, 0.14, "M_Dorm_LampGlow", segments=8)

    # 8) Sloped Corrugated Scrap Metal Roof (Rocket Teal + Dirty Steel + Orange patch) + Roof Vent
    mb.add_corrugated_panel((0.0, 0.70, 3.68), 7.50, 8.20, 0.08, 16, "M_Dorm_RoofTeal", rot=(0.08, 0.0, 0.0))
    mb.add_corrugated_panel((-1.2, 2.10, 3.84), 3.40, 3.20, 0.05, 7, "M_Dorm_DirtySteel", rot=(0.08, 0.0, 0.0))
    mb.add_box((0.0, Y_MIN - 0.42, 3.36), (7.6, 0.14, 0.12), "M_Dorm_RustyIron")  # Rain gutter
    mb.add_cylinder((1.8, 2.8, 4.18), 0.20, 0.75, "M_Dorm_DirtySteel", segments=10)
    mb.add_cylinder((1.8, 2.8, 4.60), 0.32, 0.14, "M_Dorm_RustyIron", segments=10, radius2=0.12)

    return mb.finalize_and_export(os.path.join(OUT_DIR, "SM_GuardCheckpointBuilding.fbx"))


# ---------------------------------------------------------------------------
# 2. SM_BridgeCageSection (High-Detail Industrial Truss + Diamond Mesh + Canopy Bridge!)
# ---------------------------------------------------------------------------
def build_bridge_cage():
    reset_scene()
    mb = MeshBuilder("SM_BridgeCageSection", uv_cube_size=2.2)

    # 6.2m long (-3.1..+3.1), 5.6m wide (-2.75..+2.75), 3.15m tall trapezoidal industrial prison truss!
    L = 6.2
    HW = 2.74
    H_SIDE = 2.45
    H_TOP = 3.10
    HW_TOP = 2.05

    for side in (-1, 1):
        sy = side * HW
        # Heavy riveted steel I-beam bottom girder (top flange, web, bottom flange)
        mb.add_box((0.0, sy, 0.06), (L, 0.24, 0.08), "M_Dorm_DirtySteel", bevel=0.01)
        mb.add_box((0.0, sy, 0.24), (L, 0.10, 0.28), "M_Dorm_RustyIron")
        mb.add_box((0.0, sy, 0.40), (L, 0.24, 0.08), "M_Dorm_DirtySteel", bevel=0.01)
        # Top longitudinal steel chord beam & mid rail
        mb.add_box((0.0, sy, H_SIDE), (L, 0.18, 0.16), "M_Dorm_DirtySteel", bevel=0.015)
        mb.add_box((0.0, sy, 1.42), (L, 0.10, 0.10), "M_Dorm_RustyIron")

        # 3 heavy flanged vertical H-columns per 6.2m span (at -3.05, 0.0, +3.05) + gusset plates
        for px in (-3.05, 0.0, 3.05):
            mb.add_box((px, sy, H_SIDE * 0.5), (0.18, 0.18, H_SIDE), "M_Dorm_DirtySteel", bevel=0.015)
            mb.add_box((px, sy, 0.52), (0.34, 0.22, 0.24), "M_Dorm_RustyIron")  # Base gusset
            mb.add_box((px, sy, H_SIDE - 0.14), (0.34, 0.22, 0.22), "M_Dorm_RustyIron")  # Top gusset

        # Diagonal X-truss structural bracing in both 3.1m bays
        for x0, x1 in ((-3.05, 0.0), (0.0, 3.05)):
            mb.add_tube((x0, sy, 0.42), (x1, sy, H_SIDE - 0.06), 0.042, "M_Dorm_RustyIron", segments=8)
            mb.add_tube((x0, sy, H_SIDE - 0.06), (x1, sy, 0.42), 0.042, "M_Dorm_RustyIron", segments=8)

        # Crisp diamond crisscross prison wire mesh along the full side wall!
        step = 0.44
        n_diag = int(L / step)
        for i in range(n_diag):
            x_a = -L * 0.5 + i * step
            x_b = min(L * 0.5, x_a + 1.05)
            # Forward & backward diagonals (lower & upper half)
            mb.add_tube((x_a, sy, 0.44), (x_b, sy, 1.42), 0.014, "M_Dorm_DirtySteel", segments=5)
            mb.add_tube((x_b, sy, 0.44), (x_a, sy, 1.42), 0.014, "M_Dorm_DirtySteel", segments=5)
            mb.add_tube((x_a, sy, 1.42), (x_b, sy, H_SIDE - 0.06), 0.014, "M_Dorm_DirtySteel", segments=5)
            mb.add_tube((x_b, sy, 1.42), (x_a, sy, H_SIDE - 0.06), 0.014, "M_Dorm_DirtySteel", segments=5)

    # Overhead trapezoidal arched steel truss portal frames (at -3.05, 0.0, +3.05)
    for px in (-3.05, 0.0, 3.05):
        mb.add_tube((px, -HW, H_SIDE), (px, -HW_TOP, H_TOP), 0.075, "M_Dorm_DirtySteel", segments=8)
        mb.add_tube((px, HW, H_SIDE), (px, HW_TOP, H_TOP), 0.075, "M_Dorm_DirtySteel", segments=8)
        mb.add_box((px, 0.0, H_TOP), (0.16, HW_TOP * 2.0 + 0.14, 0.16), "M_Dorm_DirtySteel", bevel=0.015)

    # Overhead longitudinal cage purlins + corrugated scrap-metal rain shelter strip down the middle!
    for py in (-HW_TOP, -1.0, 1.0, HW_TOP):
        mb.add_cylinder((0.0, py, H_TOP + 0.04), 0.032, L, "M_Dorm_RustyIron", segments=6, rot=(0.0, math.pi * 0.5, 0.0))
    # Overhead diagonal wire braces (prevents jumping/escaping out the top!)
    for x0, x1 in ((-3.05, 0.0), (0.0, 3.05)):
        mb.add_tube((x0, -HW_TOP, H_TOP + 0.04), (x1, HW_TOP, H_TOP + 0.04), 0.020, "M_Dorm_RustyIron", segments=6)
        mb.add_tube((x0, HW_TOP, H_TOP + 0.04), (x1, -HW_TOP, H_TOP + 0.04), 0.020, "M_Dorm_RustyIron", segments=6)
    # Corrugated scrap metal weather strip along center top of bridge
    mb.add_corrugated_panel((0.0, 0.0, H_TOP + 0.12), L * 0.96, 2.20, 0.045, 7, "M_Dorm_RoofTeal")
    # Industrial conduit pipe + central hanging cage lamp per span
    mb.add_cylinder((0.0, 1.45, H_TOP - 0.12), 0.038, L, "M_Dorm_RustyIron", segments=6, rot=(0.0, math.pi * 0.5, 0.0))
    mb.add_cylinder((0.0, 0.0, H_TOP - 0.20), 0.024, 0.28, "M_Dorm_RustyIron", segments=6)
    mb.add_cylinder((0.0, 0.0, H_TOP - 0.36), 0.20, 0.09, "M_Dorm_DirtySteel", segments=10, radius2=0.09)
    mb.add_cylinder((0.0, 0.0, H_TOP - 0.44), 0.08, 0.12, "M_Dorm_LampGlow", segments=8)

    return mb.finalize_and_export(os.path.join(OUT_DIR, "SM_BridgeCageSection.fbx"))


# ---------------------------------------------------------------------------
# 3. SM_PrisonFenceSection (High-Detail Concrete Barrier + H-Posts + Diamond Mesh + 3D Razor Wire Coils!)
# ---------------------------------------------------------------------------
def build_fence_section():
    reset_scene()
    mb = MeshBuilder("SM_PrisonFenceSection", uv_cube_size=2.4)

    # 1) Beveled Concrete Jersey-Barrier Base (Z = -0.75 .. +0.52m, peeling concrete!)
    mb.add_box((0.0, 0.0, -0.35), (4.04, 0.52, 0.85), "M_Dorm_ConcreteDark", bevel=0.03)
    mb.add_box((0.0, 0.0, 0.28), (4.02, 0.38, 0.48), "M_Dorm_ConcretePeeling", bevel=0.05)

    # 2) Heavy Flanged H-Beam Steel Fence Posts + Bolted Baseplates + Y-Outriggers
    for sx in (-1.94, 0.0, 1.94):
        is_end = (sx != 0.0)
        pw = 0.13 if is_end else 0.09
        mb.add_box((sx, 0.0, 0.54), (pw + 0.14, 0.26, 0.05), "M_Dorm_RustyIron")  # Bolted baseplate
        mb.add_box((sx, 0.0, 1.72), (pw, 0.12, 2.36), "M_Dorm_DirtySteel", bevel=0.012)
        # Y-shaped barbed-wire outrigger arms at top (Z = 2.86 -> 3.28)
        mb.add_tube((sx, 0.0, 2.84), (sx, 0.36, 3.26), 0.032, "M_Dorm_RustyIron", segments=6)
        mb.add_tube((sx, 0.0, 2.84), (sx, -0.32, 3.24), 0.032, "M_Dorm_RustyIron", segments=6)

    # 3) Horizontal Steel Tension Rails + Riveted Angle-Iron Frame
    for rz in (0.62, 1.72, 2.84):
        mb.add_box((0.0, 0.0, rz), (4.0, 0.075, 0.065), "M_Dorm_RustyIron")

    # 4) Dense Crisscross Diamond Prison Wire Mesh (both halves: -1.90..0.0 and 0.0..+1.90)
    for x_start, x_end in ((-1.90, -0.04), (0.04, 1.90)):
        span = x_end - x_start
        n_cells = 6
        step = span / n_cells
        for i in range(n_cells):
            xa = x_start + i * step
            xb = xa + step
            # Lower band (0.64..1.72) & Upper band (1.72..2.82) X-mesh
            mb.add_tube((xa, 0.0, 0.64), (xb, 0.0, 1.72), 0.013, "M_Dorm_DirtySteel", segments=5)
            mb.add_tube((xb, 0.0, 0.64), (xa, 0.0, 1.72), 0.013, "M_Dorm_DirtySteel", segments=5)
            mb.add_tube((xa, 0.0, 1.72), (xb, 0.0, 2.82), 0.013, "M_Dorm_DirtySteel", segments=5)
            mb.add_tube((xb, 0.0, 1.72), (xa, 0.0, 2.82), 0.013, "M_Dorm_DirtySteel", segments=5)

    # 5) 3D Helical Concertina Razor-Wire Coil along the top Y-outriggers!
    mb.add_razor_coil(-1.98, 1.98, 0.02, 3.12, radius=0.24, turns=9, mat_name="M_Dorm_DirtySteel")
    # Tension wire strands along outer tips
    mb.add_cylinder((0.0, 0.36, 3.26), 0.014, 4.0, "M_Dorm_RustyIron", segments=6, rot=(0.0, math.pi * 0.5, 0.0))
    mb.add_cylinder((0.0, -0.32, 3.24), 0.014, 4.0, "M_Dorm_RustyIron", segments=6, rot=(0.0, math.pi * 0.5, 0.0))

    return mb.finalize_and_export(os.path.join(OUT_DIR, "SM_PrisonFenceSection.fbx"))


# ---------------------------------------------------------------------------
# 4. SM_PrisonFenceHole (High-Detail Fence w/ Torn & Peeled-Out Diamond Mesh Sneak Hole!)
# ---------------------------------------------------------------------------
def build_fence_hole():
    reset_scene()
    mb = MeshBuilder("SM_PrisonFenceHole", uv_cube_size=2.4)

    # Split/crumbled concrete Jersey barrier leaving center [-0.85..+0.85] low & walkable!
    mb.add_box((-1.45, 0.0, -0.35), (1.15, 0.52, 0.85), "M_Dorm_ConcreteDark", bevel=0.03)
    mb.add_box((-1.45, 0.0, 0.28), (1.12, 0.38, 0.48), "M_Dorm_ConcretePeeling", bevel=0.05)
    mb.add_box((1.45, 0.0, -0.35), (1.15, 0.52, 0.85), "M_Dorm_ConcreteDark", bevel=0.03)
    mb.add_box((1.45, 0.0, 0.28), (1.12, 0.38, 0.48), "M_Dorm_ConcretePeeling", bevel=0.05)
    # Low cracked concrete sill underfoot in the breach
    mb.add_box((0.0, 0.0, -0.38), (1.80, 0.48, 0.72), "M_Dorm_ConcreteDark")

    # End H-Beam Posts + Y-Outriggers + Intact Top Beam & 3D Razor-Wire Coil!
    for sx in (-1.94, 1.94):
        mb.add_box((sx, 0.0, 0.54), (0.27, 0.26, 0.05), "M_Dorm_RustyIron")
        mb.add_box((sx, 0.0, 1.72), (0.13, 0.12, 2.36), "M_Dorm_DirtySteel", bevel=0.012)
        mb.add_tube((sx, 0.0, 2.84), (sx, 0.36, 3.26), 0.032, "M_Dorm_RustyIron", segments=6)
        mb.add_tube((sx, 0.0, 2.84), (sx, -0.32, 3.24), 0.032, "M_Dorm_RustyIron", segments=6)
    mb.add_box((0.0, 0.0, 2.84), (4.0, 0.075, 0.065), "M_Dorm_RustyIron")
    mb.add_razor_coil(-1.98, 1.98, 0.02, 3.12, radius=0.24, turns=9, mat_name="M_Dorm_DirtySteel")

    # Intact diamond mesh on left [-1.90..-0.92] & right [+0.92..+1.90]
    for x_start, x_end in ((-1.90, -0.92), (0.92, 1.90)):
        step = (x_end - x_start) / 3.0
        for i in range(3):
            xa, xb = x_start + i * step, x_start + (i + 1) * step
            mb.add_tube((xa, 0.0, 0.54), (xb, 0.0, 1.72), 0.013, "M_Dorm_DirtySteel", segments=5)
            mb.add_tube((xb, 0.0, 0.54), (xa, 0.0, 1.72), 0.013, "M_Dorm_DirtySteel", segments=5)
            mb.add_tube((xa, 0.0, 1.72), (xb, 0.0, 2.82), 0.013, "M_Dorm_DirtySteel", segments=5)
            mb.add_tube((xb, 0.0, 1.72), (xa, 0.0, 2.82), 0.013, "M_Dorm_DirtySteel", segments=5)
        mb.add_box(((x_start + x_end) * 0.5, 0.0, 1.72), (x_end - x_start, 0.06, 0.055), "M_Dorm_RustyIron")

    # Upper intact mesh strip ABOVE the 2.08m tall sneak hole (Z = 2.12 .. 2.82)
    for i in range(6):
        xa = -0.92 + i * (1.84 / 6.0)
        xb = xa + (1.84 / 6.0)
        mb.add_tube((xa, 0.0, 2.12), (xb, 0.0, 2.82), 0.013, "M_Dorm_DirtySteel", segments=5)
        mb.add_tube((xb, 0.0, 2.12), (xa, 0.0, 2.82), 0.013, "M_Dorm_DirtySteel", segments=5)
    mb.add_cylinder((0.0, 0.0, 2.12), 0.018, 1.90, "M_Dorm_RustyIron", segments=6, rot=(0.0, math.pi * 0.5, 0.0))

    # Jagged peeled-back curled wire flaps bending outward (+Y) on both sides of the breach!
    for side in (-1, 1):
        bx = side * 0.90
        p_bot = (bx + side * 0.24, 0.56, 0.45)
        p_mid = (bx + side * 0.34, 0.72, 1.15)
        p_top = (bx + side * 0.22, 0.52, 1.92)
        mb.add_tube((bx, 0.0, 0.35), p_bot, 0.018, "M_Dorm_RustyIron")
        mb.add_tube((bx, 0.0, 1.05), p_mid, 0.018, "M_Dorm_RustyIron")
        mb.add_tube((bx, 0.0, 1.85), p_top, 0.018, "M_Dorm_RustyIron")
        mb.add_tube(p_bot, p_mid, 0.015, "M_Dorm_DirtySteel")
        mb.add_tube(p_mid, p_top, 0.015, "M_Dorm_DirtySteel")
        mb.add_tube((bx, 0.0, 0.35), p_mid, 0.012, "M_Dorm_DirtySteel")
        mb.add_tube((bx, 0.0, 1.05), p_top, 0.012, "M_Dorm_DirtySteel")

    # Crooked yellow/red "DANGER / RESTRICTED" sign bolted beside the torn opening
    mb.add_box((1.38, 0.06, 1.56), (0.62, 0.035, 0.38), "M_Dorm_BarrelYellow", rot=(0.0, 0.14, 0.0), bevel=0.008)
    mb.add_box((1.38, 0.085, 1.56), (0.48, 0.02, 0.14), "M_Dorm_StopRed", rot=(0.0, 0.14, 0.0))

    return mb.finalize_and_export(os.path.join(OUT_DIR, "SM_PrisonFenceHole.fbx"))


# ---------------------------------------------------------------------------
# 5. SM_BuoyWireSpan (10.0m Floating Barbed-Wire & Chain Sea Boom between Buoys!)
# ---------------------------------------------------------------------------
def build_buoy_wire_span():
    reset_scene()
    mb = MeshBuilder("SM_BuoyWireSpan", uv_cube_size=2.0)

    # Runs along Y from -5.0m to +5.0m (1000 UU buoy spacing!), water surface at Z = 0.0
    # Hanging catenary chains + 3 barbed-wire strands + crisscross marine wire mesh + small orange float bobbers!
    L = 10.0
    n_segs = 10
    step = L / n_segs

    # 3 sagging horizontal steel cables/barbed wires at Z = 0.25, 0.85, 1.45 (with gentle catenary sag!)
    def sag_z(y, z_base, sag_amp=0.16):
        t = y / (L * 0.5)  # -1 .. +1
        return z_base - sag_amp * (1.0 - t * t)

    for z_base, rad, mat_n in ((0.22, 0.032, "M_Dorm_RustyIron"), (0.85, 0.024, "M_Dorm_DirtySteel"), (1.48, 0.028, "M_Dorm_RustyIron")):
        for i in range(n_segs):
            y0 = -L * 0.5 + i * step
            y1 = y0 + step
            mb.add_tube((0.0, y0, sag_z(y0, z_base)), (0.0, y1, sag_z(y1, z_base)), rad, mat_n, segments=6)

    # Crisscross marine steel wire netting between Z = -0.35 (submerged) and Z = 1.48!
    for i in range(n_segs):
        y0 = -L * 0.5 + i * step
        y1 = y0 + step
        zb0, zb1 = sag_z(y0, -0.30, 0.10), sag_z(y1, -0.30, 0.10)
        zm0, zm1 = sag_z(y0, 0.85, 0.16), sag_z(y1, 0.85, 0.16)
        zt0, zt1 = sag_z(y0, 1.48, 0.16), sag_z(y1, 1.48, 0.16)
        # Vertical dropper + X-diagonals
        mb.add_tube((0.0, y0, zb0), (0.0, y0, zt0), 0.015, "M_Dorm_DirtySteel", segments=5)
        mb.add_tube((0.0, y0, zb0), (0.0, y1, zm1), 0.014, "M_Dorm_DirtySteel", segments=5)
        mb.add_tube((0.0, y1, zb1), (0.0, y0, zm0), 0.014, "M_Dorm_DirtySteel", segments=5)
        mb.add_tube((0.0, y0, zm0), (0.0, y1, zt1), 0.014, "M_Dorm_DirtySteel", segments=5)
        mb.add_tube((0.0, y1, zm1), (0.0, y0, zt0), 0.014, "M_Dorm_DirtySteel", segments=5)

    # Small buoyant orange/yellow float bobbers along the waterline!
    for fy in (-3.2, -1.6, 0.0, 1.6, 3.2):
        f_mat = "M_Dorm_CorrugatedOrg" if (int(abs(fy)) % 2 == 0) else "M_Dorm_BarrelYellow"
        mb.add_cylinder((0.0, fy, 0.05), 0.16, 0.42, f_mat, segments=10, rot=(math.pi * 0.5, 0.0, 0.0))

    return mb.finalize_and_export(os.path.join(OUT_DIR, "SM_BuoyWireSpan.fbx"))


if __name__ == "__main__":
    print("=== Building High-Detail Guard X-Ray Building, Truss Bridge, Razor-Wire Fences & Buoy Wire ===")
    build_guard_checkpoint()
    build_bridge_cage()
    build_fence_section()
    build_fence_hole()
    build_buoy_wire_span()
    print("=== ALL 5 HIGH-DETAIL SECURITY ASSETS EXPORTED ===")

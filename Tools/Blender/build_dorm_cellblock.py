"""
Rocket Yard - Detailed Dorm Island Cellblock, Realistic Bed & Wooden Pier (v3)
Upgrades based on user feedback:
  1. SM_Dorm_Cellblock   (17.6m x 10.8m x 4.8m: spacious 4.0m x 3.8m cells, mixing M_Dorm_Concrete + M_Dorm_ConcretePeeling!)
  2. SM_PrisonBed        (1.90m x 0.86m: curved arched tubular steel frame + subdivided sculpted mattress, pillow & draped blanket!)
  3. SM_Dorm_WoodPier    (10.5m x 3.8m: weathered wooden plank dock + timber pilings + iron bollards!)
  4. SM_ConcreteYardPad  (24.0m x 30.0m: large low-frequency concrete yard with uv_cube_size=8.0)
  5. SM_ToiletBucket, SM_WallTPDispenser, SM_PrisonSinkMirror, SM_BurnBarrel, SM_ScrapPile_A/B
"""

import os
import math
import random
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
    "M_Dorm_Galvanized":      ("#8B9296", 0.78, 0.45, 0.0),
    "M_Dorm_RoofTeal":        ("#3E9B95", 0.45, 0.62, 0.0),
    "M_Dorm_CorrugatedOrg":   ("#D96B27", 0.40, 0.65, 0.0),
    "M_Dorm_BarrelYellow":    ("#E2B82E", 0.38, 0.60, 0.0),
    "M_Dorm_StopRed":         ("#C83228", 0.35, 0.62, 0.0),
    "M_Dorm_CobaltBlue":      ("#2D5DA1", 0.40, 0.62, 0.0),
    "M_Dorm_WoodWorn":        ("#7A583A", 0.00, 0.84, 0.0),
    "M_Dorm_WoodCharred":     ("#2C2420", 0.00, 0.90, 0.0),
    "M_Dorm_Mattress":        ("#B8B2A2", 0.00, 0.88, 0.0),
    "M_Dorm_Pillow":          ("#D6D0BE", 0.00, 0.86, 0.0),
    "M_Dorm_EnamelSink":      ("#B9BDB8", 0.15, 0.42, 0.0),
    "M_Dorm_Mirror":          ("#A8B8BC", 0.88, 0.18, 0.0),
    "M_Dorm_LampGlow":        ("#FFBA66", 0.00, 0.35, 1.4),
    "M_Dorm_Embers":          ("#FF5A1F", 0.00, 0.70, 2.2),
    "M_Dorm_Flame":           ("#FF8C24", 0.00, 0.40, 2.8),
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
    def __init__(self, name, uv_cube_size=2.0):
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

    def add_cylinder(self, center, radius, depth, mat_name, segments=12, rot=(0.0, 0.0, 0.0),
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

    def add_tube_segment(self, p0, p1, radius, mat_name, segments=10):
        """Smooth cylinder connecting two 3D points p0 -> p1."""
        v0, v1 = Vector(p0), Vector(p1)
        diff = v1 - v0
        length = diff.length
        if length < 1e-5:
            return
        mid = (v0 + v1) * 0.5
        quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
        ret = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=radius, radius2=radius, depth=length + radius * 0.35
        )
        verts = ret["verts"]
        xf = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
        bmesh.ops.transform(self.bm, matrix=xf, verts=verts)
        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        self._assign_mat(faces, mat_name, smooth=True)

    def add_hollow_cylinder(self, center, r_bot_out, r_top_out, thickness, height, mat_out, mat_in=None,
                            segments=16, rot=(0.0, 0.0, 0.0), floor_z_frac=0.06):
        if mat_in is None:
            mat_in = mat_out
        cx, cy, cz = center
        mat_rot = Euler(rot, "XYZ").to_matrix().to_4x4()
        mat_trans = Matrix.Translation(Vector((cx, cy, cz)))
        xf = mat_trans @ mat_rot

        r_bot_in = max(r_bot_out - thickness, 0.01)
        r_top_in = max(r_top_out - thickness, 0.01)
        z0, z1 = -height * 0.5, height * 0.5
        zf = z0 + height * floor_z_frac

        ring_bo, ring_to, ring_ti, ring_bi = [], [], [], []
        for i in range(segments):
            a = (i / segments) * math.pi * 2.0
            ca, sa = math.cos(a), math.sin(a)
            ring_bo.append(self.bm.verts.new(xf @ Vector((ca * r_bot_out, sa * r_bot_out, z0))))
            ring_to.append(self.bm.verts.new(xf @ Vector((ca * r_top_out, sa * r_top_out, z1))))
            ring_ti.append(self.bm.verts.new(xf @ Vector((ca * r_top_in, sa * r_top_in, z1))))
            ring_bi.append(self.bm.verts.new(xf @ Vector((ca * r_bot_in, sa * r_bot_in, zf))))

        out_faces, in_faces = [], []
        for i in range(segments):
            j = (i + 1) % segments
            out_faces.append(self.bm.faces.new((ring_bo[i], ring_bo[j], ring_to[j], ring_to[i])))
            out_faces.append(self.bm.faces.new((ring_to[i], ring_to[j], ring_ti[j], ring_ti[i])))
            in_faces.append(self.bm.faces.new((ring_ti[i], ring_ti[j], ring_bi[j], ring_bi[i])))
        out_faces.append(self.bm.faces.new(list(reversed(ring_bo))))
        in_faces.append(self.bm.faces.new(ring_bi))

        self._assign_mat(out_faces, mat_out, smooth=True)
        self._assign_mat(in_faces, mat_in, smooth=True)

    def add_corrugated_panel(self, center, length_x, width_y, thickness, ridges, mat_name, rot=(0.0, 0.0, 0.0)):
        self.add_box(center, (length_x, width_y, thickness), mat_name, rot=rot)
        mat_rot = Euler(rot, "XYZ").to_matrix()
        step = width_y / max(ridges, 1)
        for i in range(ridges):
            ly = -width_y * 0.5 + (i + 0.5) * step
            local_off = Vector((0.0, ly, thickness * 0.65))
            world_pos = Vector(center) + mat_rot @ local_off
            self.add_box(world_pos, (length_x * 0.99, step * 0.42, thickness * 0.75), mat_name, rot=rot)

    def add_wobbly_box(self, center, size, mat_name, rot=(0.0, 0.0, 0.0), wobble=0.015, seed=0):
        rng = random.Random(seed)
        verts = self.add_box(center, size, mat_name, rot=rot, bevel=min(size) * 0.08)
        for v in verts:
            if v.is_valid:
                v.co.x += rng.uniform(-wobble, wobble)
                v.co.y += rng.uniform(-wobble, wobble)
                v.co.z += rng.uniform(-wobble * 0.5, wobble * 0.5)
        return verts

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
# 1. SM_Dorm_Cellblock (Spacious 17.6m x 10.8m, 4.0m x 3.8m cells, peeling concrete mix)
# ---------------------------------------------------------------------------
def build_cellblock():
    reset_scene()
    mb = MeshBuilder("SM_Dorm_Cellblock", uv_cube_size=5.5)

    # Spacious layout:
    # X: -8.8 .. +8.8 (17.6m total; 4 cells * 4.0m = 16.0m from -8.4..+7.6; front vestibule +7.6..+8.8)
    # Y: -5.4 .. +5.4 (10.8m total; left cells -5.4..-1.6 (3.8m deep), corridor -1.6..+1.6 (3.2m), right cells +1.6..+5.4)
    X_MIN, X_MAX = -8.8, 8.8
    Y_MIN, Y_MAX = -5.4, 5.4
    CORR_Y = 1.60
    WALL_H = 3.55
    WALL_T = 0.24
    cell_x_starts = [-8.4 + i * 4.0 for i in range(4)]  # -8.4, -4.4, -0.4, +3.6

    # 1) Concrete Foundation Slab + Grimy Corridor Floor + Front Step
    mb.add_box((0.0, 0.0, -0.225), (18.0, 11.2, 0.45), "M_Dorm_ConcreteDark", bevel=0.04)
    mb.add_box((0.0, 0.0, 0.012), (17.4, 3.12, 0.025), "M_Dorm_ConcreteDark")
    mb.add_box((X_MAX + 0.35, 0.0, -0.05), (0.85, 3.10, 0.14), "M_Dorm_Concrete", bevel=0.02)

    # 2) Outer Side Walls (mix M_Dorm_Concrete + M_Dorm_ConcretePeeling per bay for aged realism!)
    for side in (-1, 1):
        wy = side * (Y_MAX - WALL_T * 0.5)
        # Build lower wall in 4 cell bays alternating peeling plaster & poured concrete
        bay_edges = [X_MIN, -4.4, -0.4, 3.6, X_MAX]
        for bi in range(4):
            bx0, bx1 = bay_edges[bi], bay_edges[bi + 1]
            wall_mat = "M_Dorm_ConcretePeeling" if ((bi + (1 if side == 1 else 0)) % 2 == 0) else "M_Dorm_Concrete"
            mb.add_box(((bx0 + bx1) * 0.5, wy, 1.20), (bx1 - bx0, WALL_T, 2.40), wall_mat)
        # Upper lintel
        mb.add_box((0.0, wy, 3.35), (17.6, WALL_T, 0.40), "M_Dorm_Concrete")
        mb.add_box((0.0, wy - side * 0.13, 0.14), (17.2, 0.05, 0.28), "M_Dorm_ConcreteDark")
        mb.add_box((0.0, side * (Y_MAX + 0.05), 0.22), (17.8, 0.12, 0.44), "M_Dorm_ConcreteDark", bevel=0.02)

        # High barred prison windows centered on each 4.0m cell
        win_intervals = [(x0 + 1.35, x0 + 2.65) for x0 in cell_x_starts]
        cursor = X_MIN
        for w0, w1 in win_intervals:
            if w0 > cursor:
                mid = (cursor + w0) * 0.5
                mb.add_box((mid, wy, 2.775), (w0 - cursor, WALL_T, 0.75), "M_Dorm_Concrete")
            wcx = (w0 + w1) * 0.5
            mb.add_box((wcx, wy + side * 0.06, 2.38), (1.42, 0.36, 0.09), "M_Dorm_ConcreteDark", bevel=0.015)
            mb.add_box((wcx, wy + side * 0.04, 3.16), (1.42, 0.34, 0.09), "M_Dorm_RustyIron")
            for b in range(5):
                bx = w0 + 0.16 + b * 0.245
                mb.add_cylinder((bx, wy, 2.77), 0.024, 0.76, "M_Dorm_RustyIron", segments=8)
            mb.add_box((wcx, wy, 2.77), (1.30, 0.045, 0.05), "M_Dorm_RustyIron")
            cursor = w1
        if cursor < X_MAX:
            mid = (cursor + X_MAX) * 0.5
            mb.add_box((mid, wy, 2.775), (X_MAX - cursor, WALL_T, 0.75), "M_Dorm_Concrete")

        # Exterior buttresses + iron collars + gutters
        for px in [-8.7, -4.4, -0.4, 3.6, 7.6, 8.7]:
            mb.add_box((px, side * (Y_MAX + 0.15), 1.70), (0.38, 0.30, 3.40), "M_Dorm_ConcreteDark", bevel=0.03)
            mb.add_box((px, side * (Y_MAX + 0.18), 3.05), (0.44, 0.34, 0.10), "M_Dorm_RustyIron")
            mb.add_box((px, side * (Y_MAX + 0.18), 0.55), (0.44, 0.34, 0.10), "M_Dorm_RustyIron")

        mb.add_box((-2.4, side * (Y_MAX + 0.03), 1.32), (1.65, 0.045, 0.98),
                   "M_Dorm_CorrugatedOrg" if side == 1 else "M_Dorm_RoofTeal", rot=(0.0, 0.035 * side, 0.0))
        mb.add_box((5.6, side * (Y_MAX + 0.03), 1.08), (1.30, 0.045, 0.84),
                   "M_Dorm_BarrelYellow" if side == 1 else "M_Dorm_DirtySteel", rot=(0.0, -0.04 * side, 0.0))
        mb.add_box((0.0, side * (Y_MAX + 0.46), 3.44), (18.4, 0.14, 0.12), "M_Dorm_RustyIron")
        mb.add_cylinder((-8.5, side * (Y_MAX + 0.34), 1.72), 0.055, 3.42, "M_Dorm_RustyIron", segments=8)

    # 3) Back Wall (X = -8.8, peeling concrete plaster!)
    bx = X_MIN + WALL_T * 0.5
    mb.add_box((bx, 0.0, 1.20), (WALL_T, 10.8, 2.40), "M_Dorm_ConcretePeeling")
    mb.add_box((bx, 0.0, 3.35), (WALL_T, 10.8, 0.40), "M_Dorm_Concrete")
    mb.add_box((bx, -3.15, 2.775), (WALL_T, 4.5, 0.75), "M_Dorm_ConcretePeeling")
    mb.add_box((bx, 3.15, 2.775), (WALL_T, 4.5, 0.75), "M_Dorm_Concrete")
    for b in range(7):
        by = -0.78 + b * 0.26
        mb.add_cylinder((bx, by, 2.77), 0.026, 0.76, "M_Dorm_RustyIron", segments=8)
    mb.add_box((bx, 0.0, 2.77), (0.05, 1.80, 0.05), "M_Dorm_RustyIron")
    mb.add_box((bx, 0.0, 3.85), (WALL_T, 8.6, 0.60), "M_Dorm_Concrete")
    mb.add_box((bx, 0.0, 4.35), (WALL_T, 4.2, 0.46), "M_Dorm_Concrete")
    mb.add_cylinder((X_MIN - 0.15, 2.4, 1.85), 0.08, 3.65, "M_Dorm_RustyIron", segments=10)
    mb.add_cylinder((X_MIN - 0.15, 2.7, 1.85), 0.05, 3.65, "M_Dorm_DirtySteel", segments=8)
    mb.add_box((X_MIN - 0.18, -2.2, 1.48), (0.30, 0.68, 0.88), "M_Dorm_DirtySteel", bevel=0.02)
    mb.add_box((X_MIN - 0.34, -2.2, 1.58), (0.04, 0.44, 0.16), "M_Dorm_BarrelYellow")
    mb.add_box((X_MIN - 0.24, 0.0, 1.88), (0.42, 0.92, 0.62), "M_Dorm_DirtySteel", bevel=0.02)

    # 4) Front Entrance Wall (X = +8.8)
    fx = X_MAX - WALL_T * 0.5
    mb.add_box((fx, -3.30, 1.775), (WALL_T, 4.20, 3.55), "M_Dorm_ConcretePeeling")
    mb.add_box((fx, 3.30, 1.775), (WALL_T, 4.20, 3.55), "M_Dorm_Concrete")
    mb.add_box((fx, 0.0, 3.125), (WALL_T, 2.40, 0.85), "M_Dorm_Concrete")
    mb.add_box((fx, 0.0, 3.85), (WALL_T, 8.6, 0.60), "M_Dorm_Concrete")
    mb.add_box((fx, 0.0, 4.35), (WALL_T, 4.2, 0.46), "M_Dorm_Concrete")
    mb.add_box((fx + 0.04, -1.24, 1.35), (0.36, 0.16, 2.70), "M_Dorm_RustyIron", bevel=0.02)
    mb.add_box((fx + 0.04, 1.24, 1.35), (0.36, 0.16, 2.70), "M_Dorm_RustyIron", bevel=0.02)
    mb.add_box((fx + 0.04, 0.0, 2.73), (0.38, 2.72, 0.18), "M_Dorm_RustyIron", bevel=0.02)
    mb.add_corrugated_panel((X_MAX + 0.80, 0.0, 2.94), 1.72, 3.65, 0.06, 10, "M_Dorm_CorrugatedOrg", rot=(0.0, 0.17, 0.0))
    for sy in (-1.56, 1.56):
        mb.add_box((X_MAX + 0.68, sy, 2.44), (1.38, 0.085, 0.085), "M_Dorm_RustyIron", rot=(0.0, -0.58, 0.0))
        mb.add_box((X_MAX + 0.78, sy, 2.88), (1.66, 0.08, 0.08), "M_Dorm_RustyIron", rot=(0.0, 0.17, 0.0))
    mb.add_box((X_MAX + 0.12, 0.0, 3.72), (0.10, 3.55, 0.72), "M_Dorm_StopRed", rot=(0.025, 0.0, 0.0), bevel=0.02)
    mb.add_box((X_MAX + 0.18, 0.0, 3.72), (0.06, 3.24, 0.50), "M_Dorm_BarrelYellow", rot=(0.025, 0.0, 0.0))
    for ix in range(6):
        mb.add_box((X_MAX + 0.22, -1.18 + ix * 0.47, 3.72), (0.04, 0.22, 0.28), "M_Dorm_RustyIron", rot=(0.025, 0.0, 0.0))
    for sy in (-1.68, 1.68):
        mb.add_box((X_MAX + 0.12, sy, 2.38), (0.20, 0.20, 0.26), "M_Dorm_RustyIron", bevel=0.02)
        mb.add_cylinder((X_MAX + 0.20, sy, 2.36), 0.075, 0.18, "M_Dorm_LampGlow", segments=8)
        mb.add_cylinder((X_MAX + 0.20, sy, 2.45), 0.095, 0.03, "M_Dorm_DirtySteel", segments=8)
        mb.add_cylinder((X_MAX + 0.20, sy, 2.27), 0.095, 0.03, "M_Dorm_DirtySteel", segments=8)

    # 5) Cell Partition Walls & Iron Bar Cell Fronts (4.0m wide x 3.8m deep cells!)
    for side in (-1, 1):
        p_y = side * (CORR_Y + (Y_MAX - CORR_Y) * 0.5)
        p_depth = (Y_MAX - CORR_Y) - 0.15
        for pi, px in enumerate([-4.4, -0.4, 3.6, 7.6]):
            p_mat = "M_Dorm_ConcretePeeling" if (pi % 2 == 0) else "M_Dorm_Concrete"
            mb.add_box((px, p_y, WALL_H * 0.5), (0.20, p_depth, WALL_H), p_mat)
            mb.add_box((px, side * CORR_Y, WALL_H * 0.5), (0.26, 0.20, WALL_H), "M_Dorm_DirtySteel", bevel=0.02)

        for ci, x0 in enumerate(cell_x_starts):
            x1 = x0 + 4.0
            door_x0 = x0 + 2.55
            door_x1 = x0 + 3.80  # 1.25m wide comfortable open doorway
            bar_y = side * CORR_Y

            mb.add_box(((x0 + x1) * 0.5, bar_y, 2.46), (3.96, 0.18, 0.20), "M_Dorm_DirtySteel", bevel=0.02)
            for b in range(13):
                bx_bar = x0 + 0.24 + b * 0.295
                mb.add_cylinder((bx_bar, bar_y, 3.01), 0.022, 0.94, "M_Dorm_RustyIron", segments=8)

            fix_mid = (x0 + 0.12 + door_x0) * 0.5
            fix_len = door_x0 - (x0 + 0.12)
            mb.add_box((fix_mid, bar_y, 0.10), (fix_len, 0.20, 0.20), "M_Dorm_ConcreteDark", bevel=0.015)
            mb.add_box((fix_mid, bar_y, 0.78), (fix_len, 0.09, 0.075), "M_Dorm_RustyIron")
            mb.add_box((fix_mid, bar_y, 1.64), (fix_len, 0.09, 0.075), "M_Dorm_RustyIron")
            n_bars = 9
            for b in range(n_bars):
                bx_bar = x0 + 0.22 + b * ((fix_len - 0.18) / (n_bars - 1))
                mb.add_cylinder((bx_bar, bar_y, 1.27), 0.028, 2.24, "M_Dorm_RustyIron", segments=8)

            # Slid-open iron bar door + rollers + lockbox
            door_y = bar_y - side * 0.12
            door_mid = x0 + 1.38
            mb.add_box((door_mid, door_y, 2.30), (1.22, 0.065, 0.085), "M_Dorm_DirtySteel")
            mb.add_box((door_mid, door_y, 0.10), (1.22, 0.065, 0.085), "M_Dorm_DirtySteel")
            mb.add_box((door_mid, door_y, 1.18), (1.22, 0.065, 0.075), "M_Dorm_DirtySteel")
            for rx in (door_mid - 0.45, door_mid + 0.45):
                mb.add_box((rx, door_y, 2.40), (0.10, 0.10, 0.16), "M_Dorm_RustyIron")
            for b in range(5):
                dbx = (door_mid - 0.52) + b * 0.26
                mb.add_cylinder((dbx, door_y, 1.20), 0.022, 2.20, "M_Dorm_RustyIron", segments=8)

            mb.add_box((door_x1 + 0.06, bar_y, 1.23), (0.13, 0.18, 2.46), "M_Dorm_DirtySteel")
            mb.add_box((door_x1 + 0.06, bar_y - side * 0.10, 1.18), (0.16, 0.10, 0.28), "M_Dorm_RustyIron", bevel=0.015)

            plaque_mat = "M_Dorm_BarrelYellow" if (ci % 2 == 0) else "M_Dorm_RoofTeal"
            px_pl = (door_x0 + door_x1) * 0.5
            mb.add_box((px_pl, bar_y - side * 0.095, 2.46), (0.54, 0.04, 0.26), "M_Dorm_RustyIron")
            mb.add_box((px_pl, bar_y - side * 0.115, 2.46), (0.46, 0.03, 0.19), plaque_mat)

    # 6) Interior Overhead Trusses, Pipes, HVAC Duct & Caged Lamps
    mb.add_box((-0.2, 0.78, 3.34), (17.0, 0.44, 0.30), "M_Dorm_DirtySteel", bevel=0.02)
    mb.add_cylinder((-0.2, -0.78, 3.38), 0.065, 17.0, "M_Dorm_RustyIron", segments=8, rot=(0.0, math.pi * 0.5, 0.0))
    mb.add_cylinder((-0.2, -0.96, 3.28), 0.042, 17.0, "M_Dorm_DirtySteel", segments=8, rot=(0.0, math.pi * 0.5, 0.0))
    for tx in [-6.4, -2.4, 1.6, 5.6]:
        mb.add_box((tx, 0.0, 3.52), (0.16, 10.5, 0.18), "M_Dorm_DirtySteel")
        mb.add_box((tx, 0.78, 3.34), (0.08, 0.50, 0.36), "M_Dorm_RustyIron")
        mb.add_cylinder((tx, 0.0, 3.26), 0.024, 0.38, "M_Dorm_RustyIron", segments=6)
        mb.add_cylinder((tx, 0.0, 3.04), 0.24, 0.10, "M_Dorm_DirtySteel", segments=10, radius2=0.10)
        mb.add_cylinder((tx, 0.0, 2.94), 0.095, 0.14, "M_Dorm_LampGlow", segments=8)
        mb.add_cylinder((tx, 0.0, 2.87), 0.12, 0.025, "M_Dorm_RustyIron", segments=10)
        mb.add_cylinder((tx, 0.0, 2.96), 0.125, 0.02, "M_Dorm_RustyIron", segments=10)

    # 7) Pitched Corrugated Scrap Metal Roof (spans 18.5m x 11.7m)
    slope_ang = math.atan2(1.18, 5.75)
    slope_len = math.hypot(1.18, 5.75) + 0.25
    panel_x_ranges = [(-9.25, -3.05), (-3.05, 3.05), (3.05, 9.25)]
    roof_mats_left = ["M_Dorm_RoofTeal", "M_Dorm_DirtySteel", "M_Dorm_RoofTeal"]
    roof_mats_right = ["M_Dorm_DirtySteel", "M_Dorm_RoofTeal", "M_Dorm_CorrugatedOrg"]
    for idx, (px0, px1) in enumerate(panel_x_ranges):
        plen = (px1 - px0) + 0.08
        pcx = (px0 + px1) * 0.5
        mb.add_corrugated_panel((pcx, -2.95, 4.08), plen, slope_len, 0.07, 13, roof_mats_left[idx], rot=(slope_ang, 0.0, 0.0))
        mb.add_corrugated_panel((pcx, 2.95, 4.08), plen, slope_len, 0.07, 13, roof_mats_right[idx], rot=(-slope_ang, 0.0, 0.0))
    mb.add_box((0.0, 0.0, 4.72), (18.6, 0.44, 0.16), "M_Dorm_RustyIron", bevel=0.03)
    mb.add_cylinder((-3.6, 1.6, 4.88), 0.22, 0.95, "M_Dorm_DirtySteel", segments=10)
    mb.add_cylinder((-3.6, 1.6, 5.40), 0.36, 0.15, "M_Dorm_RustyIron", segments=10, radius2=0.14)
    mb.add_box((2.8, -1.8, 4.74), (0.68, 0.68, 0.52), "M_Dorm_DirtySteel", bevel=0.02)
    mb.add_box((2.8, -1.8, 5.04), (0.78, 0.78, 0.09), "M_Dorm_RustyIron")

    return mb.finalize_and_export(os.path.join(OUT_DIR, "SM_Dorm_Cellblock.fbx"))


# ---------------------------------------------------------------------------
# 2. SM_PrisonBed (Realistic Arched Tubular Steel Frame + Sculpted Mattress, Pillow & Draped Blanket!)
# ---------------------------------------------------------------------------
def build_prison_bed():
    reset_scene()
    mb = MeshBuilder("SM_PrisonBed", uv_cube_size=1.1)

    # Compact realistic prison cot: 1.90m long (-0.95..+0.95) x 0.86m wide (-0.43..+0.43)
    # 1) Curved arched tubular steel headboard (-X) & footboard (+X)
    for end_sign, arch_h, mid_h in ((-1, 0.88, 0.40), (1, 0.68, 0.40)):
        ex = end_sign * 0.93
        # Vertical side posts up to arch start
        arch_start_z = arch_h - 0.14
        for sy in (-0.41, 0.41):
            mb.add_cylinder((ex, sy, arch_start_z * 0.5), 0.024, arch_start_z, "M_Dorm_RustyIron", segments=10)
            # Rubber floor foot cap
            mb.add_cylinder((ex, sy, 0.02), 0.030, 0.04, "M_Dorm_WoodCharred", segments=10)
        # Smooth curved top arch connecting (-0.41, arch_start_z) -> (0, arch_h) -> (+0.41, arch_start_z)
        arc_pts = []
        n_arc = 10
        for i in range(n_arc + 1):
            t = i / n_arc
            ang = math.pi * t  # 0 .. pi
            py = -0.41 * math.cos(ang)
            pz = arch_start_z + 0.14 * math.sin(ang)
            arc_pts.append((ex, py, pz))
        for i in range(n_arc):
            mb.add_tube_segment(arc_pts[i], arc_pts[i + 1], 0.024, "M_Dorm_RustyIron", segments=10)
        # Lower horizontal crossbar + vertical prison spindles
        mb.add_tube_segment((ex, -0.41, mid_h), (ex, 0.41, mid_h), 0.020, "M_Dorm_RustyIron", segments=8)
        for ry in (-0.26, -0.13, 0.0, 0.13, 0.26):
            # Height along arch at ry
            t_y = max(0.0, 1.0 - (ry / 0.41) ** 2)
            top_z = arch_start_z + 0.14 * math.sqrt(t_y) - 0.01
            mb.add_tube_segment((ex, ry, mid_h), (ex, ry, top_z), 0.013, "M_Dorm_DirtySteel", segments=8)

    # 2) Angle-iron side rails + wire spring mesh slats + corner gussets
    for sy in (-0.41, 0.41):
        mb.add_box((0.0, sy, 0.36), (1.86, 0.045, 0.065), "M_Dorm_DirtySteel", bevel=0.008)
    for i in range(9):
        sx = -0.80 + i * 0.20
        mb.add_box((sx, 0.0, 0.345), (0.045, 0.80, 0.016), "M_Dorm_RustyIron")
    for sy in (-0.22, 0.0, 0.22):
        mb.add_box((0.0, sy, 0.34), (1.82, 0.02, 0.012), "M_Dorm_RustyIron")

    # 3) Organically Sculpted Subdivided Mattress (rounded pillow-top, center sag, soft wrinkles!)
    nx, ny, nz = 16, 10, 4
    mx_len, my_wid, mz_h = 1.82, 0.80, 0.19
    mz_base = 0.365
    grid = {}
    for ix in range(nx + 1):
        u = (ix / nx) * 2.0 - 1.0  # -1..+1
        for iy in range(ny + 1):
            v = (iy / ny) * 2.0 - 1.0
            for iz in range(nz + 1):
                w = iz / nz  # 0..1
                # Keep only surface vertices
                if ix in (0, nx) or iy in (0, ny) or iz in (0, nz):
                    # Rounded corners & pillowy top profile
                    edge_pull = 0.035 * (u ** 4 + v ** 4) * (1.0 - 4.0 * (w - 0.5) ** 2)
                    px = u * (mx_len * 0.5) * (1.0 - 0.03 * (2.0 * w - 1.0) ** 2)
                    py = v * (my_wid * 0.5) * (1.0 - 0.04 * (2.0 * w - 1.0) ** 2)
                    # Gentle natural sleeper sag in the middle + soft fabric ripple
                    sag = -0.028 * math.exp(-2.2 * (u * u + v * v)) * w
                    puff = 0.018 * math.sin(math.pi * (u + 1.0) * 0.5) * math.sin(math.pi * (v + 1.0) * 0.5) * (2.0 * w - 1.0)
                    wrinkle = 0.006 * math.sin(u * 9.0 + v * 5.0) * w
                    pz = mz_base + w * mz_h + sag + puff + wrinkle - edge_pull * 0.35
                    grid[(ix, iy, iz)] = mb.bm.verts.new((px, py, pz))

    m_faces = []
    def add_quad(a, b, c, d):
        m_faces.append(mb.bm.faces.new((a, b, c, d)))
    # Top & Bottom
    for ix in range(nx):
        for iy in range(ny):
            add_quad(grid[(ix, iy, nz)], grid[(ix + 1, iy, nz)], grid[(ix + 1, iy + 1, nz)], grid[(ix, iy + 1, nz)])
            add_quad(grid[(ix, iy, 0)], grid[(ix, iy + 1, 0)], grid[(ix + 1, iy + 1, 0)], grid[(ix + 1, iy, 0)])
    # Front/Back X sides
    for iy in range(ny):
        for iz in range(nz):
            add_quad(grid[(0, iy, iz)], grid[(0, iy, iz + 1)], grid[(0, iy + 1, iz + 1)], grid[(0, iy + 1, iz)])
            add_quad(grid[(nx, iy, iz)], grid[(nx, iy + 1, iz)], grid[(nx, iy + 1, iz + 1)], grid[(nx, iy, iz + 1)])
    # Left/Right Y sides
    for ix in range(nx):
        for iz in range(nz):
            add_quad(grid[(ix, 0, iz)], grid[(ix + 1, 0, iz)], grid[(ix + 1, 0, iz + 1)], grid[(ix, 0, iz + 1)])
            add_quad(grid[(ix, ny, iz)], grid[(ix, ny, iz + 1)], grid[(ix + 1, ny, iz + 1)], grid[(ix + 1, ny, iz)])
    mb._assign_mat(m_faces, "M_Dorm_Mattress", smooth=True)

    # 4) Realistic Sculpted Rumpled Pillow (smooth deformed UV sphere with pinched corners + head dimple)
    ret_p = bmesh.ops.create_uvsphere(mb.bm, u_segments=16, v_segments=10, radius=1.0)
    p_verts = ret_p["verts"]
    for v in p_verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Flatten into pillow shape with slight head indentation in center & pinched corners
        dimple = -0.22 * math.exp(-3.5 * (x * x + y * y)) if z > 0 else 0.0
        pinch = 1.0 + 0.14 * (x * x * y * y)
        v.co.x = x * 0.19 * pinch
        v.co.y = y * 0.30 * pinch
        v.co.z = (z * 0.075 + dimple * 0.075)
    xf_p = Matrix.Translation((-0.66, 0.02, 0.60)) @ Euler((0.03, 0.14, -0.07), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(mb.bm, matrix=xf_p, verts=p_verts)
    pvset = set(p_verts)
    p_faces = [f for f in mb.bm.faces if all(v in pvset for v in f.verts)]
    mb._assign_mat(p_faces, "M_Dorm_Pillow", smooth=True)

    # 5) Draped Folded Blanket wrapping naturally over the foot of the mattress (curved wrap-over!)
    bx_segs, by_segs = 10, 14
    b_top, b_bot = {}, {}
    for ix in range(bx_segs + 1):
        u = ix / bx_segs  # 0..1 along X from +0.26 to +0.86
        px = 0.26 + u * 0.60
        for iy in range(by_segs + 1):
            t = (iy / by_segs) * 2.0 - 1.0  # -1..+1 across Y
            # Blanket drapes smoothly over mattress top and hangs 10cm down both left & right sides!
            if abs(t) <= 0.72:
                yn = t / 0.72
                py = yn * 0.41
                pz = 0.562 + 0.012 * math.cos(yn * math.pi * 0.5) + 0.005 * math.sin(u * 8.0 + yn * 4.0)
            else:
                sgn = 1.0 if t > 0 else -1.0
                drop = (abs(t) - 0.72) / 0.28  # 0..1 hanging down side
                py = sgn * (0.41 + 0.028 * math.sin(drop * math.pi * 0.5))
                pz = 0.562 - drop * 0.13 + 0.004 * math.sin(u * 9.0)
            b_top[(ix, iy)] = mb.bm.verts.new((px, py, pz + 0.026))
            b_bot[(ix, iy)] = mb.bm.verts.new((px, py, pz))
    b_faces = []
    for ix in range(bx_segs):
        for iy in range(by_segs):
            b_faces.append(mb.bm.faces.new((b_top[(ix, iy)], b_top[(ix + 1, iy)], b_top[(ix + 1, iy + 1)], b_top[(ix, iy + 1)])))
            b_faces.append(mb.bm.faces.new((b_bot[(ix, iy)], b_bot[(ix, iy + 1)], b_bot[(ix + 1, iy + 1)], b_bot[(ix + 1, iy)])))
    # Blanket thickness edges
    for ix in range(bx_segs):
        b_faces.append(mb.bm.faces.new((b_bot[(ix, 0)], b_bot[(ix + 1, 0)], b_top[(ix + 1, 0)], b_top[(ix, 0)])))
        b_faces.append(mb.bm.faces.new((b_bot[(ix, by_segs)], b_top[(ix, by_segs)], b_top[(ix + 1, by_segs)], b_bot[(ix + 1, by_segs)])))
    for iy in range(by_segs):
        b_faces.append(mb.bm.faces.new((b_bot[(0, iy)], b_top[(0, iy)], b_top[(0, iy + 1)], b_bot[(0, iy + 1)])))
        b_faces.append(mb.bm.faces.new((b_bot[(bx_segs, iy)], b_bot[(bx_segs, iy + 1)], b_top[(bx_segs, iy + 1)], b_top[(bx_segs, iy)])))
    mb._assign_mat(b_faces, "M_Dorm_CorrugatedOrg", smooth=True)

    return mb.finalize_and_export(os.path.join(OUT_DIR, "SM_PrisonBed.fbx"))


# ---------------------------------------------------------------------------
# 3. SM_Dorm_WoodPier (Weathered Wooden Plank Pier + Timber Pilings + Iron Bollards)
# ---------------------------------------------------------------------------
def build_wood_pier():
    reset_scene()
    mb = MeshBuilder("SM_Dorm_WoodPier", uv_cube_size=1.8)

    # Length 10.6m along X (-5.3 .. +5.3), Width 3.8m along Y (-1.9 .. +1.9), Deck top at Z = 0.0
    rng = random.Random(77)

    # Longitudinal heavy timber stringer beams underneath deck
    for sy in (-1.55, -0.52, 0.52, 1.55):
        mb.add_box((0.0, sy, -0.18), (10.5, 0.20, 0.24), "M_Dorm_WoodWorn", bevel=0.015)

    # Transverse cross-beams at piling stations
    piling_xs = [-4.6, -2.3, 0.0, 2.3, 4.6]
    for px in piling_xs:
        mb.add_box((px, 0.0, -0.34), (0.24, 3.90, 0.24), "M_Dorm_WoodWorn", bevel=0.015)
        # Chunky round timber pilings going deep into ocean water (Z = -4.2 .. +0.85)
        for sy in (-1.78, 1.78):
            h_top = 0.85 if px in (-4.6, 0.0, 4.6) else 0.12
            z_bot = -4.20
            depth = h_top - z_bot
            mb.add_cylinder((px, sy, (h_top + z_bot) * 0.5), 0.16, depth, "M_Dorm_WoodWorn", segments=10)
            # Rusty iron band collar near top of tall bollards
            if h_top > 0.5:
                mb.add_cylinder((px, sy, h_top - 0.16), 0.172, 0.09, "M_Dorm_RustyIron", segments=10)
                mb.add_cylinder((px, sy, h_top + 0.02), 0.17, 0.04, "M_Dorm_DirtySteel", segments=10)

    # Individual slightly uneven weathered wooden deck planks along X!
    n_planks = 32
    plank_step = 10.4 / n_planks
    for i in range(n_planks):
        px = -5.2 + (i + 0.5) * plank_step
        pw = plank_step - 0.025
        plen = 3.76 + rng.uniform(-0.08, 0.08)
        pz = -0.035 + rng.uniform(-0.008, 0.008)
        rot_y = rng.uniform(-0.015, 0.015)
        mb.add_box((px, rng.uniform(-0.03, 0.03), pz), (pw, plen, 0.07), "M_Dorm_WoodWorn", rot=(0.0, rot_y, 0.0), bevel=0.008)

    # Side wooden curb rails & rusty mooring cleats
    for sy in (-1.78, 1.78):
        mb.add_box((0.0, sy, 0.04), (10.3, 0.14, 0.10), "M_Dorm_WoodWorn", bevel=0.01)
    for cx in (-3.2, 3.2):
        for sy in (-1.72, 1.72):
            mb.add_box((cx, sy, 0.13), (0.36, 0.09, 0.08), "M_Dorm_RustyIron", bevel=0.01)

    return mb.finalize_and_export(os.path.join(OUT_DIR, "SM_Dorm_WoodPier.fbx"))


# ---------------------------------------------------------------------------
# 4. SM_ConcreteYardPad (Expanded 24m x 30m, large uv_cube_size=8.0)
# ---------------------------------------------------------------------------
def build_concrete_yard():
    reset_scene()
    mb = MeshBuilder("SM_ConcreteYardPad", uv_cube_size=8.0)

    # 24m (X) x 30m (Y) concrete yard: plenty of room for the 17.6m x 10.8m Cellblock + big open courtyard!
    mb.add_box((0.0, 0.0, -1.10), (24.0, 30.0, 2.20), "M_Dorm_ConcreteDark", bevel=0.14)
    mb.add_box((0.0, 0.0, 0.006), (23.2, 29.2, 0.014), "M_Dorm_ConcreteDark")

    # Back (-Y) perimeter barrier + fence posts
    mb.add_box((0.0, -14.75, 0.28), (23.6, 0.45, 0.56), "M_Dorm_ConcretePeeling", bevel=0.04)
    for fx in range(-11, 12, 4):
        mb.add_cylinder((fx, -14.75, 1.15), 0.05, 1.65, "M_Dorm_RustyIron", segments=8)
    mb.add_box((0.0, -14.75, 1.85), (22.4, 0.05, 0.05), "M_Dorm_RustyIron")
    mb.add_box((0.0, -14.75, 1.20), (22.4, 0.05, 0.05), "M_Dorm_RustyIron")

    # Partial side curbs
    mb.add_box((-11.78, -6.0, 0.14), (0.38, 17.0, 0.28), "M_Dorm_ConcretePeeling", bevel=0.03)
    mb.add_box((11.78, -6.0, 0.14), (0.38, 17.0, 0.28), "M_Dorm_ConcretePeeling", bevel=0.03)

    # 3 wide access ramps (-X Bridge, +X Pier, +Y North)
    mb.add_box((-13.8, 8.0, -0.62), (4.2, 7.2, 0.55), "M_Dorm_ConcreteDark", rot=(0.0, -0.28, 0.0), bevel=0.05)
    mb.add_box((13.8, 8.0, -0.62), (4.2, 7.2, 0.55), "M_Dorm_ConcreteDark", rot=(0.0, 0.28, 0.0), bevel=0.05)
    mb.add_box((0.0, 16.8, -0.62), (9.5, 4.2, 0.55), "M_Dorm_ConcreteDark", rot=(-0.28, 0.0, 0.0), bevel=0.05)

    return mb.finalize_and_export(os.path.join(OUT_DIR, "SM_ConcreteYardPad.fbx"))


if __name__ == "__main__":
    print("=== Building Upgraded Cellblock, Realistic Bed, Wooden Pier & Yard ===")
    build_cellblock()
    build_prison_bed()
    build_wood_pier()
    build_concrete_yard()
    print("=== ALL 4 UPGRADED ASSETS EXPORTED ===")

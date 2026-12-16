"""
Rocket Yard - Detailed Main Island Work Zones Kit (Farm, Logging Camp & Fishing Pier)
Builds 10 high-craft Hurda-Pop FBX assets into SourceArt/Art/WorkZones/:
  FARM:
    1. SM_Farm_TilledPlot    (5.8m x 3.6m raised timber bed, 7 soil furrows, leafy crops & cornstalks, trough)
    2. SM_Farm_Shed          (6.4m x 4.6m x 3.8m faded red barn-wood shed, open interior, bench, barrels, lantern)
    3. SM_Farm_HayAndCart    (tied round & rectangular hay bales + spoked-wheel wooden wheelbarrow)
    4. SM_Farm_WoodFence     (4.0m rustic split-rail farm fence)
  LOGGING CAMP:
    5. SM_Log_SawmillShelter (7.2m x 4.6m x 3.6m timber canopy, circular saw bench w/ toothed blade & log, cage lamps)
    6. SM_Log_TimberStack    (12 cut logs w/ bark & growth-ring ends + timber stakes + stacked sawn planks)
    7. SM_Log_ChoppingStation(flared chopping stump w/ embedded steel axe, split firewood, X-sawhorse & fuel drum)
  FISHING PIER:
    8. SM_Fish_GrandPier     (16.0m x 4.6m uneven wooden plank pier, 14 pilings, sagging rope rails, entrance lantern arch)
    9. SM_Fish_ShackAndRack  (coastal bait shack w/ lifebuoy + A-frame net & fish-drying rack)
   10. SM_Fish_CratesAndRods (fish-filled wooden crates, bait barrel, 3 leaning fishing rods w/ reels, lantern)

Also smoothly grades two clean flat terraces on SM_MainIsland_Grass.obj:
  - Farm Terrace at (-5200, -6800) -> Z = 640
  - Logging Camp Terrace at (-4800, +5200) -> Z = 480
"""

import os
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\WorkZones")
LOWPOLY_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\LowPoly")
os.makedirs(OUT_DIR, exist_ok=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


MAT_COLORS = {
    "M_Work_TilledSoil":    (0.28, 0.19, 0.12),
    "M_Work_HayStraw":      (0.82, 0.68, 0.25),
    "M_Work_CropGreen":     (0.26, 0.52, 0.20),
    "M_Work_CutLogEnd":     (0.68, 0.48, 0.28),
    "M_Work_RedBarnWood":   (0.64, 0.20, 0.16),
    "M_Work_FishNet":       (0.55, 0.50, 0.38),
    "M_Dorm_WoodWorn":      (0.46, 0.33, 0.21),
    "M_Nature_Bark":        (0.28, 0.19, 0.12),
    "M_Dorm_RustyIron":     (0.35, 0.26, 0.20),
    "M_Dorm_DirtySteel":    (0.45, 0.48, 0.50),
    "M_Dorm_RoofTeal":      (0.24, 0.60, 0.58),
    "M_Dorm_CorrugatedOrg": (0.85, 0.42, 0.15),
    "M_Dorm_BarrelYellow":  (0.88, 0.72, 0.18),
    "M_Dorm_StopRed":       (0.78, 0.20, 0.16),
    "M_Dorm_CobaltBlue":    (0.18, 0.36, 0.63),
    "M_Dorm_ConcreteDark":  (0.34, 0.33, 0.31),
    "M_Dorm_Pillow":        (0.84, 0.80, 0.72),
    "M_Dorm_LampGlow":      (1.00, 0.72, 0.35),
}


def get_mat(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    c = MAT_COLORS.get(name, (0.5, 0.5, 0.5))
    bsdf.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78
    return mat


class WorkBuilder:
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

    def _assign(self, faces, mat_name, smooth=False):
        idx = self._mat_idx(mat_name)
        for f in faces:
            if f.is_valid:
                f.material_index = idx
                f.smooth = smooth

    def add_box(self, center, size, mat_name, rot=(0.0, 0.0, 0.0), bevel=0.0):
        sx, sy, sz = size
        ret = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = ret["verts"]
        xf = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
        bmesh.ops.transform(self.bm, matrix=xf, verts=verts)
        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        if bevel > 0.0:
            edges = list({e for f in faces for e in f.edges})
            res = bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)
            faces = [f for f in (set(faces) | set(res.get("faces", []))) if f.is_valid]
        self._assign(faces, mat_name, smooth=False)

    def add_cylinder(self, center, r1, depth, mat_name, segments=12, rot=(0.0, 0.0, 0.0), r2=None, smooth=True, cap_mat=None):
        if r2 is None:
            r2 = r1
        ret = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=r1, radius2=r2, depth=depth
        )
        verts = ret["verts"]
        xf = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(self.bm, matrix=xf, verts=verts)
        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        if cap_mat:
            side_f = [f for f in faces if len(f.verts) == 4]
            end_f  = [f for f in faces if len(f.verts) != 4]
            self._assign(side_f, mat_name, smooth=smooth)
            self._assign(end_f, cap_mat, smooth=False)
        else:
            self._assign(faces, mat_name, smooth=smooth)

    def add_tube(self, p0, p1, rad, mat_name, segments=7):
        v0, v1 = Vector(p0), Vector(p1)
        diff = v1 - v0
        if diff.length < 1e-4:
            return
        mid = (v0 + v1) * 0.5
        quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
        ret = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=rad, radius2=rad, depth=diff.length + rad * 0.2
        )
        verts = ret["verts"]
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation(mid) @ quat.to_matrix().to_4x4(), verts=verts)
        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        self._assign(faces, mat_name, smooth=True)

    def add_rope(self, p0, p1, sag, rad, mat_name, segs=8):
        v0, v1 = Vector(p0), Vector(p1)
        pts = []
        for i in range(segs + 1):
            t = i / segs
            p = v0.lerp(v1, t)
            p.z -= sag * 4.0 * t * (1.0 - t)
            pts.append(p)
        for i in range(segs):
            self.add_tube(pts[i], pts[i + 1], rad, mat_name, segments=6)

    def add_corrugated_panel(self, center, lx, wy, thick, ridges, mat_name, rot=(0.0, 0.0, 0.0)):
        self.add_box(center, (lx, wy, thick), mat_name, rot=rot)
        rm = Euler(rot, "XYZ").to_matrix()
        step = wy / max(ridges, 1)
        for i in range(ridges):
            ly = -wy * 0.5 + (i + 0.5) * step
            wp = Vector(center) + rm @ Vector((0.0, ly, thick * 0.65))
            self.add_box(wp, (lx * 0.99, step * 0.42, thick * 0.75), mat_name, rot=rot)

    def add_leaf_mound(self, center, scale_xyz, mat_name, seed=0):
        rng = random.Random(seed)
        ret = bmesh.ops.create_icosphere(self.bm, subdivisions=2, radius=1.0)
        verts = ret["verts"]
        sx, sy, sz = scale_xyz
        cx, cy, cz = center
        for v in verts:
            p = v.co.copy()
            r = 1.0 + 0.18 * math.sin(p.x * 5.0 + seed) * math.cos(p.y * 5.0) + rng.uniform(-0.05, 0.05)
            p *= r
            if p.z < -0.2:
                p.z *= 0.4
            v.co = Vector((cx + p.x * sx, cy + p.y * sy, cz + p.z * sz))
        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        self._assign(faces, mat_name, smooth=True)

    def finalize_and_export(self, filepath):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        for mname in self.mat_names:
            obj.data.materials.append(get_mat(mname))

        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.cube_project(cube_size=self.uv_cube_size)
        bpy.ops.object.mode_set(mode="OBJECT")

        tri_count = sum(len(p.vertices) - 2 for p in mesh.polygons)
        print(f"[WORK EXPORT] {self.name}: {tri_count} tris, {len(self.mat_names)} mats -> {filepath}")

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
# 1. SM_Farm_TilledPlot (Raised Timber Bed + 7 Soil Furrows + Crops & Cornstalks)
# ---------------------------------------------------------------------------
def build_farm_plot():
    reset_scene()
    wb = WorkBuilder("SM_Farm_TilledPlot", uv_cube_size=2.0)

    # Timber raised bed frame (5.8m x 3.6m, height 0.28m) + corner stakes
    wb.add_box((0.0, -1.78, 0.14), (5.84, 0.16, 0.30), "M_Dorm_WoodWorn", bevel=0.02)
    wb.add_box((0.0, 1.78, 0.14), (5.84, 0.16, 0.30), "M_Dorm_WoodWorn", bevel=0.02)
    wb.add_box((-2.88, 0.0, 0.14), (0.16, 3.60, 0.30), "M_Dorm_WoodWorn", bevel=0.02)
    wb.add_box((2.88, 0.0, 0.14), (0.16, 3.60, 0.30), "M_Dorm_WoodWorn", bevel=0.02)
    for sx in (-2.90, 0.0, 2.90):
        for sy in (-1.80, 1.80):
            wb.add_box((sx, sy, 0.22), (0.18, 0.18, 0.48), "M_Nature_Bark", bevel=0.02)

    # Base tilled soil bed + 6 sculpted raised furrow ridges along X
    wb.add_box((0.0, 0.0, 0.09), (5.64, 3.44, 0.18), "M_Work_TilledSoil")
    for fi in range(6):
        fy = -1.35 + fi * 0.54
        wb.add_cylinder((0.0, fy, 0.18), 0.20, 5.50, "M_Work_TilledSoil", segments=8, rot=(0.0, math.pi * 0.5, 0.0))

        # Populate each furrow with alternating leafy potato/cabbage mounds & tall cornstalks!
        for ci in range(7):
            cx = -2.25 + ci * 0.75 + (0.12 if fi % 2 else -0.10)
            if fi < 3:
                # Lush leafy cabbage/potato mound
                wb.add_leaf_mound((cx, fy, 0.36), (0.28, 0.26, 0.22), "M_Work_CropGreen", seed=fi * 20 + ci)
            else:
                # Tall stylized cornstalk w/ angled leaves & golden corn ear!
                h_stalk = 1.15 + ((ci + fi) % 3) * 0.18
                wb.add_cylinder((cx, fy, 0.20 + h_stalk * 0.5), 0.045, h_stalk, "M_Work_CropGreen", segments=6, r2=0.022)
                for li in range(3):
                    la = li * 2.1 + ci
                    lz = 0.48 + li * 0.26
                    wb.add_box((cx + math.cos(la) * 0.18, fy + math.sin(la) * 0.18, lz), (0.38, 0.08, 0.025), "M_Work_CropGreen", rot=(0.0, 0.45, la))
                wb.add_cylinder((cx + 0.08, fy, 0.75), 0.055, 0.22, "M_Work_HayStraw", segments=7, rot=(0.25, 0.3, ci))

    # Crooked wooden crop marker sign at front corner
    wb.add_cylinder((3.15, -1.55, 0.48), 0.045, 0.96, "M_Dorm_WoodWorn", segments=7)
    wb.add_box((3.15, -1.55, 0.82), (0.06, 0.62, 0.34), "M_Dorm_WoodWorn", rot=(0.08, 0.0, 0.15), bevel=0.01)

    return wb.finalize_and_export(os.path.join(OUT_DIR, "SM_Farm_TilledPlot.fbx"))


# ---------------------------------------------------------------------------
# 2. SM_Farm_Shed (Weathered Red Barn-Wood Farm Shed — Walkable Interior!)
# ---------------------------------------------------------------------------
def build_farm_shed():
    reset_scene()
    wb = WorkBuilder("SM_Farm_Shed", uv_cube_size=2.6)

    # 6.4m (X: -3.2..+3.2) x 4.6m (Y: -2.3..+2.3), height 3.0m walls, 4.0m ridge, +X open doorway!
    wb.add_box((0.0, 0.0, -0.22), (6.8, 5.0, 0.44), "M_Dorm_ConcreteDark", bevel=0.04)  # Foundation skirt
    wb.add_box((0.0, 0.0, 0.02), (6.2, 4.4, 0.04), "M_Dorm_WoodWorn")

    # Back wall (-X), Side walls (-Y, +Y w/ open shuttered window)
    wb.add_box((-3.10, 0.0, 1.50), (0.20, 4.6, 3.00), "M_Work_RedBarnWood")
    wb.add_box((-3.10, 0.0, 3.35), (0.20, 3.4, 0.70), "M_Work_RedBarnWood")
    wb.add_box((0.0, -2.20, 1.50), (6.4, 0.20, 3.00), "M_Work_RedBarnWood")
    # +Y side wall w/ open window (X = -0.8..+0.8, Z = 1.1..2.1)
    wb.add_box((0.0, 2.20, 0.55), (6.4, 0.20, 1.10), "M_Work_RedBarnWood")
    wb.add_box((0.0, 2.20, 2.55), (6.4, 0.20, 0.90), "M_Work_RedBarnWood")
    wb.add_box((-2.00, 2.20, 1.60), (2.4, 0.20, 1.00), "M_Work_RedBarnWood")
    wb.add_box((2.00, 2.20, 1.60), (2.4, 0.20, 1.00), "M_Work_RedBarnWood")
    # Open wooden window shutters
    wb.add_box((-1.15, 2.34, 1.60), (0.68, 0.06, 1.02), "M_Dorm_WoodWorn", rot=(0.0, 0.0, 0.25), bevel=0.01)
    wb.add_box((1.15, 2.34, 1.60), (0.68, 0.06, 1.02), "M_Dorm_WoodWorn", rot=(0.0, 0.0, -0.25), bevel=0.01)

    # Front wall (+X) with wide open barn doorway (Y = -1.0..+1.0, Z = 0..2.45) + swung-open barn doors!
    wb.add_box((3.10, -1.65, 1.50), (0.20, 1.30, 3.00), "M_Work_RedBarnWood")
    wb.add_box((3.10, 1.65, 1.50), (0.20, 1.30, 3.00), "M_Work_RedBarnWood")
    wb.add_box((3.10, 0.0, 2.72), (0.20, 2.00, 0.56), "M_Work_RedBarnWood")
    wb.add_box((3.10, 0.0, 3.35), (0.20, 3.4, 0.70), "M_Work_RedBarnWood")
    # Swung-open X-braced wooden barn doors!
    for side in (-1, 1):
        wb.add_box((3.55, side * 1.35, 1.20), (0.98, 0.08, 2.38), "M_Dorm_WoodWorn", rot=(0.0, 0.0, side * 0.42), bevel=0.015)

    # Pitched Corrugated Scrap Metal Roof (Teal + Orange patch) + Timber Corner Posts
    ang = math.atan2(0.95, 2.65)
    slen = math.hypot(0.95, 2.65) + 0.25
    wb.add_corrugated_panel((0.0, -1.35, 3.42), 7.10, slen, 0.06, 10, "M_Dorm_RoofTeal", rot=(ang, 0.0, 0.0))
    wb.add_corrugated_panel((0.0, 1.35, 3.42), 7.10, slen, 0.06, 10, "M_Dorm_CorrugatedOrg", rot=(-ang, 0.0, 0.0))
    wb.add_box((0.0, 0.0, 3.96), (7.25, 0.34, 0.14), "M_Dorm_RustyIron", bevel=0.02)

    # Exterior rainwater barrel + rusty downspout + porch lamp
    wb.add_cylinder((2.55, -2.75, 0.48), 0.36, 0.96, "M_Dorm_CobaltBlue", segments=14)
    wb.add_cylinder((2.55, -2.35, 1.95), 0.05, 2.10, "M_Dorm_RustyIron", segments=8)
    wb.add_cylinder((3.32, 0.0, 2.62), 0.12, 0.22, "M_Dorm_LampGlow", segments=8)

    # Interior wooden workbench + seed sacks + crates!
    wb.add_box((-2.45, 0.0, 0.86), (0.95, 3.20, 0.10), "M_Dorm_WoodWorn", bevel=0.015)
    for ly in (-1.45, 1.45):
        for lx in (-2.82, -2.08):
            wb.add_box((lx, ly, 0.42), (0.10, 0.10, 0.84), "M_Dorm_WoodWorn")
    # Plump burlap seed sacks on floor
    wb.add_leaf_mound((-1.6, -1.45, 0.38), (0.34, 0.28, 0.42), "M_Work_HayStraw", seed=71)
    wb.add_leaf_mound((-1.1, -1.55, 0.36), (0.32, 0.28, 0.38), "M_Work_HayStraw", seed=72)
    wb.add_box((-1.9, 1.55, 0.38), (0.76, 0.76, 0.76), "M_Dorm_WoodWorn", rot=(0.0, 0.0, 0.18), bevel=0.02)

    return wb.finalize_and_export(os.path.join(OUT_DIR, "SM_Farm_Shed.fbx"))


# ---------------------------------------------------------------------------
# 3. SM_Farm_HayAndCart (Tied Golden Hay Bales + Wooden Farm Wheelbarrow!)
# ---------------------------------------------------------------------------
def build_farm_hay_and_cart():
    reset_scene()
    wb = WorkBuilder("SM_Farm_HayAndCart", uv_cube_size=1.2)

    # 2 Stacked rectangular hay bales + 1 large round hay bale wrapped in rusty twine
    wb.add_box((-0.65, -0.35, 0.35), (1.35, 0.78, 0.70), "M_Work_HayStraw", rot=(0.0, 0.0, 0.12), bevel=0.06)
    wb.add_box((-0.55, -0.32, 1.00), (1.28, 0.74, 0.64), "M_Work_HayStraw", rot=(0.0, 0.0, -0.18), bevel=0.06)
    # Baling twine bands around rectangular bales
    for tx in (-0.95, -0.35):
        wb.add_box((tx, -0.35, 0.35), (0.04, 0.81, 0.73), "M_Dorm_RustyIron", rot=(0.0, 0.0, 0.12))
    # Large round hay bale
    wb.add_cylinder((0.75, -0.45, 0.62), 0.62, 1.15, "M_Work_HayStraw", segments=16, rot=(math.pi * 0.5, 0.0, 0.35))

    # Detailed Wooden Farm Wheelbarrow at (0.35, 0.95, 0.0)
    wx, wy = 0.35, 0.95
    # Spoked front wheel
    wb.add_cylinder((wx + 0.78, wy, 0.28), 0.28, 0.09, "M_Dorm_RustyIron", segments=14, rot=(math.pi * 0.5, 0.0, 0.0))
    wb.add_cylinder((wx + 0.78, wy, 0.28), 0.18, 0.10, "M_Dorm_WoodWorn", segments=12, rot=(math.pi * 0.5, 0.0, 0.0))
    # Two long wooden handles + rear support legs
    for sy in (-0.28, 0.28):
        wb.add_tube((wx - 0.85, wy + sy, 0.56), (wx + 0.82, wy + sy * 0.45, 0.28), 0.036, "M_Dorm_WoodWorn")
        wb.add_tube((wx - 0.35, wy + sy, 0.44), (wx - 0.42, wy + sy, 0.0), 0.032, "M_Dorm_RustyIron")
    # Deep wooden hopper tray filled with dark tilled soil!
    wb.add_box((wx + 0.08, wy, 0.62), (0.98, 0.68, 0.38), "M_Dorm_WoodWorn", rot=(0.0, -0.14, 0.0), bevel=0.02)
    wb.add_leaf_mound((wx + 0.08, wy, 0.82), (0.42, 0.28, 0.16), "M_Work_TilledSoil", seed=88)

    return wb.finalize_and_export(os.path.join(OUT_DIR, "SM_Farm_HayAndCart.fbx"))


# ---------------------------------------------------------------------------
# 4. SM_Farm_WoodFence (4.0m Rustic Split-Rail Prison Farm Fence)
# ---------------------------------------------------------------------------
def build_farm_fence():
    reset_scene()
    wb = WorkBuilder("SM_Farm_WoodFence", uv_cube_size=1.8)
    for sx in (-1.92, 0.0, 1.92):
        wb.add_cylinder((sx, 0.0, 0.52), 0.085, 1.45, "M_Nature_Bark", segments=8)
    for rz in (0.48, 0.96):
        wb.add_box((0.0, 0.05, rz), (4.05, 0.08, 0.12), "M_Dorm_WoodWorn", rot=(0.0, 0.015, 0.0), bevel=0.012)
    return wb.finalize_and_export(os.path.join(OUT_DIR, "SM_Farm_WoodFence.fbx"))


# ---------------------------------------------------------------------------
# 5. SM_Log_SawmillShelter (Timber Logging Canopy + Circular Saw Bench + Log!)
# ---------------------------------------------------------------------------
def build_sawmill_shelter():
    reset_scene()
    wb = WorkBuilder("SM_Log_SawmillShelter", uv_cube_size=2.6)

    # Heavy timber deck pad (7.4m x 4.8m) + 6 stout corner/mid timber posts
    wb.add_box((0.0, 0.0, -0.22), (7.6, 5.0, 0.44), "M_Dorm_ConcreteDark", bevel=0.04)
    wb.add_box((0.0, 0.0, 0.04), (7.2, 4.6, 0.08), "M_Dorm_WoodWorn")
    for px in (-3.35, 0.0, 3.35):
        for py in (-2.05, 2.05):
            wb.add_cylinder((px, py, 1.60), 0.15, 3.20, "M_Nature_Bark", segments=9)
            # Angled knee braces
            wb.add_tube((px, py, 2.35), (px, py * 0.65, 3.05), 0.075, "M_Dorm_WoodWorn")
        # Overhead tie beam
        wb.add_box((px, 0.0, 3.12), (0.22, 4.40, 0.22), "M_Dorm_WoodWorn", bevel=0.02)

    # Pitched Corrugated Orange + Dirty Steel Roof
    ang = math.atan2(0.85, 2.55)
    slen = math.hypot(0.85, 2.55) + 0.25
    wb.add_corrugated_panel((0.0, -1.30, 3.55), 7.80, slen, 0.06, 10, "M_Dorm_CorrugatedOrg", rot=(ang, 0.0, 0.0))
    wb.add_corrugated_panel((0.0, 1.30, 3.55), 7.80, slen, 0.06, 10, "M_Dorm_DirtySteel", rot=(-ang, 0.0, 0.0))
    wb.add_box((0.0, 0.0, 4.02), (7.95, 0.34, 0.14), "M_Dorm_RustyIron", bevel=0.02)

    # DETAILED INDUSTRIAL CIRCULAR SAW BENCH IN CENTER!
    wb.add_box((0.0, 0.0, 0.92), (3.40, 1.18, 0.12), "M_Dorm_DirtySteel", bevel=0.015)
    for lx in (-1.55, 0.0, 1.55):
        for ly in (-0.50, 0.50):
            wb.add_box((lx, ly, 0.46), (0.10, 0.10, 0.92), "M_Dorm_RustyIron")
    # Rusty electric/diesel motor box underneath saw table + exhaust pipe
    wb.add_box((-0.75, 0.0, 0.42), (0.85, 0.65, 0.58), "M_Dorm_RoofTeal", bevel=0.02)
    wb.add_cylinder((-0.75, -0.45, 0.72), 0.06, 0.65, "M_Dorm_RustyIron", segments=8)
    # Large Circular Steel Sawblade sticking up through table slot!
    wb.add_cylinder((0.25, 0.0, 0.98), 0.44, 0.025, "M_Dorm_DirtySteel", segments=24, rot=(math.pi * 0.5, 0.0, 0.0))
    wb.add_cylinder((0.25, 0.0, 0.98), 0.10, 0.06, "M_Dorm_RustyIron", segments=10, rot=(math.pi * 0.5, 0.0, 0.0))
    # Saw blade safety guard hood (Barrel Yellow!)
    wb.add_box((0.25, 0.0, 1.46), (0.55, 0.14, 0.18), "M_Dorm_BarrelYellow", bevel=0.015)
    # Half-sawn timber log resting right on the saw table!
    wb.add_cylinder((-0.55, 0.12, 1.16), 0.18, 1.65, "M_Nature_Bark", segments=12, rot=(0.0, math.pi * 0.5, 0.0), cap_mat="M_Work_CutLogEnd")
    # Sawdust pile underneath sawblade
    wb.add_leaf_mound((0.25, 0.0, 0.16), (0.78, 0.65, 0.24), "M_Work_HayStraw", seed=91)

    # 2 Hanging Warm Cage Work Lamps
    for lx in (-1.65, 1.65):
        wb.add_cylinder((lx, 0.0, 2.82), 0.025, 0.40, "M_Dorm_RustyIron", segments=6)
        wb.add_cylinder((lx, 0.0, 2.60), 0.22, 0.10, "M_Dorm_DirtySteel", segments=10, r2=0.10)
        wb.add_cylinder((lx, 0.0, 2.50), 0.09, 0.14, "M_Dorm_LampGlow", segments=8)

    return wb.finalize_and_export(os.path.join(OUT_DIR, "SM_Log_SawmillShelter.fbx"))


# ---------------------------------------------------------------------------
# 6. SM_Log_TimberStack (12 Cut Logs w/ Growth-Ring Ends + Sawn Planks!)
# ---------------------------------------------------------------------------
def build_timber_stack():
    reset_scene()
    wb = WorkBuilder("SM_Log_TimberStack", uv_cube_size=1.6)

    # 4-row pyramid of 10 heavy cut timber logs (bark sides + concentric growth-ring ends!)
    rows = [
        (4, 0.24, 0.48),
        (3, 0.66, 0.46),
        (2, 1.06, 0.44),
        (1, 1.44, 0.42),
    ]
    rng = random.Random(333)
    for count, lz, step in rows:
        for i in range(count):
            ly = (i - (count - 1) * 0.5) * step
            ln = 3.85 + rng.uniform(-0.18, 0.18)
            wb.add_cylinder((rng.uniform(-0.1, 0.1), ly, lz), 0.22, ln, "M_Nature_Bark", segments=12, rot=(0.0, math.pi * 0.5, 0.0), cap_mat="M_Work_CutLogEnd")

    # Side upright retaining timber stakes
    for sx in (-1.35, 1.35):
        for sy in (-1.08, 1.08):
            wb.add_cylinder((sx, sy, 0.85), 0.085, 1.75, "M_Dorm_WoodWorn", segments=8)

    # Neat stack of freshly-sawn lumber planks beside the logs!
    for pz in range(5):
        for py in range(3):
            wb.add_box((0.25, 1.65 + py * 0.28, 0.08 + pz * 0.11), (2.85, 0.24, 0.08), "M_Work_CutLogEnd", rot=(0.0, 0.0, 0.04), bevel=0.008)

    return wb.finalize_and_export(os.path.join(OUT_DIR, "SM_Log_TimberStack.fbx"))


# ---------------------------------------------------------------------------
# 7. SM_Log_ChoppingStation (Stump w/ Embedded Axe, Split Firewood, Sawhorse & Fuel Drum)
# ---------------------------------------------------------------------------
def build_chopping_station():
    reset_scene()
    wb = WorkBuilder("SM_Log_ChoppingStation", uv_cube_size=1.2)

    # Thick flared chopping stump at (0, 0, 0)
    wb.add_cylinder((0.0, 0.0, 0.36), 0.46, 0.72, "M_Nature_Bark", segments=14, r2=0.38, cap_mat="M_Work_CutLogEnd")
    # Detailed Woodcutter's Axe embedded at an angle in top of stump!
    wb.add_box((0.02, 0.0, 0.78), (0.24, 0.045, 0.18), "M_Dorm_DirtySteel", rot=(0.0, 0.32, 0.25), bevel=0.008)
    wb.add_tube((0.05, 0.02, 0.84), (0.48, 0.14, 1.36), 0.026, "M_Dorm_WoodWorn", segments=8)

    # Scattered split firewood logs around stump
    for pos, rot in (
        ((-0.65, 0.35, 0.10), (0.0, math.pi * 0.5, 0.4)),
        ((-0.55, 0.55, 0.10), (0.0, math.pi * 0.5, 0.7)),
        ((0.52, -0.48, 0.10), (0.0, math.pi * 0.5, -0.5)),
        ((0.40, -0.62, 0.22), (0.15, math.pi * 0.45, -0.2)),
    ):
        wb.add_cylinder(pos, 0.095, 0.62, "M_Nature_Bark", segments=8, rot=rot, cap_mat="M_Work_CutLogEnd")

    # Wooden X-Sawhorse holding a log at (-1.35, -0.65)
    shx, shy = -1.35, -0.65
    for dx in (-0.52, 0.52):
        wb.add_tube((shx + dx, shy - 0.36, 0.0), (shx + dx, shy + 0.32, 0.92), 0.045, "M_Dorm_WoodWorn")
        wb.add_tube((shx + dx, shy + 0.36, 0.0), (shx + dx, shy - 0.32, 0.92), 0.045, "M_Dorm_WoodWorn")
    wb.add_box((shx, shy, 0.52), (1.15, 0.08, 0.08), "M_Dorm_WoodWorn")
    wb.add_cylinder((shx, shy, 0.74), 0.14, 1.85, "M_Nature_Bark", segments=10, rot=(0.0, math.pi * 0.5, 0.0), cap_mat="M_Work_CutLogEnd")

    # Barrel-Yellow fuel oil drum beside chopping station
    wb.add_cylinder((1.05, 0.55, 0.46), 0.32, 0.92, "M_Dorm_BarrelYellow", segments=14)
    wb.add_cylinder((1.05, 0.55, 0.30), 0.34, 0.04, "M_Dorm_RustyIron", segments=14)
    wb.add_cylinder((1.05, 0.55, 0.64), 0.34, 0.04, "M_Dorm_RustyIron", segments=14)

    return wb.finalize_and_export(os.path.join(OUT_DIR, "SM_Log_ChoppingStation.fbx"))


# ---------------------------------------------------------------------------
# 8. SM_Fish_GrandPier (16.0m x 4.6m Weathered Wooden Fishing Pier + Rope Rails + Lantern Arch!)
# ---------------------------------------------------------------------------
def build_grand_fishing_pier():
    reset_scene()
    wb = WorkBuilder("SM_Fish_GrandPier", uv_cube_size=2.0)

    # Runs along X from -8.0m (shore) to +8.0m (deep ocean), Width 4.6m (-2.3..+2.3), Deck top Z=0.0
    rng = random.Random(444)
    for sy in (-1.95, -0.65, 0.65, 1.95):
        wb.add_box((0.0, sy, -0.18), (16.0, 0.22, 0.24), "M_Dorm_WoodWorn", bevel=0.015)

    # 7 Piling stations along 16m pier (14 deep timber pilings!)
    piling_xs = [-7.2, -4.8, -2.4, 0.0, 2.4, 4.8, 7.2]
    for idx, px in enumerate(piling_xs):
        wb.add_box((px, 0.0, -0.34), (0.24, 4.70, 0.24), "M_Dorm_WoodWorn", bevel=0.015)
        for sy in (-2.18, 2.18):
            h_top = 1.05 if (idx % 2 == 0) else 0.14
            z_bot = -4.60
            wb.add_cylinder((px, sy, (h_top + z_bot) * 0.5), 0.17, h_top - z_bot, "M_Nature_Bark", segments=10)
            if h_top > 0.5:
                wb.add_cylinder((px, sy, h_top - 0.18), 0.182, 0.09, "M_Dorm_RustyIron", segments=10)

    # Sagging maritime guard ropes between tall bollard posts on both sides!
    tall_xs = [-7.2, -2.4, 2.4, 7.2]
    for i in range(len(tall_xs) - 1):
        for sy in (-2.18, 2.18):
            wb.add_rope((tall_xs[i], sy, 0.90), (tall_xs[i + 1], sy, 0.90), sag=0.22, rad=0.032, mat_name="M_Work_FishNet")

    # 46 Individual slightly uneven weathered wooden deck planks!
    n_planks = 46
    step = 15.8 / n_planks
    for i in range(n_planks):
        px = -7.9 + (i + 0.5) * step
        wb.add_box((px, rng.uniform(-0.04, 0.04), -0.035 + rng.uniform(-0.008, 0.008)),
                   (step - 0.025, 4.52 + rng.uniform(-0.08, 0.08), 0.07),
                   "M_Dorm_WoodWorn", rot=(0.0, rng.uniform(-0.015, 0.015), 0.0), bevel=0.008)

    # Timber Entrance Lantern Archway at shore end (X = -7.2)
    for sy in (-2.18, 2.18):
        wb.add_cylinder((-7.2, sy, 1.95), 0.14, 3.90, "M_Nature_Bark", segments=9)
    wb.add_box((-7.2, 0.0, 3.65), (0.24, 4.90, 0.24), "M_Dorm_WoodWorn", bevel=0.02)
    wb.add_box((-7.2, 0.0, 3.98), (0.14, 2.40, 0.48), "M_Dorm_RoofTeal", rot=(0.02, 0.0, 0.0), bevel=0.015)
    # 2 Hanging Warm Pier Lanterns under arch
    for sy in (-1.45, 1.45):
        wb.add_cylinder((-7.2, sy, 3.35), 0.02, 0.35, "M_Dorm_RustyIron", segments=6)
        wb.add_cylinder((-7.2, sy, 3.12), 0.11, 0.20, "M_Dorm_LampGlow", segments=8)

    return wb.finalize_and_export(os.path.join(OUT_DIR, "SM_Fish_GrandPier.fbx"))


# ---------------------------------------------------------------------------
# 9. SM_Fish_ShackAndRack (Coastal Bait Shack w/ Lifebuoy + A-Frame Drying/Net Rack!)
# ---------------------------------------------------------------------------
def build_fish_shack_and_rack():
    reset_scene()
    wb = WorkBuilder("SM_Fish_ShackAndRack", uv_cube_size=2.2)

    # Bait & Tackle Shack (-1.2, 0, 0): 4.2m x 3.4m x 3.2m
    wb.add_box((-1.2, 0.0, -0.25), (4.6, 3.8, 0.50), "M_Dorm_WoodWorn", bevel=0.03)
    wb.add_box((-3.20, 0.0, 1.40), (0.18, 3.4, 2.80), "M_Dorm_WoodWorn")
    wb.add_box((-1.20, -1.62, 1.40), (4.2, 0.18, 2.80), "M_Dorm_RoofTeal")
    wb.add_box((-1.20, 1.62, 1.40), (4.2, 0.18, 2.80), "M_Dorm_RoofTeal")
    # Front wall (+X = +0.85) with wide open serving counter window!
    wb.add_box((0.82, 0.0, 0.52), (0.18, 3.4, 1.04), "M_Dorm_WoodWorn")
    wb.add_box((0.82, 0.0, 2.48), (0.18, 3.4, 0.64), "M_Dorm_WoodWorn")
    wb.add_box((0.82, -1.35, 1.60), (0.18, 0.72, 1.15), "M_Dorm_WoodWorn")
    wb.add_box((0.82, 1.35, 1.60), (0.18, 0.72, 1.15), "M_Dorm_WoodWorn")
    wb.add_box((0.92, 0.0, 1.06), (0.48, 2.15, 0.08), "M_Dorm_WoodWorn", bevel=0.015)  # Serving counter!
    # Sloped corrugated roof + awning
    wb.add_corrugated_panel((-1.05, 0.0, 3.05), 5.20, 4.10, 0.06, 10, "M_Dorm_CorrugatedOrg", rot=(0.0, 0.14, 0.0))

    # Stop-Red & White Lifebuoy Ring mounted on +Y shack wall!
    for i in range(12):
        a0 = (i / 12.0) * math.pi * 2.0
        a1 = ((i + 1) / 12.0) * math.pi * 2.0
        am = 0.5 * (a0 + a1)
        bm = "M_Dorm_StopRed" if (i % 3 == 0) else "M_Dorm_Pillow"
        wb.add_box((-1.2 + math.cos(am) * 0.36, 1.76, 1.75 + math.sin(am) * 0.36), (0.20, 0.11, 0.13), bm, rot=(0.0, -am, 0.0), bevel=0.02)

    # Adjacent Wooden A-Frame Fish-Drying & Net Rack at (X = +2.4, Y = -0.3)
    for dy in (-1.35, 1.35):
        wb.add_tube((1.85, dy, 0.0), (2.40, dy, 2.25), 0.065, "M_Dorm_WoodWorn")
        wb.add_tube((2.95, dy, 0.0), (2.40, dy, 2.25), 0.065, "M_Dorm_WoodWorn")
    wb.add_cylinder((2.40, 0.0, 2.22), 0.06, 3.10, "M_Dorm_WoodWorn", segments=8, rot=(math.pi * 0.5, 0.0, 0.0))
    # Draped fishing net panel hanging from top bar!
    wb.add_box((2.40, -0.55, 1.35), (0.06, 1.45, 1.65), "M_Work_FishNet", rot=(0.0, 0.14, 0.0))
    # 4 Hanging stylized silvery-teal fish drying on the right side of the rack!
    for fi in range(4):
        fy = 0.35 + fi * 0.28
        wb.add_tube((2.40, fy, 2.20), (2.40, fy, 1.75), 0.012, "M_Work_FishNet")
        wb.add_cylinder((2.40, fy, 1.55), 0.09, 0.42, "M_Dorm_RoofTeal", segments=8, r2=0.03)

    return wb.finalize_and_export(os.path.join(OUT_DIR, "SM_Fish_ShackAndRack.fbx"))


# ---------------------------------------------------------------------------
# 10. SM_Fish_CratesAndRods (Fish-Filled Crates, Bait Barrel, 3 Fishing Rods & Lantern!)
# ---------------------------------------------------------------------------
def build_fish_crates_and_rods():
    reset_scene()
    wb = WorkBuilder("SM_Fish_CratesAndRods", uv_cube_size=1.2)

    # 2 Wooden Fish Crates packed with stylized fish!
    wb.add_box((-0.45, -0.25, 0.24), (0.88, 0.62, 0.48), "M_Dorm_WoodWorn", rot=(0.0, 0.0, 0.14), bevel=0.015)
    wb.add_box((0.45, -0.35, 0.22), (0.82, 0.58, 0.44), "M_Dorm_WoodWorn", rot=(0.0, 0.0, -0.22), bevel=0.015)
    for fi in range(5):
        wb.add_cylinder((-0.65 + fi * 0.12, -0.25 + (fi % 2) * 0.12, 0.49), 0.075, 0.44, "M_Dorm_RoofTeal", segments=8, rot=(0.15, math.pi * 0.48, 0.3 + fi * 0.4), r2=0.025)

    # Wooden Bait Barrel + Glowing Maritime Lantern on top!
    wb.add_cylinder((0.55, 0.45, 0.44), 0.32, 0.88, "M_Dorm_WoodWorn", segments=14)
    wb.add_cylinder((0.55, 0.45, 0.24), 0.335, 0.05, "M_Dorm_RustyIron", segments=14)
    wb.add_cylinder((0.55, 0.45, 0.66), 0.335, 0.05, "M_Dorm_RustyIron", segments=14)
    wb.add_cylinder((0.55, 0.45, 0.99), 0.09, 0.20, "M_Dorm_LampGlow", segments=8)
    wb.add_cylinder((0.55, 0.45, 1.11), 0.13, 0.05, "M_Dorm_RustyIron", segments=8)

    # Wooden Rod Rack + 3 Leaning Bamboo/Wood Fishing Rods with Reels!
    wb.add_box((-0.55, 0.65, 0.38), (0.95, 0.14, 0.76), "M_Dorm_WoodWorn", bevel=0.015)
    for ri in range(3):
        rx = -0.82 + ri * 0.28
        wb.add_tube((rx, 0.65, 0.05), (rx + 0.12, 0.95, 2.35), 0.022, "M_Work_HayStraw", segments=7)
        wb.add_cylinder((rx + 0.04, 0.72, 0.58), 0.065, 0.08, "M_Dorm_DirtySteel", segments=10, rot=(0.0, math.pi * 0.5, 0.0))

    return wb.finalize_and_export(os.path.join(OUT_DIR, "SM_Fish_CratesAndRods.fbx"))


# ---------------------------------------------------------------------------
# Smoothly Grade Farm & Logging Camp Terraces on SM_MainIsland_Grass.obj
# ---------------------------------------------------------------------------
def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def rect_sdf(x, y, x0, x1, y0, y1):
    return math.hypot(max(x0 - x, 0.0, x - x1), max(y0 - y, 0.0, y - y1))


def grade_workzone_terraces():
    obj_path = os.path.join(LOWPOLY_DIR, "SM_MainIsland_Grass.obj")
    with open(obj_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    # Two clean terraces (in OBJ coords: Y_obj = -Y_ue!)
    # 1) Farm Terrace: UE (-5200, -6800) -> OBJ (-5200, +6800), 26m x 22m, Z = 640
    # 2) Logging Camp Terrace: UE (-4800, +5200) -> OBJ (-4800, -5200), 22m x 18m, Z = 480
    terraces = [
        (-6500.0, -3900.0, 5700.0, 7900.0, 640.0, 950.0),
        (-5900.0, -3700.0, -6100.0, -4300.0, 480.0, 950.0),
    ]

    mod = 0
    out_lines = []
    for line in lines:
        if line.startswith("v "):
            parts = line.split()
            x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
            nz = z
            changed = False
            for x0, x1, y0, y1, tz, blend in terraces:
                d = rect_sdf(x, y, x0, x1, y0, y1)
                if d < blend:
                    w = 1.0 - smoothstep(0.0, blend, d)
                    nz = nz * (1.0 - w) + tz * w
                    changed = True
            if changed:
                out_lines.append(f"v {x:.4f} {y:.4f} {nz:.4f}\n")
                mod += 1
            else:
                out_lines.append(line)
        else:
            out_lines.append(line)

    with open(obj_path, "w", encoding="utf-8") as f:
        f.writelines(out_lines)
    print(f"[TERRACES] Smoothly graded {mod} Main Island vertices for Farm & Logging Camp terraces!")


if __name__ == "__main__":
    print("=== Building 10 Detailed Main Island Work Zone Assets ===")
    build_farm_plot()
    build_farm_shed()
    build_farm_hay_and_cart()
    build_farm_fence()
    build_sawmill_shelter()
    build_timber_stack()
    build_chopping_station()
    build_grand_fishing_pier()
    build_fish_shack_and_rack()
    build_fish_crates_and_rods()
    grade_workzone_terraces()
    print("=== ALL 10 WORK ZONE ASSETS & TERRACES READY ===")

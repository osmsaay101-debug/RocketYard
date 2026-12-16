"""
Rocket Yard - Clean Secret Rocket Mine Silo (v2 — Zero Overlapping Terrain, Zero Flipped Normals, Spacious Interior!)
Fixes:
  1. Explicit outward/inward face winding (NO blind recalc_face_normals on open double-wall shell!)
  2. Clean +X timber mine tunnel (X = 9.8..14.0m) with ZERO protruding rock boxes inside the cavern
  3. Spacious, uncluttered interior workshop (scaffolds neatly along back walls, clean rails & pad)
  4. Carves BOTH SM_MainIsland_Grass.obj AND SM_MainIsland_Beach.obj cleanly around (3650, 11050)
     (shifted clear of Kisi 2's existing MineCliff/MineVein actors!)
"""

import os
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\RocketSilo")
LOWPOLY_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\LowPoly")
os.makedirs(OUT_DIR, exist_ok=True)

SILO_WORLD_X = 3650.0
SILO_WORLD_Y = 11050.0


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


MAT_COLORS = {
    "M_Nature_CliffRock":   (0.35, 0.33, 0.29),
    "M_Grass_Tex":          (0.24, 0.42, 0.20),
    "M_Nature_Bark":        (0.28, 0.19, 0.12),
    "M_Nature_Foliage":     (0.18, 0.38, 0.17),
    "M_Dorm_WoodWorn":      (0.45, 0.32, 0.20),
    "M_Dorm_RustyIron":     (0.35, 0.26, 0.20),
    "M_Dorm_DirtySteel":    (0.42, 0.45, 0.47),
    "M_Dorm_ConcreteDark":  (0.34, 0.33, 0.31),
    "M_Dorm_BarrelYellow":  (0.85, 0.68, 0.18),
    "M_Dorm_CorrugatedOrg": (0.82, 0.40, 0.15),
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
    bsdf.inputs["Roughness"].default_value = 0.80
    return mat


class SiloBuilder:
    def __init__(self, name, uv_cube_size=3.5):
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

    def add_cylinder(self, center, r1, depth, mat_name, segments=12, rot=(0.0, 0.0, 0.0), r2=None, smooth=True):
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
        self._assign(faces, mat_name, smooth=smooth)

    def add_tube(self, p0, p1, rad, mat_name, segments=6):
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

    def finalize_and_export(self, filepath, recalc_normals=False):
        if recalc_normals:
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
        print(f"[SILO EXPORT] {self.name}: {tri_count} tris, {len(self.mat_names)} mats -> {filepath}")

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


def orient_face(face, desired_dir):
    """Flip face winding if its normal points opposite to desired_dir."""
    face.normal_update()
    if face.normal.dot(desired_dir) < 0.0:
        face.normal_flip()


# ---------------------------------------------------------------------------
# 1. SM_RocketMineSilo_HillCavern (Clean Explicit-Normal Hill + Cavern + +X Mine Portal)
# ---------------------------------------------------------------------------
def build_hill_cavern():
    reset_scene()
    sb = SiloBuilder("SM_RocketMineSilo_HillCavern", uv_cube_size=4.5)

    N_ANG = 36
    N_Z = 12
    H_TOP = 13.0

    def rock_wobble(ang, t):
        return (
            0.48 * math.sin(ang * 3.0 + t * 2.2)
            + 0.30 * math.cos(ang * 5.0 - t * 3.8)
            + 0.18 * math.sin(ang * 9.0 + t * 6.0)
        )

    inner_rings, outer_rings = [], []
    for iz in range(N_Z + 1):
        t = iz / N_Z
        z_in = t * H_TOP
        z_out = -1.5 + (t ** 0.88) * (H_TOP + 1.5)
        r_in_base = 10.5 * (1.0 - t) + 5.6 * t + 0.6 * math.sin(t * math.pi)
        r_out_base = 22.0 * ((1.0 - t) ** 1.15) + 6.8 * (1.0 - (1.0 - t) ** 1.15)

        in_r, out_r = [], []
        for ia in range(N_ANG):
            ang = (ia / N_ANG) * math.pi * 2.0
            if ang > math.pi:
                ang -= math.pi * 2.0
            ca, sa = math.cos(ang), math.sin(ang)
            w = rock_wobble(ang, t)
            ri = r_in_base + w * (0.45 if t > 0.1 else 0.15)
            ro = max(ri + 1.2, r_out_base + w * 1.0)
            in_r.append(sb.bm.verts.new((ca * ri, sa * ri, z_in)))
            out_r.append(sb.bm.verts.new((ca * ro, sa * ro, z_out)))
        inner_rings.append(in_r)
        outer_rings.append(out_r)

    def is_portal_quad(ia, iz):
        ang = (ia / N_ANG) * math.pi * 2.0
        if ang > math.pi:
            ang -= math.pi * 2.0
        return (abs(ang) < 0.23) and (iz < 4)

    in_faces, out_grass_faces, out_rock_faces, rim_faces = [], [], [], []
    for iz in range(N_Z):
        for ia in range(N_ANG):
            ian = (ia + 1) % N_ANG
            if is_portal_quad(ia, iz):
                continue
            ang_mid = ((ia + 0.5) / N_ANG) * math.pi * 2.0
            out_dir = Vector((math.cos(ang_mid), math.sin(ang_mid), 0.15)).normalized()
            in_dir = Vector((-math.cos(ang_mid), -math.sin(ang_mid), -0.10)).normalized()

            f_in = sb.bm.faces.new((inner_rings[iz][ia], inner_rings[iz + 1][ia], inner_rings[iz + 1][ian], inner_rings[iz][ian]))
            orient_face(f_in, in_dir)
            in_faces.append(f_in)

            f_out = sb.bm.faces.new((outer_rings[iz][ia], outer_rings[iz][ian], outer_rings[iz + 1][ian], outer_rings[iz + 1][ia]))
            orient_face(f_out, out_dir)
            if iz >= N_Z - 2:
                out_rock_faces.append(f_out)
            else:
                out_grass_faces.append(f_out)

    # Top summit rim facing strictly UP (+Z)
    for ia in range(N_ANG):
        ian = (ia + 1) % N_ANG
        f_rim = sb.bm.faces.new((inner_rings[N_Z][ia], outer_rings[N_Z][ia], outer_rings[N_Z][ian], inner_rings[N_Z][ian]))
        orient_face(f_rim, Vector((0, 0, 1)))
        rim_faces.append(f_rim)

    sb._assign(in_faces, "M_Nature_CliffRock", smooth=False)
    sb._assign(out_rock_faces, "M_Nature_CliffRock", smooth=False)
    sb._assign(rim_faces, "M_Nature_CliffRock", smooth=False)
    sb._assign(out_grass_faces, "M_Grass_Tex", smooth=True)

    # Flat Cavern Floor & Tunnel Floor (Z = -0.7 .. 0.0)
    sb.add_cylinder((0.0, 0.0, -0.35), 11.4, 0.70, "M_Dorm_ConcreteDark", segments=28, smooth=False)
    sb.add_box((11.8, 0.0, -0.35), (6.5, 5.2, 0.70), "M_Dorm_ConcreteDark")

    # Central Raised Stone Rocket Launch Pad (Z = 0 .. 0.65m)
    sb.add_cylinder((0.0, 0.0, 0.20), 4.15, 0.40, "M_Nature_CliffRock", segments=12, r2=3.85, smooth=False)
    sb.add_cylinder((0.0, 0.0, 0.52), 3.65, 0.26, "M_Dorm_ConcreteDark", segments=12, r2=3.55, smooth=False)
    sb.add_box((4.1, 0.0, 0.26), (1.6, 2.5, 0.26), "M_Dorm_ConcreteDark", rot=(0.0, 0.26, 0.0), bevel=0.03)

    # Clean Timber-Framed Mine Tunnel Portal on +X side (X = 10.2 .. 14.4m, ZERO intrusion inside cavern!)
    for tx in (10.2, 11.6, 13.0, 14.4):
        sb.add_box((tx, -2.15, 1.95), (0.30, 0.30, 3.95), "M_Dorm_WoodWorn", bevel=0.02)
        sb.add_box((tx, 2.15, 1.95), (0.30, 0.30, 3.95), "M_Dorm_WoodWorn", bevel=0.02)
        sb.add_box((tx, 0.0, 3.92), (0.32, 4.70, 0.32), "M_Dorm_WoodWorn", bevel=0.02)
        sb.add_tube((tx, -2.05, 2.95), (tx, -1.15, 3.85), 0.10, "M_Dorm_WoodWorn", segments=6)
        sb.add_tube((tx, 2.05, 2.95), (tx, 1.15, 3.85), 0.10, "M_Dorm_WoodWorn", segments=6)
    for tz in (0.95, 2.10, 3.20):
        sb.add_box((12.3, -2.32, tz), (4.5, 0.12, 0.42), "M_Dorm_WoodWorn")
        sb.add_box((12.3, 2.32, tz), (4.5, 0.12, 0.42), "M_Dorm_WoodWorn")
    for ty in (-1.45, -0.50, 0.50, 1.45):
        sb.add_box((12.3, ty, 4.12), (4.5, 0.45, 0.12), "M_Dorm_WoodWorn")

    # Dangling Vines & Roots around sunlit chimney rim
    rng = random.Random(909)
    for vi in range(12):
        ang = (vi / 12.0) * math.pi * 2.0 + rng.uniform(-0.10, 0.10)
        r_rim = 5.45
        vx, vy = math.cos(ang) * r_rim, math.sin(ang) * r_rim
        vlen = rng.uniform(1.6, 3.2)
        p0 = (vx, vy, H_TOP + 0.05)
        p1 = (vx * 0.96, vy * 0.96, H_TOP - vlen * 0.5)
        p2 = (vx * 0.94, vy * 0.94, H_TOP - vlen)
        v_mat = "M_Nature_Foliage" if (vi % 2 == 0) else "M_Nature_Bark"
        sb.add_tube(p0, p1, 0.07, v_mat, segments=6)
        sb.add_tube(p1, p2, 0.04, v_mat, segments=5)

    return sb.finalize_and_export(os.path.join(OUT_DIR, "SM_RocketMineSilo_HillCavern.fbx"), recalc_normals=False)


# ---------------------------------------------------------------------------
# 2. SM_RocketMineSilo_Workshop (Clean, Spacious Interior Layout!)
# ---------------------------------------------------------------------------
def build_silo_workshop():
    reset_scene()
    sb = SiloBuilder("SM_RocketMineSilo_Workshop", uv_cube_size=1.8)

    # Straight Minecart Rails from Tunnel Portal (X=14.4m) to Launch Pad (X=4.4m)
    for ry in (-0.52, 0.52):
        sb.add_box((9.4, ry, 0.12), (10.2, 0.07, 0.08), "M_Dorm_RustyIron")
    for i in range(16):
        tx = 4.5 + i * 0.64
        sb.add_box((tx, 0.0, 0.04), (0.16, 1.55, 0.08), "M_Dorm_WoodWorn", bevel=0.01)

    # Parked Weathered Minecart neatly off to the side at (7.0, -3.2)
    mcx, mcy = 7.0, -3.2
    for wx in (-0.42, 0.42):
        sb.add_cylinder((mcx + wx, mcy, 0.20), 0.04, 0.92, "M_Dorm_RustyIron", segments=8, rot=(math.pi * 0.5, 0.0, 0.0))
        for wy in (-0.42, 0.42):
            sb.add_cylinder((mcx + wx, mcy + wy, 0.20), 0.19, 0.08, "M_Dorm_DirtySteel", segments=12, rot=(math.pi * 0.5, 0.0, 0.0))
    sb.add_box((mcx, mcy, 0.65), (1.35, 0.95, 0.68), "M_Dorm_DirtySteel", rot=(0.0, 0.0, 0.22), bevel=0.03)
    sb.add_box((mcx, mcy, 0.98), (1.42, 1.02, 0.08), "M_Dorm_RustyIron", rot=(0.0, 0.0, 0.22))

    # Two Tidy Wooden Scaffolding Towers tucked cleanly against back-left & back-right cavern walls!
    def add_scaffold(cx, cy, yaw, levels=2):
        rot_m = Euler((0.0, 0.0, yaw), "XYZ").to_matrix()
        def pt(lx, ly, lz):
            v = Vector((cx, cy, 0.0)) + rot_m @ Vector((lx, ly, lz))
            return (v.x, v.y, v.z)
        h_tot = levels * 2.55 + 0.85
        for sx in (-1.2, 1.2):
            for sy in (-0.85, 0.85):
                sb.add_tube(pt(sx, sy, 0.0), pt(sx, sy, h_tot), 0.085, "M_Dorm_WoodWorn", segments=7)
        for lv in range(1, levels + 1):
            zh = lv * 2.55
            for pi in range(5):
                ly = -0.72 + pi * 0.36
                sb.add_box(pt(0.0, ly, zh), (2.65, 0.30, 0.08), "M_Dorm_WoodWorn", rot=(0.0, 0.0, yaw), bevel=0.01)
            sb.add_tube(pt(-1.2, -0.85, zh + 0.95), pt(1.2, -0.85, zh + 0.95), 0.045, "M_Dorm_WoodWorn")
            sb.add_tube(pt(-1.2, -0.85, zh - 2.45), pt(1.2, -0.85, zh - 0.05), 0.04, "M_Dorm_WoodWorn")
            sb.add_tube(pt(1.2, -0.85, zh - 2.45), pt(-1.2, -0.85, zh - 0.05), 0.04, "M_Dorm_WoodWorn")
        for lx_r in (0.45, 0.95):
            sb.add_tube(pt(lx_r, 1.15, 0.0), pt(lx_r, 0.85, levels * 2.55 + 0.3), 0.038, "M_Dorm_WoodWorn")
        for r in range(levels * 7):
            t = (r + 0.5) / (levels * 7)
            lz = t * (levels * 2.55)
            ly = 1.15 * (1.0 - t) + 0.85 * t
            sb.add_tube(pt(0.45, ly, lz), pt(0.95, ly, lz), 0.025, "M_Dorm_WoodWorn")

    add_scaffold(-5.6, -4.4, 0.72, levels=2)
    add_scaffold(-5.4, 4.6, -0.78, levels=3)

    # Tidy Crates & Oil Drums along outer edges (wide open floor around launch pad!)
    for cx, cy, cz, sz, yaw in ((6.2, 3.4, 0.42, 0.90, 0.25), (6.0, 3.4, 1.16, 0.62, -0.15), (-2.6, 6.2, 0.42, 0.85, 0.40)):
        sb.add_box((cx, cy, cz), (sz, sz, sz), "M_Dorm_WoodWorn", rot=(0.0, 0.0, yaw), bevel=0.02)
    for dx, dy, dm in ((4.8, -4.8, "M_Dorm_BarrelYellow"), (5.5, -4.3, "M_Dorm_RustyIron"), (-6.4, 1.4, "M_Dorm_CorrugatedOrg")):
        sb.add_cylinder((dx, dy, 0.46), 0.32, 0.92, dm, segments=14)
        sb.add_cylinder((dx, dy, 0.30), 0.34, 0.04, "M_Dorm_DirtySteel", segments=14)
        sb.add_cylinder((dx, dy, 0.64), 0.34, 0.04, "M_Dorm_DirtySteel", segments=14)

    # 6 Hanging Warm Mine Lanterns (tunnel + scaffolding)
    for lx, ly, lz in ((10.3, -1.95, 2.55), (10.3, 1.95, 2.55), (13.8, -1.95, 2.55), (13.8, 1.95, 2.55), (-4.2, -4.2, 2.45), (-4.0, 4.4, 2.45)):
        sb.add_cylinder((lx, ly, lz + 0.22), 0.02, 0.30, "M_Dorm_RustyIron", segments=6)
        sb.add_cylinder((lx, ly, lz + 0.08), 0.14, 0.07, "M_Dorm_DirtySteel", segments=8)
        sb.add_cylinder((lx, ly, lz - 0.05), 0.09, 0.18, "M_Dorm_LampGlow", segments=8)
        sb.add_cylinder((lx, ly, lz - 0.16), 0.12, 0.05, "M_Dorm_DirtySteel", segments=8)

    return sb.finalize_and_export(os.path.join(OUT_DIR, "SM_RocketMineSilo_Workshop.fbx"), recalc_normals=True)


# ---------------------------------------------------------------------------
# 3. Carve BOTH SM_MainIsland_Grass.obj AND SM_MainIsland_Beach.obj cleanly!
# ---------------------------------------------------------------------------
def carve_main_island_mesh(filename):
    obj_path = os.path.join(LOWPOLY_DIR, filename)
    with open(obj_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    CX, CY_OBJ = SILO_WORLD_X, -SILO_WORLD_Y
    HOLE_R = 1380.0  # Wider carve so ZERO Main Island edge triangles poke into the 10.5m cavern!

    verts = []
    for line in lines:
        if line.startswith("v "):
            p = line.split()
            verts.append((float(p[1]), float(p[2]), float(p[3])))

    out_lines = []
    removed = 0
    for line in lines:
        if line.startswith("f "):
            idxs = [int(tok.split("/")[0]) - 1 for tok in line.split()[1:]]
            # Remove face if ANY vertex falls inside cavern core OR inside +X tunnel corridor!
            inside = False
            for i in idxs:
                vx, vy, _ = verts[i]
                if math.hypot(vx - CX, vy - CY_OBJ) < HOLE_R:
                    inside = True
                    break
                if (CX <= vx <= CX + 1520.0) and (abs(vy - CY_OBJ) < 360.0):
                    inside = True
                    break
            if inside:
                removed += 1
                continue
        out_lines.append(line)

    with open(obj_path, "w", encoding="utf-8") as f:
        f.writelines(out_lines)
    print(f"[CARVE] {filename}: removed {removed} faces inside cavern+tunnel around ({CX}, {CY_OBJ})")


if __name__ == "__main__":
    print("=== Rebuilding Clean Rocket Mine Silo (v2) ===")
    build_hill_cavern()
    build_silo_workshop()
    carve_main_island_mesh("SM_MainIsland_Grass.obj")
    carve_main_island_mesh("SM_MainIsland_Beach.obj")
    print("=== CLEAN SILO READY ===")

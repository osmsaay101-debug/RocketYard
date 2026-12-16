"""
Rocket Yard - Giant Single Walk-In Cornfield with Secret Hidden Center Clearing!
Builds 2 cleanly separated FBX assets so players walk smoothly on the soil AND push right through tall corn:
  1. SM_Farm_BigSoilField   (16.0m x 14.0m single plowed soil field w/ furrow ridges, weathered timber border
                             & flat secret clearing in the center — solid walkable collision!)
  2. SM_Farm_CornFieldCrops (dense 2.1m - 2.5m tall cornstalks w/ curving leaves, golden corn cobs & tassels
                             forming a tall visual wall around the outer field, hiding a SECRET CENTER CLEARING
                             containing stylized exotic contraband plants, wooden pots, watering barrel & crate —
                             set to NoCollision in UE5 so players walk straight into the corn!)
"""

import os
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\WorkZones")
os.makedirs(OUT_DIR, exist_ok=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


MAT_COLORS = {
    "M_Work_TilledSoil":    (0.28, 0.19, 0.12),
    "M_Work_CropGreen":     (0.26, 0.52, 0.20),
    "M_Work_HayStraw":      (0.84, 0.70, 0.24),
    "M_Dorm_WoodWorn":      (0.46, 0.33, 0.21),
    "M_Nature_Bark":        (0.28, 0.19, 0.12),
    "M_Dorm_RoofTeal":      (0.24, 0.60, 0.58),
    "M_Dorm_CorrugatedOrg": (0.85, 0.42, 0.15),
    "M_Dorm_RustyIron":     (0.35, 0.26, 0.20),
    "M_Dorm_CobaltBlue":    (0.18, 0.36, 0.63),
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


class FieldBuilder:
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

    def add_cylinder(self, center, r1, depth, mat_name, segments=8, rot=(0.0, 0.0, 0.0), r2=None, smooth=True):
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

    def add_cornstalk(self, x, y, height, seed):
        """Tall 2.1m-2.5m Hurda-Pop cornstalk with arched leaves, golden cobs & top tassel!"""
        rng = random.Random(seed)
        lean_x = rng.uniform(-0.08, 0.08)
        lean_y = rng.uniform(-0.08, 0.08)

        # Tall tapering stalk
        self.add_cylinder((x, y, height * 0.5), 0.055, height, "M_Work_CropGreen", segments=6, rot=(lean_x, lean_y, 0.0), r2=0.022)

        # 5 Broad arching corn leaves radiating around stalk (thick enough to look lush!)
        for li in range(5):
            ang = li * 1.26 + rng.uniform(-0.25, 0.25)
            lz = 0.55 + li * ((height - 0.85) / 4.5)
            llen = rng.uniform(0.65, 0.92)
            # Base half angling out & up, tip drooping slightly
            dx, dy = math.cos(ang), math.sin(ang)
            self.add_box((x + dx * (llen * 0.35), y + dy * (llen * 0.35), lz + 0.08),
                         (llen * 0.72, 0.14, 0.025), "M_Work_CropGreen", rot=(0.0, -0.25, ang))
            self.add_box((x + dx * (llen * 0.85), y + dy * (llen * 0.85), lz - 0.02),
                         (llen * 0.52, 0.10, 0.020), "M_Work_CropGreen", rot=(0.0, 0.48, ang))

        # 1-2 Golden Corn Cobs peeking out mid-stalk!
        for ci in range(2):
            ca = rng.uniform(0, 6.28)
            cz = height * (0.48 + ci * 0.14)
            self.add_cylinder((x + math.cos(ca) * 0.10, y + math.sin(ca) * 0.10, cz),
                              0.058, 0.28, "M_Work_HayStraw", segments=6, rot=(0.25, 0.35, ca), r2=0.032)

        # Golden-tan tassel tuft at the very top of the stalk!
        self.add_cylinder((x, y, height + 0.12), 0.05, 0.28, "M_Work_HayStraw", segments=5, r2=0.01)

    def add_exotic_secret_plant(self, x, y, scale, seed):
        """Distinctive stylized contraband exotic leafy bush planted inside the hidden center clearing!"""
        rng = random.Random(seed)
        # Main woody stem
        self.add_cylinder((x, y, 0.48 * scale), 0.045 * scale, 0.95 * scale, "M_Nature_Bark", segments=6, r2=0.02 * scale)
        # 2 Tiers of radiating spiky-fan exotic fronds (Teal-Green & bright Crop-Green contrast!)
        for tier_z, n_leaves, r_len, mat_n in (
            (0.45 * scale, 7, 0.62 * scale, "M_Work_CropGreen"),
            (0.78 * scale, 7, 0.50 * scale, "M_Dorm_RoofTeal"),
            (1.02 * scale, 5, 0.32 * scale, "M_Work_CropGreen"),
        ):
            for i in range(n_leaves):
                a = (i / n_leaves) * math.pi * 2.0 + rng.uniform(-0.15, 0.15)
                dx, dy = math.cos(a), math.sin(a)
                self.add_box((x + dx * r_len * 0.5, y + dy * r_len * 0.5, tier_z),
                             (r_len, 0.13 * scale, 0.025 * scale), mat_n, rot=(0.0, 0.28, a))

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
        print(f"[CORN EXPORT] {self.name}: {tri_count} tris, {len(self.mat_names)} mats -> {filepath}")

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


def build_big_soil_field():
    reset_scene()
    fb = FieldBuilder("SM_Farm_BigSoilField", uv_cube_size=3.2)

    # Single massive 15.6m x 13.6m plowed soil field (top at Z=0.14m, deep soil skirt down to -0.45m)
    fb.add_box((0.0, 0.0, -0.16), (15.6, 13.6, 0.60), "M_Work_TilledSoil", bevel=0.06)
    # Low weathered timber curb planks around outer edges (open entry gap on +X side!)
    fb.add_box((0.0, -6.82, 0.16), (15.8, 0.22, 0.34), "M_Dorm_WoodWorn", bevel=0.02)
    fb.add_box((0.0, 6.82, 0.16), (15.8, 0.22, 0.34), "M_Dorm_WoodWorn", bevel=0.02)
    fb.add_box((-7.82, 0.0, 0.16), (0.22, 13.8, 0.34), "M_Dorm_WoodWorn", bevel=0.02)
    # +X edge split with a 2.8m wide farm entrance opening in the center
    fb.add_box((7.82, -4.2, 0.16), (0.22, 5.4, 0.34), "M_Dorm_WoodWorn", bevel=0.02)
    fb.add_box((7.82, 4.2, 0.16), (0.22, 5.4, 0.34), "M_Dorm_WoodWorn", bevel=0.02)

    # Parallel plowed furrow ridges along X (skipping the secret center clearing [-2.4..+2.4] x [-2.1..+2.1])
    for fi in range(14):
        fy = -6.0 + fi * (12.0 / 13.0)
        if abs(fy) < 2.1:
            # Left & right furrow segments leaving center secret patch flat
            fb.add_cylinder((-5.0, fy, 0.16), 0.16, 4.8, "M_Work_TilledSoil", segments=6, rot=(0.0, math.pi * 0.5, 0.0))
            fb.add_cylinder((5.0, fy, 0.16), 0.16, 4.8, "M_Work_TilledSoil", segments=6, rot=(0.0, math.pi * 0.5, 0.0))
        else:
            fb.add_cylinder((0.0, fy, 0.16), 0.16, 14.8, "M_Work_TilledSoil", segments=6, rot=(0.0, math.pi * 0.5, 0.0))

    # Secret center contraband planter box + watering barrel & sneaky crate
    fb.add_box((0.0, 0.0, 0.20), (3.8, 3.2, 0.16), "M_Work_TilledSoil", bevel=0.03)
    fb.add_cylinder((-2.15, 1.55, 0.55), 0.30, 0.82, "M_Dorm_CobaltBlue", segments=12)  # Water barrel
    fb.add_box((2.10, -1.45, 0.44), (0.72, 0.72, 0.64), "M_Dorm_WoodWorn", rot=(0.0, 0.0, 0.28), bevel=0.02)

    return fb.finalize_and_export(os.path.join(OUT_DIR, "SM_Farm_BigSoilField.fbx"))


def build_cornfield_crops():
    reset_scene()
    fb = FieldBuilder("SM_Farm_CornFieldCrops", uv_cube_size=1.8)

    rng = random.Random(777)
    # Dense grid of TALL 2.15m - 2.55m cornstalks covering the entire 15.0m x 13.0m field,
    # EXCEPT:
    #   - Secret Hidden Center Clearing: |x| < 2.6m and |y| < 2.3m (completely ringed by 4+ rows of tall corn!)
    #   - Subtle narrow hidden sneak path from +X side (y in [-0.7..+0.7] with slight S-bend so guards can't see straight in!)
    xs = [-7.0 + i * 1.16 for i in range(13)]
    ys = [-5.8 + j * 1.16 for j in range(11)]
    seed = 1
    for gx in xs:
        for gy in ys:
            x = gx + rng.uniform(-0.22, 0.22)
            y = gy + rng.uniform(-0.22, 0.22)
            # Leave secret hidden center clearing open!
            if abs(x) < 2.65 and abs(y) < 2.35:
                continue
            # Leave narrow curving sneak path on +X side (dogleg curve so sightline from outside is blocked!)
            if x >= 2.65 and abs(y - math.sin((x - 2.65) * 0.7) * 1.15) < 0.68:
                continue
            h = rng.uniform(2.15, 2.60)
            fb.add_cornstalk(x, y, h, seed)
            seed += 1

    # Inside the Secret Hidden Center Clearing: 9 Lush Stylized Exotic Contraband Plants!
    for ex in (-1.25, 0.0, 1.25):
        for ey in (-0.95, 0.0, 0.95):
            fb.add_exotic_secret_plant(
                ex + rng.uniform(-0.14, 0.14),
                ey + rng.uniform(-0.14, 0.14),
                rng.uniform(0.95, 1.25),
                seed + 500
            )
            seed += 1

    return fb.finalize_and_export(os.path.join(OUT_DIR, "SM_Farm_CornFieldCrops.fbx"))


if __name__ == "__main__":
    print("=== Building Giant Walk-In Cornfield + Secret Center Clearing ===")
    build_big_soil_field()
    build_cornfield_crops()
    print("=== CORNFIELD READY ===")

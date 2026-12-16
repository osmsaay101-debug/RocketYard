"""
Rocket Yard - High-Craft Stylized Coastal Nature Kit for Dorm Island
Sculpts 6 organic, lush, detailed FBX assets (NO crude cones or untextured primitives!):
  1. SM_Dorm_CliffRock_A   (stratified jagged coastal cliff formation, multi-lobe chiseled rock)
  2. SM_Dorm_CliffRock_B   (wide interlocking coastal boulder cluster + base rubble stones)
  3. SM_Dorm_StoneCluster  (5 varied weathered beach & hillside stones)
  4. SM_Dorm_PalmTree      (curved ringed 14-segment trunk + coconuts + 11 arched drooping V-creased palm fronds)
  5. SM_Dorm_CoastalTree   (flared roots + gnarled split trunk & 5 branches + 11 sculpted leafy canopy clouds)
  6. SM_Dorm_CoastalBush   (lush multi-clump coastal scrub bush + curving beach grass blades)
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


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_mat(name, rgb):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78
    return mat


MAT_COLORS = {
    "M_Nature_CliffRock": (0.35, 0.33, 0.29),
    "M_Nature_Bark":      (0.28, 0.19, 0.12),
    "M_Nature_PalmTrunk": (0.42, 0.31, 0.20),
    "M_Nature_Foliage":   (0.18, 0.38, 0.17),
    "M_Nature_PalmFrond": (0.20, 0.44, 0.22),
}


class NatureBuilder:
    def __init__(self, name, uv_cube_size=2.2):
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

    def _assign(self, faces, mat_name, smooth=True):
        idx = self._mat_idx(mat_name)
        for f in faces:
            if f.is_valid:
                f.material_index = idx
                f.smooth = smooth

    def add_sculpted_rock(self, center, scale_xyz, mat_name, subdiv=3, seed=0, strata=True, flat_bottom=True):
        """Creates an organic chiseled stylized rock lobe with strata ledges & angular facets."""
        rng = random.Random(seed)
        ret = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=1.0)
        verts = ret["verts"]
        # Generate 5 random directional plane-cut / ridge vectors for natural chiseled rock planes
        dirs = [Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.8, 1.0))).normalized() for _ in range(6)]
        phases = [rng.uniform(0, 6.28) for _ in range(6)]

        sx, sy, sz = scale_xyz
        cx, cy, cz = center
        for v in verts:
            p = v.co.copy()
            # Multi-frequency organic rock displacement
            disp = 0.0
            for d, ph in zip(dirs, phases):
                proj = p.dot(d)
                disp += 0.14 * math.sin(proj * 3.1 + ph) + 0.06 * math.cos(proj * 6.4 - ph)
            # Optional horizontal sedimentary cliff strata stepping
            if strata:
                disp += 0.09 * math.sin(p.z * 7.5 + p.x * 1.4)
            r = max(0.45, 1.0 + disp)
            # Flatten faceted rock faces slightly (stylized Sea of Thieves rock planes!)
            p *= r
            if p.z > 0.65:
                p.z = 0.65 + (p.z - 0.65) * 0.45  # Natural weathered top ledge
            if flat_bottom and p.z < -0.55:
                p.z = -0.55 + (p.z + 0.55) * 0.25
            v.co = Vector((cx + p.x * sx, cy + p.y * sy, cz + p.z * sz))

        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        # Stylized chiseled rock looks best with crisp flat facets!
        self._assign(faces, mat_name, smooth=False)

    def add_foliage_cloud(self, center, scale_xyz, mat_name, subdiv=2, seed=0):
        """Organically lumpy billowing painterly leaf canopy cluster."""
        rng = random.Random(seed)
        ret = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=1.0)
        verts = ret["verts"]
        sx, sy, sz = scale_xyz
        cx, cy, cz = center
        p1, p2, p3 = rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)
        for v in verts:
            p = v.co.copy()
            bump = (
                0.16 * math.sin(p.x * 4.2 + p1) * math.cos(p.y * 4.2 + p2)
                + 0.12 * math.sin(p.z * 5.0 + p3)
                + rng.uniform(-0.04, 0.04)
            )
            # Slight flattened bottom so canopy looks full and grounded on branches
            if p.z < -0.25:
                p.z *= 0.72
            p *= (1.0 + bump)
            v.co = Vector((cx + p.x * sx, cy + p.y * sy, cz + p.z * sz))
        vset = set(verts)
        faces = [f for f in self.bm.faces if all(v in vset for v in f.verts)]
        self._assign(faces, mat_name, smooth=True)

    def add_tapered_branch(self, pts, radii, mat_name, segments=10, ringed=False):
        """Smooth organic curving trunk/branch lofted along 3D polyline pts with radii."""
        rings = []
        for idx, (pt, rad) in enumerate(zip(pts, radii)):
            p = Vector(pt)
            if idx == 0:
                tang = (Vector(pts[1]) - p).normalized()
            elif idx == len(pts) - 1:
                tang = (p - Vector(pts[idx - 1])).normalized()
            else:
                tang = (Vector(pts[idx + 1]) - Vector(pts[idx - 1])).normalized()
            up = Vector((0, 0, 1)) if abs(tang.z) < 0.92 else Vector((1, 0, 0))
            side = tang.cross(up).normalized()
            binorm = side.cross(tang).normalized()

            # Ringed palm bark flares slightly at every alternate ring
            r_use = rad * (1.09 if (ringed and idx % 2 == 1) else 1.0)
            ring = []
            for s in range(segments):
                a = (s / segments) * math.pi * 2.0
                off = (side * math.cos(a) + binorm * math.sin(a)) * r_use
                ring.append(self.bm.verts.new(p + off))
            rings.append(ring)

        faces = []
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(segments):
                sn = (s + 1) % segments
                faces.append(self.bm.faces.new((r0[s], r0[sn], r1[sn], r1[s])))
        # Cap ends
        faces.append(self.bm.faces.new(list(reversed(rings[0]))))
        faces.append(self.bm.faces.new(rings[-1]))
        self._assign(faces, mat_name, smooth=True)

    def add_palm_frond(self, origin, yaw, pitch_up, length, max_width, droop, mat_name):
        """Curved, drooping, V-creased feathery tropical palm frond with 9 lengthwise segments!"""
        n_seg = 9
        ca, sa = math.cos(yaw), math.sin(yaw)
        fwd = Vector((ca, sa, 0.0))
        right = Vector((-sa, ca, 0.0))
        up = Vector((0.0, 0.0, 1.0))

        left_v, mid_v, right_v = [], [], []
        for i in range(n_seg + 1):
            t = i / n_seg
            # Arch upward then droop gracefully under gravity
            dist = t * length
            z_arc = math.sin(t * math.pi * 0.72) * (length * pitch_up) - (t ** 2.2) * droop
            center = Vector(origin) + fwd * dist + up * z_arc
            # Tapered leaf blade profile (narrow at stem, widest at 35%, pointed tip!)
            w = max_width * math.sin(min(1.0, t ** 0.72) * math.pi)
            if i == n_seg:
                w = 0.02
            v_drop = w * 0.32  # V-shaped downward crease on leaf edges for realistic 3D volume!
            mid_v.append(self.bm.verts.new(center + up * 0.04))
            left_v.append(self.bm.verts.new(center - right * w - up * v_drop))
            right_v.append(self.bm.verts.new(center + right * w - up * v_drop))

        faces = []
        for i in range(n_seg):
            # Top & bottom faces (double-sided solidity so frond is lush from every angle!)
            faces.append(self.bm.faces.new((mid_v[i], mid_v[i + 1], left_v[i + 1], left_v[i])))
            faces.append(self.bm.faces.new((mid_v[i], right_v[i], right_v[i + 1], mid_v[i + 1])))
            # Underside thickness via offset? Better: solid thin prism or backfaces?
            # Actually UE5 single-sided materials cull backfaces! So let's build a real 2.5cm thick frond!
        # Add thin underside shifted -2.5cm Z so fronds are NEVER invisible from underneath!
        left_b, mid_b, right_b = [], [], []
        for i in range(n_seg + 1):
            mid_b.append(self.bm.verts.new(mid_v[i].co - Vector((0, 0, 0.028))))
            left_b.append(self.bm.verts.new(left_v[i].co - Vector((0, 0, 0.022))))
            right_b.append(self.bm.verts.new(right_v[i].co - Vector((0, 0, 0.022))))
        for i in range(n_seg):
            faces.append(self.bm.faces.new((mid_b[i], left_b[i], left_b[i + 1], mid_b[i + 1])))
            faces.append(self.bm.faces.new((mid_b[i], mid_b[i + 1], right_b[i + 1], right_b[i])))
        self._assign(faces, mat_name, smooth=True)

    def finalize_and_export(self, filepath):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        for mname in self.mat_names:
            obj.data.materials.append(get_or_create_mat(mname, MAT_COLORS[mname]))

        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.cube_project(cube_size=self.uv_cube_size)
        bpy.ops.object.mode_set(mode="OBJECT")

        tri_count = sum(len(p.vertices) - 2 for p in mesh.polygons)
        print(f"[NATURE EXPORT] {self.name}: {tri_count} tris, {len(self.mat_names)} mats -> {filepath}")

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
# 1. SM_Dorm_CliffRock_A (Stratified Jagged Coastal Cliff Formation)
# ---------------------------------------------------------------------------
def build_cliff_a():
    reset_scene()
    nb = NatureBuilder("SM_Dorm_CliffRock_A", uv_cube_size=3.5)
    nb.add_sculpted_rock((0.0, 0.0, 1.55), (2.4, 1.9, 2.2), "M_Nature_CliffRock", subdiv=4, seed=101, strata=True)
    nb.add_sculpted_rock((-1.45, 0.65, 0.95), (1.5, 1.4, 1.4), "M_Nature_CliffRock", subdiv=3, seed=102, strata=True)
    nb.add_sculpted_rock((1.35, -0.55, 0.85), (1.6, 1.3, 1.25), "M_Nature_CliffRock", subdiv=3, seed=103, strata=True)
    nb.add_sculpted_rock((0.25, 1.25, 0.55), (1.2, 1.0, 0.85), "M_Nature_CliffRock", subdiv=3, seed=104, strata=True)
    return nb.finalize_and_export(os.path.join(OUT_DIR, "SM_Dorm_CliffRock_A.fbx"))


def build_cliff_b():
    reset_scene()
    nb = NatureBuilder("SM_Dorm_CliffRock_B", uv_cube_size=3.0)
    nb.add_sculpted_rock((0.0, 0.0, 0.95), (2.2, 1.8, 1.35), "M_Nature_CliffRock", subdiv=4, seed=201, strata=True)
    nb.add_sculpted_rock((1.55, 0.45, 0.65), (1.3, 1.2, 0.95), "M_Nature_CliffRock", subdiv=3, seed=202, strata=True)
    nb.add_sculpted_rock((-1.40, -0.40, 0.55), (1.2, 1.1, 0.80), "M_Nature_CliffRock", subdiv=3, seed=203, strata=False)
    nb.add_sculpted_rock((-0.45, 1.35, 0.30), (0.70, 0.60, 0.45), "M_Nature_CliffRock", subdiv=3, seed=204, strata=False)
    nb.add_sculpted_rock((0.85, -1.25, 0.25), (0.62, 0.55, 0.38), "M_Nature_CliffRock", subdiv=3, seed=205, strata=False)
    return nb.finalize_and_export(os.path.join(OUT_DIR, "SM_Dorm_CliffRock_B.fbx"))


def build_stone_cluster():
    reset_scene()
    nb = NatureBuilder("SM_Dorm_StoneCluster", uv_cube_size=1.8)
    nb.add_sculpted_rock((0.0, 0.0, 0.42), (0.85, 0.72, 0.58), "M_Nature_CliffRock", subdiv=3, seed=301, strata=False)
    nb.add_sculpted_rock((0.82, 0.30, 0.28), (0.52, 0.46, 0.38), "M_Nature_CliffRock", subdiv=3, seed=302, strata=False)
    nb.add_sculpted_rock((-0.68, 0.42, 0.24), (0.46, 0.40, 0.32), "M_Nature_CliffRock", subdiv=3, seed=303, strata=False)
    nb.add_sculpted_rock((-0.35, -0.62, 0.18), (0.38, 0.34, 0.26), "M_Nature_CliffRock", subdiv=2, seed=304, strata=False)
    nb.add_sculpted_rock((0.55, -0.55, 0.16), (0.34, 0.30, 0.22), "M_Nature_CliffRock", subdiv=2, seed=305, strata=False)
    return nb.finalize_and_export(os.path.join(OUT_DIR, "SM_Dorm_StoneCluster.fbx"))


# ---------------------------------------------------------------------------
# 4. SM_Dorm_PalmTree (Curved Ringed Trunk + Coconuts + 11 Arched Palm Fronds!)
# ---------------------------------------------------------------------------
def build_palm_tree():
    reset_scene()
    nb = NatureBuilder("SM_Dorm_PalmTree", uv_cube_size=1.8)

    # Graceful S-curved leaning trunk (height 6.4m, leans +1.5m along +X)
    pts, radii = [], []
    n_pts = 15
    for i in range(n_pts):
        t = i / (n_pts - 1)
        x = 1.55 * (t ** 1.45) + 0.15 * math.sin(t * math.pi)
        y = 0.22 * math.sin(t * math.pi * 1.1)
        z = -0.35 + t * 6.75
        r = 0.34 * (1.0 - t * 0.52) + (0.08 if i == 0 else 0.0)
        pts.append((x, y, z))
        radii.append(r)
    nb.add_tapered_branch(pts, radii, "M_Nature_PalmTrunk", segments=10, ringed=True)

    crown = pts[-1]
    # 4 Coconuts tucked right under the frond crown
    for ci in range(4):
        a = ci * (math.pi * 0.5) + 0.35
        nb.add_foliage_cloud(
            (crown[0] + math.cos(a) * 0.22, crown[1] + math.sin(a) * 0.22, crown[2] - 0.18),
            (0.15, 0.15, 0.18), "M_Nature_Bark", subdiv=1, seed=400 + ci
        )

    # 11 Lush Arched Drooping Palm Fronds in 2 tiers (7 lower wide fronds + 4 upper jaunty fronds)
    for i in range(7):
        yaw = i * (math.pi * 2.0 / 7.0) + 0.18
        nb.add_palm_frond(
            (crown[0], crown[1], crown[2] - 0.05), yaw,
            pitch_up=0.34 + (i % 2) * 0.06, length=3.1 + (i % 3) * 0.25,
            max_width=0.52, droop=1.65 + (i % 2) * 0.22, mat_name="M_Nature_PalmFrond"
        )
    for i in range(4):
        yaw = i * (math.pi * 2.0 / 4.0) + 0.55
        nb.add_palm_frond(
            (crown[0], crown[1], crown[2] + 0.10), yaw,
            pitch_up=0.58, length=2.25,
            max_width=0.44, droop=0.95, mat_name="M_Nature_PalmFrond"
        )

    return nb.finalize_and_export(os.path.join(OUT_DIR, "SM_Dorm_PalmTree.fbx"))


# ---------------------------------------------------------------------------
# 5. SM_Dorm_CoastalTree (Gnarled Coastal Oak: Roots + Split Branches + 11 Leaf Clouds!)
# ---------------------------------------------------------------------------
def build_coastal_tree():
    reset_scene()
    nb = NatureBuilder("SM_Dorm_CoastalTree", uv_cube_size=2.4)

    # Main gnarled curving trunk (height 4.2m)
    trunk_pts = [(0.0, 0.0, -0.40), (0.08, -0.05, 0.65), (0.22, 0.10, 1.75), (0.15, 0.18, 2.85), (0.05, 0.12, 3.85)]
    trunk_rad = [0.46, 0.34, 0.28, 0.23, 0.17]
    nb.add_tapered_branch(trunk_pts, trunk_rad, "M_Nature_Bark", segments=10)

    # 4 Flared root buttresses gripping the ground
    for i in range(4):
        a = i * (math.pi * 0.5) + 0.4
        r_pts = [
            (math.cos(a) * 0.18, math.sin(a) * 0.18, 0.65),
            (math.cos(a) * 0.58, math.sin(a) * 0.58, 0.15),
            (math.cos(a) * 0.95, math.sin(a) * 0.95, -0.25),
        ]
        nb.add_tapered_branch(r_pts, [0.22, 0.15, 0.08], "M_Nature_Bark", segments=7)

    # 5 Twisted diverging branches reaching into the leafy crown
    branches = [
        ([(0.18, 0.12, 2.45), (1.05, 0.65, 3.25), (1.75, 1.05, 3.85)], [0.18, 0.13, 0.08]),
        ([(0.15, 0.14, 2.65), (-0.85, 0.80, 3.45), (-1.55, 1.20, 4.05)], [0.17, 0.12, 0.08]),
        ([(0.12, 0.10, 2.80), (-0.75, -0.95, 3.55), (-1.35, -1.45, 4.15)], [0.16, 0.11, 0.07]),
        ([(0.14, 0.12, 2.55), (0.90, -0.85, 3.30), (1.50, -1.25, 3.90)], [0.17, 0.12, 0.07]),
        ([(0.06, 0.12, 3.65), (-0.15, 0.25, 4.65), (-0.25, 0.15, 5.25)], [0.15, 0.10, 0.06]),
    ]
    for bpts, brad in branches:
        nb.add_tapered_branch(bpts, brad, "M_Nature_Bark", segments=7)

    # 11 Overlapping Organically Sculpted Leafy Canopy Clouds (rich painterly volume!)
    clouds = [
        ((0.0, 0.0, 5.25), (1.85, 1.75, 1.35)),
        ((1.65, 0.95, 4.25), (1.55, 1.45, 1.15)),
        ((-1.50, 1.15, 4.40), (1.60, 1.40, 1.15)),
        ((-1.30, -1.35, 4.45), (1.50, 1.45, 1.10)),
        ((1.45, -1.15, 4.20), (1.45, 1.40, 1.10)),
        ((0.75, 1.45, 4.75), (1.35, 1.30, 1.05)),
        ((-0.85, -0.20, 4.95), (1.40, 1.35, 1.10)),
        ((0.85, -0.15, 4.85), (1.35, 1.25, 1.00)),
        ((-0.25, 1.25, 5.10), (1.30, 1.25, 0.95)),
        ((0.15, -1.30, 4.65), (1.35, 1.20, 1.00)),
        ((-0.15, 0.15, 5.95), (1.25, 1.15, 0.90)),
    ]
    for ci, (pos, sc) in enumerate(clouds):
        nb.add_foliage_cloud(pos, sc, "M_Nature_Foliage", subdiv=3, seed=500 + ci)

    return nb.finalize_and_export(os.path.join(OUT_DIR, "SM_Dorm_CoastalTree.fbx"))


# ---------------------------------------------------------------------------
# 6. SM_Dorm_CoastalBush (Lush Multi-Clump Coastal Scrub Bush + Beach Grass!)
# ---------------------------------------------------------------------------
def build_coastal_bush():
    reset_scene()
    nb = NatureBuilder("SM_Dorm_CoastalBush", uv_cube_size=1.4)

    clumps = [
        ((0.0, 0.0, 0.55), (0.85, 0.80, 0.65)),
        ((0.62, 0.32, 0.42), (0.62, 0.58, 0.48)),
        ((-0.58, 0.25, 0.40), (0.60, 0.55, 0.45)),
        ((-0.25, -0.55, 0.36), (0.56, 0.52, 0.42)),
        ((0.42, -0.48, 0.34), (0.50, 0.48, 0.38)),
    ]
    for ci, (pos, sc) in enumerate(clumps):
        nb.add_foliage_cloud(pos, sc, "M_Nature_Foliage", subdiv=3, seed=600 + ci)

    # 8 Arching tropical scrub/grass blades poking out around the bush
    for i in range(8):
        a = i * (math.pi * 2.0 / 8.0) + 0.2
        nb.add_palm_frond(
            (math.cos(a) * 0.35, math.sin(a) * 0.35, 0.18), a,
            pitch_up=0.45, length=1.15, max_width=0.16, droop=0.48, mat_name="M_Nature_PalmFrond"
        )

    return nb.finalize_and_export(os.path.join(OUT_DIR, "SM_Dorm_CoastalBush.fbx"))


if __name__ == "__main__":
    print("=== Sculpting High-Craft Stylized Coastal Nature Kit ===")
    build_cliff_a()
    build_cliff_b()
    build_stone_cluster()
    build_palm_tree()
    build_coastal_tree()
    build_coastal_bush()
    print("=== ALL 6 COASTAL NATURE ASSETS EXPORTED ===")

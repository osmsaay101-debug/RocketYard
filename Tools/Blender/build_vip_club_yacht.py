"""
Build the VIP Club Yacht (Boat_StripClub) from the user's Tripo 3D GLB + detailed Concept A interior.
Outputs:
  - SourceArt/Art/Ships/Boat_StripClub/Textures/T_Boat_StripClub_BC.png
  - SourceArt/Art/Ships/Boat_StripClub/Textures/T_Boat_StripClub_ORM.png
  - SourceArt/Art/Ships/Boat_StripClub/Textures/T_Boat_StripClub_N.png
  - SourceArt/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Hull.fbx
  - SourceArt/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Interior.fbx
  - SourceArt/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Gangplank.fbx
"""
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix

GLB_PATH = r"c:\Users\Taha\Downloads\20261213222043_788c0488.glb"
_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Ships\Boat_StripClub")
TEX_DIR = os.path.join(OUT_DIR, "Textures")
os.makedirs(TEX_DIR, exist_ok=True)

SCALE_FACTOR = 17.5  # ~20.0m length, ~7.5m beam, ~8.1m height
DECK_Z = 2.74        # Clean walkable flat deck surface (in meters after 17.5x scale)


# ---------------------------------------------------------------------------
# Material helpers
# ---------------------------------------------------------------------------
def get_or_make_mat(name, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.5,
                    emission_color=None, emission_strength=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission_color is not None and emission_strength > 0.0:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = emission_color
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    return m


def create_club_materials():
    return {
        "wood": get_or_make_mat("MI_Club_DarkWood", (0.19, 0.10, 0.05, 1.0), 0.0, 0.48),
        "teak": get_or_make_mat("MI_Club_TeakDeck", (0.28, 0.15, 0.07, 1.0), 0.0, 0.42),
        "velvet": get_or_make_mat("MI_Club_RedVelvet", (0.48, 0.03, 0.07, 1.0), 0.0, 0.82),
        "carpet": get_or_make_mat("MI_Club_RedCarpet", (0.55, 0.025, 0.06, 1.0), 0.0, 0.88),
        "brass": get_or_make_mat("MI_Club_AntiqueBrass", (0.76, 0.56, 0.22, 1.0), 0.90, 0.26),
        "iron": get_or_make_mat("MI_Club_DarkIron", (0.07, 0.075, 0.09, 1.0), 0.80, 0.45),
        "chrome": get_or_make_mat("MI_Club_Chrome", (0.90, 0.92, 0.96, 1.0), 1.0, 0.08),
        "neon_pink": get_or_make_mat("MI_Club_NeonPink", (1.0, 0.18, 0.68, 1.0), 0.0, 0.2,
                                     (1.0, 0.14, 0.64, 1.0), 12.0),
        "neon_gold": get_or_make_mat("MI_Club_NeonGold", (1.0, 0.72, 0.22, 1.0), 0.0, 0.2,
                                     (1.0, 0.68, 0.18, 1.0), 9.0),
        "neon_purple": get_or_make_mat("MI_Club_NeonPurple", (0.62, 0.18, 1.0, 1.0), 0.0, 0.2,
                                       (0.58, 0.15, 1.0, 1.0), 10.0),
        "dance_floor": get_or_make_mat("MI_Club_DanceFloor", (0.88, 0.76, 0.94, 1.0), 0.15, 0.14,
                                       (0.86, 0.62, 0.88, 1.0), 3.5),
        "glass": get_or_make_mat("MI_Club_Glass", (0.82, 0.92, 0.96, 1.0), 0.1, 0.08,
                                 (0.6, 0.75, 0.85, 1.0), 0.4),
        "bottle_green": get_or_make_mat("MI_Club_BottleGreen", (0.10, 0.68, 0.22, 1.0), 0.1, 0.12,
                                        (0.08, 0.55, 0.18, 1.0), 1.4),
        "bottle_amber": get_or_make_mat("MI_Club_BottleAmber", (0.86, 0.44, 0.06, 1.0), 0.1, 0.12,
                                        (0.80, 0.38, 0.05, 1.0), 1.4),
        "bottle_cyan": get_or_make_mat("MI_Club_BottleCyan", (0.12, 0.72, 0.90, 1.0), 0.1, 0.12,
                                       (0.10, 0.62, 0.85, 1.0), 1.4),
        "bottle_pink": get_or_make_mat("MI_Club_BottlePink", (0.94, 0.18, 0.56, 1.0), 0.1, 0.12,
                                       (0.90, 0.15, 0.50, 1.0), 1.4),
    }


# ---------------------------------------------------------------------------
# Mesh Builder utility (accumulates primitives with material indices into one object)
# ---------------------------------------------------------------------------
class MeshBuilder:
    def __init__(self, name, mats_dict):
        self.name = name
        self.mats_dict = mats_dict
        self.mat_order = list(mats_dict.keys())
        self.mat_index = {k: i for i, k in enumerate(self.mat_order)}
        self.bm = bmesh.new()

    def _assign_mat(self, geom, mat_key, smooth=True):
        idx = self.mat_index[mat_key]
        for f in geom:
            if isinstance(f, bmesh.types.BMFace):
                f.material_index = idx
                f.smooth = smooth

    def _get_new_faces(self, ret):
        if isinstance(ret, dict):
            verts = ret.get("verts", [])
            faces = set()
            for v in verts:
                for f in v.link_faces:
                    faces.add(f)
            return list(faces)
        return []

    def box(self, center, size, mat_key, rot_euler=(0.0, 0.0, 0.0), smooth=False):
        mat = (Matrix.Translation(Vector(center))
               @ Matrix.Rotation(rot_euler[2], 4, 'Z')
               @ Matrix.Rotation(rot_euler[1], 4, 'Y')
               @ Matrix.Rotation(rot_euler[0], 4, 'X')
               @ Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
        ret = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)
        self._assign_mat(self._get_new_faces(ret), mat_key, smooth=smooth)

    def cylinder(self, center, radius, height, mat_key, segments=24,
                 radius2=None, rot_euler=(0.0, 0.0, 0.0), smooth=True):
        r1 = radius
        r2 = radius if radius2 is None else radius2
        mat = (Matrix.Translation(Vector(center))
               @ Matrix.Rotation(rot_euler[2], 4, 'Z')
               @ Matrix.Rotation(rot_euler[1], 4, 'Y')
               @ Matrix.Rotation(rot_euler[0], 4, 'X'))
        ret = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=r1, radius2=r2, depth=height, matrix=mat
        )
        self._assign_mat(self._get_new_faces(ret), mat_key, smooth=smooth)

    def sphere(self, center, radius, mat_key, u_seg=20, v_seg=12, smooth=True):
        mat = Matrix.Translation(Vector(center))
        ret = bmesh.ops.create_uvsphere(
            self.bm, u_segments=u_seg, v_segments=v_seg, radius=radius, matrix=mat
        )
        self._assign_mat(self._get_new_faces(ret), mat_key, smooth=smooth)

    def ring_tube(self, center, major_r, minor_r, mat_key, major_seg=36, minor_seg=10,
                  angle_start=0.0, angle_end=2.0 * math.pi, smooth=True):
        """Build a circular or partial arc torus/tube in XY plane at center."""
        cx, cy, cz = center
        closed = abs((angle_end - angle_start) - 2.0 * math.pi) < 1e-4
        rings = []
        steps = major_seg if closed else major_seg + 1
        for i in range(steps):
            t = i / major_seg
            ang = angle_start + t * (angle_end - angle_start)
            ca, sa = math.cos(ang), math.sin(ang)
            ring_v = []
            for j in range(minor_seg):
                phi = 2.0 * math.pi * j / minor_seg
                r = major_r + minor_r * math.cos(phi)
                z = cz + minor_r * math.sin(phi)
                v = self.bm.verts.new((cx + r * ca, cy + r * sa, z))
                ring_v.append(v)
            rings.append(ring_v)
        faces = []
        n_rings = len(rings)
        seg_count = n_rings if closed else n_rings - 1
        for i in range(seg_count):
            rA = rings[i]
            rB = rings[(i + 1) % n_rings]
            for j in range(minor_seg):
                jn = (j + 1) % minor_seg
                try:
                    f = self.bm.faces.new((rA[j], rB[j], rB[jn], rA[jn]))
                    faces.append(f)
                except ValueError:
                    pass
        if not closed:
            # Cap open ends
            try:
                faces.append(self.bm.faces.new(list(reversed(rings[0]))))
                faces.append(self.bm.faces.new(rings[-1]))
            except ValueError:
                pass
        self._assign_mat(faces, mat_key, smooth=smooth)

    def arc_wall(self, center, r_in, r_out, z_bot, z_top, angle_start, angle_end,
                 mat_key, segments=16, smooth=False):
        """Extruded curved wall/cushion segment in XY plane."""
        cx, cy = center
        verts_in_b, verts_out_b, verts_in_t, verts_out_t = [], [], [], []
        for i in range(segments + 1):
            ang = angle_start + (angle_end - angle_start) * (i / segments)
            ca, sa = math.cos(ang), math.sin(ang)
            verts_in_b.append(self.bm.verts.new((cx + r_in * ca, cy + r_in * sa, z_bot)))
            verts_out_b.append(self.bm.verts.new((cx + r_out * ca, cy + r_out * sa, z_bot)))
            verts_in_t.append(self.bm.verts.new((cx + r_in * ca, cy + r_in * sa, z_top)))
            verts_out_t.append(self.bm.verts.new((cx + r_out * ca, cy + r_out * sa, z_top)))
        faces = []
        for i in range(segments):
            for quad in [
                (verts_in_t[i], verts_out_t[i], verts_out_t[i+1], verts_in_t[i+1]),  # top
                (verts_out_b[i], verts_in_b[i], verts_in_b[i+1], verts_out_b[i+1]),  # bottom
                (verts_out_b[i], verts_out_b[i+1], verts_out_t[i+1], verts_out_t[i]),  # outer
                (verts_in_b[i+1], verts_in_b[i], verts_in_t[i], verts_in_t[i+1]),  # inner
            ]:
                try:
                    faces.append(self.bm.faces.new(quad))
                except ValueError:
                    pass
        # End caps
        for quad in [
            (verts_in_b[0], verts_out_b[0], verts_out_t[0], verts_in_t[0]),
            (verts_out_b[-1], verts_in_b[-1], verts_in_t[-1], verts_out_t[-1]),
        ]:
            try:
                faces.append(self.bm.faces.new(quad))
            except ValueError:
                pass
        self._assign_mat(faces, mat_key, smooth=smooth)

    def finish(self, rot_z_deg=-90.0):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        for k in self.mat_order:
            obj.data.materials.append(self.mats_dict[k])
        if abs(rot_z_deg) > 1e-4:
            rot_m = Matrix.Rotation(math.radians(rot_z_deg), 4, 'Z')
            for v in obj.data.vertices:
                v.co = rot_m @ v.co
            obj.data.update()
        return obj


# ---------------------------------------------------------------------------
# Step 1: Import Tripo GLB, extract textures, scale 17.5x, cleanly remove bow sofa
# ---------------------------------------------------------------------------
def build_clean_hull():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB_PATH)

    # Extract embedded 4K PBR textures
    tex_map = {
        "Image_0": "T_Boat_StripClub_BC.png",
        "Image_1": "T_Boat_StripClub_ORM.png",
        "Image_2": "T_Boat_StripClub_N.png",
    }
    for img in bpy.data.images:
        if img.name in tex_map:
            out_path = os.path.join(TEX_DIR, tex_map[img.name])
            img.filepath_raw = out_path
            img.file_format = 'PNG'
            img.save()
            print(f"[TEX] Saved {img.name} -> {out_path} ({img.size[0]}x{img.size[1]})")

    mesh_objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    hull = mesh_objs[0]
    hull.name = "SM_Boat_StripClub_Hull"

    # Unparent and bake existing world transform directly into vertex coordinates (100% deterministic)
    world_mat = hull.matrix_world.copy()
    hull.parent = None
    hull.matrix_world = Matrix.Identity(4)
    for v in hull.data.vertices:
        v.co = (world_mat @ v.co) * SCALE_FACTOR

    # Normalize Z so keel bottom sits cleanly at Z = 0.0
    min_z = min(v.co.z for v in hull.data.vertices)
    if abs(min_z) > 1e-4:
        for v in hull.data.vertices:
            v.co.z -= min_z

    # Remove the single bow sofa (Y in [-9.2, -4.6]), blobby Tripo center lumps, and rear bar floor hump
    # up to Y = +3.30 so the bartender has a clean, flat walkable aisle behind the bar counter!
    flattened = 0
    for v in hull.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        if -9.15 <= y <= 3.30 and 2.60 < z < 4.55:
            # Compute safe inner deck half-width that stays strictly inside the gunwale walls
            if y >= -5.0:
                inner_half_x = 2.92 if y <= 1.55 else 2.60
            else:
                # Smoothly tapers along the bow from 2.92m at Y=-5.0 to 1.45m at Y=-9.15
                t = (-5.0 - y) / 4.15  # 0 at -5.0, 1 at -9.15
                inner_half_x = 2.92 - 1.47 * (t ** 1.35)
            if abs(x) < inner_half_x:
                # Flatten down to DECK_Z - 0.03 so our crisp planked teak deck sits 3cm cleanly above it
                v.co.z = DECK_Z - 0.03
                flattened += 1

    # Rotate vertices directly by -90 deg around Z so Bow = +X, Stern = -X (matching Interior & pier boats!)
    # Under -90 deg Z: (x, y) -> (y, -x) so Bow (y=-11.25) -> x=-11.25? Wait:
    # cos(-90)=0, sin(-90)=-1 => x' = x*0 - y*(-1) = +y, y' = x*(-1) + y*0 = -x.
    # So +90 deg Z maps Bow (y=-11.25) -> x' = -y = +11.25 (Bow = +X, Stern = -X)!
    # Wait: let's match Interior's finish(rot_z_deg=-90.0) which uses the SAME Matrix.Rotation(-90 deg, 'Z'):
    # Both Hull and Interior apply the EXACT same rot_mat = Matrix.Rotation(math.radians(90.0), 4, 'Z')
    # so Bow (y=-11.25) -> X = +11.25 (seaward +X), Stern (y=+8.77) -> X = -8.77 (pier approach -X)!
    rot_m = Matrix.Rotation(math.radians(90.0), 4, 'Z')
    for v in hull.data.vertices:
        v.co = rot_m @ v.co
    hull.data.update()

    xs = [v.co.x for v in hull.data.vertices]
    ys = [v.co.y for v in hull.data.vertices]
    zs = [v.co.z for v in hull.data.vertices]
    print(f"[HULL] Flattened {flattened} verts; final bounds X=[{min(xs):.2f},{max(xs):.2f}] Y=[{min(ys):.2f},{max(ys):.2f}] Z=[{min(zs):.2f},{max(zs):.2f}]")
    assert (max(xs) - min(xs)) > 18.0 and (max(ys) - min(ys)) < 8.5, "Hull must have length along X!"

    # Export clean Hull FBX
    hull_fbx = os.path.join(OUT_DIR, "SM_Boat_StripClub_Hull.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    hull.select_set(True)
    bpy.context.view_layer.objects.active = hull
    bpy.ops.export_scene.fbx(
        filepath=hull_fbx,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
    )
    print(f"[EXPORT] Hull -> {hull_fbx}")


# ---------------------------------------------------------------------------
# Step 2: Build Detailed Concept A VIP Club Interior (4 Corner Booths, Stage, Pole,
#         Disco Ball, Spotlights, Rear Neon Bar, Bottles, Stools, Speakers, Bow Deck)
# ---------------------------------------------------------------------------
def add_vip_booth(mb, cx, cy, target_xy, half_arc_deg=64.0, r_seat=1.02):
    """Build a detailed curved red-velvet VIP lounge booth aimed dead-center at target_xy (the dance pole)."""
    # Compute exact facing direction toward the dance pole; backrest curves behind the booth
    face_ang = math.atan2(target_xy[1] - cy, target_xy[0] - cx)
    back_ang = face_ang + math.pi
    half_arc = math.radians(half_arc_deg)
    a0 = back_ang - half_arc
    a1 = back_ang + half_arc
    z0 = DECK_Z

    # 1. Dark wood & antique brass curved plinth base
    mb.arc_wall((cx, cy), r_seat - 0.48, r_seat + 0.14, z0, z0 + 0.14, a0, a1, "wood", segments=14)
    mb.arc_wall((cx, cy), r_seat - 0.50, r_seat - 0.46, z0 + 0.02, z0 + 0.12, a0, a1, "brass", segments=14)
    # Outer dark-wood curved backrest shell + antique brass top cap
    mb.arc_wall((cx, cy), r_seat + 0.04, r_seat + 0.18, z0 + 0.14, z0 + 0.96, a0, a1, "wood", segments=14)
    mb.arc_wall((cx, cy), r_seat + 0.02, r_seat + 0.20, z0 + 0.96, z0 + 1.03, a0, a1, "brass", segments=14)

    # 2. Plush curved red-velvet seat cushion
    mb.arc_wall((cx, cy), r_seat - 0.46, r_seat + 0.06, z0 + 0.14, z0 + 0.44, a0, a1, "velvet", segments=14, smooth=True)
    # Rounded front bullnose along seat edge
    mb.ring_tube((cx, cy, z0 + 0.36), r_seat - 0.45, 0.085, "velvet", major_seg=14, minor_seg=8,
                 angle_start=a0, angle_end=a1, smooth=True)

    # 3. Tufted vertical-ribbed crimson-velvet backrest bolsters (11 plush vertical ribs!)
    num_ribs = 11
    for i in range(num_ribs):
        t = (i + 0.5) / num_ribs
        ang = a0 + t * (a1 - a0)
        rx = cx + (r_seat - 0.04) * math.cos(ang)
        ry = cy + (r_seat - 0.04) * math.sin(ang)
        mb.cylinder((rx, ry, z0 + 0.69), 0.10, 0.54, "velvet", segments=10, smooth=True)
        mb.sphere((rx, ry, z0 + 0.95), 0.10, "velvet", u_seg=10, v_seg=6, smooth=True)

    # 4. Round VIP Cocktail Table centered in front of the booth along the pole sightline
    tx = cx + 0.28 * math.cos(face_ang)
    ty = cy + 0.28 * math.sin(face_ang)
    mb.cylinder((tx, ty, z0 + 0.04), 0.28, 0.06, "brass", segments=18)         # Base plate
    mb.cylinder((tx, ty, z0 + 0.38), 0.06, 0.64, "brass", segments=14)         # Pedestal stem
    mb.cylinder((tx, ty, z0 + 0.72), 0.44, 0.05, "wood", segments=22)          # Mahogany tabletop
    mb.ring_tube((tx, ty, z0 + 0.72), 0.44, 0.028, "brass", major_seg=24, minor_seg=8)  # Brass rim

    # 5. Chrome Ice Bucket + Champagne Bottle + 2 Champagne Glasses on the table
    tz = z0 + 0.745
    mb.cylinder((tx, ty, tz + 0.11), 0.085, 0.22, "chrome", segments=14, radius2=0.11)
    mb.ring_tube((tx, ty, tz + 0.21), 0.112, 0.014, "brass", major_seg=14, minor_seg=6)
    # Champagne bottle sticking out at a jaunty angle
    mb.cylinder((tx + 0.02, ty, tz + 0.24), 0.036, 0.24, "bottle_green", segments=10,
                radius2=0.018, rot_euler=(0.18, 0.22, 0.0))
    # Two stemmed champagne flutes
    for gx, gy in [(tx - 0.18, ty + 0.12), (tx + 0.18, ty - 0.10)]:
        mb.cylinder((gx, gy, tz + 0.008), 0.032, 0.012, "glass", segments=10)
        mb.cylinder((gx, gy, tz + 0.06), 0.007, 0.10, "glass", segments=8)
        mb.cylinder((gx, gy, tz + 0.145), 0.024, 0.09, "glass", segments=10, radius2=0.034)


def add_speaker_tower(mb, x, y, z0, rot_z=0.0, stacked=True):
    """Chunky matte-black & antique-brass dual-woofer club speaker tower."""
    cz = z0 + (0.65 if stacked else 0.40)
    h = 1.30 if stacked else 0.80
    w = 0.62 if stacked else 0.48
    d = 0.54 if stacked else 0.40
    mb.box((x, y, cz), (w, d, h), "iron", rot_euler=(0, 0, rot_z))
    # Brass corner trim frames
    for dz in (-h * 0.46, 0.0 if stacked else -h * 0.46, h * 0.46):
        mb.box((x, y, cz + dz), (w + 0.03, d + 0.03, 0.05), "brass", rot_euler=(0, 0, rot_z))
    # Woofer cones facing front (-Y rotated by rot_z)
    fwd_x = math.sin(rot_z)
    fwd_y = -math.cos(rot_z)
    woofer_zs = [z0 + 0.34, z0 + 0.96] if stacked else [z0 + 0.26, z0 + 0.56]
    woofer_rs = [0.21, 0.18] if stacked else [0.15, 0.11]
    for wz, wr in zip(woofer_zs, woofer_rs):
        wx = x + fwd_x * (d * 0.50)
        wy = y + fwd_y * (d * 0.50)
        mb.cylinder((wx, wy, wz), wr, 0.05, "brass", segments=18,
                    rot_euler=(math.pi / 2.0, 0.0, rot_z))
        mb.cylinder((wx + fwd_x * 0.015, wy + fwd_y * 0.015, wz), wr * 0.80, 0.04, "iron", segments=16,
                    rot_euler=(math.pi / 2.0, 0.0, rot_z))
        mb.sphere((wx + fwd_x * 0.02, wy + fwd_y * 0.02, wz), wr * 0.26, "brass", u_seg=10, v_seg=6)


def build_interior():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = create_club_materials()
    mb = MeshBuilder("SM_Boat_StripClub_Interior", mats)

    # ------------------------------------------------------------------
    # 1. Clean Varnished Teak Plank Deck Overlay (covers flattened bow sofa & main deck)
    # ------------------------------------------------------------------
    # Tapered bow-to-bar deck slab from Y = -8.60 to Y = +3.35 at Z = DECK_Z (includes bartender standing floor!)
    deck_slices = [
        (-8.60, 1.55),
        (-7.50, 2.05),
        (-6.20, 2.55),
        (-4.80, 2.95),
        (-2.50, 3.00),
        ( 0.00, 2.98),
        ( 1.65, 2.94),
        ( 3.35, 2.65),
    ]
    z_top = DECK_Z
    z_bot = DECK_Z - 0.08
    top_L, top_R, bot_L, bot_R = [], [], [], []
    for y, hx in deck_slices:
        top_L.append(mb.bm.verts.new((-hx, y, z_top)))
        top_R.append(mb.bm.verts.new(( hx, y, z_top)))
        bot_L.append(mb.bm.verts.new((-hx, y, z_bot)))
        bot_R.append(mb.bm.verts.new(( hx, y, z_bot)))
    deck_faces = []
    for i in range(len(deck_slices) - 1):
        deck_faces.append(mb.bm.faces.new((top_L[i], top_R[i], top_R[i+1], top_L[i+1])))
        deck_faces.append(mb.bm.faces.new((bot_R[i], bot_L[i], bot_L[i+1], bot_R[i+1])))
        deck_faces.append(mb.bm.faces.new((bot_L[i], top_L[i], top_L[i+1], bot_L[i+1])))
        deck_faces.append(mb.bm.faces.new((top_R[i], bot_R[i], bot_R[i+1], top_R[i+1])))
    deck_faces.append(mb.bm.faces.new((bot_L[0], bot_R[0], top_R[0], top_L[0])))
    deck_faces.append(mb.bm.faces.new((top_L[-1], top_R[-1], bot_R[-1], bot_L[-1])))
    mb._assign_mat(deck_faces, "teak", smooth=False)

    # Subtle dark caulked plank strips along the teak deck for rich visual texture
    for px in (-2.4, -1.8, -1.2, -0.6, 0.0, 0.6, 1.2, 1.8, 2.4):
        y_start = -8.4 if abs(px) <= 1.3 else (-6.4 if abs(px) <= 2.1 else -4.9)
        y_len = 1.60 - y_start
        mb.box((px, y_start + y_len * 0.5, DECK_Z + 0.003), (0.025, y_len, 0.008), "wood")

    # 2 Brass Bow Mooring Bollards (where the single bow sofa used to be, matching Concept A!)
    for bx in (-1.05, 1.05):
        by = -7.65
        mb.cylinder((bx, by, DECK_Z + 0.04), 0.22, 0.08, "brass", segments=16)
        mb.cylinder((bx, by, DECK_Z + 0.28), 0.14, 0.44, "brass", segments=16)
        mb.cylinder((bx, by, DECK_Z + 0.52), 0.19, 0.08, "brass", segments=16)

    # ------------------------------------------------------------------
    # 2. 4 Curved Red-Velvet VIP Corner Lounge Booths — ALL aimed directly at the dance pole (0, -2.55)!
    # ------------------------------------------------------------------
    pole_xy = (0.0, -2.55)
    # Forward-Port & Forward-Starboard (bow corners, angled directly toward the center pole)
    add_vip_booth(mb, cx=-1.68, cy=-5.25, target_xy=pole_xy, half_arc_deg=64.0, r_seat=1.00)
    add_vip_booth(mb, cx= 1.68, cy=-5.25, target_xy=pole_xy, half_arc_deg=64.0, r_seat=1.00)
    # Aft-Port & Aft-Starboard (rear corners beside bar approach, angled directly toward the center pole)
    add_vip_booth(mb, cx=-1.82, cy= 0.10, target_xy=pole_xy, half_arc_deg=62.0, r_seat=0.98)
    add_vip_booth(mb, cx= 1.82, cy= 0.10, target_xy=pole_xy, half_arc_deg=62.0, r_seat=0.98)

    # ------------------------------------------------------------------
    # 3. Center Raised Circular Illuminated Dance Stage + Dance Pole
    # ------------------------------------------------------------------
    sx, sy = 0.0, -2.55
    # Tier 1 (lower step)
    mb.cylinder((sx, sy, DECK_Z + 0.08), 1.88, 0.16, "iron", segments=40)
    mb.ring_tube((sx, sy, DECK_Z + 0.155), 1.88, 0.028, "brass", major_seg=40, minor_seg=8)
    mb.ring_tube((sx, sy, DECK_Z + 0.06), 1.90, 0.025, "neon_pink", major_seg=40, minor_seg=8)
    # Tier 2 (upper stage platform)
    mb.cylinder((sx, sy, DECK_Z + 0.23), 1.58, 0.16, "iron", segments=40)
    mb.ring_tube((sx, sy, DECK_Z + 0.31), 1.58, 0.032, "brass", major_seg=40, minor_seg=8)
    mb.ring_tube((sx, sy, DECK_Z + 0.22), 1.60, 0.024, "neon_gold", major_seg=40, minor_seg=8)
    # Illuminated radial dance floor top
    stage_top_z = DECK_Z + 0.315
    mb.cylinder((sx, sy, stage_top_z), 1.52, 0.02, "dance_floor", segments=36)
    # Brass concentric & radial grid lines across the illuminated dance floor
    for rr in (0.48, 0.98, 1.48):
        mb.ring_tube((sx, sy, stage_top_z + 0.012), rr, 0.014, "brass", major_seg=36, minor_seg=6)
    for k in range(12):
        ang = math.radians(k * 30.0)
        mx = sx + 0.75 * math.cos(ang)
        my = sy + 0.75 * math.sin(ang)
        mb.box((mx, my, stage_top_z + 0.012), (1.46, 0.022, 0.014), "brass", rot_euler=(0, 0, ang))

    # Polished Chrome Dance Pole rising cleanly from stage center up to canopy height
    pole_top_z = 5.95
    pole_h = pole_top_z - stage_top_z
    mb.cylinder((sx, sy, stage_top_z + 0.03), 0.14, 0.05, "brass", segments=20)
    mb.cylinder((sx, sy, stage_top_z + pole_h * 0.5), 0.034, pole_h, "chrome", segments=18)
    mb.cylinder((sx, sy, pole_top_z - 0.04), 0.16, 0.06, "brass", segments=20)

    # ------------------------------------------------------------------
    # 4. Overhead Faceted Mirror Disco Ball & 4 Canopy Club Spotlights
    # ------------------------------------------------------------------
    # Hang Disco Ball at the front edge of the canopy (Y = -0.95m, Z = 5.30m)
    # plus a brass truss arm bridging forward to the pole top at (0, -2.55, 5.95)!
    mb.box((0.0, -1.75, 5.95), (0.14, 1.80, 0.10), "brass")  # Brass canopy extension beam to pole
    mb.ring_tube((0.0, -2.55, 5.95), 0.24, 0.035, "brass", major_seg=20, minor_seg=8)
    # Faceted Mirror Disco Ball mount stem (actual spinning glowing disco ball is exported separately as SM_Boat_StripClub_DiscoBall!)
    db_x, db_y, db_z = 0.0, -1.15, 5.32
    mb.cylinder((db_x, db_y, db_z + 0.45), 0.025, 0.35, "brass", segments=10)

    # 4 Angled Club Spotlight Housings under canopy rim
    spot_specs = [
        (-1.55, -0.95, 5.72,  0.45,  0.40, "neon_gold"),
        (-0.65, -0.95, 5.72,  0.22,  0.45, "neon_purple"),
        ( 0.65, -0.95, 5.72, -0.22,  0.45, "neon_gold"),
        ( 1.55, -0.95, 5.72, -0.45,  0.40, "neon_pink"),
    ]
    for spx, spy, spz, ry, rx, lens_mat in spot_specs:
        mb.box((spx, spy, spz + 0.12), (0.10, 0.10, 0.16), "brass")  # Mount bracket
        mb.cylinder((spx, spy, spz), 0.11, 0.28, "iron", segments=14, rot_euler=(rx, ry, 0.0))
        mb.cylinder((spx, spy - 0.10, spz - 0.10), 0.095, 0.04, lens_mat, segments=14, rot_euler=(rx, ry, 0.0))

    # ------------------------------------------------------------------
    # 5. Rear Neon Cocktail Bar (with spacious bartender aisle + RICH VISIBLE BACK-BAR DISPLAY!),
    #    Front-Counter Drinks/Shaker, Back-Bar Credenza, Draft Taps, 30+ Bottles, Hanging Glass Rack
    # ------------------------------------------------------------------
    bar_y = 1.48
    # Front bar counter (2.45m wide with side entry gaps to step behind the bar)
    mb.box((0.0, bar_y, DECK_Z + 0.52), (2.45, 0.56, 1.04), "wood")
    mb.box((0.0, bar_y, DECK_Z + 1.06), (2.60, 0.68, 0.07), "brass")            # Brass bar top
    mb.box((0.0, bar_y - 0.29, DECK_Z + 0.96), (2.40, 0.04, 0.04), "neon_gold") # Under-counter LED
    mb.cylinder((0.0, bar_y - 0.40, DECK_Z + 0.18), 0.024, 2.35, "brass", segments=12,
                rot_euler=(0.0, math.pi / 2.0, 0.0))  # Foot rail

    # Props RIGHT ON TOP of the front bar counter (cocktail shaker, 3 served glasses, brass draft beer tap!)
    ct_z = DECK_Z + 1.095
    # Chrome cocktail shaker + ice bucket near bartender's right hand
    mb.cylinder((-0.38, bar_y + 0.04, ct_z + 0.11), 0.042, 0.22, "chrome", segments=14, radius2=0.028)
    mb.cylinder((-0.38, bar_y + 0.04, ct_z + 0.235), 0.024, 0.04, "brass", segments=12)
    # 3 served cocktail / martini glasses along the counter
    for gx, gmat in [(-0.78, "bottle_pink"), (0.42, "bottle_cyan"), (0.86, "bottle_amber")]:
        mb.cylinder((gx, bar_y - 0.06, ct_z + 0.006), 0.042, 0.012, "glass", segments=12)
        mb.cylinder((gx, bar_y - 0.06, ct_z + 0.065), 0.008, 0.11, "glass", segments=8)
        mb.cylinder((gx, bar_y - 0.06, ct_z + 0.155), 0.010, 0.08, gmat, segments=12, radius2=0.056)
    # Vintage twin brass draft beer tap tower on right corner of front counter
    mb.cylinder((1.05, bar_y + 0.05, ct_z + 0.16), 0.042, 0.32, "brass", segments=14)
    mb.box((1.05, bar_y + 0.05, ct_z + 0.32), (0.18, 0.06, 0.05), "brass")
    for dx in (-0.055, 0.055):
        mb.cylinder((1.05 + dx, bar_y + 0.05, ct_z + 0.42), 0.014, 0.14, "velvet", segments=10, rot_euler=(0.18, 0, 0))

    # 3 Crimson-Velvet Brass-Pedestal Bar Stools in front of bar
    for stx in (-0.78, 0.0, 0.78):
        sty = bar_y - 0.65
        mb.cylinder((stx, sty, DECK_Z + 0.03), 0.20, 0.04, "brass", segments=14)
        mb.cylinder((stx, sty, DECK_Z + 0.37), 0.035, 0.66, "brass", segments=12)
        mb.ring_tube((stx, sty, DECK_Z + 0.22), 0.15, 0.015, "brass", major_seg=14, minor_seg=6)
        mb.cylinder((stx, sty, DECK_Z + 0.74), 0.20, 0.10, "velvet", segments=16)

    # RICH VISIBLE BACK-BAR DISPLAY & CREDENZA placed CLEANLY IN FRONT OF rear bulkhead (Y = 2.68m!)
    # Leaves a comfortable 0.90m standing aisle for bartender at Y = 2.12m (between 1.76m and 2.50m)!
    wall_y = 2.68
    # Back-bar lower wooden credenza cabinet + brass countertop (sits right behind bartender!)
    mb.box((0.0, wall_y - 0.16, DECK_Z + 0.46), (2.95, 0.44, 0.92), "wood")
    mb.box((0.0, wall_y - 0.16, DECK_Z + 0.94), (3.04, 0.48, 0.05), "brass")
    # Decorative oak rum/whiskey mini-barrels & stacked crystal tumblers on the back credenza!
    for bx in (-1.18, 1.18):
        mb.cylinder((bx, wall_y - 0.18, DECK_Z + 1.14), 0.16, 0.34, "wood", segments=14, rot_euler=(math.pi / 2, 0, 0))
        mb.ring_tube((bx, wall_y - 0.18, DECK_Z + 1.14), 0.165, 0.015, "brass", major_seg=14, minor_seg=6)
    for gi in range(6):
        gx = -0.75 + gi * 0.14
        mb.cylinder((gx, wall_y - 0.22, DECK_Z + 1.03), 0.034, 0.12, "glass", segments=10)
    # Tall Backlit Mirror & Liquor Shelf Unit rising cleanly from credenza (Z = +0.96 .. +2.78m)
    mb.box((0.0, wall_y, DECK_Z + 1.86), (3.00, 0.18, 1.88), "wood")
    mb.box((0.0, wall_y - 0.10, DECK_Z + 1.86), (2.78, 0.03, 1.68), "chrome")    # Back-bar mirror panel!
    # Glowing Neon-Pink display frame border
    mb.box((-1.43, wall_y - 0.12, DECK_Z + 1.86), (0.05, 0.05, 1.82), "neon_pink")
    mb.box(( 1.43, wall_y - 0.12, DECK_Z + 1.86), (0.05, 0.05, 1.82), "neon_pink")
    mb.box(( 0.00, wall_y - 0.12, DECK_Z + 2.76), (2.92, 0.05, 0.05), "neon_pink")
    # 3 Backlit Brass Liquor Shelves + 30 Colorful Stylized Bottles (10 per row!)
    bottle_mats = ["bottle_green", "bottle_amber", "bottle_cyan", "bottle_pink", "neon_gold"]
    for row_i, shelf_z in enumerate([DECK_Z + 1.24, DECK_Z + 1.68, DECK_Z + 2.12]):
        mb.box((0.0, wall_y - 0.18, shelf_z), (2.82, 0.26, 0.035), "brass")
        mb.box((0.0, wall_y - 0.11, shelf_z + 0.028), (2.76, 0.025, 0.025), "neon_gold")
        for bi in range(10):
            bx = -1.26 + bi * 0.28
            bm_key = bottle_mats[(bi + row_i * 2) % len(bottle_mats)]
            bh = 0.23 + ((bi * 5 + row_i * 3) % 3) * 0.045
            br = 0.044 if (bi % 3 != 0) else 0.056
            mb.cylinder((bx, wall_y - 0.20, shelf_z + 0.02 + bh * 0.5), br, bh, bm_key, segments=10)
            mb.cylinder((bx, wall_y - 0.20, shelf_z + 0.02 + bh + 0.045), 0.017, 0.09, bm_key, segments=8)
            mb.cylinder((bx, wall_y - 0.20, shelf_z + 0.02 + bh + 0.095), 0.020, 0.02, "brass", segments=8)

    # Overhead Brass Hanging Wine-Glass Rack (right above the bartender & bar!) with 10 hanging glasses!
    rack_z = DECK_Z + 2.58
    mb.box((0.0, bar_y + 0.12, rack_z), (2.20, 0.42, 0.04), "brass")
    for rx in (-0.98, 0.98):
        mb.cylinder((rx, bar_y + 0.12, rack_z + 0.32), 0.018, 0.62, "brass", segments=10)
    for gi in range(10):
        gx = -0.95 + gi * 0.21
        mb.cylinder((gx, bar_y + 0.12, rack_z - 0.04), 0.032, 0.012, "glass", segments=10)
        mb.cylinder((gx, bar_y + 0.12, rack_z - 0.10), 0.007, 0.11, "glass", segments=8)
        mb.cylinder((gx, bar_y + 0.12, rack_z - 0.18), 0.042, 0.075, "glass", segments=10, radius2=0.015)

    # Twin Stacked Dual-Woofer Speaker Towers flanking the rear bar wall
    add_speaker_tower(mb, -2.28, 2.45, DECK_Z, rot_z= 0.24, stacked=True)
    add_speaker_tower(mb,  2.28, 2.45, DECK_Z, rot_z=-0.24, stacked=True)

    # 2 Smaller Floor Monitor Speakers beside mid-deck gunwales (Concept A detail!)
    add_speaker_tower(mb, -2.62, -3.55, DECK_Z, rot_z=-1.35, stacked=False)
    add_speaker_tower(mb,  2.62, -3.55, DECK_Z, rot_z= 1.35, stacked=False)

    interior_obj = mb.finish(rot_z_deg=90.0)
    ixs = [v.co.x for v in interior_obj.data.vertices]
    iys = [v.co.y for v in interior_obj.data.vertices]
    izs = [v.co.z for v in interior_obj.data.vertices]
    print(f"[INTERIOR] bounds X=[{min(ixs):.2f},{max(ixs):.2f}] Y=[{min(iys):.2f},{max(iys):.2f}] Z=[{min(izs):.2f},{max(izs):.2f}]")
    int_fbx = os.path.join(OUT_DIR, "SM_Boat_StripClub_Interior.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    interior_obj.select_set(True)
    bpy.context.view_layer.objects.active = interior_obj
    bpy.ops.export_scene.fbx(
        filepath=int_fbx,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
    )
    print(f"[EXPORT] Interior ({len(interior_obj.data.vertices)} verts) -> {int_fbx}")


# ---------------------------------------------------------------------------
# Step 3: Red-Carpeted Antique-Brass Boarding Gangplank (SM_Boat_StripClub_Gangplank.fbx)
# ---------------------------------------------------------------------------
def build_gangplank():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = create_club_materials()
    mb = MeshBuilder("SM_Boat_StripClub_Gangplank", mats)

    length = 4.20   # along Y (from pier Y=-2.10 to yacht deck Y=+2.10)
    width = 1.72    # along X

    # Dark wood structural plank deck + side stringers
    mb.box((0.0, 0.0, 0.0), (width, length, 0.14), "wood")
    mb.box((-width * 0.5 - 0.05, 0.0, 0.04), (0.10, length + 0.04, 0.22), "brass")
    mb.box(( width * 0.5 + 0.05, 0.0, 0.04), (0.10, length + 0.04, 0.22), "brass")

    # Plush Crimson Red Carpet runner with antique brass side trim strips
    mb.box((0.0, 0.0, 0.085), (width - 0.24, length + 0.06, 0.03), "carpet")
    mb.box((-(width - 0.24) * 0.5, 0.0, 0.095), (0.04, length + 0.06, 0.025), "brass")
    mb.box(( (width - 0.24) * 0.5, 0.0, 0.095), (0.04, length + 0.06, 0.025), "brass")

    # 4 pairs of turned Antique-Brass Stanchion Posts + Handrails + Draped Velvet Side Ropes
    post_ys = [-1.90, -0.64, 0.64, 1.90]
    for sx in (-1.0, 1.0):
        px = sx * (width * 0.5 + 0.04)
        for py in post_ys:
            mb.cylinder((px, py, 0.56), 0.042, 0.96, "brass", segments=12)
            mb.sphere((px, py, 1.07), 0.068, "brass", u_seg=12, v_seg=8)
        # Top brass handrail
        mb.cylinder((px, 0.0, 1.02), 0.032, length - 0.30, "brass", segments=12,
                    rot_euler=(math.pi / 2.0, 0.0, 0.0))
        # Draped crimson-velvet VIP rope segments between stanchions
        for i in range(len(post_ys) - 1):
            yA, yB = post_ys[i], post_ys[i + 1]
            segs = 8
            for s in range(segs):
                t0 = s / segs
                t1 = (s + 1) / segs
                ym0 = yA + (yB - yA) * t0
                ym1 = yA + (yB - yA) * t1
                z0 = 0.72 - 0.16 * math.sin(math.pi * t0)
                z1 = 0.72 - 0.16 * math.sin(math.pi * t1)
                mid_y = (ym0 + ym1) * 0.5
                mid_z = (z0 + z1) * 0.5
                dy = ym1 - ym0
                dz = z1 - z0
                seg_len = math.hypot(dy, dz)
                pitch = math.atan2(dz, dy)
                mb.cylinder((px, mid_y, mid_z), 0.026, seg_len + 0.02, "carpet", segments=8,
                            rot_euler=(math.pi / 2.0 - pitch, 0.0, 0.0))

    gp_obj = mb.finish(rot_z_deg=0.0)
    gp_fbx = os.path.join(OUT_DIR, "SM_Boat_StripClub_Gangplank.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    gp_obj.select_set(True)
    bpy.context.view_layer.objects.active = gp_obj
    bpy.ops.export_scene.fbx(
        filepath=gp_fbx,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
    )
    print(f"[EXPORT] Gangplank ({len(gp_obj.data.vertices)} verts) -> {gp_fbx}")


def build_disco_ball():
    """Export standalone centered faceted glowing disco ball for spinning ADiscoBallActor."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = create_club_materials()
    mb = MeshBuilder("SM_Boat_StripClub_DiscoBall", mats)

    # Core faceted mirror sphere (radius 0.40m = 40cm)
    mb.sphere((0.0, 0.0, 0.0), 0.40, "chrome", u_seg=20, v_seg=12, smooth=False)
    # Brass top collar + equator ring
    mb.cylinder((0.0, 0.0, 0.40), 0.09, 0.06, "brass", segments=14)
    mb.ring_tube((0.0, 0.0, 0.0), 0.405, 0.014, "neon_pink", major_seg=24, minor_seg=6)
    # Glowing colored mirror-tile accents studded around 3 latitude rings so spin is super vivid!
    glow_keys = ["neon_pink", "neon_gold", "neon_purple"]
    for row_i, lat_deg in enumerate([-36.0, 0.0, 36.0]):
        lat = math.radians(lat_deg)
        r_ring = 0.402 * math.cos(lat)
        z_ring = 0.402 * math.sin(lat)
        count = 12 if row_i == 1 else 9
        for k in range(count):
            ang = 2.0 * math.pi * k / count + row_i * 0.35
            tx = r_ring * math.cos(ang)
            ty = r_ring * math.sin(ang)
            mb.box((tx, ty, z_ring), (0.042, 0.068, 0.068), glow_keys[(k + row_i) % 3],
                   rot_euler=(0.0, -lat, ang))

    db_obj = mb.finish(rot_z_deg=0.0)
    db_fbx = os.path.join(OUT_DIR, "SM_Boat_StripClub_DiscoBall.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    db_obj.select_set(True)
    bpy.context.view_layer.objects.active = db_obj
    bpy.ops.export_scene.fbx(
        filepath=db_fbx,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
    )
    print(f"[EXPORT] DiscoBall ({len(db_obj.data.vertices)} verts) -> {db_fbx}")


if __name__ == "__main__":
    build_clean_hull()
    build_interior()
    build_gangplank()
    build_disco_ball()
    print("[DONE] VIP Club Yacht build complete!")

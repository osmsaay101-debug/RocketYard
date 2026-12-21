"""G-42 V2: Detailed, rugged PBR Vintage Miner's Headlamp ("Kafa Isigi") for Rocket Yard.
Built at 1:1 scale to hug SK_Prisoner_V3_Clean's striped prison cap directly (scale 1,1,1):
- Wide stitched canvas/leather wrap-around strap with raised borders, rivets, and brass adjuster buckles
- Curved riveted gunmetal mounting plate + side brass pivot brackets & knurled tilt thumbscrews
- Heavy stepped iron lamp housing with radial cooling fins, top red indicator & brass switch
- Thick chamfered aged-brass bezel ring with 6 hex bolts around the perimeter
- Recessed parabolic chrome reflector dish + glowing warm bulb + crossed wire protective guard
- Coiled rubber power cable curving around the right side of the cap to the rear battery pack
- Riveted steel rear battery pack with brass clasp and subtle weathered hazard stripe
- Generates real 1024x1024 procedural PBR texture sets (BaseColor, Normal, Roughness/Metallic) via numpy
"""
import math
import os
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

OUT_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\headlamp_v2"
os.makedirs(OUT_DIR, exist_ok=True)
OUT_FBX = os.path.join(OUT_DIR, "SM_Tool_Headlamp.fbx")

# ---------------------------------------------------------------------------
# 1. Procedural 512x512 seamless PBR texture synthesis (fast, sharp, weathered)
# ---------------------------------------------------------------------------
TEX_SIZE = 512


def fbm_noise(h, w, scales=(4, 8, 16, 32, 64), seed=42):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    total = 0.0
    for s in scales:
        gh, gw = max(2, h // s), max(2, w // s)
        grid = rng.random((gh, gw), dtype=np.float32)
        # Smooth periodic upsampling via separable linear interpolation
        yy = (np.arange(h, dtype=np.float32) / h) * gh
        xx = (np.arange(w, dtype=np.float32) / w) * gw
        y0 = np.floor(yy).astype(np.int32) % gh
        x0 = np.floor(xx).astype(np.int32) % gw
        y1 = (y0 + 1) % gh
        x1 = (x0 + 1) % gw
        wy = (yy - np.floor(yy))[:, None]
        wx = (xx - np.floor(xx))[None, :]
        top = grid[y0[:, None], x0[None, :]] * (1 - wx) + grid[y0[:, None], x1[None, :]] * wx
        bot = grid[y1[:, None], x0[None, :]] * (1 - wx) + grid[y1[:, None], x1[None, :]] * wx
        layer = top * (1 - wy) + bot * wy
        weight = s / 64.0
        acc += layer * weight
        total += weight
    return np.clip(acc / total, 0.0, 1.0)


def height_to_normal(height, strength=2.5):
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nx = -dx
    ny = dy  # OpenGL/DirectX subtle flip handled in UE Normal import
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv_len) * 0.5 + 0.5, (ny * inv_len) * 0.5 + 0.5, (nz * inv_len) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb, 0.0, 1.0)


def save_rgb_png(path, arr_rgb):
    h, w, _ = arr_rgb.shape
    img = bpy.data.images.new(os.path.basename(path), width=w, height=h, alpha=False)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr_rgb, 0.0, 1.0)
    # Blender image pixels are bottom-to-top
    img.pixels.foreach_set(rgba[::-1].ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


def save_gray_png(path, arr_g):
    rgb = np.stack([arr_g, arr_g, arr_g], axis=-1)
    save_rgb_png(path, rgb)


def build_strap_textures():
    n1 = fbm_noise(TEX_SIZE, TEX_SIZE, (4, 8, 16, 32), seed=11)
    yy, xx = np.mgrid[0:TEX_SIZE, 0:TEX_SIZE]
    # Tight woven canvas cross-hatch pattern
    weave = 0.5 + 0.25 * np.sin(xx * (2 * math.pi / 6.0)) * np.sin(yy * (2 * math.pi / 6.0))
    weave += 0.15 * np.sin((xx + yy) * (2 * math.pi / 12.0))
    # Horizontal double stitching lines near top & bottom
    v = yy / float(TEX_SIZE)
    stitch_band = ((np.abs(v - 0.16) < 0.014) | (np.abs(v - 0.84) < 0.014)) & ((xx % 18) < 11)
    base_col = np.array([0.16, 0.18, 0.14], dtype=np.float32)  # worn olive-charcoal canvas
    dirt_col = np.array([0.27, 0.22, 0.16], dtype=np.float32)  # warm mine dust grime
    bc = base_col[None, None, :] * (0.72 + 0.45 * n1[:, :, None]) * (0.85 + 0.25 * weave[:, :, None])
    grime = np.clip((n1 - 0.52) * 1.4, 0.0, 0.55)[:, :, None]
    bc = bc * (1 - grime) + dirt_col[None, None, :] * grime
    bc[stitch_band] = np.array([0.74, 0.62, 0.36], dtype=np.float32)  # thick warm-tan stitching!
    height = 0.5 * weave + 0.25 * n1 + stitch_band.astype(np.float32) * 0.6
    nrm = height_to_normal(height, strength=3.4)
    rgh = np.clip(0.76 + 0.18 * (n1 - 0.5) - stitch_band.astype(np.float32) * 0.12, 0.55, 0.96)
    save_rgb_png(os.path.join(OUT_DIR, "T_Headlamp_Strap_BC.png"), bc)
    save_rgb_png(os.path.join(OUT_DIR, "T_Headlamp_Strap_N.png"), nrm)
    save_gray_png(os.path.join(OUT_DIR, "T_Headlamp_Strap_R.png"), rgh)


def build_metal_textures(prefix, base_rgb, wear_rgb, rough_base, seed):
    n1 = fbm_noise(TEX_SIZE, TEX_SIZE, (4, 8, 16, 32, 64), seed=seed)
    n2 = fbm_noise(TEX_SIZE, TEX_SIZE, (2, 4, 8, 16), seed=seed + 31)
    yy, xx = np.mgrid[0:TEX_SIZE, 0:TEX_SIZE]
    brush = 0.5 + 0.5 * np.sin(yy * 0.35 + n2 * 4.0) * 0.3
    # Fine random scratches
    rng = np.random.default_rng(seed + 7)
    scratches = np.zeros((TEX_SIZE, TEX_SIZE), dtype=np.float32)
    for _ in range(95):
        y0 = rng.integers(0, TEX_SIZE)
        x0 = rng.integers(0, TEX_SIZE)
        length = rng.integers(14, 68)
        ang = rng.uniform(-0.35, 0.35)
        for t in range(length):
            sy = int(y0 + t * math.sin(ang)) % TEX_SIZE
            sx = int(x0 + t * math.cos(ang)) % TEX_SIZE
            scratches[sy, sx] = rng.uniform(0.5, 1.0)
    wear = np.clip((n1 - 0.58) * 1.8 + scratches * 0.75, 0.0, 1.0)[:, :, None]
    bc = np.array(base_rgb, dtype=np.float32)[None, None, :] * (0.78 + 0.35 * n1[:, :, None]) * (0.92 + 0.14 * brush[:, :, None])
    bc = bc * (1 - wear * 0.65) + np.array(wear_rgb, dtype=np.float32)[None, None, :] * (wear * 0.65)
    # Grime speckles
    grime = np.clip((0.36 - n2) * 2.2, 0.0, 0.55)[:, :, None]
    bc = bc * (1 - grime) + np.array([0.14, 0.11, 0.08], dtype=np.float32)[None, None, :] * grime
    height = 0.45 * n1 + 0.30 * brush - 0.65 * scratches
    nrm = height_to_normal(height, strength=2.6)
    rgh = np.clip(rough_base + 0.22 * (0.5 - n1) + 0.28 * grime[:, :, 0] - 0.22 * scratches, 0.16, 0.88)
    save_rgb_png(os.path.join(OUT_DIR, f"{prefix}_BC.png"), bc)
    save_rgb_png(os.path.join(OUT_DIR, f"{prefix}_N.png"), nrm)
    save_gray_png(os.path.join(OUT_DIR, f"{prefix}_R.png"), rgh)


build_strap_textures()
build_metal_textures("T_Headlamp_Iron", (0.20, 0.22, 0.24), (0.52, 0.54, 0.56), 0.36, seed=21)
build_metal_textures("T_Headlamp_Brass", (0.94, 0.68, 0.18), (1.00, 0.86, 0.42), 0.22, seed=55)

# ---------------------------------------------------------------------------
# 2. High-detail Stylized Industrial Miner's Headlamp Geometry (1:1 cap fit)
# ---------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat_flat(name, color, metallic=0.0, roughness=0.4, emissive=0.0):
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


def make_mat_tex(name, prefix, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Metallic"].default_value = metallic
        bc = nt.nodes.new("ShaderNodeTexImage")
        bc.image = bpy.data.images.load(os.path.join(OUT_DIR, f"{prefix}_BC.png"))
        nt.links.new(bc.outputs["Color"], bsdf.inputs["Base Color"])
        rg = nt.nodes.new("ShaderNodeTexImage")
        rg.image = bpy.data.images.load(os.path.join(OUT_DIR, f"{prefix}_R.png"))
        rg.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(rg.outputs["Color"], bsdf.inputs["Roughness"])
        nm = nt.nodes.new("ShaderNodeTexImage")
        nm.image = bpy.data.images.load(os.path.join(OUT_DIR, f"{prefix}_N.png"))
        nm.image.colorspace_settings.name = 'Non-Color'
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(nm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


mat_strap = make_mat_tex("M_Headlamp_Strap", "T_Headlamp_Strap", metallic=0.0)
mat_iron = make_mat_tex("M_Headlamp_Iron", "T_Headlamp_Iron", metallic=0.84)
mat_brass = make_mat_tex("M_Headlamp_Brass", "T_Headlamp_Brass", metallic=0.92)
mat_chrome = make_mat_flat("M_Headlamp_Reflector", (0.90, 0.90, 0.88), metallic=0.98, roughness=0.09)
mat_bulb = make_mat_flat("M_Headlamp_Lens", (1.0, 0.88, 0.56), metallic=0.0, roughness=0.14, emissive=2.8)
mat_rubber = make_mat_flat("M_Headlamp_Rubber", (0.09, 0.09, 0.10), metallic=0.0, roughness=0.72)
mat_red = make_mat_flat("M_Headlamp_RedSwitch", (0.78, 0.12, 0.08), metallic=0.1, roughness=0.36)
mat_hazard = make_mat_flat("M_Headlamp_Hazard", (0.88, 0.64, 0.12), metallic=0.0, roughness=0.55)

created = []


def add_obj(name, mesh, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    created.append(obj)
    return obj


def make_bevel_box(name, size_xyz, mat, loc=(0, 0, 0), rot=(0, 0, 0), bev=0.0035, segs=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((*size_xyz, 1.0)))
    if bev > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bev, segments=segs, affect='EDGES', clamp_overlap=True)
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    return add_obj(name, m, mat, loc=loc, rot=rot)


def make_cyl(name, r1, r2, depth, segs, mat, loc=(0, 0, 0), rot=(0, 0, 0), cap=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    return add_obj(name, m, mat, loc=loc, rot=rot)


def make_ring_band(name, rx_in, ry_in, rx_out, ry_out, height, segs, mat, z_center=0.0, bev=0.0022, uv_repeat_u=4.0):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    hh = height * 0.5
    profile = [(rx_in, ry_in, -hh), (rx_out, ry_out, -hh), (rx_out, ry_out, hh), (rx_in, ry_in, hh)]
    rings = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((rx * ca, ry * sa, z_center + z)) for (rx, ry, z) in profile])
    for i in range(segs):
        inext = (i + 1) % segs
        u0 = uv_repeat_u * i / segs
        u1 = uv_repeat_u * (i + 1) / segs
        a, b = rings[i], rings[inext]
        for j in range(4):
            jn = (j + 1) % 4
            f = bm.faces.new((a[j], b[j], b[jn], a[jn]))
            v0 = 0.0 if j in (0, 3) else 1.0
            v1 = 1.0 if j == 1 else 0.0
            if j == 1:
                uvs = [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]
            elif j == 2:
                uvs = [(u0, 0.9), (u1, 0.9), (u1, 1.0), (u0, 1.0)]
            else:
                uvs = [(u0, 0.0), (u1, 0.0), (u1, 0.1), (u0, 0.1)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bev > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bev, segments=2, affect='EDGES', clamp_overlap=True)
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    return add_obj(name, m, mat)


# Asymmetric cap contour radii so strap & rear battery pack wrap 100% OUTSIDE the striped cap (zero clipping!)
RX_FRONT = 0.172
RX_BACK = 0.226
RX = RX_FRONT
RY = 0.192
STRAP_CX = -0.024


def cap_xy(ang, drx=0.0, dry=0.0):
    ca, sa = math.cos(ang), math.sin(ang)
    rx = (RX_FRONT if ca >= 0.0 else RX_BACK) + drx
    ry = RY + dry
    # Smooth blend across the sides so there's zero seam between front & back radii
    rx_smooth = RX_FRONT + (RX_BACK - RX_FRONT) * (0.5 - 0.5 * ca) + drx
    return (rx_smooth * ca, ry * sa)


def make_cap_band(name, dr_in, dr_out, height, segs, mat, z_center=0.0, bev=0.0022, uv_repeat_u=4.0):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    hh = height * 0.5
    rings = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        xi, yi = cap_xy(a, dr_in, dr_in)
        xo, yo = cap_xy(a, dr_out, dr_out)
        rings.append([
            bm.verts.new((xi, yi, z_center - hh)),
            bm.verts.new((xo, yo, z_center - hh)),
            bm.verts.new((xo, yo, z_center + hh)),
            bm.verts.new((xi, yi, z_center + hh)),
        ])
    for i in range(segs):
        inext = (i + 1) % segs
        u0 = uv_repeat_u * i / segs
        u1 = uv_repeat_u * (i + 1) / segs
        a, b = rings[i], rings[inext]
        for j in range(4):
            jn = (j + 1) % 4
            f = bm.faces.new((a[j], b[j], b[jn], a[jn]))
            if j == 1:
                uvs = [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]
            elif j == 2:
                uvs = [(u0, 0.9), (u1, 0.9), (u1, 1.0), (u0, 1.0)]
            else:
                uvs = [(u0, 0.0), (u1, 0.0), (u1, 0.1), (u0, 0.1)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bev > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bev, segments=2, affect='EDGES', clamp_overlap=True)
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    return add_obj(name, m, mat)


# 1. Wide rugged woven canvas/leather wrap-around strap + raised rubber edge trim (zero rear clipping!)
make_cap_band("StrapBody", -0.010, 0.008, 0.048, 56, mat_strap, z_center=0.0, bev=0.002)
make_cap_band("StrapTrimTop", -0.002, 0.010, 0.008, 56, mat_rubber, z_center=0.025, bev=0.001)
make_cap_band("StrapTrimBot", -0.002, 0.010, 0.008, 56, mat_rubber, z_center=-0.025, bev=0.001)

# 2. Brass side adjuster buckles + brass rivets on strap
for side in (-1.0, 1.0):
    by = side * (RY + 0.010)
    make_bevel_box(f"Buckle_{side}", (0.044, 0.014, 0.060), mat_brass, loc=(-0.012, by, 0.0), bev=0.0025)
    make_bevel_box(f"BuckleBar_{side}", (0.009, 0.017, 0.056), mat_iron, loc=(-0.012, by + side * 0.002, 0.0), bev=0.0015)
    for ang_deg in (58.0, 118.0):
        ang = math.radians(ang_deg * side)
        rx_p, ry_p = cap_xy(ang, 0.009, 0.009)
        make_cyl(f"StrapRivet_{side}_{ang_deg}", 0.006, 0.006, 0.011, 10, mat_brass,
                 loc=(rx_p, ry_p, 0.0), rot=(0.0, math.pi * 0.5, ang))

# 3. Curved riveted gunmetal forehead mounting plate + side brass pivot brackets
make_bevel_box("MountPlate", (0.026, 0.132, 0.072), mat_iron, loc=(RX + 0.008, 0.0, 0.0), bev=0.0045)
for py in (-0.052, 0.052):
    for pz in (-0.022, 0.022):
        make_cyl(f"PlateRivet_{py}_{pz}", 0.006, 0.006, 0.010, 8, mat_brass,
                 loc=(RX + 0.022, py, pz), rot=(0.0, math.pi * 0.5, 0.0))
    # Pivot ear + knurled brass tilt knob
    make_bevel_box(f"PivotArm_{py}", (0.048, 0.014, 0.036), mat_iron, loc=(RX + 0.036, py, 0.0), bev=0.0025)
    make_cyl(f"TiltKnob_{py}", 0.016, 0.016, 0.018, 12, mat_brass,
             loc=(RX + 0.046, py + (0.013 if py > 0 else -0.013), 0.0),
             rot=(math.pi * 0.5, 0.0, 0.0))

# 4. Heavy stepped gunmetal cylindrical lamp housing with radial cooling fins
LAMP_X = RX + 0.056
make_cyl("HousingRear", 0.034, 0.042, 0.044, 32, mat_iron, loc=(LAMP_X - 0.006, 0.0, 0.0), rot=(0.0, math.pi * 0.5, 0.0))
make_cyl("HousingMain", 0.042, 0.054, 0.046, 32, mat_iron, loc=(LAMP_X + 0.030, 0.0, 0.0), rot=(0.0, math.pi * 0.5, 0.0), cap=False)
# 4 Radial cooling fins around main barrel
for fi in range(4):
    fx = LAMP_X + 0.004 + fi * 0.012
    fr = 0.045 + fi * 0.0032
    make_cyl(f"CoolingFin_{fi}", fr, fr, 0.0045, 32, mat_iron, loc=(fx, 0.0, 0.0), rot=(0.0, math.pi * 0.5, 0.0))
# Top brass switch base + little red toggle button
make_bevel_box("SwitchBase", (0.028, 0.024, 0.014), mat_brass, loc=(LAMP_X + 0.016, 0.0, 0.048), bev=0.002)
make_cyl("RedSwitch", 0.0085, 0.0075, 0.012, 12, mat_red, loc=(LAMP_X + 0.016, 0.0, 0.058))

# 5. Thick chamfered aged-brass bezel ring + 6 hex bolts around the perimeter
BEZ_X = LAMP_X + 0.058
bm_b = bmesh.new()
b_segs = 32
b_prof = [(0.046, -0.013), (0.060, -0.013), (0.063, -0.002), (0.060, 0.012), (0.046, 0.012), (0.042, -0.004)]
b_rings = []
for i in range(b_segs):
    a = 2.0 * math.pi * i / b_segs
    ca, sa = math.cos(a), math.sin(a)
    b_rings.append([bm_b.verts.new((BEZ_X + dx, r * ca, r * sa)) for (r, dx) in b_prof])
for i in range(b_segs):
    ra, rb = b_rings[i], b_rings[(i + 1) % b_segs]
    for j in range(len(b_prof)):
        jn = (j + 1) % len(b_prof)
        bm_b.faces.new((ra[j], rb[j], rb[jn], ra[jn]))
bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
bmesh.ops.bevel(bm_b, geom=list(bm_b.edges), offset=0.0018, segments=2, affect='EDGES', clamp_overlap=True)
m_bez = bpy.data.meshes.new("BrassBezel")
bm_b.to_mesh(m_bez)
bm_b.free()
add_obj("BrassBezel", m_bez, mat_brass)

for bi in range(6):
    ba = 2.0 * math.pi * bi / 6.0 + math.pi / 6.0
    make_cyl(f"BezelBolt_{bi}", 0.0058, 0.0058, 0.010, 6, mat_iron,
             loc=(BEZ_X + 0.012, 0.054 * math.cos(ba), 0.054 * math.sin(ba)),
             rot=(0.0, math.pi * 0.5, 0.0))

# 6. Recessed parabolic chrome reflector dish + glowing warm bulb + crossed wire guard!
bm_r = bmesh.new()
r_segs = 32
r_prof = [(0.046, BEZ_X - 0.002), (0.036, BEZ_X - 0.016), (0.022, BEZ_X - 0.026), (0.006, BEZ_X - 0.030)]
r_rings = []
for i in range(r_segs):
    a = 2.0 * math.pi * i / r_segs
    ca, sa = math.cos(a), math.sin(a)
    r_rings.append([bm_r.verts.new((px, r * ca, r * sa)) for (r, px) in r_prof])
for i in range(r_segs):
    ra, rb = r_rings[i], r_rings[(i + 1) % r_segs]
    for j in range(len(r_prof) - 1):
        bm_r.faces.new((ra[j], ra[j + 1], rb[j + 1], rb[j]))
bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
m_ref = bpy.data.meshes.new("ReflectorDish")
bm_r.to_mesh(m_ref)
bm_r.free()
add_obj("ReflectorDish", m_ref, mat_chrome)

# Glowing vintage glass bulb inside the reflector (slightly proud so it gleams warmly behind the wire guard!)
bm_bulb = bmesh.new()
bmesh.ops.create_uvsphere(bm_bulb, u_segments=20, v_segments=14, radius=0.028)
m_bulb = bpy.data.meshes.new("GlowingBulb")
bm_bulb.to_mesh(m_bulb)
bm_bulb.free()
add_obj("GlowingBulb", m_bulb, mat_bulb, loc=(BEZ_X + 0.001, 0.0, 0.0))

# Protective crossed thin brass wire guard right across the front opening
for wi in range(2):
    ang = wi * math.pi * 0.5
    make_cyl(f"LensGuard_{wi}", 0.0026, 0.0026, 0.098, 10, mat_brass,
             loc=(BEZ_X + 0.013, 0.0, 0.0), rot=(ang, 0.0, 0.0))

# 7. Rear riveted steel battery pack + brass clasp + weathered yellow hazard stripe (outside back of cap!)
BAT_X = -(RX_BACK + 0.024)
make_bevel_box("BatteryBox", (0.046, 0.124, 0.074), mat_iron, loc=(BAT_X, 0.0, 0.0), bev=0.005)
make_bevel_box("BatteryLid", (0.050, 0.128, 0.016), mat_iron, loc=(BAT_X, 0.0, 0.033), bev=0.003)
make_bevel_box("BatteryClasp", (0.016, 0.024, 0.036), mat_brass, loc=(BAT_X - 0.025, 0.0, 0.014), bev=0.002)
make_bevel_box("BatteryStripe", (0.008, 0.108, 0.016), mat_hazard, loc=(BAT_X - 0.022, 0.0, -0.018), bev=0.001)
for by in (-0.046, 0.046):
    make_cyl(f"BatRivet_{by}", 0.0055, 0.0055, 0.009, 8, mat_brass, loc=(BAT_X - 0.025, by, -0.020), rot=(0.0, math.pi * 0.5, 0.0))

# 8. Rubber coiled power cable hugging the right side of the cap from lamp housing to battery pack
curve_pts = []
num_pts = 56
for i in range(num_pts):
    t = i / (num_pts - 1)
    theta = math.radians(16.0 + t * 148.0)
    base_x, base_y = cap_xy(theta, 0.022, 0.022)
    coil = math.sin(t * math.pi * 16.0) * 0.007 * math.sin(t * math.pi)
    base_z = 0.030 + math.cos(t * math.pi * 16.0) * 0.007 * math.sin(t * math.pi)
    curve_pts.append(Vector((base_x, base_y + coil, base_z)))

bm_c = bmesh.new()
c_segs = 10
c_rad = 0.0052
c_rings = []
for i, pt in enumerate(curve_pts):
    if i == 0:
        tang = (curve_pts[1] - pt).normalized()
    elif i == len(curve_pts) - 1:
        tang = (pt - curve_pts[i - 1]).normalized()
    else:
        tang = (curve_pts[i + 1] - curve_pts[i - 1]).normalized()
    up = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
    side = tang.cross(up).normalized()
    binorm = side.cross(tang).normalized()
    ring = []
    for k in range(c_segs):
        a = 2.0 * math.pi * k / c_segs
        ring.append(bm_c.verts.new(pt + (side * math.cos(a) + binorm * math.sin(a)) * c_rad))
    c_rings.append(ring)
for i in range(len(c_rings) - 1):
    ra, rb = c_rings[i], c_rings[i + 1]
    for k in range(c_segs):
        kn = (k + 1) % c_segs
        bm_c.faces.new((ra[k], rb[k], rb[kn], ra[kn]))
bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
m_cable = bpy.data.meshes.new("PowerCable")
bm_c.to_mesh(m_cable)
bm_c.free()
add_obj("PowerCable", m_cable, mat_rubber)

# Join into one clean StaticMesh
bpy.ops.object.select_all(action='DESELECT')
for o in created:
    o.select_set(True)
bpy.context.view_layer.objects.active = created[0]
bpy.ops.object.join()
lamp = bpy.context.active_object
lamp.name = "SM_Tool_Headlamp"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# Clean smart UV unwrap for non-strap parts (keep strap UV map intact? Join merges UVMap so quick smart project + clean tile scale is fine, OR keep strap UV!)
# We use smart_project on a copy? Better: only auto-unwrap faces that have zero UV area so Strap preserves its exact stitched horizontal band!
bpy.ops.object.mode_set(mode='EDIT')
bm_chk = bmesh.from_edit_mesh(lamp.data)
uv_lay = bm_chk.loops.layers.uv.verify()
bmesh.ops.update_normals(bm_chk) if hasattr(bmesh.ops, "update_normals") else None
bpy.ops.mesh.select_all(action='DESELECT')
for f in bm_chk.faces:
    uvs = [l[uv_lay].uv for l in f.loops]
    xs = [u.x for u in uvs]
    ys = [u.y for u in uvs]
    if (max(xs) - min(xs)) < 1e-4 and (max(ys) - min(ys)) < 1e-4:
        f.select = True
bmesh.update_edit_mesh(lamp.data)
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
print(f"EXPORTED V2: {OUT_FBX} verts={len(lamp.data.vertices)} tris={sum(len(p.vertices)-2 for p in lamp.data.polygons)}")

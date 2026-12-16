"""
Rocket Yard - Custom Terrain Sculptor for Guard Checkpoint & Dorm Island
1. Grades ONLY the Guard Checkpoint pad on SM_MainIsland_Grass.obj (X=2700..3850, Y_ue=-14850..-13850 -> Z=396,
   smoothly blended over 750 UU so zero dirt pokes into SM_GuardCheckpointBuilding and nothing else on Main Island changes!).
2. Rebuilds SM_DormIsland_Grass.obj & SM_DormIsland_Beach.obj completely to fit:
   - Bridge landing terrace at (X=8780, Y=-14400, Z=398)
   - Flat prison compound plateau at Z=440 spanning X=8780..13600, Y=-18650..-14050 (Cellblock, Concrete Yard & all 4 fence lines!)
   - Smooth sandy slope outside the East fence (X=13600..15800) leading down from Secret Torn Fence Hole (Z=440) to Wooden Pier (15950, -14900, Z=155)!
   - Organic stylized coastline & sandy beach down to seabed (Z=-180).

NOTE on OBJ <-> UE5 coordinate convention in this repo:
  Verified from SM_MainIsland_Grass.obj:
  OBJ (X, Y, Z) -> UE5 (X, -Y, Z) (1 OBJ unit = 1 cm = 1 UU).
  So UE5 Y = -14400 corresponds to OBJ Y = +14400!
"""

import os
import math
import shutil

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
LOWPOLY_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\LowPoly")


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def rect_sdf(x, y, x0, x1, y0, y1):
    """Signed distance to axis-aligned rectangle [x0..x1] x [y0..y1] (<=0 inside, >0 outside)."""
    dx = max(x0 - x, 0.0, x - x1)
    dy = max(y0 - y, 0.0, y - y1)
    return math.hypot(dx, dy)


# ---------------------------------------------------------------------------
# 1. Grade ONLY the Guard Checkpoint Pad on SM_MainIsland_Grass.obj
# ---------------------------------------------------------------------------
def grade_main_island_guard_pad():
    obj_path = os.path.join(LOWPOLY_DIR, "SM_MainIsland_Grass.obj")
    bak_path = obj_path + ".orig_bak"
    if not os.path.exists(bak_path):
        shutil.copy2(obj_path, bak_path)

    # Read from clean backup so repeated runs are 100% idempotent
    with open(bak_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    # Guard Checkpoint Building sits at UE5 X=3140..3820, Y=-14700..-13900 (Z=400),
    # plus front entry approach on Main Island X=2650..3140.
    # In OBJ coords: Y_obj = -Y_ue -> Y_obj in [+13850 .. +14850]
    PAD_X0, PAD_X1 = 2650.0, 3950.0
    PAD_Y0, PAD_Y1 = 13850.0, 14850.0
    TARGET_Z = 394.0
    BLEND_DIST = 850.0

    modified = 0
    out_lines = []
    for line in lines:
        if line.startswith("v "):
            parts = line.split()
            x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
            d = rect_sdf(x, y, PAD_X0, PAD_X1, PAD_Y0, PAD_Y1)
            if d < BLEND_DIST:
                w = 1.0 - smoothstep(0.0, BLEND_DIST, d)
                new_z = z * (1.0 - w) + TARGET_Z * w
                out_lines.append(f"v {x:.4f} {y:.4f} {new_z:.4f}\n")
                modified += 1
            else:
                out_lines.append(line)
        else:
            out_lines.append(line)

    with open(obj_path, "w", encoding="utf-8") as f:
        f.writelines(out_lines)
    print(f"[MAIN ISLAND] Graded {modified} vertices around Guard Checkpoint to Z={TARGET_Z} -> {obj_path}")


# ---------------------------------------------------------------------------
# 2. Build Custom Purpose-Built Dorm Island (Grass + Beach) in World Coords
#    (Actor loc will be set to (0, 0, 0) in UE5 for clean world alignment!)
# ---------------------------------------------------------------------------
def write_grid_obj(filepath, xs, ys, height_fn, uv_scale=800.0):
    nx = len(xs)
    ny = len(ys)
    verts = []
    uvs = []
    for j, y_ue in enumerate(ys):
        y_obj = -y_ue  # UE5 Y -> OBJ Y
        for i, x in enumerate(xs):
            z = height_fn(x, y_ue)
            verts.append((x, y_obj, z))
            uvs.append((x / uv_scale, y_ue / uv_scale))

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"# Custom Sculpted Dorm Island Mesh\n")
        for x, y, z in verts:
            f.write(f"v {x:.3f} {y:.3f} {z:.3f}\n")
        for u, v in uvs:
            f.write(f"vt {u:.5f} {v:.5f}\n")
        # Quads split into 2 CCW triangles (outward +Z normal in UE5)
        for j in range(ny - 1):
            for i in range(nx - 1):
                v00 = j * nx + i + 1
                v10 = j * nx + (i + 1) + 1
                v01 = (j + 1) * nx + i + 1
                v11 = (j + 1) * nx + (i + 1) + 1
                # Keep faces where at least one vertex is above seabed floor (-175)
                # Winding: v00->v11->v10 and v00->v01->v11 gives POSITIVE +Z normals in OBJ/UE5 (matching SM_MainIsland_Grass!)
                if max(verts[v00 - 1][2], verts[v10 - 1][2], verts[v01 - 1][2], verts[v11 - 1][2]) > -175.0:
                    f.write(f"f {v00}/{v00} {v11}/{v11} {v10}/{v10}\n")
                    f.write(f"f {v00}/{v00} {v01}/{v01} {v11}/{v11}\n")
    print(f"[DORM ISLAND] Wrote {nx}x{ny} grid -> {filepath}")


def dorm_noise(x, y):
    """Subtle organic coastline/hill variation (no harsh bumps)."""
    return (
        math.sin(x * 0.00085 + y * 0.00045) * 0.55
        + math.cos(x * 0.0014 - y * 0.0011) * 0.30
        + math.sin(x * 0.0023 + y * 0.0019) * 0.15
    )


def dorm_beach_height(x, y_ue):
    # Island core spans X=8600..15800, Y=-19200..-13600
    # 1) Main prison compound plateau: X=8750..13650, Y=-18650..-14050 -> Z = 438
    d_comp = rect_sdf(x, y_ue, 8750.0, 13650.0, -18650.0, -14050.0)
    # 2) Bridge landing terrace: X=8550..9200, Y=-14800..-14000 -> Z = 398
    d_bridge = rect_sdf(x, y_ue, 8550.0, 9200.0, -14800.0, -14000.0)
    # 3) Wide East Pier beach zone outside fence: X=13650..15550, Y=-17400..-14100 -> gently slopes 438 -> 148!
    d_pier_zone = rect_sdf(x, y_ue, 13650.0, 15550.0, -17400.0, -14100.0)

    n = dorm_noise(x, y_ue)

    # Start from seabed -180
    # Overall organic island footprint (with extra room on East pier side!)
    # Shift coastline slightly with noise so island isn't a rigid rectangle
    nx_warp = n * 280.0
    ny_warp = dorm_noise(y_ue, x) * 280.0

    # Beach outer extent: X=8100..16050, Y=-19400..-13400
    d_outer = rect_sdf(x + nx_warp, y_ue + ny_warp, 8750.0, 15150.0, -18700.0, -14050.0)
    # Smooth drop from plateau/beach into ocean (water is Z=65, seabed Z=-180)
    if d_comp <= 0.0:
        z = 438.0
    else:
        # Check if we're in the East Pier slope zone (X > 13650)
        if x > 13650.0 and -18200.0 <= y_ue <= -13800.0:
            # Smooth slope from X=13650 (Z=438) down to X=15450 (Z=142), then into water at X=16100 (Z=-120)
            t_east = smoothstep(13650.0, 15450.0, x)
            z_east = 438.0 * (1.0 - t_east) + 142.0 * t_east
            # Drop smoothly below water past X=15550 or outside Y range
            t_sea_x = smoothstep(15450.0, 16350.0, x + nx_warp * 0.5)
            d_y = max(-17800.0 - y_ue, 0.0, y_ue - (-14050.0))
            t_sea_y = smoothstep(0.0, 1250.0, d_y + abs(ny_warp) * 0.4)
            t_sea = max(t_sea_x, t_sea_y)
            z = z_east * (1.0 - t_sea) + (-180.0) * t_sea
        else:
            # Steep coastal drop around West (strait), North & South edges!
            t_drop = smoothstep(0.0, 1350.0, d_outer)
            z = 438.0 * (1.0 - t_drop) + (-180.0) * t_drop

    # Blend bridge landing terrace smoothly to Z=398 right at X=8550..9050, Y=-14750..-14050
    if d_bridge < 450.0:
        wb = 1.0 - smoothstep(0.0, 450.0, d_bridge)
        z = z * (1.0 - wb) + 398.0 * wb

    # Add tiny natural organic variation ONLY outside the flat compound plateau
    if d_comp > 120.0 and z > -140.0:
        z += n * 14.0 * smoothstep(120.0, 600.0, d_comp)

    return z


def dorm_grass_height(x, y_ue):
    """Upper grass cap above Z=230, leaving a wide golden sandy beach ring (Z=65..230) all around the island!"""
    zb = dorm_beach_height(x, y_ue)
    if zb > 250.0:
        return zb + 3.0
    elif zb > 195.0:
        t = smoothstep(195.0, 250.0, zb)
        return (zb - 35.0) * (1.0 - t) + (zb + 3.0) * t
    else:
        return zb - 40.0


def build_custom_dorm_island():
    # 72x64 grid covering X=7400..17200, Y=-20400..-12400 (~135 UU resolution — super smooth!)
    xs = [7400.0 + i * (9800.0 / 72.0) for i in range(73)]
    ys = [-20400.0 + j * (8000.0 / 60.0) for j in range(61)]

    beach_path = os.path.join(LOWPOLY_DIR, "SM_DormIsland_Beach.obj")
    grass_path = os.path.join(LOWPOLY_DIR, "SM_DormIsland_Grass.obj")
    write_grid_obj(beach_path, xs, ys, dorm_beach_height, uv_scale=900.0)
    write_grid_obj(grass_path, xs, ys, dorm_grass_height, uv_scale=900.0)


if __name__ == "__main__":
    print("=== Rebuilding Custom Dorm Island with Upward +Z Normals ===")
    build_custom_dorm_island()
    print("=== DORM ISLAND MESHES READY ===")

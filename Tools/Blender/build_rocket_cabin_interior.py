"""Build the 8-player Scrapyard Rocket Cabin Interior shell (SM_Rocket_CabinInterior) matching the Art Bible."""

import math
import os
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Rocket\Interior")
FBX_PATH = os.path.join(OUT_DIR, "SM_Rocket_CabinInterior.fbx")
VERIFY_PNG = (
    r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\cabin_interior_verify.png"
)


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(hex_str: str) -> tuple:
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), 1.0)


def make_pbr_mat(name: str, hex_str: str, metallic: float, roughness: float, emission_strength: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    rgba = hex_rgba(hex_str)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission_strength > 0.0:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = rgba
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def add_mat_slot(bm: bmesh.types.BMesh, mesh_obj: bpy.types.Object, mat: bpy.types.Material) -> int:
    mats = mesh_obj.data.materials
    for i, m in enumerate(mats):
        if m == mat:
            return i
    mats.append(mat)
    return len(mats) - 1


def create_solid_box(bm: bmesh.types.BMesh, center: tuple, size: tuple, mat_idx: int, rot_euler: tuple = (0.0, 0.0, 0.0)) -> None:
    xf = Matrix.Translation(center) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((*size, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=xf)
    verts = set(ret["verts"])
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
            f.smooth = False


def create_cylinder(bm: bmesh.types.BMesh, radius: float, depth: float, segs: int, center: tuple, rot_euler: tuple, mat_idx: int) -> None:
    xf = Matrix.Translation(center) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=depth, matrix=xf
    )
    verts = set(ret["verts"])
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
            f.smooth = True


def build_arch_shell(
    bm: bmesh.types.BMesh,
    x0: float,
    x1: float,
    r_in: float,
    r_out: float,
    ang_start_deg: float,
    ang_end_deg: float,
    segs: int,
    mat_idx: int,
    center_z: float = 0.90,
) -> None:
    """Create a thick cylindrical arch shell along X spanning angle around +X axis (0=+Y, 90=+Z, 180=-Y)."""
    v_in_0, v_in_1, v_out_0, v_out_1 = [], [], [], []
    for i in range(segs + 1):
        ang = math.radians(ang_start_deg + (ang_end_deg - ang_start_deg) * (i / float(segs)))
        cy = math.cos(ang)
        cz = math.sin(ang)
        v_in_0.append(bm.verts.new((x0, r_in * cy, center_z + r_in * cz)))
        v_in_1.append(bm.verts.new((x1, r_in * cy, center_z + r_in * cz)))
        v_out_0.append(bm.verts.new((x0, r_out * cy, center_z + r_out * cz)))
        v_out_1.append(bm.verts.new((x1, r_out * cy, center_z + r_out * cz)))

    created = []
    for i in range(segs):
        # Inner curved surface, outer curved surface, front & back caps
        created.append(bm.faces.new((v_in_0[i], v_in_1[i], v_in_1[i + 1], v_in_0[i + 1])))
        created.append(bm.faces.new((v_out_0[i], v_out_0[i + 1], v_out_1[i + 1], v_out_1[i])))
        created.append(bm.faces.new((v_in_0[i], v_in_0[i + 1], v_out_0[i + 1], v_out_0[i])))
        created.append(bm.faces.new((v_in_1[i], v_out_1[i], v_out_1[i + 1], v_in_1[i + 1])))
    # End side caps
    created.append(bm.faces.new((v_in_0[0], v_out_0[0], v_out_1[0], v_in_1[0])))
    created.append(bm.faces.new((v_in_0[-1], v_in_1[-1], v_out_1[-1], v_out_0[-1])))

    for f in created:
        f.material_index = mat_idx
        f.smooth = True


def build_corrugated_curved_patch(
    bm: bmesh.types.BMesh,
    x0: float,
    x1: float,
    r_base: float,
    ang_start_deg: float,
    ang_end_deg: float,
    mat_idx: int,
    center_z: float = 0.90,
    waves: int = 9,
    amp: float = 0.035,
    thickness: float = 0.03,
) -> None:
    """Create a corrugated metal sheet hugging the curved interior wall."""
    nx = waves * 2
    ns = 8
    front_grid = []
    back_grid = []
    for ix in range(nx + 1):
        t_x = ix / float(nx)
        x = x0 + (x1 - x0) * t_x
        ripple = amp * math.sin(t_x * waves * 2.0 * math.pi)
        col_f = []
        col_b = []
        for ia in range(ns + 1):
            ang = math.radians(ang_start_deg + (ang_end_deg - ang_start_deg) * (ia / float(ns)))
            cy, cz = math.cos(ang), math.sin(ang)
            r_f = r_base - ripple
            r_b = r_f + thickness
            col_f.append(bm.verts.new((x, r_f * cy, center_z + r_f * cz)))
            col_b.append(bm.verts.new((x, r_b * cy, center_z + r_b * cz)))
        front_grid.append(col_f)
        back_grid.append(col_b)

    created = []
    for ix in range(nx):
        for ia in range(ns):
            created.append(bm.faces.new((front_grid[ix][ia], front_grid[ix + 1][ia], front_grid[ix + 1][ia + 1], front_grid[ix][ia + 1])))
            created.append(bm.faces.new((back_grid[ix][ia], back_grid[ix][ia + 1], back_grid[ix + 1][ia + 1], back_grid[ix + 1][ia])))
    for ix in range(nx):
        created.append(bm.faces.new((front_grid[ix][0], back_grid[ix][0], back_grid[ix + 1][0], front_grid[ix + 1][0])))
        created.append(bm.faces.new((front_grid[ix][-1], front_grid[ix + 1][-1], back_grid[ix + 1][-1], back_grid[ix][-1])))
    for ia in range(ns):
        created.append(bm.faces.new((front_grid[0][ia], front_grid[0][ia + 1], back_grid[0][ia + 1], back_grid[0][ia])))
        created.append(bm.faces.new((front_grid[-1][ia], back_grid[-1][ia], back_grid[-1][ia + 1], front_grid[-1][ia + 1])))

    for f in created:
        f.material_index = mat_idx
        f.smooth = True


def build_front_cockpit_cap(bm: bmesh.types.BMesh, m_steel: int, m_rust: int) -> None:
    """Build tapered front nose bulkhead (X=2.45..3.85) with 5 real open windshield bays."""
    # Tapered arch loft from X=2.45 (R=2.15) to X=3.75 (R=1.65) for ceiling & lower hull
    x_a, x_b = 2.45, 3.75
    r_a_in, r_a_out = 2.15, 2.31
    r_b_in, r_b_out = 1.60, 1.76
    cz_a, cz_b = 0.90, 1.05
    segs = 28

    # Solid curved dome ring from X=2.45 to X=3.75 covering all angles except lower floor cutout
    in_a, in_b, out_a, out_b = [], [], [], []
    for i in range(segs + 1):
        ang = math.radians(-48.0 + 276.0 * (i / float(segs)))
        cy, cz = math.cos(ang), math.sin(ang)
        in_a.append(bm.verts.new((x_a, r_a_in * cy, cz_a + r_a_in * cz)))
        in_b.append(bm.verts.new((x_b, r_b_in * cy, cz_b + r_b_in * cz)))
        out_a.append(bm.verts.new((x_a, r_a_out * cy, cz_a + r_a_out * cz)))
        out_b.append(bm.verts.new((x_b, r_b_out * cy, cz_b + r_b_out * cz)))

    faces_shell = []
    for i in range(segs):
        faces_shell.append(bm.faces.new((in_a[i], in_b[i], in_b[i + 1], in_a[i + 1])))
        faces_shell.append(bm.faces.new((out_a[i], out_a[i + 1], out_b[i + 1], out_b[i])))
        faces_shell.append(bm.faces.new((in_a[i], in_a[i + 1], out_a[i + 1], out_a[i])))
        faces_shell.append(bm.faces.new((in_b[i], out_b[i], out_b[i + 1], in_b[i + 1])))
    faces_shell.append(bm.faces.new((in_a[0], out_a[0], out_b[0], in_b[0])))
    faces_shell.append(bm.faces.new((in_a[-1], in_b[-1], out_b[-1], out_a[-1])))
    for f in faces_shell:
        f.material_index = m_steel
        f.smooth = True

    # Front nose face at X=3.75: solid lower console bulkhead (Z = -0.18 .. 1.34)
    create_solid_box(bm, (3.65, 0.0, 0.58), (0.24, 4.10, 1.52), m_steel)
    # Console shelf ledge under the 5 front windows
    create_solid_box(bm, (3.25, 0.0, 1.25), (0.85, 3.10, 0.10), m_rust)
    # Upper brow lintel above the 5 windows (Z = 2.24 .. 2.85)
    create_solid_box(bm, (3.62, 0.0, 2.54), (0.26, 2.95, 0.62), m_steel)
    # Left & Right curved cheek blocks sealing outer window & lower corner edges cleanly
    create_solid_box(bm, (3.55, -1.55, 1.15), (0.45, 0.60, 2.25), m_steel, (0.0, 0.0, math.radians(-18)))
    create_solid_box(bm, (3.55, 1.55, 1.15), (0.45, 0.60, 2.25), m_steel, (0.0, 0.0, math.radians(18)))

    # Window mullions creating 5 clean open cockpit bays across Y = -1.25 .. +1.25 (Z = 1.32 .. 2.24)
    # Bow center forward slightly for curved cockpit feel
    mullion_specs = [
        (3.52, -1.24, -0.35),
        (3.64, -0.76, -0.18),
        (3.72, -0.26, -0.05),
        (3.72, 0.26, 0.05),
        (3.64, 0.76, 0.18),
        (3.52, 1.24, 0.35),
    ]
    for mx, my, yaw in mullion_specs:
        create_solid_box(bm, (mx, my, 1.78), (0.16, 0.09, 0.96), m_rust, (0.0, math.radians(-10), yaw))

    # Top & bottom horizontal curved window frame sills
    for i in range(len(mullion_specs) - 1):
        x0, y0, _ = mullion_specs[i]
        x1, y1, _ = mullion_specs[i + 1]
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        seg_len = math.hypot(x1 - x0, y1 - y0) + 0.06
        ang_z = math.atan2(y1 - y0, x1 - x0)
        create_solid_box(bm, (cx, cy, 1.33), (0.18, seg_len, 0.08), m_rust, (0.0, 0.0, ang_z - math.pi * 0.5))
        create_solid_box(bm, (cx - 0.08, cy, 2.23), (0.18, seg_len, 0.08), m_rust, (0.0, 0.0, ang_z - math.pi * 0.5))


def build_cabin() -> bpy.types.Object:
    reset_scene()
    mesh_data = bpy.data.meshes.new("SM_Rocket_CabinInterior_Mesh")
    obj = bpy.data.objects.new("SM_Rocket_CabinInterior", mesh_data)
    bpy.context.collection.objects.link(obj)

    m_steel = add_mat_slot(None, obj, make_pbr_mat("M_Cabin_Steel", "#6F7679", 0.55, 0.62))
    m_rust = add_mat_slot(None, obj, make_pbr_mat("M_Cabin_Rust", "#5A463B", 0.45, 0.78))
    m_yellow = add_mat_slot(None, obj, make_pbr_mat("M_Cabin_YellowCorrugated", "#E2B82E", 0.25, 0.65))
    m_teal = add_mat_slot(None, obj, make_pbr_mat("M_Cabin_TealCorrugated", "#3E9B95", 0.25, 0.65))
    m_tape = add_mat_slot(None, obj, make_pbr_mat("M_Cabin_DuctTape", "#B8B5AE", 0.10, 0.55))
    m_lamp = add_mat_slot(None, obj, make_pbr_mat("M_Cabin_LampGlow", "#FFD066", 0.0, 0.25, emission_strength=3.5))

    bm = bmesh.new()

    # 1. Main Cylindrical Tunnel Shell (X = -3.80 .. +2.45)
    build_arch_shell(bm, -3.80, 2.45, r_in=2.15, r_out=2.31, ang_start_deg=-24.0, ang_end_deg=204.0, segs=30, mat_idx=m_steel)

    # 2. Solid Riveted Steel Floor (Z = -0.14 .. 0.0)
    create_solid_box(bm, (0.0, 0.0, -0.07), (7.60, 4.30, 0.14), m_steel)
    # Raised plate seam strips across floor
    for sx in (-3.2, -1.8, -0.4, 1.0, 2.4):
        create_solid_box(bm, (sx, 0.0, 0.008), (0.08, 3.85, 0.016), m_rust)
    for sy in (-0.85, 0.0, 0.85):
        create_solid_box(bm, (-0.3, sy, 0.008), (6.6, 0.06, 0.016), m_rust)

    # 3. 5 Riveted Interior Rib Arches
    for rx in (-3.30, -1.80, -0.30, 1.20, 2.42):
        build_arch_shell(bm, rx - 0.10, rx + 0.10, r_in=1.99, r_out=2.20, ang_start_deg=-20.0, ang_end_deg=200.0, segs=26, mat_idx=m_rust)
        # Rivets along inner rib face
        for ri in range(13):
            ang = math.radians(-8.0 + 196.0 * (ri / 12.0))
            ry = 1.98 * math.cos(ang)
            rz = 0.90 + 1.98 * math.sin(ang)
            if rz > 0.08:
                create_cylinder(bm, 0.028, 0.04, 8, (rx, ry, rz), (ang - math.pi * 0.5, 0.0, 0.0), m_steel)

    # 4. 8 Pairs of Steel L-Bracket Seat Mounts (4 Left Y=-1.05, 4 Right Y=+1.05)
    for bx in (-2.40, -1.10, 0.20, 1.50):
        for by in (-1.05, 1.05):
            for dy in (-0.18, 0.18):
                # Flat bolted base tab + vertical flange
                create_solid_box(bm, (bx, by + dy, 0.015), (0.22, 0.12, 0.03), m_rust)
                create_solid_box(bm, (bx - 0.07, by + dy, 0.075), (0.04, 0.11, 0.12), m_rust)
                create_cylinder(bm, 0.018, 0.025, 6, (bx + 0.04, by + dy, 0.035), (0.0, 0.0, 0.0), m_steel)

    # 5. Corrugated Wall Patches (alternating Mustard Yellow & Rocket Teal between ribs)
    bays = [(-3.15, -1.95, m_yellow), (-1.65, -0.45, m_teal), (-0.15, 1.05, m_yellow), (1.35, 2.30, m_teal)]
    for x0, x1, mat_id in bays:
        # Right side (+Y: angle -18..32 deg) and Left side (-Y: 148..198 deg)
        build_corrugated_curved_patch(bm, x0, x1, 2.13, -18.0, 26.0, mat_id, waves=8)
        build_corrugated_curved_patch(bm, x0, x1, 2.13, 154.0, 198.0, mat_id, waves=8)
        # Upper arch corrugated accent strips (angle 48..76 and 104..132)
        upper_mat = m_teal if mat_id == m_yellow else m_yellow
        build_corrugated_curved_patch(bm, x0, x1, 2.13, 48.0, 74.0, upper_mat, waves=7)
        build_corrugated_curved_patch(bm, x0, x1, 2.13, 106.0, 132.0, upper_mat, waves=7)

    # 6. Overhead & Lower Side Pipe Bundles + Duct Tape Wraps
    for side in (-1.0, 1.0):
        # Upper bundle (3 pipes)
        for p_idx, (dy_off, dz_off, pr) in enumerate([(1.74, 1.88, 0.055), (1.84, 1.76, 0.042), (1.89, 1.65, 0.035)]):
            create_cylinder(bm, pr, 6.20, 10, (-0.70, side * dy_off, dz_off), (0.0, math.pi * 0.5, 0.0), m_rust if p_idx != 1 else m_steel)
        # Lower side conduits
        for dz_off, pr in [(0.34, 0.032), (0.43, 0.028)]:
            create_cylinder(bm, pr, 6.10, 8, (-0.70, side * 1.98, dz_off), (0.0, math.pi * 0.5, 0.0), m_rust)
        # Duct tape bands holding pipes
        for tx in (-2.6, -1.0, 0.5, 1.9):
            create_solid_box(bm, (tx, side * 1.82, 1.77), (0.16, 0.14, 0.26), m_tape, (side * math.radians(32), 0.0, 0.0))

    # 7. 4 Hanging Cage Work-Lights (2 Left, 2 Right)
    for lx in (-1.05, 1.15):
        for ly in (-1.18, 1.18):
            # Mounting strut & cap
            create_cylinder(bm, 0.03, 0.24, 8, (lx, ly, 2.66), (0.0, 0.0, 0.0), m_rust)
            create_cylinder(bm, 0.11, 0.08, 10, (lx, ly, 2.53), (0.0, 0.0, 0.0), m_rust)
            # Glowing bulb
            create_cylinder(bm, 0.075, 0.18, 10, (lx, ly, 2.40), (0.0, 0.0, 0.0), m_lamp)
            # Cage bottom ring
            create_cylinder(bm, 0.105, 0.025, 10, (lx, ly, 2.28), (0.0, 0.0, 0.0), m_rust)
            for ci in range(4):
                ang = ci * math.pi * 0.5
                create_solid_box(bm, (lx + 0.10 * math.cos(ang), ly + 0.10 * math.sin(ang), 2.40), (0.018, 0.018, 0.24), m_rust)

    # 8. Rear Bulkhead Wall + Submarine Entry Hatch (X = -3.80)
    create_solid_box(bm, (-3.84, 0.0, 1.48), (0.16, 4.45, 3.25), m_steel)
    create_cylinder(bm, 0.92, 0.12, 20, (-3.72, 0.0, 1.18), (0.0, math.pi * 0.5, 0.0), m_rust)
    create_cylinder(bm, 0.78, 0.14, 20, (-3.70, 0.0, 1.18), (0.0, math.pi * 0.5, 0.0), m_steel)
    # Valve wheel on rear hatch
    create_cylinder(bm, 0.22, 0.05, 12, (-3.59, 0.0, 1.18), (0.0, math.pi * 0.5, 0.0), m_yellow)

    # 9. Front Tapered Cockpit Nose with 5 Open Windshield Cutouts
    build_front_cockpit_cap(bm, m_steel, m_rust)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh_data)
    bm.free()
    mesh_data.update()

    # Generate smart UV projection so UE5 lightmaps / textures behave cleanly
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")

    tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    print(f"[Cabin] Tris={tris}, Mats={len(obj.data.materials)}")
    return obj


def export_fbx(obj: bpy.types.Object) -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=FBX_PATH,
        use_selection=True,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
    )
    print(f"[Exported] {FBX_PATH} ({os.path.getsize(FBX_PATH)} bytes)")


def render_verify() -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    world = bpy.data.worlds.new("Sky")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs[0].default_value = (0.35, 0.72, 0.98, 1.0)
        bg.inputs[1].default_value = 1.6

    # Warm interior point lights matching cage lamps + outside sun
    for lx in (-1.05, 1.15):
        for ly in (-1.0, 1.0):
            bpy.ops.object.light_add(type="POINT", location=(lx, ly, 2.25))
            lt = bpy.context.active_object.data
            lt.energy = 120.0
            lt.color = (1.0, 0.78, 0.45)

    bpy.ops.object.light_add(type="SUN", location=(6.0, -3.0, 8.0), rotation=(math.radians(55), 0.0, math.radians(110)))
    bpy.context.active_object.data.energy = 2.5

    bpy.ops.object.camera_add(location=(-3.25, 0.0, 1.48), rotation=(math.radians(88.0), 0.0, math.radians(-90.0)))
    cam = bpy.context.active_object
    cam.data.lens = 18.0
    scene.camera = cam
    scene.render.filepath = VERIFY_PNG
    bpy.ops.render.render(write_still=True)


def main() -> None:
    obj = build_cabin()
    export_fbx(obj)
    render_verify()


if __name__ == "__main__":
    main()

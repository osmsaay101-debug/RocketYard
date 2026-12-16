"""
RocketYard - Bridge Security 3D Assets Builder
Exports into SourceArt/Art/Security/:
  1. SM_DormBridgeGate_Frame.fbx  (560cm wide along Y, 320cm tall, heavy riveted iron prison portal)
  2. SM_DormBridgeGate_DoorL.fbx  (hinge at origin, extends +265cm along +Y)
  3. SM_DormBridgeGate_DoorR.fbx  (hinge at origin, extends -265cm along -Y)
  4. SM_DormBridgeGate_Chains.fbx (heavy interlocking iron chains + chunky brass padlock at gate center)
  5. SM_XRay_FuseBox.fbx          (industrial electrical breaker box for X-Ray sabotage)
  6. SM_XRay_FuseLever.fbx        (flippable red breaker handle, pivot at axle)
  7. SM_GuardDropoffBox.fbx       (riveted contraband surrender drop-box beside X-Ray checkpoint)
"""

import os
import math
import bpy
import bmesh
from mathutils import Matrix, Vector

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Security")
os.makedirs(OUT_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, col, roughness=0.50, metallic=0.75):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*col, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return m


def add_part(parts, name, mat, fn, smooth=False):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    fn(bm)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = smooth
    parts.append(obj)
    return obj


def join_and_export(parts, name):
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = name
    fp = os.path.join(OUT_DIR, f"{name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=fp,
        use_selection=True,
        apply_unit_scale=True,
        global_scale=1.0,
        axis_forward="Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
    )
    print(f"[EXPORT_OK] {name}.fbx verts={len(obj.data.vertices)}")


def build_gate_frame():
    clear_scene()
    m_iron = make_mat("M_Sec_DarkIron", (0.13, 0.15, 0.17), 0.48, 0.85)
    m_rust = make_mat("M_Sec_RustedSteel", (0.28, 0.20, 0.16), 0.65, 0.68)
    m_haz = make_mat("M_Sec_HazardYellow", (0.86, 0.64, 0.12), 0.45, 0.15)
    parts = []

    def mk_pillars(bm):
        for sy in (-2.74, 2.74):
            # Main I-beam post
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, sy, 1.65)) @ Matrix.Diagonal((0.26, 0.24, 3.30, 1.0)))
            # Concrete/steel anchor footplate
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, sy, 0.10)) @ Matrix.Diagonal((0.42, 0.40, 0.20, 1.0)))
        # Overhead lintel beam spanning Y = -2.90 .. +2.90 at Z = 3.22
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 3.22)) @ Matrix.Diagonal((0.32, 5.84, 0.28, 1.0)))
    add_part(parts, "GateFrameIron", m_iron, mk_pillars)

    def mk_trim(bm):
        # Corner gusset plates & top security spikes
        for sy in (-2.50, 2.50):
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, sy, 2.98)) @ Matrix.Diagonal((0.18, 0.32, 0.28, 1.0)))
        for i in range(-11, 12):
            yy = i * 0.24
            bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=8,
                radius1=0.025, radius2=0.004, depth=0.34,
                matrix=Matrix.Translation((0, yy, 3.52))
            )
    add_part(parts, "GateFrameSpikes", m_rust, mk_trim)

    def mk_hazard(bm):
        # Hazard warning sign plate centered on overhead lintel
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 3.22)) @ Matrix.Diagonal((0.36, 2.10, 0.20, 1.0)))
    add_part(parts, "GateFrameHazard", m_haz, mk_hazard)

    join_and_export(parts, "SM_DormBridgeGate_Frame")


def build_gate_door(side):
    """side = +1 for DoorL (hinge at 0, extends +Y to +2.64), -1 for DoorR (extends -Y to -2.64)."""
    clear_scene()
    m_iron = make_mat("M_Sec_DarkIron", (0.13, 0.15, 0.17), 0.48, 0.85)
    m_plate = make_mat("M_Sec_RustedSteel", (0.24, 0.20, 0.18), 0.62, 0.72)
    m_brass = make_mat("M_Sec_BrassLock", (0.78, 0.56, 0.18), 0.32, 0.88)
    parts = []
    span = 2.62

    def mk_frame_bars(bm):
        # Outer vertical stiles (at y=0.04 and y=2.60)
        for dy in (0.05, span - 0.04):
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, side * dy, 1.54)) @ Matrix.Diagonal((0.10, 0.09, 3.04, 1.0)))
        # Horizontal rails (bottom, mid-low, lock-mid, top)
        for z in (0.08, 0.88, 1.55, 3.02):
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, side * (span * 0.5), z)) @ Matrix.Diagonal((0.10, span, 0.09, 1.0)))
        # Vertical prison bars every 20cm
        n_bars = 12
        for i in range(1, n_bars):
            y = side * (span * (i / n_bars))
            bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=10,
                radius1=0.022, radius2=0.022, depth=2.92,
                matrix=Matrix.Translation((0, y, 1.54))
            )
    add_part(parts, "DoorBars", m_iron, mk_frame_bars)

    def mk_kickplate(bm):
        # Solid lower steel kick-plate (z = 0.10 .. 0.86)
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, side * (span * 0.5), 0.48)) @ Matrix.Diagonal((0.05, span - 0.10, 0.76, 1.0)))
    add_part(parts, "DoorKickPlate", m_plate, mk_kickplate)

    def mk_hasp(bm):
        # Lock hasp bracket near center meeting edge
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, side * (span - 0.12), 1.38)) @ Matrix.Diagonal((0.16, 0.18, 0.14, 1.0)))
    add_part(parts, "DoorHasp", m_brass, mk_hasp)

    name = "SM_DormBridgeGate_DoorL" if side > 0 else "SM_DormBridgeGate_DoorR"
    join_and_export(parts, name)


def add_chain_link(bm, mat, rx=0.036, ry=0.062, thick=0.013):
    """Creates a chunky stylized oval iron chain link transformed by mat."""
    segs = 14
    t_segs = 6
    rings = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        cx, cy = rx * math.cos(a), ry * math.sin(a)
        nx, ny = math.cos(a), math.sin(a)
        loop = []
        for j in range(t_segs):
            b = 2.0 * math.pi * j / t_segs
            px = cx + thick * math.cos(b) * nx
            py = cy + thick * math.cos(b) * ny
            pz = thick * math.sin(b)
            loop.append(bm.verts.new(mat @ Vector((px, py, pz))))
        rings.append(loop)
    for i in range(segs):
        l1, l2 = rings[i], rings[(i + 1) % segs]
        for j in range(t_segs):
            nj = (j + 1) % t_segs
            bm.faces.new([l1[j], l1[nj], l2[nj], l2[j]])


def build_gate_chains():
    """Thick wrapped iron chains + heavy brass padlock spanning across the closed center bars."""
    clear_scene()
    m_chain = make_mat("M_Sec_ChainIron", (0.22, 0.24, 0.27), 0.38, 0.90)
    m_brass = make_mat("M_Sec_BrassLock", (0.84, 0.62, 0.16), 0.28, 0.90)
    parts = []

    def mk_chains(bm):
        # Two horizontal/crossed chain wraps on both sides of the gate bars (X = +0.10 and X = -0.10)
        for sx in (-0.11, 0.11):
            for idx in range(13):
                t = -0.58 + idx * 0.096
                sag = -0.05 * (1.0 - (t / 0.60) ** 2)
                rot = Matrix.Rotation(math.pi * 0.5, 4, "Y") if (idx % 2 == 0) else Matrix.Identity(4)
                m = Matrix.Translation((sx, t, 1.38 + sag)) @ rot
                add_chain_link(bm, m)
            # Second crossed diagonal wrap
            for idx in range(11):
                t = -0.46 + idx * 0.092
                zz = 1.38 + t * 0.42
                rot = Matrix.Rotation(math.pi * 0.5, 4, "Y") if (idx % 2 == 1) else Matrix.Identity(4)
                m = Matrix.Translation((sx * 1.15, t, zz)) @ Matrix.Rotation(0.38, 4, "X") @ rot
                add_chain_link(bm, m)
    add_part(parts, "GateChains", m_chain, mk_chains, smooth=True)

    def mk_padlock(bm):
        # Chunky heavy brass padlock hanging prominently on both faces of center
        for sx in (-0.18, 0.18):
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((sx, 0.0, 1.24)) @ Matrix.Diagonal((0.08, 0.17, 0.20, 1.0)))
            # Padlock shackle arch
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=0.018, radius2=0.018, depth=0.14, matrix=Matrix.Translation((sx, -0.045, 1.39)))
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=0.018, radius2=0.018, depth=0.14, matrix=Matrix.Translation((sx, 0.045, 1.39)))
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((sx, 0.0, 1.45)) @ Matrix.Diagonal((0.036, 0.12, 0.034, 1.0)))
    add_part(parts, "GatePadlock", m_brass, mk_padlock)

    join_and_export(parts, "SM_DormBridgeGate_Chains")


def build_fuse_box_and_lever():
    # 1. Fuse Box Body
    clear_scene()
    m_box = make_mat("M_Sec_FuseBody", (0.26, 0.30, 0.32), 0.52, 0.72)
    m_haz = make_mat("M_Sec_HazardYellow", (0.90, 0.68, 0.12), 0.42, 0.15)
    m_pipe = make_mat("M_Sec_DarkIron", (0.14, 0.16, 0.18), 0.45, 0.85)
    parts = []

    def mk_body(bm):
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 0)) @ Matrix.Diagonal((0.24, 0.46, 0.68, 1.0)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.13, 0, 0)) @ Matrix.Diagonal((0.04, 0.42, 0.62, 1.0)))
    add_part(parts, "FuseCabinet", m_box, mk_body)

    def mk_haz(bm):
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.155, 0, 0.22)) @ Matrix.Diagonal((0.02, 0.34, 0.12, 1.0)))
    add_part(parts, "FuseHazardPlate", m_haz, mk_haz)

    def mk_pipes(bm):
        for sy in (-0.12, 0.12):
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=0.03, radius2=0.03, depth=0.45, matrix=Matrix.Translation((0, sy, 0.52)))
    add_part(parts, "FuseConduits", m_pipe, mk_pipes, smooth=True)

    join_and_export(parts, "SM_XRay_FuseBox")

    # 2. Separate Flippable Red Breaker Lever (pivot at (0,0,0), extends along +X/+Z)
    clear_scene()
    m_red = make_mat("M_Sec_BreakerRed", (0.82, 0.16, 0.12), 0.38, 0.25)
    m_iron = make_mat("M_Sec_DarkIron", (0.15, 0.17, 0.20), 0.42, 0.88)
    parts = []

    def mk_arm(bm):
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.08, 0, 0.11)) @ Matrix.Diagonal((0.04, 0.04, 0.24, 1.0)))
    add_part(parts, "LeverArm", m_iron, mk_arm)

    def mk_grip(bm):
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=14,
            radius1=0.028, radius2=0.028, depth=0.14,
            matrix=Matrix.Translation((0.11, 0, 0.22)) @ Matrix.Rotation(math.pi * 0.5, 4, "X")
        )
    add_part(parts, "LeverGrip", m_red, mk_grip, smooth=True)

    join_and_export(parts, "SM_XRay_FuseLever")


def build_guard_dropoff_box():
    """Riveted heavy steel Contraband Surrender Drop-Box beside X-Ray checkpoint (pivot z=0)."""
    clear_scene()
    m_steel = make_mat("M_Sec_DarkIron", (0.18, 0.21, 0.24), 0.48, 0.80)
    m_haz = make_mat("M_Sec_HazardYellow", (0.88, 0.66, 0.14), 0.45, 0.20)
    m_green = make_mat("M_Sec_GuardGreen", (0.16, 0.54, 0.28), 0.48, 0.15)
    parts = []

    def mk_chest(bm):
        # Main bin body
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 0.50)) @ Matrix.Diagonal((0.68, 0.92, 1.00, 1.0)))
        # Top hooded mail/contraband drop chute
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((-0.05, 0, 1.12)) @ Matrix.Diagonal((0.58, 0.84, 0.28, 1.0)))
    add_part(parts, "DropBoxBody", m_steel, mk_chest)

    def mk_trim(bm):
        # Yellow hazard rim band & chute lip
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 0.96)) @ Matrix.Diagonal((0.72, 0.96, 0.08, 1.0)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.28, 0, 1.08)) @ Matrix.Diagonal((0.14, 0.62, 0.05, 1.0)))
    add_part(parts, "DropBoxTrim", m_haz, mk_trim)

    def mk_badge(bm):
        # Green "TESLIM" emblem plate on front
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.35, 0, 0.62)) @ Matrix.Diagonal((0.03, 0.54, 0.24, 1.0)))
    add_part(parts, "DropBoxBadge", m_green, mk_badge)

    join_and_export(parts, "SM_GuardDropoffBox")


if __name__ == "__main__":
    build_gate_frame()
    build_gate_door(+1)
    build_gate_door(-1)
    build_gate_chains()
    build_fuse_box_and_lever()
    build_guard_dropoff_box()
    print("[SECURITY_PROPS_OK]")

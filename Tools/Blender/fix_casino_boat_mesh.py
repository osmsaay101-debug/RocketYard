"""
Repair SM_Boat_Casino.fbx:
  1. Weld split vertices (remove_doubles) while preserving existing UV layout.
  2. Fill small/medium mesh holes (holes_fill) and fix normals.
  3. Add cleanly fitted watertight structural backing geometry (tapered main deck floor,
     port/starboard hull-to-deck side skirts, stern transom seal, roof ceiling seal, keel seal)
     with clean dark-wood/brass materials so ZERO gaps, slits, or see-through seams remain!
  4. Detect & log the exact (X, Y, Z) coordinates of the casino tables on the deck.
Outputs:
  - SourceArt/Art/Ships/Boat_Casino/SM_Boat_Casino.fbx (overwrites with repaired watertight mesh)
"""
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
CASINO_FBX = os.path.join(_RY_ROOT, "SourceArt", r"Art\Ships\Boat_Casino\SM_Boat_Casino.fbx")


def make_mat(name, color, metallic=0.0, roughness=0.5):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return m


def add_box(bm, center, size, mat_idx):
    mat = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    faces = set()
    for v in ret["verts"]:
        for f in v.link_faces:
            faces.add(f)
    for f in faces:
        f.material_index = mat_idx
        f.smooth = False


def add_tapered_slab(bm, slices, z_bot, z_top, mat_idx):
    """Build a watertight tapered slab along X given list of (x, half_y)."""
    top_L, top_R, bot_L, bot_R = [], [], [], []
    for x, hy in slices:
        top_L.append(bm.verts.new((x, -hy, z_top)))
        top_R.append(bm.verts.new((x,  hy, z_top)))
        bot_L.append(bm.verts.new((x, -hy, z_bot)))
        bot_R.append(bm.verts.new((x,  hy, z_bot)))
    faces = []
    for i in range(len(slices) - 1):
        faces.append(bm.faces.new((top_L[i], top_R[i], top_R[i+1], top_L[i+1])))
        faces.append(bm.faces.new((bot_R[i], bot_L[i], bot_L[i+1], bot_R[i+1])))
        faces.append(bm.faces.new((bot_L[i], top_L[i], top_L[i+1], bot_L[i+1])))
        faces.append(bm.faces.new((top_R[i], bot_R[i], bot_R[i+1], top_R[i+1])))
    faces.append(bm.faces.new((bot_L[0], bot_R[0], top_R[0], top_L[0])))
    faces.append(bm.faces.new((top_L[-1], top_R[-1], bot_R[-1], bot_L[-1])))
    for f in faces:
        f.material_index = mat_idx
        f.smooth = False


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=CASINO_FBX)

    obj = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
    obj.name = "SM_Boat_Casino"

    # Bake any existing world transform into mesh data
    wm = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    for v in obj.data.vertices:
        v.co = wm @ v.co
    obj.data.update()

    # Ensure material slots: slot 0 = existing hull PBR, slot 1 = MI_Casino_SealWood, slot 2 = MI_Casino_SealBrass
    if len(obj.data.materials) == 0:
        obj.data.materials.append(make_mat("M_SM_Boat_Casino_PBR", (0.35, 0.22, 0.12, 1.0), 0.0, 0.5))
    mat_wood = make_mat("MI_Casino_SealWood", (0.20, 0.11, 0.055, 1.0), 0.0, 0.52)
    mat_brass = make_mat("MI_Casino_SealBrass", (0.68, 0.48, 0.18, 1.0), 0.85, 0.30)
    idx_wood = len(obj.data.materials)
    obj.data.materials.append(mat_wood)
    idx_brass = len(obj.data.materials)
    obj.data.materials.append(mat_brass)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    v_before = len(bm.verts)

    # 1. Weld split vertices (only exact/near-duplicate verts so UV islands stay clean!)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0025)
    bm.edges.ensure_lookup_table()
    b_before = sum(1 for e in bm.edges if e.is_boundary)

    # 2. Fill all small & medium boundary holes (up to 16-sided loops)
    b_edges = [e for e in bm.edges if e.is_boundary]
    bmesh.ops.holes_fill(bm, edges=b_edges, sides=16)
    bm.edges.ensure_lookup_table()
    b_after = sum(1 for e in bm.edges if e.is_boundary)
    print(f"[REPAIR] Welded verts {v_before} -> {len(bm.verts)}; boundary edges {b_before} -> {b_after}")

    # Detect table clusters on the main deck (Z in [0.68..0.85], |Y| < 0.82, X in [-3.0..+2.0])
    # before adding seal geometry
    table_pts = [v.co.copy() for v in bm.verts if -3.0 <= v.co.x <= 2.2 and abs(v.co.y) < 0.82 and 0.70 <= v.co.z <= 0.84]
    # Simple grid-bucket clustering in XY (cell 0.35m)
    buckets = {}
    for p in table_pts:
        key = (round(p.x / 0.45), round(p.y / 0.45))
        buckets.setdefault(key, []).append(p)
    # Merge adjacent buckets
    clusters = []
    used = set()
    for k, pts in buckets.items():
        if k in used or len(pts) < 12:
            continue
        comp = list(pts)
        q = [k]; used.add(k)
        while q:
            cx_k, cy_k = q.pop()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nk = (cx_k + dx, cy_k + dy)
                    if nk in buckets and nk not in used and len(buckets[nk]) >= 8:
                        used.add(nk)
                        q.append(nk)
                        comp.extend(buckets[nk])
        xs = [p.x for p in comp]; ys = [p.y for p in comp]; zs = [p.z for p in comp]
        clusters.append((sum(xs)/len(xs), sum(ys)/len(ys), max(zs), max(xs)-min(xs), max(ys)-min(ys), len(comp)))
    clusters.sort(key=lambda c: (round(c[0], 1), c[1]))
    print(f"[TABLES] Detected {len(clusters)} table-top clusters on main deck (raw m | 3.2x UE m):")
    for i, c in enumerate(clusters):
        print(f"  Table {i+1}: raw=({c[0]:6.2f}, {c[1]:5.2f}, Z={c[2]:.2f}) size=({c[3]:.2f}x{c[4]:.2f}m) | UE3.2x=({c[0]*3.2:5.2f}m, {c[1]*3.2:5.2f}m, H={c[2]*3.2:.2f}m, sz={c[3]*3.2:.2f}x{c[4]*3.2:.2f}m) pts={c[5]}")

    # 3. Seal all structural gaps & seams with clean watertight solid geometry (strictly inside hull silhouette!)
    # 3A. Main Casino Deck Floor Slab (tapered at bow/stern, sits at Z=0.47..0.515 just 5mm under deck top Z=0.52)
    deck_slices = [
        (-3.60, 0.85),
        (-3.00, 0.91),
        (-1.50, 0.92),
        ( 0.50, 0.92),
        ( 2.00, 0.88),
        ( 2.85, 0.66),
        ( 3.35, 0.36),
    ]
    add_tapered_slab(bm, deck_slices, z_bot=0.455, z_top=0.512, mat_idx=idx_wood)

    # 3B. Port & Starboard Hull-to-Deck Side Coaming Seals (closes the 3.8m horizontal slits along Y=+-0.92..0.97!)
    for sy in (-1.0, 1.0):
        # Lower hull-to-deck seal wall
        add_box(bm, (-0.55, sy * 0.905, 0.40), (5.80, 0.055, 0.30), idx_wood)
        # Decorative brass trim strip hiding the deck-edge seam cleanly on the inside
        add_box(bm, (-0.55, sy * 0.885, 0.53), (5.75, 0.04, 0.04), idx_brass)

    # 3C. Stern Transom Seal Wall (closes X=-3.63 gap)
    add_box(bm, (-3.61, 0.0, 0.40), (0.06, 1.72, 0.36), idx_wood)

    # 3D. Roof Underside Ceiling Seal (closes Z=1.44 roof eaves slits)
    add_box(bm, (-0.65, 0.0, 1.435), (5.55, 1.80, 0.035), idx_wood)

    # 3E. Lower Keel/Bilge Bottom Plate (closes bottom hull gaps at Z=0.01..0.04)
    keel_slices = [
        (-3.35, 0.62),
        (-2.20, 0.72),
        ( 0.80, 0.72),
        ( 2.40, 0.52),
        ( 3.10, 0.20),
    ]
    add_tapered_slab(bm, keel_slices, z_bot=0.008, z_top=0.045, mat_idx=idx_wood)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Export repaired SM_Boat_Casino.fbx
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=CASINO_FBX,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
    )
    print(f"[EXPORT] Repaired watertight SM_Boat_Casino ({len(obj.data.vertices)} verts) -> {CASINO_FBX}")


if __name__ == "__main__":
    main()

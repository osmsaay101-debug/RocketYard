"""SM_Dorm_Hoop_Col: simple collision mesh for the basketball hoop (G-31).

Same origin and axes as SM_Dorm_Hoop (build_hoop() in build_dorm_fields_g27.py, metres, Blender
coordinates, origin under the middle of the ring, ring centre (0, 0, 3.05)).  It has no rope net and no
small hooks, so a ball of radius 0.12 m falls through the ring in physics.  Everything is one mesh of closed
convex-ish pieces with outward normals, triangulated, no materials, about 800 triangles.

Pieces: ring (torus 20 x 6), bracket plate and braces, backboard, rear battens, rails, arms, side braces,
diagonal brace, pole (two tubes + collar), padding, tyre base.
The flat plate on top of the ring bracket is shortened to end at x = -0.224 (the original ends at -0.2175,
which would stand 2.5 mm inside the 0.22 m clear cylinder).

Run:  blender --background --factory-startup --python Tools/Blender/build_dorm_hoop_collision_g31.py
Output: SourceArt/Art/DormIsland/SM_Dorm_Hoop_Col.fbx  (same FBX settings as dorm_detail_kit.py)
Then it re-imports the FBX and prints checks (triangles, bounds against SM_Dorm_Hoop.fbx, clear cylinder).
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

PI = math.pi
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "Art", "DormIsland")
NAME = "SM_Dorm_Hoop_Col"

# values from build_hoop()
PX, FX, TH = -0.90, -0.375, 0.028
RZ, RR, RT = 3.05, 0.225 + 0.0085, 0.0085
BX = FX - TH - 0.021

for _o in list(bpy.data.objects):  # factory startup cube
    bpy.data.objects.remove(_o)

bm = bmesh.new()


def shell(fn):
    """Build one closed piece in its own temporary bmesh, then merge it in."""
    t = bmesh.new()
    fn(t)
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    mesh = bpy.data.meshes.new("tmp")
    t.to_mesh(mesh)
    t.free()
    bm.from_mesh(mesh)
    bpy.data.meshes.remove(mesh)


def box(size, centre):
    def f(t):
        bmesh.ops.create_cube(t, size=1.0, matrix=Matrix.Diagonal(Vector((*size, 1.0))), calc_uvs=False)
        bmesh.ops.translate(t, vec=Vector(centre), verts=t.verts)
    shell(f)


def cyl(p0, p1, r, sides, r1=None):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()

    def f(t):
        bmesh.ops.create_cone(t, cap_ends=True, cap_tris=False, segments=sides, radius1=r, radius2=r if r1 is None else r1,
                              depth=d.length, calc_uvs=False)
        bmesh.ops.transform(t, matrix=Matrix.Translation((p0 + p1) / 2) @ rot, verts=t.verts)
    shell(f)


def path(pts, r, sides):
    for a, b in zip(pts, pts[1:]):
        cyl(a, b, r, sides)


def torus(R, r, nu, nv):
    def f(t):
        rows = []
        for i in range(nu):
            a = 2 * PI * i / nu
            c = Vector((math.cos(a) * R, math.sin(a) * R, RZ))
            o = Vector((math.cos(a), math.sin(a), 0))
            rows.append([t.verts.new(c + o * (r * math.cos(2 * PI * j / nv)) + Vector((0, 0, r * math.sin(2 * PI * j / nv)))) for j in range(nv)])
        for i in range(nu):
            for j in range(nv):
                t.faces.new((rows[i][j], rows[(i + 1) % nu][j], rows[(i + 1) % nu][(j + 1) % nv], rows[i][(j + 1) % nv]))
    shell(f)


def lathe(profile, segs, cx):
    """profile: (r, z) pairs from the axis at the bottom, round to the axis at the top."""
    def f(t):
        rings = []
        for r, z in profile:
            if r == 0:
                rings.append(t.verts.new((cx, 0, z)))
            else:
                rings.append([t.verts.new((cx + r * math.cos(2 * PI * k / segs), r * math.sin(2 * PI * k / segs), z)) for k in range(segs)])
        for A, B in zip(rings, rings[1:]):
            for k in range(segs):
                k2 = (k + 1) % segs
                if isinstance(A, list) and isinstance(B, list):
                    t.faces.new((A[k], A[k2], B[k2], B[k]))
                elif isinstance(A, list):
                    t.faces.new((A[k], A[k2], B))
                else:
                    t.faces.new((A, B[k2], B[k]))
    shell(f)


# ring and its bracket (bracket plate on the board, braces to the ring)
torus(RR, RT, 20, 6)
box((0.010, 0.20, 0.13), (FX + 0.006, 0, RZ - 0.035))
box((0.1485, 0.10, 0.007), (-0.2985, 0, RZ + 0.001))  # top plate, trimmed (see header)
for s in (-1, 1):
    path([(FX + 0.010, s * 0.075, RZ - 0.085), (-0.262, s * 0.085, RZ - 0.055), (-0.205, s * 0.112, RZ - 0.006)], 0.007, 5)
    cyl((FX + 0.010, s * 0.07, RZ), (-0.215, s * 0.09, RZ), 0.007, 5)

# backboard 1.5 x 1.0 m, 28 mm thick, z 2.90 .. 3.90
box((TH, 1.5, 1.0), (FX - TH / 2, 0, 3.40))
for y in (-0.52, 0.52):
    box((0.042, 0.07, 0.98), (BX, y, 3.40))
for z in (3.12, 3.62):
    box((0.038, 1.20, 0.038), (BX - 0.040, 0, z))  # rear rail
    L = BX - 0.058 - PX
    box((L, 0.040, 0.040), (PX + L / 2, 0, z))  # arm to the pole
    for s in (-1, 1):
        cyl((PX + 0.03, s * 0.030, z), (BX - 0.055, s * 0.46, z), 0.011, 5)
path([(PX + 0.035, 0, 2.56), (PX + 0.20, 0, 2.80), (BX - 0.045, 0, 3.10)], 0.016, 6)

# pole, collar, padding, tyre with concrete
cyl((PX, 0, 0.12), (PX, 0, 2.08), 0.058, 10)
cyl((PX, 0, 2.02), (PX, 0, 3.746), 0.046, 8)
cyl((PX, 0, 1.99), (PX, 0, 2.11), 0.065, 10)
cyl((PX, 0, 0.62), (PX, 0, 1.72), 0.113, 14)
lathe([(0, 0.03), (0.175, 0.03), (0.25, 0.003), (0.303, 0.05), (0.305, 0.15), (0.25, 0.197), (0.175, 0.20), (0, 0.238)], 16, PX)

me = bpy.data.meshes.new(NAME)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.to_mesh(me)
bm.free()
ob = bpy.data.objects.new(NAME, me)
bpy.context.scene.collection.objects.link(ob)
for p in me.polygons:
    p.use_smooth = False
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
os.makedirs(OUT, exist_ok=True)
fbx = os.path.join(OUT, NAME + ".fbx")
bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                         axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
print("exported", fbx, "triangles", len(me.polygons))


# ---- checks: re-import both FBX files into a clean scene ----
def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    print("imported", path, [(o.name, len(o.data.polygons)) for o in new])
    return max(new, key=lambda o: len(o.data.polygons))


def bounds(o, sel=None):
    pts = [o.matrix_world @ v.co for v in o.data.vertices if sel is None or sel(o.matrix_world @ v.co)]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
col = load(fbx)
orig = load(os.path.join(OUT, "SM_Dorm_Hoop.fbx"))
print("CHECK triangles", len(col.data.polygons), "(limit 900)")
dg = bpy.context.evaluated_depsgraph_get()

# 1) clear cylinder r 0.22, z 2.5..3.6 around the ring axis (x = y = 0)
cb = bmesh.new()
bmesh.ops.create_cone(cb, cap_ends=True, cap_tris=False, segments=96, radius1=0.22, radius2=0.22, depth=1.1, calc_uvs=False)
bmesh.ops.translate(cb, vec=Vector((0, 0, 3.05)), verts=cb.verts)
bmesh.ops.triangulate(cb, faces=cb.faces[:])
cvs = [v.co.copy() for v in cb.verts]
cb.verts.index_update()
cfs = [[v.index for v in f.verts] for f in cb.faces]
cyl_tree = BVHTree.FromPolygons(cvs, cfs)
cm = [(col.matrix_world @ v.co) for v in col.data.vertices]
col.data.calc_loop_triangles()
tris = [tuple(t.vertices) for t in col.data.loop_triangles]
col_tree = BVHTree.FromPolygons(cm, tris)
pairs = cyl_tree.overlap(col_tree)
print("CHECK clear-cylinder surface overlaps:", len(pairs), "(must be 0)")
# solid enclosure: rays from grid points inside the cylinder, parity of hits
bad = 0
for zi in range(11):
    z = 2.55 + 0.1 * zi
    for xi in range(-4, 5):
        for yi in range(-4, 5):
            x, y = xi * 0.05, yi * 0.05
            if x * x + y * y > 0.22 ** 2:
                continue
            hits, o, d = 0, Vector((x, y, z)), Vector((0, 0, 1))
            while True:
                h = col_tree.ray_cast(o, d)
                if h[0] is None:
                    break
                hits += 1
                o = h[0] + d * 1e-5
            bad += hits % 2
print("CHECK points inside a solid within the cylinder:", bad, "(must be 0)")
print("CHECK min radial distance of any surface vertex near ring plane z 2.9..3.2:",
      round(min(math.hypot(p.x, p.y) for p in cm if 2.9 < p.z < 3.2 and math.hypot(p.x, p.y) > 0.1), 4))

# 2) backboard / pole bounds against the original
for kind, sel in (("backboard (x -0.41..-0.378, z>2.85)", lambda p: -0.41 < p.x < -0.378 and p.z > 2.85),
                  ("pole top/foot column", lambda p: abs(p.x - PX) < 0.07 and abs(p.y) < 0.07 and (p.z > 3.6 or p.z < 0.25)),
                  ("whole object", None)):
    a, b = bounds(col, sel), bounds(orig, sel)
    print("BOUNDS", kind)
    print("  col  min", [round(v, 4) for v in a[0]], "max", [round(v, 4) for v in a[1]])
    print("  orig min", [round(v, 4) for v in b[0]], "max", [round(v, 4) for v in b[1]])

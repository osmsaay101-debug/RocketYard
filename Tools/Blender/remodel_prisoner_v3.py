"""Remodels the prisoner from scratch on the existing SK_Prisoner_V3_Clean skeleton.

The generated V3 mesh had spiky, ragged geometry (cap brim, eyes, cuffs) and a texture with smeared colours
that no cleanup could fully hide. This builds a clean stylised character instead: every part is a lofted quad
tube or torus fitted to the skeleton's rest pose and to the old mesh's volume (so the existing 19 animations keep
their spacing), then subdivided, weighted to the bones, UV-unwrapped and baked to one 2K texture set.

Output (same asset names, so the game, the animations and the material keep working):
  Content/Art/Characters/Rigged/SK_Prisoner_V3_Clean.fbx
  Content/Art/Characters/Textures/T_SK_Prisoner_V3_{BaseColor,Normal,ORM}.png

Run:  blender -b --factory-startup -P Tools/Blender/remodel_prisoner_v3.py
      PRISONER_STAGE=preview  only builds the model and renders previews (no bake, no export)
      PRISONER_PREVIEW_DIR=<dir>  where previews go (default: Saved/PrisonerRemodel)
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
RIG_DIR = os.path.join(ROOT, "Content", "Art", "Characters", "Rigged")
TEX_DIR = os.path.join(ROOT, "Content", "Art", "Characters", "Textures")
FBX = os.path.join(RIG_DIR, "SK_Prisoner_V3_Clean.fbx")
STAGE = os.environ.get("PRISONER_STAGE", "full")
PREVIEW_DIR = os.environ.get("PRISONER_PREVIEW_DIR", os.path.join(ROOT, "Saved", "PrisonerRemodel"))
TEX_SIZE = 2048
CX = 0.033  # the skeleton's centre line (it is offset from the origin)

# ----------------------------------------------------------------------------------------------- skeleton


def load_skeleton():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=FBX)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    for o in [o for o in bpy.data.objects if o.type != "ARMATURE"]:
        bpy.data.objects.remove(o, do_unlink=True)
    bones = {}
    for b in arm.data.bones:
        bones[b.name.split(":")[-1]] = (np.array(arm.matrix_world @ b.head_local), np.array(arm.matrix_world @ b.tail_local), b.name)
    return arm, bones


# ----------------------------------------------------------------------------------------------- geometry

def _norm(v):
    return v / max(np.linalg.norm(v), 1e-9)


def loft(points, ra, rb, hint=(0, 0, 1), n=16, caps=("round", "round"), cap_scale=(0.6, 0.6)):
    """A quad tube through `points`; ring i is an ellipse with radius ra[i] across and rb[i] towards `hint`."""
    pts = [np.array(p, float) for p in points]
    ra, rb = list(ra), list(rb)
    hint = np.array(hint, float)
    bm = bmesh.new()
    rings = []
    tangents = []
    for i in range(len(pts)):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        tangents.append(_norm(b - a))
    frames = []
    for t in tangents:
        B = _norm(hint - t * hint.dot(t))
        A = np.cross(B, t)
        frames.append((A, B))

    def ring(c, A, B, r1, r2):
        vs = []
        for k in range(n):
            ang = 2 * math.pi * k / n
            vs.append(bm.verts.new(c + A * r1 * math.cos(ang) + B * r2 * math.sin(ang)))
        return vs

    for c, (A, B), r1, r2 in zip(pts, frames, ra, rb):
        rings.append(ring(c, A, B, r1, r2))

    def cap(end, kind, scale):
        i = 0 if end == 0 else -1
        sgn = -1 if end == 0 else 1
        c, t, (A, B) = pts[i], tangents[i] * sgn, frames[i]
        r1, r2 = ra[i], rb[i]
        ext = min(r1, r2) * scale
        if kind == "round":
            mid = ring(c + t * ext * 0.62, A, B, r1 * 0.78, r2 * 0.78)
            pole = bm.verts.new(c + t * ext)
            if end == 0:
                rings.insert(0, mid)
            else:
                rings.append(mid)
            return pole
        pole = bm.verts.new(c + t * ext * 0.15)
        return pole

    poles = [cap(0, caps[0], cap_scale[0]) if caps[0] else None, cap(1, caps[1], cap_scale[1]) if caps[1] else None]
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(n):
            bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]))
    if poles[0]:
        for k in range(n):
            bm.faces.new((poles[0], rings[0][(k + 1) % n], rings[0][k]))
    if poles[1]:
        for k in range(n):
            bm.faces.new((poles[1], rings[-1][k], rings[-1][(k + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def torus(center, axis, R1, R2, tube_r, tube_h, n_path=32, n_ring=10, front=(0, -1, 0)):
    """An elliptical ring around `axis`; its tube is tube_r thick outwards and tube_h tall along the axis."""
    c, ax = np.array(center, float), _norm(np.array(axis, float))
    B = _norm(np.array(front, float) - ax * ax.dot(front))
    A = np.cross(B, ax)
    bm = bmesh.new()
    grid = []
    for i in range(n_path):
        th = 2 * math.pi * i / n_path
        p = c + A * R1 * math.cos(th) + B * R2 * math.sin(th)
        rh = _norm(p - c)
        grid.append([bm.verts.new(p + rh * tube_r * math.cos(2 * math.pi * j / n_ring) + ax * tube_h * math.sin(2 * math.pi * j / n_ring))
                     for j in range(n_ring)])
    for i in range(n_path):
        for j in range(n_ring):
            a, b = grid[i], grid[(i + 1) % n_path]
            bm.faces.new((a[j], b[j], b[(j + 1) % n_ring], a[(j + 1) % n_ring]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def ellipsoid(center, radii, rot=None, seg=16, rings=10):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    m = Matrix.Diagonal((*radii, 1.0))
    if rot is not None:
        m = rot.to_4x4() @ m
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ m, verts=bm.verts)
    return bm


def rounded_box(center, size, rot=None, bevel=0.3):
    """A box rounded by one subdivision step; size are full lengths."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, offset_type="PERCENT", segments=2, affect="EDGES")
    m = Matrix.Diagonal((*size, 1.0))
    if rot is not None:
        m = rot.to_4x4() @ m
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ m, verts=bm.verts)
    return bm


PARTS = []  # (object, weighting rule)


def add_part(name, bm, mat, rule, subdiv=1):
    """rule: ('rigid', bone) or ('bones', [bone, ...])"""
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    if subdiv:
        mod = obj.modifiers.new("sub", "SUBSURF")
        mod.levels = subdiv
        mod.render_levels = subdiv
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
        obj.modifiers.clear()
        obj.data = new
    obj.data.materials.append(MATS[mat])
    for p in obj.data.polygons:
        p.use_smooth = True
    PARTS.append((obj, rule))
    return obj


# ----------------------------------------------------------------------------------------------- materials

def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]


MATS = {}


class NodeKit:
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.out = self.nt.nodes.new("ShaderNodeOutputMaterial")
        self.bsdf = self.nt.nodes.new("ShaderNodeBsdfPrincipled")
        self.link(self.bsdf.outputs[0], self.out.inputs[0])
        tc = self.nt.nodes.new("ShaderNodeTexCoord")
        sep = self.nt.nodes.new("ShaderNodeSeparateXYZ")
        self.link(tc.outputs["Object"], sep.inputs[0])
        self.coord = tc.outputs["Object"]
        self.x, self.y, self.z = sep.outputs

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None):
        n = self.nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def mix(self, fac, a, b):
        n = self.nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, (list, tuple)):
                sock.default_value = v
            else:
                self.link(v, sock)
        return n.outputs[2]

    def noise(self, scale, detail=3.0):
        n = self.nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        self.link(self.coord, n.inputs["Vector"])
        return n.outputs["Fac"]

    def cloth(self, base, amount=0.07, scale=70.0):
        """Base colour with a faint weave so flat areas don't look like plastic."""
        dark = [c * (1 - amount * 2) for c in base[:3]] + [1.0]
        f = self.math("MULTIPLY", self.noise(scale), 1.0)
        return self.mix(f, base, dark)

    def finish(self, colour, rough, metal=0.0):
        if isinstance(colour, (list, tuple)):
            self.bsdf.inputs["Base Color"].default_value = colour
        else:
            self.link(colour, self.bsdf.inputs["Base Color"])
        self.bsdf.inputs["Roughness"].default_value = rough
        self.bsdf.inputs["Metallic"].default_value = metal


ORANGE = srgb("#E46A1E")
SKIN = srgb("#F1BE98")
HAIR = srgb("#6A3B1F")
BROW = srgb("#55301A")
BLACK = srgb("#262626")
WHITE = srgb("#ECE9E1")


def build_materials():
    def new(name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        MATS[name] = m
        return NodeKit(m)

    k = new("suit")  # jumpsuit, with the striped shirt in the V of the collar and the zip line
    ax = k.math("ABSOLUTE", k.math("SUBTRACT", k.x, CX))
    vee = k.math("MULTIPLY", k.math("LESS_THAN", ax, k.math("MULTIPLY", k.math("SUBTRACT", k.z, 1.015), 0.62)),
                 k.math("LESS_THAN", k.y, 0.02))
    stripes = k.math("GREATER_THAN", k.math("SINE", k.math("MULTIPLY", k.z, 2 * math.pi / 0.034)), 0.0)
    shirt = k.mix(stripes, BLACK, WHITE)
    zip_ = k.math("MULTIPLY", k.math("LESS_THAN", ax, 0.0045),
                  k.math("MULTIPLY", k.math("LESS_THAN", k.z, 1.02), k.math("LESS_THAN", k.y, 0.0)))
    col = k.mix(zip_, k.cloth(ORANGE), srgb("#7A3A12"))
    k.finish(k.mix(vee, col, shirt), 0.86)

    k = new("suit_trim")  # collar, cuffs, pocket flap: the same cloth, a shade darker in the folds
    k.finish(k.cloth(srgb("#D9621B")), 0.86)

    k = new("skin")
    k.finish(k.mix(k.math("MULTIPLY", k.noise(18.0), 0.25), SKIN, srgb("#E9AE8A")), 0.55)

    k = new("head")  # skin with the hair painted on the back and the sides
    wob = k.math("MULTIPLY", k.math("SUBTRACT", k.noise(9.0, 2.0), 0.5), 0.03)
    zz = k.math("ADD", k.z, wob)
    dx = k.math("ABSOLUTE", k.math("SUBTRACT", k.x, CX))
    # back and sides, the line sweeping forward towards the temples under the cap
    line = k.math("SUBTRACT", 0.040, k.math("MULTIPLY", k.math("MAXIMUM", k.math("SUBTRACT", zz, 1.40), 0.0), 1.1))
    back = k.math("MULTIPLY", k.math("GREATER_THAN", zz, 1.345), k.math("GREATER_THAN", k.y, line))
    back = k.math("MULTIPLY", back, k.math("GREATER_THAN", k.math("ADD", dx, k.math("MULTIPLY", k.math("SUBTRACT", 0.0, k.y), 0.0)),
                                                         k.math("MULTIPLY", k.math("SUBTRACT", 0.0, k.y), 0.9)))
    burns = k.math("MULTIPLY", k.math("MULTIPLY", k.math("GREATER_THAN", zz, 1.36), k.math("GREATER_THAN", dx, 0.200)),
                   k.math("GREATER_THAN", k.y, -0.045))
    hair = k.math("MINIMUM", k.math("MAXIMUM", back, burns), 1.0)
    skin = k.mix(k.math("MULTIPLY", k.noise(18.0), 0.25), SKIN, srgb("#E9AE8A"))
    k.finish(k.mix(hair, skin, k.cloth(HAIR, 0.10, 40.0)), 0.6)

    k = new("nose")
    k.finish(srgb("#EFA796"), 0.5)
    k = new("brow")
    k.finish(k.cloth(BROW, 0.08, 50.0), 0.7)
    k = new("mouth")
    k.finish(srgb("#5A2A1E"), 0.6)
    k = new("eye")
    k.finish(srgb("#F7F6F2"), 0.25)
    k = new("pupil")
    k.finish(srgb("#20140C"), 0.2)

    k = new("cap")  # the striped prison cap: dark band, white, black, white, dark crown
    rmp = k.nt.nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.interpolation = "CONSTANT"
    els = rmp.color_ramp.elements
    els[0].position, els[0].color = 0.0, BLACK
    els[1].position, els[1].color = 0.18, WHITE
    for pos, c in ((0.39, BLACK), (0.56, WHITE), (0.76, BLACK)):
        e = els.new(pos)
        e.color = c
    mr = k.nt.nodes.new("ShaderNodeMapRange")
    mr.inputs[1].default_value, mr.inputs[2].default_value = 1.548, 1.785
    k.link(k.z, mr.inputs[0])
    k.link(mr.outputs[0], rmp.inputs[0])
    worn = k.math("MULTIPLY", k.noise(30.0), 0.12)
    k.finish(k.mix(worn, rmp.outputs[0], srgb("#8A8A86")), 0.8)
    k = new("cap_dark")
    k.finish(k.cloth(BLACK, 0.05, 50.0), 0.7)

    k = new("belt")
    k.finish(k.cloth(srgb("#5B3720"), 0.10, 40.0), 0.65)
    k = new("buckle")
    k.finish(srgb("#C99B45"), 0.35, 0.0)  # gold by colour: a metallic bake loses the diffuse colour
    k = new("badge")
    lines = k.math("MULTIPLY", k.math("GREATER_THAN", k.math("SINE", k.math("MULTIPLY", k.z, 2 * math.pi / 0.016)), 0.55),
                   k.math("LESS_THAN", k.z, 1.035))
    k.finish(k.mix(lines, srgb("#F1F0EA"), srgb("#9A9A94")), 0.5)

    k = new("boot")
    sole = k.math("LESS_THAN", k.z, 0.032)
    k.finish(k.mix(sole, k.cloth(srgb("#3B3936"), 0.08, 45.0), srgb("#191817")), 0.62)


# ----------------------------------------------------------------------------------------------- the model

def lerp(a, b, t):
    return np.array(a) + (np.array(b) - np.array(a)) * t


def build_model(bones):
    B = {k: (v[0], v[1]) for k, v in bones.items()}

    # --- torso (jumpsuit): rings fitted to the old mesh's waist, belly and chest
    #        z      half-width  front y  back y
    prof = [(0.615, 0.190, -0.105, 0.215),
            (0.650, 0.255, -0.150, 0.262),
            (0.700, 0.270, -0.163, 0.276),
            (0.770, 0.273, -0.157, 0.280),
            (0.840, 0.258, -0.138, 0.272),
            (0.920, 0.232, -0.118, 0.262),
            (1.000, 0.222, -0.090, 0.252),
            (1.070, 0.226, -0.062, 0.240),
            (1.125, 0.215, -0.035, 0.222),
            (1.170, 0.165, 0.000, 0.200),
            (1.200, 0.110, 0.040, 0.180)]
    pts = [(CX, (f + b) / 2, z) for z, w, f, b in prof]
    add_part("torso", loft(pts, [w for _, w, _, _ in prof], [(b - f) / 2 for _, _, f, b in prof], hint=(0, 1, 0), n=36,
                           caps=("round", None), cap_scale=(0.25, 0)),
             "suit", ("bones", ["Hips", "Spine", "Spine1", "Spine2", "Neck", "LeftShoulder", "RightShoulder", "LeftArm", "RightArm",
                                "LeftUpLeg", "RightUpLeg"]), subdiv=1)
    # belt around the waist, buckle in front
    # (things worn on the suit copy its weights, so they stay on it when the belly bends with a raised leg)
    add_part("belt", torus((CX, 0.060, 0.800), (0, 0, 1), 0.281, 0.226, 0.014, 0.032, n_path=40), "belt", ("copy", "torso"))
    add_part("buckle", rounded_box((CX, -0.170, 0.800), (0.075, 0.022, 0.058), bevel=0.35), "buckle", ("copy", "torso"))
    # collar ring, lower at the front
    add_part("collar", torus((CX, 0.095, 1.172), (0, -0.30, 1), 0.128, 0.108, 0.040, 0.026, n_path=32), "suit_trim",
             ("copy", "torso"))
    # name badge (character's left chest) and pocket flap (right chest)
    add_part("badge", rounded_box((CX + 0.105, -0.092, 1.025), (0.085, 0.012, 0.055), bevel=0.25), "badge", ("copy", "torso"))
    add_part("pocket", rounded_box((CX - 0.105, -0.090, 1.040), (0.085, 0.016, 0.030), bevel=0.4), "suit_trim",
             ("copy", "torso"))

    # --- neck
    add_part("neck", loft([(CX, 0.085, 1.150), (CX, 0.070, 1.230), (CX, 0.055, 1.300)], [0.085, 0.082, 0.085],
                          [0.080, 0.078, 0.082], hint=(0, 1, 0), n=16, caps=(None, None)),
             "skin", ("bones", ["Spine2", "Neck", "Head"]))

    # --- head: one big round shape
    hprof = [(1.195, 0.115, 0.110, 0.012),
             (1.235, 0.180, 0.175, 0.015),
             (1.290, 0.228, 0.222, 0.018),
             (1.360, 0.250, 0.242, 0.020),
             (1.440, 0.250, 0.242, 0.024),
             (1.520, 0.232, 0.228, 0.028),
             (1.590, 0.200, 0.200, 0.032),
             (1.650, 0.140, 0.145, 0.036)]
    head = add_part("head", loft([(CX, cy, z) for z, _, _, cy in hprof], [r for _, r, _, _ in hprof],
                                 [r for _, _, r, _ in hprof], hint=(0, 1, 0), n=28, cap_scale=(0.6, 0.55)),
                    "head", ("rigid", "Head"), subdiv=2)
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(head, dg)

    def on_face(x, z, out=0.0):
        """The point on the face straight in front of (x, z), pushed `out` along the surface normal."""
        hit, nrm, _, _ = tree.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
        return np.array(hit) + np.array(nrm) * out, np.array(nrm)

    def on_side(y, z, sign, out=0.0):
        hit, nrm, _, _ = tree.ray_cast(Vector((CX + sign * 1.0, y, z)), Vector((-sign, 0, 0)))
        return np.array(hit) + np.array(nrm) * out, np.array(nrm)

    # nose: a big round bulb
    p, n_ = on_face(CX, 1.360)
    add_part("nose", ellipsoid(p + n_ * 0.034 + np.array((0, 0, -0.004)), (0.068, 0.060, 0.062), seg=20, rings=12), "nose",
             ("rigid", "Head"))
    # eyes: white ovals set into the face, dark pupils looking slightly inwards
    for s in (1, -1):
        p, n_ = on_face(CX + s * 0.078, 1.432)
        rot = Vector((0, -1, 0)).rotation_difference(Vector(n_)).to_matrix()
        add_part(f"eye{s}", ellipsoid(p - n_ * 0.018, (0.047, 0.030, 0.054), rot=rot, seg=20, rings=12), "eye", ("rigid", "Head"))
        q, m_ = on_face(CX + s * 0.068, 1.424)
        add_part(f"pupil{s}", ellipsoid(q + m_ * 0.006, (0.020, 0.010, 0.024), rot=rot, seg=14, rings=8), "pupil",
                 ("rigid", "Head"), subdiv=0)
        # angry brows: thick, low at the nose, high at the temple
        a, _ = on_face(CX + s * 0.028, 1.478, 0.012)
        b, _ = on_face(CX + s * 0.080, 1.496, 0.014)
        c, _ = on_face(CX + s * 0.132, 1.514, 0.010)
        add_part(f"brow{s}", loft([a, b, c], [0.020, 0.024, 0.018], [0.012, 0.014, 0.011], hint=(0, -1, 0.3), n=10),
                 "brow", ("rigid", "Head"))
        # ears
        e, en = on_side(0.030, 1.405, s)
        add_part(f"ear{s}", ellipsoid(e + en * 0.012, (0.024, 0.048, 0.064), seg=16, rings=10), "skin", ("rigid", "Head"))
    # a small frown
    mouth = [on_face(CX + dx, z, 0.002)[0] for dx, z in ((-0.066, 1.252), (-0.035, 1.264), (0.0, 1.268), (0.035, 1.264), (0.066, 1.252))]
    add_part("mouth", loft(mouth, [0.0075] * 5, [0.004] * 5, hint=(0, -1, 0), n=8), "mouth", ("rigid", "Head"), subdiv=1)

    # --- cap: a round prison cap with a short visor, tilted a touch forward
    cap_c = (CX, 0.030)
    cprof = [(1.548, 0.236, 0.238), (1.575, 0.232, 0.234), (1.700, 0.236, 0.238), (1.765, 0.232, 0.234), (1.782, 0.215, 0.217)]
    add_part("cap", loft([(cap_c[0], cap_c[1], z) for z, _, _ in cprof], [a for _, a, _ in cprof], [b for _, _, b in cprof],
                         hint=(0, 1, 0), n=32, caps=(None, "round"), cap_scale=(0, 0.06)), "cap", ("rigid", "Head"))
    add_part("cap_band", torus((cap_c[0], cap_c[1], 1.552), (0, 0, 1), 0.238, 0.240, 0.014, 0.016, n_path=40), "cap_dark",
             ("rigid", "Head"))
    # visor: a flat crescent in front, rounded edges
    vb = bmesh.new()
    outer, inner = [], []
    for i in range(17):
        th = math.pi * (0.06 + 0.88 * i / 16)
        outer.append(vb.verts.new((CX + 0.215 * math.cos(th), 0.030 - 0.340 * math.sin(th), 1.556)))
        inner.append(vb.verts.new((CX + 0.212 * math.cos(th), 0.030 - 0.215 * math.sin(th), 1.556)))
    for i in range(16):
        vb.faces.new((inner[i], inner[i + 1], outer[i + 1], outer[i]))
    ext = bmesh.ops.extrude_face_region(vb, geom=list(vb.faces))
    bmesh.ops.translate(vb, verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)], vec=(0, 0, 0.020))
    bmesh.ops.recalc_face_normals(vb, faces=vb.faces)
    bmesh.ops.rotate(vb, verts=vb.verts, cent=(CX, -0.18, 1.56), matrix=Matrix.Rotation(math.radians(-9), 3, "X"))
    add_part("visor", vb, "cap_dark", ("rigid", "Head"))

    # --- arms
    for side, s in (("Left", 1), ("Right", -1)):
        sh, _ = B[side + "Arm"]
        el, _ = B[side + "ForeArm"]
        wr, kn = B[side + "Hand"]
        fa = wr - el
        cuff = el + fa * 0.30
        # sleeve from inside the shoulder to the rolled cuff
        start = np.array((CX + s * 0.150, sh[1] + 0.005, sh[2] - 0.005))
        pts = [start, lerp(start, sh, 0.6), lerp(sh, el, 0.5), el, cuff]
        add_part(f"sleeve{s}", loft(pts, [0.100, 0.106, 0.098, 0.092, 0.094], [0.105, 0.110, 0.100, 0.094, 0.096],
                                    hint=(0, 0, 1), n=18, caps=("round", None), cap_scale=(0.3, 0)),
                 "suit", ("bones", [side + "Shoulder", side + "Arm", side + "ForeArm", "Spine2"]))
        add_part(f"cuff{s}", torus(cuff, fa, 0.094, 0.098, 0.022, 0.030, n_path=24, front=(0, 0, 1)), "suit_trim",
                 ("bones", [side + "ForeArm", side + "Arm"]))
        # bare forearm, wrist and hand
        add_part(f"forearm{s}", loft([el + fa * 0.18, el + fa * 0.55, wr, wr + (kn - wr) * 0.25],
                                     [0.064, 0.058, 0.047, 0.048], [0.062, 0.054, 0.042, 0.040], hint=(0, 0, 1), n=14,
                                     caps=("flat", "flat")),
                 "skin", ("bones", [side + "ForeArm", side + "Hand"]))
        hb = kn - wr
        add_part(f"palm{s}", loft([wr + hb * 0.10, wr + hb * 0.50, wr + hb * 0.95], [0.055, 0.070, 0.068], [0.030, 0.033, 0.030],
                                  hint=(0, 0, 1), n=16, cap_scale=(0.6, 0.5)),
                 "skin", ("bones", [side + "Hand"] + [f"{side}Hand{f}1" for f in ("Index", "Middle", "Ring", "Pinky")]))
        for f, r in (("Index", 0.021), ("Middle", 0.022), ("Ring", 0.021), ("Pinky", 0.018), ("Thumb", 0.023)):
            chain = [B[f"{side}Hand{f}{i}"][0] for i in range(1, 5)] + [B[f"{side}Hand{f}4"][1]]
            if f != "Thumb":
                chain[0] = lerp(chain[0], chain[1], -0.6)  # start inside the palm
            else:
                chain[0] = lerp(chain[0], wr, 0.25)
            tip = chain[-2] + (chain[-1] - chain[-2]) * 0.35
            pts = chain[:-1] + [tip]
            add_part(f"{f}{s}", loft(pts, [r * 1.05, r, r * 0.96, r * 0.92, r * 0.88], [r, r * 0.95, r * 0.9, r * 0.86, r * 0.82],
                                     hint=(0, 0, 1), n=10, cap_scale=(0.4, 0.9)),
                     "skin", ("bones", [side + "Hand"] + [f"{side}Hand{f}{i}" for i in range(1, 4)]))

    # --- legs
    for side, s in (("Left", 1), ("Right", -1)):
        hip, knee = B[side + "UpLeg"]
        _, ankle = B[side + "Leg"]
        top = np.array((hip[0], hip[1] + 0.01, 0.760))
        pts = [top, lerp(top, knee, 0.45), knee, lerp(knee, ankle, 0.55), np.array((ankle[0], ankle[1] - 0.005, 0.175))]
        add_part(f"leg{s}", loft(pts, [0.150, 0.130, 0.100, 0.098, 0.100], [0.150, 0.128, 0.100, 0.097, 0.100], hint=(0, -1, 0),
                                 n=20, caps=("round", None), cap_scale=(0.3, 0)),
                 "suit", ("bones", ["Hips", side + "UpLeg", side + "Leg"]), subdiv=1)
        add_part(f"pantcuff{s}", torus((ankle[0], ankle[1] - 0.005, 0.178), (0, 0, 1), 0.100, 0.100, 0.022, 0.034, n_path=24),
                 "suit_trim", ("bones", [side + "Leg"]))
        # boot: an ankle shaft plus a rounded foot, toes a little upturned
        fx = ankle[0] + s * 0.005
        add_part(f"bootshaft{s}", loft([(fx, ankle[1], 0.200), (fx, ankle[1] + 0.005, 0.120), (fx, ankle[1] + 0.01, 0.050)],
                                       [0.088, 0.090, 0.094], [0.090, 0.094, 0.100], hint=(0, -1, 0), n=18, caps=(None, "flat")),
                 "boot", ("bones", [side + "Leg", side + "Foot"]))
        foot = [(fx, 0.190, 0.058), (fx, 0.120, 0.060), (fx, 0.020, 0.058), (fx + s * 0.004, -0.070, 0.055),
                (fx + s * 0.006, -0.125, 0.056)]
        add_part(f"boot{s}", loft(foot, [0.088, 0.094, 0.098, 0.100, 0.088], [0.058, 0.062, 0.058, 0.055, 0.050],
                                  hint=(0, 0, 1), n=18, cap_scale=(0.5, 0.75)),
                 "boot", ("bones", [side + "Foot", side + "ToeBase", side + "Leg"]))


# ----------------------------------------------------------------------------------------------- weights

# Heights (z) a bone may pull the suit within, faded over 8 cm: arms and shoulders only move the chest, the thighs
# only the seat, so a raised arm doesn't bend the belt and a step doesn't lift the chest.
GATES = {"LeftArm": (1.00, None), "RightArm": (1.00, None), "LeftShoulder": (0.96, None), "RightShoulder": (0.96, None),
         "LeftUpLeg": (None, 0.80), "RightUpLeg": (None, 0.80)}


def segment_distance(p, a, b):
    d = b - a
    t = np.clip(((p - a) @ d) / max(d @ d, 1e-12), 0, 1)
    return np.linalg.norm(p - (a + np.outer(t, d)), axis=1)


def weight_parts(bones):
    done = {}
    for obj, rule in PARTS:
        me = obj.data
        co = np.array([v.co[:] for v in me.vertices])
        if rule[0] == "rigid":
            names = [rule[1]]
            w = np.ones((len(co), 1))
        elif rule[0] == "copy":
            names, src_co, src_w = done[rule[1]]
            tree = KDTree(len(src_co))
            for i, c in enumerate(src_co):
                tree.insert(c, i)
            tree.balance()
            w = src_w[[tree.find(c)[1] for c in co]]
        else:
            names = rule[1]
            d = np.stack([segment_distance(co, bones[n][0], bones[n][1]) for n in names], 1)
            w = 1.0 / np.maximum(d, 0.004) ** 6
            if obj.name == "torso":
                for j, n in enumerate(names):
                    lo, hi = GATES.get(n, (None, None))
                    if lo is not None:
                        w[:, j] *= np.clip((co[:, 2] - lo) / 0.08 + 0.5, 0, 1)
                    if hi is not None:
                        w[:, j] *= np.clip((hi - co[:, 2]) / 0.08 + 0.5, 0, 1)
            w /= w.sum(1, keepdims=True)
            edges = np.array([e.vertices[:] for e in me.edges])
            for _ in range(6):  # smooth the joints so elbows and knees bend in a soft curve
                acc = np.zeros_like(w)
                cnt = np.zeros(len(w))
                np.add.at(acc, edges[:, 0], w[edges[:, 1]])
                np.add.at(acc, edges[:, 1], w[edges[:, 0]])
                np.add.at(cnt, edges[:, 0], 1)
                np.add.at(cnt, edges[:, 1], 1)
                w = 0.5 * w + 0.5 * acc / np.maximum(cnt, 1)[:, None]
            order = np.argsort(-w, 1)
            keep = np.zeros_like(w, bool)
            np.put_along_axis(keep, order[:, :4], True, 1)
            w = np.where(keep & (w > 0.01), w, 0.0)
            w /= w.sum(1, keepdims=True)
        done[obj.name] = (names, co, w)
        for j, n in enumerate(names):
            g = obj.vertex_groups.get(bones[n][2]) or obj.vertex_groups.new(name=bones[n][2])
            for i in np.nonzero(w[:, j] > 0)[0]:
                g.add([int(i)], float(w[i, j]), "REPLACE")


def join_parts(arm):
    objs = [o for o, _ in PARTS]
    base = objs[0]
    with bpy.context.temp_override(active_object=base, selected_editable_objects=objs, selected_objects=objs):
        bpy.ops.object.join()
    base.name = base.data.name = "SK_Prisoner_V3_Clean"
    base.parent = arm
    mod = base.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    return base


# ----------------------------------------------------------------------------------------------- bake

def unwrap(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake(obj, kind, colorspace, samples=1, **kw):
    img = bpy.data.images.new(f"bake_{kind}", TEX_SIZE, TEX_SIZE, alpha=False, float_buffer=True)
    img.colorspace_settings.name = colorspace
    for m in obj.data.materials:
        nt = m.node_tree
        for n in [n for n in nt.nodes if n.name == "bake_target"]:
            nt.nodes.remove(n)
        t = nt.nodes.new("ShaderNodeTexImage")
        t.name = "bake_target"
        t.image = img
        nt.nodes.active = t
    sc = bpy.context.scene
    sc.cycles.samples = samples
    sc.render.bake.margin = 12
    sc.render.bake.use_clear = True
    with bpy.context.temp_override(active_object=obj, selected_objects=[obj], selected_editable_objects=[obj]):
        bpy.ops.object.bake(type=kind, margin=12, use_clear=True, **kw)
    px = np.array(img.pixels[:], np.float32).reshape(TEX_SIZE, TEX_SIZE, 4)[..., :3]
    return px


def metallic_as_emission(obj):
    """Cycles has no metallic bake: route each material's metallic value to emission for one EMIT bake."""
    saved = []
    for m in obj.data.materials:
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        em = nt.nodes.new("ShaderNodeEmission")
        v = bsdf.inputs["Metallic"].default_value
        em.inputs[0].default_value = (v, v, v, 1)
        old = out.inputs[0].links[0].from_socket
        nt.links.new(em.outputs[0], out.inputs[0])
        saved.append((nt, old, out, em))
    return saved


def to_srgb(lin):
    lin = np.clip(lin, 0, 1)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)


def save_png(rgb, path):
    img = bpy.data.images.new(os.path.basename(path), TEX_SIZE, TEX_SIZE, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    rgba = np.concatenate([np.clip(rgb, 0, 1), np.ones(rgb.shape[:2] + (1,))], 2).astype(np.float32)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


def bake_textures(obj):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    colour = bake(obj, "DIFFUSE", "Linear Rec.709", samples=16, pass_filter={"COLOR"})  # samples smooth the stripe edges
    ao = bake(obj, "AO", "Non-Color", samples=64)
    rough = bake(obj, "ROUGHNESS", "Non-Color")
    saved = metallic_as_emission(obj)
    metal = bake(obj, "EMIT", "Non-Color")
    for nt, old, out, em in saved:
        nt.links.new(old, out.inputs[0])
        nt.nodes.remove(em)
    # a soft contact shadow in the creases (sleeve, collar, belt), not a dark overall cast
    shade = 0.55 + 0.45 * np.clip(ao[..., :1] * 1.15, 0, 1)
    save_png(to_srgb(colour * shade), os.path.join(TEX_DIR, "T_SK_Prisoner_V3_BaseColor.png"))
    flat = np.zeros((TEX_SIZE, TEX_SIZE, 3), np.float32)
    flat[...] = (0.5, 0.5, 1.0)
    save_png(flat, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_Normal.png"))
    orm = np.stack([np.ones((TEX_SIZE, TEX_SIZE)), rough[..., 0], metal[..., 0]], 2)
    save_png(orm, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_ORM.png"))
    print(f"[REMODEL] baked: roughness mean {rough[..., 0].mean():.2f}, ao mean {ao[..., 0].mean():.2f}")


def use_baked_material(obj):
    """One material slot named like the old one, sampling the baked set (for the export and the previews)."""
    m = bpy.data.materials.new("M_SK_Prisoner_V3_Clean")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(TEX_DIR, "T_SK_Prisoner_V3_BaseColor.png"), check_existing=False)
    o = nt.nodes.new("ShaderNodeTexImage")
    o.image = bpy.data.images.load(os.path.join(TEX_DIR, "T_SK_Prisoner_V3_ORM.png"), check_existing=False)
    o.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t.outputs[0], bsdf.inputs["Base Color"])
    nt.links.new(o.outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])
    obj.data.materials.clear()
    obj.data.materials.append(m)


# ----------------------------------------------------------------------------------------------- previews / export

def render_previews(tag):
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = 800
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.46, 0.52, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.7
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = (0.85, 0.15, 0.55)
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    views = {"front": ((0.9, -3.0, 1.1), (CX, 0, 0.88)), "face": ((0.35, -1.05, 1.52), (CX, 0, 1.44)),
             "back": ((-0.9, 2.8, 1.2), (CX, 0, 0.9)), "side": ((3.0, -0.4, 1.0), (CX, 0, 0.88)),
             "hand": ((0.95, -0.75, 1.25), (0.70, 0.05, 1.04)), "feet": ((0.6, -1.3, 0.45), (CX, 0, 0.15))}
    for name, (eye, tgt) in views.items():
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = 50 if name in ("front", "back", "side") else 60
        sc.render.filepath = os.path.join(PREVIEW_DIR, f"{tag}_{name}.png")
        bpy.ops.render.render(write_still=True)


def export(arm, obj):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=False,
                             add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z",
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", path_mode="STRIP")


def main():
    arm, bones = load_skeleton()
    build_materials()
    build_model(bones)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o, _ in PARTS)
    print(f"[REMODEL] {len(PARTS)} parts, {tris} triangles")
    if STAGE == "preview":
        render_previews("proc")
        return
    weight_parts(bones)
    obj = join_parts(arm)
    unwrap(obj)
    bake_textures(obj)
    use_baked_material(obj)
    export(arm, obj)
    print(f"[REMODEL] exported {FBX}: {len(obj.data.vertices)} verts, {len(obj.vertex_groups)} bone groups")
    render_previews("baked")


main()
